"""v8 driver (PROTOCOL.md): dev cells, one stamped commitment, three fresh line1d laws, one page. Run through v8.sh."""
import argparse
import contextlib
import copy
import dataclasses
import fcntl
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.dont_write_bytecode = True
V8 = Path(__file__).resolve().parent
O = V8.parent
sys.path.insert(0, str(O / "v6/harness/lib"))
import v6_layout  # noqa: E402,F401  (path setup)
import common  # noqa: E402
import preh2_tsa  # noqa: E402

BASE, PAGE = V8, O              # runs/ and attempts/ live under BASE; the page is written to PAGE
LOG = V8 / "v8.log"
CA = O / "v7/declarations/tsa-ca-digicert-trusted-root-g4.pem"
STREAMS = O / "v7/declarations/stream-refs.json"
PORT = V8 / "rehearsal/port/replay.json"      # the equal replay on the port names the port commit
R4, R4_PARENT, R4_COMMIT = v6_layout.R4, v6_layout.PARENT, v6_layout.R4_COMMIT
MAX_ARMS, WORKERS, LAWS = 12, 6, ("law-1", "law-2", "law-3")
SETS, SET_SIZE = ("A", "B"), 20                 # practice laws, step 1b
FINAL = ("COMPLETE", "DIVERGED", "BLOCKED", "PREREQ_FAIL")
HOST_PATHS = ("benchmarks/", "lib/", "experiments/forge/state.py")
# cell: identity, card, archived r4 cell, z_dim, updates
CELLS = {
    "R8A": (common.ID_R8A, "v6/declarations", common.ID_R8A, 4, 1200),
    "G1D": (common.ID_G1D, "v6/declarations", common.ID_G1D, 2, 1000),
    "PX": (common.ID_PROXY, "v4/declarations", common.ID_PROXY, 4, 1200),
    "PRE1": (common.ID_PREH1, "v5/preh1", common.ID_PREH1, 4, 1200),
    "PRE2": (common.ID_PREH2, "v6/preh2", "preh2", 4, 1200),
    "R8H": (common.ID_R8H, "v6/declarations", common.ID_R8H, 4, 2400)}


class Refused(RuntimeError):
    pass


def need(ok, why):
    if not ok:
        raise Refused(why)


def load(path):
    return json.loads(Path(path).read_text()) if Path(path).is_file() else None


def say(text, **kw):
    print(text, flush=True)
    with open(LOG, "a") as f:
        f.write(json.dumps(dict(utc=time.strftime("%FT%TZ", time.gmtime()), event="step", text=text, **kw)) + "\n")


def git(*args):
    return subprocess.run(["git", "-C", os.environ["V8_WORKTREE"], *args], capture_output=True, text=True,
                          check=True).stdout.strip()


def boot():
    """Bind this process to the clean HEAD of V8_WORKTREE; returns the commit."""
    head = git("rev-parse", "HEAD")
    common.configure(os.environ["V8_WORKTREE"], head, common.source_sha256(os.environ["V8_WORKTREE"]))
    common.ensure_master_on_path()
    return head


def recipe_info(name):
    """The recipe's fields and sha, its sha as each host resolves it, and the sha of all of those without the name."""
    from particlegan import get_recipe
    plain = lambda r: json.loads(json.dumps(r))  # noqa: E731
    recipe, hosts = get_recipe(name), {}
    for cell, (_, _, _, z_dim, steps) in CELLS.items():
        host = dict(prior_kind="mog", standardize=False, sigma_rel=0.) if cell == "G1D" else {}
        if recipe.continuous_policy is None:
            host["total_steps"] = steps
        hosts[cell] = plain(get_recipe(name, num_particles=256, z_dim=z_dim, batch_size=128, **host).to_dict())
    fields = plain(recipe.to_dict())
    return dict(fields=fields, all_fields=plain(dataclasses.asdict(recipe)), sha256=common.json_sha256(fields),
                nameless_sha256=common.json_sha256({c: dict(h, name=None) for c, h in hosts.items()}),
                host_sha256={c: common.json_sha256(h) for c, h in hosts.items()})


# ---------------------------------------------------------------- tasks, runs, scores
def fresh(law):
    """(fixture class, scorer): the v6 PRE2 host and guard on another law."""
    import preh2_host
    import preh2_law

    def scorer(identity, table, sha, w=None):
        return preh2_law._guarded(identity, table, sha, w, law, "v8-fresh-law")
    exact = staticmethod(lambda table, sha: dict(scorer(common.ID_PREH2, table, sha)))
    return type("FreshLawFixture", (preh2_host.PreH2Fixture,), dict(law=law, exact_scorer=exact)), scorer


def law_of(doc):
    import preh2_law
    law = preh2_law.law_from_spec(doc["spec"], doc["name"])
    need(law.sha256() == doc["law_sha256"], f"{doc['name']}: the stored spec does not give the stored law")
    return law


