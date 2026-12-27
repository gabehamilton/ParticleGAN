"""make_declarations_v7 (SPEC-v7 §2, §6, §9; PREREG-PLAN-v7 phases R0, B0, FC, Q1): R0, FC, step B, step C.

  r0      v7/rule/RULE-RECEIPT.json (+ .sha256, + .tsr with --contact-tsa): draw rule, exclusions, admission controls,
          update budgets (from the cards), labels, spent laws, code shas. No round named.
  entry   v7/candidates/ENTRY-STOP-RULE.json (+ token): the entry/stop rule, stamped before arm 1 (S3 subset, E18)
  fc      v7/commit/FIELD-COMMIT.json from v7/candidates/<name>/{ARMS,PREDICTIONS,RECIPE}.json + FIELD.json
          (preference order, entry/stop rule, arm counts, r4 sha). Token with --contact-tsa.
  step-b  v7/declarations/stream-refs.json: fixed-budget references (regenerated, never harvested) + the COMPLETE-run
          control on every spent identity (archived v6 COMPLETE cells; any label != OK -> BLOCKED, exit 2).
  step-c  v7/declarations/manifest.json: binds R0, FC, stream refs, bound code shas, batch-consumption check per
          candidate (a change -> BLOCKED); refuses if any v7 law ledger exists; writes frozen_utc.

  stamp   the token for an already-written receipt or owner file (``--receipt PATH``): binds an existing .tsr that
          verifies (a kill between the .tsr write and the sidecar bind) or requests one with --contact-tsa; dispatches
          on the receipt schema and runs the original step's pre/post-token deadline checks (E28 D); an owner file
          (published or under decisions/.staging) resumes owner_decision.
  recipe-json  v7/candidates/<name>/RECIPE.json = get_recipe(name).to_dict() at the FC checkout (fresh process).

Nothing is run by phase A. Every command refuses to overwrite a different existing file. ``--contact-tsa`` is the only
path to the network (preh2_tsa.http_post). Every token step (r0, entry, fc, floor-commit, selection-receipt) refuses
BEFORE writing its receipt when no transport is given (fix pass 6 item 7), and pre-checks its declared deadline before
the irreversible token.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness" / "lib"))
import v7_layout as L  # noqa: E402
import commit_v7 as CM  # noqa: E402
import recipe_v7 as RV  # noqa: E402
import stream_v7 as S  # noqa: E402

RULE_DIR, COMMIT_DIR, DECL_DIR = L.V7 / "rule", L.V7 / "commit", L.V7 / "declarations"
CAND_DIR = L.V7 / "candidates"
LOG = L.JLog(L.LOGS / "declarations.log")
REFS_SCHEMA, MANIFEST_SCHEMA = "v7-stream-refs-v1", "v7-manifest-v1"
SPENT_LAWS = {"H1": "28f1801672655807c9c07b583da8e63535cb3bd8faeb09bb3193b9040ee93ad4",       # v5 preh1_draw.H1_LAW_SHA256
              "PRE1": "fed92f2054d61cee0b9506ab5b9b98cb454a53fc35041d2eea0815a9451a6179",     # preh2_draw.PREH1_LAW_SHA256
              "PRE2": "44f966601cc47d5dd1c26c4add4924185171be17d5e9460dc26f7080cfee8314",     # PRE2 card law_object_sha256
              "PROXY": "3b22b4ae9166d1a13ef5c343047b621590f2a611153b5b05a67b7802687b6fc1"}    # proxy card law_object_sha256
SPENT_SOURCES = {"H1": ("v5/lib/preh1_draw.py", "H1_LAW_SHA256"), "PRE1": ("v6/lib/preh2_draw.py", "PREH1_LAW_SHA256"),
                 "PRE2": ("v6/preh2/api-line1d-preh2-exact.json", "law_object_sha256"),
                 "PROXY": ("v6/declarations/api-line1d-proxy-exact.json", "law_object_sha256")}
# Admission code bound by sha in R0 (ERRATA E6): the v6 stage-P draw criteria and law preview, and the v7 holdout
# code (DESIGN-O3 option B) = holdout_v7.BOUND_CODE (byte copies, the binding, the runner copy + diff, the v6 modules
# they import; itest test_admission_code_binds_holdout). POST_R0_ALLOWLIST stays empty.
ADMISSION_CODE = (
    "v5/lib/preh1_draw.py",                 # fix pass 5 item 1: loaded by v6 preh2_draw (real_draw_fns, every gate)
    "v6/controls/capacity.py",
    "v6/lib/exact_eval.py",
    "v6/lib/gap_v3.py",
    "v6/lib/h1_host.py",
    "v6/lib/line3_law.py",
    "v6/lib/preh2_beacon.py",
    "v6/lib/preh2_bls_verify.py",
    "v6/lib/preh2_chain.py",
    "v6/lib/preh2_draw.py",
    "v6/lib/preh2_law.py",
    "v6/lib/preh2_tsa.py",
    "v6/lib/served_pins.py",
    "v6/lib/tables.py",
    "v7/harness/run/run_preh2.py",
    "v7/harness/run/run_preh2.py.v7.diff",
    "v7/holdout/lib/admit_preh2.py",
    "v7/holdout/lib/admit_preh2.py.v7.diff",
    "v7/holdout/lib/declare_preh2.py",
    "v7/holdout/lib/declare_preh2.py.v7.diff",
    "v7/holdout/lib/holdout_v7.py",
    "v7/holdout/lib/preh2_host.py",
    "v7/holdout/lib/preh2_law.py",
    "v7/holdout/lib/receipt_preh2.py",
    "v7/holdout/lib/receipt_preh2.py.v7.diff",
    "v7/lib/common.py",
    "v7/lib/h1_host.py",
)
POST_R0_ALLOWLIST = ()          # no bound file may change after R0
DRAW_DELAYS = {"preH": 86400, "H": 86400}     # D1 = D2 = 24 h (owner decision 8; ERRATA-v7 E19)
ATTEST_WINDOW = 3600                      # E19: W; R* >= declared deadline + W (the owner's attestation window)
FLOOR_DEADLINE_CAP = 7 * 86400            # E13: floor_deadline_unix <= genTime(FC) + cap (R0 caps the deadline)
SCOPE_ALLOWED = CM.SCOPE_ALLOWED         # v6 preh2_draw.I5_ALLOWED; outside = disclosed
R4_PIN_SOURCE = ("v6/preh2/api-line1d-preh2-exact.json", "r4_binding")   # E17: v6 r4 recipe_dict_sha256 pin
EXCLUSIONS = {"preH": ["preh2_draw.references(): H1, proxy, pre-H1 and their mirrors (v6, unchanged)",
                       "PRE2 law v6/preh2 draw-result (+ preh1_draw._mirror)"],
              "H": ["preh2_draw.references(): H1, proxy, pre-H1 and their mirrors (v6, unchanged)",
                    "PRE2 law v6/preh2 draw-result (+ mirror)", "pre-H law v7/holdout/preH draw-result (+ mirror)"]}
ADMISSION = ["preh2_draw.evaluate criteria: span, rows, masses, widths, cells, tails, edges, distinct, shape (>= .175), "
             "admissible (preh2_law.draw_preview)",
             "P-steps per holdout: declare -> drand draw (BLS-verified, a mirror agrees) -> declare cards -> admit -> "
             "freeze receipt; NOT_ADMITTED is BLOCKED, never a candidate FAIL"]
CONTROL_CELLS = {S.ID_R8A: "v6/runs/api-ring8-acquire-exact/t4_nash_v3_placement_r4",
                 S.ID_G1D: "v6/runs/api-gaussian1d-acquisition-v3/t4_nash_v3_placement_r4",
                 S.ID_PX: "v6/runs/api-line1d-proxy-exact/t4_nash_v3_placement_r4",
                 S.ID_PRE1: "v6/runs/api-line1d-preh1-exact/t4_nash_v3_placement_r4",
                 S.ID_PRE2: "v6/runs/preh2/t4_nash_v3_placement_r4",
                 S.ID_R8H: "v6/runs/api-ring8-hold-exact/t4_nash_v3_placement_r4"}


bound_code = L.bound_code
# R0 data inputs (item 9, fix pass 3): every non-code file the v7 run reads as evidence or reference, by O path
INPUT_FILES = tuple(sorted({*S.DEV_CARDS.values(),
                            *(f"{c}/{f}" for c in CONTROL_CELLS.values() for f in ("cell.json", "host/receipt.json")),
                            "v6/declarations/step-B/anchors.json", "v6/declarations/step-B/manifest.json",
                            "v4/declarations/manifest.json", "v5/declarations/manifest.json",
                            "v6/preh2/draw/draw-result.json", "v6/preh2/api-line1d-preh2-exact.json",
                            "v6.1/confirmation/H1-RUN-LOCK.json", "v6/py.txt",
                            "v6/preh2/admit_preh2.py", "v6/preh2/declare_preh2.py", "v6/preh2/receipt_preh2.py"}))


def _git(repo, *args):
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        raise L.Refused(f"git {args[0]} failed: {p.stderr.strip()[-300:]}")
    return p.stdout


def checkout_commit(checkout):
    """E15: the R0 checkout commit (clean tree), replacing the checkout-source digest."""
    if _git(checkout, "status", "--porcelain").strip():
        raise L.Refused("the R0 checkout is dirty; R0 binds a clean commit")
    return _git(checkout, "rev-parse", "HEAD").strip()


def r4_pin(root=L.O):
    """E17: the v6 r4 recipe_dict_sha256 (PRE2 card r4_binding); FC's r4 must equal it."""
    path, key = R4_PIN_SOURCE
    return dict(name=CM.R4, recipe_dict_sha256=json.loads((Path(root) / path).read_text())[key]["recipe_dict_sha256"],
                source=f"{path} {key}.recipe_dict_sha256")


