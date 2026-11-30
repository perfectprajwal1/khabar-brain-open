"""Provider layer for the brain. Free tiers only, no cards.
Roles: writer roles (research, script, humanizer) run on WRITER provider; reviewer roles (hook, director) run on
REVIEWER provider, a different model family so the writer does not grade its own work.
Default: writer = Gemini, reviewer = Groq (Qwen). Models are fixed for the whole run, never mixed mid-run.
Rules:
- Opt-in KB_TEXT_GROQ_FALLBACK allows ONE Gemini-text to Groq fallback on
  explicit429/5xx or timeout. A timeout remains unknown upstream; the user
  accepts that the fallback can duplicate text work. Never replay Gemini.
- All other provider failures stop. Voice always stays Gemini.
- Bad JSON: exactly one bounded repair request (temperature 0, content unchanged) on whichever provider served, fallback included; a second bad answer stops.
- Every artifact records provider, model and role in draft/llm_log.json.
Keys come from env (GEMINI_API_KEY, GROQ_API_KEY), never printed or stored.
"""
import json, os, re, time, urllib.error, urllib.request

import gemini
from gemini import Stop

GEMINI_MODEL = os.environ.get('GEMINI_TEXT_MODEL', 'gemini-3.8-flash')
GROQ_SPACING_S = int(os.environ.get('GROQ_SPACING_S', '70'))
GROQ_MODEL = os.environ.get('GROQ_MODEL', 'qwen/qwen3.8-27b')   # name verified against Groq's models list 2026-11-23 (qwen3-32b is not offered)
NVIDIA_MODEL = os.environ.get('NVIDIA_MODEL', 'nvidia/nemotron-3-ultra-550b-a55b')   # strongest chat model in the live catalog 2026-11-26; tested on his new key: valid reel-shaped JSON, 7s, thinking disabled
NVIDIA_URL = 'https://integrate.api.nvidia.com/v1/chat/completions'
# Text fallback chain, pk 2026-11-26: Gemini, then NVIDIA Nemotron (his free key), then Groq.
# Advances only on a definite refusal (429/5xx) or timeout; never backward; one attempt per provider; voice stays Gemini.
TEXT_CHAIN = ['gemini', 'nvidia', 'groq']
PROVIDER_KEY_ENV = {'gemini': 'GEMINI_API_KEY', 'nvidia': 'NVIDIA_API_KEY', 'groq': 'GROQ_API_KEY'}
WRITER = os.environ.get('BRAIN_WRITER', 'gemini')
REVIEWER = os.environ.get('BRAIN_REVIEWER', 'groq' if WRITER == 'gemini' else 'gemini')
ROLE_SIDE = {'research': 'writer', 'script': 'writer', 'humanizer': 'writer', 'hook': 'reviewer', 'director': 'reviewer', 'factcheck': 'reviewer'}
LOG = []
TEXT_FAIL = [False]   # set when a text provider answered 429/5xx or did not answer: the only case the workflow may fail over on
UNKNOWN = [False]     # set when a text request got no answer (timeout, connection): outcome unknown, no automatic replay
FAILOVER_FROM = os.environ.get('BRAIN_FAILOVER_FROM', '')
_last = {}
AUTO_GROQ = os.environ.get('KB_TEXT_GROQ_FALLBACK') == '1'
FALLBACK_USED = [False]
ACTIVE_TEXT_PROVIDER = [None]


def provider_for(role):
    return WRITER if ROLE_SIDE[role] == 'writer' else REVIEWER


def _gemini(prompt, temperature):
    gemini.TEXT_MODEL = GEMINI_MODEL
    payload = {'contents': [{'parts': [{'text': prompt}]}], 'generationConfig': {'temperature': temperature, 'responseMimeType': 'application/json'}}
    d = gemini._post(GEMINI_MODEL, payload)
    try:
        return ''.join(p.get('text', '') for p in d['candidates'][0]['content']['parts'])
    except Exception:
        raise Stop('Gemini returned no text: ' + json.dumps(d)[:300])


