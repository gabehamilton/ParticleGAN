"""commit_v7 (SPEC-v7 §2, §4, §9): R0 rule receipt, FIELD-COMMIT (FC), floor commit and selection receipt; builders,
verifiers, RFC 3161 tokens, and the commit-then-draw rule.

Receipts are canonical JSON with a ``.sha256`` sidecar (v7_layout.write_receipt). A token ``<stem>.tsr`` is an RFC 3161
reply over the receipt file's sha256, requested through v6 ``preh2_tsa.timestamp`` (unchanged). The network call is
the injected ``post`` argument: no default, so nothing here contacts a TSA unless the operator passes one
(``preh2_tsa.http_post`` with ``--contact-tsa`` in make_declarations_v7). Tests pass a local openssl TSA.

Draw rule (SPEC §2.3-2.4 as amended by ERRATA-v7 E7, E13, E14, E19): R*1 (pre-H) = the first drand round with
t(R) >= max(genTime(FC) + D1, floor_deadline_unix + W), where FC declares ``floor_deadline_unix`` (genTime(FC) <
deadline <= genTime(FC) + R0's deadline cap, else BLOCKED); the floor commit's token must be no later than that
deadline (else BLOCKED), so a deleted or re-issued floor commit cannot move R*1. R*2 (H) is anchored the same way one
step later: the first round with t(R) >= max(genTime(floor commit) + D2, selection_deadline_unix + W), where the floor
commit declares ``selection_deadline_unix`` (t(R*1) + run_prep_slack_seconds + run_lead_seconds.preH < deadline <=
t(R*1) + cap; E27, E40) and the selection receipt's token must be no later than it (else BLOCKED). The selection
receipt declares ``h_run_deadline_unix`` (t(R*2) + run_prep_slack_seconds + run_lead_seconds.H < deadline <= t(R*2) +
cap; E40); H at or after it is H_LAPSED (final). D1, D2 (24 h), W (the attestation window) and the cap are declared in
R0 (``draw``). A missing anchor (floor commit / selection receipt or its token) once t(R*) has passed is BLOCKED.
Owner-file tokens (attestation, H approval, H_NOT_RUN) must be at least ``MARGIN`` (60 s, v6 preh2_tsa) before t(R*).
Every anchor sha (FC, floor commit, selection receipt) needs exactly one owner attestation: a TSA-stamped owner file
(own file per decision, ``.sha256`` sidecar binding it and its ``.tsr``) in the attestation directory naming
``ATTEST <NAME> <sha256>``, whose token genTime is strictly after the anchor's token and at least MARGIN before t(R*). The
draw records each attestation file (sha, token sha, genTime); after an ACCEPTED draw the gates verify that recorded
snapshot, never a re-scan. A candidate whose commitment (its FC token genTime) is not strictly earlier than t(R*) is
refused. Git dates are never read.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

import score_cells_v7 as SC
import v7_layout as L

B, TSA = L.B, L.TSA
Refused = L.Refused

RULE_ID = "v7-law-draw-v1"
BASE_RULE_ID = "preh2-law-draw-v1"
SCHEMA_R0 = "v7-rule-receipt-v1"
SCHEMA_FC = "v7-field-commit-v1"
SCHEMA_FLOOR = "v7-floor-commit-v1"
SCHEMA_SEL = "v7-selection-receipt-v1"
SCHEMA_ENTRY = "v7-entry-stop-rule-v1"
K_MAX, ARMS_MAX = 2, 12                       # owner decision 2 (OWNER-DECISIONS-v7.md)
# E34 (fix pass 8 E): run allowance before a run deadline. v6 pre-H2 cells ran ~30 s each (v6/logs/preh2-*); a
# phase is <= 3 cells + scoring + the selection-receipt token; 2 h covers that with a >50x margin for slower hardware
# or a queue restart, and stays far below the 7-day deadline cap. Declared in R0 (draw.run_lead_seconds).
RUN_LEAD_SECONDS = {"preH": 7200, "H": 7200}
# E40 (fix pass 9): time between t(R*) and a START for the draw, admit, freeze and freeze receipt. A run deadline is
# stamped only if deadline > t(R*) + RUN_PREP_SLACK + run lead, so a START is possible when the run deadline is
# declared. Declared in R0 (draw.run_prep_slack_seconds).
RUN_PREP_SLACK = 3600
R4 = "t4_nash_v3_placement_r4"
HEX64 = re.compile(r"[0-9a-f]{64}")
ROUND_KEYS = ("round", "r_star", "randomness", "beacon_round", "draw_round")
SEED_RULE = ("sha256(bytes.fromhex(sha256(RULE-RECEIPT.json)) || bytes.fromhex(drand randomness of R*) || tag), "
             "tag = b'v7-preH' | b'v7-H'")
OUTCOME_LABELS = ("H_CONFIRMED", "H_FAIL", "H_NOT_RUN", "H_PENDING", "H_LAPSED", "ABANDONED", "SELECTED_PRE_H",
                  "PREH_FAIL", "NO_CANDIDATE", "DEV_FLOOR_FAIL", "UNDETERMINED", "BLOCKED", "INVALID")
CELL_LABELS = ("PASS", "FAIL", "DIVERGED", "BLOCKED", "ERROR", "INVALID", "INCOMPLETE", "TIMEOUT", "NOT_RUN",
               "PREREQ_FAIL", "COMPLETE", "NOT_MEASURED", "UNANSWERED", "FLOOR_PASS", "FLOOR_UNDETERMINED")


def _hex(x):
    return isinstance(x, str) and bool(HEX64.fullmatch(x))


def _round_keys(obj, path=""):
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ROUND_KEYS:
                out.append(f"{path}.{k}")
            out += _round_keys(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += _round_keys(v, f"{path}[{i}]")
    return out


# ---------------------------------------------------------------- builders
def build_rule_receipt(*, stream_contract, exclusions, admission_controls, admission_code_sha256, spent_laws,
                       code_sha256, created, inputs_sha256, environment, draw_delays, tsa_ca_sha256, checkout_commit,
                       r4_pin, floor_deadline_cap_seconds, attest_window_seconds, environment_files,
                       post_r0_allowlist=(), labels=OUTCOME_LABELS, notes=(), run_lead_seconds=None,
                       run_prep_slack_seconds=None):
    """R0: draw rule, exclusion sets, admission controls + admission code shas, the stream contract (update_budget,
    batch_size, seed per identity), labels, spent laws, bound code (+ the declared post-R0 allowlist), data inputs,
    the pinned TSA trust anchor, the R0 checkout commit (FC must descend from it), the r4 pin and the floor-deadline
    cap. No round."""
    if not stream_contract:
        raise Refused("every identity needs a stream contract")
    for i, c in stream_contract.items():
        if any(type(c.get(k)) is not int for k in ("update_budget", "batch_size", "seed")) \
                or c["update_budget"] <= 0 or c["batch_size"] <= 0:
            raise Refused(f"{i}: every identity needs a positive integer update_budget and batch_size and a seed")
    for k in ("preH", "H"):
        if not exclusions.get(k):
            raise Refused(f"exclusion set for {k} missing")
    if not admission_code_sha256 or not all(_hex(v) for v in admission_code_sha256.values()):
        raise Refused("R0 must bind the admission code by sha256 before any draw")
    if not all(_hex(x) for x in spent_laws):
        raise Refused("spent laws must be sha256 hex")
    if set(post_r0_allowlist) - set(code_sha256):
        raise Refused("post-R0 allowlist names a file that is not bound code")
    if not inputs_sha256 or not all(_hex(v) for v in inputs_sha256.values()):
        raise Refused("R0 must bind its data inputs by sha256 (inputs_sha256)")
    if any(not environment.get(k) for k in ("python", "torch", "numpy", "scipy")):
        raise Refused("R0 must pin the python/torch/numpy/scipy versions (environment)")
    if set(draw_delays) != {"preH", "H"} or any(type(v) is not int or v < B.DELAY for v in draw_delays.values()):
        raise Refused(f"draw delays D1 (preH) and D2 (H) must be integers >= {B.DELAY} s")
    if not _hex(tsa_ca_sha256):
        raise Refused("R0 must pin the TSA trust anchor (tsa_ca_sha256)")
    if not re.fullmatch(r"[0-9a-f]{40}", str(checkout_commit)):
        raise Refused("R0 must record the checkout commit (40 hex); FC must descend from it")
    if (r4_pin or {}).get("name") != R4 or not _hex((r4_pin or {}).get("recipe_dict_sha256")):
        raise Refused("R0 must pin r4's recipe_dict_sha256 (r4_pin)")
    if type(floor_deadline_cap_seconds) is not int or floor_deadline_cap_seconds <= 0:
        raise Refused("R0 must cap the FC floor deadline (floor_deadline_cap_seconds, positive integer)")
    if type(attest_window_seconds) is not int or attest_window_seconds < B.DELAY:
        raise Refused(f"R0 must declare the attestation window W (attest_window_seconds, integer >= {B.DELAY})")
    if not environment_files or not all(_hex(v) for v in environment_files.values()):
        raise Refused("R0 must pin the interpreter and numeric-stack files by sha256 (environment_files)")
    lead = dict(RUN_LEAD_SECONDS if run_lead_seconds is None else run_lead_seconds)
    if set(lead) != {"preH", "H"} or any(type(v) is not int or not 2 * MARGIN <= v < floor_deadline_cap_seconds
                                         for v in lead.values()):
        raise Refused(f"R0 must declare the run lead time per holdout (run_lead_seconds, integer in [{2 * MARGIN}, cap))")
    slack = RUN_PREP_SLACK if run_prep_slack_seconds is None else run_prep_slack_seconds
    if type(slack) is not int or slack < MARGIN or any(v + slack >= floor_deadline_cap_seconds for v in lead.values()):
        raise Refused(f"R0 must declare run_prep_slack_seconds (integer >= {MARGIN}; lead + slack < cap)")
    doc = dict(schema=SCHEMA_R0, rule_id=RULE_ID, base_rule=BASE_RULE_ID, created=created,
               draw=dict(seed_rule=SEED_RULE, delays_seconds=dict(draw_delays), chain_hash=B.CHAIN_HASH,
                         period=B.PERIOD, genesis=B.GENESIS,
                         floor_deadline_cap_seconds=floor_deadline_cap_seconds,
                         attest_window_seconds=attest_window_seconds, run_lead_seconds=lead,
                         run_prep_slack_seconds=slack,
                         anchors=dict(preH="first round with t >= max(genTime(FC) + D1, FC floor_deadline_unix + W); "
                                           "genTime(FC) < deadline <= genTime(FC) + cap and floor commit token <= "
                                           "deadline, else BLOCKED (a re-issued floor commit cannot re-anchor)",
                                      H="first round with t >= max(genTime(floor commit) + D2, floor commit "
                                        "selection_deadline_unix + W); t(R*1) + run_prep_slack_seconds + "
                                        "run_lead_seconds.preH < deadline <= t(R*1) + cap and "
                                        "selection receipt token <= deadline, else BLOCKED",
                                      h_run="the selection receipt declares h_run_deadline_unix, t(R*2) + "
                                            "run_prep_slack_seconds + run_lead_seconds.H < deadline <= t(R*2) + cap "
                                            "(checked before its token); the label is rank_v7's, bound in "
                                            "code_sha256",
                                      run_lead="E34/E39/E40: a pre-H START or RERUN line is refused at or after the "
                                               "floor-commit selection deadline - run_lead_seconds.preH, and the H "
                                               "lock + START or an H RERUN line at or after h_run_deadline_unix - "
                                               "run_lead_seconds.H (checked once, where the line is written; a "
                                               "relaunch of an existing line is not re-checked)"),
                         attestation="each anchor sha (FC, floor commit, selection receipt) has exactly one TSA-stamped "
                                     "owner attestation file naming 'ATTEST <NAME> <sha256>', token strictly after "
                                     f"the anchor token and at least MARGIN ({MARGIN} s) before t(R*); owner approval "
                                     "and H_NOT_RUN tokens likewise; the draw records it",
                         target="see anchors",
                         commitment="refuse a candidate whose FC token genTime is not strictly earlier than t(R*)",
                         redraw="none. BLOCKED: no law accepted, NOT_ADMITTED, a mutual-criteria failure, a missing or "
                                "late anchor, attestation or approval, or a token or beacon round that does not "
                                "verify. ABANDONED: the frozen holdout object fails after an ACCEPTED draw. Draw-time "
                                "TSA/beacon and holdout-check failures that did not answer are retried, never a draw "
                                "result"),
               exclusions=exclusions, admission_controls=list(admission_controls),
               admission_code_sha256=dict(sorted(admission_code_sha256.items())), spent_laws=sorted(spent_laws),
               stream_contract={k: dict(stream_contract[k]) for k in sorted(stream_contract)},
               update_budgets={k: stream_contract[k]["update_budget"] for k in sorted(stream_contract)},
               cell_labels=list(CELL_LABELS), outcome_labels=list(labels),
               code_sha256=dict(sorted(code_sha256.items())), post_r0_allowlist=sorted(post_r0_allowlist),
               inputs_sha256=dict(sorted(inputs_sha256.items())), environment=dict(sorted(environment.items())),
               environment_files=dict(sorted(environment_files.items())),
               tsa_ca_sha256=tsa_ca_sha256, checkout_commit=checkout_commit, r4_pin=dict(r4_pin),
               notes=list(notes), budget=dict(K=K_MAX, max_dev_arms=ARMS_MAX))
    bad = _round_keys(doc)
    if bad:
        raise Refused(f"R0 names a beacon round ({bad}); no round is named before FC")
    return doc


def build_field_commit(*, rule_receipt_sha256, checkout, candidates, calibration_reference, entry_stop_rule,
                       arm_counts, created, floor_deadline_unix, scope):
    """FC: declared preference order (list order), recipe_dict_sha256 (census rule at ``checkout['commit']``) and core
    sha, delta, frozen entry/stop rule, arm counts, git facts (recorded, not trusted).
    ``candidates``: [{name, recipe_dict_sha256, recipe_core_sha256, parent, delta, commit, predictions_sha256, arms}]."""
    if not _hex(rule_receipt_sha256):
        raise Refused("FC must bind the R0 receipt sha256")
    if not re.fullmatch(r"[0-9a-f]{40}", str(checkout.get("commit"))) \
            or any(k not in checkout for k in ("tree", "committer_unix", "author_unix")):
        raise Refused("FC must record the checkout commit, tree and git dates")
    if not 1 <= len(candidates) <= K_MAX:
        raise Refused(f"field size {len(candidates)} outside 1..{K_MAX}")
    names = [c.get("name") for c in candidates]
    if len(set(names)) != len(names) or R4 in names or calibration_reference.get("name") != R4:
        raise Refused("candidate names must be unique; r4 is the calibration reference, never a candidate")
    for c in candidates:
        miss = [k for k in ("name", "recipe_dict_sha256", "recipe_core_sha256", "parent", "delta", "commit",
                            "predictions_sha256", "arms") if c.get(k) in (None, "")]
        if miss or not all(_hex(c[k]) for k in ("recipe_dict_sha256", "recipe_core_sha256", "predictions_sha256")):
            raise Refused(f"candidate {c.get('name')}: missing or malformed {miss or 'sha'}")
        if not isinstance(c["delta"], dict) or not c["delta"]:
            raise Refused(f"candidate {c['name']}: declared delta vs parent must be a non-empty dict")
        if c["commit"] != checkout["commit"]:
            raise Refused(f"candidate {c['name']}: commit is not the FC checkout commit")
    if not (_hex(calibration_reference.get("recipe_dict_sha256"))
            and _hex(calibration_reference.get("recipe_core_sha256"))):
        raise Refused("calibration reference r4 needs its recipe_dict_sha256 and core sha")
    total, disc = arm_counts.get("total"), arm_counts.get("discarded")
    if type(total) is not int or type(disc) is not int or not 0 <= disc <= total <= ARMS_MAX or total < len(names):
        raise Refused(f"arm counts {arm_counts} outside the approved budget (<= {ARMS_MAX} dev arms)")
    if not entry_stop_rule.get("text") or not _hex(entry_stop_rule.get("sha256")) \
            or L.sha256_bytes(entry_stop_rule["text"].encode()) != entry_stop_rule["sha256"]:
        raise Refused("entry/stop rule text and its sha256 are required (frozen before arm 1)")
    if entry_stop_rule.get("frozen_before_arm1") is not True:
        raise Refused("entry/stop rule must be declared frozen before the first arm")
    if not _hex(entry_stop_rule.get("receipt_sha256")):
        raise Refused("entry/stop rule needs its TSA-stamped receipt sha256 (receipt_sha256; stamped before arm 1)")
    if not re.fullmatch(r"[0-9a-f]{40}", str((scope or {}).get("base_commit"))) \
            or not isinstance(scope.get("changed"), list) or not isinstance(scope.get("outside"), list):
        raise Refused("FC must record the R0 -> FC scope diff (base_commit, changed, outside)")
    if type(floor_deadline_unix) is not int or floor_deadline_unix <= 0:
        raise Refused("FC must declare the floor-commit deadline (floor_deadline_unix, integer unix seconds)")
    return dict(schema=SCHEMA_FC, rule_receipt_sha256=rule_receipt_sha256, created=created, checkout=dict(checkout),
                census_rule="json_sha256(json round-trip of get_recipe(name).to_dict()) at checkout.commit (v5/v6)",
                preference_order=names, candidates=candidates, calibration_reference=calibration_reference,
                entry_stop_rule=entry_stop_rule,
                arm_counts=dict(total=total, discarded=disc, reported="self-reported (not verifiable)"),
                floor_deadline_unix=floor_deadline_unix, scope=dict(scope),
                selection_rule="first K entrants (not the best K); declared preference order breaks pre-H ties; "
                               "margin never gates, orders or selects")


def _records(fc_doc, fc_sha256, records_path):
    records_path = Path(records_path)
    raw = records_path.read_bytes()
    rec = json.loads(raw)
    if L.sha256_bytes((L.canonical(fc_doc) + "\n").encode()) != fc_sha256 or rec.get("field_commit_sha256") != fc_sha256:
        raise Refused("records do not bind this FC")
    return rec, L.sha256_bytes(raw)


def floor_outcome(fc_doc, records):
    """(survivors in FC order, dropped {name: label}) recomputed by rank_v7.select from the bound floor records."""
    sel = SC.reselect(fc_doc, dict(records, cells=dict(floor=records["cells"].get("floor") or {}),
                                   calibration=dict(cells=dict(floor=((records.get("calibration") or {}).get("cells")
                                                                      or {}).get("floor") or {})),
                                   holdout={}), with_h=False)
    if "survivors" not in sel or "FLOOR_UNDETERMINED" in (sel.get("floor") or {}).values():
        raise Refused(f"floor outcome {sel['status']}: {sel['headline']}; no floor commit, no pre-H")
    return list(sel["survivors"]), {n: v for n, v in sel["floor"].items() if v != "FLOOR_PASS"}


def build_floor_commit(*, fc_doc, field_commit_sha256, floor_records, survivors, dropped, created,
                       selection_deadline_unix):
    """pre-H anchor (SPEC §2.3 'FC-with-floor-results'): FC sha + floor records sha + survivors in FC preference order,
    recomputed from the records (refused on any mismatch). No survivors: recorded, but nothing may be drawn."""
    if not _hex(field_commit_sha256):
        raise Refused("floor commit must bind FC")
    rec, rec_sha = _records(fc_doc, field_commit_sha256, floor_records)
    want_s, want_d = floor_outcome(fc_doc, rec)
    if list(survivors) != want_s or dict(dropped) != want_d:
        raise Refused(f"floor commit survivors/dropped {list(survivors)}/{dict(dropped)} != recomputed "
                      f"{want_s}/{want_d}")
    if type(selection_deadline_unix) is not int or selection_deadline_unix <= 0:
        raise Refused("the floor commit must declare the selection-receipt deadline (selection_deadline_unix)")
    return dict(schema=SCHEMA_FLOOR, field_commit_sha256=field_commit_sha256, floor_records_sha256=rec_sha,
                floor_records=Path(floor_records).name, survivors=want_s, dropped=want_d, created=created,
                selection_deadline_unix=selection_deadline_unix)


SELECTION_RECEIPT_STATUSES = ("SELECTED_PRE_H", "PREH_FAIL")


def build_selection_receipt(*, fc_doc, field_commit_sha256, floor_commit_sha256, preh_law_sha256, records,
                            created, h_run_deadline_unix):
    """H anchor: the final pre-H selection, recomputed by rank_v7.select from the bound records (no H cells); refused
    if the records' own selection differs. Keeps no margin."""
    for x in (field_commit_sha256, floor_commit_sha256, preh_law_sha256):
        if not _hex(x):
            raise Refused("selection receipt must bind FC, floor commit and pre-H law by sha256")
    rec, rec_sha = _records(fc_doc, field_commit_sha256, records)
    if (rec.get("cells") or {}).get("H") or rec.get("h_decision") or rec.get("h_started"):
        raise Refused("selection records must precede H")
    sel = SC.reselect(fc_doc, rec, with_h=False)
    if sel != rec.get("selection") or L.json_sha256(sel) != rec.get("selection_digest"):
        raise Refused("records' selection differs from rank_v7.select on the bound records")
    keep = {k: sel.get(k) for k in ("status", "selected", "preference_order", "survivors", "passers")}
    if sel.get("status") not in SELECTION_RECEIPT_STATUSES:          # fix pass 6 item 3: never stamp an open stage
        raise Refused(f"selection status {sel.get('status')}: a selection receipt is stamped only for "
                      f"{SELECTION_RECEIPT_STATUSES} (wait for reruns / pre-H cells)")
    if type(h_run_deadline_unix) is not int or h_run_deadline_unix <= 0:
        raise Refused("the selection receipt must declare the H run deadline (h_run_deadline_unix): H_PENDING before "
                      "it, non-confirmation after it")
    return dict(schema=SCHEMA_SEL, field_commit_sha256=field_commit_sha256, floor_commit_sha256=floor_commit_sha256,
                preh_law_sha256=preh_law_sha256, records_sha256=rec_sha, records=Path(records).name, selection=keep,
                selection_digest=L.json_sha256(sel), created=created, h_run_deadline_unix=h_run_deadline_unix)


