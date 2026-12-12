"""Gate for the automatic Buffer upload. Pure checks, no network.

pk (WhatsApp 2026-11-30 3:15 AM, "Everything should be auto") replaced the per-reel "Post this"
with automatic upload. Every safety stays. A reel is uploaded only if ALL hold:
  - mode is 'auto' ('preview' only prints what would happen)
  - the off switch assets/auto_post.json has enabled=true ("stop auto" sets it to false)
  - the join run that made the reel concluded success. Its steps include the render check and the
    quality gates, and the top run behind it passed the evidence, fact and drift gates, so a reel
    that failed any gate never reaches here
  - the voice is verified: the reel artifact carries the top run's tts-route.json, and the voice
    came from the approved primary TTS route. If the voice fell back to the other route, the reel
    sounds different from the approved voice, so it never auto-posts; pk can approve that one reel
    after listening (pk 2026-12-05: "you changed voice"), either per dispatch (voice_ok=yes, like
    share_now) or as repo state (assets/voice_ok.json lists the top run id), so the workflow chain
    itself can publish a one-off approved reel (pk 2026-12-05: "It should be publish")
  - the caption is the per-story caption built by make_caption.py (pk 2026-12-09 'remove': no AI
    disclosure line any more; the caption names the fact's source org when the story has one)
    it are fine: pk 2026-12-01 "Captions should be different, hashtag add"), the TikTok AI label
    is 'off', the only channel is TikTok
  - the video is 1080x1920 yuv420p, 3-180 s, under the size cap
  - the reel's own language matches auto_post.json 'language'. pk 2026-12-10 via main ("Let's post
    nepali"): automation stays on, but only a reel in the configured language may post. The join
    artifact records the language in join-meta.json / lang.json; a reel that does not say its
    language is unverified and does not post. A missed slot is the correct outcome here.
  - fewer than max_posts_per_day posts today (Asia/Kathmandu) in assets/posted_ledger.json, and this
    source run was not posted before
  - the BUFFER_API_KEY secret exists
The gate only decides. scripts/buffer_post.py posts after hosting (scripts/host_reel.sh). Ledger entries Buffer refused do not count toward the cap; attempting and posted entries do.
"""
import datetime
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import post_slots

MAX_BYTES = 250 * 1024 * 1024
TZ = datetime.timezone(datetime.timedelta(hours=5, minutes=45))


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=width,height,pix_fmt:format=duration,size', '-of', 'json', path],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    s, f = j['streams'][0], j['format']
    return {'width': int(s['width']), 'height': int(s['height']), 'pix_fmt': s.get('pix_fmt', ''),
            'duration': float(f['duration']), 'bytes': int(f['size'])}


# 2026-12-12 (main, GLM audit): the counter treated every status except 'refused' as a consumed slot, so a booking that
# silently died still blocked later posts the same day. Only a LIVE booking holds a slot:
#   attempting  the call may have gone out (fail-closed: it counts)
#   scheduled   a live booking waiting for its slot
#   posted      it happened
# Everything else released the slot: refused, pulled, missed, failed, unreconcilable.
# An entry with no status at all is an older record we cannot classify, and it counts (fail-closed): the counter must
# never free a slot on a guess.
# 2026-12-12 (audit): 'unknown' (a channel call that returned no answer) is deliberately NOT in this list. Whether that
# post exists is unknown, so it holds its slot exactly like 'attempting' does.
DEAD_STATUSES = ('refused', 'pulled', 'missed', 'failed', 'unreconcilable')

# The services this channel knows how to post to. A name outside this set is a config error, not a channel to try.
CHANNEL_SERVICES = ('tiktok', 'youtube', 'facebook')


# pk 2026-12-12 via main: four a day, counted over the Nepal day, and a fifth reel that clears WAITS for the next day
# instead of being dropped. The gate still refuses it; the difference is that this exact reason is recognisable, so the
# collector can hold the reel for tomorrow rather than spending its retries or calling the reel posted.
CAP_REASON = 'daily cap of %d posts reached'


def capped_only(reasons):
    """True when the daily cap is the ONLY thing standing between the reel and Buffer."""
    return bool(reasons) and all(str(r).startswith('daily cap of ') for r in reasons)


def posts_today(ledger, now):
    day = now.astimezone(TZ).date().isoformat()
    return [p for p in ledger.get('posts', [])
            if str(p.get('at', ''))[:10] == day and p.get('status') not in DEAD_STATUSES]


