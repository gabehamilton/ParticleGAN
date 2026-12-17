"""Declared deterministic draw of the pre-H1 law `api-line1d-preh1-exact` (rule preh1-law-draw-v1).

Binding: placement/design/OWNER-DECISIONS-v4-followup-2026-12-16.md (sha256 82173df1...): a NEW pre-registered 1-D
identity, frozen with admitted thresholds before any placement-v2 run. Design: placement/preh1/DESIGN.md section 2.

Order (enforced): this file is written and tested on SYNTHETIC seeds only; `--declare-rule` hashes it into
v5/preh1/draw/RULE-RECEIPT.json; `--draw` refuses unless that receipt binds this exact file, then draws ONCE with the
owner seed and refuses to overwrite draw-result.json. The rule is never edited after the draw.

Reads (read only): line3_law.py and tables.py (byte copies bound by the v4 step-C manifest; sha-checked), the H1 law
PARAMETERS (line3_law.DECLARED, sha-checked against the H1 card) and the frozen v4 proxy card's law block, both only
to reject look-alikes. No H1 reference, witness, derivation or threshold and no candidate result is read. Nothing
here scores a table against a gate or derives a threshold.

Rule (all lengths in integer hundredths, "c"; every value is exact on a 0.01 grid except the two uniform-derived
stray targets, which are rounded half-even to 0.01):
  stream    r_i = first 8 bytes (big-endian) of sha256(DOMAIN | seed | i as 8 bytes); idx(r, n) = (r * n) >> 64
  attempt j consumes r_{8j} .. r_{8j+7} (fixed stride, so a rejection never shifts later attempts):
    r0 family order   ORDERS[idx(r0, 4)]: permutations of {laplace, normal, uniform}, minus H1's order and its mirror
    r1 masses (%)     MASS_MENU[idx(r1, 24)]: multiples of 5 in [20, 55], pairwise distinct, sum 100, not {50,30,20}
    r2-r4 widths      SD_MENU_C[idx(r, 15)] per position: target sd s; normal sd = s, uniform width
                      w = round(sqrt(12) s), laplace b = round(s / sqrt(2))
    r5, r6 gaps       40 + idx(r, 81): the two empty gaps between adjacent cores, 0.40 .. 1.20
    r7 placement      core 0 starts at -360 + idx(r7, 720 - T + 1), T = core widths + gaps (reject "span" if T > 720)
  cores (H1's rule): normal mean +- 4 sd, uniform [lo - 0.02, hi + 0.02], laplace loc +- 6 b
  boundaries b_k = floor((core_k.hi + core_k+1.lo) / 2)
Rejection criteria (declared before the draw; the first failing one is recorded per attempt):
  span      T <= 720 (cores inside [-3.60, 3.60], the H1 support scale)
  rows      allocate(masses, 256) gives every component >= 40 rows
  masses    pairwise |m_i - m_j| >= .05 and max/min >= 1.5 (unequal masses)
  widths    max sd / min sd >= 1.5 (mixed widths)
  cells     every gap >= 0.40; each core inside its own cell; law mass outside its own cell <= 0.5/256
  tails     law mass outside every core <= 0.5/256; every float32 witness row in its own cell and core
  edges     witness + 12 defects build; every float32 row >= 1e-6 from every edge; stray targets outside every core;
            bridge targets in their own cell, outside every core
  distinct  KS(law cdf, ref cdf) >= .20 for ref in {H1, mirror H1, v4 proxy, mirror proxy}; no twin component
            (same family, |d mean| < .30 and |ln sd ratio| < ln 1.3) among those references' components
The defect catalog mirrors H1's 12 defects with law-relative parameters (declared here, resolved by the draw).
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import platform
import sys
import time
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
V5 = HERE.parent
O = V5.parent
V4_LIB = O / "v4" / "lib"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
try:                                   # v5 byte copies once they exist
    import line3_law  # noqa: E402
    import tables  # noqa: E402
except ImportError:                    # before the v5 build: the bound v4 modules (read only)
    sys.path.insert(0, str(V4_LIB))
    import line3_law  # noqa: E402
    import tables  # noqa: E402

RULE_ID = "preh1-law-draw-v1"
IDENTITY = "api-line1d-preh1-exact"
SEED_DOC = O / "placement" / "design" / "OWNER-DECISIONS-v4-followup-2026-12-16.md"
SEED_SHA256 = "82173df1b31b1292350c2afe259e82c2a126a8725c8a66b5d691ebc905e003a1"
DOMAIN = b"competent-baseline/" + RULE_ID.encode() + b"|"
CODE_SHA256 = {"line3_law.py": "ae32576284aabe146a5525543b49348afa8010a4301e1ced9b5ed8bb7fc513d9",
               "tables.py": "8cef1393c15b7942b89bbc919fa6f6a7bde9814b2fdb52ba2a76fb2019a95522"}
H1_LAW_SHA256 = "28f1801672655807c9c07b583da8e63535cb3bd8faeb09bb3193b9040ee93ad4"   # H1 card declared_law_check
PROXY_CARD = O / "v4" / "declarations" / "api-line1d-proxy-exact.json"
PROXY_CARD_SHA256 = "5535d6364131df8754cf3c0343bc17ce641df234892b251b787e32740df8f6f9"  # v4 step-C manifest entry
DRAW_DIR = V5 / "preh1" / "draw"
RULE_RECEIPT = DRAW_DIR / "RULE-RECEIPT.json"
RESULT = DRAW_DIR / "draw-result.json"
LOG = V5 / "logs" / "preh1-draw.log"

ROWS = 256
STRIDE = 8
MAX_ATTEMPTS = 10000
FAMILIES = ("laplace", "normal", "uniform")
H1_ORDER = ("normal", "uniform", "laplace")
ORDERS = tuple(p for p in itertools.permutations(FAMILIES) if p not in (H1_ORDER, H1_ORDER[::-1]))
MASS_MENU = tuple(sorted(p for p in itertools.product(range(20, 56, 5), repeat=3)
                         if sum(p) == 100 and len(set(p)) == 3 and sorted(p) != [20, 30, 50]))
SD_MENU_C = (12, 13, 14, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 40, 45)
GAP_MIN_C, GAP_SPAN = 40, 81
WINDOW_C = (-360, 360)
UNIFORM_PAD_C, NORMAL_CORE_SD, LAPLACE_CORE_B = 2, 4, 6
MIN_ROWS = 40
MASS_GAP_MIN, MASS_RATIO_MIN, WIDTH_RATIO_MIN = 0.05, 1.5, 1.5
TAIL_MAX = LEAK_MAX = 0.5 / ROWS
KS_MIN = 0.20
KS_GRID = np.linspace(-12.0, 12.0, 480001)
TWIN_DMEAN, TWIN_LOGSD = 0.30, math.log(1.3)
EDGE_MARGIN_MIN = line3_law.EDGE_MARGIN_MIN
STRAY_SDS, EDGE_BLUR_FRAC, DAMAGE_OFFSET_C = 10, 0.10, 100
WIDTHS = (0.75, 0.9, 1.1, 1.33)


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def json_sha256(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------------------------------------------------------------- stream
def stream(seed, i):
    return int.from_bytes(hashlib.sha256(DOMAIN + seed + int(i).to_bytes(8, "big")).digest()[:8], "big")


def idx(r, n):
    return (int(r) * int(n)) >> 64


# ---------------------------------------------------------------- construction (spec in hundredths)
def _round_c(x):
    return int(round(float(x)))              # Python round: half-even, on a correctly rounded float


def component_c(family, s_c):
    """Native parameter (hundredths) and core width for a target sd s_c."""
    if family == "normal":
        return s_c, 2 * NORMAL_CORE_SD * s_c
    if family == "uniform":
        w = _round_c(math.sqrt(12.0) * s_c)
        return w, w + 2 * UNIFORM_PAD_C
    b = _round_c(s_c / math.sqrt(2.0))
    return b, 2 * LAPLACE_CORE_B * b


def propose(seed, j):
    """(spec, None) or (None, 'span') for attempt j. Spec lengths are integer hundredths."""
    r = [stream(seed, STRIDE * j + t) for t in range(STRIDE)]
    order = ORDERS[idx(r[0], len(ORDERS))]
    masses = MASS_MENU[idx(r[1], len(MASS_MENU))]
    s_c = [SD_MENU_C[idx(r[2 + k], len(SD_MENU_C))] for k in range(3)]
    gaps = [GAP_MIN_C + idx(r[5], GAP_SPAN), GAP_MIN_C + idx(r[6], GAP_SPAN)]
    native, widths = zip(*(component_c(f, s) for f, s in zip(order, s_c)))
    total = sum(widths) + sum(gaps)
    draws = dict(r_hex=[f"{v:016x}" for v in r], order=list(order), masses_pct=list(masses), target_sd_c=s_c,
                 gaps_c=gaps, core_widths_c=list(widths), span_c=total)
    if total > WINDOW_C[1] - WINDOW_C[0]:
        return None, "span", draws
    left = WINDOW_C[0] + idx(r[7], WINDOW_C[1] - WINDOW_C[0] - total + 1)
    cores, params, lo = [], [], left
    for k, (f, p, w) in enumerate(zip(order, native, widths)):
        cores.append([lo, lo + w])
        if f == "normal":
            params.append([lo + NORMAL_CORE_SD * p, p])                 # mean, sd
        elif f == "uniform":
            params.append([lo + UNIFORM_PAD_C, lo + UNIFORM_PAD_C + p])  # lo, hi
        else:
            params.append([lo + LAPLACE_CORE_B * p, p])                 # loc, b
        lo += w + (gaps[k] if k < 2 else 0)
    bounds = [(cores[k][1] + cores[k + 1][0]) // 2 for k in range(2)]
    draws["left_c"] = left
    return dict(families=list(order), params_c=params, masses_pct=list(masses), cores_c=cores,
                boundaries_c=bounds), None, draws


def _comp(family, p):
    a, b = p[0] / 100, p[1] / 100
    return {"normal": line3_law.normal, "uniform": line3_law.uniform, "laplace": line3_law.laplace}[family](a, b)


def law_of(spec, name=IDENTITY):
    return line3_law.Line3Law(components=tuple(_comp(f, p) for f, p in zip(spec["families"], spec["params_c"])),
                              masses=tuple(m / 100 for m in spec["masses_pct"]),
                              boundaries=tuple(b / 100 for b in spec["boundaries_c"]),
                              cores=tuple((lo / 100, hi / 100) for lo, hi in spec["cores_c"]), rows=ROWS, name=name)


def derived(spec):
    """Law-relative card parameters (H1's catalog rules): defects, catch map, witness, damage point, eps_g."""
    law = law_of(spec)
    fam, masses = spec["families"], spec["masses_pct"]
    big = masses.index(max(masses))
    drop = masses.index(min(masses))
    tv = [(m + 10 if k == big else m - 5) / 100 for k, m in enumerate(masses)]
    uni = fam.index("uniform")
    w_c = spec["params_c"][uni][1] - spec["params_c"][uni][0]
    c0, c2 = law.components[0], law.components[2]
    stray = [[0, 2, _round_c(100 * (c0.mean - STRAY_SDS * c0.sd)) / 100],
             [2, 2, _round_c(100 * (c2.mean + STRAY_SDS * c2.sd)) / 100]]
    bridge = [[0, 3, ((spec["cores_c"][0][1] + spec["boundaries_c"][0]) // 2) / 100],
              [2, 3, ((spec["boundaries_c"][1] + spec["cores_c"][2][0]) // 2) / 100]]
    collapse = f"collapse_k{drop}"
    defects = {
        collapse: {"constructor": "tables.line3_collapse", "params": {"drop": drop}},
        "deltas3": {"constructor": "tables.line3_deltas", "params": {}},
        "gauss_mm": {"constructor": "tables.line3_gauss_mm", "params": {}},
        "tv0.10": {"constructor": "tables.line3_tv", "params": {"masses": tv}},
        **{f"width{f}": {"constructor": "tables.line3_width", "params": {"f": f}} for f in WIDTHS},
        "shape_swap": {"constructor": "tables.line3_shape_swap",
                       "params": {"components": [k for k, f in enumerate(fam) if f != "normal"]}},
        "edge_blur": {"constructor": "tables.line3_edge_blur",
                      "params": {"k": uni, "s": round(EDGE_BLUR_FRAC * w_c / 100, 6), "tol": 1e-12}},
        "stray4": {"constructor": "tables.line3_move", "params": {"moves": stray}},
        "bridge6": {"constructor": "tables.line3_move", "params": {"moves": bridge, "require_same_cell": True}},
    }
    catch = {"mass_tv<=": ["tv0.10"], "min_mass_ratio>=": [collapse],
             "comp_w1<=": ["deltas3", "width0.75", "width0.9", "width1.1", "width1.33"],
             "comp_ks<=": ["shape_swap", "edge_blur"], "outlier_mass<=": ["stray4", "bridge6"],
             "mix_ks<=": ["gauss_mm"]}
    return dict(witness={"constructor": "tables.line3_witness", "params": {}}, defects=defects, catch_map=catch,
                damage_x=(spec["cores_c"][0][0] - DAMAGE_OFFSET_C) / 100,
                comp_ks_eps_g=1 / (2 * min(law.alloc)), allocation=list(law.alloc))


# ---------------------------------------------------------------- references (look-alike rejection only)
def _mirror(components, masses):
    out = []
    for c in reversed(components):
        out.append(line3_law.uniform(-c.b, -c.a) if c.kind == "uniform" else line3_law.Component(c.kind, -c.a, c.b))
    return tuple(out), tuple(reversed(masses))


def references():
    """{name: (components, masses)} of H1, mirror H1, the v4 proxy and mirror proxy (parameters only)."""
    h1 = line3_law.DECLARED
    if h1.sha256() != H1_LAW_SHA256:
        raise SystemExit("line3_law.DECLARED is not the H1 card's law")
    if sha256_file(PROXY_CARD) != PROXY_CARD_SHA256:
        raise SystemExit("the v4 proxy card is not the bound one")
    p = json.loads(PROXY_CARD.read_text())["law"]
    proxy = (tuple(line3_law.normal(m, s) for m, s in zip(p["means"], p["sds"])), tuple(p["masses"]))
    refs = {"h1": (h1.components, h1.masses), "proxy": proxy}
    refs["h1_mirror"] = _mirror(*refs["h1"])
    refs["proxy_mirror"] = _mirror(*refs["proxy"])
    return refs


def _cdf(components, masses, x):
    return sum(m * c.cdf(x) for c, m in zip(components, masses))


# ---------------------------------------------------------------- rejection criteria
def evaluate(spec, refs):
    """(reasons, values): every failing criterion in declared order (empty = accepted) and the measured values."""
    reasons, v = [], {}
    if spec["cores_c"][-1][1] - spec["cores_c"][0][0] > WINDOW_C[1] - WINDOW_C[0] or \
            spec["cores_c"][0][0] < WINDOW_C[0] or spec["cores_c"][-1][1] > WINDOW_C[1]:
        reasons.append("span")
    law = law_of(spec)
    K = law.K
    v["allocation"] = list(law.alloc)
    if min(law.alloc) < MIN_ROWS or sum(law.alloc) != ROWS:
        reasons.append("rows")
    m = law.masses
    v["mass_ratio"] = max(m) / min(m)
    if min(abs(a - b) for a, b in itertools.combinations(m, 2)) < MASS_GAP_MIN - 1e-12 or \
            v["mass_ratio"] < MASS_RATIO_MIN:
        reasons.append("masses")
    sds = [c.sd for c in law.components]
    v["sd"] = sds
    v["width_ratio"] = max(sds) / min(sds)
    if v["width_ratio"] < WIDTH_RATIO_MIN:
        reasons.append("widths")
    cores, cells = law.cores, [law.cell_bounds(k) for k in range(K)]
    v["gaps"] = [cores[k + 1][0] - cores[k][1] for k in range(K - 1)]
    leak = math.fsum(m[k] * (1.0 - c.mass(*cells[k])) for k, c in enumerate(law.components))
    v["leak_mass"] = leak
    inside = all(cells[k][0] <= cores[k][0] and cores[k][1] < cells[k][1] for k in range(K))
    if min(v["gaps"]) < GAP_MIN_C / 100 - 1e-9 or not inside or leak > LEAK_MAX:
        reasons.append("cells")
    outside = math.fsum(m[j] * (1.0 - math.fsum(c.mass(lo, hi) for lo, hi in cores))
                        for j, c in enumerate(law.components))
    v["tail_mass"] = outside
    W = tables.build({"constructor": "tables.line3_witness", "params": {}}, law=law, rows=ROWS)
    w32 = W.astype(np.float32).astype(np.float64)[:, 0]
    own = np.repeat(np.arange(K), law.alloc)
    in_own_core = np.array([cores[k][0] <= x <= cores[k][1] for x, k in zip(w32, own)])
    if outside > TAIL_MAX or not (law.cell_index(w32) == own).all() or not in_own_core.all():
        reasons.append("tails")
    d = derived(spec)
    margins, edge_ok = {}, True
    try:
        for name, s in [("witness", d["witness"]), *d["defects"].items()]:
            T = tables.build(s, law=law, rows=ROWS).astype(np.float32).astype(np.float64)
            margins[name] = law.edge_margin(T)[0]
    except ValueError as e:
        edge_ok, margins["error"] = False, str(e)
    v["edge_margin_min"] = min((x for x in margins.values() if isinstance(x, float)), default=None)
    moves = d["defects"]["stray4"]["params"]["moves"] + d["defects"]["bridge6"]["params"]["moves"]
    out_core = all(not law.in_core(np.array([t]))[0] for _, _, t in moves)
    bridge_cells = all(law.cell_index(np.array([t]))[0] == k for k, _, t in d["defects"]["bridge6"]["params"]["moves"])
    if not edge_ok or v["edge_margin_min"] is None or v["edge_margin_min"] < EDGE_MARGIN_MIN or not out_core \
            or not bridge_cells:
        reasons.append("edges")
    F = _cdf(law.components, law.masses, KS_GRID)
    v["ks"] = {n: float(np.max(np.abs(F - _cdf(c, ms, KS_GRID)))) for n, (c, ms) in refs.items()}
    twins = [[k, n, j] for k, c in enumerate(law.components) for n, (cs, _) in refs.items()
             for j, r in enumerate(cs) if c.kind == r.kind and abs(c.mean - r.mean) < TWIN_DMEAN
             and abs(math.log(c.sd / r.sd)) < TWIN_LOGSD]
    v["twins"] = twins
    if tuple(spec["families"]) in (H1_ORDER, H1_ORDER[::-1]) or min(v["ks"].values()) < KS_MIN or twins:
        reasons.append("distinct")
    return reasons, v


# ---------------------------------------------------------------- the draw
def formula(spec):
    parts = []
    for f, p, m in zip(spec["families"], spec["params_c"], spec["masses_pct"]):
        a, b = p[0] / 100, p[1] / 100
        parts.append(f".{m:02d} " + {"normal": f"N({a:.2f}, {b:.2f}^2)", "uniform": f"U[{a:.2f}, {b:.2f}]",
                                     "laplace": f"Laplace({a:.2f}, b={b:.2f})"}[f])
    return " + ".join(parts)


def draw(seed, refs=None, max_attempts=MAX_ATTEMPTS):
    """The deterministic result dict for a 32-byte seed (no I/O)."""
    refs = refs or references()
    rejected, counts = [], {}
    for j in range(max_attempts):
        spec, why, draws = propose(seed, j)
        reasons, values = ([why], {}) if spec is None else evaluate(spec, refs)
        if reasons:
            rejected.append([j, reasons[0]])
            counts[reasons[0]] = counts.get(reasons[0], 0) + 1
            continue
        law = law_of(spec)
        return dict(rule=RULE_ID, identity=IDENTITY, status="ACCEPTED", accepted_attempt=j, draws=draws, spec=spec,
                    formula=formula(spec), law=law.to_dict(), law_sha256=law.sha256(), criteria=values,
                    derived=derived(spec), rejected=rejected, rejected_counts=counts)
    return dict(rule=RULE_ID, identity=IDENTITY, status="NO_LAW", accepted_attempt=None, rejected=rejected,
                rejected_counts=counts)


def _code():
    files = {"preh1_draw.py": Path(__file__).resolve(), "line3_law.py": Path(line3_law.__file__).resolve(),
             "tables.py": Path(tables.__file__).resolve()}
    out = {n: dict(path=str(p.relative_to(O)), sha256=sha256_file(p)) for n, p in files.items()}
    for n, sha in CODE_SHA256.items():
        if out[n]["sha256"] != sha:
            raise SystemExit(f"{n} sha256 {out[n]['sha256'][:16]} is not the bound {sha[:16]}")
    return out


def _seed():
    if sha256_file(SEED_DOC) != SEED_SHA256:
        raise SystemExit("the owner decision file is not the declared seed source")
    return bytes.fromhex(SEED_SHA256)


def _utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _log(event, **kw):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    line = canonical(dict(t=_utc(), event=event, **kw))
    with LOG.open("a") as f:
        f.write(line + "\n")
    print(line[:300], flush=True)


def _write(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False) + "\n")
    (path.parent / (path.name.removesuffix(".json") + ".sha256")).write_text(f"{sha256_file(path)}  {path.name}\n")


def declare_rule(tests_summary):
    if RESULT.exists():
        raise SystemExit(f"{RESULT} exists: the draw has happened; the rule cannot be re-declared")
    if RULE_RECEIPT.exists():
        raise SystemExit(f"{RULE_RECEIPT} exists (never overwritten)")
    doc = dict(schema="preh1-rule-receipt-v1", rule=RULE_ID, identity=IDENTITY, declared_utc=_utc(), code=_code(),
               seed=dict(source=str(SEED_DOC.relative_to(O)), sha256=SEED_SHA256, used=False),
               tests=tests_summary, statement="rule and rejection criteria fixed before the owner-seed draw; "
                                              "tested on synthetic seeds only")
    _write(RULE_RECEIPT, doc)
    _log("rule_declared", receipt_sha256=sha256_file(RULE_RECEIPT), code=doc["code"]["preh1_draw.py"]["sha256"])


def run_draw():
    if RESULT.exists():
        raise SystemExit(f"{RESULT} exists: the draw ran once and is never repeated")
    if not RULE_RECEIPT.exists():
        raise SystemExit("no RULE-RECEIPT.json: declare the rule (--declare-rule) before the draw")
    receipt = json.loads(RULE_RECEIPT.read_text())
    code = _code()
    if receipt["code"] != code:
        raise SystemExit("the code differs from the code the rule receipt binds")
    started = _utc()
    _log("draw_start", rule=RULE_ID, seed_sha256=SEED_SHA256)
    result = draw(_seed())
    doc = dict(schema="preh1-draw-result-v1", rule=RULE_ID, identity=IDENTITY, code=code,
               seed=dict(source=str(SEED_DOC.relative_to(O)), sha256=SEED_SHA256),
               rule_receipt_sha256=sha256_file(RULE_RECEIPT), result=result, result_sha256=json_sha256(result),
               started_utc=started, finished_utc=_utc(),
               platform=dict(python=platform.python_version(), numpy=np.__version__,
                             scipy=__import__("scipy").__version__, machine=platform.machine()))
    _write(RESULT, doc)
    _log("draw_done", status=result["status"], accepted_attempt=result["accepted_attempt"],
         formula=result.get("formula"), result_sha256=doc["result_sha256"], file_sha256=sha256_file(RESULT))
    return 0 if result["status"] == "ACCEPTED" else 1


def check():
    doc = json.loads(RESULT.read_text())
    shas = lambda c: {n: e["sha256"] for n, e in c.items()}  # noqa: E731  (paths move to v5/lib; bytes may not)
    ok = json_sha256(draw(_seed())) == doc["result_sha256"] and shas(doc["code"]) == shas(_code())
    print(canonical({"check": "ok" if ok else "MISMATCH"}))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--declare-rule", metavar="TESTS_JSON", help="write RULE-RECEIPT.json (tests summary JSON)")
    g.add_argument("--draw", action="store_true", help="the one draw with the owner seed")
    g.add_argument("--check", action="store_true", help="recompute and compare with draw-result.json")
    a = ap.parse_args(argv)
    if a.declare_rule:
        declare_rule(json.loads(a.declare_rule))
        return 0
    return run_draw() if a.draw else check()


if __name__ == "__main__":
    raise SystemExit(main())
