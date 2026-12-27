"""line1d_v7 (BUILD-v7 O1): fixed-budget batch digests of the line1d hosts (PX, PRE1, PRE2, pre-H, H), regenerated in a
fresh process from each host's own sampler.

* PX  : ``proxy_law.DECLARED.sample(n, generator)``            (v6/harness/lib/proxy_host.ProxyFixture.step)
* PRE1: ``line3_law.sample_line3(n, generator, law=preh1_law.DECLARED)``   (v6/harness/lib/preh1_host.PreH1Fixture)
* PRE2: ``line3_law.sample_line3(n, generator, law=L)``, L = ``preh2_law.law_from_spec`` of the bound v6 PRE2 draw
  result (law sha checked against the draw result and the PRE2 card's declared_law_check)   (v6/lib/preh2_host)
* pre-H / H: the same sampler on the law rebuilt from the accepted v7 draw result's spec (v7 holdout host = byte copy of
  preh2_host; DESIGN-O3). Law sha checked against the draw result; never printed.

Every host step draws ``sample(batch, data_rng)`` then ``sample(batch, gen_rng)`` (generators seeded ``seed`` and
``seed + 101``) and chains ``state_digest({"critic", "generator"})``: ``stream_v7.regenerate_sampler``'s loop, run here
in a child process so the law modules (which import ``line3_law``; information barrier: imported, never read) never
load into a v7 orchestrator process. ``common`` in the child is the v7 byte copy (``v7/lib/common.py``), so nothing
can write under v6. The child prints only the digest list.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import v7_layout as L

V7_COMMON = L.V7 / "lib" / "common.py"
PRE2_DRAW = L.V6 / "preh2" / "draw" / "draw-result.json"
PRE2_CARD = L.V6 / "preh2" / "api-line1d-preh2-exact.json"
KINDS = ("PX", "PRE1", "PRE2", "spec")

CHILD = r"""
import importlib.util, json, sys
from pathlib import Path
a = json.loads(sys.argv[1])
sys.path[:0] = [a["checkout"], a["v6lib"], a["v6hlib"]]
spec_c = importlib.util.spec_from_file_location("common", a["common"])
common = importlib.util.module_from_spec(spec_c)
sys.modules["common"] = sys.modules["lib.common"] = common
spec_c.loader.exec_module(common)
import torch
torch.set_num_threads(1)
torch.use_deterministic_algorithms(True)
from experiments.forge.state import state_digest
if not Path(sys.modules["experiments.forge.state"].__file__).resolve().is_relative_to(Path(a["checkout"]).resolve()):
    raise SystemExit("experiments.forge.state not imported from the checkout")
kind = a["kind"]
if kind == "PX":
    import proxy_law
    sample = proxy_law.DECLARED.sample
else:
    import line3_law
    if kind == "PRE1":
        import preh1_law
        law = preh1_law.DECLARED
        if law.sha256() != preh1_law.DRAW_LAW_SHA256:
            raise SystemExit("preh1_law.DECLARED is not the bound PRE1 law")
    else:
        import preh2_law
        law = preh2_law.law_from_spec(a["spec"], a["name"])
        if law.sha256() != a["law_sha256"]:
            raise SystemExit("the law rebuilt from the draw spec does not reproduce law_sha256")
    sample = lambda n, g: line3_law.sample_line3(n, g, law=law)
d_rng = torch.Generator(device="cpu").manual_seed(a["seed"])
g_rng = torch.Generator(device="cpu").manual_seed(a["seed"] + 101)
out = []
for _ in range(a["n"]):
    real = sample(a["batch_size"], d_rng)
    real_g = sample(a["batch_size"], g_rng)
    out.append(state_digest({"critic": real, "generator": real_g}))
print(json.dumps({"digests": out}))
"""


def pre2_source(root=L.O):
    """(spec, name, law_sha256) of the bound v6 PRE2 draw result; the PRE2 card must declare the same law sha."""
    root = Path(root)
    doc = json.loads((root / L.rel(PRE2_DRAW)).read_text())
    res = doc["result"]
    card = json.loads((root / L.rel(PRE2_CARD)).read_text())
    if (card.get("declared_law_check") or {}).get("preh2_law.DECLARED().sha256") != res["law_sha256"]:
        raise L.Refused("the PRE2 card does not declare the PRE2 draw's law")
    if card["draw"]["result_file_sha256"] != L.sha256_file(root / L.rel(PRE2_DRAW)):
        raise L.Refused("the PRE2 draw result is not the file the PRE2 card binds")
    return res["spec"], res["identity"], res["law_sha256"]


def holdout_source(draw_result):
    """(spec, name, law_sha256) of an accepted v7 draw result (v7 doc: ``result`` = the preh2-law-draw-v1 result)."""
    doc = json.loads(Path(draw_result).read_text())
    if doc.get("status") != "ACCEPTED":
        raise L.Refused(f"draw result {doc.get('status')}: no law, no stream reference")
    r = doc["result"]
    return r["spec"], r.get("identity"), r["law_sha256"]


def digests(kind, n, *, batch_size, seed, checkout=L.CHECKOUT, source=None, python=None, timeout=600):
    """[batch digest of update 1..n] for a line1d host, from a fresh child process. ``kind`` PX | PRE1 | PRE2 | spec;
    ``source`` = (spec, name, law_sha256) for PRE2 (default: the bound v6 draw) and spec (a v7 holdout or a synthetic
    law in itests)."""
    if kind not in KINDS:
        raise L.Refused(f"no line1d sampler for {kind!r}")
    if kind == "PRE2" and source is None:
        source = pre2_source()
    if kind == "spec" and source is None:
        raise L.Refused("a holdout stream needs its accepted draw (spec, name, law_sha256)")
    spec, name, law = source if source else (None, None, None)
    arg = dict(kind="PRE2" if kind == "spec" else kind, n=int(n), batch_size=int(batch_size), seed=int(seed),
               checkout=str(Path(checkout).resolve()), v6lib=str(L.V6 / "lib"), v6hlib=str(L.V6 / "harness" / "lib"),
               common=str(V7_COMMON), spec=spec, name=name, law_sha256=law)
    p = subprocess.run([*(python or L.interpreter()), "-c", CHILD, json.dumps(arg)], capture_output=True, text=True,
                       timeout=timeout, env=dict(L.os.environ, PYTHONDONTWRITEBYTECODE="1"))
    if p.returncode != 0:
        raise L.Refused(f"{kind} stream child failed: {(p.stderr or p.stdout).strip().splitlines()[-1:]}")
    out = json.loads(p.stdout.strip().splitlines()[-1])["digests"]
    if len(out) != n:
        raise L.Refused(f"{kind}: {len(out)} digests != {n}")
    return out
