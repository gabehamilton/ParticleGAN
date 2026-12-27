# DESIGN-O3 (proposal, not built): host, cards, admission and freeze for the v7 pre-H and H holdouts

Status: proposal for an owner decision. Nothing here is implemented. R0 cannot be issued until this is decided and built,
because R0 must bind the admission code by sha before any draw (SPEC §2.1, §4 "P-steps"; ERRATA-v7 E6).

## Problem

SPEC-v7 §4 says each holdout goes through "declare → drand draw → declare cards → admit (controls; NOT_ADMITTED is not a
candidate FAIL) → freeze receipt", reusing `preh2-law-draw-v1`. It does not say which host runs the law, what the card
looks like, which controls admit it, or how the code is bound. The v6 stage-P machinery that did this for PRE2 is
hard-wired to one identity:

- `v6/lib/preh2_law.py` reads the law from a fixed path (`common.PREH2_DIR/draw/draw-result.json`; a test env var
  `PREH2_TEST_DRAW_RESULT` overrides it) and refuses other identities (`REFUSED_IDS`).
- `v6/lib/preh2_host.py` is h1_host's master on the drawn law; `run/run_preh2.py` refuses any other fixture class and
  appends to the v6 ledgers.
- `v6/preh2/declare_preh2.py` (P2: NOT_FROZEN card + step-B manifest) and `admit_preh2.py` (P3: derivation of six
  thresholds, semantic controls 1–10, power checks, attainability control, ADMITTED card + step-C manifest) are scripts
  under v6/preh2 that write into v6.
- The freeze receipt (`v6/preh2/FREEZE-RECEIPT.json`) binds the rule receipt, draw result, card, manifests, ledger, r4.

v7 may not write under v6 or append to a v6 ledger, and must not read the H1 host/law internals (information barrier).

## Options

| Option | What | For | Against |
|---|---|---|---|
| A. Parametrize by import | v7 wrappers import v6 `preh2_law`/`preh2_host` and redirect the law path (the env-var hook) and the ledgers | Least new code | `preh2_law`'s env var is a test hook, not a contract; `preh2_host` loads `h1_host` and `common` (barrier: import without reading is allowed but every run path, ledger and refusal list is v6's); the v6 runner cannot be used (v6 ledger). Two holdouts would share one module-level law cache |
| B. Byte copies under v7 + thin v7 binding (recommended) | Copy `preh2_law.py`, `preh2_host.py`, `admit_preh2.py`, `declare_preh2.py` byte for byte into `v7/holdout/lib/` (sha-equality itest against v6), and add one small v7 module that supplies identity, law path, ledger and refusal list per holdout (pre-H, H). Runner: a v7 copy of `run_preh2.py` with only the ledger/identity constants changed, declared as a diff | Same controls and derivation as PRE2 (the family is the same; SPEC §4 "one owner-attested family"); every change is a declared diff; nothing writes v6 | Copies still import `h1_host`/`line3_law` (by import, unread). Needs its own itests (synthetic laws, as v6's) |
| C. New v7 host and admission | Re-derive the host and controls in new v7 code | Clean separation | Largest new surface, new derivation (SPEC §9 says "no new derivation"); highest risk of a formula change |

## Recommendation: B, with this minimal scope

1. **Card schema**: the v6 PRE2 card schema unchanged (`id`, `law`, `host`, `thresholds`, `gates`, `admission`,
   `semantic_controls`, `information_barrier`, `draw`, …), identities `api-line1d-v7-preh-exact` and
   `api-line1d-v7-h-exact` (the names `draw_v7.IDENTITY` already uses). `host.case` must equal the R0 stream contract
   for pre-H/H (update_budget 1200, batch_size 128, seed 0; ERRATA E3), else the card is refused.
2. **Admission controls**: the PRE2 set unchanged: six-gate derivation, semantic controls 1–10, power checks (i)/(ii),
   coherent-offset band, attainability control. Wrong-law negatives extended by the exclusion set: pre-H adds PRE2; H adds
   PRE2 and pre-H. NOT_ADMITTED is BLOCKED for the whole selection (no re-draw; `rank_v7` holdout status).
3. **Freeze receipt** per holdout, binding: R0 sha, the anchor receipt (floor commit / selection receipt) and its token,
   draw-result sha, card sha, step-B/C manifests, the v7 ledger path (empty at freeze), FC sha. The queue gate for the phase
   requires the freeze receipt and verifies it, in addition to `verify_draw`.
4. **Ordering vs SPEC**: R0 (binds all holdout code by sha, incl. the copies and the v7 binding) → FC → floor → floor
   commit → pre-H draw → declare/admit/freeze pre-H → pre-H runs → selection receipt → H draw (owner approval first) →
   declare/admit/freeze H → H runs. Admission happens after the draw (it needs the law) but its code is fixed at R0.
5. **Stream reference** for pre-H/H: the line1d sampler of the bound host (open item O1) regenerated at the contract
   budget after the freeze, with a COMPLETE-run control on a synthetic law only (no candidate may touch the real law
   before START).

## What R0 must bind (if B is chosen)

- sha256 of every holdout file: the copies (`preh2_law`, `preh2_host`, `admit_preh2`, `declare_preh2`, the runner copy),
  the v7 binding module, the card template, and v6 `preh2_draw.py`/`preh2_beacon.py`/`preh2_bls_verify.py`/`preh2_tsa.py`
  (already in `ADMISSION_CODE`/`REUSED`).
- the identity names, the stream contract for pre-H/H, the exclusion set per holdout, the admission control list, and the
  rule that NOT_ADMITTED is BLOCKED.
- the diff of each modified copy against its v6 source (declared, sha-bound).

Owner decision needed: A, B or C; and whether pre-H and H may share one binding module (recommended: yes, parametrized
by identity).