def task(cell, d=None):
    """Card, scorer, host and expected inputs of a dev cell, or of law-i in the attempt or practice set ``d``."""
    import preh1_host
    import preh2_host
    import preh2_law
    import proxy_host
    import score_cells
    identity, card_dir = CELLS.get(cell, CELLS["PRE2"])[:2]
    ref = load(STREAMS)["stream_references"][identity]
    t = SimpleNamespace(cell=cell, id=identity, card_path=O / card_dir / f"{identity}.json", host=None, law_sha256=None,
                        initial_models=ref["initial_models"], scorer=score_cells.dispatch_score_table,
                        stream=[hashlib.sha256(b"toy-batches-v2").hexdigest(), *ref["prefix_chain"]])
    if cell == "PX":
        t.host = proxy_host.proxy_case, proxy_host.build_proxy, proxy_host.ProxyFixture
    elif cell == "PRE1":
        t.host = preh1_host.preh1_case, preh1_host.build_preh1, preh1_host.PreH1Fixture
    elif cell == "PRE2":
        t.host, t.scorer = (preh2_host.preh2_case, preh2_host.build_preh2, preh2_host.PreH2Fixture), preh2_law.score_table
    elif cell not in CELLS:
        cls, t.scorer = fresh(law_of(load(d / f"{cell}.json")))
        t.host, t.stream = (preh2_host.preh2_case, preh2_host.build_preh2, cls), None
        t.card_path = d / f"card-{cell[4:]}.json"
    t.card = load(t.card_path)
    if t.host:
        t.case = t.host[0](t.host[2].law)
        t.law_sha256 = t.case["law_sha256"]
    return t


def run_vector(t, recipe, out):
    argv = ["--recipe", recipe, "--out", str(out), "--log", str(LOG.with_suffix(""))]
    if t.cell == "G1D":
        import run_g1d_v3
        return run_g1d_v3.main(argv)
    import run_exact_vector
    card = ["--card", str(O / CELLS["R8A"][1] / f"{common.ID_R8A}.json")] if t.cell == "R8H" else []
    return run_exact_vector.main(["--identity", t.id, *argv, *card])


def run_line1d(t, recipe, out):
    import torch
    torch.set_num_threads(1)
    import h1_host
    import run_preh1
    run_preh1.media_dependencies()
    (_, build, cls), case, jsonl = t.host, t.case, h1_host.JsonlLog(LOG)
    header = dict(card_sha256=common.sha256_file(t.card_path), card_json_sha256=common.json_sha256(t.card),
                  law_sha256=t.law_sha256, sampling_law=case["sampling"], host_class=cls.__name__)
    receipt = h1_host.exact_run(
        case, out / "host", steps=case["default_steps"], seed=common.SEED, device="cpu", exact_dir=out,
        build=lambda: build(case, device="cpu", seed=common.SEED, recipe_name=recipe, card=t.card, fixture_class=cls),
        log=lambda e: jsonl({**e, "cell": t.cell, "recipe": recipe}), exact_header=header,
        v3_paths=[os.path.relpath(p, common.V3) for p in code_files()])
    diverged = run_preh1.diverged_evidence(out, receipt)
    common.write_json(out / "cell.json", dict(
        schema="v8-line1d-cell-v1", identity=t.id, status="DIVERGED" if diverged else receipt["status"],
        reason=diverged[1] if diverged else (receipt.get("failed_bounds") or [None])[0], seed=common.SEED,
        diverged_step=diverged[0] if diverged else None, default_steps=case["default_steps"], recipe_requested=recipe,
        law=getattr(cls.law, "name", None), law_sha256=t.law_sha256, master_commit=common.MASTER_COMMIT,
        receipt_sha256=common.sha256_file(out / "host/receipt.json"), card_sha256=header["card_sha256"],
        tap_files_sha256={n: common.sha256_file(out / n) for n in ("exact-tap.json", "exact-tables.npz")
                          if (out / n).is_file()}))


def run_cell(cell, recipe, out):
    """One cell in this process: <out>.tmp, run, rename. A finished cell is never replaced. A second process on the same
    cell waits here, then finds it finished."""
    out.parent.mkdir(parents=True, exist_ok=True)
    lock = open(out.with_name(f".{out.name}.lock"), "w")      # held until this process or call ends
    fcntl.flock(lock, fcntl.LOCK_EX)
    if out.exists():
        return
    tmp, started = out.with_name(out.name + ".tmp"), time.time()
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        t = task(cell, next((p for p in out.parents if (p / f"{cell}.json").is_file()), None))
        with open(os.devnull, "w") as null, contextlib.redirect_stdout(null):
            (run_line1d if t.host else run_vector)(t, recipe, tmp)
        doc = load(tmp / "cell.json")
        status, reason = doc["status"], doc["reason"]
    except (Exception, SystemExit) as error:      # never a traceback: it could print lines of a sealed file
        status, reason = "ERROR", f"{type(error).__name__}: {error}"
    if status in FINAL:
        tmp.rename(out)
    else:
        (tmp / "error.txt").write_text(f"{status}: {reason}")
    say(f"{cell} {recipe}: {status} after {time.time() - started:.0f} s", out=os.path.relpath(out, O), reason=reason)


def run_cells(cells, recipe, root):
    """Every unfinished cell, at most WORKERS processes at once."""
    queue, live = [c for c in cells if not (root / c).exists()], []
    while queue or live:
        while queue and len(live) < WORKERS:
            live.append(subprocess.Popen([sys.executable, "-B", "-W", "ignore", str(V8 / "bench.py"), "_cell",
                                          queue.pop(0), recipe, str(root)]))
        time.sleep(1)
        live = [p for p in live if p.poll() is None]


