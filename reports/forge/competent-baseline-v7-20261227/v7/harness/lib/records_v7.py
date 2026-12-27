"""records_v7 (BUILD-v7 O2): v6 scorer binding, records loader and anchor fingerprint check.

* ``bind_v6(worktree, commit)`` re-roots the v6 code in this process: ``O/v7/lib/common.py`` (byte copy of
  v6/lib/common.py, ROOT = V3..V6 = O/v7, archives and policy paths unchanged) is imported as ``common`` (and
  ``lib.common``) BEFORE any v6 module, then configured with the FC checkout (common.configure + ensure_master_on_path:
  HEAD == FC commit, clean tree, particlegan imported from it). v6 modules are then imported in place (v6_layout
  path order); ``v7/harness/run`` precedes ``v6/run`` so ``run_preh2`` is the v7 copy (``run_preh2.py.v7.diff``).
  Every v6 read target that common would re-root (cards, PRE2 card + receipt, v4 proxy manifest, v6 anchors) is passed
  explicitly below. Nothing here writes a v6 path.
* ``V6Scorer`` = the v6 scorer functions by import: ``score_cells.score_cell`` (verdict, terminal passes, v1/v1_e,
  provenance, digests, DIVERGED rule) with ``score_cells_v6.dispatch_score_table`` and ``load_cards_v6`` (cards bound by
  the v6 step-C manifest); provenance label/commit = the FC commit; PX manifest = the bound v4 step-C manifest; PRE1:
  run_preh1.cell_provenance on the v7 PRE1 ledger after the FC ``created`` time; PRE2: the v7 copy's cell_provenance
  (FC membership + census, FC commit) and the copy's sha as the runner binding (declared: the card's runner sha is the
  unmodified v6 file's). Scoring atoms identities loads ``exact_eval`` -> ``line3_law`` and the line1d hosts load
  ``h1_host`` (v6 wiring, declared as in v6: DECLARED_IMPORTS); importing this module or loading/ranking records loads
  neither (itest, fresh process).
* ``load_attempts`` turns ``v7/runs/<phase>/<identity>/<recipe>[__rerun<k>]/cell.json`` into the raw attempts that
  score_cells_v7 consumes (status, verdict, terminal_passes, v1, v1_e, stream/recipe facts from the host receipt,
  per-check shas, content hash = sha of the v6 fingerprint). ``build_records`` adds the step-B stream references and
  the step-C batch-consumption problems and calls score_cells_v7.score_all.
* ``verify_anchors`` ports the v6 anchor rule (score_cells.fingerprint + compare_fingerprints, by import) against the
  v6 step-B anchors.json (bound by the v6 step-B manifest): each anchor of run_selection_v7.ANCHORS re-run on the FC
  checkout must reproduce its reference fingerprint, record the FC commit, carry a v7-wrapper.json naming this FC
  and the step-B numeric environment. Any mismatch -> INVALID (the anchors phase gates nothing else by itself).
"""
from __future__ import annotations

import copy
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import v7_layout as L
import commit_v7 as CM
import ledger_v7 as LG
import rank_v7 as RK
import score_cells_v7 as SC7
import stream_v7 as S

Refused = L.Refused
V7 = L.V7
RUN_DIR = L.HARNESS / "run"
V7_COMMON = V7 / "lib" / "common.py"
V6_COMMON_SHA256 = "2f1cbed7d941b43d8e4c1dad2944b155eda3a114d754d4965f46441fef40452f"
V6_DECL = L.O / "v6" / "declarations"
V4_DECL = L.O / "v4" / "declarations"
PREH1_DIR = L.O / "v5" / "preh1"
PREH2_DIR = L.O / "v6" / "preh2"
ANCHOR_REFS = V6_DECL / "step-B" / "anchors.json"
ANCHORS_SCHEMA = "competent-baseline-v6-anchors-v1"
PREH2_COPY = RUN_DIR / "run_preh2.py"
WRAPPER_SIDECAR = "v7-wrapper.json"
NUMERIC_ENV = ("python", "torch", "numpy", "scipy")
DECLARED_IMPORTS = ("scoring or running R8A/R8H loads exact_eval -> line3_law (lib.line3_law in runners); PX, PRE1 "
                    "and PRE2 hosts load h1_host and line3_law (v4/v5/v6 wiring, unchanged); the H1 runner run_h1 is "
                    "never imported (PX uses run_preh1's verbatim copies as the run_h1 shim)")
RERUN = re.compile(r"^(?P<recipe>.+)__rerun(?P<k>[1-9][0-9]*)$")


def ledgers(v7=V7):
    return dict(pre1=Path(v7) / "logs" / "preh1-observations.jsonl", pre2=Path(v7) / "logs" / "preh2-observations.jsonl")


# ---------------------------------------------------------------- re-rooting the v6 code (runners and scorers)
def bind_v6(worktree, commit):
    """Import O/v7/lib/common.py as ``common`` before any v6 module, verify the re-rooting, configure and verify the FC
    checkout, then import v6_layout (v6 path order) with v7/harness/run first. Returns ``common``. Raises Refused."""
    m = sys.modules.get("common")
    if m is None:
        sys.path.insert(0, str(V7 / "lib"))
        try:
            import common as m  # noqa: PLC0415  (O/v7/lib/common.py: the re-rooted v6 common)
        finally:
            sys.path.remove(str(V7 / "lib"))
    if Path(m.__file__).resolve() != V7_COMMON.resolve():
        raise Refused(f"common is loaded from {m.__file__}, not v7/lib/common.py (v6 code imported first?)")
    if L.sha256_file(V7_COMMON) != V6_COMMON_SHA256 or sys.modules.get("lib.common") is not m:
        raise Refused("v7/lib/common.py is not the v6 common bytes, or lib.common is another module")
    v7r = V7.resolve()
    if {Path(getattr(m, k)).resolve() for k in ("ROOT", "V3", "V4", "V5", "V6")} != {v7r} or \
            Path(m.O).resolve() != L.O.resolve() or \
            {Path(m.PREH1_LEDGER).parent.resolve(), Path(m.PREH2_LEDGER).parent.resolve()} != {(v7r / "logs")}:
        raise Refused("common is not re-rooted at O/v7 (runs/logs/ledgers would leave v7)")
    try:
        m.configure(worktree, commit, m.source_sha256(worktree))
        m.ensure_master_on_path()
    except m.CheckoutError as e:
        raise Refused(f"FC checkout not verified: {e}") from None
    hlib = str(L.O / "v6" / "harness" / "lib")
    if hlib not in sys.path:
        sys.path.insert(0, hlib)
    import v6_layout  # noqa: PLC0415  (v6 path order: harness/lib, harness/run, v6, v6/lib first; v6/run, v6/preh2 last)
    if v6_layout.common is not m:
        raise Refused("v6_layout bound another common")
    while str(RUN_DIR) in sys.path:
        sys.path.remove(str(RUN_DIR))
    sys.path.insert(0, str(RUN_DIR))
    return m


