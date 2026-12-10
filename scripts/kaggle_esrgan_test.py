"""One Kaggle session that runs Real-ESRGAN x2 on a single lip-sync frame and times it.

Never starts a second job, never cancels anything. Usage:
  python scripts/kaggle_esrgan_test.py FRAME_PNG OUTDIR [--max-wait-min N] [--collect]
"""
import base64
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SLUG = 'prajwalkarkipk/khabar-brain-esrgan-test'
HERE = Path(__file__).resolve().parent.parent


def kg(*args, check=True):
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


def finish(outdir):
    Path(outdir).mkdir(parents=True, exist_ok=True)
    print(kg('kernels', 'output', SLUG, '-p', outdir, '--file-pattern', r'(esrgan_x2\.png)$'), flush=True)
    if not (Path(outdir) / 'esrgan_x2.png').exists():
        print('No esrgan_x2.png in the output:', sorted(p.name for p in Path(outdir).iterdir()), flush=True)
        sys.exit(1)
    note('Real-ESRGAN x2 output collected in ' + outdir)


def main():
    frame, outdir = sys.argv[1:3]
    if '--collect' in sys.argv:
        st = status()
        print('collect: kernel status', st, flush=True)
        if st == 'COMPLETE':
            finish(outdir)
            return
        note('ESRGAN session `%s` is %s. Nothing downloaded yet; collect again later.' % (SLUG, st))
        return
    max_wait = int(sys.argv[sys.argv.index('--max-wait-min') + 1]) if '--max-wait-min' in sys.argv else 40
    st = status()
    print('kernel status before push:', st, flush=True)
    if st in ('QUEUED', 'RUNNING'):
        note('An ESRGAN session is already %s on the free Kaggle GPU (one job at a time). Nothing pushed, nothing lost.' % st.lower())
        return
    tpl = (HERE / 'kaggle' / 'esrgan_test_template.py').read_text()
    b64 = base64.b64encode(Path(frame).read_bytes()).decode()
    if len(tpl) + len(b64) > 950_000:
        print('Frame too large for the kernel source (%d bytes with base64). Use a smaller frame.' % (len(tpl) + len(b64)), flush=True)
        sys.exit(1)
    d = Path(tempfile.mkdtemp())
    (d / 'khabar-esrgan-test.py').write_text(tpl.replace('@@FRAME@@', b64))
    (d / 'kernel-metadata.json').write_text(json.dumps({
        'id': SLUG, 'title': 'khabar-brain-esrgan-test',
        'code_file': 'khabar-esrgan-test.py', 'language': 'python',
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
            note('ESRGAN session still %s after %d min. NOT cancelled. Run again with --collect.' % (st, max_wait))
            return
    finish(outdir)


if __name__ == '__main__':
    main()