def score(t, recipe, d, commit, recipe_sha):
    """{label, reason, ...} of one stored cell under ``t`` (PROTOCOL section 3). Numbers only after every input check."""
    import score_cells as S
    out = lambda label, reason=None, **kw: dict(label=label, reason=reason, **kw)  # noqa: E731
    if not (d / "cell.json").is_file():
        error = d.with_name(d.name + ".tmp") / "error.txt"
        return out("ERROR", error.read_text()) if error.is_file() else out("INCOMPLETE", "no finished cell")
    cell = load(d / "cell.json")
    status = cell.get("status")
    if status in ("BLOCKED", "PREREQ_FAIL"):
        return out("BLOCKED", f"{status}: {cell.get('reason')}")
    if status not in ("COMPLETE", "DIVERGED"):
        return out("INVALID", f"unexpected status {status}")
    receipt = load(d / "host/receipt.json") or {}
    made, done = receipt.get("reproducibility") or {}, receipt.get("completed_updates") or 0
    bad = list(S._verify_shas(d, cell)[2])
    for what, ok in {
            "identity": cell.get("identity") == t.id, "code commit": cell.get("master_commit") == commit[:9],
            "recipe": common.json_sha256(receipt.get("recipe")) == recipe_sha,
            "law": t.law_sha256 in (None, (receipt.get("case") or {}).get("law_sha256")),
            "initial models": made.get("initial_models") == t.initial_models,
            "batch sequence": t.stream is None or made.get("batch_sequence_sha256") in
            t.stream[done:done + (2 if status == "DIVERGED" else 1)],
            "acquire card": t.cell != "R8H" or (cell.get("card") or {}).get("file_sha256") == common.sha256_file(
                t.card_path.with_name(f"{common.ID_R8A}.json"))}.items():
        bad += [] if ok else [f"wrong {what}"]
    if bad:
        return out("INVALID", "; ".join(bad))
    try:
        if status == "DIVERGED":
            r = S.score_diverged(t.id, recipe, d, cell, dict(card=t.card), t.scorer)
            return out(r["verdict"], r["reason"])
        steps, source = S._protocol_steps(receipt)
        S.receipt_contract(t.id, t.card, cell, receipt)
        args = (t.id, recipe, d, t.card, cell, receipt)
        r = (S.score_continuous(*args, S.g1d_spec(t.card), steps, source) if t.cell == "G1D" else
             S.score_atoms(*args, t.scorer, steps, source))
    except S._Reject as error:
        return out(error.status, error.reason)
    if r["status"] != "COMPLETE":
        return out(r["status"], r["reason"])
    return out(r["verdict"], None, terminal_passes=r["terminal_passes"], worst=[r["v1_e"], r["binding_gate"]],
               receipt_sha256=common.sha256_file(d / "host/receipt.json"),
               batch_sequence_sha256=made["batch_sequence_sha256"])


# ---------------------------------------------------------------- steps 0 and 1
def run_dev(recipe, parent, head):
    """arm.json, the six cells, scores.json; returns the scores."""
    import preh2_draw
    info, d = recipe_info(recipe), BASE / "runs" / head[:9] / recipe
    if not (d / "arm.json").is_file():
        delta = preh2_draw.recipe_delta(info["all_fields"], recipe_info(parent)["all_fields"])
        common.write_json(d / "arm.json", dict(
            recipe=recipe, parent=parent, delta=delta, commit=head, source_sha256=common.MASTER_SOURCE_SHA256,
            created=time.strftime("%FT%TZ", time.gmtime()), fields=info["fields"], sha256=info["sha256"],
            nameless_sha256=info["nameless_sha256"]))
    need(load(d / "arm.json")["sha256"] == info["sha256"], f"{recipe}: arm.json holds another recipe")
    run_cells(CELLS, recipe, d)
    scores = dev_scores(d)
    common.write_json(d / "scores.json", scores)
    for cell, s in scores.items():
        say(f"{cell}: {s['label']}" + (f" ({s['reason']})" if s["reason"] else ""), recipe=recipe)
    return scores


def dev_scores(d):
    arm = load(d / "arm.json")
    hosts = recipe_info(arm["recipe"])["host_sha256"]
    return {c: score(task(c), arm["recipe"], d / c, arm["commit"], hosts[c]) for c in CELLS}


def arms():
    return [dict(load(p), scores={c: s["label"] for c, s in (load(p.with_name("scores.json")) or {}).items()})
            for p in sorted((BASE / "runs").glob("*/*/arm.json"))]


def dev(recipe, parent):
    head = boot()
    need(recipe != R4, "r4 is for step 0 only")
    others = {a["nameless_sha256"] for a in arms()} - {recipe_info(recipe)["nameless_sha256"]}
    need(len(others) < MAX_ARMS, f"{MAX_ARMS} dev recipes exist already")
    labels = [s["label"] for s in run_dev(recipe, parent, head).values()]
    say(f"{recipe}: {labels.count('PASS')} of 6 dev tasks PASS; {len(others) + 1} of {MAX_ARMS} recipes used")


def rehearsal():
    """Step 0 writes under v8/rehearsal/ only."""
    global BASE, PAGE
    head = boot()
    BASE = PAGE = V8 / "rehearsal" / ("old-checkout" if head == R4_COMMIT else "port")
    return head


def same_arrays(a, b):
    import numpy as np
    with np.load(a) as x, np.load(b) as y:
        return sorted(x.files) == sorted(y.files) and all(
            x[k].dtype == y[k].dtype and x[k].shape == y[k].shape and x[k].tobytes() == y[k].tobytes() for k in x.files)