def field_of(fc, fc_sha256):
    """The v7 field (FC candidates + r4, census at the FC commit) in the shape run_preh2.FIELD returns (the v7 copy)."""
    rows = [*fc["candidates"], fc["calibration_reference"]]
    names = [r["name"] for r in rows]
    doc = dict(names=names, census={r["name"]: r["recipe_dict_sha256"] for r in rows},
               candidates_sha256=fc_sha256, manifest_sha256=fc_sha256, commit=fc["checkout"]["commit"],
               observation_field=names,                     # floor: every FC recipe (the v6 PRE2 field is v6's)
               r4_binding=dict(preset=None, commit=fc["checkout"]["commit"]))   # r4 bound by core sha in scoring
    return lambda candidates_dir=None: copy.deepcopy(doc)


def bind_preh2_floor(common):
    """Declared rebinding for the PRE2 floor: the v6 pre-H2 card dir in place (read only); ledger stays v7/logs."""
    common.PREH2_DIR, common.PREH2_STEP_B = PREH2_DIR, PREH2_DIR / "step-B"
    if Path(common.PREH2_LEDGER).resolve() != (V7 / "logs" / "preh2-observations.jsonl").resolve():
        raise Refused("PREH2_LEDGER is not v7/logs/preh2-observations.jsonl")


def import_preh2_copy(fc, fc_sha256):
    c = sys.modules["common"]
    bind_preh2_floor(c)
    import run_preh2  # noqa: PLC0415  (v7/harness/run/run_preh2.py: v6 bytes + run_preh2.py.v7.diff)
    if Path(run_preh2.__file__).resolve() != PREH2_COPY.resolve():
        raise Refused(f"run_preh2 resolved to {run_preh2.__file__}, not the v7 copy")
    if Path(run_preh2.MANIFEST_DIR).resolve() != PREH2_DIR.resolve():
        raise Refused("run_preh2 was imported before the PRE2 floor binding")
    run_preh2.FIELD = field_of(fc, fc_sha256)
    return run_preh2


def rebind_sources(sources, runner_file):
    """D3 as v6 v6_layout.rebind_sources, for the v7 root: a runner's BOUND_SOURCES (h1_host.exact_run resolves them
    against common.V3 = v7) rebound element-wise to the same bytes: the runner file itself (``run/...``), a v7 file
    where one exists (lib/common.py, lib/h1_host.py -> v6 bytes), else ``../v6/<s>`` or ``../v6/harness/<s>``. Every
    file except common and the runner must equal its v5 archive file when the archive has one. Raises Refused."""
    out = []
    for s in sources:
        if s.startswith("run/"):
            p = Path(runner_file)
        else:
            p = next((q for q in (V7 / s, L.O / "v6" / s, L.O / "v6" / "harness" / s) if q.is_file()), None)
            if p is None:
                raise Refused(f"bound source {s} has no v7/v6 path")
            arch = L.O / "v5" / s
            if s != "lib/common.py" and arch.is_file() and L.sha256_file(p) != L.sha256_file(arch):
                raise Refused(f"bound source {s} differs from v5/{s}")
        out.append(os.path.relpath(str(p), str(V7)))
    return tuple(out)


# ---------------------------------------------------------------- v6 scorer binding
def sidecar_env_problems(cell_dir, r0_env_files):
    """E23 (fix pass 5 item 10): the floor cell's v7-wrapper.json must record the interpreter/numeric-stack file
    hashes R0 pinned (environment_files); a missing sidecar or any differing file -> a problem (the cell is INVALID)."""
    try:
        side = json.loads((Path(cell_dir) / WRAPPER_SIDECAR).read_text())
    except (FileNotFoundError, ValueError) as e:                      # missing or malformed: a fact about the cell
        return [f"no readable {WRAPPER_SIDECAR}: {type(e).__name__}"]
    except OSError as e:                                              # E52: a read failure is no fact
        raise L.Transient(f"{WRAPPER_SIDECAR}: {type(e).__name__}") from None
    got = side.get("environment_files") or {}
    diff = sorted(k for k in set(got) | set(r0_env_files or {}) if got.get(k) != (r0_env_files or {}).get(k))
    return [f"{WRAPPER_SIDECAR} environment_files differ from R0: {diff[:6]}"] if diff or not r0_env_files else []