def scope(repo, base, commit):
    """(E15, v6 i5_scope rule) commit_v7.scope: every path changed R0 commit -> FC commit and those outside
    SCOPE_ALLOWED; FC must descend from the R0 commit. The gates recompute it (E23)."""
    return CM.scope(repo, base, commit)


def r0_inputs(root=L.O):
    """(inputs_sha256, environment): INPUT_FILES shas; the running (pinned, v6/py.txt) interpreter's
    python/torch/numpy/scipy versions. A missing input refuses."""
    miss = [p for p in INPUT_FILES if not (Path(root) / p).is_file()]
    if miss:
        raise L.Refused(f"R0 inputs missing: {miss}")
    return {p: L.sha256_file(Path(root) / p) for p in INPUT_FILES}, L.environment()


_now = time.time
TOKEN_SLACK = 60         # E27: a deadline pre-check leaves this much room (= MARGIN) for the token's own latency


def _post(contact):
    return L.TSA.http_post if contact else None


def _transport(post, contact_tsa):
    """Fix pass 6 item 7: a token step refuses before writing anything when there is no TSA transport."""
    if post is None and not contact_tsa:
        raise L.Refused("no TSA transport (pass --contact-tsa); nothing written")
    return post or _post(contact_tsa)


def _created(path, created, key="created"):
    """E35 (fix pass 8 F): the ``created`` (step C: ``frozen_utc``) of a token step. A receipt already on disk (a
    retry after a TSA failure or a kill) keeps its own value, so the retry writes the same bytes and completes the
    token; an explicit different value is refused. E43 (fix pass 9): no pointer to ``stamp`` here: if the rest of the
    body differs, the step's write_receipt refuses (exists with different bytes, never rewritten); only a file that
    is exactly what this command would write is completed, by the step itself. Otherwise ``created`` or now."""
    p = Path(path)
    if p.is_file():
        try:
            old = json.loads(p.read_text()).get(key)
        except ValueError:
            old = None
        if old is not None:
            if created is not None and created != old:
                raise L.Refused(f"{p.name} exists with {key} {old!r}: re-run without --created (or with the same "
                                "value); a receipt is never rewritten")
            return old
    return created or L.utc()


