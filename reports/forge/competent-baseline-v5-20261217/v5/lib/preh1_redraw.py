"""The one permitted re-draw of the pre-H1 law (rule preh1-law-redraw-r2-v2; critique I2, DESIGN section 5 note 3).

Declared at P2: this file is bound in the pre-H1 step-B manifest (`bound_code`) before any threshold exists. It imports
`preh1_draw` UNCHANGED (its receipt and `--check` stay valid) and reuses `preh1_draw.draw` with a new seed and a
larger look-alike reference set (v2, review fix: the r1 law and its mirror join H1, the proxy and their mirrors, so
the r2 law must pass the r1 rule's `distinct` criterion against r1 too: KS >= .20 and no twin component):

    seed2 = sha256(DOMAIN | seed1 | "|" | element)      DOMAIN = b"competent-baseline/preh1-law-redraw-r2-v2|"
    seed1 = the r1 seed (sha256 of the owner decisions file, preh1_draw._seed())
    element = an owner word or public beacon value given AFTER the r1 NOT_ADMITTED freeze (post-declaration element,
              so the r2 law cannot be previewed before r1 is decided; critique I1/I2)

Preconditions (all refused otherwise): the r1 card is the frozen NOT_ADMITTED card bound by the pre-H1 step-C manifest;
the r1 draw result is the file that card binds; `element_utc` is later than both the step-B `declared_utc` and the
step-C `frozen_utc`; an owner decision file whose sha256 is given authorises the re-draw; no r2 result exists. At most
ONE re-draw: there is no r3 rule, and a second NOT_ADMITTED (the r2 identity) stops for a new owner decision. The r1
evidence (draw, card, manifests, admission files) is never touched.

The r2 law is `preh1_draw.law_of(spec, name="api-line1d-preh1-exact-r2")`. Its law module, card and P2-P4 are a new
build under that owner decision (placement/preh1/BUILD.md); nothing here declares or admits it.

    python -B lib/preh1_redraw.py --decision FILE --decision-sha256 SHA --element TEXT --element-utc ISO8601Z
    python -B lib/preh1_redraw.py --check
"""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import preh1_draw  # noqa: E402  (unchanged r1 rule)

RULE_ID = "preh1-law-redraw-r2-v2"
R1_ID = preh1_draw.IDENTITY
R2_ID = R1_ID + "-r2"
DOMAIN = b"competent-baseline/" + RULE_ID.encode() + b"|"
V5 = preh1_draw.V5
O = preh1_draw.O
PREH1_DIR = V5 / "preh1"
R2_DIR = V5 / "preh1-r2" / "draw"
RESULT = R2_DIR / "draw-result.json"
LOG = V5 / "logs" / "preh1-redraw.log"
MANIFEST_SCHEMA = "competent-baseline-v5-preh1-manifest-v1"
sha256_file = preh1_draw.sha256_file
canonical = preh1_draw.canonical
json_sha256 = preh1_draw.json_sha256


class RedrawRefused(SystemExit):
    """A re-draw precondition failed (nothing written)."""


def seed2(seed1: bytes, element: bytes) -> bytes:
    if not isinstance(element, bytes) or not element.strip():
        raise RedrawRefused("the post-declaration element is empty")
    return hashlib.sha256(DOMAIN + seed1 + b"|" + element).digest()


def _utc(text):
    if not isinstance(text, str) or not text.endswith("Z"):
        raise RedrawRefused(f"time {text!r} must be ISO 8601 UTC ending in Z")
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def _rel(p):
    p = Path(p).resolve()
    return str(p.relative_to(O)) if p.is_relative_to(O) else str(p)


def _entry(man, path):
    """The sha a manifest records for ``path`` (keys relative to O, as common.manifest_entry)."""
    path = Path(path).resolve()
    return next((v for k, v in man.get("files", {}).items() if (O / k).resolve() == path), None)


def _bound(directory, step):
    """(manifest, sha) of a bound pre-H1 manifest of the given step (the same rule as common.bound_manifest)."""
    mp, sp = Path(directory) / "manifest.json", Path(directory) / "manifest.sha256"
    if not mp.is_file() or not sp.is_file() or sp.read_text().split() != [sha256_file(mp), "manifest.json"]:
        raise RedrawRefused(f"{directory}: no bound pre-H1 manifest")
    man = json.loads(mp.read_text())
    if man.get("schema") != MANIFEST_SCHEMA or man.get("step") != step:
        raise RedrawRefused(f"{mp}: schema/step {man.get('schema')!r}/{man.get('step')!r} != {MANIFEST_SCHEMA}/{step}")
    return man, sha256_file(mp)


