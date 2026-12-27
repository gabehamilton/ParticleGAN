"""Synthetic worlds for the v7 itests: a local RFC 3161 TSA (openssl, throwaway CA; the v6 tests/synhelp.py pattern),
a fake beacon, a fake draw, synthetic candidate files and scored cells. Nothing here contacts a network service."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import v7_layout as L
import commit_v7 as CM
import draw_v7 as D
import recipe_v7 as RV
import score_cells_v7 as SC
import stream_v7 as S

TSA = L.TSA
CA_CNF = """[req]
distinguished_name=dn
[dn]
[v3_ca]
basicConstraints=critical,CA:true
keyUsage=critical,keyCertSign,cRLSign
subjectKeyIdentifier=hash
[v3_tsa]
basicConstraints=critical,CA:false
extendedKeyUsage=critical,timeStamping
keyUsage=critical,digitalSignature
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid
[tsa_config]
serial=./serial
signer_digest=sha256
default_policy=1.2.3.4.1
digests=sha256
accuracy=secs:1
ordering=no
tsa_name=no
ess_cert_id_chain=no
ess_cert_id_alg=sha256
"""


class LocalTSA:
    """Throwaway CA + TSA certificate; ``post(url, query)`` answers like an RFC 3161 server (no network)."""

    def __init__(self, d):
        self.d = Path(d)
        (self.d / "ca.cnf").write_text(CA_CNF)
        (self.d / "serial").write_text("01\n")

        def run(*a):
            subprocess.run([TSA.OPENSSL, *a], cwd=self.d, check=True, capture_output=True)
        run("ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", "ca.key")
        run("req", "-x509", "-new", "-key", "ca.key", "-subj", "/CN=v7 test CA", "-days", "30", "-config", "ca.cnf",
            "-extensions", "v3_ca", "-out", "ca.crt")
        run("ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", "tsa.key")
        run("req", "-new", "-key", "tsa.key", "-subj", "/CN=v7 test TSA", "-config", "ca.cnf", "-out", "tsa.csr")
        run("x509", "-req", "-in", "tsa.csr", "-CA", "ca.crt", "-CAkey", "ca.key", "-CAcreateserial", "-days", "30",
            "-extfile", "ca.cnf", "-extensions", "v3_tsa", "-out", "tsa.crt")
        self.cafile = str(self.d / "ca.crt")
        self.posts = 0

    def post(self, url, query):
        self.posts += 1
        q, r = self.d / f"q{self.posts}.tsq", self.d / f"r{self.posts}.tsr"
        q.write_bytes(query)
        subprocess.run([TSA.OPENSSL, "ts", "-reply", "-queryfile", q.name, "-signer", "tsa.crt", "-inkey", "tsa.key",
                        "-config", "ca.cnf", "-section", "tsa_config", "-out", r.name], cwd=self.d, check=True,
                       capture_output=True)
        return r.read_bytes()

    def failing(self, url, query):
        raise TSA.TSAError("TSA request failed: connection refused (test)")


def stamp(path, tsa):
    """Token over a receipt; waits so consecutive tokens have strictly later genTimes (1 s TSA accuracy)."""
    time.sleep(1.05)
    return CM.timestamp(path, post=tsa.post, cafile=tsa.cafile, url="http://127.0.0.1/v7-test-tsa")


def h(s):
    return hashlib.sha256(s.encode()).hexdigest()


def recipe_of(name):
    """Synthetic resolved recipe dict (host-owned keys included, as get_recipe(name).to_dict() would give)."""
    return dict(name=name, batch_size=2048, num_particles=20000, total_steps=7000, z_dim=2,
                lr=0.02 if name != CM.R4 else 0.01, betas=[0.0, 0.999])


def core(name):
    return RV.core_sha256(recipe_of(name))


R4_SHA = L.json_sha256(recipe_of(CM.R4))
STOP_RULE = "first 2 recipes meeting the entry rule in arm order; stop at 12 arms"
CONTRACT = {i: dict(update_budget=1200, batch_size=128, seed=0) for i in ("api-ring8-acquire-exact", "preH", "H")}
CHECKOUT = dict(commit="0" * 40, tree="t" * 40, committer_unix=0, author_unix=0, note="recorded, not trusted")


# Synthetic PRE2 draw result (R0 binds its sha under inputs_sha256[D.PRE2_KEY]); fake_law_refs reads its "refs".
PRE2_TEXT = json.dumps(dict(status="ACCEPTED", result=dict(status="ACCEPTED", law_sha256=h("pre2-law"),
                                                           refs=[[0.0], [1.0]])), sort_keys=True)
PRE2_SHA = hashlib.sha256(PRE2_TEXT.encode()).hexdigest()
ENV = L.environment()                 # inputs_problems compares R0's environment with the running interpreter
DELAYS = {"preH": L.B.DELAY, "H": L.B.DELAY}
CAP = 7 * 86400
SLACK = 100                                 # E40: test worlds declare a short preparation slack
LEAD = {"preH": 300, "H": 300}             # E34: test worlds declare a short run lead (deadlines are now + 1500 / 7200)


def pre2_file(v7):
    """The synthetic PRE2 draw result at its R0 inputs key under the world's inputs root (v7.parent)."""
    p = Path(v7).parent / D.PRE2_KEY
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(PRE2_TEXT)
    return p


