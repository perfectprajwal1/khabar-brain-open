"""Tiny Gemini client for khabar-brain. Free tier only. One request per call, never retried.
Any HTTP error (429 quota, 5xx, bad key) raises Stop and the whole run stops. No cards, no paid fallback.
Key comes from env GEMINI_API_KEY (GitHub repo secret). It is never printed or written to disk.

Two-key failover, learned from the earlier KM renderer's gemini_voice.py (pk 2026-11-25: "go check km reel
tts rule how it is done.. learn"): when GEMINI_API_KEY_2 is also set (a second Google account
with its own free quota), a DEFINITE key rejection (429 quota, 401 auth, allowlisted invalid-key
400/403) switches once to the other key. At most one attempt per key, no retry loops, and an
unknown outcome (timeout, network cut) never switches keys, so nothing double-spends.
"""
import json, os, re, time, urllib.error, urllib.request

TEXT_MODEL = os.environ.get('GEMINI_TEXT_MODEL', 'gemini-3.5-flash-lite')
TTS_MODEL = 'gemini-2.5-flash-preview-tts'
TTS_VOICE = os.environ.get('GEMINI_TTS_VOICE', 'Sadachbia')
BASE = 'https://generativelanguage.googleapis.com/v1beta/models/'
SPACING_S = 4
_last = [0.0]
COUNT = [0]


class Stop(RuntimeError):
    pass


def _keys():
    return [k for k in (os.environ.get('GEMINI_API_KEY', ''), os.environ.get('GEMINI_API_KEY_2', '')) if k]


def definite_key_rejection(code, body):
    """Allowlist only, never surface raw provider bodies or credentials. Same rule as the earlier KM renderer."""
    try:
        err = json.loads(body).get('error', {})
    except Exception:
        err = {}
    reasons = {d.get('reason', '') for d in err.get('details', []) if isinstance(d, dict)}
    if code == 429:
        return 'quota/rate rejection'
    if code == 401:
        return 'authentication rejection'
    if code in (400, 403) and reasons & {'API_KEY_INVALID', 'API_KEY_EXPIRED', 'API_KEY_SERVICE_BLOCKED',
                                         'API_KEY_HTTP_REFERRER_BLOCKED', 'API_KEY_IP_ADDRESS_BLOCKED',
                                         'API_KEY_ANDROID_APP_BLOCKED', 'API_KEY_IOS_APP_BLOCKED'}:
        return 'key invalid/blocked rejection'
    message = str(err.get('message', '')).casefold()
    if code in (400, 403) and ('api key not valid' in message or 'api key expired' in message
                               or 'api key was reported as leaked' in message):
        return 'key invalid/blocked rejection'
    return None


def _request(url, payload, timeout, label):
    """One attempt per key; a definite rejection switches once to the next key; nothing else does."""
    keys = _keys()
    if not keys:
        raise Stop('GEMINI_API_KEY is not set.')
    for i, key in enumerate(keys):
        wait = SPACING_S - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={'Content-Type': 'application/json', 'x-goog-api-key': key}, method='POST')
        COUNT[0] += 1
        _last[0] = time.time()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            raw = e.read().decode('utf-8', 'replace')
            reason = definite_key_rejection(e.code, raw)
            safe = raw[:300]
            for k in keys:
                safe = safe.replace(k, '***')
            if reason and i < len(keys) - 1:
                print('%s key %s: %s (HTTP %s). Switching once to the next key; no retry loop.'
                      % (label, i + 1, reason, e.code), flush=True)
                continue
            if reason:
                raise Stop('%s HTTP %s on key %s of %s: %s. All keys definitely rejected; no retry. %s'
                           % (label, e.code, i + 1, len(keys), reason, safe))
            raise Stop('%s HTTP %s. Outcome not allowlisted; no fallback or retry. %s' % (label, e.code, safe))
        except Exception as e:
            raise Stop('%s request failed (%s). Unknown outcome: no key switch, no retry.' % (label, type(e).__name__))


def _post(model, payload, timeout=60):
    return _request(BASE + model + ':generateContent', payload, timeout, 'Gemini')


def text(prompt, grounded=False, json_out=True, temperature=0.7):
    payload = {'contents': [{'parts': [{'text': prompt}]}], 'generationConfig': {'temperature': temperature}}
    if grounded:
        payload['tools'] = [{'google_search': {}}]
    elif json_out:
        payload['generationConfig']['responseMimeType'] = 'application/json'
    d = _post(TEXT_MODEL, payload)
    try:
        cand = d['candidates'][0]
        out = ''.join(p.get('text', '') for p in cand['content']['parts'])
    except Exception:
        raise Stop('Gemini returned no text: ' + json.dumps(d)[:300])
    meta = cand.get('groundingMetadata', {})
    if not json_out:
        return out, meta
    m = re.search(r'\{.*\}|\[.*\]', out, re.S)
    try:
        return json.loads(m.group(0) if m else out), meta
    except Exception:
        raise Stop('Gemini did not return valid JSON: ' + out[:300])


def speech(prompt):
    """Returns (pcm_bytes, sample_rate)."""
    import base64
    payload = {'contents': [{'parts': [{'text': prompt}]}], 'generationConfig': {
        'responseModalities': ['AUDIO'],
        'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': TTS_VOICE}}}}}
    # 2026-12-05 diatom runs 47499613822/47499988707: the one-request whole-script TTS call
    # timed out at 60 s twice in a row (the script needs ~45 s of audio; generation is slower
    # than the text budget). TTS gets its own 180 s ceiling; still bounded, still one request.
    d = _post(TTS_MODEL, payload, 180)
    try:
        part = d['candidates'][0]['content']['parts'][0]['inlineData']
        m = re.search(r'rate=(\d+)', part.get('mimeType', ''))
        return base64.b64decode(part['data']), int(m.group(1)) if m else 24000
    except Exception:
        raise Stop('Gemini TTS returned no audio: ' + json.dumps(d)[:300])


