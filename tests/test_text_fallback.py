import io, json, urllib.error
from unittest.mock import patch
import unittest,sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
import llm
from gemini import Stop
class Fallback(unittest.TestCase):
 def setUp(self):
  self.old=(llm.CALL,llm.AUTO_GROQ,os.environ.get('GROQ_API_KEY'));os.environ['GROQ_API_KEY']='mock';llm.AUTO_GROQ=True;llm.FALLBACK_USED[0]=False;llm.ACTIVE_TEXT_PROVIDER[0]=None;llm.LOG.clear();llm.WRITER='gemini';llm.REVIEWER='gemini'
 def tearDown(self):
  llm.CALL,llm.AUTO_GROQ,key=self.old
  if key is None:os.environ.pop('GROQ_API_KEY',None)
  else:os.environ['GROQ_API_KEY']=key
  llm.FALLBACK_USED[0]=False;llm.ACTIVE_TEXT_PROVIDER[0]=None
 def test_known_refusal_same_prompt_and_lock(self):
  calls=[]
  def g(p,t):calls.append(('gemini',p));raise Stop('Gemini HTTP 503')
  def q(p,t):calls.append(('groq',p));return '{}'
  llm.CALL={'gemini':(g,lambda:'g'),'groq':(q,lambda:'q')}
  llm.run('script','fixed prompt');llm.run('humanizer','next prompt')
  self.assertEqual(calls,[('gemini','fixed prompt'),('groq','fixed prompt'),('groq','next prompt')])
 def test_timeout_authorised_fallback_same_prompt(self):
  calls=[]
  def g(p,t):calls.append(('g',p));raise Stop('request failed (TimeoutError)')
  def q(p,t):calls.append(('q',p));return '{}'
  llm.CALL={'gemini':(g,lambda:'g'),'groq':(q,lambda:'q')}
  llm.run('script','exact prompt')
  self.assertEqual(calls,[('g','exact prompt'),('q','exact prompt')]);self.assertTrue(llm.LOG[0]['unknown_outcome'])
 def test_other_unknown_never_falls_back(self):
  def g(p,t):raise Stop('request failed (ConnectionResetError)')
  llm.CALL={'gemini':(g,lambda:'g'),'groq':(lambda p,t:self.fail('fallback'),lambda:'q')}
  with self.assertRaises(Stop):llm.run('script','x')
 def test_fallback_failure_not_retried(self):
  calls=[]
  def g(p,t):raise Stop('Gemini HTTP 429')
  def q(p,t):calls.append('q');raise Stop('Groq HTTP 429')
  llm.CALL={'gemini':(g,lambda:'g'),'groq':(q,lambda:'q')}
  with self.assertRaises(Stop):llm.run('script','x')
  self.assertEqual(calls,['q'])
if __name__=='__main__':unittest.main()


