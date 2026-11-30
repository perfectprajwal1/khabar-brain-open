# How khabar-brain runs on its models, and how it gets better over time

Plain-language version, for Prajwal. Last updated 2026-11-26.

## Which models do the thinking

Every run writes its text with a chain of free models, in a fixed order:

1. **Gemini** (Google) - the main writer and the voice. First choice every run.
2. **NVIDIA Nemotron** (the free NVIDIA catalog, his own key) - takes over only when Gemini clearly refuses (quota or server error) or times out.
3. **Groq** - the last backup, same rule.

The chain only moves forward, never back, and each provider gets one attempt per step. It moves only on a clear refusal or a timeout, never on a vague error - so a half-finished answer is never silently duplicated. Every step records which provider and model served it in `llm_log.json`, so a run can always be audited.

The **voice** is always Gemini TTS (his KM rule: no Microsoft/Edge voice). Voice has its own two-key failover: if a second Gemini key (`GEMINI_API_KEY_2`) is saved, an exhausted first key fails over automatically. The thinking models never do voices.

## How a run protects itself (auto-fix)

- **Broken JSON**: if a model answers in broken formatting, the pipeline asks once, on the same provider, to repair only the format - content unchanged. A second broken answer stops the run.
- **Unsupported lines**: the strict checker tests every spoken line against the researched facts. If the ONLY problem is lines with no fact tag, it drops those lines (never invents support for them), renumbers, re-checks everything, and continues. Dropped lines are recorded in `validation.json`.
- **Anything else wrong** (bad numbers, wrong claims, changed line identity): the run rejects the draft and stops, exactly as before. Fixing never relaxes the rules.

## How the cards work (autogrow)

- The brain designs one card per story from six reviewed types (counter, gauge, table, checklist, envelope, comparison bars), always in the fixed KM brand.
- If a story wants a card type the library does not have, the run does NOT break and does NOT build it live. It ships a simple card, records a grow request, and a separate step later searches open-source repos (MIT/Apache/BSD license only), drafts the new card, runs the full test suite, renders a sample, and opens a pull request.
- A new card joins the library only after a human reviews that PR. Nothing unreviewed ever goes into a reel.

## It is autonomous (pk 2026-11-26)

The system runs, checks, fixes and grows on its own. It does not learn from approvals or rejections from Prajwal, and it never waits for them: he gives none. Its learning signals come from the runs themselves - what the checker accepted or dropped, which provider served, which facts have been used, which cards and assets passed review. The human review on grown cards is done by the builder agent, not by Prajwal. The single thing that always stays with him is publishing: nothing posts until he says "Post this". That is a publishing gate, not feedback the system needs.

## How it learns over time

It does not retrain models, and it does not need his approvals or rejections. It gets better by keeping reviewed history:

- **Topic memory** (`assets/facts/used_history.json`): facts already previewed are excluded, so every autonomous run picks a new story.
- **The card library grows**: each reviewed grow PR adds a new card type every future story can use.
- **Media libraries grow**: reviewed stock clips, stickers, icons and music stay pinned with credits and licenses, so later reels reuse proven assets instead of searching blind.
- **Rules grow from failures**: tonight's real failures became permanent rules and tests - the JSON repair, the unsupported-line auto-fix, the thinking-mode fix for Nemotron. 198 tests run before every push.
- **Skills from the open-source world**: design rules are adopted only from licensed sources (so far: one MIT kinetic-typography skill), vendored with provenance, reviewed first.

## What it never does on its own

- Never posts anything. A finished video goes to Prajwal first; it reaches Buffer only when he says "Post this".
- Never invents a fact, a number, or support for a line.
- Never merges a grown card or any model-written code without a reviewed PR.
- Never spends money: free tiers only, no cards on file.
- Never touches the KM reel repo or his PC.
