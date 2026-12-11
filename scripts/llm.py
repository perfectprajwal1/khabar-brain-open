"""Provider layer for the brain. Free tiers only, no cards.
Roles: writer roles (research, script, humanizer) run on WRITER provider; reviewer roles (hook, director) run on
REVIEWER provider, a different model family so the writer does not grade its own work.
Default: writer = Gemini, reviewer = Groq (Qwen). Models are fixed for the whole run, never mixed mid-run.
Rules:
- The approved chain (pk 2026-11-26, made the always-on default pk 2026-12-04 after a reserve refill died on a
  Gemini 503 'no fallback'): Gemini -> NVIDIA ultra -> NVIDIA lightning -> Groq. Advances on explicit 429/5xx,
  timeout, or empty output (no text / null text); one attempt per provider, never backward,
  same prompt and constraints. A timeout remains unknown upstream; the user accepts that the fallback can
  duplicate text work. Never replay a provider. KB_TEXT_GROQ_FALLBACK=0 disables deliberately.
- All other provider failures stop. Voice always stays Gemini.
- Bad JSON: exactly one bounded repair request (temperature 0, content unchanged) on whichever provider served,
  fallback included; a second bad answer stops (the decision's repair rule).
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
NVIDIA_BACKUP_MODEL = os.environ.get('NVIDIA_BACKUP_MODEL', 'nvidia/nemotron-3.5-lightning-30b-a3b')   # live catalog id 2026-12-05 (the bare 'nemotron-3.5-lightning' id now 404s); the decision's NVIDIA backup link (memory: khabar-brain-model-chain)
NVIDIA_URL = 'https://integrate.api.nvidia.com/v1/chat/completions'
# Text fallback chain, pk 2026-11-26, always-on since pk 2026-12-04: Gemini, then NVIDIA Nemotron
# (ultra, then lightning backup), then Groq. Advances on a definite refusal (429/5xx), timeout, or empty
# output; never backward; one attempt per provider; voice stays Gemini.
TEXT_CHAIN = ['gemini', 'nvidia', 'groq']
PROVIDER_KEY_ENV = {'gemini': 'GEMINI_API_KEY', 'nvidia': 'NVIDIA_API_KEY', 'groq': 'GROQ_API_KEY'}
# Z.ai GLM (pk 2026-12-05: key saved in the vault; standing 'follow everything glm' covers wiring
# it as the LAST free fallback for reviewer / hook / claim-recall roles). Appended ONLY when the
# key is actually present in the env, so runs without the secret behave exactly as before; set
# KB_TEXT_ZAI_FALLBACK=0 to disable deliberately even when the key exists. Free tier only: a 429
# or any failure stops, never retries. Voice stays Gemini.
ZAI_MODEL = os.environ.get('ZAI_GLM_MODEL', 'glm-4.5-flash')
ZAI_URL = 'https://api.z.ai/api/paas/v4/chat/completions'
if os.environ.get('ZAI_GLM_API_KEY') and os.environ.get('KB_TEXT_ZAI_FALLBACK', '1') == '1':
    TEXT_CHAIN.append('zai')
    PROVIDER_KEY_ENV['zai'] = 'ZAI_GLM_API_KEY'
WRITER = os.environ.get('BRAIN_WRITER', 'gemini')
REVIEWER = os.environ.get('BRAIN_REVIEWER', 'groq' if WRITER == 'gemini' else 'gemini')
# 'nepali' is the post-language stage that re-voices the already-verified lines in Nepali
# (nepali_pass.py calls llm.run('nepali', ...)). Without this key provider_for() raised KeyError('nepali')
# on every Nepali reel whose earlier stages never fell over to a second provider, so the whole build
# crashed at the last gate. It is a writer-side translation, not an independent review.
ROLE_SIDE = {'research': 'writer', 'script': 'writer', 'humanizer': 'writer', 'hook': 'reviewer', 'director': 'reviewer', 'factcheck': 'reviewer', 'hook_ideas': 'writer', 'nepali': 'writer'}
LOG = []
TEXT_FAIL = [False]   # set when a text provider answered 429/5xx or did not answer: the only case the workflow may fail over on
UNKNOWN = [False]     # set when a text request got no answer (timeout, connection): outcome unknown, no automatic replay
FAILOVER_FROM = os.environ.get('BRAIN_FAILOVER_FROM', '')
_last = {}
AUTO_GROQ = os.environ.get('KB_TEXT_GROQ_FALLBACK', '1') == '1'   # pk 2026-12-04: the approved chain is the default on EVERY text path; set '0' only to disable deliberately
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
    _note('groq', body.get('model'), body, d, t)
    return re.sub(r'<think>.*?</think>', '', t, flags=re.S)


# 2026-12-11: a 32-word story could not be diagnosed from the request record, because the record held only the
# response text. Every request now leaves behind what it cost and why it stopped, so the next short answer can be
# read rather than guessed at: the token budget it was given, the provider's finish reason, and the response size.
LAST_META: dict = {}


def _note(provider, model, body, d, text):
    ch = (d.get('choices') or [{}])[0]
    LAST_META.clear()
    LAST_META.update({'provider': provider,
                      'model': model,
                      'max_tokens': body.get('max_tokens'),
                      'finish_reason': ch.get('finish_reason'),
                      'usage': d.get('usage'),
                      'response_words': len((text or '').split()),
                      'response_chars': len(text or '')})
    return text


def _nvidia_call(model, prompt, temperature):
    key = os.environ.get('NVIDIA_API_KEY', '')
    if not key:
        raise Stop('NVIDIA_API_KEY is not set.')
    wait = 2 - (time.time() - _last.get('nvidia', 0))
    if wait > 0:
        time.sleep(wait)
    # Thinking mode burns the token budget on hidden reasoning and returns null content (seen live 2026-11-26);
    # enable_thinking=false makes Nemotron answer directly. 4000 leaves room for long script JSON.
    body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}], 'temperature': temperature, 'max_tokens': 4000,
            'response_format': {'type': 'json_object'},   # live-tested on ultra + lightning-30b 2026-12-05: accepted, clean JSON back; kills the malformed-JSON repair class on NVIDIA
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
    _note('nvidia', model, body, d, t)
    return re.sub(r'<think>.*?</think>', '', t, flags=re.S)


def _nvidia(prompt, temperature):
    # The approved chain's NVIDIA link is ultra -> lightning (memory: khabar-brain-model-chain):
    # one attempt on the backup model when the primary definitely refuses or returns empty output.
    try:
        return _nvidia_call(NVIDIA_MODEL, prompt, temperature)
    except Stop as e:
        if NVIDIA_BACKUP_MODEL and NVIDIA_BACKUP_MODEL != NVIDIA_MODEL and re.search(r'429|HTTP 5\d\d|no text|null text', str(e)):
            return _nvidia_call(NVIDIA_BACKUP_MODEL, prompt, temperature)
        raise


def _zai(prompt, temperature):
    key = os.environ.get('ZAI_GLM_API_KEY', '')
    if not key:
        raise Stop('ZAI_GLM_API_KEY is not set.')
    body = {'model': ZAI_MODEL, 'messages': [{'role': 'user', 'content': prompt}], 'temperature': temperature,
            'max_tokens': 4000, 'response_format': {'type': 'json_object'}}
    req = urllib.request.Request(ZAI_URL, data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key,
                                          'User-Agent': 'khabar-brain'}, method='POST')
    _last['zai'] = time.time()
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        msg = e.read().decode('utf-8', 'replace')[:300].replace(key, '***')
        if e.code == 429:
            raise Stop('Z.ai GLM returned 429 (free-tier limit). Stopped, no retry. ' + msg)
        raise Stop(f'Z.ai GLM HTTP {e.code}. Stopped, no retry. ' + msg)
    except Exception as e:
        raise Stop('Z.ai GLM request failed (%s). Stopped, no retry.' % type(e).__name__)
    try:
        t = d['choices'][0]['message']['content']
    except Exception:
        raise Stop('Z.ai GLM returned no text: ' + json.dumps(d)[:300])
    if t is None:
        raise Stop('Z.ai GLM returned null text. Stopped, no retry.')
    _note('zai', body.get('model'), body, d, t)
    return re.sub(r'<think>.*?</think>', '', t, flags=re.S)


CALL = {'gemini': (_gemini, lambda: GEMINI_MODEL), 'nvidia': (_nvidia, lambda: NVIDIA_MODEL), 'groq': (_groq, lambda: GROQ_MODEL),
        'zai': (_zai, lambda: ZAI_MODEL)}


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
    start = ACTIVE_TEXT_PROVIDER[0] or provider_for(role)
    if start not in CALL:
        raise Stop('Unknown provider ' + start)
    chain = [p for p in TEXT_CHAIN if p in CALL and (p == start or os.environ.get(PROVIDER_KEY_ENV.get(p, '')))]
    idx0 = chain.index(start) if start in chain else -1
    providers = chain[idx0:] if idx0 >= 0 else [start]
    # pk 2026-12-05 ('do best'): reviewer steps (hook/director/factcheck) fail over down the
    # chain when Groq refuses, times out, is marked blocked or returns empty - never to the
    # writer's own family, so the second opinion stays independent of the writer. Role-local:
    # a reviewer failover never drags the writer off its provider (ACTIVE_TEXT_PROVIDER below).
    if ROLE_SIDE.get(role) == 'reviewer' and idx0 > 0:
        providers = [start] + [p for p in reversed(chain[:idx0]) if p != WRITER]
    import quota_state
    last = None
    for attempt, prov in enumerate(providers):
        if attempt:
            # Advancing the approved chain: same prompt and constraints, one attempt per provider, never backward.
            if not os.environ.get(PROVIDER_KEY_ENV[prov]):
                raise Stop(prov + ' fallback requested but repository secret unavailable; stopped.')
            FALLBACK_USED[0] = True
            if ROLE_SIDE.get(role) != 'reviewer':
                ACTIVE_TEXT_PROVIDER[0] = prov   # reviewer failover stays role-local (pk 2026-12-05)
        fn, model = CALL[prov]
        def request(fn, prompt, temperature, prov=prov):
            directory = os.environ.get('KB_REQUEST_STATE_DIR')
            if not directory:
                return fn(prompt, temperature)
            from request_checkpoint import Checkpoints
            import hashlib
            key = prov + ':' + role + ':' + hashlib.sha256(prompt.encode()).hexdigest()
            return Checkpoints(directory).run(key, lambda: fn(prompt, temperature), meta=lambda: dict(LAST_META))
        try:
            blocked = quota_state.is_blocked(prov)
            if blocked:  # earlier 429: skip without spending a call (pk: never stop, but never burn quota)
                raise Stop('%s 429 (free-tier limit): marked blocked until %s; no call spent.' % (prov, blocked))
            raw = request(fn, prompt, temperature)
        except Stop as e:
            last = e
            known = bool(re.search(r'429|HTTP 5\d\d', str(e)))
            if known and '429' in str(e) and 'marked blocked' not in str(e):
                quota_state.mark(prov)
            if known:TEXT_FAIL[0] = True
            elif re.search(r'request failed', str(e)):UNKNOWN[0] = True
            timed_out = bool(re.search(r'TimeoutError|timed out', str(e), re.I))
            local_budget = 'LOCAL_BUDGET' in str(e)   # stopped before any request: nothing was sent, so advancing is policy-safe
            empty = bool(re.search(r'returned no text|returned null text', str(e)))   # pk 2026-12-04: empty output advances the chain too
            eligible = bool(AUTO_GROQ and attempt < len(providers) - 1 and (known or timed_out or local_budget or empty))
            LOG.append({'role': role, 'provider': prov, 'model': model(), 'status': 'failed', 'known_refusal': known, 'unknown_outcome': not known, 'timed_out': timed_out, 'local_budget': local_budget, 'empty_output': empty, 'fallback_eligible': eligible})
            if not eligible:raise
            # Authorised timeout fallback may duplicate upstream work; preserve the prior provider's
            # unknown-outcome checkpoint and never replay it (checkpoint key carries the provider).
            continue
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
    raise last or Stop('text chain exhausted for role ' + role)


def save_log(path):
    import pathlib
    pathlib.Path(path).write_text(json.dumps({'writer': WRITER, 'reviewer': REVIEWER, 'failover_from': FAILOVER_FROM or None,
                                              'reviewer_independent': WRITER != REVIEWER, 'calls': LOG,
                                              'auto_groq_enabled':AUTO_GROQ,'fallback_used':FALLBACK_USED[0],'active_text_provider':ACTIVE_TEXT_PROVIDER[0],
                                              'note':'Always-on (pk 2026-12-04): text fallback chain Gemini -> NVIDIA ultra -> NVIDIA lightning -> Groq on explicit 429/5xx, timeout or empty output; one attempt per provider, subsequent text stays on the new provider. Timeout leaves the prior outcome unknown and may duplicate upstream work. No fallback on other network errors/auth/validation; bad JSON gets one repair on the same provider, a second bad answer stops. Voice remains Gemini. Successful and failed roles are recorded; not an independent review after fallback.'}, indent=2))


def preflight(need_tts=True):
    """Fail BEFORE any request if a key for a planned provider is missing, so no quota is spent on a doomed run."""
    need = {WRITER, REVIEWER} | ({'gemini'} if need_tts else set())
    for prov in need:
        env = PROVIDER_KEY_ENV.get(prov)
        if not env or not os.environ.get(env):
            raise Stop(f'{prov}: key {env} is not set. Nothing was requested.')