def r0(*, created=None, out_dir=RULE_DIR, root=L.O, contact_tsa=False, post=None, cafile=L.TSA_CA,
       checkout=L.CHECKOUT):
    created = _created(Path(out_dir) / "RULE-RECEIPT.json", created)
    contract = S.stream_contract(root)
    ins, env = r0_inputs(root)
    doc = CM.build_rule_receipt(inputs_sha256=ins, environment=env, draw_delays=DRAW_DELAYS,
                                tsa_ca_sha256=L.sha256_file(cafile), checkout_commit=checkout_commit(checkout),
                                r4_pin=r4_pin(root), floor_deadline_cap_seconds=FLOOR_DEADLINE_CAP,
                                attest_window_seconds=ATTEST_WINDOW, environment_files=L.environment_files(),
                                stream_contract=contract, exclusions=EXCLUSIONS, admission_controls=ADMISSION,
                                admission_code_sha256={p: L.sha256_file(Path(root) / p) for p in ADMISSION_CODE},
                                spent_laws=sorted(SPENT_LAWS.values()), code_sha256=bound_code(),
                                post_r0_allowlist=POST_R0_ALLOWLIST, created=created,
                                notes=[f"stream source: {S.DEV_CARDS}; pre-H/H = {S.HOLDOUT_BUDGET_SOURCE} (same family)",
                                       f"spent laws: {SPENT_LAWS} (sources {SPENT_SOURCES})"])
    path = Path(out_dir) / "RULE-RECEIPT.json"
    tp = _transport(post, contact_tsa)
    sha = L.write_receipt(path, doc)
    LOG("r0_written", sha256=sha)
    tok = CM.timestamp(path, post=tp, cafile=cafile)
    LOG("r0_token", gen_time_utc=tok["gen_time_utc"])
    return sha, tok


def entry(*, created=None, text, cand_dir=CAND_DIR, contact_tsa=False, post=None, cafile=L.TSA_CA):
    """S3 subset (E18): ENTRY-STOP-RULE.json + token, before arm 1. FC binds its sha; its token must precede FC's."""
    path = Path(cand_dir) / "ENTRY-STOP-RULE.json"
    created = _created(path, created)
    doc = CM.build_entry_rule(text=text, created=created)
    tp = _transport(post, contact_tsa)
    sha = L.write_receipt(path, doc)
    LOG("entry_rule_written", sha256=sha)
    return sha, CM.timestamp(path, post=tp, cafile=cafile)


def fc(*, created=None, rule_receipt, cand_dir=CAND_DIR, out_dir=COMMIT_DIR, repo=L.CHECKOUT, resolver=RV.resolve,
       contact_tsa=False, post=None, cafile=L.TSA_CA):
    """FC from v7/candidates: every ARMS commit must be the one FC commit, descending from R0's checkout commit (scope
    recorded); recipe_dict_sha256 by the census rule at that commit (fresh process); RECIPE.json must equal the
    resolved dict; r4 resolved the same way and equal to R0's r4 pin; the entry/stop rule is the stamped receipt."""
    created = _created(Path(out_dir) / "FIELD-COMMIT.json", created)
    r0doc, r0_sha = L.read_receipt(rule_receipt, CM.SCHEMA_R0)
    CM.token_time(rule_receipt, cafile=cafile, schema=CM.SCHEMA_R0)          # R0 must be timestamped first
    ent = Path(cand_dir) / "ENTRY-STOP-RULE.json"
    edoc, esha = L.read_receipt(ent, CM.SCHEMA_ENTRY)
    CM.token_time(ent, cafile=cafile, schema=CM.SCHEMA_ENTRY)                # stamped before arm 1 (and before FC)
    field = json.loads((Path(cand_dir) / "FIELD.json").read_text())
    arms = {n: json.loads((Path(cand_dir) / n / "ARMS.json").read_text()) for n in field["preference_order"]}
    commits = {a["commit"] for a in arms.values()}
    if len(commits) != 1:
        raise L.Refused(f"candidates are on different commits {sorted(commits)}; FC binds one checkout commit")
    commit = commits.pop()
    sc = scope(repo, r0doc["checkout_commit"], commit)
    r4 = field["calibration_reference"]["name"]
    res = resolver(repo, commit, [*field["preference_order"], r4])
    cands = []
    for name in field["preference_order"]:
        d, a, got = Path(cand_dir) / name, arms[name], res["recipes"][name]
        if L.json_sha256(json.loads((d / "RECIPE.json").read_text())) != got["recipe_dict_sha256"]:
            raise L.Refused(f"{name}: RECIPE.json is not get_recipe({name!r}).to_dict() at {commit[:12]}")
        cands.append(dict(name=name, recipe_dict_sha256=got["recipe_dict_sha256"],
                          recipe_core_sha256=got["recipe_core_sha256"], parent=a["parent"], delta=a["delta"],
                          commit=commit, arms=a["arms"], predictions_sha256=L.sha256_file(d / "PREDICTIONS.json")))
    cal = dict(name=r4, recipe_dict_sha256=res["recipes"][r4]["recipe_dict_sha256"],
               recipe_core_sha256=res["recipes"][r4]["recipe_core_sha256"])
    if cal["recipe_dict_sha256"] != r0doc["r4_pin"]["recipe_dict_sha256"]:
        raise L.Refused("r4 does not resolve to R0's r4 pin (v6 r4 recipe_dict_sha256)")
    rule = dict(text=edoc["text"], sha256=edoc["sha256"], frozen_before_arm1=True, receipt_sha256=esha)
    doc = CM.build_field_commit(rule_receipt_sha256=r0_sha, checkout=dict(res["git"], repo=L.rel(repo)),
                                candidates=cands, calibration_reference=cal, entry_stop_rule=rule,
                                floor_deadline_unix=field.get("floor_deadline_unix"), scope=sc,
                                arm_counts=field["arm_counts"], created=created)
    path = Path(out_dir) / "FIELD-COMMIT.json"
    tp = _transport(post, contact_tsa)
    pre, post_check = _fc_checks(r0doc, doc, path, cafile)
    if not _has_token(path, cafile):
        pre()
    sha = L.write_receipt(path, doc)
    LOG("fc_written", sha256=sha, field=doc["preference_order"])
    tok = CM.timestamp(path, post=tp, cafile=cafile)
    post_check(CM.token_time(path, cafile=cafile))
    return sha, tok