def decide(mode, cfg, ledger, now, source_run, source_conclusion, caption, ai_label, channels, video, have_key,
           voice=None, voice_ok=False, voice_approved=False, origin=None, reel_lang=None):
    """Returns (allowed, reasons). reasons lists every unmet condition."""
    why = []
    if mode != 'auto':
        why.append("mode is '%s', not 'auto' (preview only)" % mode)
    if cfg.get('enabled') is not True:
        why.append("auto upload is switched off (assets/auto_post.json enabled is not true)")
    if source_conclusion != 'success':
        why.append("the join run did not conclude 'success' (a gate or render check failed, or it is unfinished)")
    if not str(source_run).isdigit():
        why.append('source_run is not a run id')
    # a caption that is missing entirely is a refusal, not a crash (2026-12-12, audit: None.strip() raised here, which
    # made the gate fail with a traceback instead of a reason the collector could read)
    caption = '' if caption is None else str(caption)
    cap = caption.strip()
    if not cap:
        why.append('caption is empty (the per-story caption is required; nothing invents one at post time)')
    if len(caption) > 2000:
        why.append('caption is over 2000 characters')
    if caption.count('#') > 30:
        why.append('caption has over 30 hashtags')
    # 2026-12-12 (audit): nothing checked the caption's language. When auto_post.json requires a Nepali reel, the caption's
    # first line (the reel's own hook, written by make_caption) must be Nepali too.
    if str(cfg.get('language') or '').strip() == 'ne' and cap:
        _first = cap.split('\n')[0]
        if not any('\u0900' <= ch <= '\u097f' for ch in _first):
            why.append('the caption first line is not Nepali while auto_post.json requires a Nepali reel')
    # pk 2026-12-09 ('ok' to turning the label on, via main): the TikTok AI label must be ON for
    # AI-voiced reels (GLM audit: label-off on true-fact AI voiceover is the policy risk).
    if ai_label != 'on' or cfg.get('ai_label') != 'on':
        why.append("TikTok AI label setting is not 'on'")
    # pk 2026-12-12 via main: tiktok, youtube and facebook are all live in Buffer and every one of them gets the reel.
    # The run posts exactly what auto_post.json names, so that list IS the truth and the gate validates it directly.
    # 2026-12-12 (found by an audit of my own change): this used to compare the config against a CHANNELS environment
    # variable that the upload workflow never passed, so the gate fell back to 'tiktok' and refused EVERY automatic
    # post with a reason that was not cap-only. Nothing about the channels a workflow passes can be allowed to decide
    # this: a value a workflow has to remember to pass will drift again.
    want_ch = [str(c).strip().lower() for c in (cfg.get('channels') or [])]
    if not want_ch:
        why.append('auto_post.json names no channels to post to')
    unknown = [c for c in want_ch if c not in CHANNEL_SERVICES]
    if unknown:
        why.append('unknown channel(s) in auto_post.json: %s' % ', '.join(unknown))
    if channels:
        stray = [c.strip().lower() for c in channels.split(',') if c.strip() and c.strip().lower() not in want_ch]
        if stray:
            why.append('this run was told to post to %s, which auto_post.json does not name' % ', '.join(stray))
    if video:
        if (video['width'], video['height']) != (1080, 1920):
            why.append('video is not 1080x1920')
        if video['pix_fmt'] not in ('yuv420p', 'yuvj420p'):
            why.append('video pixel format is not yuv420p')
        if not (3 <= video['duration'] <= 180):
            why.append('video length outside 3-180 s')
        if video['bytes'] > MAX_BYTES:
            why.append('video is too large')
    else:
        why.append('no video found')
    # pk 2026-12-12 via main ("No time limit anytime can post"): in immediate mode there are no slots to check, and a
    # reel publishes as soon as it clears. Any other mode keeps the old slot requirement, fail closed.
    if not post_slots.immediate(cfg) and not post_slots.parse(cfg.get('post_slots')):
        why.append('post_slots missing or invalid in auto_post.json (posting outside the approved slots is not allowed)')
    cap = int(cfg.get('max_posts_per_day', 4))
    if len(posts_today(ledger, now)) >= cap:
        why.append(CAP_REASON % cap)
    # a REFUSED entry never posted, so it must not block the reel: a Buffer outage would otherwise drop a fully
    # produced reel forever (2026-12-12, audit). Same exemption the origin check below already had.
    if any(str(p.get('source_run')) == str(source_run) and p.get('status') != 'refused'
           for p in ledger.get('posts', [])):
        why.append('this reel was already posted')
    # the ledger's source_run is the JOIN run id, so the check above never sees a second join of the SAME top
    # run (2026-12-08: two joins of one top run booked the same reel twice). The origin is the top run id from
    # the join artifact's join-meta.json; one booked entry per origin, ever. A refused entry never booked a
    # slot, so it does not block the reel the way a booked one does.
    if origin is not None and any(str(p.get('origin')) == str(origin) and p.get('status') != 'refused'
                                  for p in ledger.get('posts', [])):
        why.append('this reel (top run %s) was already booked from another join run' % origin)
    # pk 2026-12-10 via main ("Let's post nepali"): auto stays on, the content does not. Only a reel
    # whose recorded language is the configured language may post; anything else leaves the slot
    # empty. Fail closed: a reel that does not record its language cannot prove it is the right one.
    want = str(cfg.get('language') or '').strip()
    if want:
        got = str(reel_lang or '').strip()
        if not got:
            why.append("the reel does not record its language (no lang.json in the join artifact) but auto_post.json requires '%s'" % want)
        elif got != want:
            why.append("the reel language is '%s' but auto_post.json requires '%s': a reel in another language never posts" % (got, want))
    if not have_key:
        why.append('BUFFER_API_KEY secret is not set on this repo')
    if voice_ok:
        pass   # pk listened to THIS reel and approved its voice for THIS post (voice_ok=yes, one-off)
    elif voice_approved:
        pass   # pk's one-off approval recorded as repo state (assets/voice_ok.json lists THIS top run)
    elif voice is None:
        why.append('no voice-route record (tts-route.json) in the reel artifact; which engine made the voice is unverified')
    elif voice.get('fell_back') or voice.get('used') != voice.get('primary'):
        why.append("the voice fell back from the approved primary route '%s' to '%s'; a fallback voice never posts without pk approving that reel" % (voice.get('primary'), voice.get('used')))
    return (not why), why


