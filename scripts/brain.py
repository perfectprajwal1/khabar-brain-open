#!/usr/bin/env python3
"""khabar-brain: topic + 2-source research -> script (English default, --lang ne for Nepali) -> humanizer -> hook score -> icon/demo/voice plan
-> validator -> Gemini voice. Free tier only. Any Gemini limit or error stops the whole run. No posting.

Usage: brain.py OUTDIR [--topic "text"] [--voice NAME] [--no-voice]
Writes OUTDIR/: research.json script.json hook.json plan.json validation.json (+ voice.wav voice.mp3 words.json icons.json demo.json)
Text requests per run: research, script, humanizer (writer provider), hook, director (reviewer provider) = 5, plus 1 Gemini TTS request.
Exit: 0 passed, 2 validator/hook rejected the draft (nothing sent to the GPU), 1 error or Gemini limit.
"""
import json, os, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gemini, llm
from gemini import Stop

HERE = Path(__file__).resolve().parent.parent


def _die(t, v, tb):
    # exit codes: 4 = text provider answered 429/5xx, the only case the workflow fails over on. 6 = a request got NO answer (timeout), outcome unknown: no failover, a human decides. 5 = other Gemini stop (TTS etc). 1 = anything else.
    import traceback, os
    traceback.print_exception(t, v, tb)
    try:
        llm.save_log(out / 'llm_log.json')
    except Exception:
        pass
    os._exit(6 if (issubclass(t, Stop) and llm.UNKNOWN[0] and not llm.TEXT_FAIL[0]) else 4 if (issubclass(t, Stop) and llm.TEXT_FAIL[0]) else 5 if issubclass(t, Stop) else 1)


sys.excepthook = _die
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
arg = lambda n, d=None: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
LANG = arg('--lang', 'en')   # en (default, pk: no Nepali) or ne
assert LANG in ('en', 'ne')
MIN_SECONDS = float(arg('--min-seconds', '0'))
topic_in, voice_name, no_voice = arg('--topic'), arg('--voice', gemini.TTS_VOICE), '--no-voice' in sys.argv

# pk 2026-12-11 via main: a reel that will be re-voiced in another language must draft near the BOTTOM of the
# English window. The Nepali window is 65-85 words, so an English draft aimed at the middle of 75-95 comes out
# around 86 in Nepali and misses the ceiling on every render (run 48690717937: four renders, all 86-87 words).
# The accepted English range is untouched; only the drafting target the prompt asks for moves.
_POST_LANG_EARLY = arg('--post-lang', '')
# word_band reads this: a reel voiced in Nepali needs a higher English floor, or its rendering lands under the
# Nepali floor (see POST_FLOOR in word_band.py). Set before anything imports the band.
os.environ['KB_POST_LANG'] = _POST_LANG_EARLY


def _long_contract_text():
    from spoken_contract import LONG_CONTRACT
    import word_band as _wb
    if _POST_LANG_EARLY:
        # the re-voiced draft aims at the Nepali window, and both numbers come from the one band constant
        return LONG_CONTRACT.replace(_wb.length_brief('en'), _wb.length_brief('ne', draft=(76, 80)))
    return LONG_CONTRACT
STYLES = json.loads((HERE / 'assets/voice/styles.json').read_text())
STYLES.pop('_note', None)
from emotion_rules import key_rule_text as _key_rule_text  # noqa: E402
_key_rule = _key_rule_text(STYLES)
# 2026-12-16 (pk via main, 'make it run'): the writer is handed the allowed keys and still invents one
# ('concerned', run 49811623039 line 5, even after the one emotion-key ask). The key list is a closed set, so an
# invented key is now a WRITER shape error that the writer's own repair loop fixes while it still has calls,
# instead of a hard stop at M02 after the humanizer has already run. No mapping and no remap: pk 2026-12-10
# stands, an unknown key is still never silently replaced.
_EMO_KEYS = sorted(k for k in STYLES if not k.startswith('_'))
_EMO_SHAPE = ('{"lines":[{"n":1,"text":"","claims":[],"emotion":"<%s>","role":""}],"pronunciations":{}}' % '|'.join(_EMO_KEYS))
PRON = json.loads((HERE / 'assets/voice/pronunciations.json').read_text())
PRON.pop('_note', None)
ICONS = json.loads((HERE / 'assets/icons.json').read_text())
sk = lambda n: (HERE / 'skills' / n / 'SKILL.md').read_text()


