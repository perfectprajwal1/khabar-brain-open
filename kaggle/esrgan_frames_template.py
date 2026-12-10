# Full Real-ESRGAN 2x pass over the lip-sync clip, saved as the 1080x960 strip the composite eats.
# Same recipe as the single frame that was shown: ESRGAN 2x, blended 65/35 with lanczos, fine grain,
# then resized to 1080x1080 and centre-cropped to 1080x960. One session, no retries, no posting.
import glob
import json
import os
import subprocess
import sys
import time

W = '/kaggle/working'
OUT = W + '/esrgan_strip_1080x960.mp4'
# 2026-12-10: the first full pass (kernel v1) completed with FRAMES 0 because the private input dataset
# was never mounted: /kaggle/input/khabar-lipsync-in did not exist, so the clip was missing and the
# encoder wrote nothing while the kernel still exited green. The clip is now found wherever the mount
# puts it (a kernel source or the dataset, either one), and a pass that encodes no frame fails loudly.
CANDS = sorted(glob.glob('/kaggle/input/**/lipsync.mp4', recursive=True))
SRC = CANDS[0] if CANDS else ''
if not SRC:
    print('mounted inputs: ' + json.dumps(sorted(glob.glob('/kaggle/input/*'))), flush=True)
    print('NO_CLIP: no lipsync.mp4 anywhere under /kaggle/input', flush=True)
    print('KERNEL_FAILED_STAGE=no-input-clip', flush=True)
    sys.exit(1)
print('CLIP ' + SRC, flush=True)


def sh(c, check=True, tail=1500):
    print('+ ' + c[:200], flush=True)
    r = subprocess.run(c, shell=True, capture_output=True, text=True)
    print((r.stdout or '')[-tail:], flush=True)
    if r.returncode != 0:
        print('STDERR: ' + (r.stderr or '')[-tail:], flush=True)
        if check:
            print('KERNEL_FAILED_STAGE=' + c[:80], flush=True)
            sys.exit(1)
    return r


sh('nvidia-smi --query-gpu=name,memory.total --format=csv', check=False)
sh('ls -la ' + os.path.dirname(SRC) + ' || true', check=False)
sh('ffprobe -v error -show_entries stream=width,height,r_frame_rate,nb_frames:format=duration -of default=nw=1 ' + SRC, check=False)
sh('pip install -q spandrel')
sh('wget -q https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth -O ' + W + '/x2.pth && ls -la ' + W + '/x2.pth')

code = r'''
import json, subprocess, sys, time
import numpy as np, torch, cv2
from PIL import Image
from spandrel import ModelLoader

SRC = "__SRC__"
OUT = "/kaggle/working/esrgan_strip_1080x960.mp4"
W = "/kaggle/working"
STRIP_W, STRIP_H = 1080, 960

desc = ModelLoader().load_from_file(W + "/x2.pth")
print("MODEL", desc.architecture.name, "scale", desc.scale, flush=True)
model = desc.model.eval().cuda().half()

cap = cv2.VideoCapture(SRC)
n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
fps = cap.get(cv2.CAP_PROP_FPS) or 25
print("FRAMES", n, "FPS", fps, flush=True)

enc = subprocess.Popen(
    ["ffmpeg", "-y", "-v", "error",
     "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (STRIP_W, STRIP_H), "-r", str(fps), "-i", "-",
     "-i", SRC, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
     "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest", OUT],
    stdin=subprocess.PIPE)

t0 = time.time()
i = 0
with torch.no_grad():
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        x = torch.from_numpy(frame[:, :, ::-1].copy()).float().div(255).permute(2, 0, 1)[None].cuda().half()
        y = model(x).clamp(0, 1)
        # 2026-12-10: PIL reads an array as RGB, so the model output must NOT be flipped to BGR here.
        # The single-frame test could flip because it wrote with cv2.imwrite (BGR); this pass writes with
        # PIL, and the flip left the ESRGAN contribution red/blue swapped: the face came out purple while
        # the lanczos part stayed correct, which is exactly what the strip's channel means showed
        # (face patch RGB 94.7/91.6/106.9 against the source's 119.2/91.7/79.3).
        esr = (y[0].permute(1, 2, 0).float().cpu().numpy() * 255.0)
        esr_im = Image.fromarray(esr.round().astype(np.uint8))
        lanc = Image.fromarray(frame[:, :, ::-1]).resize((1024, 1024), Image.LANCZOS)
        a = np.asarray(esr_im, dtype=np.float32)
        b = np.asarray(lanc, dtype=np.float32)
        blend = 0.65 * a + 0.35 * b
        rng = np.random.default_rng(7 + i)
        blend = blend + rng.normal(0, 5.0, blend.shape).astype(np.float32)
        strip = Image.fromarray(np.clip(blend, 0, 255).astype(np.uint8))
        strip = strip.resize((STRIP_W, STRIP_W), Image.LANCZOS).crop((0, 60, STRIP_W, 60 + STRIP_H))
        enc.stdin.write(strip.tobytes())
        i += 1
        if i % 100 == 0:
            print("frame %d/%d %.1fs" % (i, n, time.time() - t0), flush=True)

cap.release()
enc.stdin.close()
rc = enc.wait()
dt = time.time() - t0
print("ENCODED", i, "frames rc", rc, "in %.1fs (%.2f s/frame)" % (dt, dt / max(1, i)), flush=True)
if i == 0:
    print("NO_FRAMES: the clip produced no frame, so there is no strip", flush=True)
    sys.exit(1)
print("ESRGAN_FRAMES " + json.dumps({"frames": i, "fps": fps, "secs": round(dt, 1),
      "secs_per_frame": round(dt / max(1, i), 3), "out": OUT}), flush=True)
'''
open(W + '/run_frames.py', 'w').write(code.replace('__SRC__', SRC))
sh('python ' + W + '/run_frames.py', check=False, tail=3000)
sh('ls -la ' + OUT, check=False)
sh('ffprobe -v error -show_entries stream=codec_type,width,height,nb_frames,r_frame_rate:format=duration -of default=nw=1 ' + OUT, check=False)
if not os.path.exists(OUT) or os.path.getsize(OUT) < 100000:
    print('KERNEL_FAILED_STAGE=no-strip-written', flush=True)
    sys.exit(1)
print('KERNEL_DONE', flush=True)
