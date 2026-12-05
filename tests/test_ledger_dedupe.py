"""Ledger-time dedupe of identical claim spans (GLM audit option 4, 2026-12-05).

Live failures this fixes: earth-core (run 47438829523, claims c1 and c3 built as the same
verbatim span), t-rex and vampire-squid at refill admission - all rejected 'Duplicate fact'.
The builders emitted the same sentence for two pack claims; the validator then rejected the
ledger. The fix dedupes at build time on the SAME normalized key validate_ledger uses, in both
deterministic builders (quote_first.build_ledger and claim_from_quote.build_ledger).
validate_ledger's duplicate check itself is unchanged - no gate loosened - and the 2-8 claim
minimum is still enforced AFTER dedupe, so a fact whose claims collapse below 2 still dies.
Pages are padded past check_fact's 500-char real-text floor with neutral filler."""
import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_reserve, claim_from_quote, quote_first

FIX = json.loads((ROOT / 'tests' / 'fixtures_reserve_write_checks.json').read_text())
PAD = ('Science reporting collected for verification. This paragraph holds source text quoted '
       'verbatim for the claim checks and is long enough to count as a fetched page. ') * 3

# check_fact only trusts whitelisted sources; use two real ones like the live fixtures.
A = 'https://en.wikipedia.org/wiki/Inner_core'
B = 'https://www.nature.com/articles/core-structure'

SHARED = 'the inner core spins faster than the rest of the planet'
OTHER = 'seismic waves bend and slow as they cross the deep layers'
QA = 'Studies show ' + SHARED + ' each year.'
QB = 'Measurements find ' + SHARED + ' overall.'
OA = 'Scientists watch ' + OTHER + ' daily.'
OB = 'Researchers map ' + OTHER + ' yearly.'


def mk_claim(cid, quote_a, quote_b):
    return {'id': cid, 'sources': [
        {'org': 'Wiki', 'url': A, 'quotes': [quote_a]},
        {'org': 'Nature', 'url': B, 'quotes': [quote_b]}]}


def pg(url, *quotes):
    return {'url': url, 'status': 'ok', 'text': PAD + ' '.join(quotes) + PAD}


class QuoteFirstDedupeTests(unittest.TestCase):
    def test_identical_picked_sentence_emitted_once(self):
        # The live earth-core shape: two pack claims carry the SAME source sentences, so the
        # builder picks the identical claim text twice and validate_ledger used to reject it.
        fact = {'topic': 'inner core', 'claims': [
            mk_claim('c1', QA, QB), mk_claim('c2', OA, OB), mk_claim('c3', QA, QB)]}
        det, note = quote_first.build_ledger(fact, [])
        self.assertEqual(note, 'ok')
        texts = [c['text'] for c in det['claims']]
        self.assertEqual(len(texts), 2, texts)
        self.assertEqual(len(set(texts)), 2, texts)

    def test_dedupe_below_two_claims_drops_the_fact(self):
        # Both pack claims pick the same sentence: after dedupe only 1 remains, and the
        # 2-8 minimum still applies AFTER dedupe, so the fact is dropped, not padded.
        fact = {'topic': 'inner core', 'claims': [mk_claim('c1', QA, QB), mk_claim('c2', QA, QB)]}
        det, note = quote_first.build_ledger(fact, [])
        self.assertIsNone(det)
        self.assertEqual(note, 'thin')


class ClaimFromQuoteDedupeTests(unittest.TestCase):
    def test_case_variants_of_one_span_emitted_once(self):
        # Old code deduped the raw span only, so case variants of one span both survived the
        # build and the validator rejected the ledger as 'Duplicate fact'.
        span_up = 'the Inner core spins faster than the rest of the planet'
        span_lo = 'the inner core spins faster than the rest of the planet'
        span_ot = 'seismic waves bend and slow as they cross the deep layers'
        fact = {'topic': 'inner core', 'claims': [
            mk_claim('c1', 'New data show ' + span_up + ' this year.',
                     'The survey finds ' + span_up + ' overall.'),
            mk_claim('c2', 'Fresh readings show ' + span_lo + ' clearly.',
                     'Independent work finds ' + span_lo + ' too.'),
            mk_claim('c3', 'Scientists now watch ' + span_ot + ' during every survey of the deep interior.',
                     'Independent teams confirm ' + span_ot + ', calling it the clearest window downward.')]} 
        a_quotes = [c['sources'][0]['quotes'][0] for c in fact['claims']]
        b_quotes = [c['sources'][1]['quotes'][0] for c in fact['claims']]
        det = claim_from_quote.build_ledger(fact, [pg(A, *a_quotes), pg(B, *b_quotes)])
        self.assertIsNotNone(det)
        texts = [c['text'] for c in det['claims']]
        keys = {t.lower().strip(' .') for t in texts}
        self.assertEqual(len(texts), len(keys), texts)
        self.assertEqual(len(texts), 2, texts)


class ValidationGateUnchangedTests(unittest.TestCase):
    def test_validate_still_flags_duplicates(self):
        # The duplicate check in validate_ledger is NOT loosened: hand it a ledger whose
        # claims repeat one span (what the builders used to emit) and it still rejects.
        claim = {'id': 'c1', 'text': QA, 'sources': [
            {'publisher': 'Wiki', 'url': A, 'quote': QA},
            {'publisher': 'Nature', 'url': B, 'quote': QB}]}
        ledger = {'topic': 'inner core', 'claims': [claim, dict(claim, id='c2')]}
        errs = quote_first.validate_ledger(ledger, [pg(A, QA), pg(B, QB)])
        self.assertIn('Duplicate fact', errs)


class RealFixtureAdmissionTests(unittest.TestCase):
    def test_earth_core_now_passes_admission(self):
        # Live 2026-12-05 04:15 run 47438829523: 'Duplicate fact' from c1==c3. After build-time
        # dedupe the same real fact and real fetched quotes produce a clean 2-claim ledger.
        def fake_pages(fact):
            return {u: {'status': 'ok', 'text': PAD + ' '.join(qs) + ' ' + PAD}
                    for u, qs in FIX['earth_pages'].items()}
        self.assertEqual(build_reserve.write_stage_errors(FIX['earth_fact'], fake_pages), [])

    def test_mantis_shrimp_still_rejected_by_disagree(self):
        # The disagree drop is untouched: mantis-shrimp still dies before banking.
        def fake_pages(fact):
            return {u: {'status': 'ok', 'text': PAD + ' '.join(qs) + ' ' + PAD}
                    for u, qs in FIX['mantis_pages'].items()}
        errs = build_reserve.write_stage_errors(FIX['mantis_fact'], fake_pages)
        self.assertTrue(any('disagree' in e for e in errs), errs)


if __name__ == '__main__':
    unittest.main()
