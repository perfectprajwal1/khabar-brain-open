"""Autogrow: turn a recorded card request into a REVIEWED PR with a new card template.

pk 2026-11-26 'Autogrow': when a story needs a card type the library lacks, the designer
searches free/open skills and repos, a review step checks the license and renders the result,
and only then does the new card join the library. Nothing unreviewed goes into a reel: this
script only ever opens a pull request. main and the reel pipeline change only after a human
review merges the PR.

Flow: card-request.json (recorded by brain.py when the model asks for an unknown template)
-> search GitHub (license allowlist) -> the text chain drafts a template (validator + renderer)
-> static checks -> full test suite -> headless render of the sample -> branch + PR.

CLI: python scripts/card_grow.py path/to/card-request.json
Env: GITHUB_TOKEN (or the origin remote token) plus the text-chain keys (GEMINI/NVIDIA/GROQ).
"""
import json, os, re, subprocess, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, os.path.join(ROOT, 'validator'))

ALLOWED_LICENSES = {'mit', 'apache-2.0', 'bsd-2-clause', 'bsd-3-clause'}
NAME_RE = re.compile(r'^[a-z][a-z0-9_]{2,20}$')
BANNED_PY = ('import os', 'import sys', 'import subprocess', 'urllib', 'socket', 'open(', 'eval(', 'exec(', '__import__', 'getattr(', 'globals(', 'locals(')
BANNED_JS = ('fetch(', 'XMLHttpRequest', 'http://', 'https://', 'eval(', 'document.write', 'import(', 'localStorage', 'innerHTML=document')

SHAPE = ('{"name":"snake_case_new_template","reason":"why this card fits the story",'
         '"sources":[{"url":"...","license":"mit"}],"validator_py":"def validate_<name>(spec, E, ctx): ...",'
         '"renderer_js":"if(T==\'<name>\'){ ... }","visual_py":"def visual_<name>(spec): return {...} or empty string",'
         '"sample_spec":{...}}')


