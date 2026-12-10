import base64, os, subprocess, sys, json, time
PHOTO_B64 = "@@PHOTO@@"
AUDIO_B64 = "@@AUDIO@@"
W = '/kaggle/working'
open(W + '/photo.jpg', 'wb').write(base64.b64decode(PHOTO_B64))
open(W + '/voice.mp3', 'wb').write(base64.b64decode(AUDIO_B64))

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

def snapshot(repo, local_dir):
    for attempt in range(3):
        r = sh('python -c "from huggingface_hub import snapshot_download; snapshot_download(%r, local_dir=%r)"' % (repo, local_dir), check=False)
        if r.returncode == 0:
            print('SNAPSHOT_OK ' + repo, flush=True)
            return
        print('snapshot attempt %d failed' % (attempt + 1), flush=True)
        time.sleep(20)
    print('KERNEL_FAILED_STAGE=download ' + repo, flush=True)
    sys.exit(1)

sh('nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv', check=False)
sh('ffmpeg -y -v error -i ' + W + '/voice.mp3 -ar 16000 -ac 1 ' + W + '/voice16k.wav && ffprobe -v error -show_entries format=duration -of csv=p=0 ' + W + '/voice16k.wav')
sh('git clone -q https://github.com/Soul-AILab/SoulX-FlashHead ' + W + '/fh && git -C ' + W + '/fh checkout -q 7859361 && echo CLONED_PINNED_7859361')
os.chdir(W + '/fh')
sh('pip install -q diffusers "transformers==4.57.3" accelerate easydict ftfy imageio imageio-ffmpeg scikit-image loguru pyloudnorm')
sh('pip install -q "mediapipe==0.10.35"', check=False)
sh('pip install -q decord', check=False)
sh('pip install -q "xfuser>=0.4.3"')
snapshot('Soul-AILab/SoulX-FlashHead-1_3B', 'models/SoulX-FlashHead-1_3B')
snapshot('facebook/wav2vec2-base-960h', 'models/wav2vec2-base-960h')

import yaml
BASE = yaml.safe_load(open('flash_head/configs/infer_params.yaml'))
print('BASE_PARAMS ' + json.dumps(BASE), flush=True)

# Largest first. 512x512 last as the control that proves the harness itself works.
LADDER = [(1920, 1080), (1280, 720), (960, 540), (512, 512)]
results = []
for (h, w) in LADDER:
    p = dict(BASE); p['height'] = h; p['width'] = w; p['tgt_fps'] = 30
    with open('flash_head/configs/infer_params.yaml', 'w') as f:
        yaml.safe_dump(p, f, sort_keys=False)
    out = W + '/lipsync_%dx%d.mp4' % (w, h)
    t0 = time.time()
    r = sh('python generate_video.py --ckpt_dir models/SoulX-FlashHead-1_3B --wav2vec_dir models/wav2vec2-base-960h --model_type lite --cond_image ' + W + '/photo.jpg --audio_path ' + W + '/voice16k.wav --save_file ' + out, check=False, tail=2500)
    dt = time.time() - t0
    ok = (r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 0)
    rec = {'height': h, 'width': w, 'ok': ok, 'rc': r.returncode, 'secs': round(dt, 1)}
    if ok:
        pr = sh('ffprobe -v error -show_entries stream=width,height,nb_frames,r_frame_rate:format=duration -of csv=p=0 ' + out, check=False)
        rec['probe'] = ' | '.join((pr.stdout or '').strip().split('\n'))
        rec['bytes'] = os.path.getsize(out)
    else:
        blob = (r.stderr or '') + (r.stdout or '')
        rec['tail'] = blob[-700:]
    print('GEOM_RESULT ' + json.dumps(rec), flush=True)
    results.append(rec)
    with open(W + '/geom_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    sh('nvidia-smi --query-gpu=memory.used --format=csv,noheader', check=False)
    if ok:
        sh('cp ' + out + ' ' + W + '/geom_ok.mp4', check=False)
        print('GEOM_STOPPING_AT ' + str(w) + 'x' + str(h), flush=True)
        break

sh('ls -la ' + W + '/*.mp4', check=False)
print('KERNEL_DONE', flush=True)
