# Critique of `DESIGN.md` (pre-H1 identity `api-line1d-preh1-exact`), 2026-12-16

Scope: contamination (a), attainability and admission (b), gate power (c), rule compliance (d), H1 byte-identity (e).
Read-only. Nothing was run on the real law except law-parameter arithmetic (a KS against H1). The real admission,
the freeze, every candidate and H1 were not run. The new tests and experiments below use SYNTHETIC laws drawn with
seeds `sha256("critique-synthetic-i")` (scripts in `/tmp/crit/`, not in v5).

## Verdict

The draw machinery is sound and reproducible: `--check` ok, and the 6 tests pass in 3.8 s. The law is
well-conditioned for admission. The weaknesses are in the **pre-registration claims**, the **unimplemented re-draw
remedy**, the **power controls** and a few **H1 byte-identity gaps in the planned v5 files**. None needs a re-draw
of the accepted law. Fix I1-I4 before P2 (declare).

## Issues

| # | Sev | Area | Issue | Required fix |
|---|---|---|---|---|
| I1 | major | a | "Declared before the draw" holds only in the file-order sense. The seed is the sha256 of the owner decisions file, mtime 21:58:58, and `preh1_draw.py` was born at 22:12:35. So the seed existed 14 minutes before the rule did. Anyone could compute `draw(seed)` offline and keep or edit the rule variants. `seed.used:false` and "tested on synthetic seeds only" are self-attested. The receipt was written 1 s before the draw, so there was no review window, and this critique arrives after the draw. The "difficulty was not tuned" statement (section 2.3) cannot be verified. | Reword section 2.1 and 2.3 to "fixed before the draw was recorded; the seed predates the rule, so the draw is not blind". Record the residual in the card's `draw` block and `fairness`. Owner decision before P2: accept the residual, or require an unpredictable seed component for any future draw (an owner word given after the receipt, or a public beacon after `declared_utc`). Do not redraw the accepted law just for this. |
| I2 | major | a, b | The only pre-declared NOT_ADMITTED remedy (note 3, "re-draw continues the same stream from attempt 1 as `-r2`") is not implemented in the bound code. `draw()` always starts at attempt 0, and `run_draw` refuses when `draw-result.json` exists. Implementing it means editing `preh1_draw.py` after the draw. That breaks the receipt binding and `--check`, and violates "the rule is never edited after the draw". Attempt 1's law is computable today (`propose(seed, 1)`), so the owner could preview the `-r2` law before choosing it. The remedy also has no cap. | Before P2, add a separate receipted module (for example `preh1_redraw.py`) that imports `preh1_draw` unchanged and is bound in the step-B manifest. Declare it in DESIGN: at most one re-draw (a second NOT_ADMITTED stops for a new owner decision), a seed derived with a post-declaration element (see I1), and the evidence kept byte for byte. |
| I3 | major | a | Pre-registration is not blinding. The law, card and sampler are plain text in `DESIGN.md` and `draw-result.json`, and the ledger only counts the official runner `run_preh1.py`. Any v2 developer who read the law can tune the anneal and floor to its structure on a dev host, and the ledger and the P4 receipt cannot detect it (`sample_line3(law=DECLARED)` is five lines). The "untouched" claim is therefore an attestation, not a proof. | Add an information-barrier clause. Placement-v2 dev code, dev hosts and notes must not import or read `preh1_*`, the draw result or the law formula. The v2 delta's first commit trailer and the v2 dev notes attest this (extend the `Preh1-Freeze-Receipt:` trailer with `Preh1-Barrier: attested`). State the claim as "no recorded observation", never "provably untouched". Do not hand `DESIGN.md` section 2.3 to v2 builders. |
| I4 | major | c | The gates are not shown to catch the v4 failure mode. The v4 proxy miss was `mix_ks` .0233 against tau .0204, localised in ranks 18-28 of the narrow component, with every other metric passing. The catalog has only global scale defects, plus local edge blur on the uniform. There is no localised rank-block defect. Also, `mix_ks` tau = sqrt(1/512 x U_gauss_mm) depends on the law. On 300 rule-accepted synthetic laws, tau_mix_ks ranged .0161-.0247. 49% were above the proxy's .0204 and 11% were at or above .0233, so those laws would pass the v4-sized miss. The real tau is unknown until P3. | Declare at P2, before any threshold exists, two power checks that do not change any tau. (i) **Rank-block control**: displace a contiguous 11-rank block of the narrowest component so that the CDF error is about 6/256. This reproduces the v4 miss size. It must fail the joint gate (through `mix_ks` or `comp_ks`). (ii) **Admission extension in `admit_preh1.py`**: tau_mix_ks <= .0233, else NOT_ADMITTED. This is a bound taken from the observed v4 miss, fixed in advance, not tuned. Report tau/L and U/tau for every gate in the derivation summary. Both are handled by the I2 re-draw rule. |
| I5 | moderate | e | Byte-identity of the copied modules is incomplete. `exact_eval`, `h1_host`, `served_pins`, `tap` and `gap_v3` import `common`, and v5 `common.py` changes (V5 root, ID_PREH1, a stage-P checkout fallback, a manifest schema). The file shas of the copies match, but their behaviour is only identical if `common`'s used API is. `run/run_h1.py` is also changed. The H1 card still binds the v3 runner sha `1f62b8...`, and v4's `run_h1` is `eae9f...`, so the v5 `run_h1` will carry a third sha, bound only by the v5 manifest. | Add to `test_copies.py`: (1) in a fresh process, compare `common`'s names used by the copied modules (`ROWS`, `TABLE_DTYPE`, `table_sha256`, `json_sha256`, `ID_H1`, the pin and lock helpers) between v4 and v5 by source hash or AST. Allow only the listed additions. (2) A battery differential: score a fixed synthetic 256x1 table through the v4 and the v5 `exact_eval.score_table(ID_H1, ...)` and require equal metrics and sha. (3) A unified-diff test of `v5/run/run_h1.py` against v4: only the lock chain and `verify_selection` hunks may differ. (4) The H1 card still validates, and the v3 and v4 trees are untouched (sha manifest). |
| I6 | moderate | e, d | Host parity is checked only against `ProxyFixture`, a line-for-line mirror of `Line3Fixture`. A third mirrored copy (`PreH1Fixture`) can drift from H1's host while still equalling the proxy's. The claim is "identical to H1's host". | `test_preh1_host.py`: construct `h1_host.Line3Fixture` with `construction_only=True` and `PreH1Fixture` on a SYN law, with the same seed and recipe. Require equal initial G, D and prior digests, an equal `HOST` dict and equal case resources. This is law-independent and trains nothing. |
| I7 | minor | d | Semantic control 9 ("swapping `line3_law.DECLARED` for a sentinel leaves the draws unchanged") is vacuous for the default arguments. `sample_line3(..., law=DECLARED)` and `exact_eval.line3_exact_metrics(law=DECLARED)` bind their defaults at definition time, so the swap cannot reveal an H1 fallback. The binomial cell-fraction check in the same control is real. | Replace the sentinel swap with a differential. On a `SynPreH1` fixture, the sampler stream must equal `sample_line3(law=SYN)` and differ from both H1 and pre-H1 draws. Add a negative control: a fixture wrongly bound to `line3_law.DECLARED` must fail the cell-fraction test (.5/.3/.2 against .35/.2/.45). |
| I8 | minor | a | The `distinct` criterion (KS >= .20) is not translation- or reflection-invariant. Under the best shift and mirror, KS(pre-H1, H1) is **.150** (mirror, shift -0.50), below the criterion. KS against H1 itself is .249. The law is "different in location and family order" but shape-similar to H1, and that is the design's intent. It must not be called "far from H1". | Disclose in section 2.3 and the card's `fairness`: "a mirrored, shifted H1 is within KS .15". No re-draw. |
| I9 | minor | c | "Probes mixed widths" is overstated against the proxy. The sd ratio is 1.74 (floor 1.5), against 3.0 for the proxy. The narrow-component density is comparable or higher (laplace 115 rows at sd .156 gives 737 rows per sd, against the proxy's 90 rows at .15, 600). Narrow-component rank stress is therefore present. Late-window width drift of 3:1 is not specifically probed. The proxy remains a gating task. | Reword section 2.3's fairness bullet to "H1-like mixed widths (1.74:1); the 3:1 stress stays with the proxy". |
| I10 | minor | a | The pre-H1 cells for the 39 non-v2 candidates have no selection value, because each already FAILs the proxy and is non-competent. They add 39 observations of the pristine identity and 39 runs. The AGENTS.md rule says not to rerun unchanged experiments just for a merge. | Prefer open decision 2, option (b): v2, the 3 references and the 8 anchors. Run v2's cell first. If the full board is kept, order v2 first and label the others "calibration only" on the board. |
| I11 | minor | d | The re-draw id suffix (`-r2`) and a second NOT_ADMITTED are not covered by the claims or outcome labels. | Add a claim, "NOT_ADMITTED after the permitted re-draw: v5 BLOCKED, owner decision". |

## Checked and fine

- **(a) Draw rule.**
  - The rule file hashes in the receipt, and `--check` reproduces the result. Accepted attempt 0 has margins: tail .00113 against .00195, leakage 2.6e-6, edge margin .0017 against 1e-6, KS .249 against .20.
  - Only the H1 law parameters (sha-checked) and the proxy card's `law` block are read, with no H1 reference, witness or threshold. `sys.dont_write_bytecode` is set before the imports, and v4 has no `__pycache__`.
  - The order guards work: no draw without a receipt, no re-declaration after the draw, no overwrite.
- **(b) Representability and admission, on synthetic laws only.**
  - **Admission:** `gap_v3.derive_exact` admitted **300 of 300** rule-accepted synthetic laws. U/L was at least 2.09 for `comp_w1`, 4.26 for `comp_ks` and 67 for `mix_ks`. Mass-gate separation is unchanged from H1.
  - **Attainability:** the declared 20000-step fit (`capacity.fit` logic, the checkout's `SimpleMLPGenerator` and the seed-0 latent table, scored with `line3_exact_metrics`) passed the derived-style thresholds on 4/4 synthetic laws, including the densest laplace laws (688 rows per unit b).
    - Fitted `comp_ks` was .0099-.0121 against tau .018-.021.
    - Fitted `comp_w1` was .021-.030 against tau .043-.060.
    - Fitted `mix_ks` was .003-.006 against tau about .02.
  - The real law's laplace density (409) sits at the 75th percentile of the synthetic set.
  - **Admission risk is low.** The checks in P3 are the right ones, and the re-draw remedy is only blocked by I2.
- **(c) Gates.**
  - `comp_ks` (tau about .02, a floor of 1/(2 x 51)) is more sensitive to local rank errors in narrow components than the proxy's gate set. It is H1's own gate.
  - `comp_w1` catches about 6% width drift (tau about .05 against .0707-.0866 at 10%).
  - `mix_ks` is the v4 miss gate. Its power is law-dependent (I4).
  - The sustained verdict (last 5 of 24) matches the proxy.
- **(d) Compliance.**
  - No candidate runs on the law. The tests and the 2-update plumbing run use SYN laws, and `PreH1Fixture` refuses an unbound or unadmitted card.
  - FAIL, BLOCKED and INVALID are kept distinct: NOT_ADMITTED gives a BLOCKED selection, a SYN cell is INVALID, and DIVERGED is a numerical FAIL.
  - The ledger is a small provenance file. Bulk logs stay out of git, and the draw log is tail-friendly. `v4` and `policy` are not edited, and the only imports are read-only.
  - Control 8 (a forbidden fallback) and control 10 (a fresh-process import order) are real controls.

## Order of work before P2

1. Resolve I1 and I2 by wording and by the receipted redraw module (needs an owner decision on the seed element).
2. Add the I3 barrier clause and the I4 power controls to the P2 card text, so they are declared before any threshold exists.
3. Add the I5-I7 tests to the planned test files. I8-I11 are doc edits.
