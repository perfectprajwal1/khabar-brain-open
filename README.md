# Khabar Brain

The open automation brain behind **Khabar Minute**: short, fact-checked vertical explainer videos, produced and published automatically.

Given a topic, the pipeline researches the facts, writes a spoken script with a strict evidence checker, generates the voiceover, designs motion cards in a fixed house style, renders the video, and posts it. Every run is auditable: it records which model served each step, which lines were dropped by the checker, and which sources support each claim.

## How a run works

1. **Research and facts** - gathers source material and builds a fact pack. Unsupported claims never ship: a strict checker tests every spoken line against the researched facts and drops untagged lines rather than inventing support.
2. **Writing** - a chain of free-tier models in a fixed order: Gemini first, then NVIDIA Nemotron, then Groq. The chain only moves forward on a clear refusal or timeout, one attempt per step, and logs the provider in `llm_log.json`.
3. **Voice** - Gemini TTS with a two-key failover.
4. **Cards and motion** - one card per story from reviewed types (counter, gauge, table, checklist, envelope, comparison bars), in the fixed KM brand: yellow `#FFDC00` icons, near-black badges, red KM theme, white text with red highlights (`assets/reel_style.json`).
5. **Render and post** - Remotion render, then an upload gate with safeguards: PG only, caption marks AI voiceover and fictional dialogue, at most 3 posts per day.

## Layout

- `scripts/` - the pipeline stages (research, write, check, voice, render, post).
- `engine/` - in-house motion/timeline and validation modules.
- `src/`, `dev/` - Remotion renderer and compositions.
- `skills/` - the working rules the pipeline follows (motion, hooks, evidence, typography).
- `assets/` - brand palette, fact packs, catalogue data. Music and stock footage are fetched fresh at run time, not stored here.
- `docs/` - plain-language notes on how it runs and learns.
- `licenses/` - font and icon license texts and notes.

## Provenance

- The Remotion renderer base (`src/`, brand assets, Mukta fonts) comes from the author's earlier private Khabar Minute renderer. Mukta fonts are OFL 1.1 (text included). License information for the copied logo and paper background was not found in the original source tree.
- `engine/` and the `dev/thunder-top/` panel are in-house rewrites created for this public release, replacing a third-party motion kit that carried no license grant. That kit is not included.
- Icons: Phosphor (MIT) and useAnimations (see `licenses/icon-sources.md`).
- Music is fetched at run time from free catalogues (Pixabay pinned track, incompetech fallback) with hash checks; no music files are committed.

## Rules the pipeline does not break

- Fact, evidence and drift gates fail closed. Fixing a run never relaxes the rules.
- No secrets in the repo. Keys live in the runner's secret store.
- A new card type joins the library only after human review of its pull request.

See `docs/how-it-runs-and-learns.md` for the plain-language tour and `docs/source-map.md` for the copy scope.