class NvidiaChainTest(unittest.TestCase):
    """pk 2026-11-26: text chain Gemini -> NVIDIA Nemotron -> Groq on definite refusals."""

    def setUp(self):
        llm.FALLBACK_USED[0] = False
        llm.ACTIVE_TEXT_PROVIDER[0] = None
        llm.LOG.clear()
        os.environ['NVIDIA_API_KEY'] = 'nvmock'
        os.environ['GROQ_API_KEY'] = 'mock'
        os.environ.pop('KB_REQUEST_STATE_DIR', None)
        self.w, self.r, self.ag = llm.WRITER, llm.REVIEWER, llm.AUTO_GROQ
        llm.WRITER = 'gemini'
        llm.AUTO_GROQ = True

    def tearDown(self):
        llm.WRITER, llm.REVIEWER, llm.AUTO_GROQ = self.w, self.r, self.ag

    def test_two_hop_chain_order_and_single_attempts(self):
        calls = []
        def g(p, t):
            calls.append('gemini'); raise Stop('HTTP 429')
        def n(p, t):
            calls.append('nvidia:' + p); raise Stop('NVIDIA returned 429 (free-tier limit). Stopped, no retry.')
        def q(p, t):
            calls.append('groq:' + p); return '{"ok":true}'
        old = llm.CALL
        llm.CALL = {'gemini': (g, lambda: 'g'), 'nvidia': (n, lambda: 'n'), 'groq': (q, lambda: 'q')}
        try:
            obj, info = llm.run('script', 'fixed prompt')
        finally:
            llm.CALL = old
        self.assertEqual(calls, ['gemini', 'nvidia:fixed prompt', 'groq:fixed prompt'])
        self.assertEqual(info['provider'], 'groq')
        self.assertEqual(llm.ACTIVE_TEXT_PROVIDER[0], 'groq')
        self.assertTrue(llm.FALLBACK_USED[0])

    def test_nvidia_skipped_without_key(self):
        calls = []
        os.environ.pop('NVIDIA_API_KEY')
        def g(p, t):
            calls.append('gemini'); raise Stop('HTTP 503')
        def n(p, t):
            calls.append('nvidia'); return '{"ok":true}'
        def q(p, t):
            calls.append('groq'); return '{"ok":true}'
        old = llm.CALL
        llm.CALL = {'gemini': (g, lambda: 'g'), 'nvidia': (n, lambda: 'n'), 'groq': (q, lambda: 'q')}
        try:
            obj, info = llm.run('script', 'fixed prompt')
        finally:
            llm.CALL = old
        self.assertEqual(calls, ['gemini', 'groq'])
        self.assertEqual(info['provider'], 'groq')

    def test_nvidia_success_middle_hop(self):
        calls = []
        def g(p, t):
            calls.append('gemini'); raise Stop('HTTP 429')
        def n(p, t):
            calls.append('nvidia'); return '{"ok":true}'
        def q(p, t):
            calls.append('groq'); return '{"ok":true}'
        old = llm.CALL
        llm.CALL = {'gemini': (g, lambda: 'g'), 'nvidia': (n, lambda: 'n'), 'groq': (q, lambda: 'q')}
        try:
            obj, info = llm.run('script', 'fixed prompt')
            obj2, info2 = llm.run('script', 'next prompt')
        finally:
            llm.CALL = old
        self.assertEqual(info['provider'], 'nvidia')
        self.assertEqual(calls, ['gemini', 'nvidia', 'nvidia'])

    def test_nvidia_timeout_advances_chain(self):
        calls = []
        def g(p, t):
            calls.append('gemini'); raise Stop('HTTP 429')
        def n(p, t):
            calls.append('nvidia'); raise Stop('NVIDIA request failed (TimeoutError). Stopped, no retry.')
        def q(p, t):
            calls.append('groq'); return '{"ok":true}'
        old = llm.CALL
        llm.CALL = {'gemini': (g, lambda: 'g'), 'nvidia': (n, lambda: 'n'), 'groq': (q, lambda: 'q')}
        try:
            obj, info = llm.run('script', 'fixed prompt')
        finally:
            llm.CALL = old
        self.assertEqual(calls, ['gemini', 'nvidia', 'groq'])
        self.assertEqual(info['provider'], 'groq')


class NvidiaRequestTest(unittest.TestCase):
    def setUp(self):
        os.environ['NVIDIA_API_KEY'] = 'nvmock'
        llm._last.pop('nvidia', None)

    def test_request_shape_and_parse(self):
        seen = {}
        class R:
            def read(self):
                return json.dumps({'choices': [{'message': {'content': '{"a":1}'}}]}).encode()
            def __enter__(self): return self
            def __exit__(self, *a): return False
        def fake_urlopen(req, timeout=0):
            seen['url'] = req.full_url
            seen['auth'] = req.headers.get('Authorization')
            seen['body'] = json.loads(req.data.decode())
            return R()
        with patch('urllib.request.urlopen', fake_urlopen):
            out = llm._nvidia('hello', 0.2)
        self.assertEqual(out, '{"a":1}')
        self.assertEqual(seen['url'], 'https://integrate.api.nvidia.com/v1/chat/completions')
        self.assertEqual(seen['auth'], 'Bearer nvmock')
        self.assertEqual(seen['body']['model'], llm.NVIDIA_MODEL)

    def test_null_text_stops(self):
        class R:
            def read(self):
                return json.dumps({'choices': [{'message': {'content': None}}]}).encode()
            def __enter__(self): return self
            def __exit__(self, *a): return False
        with patch('urllib.request.urlopen', lambda req, timeout=0: R()):
            with self.assertRaises(Stop) as ctx:
                llm._nvidia('x', 0.2)
        self.assertIn('null text', str(ctx.exception))

    def test_429_stop_message(self):
        def fake_urlopen(req, timeout=0):
            raise urllib.error.HTTPError(req.full_url, 429, 'rate limited', {}, io.BytesIO(b'{"error":"rate limit"}'))
        with patch('urllib.request.urlopen', fake_urlopen):
            with self.assertRaises(Stop) as ctx:
                llm._nvidia('x', 0.2)
        self.assertIn('429', str(ctx.exception))


