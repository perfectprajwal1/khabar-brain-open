"""How the chain invokes brain.py, in one place that a test can read.

2026-12-12, from run 48935535479: a news pack is Nepali - the claims, the quotes and the topic all are - but the chain
called brain.py with --lang en and --post-lang ne, so the writer was asked for an English draft from Nepali material
and then translated. Measured on that run: the draft came back in Nepali anyway (61 words), and it was then judged
against the English word window and the English opening contract, so it died at M02 on both. A reel whose evidence is
Nepali has to be drafted in Nepali, with the Nepali word band, the Nepali opening contract and no translation pass.

The reserve path keeps exactly what it had: an English draft, then the post-language re-voice.
"""


def for_attempt(attempt, fid, pack='', path='reserve', script_only=False, post_lang=''):
    """argv for brain.py for one attempt."""
    if path == 'news' and post_lang:
        args = ['brain.py', str(attempt), '--fact', fid, '--lang', post_lang, '--min-seconds', '30']
    else:
        args = ['brain.py', str(attempt), '--fact', fid, '--lang', 'en', '--min-seconds', '30', '--post-lang', post_lang]
    if script_only:
        args.append('--no-voice')
    if pack:
        args += ['--pack', pack, '--path', path]
    return args
