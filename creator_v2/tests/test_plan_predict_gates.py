"""#672: cổng trường plan, cổng dự đoán, chấm dự đoán. Dữ liệu GIẢ trong tmp_path."""
import importlib.util
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "motion" / "long"))
import plan_fields as pf  # noqa: E402
import prediction_gate as pg  # noqa: E402


def _script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


FULL = """# Plan
- **dạng:** hồ sơ vụ án
khuôn: người xem + chi phí H3
cụm cầu: tiền mừng cưới
Lăng kính: góc người xem
**bằng chứng cầu:** bảng số liệu
"""


def _topic(tmp_path, name="t1", legacy=(), plan=FULL, final=False):
    d = tmp_path / "data" / "long" / name
    d.mkdir(parents=True)
    (d / "spec.json").write_text(json.dumps({"channel": "CK"}), encoding="utf-8")
    (tmp_path / "data" / "long" / "_legacy_topics.json").write_text(json.dumps(list(legacy)), encoding="utf-8")
    if plan is not None:
        (d / "plan.md").write_text(plan, encoding="utf-8")
    if final:
        o = tmp_path / "output" / "long" / name
        o.mkdir(parents=True)
        (o / "final.mp4").write_bytes(b"x")
    return tmp_path


def test_parse_du_truong_va_ma_thu_nghiem():
    assert pf.missing(FULL) == []
    assert pf.experiment_code(FULL) == "H3"
    assert pf.experiment_code("khuôn: không mã") is None


def test_thieu_truong_hoac_rong():
    txt = FULL.replace("cụm cầu: tiền mừng cưới", "cụm cầu:   ")
    assert pf.missing(txt) == ["cụm cầu"]
    assert len(pf.missing("# trống")) == 5


def test_gate_dung_topic_moi_thieu_truong(tmp_path):
    r = _topic(tmp_path, plan="dạng: x\n")
    with pytest.raises(SystemExit) as e:
        pf.gate("t1", r)
    assert "khuôn" in str(e.value) and "--skip-plan-fields" in str(e.value)


def test_gate_bo_qua_legacy_final_va_flag(tmp_path, capsys):
    pf.gate("t1", _topic(tmp_path / "a", legacy=["t1"], plan="x"))
    pf.gate("t1", _topic(tmp_path / "b", plan="x", final=True))
    pf.gate("t1", _topic(tmp_path / "c", plan="x"), skip_reason="chủ kênh duyệt")
    assert "chủ kênh duyệt" in capsys.readouterr().out


def test_gate_bo_qua_khi_da_co_upload_log(tmp_path):
    import sqlite3
    r = _topic(tmp_path, plan="x")
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE upload_log (channel, slug, state)")
    conn.execute("INSERT INTO upload_log VALUES ('CK', 'long-t1', 'done')")
    pf.gate("t1", r, conn=conn)


def test_pop_skip_can_ly_do():
    assert pf.pop_skip(["a", "--skip-plan-fields", "vì sao", "b"]) == (["a", "b"], "vì sao")
    with pytest.raises(SystemExit):
        pf.pop_skip(["--skip-plan-fields"])


def test_plan_sources_bao_thieu():
    ps = _script("plan_sources")
    assert ps.missing_plan_fields("dạng: a") == ["khuôn", "cụm cầu", "lăng kính", "bằng chứng cầu"]