def replay():
    import score_cells
    head = rehearsal()
    was = load(BASE / "replay.json") or {}
    need(not was.get("equal") or was["commit"] == head, f"the port is already fixed at {was.get('commit')}")
    shutil.rmtree(BASE / "runs" / head[:9], ignore_errors=True)   # an old cell would not test this driver
    scores, result = run_dev(R4, R4_PARENT, head), {}
    for cell, (identity, _, archive, _, _) in CELLS.items():
        ref, new = O / "v6/runs" / archive / R4, BASE / "runs" / head[:9] / R4 / cell
        if not new.is_dir():
            result[cell] = [scores[cell]["label"]]
            continue
        bad = score_cells.compare_fingerprints(*(score_cells.fingerprint(identity, d) for d in (ref, new)))[0]
        arrays = "raw-draws.npz" if cell == "G1D" else "exact-tables.npz"
        bad += [] if same_arrays(ref / arrays, new / arrays) else [f"{arrays} differs"]
        bad += [] if scores[cell]["label"] == "PASS" else [f"scored {scores[cell]['label']}"]
        result[cell] = bad
        say(f"{cell} replay: " + ("NOT EQUAL: " + "; ".join(bad) if bad else "EQUAL"))
    equal = not any(result.values())
    common.write_json(BASE / "replay.json", dict(commit=head, recipe=R4, equal=equal, differences=result))
    say(f"replay on {head[:9]}: " + ("all six cells EQUAL" if equal else "NOT EQUAL"))
    return 0 if equal else 1


# ---------------------------------------------------------------- step 3
def code_files():
    dirs = [O / "v6" / s for s in ("lib", "harness", "run", "controls", "preh2")]
    return sorted({*V8.glob("*.py"), O / "v5/lib/preh1_draw.py", *(p.resolve() for d in dirs for p in d.rglob("*.py"))})


def code_map():
    cards = [O / d / f"{i}.json" for i, d, *_ in CELLS.values()]
    return {os.path.relpath(p, O): common.sha256_file(p)
            for p in [*code_files(), *cards, STREAMS, CA, V8 / "v8.sh", O / "v6/py.txt"]}


def attempt_dirs():
    dirs = sorted((p for p in (BASE / "attempts").glob("*") if p.is_dir()), key=lambda p: int(p.name))
    need([p.name for p in dirs] == [str(i + 1) for i in range(len(dirs))], "the attempt numbers have a gap")
    return dirs


def law_status(d, cell):
    """NO_LAW, ADMITTED, NOT_ADMITTED, or None (not decided yet)."""
    law, card = load(d / f"{cell}.json") or {}, load(d / f"card-{cell[4:]}.json")
    if card:
        return "ADMITTED" if card["thresholds"]["admitted"] else "NOT_ADMITTED"
    return "NO_LAW" if law.get("status") == "NO_LAW" else None


def verdicts(d):
    """{law: label, reason, law} of one attempt: as recorded at the end of its holdout, else scored now."""
    doc, out = load(d / "commit.json") or {}, load(d / "result.json") or {}
    laws = {c: load(d / f"{c}.json") or {} for c in LAWS}
    status = {c: law_status(d, c) for c in LAWS}
    blocked = [c for c in LAWS if status[c] not in ("ADMITTED", None)]
    for c in (c for c in LAWS if c not in out):
        s = (dict(label="BLOCKED", reason=f"{blocked} not drawn or not admitted") if blocked else
             dict(label="INCOMPLETE", reason="not run") if not status[c] else
             score(task(c, d), doc["recipe"], d / "runs" / c, doc["commit"], doc["host_sha256"]["PRE2"]))
        out[c] = dict(s, law=laws[c].get("name"), law_sha256=laws[c].get("law_sha256"), formula=laws[c].get("formula"))
    return out


def attempt(d):
    """The labels and outcome of one attempt. A token that does not fit commit.json raises TSAError."""
    doc, invalid = load(d / "commit.json") or {}, load(d / "invalid.json") or {}
    cells = {c: dict(s, label="INVALID", was=s["label"], reason=invalid[c]) if c in invalid else s
             for c, s in verdicts(d).items()}
    labels, stamped = [s["label"] for s in cells.values()], (d / "commit.tsr").is_file()
    if stamped:
        preh2_tsa.verify(d / "commit.tsr", common.sha256_file(d / "commit.json"), cafile=CA)
    return dict(attempt=int(d.name), recipe=doc.get("recipe"), recipe_sha256=doc.get("recipe_sha256"),
                nameless_sha256=doc.get("nameless_sha256"), commit=doc.get("commit"), cells=cells,
                stamped=stamped, time=time.strftime("%FT%TZ", time.gmtime(preh2_tsa.gen_time(d / "commit.tsr")))
                if stamped else None,
                outcome="FAIL" if "FAIL" in labels else "CONFIRMED" if stamped and set(labels) == {"PASS"} else
                "NOT CONFIRMED",
                finished=stamped and not {"ERROR", "INCOMPLETE"} & set(labels),
                recipe_finished=any("FAIL" in (s["label"], s.get("was")) for s in cells.values()))


