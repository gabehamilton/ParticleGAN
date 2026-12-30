# PROTOCOL v8 (simplified v7): one recipe, one stamped commitment, three fresh laws

Status: APPROVED by the owner in chat, 2026-12-28 (simplified protocol; three laws, all required; current master). Recorded by Claude, not
owner-signed. Amended with the owner's approval in chat, 2026-12-29, before any commitment: practice laws (step 1b) and the seal disclosure in
section 1. Replaces the v7 protocol: no v7 candidate, commitment, law or run ever existed. Paths are relative
to `O` (outputs/competent-baseline). New code lives in `O/v8`. Nothing in v3-v7 is edited.

## 1. Claim (CONFIRMED allows exactly this text) and limits
> Attempt n. Recipe X (sha) on code commit C was fixed at time T, before any of its three holdout laws existed: the laws are seeded by the external
> timestamp over that commitment. At seed 0, X had passed all six dev tasks, which were used to choose it. It then passed all three fresh laws under
> the unchanged gates. The n-1 earlier attempts and all m dev recipes are listed.

If X was run on practice laws, this follows "which were used to choose it.":
> Public-seed practice laws of the same rule were also used: X passed a of 20 (set s). Every practice run is listed. Practice is not confirmation.

**Runs that are not practice.** On 2026-12-29, before any commitment, an audit ran the attempt path with r5 under a local test CA. r5 passed the three
throwaway laws it drew; they were deleted, and they changed no recipe or decision. The same audit repeated r5's 20 set A cells bit for bit to look at
updates between the checks: averaged over check timing, r5 would pass about 17.4 of 20.

It does not show: superiority over another recipe, behaviour at other seeds, transfer outside this three-component 1-D law family, a known error rate,
default adoption, or Forge calibration (goal condition 4 stays open). Threat model, unchanged: an honest designer who makes mistakes. Asking for
several timestamps and keeping one, or running arms outside `v8/`, is not defended; it is stated here.

**Seal disclosure.** While the v8 recipes were planned, one agent opened `v5/lib/preh1_draw.py`, whose header states H1's component order and mass
set. It reports seeing no H1 score. The recipes that followed place 1-D target rows around gaps in the seen data. The owner allowed this on
2026-12-29, because the case for it also stands on PRE2, a rehearsal law and all 30 mass orders. H1 is not a v8 test. Agents do not open
`v5/lib/preh1_draw.py` or `v6/lib/preh2_draw.py` again; code still imports them.

## 2. Protocol
**Step 0. Rehearse (agent, once per port).** Three checks, all with r4 (`t4_nash_v3_placement_r4`):
- `replay`: run r4's six dev cells. Served tables or draws, batch sequence, initial models and recipe must equal the archived `v6/runs` cells. This
  tests the port, hosts, driver and wiring together. About 13 min in parallel.
- `test_bench.py` passes. This includes re-scoring archived FAIL cells as FAIL.
- `rehearse`: a full attempt with r4 on a fixed synthetic seed and a local test timestamp, written to `v8/rehearsal/`.

If the replay differs, repeat it on the old checkout. Equal there: the port changed the numbers, stop and ask the owner. Unequal: fix the driver.

**Step 1. Dev (agent).** A recipe is a named preset committed in the campaign worktree. `dev X --parent P` writes `arm.json` (name, parent, computed
delta, recipe sha, code commit) and then runs R8A, G1D, PX, PRE1, PRE2 and R8H at seed 0. Any recipe that passes all six may be put forward. Every
recipe with an `arm.json` is counted and printed; at most 12 (owner decision 2, kept). r4 is for step 0 and as the practice
reference only.

**Step 1b. Practice (agent, optional).** Law i of set s (A, B) has seed sha256("competent-baseline/v8/practice-s|i"), i = 1, 2, ..., under the step 4
rule and admission, excluding only H1, proxy, pre-H1, PRE2 and mirrors. A set is its first 20 admitted laws; refused indices are listed, never
replaced. `practice X s` runs X on all 20 at seed 0; X has six dev PASSes, or is r4 as a reference. A recipe designed or chosen after set A results
uses set B; so each set takes one candidate, and r4 runs on A only. Practice laws do not exclude holdout laws and change no verdict. commit.json and
the page list every practice law and result. The agent asks for the step 2 yes at 17 of 20 or better; this is advice, not a gate.

