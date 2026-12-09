"""Refill admission reuses the production write-stage checks (main 2026-12-05).
Offline reproduction of the 4:15 AM chain dry-fire: both banked facts died at the write
stage - mantis-shrimp at quote-first (sources disagree), earth-core at the ledger's
duplicate-claim check. Fixtures are the real facts and real fetched quotes from those runs.
Pages are padded past check_fact's 500-char real-text floor with neutral filler."""
import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_reserve

FIX = json.loads((ROOT / 'tests' / 'fixtures_reserve_write_checks.json').read_text())
PAD = ('Science reporting collected for verification. This paragraph holds source text quoted '
       'verbatim for the claim checks and is long enough to count as a fetched page. ')


def fake_pages(quotes_by_url):
    def fetch_pages(fact):
        return {u: {'status': 'ok', 'text': PAD + ' '.join(qs) + ' ' + PAD} for u, qs in quotes_by_url.items()}
    return fetch_pages


class WriteStageAdmissionTests(unittest.TestCase):
    def test_mantis_shrimp_rejected_by_quote_first_disagree(self):
        # Live 2026-12-05 04:15 run 47438829523: M01 'Topic dropped by quote-first'.
        errs = build_reserve.write_stage_errors(FIX['mantis_fact'], fake_pages(FIX['mantis_pages']))
        self.assertTrue(any('disagree' in e for e in errs), errs)

    def test_earth_core_passes_after_ledger_dedupe(self):
        # Live 2026-12-05 04:15 run 47438829523 rejected earth-core M02 'Duplicate fact'
        # (claims c1 and c3 built as the same verbatim span). The 2026-12-05 dedupe fix
        # (test_ledger_dedupe.py) drops the repeated span at build time, so the same real
        # fact now produces a clean 2-claim ledger. The validator's duplicate check itself
        # is unchanged - test_ledger_dedupe.py proves it still rejects a duplicated ledger.
        errs = build_reserve.write_stage_errors(FIX['earth_fact'], fake_pages(FIX['earth_pages']))
        self.assertEqual(errs, [])

    def test_jupiter_passes(self):
        # Live run A 47393359628: jupiter's evidence stage passed (deterministic ledger).
        errs = build_reserve.write_stage_errors(FIX['jupiter_fact'], fake_pages(FIX['jupiter_pages']))
        self.assertEqual(errs, [])

    def test_fewer_than_two_fetchable_sources_rejected(self):
        def none_ok(fact):
            return {'https://a.example': {'status': 'HTTPError: 404', 'text': ''}}
        errs = build_reserve.write_stage_errors(FIX['jupiter_fact'], none_ok)
        self.assertTrue(any('fetchable' in e for e in errs), errs)

    def test_no_deterministic_ledger_banks_as_before(self):
        # When neither quote-first nor claim-from-quote builds a ledger, admission defers
        # to the write-time model evidence stage (no new rejection).
        fact = {'id': 'x', 'topic': 'x', 'discovered': True, 'claims': [], 'sources': []}
        pages = {u: {'status': 'ok', 'text': PAD + 'nothing relevant here at all. ' + PAD}
                 for u in ('https://a.example/1', 'https://b.example/2')}
        errs = build_reserve.write_stage_errors(fact, lambda f: pages)
        self.assertEqual(errs, [])


if __name__ == '__main__':
    unittest.main()


class FetchRetryTests(unittest.TestCase):
    def test_one_transient_fetch_failure_retried_once(self):
        # GLM audit 2026-12-09: a transient 429/geo-block read as "source dead" and killed good
        # facts silently. One retry before judging; the earth fixture passes on the second call.
        calls = {'n': 0}
        good = fake_pages(FIX['earth_pages'])
        def flaky(fact):
            calls['n'] += 1
            if calls['n'] == 1:
                return {u: {'status': 'HTTPError: 429', 'text': ''} for u in FIX['earth_pages']}
            return good(fact)
        errs = build_reserve.write_stage_errors(FIX['earth_fact'], flaky)
        self.assertEqual(errs, [])
        self.assertEqual(calls['n'], 2)

    def test_genuinely_dead_source_still_rejected_after_retry(self):
        calls = {'n': 0}
        def dead(fact):
            calls['n'] += 1
            return {'https://a.example': {'status': 'HTTPError: 404', 'text': ''}}
        errs = build_reserve.write_stage_errors(FIX['earth_fact'], dead)
        self.assertTrue(any('fewer than 2 fetchable' in e for e in errs), errs)
        self.assertEqual(calls['n'], 2)
