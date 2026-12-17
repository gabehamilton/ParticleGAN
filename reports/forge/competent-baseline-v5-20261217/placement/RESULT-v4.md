# v4 selection result: NO_COMPETENT (near miss), 2026-12-16

- **Checkout:** 38ce16c39, the master 0.18.1 presets plus `t4_nash_v3_placement`.
- **Run:** seed 0; policy `competent_baseline_v4`; selection digest `feb35369…`.
- **Board:** `../leaderboard.md`. The v3 page is kept byte for byte under `../superseded/`.
- **H1:** untouched (no selection).

## Leaderboard (gating identities; v1 is the worst terminal check, ≤ 1 passes)

| candidate | ring8 acquire (exact) | g1d (robust) | 1-D proxy (exact) | competent |
|---|---|---|---|---|
| **t4_nash_v3_placement** | **PASS** 5/5, v1 .621 | **PASS**, LCB .995 | FAIL 4/5, v1 1.058 | no |
| k3p | FAIL, v1 20.1 | FAIL | FAIL, v1 1.52 | no |
| ka2 | FAIL, v1 20.2 | FAIL | FAIL, v1 1.61 | no |
| t4_nash_v3 (control) | FAIL, v1 4.16 | PASS, LCB .992 | FAIL, v1 12.0 | no |
| unified_v20 (DEFAULT) | FAIL, v1 10.5 | PASS, LCB .990 | FAIL | no |

- 36 candidates are eligible.
- 3 are INELIGIBLE (atlas, e22, e22_routed) under the pre-declared served-law cohort rule.
- Ring8 PASS: 1/36. g1d PASS: 18/36. Proxy PASS: 0/36.

## Explanation

- **Placement solves the ring8 bar.** It is the first recipe to do so: KS .024–.026 against τ .0366 at all 5 terminal
  checks. The official cells are bit-identical to the dev loop at 389cb886d.
- **The proxy miss is narrow, late and localised.**
  - Steps 1000–1150 pass (mix_ks .0087–.0148).
  - At step 1200, mix_ks is .0233 against τ .0204. That is 14% over, a margin smaller than one KS row (1/256). Every
    other proxy metric passes.
  - The miss sits in ranks 18–28 of the narrow component (sd .15).
- **The rise coincides with the placement-fit lr reaching its floor** (scale .11 → .01 over steps 1100–1200) while the
  base lr stays at 1.0. This is consistent with a weakening restoring force, but it has not been ablated.
  - Earlier excursions at steps 450, 550 and 700 happened at full lr.
  - So the late-window instability is the same weakness the dev-loop judge flagged on ring8: only 6/24 checks pass
    there, and checks 700–950 fail.
- **The proxy is a valid, attainable gate.**
  - Admission is clean, and the fitted table reaches mix_ks .0032.
  - The taus were frozen before any candidate ran.
  - The nearest other recipes sit at 1.3–1.6× τ and pass 0/24 checks.
- **Faithful FAIL.** Placement was active and fed the real seen batches. The host, budget and batch stream are
  identical to the control's, and no host-side repair took place.

## Verification (`verify-v4/`, workflow wf_8485b7d3-903)

- 5/5 verifiers CONFIRMED:
  - V1 recompute from the tables;
  - V2 execution fidelity;
  - V3 policy, digests and the freeze chain;
  - V4 proxy validity;
  - V5 dev-loop consistency.
- Grok cross-check: DELEGATION_FAILED (HTTP 403, out of credits).
- Scope note (V3): if the 3 INELIGIBLE candidates were counted, the label would be UNDETERMINED rather than
  NO_COMPETENT. The competent set is still empty.

## Other evidence

- Forge screen `placement-target-table-v1-study`: BLOCKED (host). See `build/forge-screen.md`.
- ring8-hold: PREREQ_FAIL for placement (non-gating, as predicted).

## Recommendations

1. **Placement v2**, a declared recipe delta that targets end-of-window stability (the placement-fit anneal and floor),
   not the gate. Because the proxy has now been observed once, any v2 tuned after this readout must list the proxy as
   a selection task. H1 stays the only untouched confirmation, or a fresh pre-registered pre-H1 identity must be added.
2. Do not rerun v4 cells, do not change the taus, and do not run seed searches.
3. Run the Forge screen on a Linux host with a private `PARTICLEGAN_FORGE_QUEUE`.