def speech_styled(turns, voice=None, model='gemini-3.8-flash-lite-tts'):
    """Gemini 3.x TTS via the Interactions API: one request, one turn per script line, each with its own
    speech_metadata.style (emotion, pace, volume). Returns (wav_bytes, sample_rate).
    Free tier, one request, no retry. Style strings are short English, the transcript stays verbatim Nepali."""
    import base64
    content = []
    for t in turns:
        item = {'type': 'text', 'text': t['text']}
        if t.get('style'):
            item['annotations'] = [{'type': 'speech_metadata', 'style': t['style']}]
        content.append(item)
    body = {'model': model, 'input': [{'type': 'user_input', 'content': content}], 'response_format': {'type': 'audio'},
            'generation_config': {'speech_config': [{'voice': voice or TTS_VOICE}]}}
    d = _request('https://generativelanguage.googleapis.com/v1beta/interactions', body, 240, 'Gemini TTS')

    def find_all(o, acc):
        if isinstance(o, dict):
            if o.get('type') == 'audio' and 'data' in o:
                acc.append(o)
                return
            for v in o.values():
                find_all(v, acc)
        elif isinstance(o, list):
            for v in o:
                find_all(v, acc)
    blocks = []
    find_all(d, blocks)
    if not blocks:
        raise Stop('Gemini TTS returned no audio block.')
    if len(blocks) > 1:
        print('Gemini TTS: %d audio blocks, concatenated' % len(blocks), flush=True)
    return b''.join(base64.b64decode(b['data']) for b in blocks), 24000


# the earlier KM renderer's working voice approach, kept the same: model gemini-2.5-flash-preview-tts, voice Sadachbia,
# generateContent, one request, a "[DELIVERY ONLY, DO NOT SPEAK: ...]" direction before each paragraph.
# the earlier KM renderer tone names keep km's exact wording. Our extra emotions (assets/voice/styles.json) are an add-on
# and use the same wrapper sentence with their style text.
KM_TONES = {'curious': 'Say this in a curious, intrigued tone, like a Nepali news presenter asking a question:', 'excited': 'Say this in an excited, energetic tone, like a Nepali news presenter sharing surprising news:', 'serious': 'Say this in a serious, steady tone, like a Nepali news presenter reporting important facts:', 'neutral': 'Say this in a calm, clear, neutral tone, like a Nepali news presenter:', 'warm': 'Say this in a warm, reassuring tone, like a Nepali news presenter giving helpful advice:', 'thinking': 'Say this in a thoughtful, measured tone, like a Nepali news presenter reflecting:', 'confused': 'Say this in a questioning, puzzled tone, like a Nepali news presenter:', 'sad': 'Say this in a subdued, somber tone, like a Nepali news presenter:', 'shocked': 'Say this in a shocked, startled tone, like a Nepali news presenter reporting a surprising event:', 'proud': 'Say this in a proud, uplifting tone, like a Nepali news presenter sharing a achievement:', 'urgent': 'Say this in an urgent, alert tone, like a Nepali news presenter:', 'neutral_talking': 'Say this in a relaxed, conversational, natural tone, like a friendly Nepali news presenter explaining something simply to a viewer:'}


def speech_km(turns, lang='ne', register='presenter', pace=None):
    """turns: [{'text','emotion','style'}]. Returns (pcm_bytes, rate). Same prompt shape as the earlier KM renderer, one request.
    register: 'presenter' (the default; pk picked sample A on 2026-11-29) or 'friend' (talking; kept as an option).
    pace: None (normal) or 'slow' - a measured, unhurried delivery direction added to the prompt;
    the words stay verbatim (GLM glm11 + pk 'follow everything glm is telling' 2026-12-05: the
    contract binds the writer, not the TTS delivery; no ffmpeg tempo, alignment stays honest)."""
    friend = 'Nepali friend telling a friend' if lang == 'ne' else 'friend telling a friend'
    who_reg = 'Nepali news presenter' if lang == 'ne' else 'news presenter'
    def tone(t):
        if t['emotion'] in KM_TONES:
            base = KM_TONES[t['emotion']] if lang == 'ne' else KM_TONES[t['emotion']].replace('Nepali news presenter', 'news presenter')
            return base if register == 'presenter' else base.replace(who_reg, friend)
        return 'Say this in a %s tone, like a %s:' % (t['style'], friend if register != 'presenter' else ('Nepali ' if lang == 'ne' else '') + 'presenter')
    directed = '\n\n'.join('[DELIVERY ONLY, DO NOT SPEAK: ' + tone(t) + ']\n' + t['text'] for t in turns)
    who = 'Nepali' if lang == 'ne' else 'English'
    how = ('a clear %s presenter voice' % who) if register == 'presenter' else ('a natural %s talking voice, one friend telling another' % who)
    prompt = (f'Read the following {who} paragraphs VERBATIM, in order, in {how}. '
              'Emotion is only in delivery; keep every narration word unchanged. '
              'Bracketed DELIVERY ONLY lines are stage directions, NOT narration: never speak them. '
              'Follow each paragraph delivery direction, without adding words, explanations or repeated words. '
              'Between paragraphs take only a short natural breath of about a third of a second, never a long pause, and never speak the pause instruction. '
              + ('Pace the whole read measured and unhurried, a little slower than a typical news read, with a short natural beat between sentences; still keep every word exactly as written. ' if pace == 'slow' else '')
              + 'Read each narration paragraph below exactly once:\n\n' + directed)
    return speech(prompt)