def fake_law_refs(res):
    """law_refs_fn stand-in: the result's "refs" (pre2 file) or refs derived from its law sha (drawn laws)."""
    if "refs" in res:
        return tuple(res["refs"])
    return ([int(res["law_sha256"][:4], 16) / 65536.0], [1.0])


def fake_bls(rounds):
    for r in rounds:
        if r.get("signature", "").startswith("00"):
            raise L.B.BeaconError("BLS signature does not verify (test)")


def owner_doc(v7):
    return Path(v7) / "owner" / "OWNER-DECISIONS-v7.md"


def attest_dir(v7):
    return Path(v7) / "owner" / "decisions"


def owner_file(p, text, tsa):
    """A TSA-stamped owner file (.sha256 sidecar binds it and its .tsr); waits so its genTime is strictly later than
    any earlier token. Returns (path, sha)."""
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    sha = L.sha256_file(p)
    L._sidecar_add(p, sha)
    time.sleep(1.05)
    rec = L.TSA.timestamp(sha, p.with_suffix(".tsr"), url="http://127.0.0.1/t", cafile=tsa.cafile, post=tsa.post)
    L._sidecar_add(p, rec["tsr_sha256"], p.with_suffix(".tsr").name)
    return p, sha


def attest(v7, name, path, tsa, text=None):
    """The owner's stamped attestation file ``ATTEST <NAME> <sha256>`` for anchor receipt ``path`` (a new file each
    call: a second call is a re-issue)."""
    d = attest_dir(v7)
    k = len(list(d.glob(f"ATTEST-{name}*.md"))) if d.is_dir() else 0
    return owner_file(d / f"ATTEST-{name}{'-' + str(k) if k else ''}.md",
                      text or f"ATTEST {name} {L.read_receipt(path)[1]}\n", tsa)


def r0_doc(contract=None, **kw):
    args = dict(stream_contract=contract or CONTRACT, exclusions={"preH": ["x"], "H": ["x", "y"]},
                admission_controls=["a"], admission_code_sha256={"v6/lib/preh2_draw.py": h("adm")},
                spent_laws=[h("spent")], code_sha256=L.bound_code(), created="2026-12-19T00:00:00Z",
                inputs_sha256={D.PRE2_KEY: PRE2_SHA}, environment=dict(ENV), draw_delays=dict(DELAYS),
                tsa_ca_sha256=L.sha256_file(L.TSA_CA), checkout_commit="0" * 40,
                r4_pin=dict(name=CM.R4, recipe_dict_sha256=R4_SHA), floor_deadline_cap_seconds=CAP,
                attest_window_seconds=L.B.DELAY, environment_files=L.environment_files(), run_lead_seconds=dict(LEAD),
                run_prep_slack_seconds=SLACK)
    args.update(kw)
    return CM.build_rule_receipt(**args)


