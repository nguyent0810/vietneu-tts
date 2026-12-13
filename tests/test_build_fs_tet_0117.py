"""Hàm thuần của builders/short/build_fs_tet_0117.py (không mạng, không YouTube).
Builder nạp khuôn từ output/cl_staging/grok (gitignored): thiếu thì bỏ qua sạch."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(
    not (ROOT / "output" / "cl_staging" / "grok" / "build_fs_dot3_1123.py").exists(),
    reason="thiếu output/cl_staging/grok (dữ liệu gitignored)",
)


@pytest.fixture(scope="module")
def tet():
    spec = importlib.util.spec_from_file_location("build_fs_tet_0117", ROOT / "builders" / "short" / "build_fs_tet_0117.py")
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except ImportError as exc:
        pytest.skip(f"không nạp được builder: {exc}")
    return mod


def test_hanh_years_keeps_both_years_of_pair(tet):
    ys = tet.hanh_years("Mộc")
    assert 2010 in ys and 2011 in ys
    for y in ys:
        pair = y if (y - 1950) % 2 == 0 else y - 1
        assert pair in ys and pair + 1 in ys


def test_hanh_years_cutoff_includes_second_year_of_last_pair(tet):
    allys = sorted(y for h in ("Kim", "Mộc", "Thủy", "Hỏa", "Thổ") for y in tet.hanh_years(h))
    assert allys[0] == 1950 and allys[-1] == 2011 and len(allys) == len(set(allys))


def test_ty_not_hoang_dao_on_tet_eve(tet):
    import datetime as dt
    assert "Tý" not in tet.fact(tet.TET)["gio_hoang_dao"]
    assert dt.date(2027, 2, 6) == tet.TET


def test_normalize_loudness_uses_short_loudness(tet, monkeypatch, tmp_path):
    sys.path.insert(0, str(ROOT / "tools" / "publish"))
    import short_loudness as SL
    calls = []
    monkeypatch.setattr(SL, "fix", lambda src, dst, target=-14.0: calls.append((Path(src), Path(dst))) or -14.0)
    monkeypatch.setattr(tet, "RENDER_DIR", tmp_path)
    assert tet.normalize_loudness({"id": "x1"}) == -14.0
    assert calls == [(tmp_path / "x1.mp4", tmp_path / "x1.mp4")]


def test_normalize_updates_render_json_and_is_idempotent(tet, monkeypatch, tmp_path):
    import json
    sys.path.insert(0, str(ROOT / "tools" / "publish"))
    import short_loudness as SL
    calls = []
    monkeypatch.setattr(SL, "fix", lambda src, dst, target=-14.0: calls.append(1) or -14.2)
    monkeypatch.setattr(tet, "RENDER_DIR", tmp_path)
    mf = tmp_path / "x2.render.json"
    mf.write_text(json.dumps({"id": "x2", "lufs_mix": -20.0}), encoding="utf-8")
    tet.normalize_loudness({"id": "x2"})
    meta = json.loads(mf.read_text(encoding="utf-8"))
    assert meta["lufs_mix"] == -14.2 and meta["loudness_normalized"] is True and len(calls) == 1
    assert tet.normalize_loudness({"id": "x2"}) == -14.2 and len(calls) == 1


def test_keep_hold_preserves_released_rows(tet, tmp_path):
    import json
    pf = tmp_path / "plan.json"
    pf.write_text(json.dumps([{"id": "a"}, {"id": "b", "hold": True}, {"id": "c", "hold": False}]), encoding="utf-8")
    plan = [{"id": "a", "hold": True}, {"id": "b", "hold": True}, {"id": "c", "hold": True}, {"id": "new", "hold": True}]
    tet.keep_hold(plan, pf)
    by = {r["id"]: r for r in plan}
    assert "hold" not in by["a"] and by["b"]["hold"] is True and by["c"]["hold"] is False and by["new"]["hold"] is True


def test_trial_keeps_its_own_hypothesis(tet):
    plan = tet.build_all()
    hyp = {it["id"]: it["hypothesis"] for it in plan}
    assert hyp["fs_tet_0204_donglo"] == "donglo_3_moc_30_40s"
    assert hyp["fs_tet_0117"] == "tet_key_swap_16s_lookup"


def test_write_packaging_keeps_sidecar_hold(tet, monkeypatch, tmp_path):
    import json
    monkeypatch.setattr(tet, "PKG", tmp_path)
    plan = tet.build_all()
    (tmp_path / f"{plan[0]['id']}.json").write_text(json.dumps({"hold": True}), encoding="utf-8")
    tet.write_packaging(plan[:2])
    assert json.loads((tmp_path / f"{plan[0]['id']}.json").read_text(encoding="utf-8"))["hold"] is True
    assert "hold" not in json.loads((tmp_path / f"{plan[1]['id']}.json").read_text(encoding="utf-8"))
