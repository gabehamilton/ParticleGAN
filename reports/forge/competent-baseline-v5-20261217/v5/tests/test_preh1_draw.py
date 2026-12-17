"""Rule preh1-law-draw-v1 on SYNTHETIC seeds only (the owner seed is used once, by `preh1_draw.py --draw`).

Covers: the menus, the exact integer index, fixed-stride determinism, the look-alike controls (H1 itself, mirrored
H1 and a proxy twin are rejected as "distinct"), every accepted synthetic law re-checked independently, the defect
catalog builds on every accepted law, and the order guards (no draw without a rule receipt, no re-declaration after
a draw, no overwrite of a draw result).
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.dont_write_bytecode = True
LIB = Path(__file__).resolve().parents[1] / "lib"
sys.path.insert(0, str(LIB))
import preh1_draw as D  # noqa: E402

SEEDS = [hashlib.sha256(b"synthetic-preh1-seed-%d" % i).digest() for i in range(12)]
H1_SPEC = dict(families=["normal", "uniform", "laplace"], params_c=[[-200, 30], [20, 100], [260, 12]],
               masses_pct=[50, 30, 20], cores_c=[[-320, -80], [18, 102], [188, 332]], boundaries_c=[-30, 146])


@pytest.fixture(scope="module")
def refs():
    return D.references()


@pytest.fixture(scope="module")
def results(refs):
    return [D.draw(s, refs) for s in SEEDS]


def test_menus_and_index():
    assert len(D.ORDERS) == 4 and D.H1_ORDER not in D.ORDERS and D.H1_ORDER[::-1] not in D.ORDERS
    assert all(sorted(o) == sorted(D.FAMILIES) for o in D.ORDERS)
    assert len(D.MASS_MENU) == 24 and all(sum(m) == 100 and len(set(m)) == 3 and min(m) >= 20 for m in D.MASS_MENU)
    assert (20, 30, 50) not in {tuple(sorted(m)) for m in D.MASS_MENU}
    assert D.idx(0, 7) == 0 and D.idx(2 ** 64 - 1, 7) == 6 and D.idx(2 ** 63, 4) == 2
    assert D.stream(SEEDS[0], 5) == D.stream(SEEDS[0], 5) != D.stream(SEEDS[1], 5)


def test_fixed_stride_and_determinism(refs):
    a, b = D.propose(SEEDS[0], 3), D.propose(SEEDS[0], 3)
    assert a == b
    assert a[2]["r_hex"] == [f"{D.stream(SEEDS[0], 24 + t):016x}" for t in range(8)]
    assert D.json_sha256(D.draw(SEEDS[0], refs)) == D.json_sha256(D.draw(SEEDS[0], refs))


def test_lookalike_controls_are_rejected(refs):
    reasons, v = D.evaluate(H1_SPEC, refs)
    assert "distinct" in reasons and v["ks"]["h1"] < 1e-12
    mirror = dict(families=H1_SPEC["families"][::-1], params_c=[[-260, 12], [-100, -20], [200, 30]],
                  masses_pct=[20, 30, 50], cores_c=[[-332, -188], [-102, -18], [80, 320]], boundaries_c=[-146, 30])
    assert "distinct" in D.evaluate(mirror, refs)[0]
    twin = dict(families=["uniform", "normal", "laplace"], params_c=[[-330, -270], [-150, 15], [200, 20]],
                masses_pct=[25, 35, 40], cores_c=[[-332, -268], [-210, -90], [80, 320]], boundaries_c=[-239, -5])
    r, v = D.evaluate(twin, refs)
    assert "distinct" in r and any(t[1] == "proxy" for t in v["twins"])


def test_every_accepted_synthetic_law_meets_every_criterion(results, refs):
    for r in results:
        assert r["status"] == "ACCEPTED"
        spec = r["spec"]
        assert D.evaluate(spec, refs)[0] == []
        law = D.law_of(spec)
        assert min(law.alloc) >= 40 and sum(law.alloc) == 256
        assert D.WINDOW_C[0] <= spec["cores_c"][0][0] and spec["cores_c"][-1][1] <= D.WINDOW_C[1]
        assert tuple(spec["families"]) in D.ORDERS and "uniform" in spec["families"]
        assert max(law.masses) / min(law.masses) >= 1.5 and r["criteria"]["width_ratio"] >= 1.5
        assert min(r["criteria"]["ks"].values()) >= 0.20 and r["criteria"]["twins"] == []
        assert r["criteria"]["tail_mass"] <= 0.5 / 256 and r["criteria"]["leak_mass"] <= 0.5 / 256
        for j, why in r["rejected"]:
            assert why in ("span", "rows", "masses", "widths", "cells", "tails", "edges", "distinct")


def test_derived_catalog_mirrors_h1_rules(results):
    import tables
    for r in results:
        spec, d = r["spec"], r["derived"]
        law = D.law_of(spec)
        assert set(d["catch_map"]) == {"mass_tv<=", "min_mass_ratio>=", "comp_w1<=", "comp_ks<=", "outlier_mass<=",
                                       "mix_ks<="}
        assert sorted(n for v in d["catch_map"].values() for n in v) == sorted(d["defects"])
        tv = d["defects"]["tv0.10"]["params"]["masses"]
        assert math.isclose(sum(tv), 1.0) and math.isclose(0.5 * sum(abs(a - b) for a, b in zip(tv, law.masses)), .1)
        drop = d["defects"][f"collapse_k{law.masses.index(min(law.masses))}"]["params"]["drop"]
        assert law.masses[drop] == min(law.masses)
        uni = spec["families"].index("uniform")
        blur = d["defects"]["edge_blur"]["params"]
        assert blur["k"] == uni and math.isclose(blur["s"], 0.1 * (law.components[uni].b - law.components[uni].a))
        assert not law.in_core(np.array([d["damage_x"]]))[0]
        assert d["comp_ks_eps_g"] == 1 / (2 * min(law.alloc))
        for name, s in [("witness", d["witness"]), *d["defects"].items()]:
            T = tables.build(s, law=law, rows=256)
            assert T.shape == (256, 1) and np.isfinite(T).all()


def test_order_guards(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "RULE_RECEIPT", tmp_path / "RULE-RECEIPT.json")
    monkeypatch.setattr(D, "RESULT", tmp_path / "draw-result.json")
    monkeypatch.setattr(D, "LOG", tmp_path / "draw.log")
    with pytest.raises(SystemExit, match="no RULE-RECEIPT"):
        D.run_draw()
    D.declare_rule({"synthetic": True})
    assert json.loads(D.RULE_RECEIPT.read_text())["code"] == D._code()
    with pytest.raises(SystemExit, match="never overwritten"):
        D.declare_rule({})
    D.RESULT.write_text("{}")
    with pytest.raises(SystemExit, match="ran once"):
        D.run_draw()
    with pytest.raises(SystemExit, match="cannot be re-declared"):
        D.declare_rule({})
