"""PROTOCOL.md section 8 on archived or synthetic inputs, in a temp directory. Needs the replay. Run: v8.sh test."""
import hashlib
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

import bench as B
import numpy as np
from bench import common, load

TMP = Path(tempfile.mkdtemp(prefix="v8-test-"))
R4, RUNS, SEEN, ROOT_CA = B.R4, B.O / "v6/runs", {}, B.CA
HEAD = B.rehearsal()
REPLAY = B.BASE / "runs" / HEAD[:9] / R4
B.BASE = B.PAGE = TMP
B.LOG = TMP / "test.log"
TSA = B.local_tsa(TMP / "tsa")
PRE2 = RUNS / "preh2" / R4


def refused(f, why, kind=B.Refused):
    try:
        f()
    except kind as error:
        assert why in str(error), error
    else:
        raise AssertionError(f"not refused: {why}")


class patched:
    def __init__(self, on=B, **kw):
        self.on, self.kw = vars(on), kw

    def __enter__(self):
        self.old = {k: self.on[k] for k in self.kw}
        self.on.update(self.kw)

    def __exit__(self, *_):
        self.on.update(self.old)


def archived(cell, d, t=None):
    receipt = load(d / "host/receipt.json")
    return B.score(t or B.task(cell), d.name, d, load(d / "cell.json")["master_commit"],
                   common.json_sha256(receipt["recipe"]))["label"]


def laws(n=1):
    """Attempt n with three drawn synthetic laws and cards on preview thresholds (no admission run)."""
    import gap_v3
    import preh2_law
    d = TMP / "attempts" / str(n)
    if not d.exists():
        d.mkdir(parents=True)
        common.write_json(d / "commit.json", dict(recipe=R4, commit=HEAD, host_sha256=dict(PRE2="x")))
        B.draw_laws(d, b"v8-test")
        for c in B.LAWS:
            doc = load(d / f"{c}.json")
            law = B.law_of(doc)
            card = B.card_for(law, doc["catalog"], d / f"{c}.json", d / "commit.json")
            made = preh2_law.preview(card, law, B.fresh(law)[1])["derivation"]
            card["thresholds"] = dict(gap_v3.thresholds_block(made), admitted=True)
            common.write_json(d / f"card-{c[-1]}.json", gap_v3._jsonable(card))
    return d


def fixture(t, card=None):
    return t.host[1](t.case, device="cpu", seed=0, recipe_name=R4, card=card or t.card, fixture_class=t.host[2])


def test_1_archived_labels():
    for name in ("t4_nash_v3_placement_v2", "t4_nash_v3_placement", "t4_nash_v3", "unified_v20"):
        assert archived("PRE2", RUNS / "preh2" / name) == "FAIL", name
    for cell, (_, _, where, _, _) in B.CELLS.items():
        assert archived(cell, RUNS / where / R4) == "PASS", cell


def test_2_wrong_law():
    import preh2_host
    t = B.task("law-1", laws())
    last = np.load(PRE2 / "exact-tables.npz")["step1200"]
    assert not preh2_host.joint_gate(t.scorer(t.id, last, common.table_sha256(last)), t.card)[0]
    refused(lambda: fixture(t, B.task("PRE2").card), "law", Exception)
    assert archived("PRE2", PRE2, t) == "INVALID"


def test_3_damaged_model():
    import h1_host
    import torch
    t = B.task("PRE2")
    f, saved = fixture(t), torch.load(PRE2 / "checkpoints/check_1200.pt", map_location="cpu", weights_only=False)
    for name in ("G", "prior"):
        getattr(f.trainer, name).load_state_dict(saved["trainer"]["models"][name])

    def passes():
        table = h1_host.served_table(f.trainer, 256)
        sha = common.table_sha256(table)
        return sha, sys.modules["preh2_host"].joint_gate(t.scorer(t.id, table, sha), t.card)[0]
    assert passes() == (common.table_sha256(np.load(PRE2 / "exact-tables.npz")["step1200"]), True)
    with torch.no_grad():
        list(f.trainer.G.parameters())[-1].add_(0.5)
    assert not passes()[1]