def gh(path, token, method='GET', body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request('https://api.github.com' + path, data=data, method=method,
                                 headers={'Authorization': 'token ' + token, 'Accept': 'application/vnd.github+json',
                                          'Content-Type': 'application/json', 'User-Agent': 'khabar-brain-card-grow'})
    return json.load(urllib.request.urlopen(req, timeout=30))


def search_candidates(query, token, limit=5):
    """GitHub repos matching query, license allowlist only, ranked by stars."""
    d = gh('/search/repositories?q=' + urllib.parse.quote(query) + '&sort=stars&order=desc&per_page=20', token)
    out = []
    for r in d.get('items', []):
        lic = ((r.get('license') or {}).get('spdx_id') or '').lower()
        if lic not in ALLOWED_LICENSES:
            continue
        out.append({'full_name': r['full_name'], 'url': r['html_url'], 'license': lic,
                    'stars': r['stargazers_count'], 'description': (r.get('description') or '')[:200]})
        if len(out) >= limit:
            break
    return out


def draft_template(request, candidates):
    """Ask the text chain to design the new template from the request and the licensed sources."""
    import llm
    prompt = """You design ONE new card template for the khabar-brain reel pipeline.
Brand is fixed and may not change: dark maroon background (#4a0d12 to #0b0606), paper #F3EDE3, red #D7141E, gold #FFDC00, Mukta fonts, 1080x960 card, English only.
A card request was recorded because the designer brain wanted a card type the library lacks:
%s
Existing templates (do not reinvent these): beats, counter, compare_bars, gauge, table, checklist, envelope.
Licensed open sources you may take layout and motion ideas from (say what you took from where; never copy code verbatim):
%s
Rules for your answer:
- name: a new snake_case template name.
- validator_py: define validate_<name>(spec, E, ctx). Append problems to the list E. ctx has ctx['claims'] ([{'id','text'}]), ctx['nums'] (text -> set of number strings, digits and number words), ctx['plain'] (strips [[ ]] markup), ctx['icons'] (allowed icon names). Standard library only, no imports other than re and json, no file or network access. Every number and claim id in the spec's fields MUST be checked against the claims, like the existing templates do.
- visual_py: define visual_<name>(spec) -> dict with only the fields the renderer reads, or an empty string if the spec fields pass through unchanged.
- renderer_js: one branch `if(T=='<name>'){...}` for assets/demo/cards.html. Available helpers: h(html-string) appends to the card, P is the spec, ic(name) returns an icon svg, words(title,delay,gap) builds the animated headline, t1 is when the headline finishes. CSS classes you may reuse: pill pop dark, badge, ic, circle pop, abs pop. Inline styles for the rest. No network, no new fonts, no new colors beyond the brand vars (--paper, --red, --gold, --dim, --maroon2).
- sample_spec: a complete valid spec of your template for THIS story's claims (template, title with exactly one [[red]] word, tag_icon, and your fields, every number and claim id real).
Reply ONLY JSON shaped like: %s""" % (json.dumps(request, indent=1)[:6000], json.dumps(candidates, indent=1), SHAPE)
    obj, _info = llm.run('designer', prompt, temperature=0.4, shape=SHAPE)
    return obj


def check_draft(draft, candidates):
    """Static review of the model's design before anything runs. Returns a list of problems."""
    import card_spec
    E = []
    name = str(draft.get('name', ''))
    if not NAME_RE.match(name):
        E.append('name %r is not a new snake_case slug' % name)
    if name in card_spec.TEMPLATES:
        E.append('template %r already exists' % name)
    urls = {c['url'] for c in candidates}
    srcs = draft.get('sources') or []
    if not srcs or any(not isinstance(s, dict) or s.get('url') not in urls for s in srcs):
        E.append('sources must be a non-empty subset of the searched candidates (license-checked)')
    vp = str(draft.get('validator_py', ''))
    if 'def validate_%s(spec, E, ctx):' % name not in vp:
        E.append('validator_py must define validate_%s(spec, E, ctx)' % name)
    if any(b in vp for b in BANNED_PY):
        E.append('validator_py uses a banned construct (file/network/dynamic access)')
    try:
        compile(vp, '<grow-validator>', 'exec')
    except Exception as e:
        E.append('validator_py does not compile: %s' % e)
    vpy = str(draft.get('visual_py', ''))
    if vpy:
        if 'def visual_%s(spec):' % name not in vpy:
            E.append('visual_py must define visual_%s(spec)' % name)
        if any(b in vpy for b in BANNED_PY):
            E.append('visual_py uses a banned construct')
        try:
            compile(vpy, '<grow-visual>', 'exec')
        except Exception as e:
            E.append('visual_py does not compile: %s' % e)
    rj = str(draft.get('renderer_js', ''))
    if "if(T=='%s'){" % name not in rj:
        E.append("renderer_js must contain the branch if(T=='%s'){" % name)
    if any(b in rj for b in BANNED_JS):
        E.append('renderer_js uses a banned construct (network/eval)')
    sample = draft.get('sample_spec')
    if not isinstance(sample, dict) or sample.get('template') != name:
        E.append('sample_spec must be an object with template == %r' % name)
    return E


def apply_template(root, draft):
    """Insert the reviewed draft into the marked regions. Returns the list of changed repo-relative paths."""
    import card_spec
    name = draft['name']
    srcs = '\n'.join('#   - %s (%s)' % (s['url'], s.get('license', '?')) for s in draft['sources'])

    sp = os.path.join(root, 'validator', 'card_spec.py')
    s = open(sp).read()
    marker = '# CARD-GROW-TEMPLATES: card_grow.py registers reviewed templates below (PR-reviewed only, never direct to main)'
    assert marker in s
    s = s.replace(marker, marker + "\nTEMPLATES.add('%s')" % name)
    block = ('\n\n# grow template %r (%s). Sources reviewed by card_grow (license allowlist):\n%s\n'
             % (name, draft.get('reason', '')[:200], srcs))
    block += draft['validator_py'].strip() + "\nEXTRA_VALIDATORS['%s'] = (validate_%s,)\n" % (name, name)
    if draft.get('visual_py'):
        block += draft['visual_py'].strip() + "\nEXTRA_VISUALS['%s'] = visual_%s\n" % (name, name)
    vmark = '# CARD-GROW-VALIDATORS: card_grow.py inserts reviewed template validators and visual extractors below this line'
    assert vmark in s
    s = s.replace(vmark, vmark + block)
    open(sp, 'w').write(s)

    hp = os.path.join(root, 'assets', 'demo', 'cards.html')
    h = open(hp).read()
    hmark = '// CARD-GROW-RENDERERS: card_grow.py inserts reviewed template renderers above this line'
    assert hmark in h
    h = h.replace(hmark, draft['renderer_js'].strip() + '\n' + hmark)
    open(hp, 'w').write(h)

    tp = os.path.join(root, 'tests', 'test_card_grow_%s.py' % name)
    sample = json.dumps(draft['sample_spec'])
    claims = json.dumps(draft.get('_claims', []))
    open(tp, 'w').write(GENERATED_TEST % {'name': name, 'sample': sample, 'claims': claims})
    return ['validator/card_spec.py', 'assets/demo/cards.html', 'tests/test_card_grow_%s.py' % name]


GENERATED_TEST = '''import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'validator'))
import card_spec

SAMPLE = %(sample)s
CLAIMS = %(claims)s


class Grow_%(name)s(unittest.TestCase):
    def test_sample_spec_passes(self):
        errs, _ = card_spec.validate_spec(SAMPLE, CLAIMS)
        self.assertEqual(errs, [])

    def test_ungrounded_number_fails(self):
        bad = dict(SAMPLE)
        w = bad['title'].split()
        w[-1] = '99'
        bad['title'] = ' '.join(w)
        errs, _ = card_spec.validate_spec(bad, CLAIMS)
        self.assertTrue(errs)


if __name__ == '__main__':
    unittest.main()
'''


def self_check(root, draft, png_path):
    """Full suite + headless render of the new template's sample. Returns (ok, detail)."""
    r = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests'], cwd=root,
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        return False, 'test suite failed:\n' + (r.stdout + r.stderr)[-2000:]
    import card_spec
    spec = dict(draft['sample_spec'])
    vis = card_spec.build_visual(spec)
    vis['seconds'] = 6
    url = 'file://' + os.path.join(root, 'assets', 'demo', 'cards.html') + '#' + urllib.parse.quote(json.dumps(vis))
    r = subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--window-size=1080,960',
                        '--screenshot=' + png_path, '--virtual-time-budget=12000', url],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not os.path.exists(png_path) or os.path.getsize(png_path) < 20000:
        return False, 'headless render failed: ' + (r.stderr[-500:] or 'no png')
    return True, 'suite green, rendered %d bytes' % os.path.getsize(png_path)