def dev_passed(recipe, head):
    """(arm, scores). Refuses unless all six stored dev cells of this recipe at this commit score PASS now."""
    d, info = BASE / "runs" / head[:9] / recipe, recipe_info(recipe)
    arm = load(d / "arm.json")
    need(arm, f"{recipe} has no dev cells at {head[:9]}")
    need((arm["sha256"], arm["commit"]) == (info["sha256"], head), "the dev cells ran another recipe or commit")
    scores = dev_scores(d)
    need(all(s["label"] == "PASS" for s in scores.values()),
         f"dev cells not PASS: { {c: s['label'] for c, s in scores.items() if s['label'] != 'PASS'} }")
    return arm, scores


def commit_doc(recipe, n, head, port):
    """commit.json (step 3)."""
    import numpy
    import scipy
    import torch
    info, (arm, scores) = recipe_info(recipe), dev_passed(recipe, head)
    changed = git("diff", "--no-renames", "--name-only", port, head).splitlines()
    hosts = [p for p in changed if p.startswith(HOST_PATHS)]
    need(not hosts, f"the diff since the port touches a task host: {hosts}")
    text = (V8 / "PROTOCOL.md").read_text()
    return dict(
        schema="v8-commit-v1", attempt=n, recipe=recipe, parent=arm["parent"], delta=arm["delta"],
        recipe_sha256=info["sha256"], nameless_sha256=info["nameless_sha256"], host_sha256=info["host_sha256"],
        recipe_fields=info["fields"], commit=head, source_sha256=common.MASTER_SOURCE_SHA256, port_commit=port,
        changed_since_port=changed, harness=code_map(), dev=scores, arms=arms(), practice=practice_sets(),
        versions=dict(python=platform.python_version(), torch=torch.__version__, numpy=numpy.__version__,
                      scipy=scipy.__version__, machine=platform.machine()),
        earlier_attempts=[attempt(p) for p in attempt_dirs()[:n - 1]],
        protocol=text[text.index("## 1."):text.index("## 5.")])


def stamp(d, doc, **tsa):
    """Write commit.json, then one token over its sha256."""
    sha = common.write_json(d / "commit.json", doc)
    preh2_tsa.timestamp(sha, d / "commit.tsr", **tsa)
    say(f"attempt {d.name}: {doc['recipe']} committed and stamped", commit_sha256=sha)


def commit(recipe, **tsa):
    head, dirs = boot(), attempt_dirs()
    if dirs and not (dirs[-1] / "commit.tsr").exists() and not list(dirs[-1].glob("law-*.json")):
        dirs = dirs[:-1]                                   # no token and no law: commit.json may be rewritten
    earlier = [attempt(p) for p in dirs]
    open_ = [a["attempt"] for a in earlier if not a["finished"]]
    need(not open_, f"attempt {open_} is unfinished: run holdout first")
    same = recipe_info(recipe)["nameless_sha256"]
    need(recipe != R4 and same != recipe_info(R4)["nameless_sha256"], "r4 already failed H1")
    need(same not in [a["nameless_sha256"] for a in earlier if a["recipe_finished"]],
         "this recipe already has a holdout FAIL")
    port = load(PORT) or {}
    need(port.get("equal"), "no equal replay on the port")
    n = len(dirs) + 1
    stamp(BASE / "attempts" / str(n), commit_doc(recipe, n, head, port["commit"]), **(tsa or dict(cafile=CA)))


# ---------------------------------------------------------------- steps 4 and 5
def unchanged(doc):
    """Refuses unless the recipe, code commit, clean tree and harness are the committed ones."""
    need(boot() == doc["commit"], "HEAD is not the committed code")
    need(recipe_info(doc["recipe"])["sha256"] == doc["recipe_sha256"], "the recipe changed")
    now = code_map()
    diff = sorted(k for k in now.keys() | doc["harness"].keys() if now.get(k) != doc["harness"].get(k))
    need(not diff, f"harness files changed: {diff}")


def exclusions(n):
    """H1, proxy, pre-H1, PRE2, every law of the attempts before n, and all their mirrors."""
    import preh2_draw as D
    import preh2_law
    refs = dict(D.references()[0])
    add_law(refs, "pre2", preh2_law.DECLARED())
    for p in sorted((BASE / "attempts").glob("*/law-?.json")):
        doc = load(p)
        if int(p.parent.name) < n and doc["status"] == "ACCEPTED":
            add_law(refs, doc["name"], law_of(doc))
    return refs


def add_law(refs, name, law):
    import preh2_draw as D
    refs[name] = D._law_refs(law)
    refs[name + "_mirror"] = D.P1D._mirror(*refs[name])


def draw_law(d, i, seed, refs):
    """law-i.json, without the draw's criteria block. A law file that exists must be the one this seed draws."""
    import preh2_draw as D
    import preh2_law
    path, name = d / f"law-{i}.json", f"v8-{d.name}-{i}"
    r = D.draw(seed, refs, identity=name)
    doc = dict(name=name, seed=seed.hex(), rule=r["rule"], status=r["status"], rejected_counts=r["rejected_counts"],
               excluded=sorted(refs))
    if r["status"] == "ACCEPTED":
        doc.update(spec=r["spec"], law_sha256=r["law_sha256"], formula=r["formula"],
                   catalog=preh2_law.catalog_of(r["derived"]))
    if not path.exists():
        common.write_json(path, doc)
        say(f"{name}: law {doc['status']}", rejected_counts=doc["rejected_counts"])
    need(load(path) == json.loads(json.dumps(doc)), f"{path.name} is not the law this seed draws")
    return doc