def cand(name, commit="0" * 40, **kw):
    d = dict(name=name, recipe_dict_sha256=L.json_sha256(recipe_of(name)), recipe_core_sha256=core(name),
             parent="t4_nash_v3_placement", delta={"lr": 0.02}, commit=commit, predictions_sha256=h("pred-" + name),
             arms=3)
    d.update(kw)
    return d


def fc_doc(r0_sha, names=("candA", "candB"), checkout=None, **kw):
    co = checkout or CHECKOUT
    args = dict(rule_receipt_sha256=r0_sha, checkout=co, candidates=[cand(n, co["commit"]) for n in names],
                calibration_reference=dict(name=CM.R4, recipe_dict_sha256=R4_SHA, recipe_core_sha256=core(CM.R4)),
                entry_stop_rule=dict(text=STOP_RULE, sha256=L.sha256_bytes(STOP_RULE.encode()),
                                     frozen_before_arm1=True, receipt_sha256=h("entry")),
                arm_counts=dict(total=6, discarded=4), created="2026-12-19T00:00:01Z",
                floor_deadline_unix=int(time.time()) + 300,
                scope=dict(base_commit=co["commit"], changed=[], allowed=list(CM.SCOPE_ALLOWED), outside=[]))
    args.update(kw)
    return CM.build_field_commit(**args)


FAKE_PKG = """import json, pathlib
RECIPES = json.loads((pathlib.Path(__file__).parent / "recipes.json").read_text())
class _Recipe:
    def __init__(self, d):
        self.d = d
    def to_dict(self):
        return dict(self.d)
def get_recipe(name, **kw):
    return _Recipe(RECIPES[name])
"""


def git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=v7", "-c", "user.email=v7@test", "-c",
                           "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *a], check=True,
                          capture_output=True, text=True).stdout.strip()


def fake_repo(d, names=("candA", "candB")):
    """A git checkout whose ``particlegan.get_recipe(n).to_dict()`` returns recipe_of(n); returns (repo, HEAD)."""
    d = Path(d)
    (d / "particlegan").mkdir(parents=True)
    (d / "particlegan" / "__init__.py").write_text(FAKE_PKG)
    (d / "particlegan" / "recipes.json").write_text(json.dumps({n: recipe_of(n) for n in (*names, CM.R4)}))
    subprocess.run(["git", "init", "-q", str(d)], check=True, capture_output=True)
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "synthetic recipes")
    return d, git(d, "rev-parse", "HEAD")


def candidate_files(cand_dir, names=("candA", "candB")):
    for n in names:
        write_json(Path(cand_dir) / n / "RECIPE.json", recipe_of(n))
        Path(cand_dir, n, "PREDICTIONS.json").write_text(json.dumps({"R8A": "PASS"}))


def world_r0_fc(v7, tsa, names=("candA", "candB"), r0_kw=None, **fc_kw):
    """tmp v7 tree with a timestamped R0 (CA = the local TSA's, checkout commit = the synthetic HEAD), a stamped
    entry/stop rule, and FC over a real synthetic git checkout (``v7/../repo``) and candidate files whose PREDICTIONS
    shas are bound, attested by a stamped owner file; returns (r0 path, fc path, fc doc)."""
    v7 = Path(v7)
    repo, head = fake_repo(v7.parent / "repo", names)
    candidate_files(v7 / "candidates", names)
    co = RV.checkout_facts(repo, head)
    pre2_file(v7)
    r0 = v7 / "rule" / "RULE-RECEIPT.json"
    r0_sha = L.write_receipt(r0, r0_doc(**dict(dict(tsa_ca_sha256=L.sha256_file(tsa.cafile), checkout_commit=head),
                                             **(r0_kw or {}))))
    stamp(r0, tsa)
    ent = v7 / "candidates" / "ENTRY-STOP-RULE.json"
    e_sha = L.write_receipt(ent, CM.build_entry_rule(text=STOP_RULE, created="x"))
    stamp(ent, tsa)
    fc = v7 / "commit" / "FIELD-COMMIT.json"
    cands = [cand(n, head, predictions_sha256=L.sha256_file(v7 / "candidates" / n / "PREDICTIONS.json"))
             for n in names]
    fc_kw.setdefault("entry_stop_rule", dict(text=STOP_RULE, sha256=L.sha256_bytes(STOP_RULE.encode()),
                                             frozen_before_arm1=True, receipt_sha256=e_sha))
    doc = fc_doc(r0_sha, names, checkout=co, candidates=cands, **fc_kw)
    L.write_receipt(fc, doc)
    stamp(fc, tsa)
    attest(v7, "FIELD-COMMIT", fc, tsa)
    L.write_receipt(v7 / "declarations" / "manifest.json",
                    dict(schema="v7-manifest-v1", status="OK", field_commit_sha256=L.read_receipt(fc)[1],
                         rule_receipt_sha256=r0_sha, bound_code=L.bound_code()))
    return r0, fc, doc


