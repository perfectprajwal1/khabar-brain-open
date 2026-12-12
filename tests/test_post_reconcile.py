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


def test_booked_and_past_its_slot_without_publication_is_missed():
    """2026-12-12 (main, GLM): the slot closed with nothing published, so the entry is 'missed' - which releases the slot
    and makes the reel re-bookable - rather than 'failed', which stays for a platform error."""
    led = _ledger()
    s = pr.reconcile(led, now=NOW, key='k', read=lambda k, p: ({'id': p, 'status': 'scheduled'}, {}, 'q'))
    assert led['posts'][0]['status'] == 'missed'
    assert 'slot closed' in led['posts'][0]['reason']
    assert s['missed']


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


# --- slot close and re-booking (main, 2026-12-12: a dead booking must not block the day, and a rendered reel must not
# --- be lost to a booking that evaporated)

def test_a_closed_slot_with_nothing_published_is_missed_not_failed():
    led = _ledger()
    s = pr.reconcile(led, now=NOW, key='k', read=lambda k, p: ({'id': p, 'status': 'scheduled'}, {}, 'q'))
    assert led['posts'][0]['status'] == 'missed'
    assert s['missed'] and not s['failed']


def test_a_missed_booking_no_longer_holds_a_slot():
    import buffer_gate
    now = NOW.astimezone(buffer_gate.TZ)
    ledger = {'posts': [{'at': now.isoformat(), 'status': 'missed'},
                        {'at': now.isoformat(), 'status': 'failed'},
                        {'at': now.isoformat(), 'status': 'scheduled'}]}
    assert len(buffer_gate.posts_today(ledger, now)) == 1


def test_the_counter_still_counts_a_live_booking_and_a_post():
    import buffer_gate
    now = NOW.astimezone(buffer_gate.TZ)
    ledger = {'posts': [{'at': now.isoformat(), 'status': 'attempting'},
                        {'at': now.isoformat(), 'status': 'posted'},
                        {'at': now.isoformat(), 'status': 'refused'}]}
    assert len(buffer_gate.posts_today(ledger, now)) == 2


def test_rebook_plan_refuses_when_no_slot_is_free():
    entry = {'source_run': '1', 'status': 'missed', 'post_id': 'p1', 'gate_passed': True,
             'video_url': 'https://x/y.mp4', 'caption': 'the caption #ai'}
    plan, why = pr.rebook_plan(entry, {'post_slots': []}, {'posts': []}, now=NOW)
    assert plan is None, why
    assert 'no free slot' in why


def test_rebook_refuses_without_a_stored_caption():
    entry = {'source_run': '1', 'status': 'missed', 'post_id': 'p1', 'gate_passed': True,
             'video_url': 'https://x/y.mp4'}
    plan, why = pr.rebook_plan(entry, {'post_slots': []}, {'posts': []}, now=NOW)
    assert plan is None and 'no caption' in why


# --- re-booking is wired (main 2026-12-12): only a gated reel, same file, and the record says it is a re-book

def test_a_booking_without_a_gate_record_cannot_be_rebooked():
    entry = {'source_run': '1', 'status': 'missed', 'post_id': 'p1', 'video_url': 'https://x/y.mp4',
             'caption': 'cap #ai', 'scheduled_for': '2026-12-12T03:00:00.000Z'}
    plan, why = pr.rebook_plan(entry, {'post_slots': ['20:00']}, {'posts': []}, now=NOW)
    assert plan is None and 'passed the gate' in why


def test_a_gated_missed_reel_gets_a_plan_for_the_next_slot():
    entry = {'source_run': '1', 'status': 'missed', 'post_id': 'p1', 'video_url': 'https://x/y.mp4',
             'caption': 'cap #ai', 'gate_passed': True, 'scheduled_for': '2026-12-12T03:00:00.000Z'}
    plan, why = pr.rebook_plan(entry, {'post_slots': ['20:00']}, {'posts': []}, now=NOW)
    assert plan, why
    assert plan['video_url'] == 'https://x/y.mp4' and plan['caption'] == 'cap #ai'


def test_mark_rebook_records_the_original_slot_and_reason():
    entry = {'source_run': '1', 'status': 'missed', 'post_id': 'p1', 'scheduled_for': '2026-12-12T03:00:00.000Z',
             'reason': 'slot closed at 2026-12-12T03:00:00+00:00 with nothing published'}
    due = datetime.datetime(2026, 12, 12, 14, 15, tzinfo=datetime.timezone.utc)
    pr.mark_rebook(entry, 'p2', due, NOW)
    assert entry['status'] == 'scheduled' and entry['post_id'] == 'p2'
    assert entry['rebook']['of_post_id'] == 'p1'
    assert entry['rebook']['original_slot'] == '2026-12-12T03:00:00.000Z'
    assert 'slot closed' in entry['rebook']['reason']