class FallbackRepairTest(unittest.TestCase):
    """pk 2026-11-26 steering 'our strict checker fixes it': bad JSON from a fallback provider
    gets the same single bounded repair as the primary; a second bad answer still stops."""

    def setUp(self):
        llm.FALLBACK_USED[0] = False
        llm.ACTIVE_TEXT_PROVIDER[0] = None
        llm.LOG.clear()
        os.environ['NVIDIA_API_KEY'] = 'nvmock'
        os.environ['GROQ_API_KEY'] = 'mock'
        os.environ.pop('KB_REQUEST_STATE_DIR', None)
        self.w, self.r, self.ag = llm.WRITER, llm.REVIEWER, llm.AUTO_GROQ
        llm.WRITER = 'gemini'
        llm.AUTO_GROQ = True

    def tearDown(self):
        llm.WRITER, llm.REVIEWER, llm.AUTO_GROQ = self.w, self.r, self.ag

    def test_bad_json_from_fallback_gets_one_repair(self):
        calls = []
        def g(p, t):
            raise Stop('HTTP 429')
        def n(p, t):
            calls.append(p)
            if len(calls) == 1:
                return 'not json at all'
            return '{"ok": true}'
        old = llm.CALL
        llm.CALL = {'gemini': (g, lambda: 'g'), 'nvidia': (n, lambda: 'n'), 'groq': (lambda p, t: self.fail('no groq'), lambda: 'q')}
        try:
            obj, info = llm.run('humanizer', 'fix my lines')
        finally:
            llm.CALL = old
        self.assertEqual(obj, {'ok': True})
        self.assertEqual(len(calls), 2)  # role attempt + exactly one repair, both on nvidia
        self.assertIn('fix my lines', calls[0])
        self.assertIn('corrected JSON', calls[1])
        self.assertTrue(llm.FALLBACK_USED[0])
        self.assertEqual(info['provider'], 'nvidia')
        self.assertTrue(llm.LOG[-1]['json_repaired'])

    def test_second_bad_answer_still_stops(self):
        def g(p, t):
            raise Stop('HTTP 429')
        def n(p, t):
            return 'still not json'
        old = llm.CALL
        llm.CALL = {'gemini': (g, lambda: 'g'), 'nvidia': (n, lambda: 'n'), 'groq': (lambda p, t: self.fail('no groq'), lambda: 'q')}
        try:
            with self.assertRaises(Stop):
                llm.run('humanizer', 'x')
        finally:
            llm.CALL = old

    def test_parse_tolerates_trailing_text(self):
        self.assertEqual(llm._parse('reasoning text {"a": 1} trailing note'), {'a': 1})
        self.assertEqual(llm._parse('prefix [1, 2] suffix'), [1, 2])