def test_4_wrong_inputs():
    def label(edit, table=None, cell_edit=lambda c: None, name="PRE2"):
        d = TMP / "edited" / R4
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(RUNS / B.CELLS[name][2] / R4, d, ignore=shutil.ignore_patterns("checkpoints"))
        receipt, cell = load(d / "host/receipt.json"), load(d / "cell.json")
        sha = common.json_sha256(receipt["recipe"])
        edit(receipt)
        if name == "PRE2":
            cell["receipt_sha256"] = common.write_json(d / "host/receipt.json", receipt)
        cell_edit(cell)
        if table:
            z = dict(np.load(d / "exact-tables.npz"))
            z["step1200"] = z["step1200"] + np.float32(1e-3)
            np.savez(d / "exact-tables.npz", **z)
            if table == "file sha follows":
                cell["tap_files_sha256"]["exact-tables.npz"] = common.sha256_file(d / "exact-tables.npz")
        common.write_json(d / "cell.json", cell)
        return B.score(B.task(name), R4, d, B.R4_COMMIT, sha)["label"]
    same, made, stream = lambda r: None, "reproducibility", B.task("PRE2").stream  # noqa: E731
    assert label(same) == label(same, name="R8H") == "PASS"
    assert label(same, name="R8H", cell_edit=lambda c: c["card"].update(file_sha256="0" * 64)) == "INVALID"
    for key in ("identity", "master_commit", "receipt_sha256"):
        assert label(same, cell_edit=lambda c: c.update({key: "0" * 64})) == "INVALID", key
    for status in ("BLOCKED", "PREREQ_FAIL"):
        assert label(same, cell_edit=lambda c: c.update(status=status)) == "BLOCKED"
    for edit in (lambda r: r["recipe"].update(lr=1.), lambda r: r.update(completed_updates=1150),
                 lambda r: r[made].update(batch_sequence_sha256=stream[1150]),
                 lambda r: r[made]["initial_models"].update({next(iter(r[made]["initial_models"])): "0" * 64})):
        assert label(edit) == "INVALID"
    for table in ("file sha stale", "file sha follows"):
        assert label(same, table) == "INVALID", table


def names(d):
    return [p.name for p in d.iterdir() if p.suffix != ".lock"]


def test_5_crashes():
    out, t = TMP / "crash/PRE2", B.task("PRE2")
    now = lambda: B.score(t, R4, out, B.R4_COMMIT, "")["label"]  # noqa: E731
    out.with_name("PRE2.tmp").mkdir(parents=True)
    assert now() == "INCOMPLETE"

    def boom(*_):
        raise ValueError("boom")
    with patched(run_line1d=boom):
        B.run_cell("PRE2", R4, out)
    assert now() == "ERROR" and not out.exists()
    with patched(run_line1d=lambda t, r, d: common.write_json(d / "cell.json", dict(status="COMPLETE", reason=None))):
        B.run_cell("PRE2", R4, out)
    assert names(out.parent) == ["PRE2"]
    for status in ("DIVERGED", "BLOCKED"):
        with patched(run_line1d=lambda t, r, d: common.write_json(d / "cell.json", dict(status=status, reason=None))):
            B.run_cell("PRE2", R4, TMP / status / "PRE2")
        assert names(TMP / status) == ["PRE2"]
    kept = (out / "cell.json").stat().st_mtime_ns
    with patched(run_line1d=boom):
        B.run_cell("PRE2", R4, out)
    assert names(out.parent) == ["PRE2"] and (out / "cell.json").stat().st_mtime_ns == kept
    runs, slow = [], TMP / "overlap/PRE2"

    def run(t, r, d):
        runs.append(1)
        time.sleep(.5)
        common.write_json(d / "cell.json", dict(status="COMPLETE", reason=None))
    with patched(run_line1d=run):                       # two overlapping runs of one cell: the second waits and skips
        both = [threading.Thread(target=B.run_cell, args=("PRE2", R4, slow)) for _ in range(2)]
        [x.start() for x in both]
        [x.join() for x in both]
    assert runs == [1] and names(slow.parent) == ["PRE2"]


