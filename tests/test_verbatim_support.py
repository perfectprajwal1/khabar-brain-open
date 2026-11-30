import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
from verbatim_support import common_spans, filter_by_quotes, tokens

P1 = 'Tardigrades are tiny animals. They can survive being frozen to within one degree of absolute zero and heated above boiling water. Scientists keep studying them.'
P2 = 'A different intro. Researchers found that tardigrades can survive being frozen to within one degree of absolute zero and heated above boiling water in lab tests.'
P3 = 'Nothing in common with either page at all, just filler words here.'


def test_tokens_lowercase_alnum():
    assert tokens('Frozen to -273 C!') == ['frozen', 'to', '273', 'c']


def test_common_spans_find_verbatim_overlap():
    spans = common_spans([{'url': 'u1', 'text': P1}, {'url': 'u2', 'text': P2}, {'url': 'u3', 'text': P3}])
    assert spans, 'expected at least one cross-source span'
    top = spans[0]
    assert 'survive being frozen to within one degree of absolute zero' in top['text']
    assert set(top['urls']) == {'u1', 'u2'}


def test_common_spans_require_two_sources():
    assert common_spans([{'url': 'u1', 'text': P1}]) == []
    same = [{'url': 'u1', 'text': P1}, {'url': 'u2', 'text': P3}]
    assert common_spans(same) == []


def test_common_spans_respect_min_tokens():
    a = 'short overlap here plus unique words on the first side'
    b = 'short overlap here plus totally different words'
    assert common_spans([{'url': 'u1', 'text': a}, {'url': 'u2', 'text': b}], min_tokens=8) == []
    assert common_spans([{'url': 'u1', 'text': a}, {'url': 'u2', 'text': b}], min_tokens=3)


def test_filter_by_quotes_keeps_only_quote_backed_spans():
    spans = common_spans([{'url': 'u1', 'text': P1}, {'url': 'u2', 'text': P2}])
    quotes = [
        'They can survive being frozen to within one degree of absolute zero and heated above boiling water.',
        'Tardigrades can survive being frozen to within one degree of absolute zero and heated above boiling water in lab tests.',
    ]
    assert filter_by_quotes(spans, quotes) == spans
    assert filter_by_quotes(spans, quotes[:1]) == [], 'one quote is not cross-source support'
    assert filter_by_quotes(spans, ['unrelated text entirely', 'more unrelated text']) == []