class ChainAlwaysOnTest(unittest.TestCase):
    """pk 2026-12-04: the approved Gemini -> NVIDIA ultra -> lightning -> Groq chain is the default on
    every text path (reserve refill died on a Gemini 503 'no fallback'). Advances on 429/5xx, timeout,
    or empty output; one attempt per provider; never backward."""

    def setUp(self):
        self.old = (llm.CALL, llm.AUTO_GROQ)
        llm.AUTO_GROQ = True
        llm.FALLBACK_USED[0] = False
        llm.ACTIVE_TEXT_PROVIDER[0] = None
        llm.LOG.clear()
        os.environ['NVIDIA_API_KEY'] = 'nvmock'
        os.environ['GROQ_API_KEY'] = 'mock'
        os.environ.pop('KB_REQUEST_STATE_DIR', None)
        self.w = llm.WRITER
        llm.WRITER = 'gemini'

    def tearDown(self):
        llm.CALL, llm.AUTO_GROQ = self.old
        llm.WRITER = self.w
        llm.FALLBACK_USED[0] = False
        llm.ACTIVE_TEXT_PROVIDER[0] = None

    def test_default_is_on(self):
        import importlib, subprocess
        out = subprocess.run([sys.executable, '-c',
                              "import sys;sys.path.insert(0,'scripts');import llm;print(llm.AUTO_GROQ)"],
                             capture_output=True, text=True, cwd=str(Path(__file__).resolve().parent.parent))
        self.assertEqual(out.stdout.strip(), 'True')

    def test_empty_output_advances(self):
        calls = []
        def g(p, t): calls.append('gemini'); raise Stop('Gemini returned no text: {}')
        def q(p, t): calls.append('groq'); return '{}'
        llm.CALL = {'gemini': (g, lambda: 'g'), 'groq': (q, lambda: 'q')}
        obj, meta = llm.run('script', 'prompt')
        self.assertEqual(calls, ['gemini', 'groq'])
        self.assertEqual(meta['provider'], 'groq')
        self.assertTrue(llm.LOG[0]['empty_output'])
        self.assertTrue(llm.LOG[0]['fallback_eligible'])

    def test_full_chain_gemini_nvidia_groq(self):
        calls = []
        def g(p, t): calls.append('gemini'); raise Stop('Gemini HTTP 503. Outcome not allowlisted; no fallback or retry.')
        def n(p, t): calls.append('nvidia'); raise Stop('NVIDIA HTTP 503. Stopped, no retry.')
        def q(p, t): calls.append('groq'); return '{"ok":1}'
        llm.CALL = {'gemini': (g, lambda: 'g'), 'nvidia': (n, lambda: 'n'), 'groq': (q, lambda: 'q')}
        obj, meta = llm.run('research', 'prompt')
        self.assertEqual(calls, ['gemini', 'nvidia', 'groq'])
        self.assertEqual(meta['provider'], 'groq')

    def test_all_fail_stops_and_reports(self):
        def fail(msg):
            def f(p, t): raise Stop(msg)
            return f
        llm.CALL = {'gemini': (fail('Gemini HTTP 503'), lambda: 'g'),
                    'nvidia': (fail('NVIDIA HTTP 503. Stopped, no retry.'), lambda: 'n'),
                    'groq': (fail('Groq HTTP 503. Stopped, no retry. '), lambda: 'q')}
        with self.assertRaises(Stop) as ctx:
            llm.run('script', 'prompt')
        self.assertIn('Groq HTTP 503', str(ctx.exception))

    def test_nvidia_backup_model_tried_once(self):
        seen = []
        def fake_call(model, prompt, temperature):
            seen.append(model)
            if model == llm.NVIDIA_MODEL:
                raise Stop('NVIDIA HTTP 503. Stopped, no retry.')
            return '{"ok":1}'
        old = llm._nvidia_call
        llm._nvidia_call = fake_call
        try:
            out = llm._nvidia('x', 0.2)
        finally:
            llm._nvidia_call = old
        self.assertEqual(seen, [llm.NVIDIA_MODEL, llm.NVIDIA_BACKUP_MODEL])
        self.assertEqual(out, '{"ok":1}')

    def test_nvidia_backup_not_tried_on_unknown(self):
        seen = []
        def fake_call(model, prompt, temperature):
            seen.append(model)
            raise Stop('NVIDIA request failed (ConnectionResetError). Stopped, no retry.')
        old = llm._nvidia_call
        llm._nvidia_call = fake_call
        try:
            with self.assertRaises(Stop):
                llm._nvidia('x', 0.2)
        finally:
            llm._nvidia_call = old
        self.assertEqual(seen, [llm.NVIDIA_MODEL])
