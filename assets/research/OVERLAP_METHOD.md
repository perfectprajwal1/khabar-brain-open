# Ordered-token overlap check (reel-proof candidate pairing)

Why: the write stage needs the claim's tokens as an ordered subsequence of EACH
source quote (strict_evidence.full_quote_support_paraphrase), while the two quotes must
differ (difflib ratio <= 0.8), come from different owner groups, and have equal number sets.

Method (scripts/researcher_overlap.py, new file, read-only use of existing modules):
1. Fetch candidate pages, split into sentences (research_verify.sentences, 25-330 chars).
2. Keep sentences with the topic words and the key number.
3. For every sentence pair from DIFFERENT hosts, compute the longest common subsequence of
   proposition_tokens(a), proposition_tokens(b).
4. Keep pairs with LCS >= 6 tokens that includes the number tokens. The LCS is the
   maximum claim wording that passes the ordered-token rule on both quotes.
5. Build a readable claim from the LCS tokens; then run topic_gate.check_candidate,
   full_quote_support_paraphrase and write_stage_errors on the entry.
Pairs with no readable LCS (fragmentary overlap) should be dropped at admission.
Run: python scripts/researcher_overlap.py '{"urls":[...],"pat":"topic regex","num":"number regex"}'
Needs the repo's scripts/ and validator/ on sys.path and run from the repo root.
