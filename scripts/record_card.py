#!/usr/bin/env python3
"""Record the designed card (assets/demo/cards.html#params) to new-story/card.mp4.

Real-time Playwright screencast, because the card's motion is wall-clock CSS.
Skips quietly when there is no card_visual.json (pack/none card source) - the reel
then simply has no card scene, same as before. 1080x960, matches the top panel.
"""
import json, sys, urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 960, 30


def record(outdir):
    out = Path(outdir)
    cv = out / 'card_visual.json'
    t = out / 'timeline.json'
    if not cv.exists() or not t.exists():
        print('no card visual or timeline; skipping card recording')
        return False
    scene = next((s for s in json.loads(t.read_text()).get('scenes', []) if s.get('card_video')), None)
    if not scene:
        print('no card scene in the timeline; skipping card recording')
        return False
    vis = json.loads(cv.read_text())
    slot = min(7.0, float(json.loads(t.read_text())['duration_s']) - float(scene['at_s']))
    vis['seconds'] = round(slot, 2)
    url = 'file://' + str(ROOT / 'assets/demo/cards.html') + '#' + urllib.parse.quote(json.dumps(vis))
    from playwright.sync_api import sync_playwright
    work = out / 'card-rec'
    work.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': W, 'height': H}, record_video_dir=str(work),
                                  record_video_size={'width': W, 'height': H})
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_timeout(int((slot + 0.6) * 1000))
        ctx.close()
        browser.close()
    vids = list(work.glob('*.webm'))
    if not vids:
        raise SystemExit('card recording produced no video')
    import subprocess
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(vids[0]), '-t', str(slot),
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p',
                    str(out / 'card.mp4')], check=True)
    print('card recorded: %.1fs -> %s' % (slot, out / 'card.mp4'))
    return True


if __name__ == '__main__':
    record(sys.argv[1] if len(sys.argv) > 1 else 'new-story')
