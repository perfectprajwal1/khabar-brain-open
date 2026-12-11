"""Second-pass claim recall (GLM glm11 item 3, 2026-12-05, relayed by main).

A deterministic first ledger pass (claim-from-quote, zero model calls) can stop at few claims
even when the fetched quote bank supports more (mimic-octopus 2026-12-05: 3 claims out of a
146-quote bank; the 'prefer 4-6' prompt never ran because the deterministic path succeeded).
This module finds the bank sentences no claim cites, ranks them (topic overlap, then digits,
then substance; stdlib only), and asks the SAME ledger prompt for additional claims from just
those sentences. The merged ledger then faces the unchanged validate_ledger and every
downstream gate, so nothing here loosens a check: a bad extra claim fails exactly like a bad
first-pass claim.
"""
import re
import content_drift


def _content_words(text):
    return {w for w in re.findall(r"[a-z']+", text.lower()) if len(w) >= 4 and w not in content_drift.STOP}


def rank_unclaimed(expanded, bank, topic):
    """Bank entries (key, value) whose quote no current claim cites, strongest first."""
    used = set()
    for c in expanded.get('claims', []):
        for s in c.get('sources', []):
            from source_quotes import quotes_of
            q = ' '.join(quotes_of(s)).strip()
            if q:
                used.add(q)
    tw = _content_words(topic)
    for c in expanded.get('claims', []):
        tw |= _content_words(c.get('text', ''))   # prefer sentences that ADD something

    def score(item):
        q = item[1].get('quote', '')
        sw = _content_words(q)
        new_words = sw - tw
        return (min(len(new_words), 6) * 3          # genuinely new content words first
                + min(len(re.findall(r'\d', q)), 2)  # a number makes a strong claim
                + min(len(sw), 12) * 0.1)            # then substance
    return sorted(((k, v) for k, v in bank.items() if (v.get('quote') or '').strip() not in used),
                  key=score, reverse=True)


def second_pass(topic, expanded, bank, pages, blocked, paraphrase, llm_run, max_extra=4):
    """One bounded model call for additional claims from the unclaimed bank sentences.
    Returns a list of new claims (re-id'd to continue the ledger), or [] on any failure:
    the original ledger stands unchanged. Same prompt, same resolve, same validation shape."""
    from two_step_script import ledger_prompt, validate_ledger
    from fetched_quote_bank import resolve
    have = len(expanded.get('claims', []))
    if have >= 6:
        return []
    ranked = rank_unclaimed(expanded, bank, topic)
    if not ranked:
        return []
    sub_bank = {k: v for k, v in ranked[:80]}   # prompt size bound: strongest unclaimed only
    prompt = ledger_prompt(topic, pages, blocked, sub_bank)
    prompt = ('The ledger already has %d claims; these are bank sentences NO current claim uses. '
              'Add 0 to %d MORE claims from them only; return claims:[] and insufficient_evidence=true '
              'if none are supported.\n' % (have, min(max_extra, 6 - have))) + prompt
    from bounded_repair import generate, StageRejected
    try:
        value, _meta = generate('evidence', prompt, lambda p: llm_run('research', p, temperature=0.2),
                                lambda v: ['no supported extra claims'] if v.get('insufficient_evidence') else [],
                                normalize=lambda v: resolve(v, sub_bank), max_repairs=0)
    except StageRejected:
        return []   # no usable extra claims: the original ledger stands unchanged
    except Exception:
        return []
    if not isinstance(value, dict):
        return []
    out = []
    for i, c in enumerate((value.get('claims') or [])[:max_extra]):
        if c.get('text') and c.get('sources'):
            c['id'] = 'c%d' % (have + i + 1)
            out.append(c)
    if not out:
        return []
    merged = dict(expanded, claims=list(expanded['claims']) + out)
    if validate_ledger(merged, pages, paraphrase=paraphrase):   # invalid merged ledger: keep original
        return []
    return out