def draw_laws(d, secret):
    """law-i.json for i = 1, 2, 3; seed_i = sha256(secret || byte i); each law excludes the ones before it."""
    refs = exclusions(int(d.name))
    for i in (1, 2, 3):
        doc = draw_law(d, i, hashlib.sha256(secret + bytes([i])).digest(), refs)
        if doc["status"] == "ACCEPTED":
            add_law(refs, doc["name"], law_of(doc))


def card_for(law, catalog, law_file, receipt):
    """PRE2's fixed blocks with this law, its gates and catalog, and this runner; no thresholds yet."""
    import preh2_host
    import preh2_law
    pre2, rel = load(O / "v6/preh2" / f"{common.ID_PREH2}.json"), lambda p: os.path.relpath(p, O)
    card = {k: copy.deepcopy(pre2[k]) for k in ("schema", "id", "cohort", "rows", "dim", "structural", "validity",
                                                "verdict_rule", "evaluator", "witness_code_sha256", "host")}
    card["evaluator"].update(kwargs=dict(law=law.name, rows=law.rows), guard_version="v8-fresh-law",
                             via="preh2_law._guarded")
    card["host"].update(runner=rel(V8 / "bench.py"), runner_sha256=common.sha256_file(V8 / "bench.py"),
                        case=dict(card["host"]["case"], law_sha256=preh2_host.preh2_case(law)["law_sha256"]))
    card.update(law=preh2_law.law_block(law), gates=preh2_law.card_gates(law, catalog), thresholds=None,
                declared_law_check={preh2_host.LAW_CHECK_KEY: law.sha256()},
                information_barrier=dict(rule="the law is seeded by the external timestamp over commit.json"
                                         if receipt.name == "commit.json" else "none: public-seed practice law"),
                draw=dict(result_file=rel(law_file), result_file_sha256=common.sha256_file(law_file),
                          rule_receipt=rel(receipt), rule_receipt_sha256=common.sha256_file(receipt)),
                **{k: catalog[k] for k in ("witness", "defects", "catch_map")})
    return card


def admit_law(d, cell):
    """card-i.json with the v6 admission of this law. Only the controls' verdicts are kept, never their measured
    values."""
    import admit_preh2
    import gap_v3
    path, law_file = d / f"card-{cell[4:]}.json", d / f"{cell}.json"
    if path.exists() or load(law_file)["status"] != "ACCEPTED":
        return
    law, commit_file = law_of(load(law_file)), d / "commit.json"
    receipt = commit_file if commit_file.is_file() else law_file
    card, (cls, scorer) = card_for(law, load(law_file)["catalog"], law_file, receipt), fresh(law)
    derived, admission, *_ = admit_preh2.admit(card, law, scorer, cls, fresh_process=False)
    controls, fit = admission["semantic_controls"] or {}, admission["attainability_control"] or {}
    card["thresholds"] = dict(gap_v3.thresholds_block(derived), admitted=admission["admitted"],
                              admission_failures=admission["failures"])
    card["admission"] = dict(admitted=admission["admitted"], failures=admission["failures"],
                             attainable=fit.get("passed"), power_ok=admission["power"]["mix_ks_bound_ok"],
                             controls={k: v for k, v in controls.items() if isinstance(v, bool)})
    common.write_json(path, gap_v3._jsonable(card))
    say(f"{law.name}: " + ("ADMITTED" if admission["admitted"] else "NOT_ADMITTED"), failures=admission["failures"])


def run_attempt(d, secret):
    """Draw, admit, run, record. One undrawn or unadmitted law stops every run. A recorded label never changes."""
    doc = load(d / "commit.json")
    unchanged(doc)
    draw_laws(d, secret)
    for cell in LAWS:
        admit_law(d, cell)
    if any(law_status(d, c) != "ADMITTED" for c in LAWS):
        say(f"attempt {d.name}: BLOCKED, no candidate cell runs")
    else:
        unchanged(doc)
        run_cells(LAWS, doc["recipe"], d / "runs")
    common.write_json(d / "result.json", {c: s for c, s in verdicts(d).items()
                                          if s["label"] not in ("ERROR", "INCOMPLETE")})


def holdout(n):
    d = BASE / "attempts" / str(int(n))
    need((d / "commit.tsr").is_file(), f"attempt {n} has no stamped commitment")
    sha = common.sha256_file(d / "commit.json")
    preh2_tsa.verify(d / "commit.tsr", sha, cafile=CA)
    run_attempt(d, bytes.fromhex(sha) + bytes.fromhex(common.sha256_file(d / "commit.tsr")))
    return page()


# ---------------------------------------------------------------- step 1b
def practice_laws(d):
    """{law-i: law} of the first SET_SIZE admitted laws of set d. Refused laws keep their files; no law past the last
    one needed is drawn."""
    refs, laws, good = exclusions(0), {}, {}
    while len(good) < SET_SIZE:
        for i in range(len(laws) + 1, len(laws) + 1 + SET_SIZE - len(good)):
            seed = hashlib.sha256(f"competent-baseline/v8/practice-{d.name}|{i}".encode()).digest()
            laws[f"law-{i}"] = draw_law(d, i, seed, refs)
        run_cells([f"card-{c[4:]}.json" for c in laws if not law_status(d, c)], "-", d)
        need(all(law_status(d, c) for c in laws), "an admission did not finish: see v8.log, then repeat")
        good = {c: x for c, x in laws.items() if law_status(d, c) == "ADMITTED"}
    for path in (d / f"card-{c[4:]}.json" for c in good):       # bench.py may have changed since the admission
        card = load(path)
        card["host"]["runner_sha256"] = common.sha256_file(V8 / "bench.py")
        common.write_json(path, card)
    return good


