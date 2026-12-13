"""The opt-in primary-document path: one real report, and every way a figure can go wrong.

The sentences below are copied verbatim from Nepal Rastra Bank's Monetary Policy 2083/84 first-quarter review
(pages 1, 2, 4 and 5) as raw-mode extraction returns them. They are the fixture, so the test needs no network and
no PDF toolchain; the module's own PDF reader is exercised separately against the real file.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))

import primary_doc_story as pds  # noqa: E402
import fact_rules  # noqa: E402

DOC = 'https://www.nrb.org.np/contents/uploads/2026/12/Monetary_Policy_83_84_Q1_Review-2.pdf'
HOST = 'nrb.org.np'
TOPIC = 'आर्थिक वर्ष २०८३/८४ को मौद्रिक नीतिको पहिलो त्रैमासिक समीक्षा'
SENTENCES = [
    '६. कम्तीमा सात महिनाको वस्तु तथा सेवा आयात धान्न पर्याप्त हुने गरी विदेशी विनिमय सञ्चिति कायम गर्ने लक्ष्य रहेकोमा २०८३ असोज मसान्तमा कायम विदेशी विनिमय सञ्चिति १७.२ महिनाको वस्तु तथा सेवा आयात धान्न पर्याप्त रहेको छ',
    '१०. २०८३ असोज मसान्तमा वाणिज्य बैंकहरूको निक्षेपको भारित औसत ब्याजदर ३.०७ प्रतिशत र कर्जाको भारित औसत ब्याजदर ६.३१ प्रतिशत रहेको छ',
    'वार्षिक विन्दुगत आधारमा २०८३ असोज मसान्तमा निक्षेप १३.७ प्रतिशतले र कर्जा ८.३ प्रतिशतले वृद्धि भएको छ',
    '२७. २०८२ असोजमा १.४७ प्रतिशत रहेको वार्षिक विन्दुगत उपभोक्ता मुद्रास्फीति २०८३ असोजमा ६.३७ प्रतिशत रहेको छ',
    'खाद्य तथा पेय पदार्थ समूहको मुद्रास्फीति अघिल्लो वर्षको असोजमा २.५४ प्रतिशतले ऋणात्मक रहेकोमा २०८३ असोजमा ८.०४ प्रतिशत पुगेकाले समग्र मुद्रास्फीति उच्च हुन आएको हो',
    '३०. हालको नीतिगत दरलाई ४.२५ प्रतिशतमा यथावत् राखी ब्याजदर करिडोरको तल्लो सीमा स्थायी निक्षेप सुविधा दर २.७५ प्रतिशत कायम गरिएको छ',
]
TEXT = '। '.join(SENTENCES) + '।'


def entry():
    e, why = pds.extract(TEXT, DOC, HOST, (HOST,), topic=TOPIC)
    assert e is not None, why
    return e


def test_the_real_report_is_admissible():
    e = entry()
    assert len(e['claims']) >= 4, 'the four-proposition floor is what the money lane needs'
    assert pds.verify(e, TEXT, (HOST,)) == []


def test_every_claim_is_the_documents_own_sentence():
    e = entry()
    flat = pds.heal(TEXT)
    for c in e['claims']:
        assert c['text'] == c['sources'][0]['quote']
        assert c['text'] in flat


def _edited(old, new):
    e = entry()
    for c in e['claims']:
        if old in c['text']:
            c['text'] = c['text'].replace(old, new)
            c['sources'][0]['quote'] = c['text']
            return e
    raise AssertionError('fixture does not contain ' + old)


def test_a_changed_figure_is_refused():
    errs = pds.verify(_edited('६.३७', '६.३८'), TEXT, (HOST,))
    assert any('not found verbatim' in x for x in errs), errs


def test_a_changed_unit_is_refused():
    errs = pds.verify(_edited('६.३१ प्रतिशत', '६.३१ महिना'), TEXT, (HOST,))
    assert any('not found verbatim' in x for x in errs), errs


def test_a_changed_period_is_refused():
    errs = pds.verify(_edited('२०८३ असोजमा ६.३७', '२०८२ असोजमा ६.३७'), TEXT, (HOST,))
    assert any('not found verbatim' in x for x in errs), errs


def test_an_unsupported_sentence_is_refused():
    e = entry()
    s = 'मुद्रास्फीति यस वर्ष ९ प्रतिशत पुगेको छ'
    e['claims'][0]['text'] = s
    e['claims'][0]['sources'][0]['quote'] = s
    errs = pds.verify(e, TEXT, (HOST,))
    assert any('not found verbatim' in x for x in errs), errs


def test_shape_rules():
    assert pds.shape_problem('मुद्रास्फीति ६.२२ प्रतिशत रहेको छ') == 'no period'
    assert pds.shape_problem('असोजमा मुद्रास्फीति रहेको छ') == 'no numeral'
    assert pds.shape_problem('२०८३ असोजमा मुद्रास्फीति ६.२२ रहेको छ') == 'no unit'
    assert pds.shape_problem('२०८३ असोजमा क ु ल ६.२२ प्रतिशत रहेको छ') == 'extraction split a word'
    assert pds.shape_problem(SENTENCES[2]) is None


def test_nothing_is_opted_in_by_default():
    assert pds.PRIMARY_DOC_HOSTS == ()
    e, why = pds.extract(TEXT, DOC, HOST, ())
    assert e is None and 'not opted in' in why
    errs = pds.verify(entry(), TEXT, ())
    assert any('not opted in' in x for x in errs)


def test_production_rules_are_untouched():
    """The candidate path changes nothing that ordinary admission reads."""
    assert fact_rules.required_sources('मुद्रास्फीति ६.२२ प्रतिशत रहेको छ') == 2
    assert fact_rules.NEWS_OFFICIAL_DOC_HOSTS == ('dhm.gov.np', 'mohp.gov.np')
    assert fact_rules.single_official_news([{'url': DOC}]) is False


def test_nothing_in_production_imports_it():
    root = Path(__file__).resolve().parent.parent
    hits = []
    for p in list(root.glob('scripts/*.py')) + list(root.glob('validator/*.py')):
        if p.name == 'primary_doc_story.py':
            continue
        if 'primary_doc_story' in p.read_text(encoding='utf-8', errors='ignore'):
            hits.append(p.name)
    assert hits == [], hits
