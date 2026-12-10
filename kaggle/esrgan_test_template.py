# Real-ESRGAN x2 on the lip-sync output, measured on the Kaggle GPU. One session, no retries.
# Answers: does a real super-resolution pass sharpen the 512 model frame without painting it,
# how long does it take per frame here, and is it fast enough to sit inside the chain.
import base64, json, os, subprocess, sys, time

FRAME_B64 = "@@FRAME@@"
W = '/kaggle/working'
open(W + '/frame.png', 'wb').write(base64.b64decode(FRAME_B64))


def sh(c, check=True, tail=1800):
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
sh('pip install -q realesrgan==0.3.0 basicsr==1.4.2')
# basicsr 1.4.2 imports torchvision.transforms.functional_tensor, removed in torchvision 0.17+.
sh("python - <<'PATCH'\n"
   "import basicsr, pathlib, re\n"
   "p = pathlib.Path(basicsr.__file__).parent / 'data' / 'degradations.py'\n"
   "s = p.read_text()\n"
   "s = s.replace('from torchvision.transforms.functional_tensor import rgb_to_grayscale',\n"
   "              'from torchvision.transforms.functional import rgb_to_grayscale')\n"
   "p.write_text(s)\n"
   "print('patched degradations.py')\n"
   "PATCH", check=False)
sh('wget -q https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth -O ' + W + '/x2.pth && ls -la ' + W + '/x2.pth')

code = r'''
import time, json, torch
from basicsr.archs.rrdbnet_arch import RRDBNet
from realesrgan import RealESRGANer
import cv2, numpy as np
W = "/kaggle/working"
model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=2)
up = RealESRGANer(scale=2, model_path=W + "/x2.pth", model=model, tile=0, tile_pad=10,
                  pre_pad=0, half=True, device="cuda")
img = cv2.imread(W + "/frame.png", cv2.IMREAD_COLOR)
print("INPUT", img.shape, flush=True)
times = []
for i in range(3):
    torch.cuda.synchronize(); t0 = time.time()
    out, _ = up.enhance(img, outscale=2)
    torch.cuda.synchronize(); dt = time.time() - t0
    times.append(round(dt, 2))
    print("RUN %d %.2fs out=%s" % (i, dt, out.shape), flush=True)
    if i == 0:
        cv2.imwrite(W + "/esrgan_x2.png", out)
print("VRAM_PEAK_GiB %.2f" % (torch.cuda.max_memory_allocated() / 1024**3), flush=True)
print("ESRGAN_RESULT " + json.dumps({"times_s": times, "mean_s": round(sum(times)/len(times), 2),
      "input": list(img.shape), "out": list(out.shape)}), flush=True)
'''
open(W + '/run_esrgan.py', 'w').write(code)
sh('python ' + W + '/run_esrgan.py', check=False, tail=3000)
sh('ls -la ' + W + '/*.png', check=False)
print('KERNEL_DONE', flush=True)
