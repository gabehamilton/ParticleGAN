# V3-policy: is NO_COMPETENT correct under the frozen v4 policy?

Verdict: CONFIRMED.

## Checks run (read-only; python3 over v4/ JSON, shasum)
1. Competence rule. policy-calibrated-v4.json `competent` and `gating` name three identities: ring8 acquire (exact
   sustained), g1d (robust, LCB >= .9) and proxy (exact sustained). The proxy is gating per OWNER-DECISIONS D5.
   lib/rank_v4.py `GATING = (R8A, G1D, PROXY)`. `competent()` returns True only if all three cells are COMPLETE and PASS.
   Card verdict_rule: "exact sustained PASS at the last 5 of 24 checks". g1d card: observed sustained PASS and LCB >= .90.
   Scorer rule matches policy and D5.
2. Taus equal the step-C manifest.
   - sha256 of declarations/manifest.json is cbabe069... (equals manifest.sha256).
   - The 5 card files on disk equal manifest `files` (0 mismatches) and the sha values in records.identities.
   - Proxy taus: cell_tv .0488281, comp_log_sd .0446571, comp_w1_rel .119044, mix_ks .0203687, outside_mass .00195312.
   - Ring8 max_radial_ks tau .0365733.
3. Independent recompute, not trusting the scorer. For all 72 COMPLETE exact cells (36 ring8 + 36 proxy, last 5 of 24
   checks), I recomputed each check against the card taus (>= or <= by key). Result: 0 diffs in per-check
   passed, terminal_passes or verdict.
   - Ring8: only t4_nash_v3_placement passes (5/5; max_radial_ks .0242-.0265 < .0366).
   - Proxy: t4_nash_v3_placement 4/5. Step 1200 has mix_ks .023309 > .0203687 (comp_log_sd .0329 is within its tau .0447).
     The other 35 candidates score 0/5. No candidate has 5/5.
   - The e values are log-scale positions (e=1 at tau); 1.0575 at step 1200 is consistent.
4. Freeze chain. I independently sha256'd every bound_code file (22), owner doc (7) and step-B/C file in the step-B and
   step-C manifests, and the policy's owner_documents.
   - 0 mismatches.
   - The step-C bound_code equals the step-B bound_code.
   - sha256(step-B manifest) = 4c6780db... equals step-C `step_b_manifest_sha256`.
   - sha256(policy-v4.json) = e1a08376..., equal to its .sha256 sidecar and to the step-B `files` entry.
   - Step B/C binds source_sha256 12a75bf4... and commit 38ce16c3; the checkout is at 38ce16c3 with a clean tree.
   - No bound file has an mtime later than its manifest.
   - Timeline: policy and step-B manifest 17:22:35, step-C manifest 17:23:02, first v4 cell 17:23:50, last cell 17:34:30,
     records.json 17:48:36. All runs followed the freeze.
   - records.freeze_chain is VALID, anchors VALID, carried VALID (114), candidate set BOUND (39).
   - sha256 of canonical selection JSON (sort_keys, compact) = feb35369..., equal to selection_digest.
5. INELIGIBLE rule (atlas, e22, e22_routed).
   - Declared before the runs: the rule is Amendment B-1 from v3 (v3/BUILD-NOTES.md, 15 Dec 21:56).
   - It is implemented in rank_v3.py (byte-identical to v3/lib/rank_v3.py; `cmp` passes), served_pins.py and
     score_cells.py. All are in the step-B bound_code. SPEC-B.md sec. 6 (an owner doc bound in step B) restates the
     rule. The records carry the same rule text.
   - Counting those three would not change who is competent. Their ring8 cells are BLOCKED, g1d is ERROR
     ("particle_birth_death requires prior_kind='particles'"), and the proxy is BLOCKED or ERROR. None is a numerical
     FAIL. Under rank_v3.select, an undetermined eligible candidate turns NO_COMPETENT into UNDETERMINED. So the status
     label would become UNDETERMINED, because the three would sit in the undetermined set.
   - It does not matter for the substantive outcome:
     - SELECTED is unreachable either way.
     - H1 stays unrun.
     - No candidate gets competence.
   - It matters only for the wording NO_COMPETENT versus UNDETERMINED. NO_COMPETENT rests on the pre-declared B-1
     exclusion of three candidates outside the pure-atom cohort, which is not a post-hoc exclusion. The board should
     keep the scope line "3/39 INELIGIBLE" next to the headline.
6. Missed-candidate scan. I scanned all 156 cells (39 candidates x 4 identities).
   - Candidates whose three gating cells are COMPLETE PASS: 0.
   - Ring8 PASS: 1 (placement).
   - g1d PASS: 18.
   - Proxy PASS: 0.
   - The only near-miss is placement (proxy 4/5).
   - The proxy FAIL is a COMPLETE numerical FAIL, not BLOCKED or ERROR.

## Caveats (not defects)
- I did not rerun training or the scorer, per the rules.
- The 35 non-placement proxy FAILs are broad (cell_tv at 0/5 for 23 candidates at the last check). The proxy was
  admitted with witness and defect controls, and the admission is bound. Whether the proxy is too strict was not tested
  here and is out of scope for the status question.
