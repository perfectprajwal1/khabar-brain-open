#!/usr/bin/env python3
"""Real word timing for captions. Free, CPU only, no API calls.
Usage: align_words.py VOICE.mp3 words.json OUT.json [--model small] [--heard heard.json]
Runs faster-whisper (MIT) with word timestamps on the voice, then maps each SCRIPT word to a heard word with a monotonic
alignment on character similarity, and interpolates the words that found no match. Caption text always stays the script text.
Fallback: if the heard word count is not within 25 percent of the script, or fewer than 45 percent of script words match,
OUT.json is the unchanged estimate and the report says method=estimate (flagged). Whisper's Nepali spelling is poor; only its timing is used.

Two rules keep a caption from ever standing still on the reel (2026-12-12, after render-checks refused the Venus reel
for a frozen stretch starting at 19.97 s):
- an alignment that holds one word longer than MAX_HOLD_S is not a timing, it is a misalignment: continuous speech
  cannot put 2.65 s into one short word. It is rejected and the estimate ships instead, with the reason recorded.
- whichever timing ships, every line's words are re-spaced inside that line's own span, weighted by character length,
  so no word holds the highlight past MAX_HOLD_S. The line's start and end never move, so this cannot drift.
The language comes from the reel (--lang, KB_LANG, or lang.json beside the words file): whisper aligning Nepali audio as
English produces timings that do not exist.
Line spans are read from the audio itself: the heard words are split into one contiguous group per script line by
maximising character similarity, so a line cannot absorb another line's audio. A line whose whisper span disagrees with
that group is re-spaced inside the group's span. The estimate alone is not trustworthy at line level either: on the
Venus reel it put 12 words into 1.18 s and 4 words into 6.73 s.
"""
import os, json, sys, difflib, re, subprocess
from pathlib import Path

# Longer than this on one word means the frame the caption is drawn on does not change for that long, and
# render_checks refuses a reel whose frames do not change for 2.5 s.
MAX_HOLD_S = 1.5
REPO = Path(__file__).resolve().parent.parent


def hold(word):
    return round(float(word['end']) - float(word['start']), 3)


def max_hold(words):
    return max((hold(w) for w in words), default=0.0)


def respace(words, max_hold_s=MAX_HOLD_S):
    """Re-space each line's words inside that line's own span, weighted by character length.

    Only lines where a word is held longer than max_hold_s are touched; every other line keeps its measured
    timing exactly. A line's first start and last end are preserved, so the line still lands where the audio
    puts it and the re-spacing cannot accumulate drift. Returns (words, lines_respaced).
    """
    out = [dict(w) for w in words]
    groups = []
    for i, w in enumerate(out):
        if groups and out[groups[-1][0]].get('line') == w.get('line'):
            groups[-1].append(i)
        else:
            groups.append([i])
    respaced = 0
    for grp in groups:
        span_words = [out[i] for i in grp]
        if max((hold(w) for w in span_words), default=0.0) <= max_hold_s:
            continue
        t0, t1 = float(span_words[0]['start']), float(span_words[-1]['end'])
        span = t1 - t0
        if span <= 0:
            continue
        weights = [max(len(str(w.get('w', '')).strip('?.,!।')), 1) for w in span_words]
        total = float(sum(weights))
        t = t0
        for i, wt in zip(grp, weights):
            d = span * wt / total
            out[i]['start'] = round(t, 3)
            out[i]['end'] = round(t + d, 3)
            t += d
        respaced += 1
    return out, respaced


def _line_groups(est):
    groups = []
    for w in est:
        if groups and groups[-1][0] == w.get('line'):
            groups[-1][1].append(w)
        else:
            groups.append([w.get('line'), [w]])
    return groups


