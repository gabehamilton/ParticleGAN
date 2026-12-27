# OWNER-DECISIONS-v7 (2026-12-19, via AskUserQuestion in the v7 design session)

Spec: `v7/SPEC-v7.md` draft 2; plan `v7/PREREG-PLAN-v7.md` draft 2; Grok review `v7/REVIEW-v7-grok-1.md`.

1. Ordering: **commit-then-draw** (rule receipt R0, then field commitment FC, then pre-H draw, then H draw after selection). Replaces the handoff's draw-first wording.
2. Candidate budget: **K=2, at most 12 dev arms**, one global trainer configuration per arm, entry and stop rule frozen before arm 1.
3. Family and external services: **same family** as H1/pre-H1/PRE2; DigiCert TSA and drand relays as in v6.
4. Phase A: **approved** (build `v7/harness` and itests, then Claude and Grok review).

Not approved here: R0, any draw, any candidate arm, any run, any selection, any H run. Each needs its own approval.

## Addendum (2026-12-19, after the phase A review round)
5. O3 holdout host: **Option B** (byte copies of the minimal v6 stage-P modules under `v7/holdout/lib` + one parametrized thin binding; R0 binds the code by sha). See `DESIGN-O3-holdout-host.md`.
6. Build O1 (line1d samplers), O2 (floor runner/scorer binding, records loader, selection.json writer, RESULT-v7 writer) and O3, then a second Claude+Grok review. Still no R0, draw, timestamp, network, candidate or run.

## Addendum 2 (2026-12-20, after review round 4)
7. Threat model: **fallible, honest designer**. Pre-stamping several field commitments, and pre-stamping both APPROVE H and H_NOT_RUN, are disclosed residual risks (not defended); owner attests. No signatures, no public append-only log.
8. Draw delays: **D1 = D2 = 24 h**.