def save(name, obj):
    (out / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')


def summary(t):
    import os
    f = os.environ.get('GITHUB_STEP_SUMMARY')
    print(t, flush=True)
    if f:
        open(f, 'a').write(t + '\n')


llm.preflight(need_tts=not no_voice)
# 1. topic: either one approved evergreen FACT (--fact ID, no research request, claims come verified from assets/facts) or the older source pack
import datetime, sourcepack
FACT_ID = arg('--fact')
# 2026-12-12: a news story arrives as its own pack (built by scripts/news_story.py from two live publishers) and
# its checks run on the news path, where the news/politics block does not apply and the news publishers are
# approved. Defaults keep the evergreen reserve exactly as it was.
PACK_PATH = Path(arg('--pack', str(HERE / 'assets/facts/fact_pack.json')))
PATH_KIND = arg('--path', 'reserve')
if FACT_ID:
    sys.path.insert(0, str(HERE / 'validator'))
    import fact_rules, re as _re
    F = next((x for x in json.loads(PACK_PATH.read_text())['facts'] if x['id'] == FACT_ID), None)
    if not F or not F.get('claims'):
        raise Stop('Fact %r not in %s or has no claims list.' % (FACT_ID, PACK_PATH))
    # Deterministic pre-flight (GLM 2026-11-29): empty or tiny source facts stop the reel
    # before any fetch or model call. No quote, no reel.
    if not F.get('sources'):
        raise Stop('Fact %r has no source pages listed; no fetch, no model request made.' % FACT_ID)
    _NL0 = (F.get('official_ledger') or F.get('nasa_ledger'))
    if LANG == 'en' and _NL0 is not None:
        _quotes = _NL0.get('quotes') or []
        if len(_quotes) < 2 or any(not isinstance(q, str) or len(q.strip()) < 20 for q in _quotes):
            raise Stop('UNVERIFIED fact %s: source facts empty or tiny (%d quotes); no model request made.' % (FACT_ID, len(_quotes)))
    import markup
    F = markup.clean_fact(F)   # run 48266617582: heading markup must never reach a claim or the caption
    pages, pg = [], {}
    for s in F['sources']:
        try:
            raw = sourcepack.get(s['url'])
        except Exception as exc:
            raise Stop('UNVERIFIED fact %s: source fetch failed for %s (%s); no model request made.' % (FACT_ID, s['url'], type(exc).__name__))
        txt = sourcepack.page_text_from_raw(s['url'], raw)
        txt = markup.strip_markup(txt)   # structural: markup cannot survive into quotes or claims
        pg[s['url']] = {'status': 'ok', 'text': txt}; pages.append({'publisher': s['org'], 'url': s['url'], 'text': txt})
    for c in F['claims']:      # every claim must pass the strict fact rules against the live pages, before any model request
        E, W = fact_rules.check_fact({'topic': F['topic'], 'claim': c['text'], 'sources': c['sources']}, pg, path=PATH_KIND)
        if E:
            raise Stop('Fact claim %s failed the live source check, no model request made: %s' % (c['id'], '; '.join(E)))
    research = {'topic': F['topic'], 'why_useful': 'evergreen science fact', 'do_not_state': F.get('do_not_state', []),
                'claims': [{'id': c['id'], 'text': c['text'], 'sources': [{'publisher': s['org'], 'url': s['url'], 'quote': s['quotes'][0]} for s in c['sources']]} for c in F['claims']],
                '_llm': {'note': 'no research request, claims verified by fact_rules against live pages'}}
    entry = {'id': 'fact:' + FACT_ID, 'topic': F['topic'], 'demo_query': ''}

    research['signal'] = {'platform': 'fact pack (curated, 2 independent sources per claim)', 'region': 'global', 'metric': 'none', 'scope': 'none'}
    research['demo_query'] = ''
    research['nepali_terms'] = F.get('nepali_terms', {})
    save('pack.json', {'topic': F['topic'], 'pages': pages}); save('research.json', research)
    print('fact research ok (no model request):', F['topic'], flush=True)
else:
    PACK = json.loads((HERE / 'assets/source_pack.json').read_text())['topics']
    if topic_in:
        pick = [t for t in PACK if topic_in.lower() in (t['id'] + ' ' + t['topic']).lower()]
        if not pick:
            raise Stop('Topic %r is not in assets/source_pack.json. Ids: %s' % (topic_in, ', '.join(t['id'] for t in PACK)))
        entry = pick[0]
    else:
        entry = PACK[datetime.date.today().toordinal() % len(PACK)]
    pages = sourcepack.fetch_topic(entry)
    import markup as _markup
    pages = _markup.clean_pages(pages)
    save('pack.json', {'topic': entry['topic'], 'pages': pages})
    p = f"""You are the research ledger for short Nepali explainer reels on useful digital skills for Nepali students and early-career workers.
    {sk('source-ledger')}
    Topic: {entry['topic']}
    You may ONLY use facts that appear in the page texts below. Do not use outside knowledge, do not invent URLs, dates or numbers.
    Write exactly 3 small, concrete claims for the reel. Each claim needs a supporting quote from EACH of the 2 pages (different publishers). A quote must be copied VERBATIM from that page's text (20 to 220 characters, no edits, no ellipsis).
    Pages:
    {json.dumps([{'publisher': x['publisher'], 'url': x['url'], 'text': x['text']} for x in pages], ensure_ascii=False)}
    Reply ONLY JSON: {{"topic":"{entry['topic']}","why_useful":"...","claims":[{{"id":"c1","text":"claim in English","sources":[{{"publisher":"...","url":"exact page url given above","quote":"verbatim quote"}}]}}],"local_fit_inference":"separate inference for Nepali students, not a fact"}}"""
    research, m = llm.run('research', p, temperature=0.3, shape='{"topic":"","claims":[{"id":"c1","text":"","sources":[{"publisher":"","url":"","quote":""}]}]}')
    research['_llm'] = m
    research['demo_query'] = entry['demo_query']
    research['signal'] = {'platform': 'source pack (curated official pages)', 'region': 'global', 'metric': 'none, topic chosen from a curated list, not a trend', 'scope': 'none'}
    save('research.json', research)
    print('research ok:', research.get('topic'), flush=True)


def _fixed_lines_errors(lines):
    # Mimic run 47504554259: with KB_FIXED_LINES=1 the reviewer marks EVERY uncited line that is
    # not an approved fixed line unsupported ("ALWAYS"), but the legacy writer path still closed
    # with its own topic question + an opinion line, so writer-path scripts were guaranteed to
    # die at M02. The writer now faces the same bar here, while repairs are still available:
    # uncited lines past the hook must be REHOOK / SIGNOFF / an approved library phrase, and the
    # last line must be the sign-off word for word. Constants from validator/viral_rules.py and
    # fact_composer.FIXED_LIBRARY - the same source of truth the reviewer note quotes.
    import os
    if os.environ.get('KB_FIXED_LINES') != '1':
        return []
    import viral_rules as _vr
    from fact_composer import FIXED_LIBRARY as _FL
    import frozen_lines_ne as _fz
    # pk 2026-12-11 via main: the fixed lines are frozen in Nepali too, keyed by the English string, so the
    # allowlist has to hold both languages or a Nepali reel fails this check on its own designed lines.
    ok = {_vr.REHOOK, _vr.SIGNOFF} | set(_FL) | set(_fz.NE_VALUES)
    errs = []
    for l in lines[1:]:
        if not l.get('claims') and l.get('text', '').strip() not in ok:
            errs.append('line %s: uncited line is not one of the approved fixed lines; cite it or use an approved fixed line' % l.get('n'))
    if lines and lines[-1].get('text', '').strip() not in {_vr.SIGNOFF, _fz.SIGNOFF_NE}:
        errs.append('last line: must be the fixed sign-off, word for word')
    return errs

def _viral_writer_errors(lines):
    # Sheet rules for model-written text: every word is the writer's, so the full style scan applies.
    # The fixed sign-off is a composed-reel rule; the legacy writer path keeps its topic-question closing.
    import viral_rules
    errs = viral_rules.hook_errors(lines[0]['text'] if lines else '') + viral_rules.uncited_errors(lines)
    if lines:
        # pk 2026-12-04 'make a skill and add this': the hook picks one Hook-book style and is
        # ORIGINAL - a line that copies one of the 50 anchors is rejected and repaired.
        import hook_styles
        clone = hook_styles.clone_of_template(lines[0].get('text', ''))
        if clone:
            errs.append('line 1: hook copies the Hook-book anchor %r; write an original hook in the chosen style' % clone[:60])
    for l in lines:
        hits = viral_rules.style_hits(l.get('text', ''))
        if hits:
            errs.append('line %s: written/AI phrasing: %s' % (l.get('n'), ', '.join(hits)))
    return errs

def _viral_composed_errors(lines):
    # Composed reels: body lines are verbatim quotes, so only hook/uncited/sign-off checks apply.
    import viral_rules
    return viral_rules.script_errors(lines)

def _readability_errors(lines):
    # pk 2026-12-09 via main: every spoken line must be a whole sentence. Run 48266617582 (Io)
    # passed every truth gate and still shipped '==== Volcanism ==== The tidal heating produced?'
    # followed by sentence fragments. Truth checks cannot see line shape; this gate can.
    import readability
    return readability.line_errors(lines)


def _wiki_markup_errors(lines):
    # run 48266617582 (Io, 2026-12-09): a Wikipedia section marker ('==== Volcanism ====') leaked
    # into the hook and the TikTok caption. Stripping is done in the composer; this guard makes a
    # future leak fail the run instead of shipping unreadable text to the audience.
    return ['line %s contains wiki markup (%r); a section heading is never speakable' % (l.get('n', '?'), l.get('text', '')[:60])
            for l in lines if '=' in str(l.get('text', ''))]


def _drift_errs(lines,claims):
    if FACT_ID and F and F.get('category')=='space':return []  # pk 2026-11-27 (relayed by main): drift is a warning, not a block, for the space niche only
    import content_drift
    return ['line %s drift: words not in the cited quotes: %s'%(n,', '.join(ws)) for n,ws in content_drift.check_lines(lines,claims)]

# New-story step1: expand source evidence BEFORE any prose request.
if MIN_SECONDS and LANG=='en':
    from two_step_script import ledger_prompt,validate_ledger
    from bounded_repair import generate
    from fetched_quote_bank import quote_bank,resolve,compact_bank
    bank=quote_bank(pages)
    save('fetched-quote-bank.json',bank)
    bank=compact_bank(bank,research['topic'])
    save('prompt-quote-bank.json',bank)
    from verbatim_support import common_spans,filter_by_quotes
    anchors=filter_by_quotes(common_spans(pages),[v['quote'] for v in bank.values()])
    save('verbatim-support-spans.json',anchors)
    if not anchors:print('WARNING: no verbatim cross-source spans in the quote bank; evidence stage has no word-for-word anchors',flush=True)
    _NL=(F.get('official_ledger') or F.get('nasa_ledger')) if FACT_ID and F else None
    _pub=_NL.get('publisher','NASA') if _NL else 'NASA'
    # pk 2026-12-04 'Yes lose' (read as 'loosen it') via main: for DISCOVERED facts,
    # evidence acceptance uses controlled paraphrase (validate_ledger paraphrase=True).
    # pk 2026-12-09 'Loosen it' via main extended the same acceptance to PACK facts whose
    # evidence is excerpted source quotes (run 48245306984: pack fact wombat died at write
    # M01 under the strict lane while its two independent sources jointly carry the claim):
    # the discovered/pack distinction no longer picks the evidence bar. Negation, numbers,
    # units and the two-source minimum stay strictly checked everywhere; only the
    # NASA/official-ledger path (pk-approved verbatim wording) keeps full_quote_support.
    _PARA=bool(FACT_ID and F and not _NL)
    # pk 2026-12-03 'We need unlimited topic': claim-from-quote first. When the fact's
    # verified quotes already share a verbatim span across 2+ sources, build the ledger
    # from those spans deterministically (0 model calls, passes full_quote_support by
    # construction). When nothing is shared, skip BEFORE any model call: the model
    # cannot honestly build supported claims there, and repairing only burns budget
    # (2026-12-03: 4 topics x 3 calls, 0 stories, run 47088179221).
    _det=None
    _qf_built=False
    if FACT_ID and F and not _NL and _PARA:
        # pk 2026-12-04 'do that' (quote-first): claims ARE the picked source sentences, so
        # they are verbatim-backed by construction. When the two sources' picked sentences
        # disagree on numbers, dates or negation, the FACT is dropped, not the story.
        import quote_first
        _det,_qfn=quote_first.build_ledger(F,pages)
        save('quote-first-ledger.json',_det or {'claims':[],'note':_qfn})
        if _det is None and _qfn=='disagree' and F.get('discovered'):
            # pk 2026-12-04 'do that' scoped this hard drop to DISCOVERED facts. Pack facts
            # (pk 2026-12-09 'Loosen it' lane) fall through to claim-from-quote and the model
            # evidence ledger instead: a number-word mismatch between the two picked sentences
            # (run 48246737081 crow: 'five years ago' vs 'five sites') must not kill a fact
            # whose sources genuinely agree on the claim itself.
            from bounded_repair import StageRejected
            raise StageRejected('Topic dropped by quote-first: the two sources picked sentences disagree on numbers, dates or negation (pk 2026-12-04); the chain tries the next story')
        _qf_built=_det is not None
    if _det is None and FACT_ID and F and not _NL:
        from claim_from_quote import build_ledger
        _det=build_ledger(F,pages,extra_quotes=bank.values())
        save('claim-from-quote-ledger.json',_det or {'claims':[],'note':'no verbatim cross-source span in the verified quotes'})
    _pack_mode=False
    if _det is None and FACT_ID and F and not _NL and _PARA and len(F.get('claims',[]))>=2:
        # pk 2026-12-09 'Loosen it' lane: the pack fact's own verified claims ARE the
        # ledger (0 model calls). The model evidence stage invented unsupported claims
        # around them (run 48247227876 crow). Validation below is the unchanged
        # validate_ledger; claims that outrun their quotes are cut, never repaired.
        import single_claim_mode as _scm
        _det=_scm.build_pack_ledger(F)
        save('pack-claims-ledger.json',_det)
        _pack_mode=True
    _detok=_det and len(_det['claims'])>=2
    # pk 2026-12-08 (GLM writer fix, pasted by pk: 'That is his go for the writer fix'): single-claim
    # researcher facts. The model evidence ledger ('pick 2-8 claims') forced invented sub-claims that
    # validate_ledger rightly rejected - 3 facts, 3 write M01 deaths (runs 48012677485 snailfish,
    # 48014113079 solar-system, 48016320854 mars). For a fact with exactly one claim the ledger IS that
    # verified claim, built by code with 0 model calls; the writer then faces the single-claim
    # pre-validator filter below. validate_ledger itself is untouched.
    _single_mode=False
    if FACT_ID and F and not _NL and _PARA and len(F.get('claims',[]))==1 and not _detok:
        import single_claim_mode
        _det=single_claim_mode.build_single_ledger(F)
        _detok=True;_single_mode=True
    if not _NL and not _detok and not anchors:
        from bounded_repair import StageRejected as _Skip
        if FACT_ID and F:
            # pk 2026-12-04 'Fix km brain': a FACT is accepted when 2 independent sources
            # each carry their own verbatim quote for it - shared wording across sources
            # is NOT required. The model evidence stage below then runs, and every other
            # gate (validate_ledger, drift, numbers, PG, banned words) stays exactly as
            # strict. write_gate is the same module discovery uses, so admission and the
            # write stage judge the same thing by construction.
            import write_gate
            _wp=write_gate.fact_writable(F,pg)
            if _wp:raise _Skip('Topic skipped before model calls: '+_wp)
        else:
            raise _Skip('Topic skipped before model calls: fetched sources share no verbatim cross-source span, so no claim can pass the 2-source verbatim gate here')
    # defined for both branches: the repair block below reads it, and on the deterministic path there is no pack
    # claim list at all. This was a NameError on every verified pack fact in run 48745572361.
    _pack_claims=[]
    if _detok:
        _note='single-claim mode: the fact is the one verified claim, deterministic ledger (pk 2026-12-08 GLM writer fix)' if _single_mode else 'claim-from-quote: claim text is a verbatim span shared by quotes of 2+ sources; no model request'
        expanded,meta=_det,{'provider':'deterministic','role':'evidence','note':_note}
    else:
        # main 2026-12-11: a verified claim is never rewritten. The pack's own claim text and sources carry
        # through verbatim, with no model pass over material that already passed verification; the model may only
        # ADD claims, and an added claim must quote a source. The failure this replaces: the expansion paraphrased
        # a verified claim, strict_evidence then refused the paraphrase (ordered proposition tokens missing), and
        # a rich verified fact died before the writer saw it.
        # A pack claim's own sources carry the url but quote: None; the fact's top-level sources hold the
        # verbatim quotes. Without them the gate measured every pack claim against empty strings and refused it
        # for numbers "not in this source quotes" (run 48749710313). Same field-shape fault as validate_ledger.
        from source_quotes import claim_quotes, quotes_of
        _fact_src=[{'publisher':x.get('org',''),'url':x.get('url',''),'quotes':quotes_of(x)}
                   for x in (F.get('sources') or []) if quotes_of(x)] if F else []
        def _srcs(c):
            own=[x for x in (c.get('sources') or []) if quotes_of(x)]
            return own or _fact_src
        _pack_claims=[{'id':c.get('id') or 'c%d'%(i+1),'text':c['text'],'sources':_srcs(c)}
                      for i,c in enumerate(F.get('claims') or []) if (c.get('text') or '').strip()] if F else []
        _gen=(lambda *a,**k:({'topic':F['topic'],'claims':[{'id':'c%d'%(i+1),'text':q,'sources':[{'publisher':_pub,'url':_NL['url'],'quote':q}]} for i,q in enumerate(_NL['quotes'])],'do_not_state':[]},{'provider':'fact-pack','role':'evidence','note':_pub+'-only ledger from the fact pack, no model request'})) if _NL else generate
        if _pack_claims:
            expanded={'topic':F['topic'],'claims':_pack_claims,'do_not_state':[]}
            meta={'provider':'fact-pack','role':'evidence','note':'pack claims carried verbatim; no model request'}
            save('ledger-verbatim.json',{'claims':[c['id'] for c in _pack_claims],
                                         'note':'verified pack claim text used as-is; the model did not rewrite it'})
        else:
            expanded,meta=_gen('evidence',ledger_prompt(research['topic'],pages,research.get('do_not_state',[]),bank,anchors),
                lambda prompt:llm.run('research',prompt,temperature=0.2),
                lambda value:validate_ledger(value,pages,paraphrase=_PARA)+(['Insufficient distinct evidence'] if value.get('insufficient_evidence') else []),normalize=lambda value:resolve(value,bank),log_path=out/'repair-log.json',max_repairs=2)
    # main 2026-12-11: the bar does not move, the material gets fixed. A pack claim that cannot pass strict_evidence
    # is rewritten once to a sentence from its own verified quote, or dropped. A fact that loses too many claims to
    # fill the body does not ship, and that is a supply outcome rather than an error.
    # main 2026-12-11: this runs on EVERY claim, not only on stored pack claims. The writer paraphrases freely,
    # the claim is measured against its own quote, and a paraphrase fails; so the same repair applies to whatever
    # produced the wording. A claim that cannot be rewritten to a supported sentence, keeping its numbers and the
    # 60 percent proposition-token floor, is dropped and logged. This is the last of the five places where one
    # stage produced wording the next stage refused.
    import claim_repair as _cr
    _kept, _rlog = _cr.repair_ledger(expanded.get('claims') or [], research['topic'])
    save('claim-repair.json', {'kept': [c.get('id') for c in _kept],
                               'dropped': len(expanded.get('claims') or []) - len(_kept),
                               'pack': bool(_pack_claims), 'log': _rlog})
    expanded['claims'] = _kept
    errors=single_claim_mode.validate_single_ledger(expanded,pages,paraphrase=True) if _single_mode else (quote_first.validate_ledger(expanded,pages) if _qf_built else validate_ledger(expanded,pages,paraphrase=_PARA))
    if _pack_mode and errors:
        # Claims that outrun their own quotes are CUT, not repaired (same truth core as
        # quote-first's disagree drop): rebuild from the passing claims only, once, and
        # revalidate. The fact needs 2+ supported claims to ship.
        import re as _re
        bad={m.group(1) for e in errors for m in [_re.match(r'(c\d+):',str(e))] if m}
        keep=[c for c in expanded['claims'] if c.get('id') not in bad]
        if bad and len(keep)>=2:
            save('pack-claims-cut.json',{'cut':sorted(bad),'kept':[c['id'] for c in keep]})
            expanded={'topic':expanded.get('topic',''),'claims':keep,'do_not_state':expanded.get('do_not_state',[])}
            errors=validate_ledger(expanded,pages,paraphrase=_PARA)
        elif bad and len(keep)==1:
            # One claim survived the cut: the fact degrades to pk's Dec 8 single-claim
            # mode ('That is his go for the writer fix') - same deterministic filter and
            # per-claim validator, minus only the claim-count rule.
            save('pack-claims-cut.json',{'cut':sorted(bad),'kept':[keep[0]['id']],'mode':'single-claim'})
            expanded={'topic':expanded.get('topic',''),'claims':keep,'do_not_state':expanded.get('do_not_state',[])}
            _single_mode=True;_detok=True
            # the downstream single-claim filter reads the fact's quotes - narrow them to
            # the surviving claim so the filter binds the script to the right evidence
            _kept=[fc for fc in F.get('claims',[]) if fc.get('text')==keep[0].get('text')]
            if _kept:F['claims']=_kept
            import single_claim_mode
            errors=single_claim_mode.validate_single_ledger(expanded,pages,paraphrase=True)
    if expanded.get('insufficient_evidence'):errors.append('Model reports insufficient distinct evidence')
    save('expanded-ledger.json',{'ledger':expanded,'errors':errors,'_llm':meta,'semantic_status':'unreviewed','mode':'single-claim' if _single_mode else 'standard'})
    if errors:raise SystemExit('Expanded source ledger rejected before script: '+'; '.join(errors))
    # GLM glm11 item 3 (relayed by main): second ledger pass over the bank sentences no claim
    # cites. Only after a DETERMINISTIC first pass (claim-from-quote spent 0 model calls, so the
    # topic budget is intact) and only when the ledger is below 6 claims. The merged ledger is
    # re-validated by the unchanged validate_ledger; on any failure the original ledger stands.
    if _detok and not _single_mode and len(expanded.get('claims',[])) < 6:
        import bounded_repair, claim_recall
        if bounded_repair.CALLS >= bounded_repair.MAX_TOTAL_CALLS - 1:
            _extra=[]   # topic budget is spoken for; the original ledger stands
        else:
            _extra=claim_recall.second_pass(research['topic'],expanded,bank,pages,research.get('do_not_state',[]),_PARA,llm.run)
        if _extra:
            expanded['claims']=expanded['claims']+_extra
            errors=validate_ledger(expanded,pages,paraphrase=_PARA)
            if errors:raise SystemExit('Expanded source ledger rejected after second pass: '+'; '.join(errors))
            save('claim-recall-second-pass.json',{'added':[c['id'] for c in _extra],'claims_total':len(expanded['claims'])})
            save('expanded-ledger.json',{'ledger':expanded,'errors':errors,'_llm':meta,'semantic_status':'unreviewed'})
    # pk 2026-12-05 'yes 1' (GLM option 1): on the discovered path the reel's topic is
    # derived from the ledger's VERIFIED claim sentences (the composer's spoken subset),
    # not the discovery string; the discovery string stays as logged metadata. Both
    # research['topic'] (composer, talking_pass, icons, card, motion, summary) and the
    # saved expanded-ledger.json (content_drift.run D01) carry the same derived value.
    # Zero overlap between the best claim and the discovery string = the onion case one
    # level up: the fact drops, the chain tries the next story.
    if FACT_ID and F and _PARA and not F.get('pinned_script') and expanded.get('claims'):
        import topic_from_claims
        _derived=topic_from_claims.derive_topic(F.get('topic',''),expanded['claims'])
        if not _derived:
            from bounded_repair import StageRejected as _Onion
            raise _Onion('Fact dropped: the verified claims share no content word with the discovery topic %r; the reel would promise one thing and prove another (pk 2026-12-05)' % F.get('topic',''))
        expanded['discovery_topic']=expanded.get('topic') or F.get('topic','')
        expanded['topic']=_derived
        research['discovery_topic']=F.get('topic','')
        research['topic']=_derived
        save('expanded-ledger.json',{'ledger':expanded,'errors':[],'_llm':meta,'semantic_status':'unreviewed'})
    research['claims']=expanded['claims'];research['_llm']=meta
    research['preview_warnings']=expanded.get('preview_warnings',[])
    save('research.json',research)

# main 2026-12-11: a topic whose material cannot fill the body is refused here, before the writer is called, so
# the writer is never asked to pad and a thin topic costs one cheap check instead of a full write. The measured
# failure behind it: an 8-line 64-word draft whose body lines carried no claim, written to reach a length the
# material could not support.
import topic_supply as _supply
_supply_ok, _supply_why = _supply.can_support({'ledger': {'claims': research['claims']}}, lang=LANG)
save('topic-supply.json', {'ok': _supply_ok, 'reason': _supply_why,
                           'claims': len(research['claims']),
                           'distinct': _supply.distinct_propositions({'ledger': {'claims': research['claims']}}),
                           'body_lines': _supply.body_lines(LANG, os.environ.get('KB_NEWS_PATH') or 'reserve'),
                           'path': os.environ.get('KB_NEWS_PATH') or 'reserve'})
if not _supply_ok:
    raise Stop(_supply_why)

# 2. spoken Nepali script
p = f"""{sk('nepali-editor') if LANG == 'ne' else sk('english-script-writer')}
{sk('script-writer')}
{sk('topic-picker')}
Research ledger (facts you may use, nothing else):
{json.dumps({'topic': research['topic'], 'claims': [{'id': c['id'], 'text': c['text']} for c in research['claims']], 'do_not_state': research.get('do_not_state', [])}, ensure_ascii=False)}
{('FACT REEL: open line 1 with the surprising fact itself (say the number), use only the claims needed for this one idea, and approved Nepali terms ' + json.dumps(research.get('nepali_terms', {}), ensure_ascii=False) + ' (use exactly these words for these terms; never guess a Nepali word for a science term). Never state anything in do_not_state. ') if FACT_ID else ''}Write a 20 to 25 second reel script: 5 or 6 short lines, about 45 to 55 Nepali words in total (count them, 45 minimum), written in Devanagari ONLY (write English terms like ChatGPT or Gmail in Devanagari, e.g. च्याटजीपीटी). Line 1 is the hook. The last line is a short useful takeaway, no 'follow/like/subscribe' begging.
Every factual line must list the claim ids it uses; non-factual lines (hook question, takeaway) use [].
{sk('voice-director')}
For each line YOU choose the emotion that fits its meaning, from this list of names with their delivery: {json.dumps(STYLES, ensure_ascii=False)}. Design an arc and vary the emotions, never flat.
{_key_rule}
Reply ONLY JSON: {{"lines":[{{"n":1,"text":"...","claims":["c1"],"emotion":"curious","role":"hook|body|takeaway"}}],"pronunciations":{{"Latin term":"देवनागरी"}},"flags":["lines whose meaning was hard to keep"]}}"""
if LANG == 'en':
    from icon_index import pick as pick_icons
    icon_candidates = pick_icons(research['topic'], limit=6)
    p = f"""{sk('english-script-writer')}
{sk('spoken-style')}
{sk('reel-direction')}
{sk('talking-script')}
{sk('animation-selection')}
{sk('hook-rules')}
{sk('hook-styles')}
{sk('reel-quality')}
{sk('script-rules')}
{sk('card-recipes')}
{sk('card-design')}
{sk('icon-picks')}
Local Phosphor-fill icon suggestions for this topic: {json.dumps(icon_candidates)}. Use these or a verified local name, never invent a name.
Research ledger (facts you may use, nothing else):
{json.dumps({'topic': research['topic'], 'claims': [{'id': c['id'], 'text': c['text'], **({'quotes': [q for x in c.get('sources', []) for q in (x.get('quotes') or ([x['quote']] if x.get('quote') else []))][:4]} if FACT_ID else {})} for c in research['claims']], 'do_not_state': research.get('do_not_state', [])}, ensure_ascii=False)}
{'FACT REEL: use only the claims needed for this one idea, state nothing in do_not_state. STAY INSIDE THE EVIDENCE: every content word of a factual line (any word of 4+ letters) must appear in the text or quotes of a claim that line cites. NUMBERS: keep every number as digits exactly as the quotes write them (9.5, 1960, 500,000, 21-year). Never spell out a number, never write a year as a century or decade, never replace a count with words like a fraction. Keep qualifiers like recorded, detectable and estimated exactly as written. Do not add mechanisms, causes, examples, adjectives, comparisons or any fact from your own knowledge, even true ones. If you run short of lines, rephrase the SAME claim with its own words or ask a short question; never pad with new facts. TALK, DO NOT CAPTION: write it the way a person tells a friend out loud, not as text on a slide. Speak to the viewer (you, imagine, picture this), use contractions (its, thats, heres, written the way you say them), vary sentence length, join ideas with spoken connectors (so, and, which means, the thing is), and let one short reaction line follow a fact, at most one per reel. PLAY THE PRESENTER (skills/voice-director/presenter.md): open on a small question, put a number in the second clause of a sentence the viewer already accepts (never the first word of a line), set the scene before naming a technical term, and let the surprise come from the fact rather than from the voice climbing. Repeat the key term instead of reaching for a synonym, and never stack two spoken connectors in a row. Speak to the viewer only on lines that carry no fact: a line with a claim speaks in the third person. That spoken glue carries no fact of its own: facts, numbers and cause-and-effect stay exactly inside the quotes. ' if FACT_ID else ''}Write a reel script in plain spoken ENGLISH: follow the active length brief appended below (default6 lines,50-60 words when no length brief is given). Line1 is a separate short hook of2-7 words and at most48 characters; body lines may be7-12 words. Prefer a short honest topic question over forcing a long fact into the opening. The last line is a sensible question about the viewer's experience with this topic, not a generic follow/share request or invented scientific connection.
Every factual line, including a factual hook or closing, must list its supporting claim ids. Only a genuinely non-factual question may use [].
Voice direction: choose one emotion per line from the list below. Style strings are short English directions. The line text is read verbatim.
For each line YOU choose the emotion that fits its meaning, from this list of names with their delivery: {json.dumps(STYLES, ensure_ascii=False)}. Design an arc and vary the emotions, never flat.
{_key_rule}
Also design the top card for this reel as the "card" object (schema in the card recipes above): only icons from the allowed list, every number, row and the stamp cite claim ids and use only words and numbers from those claims.
Reply ONLY JSON: {{"lines":[{{"n":1,"text":"...","claims":["c1"],"emotion":"curious","role":"hook|body|takeaway"}}],"hook_style":"curiosity|bold|story|value|question","card":{{"template":"beats","title":"...[[word]]...","tag_icon":"heart","kicker":"Science fact","number":3,"number_label":"","number_sub":"","number_claims":["c1"],"rows":[{{"icon":"heart","left":"","right":"","badge":"","badge_icon":"lightning","claims":["c1"]}}],"stamp":"","stamp_claims":["c1"]}},"pronunciations":{{}},"flags":["lines whose meaning was hard to keep"]}}"""
PINNED = F.get('pinned_script') if FACT_ID else None
COMPOSED = bool(FACT_ID and F and (F.get('official_ledger') or F.get('nasa_ledger')) and LANG == 'en' and not PINNED)
if PINNED:      # reviewed script of this approved fact (words, claim ids, emotions, card): no writer request, the validator still checks everything
    script, m = json.loads(json.dumps(PINNED)), {'provider': 'pinned', 'model': 'fact pack', 'role': 'script', 'note': 'reviewed lines from assets/facts/fact_pack.json, no model request'}
elif COMPOSED:  # deterministic composer (pk 2026-11-29 "Build it"): script built from ledger quotes, no model words; validators still check everything
    import fact_composer
    script, m = fact_composer.compose(research), {'provider': 'composer', 'model': 'none', 'role': 'script', 'note': 'deterministic from ledger quotes, no model request'}
else:
    if LANG == 'en':
        from spoken_contract import CONTRACT, LONG_CONTRACT
        p += '\n'+CONTRACT
        if MIN_SECONDS: p += '\n'+_long_contract_text()
    else:
        # 2026-12-12: the opening contract was English-only, so a Nepali writer was told the hook's shape by nothing
        # and wrote the headline (run 48934450301). Same numbers, said in the language it writes in, with an example
        # of a headline and an example of a spoken beat.
        from spoken_contract import CONTRACT_NE
        p += '\n'+CONTRACT_NE
    if MIN_SECONDS and LANG=='en':
        from compact_story_prompts import writer as compact_writer
        p=compact_writer(research,list(STYLES))
    # 2026-12-12 (main, under pk's 'stop bringing me decisions'): the news body carries FOUR propositions, not six, and
    # the shape instruction has to match the material or the writer fills the gap with filler. The 30 seconds and 75-95
    # words do not move: the same words go into fewer, fuller sentences.
    if (os.environ.get('KB_NEWS_PATH') or '') == 'news':
        # 2026-12-12 (main, 12:26): the writer kept using four of the pack's eight propositions and landing at 54-62
        # words against a floor of 65. It is not short of material. Six propositions, one body line each, with a hook
        # and a closing, is eight lines and lands inside the band without touching the number.
        p += ('\nNEWS SHAPE: the body carries SIX distinct propositions, one per line, each from the ledger - the pack '
              'has eight, so use six of them. With the hook and the closing that is eight spoken lines. Never pad, '
              'never split one proposition across two lines to reach a count, and never add a fact the ledger does '
              'not state.')
        # 2026-12-12, run 48938122029: "fewer fuller sentences" was read as fewer SHORT sentences - the writer returned
        # five lines and 39 words against a validator that wants 6 to 11 lines and 65 to 85 words, so a good script
        # died on length alone. The shape note now states the line count and the word band, taken from word_band so
        # the prompt cannot drift from the check that measures it.
        import word_band as _wb
        p += '\n' + _wb.news_length_brief(LANG)
        # 2026-12-12, run 48943795926: the script passed the validator and the presenter gate then refused it because the
        # closing was the writer's own question instead of the frozen sign-off. The rule is real (the close is the same
        # words on every reel), so the prompt now states it with the exact words, taken from the same constant the gate
        # checks against.
        if LANG == 'ne':
            import frozen_lines_ne as _fl
            p += ('\nCLOSING: the last line must be exactly this frozen sign-off, word for word, with no claim id: '
                  '"' + _fl.SIGNOFF_NE + '"')
        if any(len(c.get('sources',[]))==1 for c in research['claims']):
            # Tier B (pk 2026-12-04 'do that'): a claim backed by one official whitelisted
            # source is spoken with attribution.
            p+='\nIf a claim cites one official source, speak that line with attribution naming the source (for example "NASA says ...").'
        import viral_rules
        p+='\n'+viral_rules.VIRAL_BRIEF
        p+='\nBRAND RULES (pk 2026-12-04; most are also hard-checked by code elsewhere): '+json.dumps(json.loads((HERE/'assets'/'brand_rules.json').read_text())['rules'],ensure_ascii=False)
        import os
        chosen_hook=None
        _hook_hint=''
        _forced_hook=os.environ.get('KB_FORCE_HOOK','').strip()
        if _forced_hook:
            # pk 2026-12-11 via main: a directed hook replaces the fanout for this run. It is used word for
            # word on line 1 and every check below still judges it. If it cannot pass, the run stops and says
            # so: a directed hook that is silently swapped for a label line is worse than a failed run.
            chosen_hook={'text':_forced_hook,'claim':'','forced':True}
        elif os.environ.get('KB_HOOK_FANOUT','1')=='1':
            # GLM plan part 4 (pk 2026-12-04 'fix'): candidate hooks first, code-filtered; none left = writer runs as before.
            from hook_fanout import fanout
            _fo=fanout(research,lambda pr:llm.run('hook_ideas',pr,temperature=0.7),out_path=str(out/'hook-fanout.json'))
            chosen_hook=_fo[0] if _fo else None
        if chosen_hook and chosen_hook.get('forced'):
            _hook_hint=('\nLINE 1 (hook): use this exact hook, word for word: "'+chosen_hook['text']+'" - change not one '
                        'word of it. It is a genuine question, so it carries no claim id; the evidence belongs on the '
                        'lines after it, and those lines must make the viewer need the answer.')
            p+=_hook_hint
        elif chosen_hook:
            # GLM 2026-12-05: the kept hook carries the claim it was built from; the writer must
            # cite that claim on line 1, so drift and quote-support judge the right pool.
            _hook_hint='\nLINE 1 (hook): use this exact hook, word for word: "'+chosen_hook['text']+'" and cite claim '+chosen_hook['claim']+' on line 1'
            p+=_hook_hint
    if MIN_SECONDS and LANG=='en':
        import os
        from trend_hooks import prompt_hint
        report_path=os.environ.get('KB_TREND_REPORT')
        if report_path:
            p+='\nOptional trend-inspired structure, never a fact source: '+prompt_hint(json.loads(Path(report_path).read_text()))
    if MIN_SECONDS and LANG=='en':
        from bounded_repair import generate, StageRejected, topic_calls, TOPIC_CALL_BUDGET
        from strict_evidence import normalize_script
        from spoken_contract import check
        from two_step_script import unsupported_guarantees,digit_drift,quote_support_errors
        # pk 2026-12-08 GLM writer fix part 2: the deterministic pre-validator filter. Before the
        # existing checks, every single-claim script line's numbers, qualifiers, entities and content
        # words must come from the claim's own two quotes (number identity via the validator's own
        # claim_disagreement normalization). Over-blocks rather than invents; the repair loop gets
        # the exact offending bit, and the existing repair cap stays the hard stop (no third repair).
        _single_quotes=single_claim_mode._fact_quotes(F) if _single_mode else []
        if _single_mode:
            p+='\nSINGLE-CLAIM FACT: script ONLY claim c1. Hooks and narration may not add any number, qualifier, entity or fact that is not in c1\'s source quotes; reword the claim, never extend it.'
        def _wcheck(value,force_hook=True):
            # GLM 2026-12-05 (pk: 'Ask glm how to fix it for any new reel in future'): the writer
            # now faces the SAME per-cited-claim quote-support check the humanizer always applied
            # (quote_support_errors, controlled paraphrase on the discovered path). Unsupported
            # words are repaired here, while the topic still has call budget, instead of killing
            # the story at the humanizer fallback (run 47374278688 M01: 'only','first','about','Earth').
            errs=check(value['lines'],long_form=True)+_wiki_markup_errors(value['lines'])+_readability_errors(value['lines'])+unsupported_guarantees(value['lines'],research['claims'])+digit_drift(value['lines'],research['claims'])+_drift_errs(value['lines'],research['claims'])+quote_support_errors(value['lines'],research['claims'],paraphrase=_PARA)+_viral_writer_errors(value['lines'])+_fixed_lines_errors(value['lines'])
            _bad_emo=[l for l in value['lines'] if str(l.get('emotion') or '').strip() not in _EMO_KEYS]
            if _bad_emo:
                errs+=['line %s: emotion %r is not one of the allowed keys; use exactly one of: %s'
                       % (l.get('n'), l.get('emotion'), ', '.join(_EMO_KEYS)) for l in _bad_emo]
            if _single_mode:
                errs+=['single-claim: '+e for e in single_claim_mode.filter_errors(value['lines'],_single_quotes)]
            if force_hook and chosen_hook and value['lines'] and value['lines'][0].get('text','').strip()!=chosen_hook['text']:
                errs+=['line 1: hook must be the chosen fan-out hook exactly']
            return errs
        script,m=None,None;_werr=None
        # pk 2026-12-05 'yes 1': reserve ONE topic call for the talking pass. A writer that
        # burns all TOPIC_CALL_BUDGET calls leaves talking_pass at 0 when the composed
        # fallback takes over, and the reel ships fully verbatim (today's no-video runs).
        # The writer now gets at most TOPIC_CALL_BUDGET-1 calls across both its stages.
        # 2026-12-16 (pk via main, 'make it run'): on the news path the talking pass needs its own room
        # (one call plus its two repairs), so three calls are held back there instead of one. Reserve is unchanged.
        _wreserve=3 if (os.environ.get('KB_NEWS_PATH') or '') == 'news' else 1
        try:
            # A forced hook gets one repair, reserving the topic's remaining calls for the
            # hook-free escape below (TOPIC_CALL_BUDGET=3 default: 2 calls here, 1 there):
            # when the forced hook itself cannot pass, more repairs on it are wasted calls.
            if topic_calls()<TOPIC_CALL_BUDGET-_wreserve:
                script,m=generate('writer',p,lambda prompt:llm.run('script',prompt),
                    lambda value:_wcheck(value),
                    normalize=normalize_script,log_path=out/'repair-log.json',
                    max_repairs=max(0,min(1 if chosen_hook else 6,TOPIC_CALL_BUDGET-topic_calls()-_wreserve-1)))
            else:
                raise StageRejected('writer skipped: the topic\'s last call is reserved for the talking pass (pk 2026-12-05)')
        except StageRejected as _we:
            # GLM 2026-12-05 hook escape: a forced hook that cannot pass must not cost the
            # whole topic. One retry WITHOUT the forced hook, only while topic calls remain
            # above the talking-pass reserve. Nothing is loosened: the writer's own hook
            # then faces every check above (run 47374278688: forced hook 'changes' vs quote
            # 'change' burned the topic's whole call budget).
            _werr=_we
            if chosen_hook and not chosen_hook.get('forced') and topic_calls()<TOPIC_CALL_BUDGET-_wreserve:
                p=p.replace(_hook_hint,'')
                try:
                    script,m=generate('writer',p,lambda prompt:llm.run('script',prompt),
                        lambda value:_wcheck(value,force_hook=False),
                        normalize=normalize_script,log_path=out/'repair-log.json',
                        max_repairs=max(0,min(2,TOPIC_CALL_BUDGET-topic_calls()-_wreserve-1)))
                except StageRejected as _we2:_werr=_we2
        # 2026-12-12 (main): one second ask when length is the only failure. The band does not move.
        if script and (os.environ.get('KB_NEWS_PATH') or '') == 'news':
            import length_reask as _lr
            if _lr.needed(script.get('lines') or [], LANG) and topic_calls() < TOPIC_CALL_BUDGET:
                try:
                    _s2, _m2 = llm.run('script', _lr.ask_text(p, script['lines'], LANG), shape=_EMO_SHAPE)
                    _s2 = normalize_script({'lines': _lr.lines_from(_s2)}) if _lr.lines_from(_s2) else None
                    if _s2:
                        summary('## LENGTH RE-ASK: first draft %d words, outside the band; asked once more.'
                                % _lr.count(script['lines']))
                        script, m = _s2, _m2
                except Exception as _le:
                    summary('## LENGTH RE-ASK failed: ' + repr(_le)[:200])
        if script is None:
            # pk 2026-12-05 'do best': the model writer failed on an ADMITTED fact (its ledger
            # already passed the evidence gate). Build the script from the ledger's source
            # sentences with code - the composed path pk approved 2026-11-29 - instead of
            # skipping the story. Hooks/closers stay code-picked; talking_pass and every
            # downstream gate (writer-check, contract, validator, buffer) apply unchanged.
            import fact_composer
            script,m=fact_composer.compose(research),{'provider':'composer','model':'none','role':'script','note':'writer-failure fallback: deterministic from ledger quotes, no model request (pk 2026-12-05): '+str(_werr)[:160]}
            COMPOSED=True
    else:
        script, m = llm.run('script', p, shape=_EMO_SHAPE)
from strict_evidence import normalize_script
script=normalize_script(script)
# pk 2026-12-11 via main: a directed hook is PLACED here, not merely asked for. The model was told to use it
# word for word and shipped a label line instead (run 48687955037: KB_FORCE_HOOK was set and line 1 still came
# out "The Brine Pool and other brine lakes"), because a repair or the composer fallback can quietly drop it.
# Placing it in code and letting every gate below judge it keeps the checks in charge: if the hook cannot pass
# the contract, the drift check or the validator, the run stops and names the gate that refused it.
_FORCED_HOOK=os.environ.get('KB_FORCE_HOOK','').strip()
if _FORCED_HOOK and script.get('lines'):
    _old_hook=script['lines'][0].get('text','')
    if _old_hook.strip()!=_FORCED_HOOK:
        script['lines'][0]['text']=_FORCED_HOOK
        save('directed-hook.json',{'hook':_FORCED_HOOK,'replaced':_old_hook,
            'claims_kept':list(script['lines'][0].get('claims') or []),
            'note':'directed hook placed by code (pk 2026-12-11 via main); writer-check, contract, drift, validator and the Nepali stage all still judge it'})
if MIN_SECONDS and LANG=='en':
    from spoken_contract import check
    from two_step_script import unsupported_guarantees,digit_drift,quote_support_errors
    errors=check(script['lines'],long_form=True)+unsupported_guarantees(script['lines'],research['claims'])+digit_drift(script['lines'],research['claims'])+_drift_errs(script['lines'],research['claims'])
    if COMPOSED: errors+=_viral_composed_errors(script['lines'])
    if COMPOSED: errors+=_viral_composed_errors(script['lines'])+_readability_errors(script['lines'])   # run 48423792547: a composed last-resort script shipped a hook line that line 2 repeated verbatim, made a voice, and died at the timeline step. Readability is shape-only, never truth, so it applies to code-built scripts too.
    elif not PINNED: errors+=_wiki_markup_errors(script['lines'])+_readability_errors(script['lines'])+_viral_writer_errors(script['lines'])+quote_support_errors(script['lines'],research['claims'],paraphrase=_PARA)  # GLM 2026-12-05: writer-path scripts only; PINNED stays pk-approved, COMPOSED is verbatim by construction
    if not COMPOSED: errors+=_fixed_lines_errors(script['lines'])
    # 2026-12-12: a draft that is ONLY short gets one or two evidence-backed lines added by code, because the
    # writer's own word count is fabricated (it reported 82 and 86 while writing 72). Every other error still
    # refuses immediately, and each added line faces the same per-line checks the writer faces.
    # 2026-12-12 (run 48869687339): the 72-word draft is the COMPOSER's, not the writer's. The writer was
    # rejected twice (fixed-line and sign-off rules, then 98 words on the retry) and the composed fallback
    # lands at 72 every time, so the repair has to cover composed scripts too.
    if not PINNED and errors:
        import length_repair
        if length_repair.is_short_band_error(errors):
            from spoken_contract import check as _band_check
            import word_band as _wb

            def _line_errors(line):
                # Judge the line INSIDE the script it will live in: a whole-script rule (the fixed sign-off,
                # the opening shape, the band) is only meaningful against the whole script, and the script
                # already fails one of them (that is why we are here). So the line is refused only for an
                # error it INTRODUCES, plus the band, which the repair exists to fix.
                candidate = length_repair.insert_line(script, line)
                e = (check(candidate['lines'], long_form=True)
                     + unsupported_guarantees(candidate['lines'], research['claims'])
                     + digit_drift(candidate['lines'], research['claims'])
                     + _drift_errs(candidate['lines'], research['claims'])
                     + _readability_errors(candidate['lines'])
                     + _wiki_markup_errors(candidate['lines'])
                     + quote_support_errors(candidate['lines'], research['claims'], paraphrase=_PARA)
                     + (_viral_composed_errors(candidate['lines']) if COMPOSED else [])
                     + ([] if COMPOSED else _fixed_lines_errors(candidate['lines'])))
                before = {str(x) for x in errors}
                return [str(x) for x in e
                        if str(x) not in before and 'words before voice' not in str(x)]

            script, _added, _notes = length_repair.add_lines(
                script, research, lambda pr: llm.run('script', pr, shape='{"text":"","claims":["c1"]}'), _line_errors,
                band_floor=_wb.band(LANG)[0], save=lambda sc: save('length-repair.json', sc))
            save('length-repair-log.json', {'added': _added, 'notes': _notes,
                                            'words': length_repair.word_count(script['lines'])})
            errors = (check(script['lines'], long_form=True)
                      + unsupported_guarantees(script['lines'], research['claims'])
                      + digit_drift(script['lines'], research['claims'])
                      + _drift_errs(script['lines'], research['claims'])
                      + _readability_errors(script['lines'])
                      + _wiki_markup_errors(script['lines'])
                      + _viral_writer_errors(script['lines'])
                      + quote_support_errors(script['lines'], research['claims'], paraphrase=_PARA)
                      + _fixed_lines_errors(script['lines']))
    save('writer-check.json',{'ok':not errors,'errors':errors})
    if errors:raise SystemExit('Writer rejected before humanizer/voice: '+'; '.join(errors))
script['_llm'] = m
save('script.json', script)

# 3. humanizer
p = f"""{sk('humanizer')}
You are a humanizer for spoken Nepali. Rewrite the lines below so they sound like a friendly young Nepali creator talking to a friend, not like a translation or a news bulletin.
Keep: the same number of lines, every claim id list, every fact and number exactly, the emotion field, Devanagari only. Do not add facts or slang you are not sure about. Short breath-length sentences. Use natural fillers sparingly (हेर्नुस्, ल, ए).
Input: {json.dumps(script['lines'], ensure_ascii=False)}
Reply ONLY JSON: {{"lines":[{{"n":1,"text":"...","claims":[...],"emotion":"...","role":"..."}}]}}"""
if LANG == 'en':
    p = f"""{sk('english-humanizer')}
{sk('spoken-style')}
{sk('reel-direction')}
{sk('talking-script')}
{sk('animation-selection')}
You are a humanizer for spoken English. Rewrite the lines below so they sound like a friendly person telling a friend, not like a textbook. Keep: the same number of lines, every claim id list, every fact and number exactly, the emotion field. Numbers stay digits exactly as the input lines have them; never spell out a number and never turn a year into a century or decade. Keep qualifiers like recorded and detectable. Do not add facts, jokes or slang you are not sure about. Short breath-length sentences, contractions are fine, plain Latin letters only. It must sound like a person talking to a friend, not like a slide caption: speak to the viewer (you, imagine), use spoken connectors (so, and, which means, the thing is), and avoid stiff noun-phrase lines. Spoken glue carries no new fact.
Input: {json.dumps(script['lines'], ensure_ascii=False)}
Reply ONLY JSON: {{"lines":[{{"n":1,"text":"...","claims":[...],"emotion":"...","role":"..."}}]}}"""
if PINNED:
    human, m = {'lines': json.loads(json.dumps(script['lines']))}, {'provider': 'pinned', 'note': 'humanizer skipped, wording is deterministic'}
elif COMPOSED:
    # Talking pass (pk 2026-11-29 "AI reading, not talking"): spoken reword of the
    # composed verbatim lines, bounded, with per-line verbatim fallback. Never skips:
    # the talking rule must reach code-built scripts too.
    import talking_pass
    human, m, _talk_report = talking_pass.talk(script, research['claims'], llm.run, topic=research['topic'], log_path=out / 'repair-log.json', long_form=bool(MIN_SECONDS))
    save('talking-pass.json', {'report': _talk_report, '_llm': m})
    # Edge-only spoken glue (GLM lever 2; pk 2026-12-05 10:04 PM 'Yes I like it' via main):
    # whitelisted content-free connectors at body-line edges AFTER the talking pass, so the
    # quoted core it rewords stays one contiguous verbatim span and glue never reaches the
    # humanizer's checks. Word/breath caps enforced inside decorate; drift strips it.
    import edge_glue
    edge_glue.decorate(human['lines'], topic=research['topic'])
else:
    if LANG == 'en':
        from spoken_contract import CONTRACT, LONG_CONTRACT
        p += '\n'+CONTRACT
        if MIN_SECONDS: p += '\n'+_long_contract_text()
    else:
        # 2026-12-12: the opening contract was English-only, so a Nepali writer was told the hook's shape by nothing
        # and wrote the headline (run 48934450301). Same numbers, said in the language it writes in, with an example
        # of a headline and an example of a spoken beat.
        from spoken_contract import CONTRACT_NE
        p += '\n'+CONTRACT_NE
    if MIN_SECONDS and LANG=='en':
        from compact_story_prompts import humanizer as compact_humanizer
        p=compact_humanizer(script['lines'],research)
        # pk 2026-12-04 'Yes lose' STRICT WORD RULE moved into compact_story_prompts.humanizer
        # (GLM 2026-12-05 fix 4): the drop-only word rule is now in the prompt on ALL paths.
        def human_errors(value):
            # GLM 2026-12-05: the shared quote_support_errors (identical semantics to the inline
            # loop it replaces: strict on numbers/units/dates/names/negation/hedges/absolutes on
            # the discovered path, full_quote_support(min_quotes=1) elsewhere). One source of
            # truth with the writer's checker, so a writer-passed script always passes the
            # un-humanized fallback below.
            from two_step_script import quote_support_errors
            # live run 47381877146 (2026-12-04): the humanizer rewrote line 1 into a 'did'
            # opener and stretched an uncited line to 13 words; its checker never faced
            # _viral_writer_errors, so the introductions died at the post-humanizer contract
            # block (M02) with no repair loop left. Same fix-1 principle: the stage that can
            # still repair faces the check; the post-humanizer gate is unchanged.
            errors=check(value['lines'],long_form=True)+_wiki_markup_errors(value['lines'])+_readability_errors(value['lines'])+unsupported_guarantees(value['lines'],research['claims'])+digit_drift(value['lines'],research['claims'])+_drift_errs(value['lines'],research['claims'])+quote_support_errors(value['lines'],research['claims'],paraphrase=_PARA)+_viral_writer_errors(value['lines'])+_fixed_lines_errors(value['lines'])
            if len(value['lines'])!=len(script['lines']):return errors+['Humanizer changed line count']
            for original,new in zip(script['lines'],value['lines']):
                if original['claims']!=new['claims']:errors.append('Humanizer changed claim IDs')
                if re.findall(r'\d+(?:\.\d+)?',original['text'])!=re.findall(r'\d+(?:\.\d+)?',new['text']):errors.append('Humanizer changed numbers')
            return errors
        try:
            from bounded_repair import StageRejected as _SR
            human,m=generate('humanizer',p,lambda prompt:llm.run('humanizer',prompt,temperature=0.5),human_errors,max_repairs=5,
                normalize=lambda v:normalize_script(v,script['lines']),log_path=out/'repair-log.json')
        except _SR as _he:
            # pk 2026-12-04 'do that': humanizer failure falls back to the un-humanized lines.
            _fb=human_errors(script)
            if _fb: raise _SR('humanizer rejected and the un-humanized fallback also fails quote support: '+'; '.join(_fb[:4]))
            human,m=script,{'provider':'fallback','role':'humanizer','note':'humanizer rejected; using the un-humanized script lines (pk 2026-12-04): '+str(_he)[:120]}
            # pk 2026-12-05 ('do best', GLM per-line fallback): before the wholesale fallback,
            # rescue each humanized line that passes EVERY check as part of the mix; failing
            # lines revert to the writer's line. Zero extra calls; the mix is re-validated
            # after every accepted swap, so the result passes exactly what the fallback passed.
            from bounded_repair import salvage as _salvage
            try:_last=normalize_script(json.loads(json.dumps(getattr(_he,'value',None))))
            except Exception:_last=None
            _mixed,_kept=_salvage(script['lines'],_last,human_errors,match_by_n=True)
            if _mixed and _kept:
                human,m=_mixed,{'provider':'fallback','role':'humanizer','note':'humanizer rejected; per-line salvage kept %d line(s) passing every check, the rest stay the un-humanized writer lines (pk 2026-12-05): %s'%(_kept,str(_he)[:100])}
    else:
        from bounded_repair import generate
        # 2026-12-12 (main): ONE call out of the writer's allowance is held for the final length ask. The humanizer's
        # repair loop was spending the topic's last calls (run 48944258793: four humanizer calls, then "Topic3
        # text-generation-call budget exhausted" and the length ask skipped for want of a call). Total stays three.
        from bounded_repair import TOPIC_CALL_BUDGET as _TCB, topic_calls as _tcalls
        _hmax = min(2, max(0, _TCB - _tcalls() - 1))
        import humanizer_guard as _hg2
        def human_errors_default(value):
            errors=[]
            if len(value['lines'])!=len(script['lines']):return ['Humanizer changed line count']
            for original,new in zip(script['lines'],value['lines']):
                if original['claims']!=new['claims']:errors.append('Humanizer changed claim IDs')
                if re.findall(r'\d+(?:\.\d+)?',original['text'])!=re.findall(r'\d+(?:\.\d+)?',new['text']):errors.append('Humanizer changed numbers')
            # the band is measured on the lines the validator will see, so the stage that shortens them faces it here
            _bb = _hg2.below_band(script['lines'], value['lines'], LANG)
            if _bb: errors.append(_bb)
            return errors
        human,m=generate('humanizer',p,lambda prompt:llm.run('humanizer',prompt,temperature=0.8),human_errors_default,max_repairs=_hmax,
            normalize=normalize_script,log_path=out/'repair-log.json')
human=normalize_script(human)
lines = human['lines']
if len(lines)!=len(script['lines']):raise SystemExit('Humanizer changed line count; no voice')
for a, b in zip(script['lines'], lines):          # do not launder altered metadata
    if a.get('n')!=b.get('n') or a.get('claims')!=b.get('claims'):
        raise SystemExit('Humanizer changed line identity or claim IDs; no voice')
    if re.findall(r'\d+(?:\.\d+)?',a['text']) != re.findall(r'\d+(?:\.\d+)?',b['text']):
        raise SystemExit('Humanizer changed numeric wording; no voice')
    b['emotion'], b['role'] = a['emotion'], a.get('role', '')
if LANG == 'ne':
    # 2026-12-12 (main): a frozen line is frozen through every stage, not only the writer. Run 48944258793: the
    # writer's close was exactly the frozen sign-off and the humanizer rewrote it into a different question, which
    # the pre-voice gate refuses. The gate does not move; the humanizer gets the frozen text put back.
    import humanizer_guard as _hg
    _restored = _hg.restore_frozen(script['lines'], lines)
    if _restored:
        summary('## Frozen Nepali line restored after the humanizer\n' + ', '.join('line %s' % n for n in _restored))
if str(m.get('provider')) == 'fallback' or 'writer-failure fallback' in str(m.get('note', '')):
    summary('Script fallback fired: ' + str(m.get('note', ''))[:300])
# pk 2026-12-10 (main, "wire everything"): the Nepali spoken pass is a normal writer step for every Nepali reel,
# not an optional extra. Approved lines stay frozen: only lines with no approved text are re-derived.
if LANG == 'ne':
    import talking_pass_ne
    _appr_path = Path(os.environ.get('KB_NE_APPROVED', str(HERE / 'assets/voice/approved_lines.json')))
    _appr = json.loads(_appr_path.read_text(encoding='utf-8')) if _appr_path.exists() else {}
    # 2026-12-16 (pk via main, 'make it run'): keep_digits=True. Every other Nepali stage already requires digit
    # identity (nepali_repair, prevoice_gates), but this call did not, so the pass told the model "write the
    # number the way it is said" and then rejected the rewrite for changing २०७२ into words. Both answers were
    # refused, which is why news-69025662 could never converge however many calls it got.
    _ne_lines, _ne_report = talking_pass_ne.talk(lines, llm.run, approved=_appr, keep_digits=True, log_path=str(out / 'repair-log-ne.json'))
    lines = _ne_lines
    save('talking-pass-ne.json', {'report': _ne_report, 'approved': sorted(_appr, key=str)})
    _debt = talking_pass_ne.register_debt(_ne_report)
    if _debt:
        summary('## Register debt (approved copy)\n' + '\n'.join(_debt))
        print('\n'.join(_debt), flush=True)
    summary('## Nepali talking pass\n' + '\n'.join('%s. [%s] %s' % (r['n'], r['kept'], r['text']) for r in _ne_report))

# pk 2026-12-10: an unknown emotion key is a hard stop, not a silent remap (the old EMO_FIX map is gone).
# The arc rules are repaired offline first; whatever still breaks them stops the run before any voice.
from emotion_rules import enforce as _enforce_emotions, names_from_claims as _names_from_claims
def _budget_left():
    """Whether the topic still has a model call to spend. topic_calls/TOPIC_CALL_BUDGET live inside the writer block's
    scope, so outside it they are simply absent (run 48942435768: NameError). The budget is a courtesy limit, not a
    gate, so an absent one counts as available."""
    try:
        return topic_calls() < TOPIC_CALL_BUDGET
    except NameError:
        return True


def _emotion_pass(lines):
    return _enforce_emotions(lines, STYLES, names=_names_from_claims(research.get('claims')))


try:
    lines, _emo_report = _emotion_pass(lines)
except SystemExit as _ee:
    # 2026-12-12: EmotionError IS a SystemExit, so this has to catch SystemExit - my first version caught Exception
    # and never fired (run 48940260086 died on the same key with no ask in the log).
    # An invented key is a hard stop and stays one (no silent remap). What the writer gets is the same treatment as the
    # word band: told the exact list and asked once. Runs 48935975224, 48939814179 and 48940260086 all died on
    # "emotion 'concerned' is not in assets/voice/styles.json" after the prompt had merely listed the keys.
    if 'is not in assets/voice/styles.json' not in str(_ee) or not _budget_left():
        summary('Emotion plan blocked the run: ' + str(_ee)[:600])
        raise
    import emotion_rules as _er
    # 2026-12-12 (audit): this call was invisible to the topic budget
    import bounded_repair as _br_k
    _br_k.spend('emotion-key-ask')
    _ans, _am = llm.run('hook_ideas', _er.key_fix_prompt(lines, STYLES), temperature=0.0,
                        shape='{"emotions":[{"n":1,"emotion":""}]}')
    _ans = dict(_ans or {}, keys=set(k for k in STYLES if not k.startswith('_')))
    lines = _er.apply_keys(lines, _ans)
    summary('## EMOTION KEY ASK: the draft used a key outside the list; asked once with the list, words unchanged.')
    try:
        lines, _emo_report = _emotion_pass(lines)
    except SystemExit as _emo_stop:
        summary('Emotion plan blocked the run after the key ask: ' + str(_emo_stop)[:600])
        raise
save('emotions-check.json', _emo_report)
emo_warn = ['emotion line %s: %s -> %s (%s)' % (c['n'], c['from'], c['to'], c['why']) for c in _emo_report['changes']]
if emo_warn:
    summary('## Emotion pass\n' + '\n'.join(emo_warn))
if LANG == 'en':
    from spoken_contract import check
    contract_errors=check(lines, long_form=bool(MIN_SECONDS))
    from two_step_script import unsupported_guarantees
    contract_errors+=unsupported_guarantees(lines,research['claims'])
    if COMPOSED: contract_errors+=_viral_composed_errors(lines)
    elif not PINNED: contract_errors+=_viral_writer_errors(lines)
    save('spoken-contract.json',{'ok':not contract_errors,'errors':contract_errors,'limits':'format/specific-pattern guard, not semantic approval'})
    if contract_errors:raise SystemExit('Spoken contract rejected before voice: '+'; '.join(contract_errors))
save('script_humanized.json', {'_llm': m, 'lines': lines, 'pronunciations': script.get('pronunciations', {})})

# 4. hook score
p = f"""{sk('hook-scorer')}
Score ONLY the first line of this reel as the hook. Score each criterion 0, 1 or 2: clarity, curiosity, nepal_relevance, payoff, speakable.
Hook: {lines[0]['text']}
Whole script (to check the hook does not promise more than it delivers): {' | '.join(l['text'] for l in lines)}
Reply ONLY JSON: {{"scores":{{"clarity":0,"curiosity":0,"nepal_relevance":0,"payoff":0,"speakable":0}},"reasons":{{"clarity":"..."}},"misleading":false,"misleading_reason":""}}"""
if LANG == 'en':
    p = f"""{sk('hook-scorer')}
Score the opening and review ALL script lines for unsupported claims, altered qualifiers/numbers, repetition and a closing question that makes no sense. Set misleading=true for any unsupported implication or nonsensical closing, with a reason. Compare facts against this ledger: {json.dumps(research['claims'], ensure_ascii=False)}.
Score each opening criterion0,1 or2: clarity, curiosity, nepal_relevance (here: universal appeal, would a general viewer care), payoff, speakable. Use the key name nepal_relevance exactly.
Hook: {lines[0]['text']}
Whole script (to check the hook does not promise more than it delivers): {' | '.join(l['text'] for l in lines)}
Reply ONLY JSON: {{"scores":{{"clarity":0,"curiosity":0,"nepal_relevance":0,"payoff":0,"speakable":0}},"reasons":{{"clarity":"..."}},"misleading":false,"misleading_reason":""}}"""
if MIN_SECONDS:
    p+='\nAlso return claim_checks: one object for EVERY line with n, supported:boolean, reason. Compare each entire spoken proposition with its cited quotes. Unsupported stronger scope, causal leaps or guarantees must be false, even when a claim ID exists. Uncited hook/closing must be a genuine nonfactual question. Do not approve garlic-without-crying from a chemical-difference claim. Judging style is not evidence verification.'
if MIN_SECONDS and LANG=='en':
    from compact_story_prompts import review as compact_review
    p=compact_review(lines,research)
elif LANG == 'en':
    # Rubric anchors (GLM glm10 Decision 2; compact_review already appends them on the
    # MIN_SECONDS+en path). Off unless the workflow sets KB_HOOK_ANCHORS=1.
    import os
    if os.environ.get('KB_HOOK_ANCHORS') == '1':
        from compact_story_prompts import HOOK_ANCHORS
        p += HOOK_ANCHORS
hook, m = llm.run('hook', p, temperature=0.2, shape='{"scores":{},"reasons":{},"misleading":false}')
hook['_llm'] = m
hook['style'] = script.get('hook_style')   # pk 2026-12-04 Hook book: which of the 5 styles the writer picked
hook['total'] = sum(hook['scores'].values())
save('hook.json', hook)
# Hook rotation (GLM 2026-12-05, relayed by main): ONE swap to the next composer candidate
# plus ONE re-score when the first hook lands under the validator's 7/10 bar. The bar is
# untouched: the alternate passed contract+viral+drift+topic+hook-uniqueness at compose
# time, is re-checked here, and the validator still rejects the final hook below 7.
if COMPOSED and MIN_SECONDS and LANG == 'en' and hook.get('total', 0) < 7 and script.get('alternates'):
    # rediumvex workflow tip (MIT, pk 'and everything from it' 2026-12-05): the strongest two hooks
    # are from different forms. When the first hook failed, try the first alternate of the OTHER
    # form (question vs statement); fall back to the composer's order when forms don't vary.
    _q0 = lines[0]['text'].rstrip().endswith('?')
    _alts = list(script['alternates'])
    _other = [a for a in _alts if a and a[0].get('text', '').rstrip().endswith('?') != _q0]
    for alt0 in (_other[:1] or _alts[:1]):
        alt = [dict(l) for l in alt0]
        alt_errs = (check(alt, long_form=True) + unsupported_guarantees(alt, research['claims'])
                    + _viral_composed_errors(alt) + _drift_errs(alt, research['claims']) + _readability_errors(alt))
        if alt_errs:
            save('hook-rotation.json', {'tried': True, 'swapped': False, 'alternate_errors': alt_errs})
            continue
        hook2, m2 = llm.run('hook', compact_review(alt, research), temperature=0.2, shape='{"scores":{},"reasons":{},"misleading":false}')
        hook2['_llm'] = m2
        hook2['style'] = script.get('hook_style')
        hook2['total'] = sum(hook2['scores'].values())
        if hook2['total'] >= hook['total']:
            save('hook-rotation.json', {'tried': True, 'swapped': True, 'from_total': hook['total'], 'to_total': hook2['total'],
                                        'from_hook': lines[0]['text'], 'to_hook': alt[0]['text'],
                                        'note': 'composer alternate, verbatim claim words; one extra scoring call, bar unchanged'})
            lines[:] = alt
            script['lines'] = [dict(l) for l in alt]
            hook, m = hook2, m2
            save('script_humanized.json', {'_llm': m, 'lines': lines, 'pronunciations': script.get('pronunciations', {}),
                                           'note': 'hook rotation: swapped to a composer alternate after the first hook scored under 7'})
        else:
            save('hook-rotation.json', {'tried': True, 'swapped': False, 'from_total': hook['total'], 'to_total': hook2['total']})
        break
    save('hook.json', hook)
if MIN_SECONDS:
    # 2026-12-12: a review that answers with the line text instead of the number is still a review of those lines.
    from emotion_rules import match_checks_to_lines as _match_checks
    hook['claim_checks']=checks=_match_checks(hook.get('claim_checks',[]),lines)
    if len(checks)!=len(lines) or {c.get('n') for c in checks}!={l['n'] for l in lines} or any(c.get('supported') is not True for c in checks):
        from preview_policy import enabled
        from fact_rules import numbers
        numeric_lines={l['n'] for l in lines if numbers(l['text'])}
        approved={c.get('n') for c in checks if c.get('supported') is True}
        if not enabled() or numeric_lines-approved:raise SystemExit('Line-by-line semantic review incomplete or rejected for numerical lines; no voice')
        save('semantic-preview-warning.json',{'warning':'Model semantic review incomplete or rejected. Private review required, not approved for posting.','checks':checks})

# 5. director: popup icons from the licensed list, and the demo plan
p = f"""{sk('icon-motion')}
{sk('reel-direction')}
{sk('talking-script')}
{sk('animation-selection')}
Allowed popup icon names (only these, they map to Noto Color Emoji, Apache-2.0 / OFL): {', '.join(ICONS['icons'])}.
Pick at most one popup icon per line, only where it helps (leave null otherwise). Do not use more than 4 popups in total.
Script lines: {json.dumps([{'n': l['n'], 'text': l['text']} for l in lines], ensure_ascii=False)}
Reply ONLY JSON: {{"popups":[{{"n":1,"icon":"search"}}]}}"""
if MIN_SECONDS and LANG=='en':
    from compact_story_prompts import director as compact_director
    p=compact_director(lines,ICONS['icons'])
plan, m = llm.run('director', p, temperature=0.3, shape='{"popups":[{"n":1,"icon":""}]}')
plan['_llm'] = m
_rec = json.loads((HERE / 'assets/demo/recipes.json').read_text())
plan['demo'] = {'recipe': entry['id'] if (entry['id'] in _rec or entry['id'].startswith('fact:')) else '_fallback', 'tool': _rec.get(entry['id'], _rec['_fallback'])['tool'],
                'expected': _rec.get(entry['id'], _rec['_fallback'])['expected']}
plan['voice'] = voice_name
plan['popups'] = [x for x in plan.get('popups', []) if x.get('icon') in ICONS['icons']][:4]
save('plan.json', plan)
llm.save_log(out / 'llm_log.json')

# 5b. card spec (English path): the model fills a small spec, card_spec.py rejects anything not grounded in the claims
card_errs, card_warn = [], []
if LANG == 'en':   # card designer runs on the autonomous (MIN_SECONDS) path too, pk 2026-11-26
    sys.path.insert(0, str(HERE / 'validator'))
    import card_spec
    spec = script.get('card')
    card_errs, card_warn = card_spec.validate_spec(spec, [{'id': c['id'], 'text': c['text']} for c in research['claims']])
    grow = card_spec.unknown_template_error(card_errs)      # autogrow: the designer asked for a card type the library lacks
    if grow and isinstance(spec, dict):
        save('card-request.json', {'requested_template': grow, 'wanted': spec, 'topic': research.get('topic', ''),
                                   'claims': [{'id': c['id'], 'text': c['text']} for c in research['claims']]})
        spec2 = dict(spec, template='beats')                # this reel still ships: fall back to beats, loudly
        e2, _ = card_spec.validate_spec(spec2, [{'id': c['id'], 'text': c['text']} for c in research['claims']])
        if not e2:
            card_warn.append('card template %r is not in the library; a grow request was recorded and this reel used beats' % grow)
            spec, card_errs = spec2, []
    if card_errs and FACT_ID and F.get('visual'):      # fall back to the hand-made card of the approved fact, loudly
        card_warn.append('model card spec rejected (%s); used the pack visual instead' % '; '.join(card_errs))
        card_errs = []
        vis = dict(F['visual'])
        save('card.json', {'source': 'pack', 'rejected_spec': spec, 'warnings': card_warn})
    elif not card_errs:
        vis = card_spec.build_visual(spec)
        save('card.json', {'source': 'model', 'spec': spec, 'warnings': card_warn})
    else:
        # Grounded beats card built from the claims themselves (GLM 2026-12-05 prediction 1,
        # CONFIRMED live: mimic 47485843871 and diatom 47485869015 both died here after
        # passing contract, semantic review and drift; the card error also blocked the
        # unsupported-line auto-fix, which re-appends card errors). validate_spec still
        # checks this card; a missing model card must not kill a reel that passed every
        # evidence gate.
        from fact_composer import _card_spec
        spec2 = _card_spec(research['claims'])
        e2, _w2 = card_spec.validate_spec(spec2, [{'id': c['id'], 'text': c['text']} for c in research['claims']])
        if not e2:
            card_warn.append('model card spec rejected (%s); used a claim-built card' % '; '.join(card_errs))
            card_errs = []
            vis = card_spec.build_visual(spec2)
            save('card.json', {'source': 'claims', 'spec': spec2, 'rejected_spec': spec, 'warnings': card_warn})
        else:
            vis = None
            save('card.json', {'source': 'none', 'rejected_spec': spec, 'errors': card_errs, 'claim_card_errors': e2})
    if vis:
        save('card_visual.json', vis)

# 6. validator (deterministic, fails closed)
sys.path.insert(0, str(HERE / 'validator'))
from validate_draft import validate
# 2026-12-12: the length the validator measures is the FINAL lines, after the humanizer and the talking pass, and those
# two can shorten a draft that was inside the band when the writer handed it over (measured: writer ~62, final 54). So
# the one length ask happens here too, on the lines that will actually be measured, once.
if MIN_SECONDS and (os.environ.get('KB_NEWS_PATH') or '') == 'news':
    import length_reask as _lr2
    if _lr2.needed(lines, LANG) and _budget_left():
        try:
            _ask = _lr2.ask_text('Extend this script, keeping every line claim ids and order exactly as they are.',
                                 lines, LANG)
            _ask += '\n\nCurrent script:\n' + json.dumps([{'n': l['n'], 'text': l['text'], 'claims': l.get('claims', [])}
                                                             for l in lines], ensure_ascii=False)
            _fin, _fm = llm.run('script', _ask,
                                shape='{"lines":[{"n":1,"text":"","claims":[],"emotion":"","role":""}]}')
            _fl = _lr2.lines_from(_fin)
            if _fl and len(_fl) == len(lines):
                # 2026-12-12: the ask returns wording only; its lines carried no emotion and the run died on
                # KeyError('emotion') (run 48945005564) right after the ask had put the script at 84 words.
                lines = _lr2.carry_metadata(lines, _fl)
                save('script_humanized.json', {'_llm': m, 'lines': lines,
                                               'pronunciations': script.get('pronunciations', {})})
                summary('## LENGTH ASK (final): the script measured %d words; asked once for the band.'
                        % _lr2.count(_fl))
        except Exception as _le2:
            summary('## LENGTH ASK (final) failed: ' + repr(_le2)[:200])
v = validate(research, lines, hook, plan, STYLES, ICONS, pages, lang=LANG, long_form=bool(MIN_SECONDS))
v['errors'] = v['errors'] + ['card spec: ' + e for e in card_errs]; v['warnings'] = v['warnings'] + card_warn + emo_warn; v['ok'] = not v['errors']
if not v['ok']:
    # pk 2026-11-26: deterministic auto-fix. When EVERY error is 'line cites no claim ids', drop those
    # lines (support is never invented), renumber, remap popups, re-validate, and record it loudly.
    from validate_draft import unsupported_line_numbers
    bad = unsupported_line_numbers(v['errors'])
    keep = [l for l in lines if l['n'] not in bad] if bad else []
    if bad and len(keep) >= 3:
        remap = {l['n']: i for i, l in enumerate(keep, 1)}
        dropped = [{'n': l['n'], 'text': l['text']} for l in lines if l['n'] in bad]
        for l in keep:
            l['n'] = remap[l['n']]
        plan['popups'] = [{'n': remap[x['n']], 'icon': x['icon']} for x in plan.get('popups', []) if x.get('n') in remap]
        v2 = validate(research, keep, hook, plan, STYLES, ICONS, pages, lang=LANG, long_form=bool(MIN_SECONDS))
        v2['errors'] += ['card spec: ' + e for e in card_errs]; v2['warnings'] += card_warn + emo_warn
        v2['ok'] = not v2['errors']
        v2['autofix'] = {'dropped_unsupported_lines': dropped}
        v2['warnings'].append('AUTO-FIX (pk 2026-11-26): dropped %d line(s) that cited no claim ids instead of rejecting the draft; support was never invented. Dropped text is in autofix.' % len(dropped))
        if v2['ok']:
            v = v2
            lines[:] = keep
            script['lines'] = [l for l in script['lines'] if l['n'] not in bad]
            for i, l in enumerate(script['lines'], 1):
                l['n'] = i
            save('script.json', script)
            save('script_humanized.json', {'lines': lines, 'pronunciations': script.get('pronunciations', {})})
            save('plan.json', plan)
            summary('## AUTO-FIX: dropped %d unsupported line(s) (no claim ids). The draft then passed. Dropped text is in validation.json autofix.' % len(dropped))
from preview_policy import enabled as preview_enabled
if preview_enabled():
    v['private_preview']=True
    v['warnings']+=research.get('preview_warnings',[])
    v['warnings'].append('Private review preview only. Editorial word/line/hook constraints and nonnumeric semantic checks are advisory; inspect source and spoken text. Do not post without user approval.')
    save('preview-review-notes.json',{'warnings':v['warnings'],'words':sum(len(l['text'].split()) for l in lines),'lines':len(lines),'posting_approved':False})
save('validation.json', v)
if not v['ok']:
    summary('## Draft REJECTED by the validator. Nothing was sent to the GPU.\n' + '\n'.join('- ' + e for e in v['errors']))
    sys.exit(2)
if llm.FAILOVER_FROM:
    summary(f"## FAILOVER: {llm.FAILOVER_FROM} was unavailable (429/5xx). The WHOLE text sequence ran on {llm.WRITER}. Reviewer is the same model family, so the hook and icon review is NOT independent. Voice is still Gemini TTS.")
# 6b. Nepali post-language stage (pk 2026-12-10 via main: "Let's post nepali").
# The English lines above are the evidence unit and they have already passed the evidence, writer,
# contract, drift, hook and validator gates. This stage only re-voices them in Nepali with the same
# claim ids per line, and it refuses the reel if any line cannot be traced to a quoted claim or if a
# number moves. Nothing is relaxed for Nepali; it is the same verified content in the other language.
POST_LANG = arg('--post-lang', '')
assert POST_LANG in ('', 'en', 'ne'), POST_LANG
if POST_LANG and POST_LANG != LANG:
    import nepali_pass
    import frozen_lines_ne
    # pk's content-drift gate (scripts/content_drift.py) checks every content word of every line against its cited
    # quotes and every content word of the pack topic against the script, and on this path all of that is English.
    # Run 48691787662 failed with "script never addresses topic words: because, exists, inside, ocean, salty, very,
    # water" because the gate read the Nepali lines that the renderer fix put in script_humanized.json. The gate
    # must read the words the evidence is written in; the renderer must read the words the voice says. The English
    # lines are kept here, untouched, for the gate.
    save('script-en.json', {'lines': [dict(l) for l in lines], 'topic': research['topic'],
                            'note': 'English lines before the POST_LANG pass: content_drift checks these against the English quotes and topic'})
    # pk 2026-12-11 via main: a Nepali rendering that misses only the word window gets asked again,
    # with the budget spelled out. The window itself is not moved and no other threshold is touched;
    # a rendering rejected for any other reason still stops the reel on the first attempt.
    _NE_TRIES = 5
    _ne_hint = ''
    _ne_accepted = None
    _ne_seen = []
    _ne_frozen = []
    for _ne_try in range(_NE_TRIES):
        _ne_lines, _ne_report = nepali_pass.translate(
            lines, research['claims'], llm.run, topic=research['topic'],
            log_path=out / ('nepali-pass.json' if _ne_try == 0 else 'nepali-pass-%d.json' % (_ne_try + 1)),
            word_hint=_ne_hint)
        # pk 2026-12-11 via main: the fixed lines are the same words on every reel, so they are substituted
        # from their English key after the rewrite and never translated again. Keyed by text, not by position,
        # because a fixed line lands on a different line number on every reel.
        _ne_lines, _ne_frozen = frozen_lines_ne.apply(lines, _ne_lines)
        if _ne_frozen:
            summary('## Frozen Nepali fixed lines\n' + ', '.join('line %s' % n for n in _ne_frozen))
        if _ne_report.get('errors'):
            raise SystemExit('Nepali stage rejected (a Nepali line that cannot be traced to a verified claim does not ship): '
                             + '; '.join(_ne_report['errors']))
        _v_ne = validate(research, _ne_lines, hook, plan, STYLES, ICONS, pages, lang=POST_LANG, long_form=bool(MIN_SECONDS))
        if _v_ne['ok']:
            _ne_accepted = _ne_lines
            save('nepali-validate.json', _v_ne)
            break
        # Run 48698463971: four retries, the last two in 50 milliseconds, because the retry prompt was
        # byte-identical each time (the word count had not moved) and llm.run serves an identical prompt from
        # the request checkpoint cache - so the loop reported attempts it never made. Two guards: the hint
        # now names the attempt and the previous per-line counts so every retry is a different prompt, and a
        # rendering that comes back unchanged is a loud stop, not a quiet pass.
        _rendering = tuple((l.get('text') or '').strip() for l in _ne_lines)
        if _ne_try and _rendering and _rendering == _ne_seen[-1]:
            raise SystemExit('Nepali retry %d re-asked nothing: the translator returned the previous rendering '
                             'unchanged, so no new attempt was made. Stopping instead of reporting a retry that '
                             'never happened.' % (_ne_try + 1))
        _ne_seen.append(_rendering)
        _word_only = [e for e in _v_ne['errors'] if 'words, expected' in e]
        if len(_word_only) != len(_v_ne['errors']) or _ne_try == _NE_TRIES - 1:
            save('nepali-validate.json', _v_ne)
            raise SystemExit('Nepali stage failed the validator: ' + '; '.join(_v_ne['errors']))
        _m = re.search(r'script has (\d+) words, expected (\d+) to (\d+)', _word_only[0])
        if _m:
            _have, _low, _high = int(_m.group(1)), int(_m.group(2)), int(_m.group(3))
            # Aim at the middle of the window and say the delta as a number. Run 48685907586 showed why:
            # 'a few more words' took a 63-word rendering to 93, straight past the top of the window, and
            # the third render landed at 60. A vague nudge overshoots; a target in the middle does not.
            _target = (_low + _high) // 2
            _delta = _target - _have
            # Run 48694703935: a total-only budget swung 63 -> 86 -> 51 words, because nothing told the
            # translator where in the script to spend the words. The same target is now split across the
            # fixed line count, in the English lines' proportions, so the retry has a shape to hit.
            _counts = [max(1, len(l['text'].split())) for l in lines]
            _scale = float(_target) / max(1, sum(_counts))
            _per_line = [max(2, int(round(c * _scale))) for c in _counts]
            _prev_per_line = ', '.join(str(len((l.get('text') or '').split())) for l in _ne_lines)
            _ne_hint = ('retry %d. The previous rendering had %d words, line by line: %s. This reel needs %d to %d '
                        'words and the previous attempt missed that, so the word count is the thing to change. Aim '
                        'for about %d words, which means %s roughly %d words from the last one. Per line, about: %s '
                        '(the same %d lines, same order). Keep every claim id, every number, every qualifier and '
                        'the line order exactly as they are; add no fact, no example, no joke and no opinion, and '
                        'do not pad a line with words that say nothing.'
                        % (_ne_try + 1, _have, _prev_per_line, _low, _high, _target,
                           'add' if _delta > 0 else 'cut', abs(_delta),
                           ', '.join('line %d: %d words' % (i + 1, w) for i, w in enumerate(_per_line)), len(lines)))
        else:
            _ne_hint = ('keep the same meaning, every number and the line order, and fit the required word count '
                        'without adding any fact.')
        summary('## Nepali retry %d\nValidator refused the rendering: %s\nAsking the translator again with the word budget.'
                % (_ne_try + 1, _word_only[0]))
    lines[:] = _ne_accepted
    script['lines'] = lines
    save('script.json', script)          # make_caption reads this, so the caption follows the spoken language
    # pk 2026-12-11 via main: the top render reads script_humanized.json for its card titles, and on the Nepali
    # path that file still held the ENGLISH humanized lines while the voice and the word alignment were Nepali.
    # new_story_top_prepare.py then asked the kinetic typography for a title that is an exact spoken phrase and
    # could never find one ("Opening kinetic text required; exact hook did not meet safe fit/timing rules", run
    # 48687955037). Every Nepali reel built this way was being titled in a language nobody speaks in it.
    save('script_humanized.json', {'lines': lines, 'pronunciations': script.get('pronunciations', {}),
                                   'note': 'spoken-language lines (POST_LANG): the renderer must read the words the voice actually says'})
    LANG = POST_LANG
    summary('## Nepali stage\n' + '\n'.join('%s. %s' % (l['n'], l['text']) for l in lines))
    # main 2026-12-11 (GLM's rule, verified on run 48699595203's six lines: four hits to zero, digits and
    # claim ids untouched): a bounded repair pass between the translation and the voice. A line with no hit is
    # left alone; a line with hits gets its long sentences split and its heavy opener dropped, then is checked
    # again. Still dirty after the bounded rounds means the fact, not the wording, and the run fails closed.
    import nepali_repair
    _rep_lines, _rep = nepali_repair.repair_lines(lines, keep_digits=True, protect=_ne_frozen)
    save('nepali-repair.json', _rep)
    if _rep['changed']:
        lines[:] = _rep_lines
        script['lines'] = lines
        save('script.json', script)
        save('script_humanized.json', {'lines': lines, 'pronunciations': script.get('pronunciations', {}),
                                       'note': 'spoken-language lines (POST_LANG): the renderer must read the words the voice actually says'})
        summary('## Nepali register repair\n%d line(s) rewritten, %d still dirty' % (_rep['changed'], len(_rep['dirty'])))
    if _rep['dirty']:
        raise SystemExit('Nepali register repair could not clean the script: ' + '; '.join(_rep['dirty']))

summary(f"## Draft passed the validator\nTopic: **{research['topic']}**, hook score {hook['total']}/10, Gemini requests so far: {gemini.COUNT[0]}\n" +
        '\n'.join(f"{l['n']}. [{l['emotion']}] {l['text']}" for l in lines))

# main 2026-12-11 (GLM R1, verified): every gate that can run without audio runs HERE, inside the full build,
# on the same files the renderer will read - not only on a script-only run. Run 48691787662 wrote and voiced
# seven good lines and only then died on the content-drift gate, and the script-only path used to exit above
# that gate. A non-empty blocking list stops this topic before the voice is spent; autonomous_top records it
# as a stage exit and moves to the next topic. Same gates, same strictness, earlier.
import prevoice_gates
_pv_blocking, _pv_advisory = prevoice_gates.run(out, globals().get('F'))
save('prevoice-gates.json', {'ok': not _pv_blocking, 'problems': _pv_blocking, 'advisory': _pv_advisory})
if _pv_blocking:
    # main 2026-12-12: "Feed the blocking reasons back into the writer the way the existing retry loop does, bounded,
    # and if the second attempt still fails then it fails closed." One repair ask, on the refused lines only, then the
    # SAME gates run again. Nothing is loosened: a reel that would have failed before still fails.
    import prevoice_repair as _pvr
    _fixed, _why = None, 'no topic call left'
    if _budget_left():
        try:
            # 2026-12-12 (audit): this call was invisible to the topic budget
            import bounded_repair as _br_r
            _br_r.spend('prevoice-repair')
            _ans, _ = llm.run('script', _pvr.prompt(lines, _pv_blocking),
                              shape='{"lines":[{"n":1,"text":"","claims":[],"emotion":"","role":""}]}')
            _fixed, _why = _pvr.apply(lines, _ans, may_change=_pvr.offending_lines(_pv_blocking, lines))
        except Exception as _exc:
            _fixed, _why = None, repr(_exc)[:200]
    else:
        _why = 'the topic has no model call left for a repair'
    if _fixed:
        lines = _fixed
        script['lines'] = lines
        save('script.json', script)
        save('script_humanized.json', {'_llm': m, 'lines': lines,
                                       'pronunciations': script.get('pronunciations', {})})
        _pv_blocking, _pv_advisory = prevoice_gates.run(out, globals().get('F'))
        save('prevoice-gates.json', {'ok': not _pv_blocking, 'problems': _pv_blocking, 'advisory': _pv_advisory,
                                     'repaired': True})
        summary('## PRE-VOICE REPAIR: the refused lines were rewritten once%s'
                % ('' if not _pv_blocking else '; still failing: ' + '; '.join(_pv_blocking)))
    else:
        summary('## PRE-VOICE REPAIR not attempted: %s' % _why)
if _pv_blocking:
    raise SystemExit('Pre-voice gates refused the script: ' + '; '.join(_pv_blocking))

# 7. Gemini voice with per-line emotion
if no_voice:
    sys.exit(0)
pron = {**PRON, **script.get('pronunciations', {})} if LANG == 'ne' else {}
def fix(t):
    for k, val in sorted(pron.items(), key=lambda kv: -len(kv[0])):
        t = re.sub(r'(?<![A-Za-z])' + re.escape(k) + r'(?![A-Za-z])', val, t)
    return t
for l in lines:
    l['spoken'] = fix(l['text'])
turns = [{'text': l['spoken'], 'emotion': l['emotion'], 'style': STYLES[l['emotion']]} for l in lines]
import os, wave
def _tts_km():                                              # default: same approach as the earlier project
    pcm, rate = gemini.speech_km(turns, lang=LANG)
    with wave.open(str(out / 'voice.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
    return (out / 'voice.wav').read_bytes(), rate
def _tts_interactions():                                    # newer Gemini 3.x TTS via the Interactions API
    return gemini.speech_styled([{'text': t['text'], 'style': t['style']} for t in turns], voice=voice_name)
_TTS_ROUTES = {'km': _tts_km, 'interactions': _tts_interactions}
_primary = 'interactions' if os.environ.get('GEMINI_TTS_MODEL') == 'interactions' else 'km'
_order = [_primary] + [r for r in ('km', 'interactions') if r != _primary]
# pk 2026-11-29 ('Fall back and everything'): if one Gemini voice route returns no audio, try the other free route once instead of failing the run.
wav, _last_tts = None, None
_failed_routes = set()
for _route in _order:
    try:
        wav, rate = _TTS_ROUTES[_route]()
        if _route != _primary:
            print(f'TTS FALLBACK: {_primary} gave no audio; voice made by {_route} instead.', flush=True)
        save('tts-route.json', {'used': _route, 'primary': _primary, 'fell_back': _route != _primary})
        break
    except Exception as exc:
        _failed_routes.add(_route)
        print(f'TTS route {_route} failed: {repr(exc)[:250]}', flush=True)
        _last_tts = exc
if wav is None:
    raise _last_tts
nwords = sum(len(l['text'].split()) for l in lines)

def _finish_voice():
    (out / 'voice.wav').write_bytes(wav)
    # long TTS pauses (1.4-1.8 s measured on the Venus v1) are cut down to short breaths BEFORE the lip-sync job, so audio and face stay in sync
    _pre = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(out / 'voice.wav')]).decode())
    from voice_filters import VOICE_CLEAN
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(out / 'voice.wav'), '-af', VOICE_CLEAN, str(out / 'voice_trim.wav')], check=True)
    (out / 'voice_trim.wav').replace(out / 'voice.wav')
    _post = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(out / 'voice.wav')]).decode())
    save('voice_trim.json', {'before_s': round(_pre, 2), 'after_s': round(_post, 2), 'note': 'leading near-silence before the first word removed (hook must pop inside 1 s); silences over 0.4 s below -45 dB shortened to about 0.3 s (natural sentence pause) plus the natural fade'})
    print(f'voice trimmed: {_pre:.1f}s -> {_post:.1f}s', flush=True)
    save('lang.json', {'lang': LANG})
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(out / 'voice.wav'), '-ar', '44100', '-b:a', '128k', str(out / 'voice.mp3')], check=True)
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(out / 'voice.mp3')]).decode())

