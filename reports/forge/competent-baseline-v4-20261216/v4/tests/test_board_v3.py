"""Tests for lib/score_cells.py and lib/board_v3.py (D4, D5, D7, D1; SPEC-A 5.3), ported to policy v4. Synthetic cards,
tables and draws in a temp dir only; the board writes only to the path arguments (never the goal's current
leaderboard). v4 port (SPEC-B section 8): every synthetic card declares its case/budget/runner sha, every synthetic
cell records the declared checkout label, the runner sha and seed 0, the cards are bound by a synthetic step-C
manifest, score_all gets a synthetic VALID anchor and carried declaration, and every candidate gets a proxy PASS cell
(the third gating identity) so the v3 selection semantics are exercised unchanged."""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

sys.dont_write_bytecode = True                       # never write bytecode into the read-only master tree
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import board_v3 as BV  # noqa: E402
import common  # noqa: E402
import rank_v4  # noqa: E402
import score_cells as S  # noqa: E402
import served_pins  # noqa: E402

R8A, R8H, G1D, PX = common.ID_R8A, common.ID_R8H, common.ID_G1D, common.ID_PROXY
# the runner sha every synthetic card binds: the real v4/run/run_h1.py sha, so the step-C bound_code fixture
# {"v4/run/run_h1.py": RUNNER} (the H1 runner sha) also re-hashes under common.freeze_chain (review fix)
RUNNER = common.sha256_file(common.V4 / "run" / "run_h1.py")
CASE = "synthetic-case"
PLACE = rank_v4.checkout_label()                     # v4 headlines name the declared checkout, not master 0.18.1


def v4f():
    """The v4 provenance fields of a new cell (source label, runner sha, seed)."""
    return dict(master_commit=common.MASTER_COMMIT, runner=dict(source_sha256=RUNNER), seed=0)


def host_block():
    return dict(master_case=CASE, master_case_declaration=dict(default_steps=1200), runner_sha256=RUNNER)
STEPS = list(range(0, 1201, 50))                     # 0 + 24 post-update metric checks
SYN_LAW = {"means": [[-1.0]], "covariances": [[[0.09]]]}
CURRENT_PAGE = common.O / "leaderboard.md"


def atoms_card(i):
    return {"id": i, "cohort": "atoms", "rows": 256, "dim": 2, "structural": [], "validity": ["rows==256", "sum_w==1"],
            "host": host_block(),
            "gates": [{"metric": "hq", "op": ">=", "class": "mass", "badness": "1-x", "catches": ["d"],
                       "lattice": {"kind": "multiples", "step": 1 / 256}},
                      {"metric": "spread", "op": "<=", "class": "scale", "badness": "x", "catches": ["d"], "eps_g": .01}],
            "thresholds": {"admitted": True, "gates": {"hq>=": {"tau": .1, "zero": 0.0},
                                                       "spread<=": {"tau": .5, "zero": .1}}}}


def cont_card():
    th = {"mean_error_sigma<=": dict(tau=.2, zero=.02), "std_ratio>=": dict(tau=.8, zero=.99),
          "std_ratio<=": dict(tau=1.2, zero=1.01), "cdf_ks<=": dict(tau=.05, zero=.012)}
    g = lambda m, op: {"metric": m, "op": op, "class": "scale", "badness": "x", "catches": ["d"]}  # noqa: E731
    return {"id": G1D, "cohort": "continuous", "dim": 1, "law": SYN_LAW, "structural": [], "host": host_block(),
            "gates": [g("mean_error_sigma", "<="), g("std_ratio", ">="), g("std_ratio", "<="), g("cdf_ks", "<=")],
            "validity": [["sample_count", ">=", 4096], ["finite_fraction", "==", 1.0]],
            "sampled": dict(n=4096, alpha=.05, G=4, threshold_n=4000, admission_n=4000, robust_B=100, robust_seed=5),
            "thresholds": {"admitted": True, "gates": th}}


def fake_score_table(identity, table, sha):
    """Stand-in for exact_eval.score_table with the same provenance guard (synthetic metrics)."""
    if not isinstance(table, np.ndarray) or table.shape != (256, 2):
        raise ValueError("wrong table type or shape")
    if common.table_sha256(table) != sha:
        raise ValueError("table sha mismatch")
    if not np.isfinite(table).all():       # as exact_eval._validate: invalid, never a raise (amendment B-0)
        return dict(valid=False, invalid_reasons=["non-finite table entries"], rows=256, sum_w=1.0,
                    hq=float("nan"), spread=float("nan"))
    r = np.linalg.norm(table.astype(np.float64), axis=1)
    return dict(valid=True, rows=256, sum_w=1.0, hq=float((r < 1).mean()), spread=float(table.std()))


def receipt(complete=True, observations=None):
    """Master run_case receipt shape: protocol default_updates/updates and 0 + 24 metric steps ending at 1200."""
    return {"status": "COMPLETE", "default_protocol_complete": complete,
            "protocol": {"metric_evaluation_steps": STEPS, "default_updates": 1200,
                         "updates": 1200 if complete else 20},
            "recipe": {"serve_average": 0, "prior_kind": "particles"}, "seed": 0,
            "case": {"id": CASE, "sampling": "Live public GANTrainer.sample(output_noise=False)"},
            "runtime": {"device": "cpu"}, "observations": observations or []}


def write_cell(d, status="COMPLETE", reason=None, **extra):
    """cell.json in the B3 runner layout (identity, recipe_requested; shas under host / tap / raw_draws)."""
    d.mkdir(parents=True, exist_ok=True)
    cell = dict(identity=d.parent.name, status=status, recipe_requested=d.name, recipe=None, **{**v4f(), **extra})
    if d.parent.name == PX:
        cell.setdefault("host_class", "proxy_host.ProxyFixture")
    if reason:
        cell["reason"] = reason
    common.write_json(d / "cell.json", cell)


def tap_pins():
    """A recorded ExactTap pin dict that satisfies every served-law pin (lib/served_pins.py)."""
    return {"prior_class": "particlegan.particle_prior.ParticlePrior", "prior_sample_is_ParticlePrior_sample": True,
            "prior_sample_indices_is_ParticlePrior_sample_indices": True, "prior_code_law": "table",
            "prior_num_particles": 256, "rows": 256, "recipe_prior_kind": "particles", "recipe_prior_code_law": None,
            "recipe_continuous_policy": None, "policy_controller": None, "recipe_row_policy": "independent",
            "policy_routed_control": None, "trainer_postprocesses": False, "host_kind": "ring",
            "host_observe_output_noise": False,
            "serve_call": {"ema": False, "output_noise": False, "fixed_first_n": True, "seed": 0, "n": 256},
            "recipe_serve_average": 0.0, "serve_settled": False, "serve_after_step": True, "serve_swapped": False,
            "served_source": "fast", "weights": served_pins.TAP_WEIGHTS}


def h1_pins():
    """A recorded H1-host pin dict that satisfies every served-law pin."""
    return {"prior_class": "particlegan.particle_prior.ParticlePrior", "prior_sample_is_ParticlePrior_sample": True,
            "prior_sample_indices_is_ParticlePrior_sample_indices": True, "code_law": "table",
            "recipe_prior_kind": "particles", "recipe_prior_code_law": None, "num_particles": 256,
            "continuous_policy": None, "latent_controller_active": False, "routed_control_active": False,
            "feature_selection_active": False, "row_policy": "independent", "row_semantics": "independent",
            "generation_hook": False, "postprocesses": False, "serve_ema": False, "serve_output_noise": False,
            "serve_average": 0.0, "serve_settled": False, "serve_after_step": True, "serve_swapped": False,
            "served_source": "fast", "weights": served_pins.H1_WEIGHTS}


def rewrite_tap(d, mutate):
    """Edit a cell's exact-tap.json and re-bind its recorded sha (a forger who also fixes the sha)."""
    doc = json.loads((d / "exact-tap.json").read_text())
    mutate(doc)
    common.write_json(d / "exact-tap.json", doc)
    cell = json.loads((d / "cell.json").read_text())
    if "tap" in cell:
        cell["tap"]["exact_tap_json_sha256"] = common.sha256_file(d / "exact-tap.json")
    else:
        cell["tap_files_sha256"]["exact-tap.json"] = common.sha256_file(d / "exact-tap.json")
    common.write_json(d / "cell.json", cell)


def rewrite_receipt(d, mutate):
    rp = d / "host" / "receipt.json"
    r = json.loads(rp.read_text())
    mutate(r)
    sha = common.write_json(rp, r)
    cell = json.loads((d / "cell.json").read_text())
    if "host" in cell:
        cell["host"]["receipt_sha256"] = sha
    else:
        cell["receipt_sha256"] = sha
    common.write_json(d / "cell.json", cell)


def make_atoms_cell(d, sd, rng, complete=True, corrupt=False):
    d.mkdir(parents=True, exist_ok=True)
    tables = {f"step{s}": (sd * rng.standard_normal((256, 2))).astype(np.float32) for s in STEPS}
    np.savez(d / "exact-tables.npz", **tables)
    chk = [dict(step=s, table_key=f"step{s}", table_sha256=common.table_sha256(tables[f"step{s}"]),
                served_source="fast", pins=tap_pins(), membership_max_ratio=.01) for s in STEPS]
    if corrupt:
        chk[-1]["table_sha256"] = "0" * 64
    common.write_json(d / "exact-tap.json", dict(schema=served_pins.TAP_SCHEMA, status="CLOSED", blocked_reason=None,
                                                 error=None, checks=chk, tap_source_sha256="x",
                                                 master_commit="03ab6ad13"))
    rs = common.write_json(d / "host" / "receipt.json", receipt(complete))
    write_cell(d, host=dict(receipt="host/receipt.json", receipt_sha256=rs),
               tap=dict(exact_tap_json="exact-tap.json", exact_tap_json_sha256=common.sha256_file(d / "exact-tap.json"),
                        exact_tables_npz="exact-tables.npz",
                        exact_tables_npz_sha256=common.sha256_file(d / "exact-tables.npz")))


def make_g1d_cell(d, rng):
    d.mkdir(parents=True, exist_ok=True)
    draws = {s: (-1 + .3 * rng.standard_normal((4096, 1))).astype(np.float32) for s in STEPS}
    np.savez(d / "raw-draws.npz", **{f"step{s}_view0_samples": x for s, x in draws.items()})
    sc = S.g1d_scorer(SYN_LAW)
    obs = [dict(step=s, metrics=sc(x)) for s, x in draws.items()]
    rs = common.write_json(d / "host" / "receipt.json", receipt(True, obs))
    common.write_json(d / "raw-draws.json", dict(captures=len(STEPS)))
    kind = {"prior_class": "synthetic.SyntheticPrior", "dv12": False, "served_source": "fast"}
    write_cell(d, host=dict(receipt="host/receipt.json", receipt_sha256=rs),
               raw_draws=dict(file="raw-draws.npz", sha256=common.sha256_file(d / "raw-draws.npz"),
                              meta="raw-draws.json", meta_sha256=common.sha256_file(d / "raw-draws.json")),
               served_law=dict(first=kind, last=kind, constant=True))


@pytest.fixture()
def world(tmp_path):
    rng = np.random.default_rng(0)
    cards = tmp_path / "declarations"
    for i in (R8A, R8H):
        common.write_json(cards / f"{i}.json", atoms_card(i))
    common.write_json(cards / f"{G1D}.json", cont_card())
    runs = tmp_path / "runs"
    make_atoms_cell(runs / R8A / "candA", .3, rng)                       # PASS
    make_atoms_cell(runs / R8A / "candD", 1.0, rng)                      # FAIL (hq)
    make_atoms_cell(runs / R8A / "prefix", .3, rng, complete=False)      # prefix: never scored
    make_atoms_cell(runs / R8A / "corrupt", .3, rng, corrupt=True)       # sha mismatch: INVALID
    write_cell(runs / R8A / "candB", "BLOCKED", "TapPinError: prior.code_law is not table")
    write_cell(runs / R8A / "candC", "ERROR", "RuntimeError: tap changed the state digest")
    make_g1d_cell(runs / G1D / "candA", rng)
    make_g1d_cell(runs / G1D / "candD", rng)
    write_cell(runs / G1D / "candB", "INELIGIBLE", "served law outside the cohort")
    pre = common.write_json(runs / R8H / "candA" / "hold-prerequisite.json", dict(passed=False, step=1200))
    write_cell(runs / R8H / "candA", "PREREQ_FAIL", "exact acquisition joint gate not met at update 1200",
               card={"file_sha256": common.sha256_file(cards / f"{R8A}.json")},
               hold_prerequisite=dict(file="hold-prerequisite.json", sha256=pre))   # v4 gap 4: recorded + verified
    return tmp_path, runs, cards


def freeze(tmp, runs, names=None, sub="frozen"):
    """A synthetic frozen candidate set (step-B schema; fixer B-1 finding 2) listing ``names`` (default: every
    candidate directory present under the ring8 / g1d identities)."""
    if names is None:
        names = sorted({d.name for i in (R8A, G1D, R8H) if (runs / i).is_dir() for d in (runs / i).iterdir()
                        if d.is_dir()})
    path = tmp / sub / "candidates.json"
    common.write_json(path, dict(schema=S.CANDIDATES_SCHEMA, candidates=list(names), count=len(names)))
    write_step_b_manifest(path)
    return path


def write_step_b_manifest(path, entry_sha=None, schema=None, sha_line=None):
    """The step-B manifest beside a candidate set, as make_declarations main writes it (fixer B-1 review: required):
    manifest.json {schema, files: {key relative to common.O (an absolute key names the tmp file itself): sha256}} and
    manifest.sha256 "<sha256>  manifest.json". ``entry_sha`` / ``schema`` / ``sha_line`` forge one part."""
    files = {str(path.resolve()): entry_sha or common.sha256_file(path)}
    mp = path.parent / "manifest.json"
    common.write_json(mp, {"schema": schema or S.MANIFEST_SCHEMA, "files": files})
    (path.parent / "manifest.sha256").write_text(sha_line if sha_line is not None
                                                 else f"{common.sha256_file(mp)}  manifest.json\n")
    return mp


def bind_cards(cards, step_b=None):
    """A synthetic step-C manifest binding every card file in ``cards`` (v4 gap 2) + manifest.sha256; it records the
    sha256 of the step-B manifest in ``step_b`` (the freeze chain, review fix)."""
    if not (cards / f"{PX}.json").exists():
        common.write_json(cards / f"{PX}.json", dict(atoms_card(PX), host=dict(
            case=dict(id=CASE, default_steps=1200), runner_sha256=RUNNER)))
    files = {str(p.resolve()): common.sha256_file(p) for p in sorted(cards.glob("api-*.json"))}
    mp = cards / "manifest.json"
    chain = dict(step_b_manifest_sha256=common.sha256_file(Path(step_b) / "manifest.json")) if step_b else {}
    common.write_json(mp, dict(schema=S.MANIFEST_SCHEMA_V4, step="C", files=files,
                               bound_code={"v4/run/run_h1.py": RUNNER}, **chain))
    (cards / "manifest.sha256").write_text(f"{common.sha256_file(mp)}  manifest.json\n")
    return mp


