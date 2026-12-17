# Next direction after v5 NO_COMPETENT (2026-12-17)

Inputs: `v5-verify/{selection,faithful,board,diagnosis}.md` (F1-F3 CONFIRMED), `v2/RESULT-dev.md`, `v5/SPEC-v5.md`
(sections 7 and 14), `v2/design/{DESIGN,JUDGE,attempt-B}.md`, and `.context/handoff-competent-baseline-v3.md`.
Nothing was edited or trained. The new numbers in section 1 come from stored v2 dev telemetry, read only, by
`scratch/next_ba.py` and `scratch/next_ba_checks.py`.

Barrier: this file contains no H1 law facts. The pre-H1 `DESIGN.md` section 2 and `v5/lib/preh1_draw.py` compare
pre-H1 with H1, so they stay on every r3 builder's do-not-read list, even though pre-H1 itself is now spent.

## 0. What binds the next step

- **v5 stands as recorded.** It is NO_COMPETENT, digest `f7143c48…`. v2 failed only pre-H1 (comp_ks binding,
  terminal 0/5, v1 2.32), and that FAIL is faithful.
- **Publication.** Publish `placement/RESULT-v5.md` as SPEC section 14 requires, whichever option is chosen.
- **K3.** v2's hold is not retuned. Pre-H1 is now observed for v2 and the three references, so from here on it is a
  labelled selection task. Its card and taus do not change.
- **H1** runs once, and only after a verified SELECTED. No seed runs, no tau or formula change, no host repairs.

## 1. What the evidence says the next mechanism must do

- **Why the hold cannot fix it.** The pre-H1 miss is a tracking residual: the served G(c) misses the placement target
  T by a coherent per-component offset of about .004-.009. T itself passes (diagnosis section 2). The 16-step Adam fit
  trades a coherent limit cycle at high lr against per-row drift left by the base step at low lr (attempt-B section
  1.3). The fit-lr hold only moves along that U-shaped trade-off, and pre-H1 needs a point below its minimum. The
  laplace offset must stay at or below about .003-.0037 at every terminal check. So retuning the hold is ruled out on
  the evidence as well as by K3.
- **Arm BA already leaves that trade-off, on the proxy.** BA is v4 + `{lr_floor: .01, network_lr_floor: .01}`, which
  anneals the base G, D and prior lrs with the fit. It was run in the v2 dev round as an ablation, it is valid (lr hook
  exact), and the proxy passes (PPPPP).
  - In the window 1151-1200, the median coherent narrow offset is .0002 for BA (max .0017) against .0050 for V2G (max
    .0218).
  - At the five terminal checks:

    | arm | \|narrow offset\| | rms(G−T) |
    |---|---|---|
    | BA | ≤ .0030 | .0004-.0026 |
    | V2G | ≤ .0050 | .0060-.0104 |

    BA's rms is 3-25 times smaller.
  - This supports hypothesis H-A, that the base-step noise is the source.
  - It is selection-contaminated (proxy only) and was never run on ring8, g1d or pre-H1.
- **Not enough headroom to call it in advance.** On pre-H1, T already uses part of the headroom: the normal scores
  .0131 against tau .0209. That leaves about .003 (laplace) and .0035 (normal) of coherent offset, about the same as
  BA's worst proxy offset. The outcome cannot be predicted from the proxy and has to be measured.
- **Gauss-Newton projection (attempt B), offline on the proxy's update-1200 state.** One K=16 step cut rms .0200 to
  .0029. It is diagnostic only and has never run in a closed loop.

## 2. Options