def test_5b_a_diverged_run_is_a_fail():
    import torch
    t, out = B.task("PRE2"), TMP / "nan/PRE2"

    class Damaged(t.host[2]):
        def step(self):
            made = super().step()
            if self.completed_steps == 60:
                with torch.no_grad():
                    list(self.trainer.G.parameters())[-1].fill_(float("nan"))
            return made
    t.host = *t.host[:2], Damaged
    with patched(task=lambda *_: t):
        B.run_cell("PRE2", R4, out)
    s = B.score(t, R4, out, HEAD, B.recipe_info(R4)["host_sha256"]["PRE2"])
    assert load(out / "cell.json")["status"] == "DIVERGED" and s["label"] == "FAIL", s


def test_5c_replay_and_main():
    base = TMP / "replay"
    common.write_json(base / "replay.json", dict(equal=True, commit="0" * 40))
    with patched(BASE=base, rehearsal=lambda: HEAD):
        refused(B.replay, "already fixed")

        def boom():
            raise ValueError("boom")
        with patched(replay=boom):
            sys.argv[1:] = ["replay"]
            assert B.main() == 1                                       # and no traceback


def test_6_commit_and_holdout_refusals():
    """r4 plays the candidate here: B.R4 is patched to another name."""
    base = TMP / "six"
    d, port = base / "runs" / HEAD[:9] / R4, base / "port.json"
    d.mkdir(parents=True)
    shutil.copyfile(REPLAY / "arm.json", d / "arm.json")
    go = lambda: B.commit(R4, **TSA)  # noqa: E731
    with patched(BASE=base, PAGE=base, PORT=port, CA=TSA["cafile"]):
        refused(go, "r4 already failed")
        refused(lambda: B.dev(R4, B.R4_PARENT), "step 0 only")
        with patched(R4="t4_nash_v3"):
            with patched(MAX_ARMS=1):
                refused(lambda: B.dev("t4_nash_v3_placement", "t4_nash_v3"), "exist already")
            refused(go, "no equal replay")
            common.write_json(port, dict(equal=True, commit=HEAD))
            refused(go, "not PASS")                                    # cells missing
            for cell in B.CELLS:
                (d / cell).symlink_to(REPLAY / cell)
            arm = load(d / "arm.json")
            for key in ("sha256", "commit"):
                common.write_json(d / "arm.json", dict(arm, **{key: "0" * 40}))
                refused(go, "another recipe or commit")
            common.write_json(d / "arm.json", arm)
            (d / "PRE1").unlink()
            (d / "PRE1").symlink_to(REPLAY / "PRE2")
            refused(go, "'PRE1': 'INVALID'")                            # stored PASS, not PASS when re-scored
            (d / "PRE1").unlink()
            (d / "PRE1").symlink_to(REPLAY / "PRE1")
            with patched(git=lambda *a, git=B.git: "lib/x.py" if a[0] == "diff" else git(*a)):
                refused(go, "touches a task host")
            (base / "attempts/2").mkdir(parents=True)
            refused(go, "have a gap")
            (base / "attempts/2").rmdir()
            go()
            one = base / "attempts/1"
            before = {p.name: p.read_bytes() for p in one.iterdir()}
            refused(go, "unfinished")
            old = dict(finished=True, attempt=1, nameless_sha256=B.recipe_info(R4)["nameless_sha256"], recipe_finished=True)
            with patched(attempt=lambda _: old):
                refused(go, "already has a holdout FAIL")               # compared without the name
            with patched(CA=ROOT_CA):
                refused(lambda: B.holdout(1), "does not verify", B.preh2_tsa.TSAError)
                refused(B.page, "does not verify", B.preh2_tsa.TSAError)
            doc = load(one / "commit.json")
            for change, why in ((dict(code_map=lambda: dict(doc["harness"], x=1)), "harness files changed"),
                                (dict(boot=lambda: "0" * 40), "HEAD is not"),
                                (dict(recipe_info=lambda _: dict(sha256="0")), "the recipe changed")):
                with patched(**dict(dict(code_map=lambda: doc["harness"]), **change)):
                    refused(lambda: B.holdout(1), why)
            assert before == {p.name: p.read_bytes() for p in one.iterdir()}
            (one / "commit.tsr").unlink()                               # a lost token after a law: never restamped
            common.write_json(one / "law-1.json", {})
            refused(go, "unfinished")
            (one / "law-1.json").unlink()
            (one / "commit.tsr").write_bytes(before["commit.tsr"])
    SEEN["page"] = base