dur = _finish_voice()
# pk 2026-11-29 (fallbacks automatic, never silent loops): cut-off audio gets ONE retry on the other
# free TTS route, then the run stops. Truncation = answered request, so without this it slipped past the route fallback.
# 2026-12-05 diatom runs 47499613822/47499988707: km timed out in the route loop, interactions
# answered one line short, and the one fallback try went back to the already-failed km. Aim the
# single fallback try at a route that has not failed this run; when the only alternate already
# failed, re-ask the route that answered (same verbatim words, one extra request).
def _tts_retry_route(_used):
    _alt = next((r for r in ('km', 'interactions') if r != _used and r not in _failed_routes), None)
    if _alt is None and _used not in _failed_routes:
        _alt = _used                      # the alternate already failed; re-ask the route that answered
    if _alt is None:
        _alt = next((r for r in ('km', 'interactions') if r != _used), None)
    return _alt

if dur < nwords * 0.28:
    _used = json.loads((out / 'tts-route.json').read_text())['used'] if (out / 'tts-route.json').exists() else _primary
    _alt = _tts_retry_route(_used)
    if _alt:
        print(f'VOICE TRUNCATED on {_used} ({dur:.1f}s for {nwords} words); one fallback try on {_alt}.', flush=True)
        try:
            wav, rate = _TTS_ROUTES[_alt]()
            save('tts-route.json', {'used': _alt, 'primary': _primary, 'fell_back': True, 'reason': 'truncated audio'})
            dur = _finish_voice()
        except Exception as exc:
            print(f'TTS fallback route {_alt} failed: {repr(exc)[:250]}', flush=True)
