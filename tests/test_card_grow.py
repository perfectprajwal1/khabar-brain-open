import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import card_grow
import card_spec


class UnknownTemplateHelper(unittest.TestCase):
    def test_single_unknown_template(self):
        self.assertEqual(card_spec.unknown_template_error(["card template 'timeline' not allowed"]), 'timeline')

    def test_mixed_errors_not_a_gap(self):
        self.assertIsNone(card_spec.unknown_template_error(["card template 'x' not allowed", 'card title must be 2 to 6 words']))

    def test_no_errors(self):
        self.assertIsNone(card_spec.unknown_template_error([]))


class SearchFilter(unittest.TestCase):
    def test_license_allowlist(self):
        fake = {'items': [
            {'full_name': 'a/nolicense', 'html_url': 'https://github.com/a/nolicense', 'license': None, 'stargazers_count': 900, 'description': 'x'},
            {'full_name': 'b/mit', 'html_url': 'https://github.com/b/mit', 'license': {'spdx_id': 'MIT'}, 'stargazers_count': 100, 'description': 'y'},
            {'full_name': 'c/gpl', 'html_url': 'https://github.com/c/gpl', 'license': {'spdx_id': 'GPL-3.0'}, 'stargazers_count': 500, 'description': 'z'},
            {'full_name': 'd/apache', 'html_url': 'https://github.com/d/apache', 'license': {'spdx_id': 'Apache-2.0'}, 'stargazers_count': 50, 'description': 'w'},
        ]}
        with patch.object(card_grow, 'gh', return_value=fake):
            out = card_grow.search_candidates('card design', 'tok')
        self.assertEqual([c['full_name'] for c in out], ['b/mit', 'd/apache'])


def good_draft():
    return {
        'name': 'timeline',
        'reason': 'the story is a sequence of dated events',
        'sources': [{'url': 'https://github.com/b/mit', 'license': 'mit'}],
        'validator_py': """def validate_timeline(spec, E, ctx):
    events = spec.get('events', [])
    if not (2 <= len(events) <= 5):
        E.append('timeline needs 2 to 5 events')
    nums = ctx['nums']
    ctext = {c['id']: c['text'] for c in ctx['claims']}
    for ev in events:
        cl = ev.get('claims', [])
        bad = [c for c in cl if c not in ctext]
        if bad:
            E.append('timeline event cites unknown claim ids %s' % bad)
        allowed = set().union(*[nums(ctext[c]) for c in cl if c in ctext]) if cl else set()
        extra = nums(ev.get('label', '')) - allowed
        if extra:
            E.append('timeline event has number(s) %s not in the cited claims' % sorted(extra))
""",
        'visual_py': "def visual_timeline(spec):\n    return {'events': [{k: e.get(k, '') for k in ('label', 'sub')} for e in spec.get('events', [])]}",
        'renderer_js': "if(T=='timeline'){(P.events||[]).slice(0,5).forEach((e,k)=>h(`<div class=\"pill pop dark\" style=\"--d:${t1+k*.14}s;top:${330+k*130}px\"><span style=\"font-size:44px\">${e.label||''}</span></div>`));}",
        'sample_spec': {'template': 'timeline', 'title': 'Thirty [[years]] asleep', 'tag_icon': 'snowflake',
                        'events': [{'label': 'frozen 30 years', 'sub': 'then alive', 'claims': ['c1']},
                                   {'label': 'space 10 days', 'sub': 'no water', 'claims': ['c2']}]},
        '_claims': [{'id': 'c1', 'text': 'It survived 30 years frozen.'}, {'id': 'c2', 'text': 'It survived 10 days in open space.'}],
    }


class DraftReview(unittest.TestCase):
    cands = [{'full_name': 'b/mit', 'url': 'https://github.com/b/mit', 'license': 'mit', 'stars': 1, 'description': ''}]

    def test_good_draft_passes(self):
        self.assertEqual(card_grow.check_draft(good_draft(), self.cands), [])

    def test_existing_name_rejected(self):
        d = good_draft(); d['name'] = 'gauge'
        self.assertTrue(card_grow.check_draft(d, self.cands))

    def test_source_outside_candidates_rejected(self):
        d = good_draft(); d['sources'] = [{'url': 'https://github.com/evil/repo', 'license': 'mit'}]
        self.assertTrue(card_grow.check_draft(d, self.cands))

    def test_banned_python_rejected(self):
        d = good_draft(); d['validator_py'] += "\nimport os\n"
        self.assertTrue(card_grow.check_draft(d, self.cands))

    def test_broken_python_rejected(self):
        d = good_draft(); d['validator_py'] = 'def validate_timeline(spec, E, ctx):\n  return ('
        self.assertTrue(card_grow.check_draft(d, self.cands))

    def test_banned_js_rejected(self):
        d = good_draft(); d['renderer_js'] += "fetch('https://x')"
        self.assertTrue(card_grow.check_draft(d, self.cands))

    def test_wrong_sample_template_rejected(self):
        d = good_draft(); d['sample_spec'] = dict(d['sample_spec'], template='beats')
        self.assertTrue(card_grow.check_draft(d, self.cands))


class ApplyTemplate(unittest.TestCase):
    def _mini_repo(self, root):
        os.makedirs(os.path.join(root, 'validator'))
        os.makedirs(os.path.join(root, 'assets', 'demo'))
        os.makedirs(os.path.join(root, 'tests'))
        spec_src = open(os.path.join(Path(__file__).resolve().parent.parent, 'validator', 'card_spec.py')).read()
        open(os.path.join(root, 'validator', 'card_spec.py'), 'w').write(spec_src)
        open(os.path.join(root, 'assets', 'demo', 'cards.html'), 'w').write(
            "<script>\n// CARD-GROW-RENDERERS: card_grow.py inserts reviewed template renderers above this line\nif(T=='ice_float'){}\n</script>")

    def test_inserts_into_marked_regions(self):
        with tempfile.TemporaryDirectory() as root:
            self._mini_repo(root)
            paths = card_grow.apply_template(root, good_draft())
            s = open(os.path.join(root, 'validator', 'card_spec.py')).read()
            self.assertIn("TEMPLATES.add('timeline')", s)
            self.assertIn("EXTRA_VALIDATORS['timeline'] = (validate_timeline,)", s)
            self.assertIn("EXTRA_VISUALS['timeline'] = visual_timeline", s)
            h = open(os.path.join(root, 'assets', 'demo', 'cards.html')).read()
            self.assertIn("if(T=='timeline'){", h)
            self.assertTrue(any(p.endswith('test_card_grow_timeline.py') for p in paths))
            # the inserted validator actually runs through validate_spec
            sys.path.insert(0, os.path.join(root, 'validator'))
            try:
                for m in list(sys.modules):
                    if m == 'card_spec':
                        del sys.modules[m]
                import card_spec as grown
                errs, _ = grown.validate_spec(good_draft()['sample_spec'], good_draft()['_claims'])
                self.assertEqual(errs, [])
                bad = dict(good_draft()['sample_spec'])
                bad['events'] = [{'label': 'frozen 99 years', 'sub': 'x', 'claims': ['c1']}] * 2
                errs, _ = grown.validate_spec(bad, good_draft()['_claims'])
                self.assertTrue(any('99' in e for e in errs))
            finally:
                sys.modules.pop('card_spec', None)
                sys.path.remove(os.path.join(root, 'validator'))
                import card_spec  # restore the real module for later tests


if __name__ == '__main__':
    unittest.main()