def practice_sets():
    """Every drawn law with its status, and every recipe's recorded labels, of each set, from the files on disk."""
    sets = {}
    for s in SETS:
        d = BASE / "practice" / s
        files = sorted(d.glob("law-*.json"), key=lambda p: int(p.stem[4:]))
        sets[s] = dict(laws=[dict({k: load(p).get(k) for k in ("name", "formula", "law_sha256")},
                                  status=law_status(d, p.stem)) for p in files],
                       runs=[load(p) for p in sorted(d.glob("scores-*.json"))])
    return sets


def practice_result(r):
    labels = [x["label"] for x in r["laws"]]
    done = labels and not {"ERROR", "INCOMPLETE"} & set(labels)
    result = f"passed {labels.count('PASS')} of {SET_SIZE}" if done else "unfinished"
    return f"{r['recipe']} {result} (set {r['set']})"


def practice(recipe, s):
    """X on all laws of set s. Its scores file takes the set before a law is drawn; a recorded label never changes."""
    head, info, d = boot(), recipe_info(recipe), BASE / "practice" / s
    taken = {k: {r["nameless_sha256"] for r in x["runs"] if r["recipe"] != R4} for k, x in practice_sets().items()}
    if recipe == R4:
        need(s == SETS[0], f"r4 runs on set {SETS[0]} only")
    else:
        dev_passed(recipe, head)
        need(taken[s] <= {info["nameless_sha256"]}, f"set {s} already has its candidate")
        need(s == SETS[0] or taken[SETS[0]], f"set {SETS[0]} has no candidate yet")
    out, path = d / "runs" / head[:9] / recipe, d / f"scores-{head[:9]}-{recipe}.json"
    doc = load(path) or dict(set=s, recipe=recipe, commit=head, recipe_sha256=info["sha256"],
                             nameless_sha256=info["nameless_sha256"], laws=[])
    common.write_json(path, doc)
    laws = practice_laws(d)
    run_cells(laws, recipe, out)
    kept = {x["law"]: x for x in doc["laws"] if x["label"] not in ("ERROR", "INCOMPLETE")}
    doc["laws"] = [kept.get(x["name"]) or dict(score(task(c, d), recipe, out / c, head, info["host_sha256"]["PRE2"]),
                                               law=x["name"], law_sha256=x["law_sha256"]) for c, x in laws.items()]
    common.write_json(path, doc)
    say(practice_result(doc))


TSA_CNF = """[req]
distinguished_name=dn
[dn]
[ca]
basicConstraints=critical,CA:true
keyUsage=critical,keyCertSign
[tsa]
extendedKeyUsage=critical,timeStamping
[sign]
serial=./serial
signer_digest=sha256
default_policy=1.2.3.4.1
digests=sha256
ess_cert_id_alg=sha256
"""


def local_tsa(d):
    """A throwaway local CA and signer (no network): the ``cafile`` and ``post`` arguments of preh2_tsa.timestamp."""
    d.mkdir(parents=True, exist_ok=True)
    (d / "cnf").write_text(TSA_CNF)
    (d / "serial").write_text("01\n")
    ssl = lambda line: subprocess.run([preh2_tsa.OPENSSL, *line.split()], cwd=d, check=True,  # noqa: E731
                                      capture_output=True)
    key = "-newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -config cnf"
    ssl(f"req -x509 {key} -keyout ca.key -out ca.crt -subj /CN=v8-test-CA -days 30 -extensions ca")
    ssl(f"req {key} -keyout tsa.key -out tsa.csr -subj /CN=v8-test-TSA")
    ssl("x509 -req -in tsa.csr -CA ca.crt -CAkey ca.key -days 30 -extfile cnf -extensions tsa -out tsa.crt")

    def post(url, query):
        (d / "q").write_bytes(query)
        ssl("ts -reply -queryfile q -signer tsa.crt -inkey tsa.key -config cnf -section sign -out r")
        return (d / "r").read_bytes()
    return dict(cafile=d / "ca.crt", post=post, url="http://127.0.0.1/local-test-tsa")


def rehearse():
    """A whole attempt with r4 on a fixed synthetic seed and a local token."""
    global CA
    head = rehearsal()
    shutil.rmtree(BASE / "attempts", ignore_errors=True)
    d, tsa = BASE / "attempts/1", local_tsa(BASE / "tsa")
    CA = tsa["cafile"]
    stamp(d, commit_doc(R4, 1, head, head), **tsa)
    run_attempt(d, b"v8-rehearsal")
    return page()


# ---------------------------------------------------------------- step 6
CLAIM = ("Attempt {n}. Recipe {recipe} ({sha}) on code commit {commit} was fixed at time {time}, before any of its three "
         "holdout laws existed: the laws are seeded by the external timestamp over that commitment. At seed 0, {recipe} "
         "had passed all six dev tasks, which were used to choose it.{practice} It then passed all three fresh laws "
         "under the unchanged gates. The {earlier} earlier attempts and all {arms} dev recipes are listed.")
PRACTISED = (" Public-seed practice laws of the same rule were also used: {results}. Every practice run is listed. "
             "Practice is not confirmation.")