| # | Option | What | Evidence rules | Cost | Risk |
|---|---|---|---|---|---|
| **1 (rec.)** | **r3 = BA as a declared preset + a fresh pre-H2** | New preset `t4_nash_v3_placement_r3` = `t4_nash_v3_placement` + `{lr_floor: .01, network_lr_floor: .01}` (the BA dev config, unchanged; no hold; no new code). Freeze pre-H2 before any r3 run. r3 dev on R8A, G1D, PX, PRE1. Then the v6 selection, gating R8A, G1D, PX, PRE1 and PRE2. Then H1 once if SELECTED | See section 3 | Compute is small: pre-H1 and proxy cells take about 40 s, g1d about 30 s and ring8 about 270 s, so dev is about 6 min and the v6 queue about 20 min with its gates. The main cost is one pre-H2 stage-P cycle (reuse `v5/lib/preh1_*` under a new rule version) plus a v6 harness delta from v5 | **Medium.** BA was never run on ring8 or g1d: it re-rolls ring8 from update 720, and ring8's pass is path-fragile (6/24 checks in v4). The pre-H1 headroom is about the size of BA's worst proxy offset. The base-schedule change needs an owner decision (SPEC 14 calls BA "a separate base-recipe idea") |
| 2 | r3 = Gauss-Newton placement projection (attempt B) + a fresh pre-H2 | A new recipe capability replaces the 16 Adam fit steps with one minimum-norm CR projection per update (K=16 Gram products, monotone accept rule, no lr and no clock). Same pre-H2 and v6 path as option 1 | As option 1, plus: an owner decision that a least-squares solver is an acceptable declared capability (AGENTS: no auxiliary solvers outside a declared capability); exact checkpoint and continuation across activation; capability tests including a damaged-T arm | High: a capability build, review and fix workflow (double-backward, new state, checkpoint modes) before the same dev, pre-H2 and v6 steps | **High implementation risk** (judge scored it 23/50 against 39 for v2): never run in a closed loop, undamped, changes the declared mechanism. It is the strongest structural fix if BA fails |
| 3 | Promote pre-H1 to a selection task, with no new identity | Develop r3 (BA) on R8A, G1D, PX and PRE1, then the v6 selection on those four. H1 becomes the only untouched check | All option-1 rules except pre-H2 | Lowest: skips the pre-H2 draw, admission and receipt | **The H1 spend has no backstop.** H1 is run-once, so an H1 FAIL ends this family with no untouched 1-D check left. It goes against the owner's v4 follow-up choice (a clean pre-registered check before H1). It makes "independent confirmation" rest on one cell |

## 3. Evidence rules for option 1 (option 2 also follows these)

1. **Order.** Get the owner decision, then freeze pre-H2, then pre-register r3, then the r3 dev round, then the v6
   freeze and selection, then H1. This is the v4 follow-up precedent: the identity is frozen with admitted thresholds
   before any candidate runs.
   - *Cheaper variant, owner's call:* declare only the pre-H2 rule receipt first, run the 4 r3 dev cells, and draw
     and admit only if r3 passes dev. The draw is then a fixed function of the rule and an unpredictable seed, so it
     cannot be steered. It still departs from that precedent.
2. **Pre-H2 identity.**
   - A new draw-rule version that excludes H1, pre-H1, the proxy and their mirrors (KS ≥ .20).
   - The same family class, menus, rejection criteria and gap rule v3 derivation, the 20k-step attainability fit, and
     the 10 admission controls.
   - The seed takes an unpredictable element fixed after the rule receipt. This closes critique I1, which found the
     pre-H1 draw was not blind.
   - It is receipted with an empty ledger and a barrier. r3 builders never see the pre-H2 law, nor any file that
     compares pre-H1 with H1.
3. **r3 declaration.**
   - A named preset whose only delta against `t4_nash_v3_placement` is the declared one. v2 and every carried preset
     stay byte-identical, which step B checks.
   - The trainer delta is stated as a base-schedule change to the G, D and prior lrs.
4. **Pre-registration.** ARMS and PREDICTIONS are hashed before the first r3 cell, with one primary arm: BA exactly as
   observed, with no new value. The predictions are:
   - prefix equality with the parent for checks ≤ 700 (anneal start .6 × 1200) on R8A and PX, and checks before 600
     on G1D;
   - the PX cell reproduces the dev BA hashes;
   - PRE1 passes 5/5 terminal checks, with the laplace and normal coherent offsets ≤ .0035.

   A dev FAIL stops r3 and is published. The floors are not retuned; the next step is the option-2 decision.
5. **Labels.**
   - `selection_contaminated` on R8A, G1D, PX and PRE1, the last being "observed at the v5 readout 2026-12-17";
   - optimizer budget base + 16 per update;
   - tuning: 1 arm (BA, chosen on the proxy);
   - mechanism status.
6. **v6 policy.**
   - It is a new version. v5 records stay byte for byte. The carried 164 cells (156 + v5's 8) are re-scored read only
     and must equal their v5 records.
   - Anchors include the v5 placement and pre-H1 reference cells.
   - Matched batch stream and initial digests; exact resolved recipe; plan (b) for PRE2 (r3 first, then the
     references).
   - H1 lock chain v6→v5→v4→v3.
7. **Semantic controls.**
   - The damaged-target arm fails.
   - BA with floors 1.0 reproduces the parent's hashes.
   - A PRE2 table through the PX or H1 scorer is refused.
   - Fresh-process import order.
   - FAIL stays distinct from BLOCKED, ERROR, INVALID, INELIGIBLE and PREREQ_FAIL.

## 4. Recommendation

**Option 1.** It is the only option that is:
- backed by measured evidence of a lower tracking residual (BA cuts the coherent offset 3-25 times on stored proxy
  telemetry);
- free of new code: it uses existing Recipe fields and one preset;
- compliant with K3 and the owner's precedent of an untouched pre-registered check before H1.

If r3 fails a dev gate, publish the faithful FAIL and bring option 2 to the owner. Option 3 saves only the pre-H2
cycle, and it spends H1 with no backstop.