# ---------------------------------------------------------------- tokens
def tsr_path(receipt):
    return Path(receipt).with_suffix(".tsr")


def _openssl(args, data):
    """openssl with ``data`` on stdin (the bytes the caller read are the bytes judged; no read error inside openssl)."""
    try:
        return subprocess.run(args, input=data, capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise TSA.TSAError(f"{args[0]}: {e}") from None


def tsa_verdict(tsr, sha, *, cafile=L.TSA_CA, openssl=TSA.OPENSSL):
    """E31 (fix pass 8 A): the ONE classification rule for a token. Returns None if openssl verifies the token over
    ``sha`` (exit 0, "Verification: OK"), or the reason it is BAD: exit 1 with a "Verification: FAILED" verdict while
    the CAfile loads. Anything else (signal death, another exit code, no verdict line, an unreadable token or CAfile,
    a CAfile openssl cannot load, OSError/timeout) raises TSA.TSAError: environmental, never a verdict on the token."""
    try:
        data = Path(tsr).read_bytes()
        Path(cafile).read_bytes()
    except OSError as e:
        raise TSA.TSAError(f"read error: {e}") from None
    p = _openssl([openssl, "ts", "-verify", "-digest", sha, "-in", "/dev/stdin", "-CAfile", str(cafile)], data)
    out = (p.stdout + p.stderr).decode("utf-8", "replace").strip()
    if p.returncode == 0 and re.search(r"^Verification: OK$", out, re.M):
        return None
    if p.returncode == 1 and re.search(r"^Verification: FAILED$", out, re.M):
        ca = _openssl([openssl, "x509", "-in", str(cafile), "-noout"], b"")
        if ca.returncode != 0:
            raise TSA.TSAError(f"CAfile {Path(cafile).name} does not load (exit {ca.returncode})")
        return f"token does not verify: {out[-300:]}"
    raise TSA.TSAError(f"no verdict (exit {p.returncode}): {out[-300:]}")


def tsa_check(tsr, sha, *, cafile=L.TSA_CA, openssl=TSA.OPENSSL):
    """genTime of a token that verifies over ``sha``. E31: Refused ONLY on tsa_verdict's definitive BAD verdict;
    every other failure, including genTime unreadable after a verified token, is Transient (retryable, never final;
    a token is never moved aside on it)."""
    try:
        bad = tsa_verdict(tsr, sha, cafile=cafile, openssl=openssl)
        if bad:
            raise Refused(f"{Path(tsr).name}: {bad}")
        p = _openssl([openssl, "ts", "-reply", "-in", "/dev/stdin", "-text"], Path(tsr).read_bytes())
        m = TSA._TIME.search(p.stdout.decode("utf-8", "replace"))
        if p.returncode != 0 or not m:
            raise TSA.TSAError(f"genTime unreadable after verification (exit {p.returncode})")
        mon, day, hh, mm, ss, year = m.groups()
        import calendar  # noqa: PLC0415
        return calendar.timegm((int(year), TSA._MONTHS[mon], int(day), int(hh), int(mm), int(ss)))
    except (TSA.TSAError, OSError) as e:
        raise L.Transient(f"{Path(tsr).name}: openssl could not run: {e}") from None


def stamp_file(path, sha, *, post, cafile=L.TSA_CA, url=TSA.TSA_URL, openssl=TSA.OPENSSL):
    """E28 (fix pass 7 A): the token of ``path`` (bytes ``sha``), resumable. An existing ``.tsr`` that verifies over
    ``sha`` is bound (no second token, no network). One that does not verify and is not bound by the sidecar (a torn
    or foreign file) is moved aside to ``.<name>.unverified-<t>`` and a token is requested; a bound one that does not
    verify is refused. A new token is requested into a temp file and published by ``os.link`` only after it verifies
    (a kill never leaves a truncated ``.tsr``); then the sidecar binds it."""
    path = Path(path)
    out = tsr_path(path)
    if out.exists():
        try:
            when = tsa_check(out, sha, cafile=cafile, openssl=openssl)
        except L.Transient:
            raise
        except Refused as e:
            if L.sidecar_map(path).get(out.name) == L.sha256_file(out):
                raise Refused(f"{out.name} is bound and does not verify (one token per receipt): {e}") from None
            os.replace(out, out.with_name(f".{out.name}.unverified-{int(time.time())}"))
        else:
            L._sidecar_add(path, L.sha256_file(out), out.name)
            return dict(TSA.token_record(out, sha, when, url=url, cafile=cafile, openssl=openssl, verify_output=""),
                        recovered=True)
    if post is None:
        raise Refused("no TSA transport injected (pass --contact-tsa; tests pass a local TSA)")
    tmp = out.with_name(f".{out.name}.tmp-{os.getpid()}")
    try:
        rec = TSA.timestamp(sha, tmp, url=url, cafile=cafile, openssl=openssl, post=post)
    except TSA.TSAError as e:
        raise L.Transient(f"TSA: {e}") from None
    try:
        with open(tmp, "rb") as fh:
            os.fsync(fh.fileno())
        try:
            os.link(tmp, out)
        except FileExistsError:                     # a concurrent stamp published first: use it
            tmp.unlink()
            return stamp_file(path, sha, post=None, cafile=cafile, url=url, openssl=openssl)
    finally:
        if tmp.exists():
            tmp.unlink()
    L._sidecar_add(path, rec["tsr_sha256"], out.name)
    return dict(rec, tsr_sha256=L.sha256_file(out))


def timestamp(receipt, *, post, cafile=L.TSA_CA, url=TSA.TSA_URL, openssl=TSA.OPENSSL):
    """Token over sha256(receipt bytes); ``post`` is required (no implicit network). The receipt's own sidecar line is
    completed first (E28: a kill between receipt and sidecar), then stamp_file (resumable token)."""
    receipt = Path(receipt)
    sha = L.complete_receipt(receipt)
    return stamp_file(receipt, sha, post=post, cafile=cafile, url=url, openssl=openssl)


def incomplete_write(path, *, cafile=L.TSA_CA, openssl=TSA.OPENSSL):
    """E28: True if ``path`` has a ``.tsr`` that verifies over its bytes but the sidecar does not yet bind the file or
    that token (a kill between atomic writes; the token, i.e. the evidence of time, exists). Completed by
    ``make_declarations_v7.py stamp --receipt``; never a reason for a final label. Without a verifying token the
    file is simply unstamped."""
    p = Path(path)
    tsr = tsr_path(p)
    if not p.is_file() or not tsr.is_file():
        return False
    sha = L.sha256_file(p)
    m = L.sidecar_map(p)
    if m.get(p.name) not in (None, sha) or (m.get(p.name) == sha and m.get(tsr.name) == L.sha256_file(tsr)):
        return False
    try:
        tsa_check(tsr, sha, cafile=cafile, openssl=openssl)
        return True
    except L.Transient:
        raise
    except Refused:
        return False


def token_time(receipt, *, cafile=L.TSA_CA, openssl=TSA.OPENSSL, schema=None):
    """genTime (unix) of the verified token over the receipt; the sidecar must bind both files. Refused otherwise."""
    receipt = Path(receipt)
    _, sha = L.read_receipt(receipt, schema)
    tsr = tsr_path(receipt)
    if not tsr.is_file():
        raise Refused(f"{receipt.name}: no token ({tsr.name} missing)")
    if L.sidecar_map(receipt).get(tsr.name) != L.sha256_file(tsr):
        raise Refused(f"{L.sidecar(receipt).name} does not bind {tsr.name}")
    return tsa_check(tsr, sha, cafile=cafile, openssl=openssl)


class Blocked(Refused):
    """A draw-gate failure that is final (BLOCKED, written; no re-draw), e.g. a floor commit after the FC deadline."""


ANCHOR_NAMES = ("FIELD-COMMIT", "FLOOR-COMMIT", "SELECTION-RECEIPT")
_ATTEST = re.compile(r"^\s*(?:[-*]\s*)?ATTEST\s+([A-Z][A-Z-]*)\s+([0-9a-f]{64})(?![0-9a-f])", re.M)


def _missing_tokens(text, names):
    return [n for n in names if not re.search(rf"(?<![\w.-]){re.escape(n)}(?![\w.-])", text)]


MARGIN = TSA.MARGIN        # 60 s: an owner token before t(R*) must be at least this early (v6 preh2_tsa.check_token)


def owner_file(path, sha, names, *, cafile=L.TSA_CA, openssl=TSA.OPENSSL, after=None, before=None, margin=0):
    """A TSA-stamped owner decision file (fix pass 4 item 2): its bytes are ``sha``; its ``.sha256`` sidecar binds it
    and its ``.tsr``; the token verifies over ``sha``; its genTime is strictly after ``after`` and strictly before
    ``before`` (unix, when given) and, with ``margin``, genTime <= before - margin; the text names every token of
    ``names`` as a whole token. Returns the snapshot
    record dict(name, sha256, tsr_sha256, gen_time_unix)."""
    if not path or not sha:
        raise Refused("owner file and its sha256 are required")
    p = Path(path)
    if not p.is_file() or L.sha256_file(p) != sha:
        raise Refused(f"owner file {p.name} missing or not sha256 {sha[:16]}")
    side, tsr = p.with_suffix(".sha256"), p.with_suffix(".tsr")
    m = L.sidecar_map(p)
    if m.get(p.name) != sha or not tsr.is_file() or m.get(tsr.name) != L.sha256_file(tsr):
        raise Refused(f"{side.name} does not bind {p.name} and its .tsr")
    gt = tsa_check(tsr, sha, cafile=cafile, openssl=openssl)
    if after is not None and not gt > after:
        raise Refused(f"{p.name}: token genTime {gt} is not strictly after {after}")
    if before is not None and not (gt < before and gt <= before - margin):
        raise Refused(f"{p.name}: token genTime {gt} is not {'at least ' + str(margin) + ' s ' if margin else 'strictly '}"
                      f"before {before}")
    missing = _missing_tokens(p.read_text(), names)
    if missing:
        raise Refused(f"{p.name} does not name {missing}")
    return dict(name=p.name, sha256=sha, tsr_sha256=L.sha256_file(tsr), gen_time_unix=gt)


def stamped(p, *, cafile=L.TSA_CA, openssl=TSA.OPENSSL):
    """True if ``p`` is a complete stamped owner file (sidecar binds it and its .tsr; the token verifies). A
    Transient (openssl could not run) propagates: it is never read as "unstamped"."""
    try:
        owner_file(p, L.sha256_file(p), (), cafile=cafile, openssl=openssl)
        return True
    except L.Transient:
        raise
    except Refused:
        return False


def attest_files(attest_dir, name, *, cafile=L.TSA_CA, openssl=TSA.OPENSSL):
    """{file: [sha, ...]} of every STAMPED owner file in ``attest_dir`` with an ``ATTEST <name> <sha256>`` line (E28:
    an unstamped, staged or partially published file never counts, so it never makes a second attestation)."""
    d = Path(attest_dir) if attest_dir else None
    out = {}
    if d is None or not d.is_dir():
        return out
    for p in L.protocol_files(d):
        if p.suffix not in (".sha256", ".tsr"):
            shas = [s for n, s in _ATTEST.findall(p.read_text(errors="replace")) if n == name]
            if shas and stamped(p, cafile=cafile, openssl=openssl):
                out[p] = shas
    return out


def first_round_at(t):
    """The first drand round R with t(R) >= t."""
    return B.target_round(int(t) - B.DELAY)


def anchor_round(gen_time, delay=B.DELAY):
    """R* = first drand round with t(R) >= gen_time + delay."""
    return first_round_at(int(gen_time) + int(delay))


def _attestation(attest_dir, name, sha, *, anchor_t, t_rstar, rec, now, cafile, openssl):
    """Fresh (``rec`` None): exactly one file attests ``name`` and it names exactly ``sha``; else Blocked (duplicate
    or re-issued), or Refused while t(R*) is still ahead (the owner may still attest). Recorded: verify that file."""
    if rec is not None:
        p = Path(attest_dir) / str(rec.get("name"))
        got = owner_file(p, rec.get("sha256"), (name, sha), cafile=cafile, openssl=openssl, after=anchor_t,
                         before=t_rstar, margin=MARGIN)
        if got != rec or [s for n, s in _ATTEST.findall(p.read_text()) if n == name] != [sha]:
            raise Refused(f"{name}: the recorded attestation snapshot does not verify")
        return got
    files = attest_files(attest_dir, name, cafile=cafile, openssl=openssl)
    if len(files) > 1 or any(v != [sha] for v in files.values()):
        raise Blocked(f"{name} {sha[:12]}: attestations {[(p.name, [x[:12] for x in v]) for p, v in files.items()]} "
                      "(need exactly one file naming exactly this sha): BLOCKED")
    try:
        if not files:
            torn = [p.name for p in (L.protocol_files(attest_dir) if attest_dir else []) if p.suffix not in (".sha256", ".tsr")
                    and incomplete_write(p, cafile=cafile, openssl=openssl)]
            if torn:
                raise L.Transient(f"{name}: owner file(s) {torn} have a verifying token but an incomplete sidecar "
                                  "(complete with make_declarations_v7.py stamp --receipt)")
            raise Refused(f"{name} {sha[:12]}: no owner attestation file")
        p = next(iter(files))
        return owner_file(p, L.sha256_file(p), (name, sha), cafile=cafile, openssl=openssl, after=anchor_t,
                          before=t_rstar, margin=MARGIN)
    except L.Transient:
        raise
    except Refused as e:
        if now >= t_rstar:
            raise Blocked(f"{e} (t(R*) {t_rstar} has passed): BLOCKED") from None
        raise


def _deadline(base, deadline, cap, what):
    if type(deadline) is not int or type(cap) is not int or not base < deadline <= base + cap:
        raise Blocked(f"{what} {deadline} is not within (anchor genTime {base}, + R0 cap {cap}]: BLOCKED")
    return deadline


def run_lead(r0, kind):
    """E34: R0's declared run lead time for ``kind`` (draw.run_lead_seconds); an R0 without one is refused."""
    v = ((L.read_receipt(r0, SCHEMA_R0)[0].get("draw") or {}).get("run_lead_seconds") or {}).get(kind)
    if type(v) is not int or v < 2 * MARGIN:      # E61: the window ends >= MARGIN before the next token's pre-check
        raise Refused(f"R0 declares no run lead time for {kind} (draw.run_lead_seconds; ERRATA-v7 E34)")
    return v


def r_star_for(kind, *, r0, fc, floor=None, sel=None, cafile=L.TSA_CA, openssl=TSA.OPENSSL):
    """(R*, anchor genTime, delay, extra) (E13, E19): pre-H = first round with t >= max(genTime(FC) + D1, FC
    floor_deadline_unix + W), genTime(FC) < deadline <= genTime(FC) + cap; H = first round with t >= max(genTime(floor
    commit) + D2, floor-commit selection_deadline_unix + W), t(R*1) < deadline <= t(R*1) + cap (E27; else Blocked).
    ``sel`` is unused (R*2 does not depend on when the selection receipt was stamped)."""
    r0doc, _ = L.read_receipt(r0, SCHEMA_R0)
    draw = r0doc.get("draw") or {}
    delay = (draw.get("delays_seconds") or {}).get(kind)
    win, cap = draw.get("attest_window_seconds"), draw.get("floor_deadline_cap_seconds")
    if type(delay) is not int or type(win) is not int:
        raise Refused(f"R0 declares no draw delay / attestation window for {kind}")
    if kind == "preH":
        fcdoc, _ = L.read_receipt(fc, SCHEMA_FC)
        base = token_time(fc, cafile=cafile, openssl=openssl, schema=SCHEMA_FC)
        dl = _deadline(base, fcdoc.get("floor_deadline_unix"), cap, "FC floor deadline")
        return first_round_at(max(base + delay, dl + win)), base, delay, dict(floor_deadline_unix=dl)
    if kind == "H":
        fldoc, _ = L.read_receipt(floor, SCHEMA_FLOOR)
        base = token_time(floor, cafile=cafile, openssl=openssl, schema=SCHEMA_FLOOR)
        r1 = r_star_for("preH", r0=r0, fc=fc, cafile=cafile, openssl=openssl)[0]
        dl = _deadline(B.round_time(r1), fldoc.get("selection_deadline_unix"), cap, "floor-commit selection deadline")
        return first_round_at(max(base + delay, dl + win)), base, delay, dict(selection_deadline_unix=dl)
    raise Refused(f"unknown holdout {kind!r}")


def _anchor_token(path, schema, *, t_rstar, now, cafile, openssl, what):
    """(doc, sha, genTime) of an anchor receipt; missing/unstamped once t(R*) has passed is BLOCKED (E19)."""
    try:
        doc, sha = L.read_receipt(path, schema)
        return doc, sha, token_time(path, cafile=cafile, openssl=openssl, schema=schema)
    except (Blocked, L.Transient):
        raise
    except Refused as e:
        if incomplete_write(path, cafile=cafile, openssl=openssl):     # E28: a kill between writes, not lateness
            raise L.Transient(f"{what}: incomplete write (complete it with make_declarations_v7.py stamp "
                              f"--receipt): {e}") from None
        if now >= t_rstar:
            raise Blocked(f"{what} missing or unstamped at t(R*) {t_rstar}: {e}: BLOCKED") from None
        raise Refused(f"{what}: {e}") from None


def draw_gate(kind, *, r0, fc, r_star, floor=None, sel=None, attest_dir, cafile=L.TSA_CA, openssl=TSA.OPENSSL,
              recorded=None, now=None):
    """Control (iii) (ERRATA-v7 E7, E13, E14, E19): a holdout may be drawn at ``r_star`` only if ``r_star`` ==
    r_star_for; the anchor that follows the deadline (pre-H: floor commit; H: selection receipt) is timestamped no later
    than its declared deadline and exists once t(R*) has passed (else Blocked); each anchor (pre-H: FC and floor commit;
    H: selection receipt) has its owner attestation file, token strictly after the anchor token and at least MARGIN
    before t(R*). ``recorded`` (the accepted draw's gate) switches to verifying the recorded attestation snapshot.
    Returns the gate record (incl. ``attestations``)."""
    now = time.time() if now is None else now
    want, base, delay, extra = r_star_for(kind, r0=r0, fc=fc, floor=floor, sel=sel, cafile=cafile, openssl=openssl)
    t_want = B.round_time(want)
    rec = (recorded or {}).get("attestations") if recorded is not None else None
    if recorded is not None and not isinstance(rec, dict):
        raise Refused("the accepted draw recorded no attestation snapshot")
    kw = dict(t_rstar=t_want, now=now, cafile=cafile, openssl=openssl)
    tk = dict(t_rstar=t_want, now=now, cafile=cafile, openssl=openssl)
    att = {}
    fcdoc, fc_sha = L.read_receipt(fc, SCHEMA_FC)
    if kind == "preH":
        _, fl_sha, fl_t = _anchor_token(floor, SCHEMA_FLOOR, what="floor commit", **tk)
        if not fl_t <= extra["floor_deadline_unix"]:
            raise Blocked(f"floor commit token {fl_t} is later than the FC floor deadline "
                          f"{extra['floor_deadline_unix']}: BLOCKED")
        for name, sha, t in (("FIELD-COMMIT", fc_sha, base), ("FLOOR-COMMIT", fl_sha, fl_t)):
            att[name] = _attestation(attest_dir, name, sha, anchor_t=t, rec=None if rec is None else rec.get(name),
                                     **kw)
        extra.update(floor_commit_sha256=fl_sha, floor_gen_time_unix=fl_t)
        anchor, base_sha = fc, fc_sha
    else:
        _, fl_sha = L.read_receipt(floor, SCHEMA_FLOOR)
        _, sel_sha, sel_t = _anchor_token(sel, SCHEMA_SEL, what="selection receipt", **tk)
        if not sel_t <= extra["selection_deadline_unix"]:
            raise Blocked(f"selection receipt token {sel_t} is later than the floor-commit selection deadline "
                          f"{extra['selection_deadline_unix']}: BLOCKED")
        att["SELECTION-RECEIPT"] = _attestation(attest_dir, "SELECTION-RECEIPT", sel_sha, anchor_t=sel_t,
                                                rec=None if rec is None else rec.get("SELECTION-RECEIPT"), **kw)
        extra.update(floor_commit_sha256=fl_sha, selection_receipt_sha256=sel_sha, selection_gen_time_unix=sel_t)
        anchor, base_sha = floor, fl_sha
    if int(r_star) != want:
        raise Refused(f"draw round {r_star} is not the anchor round {want} (genTime {base}, D {delay} s)")
    return dict(anchor=Path(anchor).name, anchor_sha256=base_sha, gen_time_unix=base, delay_seconds=delay,
                r_star=want, t_r_star=t_want, attestations=att, **extra)


SCOPE_ALLOWED = ("particlegan/recipes.py", "docs/", "tests/")    # v6 preh2_draw.I5_ALLOWED; outside = disclosed


def _git(repo, *args):
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        raise Refused(f"git {args[0]} failed: {p.stderr.strip()[-300:]}")
    return p.stdout


def scope(repo, base, commit):
    """(E15, v6 i5_scope rule) every path changed R0 commit -> FC commit (--no-renames) and those outside
    SCOPE_ALLOWED. FC must descend from the R0 commit. Recomputed at every gate (E23), never read from FC."""
    p = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", str(base), str(commit)],
                       capture_output=True, timeout=120)
    if p.returncode != 0:
        raise Refused(f"the FC commit {str(commit)[:12]} does not descend from the R0 checkout commit {str(base)[:12]}")
    changed = sorted(n for n in _git(repo, "diff", "--no-renames", "--name-only", base, commit).splitlines() if n)
    return dict(base_commit=base, changed=changed, allowed=list(SCOPE_ALLOWED),
                outside=[n for n in changed if not (n == SCOPE_ALLOWED[0] or n.startswith(SCOPE_ALLOWED[1:]))])


