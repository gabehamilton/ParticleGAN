"""board_v5 rehearsal (critique I4: the board is not bound, so these tests are its only gate before step D)."""
from __future__ import annotations

import json

import pytest

import board_v5 as B
import score_cells as SC
import v5world as WD
from synhelp import write_json


@pytest.fixture
def otmp():
    d = WD.otmp()
    yield d
    WD.cleanup(d)


def _board(otmp, monkeypatch, scenario="selected", records=None, supersede=None):
    out, p = WD.build(otmp, monkeypatch, scenario)
    if records is not None:
        records(out)
        write_json(p["records"], out)
    md, js = otmp / "board" / "leaderboard.md", otmp / "board" / "leaderboard.json"
    lines = []
    res = B.write_board(p["records"], md, js, log=lambda e, **k: lines.append(dict(k, event=e)),
                        supersede_dir=supersede)
    return res, md.read_text(), json.loads(js.read_text()), lines


def test_board_renders_labels_columns_and_relative_paths(otmp, monkeypatch):
    res, md, js, lines = _board(otmp, monkeypatch)
    assert js["schema"] == B.SCHEMA and js["selection"]["selected"] == WD.V2
    assert B.PX_COL == SC.PX_LABEL and B.PX_COL in md and B.PRE_COL in md and "Execution:" in md     # review C9
    rows = {x["candidate"]: x for x in js["board"]}
    for n, lab in WD.LABELS.items():
        assert rows[n]["candidate_labels"] == lab and B.labels_text(lab) in md
    assert rows["minimal"]["pareto_text"] == "—" and rows["minimal"]["preh1_note"] == SC.PLAN_B_NOT_RUN
    assert rows["atlas"]["preh1_note"] == SC.PLAN_B_INELIGIBLE
    assert SC.absolute_paths(js) == [] and SC.absolute_paths(md) == [] and js["records"].startswith("v5/itests/_tmp/")
    assert lines[-1]["event"] == "board" and not lines[-1]["md"].startswith("/")


def test_labels_text_renders_every_key():
    assert B.labels_text({"b": {"x": 1}, "a": "s", "c": [1, 2]}) == 'a: s; b: {"x":1}; c: [1,2]'
    assert B.labels_text(None) == "-"


def test_execution_text_names_the_engage_steps():
    r = dict(checkout=dict(commit=WD.C5), v5_controls=dict(prefix_engage_step={WD.G1D: 912, WD.R8A: None}))
    t = B.execution_text(r)
    assert "38ce16c39" in t and WD.C5 in t and f"{B.BV.SHORT[WD.G1D]} 912" in t and B.BV.SHORT[WD.R8A] not in t


@pytest.mark.parametrize("drop", ["row", "selected"])
def test_board_refuses_dropped_labels(otmp, monkeypatch, drop):
    def damage(r):
        if drop == "row":
            r["candidates"][WD.PARENT]["labels"] = None
        else:
            r["selection"].pop("selected_labels")
    with pytest.raises(B.BoardRefused, match="labels"):
        _board(otmp, monkeypatch, records=damage)
    assert not (otmp / "board").exists()


def test_board_refuses_absolute_paths(otmp, monkeypatch):
    with pytest.raises(B.BoardRefused, match="absolute path"):
        _board(otmp, monkeypatch, records=lambda r: r.update(scope=r["scope"] + " (see /etc/passwd)"))
    assert not (otmp / "board").exists()


def test_supersede_once_and_refuse_a_different_copy(otmp, monkeypatch):
    board, sup = otmp / "board", otmp / "superseded"
    v4md = write_json(board / "leaderboard.json", dict(schema=B.V4_SCHEMA, current=True))
    (board / "leaderboard.md").write_text("# v4 page\n")
    old = (v4md.read_bytes(), (board / "leaderboard.md").read_bytes())
    res, md, js, _ = _board(otmp, monkeypatch, supersede=sup)
    assert res["superseded"] == ["leaderboard-v4.md", "leaderboard-v4.json"] and js["superseded"] == res["superseded"]
    assert ((sup / "leaderboard-v4.json").read_bytes(), (sup / "leaderboard-v4.md").read_bytes()) == old
    assert B.supersede(board / "leaderboard.md", board / "leaderboard.json", sup) == []      # now a v5 page
    write_json(board / "leaderboard.json", dict(schema=B.V4_SCHEMA, current=True, other=1))
    with pytest.raises(B.BoardRefused, match="different bytes"):
        B.supersede(board / "leaderboard.md", board / "leaderboard.json", sup)
    assert ((sup / "leaderboard-v4.json").read_bytes(), (sup / "leaderboard-v4.md").read_bytes()) == old