def test_7_seeds_exclusions_blocked():
    secrets, base = [], TMP / "seven"
    with patched(BASE=base, CA=TSA["cafile"], run_attempt=lambda d, s: secrets.append(s), page=lambda: None):
        for n, recipe in ((1, "a"), (2, "b"), (3, "a")):              # 1 and 3: one commitment, two tokens
            B.stamp(base / f"attempts/{n}", dict(recipe=recipe), **TSA)
            B.holdout(n)
    assert len(set(secrets)) == 3 and secrets[0][:32] == secrets[2][:32] != secrets[1][:32]
    d = laws()
    docs = [load(d / f"{c}.json") for c in B.LAWS]
    assert [x["seed"] for x in docs] == [hashlib.sha256(b"v8-test" + bytes([i])).hexdigest() for i in (1, 2, 3)]
    names = set(B.exclusions(2))
    want = {"pre2", *(x["name"] for x in docs)}
    assert want | {w + "_mirror" for w in want} <= names and len(names) == 2 * len(want) + 6, sorted(names)
    assert {docs[0]["name"], docs[1]["name"] + "_mirror"} <= set(docs[2]["excluded"])
    two = TMP / "blocked/attempts/1"
    shutil.copytree(d, two)
    card = load(two / "card-2.json")
    card["thresholds"]["admitted"] = False
    common.write_json(two / "card-2.json", card)

    def never(*_):
        raise AssertionError("a candidate cell ran")
    with patched(BASE=two.parents[1], unchanged=lambda _: None, run_cells=never):
        B.run_attempt(two, b"v8-test")
        a = B.attempt(two)
        doc = load(two / "law-1.json")
        common.write_json(two / "law-1.json", dict(doc, formula="edited"))
        refused(lambda: B.run_attempt(two, b"v8-test"), "not the law this seed draws")
    assert {s["label"] for s in a["cells"].values()} == {"BLOCKED"} and a["outcome"] == "NOT CONFIRMED"


def test_8_fresh_cards():
    d, pre2, hashes = laws(), B.task("PRE2").card, set()
    follows = {"law", "gates", "witness", "defects", "catch_map", "evaluator", "host", "declared_law_check", "draw",
               "information_barrier", "thresholds"}
    for c in B.LAWS:
        t = B.task(c, d)
        assert {k for k in t.card if t.card[k] != pre2[k]} <= follows
        assert {k for k in t.card["host"] if t.card["host"][k] != pre2["host"][k]} == {"runner", "runner_sha256", "case"}
        assert [sys.modules["gap_v3"].gate_key(g) for g in t.card["gates"]] == [
            sys.modules["gap_v3"].gate_key(g) for g in pre2["gates"]]
        f = fixture(t)
        f.step()
        hashes.add(f.batch_sequence_sha256)
    assert len(hashes) == 3 and B.task("PRE2").stream[1] not in hashes