def _has_token(path, cafile):
    """E28 D: True if ``path`` already has a ``.tsr`` that verifies over its bytes (a resumed step: the irreversible
    token exists, so the pre-token deadline checks no longer apply; only the post-token checks do). A Transient
    (openssl could not run) propagates."""
    p = Path(path)
    tsr = CM.tsr_path(p)
    if not p.is_file() or not tsr.is_file():
        return False
    try:
        CM.tsa_check(tsr, L.sha256_file(p), cafile=cafile)
        return True
    except L.Transient:
        raise
    except L.Refused:
        return False


def _blocked(path, reason, msg):
    LOG("blocked", receipt=Path(path).name, reason=reason)
    raise CM.Blocked(msg)


def _fc_checks(r0doc, doc, path, cafile):
    """(pre, post) deadline checks of FC (E27): pre = floor deadline within (now, now + cap - slack]; post = E19
    genTime < floor deadline <= genTime + cap (BLOCKED, logged)."""
    cap = (r0doc.get("draw") or {}).get("floor_deadline_cap_seconds")

    def pre():
        _precheck(doc["floor_deadline_unix"], _now(), (cap or 0) - TOKEN_SLACK, "FC floor deadline")

    def post(t):
        _deadline_after_token(path, doc["floor_deadline_unix"], r0doc, "FC floor deadline", cafile)
    return pre, post


def _floor_checks(fcdoc, sel_deadline, t1, cap, path):
    """(pre, post) of the floor commit: pre = selection deadline after now and the FC floor deadline >= slack away;
    post = t(R*1) < selection deadline <= t(R*1) + cap, token < selection deadline, token <= FC floor deadline."""
    def pre():
        now = _now()
        _precheck(sel_deadline, now, 10 ** 12, "selection deadline (vs now)")
        if not now + TOKEN_SLACK <= fcdoc["floor_deadline_unix"]:
            raise L.Refused(f"the FC floor deadline {fcdoc['floor_deadline_unix']} is less than {TOKEN_SLACK} s away: "
                            "the floor commit token would be late (checked before the token; nothing written)")

    def post(t):
        try:
            CM._deadline(t1, sel_deadline, cap, "floor-commit selection deadline (anchored on t(R*1))")
        except CM.Blocked as e:
            _blocked(path, str(e), str(e))
        if not t < sel_deadline:
            _blocked(path, "floor commit token not before its selection deadline",
                     f"floor commit token {t} is not before its selection deadline {sel_deadline}: BLOCKED")
        if not t <= fcdoc["floor_deadline_unix"]:
            _blocked(path, "floor commit token after the FC floor deadline",
                     f"floor commit token {t} is later than the FC floor deadline {fcdoc['floor_deadline_unix']}: "
                     "BLOCKED")
    return pre, post


def _selection_checks(fldoc, path):
    """(pre, post) of the selection receipt: pre = the floor commit's selection deadline >= slack away; post = token
    <= selection deadline (BLOCKED, logged)."""
    dl = fldoc["selection_deadline_unix"]

    def pre():
        if not _now() + TOKEN_SLACK <= dl:
            raise L.Refused(f"the selection deadline {dl} is less than {TOKEN_SLACK} s away: the selection receipt "
                            "token would be late (checked before the token; nothing written)")

    def post(t):
        if not t <= dl:
            _blocked(path, "selection receipt token after the selection deadline",
                     f"selection receipt token {t} is later than the selection deadline {dl}: BLOCKED")
    return pre, post


def _prep(r0doc, kind):
    """E40: R0 run_prep_slack_seconds + run_lead_seconds[kind]: a run deadline must lie beyond t(R*) + this."""
    d = r0doc.get("draw") or {}
    try:
        return int(d["run_prep_slack_seconds"]) + int(d["run_lead_seconds"][kind])
    except (KeyError, TypeError, ValueError):
        raise L.Refused("R0 declares no run_prep_slack_seconds / run_lead_seconds (E34, E40)") from None


def _precheck(deadline, base, span, what):
    """E27 (fix pass 6 item 7): before the irreversible token, base < deadline <= base + span (plain refusal: nothing
    written yet, fix the deadline and retry)."""
    if type(deadline) is not int or not base < deadline <= base + span:
        raise L.Refused(f"{what} {deadline} is not within ({int(base)}, {int(base + span)}] (checked before the "
                        "token; nothing written)")


def _deadline_after_token(path, deadline, r0doc, what, cafile):
    """E19: a declared deadline is validated right after its receipt's token (genTime < deadline <= genTime + cap),
    not only at the draw; a failure is reported as BLOCKED at once (the stamped receipt cannot be re-issued)."""
    t = CM.token_time(path, cafile=cafile)
    try:
        CM._deadline(t, deadline, (r0doc.get("draw") or {}).get("floor_deadline_cap_seconds"), what)
    except CM.Blocked as e:
        LOG("blocked", receipt=Path(path).name, reason=str(e))
        raise
    return t