class V6Scorer:
    """``scorer(identity, recipe, cell_dir) -> v6 record`` for the dev floor, on the FC checkout."""

    def __init__(self, fc, fc_sha256, *, worktree=L.CHECKOUT, v7=V7):
        self.fc, self.fc_sha, self.commit = fc, fc_sha256, fc["checkout"]["commit"]
        self.common = c = bind_v6(worktree, self.commit)
        import score_cells as SC  # noqa: PLC0415  (v6 byte copy of the v5 scorer)
        import score_cells_v6 as SC6  # noqa: PLC0415
        self.SC, self.SC6 = SC, SC6
        self.p2 = import_preh2_copy(fc, fc_sha256)
        self.cards, self.manifest = SC6.load_cards_v6(V6_DECL, overrides={S.ID_PRE2: PREH2_DIR / f"{S.ID_PRE2}.json"})
        self.px_manifest = c.bound_manifest(V4_DECL, c.MANIFEST_SCHEMA_V4)[1]
        self.ledgers = ledgers(v7)
        self.created = fc["created"]
        L.code_guard(Path(v7) / "rule" / "RULE-RECEIPT.json")     # item 10: after every scorer import
        self.env_files = L.read_receipt(Path(v7) / "rule" / "RULE-RECEIPT.json")[0].get("environment_files")

    def __call__(self, identity, recipe, cell_dir):
        SC = self.SC
        cards = self.cards
        kw = dict(label=self.commit[:9], commit=self.commit, bound_code={})
        env = sidecar_env_problems(cell_dir, self.env_files)              # E23: run under R0's pinned stack
        if env and (Path(cell_dir) / "cell.json").is_file():
            return SC._bad(identity, recipe, "INVALID", f"sidecar: {env[0]}")
        try:
            if identity == S.ID_PRE2:
                return self._pre2(recipe, cell_dir, kw)
            spec = SC.g1d_spec(cards[S.ID_G1D]["card"]) if identity == S.ID_G1D else None
            return SC.score_cell(identity, recipe, cell_dir, cards.get(identity), self.SC6.dispatch_score_table, spec,
                                 acquire_card_sha256=(cards.get(S.ID_R8A) or {}).get("sha256"),
                                 px_manifest=self.px_manifest,
                                 preh1=dict(ledger=self.ledgers["pre1"], step_b_utc=self.created, preh1_dir=PREH1_DIR),
                                 **kw)
        except (SC._Reject, *L.DETERMINISTIC) as e:                      # E52: the E41 rule (ManifestError: ValueError)
            return SC._bad(identity, recipe, "INVALID", f"scoring error: {type(e).__name__}: {getattr(e, 'reason', e)}")
        except Exception as e:  # noqa: BLE001
            raise L.Transient(f"floor scorer: {type(e).__name__}: {str(e)[:300]}") from None

    def _pre2(self, recipe, cell_dir, kw):
        """score_cells_v6.score_preh2_cell with the v7 copy: runner binding = the copy's sha (declared), provenance =
        the copy's cell_provenance (FC membership + census, FC commit, v7 PRE2 ledger after FC created)."""
        SC = self.SC
        entry = copy.deepcopy(self.cards[S.ID_PRE2])
        entry["card"].setdefault("host", {})["runner_sha256"] = L.sha256_file(PREH2_COPY)
        rec = SC.score_cell(S.ID_PRE2, recipe, cell_dir, entry, self.SC6.dispatch_score_table, **kw)
        cp = Path(cell_dir) / "cell.json"
        if not cp.is_file():
            return rec
        cell = json.loads(cp.read_text())
        try:
            state, why = self.p2.cell_provenance(cell, self.cards[S.ID_PRE2]["card"], cell_dir=Path(cell_dir),
                                                 ledger=self.ledgers["pre2"], step_b_utc=self.created,
                                                 step_b_manifest_sha256=self.fc_sha)
        except (SC._Reject, *L.DETERMINISTIC) as e:                      # E52
            state, why = "INVALID", f"{type(e).__name__}: {e}"
        under = {k: rec.get(k) for k in ("status", "verdict", "terminal_passes", "v1")}
        if state != "VALID":
            return SC._bad(S.ID_PRE2, recipe, "INVALID", f"pre-H2 provenance (v7): {why}", underlying=under)
        if rec.get("status") == "COMPLETE" and rec.get("verdict") != cell.get("verdict"):
            return SC._bad(S.ID_PRE2, recipe, "INVALID", "re-score verdict != cell.json verdict (H2)", underlying=under)
        return rec

    def fingerprint(self, identity, cell_dir):
        try:
            return self.SC.fingerprint(identity, cell_dir)
        except self.SC._Reject as e:         # v6: a file it cannot read; the cause is the reject's context
            if isinstance(e.__context__, OSError) and not isinstance(e.__context__, FileNotFoundError):
                raise L.Transient(f"fingerprint: {type(e.__context__).__name__}") from None                       # E66
            return None


# ---------------------------------------------------------------- holdout scorer (O3; one fresh process per cell)
HOLDOUT_SCRIPT = V7 / "holdout" / "lib" / "holdout_v7.py"


def holdout_scorer(kind, *, python=None, extra=(), timeout=900):
    """``scorer(identity, recipe, cell_dir) -> v6 record`` for the pre-H or H phase: each cell is scored by
    ``holdout_v7.py score`` in a fresh process bound to that holdout (one identity per process; the floor scorer's
    v6 PRE2 binding never shares it). The child's refusal or crash is an INVALID record, never a number."""
    import subprocess  # noqa: PLC0415
    if kind not in ("preH", "H"):
        raise Refused(f"holdout_scorer is for preH/H, not {kind}")
    py = list(python or L.interpreter())

    def scorer(identity, recipe, cell_dir):
        argv = [*py, str(HOLDOUT_SCRIPT), "score", "--kind", kind, "--recipe", recipe, "--cell", str(cell_dir),
                "--identity", identity, *extra]
        try:
            p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise L.Transient(f"holdout scorer could not run: {type(e).__name__}") from None
        try:
            out = json.loads(p.stdout.strip().splitlines()[-1])
        except (IndexError, ValueError):   # E28 B: a crashed scorer is no record (retryable), never INVALID
            raise L.Transient(f"holdout scorer exit {p.returncode} without a record: {p.stderr.strip()[-300:]}") \
                from None
        if not isinstance(out, dict) or "transient" in out:     # E33: bind/import/environment/read failure
            raise L.Transient(f"holdout scorer exit {p.returncode}: no record ({str(out.get('transient', '') if isinstance(out, dict) else '')[:300]})")
        if p.returncode != 0 or "refused" in out:
            return dict(identity=identity, candidate=recipe, status="INVALID",
                        reason=f"holdout scorer: {out.get('refused') or p.returncode}")
        return out
    return scorer