if dur < nwords * 0.28:    # Gemini TTS answered with cut-off audio (venus run: 3 s for 52 words); stop before any GPU job
    print(f'VOICE TRUNCATED: {dur:.1f}s of audio for {nwords} words. Stopping before video and GPU. The TTS request was answered, not replayed.', file=sys.stderr)
    sys.exit(7)

# GLM glm11 capability map + pk 'follow everything glm is telling' 2026-12-05 1:06 PM (via main):
# a script that passed every content gate but reads under the seconds floor gets ONE re-read at a
# measured, slower delivery on the SAME route (free tier, one extra request). Same words, delivery
# only - the contract binds the writer, not the TTS pace; no ffmpeg tempo, so whisper alignment
# stays honest. Runs BEFORE the coverage check so whisper transcribes the take we keep.
if MIN_SECONDS and dur < MIN_SECONDS and dur >= nwords * 0.28 and (MIN_SECONDS - dur) <= 6.0:
    _used = json.loads((out / 'tts-route.json').read_text())['used'] if (out / 'tts-route.json').exists() else _primary
    print(f'VOICE UNDER FLOOR: {dur:.1f}s < {MIN_SECONDS}s for {nwords} words; one slower-delivery re-read on {_used} (same words).', flush=True)
    _dur0, _wav0 = dur, wav
    try:
        if _used == 'km':
            wav, rate = gemini.speech_km(turns, lang=LANG, pace='slow')
        else:
            wav, rate = gemini.speech_styled([{'text': t['text'], 'style': ((t.get('style') or '') + ', measured and unhurried, a little slower').strip(', ')} for t in turns], voice=voice_name)
        dur = _finish_voice()
        if dur < _dur0:                      # the 'slower' read came back shorter; keep the first take
            wav = _wav0
            dur = _finish_voice()
        save('tts-pace-retry.json', {'first_s': round(_dur0, 2), 'retry_s': round(dur, 2), 'route': _used, 'floor': MIN_SECONDS,
                                     'kept': 'retry' if dur > _dur0 else 'first', 'clears_floor': dur >= MIN_SECONDS})
        print(f'TTS pace retry: {_dur0:.1f}s -> {dur:.1f}s', flush=True)
    except Exception as exc:
        wav, dur = _wav0, _dur0
        print(f'TTS slower-delivery retry failed (keeping the first take): {repr(exc)[:250]}', flush=True)