def floor_commit(*, created=None, selection_deadline_unix, v7=L.V7, contact_tsa=False, post=None, cafile=L.TSA_CA):
    """Bound driver (fix pass 5 item 4): FLOOR-COMMIT from selection/floor-records.json (survivors/dropped recomputed
    by commit_v7.floor_outcome), declaring ``selection_deadline_unix`` (after t(R*1)); token; then checks the token
    is within the FC floor deadline and the selection deadline within (token, token + cap]. Nothing hand-written."""
    if type(selection_deadline_unix) is not int:
        raise L.Refused("floor-commit needs --selection-deadline-unix (int)")
    v7 = Path(v7)
    r0doc, _ = L.read_receipt(v7 / "rule" / "RULE-RECEIPT.json", CM.SCHEMA_R0)
    fcp = v7 / "commit" / "FIELD-COMMIT.json"
    fcdoc, fc_sha = L.read_receipt(fcp, CM.SCHEMA_FC)
    recp = v7 / "selection" / "floor-records.json"
    rec, _ = L.read_receipt(recp)
    s, d = CM.floor_outcome(fcdoc, rec)
    r1, *_ = CM.r_star_for("preH", r0=v7 / "rule" / "RULE-RECEIPT.json", fc=fcp, cafile=cafile)
    t1 = L.B.round_time(r1)
    cap = (r0doc.get("draw") or {}).get("floor_deadline_cap_seconds") or 0
    _precheck(selection_deadline_unix, t1 + _prep(r0doc, "preH"), cap - _prep(r0doc, "preH"),
              "selection deadline (anchored on t(R*1) + run prep slack + pre-H run lead, E40)")
    path = v7 / "commit" / "FLOOR-COMMIT.json"
    created = _created(path, created)
    pre, post_check = _floor_checks(fcdoc, selection_deadline_unix, t1, cap, path)
    if not _has_token(path, cafile):
        pre()
    doc = CM.build_floor_commit(fc_doc=fcdoc, field_commit_sha256=fc_sha, floor_records=recp, survivors=s, dropped=d,
                                created=created, selection_deadline_unix=selection_deadline_unix)
    tp = _transport(post, contact_tsa)
    sha = L.write_receipt(path, doc)
    LOG("floor_commit_written", sha256=sha, survivors=s)
    CM.timestamp(path, post=tp, cafile=cafile)
    t = CM.token_time(path, cafile=cafile)
    post_check(t)
    return sha, t


def selection_receipt(*, created=None, h_run_deadline_unix, v7=L.V7, contact_tsa=False, post=None, cafile=L.TSA_CA):
    """Bound driver (item 4): SELECTION-RECEIPT from selection/records.json (selection recomputed by
    commit_v7.build_selection_receipt), binding the floor commit and the accepted pre-H law, declaring
    ``h_run_deadline_unix`` (after t(R*2)); token; then checks the token is within the floor commit's selection
    deadline."""
    if type(h_run_deadline_unix) is not int:
        raise L.Refused("selection-receipt needs --h-run-deadline-unix (int)")
    v7 = Path(v7)
    fcdoc, fc_sha = L.read_receipt(v7 / "commit" / "FIELD-COMMIT.json", CM.SCHEMA_FC)
    flp = v7 / "commit" / "FLOOR-COMMIT.json"
    fldoc, fl_sha = L.read_receipt(flp, CM.SCHEMA_FLOOR)
    draw, _ = L.read_receipt(v7 / "holdout" / "preH" / "draw" / "draw-result.json")
    if draw.get("status") != "ACCEPTED":
        raise L.Refused(f"pre-H draw {draw.get('status')}: no selection receipt")
    r0doc, _ = L.read_receipt(v7 / "rule" / "RULE-RECEIPT.json", CM.SCHEMA_R0)
    r2, *_ = CM.r_star_for("H", r0=v7 / "rule" / "RULE-RECEIPT.json", fc=v7 / "commit" / "FIELD-COMMIT.json",
                           floor=flp, cafile=cafile)
    cap = (r0doc.get("draw") or {}).get("floor_deadline_cap_seconds") or 0
    _precheck(h_run_deadline_unix, L.B.round_time(r2) + _prep(r0doc, "H"), cap - _prep(r0doc, "H"),
              "H run deadline (anchored on t(R*2) + run prep slack + H run lead, E40)")   # item 6
    path = v7 / "selection" / "SELECTION-RECEIPT.json"
    created = _created(path, created)
    pre, post_check = _selection_checks(fldoc, path)
    if not _has_token(path, cafile):
        pre()
    doc = CM.build_selection_receipt(          # refuses unless the recomputed status is SELECTED_PRE_H / PREH_FAIL
        fc_doc=fcdoc, field_commit_sha256=fc_sha, floor_commit_sha256=fl_sha,
        preh_law_sha256=draw["result"]["law_sha256"], records=v7 / "selection" / "records.json", created=created,
        h_run_deadline_unix=h_run_deadline_unix)
    tp = _transport(post, contact_tsa)
    sha = L.write_receipt(path, doc)
    LOG("selection_receipt_written", sha256=sha)
    CM.timestamp(path, post=tp, cafile=cafile)
    t = CM.token_time(path, cafile=cafile)
    post_check(t)
    return sha, t


def _owner_target(p):
    """(v7, name) if ``p`` is an owner decision file (published or staged), else None."""
    if p.parent.name == "decisions" and p.parent.parent.name == "owner":
        return p.parent.parent.parent, p.name
    if p.parent.parent.name == ".staging" and p.parent.parent.parent.name == "decisions":
        return p.parent.parent.parent.parent.parent, p.name
    return None