**Step 2. Yes (owner, in chat).** One yes for one named recipe. It covers the timestamp, the draw and the three runs.

**Step 3. Commit (agent).** `commit X` writes `attempts/n/commit.json`, then gets one RFC 3161 token over its sha256 (`commit.tsr`). commit.json
holds: attempt number; recipe name, delta and sha; code commit and source sha; files changed since the port; sha256 of every harness file and card
used; library versions; the six dev verdicts and receipt shas; the list of all arms; all earlier attempts with their laws and outcomes; the text of
sections 1-4. The command refuses when:
- a dev cell is missing, was run with another recipe sha or code commit, or is not PASS when re-scored now from its stored tables;
- the recipe is r4, which already failed H1 (goal-closure rule);
- an earlier attempt is unfinished, or the attempt numbers have a gap. So a drawn attempt is always run to its end before the next one;
- the diff since the port touches a task host (`benchmarks/`, `lib/`, `experiments/forge/state.py`);
- this recipe already has a holdout FAIL. The resolved recipe fields are compared without the name, so a rename does not help.

**Step 4. Draw and admit (agent, `holdout n`).** First the token must verify against the pinned DigiCert CA, so a rehearsal token cannot be used.
Admission never sees the recipe. `seed_i = sha256(sha256(commit.json) || sha256(commit.tsr) || byte i)`, i = 1, 2, 3. Each law
comes from the existing rule `preh2-law-draw-v1`. It must differ from H1, proxy, pre-H1, PRE2, every law of earlier attempts, the laws already drawn
in this attempt, and all their mirrors. Each law then gets the existing v6 admission: 12 defects caught, wrong laws, NaN, damaged table, forbidden
evaluator, sampler and power controls, attainability. Writes `law-i.json` and `card-i.json`. If any law is NO_LAW or NOT_ADMITTED, the attempt
is labelled BLOCKED and no candidate cell runs. There is no redraw inside an attempt.

**Step 5. Run (same command).** The driver refuses unless recipe sha, code commit, clean tree and harness shas still equal commit.json. X then runs
once on each law, always all three, even after a FAIL.

**Step 6. Publish (same command).** `page` rebuilds `O/leaderboard.{md,json}` from the files on disk: claim or non-claim, attempt number, every
attempt including unfinished ones, every law, every cell label, every arm. The current v6.1 page is first copied byte for byte to `superseded/`.

**Trying again** means a new commitment, a new token and three new laws. After a FAIL it also means a different recipe.

## 3. Labels
| Cell | Meaning |
|---|---|
| PASS / FAIL | scored from the stored tables of a full-budget run. FAIL includes a run whose served output became non-finite (DIVERGED) |
| BLOCKED | the host refuses this recipe, R8H's acquire prerequisite failed, or the law was not drawn or not admitted |
| ERROR / INCOMPLETE | the run raised / there is no finished cell (not run, or killed) |
| INVALID | wrong recipe, budget, data stream, initial models or table hash, or named in `invalid.json` |

An attempt is CONFIRMED (PASS on all three laws), FAIL (FAIL on any law; the recipe is finished) or NOT CONFIRMED (anything else, printed with its
cell labels; neither a pass nor a fail). There is no deadline: an unrun attempt stays listed as not confirmed.

## 4. Fixed science (unchanged)
Seed 0 only. Gates, thresholds, 24 checks, last-5 sustained rule, G1D robust bound (LCB >= .90), budgets (1200; G1D 1000; R8H 2400), hosts, evaluators
and initializer are the v6 ones. The host adds no repair. Dev cells must match the batch sequence and initial models in
`v7/declarations/stream-refs.json`. Fresh laws use the same host as PRE2, so they must match PRE2's initial models; their batch hash is recorded only,
because no recipes are compared there.

