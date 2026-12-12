"""Two re-cuts of a finished reel, for the 16:00 and 20:00 slots (main, 2026-12-12).

One fresh reel plus two re-cuts, all booked in the same fire, is how three posts a day becomes reachable without
tripling supply. The rule that makes it honest: a re-cut is a DIFFERENT EDIT, not the same file twice. So every re-cut
changes the picture and keeps the voice, and its edit signature is recorded with the booking so the same file can never
be booked into two slots.

What changes: framing (a punch-in on a different anchor), grade, and grain. What does not: the audio, the duration, the
resolution, the pixel format. Nothing here touches the script or the voice, so a re-cut cannot say anything the original
did not. ffmpeg only, no GPU, no network.
"""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

W, H = 1080, 1920

# Each edit is a named, deterministic filter chain. The anchor differs so two re-cuts are visibly different framings,
# not the same crop with a different tint.
EDITS = {
    'punch-warm': {'scale': 1.08, 'anchor': 'centre',
                   'vf': 'eq=saturation=1.07:contrast=1.03:gamma=1.02,noise=alls=6:allf=t'},
    'punch-cool': {'scale': 1.14, 'anchor': 'upper',
                   'vf': 'eq=saturation=0.95:contrast=1.06:gamma=0.98,noise=alls=10:allf=t'},
}


def _crop_filter(scale, anchor):
    sw, sh = int(W * scale) // 2 * 2, int(H * scale) // 2 * 2
    x = (sw - W) // 2
    y = {'centre': (sh - H) // 2, 'upper': max(0, (sh - H) // 3)}[anchor]
    return 'scale=%d:%d:flags=lanczos,crop=%d:%d:%d:%d' % (sw, sh, W, H, x, y)


def signature(path):
    """The identity a booking records, so the same file cannot hold two slots."""
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def edit_signature(name, source_sig):
    return '%s:%s' % (name, source_sig[:16])


def have_ffmpeg():
    return bool(shutil.which('ffmpeg'))


def make(src, outdir, names=None):
    """Write one re-cut per edit. Returns [{'name','path','signature','edit_signature','source_signature'}]."""
    src = Path(src)
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    if not have_ffmpeg():
        raise RuntimeError('ffmpeg is not installed; a re-cut cannot be made')
    src_sig = signature(src)
    made = []
    for name in (names or list(EDITS)):
        spec = EDITS[name]
        out = outdir / ('%s-%s.mp4' % (src.stem, name))
        cmd = ['ffmpeg', '-v', 'error', '-y', '-i', str(src),
               '-vf', _crop_filter(spec['scale'], spec['anchor']) + ',' + spec['vf'],
               '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p',
               '-c:a', 'copy', '-movflags', '+faststart', str(out)]
        subprocess.run(cmd, check=True)
        sig = signature(out)
        if sig == src_sig:
            raise RuntimeError('re-cut %s came out byte-identical to the source; that is not an edit' % name)
        made.append({'name': name, 'path': str(out), 'signature': sig,
                     'edit_signature': edit_signature(name, src_sig), 'source_signature': src_sig})
    if len({m['signature'] for m in made}) != len(made):
        raise RuntimeError('two re-cuts came out identical')
    return made


def already_booked(edit_sig, ledger):
    """True when this exact edit already holds a slot. Duplicate suppression is strict: signature equality."""
    return any(p.get('edit_signature') == edit_sig for p in ledger.get('posts', []))


def main():
    import sys
    if len(sys.argv) < 3:
        print('usage: python scripts/recut.py SRC OUTDIR')
        return 2
    print(json.dumps(make(sys.argv[1], sys.argv[2]), indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