def add_proxy_cells(runs):
    """A proxy PASS cell for every candidate present under ring8/g1d/hold that has none (third gating identity)."""
    names = {d.name for i in (R8A, G1D, R8H) if (runs / i).is_dir() for d in (runs / i).iterdir() if d.is_dir()}
    rng = np.random.default_rng(99)
    for n in sorted(names):
        if not (runs / PX / n).exists():
            make_atoms_cell(runs / PX / n, .3, rng)


def step_b_decls(tmp, d=None):
    """Synthetic VALID anchors (one anchor cell reproducing itself) and carried (no cells) declarations in ``d``
    (default tmp/stepb-decl), bound with any candidates.json there by one step-B manifest (step B) beside them.
    Returns (anchors path, anchor runs dir, carried path)."""
    d, ar = Path(d) if d else tmp / "stepb-decl", tmp / "anchor-runs"
    if not (ar / R8A / "anchorX" / "cell.json").exists():
        make_atoms_cell(ar / R8A / "anchorX", .3, np.random.default_rng(5))
    if not (d / "anchors.json").exists():
        fp = S.fingerprint(R8A, ar / R8A / "anchorX")
        common.write_json(d / "anchors.json", dict(schema=S.ANCHORS_SCHEMA, count=1, anchors=[
            dict(identity=R8A, candidate="anchorX", fingerprint=fp)]))
        common.write_json(d / "v3-records.json", dict(cells=[]))
        common.write_json(d / "carried.json", dict(schema=S.CARRIED_SCHEMA, cells=[], records=dict(
            path=str((d / "v3-records.json").resolve()), sha256=common.sha256_file(d / "v3-records.json"))))
    files = {str((d / n).resolve()): common.sha256_file(d / n)
             for n in ("candidates.json", "anchors.json", "carried.json") if (d / n).exists()}
    common.write_json(d / "manifest.json", dict(schema=S.MANIFEST_SCHEMA_V4, step="B", files=files))
    (d / "manifest.sha256").write_text(f"{common.sha256_file(d / 'manifest.json')}  manifest.json\n")
    return d / "anchors.json", ar, d / "carried.json"


def score(tmp, runs, cards, frozen=True):
    """score_all bound to a frozen candidate set: by default the candidates present (frozen=True, in cards/step-B as
    in production); a path binds that file; None binds nothing (selection BLOCKED). v4: proxy PASS cells, VALID
    anchors/carried beside the candidate set under one step-B manifest, cards re-bound by a step-C manifest that
    records it (the freeze chain)."""
    add_proxy_cells(runs)
    fc = freeze(tmp, runs, sub=cards / "step-B") if frozen is True else frozen
    ap, ar, cp = step_b_decls(tmp, Path(fc).parent if fc else None)
    bind_cards(cards, cp.parent)
    c, m = S.load_cards(cards)
    return S.score_all(runs, c, m, tmp / "selection" / "records.json", score_table=fake_score_table,
                       default_recipe="unified_v20", frozen_candidates=fc, anchors_path=ap, anchor_runs=ar,
                       carried_path=cp)


def bind_h1_selection(tmp, runs, cards, candidate):
    """Gap 5: record the current selection digest and manifest sha in the H1 cell of ``candidate`` (as run_h1 does)."""
    r = score(tmp, runs, cards)
    d = runs / common.ID_H1 / candidate
    cell = json.loads((d / "cell.json").read_text())
    cell["inputs"] = dict(cell.get("inputs") or {}, seed=0, selection=dict(
        selection_json_sha256=r["selection_digest"], manifest_sha256=r["manifest"]["sha256"], selected=candidate))
    common.write_json(d / "cell.json", cell)
    return r


def test_score_cells_end_to_end(world):
    tmp, runs, cards = world
    r = score(tmp, runs, cards)
    by = {(c["identity"], c["candidate"]): c for c in r["cells"]}
    a = by[R8A, "candA"]
    assert a["status"] == "COMPLETE" and a["verdict"] == "PASS" and a["terminal_passes"] == 5
    assert a["tables_verified"] == 24 and a["shas_verified"] == 3 and a["terminal_steps"] == STEPS[-5:]
    assert a["recipe_name"] == "candA" and a["served_sources"] == ["fast"]
    assert by[R8A, "candD"]["verdict"] == "FAIL" and by[R8A, "candD"]["binding_gate"] == "hq>="
    assert by[R8A, "prefix"]["status"] == "INCOMPLETE" and "verdict" not in by[R8A, "prefix"]
    assert by[R8A, "corrupt"]["status"] == "INVALID" and "sha mismatch" in by[R8A, "corrupt"]["reason"]
    for k, st in [((R8A, "candB"), "BLOCKED"), ((R8A, "candC"), "ERROR"), ((G1D, "candB"), "INELIGIBLE"),
                  ((R8H, "candA"), "PREREQ_FAIL")]:
        c = by[k]
        assert c["status"] == st and "verdict" not in c and "v1" not in c and "U" not in c
    g = by[G1D, "candA"]
    assert g["verdict"] == "PASS" and g["observed_sustained"] and g["robust"]["trials"] == 100
    assert g["receipt_metric_mismatches"] == [] and g["law_source"] == "card"
    assert r["candidates"]["candA"]["competent"] is True and r["candidates"]["candD"]["competent"] is False
    assert r["candidates"]["candB"]["competent"] is None
    assert r["selection"]["selected"] == "candA"
    on_disk = json.loads((tmp / "selection" / "records.json").read_text())
    assert on_disk["selection"]["selected"] == "candA" and on_disk["manifest"]["sha256"]


def test_tampered_evidence_is_invalid_never_fail(world):
    tmp, runs, cards = world
    z = dict(np.load(runs / R8A / "candD" / "exact-tables.npz"))
    np.savez(runs / R8A / "candD" / "exact-tables.npz", **z, extra=np.zeros(1))      # bytes change, sha recorded
    r = score(tmp, runs, cards)
    c = next(c for c in r["cells"] if c["identity"] == R8A and c["candidate"] == "candD")
    assert c["status"] == "INVALID" and "exact-tables.npz: sha mismatch" in c["reason"] and "verdict" not in c
    g = next(c for c in r["cells"] if c["identity"] == G1D and c["candidate"] == "candA")
    assert "observed=SyntheticPrior|dv12=False|served=fast" in g["cohort"] and g["shas_verified"] == 3


def make_h1_layout_cell(d, rng):
    """B4 run_h1 layout: exact-tap.json 'records' without table_key, top-level receipt_sha256, tap_files_sha256."""
    d.mkdir(parents=True, exist_ok=True)
    tables = {f"step{s}": (.3 * rng.standard_normal((256, 2))).astype(np.float32) for s in STEPS}
    np.savez(d / "exact-tables.npz", **tables)
    recs = [dict(step=s, table_sha256=common.table_sha256(tables[f"step{s}"]), served_source="fast", pins=h1_pins(),
                 membership_max_dev=0.0, membership_max_ratio=0.0) for s in STEPS]
    common.write_json(d / "exact-tap.json", dict(schema=served_pins.H1_SCHEMA, status="CLOSED", records=recs,
                                                 master_commit="03ab6ad13"))
    rs = common.write_json(d / "host" / "receipt.json", receipt(True))
    tap = {n: common.sha256_file(d / n) for n in ("exact-tap.json", "exact-tables.npz")}
    common.write_json(d / "cell.json", dict(identity=common.ID_H1, status="COMPLETE", cohort="atoms",
                                            recipe_name=d.name, receipt="host/receipt.json", receipt_sha256=rs,
                                            tap_files_sha256=tap, **v4f()))


def test_h1_runner_layout_is_read_and_verified(world):
    tmp, runs, cards = world
    common.write_json(cards / f"{common.ID_H1}.json", atoms_card(common.ID_H1))
    make_h1_layout_cell(runs / common.ID_H1 / "candA", np.random.default_rng(1))
    bind_h1_selection(tmp, runs, cards, "candA")
    r = score(tmp, runs, cards)
    h = next(c for c in r["cells"] if c["identity"] == common.ID_H1)
    assert h["status"] == "COMPLETE" and h["verdict"] == "PASS" and h["shas_verified"] == 3
    assert h["tables_verified"] == len([s for s in STEPS if s > 0]) and h["recipe_name"] == "candA"
    z = dict(np.load(runs / common.ID_H1 / "candA" / "exact-tables.npz"))
    np.savez(runs / common.ID_H1 / "candA" / "exact-tables.npz", **z, extra=np.zeros(1))
    h = next(c for c in score(tmp, runs, cards)["cells"] if c["identity"] == common.ID_H1)
    assert h["status"] == "INVALID" and "exact-tables.npz: sha mismatch" in h["reason"]


def test_unfrozen_or_unadmitted_card_never_scores(world):
    tmp, runs, cards = world
    card = atoms_card(R8A)
    card["thresholds"] = None
    common.write_json(cards / f"{R8A}.json", card)
    r = score(tmp, runs, cards)
    by = {(c["identity"], c["candidate"]): c for c in r["cells"]}
    assert by[R8A, "candA"]["status"] == "NOT_MEASURED" and "verdict" not in by[R8A, "candA"]
    assert by[R8A, "candB"]["status"] == "BLOCKED"
    assert r["selection"]["status"] == "BLOCKED" and r["selection"]["selected"] is None


def test_board_renders_statuses_verbatim_never_fail(world):
    tmp, runs, cards = world
    before = CURRENT_PAGE.read_bytes() if CURRENT_PAGE.exists() else None
    score(tmp, runs, cards)
    md, js = tmp / "out" / "leaderboard.md", tmp / "out" / "leaderboard.json"
    BV.write_board(tmp / "selection" / "records.json", md, js)
    text = md.read_text()
    rows = {line.split(" | ")[0].strip("| ").split(" (")[0]: line for line in text.splitlines()
            if line.startswith("| cand")}
    assert "BLOCKED (TapPinError" in rows["candB"] and "INELIGIBLE (served law" in rows["candB"]
    assert "ERROR (RuntimeError" in rows["candC"]
    assert "PREREQ_FAIL (exact acquisition" in rows["candA"]
    for name in ("candB", "candC"):
        assert not re.search(r"\bFAIL\b", rows[name]), rows[name]
    hold_col = rows["candA"].split(" | ")[4]
    assert hold_col.startswith("PREREQ_FAIL") and not re.search(r"\bFAIL\b", hold_col)
    assert rows["candD"].split(" | ")[2].startswith("FAIL, v1")
    assert "seed-0 training path; uncertainty is within-window movement (atoms) / eval draws (continuous)" in text
    assert "D7 scope" in text and "03ab6ad13" in text and "no Forge parity" in text
    j = json.loads(js.read_text())
    lab = {b["candidate"]: b["labels"] for b in j["board"]}
    assert lab["candB"][R8A] == "BLOCKED" and lab["candB"][G1D] == "INELIGIBLE" and lab["candC"][R8A] == "ERROR"
    assert lab["candA"][R8H] == "PREREQ_FAIL" and lab["candC"][G1D] == "NOT_RUN"
    assert j["selection"]["selected"] == "candA" and j["current"] is True
    assert any("nearest to pass: candD" in e for e in j["explanations"])
    after = CURRENT_PAGE.read_bytes() if CURRENT_PAGE.exists() else None
    assert before == after                       # the goal's current page is never touched by tests


def test_board_cli_requires_explicit_paths(tmp_path):
    with pytest.raises(SystemExit):
        BV.main(["--records", str(tmp_path / "r.json")])
    with pytest.raises(ValueError):
        BV.write_board(tmp_path / "r.json", None, tmp_path / "x.json")


def test_board_cli_writes_only_given_paths(world):
    tmp, runs, cards = world
    score(tmp, runs, cards)
    out = tmp / "cli"
    assert BV.main(["--records", str(tmp / "selection" / "records.json"), "--md", str(out / "p.md"), "--json",
                    str(out / "p.json"), "--log", str(out / "board.log")]) == 0
    assert sorted(p.name for p in out.iterdir()) == ["board.log", "p.json", "p.md"]
    assert json.loads((out / "board.log").read_text().splitlines()[-1])["event"] == "board"


def test_no_competent_headline(tmp_path):
    """NO_COMPETENT needs real gating FAILs for every candidate (fixer finding R3-1)."""
    rng = np.random.default_rng(7)
    cards = tmp_path / "declarations"
    for i in (R8A, R8H):
        common.write_json(cards / f"{i}.json", atoms_card(i))
    common.write_json(cards / f"{G1D}.json", cont_card())
    runs = tmp_path / "runs"
    make_atoms_cell(runs / R8A / "candD", 1.0, rng)                      # exact FAIL (hq)
    make_g1d_cell(runs / G1D / "candD", rng)
    make_atoms_cell(runs / R8A / "candE", 1.0, rng)                      # exact FAIL; gaussian1d not run
    r = score(tmp_path, runs, cards)
    assert {n: c["competent"] for n, c in r["candidates"].items()} == {"candD": False, "candE": False}
    assert r["selection"]["status"] == "NO_COMPETENT"
    md, js = tmp_path / "b.md", tmp_path / "b.json"
    BV.write_board(tmp_path / "selection" / "records.json", md, js)
    text = md.read_text()
    assert f"no competent native baseline on {PLACE} at seed 0" in text
    assert f"`{common.ID_H1}`: not run: no selection (H1 stays untouched)." in text
    assert "not run (not run" not in text                                 # R5-6: no doubled phrase


def test_undetermined_is_not_no_competent(world):
    """R3-1: with no competent candidate but undetermined ones (BLOCKED/ERROR/INCOMPLETE/INVALID) the board never
    states the numerical 'no competent native baseline' claim."""
    tmp, runs, cards = world
    import shutil
    shutil.rmtree(runs / R8A / "candA")
    r = score(tmp, runs, cards)
    sel = r["selection"]
    assert sel["status"] == "UNDETERMINED" and sel["selected"] is None and "candA" in sel["undetermined"]
    md, js = tmp / "b.md", tmp / "b.json"
    BV.write_board(tmp / "selection" / "records.json", md, js)
    text = md.read_text()
    assert f"no competent baseline determined on {PLACE} at seed 0" in text
    assert f"no competent native baseline on {PLACE} at seed 0" not in text


