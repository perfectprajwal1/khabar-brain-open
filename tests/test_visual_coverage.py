import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from visual_coverage_gate import review

class VisualCoverageTests(unittest.TestCase):
    def test_octopus_cannot_use_planet_fallback(self):
        self.assertFalse(review({'topic': 'Octopus', 'scenes': [{'id': 's0', 'kind': 'icon'}]})['ok'])

    def test_thunder_diagram_not_generic(self):
        self.assertFalse(review({'topic': 'Octopus', 'scenes': [{'id': 's0', 'kind': 'hook'}]})['ok'])
        self.assertTrue(review({'topic': 'Thunder and lightning', 'scenes': [{'id': 's0', 'kind': 'hook'}]})['ok'])

    def test_explicit_asset_or_typography(self):
        for scene in [{'kind': 'icon', 'svg_markup': '<svg/>'}, {'kind': 'icon', 'icon_key': 'heart'}, {'kind': 'icon', 'typography': {'text': 'Three hearts'}}]:
            self.assertTrue(review({'icons': {'heart': {}}, 'scenes': [scene]})['ok'])

    def test_unknown_or_empty_refuses(self):
        self.assertFalse(review({'scenes': []})['ok'])
        self.assertFalse(review({'scenes': [{'kind': 'unknown'}]})['ok'])
        self.assertFalse(review({'scenes': [{'kind': 'icon', 'icon_key': 'missing'}]})['ok'])