# ---- cổng dự đoán ----
def _pred(root, *rows):
    p = root / "output" / "ops"
    p.mkdir(parents=True, exist_ok=True)
    (p / "predictions.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def test_du_doan_thieu_dung_lai_va_chi_cach_them(tmp_path):
    with pytest.raises(SystemExit) as e:
        pg.gate("t1", tmp_path)
    assert "predictions.jsonl" in str(e.value) and "views_7d" in str(e.value)
    _pred(tmp_path, {"topic": "khac", "pred": {"views_7d": [1, 2]}, "check": "2030-01-08"})
    with pytest.raises(SystemExit):
        pg.gate("t1", tmp_path)


def test_du_doan_thieu_check_hoac_khoang_sai(tmp_path):
    _pred(tmp_path, {"topic": "t1", "pred": {"views_7d": [5, 1]}})
    bad = pg.problems("t1", tmp_path)
    assert len(bad) == 2


def test_du_doan_hop_le_cac_kieu_khoa(tmp_path):
    _pred(tmp_path, {"topic": "t1", "pred": {"views_7d": [10, 50]}, "check_at": "2030-01-08"})
    assert pg.problems("t1", tmp_path) == []
    _pred(tmp_path, {"slug": "long-t2", "views_7d": [10, 50], "check": "2030-01-08"})
    assert pg.problems("t2", tmp_path) == []


def test_no_prediction_in_ly_do_va_ghi_video_id(tmp_path, capsys):
    pg.gate("t1", tmp_path, skip_reason="thử")
    assert "thử" in capsys.readouterr().out
    _pred(tmp_path, {"topic": "t1", "pred": {"views_7d": [10, 50]}, "check": "2030-01-08"})
    assert pg.record_video_id("t1", "VID123", tmp_path)
    row = json.loads((tmp_path / pg.REL).read_text(encoding="utf-8").splitlines()[0])
    assert row["video_id"] == "VID123" and row["pred"]["views_7d"] == [10, 50]
    assert not pg.record_video_id("t1", "KHAC", tmp_path)   # đã có video_id thì không ghi đè


def test_pop_skip_prediction():
    assert pg.pop_skip(["--no-prediction", "lý do", "--playlist"]) == (["--playlist"], "lý do")
    with pytest.raises(SystemExit):
        pg.pop_skip(["--no-prediction"])


# ---- chấm dự đoán ----
PUB = date(2030, 1, 1)


def _analytics(root, ch="CK", views=(10,) * 28, end=date(2030, 2, 15)):
    d = root / "data" / "analytics" / ch / "183"
    d.mkdir(parents=True)
    (d / "meta.json").write_text(json.dumps({"end": end.isoformat()}), encoding="utf-8")
    (d / "videos.json").write_text(json.dumps([{"id": "V1", "published_at": "2030-01-01T10:00:00Z", "privacy": "public"}]),
                                   encoding="utf-8")
    rows = [[(PUB + timedelta(days=i)).isoformat(), v] for i, v in enumerate(views)]
    (d / "video_x_day.json").write_text(json.dumps({"V1": {"columnHeaders": [{"name": "day"}, {"name": "views"}], "rows": rows}}),
                                        encoding="utf-8")


def test_cham_trung_truot_va_ghi(tmp_path):
    sp = _script("score_predictions")
    _analytics(tmp_path)
    pj = tmp_path / "p.jsonl"
    pj.write_text("\n".join(json.dumps(r) for r in [
        {"video_id": "V1", "channel": "CK", "topic": "a", "check_at": "2030-01-08", "pred": {"views_7d": [60, 80], "views_28d": [100, 200]}},
        {"video_id": "V1", "channel": "CK", "topic": "b", "check": "2030-01-08", "pred": {"views_7d": [100, 200]}},
        {"video_id": "V1", "channel": "CK", "topic": "c", "check": "2030-03-01", "pred": {"views_7d": [1, 2]}},
        {"topic": "d", "check": "2030-01-08", "pred": {"views_7d": [1, 2]}},
    ]) + "\n", encoding="utf-8")
    res = sp.score(sp.read_jsonl(pj), date(2030, 2, 20), tmp_path / "data" / "analytics")
    by = {(x["topic"], x["horizon"]): x for x in res}
    assert by[("a", "views_7d")]["status"] == "trúng" and by[("a", "views_7d")]["actual"] == 70
    assert by[("a", "views_28d")]["status"] == "cao hơn" and by[("a", "views_28d")]["actual"] == 280
    assert by[("b", "views_7d")]["status"] == "thấp hơn"
    assert by[("c", "views_7d")]["status"] == "chưa tới hạn"
    assert by[("d", "views_7d")]["status"] == "không chấm được"
    assert "Đã chấm 3/5" in sp.render(res)
    out = tmp_path / "scored.jsonl"
    assert sp.main(["--predictions", str(pj), "--analytics-dir", str(tmp_path / "data" / "analytics"),
                    "--today", "2030-02-20", "--out", str(out), "--write"]) == 0
    assert len(out.read_text(encoding="utf-8").splitlines()) == 3
    sp.main(["--predictions", str(pj), "--analytics-dir", str(tmp_path / "data" / "analytics"),
             "--today", "2030-02-20", "--out", str(out), "--write"])
    assert len(out.read_text(encoding="utf-8").splitlines()) == 3   # chạy lại không nhân đôi


def test_cham_du_lieu_chua_phu(tmp_path):
    sp = _script("score_predictions")
    _analytics(tmp_path, end=date(2030, 1, 5))
    res = sp.score([{"video_id": "V1", "channel": "CK", "check": "2030-01-08", "pred": {"views_7d": [1, 2]}}],
                   date(2030, 1, 20), tmp_path / "data" / "analytics")
    assert res[0]["status"] == "không chấm được" and "chưa phủ" in res[0]["note"]


def test_publish_main_dung_khi_thieu_du_doan(tmp_path, monkeypatch):
    import floor
    import factcheck_lint
    import publish_long as PL
    (tmp_path / "data" / "long" / "t").mkdir(parents=True)
    (tmp_path / "data" / "long" / "t" / "spec.json").write_text(
        json.dumps({"channel": "MIM", "chapters": [], "approved": "ok", "youtube": {}}), encoding="utf-8")
    monkeypatch.setattr(PL, "ROOT", tmp_path)
    monkeypatch.setattr(PL.branch_gate, "refuse", lambda *a: None)
    monkeypatch.setattr(floor, "problems", lambda *a: [])
    monkeypatch.setattr(factcheck_lint, "lint", lambda *a: [])
    import long_output
    monkeypatch.setattr(long_output, "final_problems", lambda *a, **k: [])
    monkeypatch.setattr(long_output, "input_problems", lambda *a, **k: ([], []))
    monkeypatch.setattr(sys, "argv", ["publish_long.py", "t", "MIM", "2030-01-01T12:00:00Z"])
    with pytest.raises(SystemExit) as e:
        PL.main()
    assert "thiếu dự đoán" in str(e.value)