# ---------------------------------------------------------------- fixer regressions (step A review findings)
def test_h1_without_matching_selection_is_ineligible(world):
    """R3-2: H1 confirms the frozen selection only; an H1 cell for another candidate, or with no SELECTED outcome,
    is INELIGIBLE with no numbers and the board shows no confirmation verdict for it."""
    tmp, runs, cards = world
    common.write_json(cards / f"{common.ID_H1}.json", atoms_card(common.ID_H1))
    make_h1_layout_cell(runs / common.ID_H1 / "candD", np.random.default_rng(2))     # candA is selected
    r = score(tmp, runs, cards)
    assert r["selection"]["selected"] == "candA"
    h = next(c for c in r["cells"] if c["identity"] == common.ID_H1)
    assert h["status"] == "INELIGIBLE" and h["original_status"] == "COMPLETE" and "matching selection" in h["reason"]
    assert "verdict" not in h and "v1" not in h and r["candidates"]["candD"]["cells"][common.ID_H1] == "INELIGIBLE"
    md, js = tmp / "h.md", tmp / "h.json"
    BV.write_board(tmp / "selection" / "records.json", md, js)
    text = md.read_text()
    assert "candD: INELIGIBLE" in text and "confirmed at seed 0" not in text
    import shutil                                                    # no selection at all: candA's H1 too
    shutil.rmtree(runs / R8A / "candA")
    shutil.rmtree(runs / common.ID_H1 / "candD")
    make_h1_layout_cell(runs / common.ID_H1 / "candA", np.random.default_rng(3))
    r = score(tmp, runs, cards)
    h = next(c for c in r["cells"] if c["identity"] == common.ID_H1)
    assert r["selection"]["status"] != "SELECTED" and h["status"] == "INELIGIBLE" and "verdict" not in h


@pytest.mark.parametrize("change,status,needle", [
    ("no_receipt", "INVALID", "no recorded, present host receipt"),        # v4: gap 4 refuses first
    ("prefix", "INCOMPLETE", "default protocol not complete"),
    ("no_steps", "INVALID", "lacks metric_evaluation_steps"),
    ("23_checks", "INVALID", "are not 24 increasing checks"),
    ("wrong_endpoint", "INVALID", "ending at update 1200"),
    ("updates", "INVALID", "protocol.updates"),
    ("receipt_error", "INVALID", "host receipt status"),
])
def test_complete_cell_needs_receipt_and_full_protocol(world, change, status, needle):
    """R3-7: a COMPLETE cell is scored only with its receipt and a verified 24-check, 1200-update protocol."""
    tmp, runs, cards = world
    d = runs / R8A / "candA"
    if change == "no_receipt":
        (d / "host" / "receipt.json").unlink()
        cell = json.loads((d / "cell.json").read_text())
        cell["host"] = None
        common.write_json(d / "cell.json", cell)
    else:
        def mutate(r):
            pr = r["protocol"]
            if change == "prefix":
                r["default_protocol_complete"] = None
            elif change == "no_steps":
                del pr["metric_evaluation_steps"]
            elif change == "23_checks":
                pr["metric_evaluation_steps"] = STEPS[:-1]
            elif change == "wrong_endpoint":
                pr["metric_evaluation_steps"] = STEPS[:-1] + [1250]
            elif change == "updates":
                pr["updates"] = 1250
            else:
                r["status"] = "ERROR"
        rewrite_receipt(d, mutate)
    c = next(c for c in score(tmp, runs, cards)["cells"] if c["identity"] == R8A and c["candidate"] == "candA")
    assert c["status"] == status and needle in c["reason"] and "verdict" not in c, c


@pytest.mark.parametrize("forge,needle", [
    (lambda t: t.update(status="BLOCKED", blocked_reason="DV12/latent perturbation active"), "tap status 'BLOCKED'"),
    (lambda t: t.update(status="ERROR", error="RuntimeError: x"), "tap status 'ERROR'"),
    (lambda t: t.update(status="RECORDING"), "tap status 'RECORDING'"),
    (lambda t: t["checks"][7]["pins"].update(recipe_continuous_policy="dv12"), "DV12/latent perturbation active"),
    (lambda t: t["checks"][3]["pins"].pop("serve_call"), "recorded pin missing: serve_call"),
    (lambda t: t["checks"][3]["pins"].update(served_source="averaged"), "served_source"),
    (lambda t: t["checks"][9].update(membership_max_ratio=1.5), "membership_max_ratio"),
    (lambda t: t["checks"][9].pop("membership_max_ratio"), "membership_max_ratio"),
    (lambda t: t.update(schema="something-else"), "unknown exact-tap schema"),
])
def test_forged_complete_cell_beside_an_unverified_tap_is_invalid(world, forge, needle):
    """R4-7: score_cells re-verifies the tap record (CLOSED, pins, membership); the runner's COMPLETE is not enough."""
    tmp, runs, cards = world
    rewrite_tap(runs / R8A / "candA", forge)
    c = next(c for c in score(tmp, runs, cards)["cells"] if c["identity"] == R8A and c["candidate"] == "candA")
    assert c["status"] == "INVALID" and "exact tap not verified" in c["reason"] and needle in c["reason"], c
    assert "verdict" not in c and "v1" not in c


def test_provenance_mismatches_are_invalid(world):
    """R5-5: directory identity / recipe must match what the cell records; the hold card must be the acquire card."""
    tmp, runs, cards = world
    cell = json.loads((runs / R8A / "candA" / "cell.json").read_text())
    common.write_json(runs / R8A / "candA" / "cell.json", dict(cell, identity=G1D))
    rewrite_receipt(runs / R8A / "candD", lambda r: r["recipe"].update(name="candA"))
    cell = json.loads((runs / R8H / "candA" / "cell.json").read_text())
    common.write_json(runs / R8H / "candA" / "cell.json", dict(cell, card={"file_sha256": "0" * 64}))
    cell = json.loads((runs / R8A / "candB" / "cell.json").read_text())
    common.write_json(runs / R8A / "candB" / "cell.json", dict(cell, recipe_requested="candZ"))
    by = {(c["identity"], c["candidate"]): c for c in score(tmp, runs, cards)["cells"]}
    assert by[R8A, "candA"]["status"] == "INVALID" and "directory identity" in by[R8A, "candA"]["reason"]
    assert by[R8A, "candD"]["status"] == "INVALID" and "receipt.recipe.name" in by[R8A, "candD"]["reason"]
    assert by[R8H, "candA"]["status"] == "INVALID" and "acquire card" in by[R8H, "candA"]["reason"]
    assert by[R8A, "candB"]["status"] == "INVALID" and "candZ" in by[R8A, "candB"]["reason"]


def test_stepA_plumbing_dirs_are_never_ingested(world):
    """R4-5: runs/_stepA_* (prefix plumbing receipts with host sampled outcomes) are listed as ignored, never scored."""
    tmp, runs, cards = world
    make_atoms_cell(runs / "_stepA_controls" / "c-x" / "candQ", .3, np.random.default_rng(9))
    make_atoms_cell(runs / "_stepA_prefix" / R8A / "candQ", .3, np.random.default_rng(9))
    r = score(tmp, runs, cards)
    assert "_stepA_controls" in r["ignored_run_dirs"] and "_stepA_prefix" in r["ignored_run_dirs"]
    assert "candQ" not in {c["candidate"] for c in r["cells"]} and "candQ" not in r["candidates"]
    md, js = tmp / "s.md", tmp / "s.json"
    BV.write_board(tmp / "selection" / "records.json", md, js)
    assert "candQ" not in md.read_text()


def test_robust_lcb_fail_is_not_attributed_to_a_gate():
    """R3-8: a gaussian1d FAIL whose observed sustained check PASSES failed on the robust-pass LCB, not its gate."""
    def g(name, observed, v1):
        return dict(identity=G1D, candidate=name, status="COMPLETE", verdict="FAIL", kind="sampled",
                    observed_verdict=observed, v1=[0.0, v1], binding_gate="cdf_ks<=", U=[[0.0, .1], [0.0, v1]],
                    robust=dict(successes=80, trials=100, lower=.71))
    r = dict(cells=[g("lcbonly", "PASS", .7), g("gatefail", "FAIL", 1.4)],
             selection=dict(headline="h", h1="not run: no selection (H1 stays untouched)"))
    ex = " ".join(BV.explanations(r))
    assert f"{BV.ROBUST_CAUSE} (1)" in ex and "cdf_ks<= (1)" in ex
    assert "nearest to pass: lcbonly (observed sustained PASS" in ex and "LCB 0.710" in ex
    assert "cause robust-pass LCB" in BV.cell_g1(r["cells"][0]) and "binding cdf_ks<=" in BV.cell_g1(r["cells"][1])


# ---------------------------------------------------------------- amendment B-0 (DIVERGED)
REFUSAL = "API execution or metric error: ValueError: the vector gate needs nonempty, finite row-major points"
TAP_STOP = "API execution or metric error: ServedOutputDiverged: non-finite served table at update 600"
H1 = common.ID_H1


def diverged_receipt(step, head=REFUSAL, updates=1200):
    return {"status": "ERROR", "default_protocol_complete": False, "completed_updates": step, "verdict": "ERROR",
            "protocol": {"metric_evaluation_steps": STEPS, "evaluation_steps": STEPS, "default_updates": 1200,
                         "updates": updates},
            "recipe": {"serve_average": 0, "prior_kind": "particles"}, "seed": 0,
            "case": {"id": CASE, "sampling": "Live public GANTrainer.sample(output_noise=False)"},
            "runtime": {"device": "cpu"},
            "observations": [{"step": s} for s in STEPS if s < step], "failed_bounds": [head]}


def _nan_table(rng, dim=2):
    t = (.3 * rng.standard_normal((256, dim))).astype(np.float32)
    t[5:9] = np.nan
    return t


def make_diverged_atoms_cell(d, step, rng, stopped_by="host", updates=1200, layout="tap", **extra):
    """A runner DIVERGED cell (run_exact_vector layout, or the run_h1 layout with layout='h1')."""
    d.mkdir(parents=True, exist_ok=True)
    stopped_by = "tap" if layout == "h1" else stopped_by          # the H1 host stops the run itself
    tables = {f"step{s}": (.3 * rng.standard_normal((256, 2))).astype(np.float32) for s in STEPS if s < step}
    tables[f"step{step}"] = _nan_table(rng)
    np.savez(d / "exact-tables.npz", **tables)
    pins = h1_pins() if layout == "h1" else tap_pins()
    chk = [dict(step=s, table_key=f"step{s}", table_sha256=common.table_sha256(tables[f"step{s}"]),
                served_source="fast", pins=pins, membership_max_dev=0.0, membership_max_ratio=.01, nonfinite=False)
           for s in STEPS if s < step]
    chk.append(dict(step=step, table_key=f"step{step}", table_sha256=common.table_sha256(tables[f"step{step}"]),
                    served_source="fast", pins=pins, nonfinite=True, nonfinite_entries=8, membership_max_dev=None,
                    membership_max_ratio=None, membership_reason=served_pins.NONFINITE_MEMBERSHIP_REASON,
                    stopped_by=stopped_by))
    head = REFUSAL if stopped_by == "host" else TAP_STOP
    if layout == "h1":
        common.write_json(d / "exact-tap.json", dict(schema=served_pins.H1_SCHEMA, status="ERROR", diverged_step=step,
                                                     records=chk, master_commit="03ab6ad13"))
        rs = common.write_json(d / "host" / "receipt.json", diverged_receipt(step, TAP_STOP, updates))
        tap = {n: common.sha256_file(d / n) for n in ("exact-tap.json", "exact-tables.npz")}
        common.write_json(d / "cell.json", dict(identity=H1, status="DIVERGED", verdict="FAIL", cohort="atoms",
                                                diverged_step=step, recipe_name=d.name, receipt="host/receipt.json",
                                                receipt_sha256=rs, tap_files_sha256=tap, **{**v4f(), **extra}))
        return
    common.write_json(d / "exact-tap.json", dict(schema=served_pins.TAP_SCHEMA, status="CLOSED", blocked_reason=None,
                                                 error=None, diverged_step=step, checks=chk, tap_source_sha256="x",
                                                 master_commit="03ab6ad13"))
    rs = common.write_json(d / "host" / "receipt.json", diverged_receipt(step, head, updates))
    write_cell(d, "DIVERGED", f"non-finite served table at update {step} (exact validity FAIL)",
               host=dict(receipt="host/receipt.json", receipt_sha256=rs), prefix=updates < 1200,
               diverged=dict(step=step, stopped_by=stopped_by),
               tap=dict(exact_tap_json="exact-tap.json", exact_tap_json_sha256=common.sha256_file(d / "exact-tap.json"),
                        exact_tables_npz="exact-tables.npz",
                        exact_tables_npz_sha256=common.sha256_file(d / "exact-tables.npz")), **extra)


def make_diverged_g1d_cell(d, step, rng):
    d.mkdir(parents=True, exist_ok=True)
    draws = {s: (-1 + .3 * rng.standard_normal((4096, 1))).astype(np.float32) for s in STEPS if s < step}
    bad = (-1 + .3 * rng.standard_normal((4096, 1))).astype(np.float32)
    bad[::7] = np.nan
    draws[step] = bad
    np.savez(d / "raw-draws.npz", **{f"step{s}_view0_samples": x for s, x in draws.items()})
    checks = [dict(step=s, key=f"step{s}_view0_samples", n=4096, rows=4096, draws_sha256=common.table_sha256(x),
                   nonfinite=bool(s == step), **({"reproduced": True} if s == step else {}))
              for s, x in draws.items()]
    common.write_json(d / "raw-draws.json", dict(checks=checks, error=None, diverged_step=step))
    rs = common.write_json(d / "host" / "receipt.json", diverged_receipt(step))
    kind = {"prior_class": "synthetic.SyntheticPrior", "dv12": False, "served_source": "fast"}
    write_cell(d, "DIVERGED", "non-finite served draws", host=dict(receipt="host/receipt.json", receipt_sha256=rs),
               raw_draws=dict(file="raw-draws.npz", sha256=common.sha256_file(d / "raw-draws.npz"),
                              meta="raw-draws.json", meta_sha256=common.sha256_file(d / "raw-draws.json")),
               served_law=dict(first=kind, last=kind, constant=True), diverged=dict(step=step, stopped_by="host"),
               prefix=False)


def _entry(card):
    return {"card": card, "path": "(synthetic)", "sha256": None}


def _score_one(identity, d, card=None, acquire_sha=None):
    card = card or (cont_card() if identity == G1D else atoms_card(identity))
    spec = dict(SYN_LAW, source="card") if identity == G1D else None
    return S.score_cell(identity, d.name, d, _entry(card), fake_score_table, spec, acquire_card_sha256=acquire_sha,
                        bound_code={"v4/run/run_h1.py": RUNNER})


def test_diverged_is_a_numerical_outcome():
    assert "DIVERGED" in common.OUTCOMES and "DIVERGED" not in S.NON_NUMERIC


