"""P0 verification with the v5 byte copies: the declared draw reproduces (`preh1_draw.py --check`)."""
import json
import subprocess
import sys

import common
import line3_law
import preh1_draw as D


def test_check_reproduces_the_declared_draw_with_v5_copies(capsys):
    assert D.line3_law is line3_law and str(common.V5 / "lib") in D.line3_law.__file__
    assert D.check() == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1]) == {"check": "ok"}


def test_check_cli_in_a_fresh_process():
    out = subprocess.run([sys.executable, "-B", str(common.V5 / "lib" / "preh1_draw.py"), "--check"],
                         capture_output=True, text=True, timeout=600)
    assert out.returncode == 0 and json.loads(out.stdout.strip().splitlines()[-1]) == {"check": "ok"}


def test_environment_is_pinned_to_the_draw_platform():
    """Review fix: result_sha256 hashes unrounded float diagnostics, so numpy and scipy are pinned to the draw platform
    in v5/py.txt and tests/pt.sh, recorded in the card, and P2 refuses another version (fail-closed, before MISMATCH)."""
    import re

    import declare_preh1 as P
    import pytest
    doc = json.loads((P.DRAW_DIR / "draw-result.json").read_text())
    env = P.environment(doc)
    assert P.PINNED == ("numpy", "scipy") and all(env[k] == doc["platform"][k] for k in P.PINNED)
    for k in P.PINNED:
        with pytest.raises(SystemExit, match="v5/py.txt"):
            P.environment(dict(doc, platform=dict(doc["platform"], **{k: "0.0.0"})))
    for f in (common.V5 / "py.txt", common.V5 / "tests" / "pt.sh"):
        text = f.read_text()
        assert {k: re.findall(rf"--with {k}==([0-9.]+)", text) for k in P.PINNED} == \
            {k: [doc["platform"][k]] for k in P.PINNED}, f