SIG = "11" * 48


def fake_round(r, sig=SIG, prev_sig="22" * 48):
    return dict(round=r, signature=sig, previous_signature=prev_sig,
                randomness=hashlib.sha256(bytes.fromhex(sig)).hexdigest())


def fake_beacon(randomness=None, fail=False, not_yet=False, round_offset=0, sig=SIG):
    """Round document as preh2_beacon.target returns it: randomness = sha256(signature) and the previous round."""
    def target(r):
        if not_yet:
            raise L.B.NotYet("round not published yet (test)")
        if fail:
            raise L.B.BeaconError("relay unreachable (test)")
        d = fake_round(r + round_offset, sig)
        d["previous_round"] = fake_round(r + round_offset - 1, "22" * 48, "33" * 48)
        if randomness:
            d["randomness"] = randomness
        return d
    return target


RANDOMNESS = fake_round(0)["randomness"]


def fake_draw(status="ACCEPTED", law=None):
    def draw(seed, refs, identity=None):
        if status != "ACCEPTED":
            return dict(status=status)
        return dict(status="ACCEPTED", law_sha256=law or hashlib.sha256(seed + b"law").hexdigest(), identity=identity,
                    spec={"synthetic": True})
    return draw


def mirror(cs, ms):
    return ([-c for c in cs], ms)


def draw_fns(**kw):
    """Fake draw_v7.real_draw_fns() for World(draw_fns=...) / run_selection_v7.draw(fns=...)."""
    d = dict(draw_fn=fake_draw(), base_refs_fn=lambda: {"h1": ([1.0], [1.0])}, mirror=mirror, beacon_fn=fake_beacon(),
             law_refs_fn=fake_law_refs, bls=fake_bls)
    d.update(kw)
    return d


ADMITTED = lambda w, kind: dict(kind=kind, status="ADMITTED", problems=[])  # noqa: E731  (holdout check stub)


CHAIN = [h(f"chain-{i}") for i in range(1200)]
INIT = {"D": h("D"), "G": h("G"), "prior": h("prior")}
REFS = {i: dict(update_budget=1200, batch_sequence_sha256=CHAIN[-1], prefix_chain=CHAIN, batch_size=128, seed=0,
                initial_models=INIT) for i in ("api-ring8-acquire-exact", "api-gaussian1d-acquisition-v3",
                                              "api-line1d-proxy-exact", "api-line1d-preh1-exact",
                                              "api-line1d-preh2-exact", "api-ring8-hold-exact", "preH", "H")}


def raw(identity, recipe, status="COMPLETE", verdict="PASS", passes=5, n=1200, hsh=None, e=0.5, checks=None,
        content="c1", init=None, batch=128, seed=0, core_sha=None):
    return dict(identity=identity, recipe=recipe, status=status, verdict=verdict, terminal_passes=passes,
                v1=[0.0, e], v1_e=e,
                facts=dict(completed_updates=n, batch_sequence_sha256=hsh if hsh is not None else (
                    CHAIN[n - 1] if isinstance(n, int) and 0 < n <= 1200 else None),
                           initial_models=INIT if init is None else init, recipe_batch_size=batch, seed=seed,
                           recipe_name=recipe, recipe_core_sha256=core_sha or core(recipe)),
                checks=checks or [], content_sha256=content)