# Content completeness gate (2026-11-29 earthquake reel: the km route returned audio for
# only 4 of 7 turns; 39 s passed every duration check while cards outpaced the voice).
# Transcribe the finished voice and require most content words of EVERY line to be heard;
# one retry on the other free route, then stop before video and GPU. Skips cleanly when
# faster-whisper is not installed (local runs without the checker keep the old behavior).
def _voice_missing_lines():
    import voice_coverage
    from voice_coverage import voice_word_counts, voice_missing_lines
    try:
        from faster_whisper import WhisperModel
    except Exception:
        print('voice content check skipped: faster-whisper not installed', flush=True)
        return None
    try:
        # 2026-12-12 (main, audit): this transcribed every reel as English. On a Nepali reel whisper-as-English returns
        # words the [a-z'] tokenizer cannot match, so every line scored full coverage on an empty token list and the
        # check passed without meaning anything. Both halves are fixed: the reel's own spoken language (LANG is set to
        # POST_LANG by the time this runs) and a Devanagari-aware tokenizer.
        seg, _ = WhisperModel(voice_coverage.model_for(LANG), device='cpu', compute_type='int8').transcribe(str(out / 'voice.mp3'), language=(LANG or 'en'), word_timestamps=True, beam_size=5)
    except Exception as exc:
        print('voice content check unavailable: %s' % repr(exc)[:200], flush=True)
        return None
    have = voice_word_counts(w.word for s0 in seg for w in s0.words if w.word.strip())
    # 2026-12-05 diatom runs 47499613822/47499988707/47501281616: whisper-small collapses hyphens
    # ('nano-scale' spoken fine, transcribed 'nanoscale'), so a fully-spoken line scored 4/7 and
    # three reels died on a false 'line not spoken'. A line also passes on the joined-hyphen
    # reading of its own words; the 60% bar and the every-line requirement are unchanged, and a
    # line that is truly absent still scores ~0 under both readings.
    missing = voice_missing_lines(lines, have)
    save('voice-coverage.json', {'script_lines': len(lines), 'missing_lines': missing, 'ok': not missing,
                                 'language': LANG or 'en'})
    return missing