def stamp(*, receipt, contact_tsa=False, post=None, cafile=L.TSA_CA):
    """(Re)stamp an already-written receipt or owner file (fix pass 6 item 7; E28 D). Dispatches on what it is: an
    owner decision file resumes owner_decision (stage, token, publish); a receipt is dispatched on its schema and
    runs the same pre-token deadline check as its original step (only when no verifying token exists yet) and the
    same post-token checks (lateness is logged and raised as BLOCKED, never silent). An existing .tsr that verifies is
    bound without network; otherwise a token is requested (needs --contact-tsa). Returns the token record."""
    p = Path(receipt)
    if not p.is_file():
        raise L.Refused(f"{p} missing")
    tp = post or _post(contact_tsa)
    own = _owner_target(p)
    if own:
        v7, name = own
        q, sha, t = owner_decision(name=name, text=p.read_text(), v7=v7, post=tp, cafile=cafile, _resume=True)
        LOG("stamped", receipt=name, owner_file=True, gen_time_unix=t)
        return dict(gen_time_unix=t, sha256=sha, path=str(q))
    try:
        schema = json.loads(p.read_text()).get("schema")
    except (ValueError, AttributeError):
        raise L.Refused(f"{p.name} is neither a JSON receipt nor an owner decision file") from None
    v7 = p.parent.parent
    pre = post_check = None
    if schema == CM.SCHEMA_FC:
        r0doc, _ = L.read_receipt(v7 / "rule" / "RULE-RECEIPT.json", CM.SCHEMA_R0)
        pre, post_check = _fc_checks(r0doc, json.loads(p.read_text()), p, cafile)
    elif schema == CM.SCHEMA_FLOOR:
        r0p, fcp = v7 / "rule" / "RULE-RECEIPT.json", v7 / "commit" / "FIELD-COMMIT.json"
        r0doc, _ = L.read_receipt(r0p, CM.SCHEMA_R0)
        fcdoc, _ = L.read_receipt(fcp, CM.SCHEMA_FC)
        r1, *_ = CM.r_star_for("preH", r0=r0p, fc=fcp, cafile=cafile)
        cap = (r0doc.get("draw") or {}).get("floor_deadline_cap_seconds") or 0
        pre, post_check = _floor_checks(fcdoc, json.loads(p.read_text())["selection_deadline_unix"],
                                        L.B.round_time(r1), cap, p)
    elif schema == CM.SCHEMA_SEL:
        fldoc, _ = L.read_receipt(v7 / "commit" / "FLOOR-COMMIT.json", CM.SCHEMA_FLOOR)
        pre, post_check = _selection_checks(fldoc, p)
    if pre and not _has_token(p, cafile):
        pre()
    tok = CM.timestamp(p, post=tp, cafile=cafile)
    if post_check:
        post_check(CM.token_time(p, cafile=cafile))
    LOG("stamped", receipt=p.name, schema=schema, recovered=bool(tok.get("recovered")),
        gen_time_unix=tok["gen_time_unix"])
    return tok


def recipe_json(*, name, cand_dir=CAND_DIR, repo=L.CHECKOUT, resolver=RV.resolve):
    """Item 11: v7/candidates/<name>/RECIPE.json = get_recipe(name).to_dict() resolved in a fresh process at the
    checkout HEAD (the census rule FC re-checks); never overwrites a different file."""
    commit = checkout_commit(repo)
    res = resolver(repo, commit, [name])
    d = res["recipes"][name].get("resolved")
    if d is None or L.json_sha256(d) != res["recipes"][name]["recipe_dict_sha256"]:
        raise L.Refused(f"{name}: the resolver returned no recipe dict matching its recipe_dict_sha256")
    p = Path(cand_dir) / name / "RECIPE.json"
    text = json.dumps(d, indent=1, sort_keys=True) + "\n"
    if p.exists() and json.loads(p.read_text()) != d:
        raise L.Refused(f"{p} exists with a different recipe (never overwritten)")
    if not p.exists():
        L.write_once(p, text)                 # E28: atomic exclusive create; an equal existing dict is kept
    LOG("recipe_json_written", name=name, recipe_dict_sha256=res["recipes"][name]["recipe_dict_sha256"])
    return p, res["recipes"][name]["recipe_dict_sha256"]


ANCHOR_FILES = {"FIELD-COMMIT": "commit/FIELD-COMMIT.json", "FLOOR-COMMIT": "commit/FLOOR-COMMIT.json",
                "SELECTION-RECEIPT": "selection/SELECTION-RECEIPT.json"}


def owner_decision(*, name, text=None, attest=None, v7=L.V7, contact_tsa=False, post=None, cafile=L.TSA_CA,
                   _resume=False):
    """Bound driver (item 4): a new owner decision file ``v7/owner/decisions/<name>`` (never overwritten) with its
    ``.sha256`` sidecar and an RFC 3161 token (sidecar binds file and .tsr). ``attest`` = an anchor name writes the
    text ``ATTEST <NAME> <sha256 of that receipt>``. Returns (path, sha, genTime).

    E28 (atomic, resumable): the file, its sidecar and its token are built in ``decisions/.staging/<name>/`` (a dot
    dir: never scanned) and published only after the token verifies, in the order .tsr, .sha256, file (exclusive
    create; the file last, so a published file is always complete); then the staging dir is removed. Re-running with
    the same text (or ``stamp --receipt`` on the staged/published file) completes any missing step; different text
    is refused."""
    v7 = Path(v7)
    if attest:
        if attest not in ANCHOR_FILES:
            raise L.Refused(f"unknown anchor {attest!r}; one of {sorted(ANCHOR_FILES)}")
        text = f"ATTEST {attest} {L.read_receipt(v7 / ANCHOR_FILES[attest])[1]}\n"
    if not text or not name or "/" in name or Path(name).suffix in (".sha256", ".tsr"):
        raise L.Refused("owner-file needs --name (a file name) and --text/--text-file or --attest")
    p = v7 / "owner" / "decisions" / name
    data = text.encode()
    sha = L.sha256_bytes(data)
    stage = p.parent / ".staging" / name
    sq = stage / name
    if p.exists():
        if p.read_bytes() != data:
            raise L.Refused(f"{p.name} exists (an owner decision file is never rewritten)")
        leftover = stage.exists() or any(stage.parent.glob(f".done-{name}-*"))   # E32: published last = complete;
        L.discard_dir(stage)                               # a staging leftover is dead (kill while removing it)
        if not leftover and not _resume:
            raise L.Refused(f"{p.name} exists (an owner decision file is never rewritten)")
        t = CM.owner_file(p, sha, (), cafile=cafile)["gen_time_unix"]
        return p, sha, t
    elif not sq.exists() and (p.with_suffix(".sha256").exists() or p.with_suffix(".tsr").exists()):
        raise L.Refused(f"{p.name}: a sidecar or token exists without a staged file (never rewritten)")
    tp = post or _post(contact_tsa)
    if tp is None and not (sq.exists() and CM.tsr_path(sq).exists()) and not p.exists():
        raise L.Refused("no TSA transport (pass --contact-tsa)")
    stage.mkdir(parents=True, exist_ok=True)
    try:
        L.write_once(sq, data)
    except L.Refused:
        raise L.Refused(f"{name}: a different text is staged (never rewritten)") from None
    L._sidecar_add(sq, sha)
    CM.stamp_file(sq, sha, post=tp, cafile=cafile)         # resumable; published only once it verifies
    CM.owner_file(sq, sha, (), cafile=cafile)
    for src in (CM.tsr_path(sq), L.sidecar(sq), sq):       # publish: token, sidecar, file last
        try:
            L.write_once(p.parent / src.name, src.read_bytes())
        except L.Refused:
            raise L.Refused(f"{src.name} exists with different bytes (an owner decision file is never "
                            "rewritten)") from None
    L.discard_dir(stage)                                   # E32: one rename, then delete
    t = CM.owner_file(p, sha, (), cafile=cafile)["gen_time_unix"]
    LOG("owner_file_written", name=p.name, sha256=sha, gen_time_unix=t)
    return p, sha, t