def floor_records(path, fc_doc_, fc_sha, fail=(), preh=None):
    """Score a synthetic world (floor all COMPLETE PASS except ``fail`` = [(name, identity)]; optional pre-H outcomes
    ``preh`` {name: 'PASS'|'FAIL'}) and write records.json."""
    names = (*fc_doc_["preference_order"], CM.R4)
    att = {"floor": {n: {i: [raw(i, n)] for i in S.FLOOR} for n in names}, "preH": {}}
    for n, i in fail:
        att["floor"][n][i] = [raw(i, n, verdict="FAIL", passes=0)]
    kw = {}
    if preh:
        att["preH"] = {n: {"preH": [raw("preH", n, verdict=v, passes=5 if v == "PASS" else 1)]} for n, v in preh.items()}
        kw = dict(holdout={"preH": "ADMITTED"}, allowed={"preH": {n: 1 for n in names}})
    rec = SC.score_all(fc=fc_doc_, fc_sha256=fc_sha, refs=REFS, attempts=att, **kw)
    write_json(path, rec)
    return rec


def write_json(p, doc):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, sort_keys=True))
    return p


def write_floor_commit(v7, fc, tsa=None, fail=(), survivors=None, dropped=None, selection_deadline_unix=None):
    """Floor records + FLOOR-COMMIT (survivors/dropped recomputed unless overridden); with ``tsa``: stamped, then
    attested by a stamped owner file. Returns the receipt path."""
    fcdoc, fc_sha = L.read_receipt(fc)
    recp = Path(v7) / "selection" / "floor-records.json"
    rec = floor_records(recp, fcdoc, fc_sha, fail)
    s, d = CM.floor_outcome(fcdoc, rec)
    fl = Path(v7) / "commit" / "FLOOR-COMMIT.json"
    L.write_receipt(fl, CM.build_floor_commit(fc_doc=fcdoc, field_commit_sha256=fc_sha, floor_records=recp,
                                              survivors=s if survivors is None else survivors,
                                              dropped=d if dropped is None else dropped, created="x",
                                              selection_deadline_unix=selection_deadline_unix or int(time.time()) + 1500))
    if tsa is not None:
        stamp(fl, tsa)
        attest(v7, "FLOOR-COMMIT", fl, tsa)
    return fl


def write_selection(v7, fc, floor_commit, preh_law, tsa=None, preh=None):
    """Records with pre-H outcomes, selection.json (canonical selection) and SELECTION-RECEIPT; with ``tsa``: stamped,
    then attested. Returns paths."""
    fcdoc, fc_sha = L.read_receipt(fc)
    recp = Path(v7) / "selection" / "records.json"
    rec = floor_records(recp, fcdoc, fc_sha, preh=preh or {"candA": "PASS", "candB": "FAIL"})
    selj = Path(v7) / "selection" / "selection.json"
    selj.write_text(L.canonical(rec["selection"]) + "\n")
    sr = Path(v7) / "selection" / "SELECTION-RECEIPT.json"
    L.write_receipt(sr, CM.build_selection_receipt(fc_doc=fcdoc, field_commit_sha256=fc_sha,
                                                   floor_commit_sha256=L.read_receipt(floor_commit)[1],
                                                   preh_law_sha256=preh_law, records=recp, created="x",
                                                   h_run_deadline_unix=int(time.time()) + 7200))
    if tsa is not None:
        stamp(sr, tsa)
        attest(v7, "SELECTION-RECEIPT", sr, tsa)
    return sr, selj, rec


def approval(d, tsa, text):
    """Timestamped owner H approval file (.sha256 sidecar binds it and its .tsr)."""
    return owner_file(Path(d) / "OWNER-APPROVAL-H-v7.md", text, tsa)


def run_lock_held(out):
    """Whether another process holds the run lock (asked from a fresh process: a POSIX lock is per process)."""
    code = ("import fcntl, sys; f = open(sys.argv[1], 'a')\ntry: fcntl.lockf(f, fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
            "except OSError: print('held')")
    return subprocess.run([sys.executable, "-c", code, str(L.run_lock(out))], capture_output=True,
                          text=True).stdout.strip() == "held"