def _voice_problems():
    """What is wrong with the finished take, in the proof this language gets.

    main 2026-12-12: "replace the word-coverage proof on the Nepali path with a duration-and-pacing proof, and keep
    the English one exactly as it is." The English path keeps the words-heard check unchanged. On the Nepali path the
    words-heard result is computed and logged as a report-only signal (whisper medium), and the take is gated on
    duration and pacing: the whole script read, at the expected length, with no long silent hole, no cut-off tail, and
    somewhere on the timeline for every line. It is a weaker proof than the English one and says so in the artifact.
    """
    missing = _voice_missing_lines()
    if LANG != 'ne':
        return ('lines %s' % missing) if missing else None
    import voice_pacing as _vp
    _dur_v, _s0, _s1, _gaps = _vp.measure(out / 'voice.wav')
    _rep = _vp.proof(_dur_v, _s0, _s1, _gaps, lines)
    save('voice-pacing.json', _rep)
    print('VOICE PACING (Nepali): %s' % ('clean' if _rep['ok'] else '; '.join(_rep['problems'])), flush=True)
    if missing is not None:
        print('VOICE WORD COVERAGE (report only on the Nepali path): %s'
              % (missing or 'every line heard'), flush=True)
    return ('; '.join(_rep['problems'])) if not _rep['ok'] else None


