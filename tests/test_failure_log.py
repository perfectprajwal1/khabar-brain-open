import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from failure_log import signature, record, merge_queue, grow_candidates


def test_signature_strips_numbers_and_hex():
    s1 = signature('render', 'C15', 'text_overflow el=headline chars=41 max=34 font=Mukta')
    s2 = signature('render', 'C15', 'text_overflow el=headline chars=52 max=34 font=Mukta')
    assert s1 == s2, 'same defect at different sizes is one signature'
    assert '41' not in s1 and 'N' in s1
    assert signature('write', 'M01', 'error deadbeef1234 timeout') == signature('write', 'M01', 'error cafef00d99 timeout')


def test_record_appends(tmp_path):
    record(tmp_path, 'onion', 'write', 'M01', 'ledger rejected: 3 problems')
    record(tmp_path, 'wombat', 'evidence', 'C02', 'needs 2 or more sources')
    log = json.loads((tmp_path / 'failure-log.json').read_text())
    assert len(log) == 2 and log[0]['story_id'] == 'onion' and log[1]['signature'].startswith('evidence:C02:')


def test_merge_queue_counts_and_reopens(tmp_path):
    queue = tmp_path / 'grow-queue.json'
    run1 = tmp_path / 'run1' / 'failure-log.json'
    run2 = tmp_path / 'run2' / 'failure-log.json'
    sig = signature('render', 'C15', 'text_overflow chars=41')
    for _ in range(2):
        record(run1.parent, 'onion', 'render', 'C15', 'text_overflow chars=41')
    merge_queue(run1, queue)
    q = json.loads(queue.read_text())
    assert q[sig]['count'] == 2 and q[sig]['status'] == 'open'
    merge_queue(run1, queue)  # idempotent: same log never double-counts
    assert json.loads(queue.read_text())[sig]['count'] == 2
    q[sig]['status'] = 'merged'
    queue.write_text(json.dumps(q))
    record(run2.parent, 'ice', 'render', 'C15', 'text_overflow chars=99')
    merge_queue(run2, queue)
    q = json.loads(queue.read_text())
    assert q[sig]['count'] == 3 and q[sig]['status'] == 'open', 'a merged fix that returns reopens'


def test_grow_candidates_thresholds(tmp_path):
    queue = tmp_path / 'grow-queue.json'
    queue.write_text(json.dumps({
        '_merged_logs': [],
        'a': {'signature': 'a', 'count': 2, 'status': 'open', 'attempts': 0},
        'b': {'signature': 'b', 'count': 1, 'status': 'open', 'attempts': 0},
        'c': {'signature': 'c', 'count': 5, 'status': 'merged', 'attempts': 1},
        'd': {'signature': 'd', 'count': 4, 'status': 'open', 'attempts': 3},
    }))
    assert [x['signature'] for x in grow_candidates(queue)] == ['a']