def test_served_pins_diverged_exemption_unit(tmp_path):
    d = tmp_path / R8A / "candX"
    make_diverged_atoms_cell(d, 600, np.random.default_rng(2))
    doc = json.loads((d / "exact-tap.json").read_text())
    assert served_pins.tap_document_failures(doc, 256, diverged=True) == []
    plain = served_pins.tap_document_failures(doc, 256)
    assert any("non-finite" in p for p in plain) and any("diverged_step" in p for p in plain)
    for label, mutate in (("membership measured", lambda c: c[-1].update(membership_max_ratio=.5)),
                          ("reason missing", lambda c: c[-1].pop("membership_reason")),
                          ("not marked nonfinite", lambda c: c[-1].update(nonfinite=False)),
                          ("pin fails", lambda c: c[-1]["pins"].update(prior_code_law="grid")),
                          ("earlier nonfinite", lambda c: c[3].update(nonfinite=True)),
                          ("earlier pin fails", lambda c: c[3]["pins"].update(recipe_prior_kind="mog"))):
        bad = json.loads(json.dumps(doc))
        mutate(bad["checks"])
        assert served_pins.tap_document_failures(bad, 256, diverged=True), label
    for label, edit in (("RECORDING", dict(status="RECORDING")), ("BLOCKED", dict(status="BLOCKED")),
                        ("error", dict(error="x")), ("step mismatch", dict(diverged_step=650)),
                        ("no step", dict(diverged_step=None))):
        assert served_pins.tap_document_failures({**doc, **edit}, 256, diverged=True), label


@pytest.fixture()
def diverged_world(world):
    tmp, runs, cards = world
    rng = np.random.default_rng(7)
    make_diverged_atoms_cell(runs / R8A / "candX", 600, rng)                # DIVERGED on the gating acquire id
    make_g1d_cell(runs / G1D / "candX", rng)
    return tmp, runs, cards


def test_diverged_cell_is_a_verified_numerical_fail(diverged_world):
    tmp, runs, cards = diverged_world
    r = score(tmp, runs, cards)
    by = {(c["identity"], c["candidate"]): c for c in r["cells"]}
    c = by[R8A, "candX"]
    assert c["status"] == "DIVERGED" and c["verdict"] == "FAIL" and c["fail_kind"] == "diverged_nonfinite"
    assert c["diverged_step"] == 600 and c["kind"] == "exact" and c["stopped_by"] == "host"
    assert c["validity"]["valid"] is False and c["checks_before"] == 12 and c["shas_verified"] == 3
    for absent in ("v1", "U", "binding_gate", "terminal_passes", "e", "checks"):
        assert absent not in c, absent
    cand = r["candidates"]["candX"]
    assert cand["competent"] is False
    assert cand["competent_reason"] == "DIVERGED (non-finite served output) on api-ring8-acquire-exact at update 600"
    assert r["pareto"]["ineligible"]["candX"].startswith("DIVERGED (non-finite served output; numerical FAIL, no U)")
    assert r["selection"]["selected"] == "candA"          # select() unchanged otherwise


def test_all_failed_or_diverged_field_is_no_competent_not_undetermined(tmp_path):
    rng = np.random.default_rng(3)
    cards = tmp_path / "declarations"
    for i in (R8A, R8H):
        common.write_json(cards / f"{i}.json", atoms_card(i))
    common.write_json(cards / f"{G1D}.json", cont_card())
    runs = tmp_path / "runs"
    make_diverged_atoms_cell(runs / R8A / "candX", 600, rng)
    make_g1d_cell(runs / G1D / "candX", rng)
    make_atoms_cell(runs / R8A / "candD", 1.0, rng)                      # COMPLETE FAIL (hq)
    make_g1d_cell(runs / G1D / "candD", rng)
    r = score(tmp_path, runs, cards)
    assert r["selection"]["status"] == "NO_COMPETENT", r["selection"]
    # The defect B-0 fixes: the same divergence recorded as a plain ERROR left the field UNDETERMINED.
    write_cell(runs / R8A / "candX", "ERROR", "API execution or metric error: ValueError: ...finite row-major points")
    assert score(tmp_path, runs, cards)["selection"]["status"] == "UNDETERMINED"


def _reseal_tables(d, edit):
    z = dict(np.load(d / "exact-tables.npz"))
    edit(z)
    np.savez(d / "exact-tables.npz", **z)
    cell = json.loads((d / "cell.json").read_text())
    key = "tap" if "tap" in cell else "tap_files_sha256"
    if key == "tap":
        cell["tap"]["exact_tables_npz_sha256"] = common.sha256_file(d / "exact-tables.npz")
    else:
        cell[key]["exact-tables.npz"] = common.sha256_file(d / "exact-tables.npz")
    common.write_json(d / "cell.json", cell)


def _finite_at_600(d):
    """Forger: replace the table at 600 by a finite one and re-bind every recorded sha."""
    fin = np.zeros((256, 2), np.float32)
    _reseal_tables(d, lambda z: z.update(step600=fin))
    rewrite_tap(d, lambda doc: doc["checks"][-1].update(table_sha256=common.table_sha256(fin)))


TAMPERS = {
    "table edited, sha not re-bound": lambda d: np.savez(d / "exact-tables.npz",
                                                         **dict(np.load(d / "exact-tables.npz"), extra=np.zeros(1))),
    "finite table at S (all shas re-bound)": _finite_at_600,
    "last-check pin forged": lambda d: rewrite_tap(d, lambda doc: doc["checks"][-1]["pins"].update(prior_code_law="grid")),
    "membership recorded": lambda d: rewrite_tap(d, lambda doc: doc["checks"][-1].update(membership_max_ratio=.1)),
    "doc diverged_step": lambda d: rewrite_tap(d, lambda doc: doc.update(diverged_step=550)),
    "tap error": lambda d: rewrite_tap(d, lambda doc: doc.update(status="ERROR", error="RuntimeError: x")),
    "receipt COMPLETE": lambda d: rewrite_receipt(d, lambda r: r.update(status="COMPLETE")),
    "completed != S": lambda d: rewrite_receipt(d, lambda r: r.update(completed_updates=650)),
    "check missing from receipt": lambda d: rewrite_receipt(d, lambda r: r["observations"].pop(3)),
    "head not the host refusal": lambda d: rewrite_receipt(d, lambda r: r.update(failed_bounds=["RuntimeError: x"])),
    "S not a protocol check": lambda d: rewrite_receipt(d, lambda r: r["protocol"].update(
        evaluation_steps=[s for s in STEPS if s != 600])),
    "recipe name": lambda d: rewrite_receipt(d, lambda r: r["recipe"].update(name="other_recipe")),
    "cell identity": lambda d: common.write_json(d / "cell.json", dict(json.loads((d / "cell.json").read_text()),
                                                                       identity=R8H)),
}


@pytest.mark.parametrize("label", sorted(TAMPERS))
def test_diverged_reverification_failure_is_invalid(tmp_path, label):
    d = tmp_path / R8A / "candX"
    make_diverged_atoms_cell(d, 600, np.random.default_rng(4))
    assert _score_one(R8A, d)["status"] == "DIVERGED"                    # positive control
    TAMPERS[label](d)
    out = _score_one(R8A, d)
    assert out["status"] == "INVALID" and "verdict" not in out and "diverged_step" not in out, (label, out)


def test_diverged_prefix_and_unadmitted_card_are_not_scored(tmp_path):
    d = tmp_path / R8A / "prefix"
    make_diverged_atoms_cell(d, 600, np.random.default_rng(5), updates=700)
    out = _score_one(R8A, d)
    assert out["status"] == "INCOMPLETE" and "prefix" in out["reason"] and "verdict" not in out
    d2 = tmp_path / R8A / "candX"
    make_diverged_atoms_cell(d2, 600, np.random.default_rng(5))
    card = atoms_card(R8A)
    card["thresholds"] = None
    assert _score_one(R8A, d2, card)["status"] == "NOT_MEASURED"


def test_diverged_tap_stop_and_hold_card(tmp_path):
    d = tmp_path / R8A / "tapstop"
    make_diverged_atoms_cell(d, 600, np.random.default_rng(6), stopped_by="tap")
    assert _score_one(R8A, d)["stopped_by"] == "tap"
    h = tmp_path / R8H / "candX"
    make_diverged_atoms_cell(h, 600, np.random.default_rng(6), card={"file_sha256": "a" * 64})
    assert _score_one(R8H, h, acquire_sha="a" * 64)["status"] == "DIVERGED"
    assert _score_one(R8H, h, acquire_sha="b" * 64)["status"] == "INVALID"


def test_g1d_diverged_cell(tmp_path):
    d = tmp_path / G1D / "candX"
    make_diverged_g1d_cell(d, 600, np.random.default_rng(8))
    out = _score_one(G1D, d)
    assert out["status"] == "DIVERGED" and out["verdict"] == "FAIL" and out["kind"] == "sampled"
    assert out["validity"]["finite_fraction"] < 1 and "U" not in out and "v1" not in out
    fin = np.zeros((4096, 1), np.float32)
    z = dict(np.load(d / "raw-draws.npz"))
    z["step600_view0_samples"] = fin
    np.savez(d / "raw-draws.npz", **z)
    meta = json.loads((d / "raw-draws.json").read_text())
    meta["checks"][-1]["draws_sha256"] = common.table_sha256(fin)
    common.write_json(d / "raw-draws.json", meta)
    cell = json.loads((d / "cell.json").read_text())
    cell["raw_draws"].update(sha256=common.sha256_file(d / "raw-draws.npz"),
                             meta_sha256=common.sha256_file(d / "raw-draws.json"))
    common.write_json(d / "cell.json", cell)
    bad = _score_one(G1D, d)
    assert bad["status"] == "INVALID" and "finite" in bad["reason"]
    d2 = tmp_path / G1D / "candY"
    make_diverged_g1d_cell(d2, 600, np.random.default_rng(8))
    rewrite_receipt(d2, lambda r: r.update(failed_bounds=["API execution or metric error: RuntimeError: x"]))
    assert _score_one(G1D, d2)["status"] == "INVALID"


def test_diverged_board_text_and_h1_confirmation(diverged_world):
    tmp, runs, cards = diverged_world
    common.write_json(cards / f"{H1}.json", atoms_card(H1))
    make_diverged_atoms_cell(runs / H1 / "candA", 600, np.random.default_rng(9), layout="h1")
    make_diverged_atoms_cell(runs / R8H / "candX", 600, np.random.default_rng(9),
                             card={"file_sha256": common.sha256_file(cards / f"{R8A}.json")})
    bind_h1_selection(tmp, runs, cards, "candA")                       # v4 gap 5: H1 records the selection digest
    r = score(tmp, runs, cards)
    by = {(c["identity"], c["candidate"]): c for c in r["cells"]}
    assert by[H1, "candA"]["status"] == "DIVERGED" and by[H1, "candA"]["verdict"] == "FAIL", by[H1, "candA"]
    md, js = tmp / "out" / "leaderboard.md", tmp / "out" / "leaderboard.json"
    BV.write_board(tmp / "selection" / "records.json", md, js)
    text = md.read_text()
    row = next(line for line in text.splitlines() if line.startswith("| candX"))
    assert row.split(" | ")[2] == "FAIL (diverged @600)" and "stability FAIL (diverged @600)" in row
    assert "- candA: not confirmed at seed 0 (diverged)" in text
    j = json.loads(js.read_text())
    assert {b["candidate"]: b["labels"] for b in j["board"]}["candX"][R8A] == "FAIL (diverged @600)"
    r8a_line = next(e for e in j["explanations"] if e.startswith(R8A))
    assert "diverged (non-finite served output) (1)" in r8a_line and "candX @600" in r8a_line
    assert "DIVERGED" not in r8a_line.split("not numerical (never FAIL): ")[1]     # counted as a FAIL, not here
    assert "nearest to pass: candD" in r8a_line                         # a DIVERGED cell has no v1
    # Without a matching selection the H1 cell is INELIGIBLE (unchanged rule), keeping its original status.
    rewrite_receipt(runs / R8A / "candA", lambda x: x.update(status="ERROR"))
    write_cell(runs / R8A / "candA", "ERROR", "x")
    h = next(c for c in score(tmp, runs, cards)["cells"] if c["identity"] == H1)
    assert h["status"] == "INELIGIBLE" and h["original_status"] == "DIVERGED"


# ---------------------------------------------------------------- fixer (B-0): in-update stop
STEP_ERROR = "ValueError: nonfinite direction_blend protected gradient"
STEP_HEAD = served_pins.RECEIPT_ERROR_PREFIX + STEP_ERROR


def make_in_update_atoms_cell(d, step, rng, layout="tap", **extra):
    """A runner DIVERGED cell whose LAST record is an in-update stop at completed update ``step`` (the host's step()
    raised inside update step+1; post-failure read non-finite): stopped_by 'step', table key stop{step}. ``step`` may
    or may not be a protocol check; every protocol check <= step is observed and recorded first."""
    d.mkdir(parents=True, exist_ok=True)
    before = [s for s in STEPS if s <= step]
    tables = {f"step{s}": (.3 * rng.standard_normal((256, 2))).astype(np.float32) for s in before}
    tables[f"stop{step}"] = _nan_table(rng)
    np.savez(d / "exact-tables.npz", **tables)
    pins = h1_pins() if layout == "h1" else tap_pins()
    chk = [dict(step=s, table_key=f"step{s}", table_sha256=common.table_sha256(tables[f"step{s}"]),
                served_source="fast", pins=pins, membership_max_dev=0.0, membership_max_ratio=.01, nonfinite=False)
           for s in before]
    chk.append(dict(step=step, table_key=f"stop{step}", table_sha256=common.table_sha256(tables[f"stop{step}"]),
                    served_source="fast", pins=pins, nonfinite=True, nonfinite_entries=8, membership_max_dev=None,
                    membership_max_ratio=None, membership_reason=served_pins.NONFINITE_MEMBERSHIP_REASON,
                    stopped_by="step", host_error=STEP_ERROR, protocol_check=False, stopped_in_update=step + 1))
    receipt = diverged_receipt(step, STEP_HEAD)
    receipt["observations"] = [{"step": s} for s in before]
    if layout == "h1":
        common.write_json(d / "exact-tap.json", dict(schema=served_pins.H1_SCHEMA, status="ERROR", diverged_step=step,
                                                     records=chk, master_commit="03ab6ad13"))
        rs = common.write_json(d / "host" / "receipt.json", receipt)
        tap = {n: common.sha256_file(d / n) for n in ("exact-tap.json", "exact-tables.npz")}
        common.write_json(d / "cell.json", dict(identity=H1, status="DIVERGED", verdict="FAIL", cohort="atoms",
                                                diverged_step=step, recipe_name=d.name, receipt="host/receipt.json",
                                                receipt_sha256=rs, tap_files_sha256=tap, **{**v4f(), **extra}))
        return
    common.write_json(d / "exact-tap.json", dict(schema=served_pins.TAP_SCHEMA, status="CLOSED", blocked_reason=None,
                                                 error=None, diverged_step=step, checks=chk, tap_source_sha256="x",
                                                 master_commit="03ab6ad13"))
    rs = common.write_json(d / "host" / "receipt.json", receipt)
    write_cell(d, "DIVERGED", f"non-finite served table at update {step} (exact validity FAIL)",
               host=dict(receipt="host/receipt.json", receipt_sha256=rs), prefix=False,
               diverged=dict(step=step, stopped_by="step"),
               tap=dict(exact_tap_json="exact-tap.json", exact_tap_json_sha256=common.sha256_file(d / "exact-tap.json"),
                        exact_tables_npz="exact-tables.npz",
                        exact_tables_npz_sha256=common.sha256_file(d / "exact-tables.npz")), **extra)