# ---------------------------------------------------------------- raw attempts for score_cells_v7
def holdout_content_sha256(cell_dir):
    """Holdout attempts (item 6): sha256 over cell.json || host/receipt.json bytes; None if either is missing."""
    a, b = Path(cell_dir) / "cell.json", Path(cell_dir) / "host" / "receipt.json"
    if not a.is_file() or not b.is_file():
        return None
    return L.sha256_bytes(a.read_bytes() + b"\n" + b.read_bytes())


def _fact(fn, default):
    """E57: a fact read from files. Missing or malformed: ``default`` (scored as such); any other failure is no fact
    about the object (Transient)."""
    try:
        return fn()
    except (FileNotFoundError, *L.DETERMINISTIC):
        return default
    except Exception as e:  # noqa: BLE001
        raise L.Transient(f"unreadable: {type(e).__name__}: {str(e)[:200]}") from None


def cell_doc(d):
    """The attempt's cell.json object; None when it is missing. One that does not read or parse is no answer, at every
    clock (E63 as amended by E70)."""
    try:
        return {**json.loads((Path(d) / "cell.json").read_text())}
    except FileNotFoundError:
        return None
    except Exception as e:  # noqa: BLE001
        raise L.Transient(f"cell.json: {type(e).__name__}: {str(e)[:200]}") from None


def raw_attempt(identity, recipe, cell_dir, rec, fingerprint=None):
    """The score_cells_v7 input of one attempt from its v6 record (+ host-receipt facts, per-check shas). Floor: content
    hash = sha of the v6 fingerprint; holdouts (identity preH/H): always holdout_content_sha256."""
    facts = _fact(lambda: S.cell_facts(cell_dir), {})
    fp = _fact(lambda: fingerprint(identity, cell_dir), None) if fingerprint else None      # no tap/draws: none
    checks = [dict(step=int(s), sha256=v) for s, v in sorted(((fp or {}).get("checks") or {}).items(),
                                                              key=lambda kv: int(kv[0]))]
    content = (_fact(lambda: holdout_content_sha256(cell_dir), None) if identity in ("preH", "H") else
               L.json_sha256(fp) if fp else None)
    keep = ("status", "verdict", "terminal_passes", "reason", "binding_gate", "kind", "U")
    return dict(identity=identity, recipe=recipe, status=rec.get("status"), verdict=rec.get("verdict"),
                terminal_passes=rec.get("terminal_passes"), v1=rec.get("v1"), v1_e=rec.get("v1_e"), facts=facts,
                checks=checks, content_sha256=content,
                v6_record={k: rec.get(k) for k in keep if k in rec})


def attempt_dirs(runs, phase, identity, recipe):
    """``<recipe>`` then ``<recipe>__rerun<k>`` (k ascending) under runs/<phase>/<identity>/: every started attempt
    dir, with or without cell.json (a dir without cell.json is an INCOMPLETE attempt; ERRATA-v7 E16). A gap (a
    ``__rerun<k>`` without the base dir and every earlier k) is refused."""
    base = Path(runs) / phase / identity
    rr = sorted((int(m["k"]), p) for p in base.iterdir() if (m := RERUN.match(p.name)) and m["recipe"] == recipe
                and p.is_dir()) if base.is_dir() else []
    first = [base / recipe] if (base / recipe).is_dir() else []
    if rr and (not first or [k for k, _ in rr] != list(range(1, len(rr) + 1))):
        raise Refused(f"{phase}/{identity}/{recipe}: attempt dirs have a gap ({[p.name for _, p in rr]})")
    return first + [p for _, p in rr]


def incomplete_record(identity, recipe, cell_dir):
    """The scorer record of a started attempt without cell.json: INCOMPLETE, no terminal number."""
    return dict(identity=identity, candidate=recipe, status="INCOMPLETE", verdict=None, terminal_passes=None,
                reason=f"{Path(cell_dir).name}: started, no cell.json")


def load_attempts(runs, fc, *, scorers, phases=("floor",), fingerprint=None, mute=None):
    """{phase: {recipe: {identity: [raw attempt, ...]}}}; ``scorers`` {phase: scorer(identity, recipe, dir)}. Floor
    identities = stream_v7.FLOOR; holdout phases use identity == phase (scorer: ``holdout_scorer(phase)``). An attempt
    whose scorer or files do not answer after the stage deadline (``answered``) is None: its cell is not scored
    (E60)."""
    def attempt(phase, i, n, d):
        def read():
            rec = incomplete_record(i, n, d) if cell_doc(d) is None else scorers[phase](i, n, d)
            return raw_attempt(i, n, d, rec, fingerprint)
        return answered(read, f"{phase}/{n}/{i} scorer", mute)
    names = [*fc["preference_order"], fc["calibration_reference"]["name"]]
    out = {}
    for phase in phases:
        if phase not in scorers:
            raise Refused(f"no scorer bound for phase {phase}")
        ids = S.FLOOR if phase == "floor" else (phase,)
        for n in names:
            for i in ids:
                att = [attempt(phase, i, n, d) for d in attempt_dirs(runs, phase, i, n)]
                if att:
                    out.setdefault(phase, {}).setdefault(n, {})[i] = att
    return out


HOLDOUT_REF_SCHEMA = "competent-baseline-v7-holdout-stream-ref-v1"


def holdout_ref(v7, kind):
    """The post-freeze holdout stream reference (holdout_v7.stream_ref) if the freeze receipt binds it (sha), else
    None (its cells score INVALID: no reference, never a fallback). A read failure is Transient (E57)."""
    d = Path(v7) / "holdout" / kind

    def read():
        try:
            doc, sha = L.read_receipt(d / "stream-ref.json", HOLDOUT_REF_SCHEMA)
        except Refused:                      # missing, unbound or malformed
            return None
        bound = (json.loads((d / "FREEZE-RECEIPT.json").read_text()).get("stream_ref") or {}).get("sha256")
        return dict(doc["reference"]) if bound == sha and doc.get("kind") == kind else None
    return _fact(read, None)


