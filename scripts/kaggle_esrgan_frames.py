"""Run the Real-ESRGAN 2x pass over every lip-sync frame on Kaggle and keep the strip.

The clip is pk's face and this repo is public, so the clip never goes into git. It is pulled from the
existing private lip-sync kernel output, uploaded as a PRIVATE Kaggle dataset, and the kernel reads it
from /kaggle/input. One session, no retries, nothing cancelled, nothing posted.

Usage: python scripts/kaggle_esrgan_frames.py OUTDIR [--max-wait-min N] [--collect]
"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SLUG = 'prajwalkarkipk/khabar-brain-esrgan-frames'
SRC_KERNEL = 'prajwalkarkipk/khabar-brain-lipsync'
DATASET = 'prajwalkarkipk/khabar-lipsync-in'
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


def fetch_clip(workdir):
    """Pull the current lip-sync output from the private kernel. Never pushes a new session."""
    out = Path(workdir) / 'lipsync_src'
    out.mkdir(parents=True, exist_ok=True)
    print(kg('kernels', 'output', SRC_KERNEL, '-p', str(out), '--file-pattern', r'lipsync\.mp4$'), flush=True)
    clip = out / 'lipsync.mp4'
    if not clip.exists():
        print('No lipsync.mp4 in that kernel output:', sorted(p.name for p in out.iterdir()), flush=True)
        sys.exit(1)
    print('clip %d bytes' % clip.stat().st_size, flush=True)
    return clip


def upload_dataset(clip, workdir):
    d = Path(workdir) / 'ds'
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(clip, d / 'lipsync.mp4')
    (d / 'dataset-metadata.json').write_text(json.dumps({
        'title': 'khabar lipsync input', 'id': DATASET,
        'licenses': [{'name': 'CC0-1.0'}]}, indent=2))
    created = kg('datasets', 'create', '-p', str(d), '--dir-mode', 'zip', check=False)
    print(created[-800:], flush=True)
    if 'error' in created.lower() or 'already' in created.lower() or '409' in created:
        print(kg('datasets', 'version', '-p', str(d), '-m', 'refresh clip', '--dir-mode', 'zip'), flush=True)
    print(kg('datasets', 'status', DATASET, check=False)[-400:], flush=True)


def main():
    outdir = sys.argv[1]
    if '--collect' in sys.argv:
        st = status()
        print('collect: kernel status', st, flush=True)
        if st == 'COMPLETE':
            Path(outdir).mkdir(parents=True, exist_ok=True)
            print(kg('kernels', 'output', SLUG, '-p', outdir, '--file-pattern', r'esrgan_strip_1080x960\.mp4$'), flush=True)
            strip = Path(outdir) / 'esrgan_strip_1080x960.mp4'
            if not strip.exists() or strip.stat().st_size < 100000:
                note('ESRGAN session COMPLETE but produced no usable strip: the kernel ran with no clip. ' +
                     'Nothing downloaded. See the kernel log in the same output.')
                sys.exit(1)
            note('ESRGAN strip collected in ' + outdir)
            return
        note('ESRGAN frames session `%s` is %s. Nothing downloaded yet.' % (SLUG, st))
        return
    max_wait = int(sys.argv[sys.argv.index('--max-wait-min') + 1]) if '--max-wait-min' in sys.argv else 45
    st = status()
    print('kernel status before push:', st, flush=True)
    if st in ('QUEUED', 'RUNNING'):
        note('An ESRGAN frames session is already %s on the free Kaggle GPU (one job at a time). Nothing pushed, nothing lost.' % st.lower())
        return
    work = tempfile.mkdtemp()
    # 2026-12-10: the clip now comes from the private lip-sync KERNEL output (kernel_sources below).
    # The dataset upload is kept only as a second mount, and a failure there is no longer fatal: in
    # kernel v1 the dataset was never created (403 on its status call), /kaggle/input was empty, and
    # the pass encoded 0 frames while the kernel still reported success.
    try:
        clip = fetch_clip(work)
        upload_dataset(clip, work)
    except SystemExit:
        print('dataset source unavailable; relying on the kernel source for the clip', flush=True)
    tpl = (HERE / 'kaggle' / 'esrgan_frames_template.py').read_text()
    d = Path(work) / 'k'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'khabar-esrgan-frames.py').write_text(tpl)
    (d / 'kernel-metadata.json').write_text(json.dumps({
        'id': SLUG, 'title': 'khabar-brain-esrgan-frames',
        'code_file': 'khabar-esrgan-frames.py', 'language': 'python',
        'kernel_type': 'script', 'is_private': True, 'enable_gpu': True,
        'enable_internet': True, 'dataset_sources': [DATASET], 'kernel_sources': [SRC_KERNEL],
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
            note('ESRGAN frames session still %s after %d min. NOT cancelled. Run again with --collect.' % (st, max_wait))
            return
    Path(outdir).mkdir(parents=True, exist_ok=True)
    print(kg('kernels', 'output', SLUG, '-p', outdir, '--file-pattern', r'esrgan_strip_1080x960\.mp4$'), flush=True)
    strip = Path(outdir) / 'esrgan_strip_1080x960.mp4'
    if not strip.exists():
        print('No strip in the output:', sorted(p.name for p in Path(outdir).iterdir()), flush=True)
        sys.exit(1)
    note('ESRGAN strip saved: %s (%d bytes)' % (strip, strip.stat().st_size))


if __name__ == '__main__':
    main()
