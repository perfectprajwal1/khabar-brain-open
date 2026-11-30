# Free motion footage, background music and simpler fact evidence

## Evidence policy

User decision, 25 Nov 2026: one strong source for a plain non-numeric fact; two independent organisations/owner groups for every number or number-word claim. Strong-source hosts are an explicit list in `validator/fact_rules.py` plus government/university domains. Wikipedia is accepted for plain facts. Adding a new publisher is a reviewed code change, not a model choice.

The expansion ledger now asks for 2-8 supported claims, not a forced 5-8. Quotes still come only from fetched sentences selected by immutable IDs. The ordered-proposition guard is narrow and can reject valid paraphrases. Writer/humanizer word count, minimum measured narration duration, unsupported scope and blocked-source checks still apply. This change does not promise the next run will finish.

## Music

The new-story CPU workflow chooses from three Kevin MacLeod instrumental tracks by a small topic/mood rule: Sneaky Snitch (curious), Carefree (bright/nature), Cipher (technology). This is deterministic selection, not an AI music recommender. No paid generator or card.

Before download, catalog title, filename and ISRC are checked. Each run writes an exact URL/hash/license manifest and appends required CC BY 4.0 attribution to both caption.txt and asset-credits.txt. Keep those credits with any eventual video publication. Copyright is retained by the composer. Royalty-free does not mean claims can never occur.

The bed loops to narration duration at low loudness, fades in/out and ducks under speech. Final encoded loudness and true-peak checks remain mandatory. No soundtrack is committed to the repository.

Sources checked 25 Nov 2026:
- https://incompetech.com/music/royalty-free/pieces.json
- https://incompetech.com/music/royalty-free/licenses/
- https://incompetech.com/music/royalty-free/faq.html
- https://incompetech.com/llms.txt
- https://creativecommons.org/licenses/by/4.0/

## Real motion stock footage

The new-story workflow now queries the existing connected Pixabay API for the exact topic, once per cached query, and downloads at most two film candidates. It writes provenance and sampled contact sheets under new-story/stock. No scraping or paid provider. Missing key is logged and yields no candidates. API/download limits stop rather than retrying around a block.

A provider tag is not proof of the right animal/planet/action, no faces/logos, or item rights. Fresh footage is therefore NOT automatically marked reviewed. Actual insertion consumes a separately checked assets/broll/production-review.json bound to the exact timeline SHA256. It rechecks actual file hashes/media metadata and runs the existing broll_policy gates before compositing, muting clip audio and adding an illustrative label. End/description credits are exported. Numeric/main-claim spans, hook/ending, spacing, reversal, duration and clip-count restrictions stay intact. A missing/stale review means icons remain and stock-plan.json records no qualifying footage.

This is working discovery/compositing plumbing with explicit review limits, not a claim that arbitrary footage is automatically visually reviewed. The current autonomous workflow has no vision-review model. Production stock reviews must be staged with accessible local media for that runner; a workstation-only path will fail closed.

Sources checked 25 Nov 2026:
- https://pixabay.com/service/license-summary/
- https://pixabay.com/service/terms/

## Verification

No new model/voice call, GitHub workflow or Kaggle run is implied by these code changes. Local verification includes unit tests, actual free music download/ducked mix and encoded audio QC, plus an FFmpeg stock-compositor technical smoke test. The compositor smoke uses an unrelated existing clip only to check pixels/timing/label, not as an approved story or factual match. Full autonomous end-to-end output remains untested after these additions.

## Trend-inspired science hooks

Each new-story run now makes one no-key PeerTube public API call to the Framatube federated trending sample. Optionally YOUTUBE_TRENDS_API_KEY selects the official YouTube popular-video chart instead. Only recent English science-title matches, up to180 seconds with at least10,000 observed views, are considered. A deterministic classifier maps to a static question/contrast/mechanism writing hint. Raw external titles never enter the script prompt. Fact topics and claims remain in the approved science pack. This borrows structure, not plots, clips or fictional claims.

The report records observed date, platform, source, publication date, views, duration and average views/day. Average views/day is not measured recent velocity. Neither source is all TikTok/Instagram reels or a verified Shorts chart. This is metadata analysis, not watching footage. No match logs an honest existing-style fallback. HTTP/provider failure is logged and stops, no retries around limits.

Live PeerTube adapter test on25 Nov2026 succeeded but found no qualifying recent short science item, so fallback was the correct result. YouTube adapter is fixture-tested only and no key is configured. ScrollSonar is deliberately NOT automated: https://scrollsonar.com/terms prohibits automated access. Bluesky public search returned403 during source scouting, no workaround attempted.

Sources:
- https://docs.joinpeertube.org/api-rest-reference/api/video.html
- https://framatube.org/api/v1/videos?sort=-trending&count=50&nsfw=false
- https://developers.google.com/youtube/v3/docs/videos/list

Test1 of the Nov25 03:42 private test window passed evidence, then the writer prompt exceeded the local6000-byte Groq guard. Compact role-specific prompt builders now omit page bodies/research diagnostics and irrelevant animation skills, retaining the claim ledger and writing/review constraints. Writer/humanizer repair budgets and encoded output checks remain unchanged.