def stream_refs(path, v7=None, mute=None):
    """Step-B references of the floor identities + the holdout references (holdout_ref; None when not bound,
    UNANSWERED when unreadable after the stage deadline, E60)."""
    doc, _ = L.read_receipt(path, "v7-stream-refs-v1")
    if doc.get("status") != "OK":
        raise Refused("stream references are BLOCKED (step B)")
    refs = {k: v for k, v in doc["stream_references"].items() if k not in ("preH", "H")}
    for k in ("preH", "H"):
        refs[k] = answered(lambda k=k: holdout_ref(v7 or Path(path).parents[1], k), f"{k} stream reference", mute,
                           known=RK.UNANSWERED)
    return refs


def consumption(manifest_path):
    man, _ = L.read_receipt(manifest_path, "v7-manifest-v1")
    return man.get("batch_consumption") or {}


def real_holdout_status(v7, kind, *, python=None, extra=(), timeout=1800):
    """``holdout_v7.py check`` in a fresh process bound to ``kind`` -> its parsed status. E28 B: a child that cannot
    run, times out, crashes, prints no status (a refusal) or answers RETRY is Transient (the records refuse;
    retry), never a frozen BLOCKED."""
    import subprocess  # noqa: PLC0415
    argv = [*(python or L.interpreter()), str(HOLDOUT_SCRIPT), "check", "--kind", kind, "--v7", str(v7), *extra]
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise L.Transient(f"{kind} holdout check could not run: {type(e).__name__}") from None
    try:
        st = json.loads(p.stdout.strip().splitlines()[-1]).get("status")
    except (IndexError, ValueError, AttributeError):
        st = None
    if not st or st == "RETRY":
        raise L.Transient(f"{kind} holdout check gave no final status (exit {p.returncode}, {st}): retry")
    return st


def answered(fn, what, mute, known=None):
    """E37 (fix pass 9): THE rule for a check that does not answer (a Transient). ``mute`` None (the stage deadline
    has not passed): it propagates (retry). Otherwise the label ``what`` is recorded in ``mute`` (the record's
    ``unanswered``: never a confirmation, E60) and ``known`` is returned: the fact a ledger already records (E53: a
    re-check that does not answer never changes it), else a non-answer; the stage freezes as it stands."""
    try:
        return fn()
    except L.Transient:
        if mute is None:
            raise
        mute.append(what)
        return known


def ledger_facts(v7, *, cafile=L.TSA_CA, now=None, mute=None):
    """Item 3 (fix pass 3): allowed {phase: {recipe: 1 START + n approved RERUN lines}}, h_started, h_decision from
    the v7 law ledgers (ledger_v7.state). E21: an H_NOT_RUN CLOSE is re-verified (its recorded owner file, sha and
    token sha); E22: h_pending from the selection receipt's H run deadline (None without a selection receipt)."""
    allowed, st = {}, {}
    for k in ("preH", "H"):
        st[k] = LG.state(Path(v7) / "logs" / f"law-{k}-observations.jsonl")
        started = [r for s in st[k]["starts"] for r in s["recipes"]]
        allowed[k] = {r: 1 + sum(1 for x in st[k]["reruns"] if x["recipe"] == r) for r in started}
    h_decision = None
    if st["H"]["closed"] == "H_NOT_RUN":
        d = (st["H"].get("close") or {}).get("decision") or {}
        try:
            snap = answered(lambda: CM.owner_file(Path(v7).parent / str(d.get("path")), d.get("sha256"),
                                                  ("H_NOT_RUN",), cafile=cafile) if d.get("path") else {},
                            "H_NOT_RUN decision check", mute, known=d)     # E53: CLOSED H_NOT_RUN stays
        except L.Transient:
            raise
        except Refused as e:
            raise Refused(f"the H_NOT_RUN CLOSE line does not re-verify: {e}") from None
        if not snap or snap.get("tsr_sha256") != d.get("tsr_sha256"):
            raise Refused("the H_NOT_RUN CLOSE line does not re-verify (decision file, sha or token)")
        h_decision = "H_NOT_RUN"
    sel = Path(v7) / "selection" / "SELECTION-RECEIPT.json"
    h_pending, h_late = None, False
    if sel.is_file():
        doc = L.read_receipt(sel, CM.SCHEMA_SEL)[0]
        dl = doc.get("h_run_deadline_unix")
        h_pending = type(dl) is int and (time.time() if now is None else now) < dl
        who = (doc.get("selection") or {}).get("selected")
        h_late = type(dl) is int and answered(lambda: any(t >= dl for t in h_times(v7, st["H"], who)),
                                              "H completion time", mute, known=False)
    elif st["preH"]["starts"] and stage_closed(v7, "H", now=now):
        h_pending = False          # E34: the selection receipt can no longer be stamped: H cannot run (final)
    return dict(allowed=allowed, h_started=bool(st["H"]["starts"]), h_decision=h_decision, h_pending=h_pending,
                h_late=h_late)


def _unix(utc):
    import calendar  # noqa: PLC0415
    return calendar.timegm(time.strptime(utc, "%Y-%m-%dT%H:%M:%SZ"))


def h_times(v7, st_h, selected=None):
    """E28 E as amended by E54, E62 (amends E27 b): the SELECTED candidate's H START/RERUN times and the completion time
    of each of its attempts with a cell.json: the cell's own ``finished`` if finite and not before that attempt's
    START/RERUN, else the utc of the hash-chained queue ``run_end`` line (bookkeeping, stamped after the child exits; never a file mtime). Neither: no evidence of an on-time finish, counted as late. r4's lines never
    make H late (r4 can only make H INVALID). Any time at or after h_run_deadline_unix makes the outcome H_LAPSED."""
    v7 = Path(v7)
    q = v7 / "logs" / "queue-H-runs.jsonl"
    ends = {x.get("out"): _unix(x["utc"]) for x in (LG.C.entries(q) if q.is_file() else ())
            if x.get("event") == "run_end" and x.get("cell")}
    out = []
    for r in [selected] if selected else sorted({r for s in st_h["starts"] for r in s["recipes"]}):
        begun = {LG.start_out(x, r): _unix(x["utc"]) for x in st_h["starts"] if r in x["recipes"]}
        begun.update({x["out"]: _unix(x["utc"]) for x in st_h["reruns"] if x["recipe"] == r})
        for o, t0 in begun.items():
            out.append(t0)
            cell = cell_doc(v7.parent / str(o))
            if cell is not None:
                t = cell.get("finished")
                ok = type(t) in (int, float) and math.isfinite(t) and t >= t0
                out.append(t if ok else ends.get(o, math.inf))
    return out