def main():
    a = os.environ
    cfg = json.load(open('assets/auto_post.json'))
    ledger = json.load(open('assets/posted_ledger.json'))
    path = a.get('VIDEO', 'reel/draft_reel.mp4')
    video = None
    if os.path.exists(path):
        try:
            video = probe(path)
        except Exception as exc:   # fail closed: an unreadable video is never uploaded
            print('probe failed: %r' % (exc,))
    cap_file = a.get('CAPTION_FILE', '')
    # a missing caption must refuse cleanly, not raise on None.strip() (2026-12-12, audit)
    caption = a.get('CAPTION') or cfg.get('caption') or ''
    if cap_file and os.path.exists(cap_file) and os.path.getsize(cap_file) > 0:
        caption = open(cap_file).read().strip()   # per-story caption built by scripts/make_caption.py
    voice = None
    vf = a.get('VOICE_ROUTE_FILE', 'reel/tts-route.json')
    if os.path.exists(vf):
        try:
            voice = json.load(open(vf))
        except Exception:
            voice = None   # fail closed: an unreadable route record is unverified provenance
    try:
        meta = json.load(open(a.get('JOIN_META_FILE', 'reel/join-meta.json')))
    except Exception:
        meta = {}   # old artifact without join-meta.json: the origin check is skipped, the source_run guard still applies
    origin = str(meta.get('top_run') or '') or None
    reel_lang = meta.get('lang')
    lf = a.get('LANG_FILE', 'reel/lang.json')
    if not reel_lang and os.path.exists(lf):
        try:
            reel_lang = json.load(open(lf)).get('lang')
        except Exception:
            reel_lang = None   # fail closed: an unreadable language record is unverified
    voice_approved = False
    try:
        approved = {str(t) for t in json.load(open('assets/voice_ok.json')).get('top_runs', [])}
        voice_approved = bool(approved) and str(meta.get('top_run', '')) in approved
    except Exception:
        voice_approved = False   # fail closed: no readable approval, no approval
    allowed, why = decide(a.get('MODE', 'preview'), cfg, ledger, datetime.datetime.now(datetime.timezone.utc),
                          a.get('SOURCE_RUN', ''), a.get('SOURCE_CONCLUSION', ''), caption,
                          a.get('AI_LABEL', cfg.get('ai_label')), a.get('CHANNELS', ''), video, bool(a.get('HAVE_KEY')),
                          voice=voice, voice_ok=a.get('VOICE_OK') == 'yes', voice_approved=voice_approved, origin=origin,
                          reel_lang=reel_lang)
    lines = ['## Buffer upload %s' % ('ALLOWED' if allowed else 'NOT POSTED'),
             'source run: %s (conclusion: %s)' % (a.get('SOURCE_RUN', ''), a.get('SOURCE_CONCLUSION', '')),
             'reel origin (top run): %s' % (origin or 'unknown'),
             'reel language: %s (required: %s)' % (reel_lang or 'unknown', cfg.get('language') or 'any'),
             'video: %s' % json.dumps(video), 'caption: %s' % caption,
             'TikTok AI label: %s' % a.get('AI_LABEL', cfg.get('ai_label')), 'posts today: %d of %s' % (len(posts_today(ledger, datetime.datetime.now(datetime.timezone.utc))), cfg.get('max_posts_per_day')),
             'voice route: %s' % json.dumps(voice)]
    lines += ['unmet: ' + w for w in why]
    text = '\n'.join(lines)
    print(text)
    f = a.get('GITHUB_STEP_SUMMARY')
    if f:
        open(f, 'a').write(text + '\n')
    o = a.get('GITHUB_OUTPUT')
    if o:
        open(o, 'a').write('allowed=%s\n' % ('true' if allowed else 'false'))
    # a cap-only refusal is not a failed reel: record it where the collector can see it, with the Nepal day it belongs
    # to, so the collector holds it for tomorrow instead of counting it as an attempt or as a post.
    if not allowed and capped_only(why):
        capped = {'source_run': a.get('SOURCE_RUN', ''), 'origin': origin,
                  'nepal_day': datetime.datetime.now(datetime.timezone.utc).astimezone(TZ).date().isoformat(),
                  'cap': int(cfg.get('max_posts_per_day', 4)), 'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  'reason': why}
        json.dump(capped, open('capped.json', 'w'), indent=2)
        print('## cap reached: this reel waits for the next Nepal day (capped.json written)')
        if o:
            open(o, 'a').write('capped=true\n')


if __name__ == '__main__':
    main()
