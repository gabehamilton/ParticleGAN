"""draw_v7 (SPEC-v7 §4): rule ``v7-law-draw-v1`` = ``preh2-law-draw-v1`` with a v7 seed tag and extended exclusions.

* seed = sha256(bytes.fromhex(sha256(RULE-RECEIPT.json)) || bytes.fromhex(randomness of R*) || tag), tag b"v7-preH" for
  pre-H and b"v7-H" for H.
* exclusions: the preh2 references (H1, proxy, pre-H1 and mirrors) + PRE2 law (+ mirror) for pre-H; + the pre-H law
  (+ mirror) for H.
* gates before any beacon fetch (fix pass 3): no earlier draw-result (no re-draw); the law ledger allows a draw; the
  step-C manifest is OK and binds R0 + FC; the R0 -> FC -> floor (-> selection, pre-H draw) chain verifies;
  commit_v7.draw_gate (ERRATA-v7 E7: R*1 from FC + D1 with the floor deadline, R*2 from the selection receipt + D2,
  owner attestations); the commitment gate per recipe; for H the selection.json and owner approval. The PRE2 law is
  read from the bound v6 PRE2 draw result (sha == R0 inputs_sha256) and, for H, the pre-H law from the accepted pre-H
  draw result; the exclusion content is hashed into the result (``exclusions_sha256``).
* the beacon block keeps the BLS material (signature, previous_signature, previous round, proof); ``beacon_problems``
  (randomness == sha256(signature), the previous-round link, BLS through the injected pinned verifier ``bls``) runs in
  draw() before anything is ACCEPTED (any problem -> BLOCKED) and again in every holdout gate (``reverify_draw``,
  which also recomputes the seed, re-executes the draw and requires the same result and law sha).
* NO_LAW, a wrong round, a beacon block that does not verify (randomness, link, BLS answering False) or a drawn law
  that fails verify_draw => BLOCKED (written, never retried); NotYet, a beacon fetch failure and a BLS verifier that
  cannot run / times out / gives no answer => Refused / Transient with nothing written (ERRATA-v7 E28 B: R* and its
  randomness are fixed, so retrying the fetch is not a re-draw).

The real draw (v6 ``preh2_draw.draw`` / ``references`` / ``preh2_beacon.target``) is imported lazily only by
``real_draw_fns``; phase A never calls it (it executes the bound v5 preh1_draw and the H1 law module). Tests inject
``draw_fn``/``refs_fn``/``beacon_fn``.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import commit_v7 as CM
import ledger_v7 as LG
import v7_layout as L

Refused = L.Refused
TAGS = {"preH": b"v7-preH", "H": b"v7-H"}
ANCHOR_SCHEMA = {"preH": CM.SCHEMA_FLOOR, "H": CM.SCHEMA_SEL}
IDENTITY = {"preH": "api-line1d-v7-preh-exact", "H": "api-line1d-v7-h-exact"}
PRE2_DRAW = L.V6 / "preh2" / "draw" / "draw-result.json"
PRE2_KEY = "v6/preh2/draw/draw-result.json"          # its R0 inputs_sha256 key
BEACON_KEYS = ("round", "randomness", "signature", "previous_signature")


def seed_v7(rule_receipt_sha256, randomness, kind):
    r, x = bytes.fromhex(rule_receipt_sha256), bytes.fromhex(randomness)
    if len(r) != 32 or len(x) != 32:
        raise ValueError("receipt sha256 and randomness must both be 32 bytes")
    return hashlib.sha256(r + x + TAGS[kind]).digest()


def exclusion_refs(kind, base_refs, pre2_law_refs, mirror, preh_law_refs=None):
    """{name: (components, masses)}: base (H1, proxy, pre-H1 and mirrors) + PRE2 (+mirror) [+ pre-H (+mirror) for H]."""
    refs = dict(base_refs)
    refs["pre2"], refs["pre2_mirror"] = pre2_law_refs, mirror(*pre2_law_refs)
    if kind == "H":
        if preh_law_refs is None:
            raise Refused("the H exclusion set needs the pre-H law")
        refs["preh"], refs["preh_mirror"] = preh_law_refs, mirror(*preh_law_refs)
    return refs


def _component(c):
    """A law component as JSON: line3_law components by their own to_dict(); synthetic floats as floats."""
    return c.to_dict() if hasattr(c, "to_dict") else float(c)


def exclusions_sha256(refs):
    """sha256 of the exclusion content {name: [components, masses]} (canonical JSON; real line3_law components by
    to_dict(); fix pass 4: the float-only form crashed on the real references)."""
    return L.json_sha256(json.loads(json.dumps({k: [[_component(x) for x in c], list(map(float, m))]
                                                for k, (c, m) in sorted(refs.items())})))


def real_draw_fns():   # pragma: no cover  (phase D1/D2 and the holdout gates only; never in phase A)
    import preh2_draw  # v6/lib; loads the bound v5 preh1_draw and v6 line3_law (code-only, sealed)

    def law_refs(res):
        law = preh2_draw.law_of(res["spec"], res["identity"])
        if law.sha256() != res["law_sha256"]:
            raise Refused(f"{res.get('identity')}: law_of(spec) does not rebuild law_sha256")
        return preh2_draw._law_refs(law)
    return dict(draw_fn=preh2_draw.draw, base_refs_fn=lambda: preh2_draw.references()[0],
                mirror=preh2_draw.P1D._mirror, beacon_fn=L.B.target, law_refs_fn=law_refs, bls=L.B.bls_verify)


def bound_law_refs(kind, r0doc, *, pre2_draw, preh_draw, law_refs_fn):
    """(pre2_refs, preh_refs, preh_law_sha256, inputs) from the bound files: the v6 PRE2 draw result (its sha must be
    R0's inputs_sha256[PRE2_KEY]) and, for H, the ACCEPTED pre-H draw result."""
    want = (r0doc.get("inputs_sha256") or {}).get(PRE2_KEY)
    if not Path(pre2_draw).is_file() or L.sha256_file(pre2_draw) != want:
        raise Refused("the PRE2 draw result is not the file R0 binds (inputs_sha256)")
    pre2 = json.loads(Path(pre2_draw).read_text())["result"]
    inputs = dict(pre2_draw=dict(path=PRE2_KEY, sha256=want))
    preh_refs = preh_law = None
    if kind == "H":
        if preh_draw is None or not Path(preh_draw).is_file():
            raise Refused("the H exclusion set needs the accepted pre-H draw result")
        d = json.loads(Path(preh_draw).read_text())
        if d.get("status") != "ACCEPTED":
            raise Refused(f"pre-H draw {d.get('status')}: no H draw")
        preh_refs, preh_law = law_refs_fn(d["result"]), d["result"]["law_sha256"]
        inputs["preh_draw"] = dict(sha256=L.sha256_file(preh_draw), result_sha256=d.get("result_sha256"))
    return law_refs_fn(pre2), preh_refs, preh_law, inputs


def verify_draw(res, *, kind, r0_sha256, r_star, spent=(), preh_law=None):
    """Problems of a draw result (used by draw() before writing ACCEPTED and by every queue gate): rule, kind, round ==
    the gate's R*, 32-byte randomness, seed = sha256(R0 sha || randomness || tag), hex law sha, law not spent (R0
    spent_laws + any other v7 ledger), PRE2 (+mirror) excluded and, for H, the pre-H law (+mirror) excluded and
    different."""
    out = []
    if res.get("rule") != CM.RULE_ID or res.get("kind") != kind:
        out.append("rule or kind differs")
    if res.get("status") != "ACCEPTED":
        return out + [f"status {res.get('status')}"]
    if res.get("identity") != IDENTITY[kind] or (res.get("result") or {}).get("identity") != IDENTITY[kind]:
        out.append(f"identity is not {IDENTITY[kind]}")
    if res.get("result_sha256") != L.json_sha256(res.get("result")):
        out.append("result block does not hash to result_sha256")
    b = res.get("beacon") or {}
    if (res.get("gate") or {}).get("r_star") != r_star or b.get("round") != r_star:
        out.append(f"beacon round {b.get('round')} / gate {(res.get('gate') or {}).get('r_star')} != R* {r_star}")
    rnd = b.get("randomness")
    if not CM._hex(rnd):
        out.append("randomness is not 32-byte hex")
    elif res.get("seed_sha256") != seed_v7(r0_sha256, rnd, kind).hex() or res.get("rule_receipt_sha256") != r0_sha256:
        out.append("seed is not sha256(R0 sha || randomness || tag)")
    law = (res.get("result") or {}).get("law_sha256")
    if not CM._hex(law):
        out.append("accepted draw without a hex law_sha256")
    elif law in set(spent):
        out.append("drawn law is spent (R0 spent_laws or another v7 ledger)")
    ex = set(res.get("exclusions") or ())
    if not {"pre2", "pre2_mirror"} <= ex:
        out.append("PRE2 (+mirror) not excluded")
    if kind == "H" and (not CM._hex(preh_law) or law == preh_law or not {"preh", "preh_mirror"} <= ex):
        out.append("H law not excluded from / different to the pre-H law")
    return out


def recipes_for(kind, anchor_doc, fc_doc):
    """Recipes a draw is for, in FC order: pre-H = floor survivors + r4 (none -> no draw, not even r4); H = the
    SELECTED_PRE_H candidate + r4."""
    r4 = fc_doc["calibration_reference"]["name"]
    if kind == "preH":
        if not anchor_doc["survivors"]:
            raise Refused("no floor survivor: no pre-H draw and no pre-H start (not even r4)")
        return [*anchor_doc["survivors"], r4]
    if anchor_doc["selection"]["status"] != "SELECTED_PRE_H":
        raise Refused(f"selection status {anchor_doc['selection']['status']}: no H draw")
    return [anchor_doc["selection"]["selected"], r4]


def manifest_problems(manifest, rule_receipt, fc):
    try:
        man, _ = L.read_receipt(manifest, "v7-manifest-v1")
    except Refused as e:
        return [f"manifest: {e}"]
    out = [] if man.get("status") == "OK" else ["step C manifest is not OK"]
    if man.get("rule_receipt_sha256") != L.read_receipt(rule_receipt)[1] or \
            man.get("field_commit_sha256") != L.read_receipt(fc)[1]:
        out.append("manifest does not bind R0 and FC")
    return out


def beacon_problems(b, bls):
    """Problems of a stored/fetched beacon block: randomness == sha256(signature), the previous round links
    (round - 1, its signature == previous_signature), BLS over both rounds through ``bls`` (required)."""
    out = []
    prev = b.get("previous_round") or {}
    try:
        sig, rnd = bytes.fromhex(b["signature"]), bytes.fromhex(b["randomness"])
        if hashlib.sha256(sig).digest() != rnd:
            out.append("beacon randomness != sha256(signature)")
        if prev.get("round") != b.get("round", 0) - 1 or prev.get("signature") != b.get("previous_signature"):
            out.append("beacon previous round does not link (previous_signature)")
        if bls is None:
            return out + ["no BLS verifier bound"]
        bls([{k: b[k] for k in BEACON_KEYS}, {k: prev[k] for k in BEACON_KEYS}])
    except (KeyError, TypeError, ValueError) as e:
        return out + [f"beacon block incomplete: {type(e).__name__}: {e}"]
    except L.B.BeaconError as e:
        if str(e).startswith("BLS signature does not verify"):   # E31: the verifier's definitive False verdict
            return out + [f"BLS: {e}"]
        raise L.Transient(f"BLS verifier did not answer (retryable): {e}") from None
    return out


def draw(kind, *, root, r_star, rule_receipt, fc, floor, manifest, attest_dir, ledger, sel=None, pre2_draw=PRE2_DRAW,
         preh_draw=None, other_ledgers=(), draw_fn, base_refs_fn, mirror, beacon_fn, law_refs_fn, bls,
         approval=None, approval_sha256=None, selection_json=None, cafile=L.TSA_CA, log=None, now=None):
    """Gate, fetch R*, seed, draw; write ``<root>/draw-result.json`` (+sidecar; ``root`` = v7/holdout/<kind>/draw, the
    path the bound holdout law loader reads: top-level ``identity`` and ``result_sha256`` as preh2-draw-result-v1).
    Returns the result dict.

    Before any beacon fetch: the gates in the module docstring. NotYet -> Refused (nothing written); a final gate
    failure (commit_v7.Blocked: floor commit after the FC deadline), a wrong round or a beacon that does not verify ->
    BLOCKED (written); a fetch failure or a verifier that cannot answer -> Transient (nothing written)."""
    log = log or (lambda *a, **k: None)
    root = Path(root)
    out = root / "draw-result.json"
    if out.exists():
        L.complete_receipt(out)          # E28: a kill between the draw result and its sidecar is completed
        raise Refused(f"{kind}: a draw result exists (no re-draw under {CM.RULE_ID})")
    LG.require_drawable(ledger)
    r0doc, r0_sha = L.read_receipt(rule_receipt, CM.SCHEMA_R0)
    try:
        gate = CM.draw_gate(kind, r0=rule_receipt, fc=fc, r_star=r_star, floor=floor, sel=sel, attest_dir=attest_dir,
                            cafile=cafile, now=now)
    except CM.Blocked as e:
        res = dict(rule=CM.RULE_ID, kind=kind, status="BLOCKED", reason=f"draw gate: {e}", gate=None)
        L.write_receipt(out, res)
        return res
    bad = manifest_problems(manifest, rule_receipt, fc)
    bad += CM.chain_problems(rule_receipt, fc, floor, sel if kind == "H" else None,
                             preh_draw if kind == "H" else None, cafile=cafile)
    if bad:
        raise Refused(f"{kind} draw gate: {bad}")
    fc_doc, _ = L.read_receipt(fc, CM.SCHEMA_FC)
    anchor = floor if kind == "preH" else sel
    anchor_doc, _ = L.read_receipt(anchor, ANCHOR_SCHEMA[kind])
    recipes = recipes_for(kind, anchor_doc, fc_doc)
    committed = {c["name"]: c["recipe_dict_sha256"] for c in [*fc_doc["candidates"], fc_doc["calibration_reference"]]}
    for n in recipes:
        CM.commitment_gate(fc, n, committed.get(n), gate["r_star"], cafile=cafile)
    if kind == "H":
        LG.check_selection_json(selection_json, anchor, cafile=cafile)
        try:
            gate["approval"] = LG.owner_file(approval, approval_sha256, (LG.APPROVE_H, recipes[0],
                                                                         L.sha256_file(selection_json)),
                                             cafile=cafile, before=gate["t_r_star"], margin=CM.MARGIN)   # E19
        except L.Transient:
            raise
        except Refused as e:     # E14: no approval stamped before t(R*2) can exist once t(R*2) has passed
            if (time.time() if now is None else now) < gate["t_r_star"] or (approval and CM.incomplete_write(approval, cafile=cafile)):
                raise
            res = dict(rule=CM.RULE_ID, kind=kind, status="BLOCKED", reason=f"H approval: {e}", gate=gate)
            L.write_receipt(out, res)
            return res
    spent = set(r0doc["spent_laws"]) | LG.laws_in(other_ledgers)
    pre2_refs, preh_refs, preh_law_sha256, inputs = bound_law_refs(kind, r0doc, pre2_draw=pre2_draw,
                                                                   preh_draw=preh_draw, law_refs_fn=law_refs_fn)
    refs = exclusion_refs(kind, base_refs_fn(), pre2_refs, mirror, preh_refs)
    log("draw_gate", kind=kind, r_star=gate["r_star"], anchor_sha256=gate["anchor_sha256"])
    try:
        beacon = beacon_fn(gate["r_star"])
    except L.B.NotYet as e:
        raise Refused(f"beacon round {gate['r_star']} not published yet: {e}") from None
    except L.B.BeaconError as e:     # E28 B: fetch / relay / mirror failure: retryable (R* and its randomness are
        raise L.Transient(f"beacon fetch failed (retryable; R* is fixed): {e}") from None   # fixed: no re-draw)
    bad = beacon_problems(beacon, bls)
    if beacon.get("round") != gate["r_star"] or not CM._hex(beacon.get("randomness")) or bad:
        res = dict(rule=CM.RULE_ID, kind=kind, status="BLOCKED", gate=gate,
                   reason=f"beacon returned round {beacon.get('round')!r}, not R* {gate['r_star']}, or does not "
                          f"verify: {bad}")
        L.write_receipt(out, res)
        return res
    seed = seed_v7(r0_sha, beacon["randomness"], kind)
    r = draw_fn(seed, refs, identity=IDENTITY[kind])
    res = dict(rule=CM.RULE_ID, kind=kind, status="ACCEPTED" if r.get("status") == "ACCEPTED" else "BLOCKED",
               identity=IDENTITY[kind], result_sha256=L.json_sha256(r),
               gate=gate, rule_receipt_sha256=r0_sha, recipes=recipes,
               beacon=_beacon_block(beacon), seed_sha256=seed.hex(), exclusions=sorted(refs),
               exclusions_sha256=exclusions_sha256(refs), inputs=inputs, result=r, reason=None)
    if res["status"] == "ACCEPTED":
        bad = verify_draw(res, kind=kind, r0_sha256=r0_sha, r_star=gate["r_star"], spent=spent,
                          preh_law=preh_law_sha256)
        if bad:
            res.update(status="BLOCKED", reason=f"verify_draw: {bad}")
    else:
        res["reason"] = f"draw {r.get('status')}"
    L.write_receipt(out, res)
    log("draw_done", kind=kind, status=res["status"])      # no law field is logged (barrier)
    return res


def _beacon_block(b):
    """The stored beacon: the round document (round, randomness, signature, previous_signature), the previous round
    document, the BLS proof and relay agreement as preh2_beacon.target returned them."""
    keep = {k: b.get(k) for k in BEACON_KEYS}
    prev = b.get("previous_round") or {}
    keep["previous_round"] = {k: prev.get(k) for k in BEACON_KEYS} if prev else None
    for k in ("bls", "agreed", "relays", "info_sha256", "t"):
        if k in b:
            keep[k] = b[k]
    return keep


def reverify_draw(doc, *, kind, r0doc, pre2_draw=PRE2_DRAW, preh_draw=None, draw_fn, base_refs_fn, mirror,
                  law_refs_fn, bls):
    """Problems found by re-verifying an accepted draw at a holdout gate: the stored beacon round's randomness ==
    sha256(signature), its previous_signature == the stored previous round's signature, BLS over both rounds through
    ``bls`` (preh2_beacon.bls_verify: the pinned py_ecc verifier); then the exclusion set rebuilt from the bound files
    (same exclusions_sha256), the draw re-executed from the recomputed seed (same result_sha256 and law_sha256)."""
    b = doc.get("beacon") or {}
    out = beacon_problems(b, bls)
    if any(x.startswith(("beacon block incomplete", "no BLS")) for x in out):
        return out
    try:
        pre2_refs, preh_refs, _, inputs = bound_law_refs(kind, r0doc, pre2_draw=pre2_draw, preh_draw=preh_draw,
                                                         law_refs_fn=law_refs_fn)
    except Refused as e:
        return out + [str(e)]
    if inputs != doc.get("inputs"):
        out.append("bound law inputs differ from the draw's")
    refs = exclusion_refs(kind, base_refs_fn(), pre2_refs, mirror, preh_refs)
    if exclusions_sha256(refs) != doc.get("exclusions_sha256") or sorted(refs) != doc.get("exclusions"):
        out.append("exclusion content differs from the draw's exclusions_sha256")
    r0_sha = doc.get("rule_receipt_sha256")
    seed = seed_v7(r0_sha, b["randomness"], kind)
    if seed.hex() != doc.get("seed_sha256"):
        out.append("seed does not recompute")
    r = draw_fn(seed, refs, identity=IDENTITY[kind])
    if L.json_sha256(r) != doc.get("result_sha256") or r.get("law_sha256") != (doc.get("result") or {}).get(
            "law_sha256"):
        out.append("re-executed draw differs (result or law_sha256)")
    return out