def line_spans(est, heard):
    """Split the heard words into one contiguous group per script line, maximising character similarity.

    A word-level alignment can slide a whole line onto its neighbour's audio (the Venus reel put line 7 at 13.3 s
    when the voice says it at 21.0 s); a line-level split cannot, because every line has to be covered in order and
    the script's own words decide where one ends. Returns [(start, end), ...] per line, or None when there are fewer
    heard words than lines or the split is empty.
    """
    groups = _line_groups(est)
    m = len(heard)
    if m < len(groups) or not groups:
        return None
    txt = [str(h[0]).strip('?.,!।') for h in heard]
    L = len(groups)

    def score(line_words, i, j):
        a = ''.join(str(w['w']).strip('?.,!।') for w in line_words)
        b = ''.join(txt[i:j])
        if not b:
            return 0.0
        return difflib.SequenceMatcher(None, a, b).ratio()

    NEG = float('-inf')
    dp = [[NEG] * (m + 1) for _ in range(L + 1)]
    back = [[0] * (m + 1) for _ in range(L + 1)]
    dp[0][0] = 0.0
    for l in range(1, L + 1):
        lw = groups[l - 1][1]
        for j in range(l, m + 1):
            best, arg = NEG, l - 1
            for i in range(l - 1, j):
                if dp[l - 1][i] == NEG:
                    continue
                v = dp[l - 1][i] + score(lw, i, j)
                if v > best:
                    best, arg = v, i
            dp[l][j], back[l][j] = best, arg
    if dp[L][m] == NEG:
        return None
    spans, j = [], m
    for l in range(L, 0, -1):
        i = back[l][j]
        spans.append((heard[i][1], heard[j - 1][2]))
        j = i
    return list(reversed(spans))


def retime_lines(words, spans, max_hold_s=MAX_HOLD_S):
    """Re-space a line inside its audio span when its timing disagrees with it, then cap every hold.

    Returns (words, lines_retimed). A line is retimed when its span differs from the audio's by more than
    max(1.0 s, 25 %), which is the signature of a line that slid onto its neighbour's audio.
    """
    out = [dict(w) for w in words]
    groups = _line_groups(out)
    if not spans or len(spans) != len(groups):
        return respace(out, max_hold_s)[0], 0
    retimed = 0
    for (line, idxs), (s0, s1) in zip([(g[0], [out.index(w) for w in g[1]]) for g in groups], spans):
        cur0, cur1 = float(out[idxs[0]]['start']), float(out[idxs[-1]]['end'])
        tol = max(1.0, 0.25 * (s1 - s0))
        if abs(cur0 - s0) <= tol and abs(cur1 - s1) <= tol:
            continue
        span = s1 - s0
        weights = [max(len(str(out[i].get('w', '')).strip('?.,!।')), 1) for i in idxs]
        total = float(sum(weights))
        t = s0
        for i, wt in zip(idxs, weights):
            d = span * wt / total
            out[i]['start'] = round(t, 3)
            out[i]['end'] = round(t + d, 3)
            t += d
        retimed += 1
    out, _ = respace(out, max_hold_s)
    return out, retimed


def pick_language(words_path, argv=(), env=None):
    """The reel's own language, never a runner default."""
    argv = list(argv)
    if '--lang' in argv:
        return argv[argv.index('--lang') + 1]
    env = os.environ if env is None else env
    if env.get('KB_LANG'):
        return env['KB_LANG']
    try:
        lang = json.loads(Path(words_path).with_name('lang.json').read_text()).get('lang')
        if lang:
            return str(lang)
    except Exception:
        pass
    return 'en'


def _heard(voice, model, heard_path, language):
    if heard_path:
        # main 2026-12-10: word timings measured by whisper on the Kaggle GPU session, so this CPU never has to
        # transcribe. Same list shape the local model gives.
        return [(x['w'], float(x['start']), float(x['end'])) for x in json.loads(Path(heard_path).read_text())], \
            'kaggle-gpu-whisper-small', None
    from faster_whisper import WhisperModel
    seg, _ = WhisperModel(model, device='cpu', compute_type='int8').transcribe(
        voice, language=language, word_timestamps=True, beam_size=5)
    return [(w.word.strip(), float(w.start), float(w.end)) for s in seg for w in s.words if w.word.strip()], model, None