_problem = _voice_problems()
if _problem:
    _used = json.loads((out / 'tts-route.json').read_text())['used'] if (out / 'tts-route.json').exists() else _primary
    _alt = _tts_retry_route(_used)
    if _alt:
        print(f'VOICE INCOMPLETE on {_used} ({_problem}); one fallback try on {_alt}.', flush=True)
        try:
            wav, rate = _TTS_ROUTES[_alt]()
            save('tts-route.json', {'used': _alt, 'primary': _primary, 'fell_back': True, 'reason': 'voice proof failed'})
            _finish_voice()
            _problem = _voice_problems()
        except Exception as exc:
            print(f'TTS fallback route {_alt} failed: {repr(exc)[:250]}', flush=True)
if _problem:
    print(f'VOICE INCOMPLETE: {_problem}. Stopping before video and GPU.', file=sys.stderr)
    sys.exit(7)

if MIN_SECONDS:
    save('duration-check.json', {'minimum_s': MIN_SECONDS, 'measured_voice_s': dur, 'ok': dur >= MIN_SECONDS, 'padding': False})
    if dur < MIN_SECONDS:
        from preview_policy import enabled
        if not enabled():raise SystemExit('Voice is shorter than required minimum; no padding, retry or render')
        save('duration-preview-warning.json',{'warning':'Voice shorter than30s target; no padding or automatic retry','actual_seconds':dur})