def make_in_update_g1d_cell(d, step, rng):
    d.mkdir(parents=True, exist_ok=True)
    before = [s for s in STEPS if s <= step]
    draws = {f"step{s}_view0_samples": (-1 + .3 * rng.standard_normal((4096, 1))).astype(np.float32) for s in before}
    bad = (-1 + .3 * rng.standard_normal((4096, 1))).astype(np.float32)
    bad[::7] = np.nan
    draws[f"stop{step}_view0_samples"] = bad
    np.savez(d / "raw-draws.npz", **draws)
    checks = [dict(step=s, key=f"step{s}_view0_samples", n=4096, rows=4096, nonfinite=False,
                   draws_sha256=common.table_sha256(draws[f"step{s}_view0_samples"])) for s in before]
    checks.append(dict(step=step, key=f"stop{step}_view0_samples", n=4096, rows=4096, nonfinite=True, reproduced=True,
                       draws_sha256=common.table_sha256(bad), stopped_by="step", host_error=STEP_ERROR,
                       protocol_check=False, stopped_in_update=step + 1))
    common.write_json(d / "raw-draws.json", dict(checks=checks, error=None, diverged_step=step))
    receipt = diverged_receipt(step, STEP_HEAD)
    receipt["observations"] = [{"step": s} for s in before]
    rs = common.write_json(d / "host" / "receipt.json", receipt)
    kind = {"prior_class": "synthetic.SyntheticPrior", "dv12": False, "served_source": "fast"}
    write_cell(d, "DIVERGED", "non-finite served draws", host=dict(receipt="host/receipt.json", receipt_sha256=rs),
               raw_draws=dict(file="raw-draws.npz", sha256=common.sha256_file(d / "raw-draws.npz"),
                              meta="raw-draws.json", meta_sha256=common.sha256_file(d / "raw-draws.json")),
               served_law=dict(first=kind, last=kind, constant=True), diverged=dict(step=step, stopped_by="step"),
               prefix=False)


@pytest.mark.parametrize("step", [610, 600])          # a non-check update, and a check update (stop after its check)
def test_in_update_stop_is_a_verified_numerical_fail(tmp_path, step):
    d = tmp_path / R8A / "candS"
    make_in_update_atoms_cell(d, step, np.random.default_rng(11))
    doc = json.loads((d / "exact-tap.json").read_text())
    assert served_pins.tap_document_failures(doc, 256, diverged=True) == []
    assert served_pins.tap_document_failures(doc, 256)                       # never a scored COMPLETE tap
    c = _score_one(R8A, d)
    assert c["status"] == "DIVERGED" and c["verdict"] == "FAIL" and c["fail_kind"] == "diverged_nonfinite", c
    assert c["diverged_step"] == step and c["stop_kind"] == "in_update" and c["stopped_in_update"] == step + 1
    assert c["stopped_by"] == "step" and c["validity"]["valid"] is False
    assert c["checks_before"] == len([s for s in STEPS if s <= step])
    for absent in ("v1", "U", "binding_gate", "checks"):
        assert absent not in c, absent
    assert BV.label(c) == f"FAIL (diverged @{step}, stopped in update {step + 1})"
    assert BV.cell_hold(c) == f"stability FAIL (diverged @{step}, stopped in update {step + 1})"
    import rank_v3
    assert rank_v3.competent(c, {"status": "COMPLETE", "verdict": "PASS"}) == (
        False, f"DIVERGED (non-finite served output) on {R8A} at update {step}")


def _bump_record(field, value):
    return lambda d: rewrite_tap(d, lambda doc: doc["checks"][-1].update({field: value}))


IN_UPDATE_TAMPERS = {
    "head is another exception": lambda d: rewrite_receipt(d, lambda r: r.update(
        failed_bounds=[served_pins.RECEIPT_ERROR_PREFIX + "RuntimeError: x"])),
    "head is the host refusal": lambda d: rewrite_receipt(d, lambda r: r.update(failed_bounds=[REFUSAL])),
    "recorded exception missing": lambda d: rewrite_tap(d, lambda doc: doc["checks"][-1].pop("host_error")),
    "table key of a check": _bump_record("table_key", "step610"),
    "marked a protocol check": _bump_record("protocol_check", True),
    "stopped_in_update wrong": _bump_record("stopped_in_update", 610),
    "check before S unobserved": lambda d: rewrite_receipt(d, lambda r: r["observations"].pop()),
    "stopped_by unknown": _bump_record("stopped_by", "guard"),
    "membership recorded": _bump_record("membership_max_ratio", .1),
}


@pytest.mark.parametrize("label", sorted(IN_UPDATE_TAMPERS))
def test_in_update_stop_reverification_failure_is_invalid(tmp_path, label):
    d = tmp_path / R8A / "candS"
    make_in_update_atoms_cell(d, 610, np.random.default_rng(12))
    assert _score_one(R8A, d)["status"] == "DIVERGED"                    # positive control
    IN_UPDATE_TAMPERS[label](d)
    out = _score_one(R8A, d)
    assert out["status"] == "INVALID" and "verdict" not in out and "diverged_step" not in out, (label, out)


def test_in_update_stop_h1_layout_and_g1d(tmp_path):
    h = tmp_path / H1 / "candS"
    make_in_update_atoms_cell(h, 610, np.random.default_rng(13), layout="h1")
    out = _score_one(H1, h)
    assert out["status"] == "DIVERGED" and out["stop_kind"] == "in_update", out
    g = tmp_path / G1D / "candS"
    make_in_update_g1d_cell(g, 610, np.random.default_rng(14))
    out = _score_one(G1D, g)
    assert out["status"] == "DIVERGED" and out["stop_kind"] == "in_update" and out["kind"] == "sampled", out
    assert out["validity"]["finite_fraction"] < 1
    g2 = tmp_path / G1D / "candT"
    make_in_update_g1d_cell(g2, 610, np.random.default_rng(14))
    rewrite_receipt(g2, lambda r: r.update(failed_bounds=[REFUSAL]))   # a refusal head is not this stop
    assert _score_one(G1D, g2)["status"] == "INVALID"


def test_check_stop_head_must_equal_the_recorded_host_refusal(tmp_path):
    """Fixer finding (runner/scorer one rule): a check stop recording its host error needs exactly that head."""
    d = tmp_path / R8A / "candX"
    make_diverged_atoms_cell(d, 600, np.random.default_rng(15))
    rewrite_tap(d, lambda doc: doc["checks"][-1].update(host_error=REFUSAL[len(served_pins.RECEIPT_ERROR_PREFIX):]))
    assert _score_one(R8A, d)["status"] == "DIVERGED"
    rewrite_tap(d, lambda doc: doc["checks"][-1].update(host_error="ValueError: something else; " +
                                                         served_pins.MASTER_NONFINITE_REFUSAL))
    assert _score_one(R8A, d)["status"] == "INVALID"


# ---------------------------------------------------------------- amendment B-1: INELIGIBLE candidates
DV12 = dict(recipe_continuous_policy="dv12", policy_controller="particlegan.continuous.DataDriftController",
            recipe_serve_average=4.0)
ROUTED = dict(recipe_row_policy="routed_paired", policy_routed_control="particlegan.routed_rows.RoutedRowControl")
MEMBERSHIP = "served draw not a table row: 3/4096 draws, max_dev=0.12"
DV12_SHORT = "DV12/latent perturbation (continuous_policy='dv12')"


def make_blocked_cell(d, pin_edit=None, failures=None, checks=None):
    """A BLOCKED ring8 cell in the ExactTap/runner layout (blocked at the first check; synthetic pins). ``failures``
    defaults to served_pins.tap_pin_failures of the pins (what the live tap records)."""
    d.mkdir(parents=True, exist_ok=True)
    pins = dict(tap_pins(), **(pin_edit or {}))
    failures = served_pins.tap_pin_failures(pins, 256) if failures is None else failures
    classes = [list(c) for c in served_pins.classify_pin_failures(failures)]
    recipe = {"name": d.name, "continuous_policy": pins["recipe_continuous_policy"],
              "row_policy": pins["recipe_row_policy"], "prior_kind": pins["recipe_prior_kind"],
              "serve_average": pins["recipe_serve_average"]}
    reason = "; ".join(failures)
    tap_sha = common.write_json(d / "exact-tap.json", dict(
        schema=served_pins.TAP_SCHEMA, identity=d.parent.name, case="api-ring8-acquire", rows=256, dim=2,
        recipe=recipe, status="BLOCKED", blocked_reason=reason, blocked_pins=pins, blocked_failures=failures,
        blocked_pin_classes=classes, error=None, tables_file=None, tables_sha256=None, diverged_step=None,
        checks=checks or []))
    rs = common.write_json(d / "host" / "receipt.json", {
        "status": "ERROR", "completed_updates": 0, "default_protocol_complete": False, "recipe": recipe,
        "failed_bounds": [f"API execution or metric error: TapPinError: {reason}"]})
    common.write_json(d / "cell.json", dict(
        identity=d.parent.name, status="BLOCKED", reason=f"tap pin: {reason}", recipe_requested=d.name, recipe=recipe,
        prefix=False, completed_updates=0, host=dict(receipt="host/receipt.json", receipt_sha256=rs),
        tap=dict(exact_tap_json="exact-tap.json", exact_tap_json_sha256=tap_sha, exact_tables_npz=None,
                 exact_tables_npz_sha256=None, status="BLOCKED", checks=[]),
        blocked_failures=failures, blocked_failures_source="exact tap", blocked_pin_classes=classes, **v4f()))
    return d


def test_pin_failure_classes_unit():
    """Every config-class pin of both rule sets classifies 'config' with its category; serve call / weights / rows /
    served state / served-source formula / missing pins / membership / shape / unknown mechanism / anything
    unrecognised (including a joined list) classify 'runtime'."""
    tap_cfg = {"prior_class": dict(prior_sample_is_ParticlePrior_sample=False, prior_class="x.MoGParticlePrior"),
               "prior_code_law": dict(prior_code_law="fresh_gaussian"), "prior_kind": dict(recipe_prior_kind="mog"),
               "num_particles": dict(prior_num_particles=128), "dv12": DV12, "routed": ROUTED,
               "postprocesses": dict(trainer_postprocesses=True),
               "host_output_noise": dict(host_kind="native100", host_observe_output_noise=True)}
    for category, edit in tap_cfg.items():
        fails = served_pins.tap_pin_failures(dict(tap_pins(), **edit), 256)
        assert len(fails) == 1 and served_pins.pin_failure_category(fails[0]) == category, (category, fails)
        assert served_pins.classify_pin_failures(fails) == [("config", fails[0])]
    tap_runtime = [dict(serve_call={"ema": True}), dict(weights="other"), dict(rows=128),
                   dict(served_source="averaged"), dict(serve_after_step=False, served_source="averaged",
                                                        serve_settled=True, recipe_serve_average=4.0)]
    for edit in tap_runtime:
        fails = served_pins.tap_pin_failures(dict(tap_pins(), **edit), 256)
        assert fails and all(c == "runtime" for c, _ in served_pins.classify_pin_failures(fails)), (edit, fails)
    h1_cfg = {"prior_class": dict(prior_sample_is_ParticlePrior_sample=False), "prior_code_law": dict(code_law="grid"),
              "prior_kind": dict(recipe_prior_kind="mog"), "num_particles": dict(num_particles=128),
              "dv12": dict(continuous_policy="dv12", latent_controller_active=True),
              "routed": dict(routed_control_active=True), "postprocesses": dict(postprocesses=True)}
    for category, edit in h1_cfg.items():
        fails = served_pins.h1_pin_failures(dict(h1_pins(), **edit), 256)
        assert len(fails) == 1 and served_pins.pin_failure_category(fails[0]) == category, (category, fails)
    assert served_pins.pin_failure_category(
        served_pins.h1_pin_failures(dict(h1_pins(), recipe_prior_code_law="fresh_gaussian"), 256)[0]) == "prior_code_law"
    for edit in (dict(feature_selection_active=True), dict(serve_ema=True), dict(weights="x"),
                 dict(served_source="averaged")):
        fails = served_pins.h1_pin_failures(dict(h1_pins(), **edit), 256)
        assert fails and all(c == "runtime" for c, _ in served_pins.classify_pin_failures(fails)), (edit, fails)
    dv12_msg = served_pins.tap_pin_failures(dict(tap_pins(), **DV12), 256)[0]
    for message in (MEMBERSHIP, "served table shape (128, 2) != declared (256, 2)",
                    "unknown served-law mechanism: UpdatePolicy has no attribute 'controller'",
                    "recorded pin missing: rows", "", "a brand-new pin message", f"{dv12_msg}; {MEMBERSHIP}", None):
        assert served_pins.classify_pin_failure(message) == "runtime", message
    assert served_pins.classify_pin_failures(None) == []


def test_recipe_implied_config_from_master_declarations():
    """(b) is re-derived from master get_recipe(name).to_dict(): e22/atlas imply DV12, e22_routed DV12 + routed rows,
    unified_v20 nothing; synthetic declarations cover the non-particle prior and code-law branches."""
    implied = {n: sorted(served_pins.recipe_implied_config(S.recipe_declaration(n)))
               for n in ("e22", "e22_routed", "atlas", "unified_v20")}
    assert implied == {"e22": ["dv12"], "e22_routed": ["dv12", "routed"], "atlas": ["dv12"], "unified_v20": []}
    assert sorted(served_pins.recipe_implied_config({"prior_kind": "mog"})) == ["prior_class", "prior_kind"]
    assert list(served_pins.recipe_implied_config({"prior_code_law": "fresh_gaussian"})) == ["prior_code_law"]
    assert served_pins.recipe_implied_config(None) == {} and served_pins.recipe_implied_config({}) == {}
    with pytest.raises(S._Reject, match="not implied by the recipe declaration"):
        S.recipe_declaration("no_such_recipe_v3")