def page():
    """leaderboard.{md,json} from the files on disk; the page of an older version is first copied to superseded/."""
    tries, recipes, old = [attempt(d) for d in attempt_dirs()], arms(), load(PAGE / "leaderboard.json")
    sets = practice_sets()
    runs = [r for s in sets.values() for r in s["runs"]]
    if old and old.get("schema") != "leaderboard_competent_native_baseline_v8":
        for ext in ("md", "json"):
            kept = PAGE / "superseded" / f"leaderboard-v6.1.{ext}"
            if not kept.exists():
                shutil.copyfile(PAGE / f"leaderboard.{ext}", kept)
    count = len({a["nameless_sha256"] for a in recipes})
    used = lambda a: "; ".join(sorted({practice_result(r) for r in runs  # noqa: E731
                                       if r["nameless_sha256"] == a["nameless_sha256"]}))
    claims = [CLAIM.format(n=a["attempt"], recipe=a["recipe"], sha=a["recipe_sha256"], commit=a["commit"],
                           time=a["time"], earlier=a["attempt"] - 1, arms=count,
                           practice=PRACTISED.format(results=used(a)) if used(a) else "")
              for a in tries if a["outcome"] == "CONFIRMED"]
    head = [f"No confirmed recipe: {len(tries)} attempts, {count} dev recipes."] if not claims else claims
    if BASE != V8:
        head = ["REHEARSAL with r4 on synthetic laws and a local test token. Not evidence; no claim.",
                *(f"Attempt {a['attempt']}: {a['outcome']}" for a in tries)]
    common.write_json(PAGE / "leaderboard.json", dict(
        schema="leaderboard_competent_native_baseline_v8", current=BASE == V8, protocol="v8/PROTOCOL.md", headline=head,
        attempts=tries, dev_recipes=[{k: a[k] for k in ("recipe", "parent", "delta", "sha256", "commit", "scores")}
                                     for a in recipes], practice=sets))
    lines = ["# Leaderboard: competent native baseline, protocol v8", "", *head, "",
             "Limits: seed 0 only, one three-component 1-D law family; not superiority, adoption or calibration "
             "(`v8/PROTOCOL.md`).", "", "## Attempts", "",
             "| Attempt | Recipe | Commit | Fixed at | Law (host api-line1d-preh2-exact) | Law sha | Cell | Outcome |",
             "|---|---|---|---|---|---|---|---|"]
    for a in tries:
        outcome = a["outcome"] + ("" if a["finished"] else " (unfinished)")
        for s in a["cells"].values():
            label = s["label"] + (f" (was {s['was']})" if s.get("was") else "") + (
                f": {s['reason']}" if s["reason"] else f" ({s['terminal_passes']}/5)")
            lines.append(f"| {a['attempt']} | {a['recipe']} | {str(a['commit'])[:9]} | {a['time']} | {s['law']}: "
                         f"{s['formula']} | {str(s['law_sha256'])[:16]} | {label} | {outcome} |")
    lines += ["", "## Dev recipes (these tasks were used to choose)", "",
              f"| Recipe | Parent | Delta | Commit | {' | '.join(CELLS)} |", "|---" * (4 + len(CELLS)) + "|"]
    lines += [f"| {a['recipe']} | {a['parent']} | `{json.dumps(a['delta'])}` | {a['commit'][:9]} | "
              + " | ".join(a["scores"].get(c, "not scored") for c in CELLS) + " |" for a in recipes]
    lines += ["", "## Practice laws (public seeds; not confirmation)", "",
              "| Set | Recipe | Commit | Result | Not passed |", "|---|---|---|---|---|"]
    for r in runs:
        missed = ", ".join(f"{x['law']} {x['label']}" for x in r["laws"] if x["label"] != "PASS")
        lines.append(f"| {r['set']} | {r['recipe']} | {r['commit'][:9]} | {practice_result(r)} | "
                     f"{missed or '-'} |")
    (PAGE / "leaderboard.md").write_text("\n".join(lines) + "\n")
    say(f"page written: {os.path.relpath(PAGE, O)}/leaderboard.md; {head[-1]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("replay", "rehearse", "page"):
        sub.add_parser(name)
    p = sub.add_parser("dev")
    p.add_argument("recipe")
    p.add_argument("--parent", required=True)
    p = sub.add_parser("practice")
    p.add_argument("recipe")
    p.add_argument("set", choices=SETS)
    sub.add_parser("commit").add_argument("recipe")
    sub.add_parser("holdout").add_argument("n", type=int)
    p = sub.add_parser("_cell")
    for name in ("cell", "recipe", "root"):
        p.add_argument(name)
    a = parser.parse_args()
    try:
        if a.cmd == "_cell":
            boot()
            if a.cell.startswith("card-"):
                return admit_law(Path(a.root), a.cell[:-5].replace("card", "law"))
            return run_cell(a.cell, a.recipe, Path(a.root) / a.cell)
        if a.cmd == "page":
            boot()
        return {"replay": replay, "rehearse": rehearse, "page": page, "dev": lambda: dev(a.recipe, a.parent),
                "practice": lambda: practice(a.recipe, a.set), "commit": lambda: commit(a.recipe),
                "holdout": lambda: holdout(a.n)}[a.cmd]()
    except (Refused, preh2_tsa.TSAError) as why:
        say(f"REFUSED: {why}")
        return 2
    except Exception as error:                    # never a traceback: it could print lines of a sealed file
        say(f"ERROR: {type(error).__name__}: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