def open_pr(root, draft, paths, png_path, request, token):
    """Branch, commit the explicit paths, push, open the review PR. Never touches main directly."""
    name = draft['name']
    branch = 'card-grow/' + name
    subprocess.run(['git', 'checkout', '-b', branch], cwd=root, check=True)
    png_rel = os.path.join('assets', 'card-grow', name + '.png')
    os.makedirs(os.path.join(root, 'assets', 'card-grow'), exist_ok=True)
    import shutil
    shutil.copy(png_path, os.path.join(root, png_rel))
    subprocess.run(['git', 'add'] + paths + [png_rel], cwd=root, check=True)
    msg = ('card-grow: new template %r (autogrow, review before merge)\n\n'
           'Recorded card request from a live story; the designer searched licensed open sources,\n'
           'drafted this template, and the pipeline checked it (full suite + headless render).\n'
           'Nothing unreviewed goes into a reel: this PR is the review gate.\n\n'
           'Sources (license-checked):\n' % name)
    msg += '\n'.join('- %s (%s)' % (s['url'], s.get('license', '?')) for s in draft['sources'])
    subprocess.run(['git', 'commit', '-q', '-m', msg], cwd=root, check=True)
    subprocess.run(['git', 'push', '-u', 'origin', branch], cwd=root, check=True)
    remote = subprocess.run(['git', 'remote', 'get-url', 'origin'], cwd=root, check=True,
                            capture_output=True, text=True).stdout.strip()
    repo = re.search(r'github\.com[:/]([^/]+/[^/.]+)', remote).group(1)
    body = msg + ('\n\nRendered sample of the new card:\n\n'
                  '![%s](https://raw.githubusercontent.com/%s/%s/%s)\n\n'
                  'Request that triggered this: `%s` for story "%s".'
                  % (name, repo, branch, png_rel, request.get('requested_template'), request.get('topic', '')))
    pr = gh('/repos/%s/pulls' % repo, token, method='POST',
            body={'title': 'card-grow: %s' % name, 'head': branch, 'base': 'main', 'body': body})
    return pr['html_url']


def main(request_path):
    request = json.load(open(request_path))
    token = os.environ.get('GITHUB_TOKEN')
    if not token:
        remote = subprocess.run(['git', 'remote', 'get-url', 'origin'], cwd=ROOT, check=True,
                                capture_output=True, text=True).stdout.strip()
        m = re.search(r'x-access-token:([^@]+)@', remote)
        token = m.group(1) if m else None
    if not token:
        raise SystemExit('no GitHub token (GITHUB_TOKEN or the origin remote)')
    query = (request.get('requested_template') or 'card') + ' motion typography card design'
    candidates = search_candidates(query, token)
    if not candidates:
        raise SystemExit('no license-clean candidates found for %r; grow stops here' % query)
    draft = draft_template(request, candidates)
    draft['_claims'] = request.get('claims', [])
    problems = check_draft(draft, candidates)
    if problems:
        raise SystemExit('draft failed review:\n' + '\n'.join('- ' + p for p in problems))
    paths = apply_template(ROOT, draft)
    png = os.path.join(ROOT, 'draft', 'card-grow-%s.png' % draft['name'])
    os.makedirs(os.path.dirname(png), exist_ok=True)
    ok, detail = self_check(ROOT, draft, png)
    if not ok:
        subprocess.run(['git', 'checkout', '--', 'validator/card_spec.py', 'assets/demo/cards.html'], cwd=ROOT)
        raise SystemExit('self-check failed, changes reverted:\n' + detail)
    url = open_pr(ROOT, draft, paths, png, request, token)
    print(url)


if __name__ == '__main__':
    main(sys.argv[1])