def test_blocked_config_only_and_recipe_implied_is_ineligible(tmp_path):
    rec = _score_one(R8A, make_blocked_cell(tmp_path / R8A / "e22", DV12))
    assert rec["status"] == "BLOCKED" and rec["eligibility"] == "INELIGIBLE" and rec["ineligible_short"] == DV12_SHORT
    assert rec["blocked_pin_classes"] == [["config", rec["reason"][len("tap pin: "):]]]
    assert rec["recipe_implied"] == ["dv12"] and rec["recipe_declaration"]["continuous_policy"] == "dv12"
    for absent in ("verdict", "v1", "U", "checks", "binding_gate"):
        assert absent not in rec, absent
    routed = _score_one(R8A, make_blocked_cell(tmp_path / R8A / "e22_routed", {**DV12, **ROUTED}))
    assert routed["eligibility"] == "INELIGIBLE" and routed["ineligible_short"] == (
        "DV12/latent perturbation; routed row control (continuous_policy='dv12', row_policy='routed_paired')")
    hold = _score_one(R8H, make_blocked_cell(tmp_path / R8H / "atlas", DV12))   # non-gating: recorded only
    assert hold["status"] == "BLOCKED" and hold["eligibility"] == "INELIGIBLE"
    host_level = _score_one(R8A, make_blocked_cell(tmp_path / R8A / "atlas", {**DV12, "prior_num_particles": 128}))
    assert host_level["eligibility"] == "INELIGIBLE" and host_level["config_categories"] == ["num_particles", "dv12"]
    assert host_level["recipe_implied"] == ["dv12"]


def test_blocked_config_only_not_implied_by_the_declaration_is_invalid(tmp_path):
    """(a) holds but (b) does not -> INVALID: a DV12 block relabelled to unified_v20, a host-level config block alone,
    a routed block on e22 (which declares independent rows) and an unknown master recipe."""
    for sub, name, edit in (("a", "unified_v20", DV12), ("b", "unified_v20", dict(prior_num_particles=128)),
                            ("c", "e22", {**DV12, **ROUTED}), ("d", "no_such_recipe_v3", DV12)):
        rec = _score_one(R8A, make_blocked_cell(tmp_path / sub / R8A / name, edit))
        assert rec["status"] == "INVALID" and "blocked reason not implied by the recipe declaration" in rec["reason"]
        assert rec["original_status"] == "BLOCKED" and "eligibility" not in rec, (sub, rec)


def test_runtime_or_mixed_pin_failure_stays_blocked_undetermined(tmp_path):
    import rank_v3
    cases = {"membership": make_blocked_cell(tmp_path / "a" / R8A / "e22", DV12, failures=[MEMBERSHIP]),
             "mixed": make_blocked_cell(tmp_path / "b" / R8A / "e22", {**DV12, "serve_call": {"ema": True}}),
             "unknown mechanism": make_blocked_cell(tmp_path / "c" / R8A / "e22", DV12, failures=[
                 "unknown served-law mechanism: GANTrainer has no attribute 'policy'"])}
    old = make_blocked_cell(tmp_path / "d" / R8A / "e22", DV12)
    rewrite_tap(old, lambda doc: [doc.pop(k) for k in ("blocked_failures", "blocked_pin_classes")])
    cases["no recorded failure list"] = old
    gone = make_blocked_cell(tmp_path / "e" / R8A / "e22", DV12)         # v4 gap 4: a recorded, missing file
    (gone / "exact-tap.json").unlink()
    rec = _score_one(R8A, gone)
    assert rec["status"] == "INVALID" and "exact-tap.json: recorded but missing" in rec["reason"], rec
    for label, d in cases.items():
        rec = _score_one(R8A, d)
        assert rec["status"] == "BLOCKED" and rec["eligibility"] == "UNDETERMINED", (label, rec)
        assert "stays BLOCKED" in rec["eligibility_reason"] and rank_v3.competent(rec, None)[0] is None, label
    assert "beside config-class failures" in _score_one(R8A, cases["mixed"])["eligibility_reason"]


def _edit_cell(field, value):
    def edit(d):
        cell = json.loads((d / "cell.json").read_text())
        cell[field] = value
        common.write_json(d / "cell.json", cell)
    return edit


def _rehead_receipt(d):
    """A forger who also rewrites the receipt head to the (edited) tap blocked_reason."""
    reason = json.loads((d / "exact-tap.json").read_text())["blocked_reason"]
    rewrite_receipt(d, lambda r: r.update(failed_bounds=[f"API execution or metric error: TapPinError: {reason}"]))


def _drop_tap_sha(d):
    cell = json.loads((d / "cell.json").read_text())
    cell["tap"]["exact_tap_json_sha256"] = None
    common.write_json(d / "cell.json", cell)


BLOCKED_TAMPERS = {
    "recorded classes relabelled": (_edit_cell("blocked_pin_classes", [["runtime", "x"]]), "disagree"),
    "cell failures differ": (_edit_cell("blocked_failures", [MEMBERSHIP]), "blocked_failures"),
    "failures not from the pins": (lambda d: rewrite_tap(d, lambda t: t.update(blocked_pins=tap_pins())),
                                   "do not follow from the recorded pins"),
    "tap edited, sha not rebound": (lambda d: (d / "exact-tap.json").write_text(
        (d / "exact-tap.json").read_text().replace('"BLOCKED"', '"BLOCKED" ', 1)), "sha mismatch"),
    "no tap sha recorded": (_drop_tap_sha, "no exact-tap.json sha"),
    "blocked after recorded checks": (lambda d: rewrite_tap(d, lambda t: t.update(checks=[{"step": 0}])), "FIRST check"),
    "blocked_reason differs": (lambda d: rewrite_tap(d, lambda t: t.update(blocked_reason="other")), "blocked_reason"),
    "tap recipe name differs": (lambda d: rewrite_tap(d, lambda t: t["recipe"].update(name="unified_v20")),
                                "recorded recipe names"),
    "pins contradict the declaration": (lambda d: (rewrite_tap(d, lambda t: (
        t["blocked_pins"].update(recipe_continuous_policy="dv11"),
        t.update(blocked_failures=served_pins.tap_pin_failures(t["blocked_pins"], 256),
                 blocked_reason="; ".join(served_pins.tap_pin_failures(t["blocked_pins"], 256)),
                 blocked_pin_classes=None))), _rehead_receipt(d)), "disagree with the master declaration"),
    # fixer (B-1), finding 4: the sha-bound receipt must show a first-check BLOCK (no update, no observation)
    "receipt records updates": (lambda d: rewrite_receipt(d, lambda r: r.update(completed_updates=5)),
                                "completed_updates=5"),
    "receipt records an observation": (lambda d: rewrite_receipt(d, lambda r: r.update(
        observations=[{"step": 0, "metrics": {"hq": .1}}])), "1 observation"),
    "receipt COMPLETE": (lambda d: rewrite_receipt(d, lambda r: r.update(status="COMPLETE")), "receipt status"),
    "receipt head is another stop": (lambda d: rewrite_receipt(d, lambda r: r.update(
        failed_bounds=["API execution or metric error: RuntimeError: x"])), "not the recorded BLOCK"),
    "no host receipt": (lambda d: (d / "host" / "receipt.json").unlink(), "no sha-bound host receipt"),
    "receipt sha not recorded": (lambda d: _edit_cell("host", {"receipt": "host/receipt.json"})(d),
                                 "host receipt present but its sha is not recorded"),     # v4: gap 4
    "cell records observation steps": (_edit_cell("observation_steps", [0]), "observation steps"),
    "cell claims scored": (_edit_cell("scored", True), "claims it was scored"),
    "unknown blocked_source": (lambda d: rewrite_tap(d, lambda t: t.update(blocked_source="host")),
                               "unknown blocked_source"),
    "tap schema differs": (lambda d: rewrite_tap(d, lambda t: t.update(schema=served_pins.H1_SCHEMA)), "tap schema"),
}


@pytest.mark.parametrize("label", sorted(BLOCKED_TAMPERS))
def test_blocked_config_claim_that_does_not_verify_is_invalid(tmp_path, label):
    edit, needle = BLOCKED_TAMPERS[label]
    d = make_blocked_cell(tmp_path / R8A / "e22", DV12)
    if label == "pins contradict the declaration":
        _edit_cell("blocked_failures", None)(d)
        _edit_cell("blocked_pin_classes", None)(d)
    edit(d)
    rec = _score_one(R8A, d)
    assert rec["status"] == "INVALID" and needle in rec["reason"] and "eligibility" not in rec, (label, rec)


@pytest.fixture()
def ineligible_world(tmp_path):
    rng = np.random.default_rng(11)
    cards = tmp_path / "declarations"
    for i in (R8A, R8H):
        common.write_json(cards / f"{i}.json", atoms_card(i))
    common.write_json(cards / f"{G1D}.json", cont_card())
    runs = tmp_path / "runs"
    make_atoms_cell(runs / R8A / "candD", 1.0, rng)                      # exact FAIL (hq): determined False
    make_g1d_cell(runs / G1D / "candD", rng)
    make_blocked_cell(runs / R8A / "e22", DV12)                          # INELIGIBLE (g1d not run)
    make_blocked_cell(runs / R8H / "e22", DV12)                          # hold: eligibility recorded only
    make_blocked_cell(runs / R8A / "e22_routed", {**DV12, **ROUTED})     # INELIGIBLE beside a g1d PASS
    make_g1d_cell(runs / G1D / "e22_routed", rng)
    return tmp_path, runs, cards


def test_ineligible_candidates_selection_and_board(ineligible_world):
    tmp, runs, cards = ineligible_world
    r = score(tmp, runs, cards)
    cands, sel = r["candidates"], r["selection"]
    assert {n: c["competent"] for n, c in cands.items()} == {"candD": False, "e22": "INELIGIBLE",
                                                             "e22_routed": "INELIGIBLE"}
    assert cands["e22"]["eligibility"] == "INELIGIBLE" and cands["candD"]["eligibility"] == "ELIGIBLE"
    assert sel["status"] == "NO_COMPETENT" and sel["headline"] == f"no competent native baseline on {PLACE} at seed 0"
    assert sel["ineligible"] == ["e22", "e22_routed"] and sel["eligible"] == 1
    assert set(r["pareto"]["ineligible_candidates"]) == {"e22", "e22_routed"}
    assert not {"e22", "e22_routed"} & (set(r["pareto"]["ineligible"]) | set(r["pareto"]["layer_of"]))
    si = r["scope_ineligible"]
    assert si["count"] == 2 and si["of"] == 3 and si["candidates"]["e22"] == DV12_SHORT
    assert si["by_configuration"] == {"DV12/latent perturbation": 2, "routed row control": 1}
    md, js = tmp / "b.md", tmp / "b.json"
    BV.write_board(tmp / "selection" / "records.json", md, js)
    text = md.read_text()
    rows = {line.split(" | ")[0].strip("| ").split(" (")[0]: line for line in text.splitlines()
            if line.startswith("| ")}
    cols = rows["e22"].split(" | ")
    assert cols[2] == f"BLOCKED (ineligible: {DV12_SHORT})" and cols[4] == f"BLOCKED (ineligible: {DV12_SHORT})"
    assert cols[5].startswith("INELIGIBLE (outside the pure-atom cohort") and not re.search(r"\bFAIL\b", rows["e22"])
    scope = next(line for line in text.splitlines() if line.startswith("- **Scope:**"))
    assert "INELIGIBLE candidates" in scope and "2 of 3" in scope
    assert f"e22 ({DV12_SHORT}; other gating: g1d NOT_RUN (not counted))" in scope      # fixer (B-1), finding 3
    assert "DV12/latent perturbation 2, routed row control 1" in scope
    ex = json.loads(js.read_text())["explanations"]
    r8 = next(e for e in ex if e.startswith(R8A))
    assert "not numerical" not in r8 and "FAIL causes by frequency (binding gate, robust-pass LCB, or divergence): hq>= (1)" in r8
    assert "INELIGIBLE (BLOCKED on a declared served-law configuration" in r8 and "2 (e22, e22_routed)" in r8
    hold = next(e for e in ex if e.startswith(R8H))
    assert "not numerical" not in hold and "1 (e22)" in hold
    assert "e22: INELIGIBLE, listed separately and not layered" in text
    assert f"no competent native baseline on {PLACE} at seed 0" in text


def test_runtime_blocked_eligible_candidate_keeps_selection_undetermined(ineligible_world):
    tmp, runs, cards = ineligible_world
    make_blocked_cell(runs / R8A / "atlas", DV12, failures=[MEMBERSHIP])   # runtime BLOCK: undetermined
    r = score(tmp, runs, cards)
    sel = r["selection"]
    assert sel["status"] == "UNDETERMINED" and sel["undetermined"] == ["atlas"] and sel["ineligible"] == ["e22", "e22_routed"]
    assert "no competent native baseline" not in sel["headline"] and "e22" not in sel["headline"]
    md, js = tmp / "b.md", tmp / "b.json"
    BV.write_board(tmp / "selection" / "records.json", md, js)
    text = md.read_text()
    row = next(line for line in text.splitlines() if line.startswith("| atlas"))
    assert row.split(" | ")[2] == f"BLOCKED (tap pin: {MEMBERSHIP})" and "ineligible" not in row
    r8 = next(e for e in json.loads(js.read_text())["explanations"] if e.startswith(R8A))
    assert "not numerical (never FAIL): BLOCKED 1" in r8 and "2 (e22, e22_routed)" in r8


def test_no_eligible_candidate_is_undetermined(ineligible_world):
    tmp, runs, cards = ineligible_world
    import shutil
    for identity in (R8A, G1D):
        shutil.rmtree(runs / identity / "candD")
    r = score(tmp, runs, cards)
    sel = r["selection"]
    assert sel["status"] == "UNDETERMINED" and sel["undetermined"] == [] and sel["eligible"] == 0
    assert "no eligible candidate" in sel["headline"] and "no competent native baseline" not in sel["headline"]
    BV.write_board(tmp / "selection" / "records.json", tmp / "b.md", tmp / "b.json")
    assert "no eligible candidate" in (tmp / "b.md").read_text()


def test_ineligible_survives_an_unadmitted_gating_card(ineligible_world):
    """Eligibility needs no card (no numbers): with a gating card not admitted the selection is BLOCKED but the
    INELIGIBLE candidates stay listed as such; the others are not determined."""
    tmp, runs, cards = ineligible_world
    card = atoms_card(R8A)
    card["thresholds"] = None
    common.write_json(cards / f"{R8A}.json", card)
    r = score(tmp, runs, cards)
    assert r["selection"]["status"] == "BLOCKED"
    assert r["candidates"]["e22"]["competent"] == "INELIGIBLE" and r["candidates"]["candD"]["competent"] is None


# ---------------------------------------------------------------- fixer (B-1): review findings on amendment B-1
ROUTED_HEAD = served_pins.build_refusal_head("routed")


def _declaration(name):
    return S.recipe_declaration(name)