def test_8b_practice():
    """X practises after r4, on sets T and U of two laws; index 1 is not admitted and index 2 not drawn."""
    import preh2_draw as D
    base, draw, run_cells = TMP / "practice", D.draw, B.run_cells
    left, admitted = "PASS FAIL PASS ERROR FAIL".split(), []
    d, x = base / "practice/T", "t4_nash_v3"
    scores = d / f"scores-{HEAD[:9]}-{x}.json"
    info, go = B.recipe_info(x), lambda s, recipe=x: B.practice(recipe, s)
    seeds = [hashlib.sha256(b"competent-baseline/v8/practice-" + b"T" + b"|" + str(i).encode()) for i in (1, 2, 3, 4)]
    fake = lambda label: lambda _: {c: dict(label=label, reason=None) for c in B.CELLS}  # noqa: E731

    def cells(names, recipe, root):
        if recipe == "-":                                              # the real admission, in its own processes
            admitted.extend(names)
            return run_cells(names, recipe, root)
        for c in names:
            B.run_cell(c, recipe, root / c)
    common.write_json(d / "card-1.json", dict(thresholds=dict(admitted=False)))
    done = lambda t, r, out: common.write_json(out / "cell.json", dict(status="COMPLETE", reason=None))  # noqa: E731
    with patched(BASE=base, PAGE=base, SETS=("T", "U"), SET_SIZE=2, PORT=base / "port.json", CA=TSA["cafile"],
                 dev_scores=fake("PASS"), score=lambda *a: dict(label=left.pop(0), reason=None), run_cells=cells,
                 run_line1d=done), patched(D, draw=lambda seed, *a, **kw: dict(
                draw(seed, *a, **kw), **(dict(status="NO_LAW") if seed == seeds[1].digest() else {}))):
        refused(lambda: go("U", R4), "r4 runs on set T only")
        refused(lambda: go("T"), "no dev cells")
        assert [p.name for p in d.iterdir()] == ["card-1.json"]         # a refusal draws nothing
        go("T", R4)                                                    # needs no dev cells, is not the set's candidate
        common.write_json(base / "runs" / HEAD[:9] / x / "arm.json", dict(
            load(REPLAY / "arm.json"), recipe=x, sha256=info["sha256"], nameless_sha256=info["nameless_sha256"]))
        with patched(dev_scores=fake("FAIL")):
            refused(lambda: go("T"), "not PASS")
        refused(lambda: go("U"), "set T has no candidate yet")
        with patched(run_cells=None):
            refused(lambda: go("T"), "not callable", TypeError)        # a crash leaves the set taken
        with patched(recipe_info=lambda _: dict(info, nameless_sha256="0")):
            refused(lambda: go("T"), "set T already has its candidate")
        card = load(d / "card-3.json")
        card["host"]["runner_sha256"] = "0" * 64                       # admitted by an older bench.py
        common.write_json(d / "card-3.json", card)
        go("T")
        fixture(B.task("law-3", d))
        assert card["draw"]["rule_receipt"].endswith("law-3.json")
        assert B.practice_result(load(scores)) == f"{x} unfinished (set T)"   # PASS and ERROR
        go("T")                                                        # scores only the ERROR again
        assert left == [] and admitted == ["card-3.json", "card-4.json"]
        laws, four = [load(d / f"law-{i}.json") for i in (1, 2, 3, 4)], {"h1", "proxy", "preh1", "pre2"}
        assert [y["seed"] for y in laws] == [y.hexdigest() for y in seeds]
        assert all(set(y["excluded"]) == four | {n + "_mirror" for n in four} for y in laws)
        common.write_json(d / f"scores-{'0' * 9}-{x}.json", dict(load(scores), commit="0" * 40, laws=[]))   # killed
        common.write_json(base / "port.json", dict(equal=True, commit=HEAD))
        B.commit(x, **TSA)                                             # a practice FAIL stops nothing
        made = load(base / "attempts/1/commit.json")["practice"]
        assert [y["status"] for y in made["T"]["laws"]] == ["NOT_ADMITTED", "NO_LAW", "ADMITTED", "ADMITTED"]
        assert [[(y["law"], y["label"]) for y in r["laws"]] for r in made["T"]["runs"]] == [
            [], *[[("v8-T-3", "PASS"), ("v8-T-4", "FAIL")]] * 2]
        shutil.rmtree(d / "runs")                                      # losing bulk files loses no label
        common.write_json(base / "attempts/1/result.json", {c: dict(
            label="PASS", reason=None, terminal_passes=5, law=c, law_sha256="x", formula="f") for c in B.LAWS})
        with patched(V8=base):
            B.page()
    text, page = (base / "leaderboard.md").read_text(), load(base / "leaderboard.json")
    assert page["practice"] == made and page["attempts"][0]["outcome"] == "CONFIRMED"
    assert B.PRACTISED.format(results=f"{x} passed 1 of 2 (set T); {x} unfinished (set T)") + " It then passed" in text
    for y in (x, R4):
        assert f"| T | {y} | {HEAD[:9]} | {y} passed 1 of 2 (set T) | v8-T-4 FAIL |" in text
    assert f"| T | {x} | {'0' * 9} | {x} unfinished (set T) | - |" in text


