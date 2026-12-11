import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'validator'))

import fact_composer
import frozen_lines_ne as fz
import nepali_repair
import talking_pass_ne as tp
import viral_rules


class FrozenMapTests(unittest.TestCase):
    def test_every_library_line_and_the_ends_are_frozen(self):
        for english in (viral_rules.REHOOK, viral_rules.SIGNOFF) + fact_composer.FIXED_LIBRARY:
            assert fz.frozen_ne(english), 'no frozen Nepali for %r' % english

    def test_the_dropped_line_is_gone_from_both_sides(self):
        dropped = 'That detail is worth a pause.'
        assert dropped not in fact_composer.FIXED_LIBRARY
        assert fz.frozen_ne(dropped) is None

    def test_no_two_english_lines_share_a_nepali_value(self):
        values = list(fz.FROZEN.values())
        assert len(values) == len(set(values))

    def test_a_typographic_apostrophe_still_matches(self):
        curly = viral_rules.REHOOK.replace("'", '\u2019')
        assert fz.frozen_ne(curly) == fz.FROZEN[viral_rules.REHOOK]


class ApplyTests(unittest.TestCase):
    def en(self, texts):
        return [{'n': i + 1, 'text': t, 'claims': []} for i, t in enumerate(texts)]

    def ne(self, texts):
        return [{'n': i + 1, 'text': t, 'claims': []} for i, t in enumerate(texts)]

    def test_the_rehook_is_frozen_wherever_it_lands(self):
        # the same English key on line 2 of one reel and line 4 of another
        for position in (1, 3):
            texts = ['hook', 'a claim', 'another claim', 'a third claim', 'close']
            texts[position] = viral_rules.REHOOK
            en, ne = self.en(texts), self.ne(['हुक', 'दाबी', 'अर्को दाबी', 'तेस्रो दाबी', 'अन्त्य'])
            out, frozen = fz.apply(en, ne)
            assert out[position]['text'] == fz.FROZEN[viral_rules.REHOOK]
            assert frozen == [position + 1]
            for i in range(5):
                if i != position:
                    assert out[i]['text'] == ne[i]['text'], i

    def test_a_translated_fixed_line_is_replaced_not_kept(self):
        # GLM's drift: the re-hook came back as the strange-part line. The key wins.
        en = self.en(['hook', viral_rules.REHOOK, 'close'])
        ne = self.ne(['हुक', fz.FROZEN['And that is the strange part.'], 'अन्त्य'])
        out, frozen = fz.apply(en, ne)
        assert out[1]['text'] == fz.FROZEN[viral_rules.REHOOK]
        assert frozen == [2]

    def test_nothing_frozen_means_nothing_changed(self):
        en = self.en(['hook', 'a claim', 'close'])
        ne = self.ne(['हुक', 'दाबी', 'अन्त्य'])
        out, frozen = fz.apply(en, ne)
        assert [l['text'] for l in out] == ['हुक', 'दाबी', 'अन्त्य'] and frozen == []


class SloganExemptionTests(unittest.TestCase):
    """The parent's check: a Nepali reel that closes on the frozen sign-off must not log a slogan hit."""

    SCRIPT = ['के समुद्रभित्र पनि ताल हुन्छन्?',
              'हो, समुद्रको भित्री भागमा नुनिलो पानीको ताल हुन्छ।',
              'त्यो पानी यति नुनिलो हुन्छ कि माछा बाँच्न सक्दैनन्।',
              'तर कथा यहीँ सकिँदैन।',
              fz.SIGNOFF_NE]

    def test_the_frozen_signoff_really_is_slogan_shaped(self):
        # guards the test below: if this stopped matching, the exemption would be untested
        assert tp.SLOGAN.search(fz.SIGNOFF_NE)

    def test_a_nepali_reel_closing_on_the_frozen_signoff_has_no_slogan_hit(self):
        lines = [{'n': i + 1, 'text': t} for i, t in enumerate(self.SCRIPT)]
        assert 'slogan after the close' not in tp.retry_hits(lines)

    def test_the_english_signoff_is_still_exempt(self):
        lines = [{'n': 1, 'text': 'A hook?'}, {'n': 2, 'text': viral_rules.SIGNOFF}]
        assert 'slogan after the close' not in tp.retry_hits(lines)

    def test_a_real_slogan_after_the_close_still_fires(self):
        lines = [{'n': 1, 'text': 'A hook?'}, {'n': 2, 'text': 'हामीलाई फलो गर्नुहोस्।'}]
        assert 'slogan after the close' in tp.retry_hits(lines)

    def test_the_frozen_lines_clear_the_blocking_register_list(self):
        for text in fz.NE_VALUES:
            assert tp.blocking_hits(text, keep_digits=True) == [], text


class RepairProtectionTests(unittest.TestCase):
    def test_a_frozen_line_is_never_repaired(self):
        # a deliberately dirty frozen line: the repair would split it if it were not protected
        long = 'यो एक धेरै लामो वाक्य हो जसले एकै सासमा भन्न नसकिने गरी धेरै शब्दहरू राख्छ र त्यसपछि अझै थप्छ'
        lines = [{'n': 1, 'text': 'हुक?'}, {'n': 2, 'text': long}]
        out, rep = nepali_repair.repair_lines(lines, keep_digits=True, protect=[2])
        assert out[1]['text'] == long
        assert rep['changed'] == 0 and rep['protected'] == ['2']
        # and without the protection the same line is rewritten, so the test is not vacuous
        out2, rep2 = nepali_repair.repair_lines(lines, keep_digits=True)
        assert out2[1]['text'] != long


if __name__ == '__main__':
    unittest.main()
