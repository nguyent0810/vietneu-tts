"""prediction_baseline: khoảng nền chỉ dùng Long đã biết kết quả trước ngày xét, và phép thử lại đếm đúng. Dữ liệu giả."""
import importlib.util
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("prediction_baseline", ROOT / "scripts" / "prediction_baseline.py")
pb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pb)

START = date(2030, 1, 1)
END = date(2030, 6, 30)


def _fake(views_per_long, gap_days=3, duration="PT20M", privacy="public"):
    """Mỗi Long đăng cách nhau gap_days, mỗi ngày trong 7 ngày đầu có views/7 lượt xem."""
    videos, vday = [], {}
    for i, total in enumerate(views_per_long):
        pub = START + timedelta(days=i * gap_days)
        vid = f"v{i}"
        videos.append({"id": vid, "published_at": f"{pub}T10:00:00Z", "duration": duration, "privacy": privacy})
        vday[vid] = {"rows": [{"day": str(pub + timedelta(days=d)), "views": total // 7} for d in range(7)]}
    return videos, vday


def test_quantile_noi_suy():
    assert pb.quantile([10, 20, 30, 40, 50], 0.5) == 30
    assert pb.quantile([10, 20, 30, 40, 50], 0.1) == 14
    assert pb.quantile([7], 0.9) == 7


def test_duration_seconds():
    assert pb.duration_seconds("PT1H2M3S") == 3723
    assert pb.duration_seconds("PT58S") == 58
    assert pb.duration_seconds("P0D") == 0
    assert pb.duration_seconds(None) == 0


def test_history_bo_short_va_video_khong_cong_khai():
    videos, vday = _fake([70, 140, 210])
    videos[1]["duration"] = "PT59S"
    videos[2]["privacy"] = "private"
    hist = pb.long_history(videos, vday, END)
    assert [r["id"] for r in hist] == ["v0"]
    assert hist[0]["v7"] == 70
    assert hist[0]["known"] == START + timedelta(days=8)


def test_history_bo_id_lap_va_long_chua_du_7_ngay():
    videos, vday = _fake([70, 140])
    videos.append(dict(videos[0]))
    end = START + timedelta(days=8)  # Long thứ hai (đăng ngày 4) chưa đủ 7 ngày + 2 ngày trễ
    assert [r["id"] for r in pb.long_history(videos, vday, end)] == ["v0"]


def test_baseline_khong_nhin_truoc_tuong_lai():
    videos, vday = _fake([70 * (i + 1) for i in range(10)])
    hist = pb.long_history(videos, vday, END)
    # Ngày đăng của Long thứ 9 (chỉ số 8, ngày 24): Long 0..5 đã biết (known = ngày đăng + 8 < ngày 24), Long 6 chưa.
    b = pb.baseline(hist, hist[8]["pub"])
    assert b["n"] == 6
    assert b["hi"] <= 420  # không được thấy các Long 490 trở lên
    assert pb.baseline(hist, hist[3]["pub"]) is None  # mới biết 1 Long, dưới ngưỡng 6


def test_backtest_dem_trung_thap_cao():
    # 12 Long đều nhau rồi một Long vọt, một Long tụt: hai bài cuối phải rơi ngoài khoảng.
    videos, vday = _fake([700] * 12 + [70000, 7])
    hist = pb.long_history(videos, vday, END)
    t = pb.backtest(hist)
    assert t["above"] == 1 and t["below"] == 1
    assert t["hit"] == t["n"] - 2 and t["n"] >= 4
    assert pb.backtest(hist, since=hist[-1]["pub"]) == {"n": 1, "hit": 0, "below": 1, "above": 0}


def test_high_predictions_chi_bao_dong_cung_kenh_va_can_duoi_cao():
    base = {"n": 10, "lo": 10.0, "mid": 50.0, "hi": 200.0}
    rows = [{"topic": "a", "channel": "CL", "pred": {"views_7d": [300, 900]}},
            {"topic": "b", "channel": "CL", "pred": {"views_7d": [20, 150]}},
            {"topic": "c", "channel": "MIM", "pred": {"views_7d": [300, 900]}},
            {"topic": "d", "channel": "CL"}]
    assert pb.high_predictions(rows, "CL", base) == [("a", 300.0)]
    rows[0]["video_id"] = "xong"
    assert pb.high_predictions(rows, "CL", base, {"xong"}) == []


def test_since_bo_long_doi_cu():
    videos, vday = _fake([70, 140, 210])
    hist = pb.long_history(videos, vday, END, since=START + timedelta(days=3))
    assert [r["id"] for r in hist] == ["v1", "v2"]


def test_main_doc_thu_muc_gia(tmp_path, capsys):
    import json
    videos, vday = _fake([70 * (i + 1) for i in range(10)])
    d = tmp_path / "XX" / "183"
    d.mkdir(parents=True)
    (d / "videos.json").write_text(json.dumps(videos), encoding="utf-8")
    (d / "video_x_day.json").write_text(json.dumps(vday), encoding="utf-8")
    (d / "meta.json").write_text(json.dumps({"end": str(END)}), encoding="utf-8")
    assert pb.main(["--channels", "XX,YY", "--analytics-dir", str(tmp_path), "--today", "2030-06-30", "--backtest",
                    "--since", "2029-12-01"]) == 0
    out = capsys.readouterr().out
    assert "XX: khoảng nền lượt xem 7 ngày = 133 đến 637" in out
    assert "từ 10 Long" in out
    assert "YY: mới có 0 Long" in out