def _groq(prompt, temperature):
    budget = int(os.environ.get('GROQ_INPUT_BUDGET_BYTES', '20000'))
    if len(prompt.encode('utf-8'))>budget:
        raise Stop('LOCAL_BUDGET Groq prompt exceeds %d-byte input budget; stopped locally before request.' % budget)
    key = os.environ.get('GROQ_API_KEY', '')
    if not key:
        raise Stop('GROQ_API_KEY is not set.')
    # Groq free tier caps Qwen at ~1000 output tokens per minute. Pace requests so each one gets its own minute.
    # This is pacing, not a retry: a request that fails is never resent.
    wait = GROQ_SPACING_S - (time.time() - _last.get('groq', 0))
    if wait > 0:
        time.sleep(wait)
    body = {'model': GROQ_MODEL, 'messages': [{'role': 'user', 'content': '/no_think\n' + prompt}], 'temperature': temperature, 'max_tokens': 900,
            'response_format': {'type': 'json_object'}}
    req = urllib.request.Request('https://api.groq.com/openai/v1/chat/completions', data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key, 'User-Agent': 'khabar-brain'}, method='POST')
    _last['groq'] = time.time()
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        msg = e.read().decode('utf-8', 'replace')[:300].replace(key, '***')
        if e.code == 429:
            raise Stop('Groq returned 429 (free-tier limit). Stopped, no retry, no automatic switch. ' + msg)
        raise Stop(f'Groq HTTP {e.code}. Stopped, no retry. ' + msg)
    except Exception as e:
        raise Stop('Groq request failed (%s). Stopped, no retry.' % type(e).__name__)
    try:
        t = d['choices'][0]['message']['content']
    except Exception:
        raise Stop('Groq returned no text: ' + json.dumps(d)[:300])
    return re.sub(r'<think>.*?</think>', '', t, flags=re.S)


def _nvidia(prompt, temperature):
    key = os.environ.get('NVIDIA_API_KEY', '')
    if not key:
        raise Stop('NVIDIA_API_KEY is not set.')
    wait = 2 - (time.time() - _last.get('nvidia', 0))
    if wait > 0:
        time.sleep(wait)
    # Thinking mode burns the token budget on hidden reasoning and returns null content (seen live 2026-11-26);
    # enable_thinking=false makes Nemotron answer directly. 4000 leaves room for long script JSON.
    body = {'model': NVIDIA_MODEL, 'messages': [{'role': 'user', 'content': prompt}], 'temperature': temperature, 'max_tokens': 4000,
            'chat_template_kwargs': {'enable_thinking': False}}
    req = urllib.request.Request(NVIDIA_URL, data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key,
                                          'User-Agent': 'khabar-brain'}, method='POST')
    _last['nvidia'] = time.time()
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        msg = e.read().decode('utf-8', 'replace')[:300].replace(key, '***')
        if e.code == 429:
            raise Stop('NVIDIA returned 429 (free-tier limit). Stopped, no retry. ' + msg)
        raise Stop(f'NVIDIA HTTP {e.code}. Stopped, no retry. ' + msg)
    except Exception as e:
        raise Stop('NVIDIA request failed (%s). Stopped, no retry.' % type(e).__name__)
    try:
        t = d['choices'][0]['message']['content']
    except Exception:
        raise Stop('NVIDIA returned no text: ' + json.dumps(d)[:300])
    if t is None:
        raise Stop('NVIDIA returned null text (thinking model). Stopped, no retry.')
    return re.sub(r'<think>.*?</think>', '', t, flags=re.S)


CALL = {'gemini': (_gemini, lambda: GEMINI_MODEL), 'nvidia': (_nvidia, lambda: NVIDIA_MODEL), 'groq': (_groq, lambda: GROQ_MODEL)}


def _parse(t):
    m = re.search(r'\{.*\}|\[.*\]', t, re.S)
    cand = m.group(0) if m else t
    try:
        return json.loads(cand)
    except Exception:
        pass
    dec = json.JSONDecoder()
    for i, ch in enumerate(t):
        if ch in '{[':
            try:
                obj, _ = dec.raw_decode(t[i:])
                return obj
            except Exception:
                continue
    raise ValueError('no valid JSON found')


