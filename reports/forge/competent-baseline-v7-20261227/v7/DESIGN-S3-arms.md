# DESIGN-S3-arms (fix pass 3, deferred item; design only, not built)

**Problem (Claude review, finding 11).** FC records `arm_counts` (total, discarded) and the entry/stop rule's text and sha
with `frozen_before_arm1: true`. All three are the designer's own assertions. Nothing shows that the rule existed before
arm 1, that the count is complete, or that the field is the *first* K arms meeting the rule rather than the best K.

**Proposal: a hash-chained S3 arms ledger, `v7/logs/s3-arms.jsonl`, append-only. Every line is timestamped.**

1. **Line 0, RULE.** This line holds:
   - the entry/stop rule text and its sha256;
   - the R0 sha;
   - K, the approved arm budget, and the owner's approval sha (Decision 3).

   The line is timestamped through the TSA (`commit_v7.timestamp`) before any arm runs. Its sha is attested in
   OWNER-DECISIONS (`ATTEST S3-RULE <sha>`), so the rule cannot be swapped after the fact.
2. **ARM lines (one per arm, written before the arm trains).** Each holds:
   - `k` (1-based, consecutive);
   - `prev_sha256` (the sha of the previous line's canonical JSON);
   - the recipe name and `recipe_dict_sha256` (census rule, ERRATA E4), plus the checkout commit;
   - the declared delta.

   The arm's dev cells are then written under `runs/s3/<k>/`.
3. **OUTCOME lines (one per arm, after its dev cells).** Each holds `k`, `prev_sha256`, `entry_met` (bool, computed by
   code from the frozen rule and the dev records, not typed) and `discarded` (bool, with a reason token).
4. **STOP line.** It is written by code once K arms have met the entry rule, or the budget is spent. It names the
   field, which is the first K arms in `k` order with `entry_met`. Its sha is timestamped and attested
   (`ATTEST S3-STOP <sha>`).
5. **FC binding.** FC stores `s3_ledger: {sha256 of the STOP line, lines}`. `build_field_commit` recomputes
   `arm_counts` and the field from the ledger. It refuses if:
   - the chain is broken (any `prev_sha256` mismatch or gap in `k`);
   - the RULE token is not earlier than the first ARM line's token;
   - the ledger's field is not the FC candidates in preference order;
   - the counts differ.
6. **Gates.** `run_selection_v7._common` re-verifies the ledger chain against FC at every phase. The holdout gates do
   the same. A rewritten ledger changes the STOP sha, which no longer matches FC or the attestation.

**Limits.** Nothing stops an arm from being run off-ledger, for example in another checkout. The ledger only makes
the *declared* history consistent and timestamped. Coverage of undeclared arms still rests on the owner's budget
approval and on review of the checkout history (`git log` between the R0 and FC commits, recorded in FC).

**Build cost (estimate).** About 150 lines in a new `harness/lib/arms_v7.py`, plus the FC builder and gate hooks,
plus itests for:
- the chain break;
- the late rule;
- "best K instead of first K";
- count mismatch;
- re-attestation.

The R0 text would have to name it (an ERRATA line), so it should be decided before R0.
