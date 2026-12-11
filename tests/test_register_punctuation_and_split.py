import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import nepali_repair as nr
import talking_pass_ne as tp

# the exact lines that stopped the trap-jaw build (run 48709458730, attempt 1, nepali-repair.json)
LINE2 = ('यिनको मुख भित्रैबाट लक हुन्छ, अनि भित्रका साना रौँमा केही छुने बित्तिकै शिकार समात्न वा अरू '
         'चिजमा ह्वात्तै बन्द भइहाल्छ।')
LINE4 = ('ट्रयाप-ज कमिला ओडोन्टोमाकस प्रजातिका हुन्, यिनीहरूको मुख्य पहिचान नै ठूला बङ्गारा वा मुख हुन्।')
LINE6 = ('ट्रयाप-ज कमिला धेरैजसो मासु खान्छन्, तर यिनीहरू फूलको रस, किराको मह र पाकेको फल पनि खान्छन्।')


class NameHyphenTests(unittest.TestCase):
    def test_a_hyphen_inside_a_name_is_not_punctuation(self):
        # ट्रयाप-ज is a name the voice says out loud; flagging it blocked every ant reel
        self.assertNotIn('punctuation that never reaches the voice', tp.blocking_hits(LINE4, keep_digits=True))
        self.assertNotIn('punctuation that never reaches the voice', tp.blocking_hits('टी-रेक्स जस्तै नाम', True))

    def test_a_dash_between_words_is_still_punctuation(self):
        for text in ('कमिला - मुख', 'मुख—बङ्गारा', '-मुख हुन्छ', 'मुख- हुन्छ'):
            self.assertIn('punctuation that never reaches the voice', tp.blocking_hits(text, keep_digits=True), text)


class LongSentenceSplitTests(unittest.TestCase):
    def test_the_line_that_blocked_the_build_repairs_clean(self):
        for text in (LINE2, LINE4, LINE6):
            fixed, before, after, rounds = nr.repair_line(text, keep_digits=True)
            self.assertEqual(after, [], '%s -> %s' % (text[:20], fixed))
            self.assertGreater(rounds, 0)


if __name__ == '__main__':
    unittest.main()