def run(voice, inp, outp, model='small', heard_path=None, language=None):
    est = json.loads(Path(inp).read_text())
    language = language or pick_language(inp)
    rep = {'method': 'estimate', 'model': model, 'script_words': len(est), 'language': language,
           'max_hold_s': MAX_HOLD_S}

    def write(words, why=None, method='estimate', spans=None):
        words, retimed = retime_lines(words, spans) if spans else (respace(words)[0], 0)
        words, respaced = respace(words)
        rep['method'] = method
        rep['retimed_lines'] = retimed
        rep['respaced_lines'] = respaced
        rep['shipped_max_hold_s'] = max_hold(words)
        # False means no timing that keeps the caption moving exists for this audio and script: the reel cannot
        # be captioned without a static stretch, and render_checks will refuse it. Said out loud, never hidden.
        rep['cap_met'] = rep['shipped_max_hold_s'] <= MAX_HOLD_S
        if why:
            rep['why'] = why
            print('ALIGN FALLBACK to estimated timing:', why)
        Path(outp).write_text(json.dumps(words, ensure_ascii=False, indent=1))
        Path(outp).with_name('align_report.json').write_text(json.dumps(rep, ensure_ascii=False, indent=1))
        print(json.dumps(rep, ensure_ascii=False))
        return words

    try:
        heard, rep['model'], _ = _heard(voice, model, heard_path, language)
    except Exception as e:
        import traceback; traceback.print_exc()
        return write(est, 'faster-whisper failed: ' + type(e).__name__ + ': ' + str(e)[:200])
    rep['heard_words'] = len(heard)
    spans = line_spans(est, heard)
    n, m = len(est), len(heard)
    if m == 0 or abs(m - n) > 0.25 * n:
        return write(est, f'heard {m} words vs script {n}', spans=spans)

    def sim(a, b):
        return difflib.SequenceMatcher(None, a, b).ratio()

    # monotonic alignment (Needleman-Wunsch), match score = similarity - 0.35, gaps cost -0.3
    S = [[sim(est[i]['w'].strip('?.,!।'), heard[j][0].strip('?.,!।')) - 0.35 for j in range(m)] for i in range(n)]
    G = -0.3
    D = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1): D[i][0] = i * G
    for j in range(1, m + 1): D[0][j] = j * G
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i][j] = max(D[i - 1][j - 1] + S[i - 1][j - 1], D[i - 1][j] + G, D[i][j - 1] + G)
    i, j, pair = n, m, {}
    while i > 0 and j > 0:
        if abs(D[i][j] - (D[i - 1][j - 1] + S[i - 1][j - 1])) < 1e-9:
            if S[i - 1][j - 1] > 0.05: pair[i - 1] = j - 1
            i -= 1; j -= 1
        elif abs(D[i][j] - (D[i - 1][j] + G)) < 1e-9: i -= 1
        else: j -= 1
    rep['matched'] = len(pair)
    if len(pair) < 0.45 * n:
        return write(est, f'only {len(pair)} of {n} script words matched a heard word')
    t_end = max(h[2] for h in heard)
    st = {k: heard[v][1] for k, v in pair.items()}
    # interpolate unmatched starts between matched anchors
    anchors = [(-1, 0.0)] + sorted(st.items()) + [(n, t_end)]
    start = [0.0] * n
    for k, v in st.items(): start[k] = v
    for (a, ta), (b, tb) in zip(anchors, anchors[1:]):
        for k in range(a + 1, b):
            if k not in st: start[k] = ta + (tb - ta) * (k - a) / (b - a)
    # Whisper often starts a word inside the pause before it. Snap a word start that lies in (or up to 1 s before the end of) a real pause
    # to the end of that pause, measured from the audio itself (silencedetect), so captions never run ahead of the voice.
    log = subprocess.run(['ffmpeg', '-v', 'info', '-i', voice, '-af', 'silencedetect=noise=-32dB:d=0.12', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    sil = list(zip([float(x) for x in re.findall(r'silence_start: ([\d.]+)', log)],
                   [float(x) for x in re.findall(r'silence_end: ([\d.]+)', log)]))
    snapped = 0
    for k in range(1, n):
        for a, b in sil:
            if a - 0.05 <= start[k] <= b and b - start[k] <= 1.0 and b - a >= 0.3:
                start[k] = b; snapped += 1; break
    rep['snapped_to_pauses'] = snapped
    out = []
    for k, w in enumerate(est):
        e = start[k + 1] if k + 1 < n else t_end
        out.append({**w, 'start': round(start[k], 3), 'end': round(max(e, start[k] + 0.12), 3)})
    diffs = [abs(o['start'] - w['start']) for o, w in zip(out, est)]
    rep.update({'mean_shift_vs_estimate_s': round(sum(diffs) / n, 2),
                'max_shift_vs_estimate_s': round(max(diffs), 2)})
    worst = max_hold(out)
    rep['whisper_max_hold_s'] = worst
    if worst > MAX_HOLD_S:
        return write(est, 'whisper alignment held one word %.2f s, which continuous speech cannot do; '
                          'the estimate ships instead' % worst, spans=spans)
    return write(out, method='whisper', spans=spans)


def main(argv):
    voice, inp, outp = argv[1:4]
    model = argv[argv.index('--model') + 1] if '--model' in argv else 'small'
    heard = argv[argv.index('--heard') + 1] if '--heard' in argv else None
    run(voice, inp, outp, model=model, heard_path=heard, language=pick_language(inp, argv))


if __name__ == '__main__':
    main(sys.argv)
