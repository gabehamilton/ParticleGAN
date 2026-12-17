"""P4 (receipt): the pre-H1 freeze receipt, and the v2-delta precedence check (DESIGN section 5 note 4; critique I3).

    python -B preh1/receipt_preh1.py --candidate-repo $CHECKOUT          # writes preh1/FREEZE-RECEIPT.json + .sha256
    python -B preh1/receipt_preh1.py --verify
    python -B preh1/receipt_preh1.py --check-v2 --repo R --base 38ce16c39... --head <v2 commit>   (v5 step B)

The receipt records frozen_utc, the card / step-C / step-B / derivation / draw-result / rule-receipt / owner-doc
sha256s, card state ADMITTED, the observation ledger state (absent), the candidate repo's full `git for-each-ref`
snapshot (ref, sha, committer date), the checkout's recipe registry (sorted names and sha), the bound admission
checkout commit (the step-C build block) and the v4 selection records and RESULT-v4.md shas. It refuses when: the
ledger exists; v5/declarations/step-B exists; the card is not ADMITTED; the pre-H1 freeze chain is broken; the step-C
manifest records no build commit; a receipt already exists.

check_v2_delta(repo, base, head, receipt): ``base`` must be the receipt's bound admission commit (the v2 delta
branches from 38ce16c39; pre-freeze commits such as the PR #3 fixes are re-committed after the receipt, never
inherited); HOST_BYTE_EQUAL must be byte-equal between base and head (the pre-H1 cells run on the v2 checkout, so
the host G/D classes and the public initializer stay the admission's); every commit of base..head must be absent at
the freeze (not reachable from any snapshot ref, committer date later than frozen_utc), and the FIRST delta commit
carries the trailers `Preh1-Freeze-Receipt: <receipt file sha256>` and `Preh1-Barrier: attested`. Returns the list of
failures. This is a detectable-breach check plus an attestation, not a cryptographic proof (claim: "no recorded
observation").
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
V5 = Path(__file__).resolve().parents[1]
for _p in (V5 / "lib", V5 / "run", V5 / "controls"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import common  # noqa: E402

O = common.O
ID = common.ID_PREH1
RECEIPT = common.PREH1_DIR / "FREEZE-RECEIPT.json"
SCHEMA = "competent-baseline-v5-preh1-freeze-receipt-v1"
V4_RECORDS = common.V4_ARCHIVE / "selection" / "records.json"
V4_RESULT = O / "placement" / "RESULT-v4.md"
HOST_BYTE_EQUAL = ("lib/toy_models.py", "particlegan/init.py")   # checkout paths: host G/D classes, public initializer
OWNER_DOC = O / "placement" / "design" / "OWNER-DECISIONS-v4-followup-2026-12-16.md"
TRAILER_RECEIPT = "Preh1-Freeze-Receipt"
TRAILER_BARRIER = "Preh1-Barrier"


def _sha(p):
    return common.sha256_file(p)


def _rel(p):
    p = Path(p).resolve()
    return str(p.relative_to(O)) if p.is_relative_to(O) else str(p)


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def _utc(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def ref_snapshot(repo):
    """Every ref of ``repo``: [refname, object sha, committer date (ISO strict)], sorted."""
    out = _git(repo, "for-each-ref", "--format=%(refname) %(objectname) %(committerdate:iso-strict)")
    return sorted(line.split(" ", 2) for line in out.splitlines() if line.strip())


def recipe_registry():
    """Sorted registered recipe names of the declared checkout (parsed from get_recipe's unknown-name error; the
    package exposes no public list) and their sha256."""
    common.ensure_master_on_path()
    from particlegan import get_recipe
    try:
        get_recipe("zz_no_such_recipe_preh1")
    except ValueError as error:
        m = re.search(r"choose (.+)$", str(error).strip())
        if not m:
            raise SystemExit(f"recipe registry: unexpected error text {str(error)[:200]!r}")
        names = sorted(n.strip() for n in m.group(1).split(",") if n.strip())
        return dict(names=names, count=len(names), sha256=common.json_sha256(names))
    raise SystemExit("recipe registry: an unknown recipe name was accepted")


def build(candidate_repo, *, preh1_dir=None, ledger=None, v5_step_b=None, frozen_utc=None, registry=None):
    """The receipt dict (nothing written); raises SystemExit on any refusal."""
    import gap_v3
    import preh1_host
    preh1_dir = Path(preh1_dir or common.PREH1_DIR)
    ledger = Path(ledger or common.PREH1_LEDGER)
    v5_step_b = Path(v5_step_b or common.STEP_B_DIR)
    if ledger.exists():
        raise SystemExit(f"{ledger} exists: the identity has been observed before the receipt")
    if v5_step_b.exists():
        raise SystemExit(f"{v5_step_b} exists: v5 step B was declared before the pre-H1 receipt")
    try:
        man_c, c_sha, b_sha = preh1_host.freeze_chain(preh1_dir)
    except common.ManifestError as error:
        raise SystemExit(f"pre-H1 freeze chain broken: {error}")
    card_path = preh1_dir / f"{ID}.json"
    if common.manifest_entry(man_c, card_path) != _sha(card_path):
        raise SystemExit("the pre-H1 card is not the one the step-C manifest binds")
    build_commit = (man_c.get("build") or {}).get("commit")
    if not (isinstance(build_commit, str) and re.fullmatch(r"[0-9a-f]{40}", build_commit)):
        raise SystemExit("the step-C manifest records no 40-hex build commit (the admission checkout)")
    card = json.loads(card_path.read_text())
    state = gap_v3.card_state(card)[0]
    if state != "ADMITTED":
        raise SystemExit(f"the pre-H1 card is {state}; no receipt for a card that is not ADMITTED")
    adm = card["admission"]
    der = preh1_dir / "admission" / adm["derivation"]
    draw = card["draw"]
    return dict(
        schema=SCHEMA, identity=ID, frozen_utc=frozen_utc or man_c["frozen_utc"],
        receipt_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), card_state=state,
        card=dict(path=_rel(card_path), sha256=_sha(card_path), json_sha256=common.json_sha256(card)),
        step_c_manifest_sha256=c_sha, step_b_manifest_sha256=b_sha, build_commit=build_commit,
        derivation=dict(path=_rel(der), sha256=_sha(der)),
        draw_result=dict(path=draw["result_file"], sha256=draw["result_file_sha256"], result_sha256=draw["result_sha256"]),
        rule_receipt=dict(path=draw["rule_receipt"], sha256=draw["rule_receipt_sha256"]),
        owner_doc=dict(path=_rel(OWNER_DOC), sha256=_sha(OWNER_DOC)),
        ledger=dict(path=_rel(ledger), exists=False, lines=0),
        refs=dict(repo=str(Path(candidate_repo).resolve()), snapshot=ref_snapshot(candidate_repo)),
        recipe_registry=registry if registry is not None else recipe_registry(),
        v4_records=dict(path=_rel(V4_RECORDS), sha256=_sha(V4_RECORDS)),
        v4_result=dict(path=_rel(V4_RESULT), sha256=_sha(V4_RESULT)),
        claim=card["claims"]["scope"], barrier=card["information_barrier"])


def write(doc, path=RECEIPT):
    path = Path(path)
    if path.exists():
        raise SystemExit(f"{path} exists: the receipt is never rewritten")
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
    path.with_suffix(".sha256").write_text(f"{_sha(path)}  {path.name}\n")
    return _sha(path)


def verify(path=RECEIPT, preh1_dir=None):
    """[] if the receipt is bound by its sidecar and every recorded sha still holds; else the failures."""
    import preh1_host
    path = Path(path)
    if path.with_suffix(".sha256").read_text().split() != [_sha(path), path.name]:
        return ["receipt sidecar does not bind the receipt"]
    doc = json.loads(path.read_text())
    bad = []
    try:
        _, c_sha, b_sha = preh1_host.freeze_chain(preh1_dir)
        if (c_sha, b_sha) != (doc["step_c_manifest_sha256"], doc["step_b_manifest_sha256"]):
            bad.append("manifest shas differ from the receipt")
    except common.ManifestError as error:
        bad.append(f"freeze chain: {error}")
    for key in ("card", "derivation", "draw_result", "rule_receipt", "owner_doc", "v4_records", "v4_result"):
        if _sha(O / doc[key]["path"]) != doc[key]["sha256"]:
            bad.append(f"{key} sha256 changed")
    return bad


def check_v2_delta(repo, base, head, receipt_path=RECEIPT):
    """Failures of the v2-delta precedence/barrier check (empty list = pass)."""
    receipt_path = Path(receipt_path)
    doc, rsha = json.loads(receipt_path.read_text()), _sha(receipt_path)
    frozen = _utc(doc["frozen_utc"])
    commits = _git(repo, "rev-list", "--reverse", f"{base}..{head}").split()
    if not commits:
        return [f"no commits in {base}..{head}"]
    bad = []
    bound = doc.get("build_commit")
    if not bound or _git(repo, "rev-parse", "--verify", f"{base}^{{commit}}").strip() != bound:
        bad.append(f"base {base} is not the bound admission commit {bound} (v2 branches from it)")
    same = subprocess.run(["git", "-C", str(repo), "diff", "--quiet", base, head, "--", *HOST_BYTE_EQUAL],
                          capture_output=True)
    if same.returncode != 0:
        bad.append(f"{', '.join(HOST_BYTE_EQUAL)} not byte-equal between base and head (exit {same.returncode})")
    msg = _git(repo, "show", "-s", "--format=%B", commits[0])
    trailers = dict(re.findall(r"^([A-Za-z0-9-]+):\s*(\S.*?)\s*$", msg, flags=re.M))
    if trailers.get(TRAILER_RECEIPT) != rsha:
        bad.append(f"first delta commit {commits[0][:9]} lacks '{TRAILER_RECEIPT}: {rsha}'")
    if trailers.get(TRAILER_BARRIER) != "attested":
        bad.append(f"first delta commit {commits[0][:9]} lacks '{TRAILER_BARRIER}: attested'")
    tips = sorted({sha for _, sha, _ in doc["refs"]["snapshot"]})
    for c in commits:
        when = _utc(_git(repo, "show", "-s", "--format=%cI", c).strip())
        if not when > frozen:
            bad.append(f"delta commit {c[:9]} committed {when.isoformat()} not after frozen_utc {doc['frozen_utc']}")
        for tip in tips:
            reach = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", c, tip], capture_output=True)
            if reach.returncode == 0:
                bad.append(f"delta commit {c[:9]} was reachable from snapshot ref {tip[:9]} at the freeze")
                break
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--candidate-repo", type=Path)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--check-v2", action="store_true")
    ap.add_argument("--repo", type=Path)
    ap.add_argument("--base")
    ap.add_argument("--head")
    a = ap.parse_args(argv)
    if a.verify:
        bad = verify()
        print(json.dumps(dict(verify="ok" if not bad else "MISMATCH", failures=bad)))
        return 1 if bad else 0
    if a.check_v2:
        bad = check_v2_delta(a.repo, a.base, a.head)
        print(json.dumps(dict(check_v2="ok" if not bad else "FAIL", failures=bad)))
        return 1 if bad else 0
    if not a.candidate_repo:
        ap.error("--candidate-repo is required")
    sha = write(build(a.candidate_repo))
    print(json.dumps(dict(receipt=_rel(RECEIPT), sha256=sha)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
