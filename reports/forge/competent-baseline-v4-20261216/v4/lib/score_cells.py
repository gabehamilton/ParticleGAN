"""score_cells: score every v4 cell (new and carried) with the frozen cards and write selection/records.json (policy v4).

Policy v4 changes (v4/SPEC-B.md sections 2, 4, 5; every v3 rule below is unchanged unless named here):
  * Gating identities: ring8 acquire, gaussian1d-v3 and the proxy api-line1d-proxy-exact (D5; rank_v4). Proxy tables
    are scored through proxy_law.score_table (the same provenance guard; ``dispatch_score_table``).
  * Gap 2 (card bytes): every card's file sha256 must be the entry of the frozen v4 step-C manifest
    (declarations/manifest.json bound by manifest.sha256). An unbound card makes all its cells INVALID and the
    selection INVALID.
  * Gap 3 (receipt contract): a scored cell's host receipt must carry the card's case id, seed 0, the card's default
    budget (updates == default_updates == the card's default_steps) and the 24 post-update steps ceil(d i / 24); the
    cell records seed 0. Any mismatch is INVALID.
  * Gap 4 (digests): COMPLETE/DIVERGED cells must record the sha of their receipt and of every evidence file (atoms:
    exact-tap.json + exact-tables.npz, hold COMPLETE/PREREQ_FAIL also hold-prerequisite.json; gaussian1d:
    raw-draws.npz + raw-draws.json); the receipt's artifact shas must match the files. Any other status: every
    recorded sha must verify and an existing receipt must be recorded. Missing or mismatched -> INVALID.
  * Provenance: new cells carry the declared checkout label (common.MASTER_COMMIT) and the card's runner sha; carried
    cells carry the v3 source label 03ab6ad13.
  * Carried cells (declarations/step-B/carried.json, bound by the step-B manifest): the 38 v3 presets' ring8
    acquire / gaussian1d / hold cells are re-scored read-only from O/v3/runs with the v4 checks; cell.json sha, the v3
    records.json sha and each v3 record's json sha must match, and the re-scored status/verdict/v1/U/binding
    gate/terminal passes/eligibility/robust/diverged step must equal the v3 record, else that cell is INVALID.
  * Anchors (declarations/step-B/anchors.json): t4_nash_v3, minimal, unified_v20 x {ring8 acquire, gaussian1d}
    re-run on the candidate checkout must reproduce the v3 fingerprints (per-check table / draws sha256, initial
    state, batch sequence, recipe restricted to the v3 keys); any mismatch -> selection INVALID, nothing scored.
  * H1: a cell is scored only when its recorded selection digest equals this selection (records sha excluded, the
    selection json sha and the manifest sha), else INELIGIBLE.

v3 header (kept):
score_cells: score every v3 cell dir with the frozen cards and write selection/records.json (policy v3).

Binding: rulings 1-3 (exact scoring of the served atom table; frozen cards), D4 (exact sustained PASS for atoms,
robust pass for gaussian1d, v1 + binding gate beside every verdict), D5 (BLOCKED/INELIGIBLE/ERROR/PREREQ_FAIL and
other non-numerical outcomes carry no numbers and are never FAIL), D7 (ring8 acquire gating, hold stability only,
the recipe named explicitly), D1 (H1 is a confirmation stage, "not confirmed at seed 0" on an exact FAIL).
Spec: v3/SPEC-A.md sections 5.2-5.3.

    python lib/score_cells.py [--runs DIR] [--cards DIR] [--card ID=PATH ...] [--out PATH] [--log PATH]

Cell layout read (tolerant of missing optional fields; documented in BUILD-NOTES.md, section B5):
    runs/<identity>/<recipe>/cell.json                       status + optional shas (runner authority on status)
    runs/<identity>/<recipe>/host/receipt.json               master run_case receipt (protocol, recipe, runtime)
    atoms:      exact-tables.npz (keys step{S}) + exact-tap.json (checks: step, table_sha256, served_source, ...)
    continuous: raw-draws.npz (step{S}_view0_samples, (4096, 1)) + raw-draws.json
Atom tables are scored only through exact_eval.score_table (sha + shape provenance guard). Prefix runs (protocol not
complete) are never scored with any threshold.

Fixer hardening (step A review): a COMPLETE cell needs its host receipt with default_protocol_complete True, 24
post-update metric steps ending at the default budget (R3-7); an exact cell needs a CLOSED tap whose every recorded
check re-verifies its served-law pins and membership (R4-7, lib/served_pins.py); the cell's identity and every
recorded recipe name must match its directory, and a hold cell's prerequisite card must be the acquire card being
scored (R5-5); an H1 cell without a matching selection is INELIGIBLE (R3-2). Admission is gap_v3.card_state (R5-2).

Amendment B-0 (DIVERGED, a numerical FAIL): a runner DIVERGED cell is re-verified, never passed through: identity,
recipe names and file shas; host receipt ERROR stopped at update S of the full declared protocol (a prefix stays
INCOMPLETE); every protocol check before S recorded; the tap document under the DIVERGED exemption
(served_pins.tap_document_failures(..., diverged=True): ordinary pins + membership on every earlier check, the LAST
check non-finite at S with verified pins and membership null); the recorded table at S re-scored through
score_table must be invalid for a non-finite reason (and fail gap_v3.validity_ok). gaussian1d: the reproduced raw
draws at S (sha re-checked) must be non-finite, fail validity through the repo scorer, and master's non-finite
refusal must head the receipt. Record: status DIVERGED, verdict FAIL, fail_kind diverged_nonfinite, diverged_step
S, no v1/U/exceedance. Any re-verification failure is INVALID.
Fixer (B-0): the receipt head must be the recorded stop under served_pins.stop_marker_failures (the runner's rule
too). In-update stop (last record stopped_by "step": the host's step() raised inside update S+1 and the post-failure
read at completed update S is non-finite with verified pins): S need not be a protocol check, every protocol check
<= S must be observed and recorded before the stop record, the receipt head must be exactly the recorded exception,
and the record carries stop_kind "in_update" + stopped_in_update S+1 (check stops: stop_kind "protocol_check").

Amendment B-1 (INELIGIBLE candidates): INELIGIBLE (candidate level): a BLOCKED gating pure-atom cell whose pin
failure is a declared served-law configuration (DV12/latent perturbation, routed row control, non-particle prior,
output postprocessing) is outside the cohort: excluded from the competence determination and listed in the scope
line, never FAIL and never undetermined. A runtime pin failure (membership, served state, serve call) stays BLOCKED
and leaves competence undetermined. Concretely (``blocked_eligibility``, ring8 acquire and hold cells; the hold
identity is non-gating, so its eligibility is recorded but never affects competence): the cell status stays BLOCKED
(D7) and the record gains a separate ``eligibility`` field:
  * INELIGIBLE only if (a) every pin failure the tap recorded (exact-tap.json ``blocked_failures``) is config-class
    under served_pins.classify_pin_failures (re-classified here; recorded classes that disagree are INVALID), (b) the
    master recipe declaration of the DIRECTORY recipe (``particlegan.get_recipe(name).to_dict()``) independently
    implies a config failure among the recorded categories and contradicts none of the recipe-level ones
    (served_pins.recipe_implied_config: continuous_policy not None, row_policy routed, prior_kind != 'particles',
    prior_code_law != 'table'), and (c) the evidence verifies: identity and every recorded recipe name (cell, receipt,
    tap document) equal the directory's, recorded shas match and cover exact-tap.json, the tap document is a BLOCKED
    ExactTap record blocked at its first check with blocked_reason = the joined failures, the failures re-derive
    exactly from the recorded pins (served_pins.tap_pin_failures) and the recorded recipe pins equal the declaration.
    The cell's own claim is never trusted alone.
  * (a) holds but (b) does not -> INVALID ("blocked reason not implied by the recipe declaration"); a (c) failure ->
    INVALID.
  * otherwise (a runtime or unrecognised pin failure, a mixed config + runtime list, no recorded failure list, a
    non-tap BLOCK) -> eligibility UNDETERMINED: the cell stays BLOCKED and leaves competence undetermined.

Fixer (B-1) (review of amendment B-1):
  * (c) also needs the sha-bound host receipt of a first-check BLOCK: receipt ERROR with completed_updates 0, no
    observation, no complete protocol and the head "API execution or metric error: TapPinError: <blocked_reason>";
    cell.json with no update/observation step, execution status = the receipt's, never scored (finding 4).
  * Extension awaiting main-session ratification (finding 1, e22_routed): master GANTrainer refuses to BUILD a
    routed-row recipe before any fixture exists, so the tap cannot read a pin. A tap record with blocked_source
    "master_build_refusal" (served_pins.BUILD_REFUSALS) is verified by re-derivation: the receipt head is EXACTLY the
    declared refusal (which must occur verbatim in the master source), zero updates, no observation, no resolved
    recipe, a never-attached tap (no pins, case, recipe, check or table), and the failure list equals
    served_pins.build_refusal_failures(head, get_recipe(name) declaration); the declared recipe it records equals the
    master declaration. (a)/(b) apply unchanged (the refusal message is config-class "routed"; the declaration must
    imply routed rows). Any other build exception stays ERROR (undetermined), never BLOCKED or INELIGIBLE.
  * The field is the frozen candidate set (``load_frozen_candidates``, declarations/step-B/candidates.json by path and
    sha256, checked against the step-B manifest beside it; finding 2): a frozen candidate with no cell is
    undetermined, a scored candidate outside the set is never selectable, no bound set -> selection BLOCKED. Records
    gain ``candidate_set`` and ``integrity`` (every INVALID cell, so an INVALID gating cell of an INELIGIBLE candidate
    is never hidden; finding 3) and ``scope_ineligible.other_gating``.

Fixer (B-1 review), integrity hardening (no declared rule changes; each closes a forgery that could reach INELIGIBLE
or BOUND):
  * sha binding: a recorded sha name must be a bare file name resolved with the scorer's own finder (``_find``); a
    subpath / '..' / absolute name is INVALID; blocked_eligibility checks the sha of the exact bytes it parses (tap
    document and host receipt).
  * a first-check BLOCK leaves no other evidence: cell.json records no divergence, no tap check, no exact tables, no
    hold prerequisite and no raw draws, no file map names such a file, none exists in the cell dir; the tap document
    has no tables file, diverged_step or host refusal (``_no_evidence_beyond_block``).
  * the BLOCK is on the declared 256-row host: tap rows, recorded pins rows and serve_call.n all equal common.ROWS.
  * the frozen candidate set needs the step-B manifest.json beside it (schema, files entry with the same sha) and a
    manifest.sha256 that matches it; a missing manifest is INVALID, never BOUND.
  * a scored candidate outside the frozen set is not passed to rank_v3.select / pareto_layers (declared text: the
    outcome ranges over the eligible candidates of the frozen field), so it cannot turn NO_COMPETENT into UNDETERMINED.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from pathlib import Path

import numpy as np

LIB = Path(__file__).resolve().parent
for p in (str(LIB), str(LIB.parent)):
    if p not in sys.path:
        sys.path.insert(0, p)
import common  # noqa: E402
import gap_v3  # noqa: E402
import rank_v3  # noqa: E402
import rank_v4  # noqa: E402
import served_pins  # noqa: E402

SCHEMA = "competent_baseline_v4_records"
ROLES = {common.ID_R8A: "gating", common.ID_G1D: "gating", common.ID_PROXY: "gating (proxy 1-D table, D5)",
         common.ID_R8H: "stability (non-gating)", common.ID_H1: "confirmation stage"}
ORDER = [common.ID_R8A, common.ID_G1D, common.ID_PROXY, common.ID_R8H, common.ID_H1]
GATING = rank_v4.GATING
CARRIED_IDS = (common.ID_R8A, common.ID_G1D, common.ID_R8H)
MANIFEST_SCHEMA_V4 = "competent-baseline-v4-manifest-v1"
DECL = common.V4 / "declarations"
STEP_B = DECL / "step-B"
NON_NUMERIC = tuple(o for o in common.OUTCOMES                     # B-0: DIVERGED is a numerical FAIL
                    if o not in ("PASS", "FAIL") + common.NUMERICAL_FAIL_STATUSES)
MASTER_NONFINITE_REFUSAL = served_pins.MASTER_NONFINITE_REFUSAL   # api_vectors.py:817
SCOPE = ("D7 scope: exact verdicts cover the pure-atom served cohort only, measured through the output-only tap with "
         "the recipe named explicitly; ring8 and proxy ids are toy-audit identities outside the Forge board; the proxy "
         "api-line1d-proxy-exact is a gating 1-D table identity whose law differs from H1 (D5); gaussian1d stays "
         "sampled with n frozen and its robust pass is a competent-baseline rule with no Forge parity; H1 is a "
         "competent-baseline confirmation stage, never a Forge holdout.")
UNCERTAINTY = "seed-0 training path; uncertainty is within-window movement (atoms) / eval draws (continuous)"
ELIGIBILITY_IDS = (common.ID_R8A, common.ID_R8H)     # B-1: pure-atom ring8 identities (acquire gating, hold recorded)
INELIGIBLE, UNDETERMINED = "INELIGIBLE", "UNDETERMINED"
RECIPE_PIN_FIELDS = (("recipe_continuous_policy", "continuous_policy"), ("recipe_row_policy", "row_policy"),
                     ("recipe_prior_kind", "prior_kind"))
MANIFEST_NAMES = ("manifest.json", "MANIFEST.json", "manifest.sha256", "MANIFEST.sha256")


# ---------------------------------------------------------------- small helpers
class Log:
    def __init__(self, path=None):
        self.f = None
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            self.f = open(path, "a")

    def __call__(self, event, **kw):
        if self.f:
            self.f.write(json.dumps(jsonable(dict(t=round(time.time(), 3), event=event, **kw))) + "\n")
            self.f.flush()


def jsonable(x):
    """JSON-safe copy: tuples -> lists, non-finite floats -> 'inf'/'-inf'/'nan' strings, numpy -> python."""
    return gap_v3._jsonable(x)


def _find(cell_dir, name):
    for p in (cell_dir / name, cell_dir / "host" / name):
        if p.exists():
            return p
    return None


def _first(d, *keys):
    for k in keys:
        if isinstance(d, dict) and d.get(k) is not None:
            return d[k]
    return None


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v


def _master():
    """Master on sys.path for read-only imports; no bytecode is written into the master worktree."""
    sys.dont_write_bytecode = True
    return common.ensure_master_on_path()


# ---------------------------------------------------------------- cards
def load_manifest(card_dir):
    """The frozen step-C manifest of ``card_dir`` (v4 gap fix 2): {status BOUND|INVALID, path, sha256, files,
    bound_code, reason}. BOUND needs manifest.json bound by manifest.sha256 and the v4 schema."""
    card_dir = Path(card_dir)
    try:
        doc, sha = common.bound_manifest(card_dir, MANIFEST_SCHEMA_V4)
    except common.ManifestError as e:
        return dict(status="INVALID", path=str(card_dir / "manifest.json"), sha256=None, reason=str(e), doc=None)
    if doc.get("step") != "C":
        return dict(status="INVALID", path=str(card_dir / "manifest.json"), sha256=sha, doc=None,
                    reason=f"manifest step {doc.get('step')!r} != 'C' (cards are frozen in step C)")
    return dict(status="BOUND", path=str(card_dir / "manifest.json"), sha256=sha, reason=None, doc=doc)


def load_cards(card_dir=None, overrides=None):
    """({identity: {'card', 'path', 'sha256', 'bound', 'bound_reason'}}, manifest). Gap fix 2: every card's file sha
    must equal its entry in the frozen step-C manifest of ``card_dir``; an override path must be listed there too."""
    card_dir = Path(card_dir) if card_dir else DECL
    paths = {i: card_dir / f"{i}.json" for i in ORDER}
    paths.update({k: Path(v) for k, v in (overrides or {}).items()})
    manifest = load_manifest(card_dir)
    out = {}
    for i, p in paths.items():
        if p.exists():
            card = json.loads(p.read_text())
            if card.get("id") not in (None, i):
                raise gap_v3.CardError(f"{p}: card id {card.get('id')} is not {i}")
            card.setdefault("id", i)
            sha = common.sha256_file(p)
            if manifest["status"] != "BOUND":
                bound, why = False, f"no bound step-C manifest ({manifest['reason']})"
            else:
                rec = common.manifest_entry(manifest["doc"], p)
                bound = rec == sha
                why = None if bound else f"card sha256 {sha[:16]} != manifest entry {str(rec)[:16]}"
            out[i] = dict(card=card, path=str(p), sha256=sha, bound=bound, bound_reason=why)
    return out, {k: v for k, v in manifest.items() if k != "doc"} | dict(
        bound_code=(manifest.get("doc") or {}).get("bound_code") or {})


def card_state(card):
    """('ADMITTED'|'NOT_ADMITTED'|'NOT_FROZEN', reason): gap_v3.card_state, the one D5 admission rule shared with
    every runner (fixer finding R5-2)."""
    return gap_v3.card_state(card)


def dispatch_score_table(identity, table, table_sha256, w=None):
    """The provenance-guarded exact scorer of ``identity``: proxy_law.score_table for the proxy, exact_eval.score_table
    otherwise (both refuse dicts, wrong shapes, non-float32 values and sha mismatches)."""
    if identity == common.ID_PROXY:
        import proxy_law
        return proxy_law.score_table(identity, table, table_sha256, w)
    import exact_eval
    return exact_eval.score_table(identity, table, table_sha256, w)


# ---------------------------------------------------------------- gap fixes 3 and 4 + provenance (v4)
def card_case(card):
    """(case id, default_steps) the card declares: host.master_case + master_case_declaration (ring8, gaussian1d) or
    host.case (H1, proxy). Raises _Reject INVALID if the card declares neither."""
    host = card.get("host") or {}
    if host.get("master_case"):
        return host["master_case"], (host.get("master_case_declaration") or {}).get("default_steps")
    case = host.get("case") or {}
    if case.get("id"):
        return case["id"], case.get("default_steps")
    raise _Reject("INVALID", f"{card.get('id')}: card declares no case (host.master_case / host.case.id)")


def declared_steps(default):
    """The 24 post-update check steps ceil(d i / 24), i = 1..24 (the cards' check_rule)."""
    return [-(-int(default) * i // common.CHECKS) for i in range(1, common.CHECKS + 1)]


def receipt_contract(identity, card, cell, receipt, *, complete=True):
    """Gap fix 3: the host receipt runs the card's case at seed 0 with the card's full budget and the declared check
    steps; the cell records seed 0. Raises _Reject INVALID naming the first mismatch."""
    case_id, default = card_case(card)
    problems = []
    rc = (receipt or {}).get("case") or {}
    if rc.get("id") != case_id:
        problems.append(f"receipt case {rc.get('id')!r} != card case {case_id!r}")
    if (receipt or {}).get("seed") != common.SEED:
        problems.append(f"receipt seed {(receipt or {}).get('seed')!r} != {common.SEED}")
    if cell.get("seed", (cell.get("inputs") or {}).get("seed")) != common.SEED:
        problems.append(f"cell seed {cell.get('seed')!r} != {common.SEED}")
    proto = (receipt or {}).get("protocol") or {}
    if default is None or proto.get("default_updates") != default:
        problems.append(f"receipt default_updates {proto.get('default_updates')!r} != card default_steps {default!r}")
    if complete and proto.get("updates") != default:
        problems.append(f"receipt updates {proto.get('updates')!r} != card default_steps {default!r}")
    if cell.get("default_steps") not in (None, default):
        problems.append(f"cell default_steps {cell.get('default_steps')!r} != card default_steps {default!r}")
    if default is not None:
        post = [int(x) for x in proto.get("metric_evaluation_steps") or [] if isinstance(x, int) and x > 0]
        if post != declared_steps(default):
            problems.append(f"receipt metric steps {post[:2]}..{post[-1:]} != ceil({default} i / 24)")
    if problems:
        raise _Reject("INVALID", "receipt contract (gap 3): " + "; ".join(problems))


REQUIRED_EVIDENCE = {"atoms": ("exact-tap.json", "exact-tables.npz"), "continuous": ("raw-draws.npz", "raw-draws.json")}


def required_digests(identity, card, cell_dir, cell, status):
    """Gap fix 4. Returns the number of shas verified; raises _Reject INVALID on a missing or mismatched digest.
    COMPLETE / DIVERGED: receipt + every evidence file of the cohort (hold COMPLETE/PREREQ_FAIL also the
    prerequisite record) must be recorded and match. Any status: every recorded sha must verify, a receipt present in
    the cell dir must be recorded, and the receipt's artifact shas must match the files beside it."""
    ok, n, problems = _verify_shas(cell_dir, cell)
    rp = _find(cell_dir, "receipt.json")
    if rp is not None and not _receipt_sha(cell):
        problems.append("host receipt present but its sha is not recorded")
    need = []
    if status in ("COMPLETE", "DIVERGED"):
        if not _receipt_sha(cell) or rp is None:
            problems.append("no recorded, present host receipt")
        need += list(REQUIRED_EVIDENCE[card.get("cohort", "atoms")])
    if identity == common.ID_R8H and status in ("COMPLETE", "PREREQ_FAIL"):
        need.append("hold-prerequisite.json")
    names = _recorded_sha_names(cell)
    missing = [f for f in need if f not in names]
    if missing:
        problems.append(f"no recorded sha for {missing}")
    if rp is not None:
        try:
            receipt = json.loads(rp.read_text())
        except ValueError as e:
            raise _Reject("INVALID", f"host receipt unreadable: {e}") from None
        for name, art in ((receipt or {}).get("artifacts") or {}).items():
            sha = art.get("sha256") if isinstance(art, dict) else None
            path = rp.parent / name
            if not _bare_name(name) or not isinstance(sha, str) or not path.is_file():
                problems.append(f"receipt artifact {name!r}: missing file or sha")
                continue
            n += 1
            if common.sha256_file(path) != sha:
                problems.append(f"receipt artifact {name}: sha mismatch")
    if problems:
        raise _Reject("INVALID", "digests (gap 4): " + "; ".join(problems[:4])
                      + (f" (+{len(problems) - 4} more)" if len(problems) > 4 else ""))
    return n


def provenance(identity, card, cell, *, carried, bound_code=None):
    """Execution provenance: the source label (carried: 03ab6ad13; new: the declared checkout) and the runner sha the
    card binds (H1: the v4 run_h1.py sha in the step-C manifest's bound_code; proxy: also the proxy host class).
    Raises _Reject INVALID."""
    label = common.CARRIED_SOURCE_LABEL if carried else common.MASTER_COMMIT
    if cell.get("master_commit") != label:
        raise _Reject("INVALID", f"cell master_commit {cell.get('master_commit')!r} != expected source {label!r} "
                                 f"({'carried v3 cell' if carried else 'declared v4 checkout'})")
    runner = (cell.get("runner") or {}).get("source_sha256")
    if identity == common.ID_H1:
        want = (bound_code or {}).get("v4/run/run_h1.py")
    else:
        want = (card.get("host") or {}).get("runner_sha256")
    if not want or runner != want:
        raise _Reject("INVALID", f"runner sha {str(runner)[:16]} != bound runner sha {str(want)[:16]}")
    if identity == common.ID_PROXY and cell.get("host_class") != "proxy_host.ProxyFixture":
        raise _Reject("INVALID", f"proxy cell host_class {cell.get('host_class')!r} is not proxy_host.ProxyFixture")


# ---------------------------------------------------------------- gaussian1d scorers
def g1d_spec(card):
    """Scalar Gaussian law of the continuous identity: card['law'] (means/covariances) or the master case spec."""
    law = card.get("law") or {}
    if "means" in law and "covariances" in law:
        return dict(law, source="card")
    _master()
    from benchmarks.toy_audit.api_gaussian1d import list_cases
    spec = list_cases()[0]["spec"]
    return dict(spec, source="master api-gaussian1d-acquisition case")


def g1d_scorer(spec):
    """Master gaussian1d_quality.score_samples on one (N, 1) draw (the repo evaluator, used for observed metrics)."""
    _master()
    from benchmarks.toy_audit.gaussian1d_quality import score_samples
    clean = dict(kind="gaussian_mixture", masses=[1.0])
    clean.update({k: v for k, v in spec.items() if k != "source"})
    return lambda x: score_samples(np.asarray(x), clean)


def g1d_batch_scorer(spec):
    """Batched form of gaussian1d_quality.score_samples for the bootstrap: (b, N, 1) -> {metric: (b,)}.
    Same float64 operations per row (sort, ndtr, max, 1-D mean/std), so it is bitwise equal to the repo scorer
    (tested on synthetic draws)."""
    from scipy.special import ndtr
    mean = float(spec["means"][0][0])
    sigma = math.sqrt(float(spec["covariances"][0][0][0]))

    def score(X):
        X = np.asarray(X, dtype=np.float64)
        if X.ndim == 3:
            if X.shape[2] != 1:
                raise ValueError("gaussian1d samples must have shape (N, 1)")
            X = X[..., 0]
        b, n = X.shape
        out = {k: np.full(b, np.nan) for k in ("mean_error_sigma", "std_ratio", "cdf_ks", "mean", "std")}
        out["sample_count"] = np.full(b, float(n))
        fin = np.isfinite(X)
        out["finite_fraction"] = fin.mean(1) if n else np.zeros(b)
        S = np.sort(X, axis=1)
        ranks = np.arange(n, dtype=np.float64) / n
        with np.errstate(invalid="ignore"):
            cdf = ndtr((S - mean) / sigma)
            ks = np.maximum(np.max(cdf - ranks, axis=1), np.max(ranks + 1 / n - cdf, axis=1))
        for j in np.flatnonzero(fin.all(1)):
            row = S[j]
            m, s = float(row.mean()), float(row.std())
            out["mean"][j], out["std"][j] = m, s
            out["mean_error_sigma"][j] = abs(m - mean) / sigma
            out["std_ratio"][j] = s / sigma
            out["cdf_ks"][j] = float(ks[j])
        return out
    return score


# ---------------------------------------------------------------- cohort key
def cohort_key(identity, card, receipt, cell, served_sources=None):
    rec = (receipt or {}).get("recipe") or cell.get("recipe") or cell.get("resolved_recipe") or {}
    case = (receipt or {}).get("case") or {}
    if card.get("cohort") == "atoms":
        law = "atoms(table)"
    else:
        cp = rec.get("continuous_policy")
        sl = cell.get("served_law") or cell.get("observed_served_law") or {}
        obs = sl.get("last") if isinstance(sl.get("last"), dict) else sl
        law = f"continuous:{cp}" if cp else f"prior:{rec.get('prior_kind')}"
        if obs:
            cls = str(_first(obs, "prior_class", "class", "kind")).rsplit(".", 1)[-1]
            law += f"|observed={cls}|dv12={_first(obs, 'dv12', 'DV12', 'dv12_on')}"
            if obs.get("served_source"):
                law += f"|served={obs['served_source']}"
            if sl.get("constant") is False:
                law += "|served_law_changed"
    sampling = str(case.get("sampling", "")).lower()
    serving = "ema" if (" ema" in f" {sampling}" and "no ema" not in sampling) else "live"
    device = str(((receipt or {}).get("runtime") or {}).get("device") or "cpu").split(":")[0]
    noise = ("clean" if card.get("cohort") == "atoms" or re.search(r"output_noise\s*=\s*false", sampling)
             else "undeclared")
    parts = [identity, f"law={law}", f"sa={rec.get('serve_average')}", serving, f"served_noise={noise}", device]
    if served_sources:
        parts.append("served=" + "+".join(sorted(set(served_sources))))
    return "|".join(parts)


# ---------------------------------------------------------------- one cell
def _bad(identity, recipe, status, reason, **kw):
    return dict(identity=identity, candidate=recipe, status=status, reason=reason, **kw)


FILE_MAP_KEYS = ("files", "tap_files", "tap_files_sha256", "file_sha256", "tap_shas")   # B4 run_h1: tap_files_sha256


def _bare_name(name):
    """Fixer (B-1 review, sha binding): a recorded sha name must be a bare file name (no path separator, no '.'/'..',
    not absolute), so the file whose sha is verified is the file the scorer reads (both resolve through ``_find``)."""
    return (isinstance(name, str) and name not in ("", ".", "..") and "/" not in name and "\\" not in name
            and Path(name).name == name)


def _recorded_sha_pairs(cell):
    """Every (name, sha) pair cell.json records: its file maps (FILE_MAP_KEYS) and the tap / raw-draws / hold
    prerequisite entries. Names are returned as recorded (``_verify_shas`` refuses a name that is not bare)."""
    pairs = []
    for k in FILE_MAP_KEYS:
        if isinstance(cell.get(k), dict):
            pairs.extend(cell[k].items())
    tap, raw, pre = cell.get("tap") or {}, cell.get("raw_draws") or {}, cell.get("hold_prerequisite") or {}
    for name, sha in [(tap.get("exact_tap_json"), tap.get("exact_tap_json_sha256")),
                      (tap.get("exact_tables_npz"), tap.get("exact_tables_npz_sha256")),
                      (raw.get("file"), raw.get("sha256")), (raw.get("meta"), raw.get("meta_sha256")),
                      (pre.get("file"), pre.get("sha256"))]:
        if name and sha:
            pairs.append((name, sha))
    return list(dict.fromkeys((n, s) for n, s in pairs if isinstance(s, str)))


def _receipt_sha(cell):
    return _first(cell, "host_receipt_sha256", "receipt_sha256") or _first(cell.get("host") or {}, "receipt_sha256")


def _verify_shas(cell_dir, cell):
    """Verify every file sha recorded in cell.json. Returns (ok, n_verified, problems).
    Fixer (B-1 review): every recorded name must be a bare file name resolved with the same finder the scorer reads
    with (``_find``: the cell dir, then host/); a subpath, '..' or absolute name is a problem (it could bind a decoy
    while the scorer reads the unbound file). Every recorded pair is checked (two different shas recorded for one name
    cannot both match)."""
    problems, n = [], 0
    rs = _receipt_sha(cell)
    rp = _find(cell_dir, "receipt.json")
    if rs and rp:
        n += 1
        if common.sha256_file(rp) != rs:
            problems.append("host receipt sha mismatch")
    for name, sha in _recorded_sha_pairs(cell):
        if not _bare_name(name):
            problems.append(f"{name!r}: recorded sha name is not a bare file name (path separators, '.', '..' and "
                            "absolute paths are refused)")
            continue
        p = _find(cell_dir, name)
        if p is None:
            problems.append(f"{name}: recorded but missing")
            continue
        n += 1
        if common.sha256_file(p) != sha:
            problems.append(f"{name}: sha mismatch")
    return not problems, n, problems


def _read_json_bytes(path, what):
    """(parsed JSON, raw bytes) of one read, so the sha checked later is the sha of the bytes parsed."""
    try:
        data = Path(path).read_bytes()
        return json.loads(data), data
    except (OSError, ValueError) as e:
        raise _Reject("INVALID", f"{what} unreadable: {type(e).__name__}: {e}") from None


def _require_bound(data, what, shas, bad):
    """Fixer (B-1 review): the bytes the scorer parsed must have one of the sha256 values cell.json records for that
    file (the bytes verified are the bytes parsed). Raises ``bad`` otherwise."""
    if not shas or hashlib.sha256(data).hexdigest() not in set(shas):
        raise bad(f"{what}: the parsed bytes do not match the sha recorded in cell.json")


class _Reject(Exception):
    """A cell that cannot be scored: (status, reason) with no numbers (never FAIL)."""

    def __init__(self, status, reason):
        super().__init__(reason)
        self.status, self.reason = status, reason


def _protocol_steps(receipt):
    """The 24 post-update metric steps of a complete default protocol (fixer finding R3-7). Raises _Reject: no
    receipt -> INVALID; default_protocol_complete not True -> INCOMPLETE; a protocol without metric steps, with a
    step count other than common.CHECKS, a last step other than the default budget, or updates != default -> INVALID.
    There is no 'all recorded steps' fallback."""
    if receipt is None:
        raise _Reject("INVALID", "COMPLETE cell without a host receipt (protocol completeness unverifiable)")
    if receipt.get("default_protocol_complete") is not True:
        raise _Reject("INCOMPLETE", "default protocol not complete (prefix runs are never scored)")
    return _declared_protocol(receipt)


def _declared_protocol(receipt):
    """The declared full protocol's 24 post-update metric steps (no completeness requirement; amendment B-0 uses it
    for a run the recipe's own output stopped). Raises _Reject INVALID on any protocol defect."""
    proto = receipt.get("protocol")
    if not isinstance(proto, dict):
        raise _Reject("INVALID", "host receipt has no protocol block")
    steps = proto.get("metric_evaluation_steps")
    default = proto.get("default_updates", (receipt.get("case") or {}).get("default_steps"))
    try:
        post = [int(x) for x in steps if int(x) > 0]
        default = int(default)
        updates = int(proto.get("updates"))
    except (TypeError, ValueError):
        raise _Reject("INVALID", "receipt protocol lacks metric_evaluation_steps / default_updates / updates") from None
    if updates != default:
        raise _Reject("INVALID", f"protocol.updates {updates} != default budget {default}")
    if post != sorted(set(post)) or len(post) != common.CHECKS or post[-1] != default:
        raise _Reject("INVALID", f"protocol metric steps {post[:2]}..{post[-1:]} ({len(post)} post-update) are not "
                                 f"{common.CHECKS} increasing checks ending at update {default}")
    return post, "receipt protocol.metric_evaluation_steps (24 post-update checks, verified)"


def _compact_check(card, step, metrics, ck):
    keep = {g["metric"] for g in card["gates"]} | {s["metric"] for s in gap_v3.structural_entries(card)}
    keep |= {"valid", "rows", "sum_w", "sample_count", "finite_fraction"}
    return dict(step=step, key=ck["key"], max_e=ck["max_e"], passed=ck["passed"], binding=ck["binding"], e=ck["e"],
                metrics={k: metrics.get(k) for k in sorted(keep) if k in metrics})


def score_atoms(identity, recipe, cell_dir, card, cell, receipt, score_table, steps, steps_src):
    tap_p, tab_p = _find(cell_dir, "exact-tap.json"), _find(cell_dir, "exact-tables.npz")
    if tap_p is None or tab_p is None:
        return _bad(identity, recipe, "INVALID", "COMPLETE cell without exact-tap.json / exact-tables.npz")
    tap = json.loads(tap_p.read_text())
    # Re-verify the tap record (fixer finding R4-7): a known schema, status CLOSED, no blocked/error, and every
    # recorded check's served-law pins and membership hold. The runner's COMPLETE status is not trusted alone.
    problems = served_pins.tap_document_failures(tap, int(card.get("rows") or common.ROWS))
    if problems:
        return _bad(identity, recipe, "INVALID", "exact tap not verified: " + "; ".join(problems[:3])
                    + (f" (+{len(problems) - 3} more)" if len(problems) > 3 else ""))
    checks = tap[served_pins.CHECK_LIST_KEY[tap["schema"]]]
    by_step = {int(c["step"]): c for c in checks}
    missing = [s for s in steps if s not in by_step]
    if missing:
        return _bad(identity, recipe, "INCOMPLETE", f"tap has no table for metric steps {missing}")
    z = np.load(tab_p)
    scored = []
    for s in steps:
        c = by_step[s]
        key = c.get("table_key") or f"step{s}"
        if key not in z.files:
            return _bad(identity, recipe, "INVALID", f"exact-tables.npz has no {key}")
        try:
            m = score_table(identity, z[key], c["table_sha256"])
        except ValueError as e:
            return _bad(identity, recipe, "INVALID", f"step {s}: score_table refused the table: {e}")
        scored.append(dict(step=s, metrics=m, served_source=c.get("served_source")))
    res = rank_v3.exact_sustained(card, scored)
    if res["status"] != "COMPLETE":
        return _bad(identity, recipe, res["status"], res["reason"])
    all_ck = [rank_v3.check_key(card, c["metrics"]) for c in scored]
    window_sources = [c["served_source"] for c in scored if c["step"] in res["steps"] and c["served_source"]]
    tap_meta = {k: tap.get(k) for k in ("tap_source_sha256", "master_commit") if isinstance(tap, dict)}
    return dict(identity=identity, candidate=recipe, status="COMPLETE", verdict=res["verdict"], kind="exact",
                v1=res["v1"], v1_e=res["v1_e"], v1_step=res["v1_step"], binding_gate=res["binding_gate"],
                terminal_passes=res["terminal_passes"], terminal_steps=res["steps"], U=res["U"],
                uncertainty=res["uncertainty"], tables_verified=len(scored), metric_steps_source=steps_src,
                served_sources=sorted(set(window_sources)),
                cohort=cohort_key(identity, card, receipt, cell, window_sources), tap=tap_meta,
                checks=[_compact_check(card, c["step"], c["metrics"], k) for c, k in zip(scored, all_ck)])


def score_continuous(identity, recipe, cell_dir, card, cell, receipt, spec, steps, steps_src):
    raw_p = _find(cell_dir, "raw-draws.npz")
    if raw_p is None:
        return _bad(identity, recipe, "INVALID", "COMPLETE cell without raw-draws.npz (no stored raw eval draws)")
    z = np.load(raw_p)
    suffix = "_view0_samples"
    avail = {int(k[4:-len(suffix)]): k for k in z.files if k.startswith("step") and k.endswith(suffix)}
    missing = [s for s in steps if s not in avail]
    if missing:
        return _bad(identity, recipe, "INCOMPLETE", f"raw draws missing for metric steps {missing}")
    n_frozen = int(card["sampled"]["n"])          # frozen in the card (check_card); never defaulted (fixer R3-4)
    scorer, batch = g1d_scorer(spec), g1d_batch_scorer(spec)
    obs_by_step = {int(o["step"]): o.get("metrics") or {} for o in (receipt or {}).get("observations") or []}
    scored, mismatch = [], []
    for s in steps:
        x = np.asarray(z[avail[s]])
        if x.ndim != 2 or x.shape[1] != 1 or len(x) != n_frozen:
            return _bad(identity, recipe, "INVALID", f"step {s}: raw draws shape {x.shape}, card freezes ({n_frozen}, 1)")
        m = scorer(x)
        r = obs_by_step.get(s)
        if r:
            for g in card["gates"]:
                a, b = _num(m.get(g["metric"])), _num(r.get(g["metric"]))
                if a is not None and b is not None and abs(a - b) > 1e-12 * max(1.0, abs(b)):
                    mismatch.append([s, g["metric"], a, b])
        scored.append(dict(step=s, metrics=m, draws=x))
    window = rank_v3.terminal_window(scored)
    if len(window) < common.TERMINAL:
        return _bad(identity, recipe, "INCOMPLETE", f"{len(window)} terminal checks < {common.TERMINAL}")
    obs = rank_v3.window_summary(card, window)
    rb = rank_v3.robust_pass(card, np.stack([c["draws"] for c in window]), batch)
    for kb, ko in zip(rb["observed_keys"], obs["keys"]):
        kb, ko = rank_v3.key_tuple(kb), rank_v3.key_tuple(ko)
        same = len(kb) == len(ko) and all(a == b or abs(a - b) <= 1e-12 * max(1.0, abs(b)) for a, b in zip(kb, ko))
        if not same or rb["observed_sustained"] != obs["passed_all"]:
            raise RuntimeError(f"{identity}/{recipe}: batch scorer disagrees with the repo scorer on observed draws")
    all_ck = [rank_v3.check_key(card, c["metrics"]) for c in scored]
    return dict(identity=identity, candidate=recipe, status="COMPLETE", verdict=rb["verdict"], kind="sampled",
                observed_sustained=obs["passed_all"], observed_verdict="PASS" if obs["passed_all"] else "FAIL",
                v1=obs["v1"], v1_e=obs["v1_e"], v1_step=obs["v1_step"], binding_gate=obs["binding_gate"],
                terminal_passes=obs["terminal_passes"], terminal_steps=obs["steps"], U=rb["U"],
                robust={k: rb[k] for k in ("successes", "trials", "rate", "lower", "upper", "level", "robust", "seed",
                                           "scheme", "interval", "label", "bar", "per_check")},
                uncertainty=rb["uncertainty"], metric_steps_source=steps_src, law_source=spec.get("source"),
                receipt_metric_mismatches=mismatch, cohort=cohort_key(identity, card, receipt, cell),
                checks=[_compact_check(card, c["step"], c["metrics"], k) for c, k in zip(scored, all_ck)])


def _recorded_recipe_names(cell, receipt):
    """Every recipe name a cell records (runner request, H1 name, resolved recipe and receipt recipe names)."""
    names = {}
    for key in ("recipe_requested", "recipe_name"):
        if isinstance(cell.get(key), str):
            names[f"cell.{key}"] = cell[key]
    for key in ("recipe", "resolved_recipe"):
        if isinstance(cell.get(key), dict) and isinstance(cell[key].get("name"), str):
            names[f"cell.{key}.name"] = cell[key]["name"]
    if isinstance((receipt or {}).get("recipe"), dict) and isinstance(receipt["recipe"].get("name"), str):
        names["receipt.recipe.name"] = receipt["recipe"]["name"]
    return names


def score_cell(identity, recipe, cell_dir, card_entry, score_table, spec=None, acquire_card_sha256=None, *,
               carried=False, bound_code=None):
    """One cell record. Non-COMPLETE runner statuses pass through verbatim with no numbers.
    Provenance (fixer finding R5-5): the cell's recorded identity must equal the directory identity and every
    recorded recipe name the directory recipe (else INVALID); a hold COMPLETE/PREREQ_FAIL cell must record the acquire
    card being scored (acquire_card_sha256, the sha of the loaded api-ring8-acquire-exact card file).
    v4: the card must be bound by the frozen manifest (gap 2), the digests must verify (gap 4), the source label and
    runner sha must match (``provenance``; carried=True for v3 cells) and a scored cell's receipt must satisfy the
    card's case/seed/budget/steps contract (gap 3). Every failure is INVALID."""
    cell_dir = Path(cell_dir)
    cp = cell_dir / "cell.json"
    if not cp.exists():
        return _bad(identity, recipe, "INVALID", "no cell.json")
    cell = json.loads(cp.read_text())
    if cell.get("identity") != identity:
        return _bad(identity, recipe, "INVALID", f"cell.json identity {cell.get('identity')!r} != directory identity "
                                                 f"{identity!r}")
    if card_entry is not None and card_entry.get("bound") is False:
        return _bad(identity, recipe, "INVALID", f"card not bound by the frozen manifest (gap 2): "
                                                 f"{card_entry.get('bound_reason')}")
    status = str(cell.get("status", "")).upper()
    if identity == common.ID_R8H and status in ("COMPLETE", "PREREQ_FAIL", "DIVERGED"):
        rec_sha = (cell.get("card") or {}).get("file_sha256")
        if acquire_card_sha256 is None or rec_sha != acquire_card_sha256:
            return _bad(identity, recipe, "INVALID", f"hold prerequisite card sha {rec_sha!r} is not the acquire card "
                                                     f"being scored ({acquire_card_sha256!r})")
    try:
        if card_entry is not None:
            provenance(identity, card_entry["card"], cell, carried=carried, bound_code=bound_code)
            if status in ("COMPLETE", "DIVERGED") or status in NON_NUMERIC:
                nver = required_digests(identity, card_entry["card"], cell_dir, cell, status)
    except _Reject as r:
        return _bad(identity, recipe, r.status, r.reason, original_status=status or None)
    if status == "DIVERGED":
        try:
            return score_diverged(identity, recipe, cell_dir, cell, card_entry, score_table, spec)
        except _Reject as r:
            return _bad(identity, recipe, r.status, r.reason)
    if status != "COMPLETE":
        if status not in NON_NUMERIC:
            return _bad(identity, recipe, "INVALID", f"unknown runner status {cell.get('status')!r}")
        wrong = {k: v for k, v in _recorded_recipe_names(cell, None).items() if v != recipe}
        if wrong:
            return _bad(identity, recipe, "INVALID", f"recorded recipe names {wrong} != directory recipe {recipe!r}")
        extra = {}
        if status == "BLOCKED" and identity in ELIGIBILITY_IDS:   # amendment B-1: eligibility, a separate field
            try:
                extra = blocked_eligibility(identity, recipe, cell_dir, cell)
            except _Reject as r:
                return _bad(identity, recipe, r.status, r.reason, original_status="BLOCKED")
        return _bad(identity, recipe, status, cell.get("reason") or cell.get("error") or "", **extra)
    if card_entry is None:
        return _bad(identity, recipe, "NOT_MEASURED", "no card for this identity")
    card = card_entry["card"]
    state, why = card_state(card)
    if state != "ADMITTED":
        return _bad(identity, recipe, "NOT_MEASURED", why)
    rp = _find(cell_dir, "receipt.json")
    receipt = json.loads(rp.read_text()) if rp else None
    if receipt is not None and receipt.get("status") != "COMPLETE":
        return _bad(identity, recipe, "INVALID", f"cell.json COMPLETE but host receipt status {receipt.get('status')!r}")
    wrong = {k: v for k, v in _recorded_recipe_names(cell, receipt).items() if v != recipe}
    if wrong:
        return _bad(identity, recipe, "INVALID", f"recorded recipe names {wrong} != directory recipe {recipe!r}")
    try:
        steps, steps_src = _protocol_steps(receipt)
        receipt_contract(identity, card, cell, receipt)
    except _Reject as r:
        return _bad(identity, recipe, r.status, r.reason)
    if card["cohort"] == "atoms":
        out = score_atoms(identity, recipe, cell_dir, card, cell, receipt, score_table, steps, steps_src)
    else:
        out = score_continuous(identity, recipe, cell_dir, card, cell, receipt, spec or g1d_spec(card), steps,
                               steps_src)
    out.update(shas_verified=nver, receipt_present=True, recipe_name=recipe)
    return out


# ---------------------------------------------------------------- INELIGIBLE (amendment B-1)
def recipe_declaration(name):
    """The master recipe declaration of ``name``: ``particlegan.get_recipe(name).to_dict()`` restricted to the fields
    served_pins.recipe_implied_config reads (served_pins.declaration_of; a field to_dict omits is read from the Recipe
    attribute). Raises _Reject INVALID if master has no such recipe (no declaration can imply the recorded block)."""
    _master()
    from particlegan import get_recipe
    try:
        obj = get_recipe(name)
    except Exception as e:  # noqa: BLE001
        raise _Reject("INVALID", f"blocked reason not implied by the recipe declaration: master get_recipe({name!r}) "
                                 f"refused: {type(e).__name__}: {e}") from None
    return served_pins.declaration_of(obj)


def master_refusal_in_source(category):
    """Fixer (B-1): the declared build-refusal message of ``category`` occurs verbatim in the read-only master source
    (served_pins.MASTER_BUILD_REFUSAL_SITE), so the constant cannot drift from master. Read only."""
    ref = served_pins.BUILD_REFUSALS.get(category)
    path = common.MASTER / "particlegan" / "training.py"
    if ref is None or not path.exists():
        return False
    text = path.read_text()
    # master splits the literal over two adjacent string pieces; compare with the implicit concatenation undone
    flat = re.sub(r'"\s*\n\s*"', "", text)
    return f'raise {ref[0]}("{ref[1]}"' in flat


def _undetermined(reason, classes=None):
    out = dict(eligibility=UNDETERMINED, eligibility_reason=f"{reason} (stays BLOCKED: competence undetermined)")
    if classes is not None:
        out["blocked_pin_classes"] = [list(c) for c in classes]
    return out


def _first_check_block(receipt, cell, expected_head, bad):
    """Fixer (B-1), review finding 4: a config BLOCK at the first check (or a build refusal) carries no update and no
    observation. The sha-bound host receipt must be ERROR with completed_updates 0, no observation, no complete
    protocol and the expected head; cell.json must agree (completed_updates 0, no observation step, execution status
    = the receipt's, never scored)."""
    problems = []
    if receipt.get("status") != "ERROR":
        problems.append(f"receipt status {receipt.get('status')!r} (a first-check BLOCK stops the run: ERROR)")
    if receipt.get("completed_updates") != 0 or receipt.get("observations"):
        problems.append(f"receipt records completed_updates={receipt.get('completed_updates')!r} / "
                        f"{len(receipt.get('observations') or [])} observation(s) (needs 0 / none)")
    if receipt.get("default_protocol_complete") is True:
        problems.append("receipt says default_protocol_complete")
    head = (receipt.get("failed_bounds") or [None])[0]
    if head != expected_head:
        problems.append(f"receipt head {str(head)[:160]!r} is not the recorded BLOCK {str(expected_head)[:160]!r}")
    if cell.get("completed_updates", 0) != 0 or cell.get("observation_steps"):
        problems.append("cell.json records updates or observation steps")
    if cell.get("execution_status") not in (None, receipt.get("status")):
        problems.append(f"cell.json execution_status {cell.get('execution_status')!r} != receipt status")
    if cell.get("scored") not in (None, False):
        problems.append("cell.json claims it was scored")
    if problems:
        raise bad("; ".join(problems))


BLOCK_FORBIDDEN_FILES = ("exact-tables.npz", "hold-prerequisite.json", "hold-prerequisite-table.npz",
                         "raw-draws.npz", "raw-draws.json")


def _no_evidence_beyond_block(cell_dir, cell, tap, bad):
    """Fixer (B-1 review): a first-check BLOCK (or a build refusal) leaves no other evidence. cell.json must record no
    divergence, no tap check, no exact tables (name or sha), no hold-prerequisite record and no raw draws; no recorded
    file map may name a table / prerequisite / raw-draws file; none of those files may exist in the cell dir (or
    host/). The tap document's own fields are checked by the caller. Any contradiction raises ``bad`` (INVALID)."""
    problems = []
    if cell.get("diverged") is not None or cell.get("diverged_step") is not None or cell.get("fail_kind") is not None:
        problems.append("cell.json records a divergence")
    ct = cell.get("tap")
    if ct is not None and not isinstance(ct, dict):
        problems.append("cell.json tap is not an object")
    elif isinstance(ct, dict):
        if ct.get("checks") not in (None, []):
            n = len(ct["checks"]) if isinstance(ct["checks"], list) else "?"
            problems.append(f"cell.json tap.checks records {n} check(s) (a first-check BLOCK records none)")
        if ct.get("status") not in (None, "BLOCKED"):
            problems.append(f"cell.json tap.status {ct.get('status')!r} != 'BLOCKED'")
        if ct.get("exact_tables_npz") is not None or ct.get("exact_tables_npz_sha256") is not None:
            problems.append("cell.json records exact tables")
    for key in ("hold_prerequisite", "raw_draws"):
        if cell.get(key) is not None:
            problems.append(f"cell.json records {key}")
    named = sorted({Path(str(n)).name for k in FILE_MAP_KEYS if isinstance(cell.get(k), dict) for n in cell[k]}
                   & set(BLOCK_FORBIDDEN_FILES))
    if named:
        problems.append(f"cell.json file maps name {named}")
    present = [f for f in BLOCK_FORBIDDEN_FILES if _find(cell_dir, f) is not None]
    if present:
        problems.append(f"the cell dir holds {present}")
    if problems:
        raise bad("; ".join(problems) + " (a first-check BLOCK has no table, check, divergence or prerequisite)")


def blocked_eligibility(identity, recipe, cell_dir, cell):
    """Amendment B-1: the eligibility fields of a BLOCKED ring8 cell (see the module docstring). Returns
    {eligibility: INELIGIBLE|UNDETERMINED, ...}; raises _Reject INVALID when a config-only claim does not verify.
    Fixer (B-1): the sha-bound host receipt must show a first-check BLOCK (``_first_check_block``), and a tap record
    with blocked_source "master_build_refusal" (extension awaiting ratification) is verified by re-deriving the failure
    from the exact receipt head and the master declaration (served_pins.build_refusal_failures)."""
    tap_p = _find(cell_dir, "exact-tap.json")
    if tap_p is None:
        return _undetermined("no exact-tap.json: the BLOCK's pin failures are not recorded by the tap")
    tap, tap_bytes = _read_json_bytes(tap_p, "exact-tap.json")
    failures = tap.get("blocked_failures") if isinstance(tap, dict) else None
    if not isinstance(failures, list) or not failures or not all(isinstance(m, str) and m for m in failures):
        return _undetermined("the exact tap records no blocked_failures list (pin classes unknown)")
    classes = served_pins.classify_pin_failures(failures)
    for where, rec in (("exact-tap.json", tap.get("blocked_pin_classes")), ("cell.json", cell.get("blocked_pin_classes"))):
        if rec is not None and (not isinstance(rec, list) or [list(x) if isinstance(x, (list, tuple)) else x
                                                              for x in rec] != [list(c) for c in classes]):
            raise _Reject("INVALID", f"BLOCKED eligibility not verified: {where} blocked_pin_classes disagree with "
                                     "served_pins.classify_pin_failures of the recorded failures")
    if cell.get("blocked_failures") is not None and cell.get("blocked_failures") != failures:
        raise _Reject("INVALID", "BLOCKED eligibility not verified: cell.json blocked_failures != exact-tap.json's")
    runtime = [m for c, m in classes if c == served_pins.PIN_RUNTIME]
    if runtime:
        more = f" (+{len(runtime) - 1} more)" if len(runtime) > 1 else ""
        mixed = " beside config-class failures" if len(runtime) < len(classes) else ""
        return _undetermined(f"runtime pin failure{mixed}: {runtime[0][:160]}{more}", classes)
    # (a) holds: every recorded failure is config-class. (c) the evidence must verify before the claim is used.
    bad = lambda why: _Reject("INVALID", f"BLOCKED eligibility not verified: {why}")  # noqa: E731
    source = tap.get("blocked_source")
    if source not in (None, served_pins.TAP_PIN_SOURCE, served_pins.BUILD_REFUSAL_SOURCE):
        raise bad(f"unknown blocked_source {source!r}")
    build = source == served_pins.BUILD_REFUSAL_SOURCE
    ok, _, problems = _verify_shas(cell_dir, cell)
    if not ok:
        raise bad("; ".join(problems))
    if "exact-tap.json" not in _recorded_sha_names(cell):
        raise bad("cell records no exact-tap.json sha")
    # fixer (B-1 review): the tap document parsed above is exactly the sha-bound bytes
    _require_bound(tap_bytes, "exact-tap.json", _recorded_shas_of(cell, "exact-tap.json"), bad)
    rp = _find(cell_dir, "receipt.json")
    if rp is None or not _receipt_sha(cell):
        raise bad("no sha-bound host receipt (a BLOCK's stop must be recorded by the host)")
    receipt, receipt_bytes = _read_json_bytes(rp, "host receipt")
    _require_bound(receipt_bytes, "host receipt", [_receipt_sha(cell)], bad)
    if not isinstance(receipt, dict):
        raise bad("host receipt is not an object")
    _no_evidence_beyond_block(cell_dir, cell, tap, bad)
    refusal = tap.get("build_refusal") if isinstance(tap.get("build_refusal"), dict) else {}
    declared = refusal.get("declared_recipe") if isinstance(refusal.get("declared_recipe"), dict) else {}
    names = _recorded_recipe_names(cell, receipt)
    tap_name_key = ("exact-tap.json.build_refusal.declared_recipe.name" if build else "exact-tap.json.recipe.name")
    tap_named = declared if build else (tap.get("recipe") if isinstance(tap.get("recipe"), dict) else {})
    if isinstance(tap_named.get("name"), str):
        names[tap_name_key] = tap_named["name"]
    wrong = {k: v for k, v in names.items() if v != recipe}
    if wrong or tap_name_key not in names:
        raise _Reject("INVALID", f"recorded recipe names {wrong or names} != directory recipe {recipe!r} "
                                 "(the tap document must name it)")
    if tap.get("schema") != served_pins.TAP_SCHEMA or tap.get("identity") != identity:
        raise bad(f"tap schema {tap.get('schema')!r} / identity {tap.get('identity')!r} (needs an ExactTap record of "
                  f"{identity})")
    # fixer (B-1 review): the BLOCK must be recorded on the declared 256-row pure-atom host (never a tap-declared size)
    if tap.get("rows") != common.ROWS or isinstance(tap.get("rows"), bool):
        raise bad(f"tap rows {tap.get('rows')!r} != the declared {common.ROWS}-row pure-atom table")
    rows = common.ROWS
    if tap.get("status") != "BLOCKED" or tap.get("error") or tap.get("blocked_reason") != "; ".join(failures):
        raise bad(f"tap status {tap.get('status')!r} / error / blocked_reason do not record this BLOCK")
    if tap.get("checks") != [] or tap.get("tables_sha256") is not None or tap.get("tables_file") is not None \
            or tap.get("diverged_step") is not None or tap.get("host_refusal") is not None:
        raise bad("a declared-configuration pin failure must block the FIRST check (the tap recorded checks/tables/"
                  "a divergence/a host refusal)")
    head = (receipt.get("failed_bounds") or [None])[0]
    if build:   # fixer (B-1) extension: master refused to build the host (the tap never attached)
        category = served_pins.build_refusal_category(head)
        if category is None:
            raise bad(f"receipt head {str(head)[:160]!r} is not a declared master build refusal "
                      f"(served_pins.BUILD_REFUSALS)")
        if tap.get("blocked_pins") is not None or tap.get("case") is not None or tap.get("recipe") is not None \
                or refusal.get("receipt_head") != head or refusal.get("category") != category:
            raise bad("a build-refusal record must come from a never-attached tap (no pins, case or resolved recipe) "
                      "and record the receipt head and category")
        if receipt.get("recipe") is not None or cell.get("recipe") is not None:
            raise bad("a build refusal has no resolved recipe (the fixture never existed)")
        if not master_refusal_in_source(category):
            raise bad(f"the declared {category!r} refusal is not in the master source {common.MASTER}")
        _first_check_block(receipt, cell, served_pins.build_refusal_head(category), bad)
    else:
        _first_check_block(receipt, cell, f"{served_pins.RECEIPT_ERROR_PREFIX}TapPinError: {tap.get('blocked_reason')}",
                           bad)
        pins = tap.get("blocked_pins")
        if not isinstance(pins, dict):
            raise bad("the tap records no blocked_pins mapping")
        n_served = (pins.get("serve_call") or {}).get("n") if isinstance(pins.get("serve_call"), dict) else None
        if pins.get("rows") != rows or n_served != rows:   # fixer (B-1 review): the declared 256-row host only
            raise bad(f"recorded pins rows {pins.get('rows')!r} / serve_call.n {n_served!r} != the declared {rows}")
        if served_pins.tap_pin_failures(pins, rows) != failures:
            raise bad("the recorded pin failures do not follow from the recorded pins (served_pins.tap_pin_failures)")
    # (b) the master recipe declaration of the directory recipe must imply the block on its own.
    decl = recipe_declaration(recipe)
    implied = served_pins.recipe_implied_config(decl)
    cats = list(dict.fromkeys(served_pins.pin_failure_category(m) for m in failures))
    hit = [c for c in cats if c in implied]
    undeclared = [c for c in cats if c in served_pins.RECIPE_LEVEL_CONFIG and c not in implied]
    if not hit or undeclared:
        raise _Reject("INVALID", f"blocked reason not implied by the recipe declaration: recorded config pin failures "
                                 f"{cats} vs get_recipe({recipe!r}).to_dict() implying {sorted(implied) or 'none'} "
                                 f"(continuous_policy={decl['continuous_policy']!r}, row_policy={decl['row_policy']!r}, "
                                 f"prior_kind={decl['prior_kind']!r}, prior_code_law={decl['prior_code_law']!r})")
    if build:
        if served_pins.build_refusal_failures(head, decl) != failures:
            raise bad("the recorded failures do not follow from the receipt head and the master declaration "
                      "(served_pins.build_refusal_failures)")
        clash = {f"build_refusal.declared_recipe.{k}": declared.get(k) for k in served_pins.DECLARATION_FIELDS
                 if declared.get(k) != decl.get(k)}
    else:
        resolved = tap.get("recipe") if isinstance(tap.get("recipe"), dict) else {}
        clash = {f"pins.{pk}": pins.get(pk) for pk, dk in RECIPE_PIN_FIELDS if pins.get(pk) != decl[dk]}
        clash.update({f"tap.recipe.{dk}": resolved.get(dk) for _, dk in RECIPE_PIN_FIELDS
                      if resolved.get(dk) != decl[dk]})
    if clash:
        raise bad(f"recorded recipe values {clash} disagree with the master declaration of {recipe!r}")
    short = ("; ".join(dict.fromkeys(served_pins.CONFIG_LABELS[c] for c in hit)) + " ("
             + ", ".join(dict.fromkeys(implied[c] for c in hit)) + ")"
             + (", master refused to build the host" if build else ""))
    where = "" if build else " (BLOCKED at the first check)"
    return dict(eligibility=INELIGIBLE, ineligible_short=short, blocked_pin_classes=[list(c) for c in classes],
                config_categories=cats, recipe_implied=hit,
                recipe_declaration={k: decl[k] for k in ("continuous_policy", "row_policy", "prior_kind",
                                                         "prior_code_law")},
                blocked_source=source or served_pins.TAP_PIN_SOURCE,
                eligibility_reason=(f"INELIGIBLE: BLOCKED on a declared served-law configuration ({short}) implied by "
                                    f"the master declaration of {recipe!r}{where}; outside the pure-atom cohort "
                                    "(excluded from the competence determination; never FAIL, never undetermined)"),
                blocked_at_first_check=True, prefix=bool(cell.get("prefix")))


# ---------------------------------------------------------------- DIVERGED (amendment B-0)
def _cell_diverged_step(cell):
    d = cell.get("diverged")
    return d.get("step") if isinstance(d, dict) else cell.get("diverged_step")


def _recorded_sha_names(cell):
    """The bare file names whose sha the cell records (tap / raw draws / H1 tap_files_sha256 / file maps). Fixer (B-1
    review): exact bare names only; a subpath such as 'sub/exact-tap.json' never counts as binding exact-tap.json
    (``_verify_shas`` refuses it)."""
    return {n for n, _ in _recorded_sha_pairs(cell) if _bare_name(n)}


def _recorded_shas_of(cell, name):
    """Every sha cell.json records for the bare file ``name``."""
    return [s for n, s in _recorded_sha_pairs(cell) if n == name]


def _load_json(path, what):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise _Reject("INVALID", f"{what} unreadable: {type(e).__name__}: {e}") from None


def score_diverged(identity, recipe, cell_dir, cell, card_entry, score_table, spec=None):
    """Re-verify a runner DIVERGED cell (amendment B-0). Returns the DIVERGED/FAIL record; raises _Reject
    (INVALID / INCOMPLETE / NOT_MEASURED) otherwise. Never computes v1, U or an exceedance."""
    if card_entry is None:
        raise _Reject("NOT_MEASURED", "no card for this identity")
    card = card_entry["card"]
    state, why = card_state(card)
    if state != "ADMITTED":
        raise _Reject("NOT_MEASURED", why)
    bad = lambda reason: _Reject("INVALID", f"DIVERGED not verified: {reason}")  # noqa: E731
    ok, nver, problems = _verify_shas(cell_dir, cell)
    if not ok:
        raise bad("; ".join(problems))
    atoms = card["cohort"] == "atoms"
    need = {"exact-tap.json", "exact-tables.npz"} if atoms else {"raw-draws.npz", "raw-draws.json"}
    if not need <= _recorded_sha_names(cell):
        raise bad(f"cell records no sha for {sorted(need - _recorded_sha_names(cell))}")
    rp = _find(cell_dir, "receipt.json")
    if rp is None:
        raise bad("no host receipt")
    if not (_first(cell, "host_receipt_sha256", "receipt_sha256") or _first(cell.get("host") or {}, "receipt_sha256")):
        raise bad("cell records no host receipt sha")
    receipt = _load_json(rp, "host receipt")
    wrong = {k: v for k, v in _recorded_recipe_names(cell, receipt).items() if v != recipe}
    if wrong:
        raise _Reject("INVALID", f"recorded recipe names {wrong} != directory recipe {recipe!r}")
    if receipt.get("status") != "ERROR":
        raise bad(f"host receipt status {receipt.get('status')!r} (a diverged run is stopped: ERROR)")
    step = _cell_diverged_step(cell)
    if not isinstance(step, int) or isinstance(step, bool) or receipt.get("completed_updates") != step:
        raise bad(f"diverged step {step!r} != receipt completed_updates {receipt.get('completed_updates')!r}")
    proto = receipt.get("protocol") or {}
    try:
        updates, default = int(proto.get("updates")), int(proto.get("default_updates"))
    except (TypeError, ValueError):
        raise bad("receipt protocol lacks updates / default_updates") from None
    if cell.get("prefix") is True or updates < default:
        raise _Reject("INCOMPLETE", f"DIVERGED in a declared prefix ({updates}/{default} updates): prefix runs are "
                                    "never scored")
    _declared_protocol(receipt)                   # 24 post-update checks ending at the default budget, or INVALID
    receipt_contract(identity, card, cell, receipt)   # v4 gap 3: case, seed, budget, steps of the card
    try:
        evaluation = [int(x) for x in proto.get("evaluation_steps")]
    except (TypeError, ValueError):
        raise bad("receipt protocol lacks evaluation_steps") from None
    in_update = _evidence_stop(cell_dir, atoms, bad) == served_pins.STEP_STOP
    if not in_update and step not in evaluation:
        raise bad(f"update {step} is not a protocol check")
    observed = [o.get("step") for o in receipt.get("observations") or []]
    expected = [e for e in evaluation if (e <= step if in_update else e < step)]
    if observed != expected:
        raise bad(f"receipt observations {observed[-3:]} are not every protocol check "
                  f"{'up to' if in_update else 'before'} update {step}")
    head = (receipt.get("failed_bounds") or [""])[0]
    if atoms:
        detail = _verify_diverged_atoms(identity, card, cell_dir, step, observed, head, score_table, bad)
    else:
        detail = _verify_diverged_draws(card, cell_dir, step, observed, head, spec or g1d_spec(card), bad)
    reason = (f"DIVERGED (non-finite served output) at update {step}: {detail['reason']}")
    return dict(identity=identity, candidate=recipe, status="DIVERGED", verdict="FAIL",
                fail_kind=served_pins.DIVERGED_FAIL_KIND, diverged_step=step, kind="exact" if atoms else "sampled",
                stop_kind="in_update" if in_update else "protocol_check",
                **({"stopped_in_update": step + 1} if in_update else {}),
                reason=reason, stopped_by=detail["stopped_by"], nonfinite_entries=detail["nonfinite_entries"],
                validity=detail["validity"], checks_before=len(observed),
                cohort=cohort_key(identity, card, receipt, cell, detail.get("served_sources")),
                shas_verified=nver, receipt_present=True, recipe_name=recipe)


def _evidence_stop(cell_dir, atoms, bad):
    """stopped_by of the LAST evidence record (exact tap / H1 document, or g1d raw-draws.json; a g1d record without
    the key is a check refusal, "host"). The verifiers re-check the whole record."""
    name = "exact-tap.json" if atoms else "raw-draws.json"
    path = _find(cell_dir, name)
    if path is None:
        raise bad(f"no {name}")
    doc = _load_json(path, name)
    key = served_pins.CHECK_LIST_KEY.get(doc.get("schema"), "checks") if atoms else "checks"
    records = doc.get(key) if isinstance(doc, dict) else None
    if not isinstance(records, list) or not records or not isinstance(records[-1], dict):
        raise bad(f"{name} has no records")
    return records[-1].get("stopped_by", None if atoms else "host")


def _nonfinite_validity(metrics, card, bad, where):
    """The re-scored output must be invalid for a non-finite reason and fail the card's validity rule."""
    if not isinstance(metrics, dict):
        raise bad(f"{where}: scorer returned no metrics dict")
    if metrics.get("valid") is True or gap_v3.validity_ok(card, metrics):
        raise bad(f"{where}: re-scored output passes validity")
    return {k: metrics.get(k) for k in ("valid", "invalid_reasons", "finite_fraction", "sample_count")
            if k in metrics}


def _verify_diverged_atoms(identity, card, cell_dir, step, observed, head, score_table, bad):
    tap_p, tab_p = _find(cell_dir, "exact-tap.json"), _find(cell_dir, "exact-tables.npz")
    if tap_p is None or tab_p is None:
        raise bad("no exact-tap.json / exact-tables.npz")
    tap = _load_json(tap_p, "exact-tap.json")
    problems = served_pins.tap_document_failures(tap, int(card.get("rows") or common.ROWS), diverged=True)
    if problems:
        raise bad("exact tap: " + "; ".join(problems[:3]) + (f" (+{len(problems) - 3} more)" if len(problems) > 3 else ""))
    checks = tap[served_pins.CHECK_LIST_KEY[tap["schema"]]]
    last = checks[-1]
    if [c.get("step") for c in checks] != observed + [step]:
        raise bad(f"tap check steps {[c.get('step') for c in checks][-3:]} != receipt observations + [{step}]")
    stopped_by = last.get("stopped_by")
    marker = served_pins.stop_marker_failures(stopped_by, head, last.get("host_error"))
    if marker:
        raise bad(f"receipt head {head!r} is not the stop recorded by the tap (stopped_by={stopped_by!r}): "
                  + "; ".join(marker))
    key = last.get("table_key") or f"step{step}"
    with np.load(tab_p, allow_pickle=False) as z:
        if key not in z.files:
            raise bad(f"exact-tables.npz has no {key}")
        table = np.asarray(z[key])
    if np.isfinite(table).all():
        raise bad(f"recorded table {key} is finite")
    try:
        m = score_table(identity, table, last.get("table_sha256"))
    except ValueError as e:
        raise bad(f"score_table refused the table at update {step}: {e}") from None
    validity = _nonfinite_validity(m, card, bad, f"update {step}")
    if not any("non-finite" in str(r) for r in m.get("invalid_reasons") or []):
        raise bad(f"update {step}: invalid reasons {m.get('invalid_reasons')!r} name no non-finite entry")
    how = (f"stopped inside update {step + 1} (post-failure read)" if stopped_by == served_pins.STEP_STOP else
           f"stopped by the {stopped_by}")
    return dict(stopped_by=stopped_by, nonfinite_entries=int((~np.isfinite(table)).sum()), validity=validity,
                served_sources=[last.get("served_source")] if last.get("served_source") else None,
                reason=f"non-finite served table (exact validity FAIL; {validity.get('invalid_reasons')}); "
                       f"{how}: {head}")


def _verify_diverged_draws(card, cell_dir, step, observed, head, spec, bad):
    meta_p, raw_p = _find(cell_dir, "raw-draws.json"), _find(cell_dir, "raw-draws.npz")
    if meta_p is None or raw_p is None:
        raise bad("no raw-draws.json / raw-draws.npz")
    meta = _load_json(meta_p, "raw-draws.json")
    checks = meta.get("checks")
    if not isinstance(checks, list) or not checks or meta.get("error"):
        raise bad(f"raw-draws.json has no checks or records error {meta.get('error')!r}")
    last = checks[-1]
    if meta.get("diverged_step") != step or last.get("step") != step or last.get("nonfinite") is not True \
            or last.get("reproduced") is not True:
        raise bad("raw-draws.json last capture is not the reproduced non-finite capture at the diverged step")
    if any(c.get("nonfinite") for c in checks[:-1]):
        raise bad("a non-finite capture before the last one")
    if [c.get("step") for c in checks] != observed + [step]:
        raise bad(f"capture steps {[c.get('step') for c in checks][-3:]} != receipt observations + [{step}]")
    stopped_by = last.get("stopped_by", "host")
    marker = served_pins.stop_marker_failures(stopped_by, head, last.get("host_error"))
    if marker:
        raise bad("; ".join(marker))
    in_update = stopped_by == served_pins.STEP_STOP
    if last.get("key") != f"{'stop' if in_update else 'step'}{step}_view0_samples" or (in_update and (
            last.get("protocol_check") is not False or last.get("stopped_in_update") != step + 1)):
        raise bad(f"capture record key {last.get('key')!r} / protocol_check / stopped_in_update do not match "
                  f"stopped_by={stopped_by!r}")
    n = int(card["sampled"]["n"])
    with np.load(raw_p, allow_pickle=False) as z:
        if last.get("key") not in z.files:
            raise bad(f"raw-draws.npz has no {last.get('key')!r}")
        x = np.asarray(z[last["key"]])
    if x.shape != (n, 1) or common.table_sha256(x) != last.get("draws_sha256"):
        raise bad(f"reproduced draws shape {x.shape} / sha do not match the capture record")
    if np.isfinite(x).all():
        raise bad("reproduced draws are finite")
    m = g1d_scorer(spec)(x)
    validity = _nonfinite_validity(m, card, bad, f"update {step}")
    if not (_num(m.get("finite_fraction")) is not None and _num(m.get("finite_fraction")) < 1.0):
        raise bad(f"repo scorer finite_fraction {m.get('finite_fraction')!r} (expects < 1)")
    how = (f"the run stopped inside update {step + 1} (post-failure reproduction)" if in_update else
           "host refused non-finite points")
    return dict(stopped_by=stopped_by, nonfinite_entries=int((~np.isfinite(x)).sum()), validity=validity,
                reason=f"non-finite served draws (finite_fraction {m['finite_fraction']:.4g}; validity FAIL); "
                       f"{how}: {head}")


# ---------------------------------------------------------------- everything
def _default_score_table():
    return dispatch_score_table


def _default_recipe():
    try:
        _master()
        from particlegan.recipes import DEFAULT_RECIPE
        return DEFAULT_RECIPE
    except Exception:  # noqa: BLE001  (records the expected name; the mismatch is visible in records.json)
        return None


FROZEN_CANDIDATES = STEP_B / "candidates.json"
CANDIDATES_SCHEMA = "competent-baseline-v4-candidates-v1"
MANIFEST_SCHEMA = MANIFEST_SCHEMA_V4                       # declarations/make_declarations.py manifest()
CARRIED = STEP_B / "carried.json"
CARRIED_SCHEMA = "competent-baseline-v4-carried-v1"
ANCHORS = STEP_B / "anchors.json"
ANCHORS_SCHEMA = "competent-baseline-v4-anchors-v1"
ANCHOR_RUNS = common.V4 / "runs" / "_anchors"
CARRIED_COMPARE = ("status", "verdict", "v1", "U", "binding_gate", "terminal_passes", "eligibility", "robust",
                   "diverged_step")
CANDIDATE_SET_RULE = ("the field is the frozen candidate set (declarations/step-B/candidates.json, bound by path and "
                      "sha256 to the step-B manifest.json beside it, itself bound by manifest.sha256): a frozen "
                      "candidate with no cell is undetermined (competence not determined); a scored candidate outside "
                      "the frozen set is not a candidate: shown on the board, never selectable and not counted by the "
                      "selection (it neither blocks NO_COMPETENT nor makes the selection UNDETERMINED); no bound frozen "
                      "set (missing file, missing or unverified manifest) -> no selection (BLOCKED)")


def load_frozen_candidates(path):
    """Fixer (B-1), review finding 2: the frozen candidate set the selection ranges over. Returns
    {status: BOUND|MISSING|INVALID, path, sha256, count, candidates, manifest, reason}. BOUND needs the step-B schema,
    a non-empty list of unique names with ``count`` equal to its length, AND (fixer B-1 review) the step-B manifest
    beside it: manifest.json (schema competent-baseline-v3-manifest-v1) whose ``files`` entry for this path carries the
    same sha256, and manifest.sha256 ("<sha256>  manifest.json", as make_declarations writes it) matching manifest.json.
    make_declarations always writes both beside candidates.json, so a missing or unverified manifest is INVALID (a
    deleted or tampered step-B set), never BOUND."""
    if path is None:
        return dict(status="MISSING", path=None, reason="no frozen candidate set given")
    path = Path(path)
    if not path.exists():
        return dict(status="MISSING", path=str(path), reason="frozen candidate set file not found")
    sha = common.sha256_file(path)
    bad = lambda why: dict(status="INVALID", path=str(path), sha256=sha, reason=why)  # noqa: E731
    try:
        doc = json.loads(path.read_text())
    except ValueError as e:
        return bad(f"unreadable: {e}")
    if not isinstance(doc, dict) or doc.get("schema") != CANDIDATES_SCHEMA:
        return bad(f"schema {(doc or {}).get('schema') if isinstance(doc, dict) else None!r} != {CANDIDATES_SCHEMA!r}")
    names = doc.get("candidates")
    if not isinstance(names, list) or not names or not all(isinstance(n, str) and n for n in names) \
            or len(set(names)) != len(names) or doc.get("count") != len(names):
        return bad("candidates must be a non-empty list of unique names with count == its length")
    mp, ms = path.parent / "manifest.json", path.parent / "manifest.sha256"
    if not mp.exists():
        return bad("no step-B manifest.json beside the candidate set (make_declarations writes one: deleted or "
                   "not step B)")
    if not ms.exists():
        return bad("no manifest.sha256 beside the candidate set (the manifest itself is unbound)")
    man_sha = common.sha256_file(mp)
    try:
        recorded = ms.read_text().split()
    except (OSError, UnicodeDecodeError) as e:
        return bad(f"manifest.sha256 unreadable: {e}")
    if len(recorded) != 2 or recorded[1] != "manifest.json" or recorded[0] != man_sha:
        return bad(f"manifest.sha256 {' '.join(recorded)[:90]!r} does not bind manifest.json (sha256 {man_sha[:16]})")
    try:
        man = json.loads(mp.read_text())
    except ValueError as e:
        return bad(f"manifest.json beside the candidate set is unreadable: {e}")
    if not isinstance(man, dict) or man.get("schema") != MANIFEST_SCHEMA or not isinstance(man.get("files"), dict):
        return bad(f"manifest.json schema {(man or {}).get('schema') if isinstance(man, dict) else None!r} != "
                   f"{MANIFEST_SCHEMA!r} (or no files map)")
    files = man["files"]
    keys = [k for k in files if (common.O / k).resolve() == path.resolve()]
    if not keys:
        return bad("manifest.json beside the candidate set does not list it")
    if files[keys[0]] != sha:
        return bad(f"sha256 {sha[:16]} != manifest entry {str(files[keys[0]])[:16]} ({keys[0]})")
    manifest = dict(path=str(mp), sha256=man_sha, entry=keys[0], sha256_file=str(ms))
    return dict(status="BOUND", path=str(path), sha256=sha, count=len(names), candidates=list(names),
                manifest=manifest, reason=None)


def _canon(x):
    return common.canonical_json(jsonable(x))


def _step_b_bound(path, schema):
    """(doc, sha) of a step-B declaration file that the bound step-B manifest beside it records; raises _Reject."""
    path = Path(path)
    if not path.is_file():
        raise _Reject("INVALID", f"{path.name} missing")
    try:
        sha, _ = common.require_bound_file(path, path.parent, MANIFEST_SCHEMA_V4)
    except common.ManifestError as e:
        raise _Reject("INVALID", f"{path.name} not bound by the step-B manifest: {e}") from None
    doc = json.loads(path.read_text())
    if not isinstance(doc, dict) or doc.get("schema") != schema:
        raise _Reject("INVALID", f"{path.name}: schema {(doc or {}).get('schema')!r} != {schema!r}")
    return doc, sha


def carried_compare(v4, v3):
    """Fields of CARRIED_COMPARE on which the v4 re-score differs from the v3 record ([] = identical)."""
    return [k for k in CARRIED_COMPARE if _canon(v4.get(k)) != _canon(v3.get(k))]


def score_carried(cards, score_table, carried_path=CARRIED, *, bound_code=None, log=None, only=None):
    """Re-score the carried v3 cells read-only (SPEC-B section 4). Returns (records, summary). Each record keeps the
    v4 re-score (``carried`` True, ``source_label`` 03ab6ad13); a binding or comparison failure makes that record
    INVALID (``carried_mismatch`` lists the fields). A missing/unbound carried.json or v3 records.json -> summary
    status INVALID and no records. ``only`` (set of (identity, candidate)) restricts the work (tests)."""
    log = log or Log(None)
    try:
        doc, sha = _step_b_bound(carried_path, CARRIED_SCHEMA)
        rec_path = common.O / doc["records"]["path"]
        if not rec_path.is_file() or common.sha256_file(rec_path) != doc["records"]["sha256"]:
            raise _Reject("INVALID", f"v3 records {doc['records']['path']} missing or sha mismatch")
        v3 = json.loads(rec_path.read_text())
    except _Reject as r:
        return [], dict(status="INVALID", reason=r.reason, path=str(carried_path))
    by = {(c["identity"], c["candidate"]): c for c in v3.get("cells", [])}
    out, bad = [], []
    for e in doc["cells"]:
        key = (e["identity"], e["candidate"])
        if only is not None and key not in only:
            continue
        cdir = common.O / e["dir"]
        v3rec = by.get(key)
        why = None
        if not (cdir / "cell.json").is_file() or common.sha256_file(cdir / "cell.json") != e["cell_json_sha256"]:
            why = "carried cell.json missing or sha mismatch"
        elif v3rec is None or common.json_sha256(v3rec) != e["record_json_sha256"]:
            why = "v3 record missing or json sha mismatch"
        if why:
            rec = _bad(e["identity"], e["candidate"], "INVALID", f"carried binding: {why}")
        else:
            spec = g1d_spec(cards[e["identity"]]["card"]) if e["identity"] == common.ID_G1D else None
            try:
                rec = score_cell(e["identity"], e["candidate"], cdir, cards.get(e["identity"]), score_table, spec,
                                 acquire_card_sha256=(cards.get(common.ID_R8A) or {}).get("sha256"), carried=True,
                                 bound_code=bound_code)
            except Exception as err:  # noqa: BLE001  (a scoring crash is INVALID, never FAIL)
                rec = _bad(e["identity"], e["candidate"], "INVALID", f"scoring error: {type(err).__name__}: {err}")
            diff = carried_compare(rec, v3rec)
            if diff:
                rec = _bad(e["identity"], e["candidate"], "INVALID",
                           f"carried re-score differs from the v3 record on {diff}", original_status=rec.get("status"),
                           carried_mismatch=diff, v4_rescore={k: jsonable(rec.get(k)) for k in diff},
                           v3_record={k: jsonable(v3rec.get(k)) for k in diff})
        rec.update(carried=True, source_label=common.CARRIED_SOURCE_LABEL, carried_dir=e["dir"],
                   v3_record_json_sha256=e["record_json_sha256"])
        if rec["status"] == "INVALID":
            bad.append(dict(identity=e["identity"], candidate=e["candidate"], reason=rec.get("reason")))
        out.append(rec)
        log("carried", identity=e["identity"], candidate=e["candidate"], status=rec["status"],
            verdict=rec.get("verdict"))
    return out, dict(status="VALID" if not bad else "PARTIAL_INVALID", path=str(carried_path), sha256=sha,
                     records_sha256=doc["records"]["sha256"], cells=len(out), invalid=bad,
                     source_label=common.CARRIED_SOURCE_LABEL)


def fingerprint(identity, cell_dir):
    """Deterministic fingerprint of a cell: status, per-check table (atoms) / draws (gaussian1d) sha256, initial model
    digests, batch sequence, the resolved recipe and the informational initial_state_sha256."""
    cell_dir = Path(cell_dir)
    cell = _load_json(cell_dir / "cell.json", "cell.json")
    receipt = _load_json(cell_dir / "host" / "receipt.json", "host receipt")
    if identity == common.ID_G1D:
        doc = _load_json(cell_dir / "raw-draws.json", "raw-draws.json")
        checks = {str(c["step"]): c.get("draws_sha256") for c in doc.get("checks", [])}
    else:
        doc = _load_json(cell_dir / "exact-tap.json", "exact-tap.json")
        checks = {str(c["step"]): c.get("table_sha256") for c in doc.get("checks", [])}
    rep = receipt.get("reproducibility") or {}
    return dict(status=cell.get("status"), checks=checks, initial_models=rep.get("initial_models"),
                batch_sequence_sha256=rep.get("batch_sequence_sha256"), recipe=cell.get("recipe"),
                initial_state_sha256=rep.get("initial_state_sha256"))


def compare_fingerprints(v3, v4):
    """(problems, notes). Gating: status, every per-check sha, initial model digests, batch sequence, and the v4 recipe
    restricted to the v3 keys. Notes: extra recipe keys on the candidate checkout and initial_state_sha256 equality."""
    problems, notes = [], {}
    for k in ("status", "initial_models", "batch_sequence_sha256"):
        if _canon(v3.get(k)) != _canon(v4.get(k)):
            problems.append(f"{k} differs")
    if v3.get("checks") != v4.get("checks"):
        diff = sorted((set(v3["checks"]) ^ set(v4.get("checks") or {}))
                      | {s for s in v3["checks"] if (v4.get("checks") or {}).get(s) != v3["checks"][s]}, key=int)
        problems.append(f"per-check sha256 differ at steps {diff[:5]}")
    r3, r4 = v3.get("recipe") or {}, v4.get("recipe") or {}
    changed = sorted(k for k in r3 if _canon(r3[k]) != _canon(r4.get(k)))
    if changed:
        problems.append(f"recipe fields differ: {changed[:6]}")
    notes["extra_recipe_keys"] = sorted(set(r4) - set(r3))
    notes["initial_state_sha256_equal"] = v3.get("initial_state_sha256") == v4.get("initial_state_sha256")
    return problems, notes


def verify_anchors(anchors_path=ANCHORS, anchor_runs=ANCHOR_RUNS, log=None):
    """SPEC-B section 4: every anchor re-run on the candidate checkout must reproduce its recorded v3 fingerprint.
    Returns {status VALID|INVALID, anchors: [...], reason}. Any missing run or mismatch -> INVALID."""
    log = log or Log(None)
    try:
        doc, sha = _step_b_bound(anchors_path, ANCHORS_SCHEMA)
    except _Reject as r:
        return dict(status="INVALID", reason=r.reason, anchors=[], path=str(anchors_path))
    rows, bad = [], []
    if not doc.get("anchors"):
        return dict(status="INVALID", reason="no anchors declared", anchors=[], path=str(anchors_path), sha256=sha)
    for a in doc["anchors"]:
        d = Path(anchor_runs) / a["identity"] / a["candidate"]
        try:
            fp = fingerprint(a["identity"], d)
            problems, notes = compare_fingerprints(a["fingerprint"], fp)
            cell = json.loads((d / "cell.json").read_text())
            if cell.get("master_commit") != common.MASTER_COMMIT:
                problems.append(f"anchor ran on {cell.get('master_commit')!r}, not the declared checkout "
                                f"{common.MASTER_COMMIT!r}")
        except _Reject as r:
            problems, notes = [f"anchor run unreadable: {r.reason}"], {}
        rows.append(dict(identity=a["identity"], candidate=a["candidate"], dir=str(d), problems=problems, **notes))
        if problems:
            bad.append(f"{a['identity']}/{a['candidate']}: {'; '.join(problems)}")
        log("anchor", identity=a["identity"], candidate=a["candidate"], ok=not problems, problems=problems[:3])
    return dict(status="VALID" if not bad else "INVALID", reason="; ".join(bad) or None, anchors=rows,
                path=str(anchors_path), sha256=sha)


def freeze_chain_status(manifest, step_b_files):
    """Review fix: the step-B declarations the selection reads (candidates, carried, anchors) must sit beside the
    step-B manifest whose sha256 the bound step-C manifest records, and the step-B files and bound harness code must
    be unchanged since the freeze (common.freeze_chain). {status VALID|INVALID|NOT_CHECKED, reasons}; NOT_CHECKED
    (no bound step-C manifest) is already INVALID through the card manifest."""
    if manifest.get("status") != "BOUND":
        return dict(status="NOT_CHECKED", reasons=["no bound step-C manifest"])
    reasons = []
    for d in sorted({str(Path(f).parent) for f in step_b_files if f is not None}):
        try:
            common.freeze_chain(Path(manifest["path"]).parent, d)
        except common.ManifestError as e:
            reasons.append(f"{d}: {e}")
    return dict(status="VALID" if not reasons else "INVALID", reasons=reasons)


def selection_digest(sel):
    """json sha256 of the selection record (H1's lock and cell bind it; records.json carries it)."""
    return common.json_sha256(jsonable(sel))


def _h1_digest_ok(runs_dir, candidate, digest, manifest_sha):
    """Gap 5: the H1 cell records the selection digest it was run for (cell.json inputs.selection)."""
    try:
        cell = json.loads((Path(runs_dir) / common.ID_H1 / candidate / "cell.json").read_text())
    except (OSError, ValueError):
        return False
    rec = (cell.get("inputs") or {}).get("selection") or {}
    return rec.get("selection_json_sha256") == digest and rec.get("manifest_sha256") == manifest_sha \
        and rec.get("selected") == candidate


def score_all(runs_dir=None, cards=None, manifest=None, out_path=None, score_table=None, log=None,
              default_recipe=None, frozen_candidates=FROZEN_CANDIDATES, carried_path=CARRIED, anchors_path=ANCHORS,
              anchor_runs=ANCHOR_RUNS, carried_only=None):
    """Score every new v4 cell and every carried v3 cell and write records.json (SPEC-B sections 4-5).
    Order: anchors (any mismatch -> selection INVALID, nothing scored) -> new cells under runs/ (a carried candidate
    re-run in v4 is INVALID) -> carried cells (score_carried) -> competence over rank_v4.GATING -> rank_v4.select ->
    selection digest -> H1 (INELIGIBLE unless SELECTED, same candidate and the recorded selection digest matches).
    v3 rules kept: the field is the frozen candidate set; an unbound set or a gating card not ADMITTED -> BLOCKED;
    v4: an unbound card manifest -> INVALID."""
    runs_dir = Path(runs_dir) if runs_dir else common.V4 / "runs"
    if cards is None:
        cards, manifest = load_cards()
    manifest = manifest or dict(status="INVALID", reason="no manifest", bound_code={})
    log = log or Log(None)
    score_table = score_table or _default_score_table()
    dr = default_recipe or _default_recipe()
    bound_code = manifest.get("bound_code") or {}
    idents = {}
    for i in ORDER:
        ce = cards.get(i)
        st, why = card_state(ce["card"]) if ce else ("MISSING", "no card")
        if ce and ce.get("bound") is False:
            st, why = "INVALID", f"card not bound by the frozen manifest: {ce.get('bound_reason')}"
        idents[i] = dict(role=ROLES[i], cohort=(ce or {}).get("card", {}).get("cohort"), card_path=(ce or {}).get("path"),
                         card_sha256=(ce or {}).get("sha256"), card_state=st, card_state_reason=why)
    anchors = verify_anchors(anchors_path, anchor_runs, log)
    fc = load_frozen_candidates(frozen_candidates)
    chain = freeze_chain_status(manifest, (frozen_candidates, carried_path, anchors_path))
    carried_doc = {}
    if Path(carried_path).is_file():
        try:
            carried_doc = json.loads(Path(carried_path).read_text())
        except ValueError:
            carried_doc = {}
    carried_keys = {(c["identity"], c["candidate"]) for c in carried_doc.get("cells", [])}
    cells, carried = [], dict(status="NOT_SCORED", reason="anchors INVALID: nothing is scored")
    if anchors["status"] == "VALID":
        for i in ORDER:
            d = runs_dir / i
            if not d.is_dir():
                continue
            spec = g1d_spec(cards[i]["card"]) if cards.get(i) and cards[i]["card"].get("cohort") == "continuous" \
                else None
            for cd in sorted(p for p in d.iterdir() if p.is_dir()):
                t0 = time.time()
                if (i, cd.name) in carried_keys:
                    rec = _bad(i, cd.name, "INVALID", "a carried v3 cell was re-run in v4 (carried cells are never "
                                                      "executed; the carried record is used)")
                else:
                    try:
                        rec = score_cell(i, cd.name, cd, cards.get(i), score_table, spec,
                                         acquire_card_sha256=(cards.get(common.ID_R8A) or {}).get("sha256"),
                                         bound_code=bound_code)
                    except (gap_v3.CardError, RuntimeError):
                        raise
                    except Exception as e:  # noqa: BLE001  (a scoring crash is an INVALID record, never a FAIL)
                        rec = _bad(i, cd.name, "INVALID", f"scoring error: {type(e).__name__}: {e}")
                rec.update(carried=False, source_label=common.MASTER_COMMIT)
                cells.append(rec)
                log("cell", identity=i, candidate=cd.name, status=rec["status"], verdict=rec.get("verdict"),
                    v1=rec.get("v1"), binding=rec.get("binding_gate"), seconds=round(time.time() - t0, 2))
        new_keys = {(c["identity"], c["candidate"]) for c in cells}
        crecs, carried = score_carried(cards, score_table, carried_path, bound_code=bound_code, log=log,
                                       only=carried_only)
        cells += [c for c in crecs if (c["identity"], c["candidate"]) not in new_keys]
    ignored = sorted(p.name for p in runs_dir.iterdir() if p.is_dir() and p.name not in ORDER) if runs_dir.is_dir() else []
    if ignored:
        log("ignored_run_dirs", dirs=ignored)
    by = {(c["identity"], c["candidate"]): c for c in cells}
    on_disk = sorted({c["candidate"] for c in cells if c["identity"] in (*GATING, common.ID_R8H)})
    if fc["status"] == "BOUND":   # fixer (B-1), finding 2: the field is the frozen set, never the dirs present
        missing = sorted(set(fc["candidates"]) - set(on_disk))
        extra = sorted(set(on_disk) - set(fc["candidates"]))
        names = sorted(set(fc["candidates"]) | set(on_disk))
    else:
        missing, extra, names = [], [], on_disk
        log("frozen_candidates", status=fc["status"], path=fc.get("path"), reason=fc.get("reason"))
    gating_ok = all(idents[t]["card_state"] == "ADMITTED" for t in GATING)
    cands = {}
    for n in names:
        comp, why = rank_v4.competent({t: by.get((t, n)) for t in GATING})
        if not gating_ok and comp != rank_v3.INELIGIBLE:   # B-1: eligibility needs no card (no numbers)
            comp, why = None, "not determined: a gating identity is not admitted"
        if n in missing:
            comp, why = None, "not determined: frozen candidate with no cell (not run)"
        elif n in extra:   # fixer (B-1 review): not a candidate, so not in the field select() ranges over
            comp, why = None, ("not a frozen candidate: cells scored and shown, never selectable, not counted by the "
                               f"selection (was {comp if isinstance(comp, str) else 'competent=' + str(comp)})")
        inel = comp == rank_v3.INELIGIBLE
        r8 = by.get((common.ID_R8A, n))
        cands[n] = dict(competent=comp, competent_reason=why, eligibility=INELIGIBLE if inel else "ELIGIBLE",
                        frozen=(n in fc["candidates"]) if fc["status"] == "BOUND" else None,
                        ineligible_short=(r8 or {}).get("ineligible_short") if inel else None,
                        labels=(fc.get("labels") or {}).get(n),
                        U={t: (by.get((t, n)) or {}).get("U") for t in GATING},
                        v1={t: (by.get((t, n)) or {}).get("v1") for t in GATING},
                        cohort={t: (by.get((t, n)) or {}).get("cohort") for t in GATING},
                        cells={t: (by.get((t, n)) or {}).get("status", "NOT_RUN") for t in ORDER})
    field = {n: c for n, c in cands.items() if n not in extra}
    par = rank_v4.pareto_layers(field)
    for n, c in cands.items():
        c["pareto"] = par["layer_of"].get(n)
    invalid, blocked = [], []
    if anchors["status"] != "VALID":
        invalid.append(f"anchors not reproduced on the candidate checkout ({anchors.get('reason')})")
    if manifest.get("status") != "BOUND":
        invalid.append(f"card manifest not bound ({manifest.get('reason')})")
    if chain["status"] == "INVALID":
        invalid.append(f"freeze chain broken ({'; '.join(chain['reasons'])})")
    unbound = [t for t in ORDER if idents[t]["card_state"] == "INVALID"]
    if unbound:
        invalid.append(f"card bytes not bound by the frozen manifest: {', '.join(unbound)}")
    if carried.get("status") not in ("VALID", "NOT_SCORED"):   # review fix: PARTIAL_INVALID is fatal too
        invalid.append(f"carried cells {carried.get('status')} ({carried.get('reason') or carried.get('invalid')})")
    if not gating_ok and not unbound:
        bad = [f"{t}: {idents[t]['card_state']}" for t in GATING if idents[t]["card_state"] != "ADMITTED"]
        blocked.append(f"gating card not admitted ({'; '.join(bad)})")
    if fc["status"] != "BOUND":
        blocked.append(f"no frozen candidate set bound ({fc['status']}: {fc.get('reason')}; {fc.get('path')})")
    if invalid:
        sel = dict(status="INVALID", selected=None, headline=f"no selection (INVALID): {'; '.join(invalid)}",
                   h1="not run (H1 stays untouched)")
    elif blocked:
        sel = dict(status="BLOCKED", selected=None, headline=f"no selection: {'; '.join(blocked)}",
                   h1="not run (H1 stays untouched)")
    else:
        sel = rank_v4.select(field, default_recipe=dr or common.DEFAULT_RECIPE_EXPECTED)
    digest = selection_digest(sel)
    # H1 is the confirmation of the frozen selection only (D1; fixer finding R3-2; v4 gap 5): an H1 cell for a
    # candidate other than the selected one, without a SELECTED outcome, or whose recorded selection digest is not
    # this selection's, is INELIGIBLE with no numbers.
    for k, c in enumerate(cells):
        if c["identity"] != common.ID_H1:
            continue
        if sel.get("status") == "SELECTED" and c["candidate"] == sel.get("selected") and \
                _h1_digest_ok(runs_dir, c["candidate"], digest, manifest.get("sha256")):
            continue
        cells[k] = _bad(common.ID_H1, c["candidate"], "INELIGIBLE",
                        f"H1 present without a matching selection (selection {sel.get('status')}, selected "
                        f"{sel.get('selected')!r}, digest {digest[:16]})", original_status=c.get("status"))
        log("h1_ineligible", candidate=c["candidate"], original_status=c.get("status"), selection=sel.get("status"))
        if c["candidate"] in cands:
            cands[c["candidate"]]["cells"][common.ID_H1] = "INELIGIBLE"
    inel = {n: c["ineligible_short"] for n, c in field.items() if c["competent"] == rank_v3.INELIGIBLE}
    other = {n: {t: cands[n]["cells"].get(t, "NOT_RUN") for t in GATING if t != common.ID_R8A} for n in inel}
    scope_inel = dict(count=len(inel), of=len(field), candidates=inel, other_gating=other,
                      by_configuration=dict(sorted(_count_labels(
                          (by.get((common.ID_R8A, n)) or {}).get("recipe_implied") for n in inel).items())),
                      rule=rank_v3.INELIGIBLE_RULE)
    integrity = [dict(identity=c["identity"], candidate=c["candidate"], reason=str(c.get("reason") or "")[:240],
                      original_status=c.get("original_status"), carried=c.get("carried"))
                 for c in cells if c["status"] == "INVALID"]
    cset = {k: v for k, v in fc.items() if k not in ("candidates", "labels")}
    cset.update(missing=missing, extra=extra, scored=len(on_disk), rule=CANDIDATE_SET_RULE)
    out = dict(schema=SCHEMA, policy_id=rank_v4.POLICY_ID, generated_by="v4/lib/score_cells.py",
               master_commit=common.MASTER_COMMIT, checkout=dict(commit=common.MASTER_COMMIT_FULL,
                                                                 worktree=str(common.MASTER) if common.MASTER else None,
                                                                 source_sha256=common.MASTER_SOURCE_SHA256),
               default_recipe=dr, default_recipe_expected=common.DEFAULT_RECIPE_EXPECTED, gating=list(GATING),
               identities=idents, manifest=manifest, freeze_chain=chain, candidate_set=cset, anchors=anchors,
               carried=carried,
               scope=SCOPE, scope_ineligible=scope_inel, integrity=integrity, uncertainty=UNCERTAINTY,
               rules=dict(gap=gap_v3.RULE_ID, robust_lcb=rank_v3.ROBUST_LCB, bootstrap=rank_v3.BOOT_SCHEME,
                          continuous_interval=f"{rank_v3.PCT} percentile order statistics, per-comparison marginal",
                          interval_order="same identity and cohort; A beats B iff max U(A) < min U(B)",
                          dominance="endpoint, complete vectors, partitioned by cohort keys",
                          competent="exact sustained PASS on ring8 acquire and the proxy, robust PASS on gaussian1d"),
               cells=cells, candidates=cands, pareto=par, selection=sel, selection_digest=digest,
               ignored_run_dirs=ignored)
    out = jsonable(out)
    if out_path:
        common.write_json(out_path, out)
        log("records", path=str(out_path), cells=len(cells), selection=sel.get("status"), digest=digest)
    return out


def _count_labels(category_lists):
    """{config label: number of INELIGIBLE candidates} (a candidate counts once per distinct label)."""
    out = {}
    for cats in category_lists:
        for label in dict.fromkeys(served_pins.CONFIG_LABELS.get(c, str(c)) for c in (cats or [])):
            out[label] = out.get(label, 0) + 1
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--runs", type=Path, default=common.V4 / "runs")
    ap.add_argument("--cards", type=Path, default=DECL)
    ap.add_argument("--card", action="append", default=[], help="ID=PATH override (an override is never bound: INVALID)")
    ap.add_argument("--out", type=Path, default=common.V4 / "selection" / "records.json")
    ap.add_argument("--log", type=Path, default=common.V4 / "logs" / "score_cells.log")
    ap.add_argument("--candidates", type=Path, default=FROZEN_CANDIDATES)
    ap.add_argument("--carried", type=Path, default=CARRIED)
    ap.add_argument("--anchors", type=Path, default=ANCHORS)
    ap.add_argument("--anchor-runs", type=Path, default=ANCHOR_RUNS)
    a = ap.parse_args(argv)
    import torch
    torch.set_num_threads(1)
    common.ensure_master_on_path()
    cards, manifest = load_cards(a.cards, dict(s.split("=", 1) for s in a.card))
    log = Log(a.log)
    log("start", runs=str(a.runs), cards={k: v["sha256"] for k, v in cards.items()}, candidates=str(a.candidates),
        checkout=common.verified())
    out = score_all(a.runs, cards, manifest, a.out, log=log, frozen_candidates=a.candidates, carried_path=a.carried,
                    anchors_path=a.anchors, anchor_runs=a.anchor_runs)
    print(json.dumps(dict(records=str(a.out), cells=len(out["cells"]), selection=out["selection"]["status"],
                          selected=out["selection"].get("selected"), selection_digest=out["selection_digest"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