## 5. Crashes
A cell is written to `<cell>.tmp` and renamed when it ends COMPLETE, DIVERGED, BLOCKED or PREREQ_FAIL. After a kill or an ERROR only the `.tmp` and a
log line remain. `holdout` ends by writing each finished label once to `attempts/n/result.json`; the page uses it, so losing bulk files later
cannot remove a FAIL. Repeat the same command: it deletes the `.tmp`, reruns that cell and skips everything finished. This cannot change a result, because
recipe, law and seed are fixed and runs are deterministic. So no permission or count. One process at a time runs a
cell; a second one waits, then skips it. A finished cell is never replaced. commit.json without a token may be rewritten. With a token it is never changed, and the
token is never requested again. If a harness bug is found after the laws exist, `attempts/n/invalid.json` names the cells it affected and why; they
become INVALID on the page, with their old label shown. The fix needs a new commitment. A FAIL marked INVALID still finishes the recipe; only the
owner can reopen it.

## 6. Reused files, byte for byte (signatures checked by opening them)
| File | Used |
|---|---|
| `v6/harness/lib/v6_layout.py`, `v6/lib/common.py` | path setup; `configure(worktree, commit, source_sha256)`, `source_sha256(root)`, `ensure_master_on_path()`, `write_json`, ids |
| `v6/harness/run/run_exact_vector.py`, `run_g1d_v3.py` | `main(argv)`; `--log` takes an absolute stem, so logs go to v8. From `run_preh1.py` only `media_dependencies()`, `diverged_evidence(out, receipt)` |
| `v6/harness/lib/proxy_host.py`, `preh1_host.py`, `v6/lib/preh2_host.py` | `proxy_case`/`build_proxy`, `preh1_case`/`build_preh1`, `preh2_case`/`build_preh2`, `PreH2Fixture` |
| `v6/harness/lib/score_cells.py` | `_protocol_steps`, `receipt_contract`, `score_atoms`, `score_continuous`, `g1d_spec`, `dispatch_score_table`, `fingerprint`, `compare_fingerprints` |
| `v6/lib/preh2_law.py` | `score_table`, `_guarded(id, table, sha, w, law, guard)`, `law_from_spec`, `law_block`, `catalog_of`, `card_gates`, `DECLARED` |
| `v6/lib/preh2_draw.py` | `references()` -> (refs, provenance), `_law_refs`, `P1D._mirror`, `draw(seed, refs, identity)`, `recipe_delta(preset, parent)` |
| `v6/preh2/admit_preh2.py` | `admit(card, law, scorer, fixture_class, fresh_process=False)`; writes nothing |
| `v6/lib/preh2_tsa.py` | `timestamp(digest, tsr_out, cafile=, post=)`, `verify`, `gen_time`; CA file `v7/declarations/tsa-ca-digicert-trusted-root-g4.pem` |
| cards | `v6/declarations` (R8A, R8H, G1D), `v4/declarations` (PX), `v5/preh1` (PRE1), `v6/preh2` (PRE2) |
| `v6/lib/h1_host.py`, `line3_law.py` | sealed; called only as `run_preh2.py` calls them (`exact_run(...)`, `JsonlLog(path)`). Not opened, so not checked here |

Their own imports (rank_v3, gap_v3, exact_eval, tap, capacity, v5 `preh1_draw`, ...) are unchanged too. No v7 Python is used. `run_proxy.run`,
`run_preh1.run` and `run_preh2.run` are bypassed (ledgers, field, freeze).

## 7. New files (about 380 lines of code, 130 of tests)
`v8/v8.sh` (~8): the `v6/py.txt` command with the campaign worktree. `v8/bench.py` (~370), one subprocess and one thread per cell:

| Function | Does |
|---|---|
| `boot()` | import v6_layout, `configure` to the worktree HEAD, `ensure_master_on_path` |
| `run_vector(cell, X, out)` | R8A, R8H (with the R8A card), G1D through the runner `main` |
| `run_line1d(case, build, cls, card, X, out)` | `h1_host.exact_run` on PX, PRE1, PRE2 or a fresh law; writes a small `cell.json` |
| `run_cell(...)` | `.tmp`, run, rename (section 5); all events go to `v8/v8.log`, one JSON line each |
| `score(cell, dir, card, scorer, expect)` | status first, then recipe, budget, stream and initial-model checks, then `score_atoms` / `score_continuous` |
| `replay()`, `rehearse()`, `dev(X, P)` | steps 0 and 1 |
| `code_map()`, `commit(X)` | sha256 of all .py under v8, v6/{lib,harness,run,controls,preh2}, v5 `preh1_draw.py`, and the cards; step 3 |
| `draw_laws(n)` | step 4 seeds, exclusions, `law-i.json` = spec, law sha, derived catalog, rejection counts |
| `fresh(law)` | `PreH2Fixture` subclass with this law and `_guarded` under it (the pattern of `v6/tests/synhelp.fixture_class`) |
| `card_for(law)`, `admit_law(n, i)` | a new card with only the needed fields (PRE2's fixed blocks, this law's gates and catalog, `bench.py` as runner); admission |
| `holdout(n)`, `page()` | steps 4 to 6 |

