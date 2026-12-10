"""One Kaggle session that tests whether the lip-sync model accepts geometry larger than 512x512.

Never starts a second job: if a session is already QUEUED or RUNNING it says so and exits 0.
Never cancels anything. The kernel itself stops at the first size that produces a video, so a
working 1080x1920 costs one attempt and the smaller sizes are never spent.

Usage: python scripts/kaggle_geom_test.py PHOTO AUDIO OUTDIR [--max-wait-min N] [--collect]
"""
import base64
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SLUG = 'prajwalkarkipk/khabar-brain-geom-test'
HERE = Path(__file__).resolve().parent.parent


def kg(*args, check=True):
    # Same fallback as kaggle_lipsync.py: the console script is not always executable.
    try:
        r = subprocess.run(['kaggle', *args], capture_output=True, text=True)
    except (FileNotFoundError, PermissionError):
        r = subprocess.run([sys.executable, '-c', 'import sys,kaggle.cli; kaggle.cli.main()', *args],
                           capture_output=True, text=True)
    out = (r.stdout or '') + (r.stderr or '')
    if check and r.returncode != 0:
        print('kaggle', ' '.join(args), 'failed:\n', out[-1500:], flush=True)
        sys.exit(1)
    return out


def status():
    out = kg('kernels', 'status', SLUG, check=False)
    for s in ('QUEUED', 'RUNNING', 'COMPLETE', 'ERROR', 'CANCEL'):
        if 'KernelWorkerStatus.' + s in out:
            return s
    return 'NONE' if ('Cannot access kernel' in out or '404' in out or 'Not Found' in out) else 'UNKNOWN:' + out.strip()[-200:]


def note(text):
    print(text, flush=True)
    f = __import__('os').environ.get('GITHUB_STEP_SUMMARY')
    if f:
        open(f, 'a').write(text + '\n')


def build(photo, audio):
    tpl = (HERE / 'kaggle' / 'geom_test_template.py').read_text()
    photo64 = base64.b64encode(Path(photo).read_bytes()).decode()
    audio64 = base64.b64encode(Path(audio).read_bytes()).decode()
    size = len(tpl) + len(photo64) + len(audio64)
    if size > 950_000:
        print('Kernel source would be %d bytes; Kaggle refuses above about 1MB. Use a shorter clip.' % size, flush=True)
        sys.exit(1)
    return tpl.replace('@@PHOTO@@', photo64).replace('@@AUDIO@@', audio64)


def finish(outdir):
    Path(outdir).mkdir(parents=True, exist_ok=True)
    print(kg('kernels', 'output', SLUG, '-p', outdir, '--file-pattern',
             r'(geom_results\.json|geom_ok\.mp4|lipsync_[0-9]+x[0-9]+\.mp4)$'), flush=True)
    res = Path(outdir) / 'geom_results.json'
    if not res.exists():
        print('No geom_results.json in the output:', sorted(p.name for p in Path(outdir).iterdir()), flush=True)
        sys.exit(1)
    data = json.loads(res.read_text())
    note('GEOMETRY LADDER RESULT: ' + json.dumps(data, indent=1)[:3000])
    ok = [r for r in data if r.get('ok')]
    note('largest working size: ' + (('%dx%d' % (ok[0]['width'], ok[0]['height'])) if ok else 'none, not even the 512x512 control'))


def main():
    photo, audio, outdir = sys.argv[1:4]
    if '--collect' in sys.argv:
        st = status()
        print('collect: kernel status', st, flush=True)
        if st == 'COMPLETE':
            finish(outdir)
            return
        note('Geometry session `%s` is %s. Nothing downloaded yet; collect again later.' % (SLUG, st))
        return
    max_wait = int(sys.argv[sys.argv.index('--max-wait-min') + 1]) if '--max-wait-min' in sys.argv else 40
    st = status()
    print('kernel status before push:', st, flush=True)
    if st in ('QUEUED', 'RUNNING'):
        note('A geometry session is already %s on the free Kaggle GPU (one job at a time). This run did NOT push a second one and nothing is lost.' % st.lower())
        return
    d = Path(tempfile.mkdtemp())
    (d / 'khabar-geom-test.py').write_text(build(photo, audio))
    (d / 'kernel-metadata.json').write_text(json.dumps({
        'id': SLUG, 'title': 'khabar-brain-geom-test',
        'code_file': 'khabar-geom-test.py', 'language': 'python',
        'kernel_type': 'script', 'is_private': True, 'enable_gpu': True,
        'enable_internet': True, 'dataset_sources': [], 'kernel_sources': [],
        'competition_sources': [], 'model_sources': []}, indent=2))
    print(kg('kernels', 'push', '-p', str(d)), flush=True)
    t0 = time.time()
    last = ''
    while True:
        time.sleep(60)
        st = status()
        if st != last:
            print('[%d min] status: %s' % (int((time.time() - t0) / 60), st), flush=True)
            last = st
        if st == 'COMPLETE':
            break
        if st in ('ERROR', 'CANCEL') or st.startswith('UNKNOWN'):
            print(kg('kernels', 'logs', SLUG, check=False)[-3000:], flush=True)
            sys.exit(1)
        if time.time() - t0 > max_wait * 60:
            note('Geometry session still %s after %d min. NOT cancelled. Run this again with --collect.' % (st, max_wait))
            return
    finish(outdir)


if __name__ == '__main__':
    main()