def run(role, prompt, temperature=0.6, shape=''):
    prov = ACTIVE_TEXT_PROVIDER[0] or provider_for(role)
    if prov not in CALL:
        raise Stop('Unknown provider ' + prov)
    fn, model = CALL[prov]
    def request(fn,prompt,temperature):
        directory=os.environ.get('KB_REQUEST_STATE_DIR')
        if not directory:return fn(prompt,temperature)
        from request_checkpoint import Checkpoints
        import hashlib
        key=prov+':'+role+':'+hashlib.sha256(prompt.encode()).hexdigest()
        return Checkpoints(directory).run(key,lambda:fn(prompt,temperature))
    chain = [p for p in TEXT_CHAIN if p in CALL and (p == prov or os.environ.get(PROVIDER_KEY_ENV.get(p, '')))]
    import quota_state
    while True:
        try:
            blocked = quota_state.is_blocked(prov)
            if blocked:  # earlier 429: skip without spending a call (pk: never stop, but never burn quota)
                raise Stop('%s 429 (free-tier limit): marked blocked until %s; no call spent.' % (prov, blocked))
            raw = request(fn,prompt,temperature)
            break
        except Stop as e:
            known = bool(re.search(r'429|HTTP 5\d\d', str(e)))
            if known and '429' in str(e) and 'marked blocked' not in str(e):
                quota_state.mark(prov)
            if known:TEXT_FAIL[0] = True
            elif re.search(r'request failed',str(e)):UNKNOWN[0] = True
            timed_out = bool(re.search(r'TimeoutError|timed out',str(e),re.I))
            local_budget = 'LOCAL_BUDGET' in str(e)   # stopped before any request: nothing was sent, so advancing is policy-safe
            idx = chain.index(prov) if prov in chain else -1
            eligible = bool(AUTO_GROQ and 0 <= idx < len(chain) - 1 and (known or timed_out or local_budget))
            LOG.append({'role':role,'provider':prov,'model':model(),'status':'failed','known_refusal':known,'unknown_outcome':not known,'timed_out':timed_out,'local_budget':local_budget,'fallback_eligible':eligible})
            if not eligible:raise
            prov = chain[idx + 1]
            if not os.environ.get(PROVIDER_KEY_ENV[prov]):raise Stop(prov + ' fallback requested but repository secret unavailable; stopped.')
            FALLBACK_USED[0]=True;ACTIVE_TEXT_PROVIDER[0]=prov
            fn,model=CALL[prov]
            # Same prompt and constraints. Authorised timeout fallback may duplicate upstream work;
            # preserve the prior provider's unknown-outcome checkpoint and never replay it.
            # One role attempt per fallback provider; the single bounded JSON repair below still applies.
    repaired = False
    try:
        obj = _parse(raw)
    except Exception:
        repaired = True      # exactly one repair request, same provider (fallback included)
        raw2 = fn('The text below was supposed to be ONE valid JSON object' + (' shaped like: ' + shape if shape else '') +
                  '. Return ONLY the corrected JSON, change no content.\n\n' + raw[:12000], 0.0)
        try:
            obj = _parse(raw2)
        except Exception:
            raise Stop(f'{prov} returned invalid JSON twice for role {role}. Stopped.')
    LOG.append({'role': role, 'provider': prov, 'model': model(), 'json_repaired': repaired, 'at': time.strftime('%H:%M:%S')})
    return obj, {'provider': prov, 'model': model(), 'role': role}


def save_log(path):
    import pathlib
    pathlib.Path(path).write_text(json.dumps({'writer': WRITER, 'reviewer': REVIEWER, 'failover_from': FAILOVER_FROM or None,
                                              'reviewer_independent': WRITER != REVIEWER, 'calls': LOG,
                                              'auto_groq_enabled':AUTO_GROQ,'fallback_used':FALLBACK_USED[0],'active_text_provider':ACTIVE_TEXT_PROVIDER[0],
                                              'note':'Opt-in: text fallback chain Gemini -> NVIDIA Nemotron -> Groq on explicit 429/5xx or timeout; one attempt per provider, subsequent text stays on the new provider. Timeout leaves the prior outcome unknown and may duplicate upstream work. No fallback on other network errors/auth/validation. Voice remains Gemini. Successful and failed roles are recorded; not an independent review after fallback.'}, indent=2))


def preflight(need_tts=True):
    """Fail BEFORE any request if a key for a planned provider is missing, so no quota is spent on a doomed run."""
    need = {WRITER, REVIEWER} | ({'gemini'} if need_tts else set())
    for prov in need:
        env = PROVIDER_KEY_ENV.get(prov)
        if not env or not os.environ.get(env):
            raise Stop(f'{prov}: key {env} is not set. Nothing was requested.')