# estimated word timings: speech span from silencedetect, line boundaries snapped to the longest pauses
sd = subprocess.run(['ffmpeg', '-v', 'info', '-i', str(out / 'voice.wav'), '-af', 'silencedetect=n=-38dB:d=0.18', '-f', 'null', '-'], capture_output=True, text=True).stderr
starts = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', sd)]
ends = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', sd)]
gaps = [(s, e) for s, e in zip(starts, ends) if s > 0.3 and e < dur - 0.1]
t0 = ends[0] if starts and starts[0] < 0.05 and ends else 0.0
t1 = starts[-1] if starts and len(starts) > len(ends) else dur
cuts = None
if len(gaps) >= len(lines) - 1:
    best = sorted(sorted(gaps, key=lambda g: g[0] - g[1])[:len(lines) - 1])
    cuts = [(a + b) / 2 for a, b in best]
bounds = [t0] + (cuts if cuts else []) + [t1]
if not cuts:
    L = [len(l['spoken']) for l in lines]; tot = sum(L); acc = t0; bounds = [t0]
    for n in L:
        acc += (t1 - t0) * n / tot; bounds.append(acc)
words = []
for i, l in enumerate(lines):
    ws = l['spoken'].split(); a, b = bounds[i], bounds[i + 1]
    tot = sum(len(w) + 1 for w in ws); t = a
    for w in ws:
        d = (b - a) * (len(w) + 1) / tot; words.append({'w': w, 'start': round(t, 3), 'end': round(t + d, 3), 'line': l['n']}); t += d
save('words.json', words)
from visual_events import plan_events
save('visual_events.json', plan_events(words, dur))
pop = []
for x in plan['popups']:
    ln = [w for w in words if w['line'] == x['n']]
    if ln:
        pop.append({'emoji': ICONS['icons'][x['icon']], 'start': ln[0]['start'], 'end': min(ln[-1]['end'] + 0.3, ln[0]['start'] + 2.5), 'name': x['icon']})
save('icons.json', pop)
save('demo.json', plan['demo'])
summary(f"Voice ready: {dur:.1f}s, voice {voice_name}, line boundaries {'snapped to pauses' if cuts else 'estimated by letter count'}. Gemini requests used: {gemini.COUNT[0]}.")

# Optional stock discovery stage, disabled by default. Never inferred from topic.
# Key path must be provided after vault approval; do not embed a key in the repo.
if os.environ.get('KB_PIXABAY_ENABLE') == '1':
    from pixabay_clips import prepare
    spec_path=os.environ.get('KB_BROLL_SPEC')
    key_path=os.environ.get('PIXABAY_KEY_FILE')
    if not spec_path or not key_path:
        raise ValueError('Explicit b-roll spec and approved Pixabay key file required')
    prepare(json.loads(Path(spec_path).read_text()), Path(key_path).read_text().strip(), out / 'broll')

# A deterministic, reviewable motion draft, not an automatically approved render.
from motion_scene import suggest as suggest_motion

first_claim=research.get('claims',[{}])[0]
first_source=first_claim.get('sources',[{}])[0]
motion_source={'publisher':first_source.get('publisher',first_source.get('org','Source')),
               'quote':first_source.get('quote',''), 'url':first_source.get('url','')}
if not motion_source['quote'] and first_source.get('quotes'):motion_source['quote']=first_source['quotes'][0]
try:
    motion_script=json.loads((out/'script.json').read_text())
    motion_words=json.loads((out/'words.json').read_text())
    save('motion_scene_draft.json',suggest_motion(motion_script,motion_words,research['topic'],[c['id'] for c in research['claims']],motion_source))
except (KeyError,ValueError,FileNotFoundError) as e:
    summary('Motion scene draft unavailable: '+type(e).__name__)

# Stock is fail-closed until clauses, protected entities and candidate reviews exist.
save('broll_review_required.json', {'status':'no footage approved','policy':'scripts/broll_policy.py',
 'required':['reviewed clause classes','word timestamps with named entities','candidate frame/entity/action review'],
 'note':'Use review_broll.py before composing. Keyword search results are discovery only.'})