def step_b(*, rule_receipt, out_dir=DECL_DIR, root=L.O, samplers=None, checkout=L.CHECKOUT, controls=None):
    """Fixed-budget references for the six spent identities + COMPLETE-run control. Line1d hosts (PX, PRE1, PRE2) are
    regenerated by line1d_v7 in a fresh child; ``samplers`` {identity: sample(n, rng, step)} replaces that with an
    in-process synthetic host (itests only). Each reference
    takes update_budget, batch_size and seed from the R0 stream contract (== the card) and the initial-model digests
    of the archived COMPLETE r4 control cell (source recorded); no digests -> BLOCKED."""
    r0doc, r0_sha = L.read_receipt(rule_receipt, CM.SCHEMA_R0)
    samplers = samplers or {}
    if controls is None:
        controls = {i: S.cell_facts(Path(root) / p) for i, p in CONTROL_CELLS.items()}
    refs, problems = {}, {}
    for ident in S.FLOOR:
        card = json.loads((Path(root) / S.DEV_CARDS[ident]).read_text())
        case = S.card_case(card)
        c = r0doc["stream_contract"][ident]
        if (c["update_budget"], c["batch_size"], c["seed"]) != (S.budget_from_card(card), case["batch_size"],
                                                                 case.get("protocol_seed", 0)):
            raise L.Refused(f"{ident}: R0 stream contract {c} != card")
        try:
            kw = dict(batch_size=c["batch_size"], seed=c["seed"], checkout=checkout)
            if S.SOURCES[ident]["kind"] == "api_vectors":
                ref = S.reference(ident, c["update_budget"], case=S.api_vectors_case(card["host"]["master_case"],
                                                                                     checkout), **kw)
            elif ident in samplers:          # synthetic hosts (itests)
                ref = S.reference(ident, c["update_budget"], sampler=samplers[ident], **kw)
            else:
                ref = S.reference(ident, c["update_budget"], line1d=S.SOURCES[ident]["line1d"], **kw)
        except L.Refused as e:
            problems[ident] = str(e)
            continue
        init = (controls.get(ident) or {}).get("initial_models")
        if init is not None:
            ref.update(initial_models=init, initial_models_source=CONTROL_CELLS.get(ident, "control"))
        refs[ident] = ref
    ctl = S.step_b_control(refs, controls)
    blocked = {i: v for i, v in ctl.items() if v["label"] != S.OK}
    doc = dict(schema=REFS_SCHEMA, rule_receipt_sha256=r0_sha, stream_references=refs,
               control=dict(sources=CONTROL_CELLS, results=ctl), unwired=problems,
               status="BLOCKED" if (blocked or problems) else "OK",
               rule="regenerated at the full update_budget from the host's own stream; never harvested; "
                    "initial-model digests from the archived COMPLETE r4 control; stream_v61.check not called")
    sha = L.write_receipt(Path(out_dir) / "stream-refs.json", doc)
    LOG("step_b", status=doc["status"], sha256=sha, blocked=sorted(blocked), unwired=sorted(problems))
    return doc