def make_build_refusal_cell(d, head=ROUTED_HEAD, declaration=None):
    """A BLOCKED ring8 cell in the runner layout of a master BUILD refusal (fixer B-1 extension): the tap never
    attached (no pins, case or recipe; blocked_source master_build_refusal), the receipt is ERROR with zero updates,
    no observation and no resolved recipe, its head is ``head``. Failures follow served_pins.build_refusal_failures of
    the master declaration of the directory recipe (or of ``declaration``)."""
    d.mkdir(parents=True, exist_ok=True)
    decl = declaration or _declaration(d.name)
    failures = served_pins.build_refusal_failures(head, decl) or ["routed control active: recipe.row_policy="
                                                                  f"{decl.get('row_policy')!r} (master GANTrainer "
                                                                  "refused to build the host: no trainer, no update, "
                                                                  "no served table)"]
    classes = [list(c) for c in served_pins.classify_pin_failures(failures)]
    reason = "; ".join(failures)
    tap_sha = common.write_json(d / "exact-tap.json", dict(
        schema=served_pins.TAP_SCHEMA, identity=d.parent.name, case=None, rows=256, dim=2, recipe=None,
        status="BLOCKED", blocked_reason=reason, blocked_pins=None, blocked_failures=failures,
        blocked_pin_classes=classes, blocked_source=served_pins.BUILD_REFUSAL_SOURCE,
        build_refusal=dict(receipt_head=head, category=served_pins.build_refusal_category(head),
                           master_site=served_pins.MASTER_BUILD_REFUSAL_SITE, declared_recipe=dict(decl)),
        error=None, tables_file=None, tables_sha256=None, diverged_step=None, checks=[]))
    rs = common.write_json(d / "host" / "receipt.json", {
        "status": "ERROR", "completed_updates": 0, "default_protocol_complete": False, "recipe": None,
        "observations": [], "failed_bounds": [head]})
    common.write_json(d / "cell.json", dict(
        identity=d.parent.name, status="BLOCKED", reason=f"master build refusal: {reason}", recipe_requested=d.name,
        recipe=None, prefix=False, completed_updates=0, observation_steps=[], execution_status="ERROR", scored=False,
        host=dict(receipt="host/receipt.json", receipt_sha256=rs),
        tap=dict(exact_tap_json="exact-tap.json", exact_tap_json_sha256=tap_sha, exact_tables_npz=None,
                 exact_tables_npz_sha256=None, status="BLOCKED", checks=[]),
        blocked_failures=failures, blocked_failures_source="master build refusal", blocked_pin_classes=classes,
        **v4f()))
    return d


def test_build_refusal_rule_unit():
    """The declared master refusal is verbatim in the master source; build_refusal_failures needs the exact head AND a
    declaration implying routed rows; the message is config-class 'routed' and never joins a list (no ';')."""
    assert ROUTED_HEAD == (served_pins.RECEIPT_ERROR_PREFIX + "ValueError: " + served_pins.MASTER_ROUTED_BUILD_REFUSAL)
    assert S.master_refusal_in_source("routed") and not S.master_refusal_in_source("dv12")
    routed = _declaration("e22_routed")
    (msg,) = served_pins.build_refusal_failures(ROUTED_HEAD, routed)
    assert ";" not in msg and served_pins.classify_pin_failures([msg]) == [("config", msg)]
    assert served_pins.pin_failure_category(msg) == "routed" and "row_policy='routed_paired'" in msg
    assert served_pins.build_refusal_failures(ROUTED_HEAD, _declaration("e22")) == []          # independent rows
    assert served_pins.build_refusal_failures(ROUTED_HEAD, _declaration("unified_v20")) == []
    for head in (ROUTED_HEAD + " ", ROUTED_HEAD.replace("ValueError", "TypeError"), "API execution or metric error: "
                 "ValueError: GANTrainer supports unconditional scalar GANs with particle priors and no encoder",
                 None, ""):
        assert served_pins.build_refusal_category(head) is None and \
            served_pins.build_refusal_failures(head, routed) == [], head


def test_build_refusal_config_block_is_ineligible(tmp_path):
    import rank_v3
    rec = _score_one(R8A, make_build_refusal_cell(tmp_path / R8A / "e22_routed"))
    assert rec["status"] == "BLOCKED" and rec["eligibility"] == "INELIGIBLE", rec
    assert rec["blocked_source"] == served_pins.BUILD_REFUSAL_SOURCE and rec["recipe_implied"] == ["routed"]
    assert rec["ineligible_short"] == ("routed row control (row_policy='routed_paired'), master refused to build "
                                       "the host")
    for absent in ("verdict", "v1", "U", "checks", "binding_gate"):
        assert absent not in rec, absent
    verdict, why = rank_v3.competent(rec, {"status": "ERROR"})       # its g1d run is refused by master too
    assert verdict == "INELIGIBLE" and f"other gating cells (not counted): {G1D}: ERROR" in why
    hold = _score_one(R8H, make_build_refusal_cell(tmp_path / R8H / "e22_routed"))
    assert hold["status"] == "BLOCKED" and hold["eligibility"] == "INELIGIBLE"


def _rebind(d, tap_edit=None, receipt_edit=None, cell_edit=None):
    if tap_edit:
        rewrite_tap(d, tap_edit)
    if receipt_edit:
        rewrite_receipt(d, receipt_edit)
    if cell_edit:
        cell = json.loads((d / "cell.json").read_text())
        cell_edit(cell)
        common.write_json(d / "cell.json", cell)


OTHER_BUILD_HEAD = ("API execution or metric error: ValueError: GANTrainer supports unconditional scalar GANs with "
                    "particle priors and no encoder")
BUILD_TAMPERS = {
    "relabelled to e22 (independent rows)": (None, "not implied by the recipe declaration"),
    "another master build error": (lambda d: _rebind(d, receipt_edit=lambda r: r.update(failed_bounds=[OTHER_BUILD_HEAD]),
                                                     tap_edit=lambda t: t["build_refusal"].update(
                                                         receipt_head=OTHER_BUILD_HEAD)),
                                   "not a declared master build refusal"),
    "tap head differs from receipt": (lambda d: _rebind(d, tap_edit=lambda t: t["build_refusal"].update(
        receipt_head="x")), "never-attached tap"),
    "tap recorded pins": (lambda d: _rebind(d, tap_edit=lambda t: t.update(blocked_pins=tap_pins())),
                          "never-attached tap"),
    "tap attached to a case": (lambda d: _rebind(d, tap_edit=lambda t: t.update(case="api-ring8-acquire")),
                               "never-attached tap"),
    "receipt has a resolved recipe": (lambda d: _rebind(d, receipt_edit=lambda r: r.update(
        recipe={"name": "e22_routed"})), "no resolved recipe"),
    "receipt records updates": (lambda d: _rebind(d, receipt_edit=lambda r: r.update(completed_updates=3)),
                                "completed_updates=3"),
    "declared recipe edited": (lambda d: _rebind(d, tap_edit=lambda t: t["build_refusal"]["declared_recipe"].update(
        serve_average=0.0)), "disagree with the master declaration"),
    "failure not re-derived": (lambda d: _rebind(
        d, tap_edit=lambda t: t.update(blocked_failures=[ROUTED_TAP_MSG], blocked_reason=ROUTED_TAP_MSG,
                                       blocked_pin_classes=None),
        cell_edit=lambda c: c.update(blocked_failures=None, blocked_pin_classes=None)), "do not follow from the receipt"),
    "tap names another recipe": (lambda d: _rebind(d, tap_edit=lambda t: t["build_refusal"]["declared_recipe"].update(
        name="e22")), "recorded recipe names"),
}
ROUTED_TAP_MSG = "routed control active: recipe.row_policy='routed_paired', trainer.policy.routed_control=None"


@pytest.mark.parametrize("label", sorted(BUILD_TAMPERS))
def test_build_refusal_claim_that_does_not_verify_is_invalid(tmp_path, label):
    edit, needle = BUILD_TAMPERS[label]
    if edit is None:   # relabel: the e22_routed evidence under e22 (whose declaration has independent rows)
        d = make_build_refusal_cell(tmp_path / R8A / "e22", declaration=_declaration("e22_routed"))
        _rebind(d, tap_edit=lambda t: t["build_refusal"]["declared_recipe"].update(name="e22"))
    else:
        d = make_build_refusal_cell(tmp_path / R8A / "e22_routed")
        edit(d)
    rec = _score_one(R8A, d)
    assert rec["status"] == "INVALID" and needle in rec["reason"] and "eligibility" not in rec, (label, rec)


def test_build_refusal_mapping_withdrawn_is_invalid(tmp_path, monkeypatch):
    """Without the ratified BUILD_REFUSALS entry a recorded build-refusal BLOCK does not verify (INVALID, never
    INELIGIBLE); the runner would leave the run ERROR (test_tap)."""
    d = make_build_refusal_cell(tmp_path / R8A / "e22_routed")
    monkeypatch.setattr(served_pins, "BUILD_REFUSALS", {})
    rec = _score_one(R8A, d)
    assert rec["status"] == "INVALID" and "not a declared master build refusal" in rec["reason"]


def test_load_frozen_candidates_binding(tmp_path):
    assert S.load_frozen_candidates(None)["status"] == "MISSING"
    assert S.load_frozen_candidates(tmp_path / "none.json")["status"] == "MISSING"
    ok = freeze(tmp_path, tmp_path, ["a", "b"])
    got = S.load_frozen_candidates(ok)
    assert got["status"] == "BOUND" and got["candidates"] == ["a", "b"]
    assert got["sha256"] == common.sha256_file(ok) and got["manifest"]["entry"] == str(ok.resolve())
    assert got["manifest"]["sha256"] == common.sha256_file(ok.parent / "manifest.json")
    for label, doc in (("schema", dict(schema="x", candidates=["a"], count=1)),
                       ("duplicate", dict(schema=S.CANDIDATES_SCHEMA, candidates=["a", "a"], count=2)),
                       ("count", dict(schema=S.CANDIDATES_SCHEMA, candidates=["a"], count=2)),
                       ("empty", dict(schema=S.CANDIDATES_SCHEMA, candidates=[], count=0))):
        p = tmp_path / label / "candidates.json"
        common.write_json(p, doc)
        write_step_b_manifest(p)
        assert S.load_frozen_candidates(p)["status"] == "INVALID", label
    # fixer (B-1 review): the step-B manifest beside it is REQUIRED (make_declarations always writes it), lists the
    # set with the same sha, and is itself bound by manifest.sha256
    p = tmp_path / "m" / "candidates.json"
    common.write_json(p, dict(schema=S.CANDIDATES_SCHEMA, candidates=["only_one"], count=1))
    r = S.load_frozen_candidates(p)                          # the review probe: a sha-less subset, no manifest
    assert r["status"] == "INVALID" and "no step-B manifest.json" in r["reason"], r
    mp = write_step_b_manifest(p)
    assert S.load_frozen_candidates(p)["status"] == "BOUND"
    (p.parent / "manifest.sha256").unlink()
    assert "no manifest.sha256" in S.load_frozen_candidates(p)["reason"]
    forged = {"entry sha": dict(entry_sha="0" * 64), "schema": dict(schema="x"),
              "sha line": dict(sha_line="0" * 64 + "  manifest.json\n"),
              "sha line names another file": dict(sha_line=None)}
    needles = {"entry sha": "manifest entry", "schema": "schema", "sha line": "does not bind manifest.json",
               "sha line names another file": "does not bind manifest.json"}
    for label, kw in forged.items():
        mp = write_step_b_manifest(p, **kw)
        if label == "sha line names another file":
            (p.parent / "manifest.sha256").write_text(f"{common.sha256_file(mp)}  other.json\n")
        r = S.load_frozen_candidates(p)
        assert r["status"] == "INVALID" and needles[label] in r["reason"], (label, r)
    mp = write_step_b_manifest(p)
    common.write_json(mp, {"schema": S.MANIFEST_SCHEMA, "files": {}})       # edited after the sha line was written
    assert "does not bind manifest.json" in S.load_frozen_candidates(p)["reason"]
    common.write_json(mp, {"schema": S.MANIFEST_SCHEMA, "files": {}})
    (p.parent / "manifest.sha256").write_text(f"{common.sha256_file(mp)}  manifest.json\n")
    assert "does not list it" in S.load_frozen_candidates(p)["reason"]


def test_frozen_candidate_without_cells_keeps_selection_undetermined(ineligible_world):
    """Finding 2: a NO_COMPETENT over a subset is impossible: a frozen candidate with no cell is undetermined."""
    tmp, runs, cards = ineligible_world
    full = score(tmp, runs, cards)
    assert full["selection"]["status"] == "NO_COMPETENT"                    # every frozen candidate has cells
    fc = freeze(tmp, runs, ["candD", "e22", "e22_routed", "ghost"], sub="frozen-ghost")
    r = score(tmp, runs, cards, frozen=fc)
    sel, cs = r["selection"], r["candidate_set"]
    assert sel["status"] == "UNDETERMINED" and sel["undetermined"] == ["ghost"], sel
    assert "frozen candidate with no cell" in sel["headline"]
    assert cs["status"] == "BOUND" and cs["missing"] == ["ghost"] and cs["extra"] == [] and cs["count"] == 4
    assert r["candidates"]["ghost"]["competent"] is None and r["candidates"]["ghost"]["frozen"] is True
    assert set(r["candidates"]["ghost"]["cells"].values()) == {"NOT_RUN"}
    BV.write_board(tmp / "selection" / "records.json", tmp / "b.md", tmp / "b.json")
    line = next(x for x in (tmp / "b.md").read_text().splitlines() if x.startswith("- **Candidate set:**"))
    assert "4 candidates, 3 with cells" in line and "1 frozen candidate(s) with no cell (undetermined): ghost" in line


def test_single_fail_subset_is_not_no_competent(ineligible_world):
    """The review's probe: one FAIL candidate on disk, a larger frozen field -> UNDETERMINED, never NO_COMPETENT."""
    tmp, runs, cards = ineligible_world
    import shutil
    for i in (R8A, R8H, G1D):
        for name in ("e22", "e22_routed"):
            shutil.rmtree(runs / i / name, ignore_errors=True)
    r = score(tmp, runs, cards, frozen=freeze(tmp, runs, ["candD", "e22", "e22_routed"], sub="frozen-3"))
    assert r["selection"]["status"] == "UNDETERMINED" and r["selection"]["undetermined"] == ["e22", "e22_routed"]
    assert score(tmp, runs, cards)["selection"]["status"] == "NO_COMPETENT"   # the field really is {candD}


def test_scored_candidate_outside_the_frozen_set_is_never_selectable(world):
    tmp, runs, cards = world
    names = ["candA", "candB", "candC", "corrupt", "prefix"]                    # candD is scored but not frozen
    r = score(tmp, runs, cards, frozen=freeze(tmp, runs, names, sub="frozen-no-candD"))
    cd = r["candidates"]["candD"]
    assert cd["competent"] is None and cd["frozen"] is False and "not a frozen candidate" in cd["competent_reason"]
    assert r["candidate_set"]["extra"] == ["candD"] and r["candidate_set"]["missing"] == []
    assert r["selection"].get("selected") != "candD" and "candD" not in (r["selection"].get("competent") or [])
    BV.write_board(tmp / "selection" / "records.json", tmp / "b.md", tmp / "b.json")
    assert "1 scored candidate(s) outside the frozen set (never selectable): candD" in (tmp / "b.md").read_text()


