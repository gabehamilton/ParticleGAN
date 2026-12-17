"""A SYNTHETIC v5 selection world for the itests: a tmp freeze chain (step-B candidates.json + step-C manifest) under
O (so relativize applies as in the real run) and synthetic gating records. score_all runs for real; only the card
states, the anchor re-runs and the carried re-score are replaced (they are tested on archived cells elsewhere); their
statuses, the pre-H1 chain status and the ledger lines are parameters (review C2: INVALID statuses go through score_all)."""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

import common
import score_cells as SC
from synhelp import bind, write_json

O, V5 = common.O, common.V5
C4 = "38ce16c398dbad0b1f88e8718cdf923e853f45ae"
C5 = "db0d8cd532ef845076cd5a343724a823ad703f6a"
R8A, R8H, G1D, H1, PX, PRE = (common.ID_R8A, common.ID_R8H, common.ID_G1D, common.ID_H1, common.ID_PROXY,
                              common.ID_PREH1)
V2, PARENT = SC.V2, SC.V2_PARENT
PLAN = [V2, PARENT, "t4_nash_v3", "unified_v20"]
CANDS = ["atlas", "minimal", *PLAN]
LABELS = {V2: {"mechanism": "syn fit-lr hold", "delta_vs_parent": {"placement_lr_hold": 0.1}},
          PARENT: {"preh1_role": "reference: calibration only, no selection value", "family": "placement"},
          "t4_nash_v3": {"preh1_role": "reference: calibration only, no selection value"},
          "unified_v20": {"preh1_role": "reference: calibration only, no selection value"}}
FROZEN = "2026-12-17T12:00:00+00:00"
PRE_VALID = dict(status="VALID", reasons=[])


def otmp():
    """A fresh directory under v5/itests (inside O, so records relativize); the caller removes it."""
    root = V5 / "itests" / "_tmp"
    root.mkdir(exist_ok=True)
    return Path(tempfile.mkdtemp(dir=root))


def cleanup(path):
    shutil.rmtree(path, ignore_errors=True)
    root = V5 / "itests" / "_tmp"
    if root.is_dir() and not any(root.iterdir()):
        root.rmdir()


def bindv(directory, files, step, **extra):
    return bind(directory, files, schema=common.MANIFEST_SCHEMA_V5, step=step, **extra)


def rec(i, n, verdict="PASS", v=0.1, status="COMPLETE", **kw):
    done = status == "COMPLETE"
    r = dict(identity=i, candidate=n, status=status, verdict=verdict if done else None, v1=[0.0, v] if done else None,
             U=[[0.0, v - 0.01], [0.0, v + 0.01]] if done else None, cohort=f"{i}|syn" if done else None,
             binding_gate="syn_gate" if done else None, terminal_passes=5 if verdict == "PASS" else 2,
             carried=True, source_label="03ab6ad13")
    if i == G1D and done:
        r.update(kind="sampled", observed_verdict=verdict, robust=dict(successes=95, trials=100, lower=0.91))
    return r | kw


def records(scenario):
    """no_competent: every eligible candidate FAILs the proxy; undetermined: v2 passes R8A/G1D/PX with no pre-H1
    cell; selected: v2 passes all four gating identities. atlas is INELIGIBLE (B-1)."""
    out = [rec(R8A, "atlas", status="BLOCKED", eligibility="INELIGIBLE", ineligible_short="syn config pin")]
    for n in CANDS[1:]:
        px = "PASS" if n == V2 and scenario != "no_competent" else "FAIL"
        out += [rec(R8A, n), rec(G1D, n), rec(PX, n, px, v=0.05 if px == "PASS" else 2.0), rec(R8H, n)]
        if n in PLAN and not (scenario == "undetermined" and n == V2):
            out.append(rec(PRE, n, "PASS" if n == V2 else "FAIL", carried=False, source_label=C5[:9]))
    return out


def build(base, monkeypatch, scenario, *, commit=C5, labels=None, anchors="VALID", carried="VALID",
          preh1_status=PRE_VALID, ledger_lines=()):
    """(records dict, paths) of score_all over the synthetic world in ``base``. ``anchors`` / ``carried``: the status
    the stubbed verify_anchors / score_carried return; ``ledger_lines``: pre-H1 ledger lines written first."""
    base = Path(base)
    decl = base / "declarations"
    sb = decl / "step-B"
    cand = write_json(sb / "candidates.json", dict(schema=SC.CANDIDATES_SCHEMA, candidates=CANDS, count=len(CANDS),
                                                   labels=labels or LABELS, preh1_cells=PLAN))
    b_sha = bindv(sb, [cand], "B")
    bindv(decl, [], "C", bound_code={}, step_b_manifest_sha256=b_sha, frozen_utc=FROZEN)
    manifest = {k: v for k, v in SC.load_manifest(decl).items() if k != "doc"} | dict(bound_code={}, frozen_utc=FROZEN)
    cards = {i: dict(card={"id": i, "cohort": "continuous" if i == G1D else "atoms"}, path=str(decl / f"{i}.json"),
                     sha256="0" * 64, bound=True) for i in SC.ORDER}
    monkeypatch.setattr(SC, "card_state", lambda card: ("ADMITTED", None))
    monkeypatch.setattr(SC, "verify_anchors", lambda *a, **k: dict(
        status=anchors, reason=None if anchors == "VALID" else "syn anchor mismatch", anchors=[], count=9,
        path=str(sb / "anchors.json")))
    recs = records(scenario)
    bad = [] if carried == "VALID" else [dict(identity=R8A, candidate="minimal", reason="syn carried mismatch")]
    monkeypatch.setattr(SC, "score_carried", lambda *a, **k: (
        [dict(r) for r in recs], dict(status=carried, cells=len(recs), split={"syn": len(recs)}, invalid=bad,
                                      path=str(sb / "carried.json"))))
    ledger = base / "ledger.jsonl"
    if ledger_lines:
        ledger.write_text("".join(json.dumps(x, sort_keys=True) + "\n" for x in ledger_lines))
    runs = base / "runs"
    runs.mkdir(exist_ok=True)
    out = SC.score_all(runs, cards, manifest, base / "records.json", score_table=object(), default_recipe="unified_v20",
                       frozen_candidates=cand, carried_path=sb / "carried.json", anchors_path=sb / "anchors.json",
                       anchor_runs=base / "anchors", preh1_decl=sb / "preh1.json", ledger=ledger,
                       attempts=base / "attempts.jsonl", commit=commit, preh1_status=preh1_status)
    return out, dict(decl=decl, cand=cand, records=base / "records.json", runs=runs)
