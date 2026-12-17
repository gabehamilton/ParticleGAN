"""H1 byte-identity of the v5 harness (critique I5): byte copies, common by AST and by fresh-process values, a battery
differential of exact_eval.score_table(ID_H1) between v4 and v5, run_h1 scope, and the v3/v4 trees untouched."""
import ast
import difflib
import json
import subprocess
import sys

import numpy as np
import pytest

import common
import gap_v3
import h1_host

O, V4, V5 = common.O, common.V4_ARCHIVE, common.V5
COPIES = {"lib/exact_eval.py": "921a7adc", "lib/line3_law.py": "ae325762", "lib/tables.py": "8cef1393",
          "lib/h1_host.py": "87d8a196", "lib/gap_v3.py": "057b3fd5", "lib/served_pins.py": "99b327f4",
          "controls/capacity.py": "fa68cd4c"}
# Names the copied modules read from common (AST of the copies, checked below) whose v5 VALUE differs by design.
VALUE_CHANGES = {"V3": "harness root: runs/ and logs/ of the copies go to v5 instead of v4"}
# Top-level assignments that differ from v4 (value or new) and functions that are new or changed.
ASSIGN_CHANGED = {"POLICY_PATH", "POLICY_SCHEMA", "DECL_DIR"}
ASSIGN_ADDED = {"V5", "V4_ARCHIVE", "MANIFEST_SCHEMA_V5", "MANIFEST_SCHEMA", "PREH1_DIR", "PREH1_STEP_B",
                "PREH1_MANIFEST_SCHEMA", "PREH1_LEDGER", "ID_PREH1"}
FUNC_SCHEMA_SWAP = {"bound_policy_checkout", "freeze_chain"}     # MANIFEST_SCHEMA_V4 -> MANIFEST_SCHEMA only
FUNC_ADDED = {"configure_from_preh1"}


def _sha(p):
    return common.sha256_file(p)


def test_byte_copies_equal_v4_and_the_h1_card_bindings():
    for rel, prefix in COPIES.items():
        assert (V5 / rel).read_bytes() == (V4 / rel).read_bytes() and _sha(V5 / rel).startswith(prefix), rel
    card = json.loads((V4 / "declarations" / f"{common.ID_H1}.json").read_text())
    assert card["evaluator"]["file_sha256"] == _sha(V5 / "lib" / "exact_eval.py")
    assert card["host"]["module_sha256"] == _sha(V5 / "lib" / "h1_host.py")
    for rel, sha in card["witness_code_sha256"].items():
        assert _sha(V5 / "lib" / rel.split("/")[-1]) == sha


