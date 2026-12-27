"""Fix pass 16 (tests only): the draw's chain check, after the draw gate (E73), still refuses a broken chain after t(R*):
retryable, no beacon call, no file changed. Each test kills a named P16 mutant."""
import pytest

import v7_layout as L
import commit_v7 as CM
import draw_v7 as D
import test_ledger_draw_v7 as T
import v7help as H


def _files(v7):
    return {str(p): p.read_bytes() for p in v7.rglob("*") if p.is_file()}


def test_a_floor_commit_for_another_fc_is_refused_after_r_star(tmp_path, tsa):
    v7, r0, fc, fl, r = T._floor_anchor(tmp_path, tsa)
    doc = dict(L.read_receipt(fl)[0], field_commit_sha256="0" * 64)
    for p in (fl, L.sidecar(fl), fl.with_suffix(".tsr"), *H.attest_dir(v7).glob("ATTEST-FLOOR*")):
        p.unlink()
    L.write_receipt(fl, doc)
    H.stamp(fl, tsa)
    H.attest(v7, "FLOOR-COMMIT", fl, tsa)                                          # stamped, attested: the gate passes
    b, before = T.Beacon(), _files(v7)
    with pytest.raises(L.Refused, match="does not bind the previous receipt") as e:
        T._draw(v7, r0, fc, fl, r, tsa, beacon_fn=b, now=L.B.round_time(r) + 5)
    assert not isinstance(e.value, CM.Blocked) and b.calls == 0 and _files(v7) == before


def test_an_h_draw_without_its_preh_draw_is_refused_after_r_star2(tmp_path, tsa):
    v7, _, _, _, _, r2, kw = T._h_world(tmp_path, tsa)
    kw["preh_draw"] = tmp_path / "none.json"
    b, before = T.Beacon(), _files(v7)
    with pytest.raises(L.Refused, match="does not bind the accepted pre-H law") as e:
        D.draw("H", now=L.B.round_time(r2) + 5, beacon_fn=b, **kw)
    assert not isinstance(e.value, CM.Blocked) and b.calls == 0 and _files(v7) == before