def preconditions(*, decision, decision_sha256, element_utc, preh1_dir=PREH1_DIR, result=RESULT):
    """The r1 evidence block of the re-draw record; raises RedrawRefused."""
    preh1_dir = Path(preh1_dir)
    if Path(result).exists():
        raise RedrawRefused(f"{result} exists: the one permitted re-draw has happened (no r3)")
    man_c, c_sha = _bound(preh1_dir, "C")
    man_b, b_sha = _bound(preh1_dir / "step-B", "B")
    if man_c.get("step_b_manifest_sha256") != b_sha:
        raise RedrawRefused("the r1 step-C manifest does not record the bound step-B manifest")
    card_path = preh1_dir / f"{R1_ID}.json"
    rel = _rel(card_path)
    if not card_path.is_file() or _entry(man_c, card_path) != sha256_file(card_path):
        raise RedrawRefused(f"{card_path}: not the r1 card bound by the step-C manifest")
    card = json.loads(card_path.read_text())
    th = card.get("thresholds")
    if th is None or (card.get("admission") or {}).get("admitted") is not False or th.get("admitted") is not False:
        raise RedrawRefused("the r1 card is not a frozen NOT_ADMITTED card (a re-draw needs r1 NOT_ADMITTED)")
    draw = card.get("draw") or {}
    if sha256_file(O / draw.get("result_file", "")) != draw.get("result_file_sha256"):
        raise RedrawRefused("the r1 draw result is not the file the r1 card binds")
    t = _utc(element_utc)
    for name, when in (("step-B declared_utc", man_b.get("declared_utc")), ("step-C frozen_utc", man_c.get("frozen_utc"))):
        if not t > _utc(when):
            raise RedrawRefused(f"element_utc {element_utc} is not later than the r1 {name} {when}")
    decision = Path(decision)
    if not decision.is_file() or sha256_file(decision) != decision_sha256:
        raise RedrawRefused("the owner decision file is missing or its sha256 differs")
    return dict(card=dict(path=rel, sha256=sha256_file(card_path), state="NOT_ADMITTED",
                          failures=th.get("admission_failures")),
                step_c_manifest_sha256=c_sha, step_b_manifest_sha256=b_sha,
                draw_result=dict(path=draw["result_file"], sha256=draw["result_file_sha256"],
                                 result_sha256=draw.get("result_sha256")),
                decision=dict(path=_rel(decision), sha256=decision_sha256))


def r1_reference(r1):
    """(components, masses) of the r1 law, from the r1 draw result recorded in the ``r1`` block (sha re-checked)."""
    path = O / r1["draw_result"]["path"]
    if not path.is_file() or sha256_file(path) != r1["draw_result"]["sha256"]:
        raise RedrawRefused(f"{path}: not the r1 draw result the r1 block records")
    law = preh1_draw.law_of(json.loads(path.read_text())["result"]["spec"])
    return law.components, law.masses


def references(r1_ref):
    """preh1_draw.references() (H1, mirror H1, v4 proxy, mirror proxy) plus the r1 law and its mirror."""
    refs = preh1_draw.references()
    refs["r1"] = r1_ref
    refs["r1_mirror"] = preh1_draw._mirror(*r1_ref)
    return refs


def record(seed1, element, element_utc, r1, r1_ref=None):
    """The deterministic r2 record: preh1_draw.draw(seed2) against the r1-extended references, renamed law,
    provenance. ``r1_ref`` (tests only) replaces the r1 law read from the r1 draw result."""
    s2 = seed2(seed1, element)
    r1_ref = r1_reference(r1) if r1_ref is None else r1_ref
    refs = references(r1_ref)
    result = preh1_draw.draw(s2, refs=refs)
    law = None
    if result["status"] == "ACCEPTED":
        obj = preh1_draw.law_of(result["spec"], name=R2_ID)
        law = dict(identity=R2_ID, law=obj.to_dict(), law_sha256=obj.sha256())
    return dict(schema="preh1-redraw-result-v1", rule=RULE_ID, identity=R2_ID, r1_rule=preh1_draw.RULE_ID,
                seed=dict(r1_seed_sha256=seed1.hex(), element=element.decode(), element_utc=element_utc,
                          seed2_sha256=s2.hex(), rule="sha256(DOMAIN | seed1 | '|' | element)"),
                r1=r1, references=sorted(refs), result=result, result_sha256=json_sha256(result), law_r2=law)


def _code():
    files = {"preh1_redraw.py": Path(__file__).resolve(), "preh1_draw.py": Path(preh1_draw.__file__).resolve(),
             "line3_law.py": Path(preh1_draw.line3_law.__file__).resolve(),
             "tables.py": Path(preh1_draw.tables.__file__).resolve()}
    return {n: dict(path=str(p.relative_to(O)), sha256=sha256_file(p)) for n, p in files.items()}


def run(decision, decision_sha256, element, element_utc):
    r1 = preconditions(decision=decision, decision_sha256=decision_sha256, element_utc=element_utc)
    doc = record(preh1_draw._seed(), element.encode(), element_utc, r1)
    doc["code"] = _code()
    R2_DIR.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False) + "\n")
    RESULT.with_suffix(".sha256").write_text(f"{sha256_file(RESULT)}  {RESULT.name}\n")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(canonical(dict(event="redraw_done", status=doc["result"]["status"], identity=R2_ID,
                               result_sha256=doc["result_sha256"], file_sha256=sha256_file(RESULT))) + "\n")
    print(canonical(dict(status=doc["result"]["status"], formula=doc["result"].get("formula"),
                         result_sha256=doc["result_sha256"])), flush=True)
    return 0 if doc["result"]["status"] == "ACCEPTED" else 1


def check(result=RESULT):
    doc = json.loads(Path(result).read_text())
    again = record(preh1_draw._seed(), doc["seed"]["element"].encode(), doc["seed"]["element_utc"], doc["r1"])
    ok = again["result_sha256"] == doc["result_sha256"] and again["law_r2"] == doc["law_r2"]
    print(canonical({"check": "ok" if ok else "MISMATCH"}))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--decision", type=Path)
    ap.add_argument("--decision-sha256")
    ap.add_argument("--element")
    ap.add_argument("--element-utc")
    a = ap.parse_args(argv)
    if a.check:
        return check()
    if not all((a.decision, a.decision_sha256, a.element, a.element_utc)):
        ap.error("--decision, --decision-sha256, --element and --element-utc are required")
    return run(a.decision, a.decision_sha256, a.element, a.element_utc)


if __name__ == "__main__":
    raise SystemExit(main())
