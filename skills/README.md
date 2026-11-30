# Brain skills

Each file is the rule text the brain feeds to its model for one role. The brain picks topic, emotion per line, popup icons and checks the hook automatically; humans only review the finished draft.

| Role | Skill | Used by |
| --- | --- | --- |
| Topic pick | topic-picker | brain.py step 1 (source pack rotation or override) |
| Research ledger | source-ledger | brain.py step 1 (quotes from fetched pages) |
| Script writer | script-writer, nepali-editor | step 2 |
| Humanizer | humanizer | step 3 |
| Hook scorer | hook-scorer | step 4 and validator gate |
| Popup director | icon-motion | step 5 |
| Voice director (emotion per line) | voice-director | step 2 picks, step 7 speaks |
| Gemini TTS (voice, tones, pronunciation, limits) | gemini-tts | step 7, scripts/gemini.py |
| Caption director | caption-director | scripts/compose_split.py |
| trend-scout | trend-scout | not used while topics come from the source pack |

Quality bar reuse: the earlier KM renderer was read read-only at commit 1e1efa5. That commit has no written prompt or rule files (its producer and prompt scripts are not in it), so the rules here come from the copied km helpers (tts.py loudness chain, tone wording, caption style) and the project plan, not from km prompt text.

## Reviewed motion/writing references

`reel-direction` is now loaded into English writing, English humanizing and icon-director prompts. It adapts reviewed MIT references, stored with licences and commit/hash provenance under `skills/vendor/`. Upstream snapshots are not automatically executed or loaded wholesale. `visual_events.json` is a deterministic 1.8-second editorial plan produced with word timings; renderers must implement it, not claim a plan alone changed a video. Pinned scripts remain unchanged and bypass writing/humanizing as before. No extra model request is added.