def step_c(*, rule_receipt, field_commit, stream_refs, created=None, cand_dir=CAND_DIR, out_dir=DECL_DIR,
           ledgers_dir=L.LOGS, root=L.O, repo=L.CHECKOUT, resolver=RV.resolve, code_fn=None):
    """Freeze: refuses if any v7 law ledger exists, step B is BLOCKED, any bound file changed since R0 (except R0's
    post-R0 allowlist), RECIPE.json/PREDICTIONS.json changed, or the census at the FC commit moved. Batch consumption
    per (recipe incl. r4, identity) on the resolved recipe; any problem -> BLOCKED."""
    if any(Path(ledgers_dir).glob("law-*.jsonl")):
        raise L.Refused("a v7 law ledger exists; step C must precede every observation")
    r0doc, r0_sha = L.read_receipt(rule_receipt, CM.SCHEMA_R0)
    fcdoc, fc_sha = L.read_receipt(field_commit, CM.SCHEMA_FC)
    refs, refs_sha = L.read_receipt(stream_refs, REFS_SCHEMA)
    if refs["status"] != "OK" or refs["rule_receipt_sha256"] != r0_sha:
        raise L.Refused("stream references BLOCKED at step B (or not bound to this R0)")
    code = (code_fn or bound_code)()
    changed = L.code_changes(r0doc["code_sha256"], code, allow=r0doc.get("post_r0_allowlist", ()))
    if changed:
        raise L.Refused(f"bound code changed since R0 outside the post-R0 allowlist: {changed}")
    for c in fcdoc["candidates"]:
        d = Path(cand_dir) / c["name"]
        if L.json_sha256(json.loads((d / "RECIPE.json").read_text())) != c["recipe_dict_sha256"]:
            raise L.Refused(f"{c['name']}: RECIPE.json is not the committed recipe_dict_sha256")
        if L.sha256_file(d / "PREDICTIONS.json") != c["predictions_sha256"]:
            raise L.Refused(f"{c['name']}: PREDICTIONS.json is not the committed predictions_sha256")
    r4 = fcdoc["calibration_reference"]["name"]
    res = resolver(repo, fcdoc["checkout"]["commit"], [*fcdoc["preference_order"], r4])
    bad = RV.census_problems(fcdoc, res)
    if bad:
        raise L.Refused(f"census: {bad}")
    cases = {i: S.card_case(json.loads((Path(root) / S.DEV_CARDS[i]).read_text())) for i in S.FLOOR}
    cases["preH"] = cases["H"] = cases[S.HOLDOUT_BUDGET_SOURCE]
    deltas = {c["name"]: c["delta"] for c in fcdoc["candidates"]}
    r4d = res["recipes"][r4]["resolved"]
    consumption = {n: S.consumption_problems(res["recipes"][n]["resolved"], r4d, deltas.get(n), cases,
                                             r0doc["stream_contract"]) for n in [*fcdoc["preference_order"], r4]}
    blocked = sorted(n for n, v in consumption.items() if any(v.values()))
    created = _created(Path(out_dir) / "manifest.json", created, key="frozen_utc")
    doc = dict(schema=MANIFEST_SCHEMA, step="C", frozen_utc=created, rule_receipt_sha256=r0_sha,
               field_commit_sha256=fc_sha, stream_refs_sha256=refs_sha, bound_code=code,
               census=dict(rule=res["rule"], git=res["git"],
                           recipes={n: v["recipe_dict_sha256"] for n, v in res["recipes"].items()}),
               batch_consumption=consumption, blocked=blocked, status="BLOCKED" if blocked else "OK")
    sha = L.write_receipt(Path(out_dir) / "manifest.json", doc)
    LOG("step_c", status=doc["status"], sha256=sha, blocked=blocked)
    return doc


def main(argv=None):   # pragma: no cover  (each step needs its own owner approval; phase A runs none)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=("r0", "entry", "fc", "step-b", "step-c", "floor-commit", "selection-receipt",
                                     "owner-file", "stamp", "recipe-json"))
    ap.add_argument("--receipt", help="stamp: the receipt to (re)stamp")
    ap.add_argument("--recipe", help="recipe-json: the recipe name (also the candidate dir name)")
    ap.add_argument("--entry-rule-file", help="entry step: text file holding the entry/stop rule")
    ap.add_argument("--created", default=None, help="UTC string recorded in the document (default: now; a retry "
                                                       "reuses the value of the receipt already on disk, E35)")
    ap.add_argument("--selection-deadline-unix", type=int, help="floor-commit: deadline for the selection receipt")
    ap.add_argument("--h-run-deadline-unix", type=int, help="selection-receipt: deadline for the H run/decision")
    ap.add_argument("--name", help="owner-file: file name under v7/owner/decisions/")
    ap.add_argument("--text", help="owner-file: decision text")
    ap.add_argument("--text-file", help="owner-file: file holding the decision text")
    ap.add_argument("--attest", help="owner-file: anchor name (FIELD-COMMIT|FLOOR-COMMIT|SELECTION-RECEIPT)")
    ap.add_argument("--contact-tsa", action="store_true", help="request an RFC 3161 token (network)")
    a = ap.parse_args(argv)
    r0p, fcp, refp = RULE_DIR / "RULE-RECEIPT.json", COMMIT_DIR / "FIELD-COMMIT.json", DECL_DIR / "stream-refs.json"
    try:
        if a.step == "r0":
            print(json.dumps(r0(created=a.created, contact_tsa=a.contact_tsa)))
        elif a.step == "entry":
            if not a.entry_rule_file:
                raise L.Refused("entry needs --entry-rule-file")
            print(json.dumps(entry(created=a.created, text=Path(a.entry_rule_file).read_text(),
                                   contact_tsa=a.contact_tsa)))
        elif a.step == "fc":
            print(json.dumps(fc(created=a.created, rule_receipt=r0p, contact_tsa=a.contact_tsa)))
        elif a.step == "floor-commit":
            print(json.dumps(floor_commit(created=a.created, selection_deadline_unix=a.selection_deadline_unix,
                                          contact_tsa=a.contact_tsa)))
        elif a.step == "selection-receipt":
            print(json.dumps(selection_receipt(created=a.created, h_run_deadline_unix=a.h_run_deadline_unix,
                                               contact_tsa=a.contact_tsa)))
        elif a.step == "owner-file":
            text = Path(a.text_file).read_text() if a.text_file else a.text
            p, sha, t = owner_decision(name=a.name, text=text, attest=a.attest, contact_tsa=a.contact_tsa)
            print(json.dumps(dict(path=L.rel(p), sha256=sha, gen_time_unix=t)))
        elif a.step == "stamp":
            print(json.dumps(stamp(receipt=a.receipt, contact_tsa=a.contact_tsa)))
        elif a.step == "recipe-json":
            p, sha = recipe_json(name=a.recipe)
            print(json.dumps(dict(path=L.rel(p), recipe_dict_sha256=sha)))
        elif a.step == "step-b":
            return 0 if step_b(rule_receipt=r0p)["status"] == "OK" else 2
        else:
            return 0 if step_c(rule_receipt=r0p, field_commit=fcp, stream_refs=refp,
                               created=a.created)["status"] == "OK" else 2
    except L.Refused as e:
        LOG("refused", step=a.step, reason=str(e))
        print(f"REFUSED: {e}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