def holdout_statuses(v7, status_fn):
    """{kind: status} for each holdout with a draw result (status_fn(v7, kind); default the fresh check child); a
    published ``selection/ABANDONED-<kind>.json`` is ABANDONED (non-confirmation; fix pass 4 item 2)."""
    out = {}
    for k in ("preH", "H"):
        if (Path(v7) / "selection" / f"ABANDONED-{k}.json").is_file():
            out[k] = "ABANDONED"
        elif (Path(v7) / "holdout" / k / "draw" / "draw-result.json").is_file():
            out[k] = status_fn(v7, k)
    return out


def frozen_floor(v7):
    """{recipe: {identity: cell}} of the floor records the floor commit binds: the holdout stages use these and never
    read the floor runs again (E68). Any failure to read them is no answer (Transient, E75)."""
    try:
        want = L.read_receipt(Path(v7) / "commit" / "FLOOR-COMMIT.json", CM.SCHEMA_FLOOR)[0]["floor_records_sha256"]
        raw = (Path(v7) / "selection" / "floor-records.json").read_bytes()
        if L.sha256_bytes(raw) != want:
            raise Refused("not the file the floor commit binds")
        rec = json.loads(raw)
        return {**rec["cells"]["floor"], rec["calibration"]["recipe"]: rec["calibration"]["cells"]["floor"]}
    except Exception as e:  # noqa: BLE001
        raise L.Transient(f"selection/floor-records.json: {type(e).__name__}: {str(e)[:200]}") from None


def build_records(v7, *, scorers, phases=("floor",), floor=None, fingerprint=None, refs=None, consumption_=None,
                  holdout_status_fn=None, mute=None, now=None, **kw):
    """records (score_cells_v7.score_all) from the cells under v7/runs. ``refs``/``consumption_`` default to the
    bound step-B + holdout references and the step-C manifest. holdout status, allowed, h_started and h_decision are
    derived (ledger_facts, holdout_statuses); a caller value in ``kw`` that disagrees is refused."""
    v7 = Path(v7)
    fc, fc_sha = L.read_receipt(v7 / "commit" / "FIELD-COMMIT.json", CM.SCHEMA_FC)
    refs = refs if refs is not None else stream_refs(v7 / "declarations" / "stream-refs.json", v7, mute)
    cons = consumption_ if consumption_ is not None else consumption(v7 / "declarations" / "manifest.json")
    derived = dict(ledger_facts(v7, now=now, mute=mute),
                   holdout=holdout_statuses(v7, holdout_status_fn or real_holdout_status))
    bad = sorted(k for k, v in kw.items() if k not in derived or derived[k] != v)
    if bad:
        raise Refused(f"build_records derives {bad} from the freeze receipts and ledgers; the caller's values differ")
    att = load_attempts(v7 / "runs", fc, scorers=scorers, phases=phases, fingerprint=fingerprint, mute=mute)
    return SC7.score_all(fc=fc, fc_sha256=fc_sha, refs=refs, attempts=att, consumption=cons, floor=floor,
                         unanswered=mute or (), **derived)


# ---------------------------------------------------------------- anchors (v6 verify_anchors rule, by import)
def anchor_refs(common):
    """The v6 step-B anchors.json (bound by the v6 step-B manifest; read only)."""
    try:
        common.require_bound_file(ANCHOR_REFS, ANCHOR_REFS.parent, common.MANIFEST_SCHEMA_V6)
    except common.ManifestError as e:
        raise Refused(f"v6 anchors.json not bound: {e}") from None
    doc = json.loads(ANCHOR_REFS.read_text())
    if doc.get("schema") != ANCHORS_SCHEMA:
        raise Refused(f"anchors.json schema {doc.get('schema')!r}")
    return doc


def verify_anchors(runs, *, commit, fc_sha256, anchors, refs_doc, fingerprint, compare, env_files=None):
    """{status VALID|INVALID, anchors, reason}. ``anchors``: run_selection_v7.ANCHORS; ``refs_doc``: anchors.json;
    ``fingerprint``/``compare``: score_cells.fingerprint / compare_fingerprints (by import in the real path)."""
    refs = {(a["identity"], a["candidate"]): a for a in refs_doc.get("anchors") or []}
    rows, bad = [], []
    if set(refs) != set(anchors):
        bad.append(f"declared anchors {sorted(set(anchors) ^ set(refs))} differ from the v6 references")
    env = {k: (refs_doc.get("environment") or {}).get(k) for k in NUMERIC_ENV}
    for ident, cand in anchors:
        d = Path(runs) / "anchors" / ident / cand
        try:
            problems, notes = compare(refs[(ident, cand)]["fingerprint"], fingerprint(ident, d))
            cell = json.loads((d / "cell.json").read_text())
            if cell.get("master_commit") != commit[:9] or cell.get("checkout_commit") not in (None, commit):
                problems.append(f"anchor ran on {cell.get('master_commit')!r}/{cell.get('checkout_commit')!r}, "
                                f"not the FC commit {commit[:12]}")
            side = json.loads((d / WRAPPER_SIDECAR).read_text())
            if side.get("field_commit_sha256") != fc_sha256:
                problems.append("v7-wrapper.json names another FC")
            if side.get("h1_barrier"):
                problems.append(f"H1 barrier: {side['h1_barrier']}")
            got = {k: (side.get("environment") or {}).get(k) for k in NUMERIC_ENV}
            if env and got != env:
                problems.append(f"numeric environment {got} != step-B {env}")
            if env_files is not None:
                problems += sidecar_env_problems(d, env_files)                # E23
        except Exception as r:  # noqa: BLE001  (missing run, unreadable files, unknown anchor: never VALID)
            problems, notes = [f"anchor run unreadable: {type(r).__name__}: {getattr(r, 'reason', r)}"], {}
        rows.append(dict(identity=ident, candidate=cand, dir=L.rel(d, Path(runs).parent.parent), problems=problems,
                         **notes))
        if problems:
            bad.append(f"{S.SHORT.get(ident, ident)}/{cand}: {'; '.join(problems[:3])}")
    return dict(status="VALID" if not bad else "INVALID", reason="; ".join(bad) or None, anchors=rows,
                count=len(rows), rule="v6 verify_anchors: fingerprint-equal to the v6 step-B references on the FC "
                                      "commit (score_cells.fingerprint/compare_fingerprints by import)")


