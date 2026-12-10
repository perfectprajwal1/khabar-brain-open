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
# basicsr/realesrgan 0.3.0 fail to build on this image (setup.py needs torch at build time), so
# load the weights with spandrel, which is pure python and detects the architecture itself.
sh('pip install -q spandrel')
sh('wget -q https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth -O ' + W + '/x2.pth && ls -la ' + W + '/x2.pth')

code = r'''
import time, json, torch, cv2, numpy as np
from spandrel import ModelLoader
W = "/kaggle/working"
desc = ModelLoader().load_from_file(W + "/x2.pth")
print("MODEL", desc.architecture.name, "scale", desc.scale, flush=True)
model = desc.model.eval().cuda().half()
img = cv2.imread(W + "/frame.png", cv2.IMREAD_COLOR)
print("INPUT", img.shape, flush=True)
x = torch.from_numpy(img[:, :, ::-1].copy()).float().div(255).permute(2, 0, 1)[None].cuda().half()
times = []
with torch.no_grad():
    for i in range(3):
        torch.cuda.synchronize(); t0 = time.time()
        y = model(x).clamp(0, 1)
        torch.cuda.synchronize(); dt = time.time() - t0
        times.append(round(dt, 2))
        print("RUN %d %.2fs out=%s" % (i, dt, tuple(y.shape)), flush=True)
        if i == 0:
            arr = (y[0].permute(1, 2, 0).float().cpu().numpy()[:, :, ::-1] * 255).round().astype(np.uint8)
            cv2.imwrite(W + "/esrgan_x2.png", arr)
print("VRAM_PEAK_GiB %.2f" % (torch.cuda.max_memory_allocated() / 1024**3), flush=True)
print("ESRGAN_RESULT " + json.dumps({"times_s": times, "mean_s": round(sum(times)/len(times), 2),
      "input": list(img.shape), "out": list(arr.shape)}), flush=True)
'''
open(W + '/run_esrgan.py', 'w').write(code)
sh('python ' + W + '/run_esrgan.py', check=False, tail=3000)
sh('ls -la ' + W + '/*.png', check=False)
print('KERNEL_DONE', flush=True)
