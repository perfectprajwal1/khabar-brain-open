import os, sys, json, unittest
from pathlib import Path
from unittest import mock
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'validator'))
import bounded_repair as br
import llm
import quota_state


class SalvageTests(unittest.TestCase):
    def setUp(self):
        br.CALLS = 0; br._TOPIC_START = None
    def tearDown(self):
        br.CALLS = 0; br._TOPIC_START = None

    def test_stage_rejected_carries_last_value(self):
        # The humanizer per-line salvage (pk 2026-12-05) needs the rejected output.
        out = {'lines': [{'n': 1, 'text': 'x'}]}
        with self.assertRaises(br.StageRejected) as cm:
            br.generate('test', 'p', lambda p: (dict(out), {}), lambda v: ['bad'], max_repairs=1)
        self.assertEqual(cm.exception.value, out)

    def test_salvage_keeps_only_lines_that_pass_the_whole_mix(self):
        orig = [{'n': 1, 'text': 'keep one'}, {'n': 2, 'text': 'keep two'}, {'n': 3, 'text': 'keep three'}]
        cand = {'lines': [{'n': 1, 'text': 'polished one'}, {'n': 2, 'text': 'BAD'}, {'n': 3, 'text': 'polished three'}]}
        def validate(v):
            return ['line 2 bad'] if any(l['text'] == 'BAD' for l in v['lines']) else []
        mixed, kept = br.salvage(orig, cand, validate)
        self.assertEqual(kept, 2)
        self.assertEqual([l['text'] for l in mixed['lines']], ['polished one', 'keep two', 'polished three'])

    def test_salvage_reverts_everything_when_nothing_passes(self):
        orig = [{'n': 1, 'text': 'a'}]
        mixed, kept = br.salvage(orig, {'lines': [{'n': 1, 'text': 'b'}]}, lambda v: ['always bad'] if v['lines'][0]['text'] == 'b' else [])
        self.assertEqual((mixed, kept), (None, 0))

    def test_salvage_rejects_bad_shapes(self):
        orig = [{'n': 1, 'text': 'a'}]
        self.assertEqual(br.salvage(orig, None, lambda v: []), (None, 0))
        self.assertEqual(br.salvage(orig, {'lines': 'nope'}, lambda v: []), (None, 0))
        self.assertEqual(br.salvage(orig, {'lines': [{'n': 1}, {'n': 2}]}, lambda v: []), (None, 0))

    def test_salvage_validator_error_reverts_that_line(self):
        orig = [{'n': 1, 'text': 'a'}, {'n': 2, 'text': 'b'}]
        cand = {'lines': [{'n': 1, 'text': 'a2'}, {'n': 2, 'text': 'b2'}]}
        def validate(v):
            if v['lines'][1]['text'] == 'b2':
                raise ValueError('checker blew up')
            return []
        mixed, kept = br.salvage(orig, cand, validate)
        self.assertEqual(kept, 1)
        self.assertEqual([l['text'] for l in mixed['lines']], ['a2', 'b'])


class ReviewerFailoverTests(unittest.TestCase):
    # pk 2026-12-05 'do best': reviewer steps fail over Groq -> NVIDIA, never to the
    # writer's family, and never drag the writer off its provider.
    def setUp(self):
        llm.ACTIVE_TEXT_PROVIDER[0] = None
        llm.FALLBACK_USED[0] = False
        llm.TEXT_FAIL[0] = False
        llm.UNKNOWN[0] = False
        llm.LOG.clear()
        self.env = mock.patch.dict(os.environ, {'GROQ_API_KEY': 'x', 'NVIDIA_API_KEY': 'x', 'GEMINI_API_KEY': 'x'}, clear=False)
        self.env.start()
        os.environ.pop('KB_REQUEST_STATE_DIR', None)
        self.p_block = mock.patch.object(quota_state, 'is_blocked', lambda p: None)
        self.p_mark = mock.patch.object(quota_state, 'mark', lambda p, until=None: None)
        self.p_block.start(); self.p_mark.start()
    def tearDown(self):
        self.env.stop(); self.p_block.stop(); self.p_mark.stop()
        llm.ACTIVE_TEXT_PROVIDER[0] = None

    def _install(self, groq_fn, nvidia_fn, gemini_fn):
        self._saved = dict(llm.CALL)
        llm.CALL['groq'] = (groq_fn, lambda: 'g')
        llm.CALL['nvidia'] = (nvidia_fn, lambda: 'n')
        llm.CALL['gemini'] = (gemini_fn, lambda: 'gem')
        self.addCleanup(lambda: (llm.CALL.clear(), llm.CALL.update(self._saved)))

    def test_reviewer_fails_over_groq_to_nvidia(self):
        calls = []
        def groq_429(p, t):
            calls.append('groq'); raise llm.Stop('Groq returned 429 (free-tier limit). Stopped, no retry.')
        def nvidia_ok(p, t):
            calls.append('nvidia'); return '{"a": 1}'
        def gemini_never(p, t):
            raise AssertionError('reviewer must never use the writer family')
        self._install(groq_429, nvidia_ok, gemini_never)
        obj, meta = llm.run('hook', 'reply with json please', temperature=0.2)
        self.assertEqual(obj, {'a': 1})
        self.assertEqual(calls, ['groq', 'nvidia'])
        self.assertTrue(llm.FALLBACK_USED[0])
        # role-local: the writer's provider is untouched by the reviewer's failover
        self.assertIsNone(llm.ACTIVE_TEXT_PROVIDER[0])

    def test_writer_still_starts_on_its_own_provider_after_reviewer_failover(self):
        def groq_429(p, t):
            raise llm.Stop('Groq returned 429 (free-tier limit). Stopped, no retry.')
        self._install(groq_429, lambda p, t: '{"a": 1}', lambda p, t: '{"w": 2}')
        llm.run('hook', 'reply with json please')
        obj, meta = llm.run('script', 'reply with json please')
        self.assertEqual(obj, {'w': 2})   # came from gemini, the writer's own provider
        self.assertEqual(meta['provider'], 'gemini')

    def test_reviewer_stops_when_nvidia_also_refuses(self):
        def refuse(tag):
            def fn(p, t):
                raise llm.Stop(tag + ' returned 429 (free-tier limit). Stopped, no retry.')
            return fn
        self._install(refuse('Groq'), refuse('NVIDIA'), lambda p, t: (_ for _ in ()).throw(AssertionError('gemini must stay unused')))
        with self.assertRaises(llm.Stop):
            llm.run('hook', 'reply with json please')

    def test_writer_failover_still_sets_active_provider(self):
        # existing always-on chain semantics unchanged for writer-side roles
        def gemini_429(p, t):
            raise llm.Stop('Gemini 429: quota exhausted')
        self._install(lambda p, t: (_ for _ in ()).throw(AssertionError('groq unused')), lambda p, t: '{"s": 3}', gemini_429)
        obj, meta = llm.run('script', 'reply with json please')
        self.assertEqual(obj, {'s': 3})
        self.assertEqual(llm.ACTIVE_TEXT_PROVIDER[0], 'nvidia')