def _top(path):
    tree = ast.parse(path.read_text())
    funcs, assigns = {}, {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            funcs[node.name] = ast.dump(node)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                for n in ([t] if isinstance(t, ast.Name) else getattr(t, "elts", [])):
                    assigns[n.id] = ast.dump(node.value)
    return funcs, assigns


def test_common_ast_allows_only_the_listed_differences():
    f4, a4 = _top(V4 / "lib" / "common.py")
    f5, a5 = _top(V5 / "lib" / "common.py")
    assert set(f5) - set(f4) == FUNC_ADDED and set(f4) <= set(f5)
    for name in f4:
        want = f4[name].replace("'MANIFEST_SCHEMA_V4'", "'MANIFEST_SCHEMA'") if name in FUNC_SCHEMA_SWAP else f4[name]
        assert f5[name] == want, name
    assert set(a5) - set(a4) == ASSIGN_ADDED and set(a4) <= set(a5)
    assert {n for n in a4 if a4[n] != a5[n]} == ASSIGN_CHANGED


def test_names_used_by_the_copies_are_unchanged():
    used = set()
    for rel in COPIES:
        for node in ast.walk(ast.parse((V5 / rel).read_text())):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "common":
                used.add(node.attr)
    f4, a4 = _top(V4 / "lib" / "common.py")
    assert used <= set(f4) | set(a4) | {"MASTER", "MASTER_COMMIT", "MASTER_COMMIT_FULL"}
    assert not used & (ASSIGN_CHANGED | FUNC_SCHEMA_SWAP | ASSIGN_ADDED | FUNC_ADDED)
    assert used & set(VALUE_CHANGES) == {"V3"}


VALUES = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import common
import numpy as np
names = sys.argv[2].split(",")
T = np.arange(512, dtype=np.float32).reshape(256, 2) / 7
out = {n: repr(getattr(common, n)) for n in names if not callable(getattr(common, n))}
out["table_sha256"] = common.table_sha256(T)
out["json_sha256"] = common.json_sha256({"a": [1, 2.5, None], "b": "x"})
out["sha256_bytes"] = common.sha256_bytes(b"abc")
print(json.dumps(out, sort_keys=True))
"""


def _fresh(code, *args):
    r = subprocess.run([sys.executable, "-B", "-c", code, *map(str, args)], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_common_values_in_fresh_processes():
    names = ["ROWS", "TABLE_DTYPE", "CHECKS", "TERMINAL", "SEED", "ID_R8A", "ID_R8H", "ID_G1D", "ID_H1", "ID_PROXY",
             "OUTCOMES", "NUMERICAL_FAIL_STATUSES", "CARRIED_SOURCE_COMMIT", "SOURCE_DIRS", "MANIFEST_SCHEMA_V4",
             "DEFAULT_RECIPE_EXPECTED", "MASTER_CASE", "O"]
    v4 = _fresh(VALUES, V4 / "lib", ",".join(names))
    v5 = _fresh(VALUES, V5 / "lib", ",".join(names))
    assert v4 == v5


BATTERY = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import numpy as np
import common, exact_eval
T = np.ascontiguousarray((np.random.default_rng(20261216).normal(0, 1.7, (256, 1))).astype("<f4"))
sha = common.table_sha256(T)
m = exact_eval.score_table(common.ID_H1, T, sha)
print(json.dumps(dict(sha=sha, file=exact_eval.__file__, m=json.loads(json.dumps(m, default=repr, sort_keys=True)))))
"""


def test_battery_differential_h1_scoring_v4_vs_v5():
    """A fixed random 256x1 table (not a law-derived table) through the v4 and v5 H1 scoring path."""
    a, b = _fresh(BATTERY, V4 / "lib"), _fresh(BATTERY, V5 / "lib")
    assert str(V4) in a["file"] and str(V5) in b["file"]
    assert a["sha"] == b["sha"] and a["m"] == b["m"] and a["m"]["identity"] == common.ID_H1


ALLOWED_RUN_H1_HUNKS = ("LOCK", "lock", "verify_selection", "V4_", "V5", "v5")


def test_run_h1_scope():
    """v5 has no run_h1 in stage P. If it is added later, its diff from v4 may touch only the lock chain and
    verify_selection (critique I5 (3))."""
    path = V5 / "run" / "run_h1.py"
    if not path.exists():
        assert not (V5 / "confirmation").exists()
        return
    diff = difflib.unified_diff((V4 / "run" / "run_h1.py").read_text().splitlines(), path.read_text().splitlines(),
                                lineterm="", n=0)
    changed = [ln for ln in diff if ln[:1] in "+-" and not ln.startswith(("+++", "---")) and ln[1:].strip()]
    assert all(any(t in ln for t in ALLOWED_RUN_H1_HUNKS) for ln in changed), changed


def test_h1_card_validates_and_v3_v4_trees_untouched():
    card = json.loads((V4 / "declarations" / f"{common.ID_H1}.json").read_text())
    assert gap_v3.card_state(card)[0] == "ADMITTED" and h1_host.validate_card(card) is card
    for decl, schema in ((V4 / "declarations", common.MANIFEST_SCHEMA_V4), (common.V3_ARCHIVE / "declarations", None)):
        man, _ = common.bound_manifest(decl, schema)
        for sect in ("files", "bound_code"):
            for key, sha in (man.get(sect) or {}).items():
                assert _sha(O / key) == sha, key
    man_b, _ = common.bound_manifest(V4 / "declarations" / "step-B", common.MANIFEST_SCHEMA_V4)
    for sect in ("files", "bound_code", "owner_documents"):
        for key, sha in (man_b.get(sect) or {}).items():
            assert _sha(O / key) == sha, key
    assert not list(V4.rglob("__pycache__"))
    since = (common.PREH1_DIR / "draw" / "RULE-RECEIPT.json").stat().st_mtime    # v3 has pre-existing Dec-15 caches
    assert not [p for p in common.V3_ARCHIVE.rglob("*") if p.stat().st_mtime > since]


@pytest.mark.parametrize("module", ["preh1_law", "preh1_host"])
def test_import_order_leaves_h1_unchanged(module):
    code = (f"import sys; sys.path.insert(0, {str(V5 / 'lib')!r}); import common; "
            f"common.configure(*{list(__import__('conftest').FIXTURE)!r}); common.ensure_master_on_path(); "
            f"import {module}, line3_law, exact_eval, json; "
            "print(json.dumps([line3_law.DECLARED.sha256(), sorted(exact_eval.EXACT_IDENTITIES)]))")
    h1, ids = _fresh(code)
    assert h1 == "28f1801672655807c9c07b583da8e63535cb3bd8faeb09bb3193b9040ee93ad4"
    assert ids == sorted([common.ID_R8A, common.ID_R8H, common.ID_H1])
