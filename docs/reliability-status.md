# Reliability changes, preview only

No visual/style code changed in this reliability pass.

- At most three curated candidates. A claim block is logged, then the next topic is considered. Source 429/5xx or unknown network state stops the run. Model failures do not trigger another topic. Text fallback follows the separate owner-approved one-Groq-attempt rule.
- Evidence records distinguish blocked from mechanically_cleared, always retain semantic_status=unreviewed, quote URLs/organisation IDs and content hashes when actually fetched. Numerical quote-set disagreement blocks. This is conservative and can over-reject; it is not an entailment engine.
- Source and optional model request checkpoints save request-sent before calling, cache complete results and refuse replay of blocked/unknown outcomes. Restoring those checkpoint files on another runner is not implemented. HTTP errors inside wrapped model helpers may remain labelled unknown because the wrapper does not retain a typed code; that conservatively blocks replay. No automatic cross-run resume claimed.
- Live official-feed discovery now writes bounded evidence-intake candidates. They remain blocked because second-source search and semantic support verification are missing. Headlines never become cleared claims. Discovery is not yet connected to autonomous narration/rendering.
- Fixtures cover bounded topic skipping, numerical ranges, unknown outcomes, completed-result reuse, lead-to-evidence stop and provider fallback. Live reliability workflow not rerun: current account included GitHub compute and zero-spend cap could not be verified. No quota or paid fallback assumed.
- Remaining work: safe independent second-source retrieval, full interval/qualifier entailment checks, durable cross-run restore/concurrency, live trial within verified free allowance, and visual/audio review. No posting job, no cron, no GPU.