class NvidiaJsonModeTests(unittest.TestCase):
    def test_nvidia_body_requests_json_object(self):
        captured = {}
        class Resp:
            def read(self):
                return b'{"choices": [{"message": {"content": "{}"}}]}'
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
        def fake_urlopen(req, timeout=0):
            captured['body'] = json.loads(req.data.decode())
            return Resp()
        with mock.patch.dict(os.environ, {'NVIDIA_API_KEY': 'k'}), \
             mock.patch.object(llm.urllib.request, 'urlopen', fake_urlopen), \
             mock.patch.object(llm.quota_state, 'is_blocked', lambda p: None) if hasattr(llm, 'quota_state') else mock.patch.object(quota_state, 'is_blocked', lambda p: None):
            llm._last.pop('nvidia', None)
            llm._nvidia_call('nvidia/nemotron-3-ultra-550b-a55b', 'reply with json only', 0.5)
        self.assertEqual(captured['body']['response_format'], {'type': 'json_object'})
        self.assertEqual(captured['body']['chat_template_kwargs'], {'enable_thinking': False})

    def test_backup_model_is_the_live_catalog_id(self):
        # the bare 'nvidia/nemotron-3.5-lightning' id 404s on the live endpoint (seen 2026-12-05)
        self.assertEqual(llm.NVIDIA_BACKUP_MODEL, 'nvidia/nemotron-3.5-lightning-30b-a3b')


class ComposeFallbackGateTests(unittest.TestCase):
    # The writer-failure fallback composes from the admitted ledger; the composed script must
    # pass the same composed-path gates official-fact reels already face.
    def test_composed_script_from_claim_from_quote_ledger_passes_script_gates(self):
        import fact_composer, viral_rules
        # Real claim texts from the 2026-12-05 jupiter private run's deterministic claim-from-quote ledger
        claims = [
            {'id': 'c1', 'text': 'The rings of Jupiter are a system of faint planetary rings.',
             'sources': [{'publisher': 'A', 'url': 'https://a.example/1', 'quote': 'The rings of Jupiter are a system of faint planetary rings.'},
                         {'publisher': 'B', 'url': 'https://b.example/2', 'quote': 'The rings of Jupiter are a system of faint planetary rings.'}]},
            {'id': 'c2', 'text': 'The main ring was discovered in 1979 by the Voyager 1 space probe.',
             'sources': [{'publisher': 'A', 'url': 'https://a.example/1', 'quote': 'The main ring was discovered in 1979 by the Voyager 1 space probe.'},
                         {'publisher': 'B', 'url': 'https://b.example/2', 'quote': 'The main ring was discovered in 1979 by the Voyager 1 space probe.'}]},
            {'id': 'c3', 'text': 'The Jovian ring system is faint and consists mainly of dust.',
             'sources': [{'publisher': 'A', 'url': 'https://a.example/1', 'quote': 'The Jovian ring system is faint and consists mainly of dust.'},
                         {'publisher': 'B', 'url': 'https://b.example/2', 'quote': 'The Jovian ring system is faint and consists mainly of dust.'}]},
        ]
        research = {'topic': 'Jupiter has a faint ring system made of dust', 'claims': claims}
        script = fact_composer.compose(research)
        self.assertEqual(viral_rules.script_errors(script['lines']), [])
        for line in script['lines'][:-1]:
            if line['role'] in ('body', 'hook'):
                self.assertTrue(line['claims'], 'cited line lost its claim ids')
        self.assertEqual(script['lines'][-1]['claims'], [])   # fixed sign-off stays uncited


if __name__ == '__main__':
    unittest.main()
