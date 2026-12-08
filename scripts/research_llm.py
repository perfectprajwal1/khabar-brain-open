"""Tiny NVIDIA chat helper for the researcher scripts (key from env NVIDIA_API_KEY, never printed)."""
import os, json, urllib.request

def llm(p, model='nvidia/nemotron-3-ultra-550b-a55b', max_tokens=6000, temperature=0.7):
    key = os.environ['NVIDIA_API_KEY']
    body = json.dumps({'model': model, 'messages': [{'role': 'user', 'content': p}], 'max_tokens': max_tokens, 'temperature': temperature,
                       'stream': False, 'chat_template_kwargs': {'enable_thinking': False}}).encode()
    r = urllib.request.urlopen(urllib.request.Request('https://integrate.api.nvidia.com/v1/chat/completions', data=body,
                               headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'}), timeout=120)
    return json.load(r)['choices'][0]['message'].get('content') or ''