def verify_anchors_real(v7, *, worktree=L.CHECKOUT):
    """Real path: FC from v7/commit, v6 scorer functions by import on the FC checkout."""
    if str(V7 / "selection") not in sys.path:
        sys.path.insert(0, str(V7 / "selection"))
    import run_selection_v7 as RS  # noqa: PLC0415
    fc, fc_sha = L.read_receipt(Path(v7) / "commit" / "FIELD-COMMIT.json", CM.SCHEMA_FC)
    sc = V6Scorer(fc, fc_sha, worktree=worktree, v7=v7)
    return verify_anchors(Path(v7) / "runs", commit=sc.commit, fc_sha256=fc_sha, anchors=list(RS.ANCHORS),
                          refs_doc=anchor_refs(sc.common), fingerprint=sc.SC.fingerprint,
                          compare=sc.SC.compare_fingerprints, env_files=sc.env_files or {})


STAGE_PHASES = {"floor": ("floor",), "preH": ("preH",), "H": ("preH", "H")}         # scored here; E68: the floor once


STAGE_CLOCK = {"floor": ("commit/FIELD-COMMIT.json", CM.SCHEMA_FC, "floor_deadline_unix"),
               "preH": ("commit/FLOOR-COMMIT.json", CM.SCHEMA_FLOOR, "selection_deadline_unix"),
               "H": ("selection/SELECTION-RECEIPT.json", CM.SCHEMA_SEL, "h_run_deadline_unix")}


OPEN_STATUS = {"preH": ("UNDETERMINED", "H_PENDING", "BLOCKED"),
               "H": ("UNDETERMINED", "H_PENDING", "BLOCKED", "SELECTED_PRE_H")}


def _open_attempt(dirs, window):
    """Why a cell is still open, else None (asked only before the stage deadline). A live runner keeps it open.
    Otherwise only while a START or RERUN may still be written (``window``): never started; a RERUN line whose dir does
    not exist yet (not launched, E61); or fewer than MAX_ATTEMPTS attempts and the last has no cell.json, or is
    ERROR/INCOMPLETE with no terminal number."""
    last = Path(dirs[-1]) if dirs else None
    if last and L.child_live(last):
        return f"{last.name}: running"
    if not window or (len(dirs) >= SC7.MAX_ATTEMPTS and last.is_dir()):
        return None
    if not last:
        return "not started"
    if cell_doc(last) is None:
        return f"{last.name}: started, no cell.json"
    status, terminal = LG.prior_cell(last)
    if str(status).upper() in SC7.RERUN_FROM and not terminal:
        return f"{last.name}: {status}, rerunnable ({len(dirs)}/{SC7.MAX_ATTEMPTS} attempts)"
    return None


def stage_closed(v7, stage, *, now=None):
    """True once the stage deadline (STAGE_CLOCK) has passed: the stage then freezes as it stands. H without a
    selection receipt (E34, E50): from the moment the receipt can no longer be stamped (selection deadline - MARGIN)."""
    rel, schema, key = STAGE_CLOCK[stage]
    if stage == "H" and not (Path(v7) / rel).is_file():
        return stage_closed(v7, "preH", now=(time.time() if now is None else now) + CM.MARGIN)
    dl = L.read_receipt(Path(v7) / rel, schema)[0].get(key) if (Path(v7) / rel).is_file() else None
    return type(dl) is int and (time.time() if now is None else now) >= dl


def stage_open_problems(v7, stage, rec, *, now=None):
    """Fix pass 6 item 4, E55: a stage's records are not frozen before its deadline (STAGE_CLOCK) while a cell of its
    phase is open (_open_attempt), the floor has a FLOOR_UNDETERMINED candidate (floor stage), or the selection is
    still open (OPEN_STATUS: UNDETERMINED, H_PENDING, and BLOCKED, which a step not done yet also gives, E50; at the H
    stage also SELECTED_PRE_H: no selection receipt yet). The cells: every recipe the law ledger's OPEN allows
    (holdouts); on the floor every candidate without a failed cell (E61: r4 decides nothing there; it, like a failed
    candidate, keeps the floor open only while its runner lives, since a cell read before its sidecar scores INVALID).
    From the deadline - R0 run lead on only a live runner keeps a cell open. After the deadline the stage freezes as it
    stands, live runner or not."""
    v7 = Path(v7)
    now = time.time() if now is None else now
    if stage_closed(v7, stage, now=now):
        return []
    fc, _ = L.read_receipt(v7 / "commit" / "FIELD-COMMIT.json", CM.SCHEMA_FC)
    lead = CM.run_lead(v7 / "rule" / "RULE-RECEIPT.json", "H" if stage == "H" else "preH")      # floor: preH's (E61)
    window = not stage_closed(v7, stage, now=now + lead)
    cells = []
    if stage == "floor":
        for n in [*fc["preference_order"], fc["calibration_reference"]["name"]]:
            dirs = {i: attempt_dirs(v7 / "runs", "floor", i, n) for i in S.FLOOR}
            decides = n in fc["preference_order"] and not any(RK.is_fail(cell_doc(d[-1])) for d in dirs.values() if d)
            cells += [(f"floor/{i}/{n}", d, window and decides) for i, d in dirs.items()]
    else:
        st = LG.state(v7 / "logs" / f"law-{stage}-observations.jsonl")
        cells = [(f"{stage}/{r}", [v7.parent / str(o) for o in LG.attempt_outs(st, r)], window)
                 for r in sorted(st["allowed"])]
    out = [f"{name}: {p}" for name, d, w in cells if (p := _open_attempt(d, w))]
    if rec is None:            # E33: the attempt part only (checked before any scorer / check child runs)
        return out
    sel = rec.get("selection") or {}
    if stage == "floor":
        und = sorted(n for n, v in (sel.get("floor") or {}).items() if v == "FLOOR_UNDETERMINED")
        if und:
            out.append(f"floor UNDETERMINED for {und}")
    elif sel.get("status") in OPEN_STATUS[stage]:
        out.append(f"selection {sel.get('status')}")
    return out


