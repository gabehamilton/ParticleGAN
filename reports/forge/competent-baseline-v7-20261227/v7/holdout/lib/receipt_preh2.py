"""P4 (receipt): the pre-H2 freeze receipt, and the v6 step-B check (placement/preh2/DESIGN.md s.5 note 4; critique I5).

    ${=PYC} preh2/receipt_preh2.py --write                     # preh2/FREEZE-RECEIPT.json + .sha256 (once)
    ${=PYC} preh2/receipt_preh2.py --verify
    ${=PYC} preh2/receipt_preh2.py --check-v6 --repo $CHECKOUT --candidates-dir v6/declarations/step-B   (v6 step B)

The receipt records frozen_utc, the card / step-C / step-B / derivation / draw-result / rule-receipt / owner-doc
sha256s, card state ADMITTED, the r4 binding (rechecked: HEAD, clean, ARMS, PREDICTIONS, readout), the BARRIER-LOG
and events-log states (row/line count, head sha), the observation ledger state (absent) and the v5 selection
records and RESULT-v5.md shas. It refuses when: the ledger exists; v6/declarations/step-B exists; the card is not
ADMITTED; the pre-H2 freeze chain is broken; the step-C build commit is not the receipt's r4 commit; the r4
recheck fails; the BARRIER-LOG or the events log does not chain or the BARRIER-LOG has no entry 2; a receipt already
exists.

check_v6(repo, candidates_dir): the receipt verifies; ``repo`` HEAD is the r4 commit and clean; r4 changes only
the preset registry, docs and tests since the v5 candidate commit (I5); r4 resolves in a fresh process to the
receipt's sha and every v5 census sha is unchanged; ARMS/PREDICTIONS/readout still hold; the recorded BARRIER-LOG
and events-log states are prefixes of the current files; the v6 step-B set verifies (preh2_host.verify_v6_step_b),
contains r4, and every eligible candidate in it has the eligible census sha; the observation ledger chain is intact.
Returns the failures (empty = pass). A detectable-breach check plus an attestation, not a cryptographic proof.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
import common  # noqa: E402  (v7: the bound v7 common; holdout_v7.bind put it and the paths on sys.path)
if getattr(common, "HOLDOUT_LIB", None) is None:
    raise ImportError("v7 copy: import only after holdout_v7.bind (common has no holdout binding)")
V6 = common.V6   # v7: the bound common's root (O/v7)
import preh2_chain as C  # noqa: E402

O = common.O
ID = common.ID_PREH2
RECEIPT = common.PREH2_DIR / "FREEZE-RECEIPT.json"
SCHEMA = "competent-baseline-v6-preh2-freeze-receipt-v1"
V5_RECORDS = common.V5_ARCHIVE / "selection" / "records.json"
V5_RESULT = O / "placement" / "RESULT-v5.md"
BARRIER_LOG = O / "placement" / "preh2" / "BARRIER-LOG.md"
EVENTS = common.V6 / "logs" / "preh2-events.jsonl"


def _sha(p):
    return common.sha256_file(p)


def _rel(p):
    import os
    return os.path.relpath(Path(p).resolve(), O)


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def build(*, preh2_dir=None, ledger=None, v6_step_b=None, barrier_log=BARRIER_LOG, events=EVENTS, frozen_utc=None,
          recheck=None):
    """The receipt dict (nothing written); raises SystemExit on any refusal."""
    import gap_v3
    import preh2_draw as PD
    import preh2_host
    preh2_dir = Path(preh2_dir or common.PREH2_DIR)
    ledger = Path(ledger or common.PREH2_LEDGER)
    v6_step_b = Path(v6_step_b or common.STEP_B_DIR)
    if ledger.exists():
        raise SystemExit(f"{_rel(ledger)} exists: the identity has been observed before the receipt")
    if v6_step_b.exists():
        raise SystemExit(f"{_rel(v6_step_b)} exists: v6 step B was declared before the pre-H2 receipt")
    try:
        man_c, c_sha, b_sha = preh2_host.freeze_chain(preh2_dir)
    except common.ManifestError as error:
        raise SystemExit(f"pre-H2 freeze chain broken: {error}")
    card_path = preh2_dir / f"{ID}.json"
    if common.manifest_entry(man_c, card_path) != _sha(card_path):
        raise SystemExit("the pre-H2 card is not the one the step-C manifest binds")
    card = json.loads(card_path.read_text())
    state = gap_v3.card_state(card)[0]
    if state != "ADMITTED":
        raise SystemExit(f"the pre-H2 card is {state}; no receipt for a card that is not ADMITTED")
    r4 = card["r4_binding"]
    if (man_c.get("build") or {}).get("commit") != r4["commit"]:
        raise SystemExit("the step-C build commit (the admission checkout) is not the receipt's r4 commit")
    bad = (recheck or PD.recheck_r4)(r4)
    if bad:
        raise SystemExit(f"r4 recheck failed: {bad}")
    try:
        rows, bhead = C.verify_barrier(barrier_log)
        lines, ehead = C.verify_jsonl(events)
    except (C.ChainError, OSError) as error:
        raise SystemExit(f"barrier or events log: {error}")
    if rows < 2:
        raise SystemExit("the BARRIER-LOG has no entry 2 (the r4-freeze row; PREREG-PLAN-v6.md precondition 3)")
    adm, draw = card["admission"], card["draw"]
    der = preh2_dir / "admission" / adm["derivation"]
    owner = json.loads((O / draw["rule_receipt"]).read_text())["owner_doc"]
    return dict(
        schema=SCHEMA, identity=ID, frozen_utc=frozen_utc or man_c["frozen_utc"],
        receipt_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), card_state=state,
        card=dict(path=_rel(card_path), sha256=_sha(card_path), json_sha256=common.json_sha256(card)),
        step_c_manifest_sha256=c_sha, step_b_manifest_sha256=b_sha, build_commit=r4["commit"],
        derivation=dict(path=_rel(der), sha256=_sha(der)),
        draw_result=dict(path=draw["result_file"], sha256=draw["result_file_sha256"], result_sha256=draw["result_sha256"]),
        rule_receipt=dict(path=draw["rule_receipt"], sha256=draw["rule_receipt_sha256"]),
        owner_doc=dict(path=owner["path"], sha256=owner["sha256"]),
        r4=dict(commit=r4["commit"], preset=r4["preset"], recipe_dict_sha256=r4["recipe_dict_sha256"],
                arms=r4["arms"], predictions=r4["predictions"], readout=r4.get("readout"), recheck="ok"),
        eligibility=card["eligibility"],
        barrier_log=dict(path=_rel(barrier_log), rows=rows, head_sha256=bhead),
        events=dict(path=_rel(events), lines=lines, head_sha256=ehead),
        ledger=dict(path=_rel(ledger), exists=False, lines=0),
        v5_records=dict(path=_rel(V5_RECORDS), sha256=_sha(V5_RECORDS)),
        v5_result=dict(path=_rel(V5_RESULT), sha256=_sha(V5_RESULT)),
        claim=card["claims"]["scope"], barrier=card["information_barrier"])


def write(doc, path=RECEIPT):
    path = Path(path)
    if path.exists():
        raise SystemExit(f"{_rel(path)} exists: the receipt is never rewritten")
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
    path.with_suffix(".sha256").write_text(f"{_sha(path)}  {path.name}\n")
    return _sha(path)


def verify(path=RECEIPT, preh2_dir=None):
    """[] if the receipt is bound by its sidecar and every recorded sha still holds; else the failures."""
    import preh2_host
    path = Path(path)
    side = path.with_suffix(".sha256")
    if not path.is_file() or not side.is_file() or side.read_text().split() != [_sha(path), path.name]:
        return ["receipt sidecar does not bind the receipt"]
    doc = json.loads(path.read_text())
    bad = []
    try:
        _, c_sha, b_sha = preh2_host.freeze_chain(preh2_dir)
        if (c_sha, b_sha) != (doc["step_c_manifest_sha256"], doc["step_b_manifest_sha256"]):
            bad.append("manifest shas differ from the receipt")
    except common.ManifestError as error:
        bad.append(f"freeze chain: {error}")
    for key in ("card", "derivation", "draw_result", "rule_receipt", "owner_doc", "v5_records", "v5_result"):
        p = O / doc[key]["path"]
        if not p.is_file() or _sha(p) != doc[key]["sha256"]:
            bad.append(f"{key} sha256 changed")
    return bad


def check_v6(repo, candidates_dir, receipt_path=RECEIPT, *, preh2_dir=None, ledger=None, resolver=None):
    """Failures of the v6 step-B check (empty list = pass)."""
    import preh2_draw as PD
    import preh2_host
    bad = verify(receipt_path, preh2_dir)
    if bad:
        return bad
    doc = json.loads(Path(receipt_path).read_text())
    r4 = doc["r4"]
    try:
        if _git(repo, "rev-parse", "HEAD").strip() != r4["commit"]:
            bad.append(f"{repo} HEAD is not the r4 commit {r4['commit'][:9]}")
        if _git(repo, "status", "--porcelain").strip():
            bad.append(f"{repo} is dirty")
        _, wide = PD.i5_scope(repo, r4["commit"], git=_git)        # --no-renames (a moved host file is seen)
    except subprocess.CalledProcessError as error:
        return bad + [f"git: {error}"]
    if wide:
        bad.append(f"r4 changes more than the preset registry, docs and tests: {wide}")
    eligible = {**PD.v5_census(), r4["preset"]: r4["recipe_dict_sha256"]}
    res = (resolver or PD.resolve)(repo, PD.R4_PRESET, PD.R4_PARENT, sorted(PD.v5_census()))
    if res["preset_sha"] != r4["recipe_dict_sha256"]:
        bad.append("r4 resolves to a different recipe sha than the receipt's")
    moved = sorted(n for n, sha in PD.v5_census().items() if res["census"].get(n) != sha)
    if moved:
        bad.append(f"v5 candidates resolve differently on r4: {moved}")
    for key in ("arms", "predictions", "readout"):
        d = r4.get(key)
        if d and (not (O / d["path"]).is_file() or _sha(O / d["path"]) != d["sha256"]):
            bad.append(f"r4 {key} changed")
    try:
        if not C.barrier_is_prefix(O / doc["barrier_log"]["path"], doc["barrier_log"]["rows"],
                                   doc["barrier_log"]["head_sha256"]):
            bad.append("the BARRIER-LOG recorded at P4 is not a prefix of the current file")
        if not C.is_prefix(O / doc["events"]["path"], doc["events"]["lines"], doc["events"]["head_sha256"]):
            bad.append("the events log recorded at P4 is not a prefix of the current file")
        C.verify_jsonl(ledger or common.PREH2_LEDGER)
    except (C.ChainError, OSError) as error:
        bad.append(f"chain: {error}")
    try:
        step_b = preh2_host.verify_v6_step_b(candidates_dir, receipt_path)
    except common.ManifestError as error:
        return bad + [f"v6 step B: {error}"]
    if r4["preset"] not in step_b["names"]:
        bad.append("r4 is not in the v6 step-B frozen candidate set")
    for name in sorted(set(step_b["names"]) & set(eligible)):
        if step_b["census"][name] != eligible[name]:
            bad.append(f"v6 step-B census sha of {name} differs from the eligible field's")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--check-v6", action="store_true")
    ap.add_argument("--repo", type=Path)
    ap.add_argument("--candidates-dir", type=Path)
    a = ap.parse_args(argv)
    if a.verify:
        bad = verify()
        print(json.dumps(dict(verify="ok" if not bad else "MISMATCH", failures=bad)))
        return 1 if bad else 0
    if a.check_v6:
        if not (a.repo and a.candidates_dir):
            ap.error("--check-v6 needs --repo and --candidates-dir")
        bad = check_v6(a.repo, a.candidates_dir)
        print(json.dumps(dict(check_v6="ok" if not bad else "FAIL", failures=bad)))
        return 1 if bad else 0
    sha = write(build())
    print(json.dumps(dict(receipt=_rel(RECEIPT), sha256=sha)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