def test_9_outcomes_page_and_hidden_blocks():
    d, text = laws(), (B.V8 / "PROTOCOL.md").read_text()
    flat = lambda s: " ".join(s.replace("\n>", " ").split())  # noqa: E731
    assert flat(B.CLAIM.format(n="n", recipe="X", sha="sha", commit="C", time="T", earlier="n-1", arms="m",
                               practice="")) in flat(text)
    assert flat(B.PRACTISED.format(results="X passed a of 20 (set s)")) in flat(text)
    B.preh2_tsa.timestamp(common.sha256_file(d / "commit.json"), d / "commit.tsr", **TSA)
    B.CA = TSA["cafile"]
    for labels, outcome in (("PASS PASS PASS", "CONFIRMED"), ("PASS FAIL PASS", "FAIL"), ("FAIL ERROR PASS", "FAIL"),
                            ("PASS INVALID PASS", "NOT CONFIRMED"), ("PASS PASS INCOMPLETE", "NOT CONFIRMED")):
        left = labels.split()
        with patched(score=lambda *a: dict(label=left.pop(0), reason=None, terminal_passes=5)):
            a = B.attempt(d)
            assert a["outcome"] == outcome and a["finished"] == (not {"ERROR", "INCOMPLETE"} & set(labels.split())), labels
    common.write_json(d / "invalid.json", {"law-1": "test"})
    with patched(score=lambda *a: dict(label="FAIL", reason=None, terminal_passes=0)):
        a = B.attempt(d)
        assert a["cells"]["law-1"]["label"] == "INVALID" and a["cells"]["law-1"]["was"] == "FAIL" and a["recipe_finished"]
    (d / "invalid.json").unlink()
    ran, left = [], ["PASS", "FAIL", "ERROR"]
    with patched(unchanged=lambda _: None, run_cells=lambda cells, *_: ran.extend(cells),
                 score=lambda *a: dict(label=left.pop(0), reason=None, terminal_passes=5)):
        B.run_attempt(d, b"v8-test")
    assert ran == list(B.LAWS) and sorted(load(d / "result.json")) == ["law-1", "law-2"]
    with patched(score=lambda *a: dict(label="INVALID", reason="tables gone")):
        a = B.attempt(d)                                               # a recorded label is not scored again
        assert [s["label"] for s in a["cells"].values()] == ["PASS", "FAIL", "INVALID"] and a["recipe_finished"]
    base = SEEN["page"]
    (base / "superseded").mkdir()
    old = {"md": b"old page", "json": b'{"schema": "v6.1"}'}
    for e in old:
        (base / f"leaderboard.{e}").write_bytes(old[e])
    with patched(V8=base, BASE=base, PAGE=base):                       # the real page, not the rehearsal one
        B.page()
        text = (base / "leaderboard.md").read_text()
        assert "NOT CONFIRMED (unfinished)" in text and f"| {R4} | {B.R4_PARENT} |" in text
        for labels, claimed in (("PASS PASS PASS", True), ("PASS FAIL PASS", False), ("PASS PASS INVALID", False)):
            common.write_json(base / "attempts/1/result.json", {c: dict(
                label=x, reason=None, terminal_passes=5, law=c, law_sha256="x", formula="f")
                for c, x in zip(B.LAWS, labels.split())})
            B.page()
            text = (base / "leaderboard.md").read_text()
            assert ("choose it. It then passed all three fresh laws" in text) == claimed, labels   # not practised
    assert old == {e: (base / f"superseded/leaderboard-v6.1.{e}").read_bytes() for e in old}
    for root in (TMP, B.V8 / "rehearsal"):
        for p in (p for p in root.rglob("*") if p.suffix in (".json", ".log", ".jsonl")):
            assert not re.search(r'"(criteria|detail)"\s*:', p.read_text()), p


if __name__ == "__main__":
    for name, f in [(k, v) for k, v in list(globals().items()) if k.startswith("test_")]:
        started = time.time()
        f()
        print(f"{name}: ok, {time.time() - started:.0f} s", flush=True)
    shutil.rmtree(TMP)
    print("all tests passed")
