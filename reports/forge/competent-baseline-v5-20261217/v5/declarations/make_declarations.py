"""Policy v5, steps B and C (SPEC-v5 section 12; FREEZE-PLAN-v5 steps 1-2). No training, no threshold derivation.

    ${=PYV} declarations/make_declarations.py --candidate-worktree $CHECKOUT --candidate-commit $C5 \
        --v2-repo $W/wt-placement-v2 --v2-base $C4 [--check]          # step B
    ${=PYV} declarations/make_declarations.py --step-c [--check]        # step C
    tail -f v5/logs/declarations.log                                    # one JSON line per event

Step B, in order (critique I6: the v5 checkout is configured and verified BEFORE any pre-H1, host or scorer module is
imported; under no policy, lib/common.py would otherwise have configured the stage-P checkout wt-candidate-v4):
  1. checkout: common.configure(worktree, C5, source digest) + ensure_master_on_path (HEAD, clean, digest, import
     root) + the import-root/distribution check of run_selection; py-v5.txt == py.txt with wt-candidate-v4 -> v5;
  2. pre-H1: chain + receipt verify (pinned shas), check_v2_delta(...) == [], the ledger is absent, the re-derivation
     (admit_preh1.build_refs/score_refs + gap_v3.derive_exact on the step-B card) equals the frozen references and
     derivation (rule, branch, gates);
  3. the v4 freeze chain re-hashed read only (pinned manifest, records, carried, anchors, candidates, policy shas);
  4. the allow-listed source delta C4..C5 (critique I3): changed *.py under common.SOURCE_DIRS only in ALLOWED_DELTA;
     benchmarks/toy_audit/ and lib/ byte-equal;
  5. the field (section 4, corrected): each of the 39 v4 presets' to_dict on wt-candidate-v4 (fresh subprocess, read
     only) hashes to its v4 census sha; on C5 every v4 key is equal, none removed, NO key added (to_dict omits the
     two new fields at their defaults) and both new attributes are at RECIPE_DEFAULTS; v2 == parent + exactly DELTA;
     the registry == the receipt's names + v2;
  6. the 5 v4 cards byte-equal to their v4 step-C entries.
Then it writes the card copies, step-B candidates/carried/anchors/preh1.json, the policy (+ .sha256) and the step-B
manifest (+ .sha256). Nothing is written if any check fails (exit 3). --check rebuilds in memory and compares.

Step C: step B bound and unchanged; the bound_code it is about to bind equals the step-B bound_code (critique I5); the
owner documents equal their step-B shas (review C3); the ledger is absent or empty (D7); the 6 cards ADMITTED; the
pre-H1 chain VALID; then declarations/manifest.json (+ .sha256) with frozen_utc (tz-aware ISO 8601, the pre-H1
ledger threshold). lib/board_v5.py is not bound (I4). ``--step-c --check`` repeats every check except the empty
ledger (review C4), so the chains can be re-verified after the runs; it reports the ledger line count.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
V5 = Path(__file__).resolve().parents[1]
for _p in (V5 / "lib", V5 / "run", V5 / "preh1", V5 / "selection"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import common  # noqa: E402  (only common at import: nothing else may verify a checkout before step B configures)

O = common.O
DECL = common.DECL_DIR
STEP_B = common.STEP_B_DIR
POLICY = common.POLICY_PATH
LOG = V5 / "logs" / "declarations.log"
CREATED = "2026-12-17"
POLICY_ID = common.POLICY_SCHEMA                      # competent-baseline-policy-v5
SCHEMA = common.MANIFEST_SCHEMA_V5
C4 = "38ce16c398dbad0b1f88e8718cdf923e853f45ae"     # v4 checkout and pre-H1 admission
C5 = "db0d8cd532ef845076cd5a343724a823ad703f6a"     # v5 execution checkout
V4_WORKTREE = O.parent.parent / "work" / "wt-candidate-v4"
V4D = common.V4_ARCHIVE / "declarations"
V2 = "t4_nash_v3_placement_v2"
V2_PARENT = "t4_nash_v3_placement"
DELTA = {"placement_lr_hold": 0.1, "placement_radial_centred": True}
RECIPE_DEFAULTS = {"placement_lr_hold": 0.0, "placement_radial_centred": False}
PREH1_CELLS = [V2, V2_PARENT, "t4_nash_v3", "unified_v20"]          # plan (b), in queue order
REFERENCE_LABEL = "reference: calibration only, no selection value"
CARD_IDS = (common.ID_R8A, common.ID_R8H, common.ID_G1D, common.ID_H1, common.ID_PROXY)
V2_IDS = (common.ID_R8A, common.ID_G1D, common.ID_PROXY, common.ID_R8H)
STREAM_IDS = (common.ID_R8A, common.ID_G1D, common.ID_PROXY)
PREFIX_IDS = (common.ID_G1D, common.ID_PROXY)                       # 1-D: the centred radial step is inactive
ALLOWED_DELTA = ("particlegan/placement.py", "particlegan/recipes.py", "particlegan/training.py",
                 "experiments/forge/adapters.py", "experiments/forge/api.py", "experiments/forge/boundaries.py",
                 "experiments/forge/planning.py")
BYTE_EQUAL_PREFIXES = ("benchmarks/toy_audit/", "lib/")
PIN = dict(
    v4_step_c="cbabe069ada33fc45f8eb685320aff72c69ce93a6ee2817399b5fc8457683be6",
    v4_step_b="4c6780dba1bf8a35b98edad21542baab92a7850901454dee5cfaf4109257fad3",
    v4_carried="e164211ceec9fd9c044249a78d2e230752b81ad74cfdeaf172d4f94552689a15",
    v4_anchors="aaa23f314980af04cbb63770204230730a3dcddec0d1334ce162f84cebaaa8a2",
    v4_candidates="40e0889c3b6f762d742cad36764e109ac43148775b3c6ce13349eee923cd6f9c",
    v4_policy="e1a083763da2ef79826b4ed0785d80f6ab08197ae8a59a8c76a704cc8ecbae40",
    v4_records="2dfb2eba063dca04ae25a351413d14d37ff4a93767667c1a84405e96ce90ede3",
    v3_records="dd0423ea31762721f66e9e0f92e25d19a5a27fbbb677ae100356507e95563136",
    v4_selection_digest="feb35369a4816bb91006732481f22afbc66b03f41d6bf9f3b506a93ef908e4fd",
    preh1_receipt="edf07c7d01f9532050b58676ef68401df8dfec4d220afae266fe504719f8d7ec",
    preh1_step_b="073f41aefd4c83e2a887ead64325fd2fb945df7a20ef3a31cba3e1fc38e7dc83",
    preh1_step_c="f648c67ede439ceab43e4c8436d7e2bc660e9f475a552ea712e6ebf05fd8e0c8",
    preh1_card="7702dc2eaa9457ac24a9cf55b5b14aa83d43fe505d2f76834bd347f654e94e5a",
    v2_summary="12fcbda7dccb9ba5bc0e881faf0172d7e35e721754d747ea0033f592f38de9bf")
V2_SUMMARY = O / "placement" / "v2" / "dev" / "scores" / "SUMMARY.json"
OWNER_DOCS = [O / "placement" / "design" / f"OWNER-DECISIONS-{n}-2026-12-16.{x}"
              for n in ("placement", "v4-followup") for x in ("md", "sha256")] + [
    V5 / "SPEC-v5.md", V5 / "FREEZE-PLAN-v5.md", V5 / "BUILD-v5.md", V5 / "RUN-v5.md",
    O / "placement" / "preh1" / "DESIGN.md", O / "placement" / "RESULT-v4.md", O / "placement" / "v2" / "RESULT-dev.md",
    V2_SUMMARY]
UNBOUND_CODE = ("v5/lib/board_v5.py",)               # critique I4: the board is rehearsed by itests, never bound
H1_PASS_WORDING = ("competent native baseline at seed 0, confirmed once on H1; screen-level evidence, calibration "
                   "provisional, optimizer budget unequal")


class Refused(RuntimeError):
    """A declaration step refused; nothing was written."""


def log(event, **kw):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(dict(t=time.strftime("%Y-%m-%dT%H:%M:%S"), event=event, **kw), sort_keys=True, default=str)
    with LOG.open("a") as f:
        f.write(line + "\n")


def _sha(p):
    return common.sha256_file(p)


def _rel(p):
    p = Path(p).resolve()
    try:
        return str(p.relative_to(O))
    except ValueError:
        return os.path.relpath(p, O)


def _dump(value):
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"


def _load(p):
    return json.loads(Path(p).read_text())


def bound_code(root=V5):
    """{O-relative path: sha256} of every v5/{lib,run,controls,selection,declarations,preh1}/*.py except UNBOUND_CODE."""
    files = [p for d in ("lib", "run", "controls", "selection", "declarations", "preh1") for p in (root / d).glob("*.py")]
    return {k: v for k, v in sorted((_rel(p), _sha(p)) for p in files) if k not in UNBOUND_CODE}


# ---------------------------------------------------------------- 1. checkout and prefix
def candidate_block(worktree, commit):
    """Configure and verify the v5 checkout (I6: first); returns the declared block."""
    if commit != C5:
        raise Refused(f"--candidate-commit {commit} is not the v5 checkout {C5}")
    try:
        source = common.source_sha256(worktree)
        common.configure(worktree, commit, source)
        common.ensure_master_on_path()
    except common.CheckoutError as error:
        raise Refused(f"checkout: {error}") from None
    import run_selection
    bad = run_selection.import_root_problems(worktree)
    if bad:
        raise Refused("import root: " + "; ".join(bad))
    from importlib.metadata import version
    from particlegan.recipes import DEFAULT_RECIPE
    if DEFAULT_RECIPE != common.DEFAULT_RECIPE_EXPECTED:
        raise Refused(f"DEFAULT_RECIPE {DEFAULT_RECIPE} != {common.DEFAULT_RECIPE_EXPECTED}")
    pyv = V5 / "py-v5.txt"
    return dict(commit=commit, label=commit[:9], worktree=str(Path(worktree).resolve()), source_sha256=source,
                source_rule="common.source_sha256 (every *.py under particlegan/, benchmarks/toy_audit/, "
                            "experiments/forge/)",
                version=version("particlegan"), default_recipe=DEFAULT_RECIPE, clean=True,
                particlegan_file=common.verified()["particlegan_file"],
                python_prefix=dict(path=_rel(pyv), sha256=_sha(pyv)),
                role="every new v5 cell (pre-H1, anchors, v2) and H1")


def prefix_problems(py=V5 / "py.txt", pyv=V5 / "py-v5.txt"):
    want = Path(py).read_text().replace("/wt-candidate-v4", "/wt-candidate-v5")
    return [] if Path(pyv).read_text() == want else ["py-v5.txt != py.txt with wt-candidate-v4 -> wt-candidate-v5"]


def environment():
    from importlib.metadata import version
    return dict(python=platform.python_version(),
                **{n: version(n) for n in ("torch", "numpy", "scipy", "matplotlib", "Pillow", "particlegan")})


# ---------------------------------------------------------------- 2. pre-H1
def preh1_checks(v2_repo, v2_base, head=C5):
    """Pre-H1 chain, receipt, pinned shas, check_v2_delta and the absent ledger; returns the preh1 status block."""
    import receipt_preh1
    import score_cells
    st = score_cells.preh1_chain_status()
    if st["status"] != "VALID":
        raise Refused(f"pre-H1 chain / receipt: {st['reasons']}")
    pins = dict(preh1_receipt=st["receipt_sha256"], preh1_step_b=st["step_b_manifest_sha256"],
                preh1_step_c=st["step_c_manifest_sha256"],
                preh1_card=_sha(common.PREH1_DIR / f"{common.ID_PREH1}.json"))
    off = [k for k, v in pins.items() if v != PIN[k]]
    if off:
        raise Refused(f"pre-H1 shas differ from the pinned stage-P values: {off}")
    if common.PREH1_LEDGER.exists():
        raise Refused(f"{common.PREH1_LEDGER} exists: the pre-H1 identity was observed before step B")
    v2 = receipt_preh1.check_v2_delta(v2_repo, v2_base, head, receipt_preh1.RECEIPT)
    if v2:
        raise Refused(f"check_v2_delta: {v2}")
    return dict(st, check_v2=dict(result="ok", failures=[], repo=str(Path(v2_repo).resolve()), base=v2_base,
                                  head=head), ledger=dict(path=_rel(common.PREH1_LEDGER), exists=False, lines=0))


def rederive(card, law, scorer, refs_doc, der_doc):
    """[] if the references rebuilt from ``card`` on ``law`` hash to ``refs_doc`` and gap_v3.derive_exact gives the
    frozen ``der_doc`` rule, branch and gates; else the differences. Law/scorer-parametric (tests: SYNTHETIC)."""
    import admit_preh1
    import gap_v3
    import preh1_law
    try:
        refs = admit_preh1.build_refs(card, law)
    except (ValueError, KeyError, TypeError) as error:
        return [f"references not rebuildable on this law: {type(error).__name__}: {error}"]
    got = {n: sha for n, (_, sha) in refs.items()}
    want = {n: t["table_sha256"] for n, t in refs_doc["tables"].items()}
    bad = [f"reference table shas differ: {sorted(k for k in set(got) | set(want) if got.get(k) != want.get(k))}"] \
        if got != want else []
    metrics = admit_preh1.score_refs(refs, scorer)
    der = gap_v3._jsonable(gap_v3.derive_exact(card, metrics["witness"],
                                               {k: v for k, v in metrics.items() if k != "witness"},
                                               preh1_law.oracle_metrics(law)))
    bad += [f"derivation {k} differs" for k in ("rule", "branch", "gates")
            if common.canonical_json(der.get(k)) != common.canonical_json(der_doc.get(k))]
    return bad


def rederivation():
    import preh1_law
    adm = common.PREH1_DIR / "admission"
    card = _load(common.PREH1_STEP_B / f"{common.ID_PREH1}.json")
    refs_doc = _load(adm / f"{common.ID_PREH1}-references.json")
    der_doc = _load(adm / f"{common.ID_PREH1}-derivation.json")
    bad = rederive(card, preh1_law.DECLARED, preh1_law.score_table, refs_doc, der_doc)
    if bad:
        raise Refused(f"re-derivation: {bad}")
    return dict(result="equal", tables=len(refs_doc["tables"]), references_sha256=_sha(adm / f"{common.ID_PREH1}-references.json"),
                derivation_sha256=_sha(adm / f"{common.ID_PREH1}-derivation.json"))


# ---------------------------------------------------------------- 3. v4 chain
def v4_archive():
    """Re-hash the v4 freeze chain read only (pinned); returns the v4_archive block."""
    try:
        c, c_sha = common.bound_manifest(V4D, common.MANIFEST_SCHEMA_V4)
        b, b_sha = common.bound_manifest(V4D / "step-B", common.MANIFEST_SCHEMA_V4)
    except common.ManifestError as error:
        raise Refused(f"v4 chain: {error}") from None
    if (c_sha, b_sha) != (PIN["v4_step_c"], PIN["v4_step_b"]) or c.get("step_b_manifest_sha256") != b_sha:
        raise Refused("v4 chain: step-C/step-B manifest shas differ from the pinned v4 freeze")
    for what, entries in (("step-B files", b["files"]), ("step-B bound_code", b.get("bound_code") or {}),
                          ("step-C files", c["files"]), ("step-C bound_code", c.get("bound_code") or {})):
        bad = [k for k, v in entries.items() if not (O / k).is_file() or _sha(O / k) != v]
        if bad:
            raise Refused(f"v4 chain: {what} changed: {bad[:3]}")
    files = dict(v4_carried=V4D / "step-B" / "carried.json", v4_anchors=V4D / "step-B" / "anchors.json",
                 v4_candidates=V4D / "step-B" / "candidates.json", v4_policy=O / "policy" / "policy-calibrated-v4.json",
                 v4_records=common.V4_ARCHIVE / "selection" / "records.json",
                 v3_records=common.V3_ARCHIVE / "selection" / "records.json")
    off = [k for k, p in files.items() if _sha(p) != PIN[k]]
    if off:
        raise Refused(f"v4 archive shas differ from the pinned values: {off}")
    rec = _load(files["v4_records"])
    if rec.get("selection_digest") != PIN["v4_selection_digest"] or rec["selection"]["status"] != "NO_COMPETENT":
        raise Refused("v4 records: selection digest/status differ from the pinned v4 NO_COMPETENT")
    return dict(records=dict(path=_rel(files["v4_records"]), sha256=PIN["v4_records"]),
                step_c_manifest_sha256=c_sha, step_b_manifest_sha256=b_sha, carried_sha256=PIN["v4_carried"],
                anchors_sha256=PIN["v4_anchors"], candidates_sha256=PIN["v4_candidates"],
                policy_sha256=PIN["v4_policy"], v3_records_sha256=PIN["v3_records"],
                selection_digest=PIN["v4_selection_digest"], status="NO_COMPETENT")


# ---------------------------------------------------------------- 4. source delta (critique I3)
def delta_problems(changed):
    """Problems of the C4..C5 changed-file list: *.py under SOURCE_DIRS outside ALLOWED_DELTA, or anything under the
    byte-equal prefixes."""
    bad = [f for f in changed if f.endswith(".py") and f.startswith(tuple(d + "/" for d in common.SOURCE_DIRS))
           and f not in ALLOWED_DELTA and not f.startswith(BYTE_EQUAL_PREFIXES)]
    bad += [f for f in changed if f.startswith(BYTE_EQUAL_PREFIXES)]
    return sorted(set(bad))


def source_delta(worktree, base=C4, head=C5):
    res = subprocess.run(["git", "-C", str(worktree), "diff", "--name-only", base, head], capture_output=True,
                         text=True, check=False)
    if res.returncode:
        raise Refused(f"git diff {base[:9]}..{head[:9]} failed: {res.stderr[-300:]}")
    changed = sorted(x for x in res.stdout.splitlines() if x.strip())
    bad = delta_problems(changed)
    if bad:
        raise Refused(f"source delta outside the allow-list: {bad}")
    src = [f for f in changed if f.endswith(".py") and f.startswith(tuple(d + "/" for d in common.SOURCE_DIRS))]
    return dict(base=base, head=head, changed_source_py=src, allowed=list(ALLOWED_DELTA),
                byte_equal=[p + "**" for p in BYTE_EQUAL_PREFIXES], changed_files=len(changed))


# ---------------------------------------------------------------- 5. field
def v4_recipe_dicts(names, worktree=V4_WORKTREE, commit=C4):
    """{name: get_recipe(name).to_dict()} on wt-candidate-v4 (verified clean at C4) in a fresh read-only subprocess."""
    try:
        common.verify_checkout(worktree, commit)
    except common.CheckoutError as error:
        raise Refused(f"v4 checkout: {error}") from None
    code = ("import json,sys,particlegan; from particlegan import get_recipe; "
            "print(json.dumps(dict(file=particlegan.__file__, d={n: get_recipe(n).to_dict() "
            "for n in json.loads(sys.argv[1])}), allow_nan=False))")
    env = dict(os.environ, PYTHONPATH=str(worktree), PYTHONDONTWRITEBYTECODE="1")
    res = subprocess.run([sys.executable, "-B", "-c", code, json.dumps(list(names))], capture_output=True, text=True,
                         env=env, cwd=str(worktree), check=False)
    if res.returncode:
        raise Refused(f"reading v4 recipes failed: {res.stderr[-400:]}")
    out = json.loads(res.stdout.strip().splitlines()[-1])
    if not Path(out["file"]).resolve().is_relative_to(Path(worktree).resolve()):
        raise Refused(f"the v4 subprocess imported particlegan from {out['file']}")
    common.verify_checkout(worktree, commit)
    return out["d"]


def field_rows(names, census, v4_dicts, v5_dicts, v5_attrs, v2_dict, defaults):
    """Census rows of the 39 + v2 (SPEC-v5 section 4, corrected); raises Refused on any field failure. Pure."""
    if {k: defaults.get(k) for k in RECIPE_DEFAULTS} != RECIPE_DEFAULTS:
        raise Refused(f"Recipe defaults of the new fields {[defaults.get(k) for k in RECIPE_DEFAULTS]} != "
                      f"{RECIPE_DEFAULTS}")
    rows = []
    for n in names:
        d4, d5 = v4_dicts[n], v5_dicts[n]
        if common.json_sha256(d4) != census[n]["recipe_dict_sha256"]:
            raise Refused(f"{n}: the v4 dict does not hash to its v4 census sha")
        changed = sorted(k for k in d4 if k in d5 and d5[k] != d4[k])
        removed, added = sorted(set(d4) - set(d5)), sorted(set(d5) - set(d4))
        attrs = {k: v5_attrs[n].get(k) for k in RECIPE_DEFAULTS}
        if changed or removed or added or attrs != RECIPE_DEFAULTS:
            raise Refused(f"{n}: not unchanged on {C5[:9]} (changed {changed}, removed {removed}, added {added}, "
                          f"new attributes {attrs})")
        rows.append(dict(name=n, unchanged=True, v4_recipe_dict_sha256=census[n]["recipe_dict_sha256"],
                         recipe_dict_sha256=common.json_sha256(d5)))
    parent = v5_dicts[V2_PARENT]
    if v2_dict.get("name") != V2 or set(parent) - set(v2_dict):
        raise Refused(f"{V2}: name or removed keys {sorted(set(parent) - set(v2_dict))}")
    delta = {k: v2_dict.get(k) for k in set(v2_dict) | set(parent) if k != "name" and v2_dict.get(k) != parent.get(k)}
    if delta != DELTA:
        raise Refused(f"{V2}: delta vs {V2_PARENT} is {delta}, not exactly {DELTA}")
    rows.append(dict(name=V2, unchanged=None, parent=V2_PARENT, delta_vs_parent=DELTA,
                     recipe_dict_sha256=common.json_sha256(v2_dict)))
    return rows


def field(v4c, registry_names):
    """(census rows, v5 registry block) on the configured v5 checkout."""
    from particlegan import Recipe, get_recipe
    import receipt_preh1
    names = list(v4c["candidates"])
    census = {r["name"]: r for r in v4c["census"]}
    v5r = {n: get_recipe(n) for n in names}
    v5_dicts = {n: json.loads(json.dumps(r.to_dict())) for n, r in v5r.items()}
    v5_attrs = {n: {k: getattr(r, k) for k in RECIPE_DEFAULTS} for n, r in v5r.items()}
    defaults = {f.name: f.default for f in dataclasses.fields(Recipe)}
    rows = field_rows(names, census, v4_recipe_dicts(names), v5_dicts, v5_attrs,
                      json.loads(json.dumps(get_recipe(V2).to_dict())), defaults)
    reg = receipt_preh1.recipe_registry()
    want = sorted(set(registry_names) | {V2})
    if V2 in registry_names or reg["names"] != want:
        raise Refused(f"recipe registry delta is not exactly {{{V2}}}: "
                      f"+{sorted(set(reg['names']) - set(registry_names))} -{sorted(set(registry_names) - set(reg['names']))}")
    return rows, reg


# ---------------------------------------------------------------- 6. cards
def v4_cards():
    doc, _ = common.bound_manifest(V4D, common.MANIFEST_SCHEMA_V4)
    out = {}
    for i in CARD_IDS:
        p = V4D / f"{i}.json"
        if common.manifest_entry(doc, p) != _sha(p):
            raise Refused(f"{_rel(p)} is not the card the v4 step-C manifest binds")
        out[i] = p.read_bytes()
    return out


# ---------------------------------------------------------------- declarations
def _receipt(cell_dir):
    return _load(Path(cell_dir) / "host" / "receipt.json")


def expected_recipes(parent_receipts, px_receipts):
    """I2: {identity: {name: resolved recipe}} of every new v5 cell. v2 = its parent's carried v4 receipt.recipe with
    the name and DELTA replaced; PRE x r = r's carried v4 PX receipt.recipe (same host resolution; v2 = parent + DELTA)."""
    v2 = lambda d: dict(d, name=V2, **DELTA)  # noqa: E731
    out = {i: {V2: v2(parent_receipts[i]["recipe"])} for i in V2_IDS}
    out[common.ID_PREH1] = {r: (v2(px_receipts[V2_PARENT]["recipe"]) if r == V2 else px_receipts[r]["recipe"])
                            for r in PREH1_CELLS}
    return out


def preh1_host_recipe(name):
    """The Recipe the real pre-H1 host resolves for ``name`` (review C1: the host's own code, not a copy of its
    options): preh1_host.build_preh1(recipe_name=name, construction_only=True), i.e. get_recipe(name, num_particles,
    z_dim, batch_size from the case, + total_steps when continuous_policy is None), exactly as run_preh1 builds it.
    Builds G, D and the prior in memory only; samples nothing, trains nothing, writes nothing, touches no ledger."""
    import preh1_host
    return preh1_host.build_preh1(recipe_name=name, construction_only=True).recipe


def preh1_resolution_problems(expected, resolve, json_value):
    """[name] of every PRE recipe whose host resolution ``resolve(name)`` (a Recipe), as ``json_value(to_dict())``,
    differs from the frozen expectation ``expected[name]`` ([] = all equal; the comparison is never loosened)."""
    return [r for r, want in expected.items()
            if common.canonical_json(json_value(resolve(r).to_dict())) != common.canonical_json(want)]


def engage_step(v2_recipe, parent_recipe, steps, scale, defaults):
    """First completed step k < steps at which the placement fit-lr scale of v2 differs from the parent's (None if
    never). ``scale`` = particlegan.recipes.placement_lr_scale; recipes are resolved dicts over Recipe defaults."""
    from types import SimpleNamespace
    a, b = SimpleNamespace(**(defaults | v2_recipe)), SimpleNamespace(**(defaults | parent_recipe))
    return next((k for k in range(steps) if scale(a, k) != scale(b, k)), None)


def prefix_control(expected, parent_fps, scale, defaults):
    """I3 prefix-equality control: per 1-D identity, the check steps strictly before the hold engages and (G1D, PX) the
    parent's carried per-check shas there. R8A: none (the centred radial step acts in 2-D from step 0)."""
    out = {common.ID_R8A: dict(checks=[], note="diagnostic only: the centred radial step (2-D) can act from step 0")}
    for i in (*PREFIX_IDS, common.ID_PREH1):
        src = common.ID_PROXY if i == common.ID_PREH1 else i
        want = expected[i][V2]
        parent = {k: v for k, v in want.items() if k not in DELTA} | {"name": V2_PARENT}
        checks = sorted(parent_fps[src]["checks"], key=int)
        steps = max(int(s) for s in checks)
        k = engage_step(want, parent, steps, scale, defaults)
        if k is None:
            raise Refused(f"{i}: the hold never engages within {steps} steps")
        pre = [s for s in checks if int(s) < k]
        entry = dict(checks=pre, engage_step=k)
        if i == common.ID_PREH1:
            entry["source"] = f"the new {V2_PARENT} pre-H1 cell (score_cells.preh1_set_problems)"
        else:
            entry.update(reference_checks={s: parent_fps[src]["checks"][s] for s in pre},
                         source=f"v4/runs/{src}/{V2_PARENT}")
        out[i] = entry
    return out


def candidates_doc(v4c, rows, cand_block, expected, streams, prefix, registry):
    summary = _load(V2_SUMMARY)
    v2_labels = dict(summary["selected_hold_labels"],
                     mechanism="placement_target_table (fit mode), r2: fit-lr hold + centred radial step",
                     mechanism_status="dev gates passed, mechanism unconfirmed (M1 falsified), diagnostic",
                     delta_vs_t4_nash_v3_placement=DELTA,
                     preh1=("no recorded observation before v5; barrier residual: the orchestrator read the law "
                            "(BARRIER-LOG 1, 4)"),
                     label_source=dict(path=_rel(V2_SUMMARY), sha256=_sha(V2_SUMMARY),
                                       note="diagnostic, never a selection input"))
    labels = {V2_PARENT: dict(v4c["labels"][V2_PARENT], preh1_role=REFERENCE_LABEL),
              "t4_nash_v3": dict(preh1_role=REFERENCE_LABEL), "unified_v20": dict(preh1_role=REFERENCE_LABEL),
              V2: v2_labels}
    names = list(v4c["candidates"]) + [V2]
    return dict(schema="competent-baseline-v5-candidates-v1", policy=POLICY_ID, created=CREATED, candidates=names,
                count=len(names), labels=labels,
                rule=("the 39 v4 candidates (unchanged on the v5 checkout: v4 keys equal, none removed, none added; "
                      "the new attributes at their Recipe defaults) plus t4_nash_v3_placement_v2 (parent + exactly "
                      "the declared delta); recipes named explicitly and executed exactly"),
                v4_candidates=dict(path=_rel(V4D / "step-B" / "candidates.json"), sha256=PIN["v4_candidates"],
                                   count=len(v4c["candidates"])),
                added_recipe_keys=[], recipe_defaults=RECIPE_DEFAULTS, checkout=dict(commit=cand_block["commit"]),
                registry=dict(names_sha256=registry["sha256"], count=registry["count"]), census=rows,
                expected_resolved_recipes=expected, stream_references=streams, prefix_control=prefix,
                preh1_cells=PREH1_CELLS,
                preh1_no_cell=("plan (b): the other 36 candidates get no pre-H1 cell; they show 'NOT_RUN (plan b): "
                               "already non-competent via the v4 proxy FAIL' or 'INELIGIBLE (B-1)'"))


def carried_doc(arch):
    """156 entries from the v4 records: 114 v3 cells via v4 + 39 v4 PX + 3 v4 placement cells."""
    recs = _load(O / arch["records"]["path"])
    v4_carried = {(c["identity"], c["candidate"]): c for c in _load(V4D / "step-B" / "carried.json")["cells"]}
    cells = []
    for c in recs["cells"]:
        key = (c["identity"], c["candidate"])
        if c.get("carried"):
            ref = v4_carried.get(key)
            sset, d, label, commit = "v3-via-v4", c["carried_dir"], c["source_label"], common.CARRIED_SOURCE_COMMIT
            if ref is None or ref["dir"] != d or _sha(O / d / "cell.json") != ref["cell_json_sha256"]:
                raise Refused(f"carried v3 cell {key}: not the v4 carried.json entry")
        else:
            sset = "v4-proxy" if c["identity"] == common.ID_PROXY else "v4-placement"
            d, label, commit = f"v4/runs/{c['identity']}/{c['candidate']}", c.get("source_label", C4[:9]), C4
            if label != C4[:9]:
                raise Refused(f"v4 cell {key}: source label {label} != {C4[:9]}")
        if not (O / d / "cell.json").is_file():
            raise Refused(f"carried cell {key}: {d}/cell.json missing")
        cells.append(dict(identity=c["identity"], candidate=c["candidate"], dir=d, set=sset, source_label=label,
                          source_commit=commit, cell_json_sha256=_sha(O / d / "cell.json"),
                          v4_record_json_sha256=common.json_sha256(c), status=c["status"], verdict=c.get("verdict")))
    split = {s: sum(c["set"] == s for c in cells) for s in ("v3-via-v4", "v4-proxy", "v4-placement")}
    if split != {"v3-via-v4": 114, "v4-proxy": 39, "v4-placement": 3}:
        raise Refused(f"carried split {split} != 114 + 39 + 3")
    return dict(schema="competent-baseline-v5-carried-v1", created=CREATED, v4_archive=arch, count=len(cells),
                split=split, cells=sorted(cells, key=lambda c: (c["identity"], c["candidate"])),
                rule=("carried cells are never executed; score_cells.score_carried re-scores each read only and the "
                      "re-score must equal its v4 record on status, verdict, v1, U, binding gate, terminal passes, "
                      "eligibility, robust and diverged step (else INVALID); a v5 cell for a carried key is INVALID"))


def anchors_doc():
    """9 anchors: v4's 6 (reference fingerprints verbatim, re-derived equal from their v3 dirs) + the parent on R8A,
    G1D and PX (fingerprints of the v4 cells)."""
    import score_cells
    v4a = _load(V4D / "step-B" / "anchors.json")
    rows = []
    for a in v4a["anchors"]:
        fp = score_cells.fingerprint(a["identity"], O / a["v3_dir"])
        if score_cells._canon(fp) != score_cells._canon(a["fingerprint"]):
            raise Refused(f"anchor {a['identity']}/{a['candidate']}: the v5 fingerprint of {a['v3_dir']} differs "
                          "from the v4 reference")
        rows.append(dict(a, reference="v4 anchors.json (the v3 values v4 reproduced)"))
    for i in (common.ID_R8A, common.ID_G1D, common.ID_PROXY):
        d = common.V4_ARCHIVE / "runs" / i / V2_PARENT
        fp = score_cells.fingerprint(i, d)
        if fp["status"] != "COMPLETE":
            raise Refused(f"placement anchor {i}: v4 cell is {fp['status']}")
        rows.append(dict(identity=i, candidate=V2_PARENT, v4_dir=_rel(d), v4_cell_json_sha256=_sha(d / "cell.json"),
                         fingerprint=fp, reference="computed at v5 step B from the v4 cell"))
    return dict(schema="competent-baseline-v5-anchors-v1", created=CREATED, anchors=rows, count=len(rows),
                rule=("each anchor is re-run on the v5 checkout (selection/run_selection.py --phase anchors, first) "
                      "and must reproduce its reference fingerprint (status, per-check table/draws shas, initial "
                      "digests, batch sequence, the reference's recipe keys; extra keys only at the Recipe defaults); "
                      "any mismatch makes the selection INVALID and the pre-H1 phases refuse"))


def preh1_doc(st, rederiv):
    card = common.PREH1_DIR / f"{common.ID_PREH1}.json"
    return dict(schema="competent-baseline-v5-preh1-decl-v1", created=CREATED, identity=common.ID_PREH1,
                receipt=dict(path=_rel(common.PREH1_DIR / "FREEZE-RECEIPT.json"), sha256=st["receipt_sha256"]),
                step_b_manifest_sha256=st["step_b_manifest_sha256"], step_c_manifest_sha256=st["step_c_manifest_sha256"],
                card=dict(path=_rel(card), sha256=_sha(card)), check_v2=st["check_v2"], rederivation=rederiv,
                ledger_state=st["ledger"], plan="b", cells=PREH1_CELLS,
                order="anchors first (critique I1), then v2 alone, then the 3 references, then the v2 cells")


def owner_documents(docs=None):
    """{O-relative path: sha256} of every owner document; refuses if one is missing (review C3: never dropped)."""
    docs = OWNER_DOCS if docs is None else docs
    missing = [_rel(p) for p in docs if not Path(p).is_file()]
    if missing:
        raise Refused(f"owner document(s) missing: {missing}")
    return {_rel(p): _sha(p) for p in docs}


def owner_document_problems(recorded, docs=None):
    """Differences between the step-B ``owner_documents`` and the documents now (set of paths, then each sha)."""
    docs = OWNER_DOCS if docs is None else docs
    recorded = recorded or {}
    want = {_rel(p) for p in docs}
    bad = [f"owner_documents set differs: {sorted(set(recorded) ^ want)}"] if set(recorded) != want else []
    return bad + [k for k, v in sorted(recorded.items()) if not (O / k).is_file() or _sha(O / k) != v]


def policy_doc(cand, cards, labels, v2_repo, v2_base):
    v4p = O / "policy" / "policy-calibrated-v4.json"
    return dict(
        schema=common.POLICY_SCHEMA, id=POLICY_ID, created=CREATED,
        supersedes=dict(file=_rel(v4p), sha256=PIN["v4_policy"], note="v4 stays byte for byte"),
        checkouts=dict(
            candidate=cand,
            v4_source=dict(commit=C4, label=C4[:9], role="carried v4 cells and the pre-H1 admission"),
            carried_source=dict(commit=common.CARRIED_SOURCE_COMMIT, label=common.CARRIED_SOURCE_LABEL,
                                role="carried v3 cells (via v4)"),
            v2_repo=dict(path=_rel(v2_repo), base=v2_base, head=C5)),
        gating=[common.ID_R8A, common.ID_G1D, common.ID_PROXY, common.ID_PREH1],
        competent=("exact sustained PASS on api-ring8-acquire-exact AND robust PASS on api-gaussian1d-acquisition-v3 "
                   "AND exact sustained PASS on api-line1d-proxy-exact AND exact sustained PASS on "
                   "api-line1d-preh1-exact"),
        identities={c["id"]: dict(cohort=c.get("cohort"), role=c.get("role")) for c in cards},
        preh1=dict(receipt=PIN["preh1_receipt"], step_b_manifest=PIN["preh1_step_b"],
                   step_c_manifest=PIN["preh1_step_c"], card=PIN["preh1_card"], plan="b", cells=PREH1_CELLS,
                   no_cell_rule="a NO_CELL attempt is moved aside and recorded; one retry is a disclosed second "
                                "ledger line reconciled with the attempt record"),
        labels=labels, carried="156 cells (114 v3 via v4, 39 v4 PX, 3 v4 placement), re-scored read only",
        anchors="9 (v4's 6 + t4_nash_v3_placement x R8A, G1D, PX), run first; any mismatch -> INVALID",
        protocol=dict(seed=common.SEED, device="cpu", threads=1, checks=common.CHECKS, terminal=common.TERMINAL,
                      no_seed_search="one protocol seed (0); no seed-only experiments"),
        selection="rank_v3 order, 4-identity gating tuple (lib/rank_v5.py)",
        h1=dict(run_once=True, requires="a verified SELECTED record (run/run_h1.py verify_selection)",
                locks=["v5/confirmation", "v4/confirmation", "v3/confirmation"], pass_wording=H1_PASS_WORDING),
        owner_documents=owner_documents(),
        decisions=["plan (b) (orchestrator)", "queue order: anchors first (critique I1)"])


def build_all(a):
    """Every step-B check, then {path: bytes} of every step-B output and the manifest extras (nothing written)."""
    cand = candidate_block(a.candidate_worktree, a.candidate_commit)            # I6: before any other import
    bad = prefix_problems()
    if bad:
        raise Refused(bad[0])
    log("checkout_verified", commit=cand["commit"], source_sha256=cand["source_sha256"])
    st = preh1_checks(a.v2_repo, a.v2_base)
    log("preh1_ok", check_v2="ok", receipt=st["receipt_sha256"][:16])
    rederiv = rederivation()
    log("rederivation", **rederiv)
    arch = v4_archive()
    delta = source_delta(a.candidate_worktree)
    receipt = _load(common.PREH1_DIR / "FREEZE-RECEIPT.json")
    v4c = _load(V4D / "step-B" / "candidates.json")
    rows, registry = field(v4c, receipt["recipe_registry"]["names"])
    log("field_ok", candidates=len(rows))
    cards = v4_cards()
    px, pre = json.loads(cards[common.ID_PROXY]), _load(common.PREH1_DIR / f"{common.ID_PREH1}.json")
    keep = lambda c: {k: v for k, v in c["host"]["case"].items() if k not in  # noqa: E731
                      ("id", "kind", "law_sha256", "role", "label_on_pass", "label_on_fail")}
    if keep(px) != keep(pre) or px["host"]["architecture"] != pre["host"]["architecture"]:
        raise Refused("PRE and PX host case resources/architecture differ: PX receipts cannot fix PRE recipes")
    v4runs = common.V4_ARCHIVE / "runs"
    parents = {i: _receipt(v4runs / i / V2_PARENT) for i in V2_IDS}
    pxr = {r: _receipt(v4runs / common.ID_PROXY / r) for r in PREH1_CELLS if r != V2}
    expected = expected_recipes(parents, pxr)
    import score_cells
    from benchmarks.toy_audit import api_run
    from particlegan import Recipe
    from particlegan.recipes import placement_lr_scale
    bad = preh1_resolution_problems(expected[common.ID_PREH1], preh1_host_recipe, api_run.json_value)
    if bad:                                                                    # host resolution on C5 (cross-check)
        raise Refused(f"{bad}: the C5 pre-H1 host-resolved recipe differs from the frozen expectation")
    streams = {i: {V2: dict({k: parents[i]["reproducibility"][k] for k in ("initial_models", "batch_sequence_sha256")},
                            source=f"v4/runs/{i}/{V2_PARENT}")} for i in STREAM_IDS}
    fps = {i: score_cells.fingerprint(i, v4runs / i / V2_PARENT) for i in PREFIX_IDS}
    defaults = {f.name: f.default for f in dataclasses.fields(Recipe) if f.default is not dataclasses.MISSING}
    prefix = prefix_control(expected, fps, placement_lr_scale, defaults)
    cdoc = candidates_doc(v4c, rows, cand, expected, streams, prefix, registry)
    out = {DECL / f"{i}.json": b for i, b in cards.items()}
    out[STEP_B / "candidates.json"] = _dump(cdoc).encode()
    out[STEP_B / "carried.json"] = _dump(carried_doc(arch)).encode()
    out[STEP_B / "anchors.json"] = _dump(anchors_doc()).encode()
    out[STEP_B / "preh1.json"] = _dump(preh1_doc(st, rederiv)).encode()
    card_docs = [json.loads(b) for b in cards.values()] + [pre]
    out[POLICY] = _dump(policy_doc(cand, card_docs, cdoc["labels"], a.v2_repo, a.v2_base)).encode()
    extras = dict(build={k: cand[k] for k in ("worktree", "commit", "source_sha256")}, v4_archive=arch,
                  source_delta=delta, environment=environment(), preh1=dict(receipt=st["receipt_sha256"],
                  check_v2="ok", rederivation="equal"))
    return out, extras


def manifest_b(out, extras):
    files = sorted([*out, V5 / "py-v5.txt"])
    return dict(schema=SCHEMA, step="B", policy=POLICY_ID, created=CREATED, files={_rel(p): _sha(p) for p in files},
                bound_code=bound_code(), unbound_code=list(UNBOUND_CODE),
                owner_documents=owner_documents(),
                declared_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"), **extras)


def write_bound(directory, doc):
    directory = Path(directory)
    (directory / "manifest.json").write_text(_dump(doc))
    (directory / "manifest.sha256").write_text(f"{_sha(directory / 'manifest.json')}  manifest.json\n")
    return _sha(directory / "manifest.json")


def step_b(a):
    if not a.check and (STEP_B / "manifest.json").exists():
        raise Refused("declarations/step-B/manifest.json exists: step B is frozen (use --check)")
    out, extras = build_all(a)
    pre = json.loads(out[STEP_B / "candidates.json"])["preh1_cells"]
    summary = dict(step="B", candidates=json.loads(out[STEP_B / "candidates.json"])["count"],
                   carried=json.loads(out[STEP_B / "carried.json"])["count"],
                   anchors=json.loads(out[STEP_B / "anchors.json"])["count"], preh1_cells=pre, check_v2="ok",
                   rederivation="equal")
    if a.check:
        bad = [_rel(p) for p, b in out.items() if not p.exists() or p.read_bytes() != b]
        try:
            m, _ = common.bound_manifest(STEP_B, SCHEMA)
            bad += [k for s in ("files", "bound_code") for k, v in m[s].items() if not (O / k).is_file() or _sha(O / k) != v]
            bad += ["bound_code set"] if set(m["bound_code"]) != set(bound_code()) else []
            bad += owner_document_problems(m.get("owner_documents"))
        except common.ManifestError as error:
            bad.append(str(error))
        return dict(check="ok" if not bad else "MISMATCH", step="B", mismatches=bad)
    for p, b in out.items():
        if p.exists() and p.read_bytes() != b:
            raise Refused(f"{_rel(p)} exists with different bytes; declarations are frozen")
    for p, b in out.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
    POLICY.with_suffix(".sha256").write_text(f"{_sha(POLICY)}  {POLICY.name}\n")
    man_sha = write_bound(STEP_B, manifest_b(out, extras))
    return dict(summary, policy_sha256=_sha(POLICY), manifest_sha256=man_sha)


# ---------------------------------------------------------------- step C
def step_c_checks(step_b=STEP_B, ledger=None, code=None, *, check=False, docs=None):
    """(step-B manifest, its sha) after the order: step B bound and unchanged -> bound_code equal (I5) -> owner
    documents equal (review C3) -> ledger absent or empty (D7; skipped when ``check``: --step-c --check is repeatable
    after the runs, review C4). Raises Refused. ``code`` and ``docs`` (tests) replace bound_code() and OWNER_DOCS."""
    try:
        b, b_sha = common.bound_manifest(step_b, SCHEMA)
    except common.ManifestError as error:
        raise Refused(f"step B not bound: {error}") from None
    if b.get("step") != "B":
        raise Refused(f"step-B manifest step {b.get('step')!r}")
    changed = [k for k, v in b["files"].items() if not (O / k).is_file() or _sha(O / k) != v]
    if changed:
        raise Refused(f"step-B files changed since step B: {changed[:3]}")
    code = bound_code() if code is None else code
    if code != b.get("bound_code"):
        diff = sorted(k for k in set(code) | set(b.get("bound_code") or {}) if code.get(k) != b["bound_code"].get(k))
        raise Refused(f"bound_code differs from the step-B bound_code (I5): {diff[:5]}")
    docs_bad = owner_document_problems(b.get("owner_documents"), docs)
    if docs_bad:
        raise Refused(f"owner documents changed since step B: {docs_bad[:3]}")
    ledger = Path(ledger or common.PREH1_LEDGER)
    if not check and ledger.exists() and ledger.read_text().strip():
        raise Refused(f"{ledger} is not empty: run_preh1 ran between steps B and C (breach; report it)")
    return b, b_sha


def step_c(check=False):
    if not check and (DECL / "manifest.json").exists():
        raise Refused("declarations/manifest.json exists: step C is frozen (use --step-c --check)")
    b, b_sha = step_c_checks(check=check)
    try:
        _, commit, _ = common.bound_policy_checkout()
        common.ensure_master_on_path()
    except common.CheckoutError as error:
        raise Refused(f"policy/checkout: {error}") from None
    if commit != C5 or common.MASTER_COMMIT_FULL != C5:
        raise Refused(f"the bound policy / verified checkout is not {C5}")
    import gap_v3
    import score_cells
    cards = [DECL / f"{i}.json" for i in CARD_IDS] + [common.PREH1_DIR / f"{common.ID_PREH1}.json"]
    states = {i: gap_v3.card_state(_load(p))[0] for i, p in zip((*CARD_IDS, common.ID_PREH1), cards)}
    if any(s != "ADMITTED" for s in states.values()):
        raise Refused(f"cards not ADMITTED: {states}")
    st = score_cells.preh1_chain_status()
    if st["status"] != "VALID":
        raise Refused(f"pre-H1 chain / receipt: {st['reasons']}")
    if check:
        try:
            c, c_sha, _ = common.freeze_chain()
        except common.ManifestError as error:
            return dict(check="MISMATCH", step="C", freeze_chain=str(error), preh1_chain=st["status"])
        files = [*cards, common.PREH1_DIR / "manifest.json"]
        bad = [_rel(p) for p in files if c["files"].get(_rel(p)) != _sha(p)]
        led = common.PREH1_LEDGER
        lines = sum(1 for x in led.read_text().splitlines() if x.strip()) if led.is_file() else 0
        return dict(check="ok" if not bad else "MISMATCH", step="C", freeze_chain="VALID", preh1_chain=st["status"],
                    mismatches=bad, manifest_sha256=c_sha, frozen_utc=c.get("frozen_utc"), ledger_lines=lines)
    frozen = datetime.now(timezone.utc).isoformat(timespec="seconds")
    doc = dict(schema=SCHEMA, step="C", policy=POLICY_ID, created=CREATED, frozen_utc=frozen,
               files={_rel(p): _sha(p) for p in [*cards, common.PREH1_DIR / "manifest.json"]},
               bound_code=b["bound_code"], admitted=sorted(states), step_b_manifest_sha256=b_sha)
    sha = write_bound(DECL, doc)
    common.freeze_chain()
    return dict(step="C", cards=len(cards), manifest_sha256=sha, frozen_utc=frozen)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--candidate-worktree", type=Path)
    ap.add_argument("--candidate-commit")
    ap.add_argument("--v2-repo", type=Path)
    ap.add_argument("--v2-base", default=C4)
    ap.add_argument("--step-c", action="store_true")
    ap.add_argument("--check", action="store_true", help="compare with the files on disk; write nothing")
    a = ap.parse_args(argv)
    try:
        if a.step_c:
            res = step_c(a.check)
        else:
            if not (a.candidate_worktree and a.candidate_commit and a.v2_repo):
                ap.error("step B needs --candidate-worktree, --candidate-commit and --v2-repo")
            res = step_b(a)
    except Refused as error:
        log("refused", step="C" if a.step_c else "B", check=a.check, reason=str(error))
        print(json.dumps(dict(refused=str(error))), flush=True)
        return 3
    log("done", **res)
    print(json.dumps(res), flush=True)
    return 0 if res.get("check", "ok") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