def test_no_frozen_candidate_set_blocks_the_selection(world):
    tmp, runs, cards = world
    r = score(tmp, runs, cards, frozen=None)
    assert r["selection"]["status"] == "BLOCKED" and "no frozen candidate set bound" in r["selection"]["headline"]
    assert r["candidate_set"]["status"] == "MISSING"
    BV.write_board(tmp / "selection" / "records.json", tmp / "b.md", tmp / "b.json")
    assert "- **Candidate set:** no frozen candidate set bound (MISSING" in (tmp / "b.md").read_text()
    bad = tmp / "bad" / "candidates.json"
    common.write_json(bad, dict(schema="x", candidates=["candA"], count=1))
    r = score(tmp, runs, cards, frozen=bad)
    assert r["selection"]["status"] == "BLOCKED" and "INVALID" in r["selection"]["headline"]


def test_invalid_gating_cell_of_an_ineligible_candidate_stays_visible(ineligible_world):
    """Finding 3: the declared order keeps e22 INELIGIBLE beside a tampered (INVALID) g1d cell, but the INVALID cell
    is listed in records.integrity, named in the competence reason and scope line, and shown on the board."""
    tmp, runs, cards = ineligible_world
    write_cell(runs / G1D / "e22", "COMPLETE")                                 # no receipt / draws: INVALID
    r = score(tmp, runs, cards)
    g = next(c for c in r["cells"] if c["identity"] == G1D and c["candidate"] == "e22")
    assert g["status"] == "INVALID"
    assert r["candidates"]["e22"]["competent"] == "INELIGIBLE"
    assert f"{G1D}: INVALID" in r["candidates"]["e22"]["competent_reason"]
    assert r["scope_ineligible"]["other_gating"]["e22"] == {G1D: "INVALID", PX: "COMPLETE"}
    assert [(c["identity"], c["candidate"]) for c in r["integrity"]] == [(G1D, "e22")]
    BV.write_board(tmp / "selection" / "records.json", tmp / "b.md", tmp / "b.json")
    text = (tmp / "b.md").read_text()
    scope = next(x for x in text.splitlines() if x.startswith("- **Scope:**"))
    assert f"e22 ({DV12_SHORT}; other gating: g1d INVALID (not counted))" in scope
    integ = next(x for x in text.splitlines() if x.startswith("- **Integrity:**"))
    assert "1 INVALID cell(s)" in integ and "e22 g1d" in integ


def test_build_refusal_candidate_in_the_selection_and_board(ineligible_world):
    """e22_routed recorded as a master build refusal (instead of a synthetic routed pin): INELIGIBLE, so the field
    {candD FAIL, e22 INELIGIBLE, e22_routed INELIGIBLE} reaches NO_COMPETENT; the board names the refusal."""
    tmp, runs, cards = ineligible_world
    import shutil
    for i in (R8A, G1D):
        shutil.rmtree(runs / i / "e22_routed")
    make_build_refusal_cell(runs / R8A / "e22_routed")
    write_cell(runs / G1D / "e22_routed", "ERROR", "API execution or metric error: ValueError: " +
               served_pins.MASTER_ROUTED_BUILD_REFUSAL)
    r = score(tmp, runs, cards)
    assert r["candidates"]["e22_routed"]["competent"] == "INELIGIBLE"
    assert r["selection"]["status"] == "NO_COMPETENT" and r["selection"]["ineligible"] == ["e22", "e22_routed"]
    assert r["scope_ineligible"]["by_configuration"] == {"DV12/latent perturbation": 1, "routed row control": 1}
    BV.write_board(tmp / "selection" / "records.json", tmp / "b.md", tmp / "b.json")
    text = (tmp / "b.md").read_text()
    row = next(x for x in text.splitlines() if x.startswith("| e22_routed"))
    assert ("BLOCKED (ineligible: routed row control (row_policy='routed_paired'), master refused to build the host)"
            in row) and not re.search(r"\bFAIL\b", row)
    scope = next(x for x in text.splitlines() if x.startswith("- **Scope:**"))
    assert "other gating: g1d ERROR (not counted)" in scope and "- **Integrity:** no INVALID cell." in text


# ---------------------------------------------------------------- fixer (B-1 review): integrity + semantics findings
def _cell_tap_edit(**kw):
    def edit(d):
        cell = json.loads((d / "cell.json").read_text())
        cell["tap"].update(kw)
        common.write_json(d / "cell.json", cell)
    return edit


def _record_tables(d):
    """The review probe p4: an exact-tables.npz beside the BLOCK, recorded (name + verified sha) in cell.json."""
    np.savez(d / "exact-tables.npz", step1200=np.zeros((256, 2), dtype="<f4"))
    _cell_tap_edit(exact_tables_npz="exact-tables.npz",
                   exact_tables_npz_sha256=common.sha256_file(d / "exact-tables.npz"))(d)


def _record_prerequisite(d):
    sha = common.write_json(d / "hold-prerequisite.json", {"step": 1200, "passed": True})
    _edit_cell("hold_prerequisite", {"file": "hold-prerequisite.json", "sha256": sha, "step": 1200})(d)


def _file_map_names_tables(d):
    np.savez(d / "host" / "exact-tables.npz", step0=np.zeros((256, 2), dtype="<f4"))
    _edit_cell("files", {"exact-tables.npz": common.sha256_file(d / "host" / "exact-tables.npz")})(d)


def _subpath_decoy(d, name="sub/exact-tap.json"):
    """The review probe p1 case B: the cell binds a decoy copy by subpath; the real exact-tap.json is then edited
    without re-binding its sha."""
    target = d / name if not Path(name).is_absolute() else Path(name)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((d / "exact-tap.json").read_bytes())
    _cell_tap_edit(exact_tap_json=name)(d)
    doc = json.loads((d / "exact-tap.json").read_text())
    doc.update(dim=999, note_forged="x")
    common.write_json(d / "exact-tap.json", doc)


REVIEW_TAMPERS = {
    # finding: cell.json's own records must agree with a first-check BLOCK
    "cell records a divergence": (_edit_cell("diverged", {"step": 600, "stopped_by": "host",
                                                          "fail_kind": "diverged_nonfinite"}), "records a divergence"),
    "cell records tap checks": (_cell_tap_edit(checks=list(range(0, 1201, 50))), "tap.checks records 25"),
    "cell tap status DIVERGED": (_cell_tap_edit(status="DIVERGED"), "tap.status 'DIVERGED'"),
    "cell records exact tables": (_record_tables, "records exact tables"),
    "cell records a hold prerequisite": (_record_prerequisite, "records hold_prerequisite"),
    "file map names exact tables": (_file_map_names_tables, "file maps name ['exact-tables.npz']"),
    "unrecorded tables file in the cell dir": (lambda d: np.savez(d / "exact-tables.npz", step0=np.zeros((1, 2))),
                                               "the cell dir holds ['exact-tables.npz']"),
    "tap doc records a divergence": (lambda d: rewrite_tap(d, lambda t: t.update(diverged_step=600)), "FIRST check"),
    "tap doc records a tables file": (lambda d: rewrite_tap(d, lambda t: t.update(tables_file="exact-tables.npz")),
                                      "FIRST check"),
    # finding: a recorded sha name must be a bare file name (the file verified is the file read)
    "sha bound to a subpath decoy": (_subpath_decoy, "not a bare file name"),
    "sha bound through '..'": (lambda d: _subpath_decoy(d, "../e22-decoy.json"), "not a bare file name"),
    # finding: the 256-row host only
    "tap rows not declared": (lambda d: rewrite_tap(d, lambda t: t.update(rows=64)), "tap rows 64"),
}


@pytest.mark.parametrize("label", sorted(REVIEW_TAMPERS))
def test_blocked_claim_contradicted_by_cell_records_is_invalid(tmp_path, label):
    """Fixer (B-1 review): each forgery reached ('BLOCKED', 'INELIGIBLE') before the fix; now INVALID with no
    eligibility (the cell's claim never stands on the tap document alone)."""
    edit, needle = REVIEW_TAMPERS[label]
    d = make_blocked_cell(tmp_path / R8A / "e22", DV12)
    assert _score_one(R8A, d)["eligibility"] == "INELIGIBLE"                 # the untampered control
    edit(d)
    rec = _score_one(R8A, d)
    assert rec["status"] == "INVALID" and needle in rec["reason"] and "eligibility" not in rec, (label, rec)


def test_blocked_on_a_64_row_host_is_invalid(tmp_path):
    """Fixer (B-1 review), the probe p3 case 1: a self-consistent DV12 BLOCK recorded on a 64-row host (pins, failures
    and tap rows all at 64) is INVALID, and so is the same pins under a 256-row tap document."""
    pins = dict(DV12, prior_num_particles=64, rows=64,
                serve_call={"ema": False, "output_noise": False, "fixed_first_n": True, "seed": 0, "n": 64})
    failures = served_pins.tap_pin_failures(dict(tap_pins(), **pins), 64)
    assert [c for c, _ in served_pins.classify_pin_failures(failures)] == ["config"]
    d = make_blocked_cell(tmp_path / "a" / R8A / "e22", pins, failures=failures)
    rec = _score_one(R8A, d)                                       # tap rows 256, pins at 64
    assert rec["status"] == "INVALID" and "recorded pins rows 64 / serve_call.n 64 != the declared 256" in rec["reason"]
    rewrite_tap(d, lambda t: t.update(rows=64))
    rec = _score_one(R8A, d)
    assert rec["status"] == "INVALID" and "tap rows 64" in rec["reason"] and "eligibility" not in rec


def test_build_refusal_records_also_need_clean_cell_records(tmp_path):
    """The same cell.json cross-checks apply to a master build refusal (extension awaiting ratification)."""
    d = make_build_refusal_cell(tmp_path / R8A / "e22_routed")
    assert _score_one(R8A, d)["eligibility"] == "INELIGIBLE"
    _cell_tap_edit(checks=[0])(d)
    rec = _score_one(R8A, d)
    assert rec["status"] == "INVALID" and "tap.checks records 1" in rec["reason"]


def test_verify_shas_refuses_non_bare_names_for_complete_cells_too(tmp_path):
    """The resolver is shared with COMPLETE cells: a subpath-bound tap is INVALID there as well."""
    d = tmp_path / R8A / "candA"
    make_atoms_cell(d, .3, np.random.default_rng(3))
    ok, n, problems = S._verify_shas(d, json.loads((d / "cell.json").read_text()))
    assert ok and n == 3
    (d / "sub").mkdir()
    (d / "sub" / "exact-tap.json").write_bytes((d / "exact-tap.json").read_bytes())
    _cell_tap_edit(exact_tap_json="sub/exact-tap.json")(d)
    ok, _, problems = S._verify_shas(d, json.loads((d / "cell.json").read_text()))
    assert not ok and any("not a bare file name" in p for p in problems)
    assert "exact-tap.json" not in S._recorded_sha_names(json.loads((d / "cell.json").read_text()))
    assert _score_one(R8A, d)["status"] == "INVALID"


def test_scored_candidate_outside_the_frozen_set_does_not_undetermine_no_competent(ineligible_world):
    """Fixer (B-1 review): every frozen candidate FAIL or INELIGIBLE -> NO_COMPETENT, even beside a stray scored
    candidate outside the frozen set (shown, never selectable, not counted; declared text ranges over the field)."""
    tmp, runs, cards = ineligible_world
    write_cell(runs / R8A / "stray", "ERROR", "RuntimeError: a stray run")
    fc = freeze(tmp, runs, ["candD", "e22", "e22_routed"], sub="frozen-no-stray")
    r = score(tmp, runs, cards, frozen=fc)
    sel, st = r["selection"], r["candidates"]["stray"]
    assert sel["status"] == "NO_COMPETENT" and sel["eligible"] == 1 and "stray" not in str(sel), sel
    assert st["competent"] is None and st["frozen"] is False and st["pareto"] is None
    assert st["competent_reason"].startswith("not a frozen candidate")
    assert r["candidate_set"]["extra"] == ["stray"] and r["scope_ineligible"]["of"] == 3
    assert "stray" not in r["pareto"]["ineligible"] and "stray" not in r["pareto"]["layer_of"]
    BV.write_board(tmp / "selection" / "records.json", tmp / "b.md", tmp / "b.json")
    text = (tmp / "b.md").read_text()
    assert "1 scored candidate(s) outside the frozen set (never selectable): stray" in text
    assert f"**no competent native baseline on {PLACE} at seed 0**" in text


def test_board_counts_ineligible_cells_by_the_candidate_determination():
    """Fixer (B-1 review), the probe: candidate a has an r8a (and hold) cell BLOCKED-ineligible but a g1d FAIL, so
    rank_v3.competent gives False (a numerical FAIL outranks INELIGIBLE); b is INELIGIBLE. The explanations count
    only b as INELIGIBLE (as the scope line does) and show a as a numerical FAIL, in neither count."""
    import rank_v3
    blocked = lambda n, t: {"identity": t, "candidate": n, "status": "BLOCKED", "eligibility": "INELIGIBLE",  # noqa
                            "ineligible_short": DV12_SHORT, "reason": "tap pin: ..."}
    g1d_fail = {"identity": G1D, "candidate": "a", "status": "COMPLETE", "verdict": "FAIL", "kind": "sampled",
                "observed_verdict": "FAIL", "binding_gate": "w1<=", "v1": [0, 1.5], "U": [[0, 1.4], [0, 1.6]]}
    cells = [blocked("a", R8A), g1d_fail, blocked("a", R8H), blocked("b", R8A), blocked("b", R8H)]
    cands = {}
    for n in ("a", "b"):
        comp, why = rank_v3.competent(next(c for c in cells if c["candidate"] == n and c["identity"] == R8A),
                                      next((c for c in cells if c["candidate"] == n and c["identity"] == G1D), None))
        cands[n] = dict(competent=comp, competent_reason=why)
    assert cands["a"] == dict(competent=False, competent_reason=f"FAIL on {G1D}")
    assert cands["b"]["competent"] == "INELIGIBLE"
    r = dict(cells=cells, candidates=cands, selection=dict(headline="h", h1="x"),
             scope_ineligible=dict(count=1, of=2, candidates={"b": DV12_SHORT}, other_gating={"b": {G1D: "NOT_RUN"}},
                                   by_configuration={"DV12/latent perturbation": 1}))
    ex = BV.explanations(r)
    r8, hold = next(e for e in ex if e.startswith(R8A)), next(e for e in ex if e.startswith(R8H))
    for line in (r8, hold):
        assert "neither FAIL nor undetermined): 1 (b)" in line, line
        assert f"a: BLOCKED (ineligible config; candidate is a numerical FAIL via FAIL on {G1D})" in line, line
        assert "(a, b)" not in line and "not numerical" not in line
    assert "INELIGIBLE candidates (BLOCKED" in BV.scope_ineligible_text(r) and ": b (" in BV.scope_ineligible_text(r)
