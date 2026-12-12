"""Nothing is 'posted' without the platform saying it published, and a booked-but-not-live post is a failure."""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import post_reconcile as pr

NOW = datetime.datetime(2026, 12, 12, 4, 0, tzinfo=datetime.timezone.utc)


def _ledger(**entry):
    base = {'source_run': '1', 'status': 'scheduled', 'post_id': 'p1', 'scheduled_for': '2026-12-12T03:00:00.000Z'}
    base.update(entry)
    return {'posts': [base]}


def test_published_by_the_platform_becomes_posted_with_the_link():
    led = _ledger()
    s = pr.reconcile(led, now=NOW, key='k', read=lambda k, p: ({'id': p, 'status': 'sent',
                                                               'externalLink': 'https://tiktok.com/@x/video/9'}, {}, 'q'))
    assert led['posts'][0]['status'] == 'posted'
    assert led['posts'][0]['tiktok_url'] == 'https://tiktok.com/@x/video/9'
    assert s['posted'] and not s['failed']


def test_booked_and_past_its_slot_without_publication_is_a_failure():
    led = _ledger()
    s = pr.reconcile(led, now=NOW, key='k', read=lambda k, p: ({'id': p, 'status': 'scheduled'}, {}, 'q'))
    assert led['posts'][0]['status'] == 'failed'
    assert 'does not report it published' in led['posts'][0]['reason']
    assert s['failed']


def test_still_within_grace_stays_scheduled():
    led = _ledger(scheduled_for='2026-12-12T03:40:00.000Z')
    pr.reconcile(led, now=NOW, key='k', read=lambda k, p: ({'id': p, 'status': 'scheduled'}, {}, 'q'))
    assert led['posts'][0]['status'] == 'scheduled'


def test_an_api_that_does_not_answer_never_claims_a_post():
    led = _ledger(scheduled_for='2026-12-12T03:40:00.000Z')
    s = pr.reconcile(led, now=NOW, key='k', read=lambda k, p: (None, {'errors': [{'message': 'nope'}]}, None))
    assert led['posts'][0]['status'] == 'scheduled'
    assert s['unconfirmed']


def test_platform_error_status_is_a_failure():
    led = _ledger()
    pr.reconcile(led, now=NOW, key='k', read=lambda k, p: ({'id': p, 'status': 'error'}, {}, 'q'))
    assert led['posts'][0]['status'] == 'failed'


def test_entries_already_posted_or_pulled_are_left_alone():
    for status in ('posted', 'pulled', 'refused', 'failed'):
        led = _ledger(status=status)
        pr.reconcile(led, now=NOW, key='k', read=lambda k, p: ({'id': p, 'status': 'error'}, {}, 'q'))
        assert led['posts'][0]['status'] == status