Data: `runs/<commit9>/<recipe>/{arm.json,<cell>/}`, `attempts/n/{commit.json,commit.tsr,law-i.json,card-i.json,runs/law-i/}`. Fresh laws run under
host id `api-line1d-preh2-exact`; every record therefore prints the law name (`v8-n-i`) and law sha beside it. H1 stays sealed: the draw's `criteria`
block and the admission `detail` block contain values measured against H1, so the driver drops both before writing. Agents never open sealed files,
`v3/BUILD-NOTES.md` (it holds H1 fragments), `v5/lib/preh1_draw.py` or `v6/lib/preh2_draw.py`.

## 8. Tests (`v8/test_bench.py`, synthetic or archived inputs, no real timestamp)
A plain script, not pytest: `preh2_law` refuses the PRE2 law when `PYTEST_CURRENT_TEST` is set.
1. Right evaluator: the archived PRE2 cells of the four references score FAIL; all six archived r4 cells score PASS.
2. Wrong law: r4's PRE2 tables FAIL under a synthetic law; a fixture on that law refuses the PRE2 card.
3. Damaged model: the archived r4 checkpoint at 1200 reproduces its table sha and passes; shifting the last bias makes it fail.
4. Wrong recipe, short budget, changed batch hash or initial model, or a table edited without its sha: never PASS or FAIL.
5. A killed cell is INCOMPLETE, a raised one ERROR, and rerunning finishes it; a finished cell is not overwritten.
6. `commit` refuses each case in step 3; an existing token is not replaced; `holdout` refuses changed code, HEAD or recipe.
7. Seeds change with the commitment and with the token; the exclusion set holds every law and mirror; one blocked law stops all runs.
8. A fresh card equals PRE2's card except for law, gates, catalog and runner; the three laws give different batch hashes.
9. One FAIL gives attempt FAIL; an unfinished attempt is on the page; no written file contains `criteria` or `detail`.

Not executed yet, so step 0 must settle it: bit-equality on the port; `exact_run` from a new caller; the reduced card passing `validate_card` and
`admit`; the sealed host on the port.

## 9. What changes for v7 and the owner
The issued v7 receipts (R0, stream refs, entry/stop rule, owner decisions, tokens) and all v7 code stay byte for byte. A new file `v8/PROTOCOL.md`
(this text) says they are superseded and why: no candidate, commitment, law or run ever existed under them. `stream-refs.json` is still read as data.
The GOAL-CLOSURE file is not edited; a new dated note beside it holds the amendment.

| Decision in force | Becomes |
|---|---|
| Rule receipt, field, floor, selection, then a second draw | one commitment, then all laws together |
| K = 2, at most 12 arms, first two to pass | K = 1; the 12-arm limit stays |
| 24 h delays, attestations, stamped approvals, deadlines | none; one yes in chat before the commitment |
| drand for the seed | the timestamp token is the seed; TSA kept |
| Old checkout 090cfb28b | fork/master `fc2311d77` + placement port, pinned, if the replay is equal |
| Byte copies of the holdout host (O3 option B) | the unedited v6 host with a small subclass |
| Goal conditions 1-3: v7 pre-H and H, the five tasks on master, one more law on master | one v8 CONFIRMED on the master port: six dev tasks and three fresh laws. Same number of fresh laws. Condition 4 unchanged |

Known weaknesses: repeated attempts raise the chance that a weak recipe passes once (at most n times its chance of passing three laws), so n is part
of the claim. With K = 1 more attempts end without a winner. All three laws share one family and one host.