def build_entry_rule(*, text, created):
    """S3 subset (fix pass 4 item 12): the entry/stop rule receipt, TSA-stamped before arm 1 (arm counts stay
    self-reported)."""
    if not text:
        raise Refused("entry/stop rule text required")
    return dict(schema=SCHEMA_ENTRY, text=text, sha256=L.sha256_bytes(text.encode()), created=created,
                note="stamped before arm 1; the FC binds this receipt and its token must precede FC's; arm counts "
                     "are self-reported")


def entry_rule_problems(fc, entry, *, cafile=L.TSA_CA, openssl=TSA.OPENSSL):
    """FC's entry/stop rule is the stamped receipt ``entry``: receipt sha == FC receipt_sha256, text sha == FC sha256,
    its token genTime strictly earlier than FC's."""
    try:
        fcdoc, _ = L.read_receipt(fc, SCHEMA_FC)
        doc, sha = L.read_receipt(entry, SCHEMA_ENTRY)
        et = token_time(entry, cafile=cafile, openssl=openssl, schema=SCHEMA_ENTRY)
        ft = token_time(fc, cafile=cafile, openssl=openssl, schema=SCHEMA_FC)
    except L.Transient:
        raise
    except Refused as e:
        return [f"entry/stop rule: {e}"]
    rule, out = fcdoc.get("entry_stop_rule") or {}, []
    if rule.get("receipt_sha256") != sha or rule.get("sha256") != doc.get("sha256") or \
            L.sha256_bytes(str(doc.get("text")).encode()) != doc.get("sha256"):
        out.append("FC entry/stop rule is not the stamped entry/stop rule receipt")
    if not et < ft:
        out.append(f"entry/stop rule token {et} is not strictly earlier than the FC token {ft}")
    return out


