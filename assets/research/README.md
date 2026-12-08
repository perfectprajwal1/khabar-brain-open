# Researcher (branch researcher-test, dry run, nothing here edits the brain)

Idea source: top-performing YouTube Shorts. Facts: exact sentences from major or official pages. Output: reserve.json-format entries.
No brain gate was changed. Nothing in this folder writes to assets/facts/reserve.json; the chain agent decides that step.

## Pipeline (run in order, each step reads and writes research-out/)
1. `scripts/research_yt_pool.py` (env YT_API_KEY). YouTube search.list, 54 queries across 7 lanes, order=viewCount, Shorts only (<=60 s), last 60 days, 50 results each. Joins videos.list and channels.list for views and subscribers. Keeps >=20k views, de-duplicated. Writes research-out/pool.json. First run: 2,388 found, 899 kept (assets/research/yt_pool_2026-12-08.json).
2. `scripts/research_map_topics.py` (env NVIDIA_API_KEY). A model maps video titles to the English Wikipedia article of the subject (null for entertainment, people, jokes). Writes pool_topics.json. Topics stay in the pool; failing the fact check only means no reel.
3. `scripts/research_onesrc.py A B`. For topics A..B: take the article's reference links, keep only .gov, .edu and major outlets (research_cards.source_tier), fetch, keep exact sentences with a number that name the topic (research_verify.anchored) and pass research_cards.true_weird_ok (denylist, blocked topics, numbers must be in the quote). Writes one_A.json.
4. `scripts/research_score1.py`. A model scores each sentence 1-10 for surprise and clean standalone wording; citations, lab text and fragments score 1. Keeps 7+ and drafts Nepali (research_wow.py; digits must survive).
5. Hand or script review, then entries in reserve format: `assets/research/staged_entries.json`. Each entry is checked with the brain's own `discover_facts.offline_problems`, `build_reserve.fresh` and `build_reserve.write_stage_errors`.
Other pieces: research_verify.py (official-first page check), research_cards.py (gates), research_wow.py, research_dyk.py (Wikipedia DYK hooks, 0 of 25 yield), research_propose.py, research_run.py (dry-run funnel), niche_watch.py (logging only, Nepali queries added), tests/test_researcher.py (11 pass).

## YouTube quota
search.list costs 100 units, videos.list and channels.list 1 each. Free daily cap is 10,000 units, so about 100 searches. First run used 54 searches plus 8 earlier (about 6,200 units with test calls). Do not run step 1 twice in one day. Source: https://developers.google.com/youtube/data/determine_quota_cost

## Gate results (dry run, 2026-12-08)
- 59 topics mapped from 120 titles; 54 checked for major-page sentences: 27 topics gave 77 sentences, 15 scored 7+, 5 picked by hand.
- Under the brain's gates, staged_entries.json holds 4 facts, all tier A (2 sources), all pass offline_problems, fresh and write_stage_errors:
  solar-system-galactic-orbit (NASA + Chandra), m87-black-hole-image (NSF + Wikipedia), snailfish-deepest-fish-filmed (Aberdeen + BBC), mars-hemisphere-altitude (NASA JPL + NASA GSFC).
- Dropped on the way: woodpecker "no head injury" (a 2022 Current Biology paper contradicts the idea, so contested); a single-source version of Solar System and Woodpecker failed the write stage (<2 fetchable sources); BBC-only snailfish and NYT-only Mars failed "needs 2 distinct sources".
- Lesson: a tier B single-source entry only works for official sources and still failed the write stage here, so every fact needs a second source. Yield is about 1 clean fact per 15 topics.
- Nepali scripts for the entries are drafts by a non-native speaker, not in the entries file.

## Live automation (chain agent, pk 2026-12-08 'System should run fully on its own')
`.github/workflows/khabar-brain-researcher-live.yml` runs the pipeline once a day (08:32 NPT) and
banks verified facts into `assets/facts/reserve.json` with no human review:
1. Pool and topic-mapping steps run as before (skipping themselves when YT_API_KEY / NVIDIA_API_KEY
   are absent; without them the topic source falls back to the keyless Wikipedia category lanes).
2. `scripts/research_live.py` mines exact sentences, model-scores them (unscored sentences are
   never banked), assembles 2-source tier-A entries (two distinct major/official pages, numbers
   must agree between the sources), and banks staged pk-approved entries plus assembled entries
   through the refill's exact admission path: `offline_problems` + `fresh` + `write_stage_errors`.
   A run banks at most 5 facts and never past the reserve target of 30.
3. The workflow shares the `reserve-refill` concurrency group and commits only
   `assets/facts/reserve.json` (pull-rebase-push), so it never clashes with the refill.
Nepali drafting stays with the reel write stage: reserve entries carry no Nepali, as before.
Tests: tests/test_research_live.py (9, all offline).
