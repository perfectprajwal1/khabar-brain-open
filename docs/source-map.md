# Source map and copy scope

Read-only source: the author's earlier private Khabar Minute renderer, branch `main`, commit `1e1efa5125c74c13dddf18f5ffcdb940b68caa4a`, checked on 2026-11-23.

## Copied unchanged

- Remotion setup: `package.json`, `package-lock.json`, `remotion.config.ts`, `tsconfig.json`.
- Renderer source: all of `src/`.
- Brand assets: `public/logo.png`, `public/paper_v9.png`, and the three Mukta font files in `public/fonts/`.
- Renderer helpers: `scripts/render.mjs`, `scripts/km_cards.py`, `scripts/tts.py`, and `scripts/make_sfx.py`.
- Mukta's official SIL Open Font License 1.1 text: `licenses/Mukta-OFL.txt`.

The source repo did not include its generated sound-effect WAVs in this copy. `scripts/make_sfx.py` can generate them when the renderer is later set up.

## Added for this project

- This README, `docs/plan.md`, and five draft prompt/skill files under `skills/`.
- `licenses/icon-sources.md` and the Mukta license file.
- `validator/README.md` and a fail-closed `validator/validate_draft.py` placeholder.
- `.gitignore` rules for secrets, generated media, story inputs, caches, and local dependencies.

## Deliberately not copied

- Any `.github/workflows/` files. No workflow was added or run.
- `producer.py`, `make_reel.py`, and the old Sheet/Drive orchestration.
- A third-party motion kit with no license grant. Its roles are filled by the in-house `engine/` modules and a from-scratch `dev/thunder-top/` panel.
- Publishing, Buffer, Meta, token-renewal, and upload scripts.
- Old story/inbox data, `produced.json`, voice caches, render outputs, run artifacts, and `outro_final.mp4`.
- API keys, repository secrets, or other credentials.

The copied `scripts/tts.py` can use the Edge TTS service when no supplied voice is present. It was not run. The renderer and copied code have not been installed, executed, or tested.

The checked source tree had no root project `LICENSE`. License information for the copied logo and paper background was not found in the inspected source tree. The Mukta fonts are licensed under OFL 1.1; their license is included. No third-party icon files were copied.