def build_records_frozen(v7, stage, *, scorers, fingerprint=None, holdout_status_fn=None, now=None, **kw):
    """build_records for a stage. Before the stage deadline a Transient (scorer or check child) propagates (retry).
    E33 (fix pass 8 C): after it, the stage must still freeze as it stands: a scorer or holdout check that does not
    answer, for any recipe, is recorded in ``unanswered`` and nothing is selected or confirmed (UNDETERMINED with the
    reason, rank_v7.select; E60); records_stage writes such a record only on the owner's flag (E64). A parsed refusal of
    a cell stays INVALID."""
    mute = None if not stage_closed(v7, stage, now=now) else []      # E37: one rule (``answered``)
    status_fn = holdout_status_fn or real_holdout_status

    def status(v, k):
        return answered(lambda: status_fn(v, k), f"{k} holdout check", mute, known=RK.UNANSWERED)

    return build_records(v7, scorers=scorers, phases=STAGE_PHASES[stage], fingerprint=fingerprint,
                         floor=None if stage == "floor" else
                         answered(lambda: frozen_floor(v7), "floor records", mute, known={}),
                         holdout_status_fn=status, mute=mute, now=now, **kw)


def records_stage(v7, stage, *, worktree=L.CHECKOUT, now=None, freeze_unanswered=False):
    """Item 8 (fix pass 3): the production records driver for a stage. Floor cells through V6Scorer (on the FC
    checkout), holdout cells through ``holdout_scorer`` (fresh bound child per cell); holdout status / allowed /
    h_started / h_decision derived by build_records; receipts + RESULT via result_v7.write_stage. Returns the shas.
    E64: a record with ``unanswered`` checks (only after the deadline) is refused (retryable, nothing written) unless
    the owner passes ``freeze_unanswered``; the record then says so. A stage already frozen is only completed."""
    import result_v7 as RW  # noqa: PLC0415
    v7 = Path(v7)
    now = time.time() if now is None else now                  # E55: one clock for the checks and the build
    sel = v7 / "selection" / "SELECTION-RECEIPT.json"
    if sel.is_file():
        L.complete_receipt(sel)                                # E58: killed between the receipt and its sidecar
    bad = stage_open_problems(v7, stage, None, now=now)        # E33: attempts first, before any child runs
    if bad:
        raise Refused(f"{stage} stage still open before its deadline (no early freeze): {bad}")
    fc, fc_sha = L.read_receipt(v7 / "commit" / "FIELD-COMMIT.json", CM.SCHEMA_FC)
    sc = V6Scorer(fc, fc_sha, worktree=worktree, v7=v7)
    scorers = {k: sc if k == "floor" else holdout_scorer(k) for k in STAGE_PHASES[stage]}
    rec = build_records_frozen(v7, stage, scorers=scorers, fingerprint=sc.fingerprint, now=now)
    bad = stage_open_problems(v7, stage, rec, now=now)
    if bad:
        raise Refused(f"{stage} stage still open before its deadline (no early freeze): {bad}")
    if rec.get("unanswered") and not (v7 / "selection" / RW.STAGES[stage][0]).is_file():
        if not freeze_unanswered:
            raise L.Transient(f"no answer from {rec['unanswered']}: nothing written. Run records again; to publish the "
                              "record without these checks (final), pass --freeze-unanswered")
        rec["freeze_unanswered"] = True
    return RW.write_stage(v7, rec, stage)


def main(argv=None):   # pragma: no cover  (queue child / owner-run driver; bound code under R0)
    """``anchors``: print verify_anchors_real(--v7) as one JSON line (run_selection_v7 floor gate). ``records --stage
    floor|preH|H [--freeze-unanswered]``: write the stage records + RESULT (records_stage) and print their shas."""
    import argparse  # noqa: PLC0415
    ap = argparse.ArgumentParser(description=main.__doc__)
    ap.add_argument("cmd", choices=("anchors", "records"))
    ap.add_argument("--v7", default=str(V7))
    ap.add_argument("--worktree", default=str(L.CHECKOUT))
    ap.add_argument("--stage", choices=tuple(STAGE_PHASES))
    ap.add_argument("--freeze-unanswered", action="store_true",
                    help="owner action, final: freeze the stage although a check gave no answer (E64)")
    a = ap.parse_args(argv)
    if a.cmd == "records":
        if not a.stage:
            ap.error("records needs --stage")
        try:
            doc = dict(status="OK", shas=records_stage(a.v7, a.stage, worktree=a.worktree,
                                                         freeze_unanswered=a.freeze_unanswered))
        except L.Transient as e:
            doc = dict(status="REFUSED", reason=f"(transient, retry) {e}", transient=True)
        except Refused as e:
            doc = dict(status="REFUSED", reason=str(e))
        print(json.dumps(doc, sort_keys=True, default=str))
        return 0 if doc["status"] == "OK" else 3
    try:
        doc = verify_anchors_real(a.v7, worktree=a.worktree)
    except L.Transient as e:           # E31: no verdict; the floor gate refuses (retryable)
        doc = dict(status="RETRY", reason=f"(transient, retry) {e}", anchors=[])
    except Exception as e:  # noqa: BLE001  (an unverifiable anchors phase is never VALID)
        doc = dict(status="INVALID", reason=f"{type(e).__name__}: {getattr(e, 'reason', e)}", anchors=[])
    print(json.dumps(doc, sort_keys=True, default=str))
    return 0 if doc["status"] == "VALID" else 3


if __name__ == "__main__":
    raise SystemExit(main())