def commitment_gate(fc, name, recipe_dict_sha256, r_star, *, cafile=L.TSA_CA, openssl=TSA.OPENSSL):
    """Control (ii): refuse a candidate whose commitment (FC token genTime over its recipe_dict_sha256) is not
    strictly earlier than t(R*), or that FC does not list with exactly that sha."""
    doc, _ = L.read_receipt(fc, SCHEMA_FC)
    row = next((c for c in doc["candidates"] if c["name"] == name), None)
    if name == R4:
        row = doc["calibration_reference"]
    if row is None or row.get("recipe_dict_sha256") != recipe_dict_sha256:
        raise Refused(f"{name}: not committed in FC with recipe_dict_sha256 {str(recipe_dict_sha256)[:12]}")
    gt = token_time(fc, cafile=cafile, openssl=openssl)
    if not gt < B.round_time(r_star):
        raise Refused(f"{name}: commitment genTime {gt} is not strictly earlier than t(R*={r_star}) "
                      f"{B.round_time(r_star)}")
    return gt


def chain_problems(r0, fc, floor=None, sel=None, preh_draw=None, *, cafile=L.TSA_CA, openssl=TSA.OPENSSL):
    """R0 -> FC -> floor -> selection: each binds the previous sha and has a strictly later verified token; the
    selection receipt also binds FC and the pre-H law of ``preh_draw`` (the accepted pre-H draw result)."""
    out, prev_t, prev_sha, shas = [], None, None, {}
    for path, schema, key in ((r0, SCHEMA_R0, None), (fc, SCHEMA_FC, "rule_receipt_sha256"),
                              (floor, SCHEMA_FLOOR, "field_commit_sha256"), (sel, SCHEMA_SEL, "floor_commit_sha256")):
        if path is None:
            break
        try:
            doc, sha = L.read_receipt(path, schema)
            t = token_time(path, cafile=cafile, openssl=openssl, schema=schema)
        except L.Transient:
            raise
        except Refused as e:
            out.append(str(e))
            break
        if key and doc.get(key) != prev_sha:
            out.append(f"{Path(path).name}: {key} does not bind the previous receipt")
        if prev_t is not None and not t > prev_t:
            out.append(f"{Path(path).name}: token genTime {t} is not later than the previous {prev_t}")
        prev_t, prev_sha, shas[schema] = t, sha, (doc, sha)
    if sel is not None and SCHEMA_SEL in shas:
        doc = shas[SCHEMA_SEL][0]
        if doc.get("field_commit_sha256") != shas.get(SCHEMA_FC, (None, None))[1]:
            out.append("selection receipt does not bind FC")
        law = None
        if preh_draw is not None and Path(preh_draw).is_file():
            d = json.loads(Path(preh_draw).read_text())
            law = (d.get("result") or {}).get("law_sha256") if d.get("status") == "ACCEPTED" else None
        if not _hex(law) or doc.get("preh_law_sha256") != law:
            out.append("selection receipt does not bind the accepted pre-H law")
    return out
