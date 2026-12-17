"""tools/ops/scorecard.py: bảng điểm tuần + sổ YPP trên dữ liệu GIẢ trong thư mục tạm (không mạng, không số thật)."""
import csv
import json
from datetime import date

from tools.ops import scorecard as S

DAY = date(2026, 12, 7)
PERIOD_KEYS = ("views", "watch_h", "impressions", "ctr", "avp", "shown_in_feed", "stayed_to_watch")
HEADER = ["id", "title", "published", "duration_s", "format", "age_days"] + [f"{p}_{k}" for p in S.PERIODS for k in PERIOD_KEYS]


def video(vid, fmt, published, **cells):
    return {"id": vid, "title": f"Bài {vid}", "published": published, "duration_s": 1200 if fmt == "long" else 30,
            "format": fmt, **cells}


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header, restval="")
        w.writeheader()
        w.writerows(rows)


def export(root, ch, day, videos, daily=None, type_life=None, type365=None, life_start="2024-01-01"):
    d = root / "output" / "cl_staging" / "analytics" / day / ch
    write_csv(d / "videos.csv", HEADER, videos)
    if daily is not None:
        write_csv(d / "raw" / "daily__365d" / "table.csv", ["Date", "Views", "Watch time (hours)"],
                  [{"Date": "Total", "Watch time (hours)": sum(h for _, h in daily if h != "")}]
                  + [{"Date": k, "Watch time (hours)": h} for k, h in daily])
    cols = ["Content type", "Views", "Watch time (hours)", "Subscribers"]
    if type_life is not None:
        write_csv(d / "raw" / "content_type__lifetime" / "table.csv", cols, type_life)
        write_csv(d / "raw" / "content_type__lifetime" / "totals.csv", ["Date", "Views"], [{"Date": life_start, "Views": 1}])
    if type365 is not None:
        write_csv(d / "raw" / "content_type__365d" / "table.csv", cols, type365)
    return d


def baseline_videos():
    """6 Long + 6 Short cũ làm mốc: Long CTR 5%, % xem 40; Short % xem 80."""
    out = []
    for i in range(6):
        out.append(video(f"oldL{i}", "long", "2026-09-01", **{"90d_views": 500, "90d_impressions": 9000, "90d_ctr": 5.0,
                                                               "90d_avp": 40.0, "365d_watch_h": 10.0}))
        out.append(video(f"oldS{i}", "short", "2026-09-01", **{"90d_views": 2000, "90d_avp": 80.0, "365d_watch_h": 5.0}))
    return out


def test_gio_chia_long_short_chinh_xac_khi_co_content_type_365d(tmp_path):
    export(tmp_path, "fs", "2026-12-01", baseline_videos(), daily=[("2025-12-01", 100.0), ("2026-11-29", 200.0)],
           type_life=[{"Content type": "Total", "Watch time (hours)": 900, "Subscribers": 250},
                      {"Content type": "Shorts", "Watch time (hours)": 500}, {"Content type": "Videos", "Watch time (hours)": 400}],
           type365=[{"Content type": "Total", "Watch time (hours)": 300}, {"Content type": "Shorts", "Watch time (hours)": 180},
                    {"Content type": "Videos", "Watch time (hours)": 100}, {"Content type": "Live stream", "Watch time (hours)": 20}])
    y = S.channel_report(tmp_path, "fs", DAY)["ypp"]
    assert y["long_exact"] and y["short_exact"] and y["long"] == 120.0 and y["short"] == 180.0      # Long + live tính, Short không
    assert y["total"] == 300.0 and y["subs"] == 250
    assert y["window"] == (date(2025, 12, 1), date(2026, 11, 29))
    text = S.render([S.channel_report(tmp_path, "fs", DAY)], None, DAY)
    assert "| Giờ Long (tính cho YPP) | 120.0 |" in text and "| Tiến độ so 4,000 giờ | 3.0% |" in text
    assert "25.0% của 1,000" in text


def test_gio_tu_videos_csv_la_khoang_khi_thieu_content_type_365d(tmp_path):
    vids = [video("L1", "long", "2026-01-01", **{"365d_watch_h": 60.0}),
            video("L2", "long", "2026-11-20", **{"28d_watch_h": 15.0}),          # thiếu 365d: lấy chặn dưới 28d
            video("L3", "long", "2026-06-01", **{"lifetime_watch_h": 25.0}),     # đăng trong cửa sổ: trọn đời = 365d
            video("L4", "long", "2024-01-01", **{"lifetime_watch_h": 999.0}),    # đăng trước cửa sổ: không dùng trọn đời
            video("S1", "short", "2026-03-01", **{"365d_watch_h": 40.0})]
    export(tmp_path, "fs", "2026-12-01", vids, daily=[("2025-12-01", 100.0), ("2026-11-29", 100.0)])
    y = S.channel_report(tmp_path, "fs", DAY)["ypp"]
    assert not y["long_exact"] and not y["short_exact"] and y["long"] == 100.0 and y["short"] == 40.0
    assert y["long_hi"] == 160.0 and y["missing_videos"] == 1               # tổng 200 - Short 40
    assert y["subs"] is None
    text = S.render([S.channel_report(tmp_path, "fs", DAY)], None, DAY)
    assert "từ 100.0 (chặn dưới) đến 160.0 (chặn trên); con số chính xác: UNKNOWN" in text
    assert "| 40.0 (chặn dưới) |" in text and "1 video không có số giờ ở kỳ nào" in text
    assert "| Sub ròng trọn đời (Studio, gần bằng số sub) | UNKNOWN |" in text


def test_kenh_chua_du_365_ngay_dung_bang_tron_doi(tmp_path):
    export(tmp_path, "vsd", "2026-12-01", [video("L1", "long", "2026-11-01", **{"28d_watch_h": 1.0})],
           daily=[("2025-12-01", 0.0), ("2026-11-29", 50.0)], life_start="2026-10-01",
           type_life=[{"Content type": "Shorts", "Watch time (hours)": 20}, {"Content type": "Videos", "Watch time (hours)": 30}])
    y = S.channel_report(tmp_path, "vsd", DAY)["ypp"]
    assert y["long_exact"] and y["long"] == 30.0 and y["short"] == 20.0


def test_han_bud_so_ngay_va_gio_moi_ngay(tmp_path):
    m = S.deadline_math(1250.0, date(2026, 12, 7), date(2027, 1, 31))
    assert m["days_left"] == 55 and m["need_hours"] == 2750.0 and m["per_day"] == 50.0
    assert S.deadline_math(5000.0, date(2026, 12, 7), date(2027, 1, 31))["per_day"] == 0.0
    assert S.deadline_math(1.0, date(2027, 2, 1), date(2027, 1, 31))["per_day"] is None
    t365 = [{"Content type": "Videos", "Watch time (hours)": 1250}, {"Content type": "Shorts", "Watch time (hours)": 9000}]
    for ch in ("bud", "fs"):
        export(tmp_path, ch, "2026-12-01", [], daily=[("2026-11-29", 10250.0)], type365=t365)
    bud, fs = (S.channel_report(tmp_path, c, DAY) for c in ("bud", "fs"))
    assert bud["ypp"]["deadline"]["lo"]["days_left"] == 55 and "deadline" not in fs["ypp"]
    text = S.render([bud], None, DAY)
    assert "| Số ngày còn lại tới 2027-01-31 | 55 |" in text
    assert "| Cần thêm mỗi ngày | 50.0 giờ Long/ngày (còn thiếu 2,750.0 giờ) |" in text


def test_giai_doan_thua_cua_long(tmp_path):
    new = [video("N1", "long", "2026-12-03", **{"7d_views": 5, "7d_impressions": 200, "7d_ctr": 2.0, "7d_avp": 30.0}),
           video("N2", "long", "2026-11-20", **{"28d_views": 90, "28d_impressions": 5000, "28d_ctr": 2.0, "28d_avp": 45.0}),
           video("N3", "long", "2026-11-21", **{"28d_views": 400, "28d_impressions": 5000, "28d_ctr": 6.0, "28d_avp": 41.0}),
           video("N4", "long", "2026-11-22", **{"28d_views": 400, "28d_impressions": 5000, "28d_ctr": 6.0, "28d_avp": 10.0}),
           video("N5", "long", "2026-11-23", **{"28d_views": 400, "28d_ctr": 6.0, "28d_avp": 41.0}),     # thiếu hiển thị
           video("N6", "long", "2026-11-24", **{"28d_views": 400, "28d_impressions": 5000, "28d_avp": 41.0}),  # thiếu CTR
           video("X0", "long", "2026-10-01", **{"90d_views": 1, "90d_impressions": 1})]                  # quá 28 ngày
    export(tmp_path, "fs", "2026-12-06", baseline_videos() + new)
    (tmp_path / "output" / "cl_staging" / "long").mkdir(parents=True)
    (tmp_path / "output" / "cl_staging" / "long" / "uploaded.json").write_text(json.dumps({"L_fs_99": "N3"}))
    w = S.channel_report(tmp_path, "fs", DAY)["weekly"]
    got = {r["id"]: r for r in w["rows"]}
    assert set(got) == {"N1", "N2", "N3", "N4", "N5", "N6"}
    assert got["N1"]["stage"] == "chưa được phát" and got["N1"]["m"]["period"] == "7d"
    assert got["N2"]["stage"] == "thua gói (CTR)"
    assert got["N3"]["stage"] == "đạt" and got["N3"]["plan"] == "L_fs_99"
    assert got["N4"]["stage"] == S.UNKNOWN and "mở đầu hoặc thân bài" in got["N4"]["note"]   # không đoán giữa hai bước
    assert got["N5"]["stage"] == S.UNKNOWN and got["N5"]["note"] == "thiếu lượt hiển thị"
    assert got["N6"]["stage"] == S.UNKNOWN and got["N6"]["note"] == "thiếu CTR"
    assert w["counts"][7]["long"]["chưa được phát"] == 1 and sum(w["counts"][7]["long"].values()) == 1
    assert w["counts"][28]["long"][S.UNKNOWN] == 3
    text = S.render([S.channel_report(tmp_path, "fs", DAY)], None, DAY)
    assert "| L_fs_99 | N3 Bài N3 |" in text and "| UNKNOWN | thiếu CTR |" in text


def test_giai_doan_thua_cua_short_dung_engaged_views(tmp_path):
    new = [video("A", "short", "2026-11-25", **{"28d_views": 100, "28d_avp": 90.0}),
           video("B", "short", "2026-11-25", **{"28d_views": 5000, "28d_avp": 90.0}),
           video("C", "short", "2026-11-25", **{"28d_views": 5000, "28d_avp": 20.0}),
           video("D", "short", "2026-11-25", **{"28d_views": 5000, "28d_avp": 90.0}),
           video("E", "short", "2026-12-05", **{"7d_views": 5000, "7d_avp": 90.0})]      # hf_brief chưa đóng cửa sổ
    export(tmp_path, "bud", "2026-12-06", baseline_videos() + new)
    hf = {f"oldS{i}": {"views": 1000, "engagedViews": 500} for i in range(6)}            # mốc ở lại xem 50%
    hf.update(B={"views": 1000, "engagedViews": 200}, C={"views": 1000, "engagedViews": 600},
              D={"views": 1000, "engagedViews": 600}, A={"views": 100, "engagedViews": None})
    (tmp_path / "chunks_cache" / "brief").mkdir(parents=True)
    (tmp_path / "chunks_cache" / "brief" / "metrics_bud.json").write_text(json.dumps(hf))
    r = S.channel_report(tmp_path, "bud", DAY)
    got = {x["id"]: x["stage"] for x in r["weekly"]["rows"]}
    assert got == {"A": "chưa được phát", "B": "thua mở đầu", "C": "thua thân bài", "D": "đạt", "E": S.UNKNOWN}
    text = S.render([r], None, DAY)
    assert "| thua mở đầu | 0 | 0 | 0 | 1 |" in text and "| UNKNOWN | 0 | 1 | 0 | 1 |" in text


def test_short_thieu_metrics_hf_la_unknown(tmp_path):
    export(tmp_path, "fs", "2026-12-06", baseline_videos() + [video("B", "short", "2026-11-25", **{"28d_views": 5000, "28d_avp": 90.0})])
    r = S.channel_report(tmp_path, "fs", DAY)
    assert not r["has_hf"] and r["weekly"]["rows"][0]["stage"] == S.UNKNOWN
    assert "tỉ lệ ở lại xem của Short là UNKNOWN" in S.render([r], None, DAY)


def test_thieu_ban_xuat_vsd_va_chon_ban_moi_nhat(tmp_path, capsys):
    export(tmp_path, "fs", "2026-11-01", [video("OLD", "long", "2026-10-30")])
    export(tmp_path, "fs", "2026-12-01", [video("NEW", "long", "2026-11-30")])
    export(tmp_path, "fs", "2026-12-20", [video("FUTURE", "long", "2026-12-19")])        # sau --date: không lấy
    assert S.find_export(tmp_path, "fs", DAY)[0] == date(2026, 12, 1)
    assert S.find_export(tmp_path, "fs", date(2026, 10, 1)) is None
    assert S.channel_report(tmp_path, "vsd", DAY) == {"channel": "vsd", "missing": "chưa có bản xuất"}
    out = tmp_path / "ops_out"
    assert S.main(["--channels", "fs,vsd", "--date", "2026-12-07", "--root", str(tmp_path), "--out", str(out)]) == 0
    p = out / "2026-12-07" / "scorecard.md"
    assert capsys.readouterr().out.strip() == str(p)
    text = p.read_text(encoding="utf-8")
    assert "## VSD\n\n_chưa có bản xuất_" in text and "Bản xuất 2026-12-01 (cũ 6 ngày), 1 video." in text
    assert "NEW" in text and "FUTURE" not in text
    assert "_Chưa có `output/cl_staging/ops/predictions.jsonl`._" in text


def test_du_doan_toi_han_chi_liet_ke(tmp_path):
    ops = tmp_path / "output" / "cl_staging" / "ops"
    ops.mkdir(parents=True)
    rows = [{"topic": "den-han", "channel": "FS", "check": "2026-12-05", "pred": {"views_7d": [100, 300]}},
            {"video_id": "vidX", "channel": "bud", "check_at": "2026-12-07T09:00:00", "views_7d": [1, 2]},
            {"topic": "chua-toi", "channel": "fs", "check": "2026-12-20", "pred": {"views_7d": [1, 2]}},
            {"topic": "kenh-khac", "channel": "MIM", "check": "2026-12-01", "pred": {"views_7d": [1, 2]}}]
    (ops / "predictions.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\nkhông phải json\n", encoding="utf-8")
    due = S.due_predictions(ops / "predictions.jsonl", DAY, ["fs", "bud"])
    assert [d.get("topic") or d.get("video_id") for d in due] == ["den-han", "vidX"]
    p = S.run(tmp_path, ["fs", "bud"], DAY)
    assert p == ops / "2026-12-07" / "scorecard.md"
    text = p.read_text(encoding="utf-8")
    assert '| 2026-12-05 | FS | den-han | {"views_7d": [100, 300]} |' in text and "chua-toi" not in text


# ---------------- vòng sửa 1: thiếu số là UNKNOWN, không phải 0; chặn dưới/trên ghi rõ ----------------
BUD_END = date(2027, 1, 31)
TOTAL_ONLY = [{"Content type": "Total", "Subscribers": 77}]


def bud_text(tmp_path, day=DAY, **kw):
    export(tmp_path, "bud", "2026-12-01", **kw)
    r = S.channel_report(tmp_path, "bud", day)
    return r["ypp"], S.render([r], None, day)


def test_bud_thieu_content_type_365d_in_khoang_gio_moi_ngay(tmp_path):
    vids = [video("L1", "long", "2026-01-01", **{"365d_watch_h": 700.0}), video("S1", "short", "2026-03-01", **{"365d_watch_h": 300.0})]
    y, text = bud_text(tmp_path, videos=vids, daily=[("2025-12-01", 1000.0), ("2026-11-29", 1050.0)])
    assert (y["long"], y["long_hi"]) == (700.0, 1750.0) and not y["long_exact"]
    assert "| Cần thêm mỗi ngày | từ 40.9 đến 60.0 giờ Long/ngày (còn thiếu từ 2,250.0 đến 3,300.0 giờ) |" in text


def test_bud_thieu_daily_365d_chan_tren_unknown(tmp_path):
    y, text = bud_text(tmp_path, videos=[video("L1", "long", "2026-01-01", **{"365d_watch_h": 700.0})])
    assert y["total"] is None and y["long"] == 700.0 and y["long_hi"] is None and not y["long_exact"]
    assert "| Giờ Long (tính cho YPP) | >= 700.0 (chặn dưới; chặn trên: UNKNOWN) |" in text
    assert "| Tiến độ so 4,000 giờ | >= 17.5% (chặn trên: UNKNOWN) |" in text
    assert "| Cần thêm mỗi ngày | tối đa 60.0 giờ Long/ngày (chặn dưới: UNKNOWN; còn thiếu tối đa 3,300.0 giờ (chặn dưới: UNKNOWN)) |" in text


def test_bud_khong_co_gio_nao_van_in_han(tmp_path):
    vids = [video("L1", "long", "2026-01-01"), video("S1", "short", "2026-03-01")]         # không ô *_watch_h nào
    y, text = bud_text(tmp_path, videos=vids, daily=[("2026-11-29", 500.0)])
    assert y["long"] is None and y["short"] is None and y["long_hi"] is None and y["missing_videos"] == 2
    assert "| Giờ Long (tính cho YPP) | UNKNOWN |" in text and "| Tiến độ so 4,000 giờ | UNKNOWN |" in text
    assert "| Số ngày còn lại tới 2027-01-31 | 55 |" in text and "| Cần thêm mỗi ngày | UNKNOWN |" in text


def test_bud_dung_ngay_han_qua_han_va_da_dat(tmp_path):
    t = lambda h: [{"Content type": "Videos", "Watch time (hours)": h}, {"Content type": "Shorts", "Watch time (hours)": 1}]  # noqa: E731
    _, text = bud_text(tmp_path, day=BUD_END, videos=[], type365=t(1000))
    assert "| Số ngày còn lại tới 2027-01-31 | 0 |" in text
    assert "| Cần thêm mỗi ngày | hôm nay là hạn cuối, còn thiếu 3,000.0 giờ |" in text
    _, text = bud_text(tmp_path, day=date(2027, 2, 1), videos=[], type365=t(1000))
    assert "| Số ngày còn lại tới 2027-01-31 | -1 |" in text and "| Cần thêm mỗi ngày | đã qua hạn |" in text
    for day in (DAY, BUD_END, date(2027, 2, 1)):                                           # đã đạt thì không báo qua hạn
        _, text = bud_text(tmp_path, day=day, videos=[], type365=t(4000))
        assert "| Cần thêm mỗi ngày | đã đạt 4,000 giờ |" in text


def test_content_type_chi_co_dong_total_khong_thanh_0_gio(tmp_path):
    assert S.type_hours(TOTAL_ONLY) == {"long": None, "short": None, "other": None, "subs": 77}
    vids = [video("L1", "long", "2026-01-01", **{"365d_watch_h": 60.0}), video("S1", "short", "2026-03-01", **{"365d_watch_h": 40.0})]
    export(tmp_path, "fs", "2026-12-01", vids, daily=[("2025-12-01", 150.0), ("2026-11-29", 50.0)],
           type365=TOTAL_ONLY, type_life=TOTAL_ONLY, life_start="2026-10-01")
    y = S.channel_report(tmp_path, "fs", DAY)["ypp"]
    assert y["from_videos"] and y["subs"] == 77                    # không nhận 0 giờ "chính xác" từ bảng chỉ có Total
    assert (y["long"], y["long_hi"], y["long_exact"], y["short_exact"]) == (60.0, 160.0, False, False)
    export(tmp_path, "vsd", "2026-12-01", [], type365=TOTAL_ONLY)
    y = S.channel_report(tmp_path, "vsd", DAY)["ypp"]
    assert y["long"] is None and y["short"] is None and not y["long_exact"]


def test_daily_365d_rong_gio_xem_thi_tong_unknown(tmp_path):
    vids = [video("L1", "long", "2026-01-01", **{"365d_watch_h": 60.0}), video("S1", "short", "2026-03-01", **{"365d_watch_h": 40.0})]
    export(tmp_path, "fs", "2026-12-01", vids, daily=[("2025-12-01", ""), ("2026-11-29", 100.0)])
    y = S.channel_report(tmp_path, "fs", DAY)["ypp"]
    assert y["total"] is None and y["long_hi"] is None and not y["long_exact"] and not y["short_exact"]
    assert y["window"] == (date(2025, 12, 1), date(2026, 11, 29))
    assert "| Giờ xem cả kênh (mọi loại) | UNKNOWN |" in S.render([S.channel_report(tmp_path, "fs", DAY)], None, DAY)


def test_tong_kenh_nho_hon_tong_video_khong_bao_chinh_xac(tmp_path):
    vids = [video("L1", "long", "2026-01-01", **{"365d_watch_h": 60.0}), video("S1", "short", "2026-03-01", **{"365d_watch_h": 40.0}),
            video("L2", "long", "2026-02-01")]
    export(tmp_path, "fs", "2026-12-01", vids, daily=[("2026-11-29", 90.0)])               # 90 < 60 + 40
    r = S.channel_report(tmp_path, "fs", DAY)
    y = r["ypp"]
    assert y["inconsistent"] and y["long_hi"] is None and not y["long_exact"] and y["missing_videos"] == 1
    text = S.render([r], None, DAY)
    assert ">= 60.0 (chặn dưới; chặn trên: UNKNOWN)" in text and "chặn trên của giờ Long là UNKNOWN" in text
    export(tmp_path, "bud", "2026-12-01", vids[:2], daily=[("2026-11-29", 100.0)])          # khớp tổng: chính xác thật
    y = S.channel_report(tmp_path, "bud", DAY)["ypp"]
    assert y["long_exact"] and y["short_exact"] and y["long"] == y["long_hi"] == 60.0


def test_gio_tron_doi_kep_chan_tren_nhung_khong_thanh_chinh_xac(tmp_path):
    vids = [video("L1", "long", "2026-01-01", **{"365d_watch_h": 60.0}), video("S1", "short", "2026-03-01", **{"365d_watch_h": 40.0}),
            video("S2", "short", "2026-03-02")]
    export(tmp_path, "fs", "2026-12-01", vids, daily=[("2026-11-29", 500.0)],
           type_life=[{"Content type": "Videos", "Watch time (hours)": 60}, {"Content type": "Shorts", "Watch time (hours)": 900}])
    r = S.channel_report(tmp_path, "fs", DAY)
    y = r["ypp"]
    assert (y["long"], y["long_hi"]) == (60.0, 60.0) and not y["long_exact"] and not y["short_exact"]
    text = S.render([r], None, DAY)
    assert "| 40.0 (chặn dưới) |" in text and "1 video không có số giờ ở kỳ nào" in text


def test_video_thieu_format_duoc_dem_va_bao(tmp_path):
    vids = baseline_videos() + [video("NF1", "", "2026-11-25", **{"28d_views": 900, "28d_watch_h": 7.0}),
                                video("NF2", "", "2026-11-26"),
                                video("L1", "long", "2026-11-25", **{"28d_views": 400, "28d_impressions": 5000, "28d_ctr": 6.0,
                                                                     "28d_avp": 41.0, "28d_watch_h": 3.0})]
    export(tmp_path, "fs", "2026-12-06", vids)
    r = S.channel_report(tmp_path, "fs", DAY)
    assert r["ypp"]["no_format"] == 2 and r["ypp"]["missing_videos"] == 1 and r["ypp"]["long"] == 63.0   # 7 giờ của NF1 không cộng bừa
    w = r["weekly"]
    assert w["no_format"] == 2 and {x["id"]: x["stage"] for x in w["rows"] if x["format"] == S.UNKNOWN} == {"NF1": S.UNKNOWN, "NF2": S.UNKNOWN}
    assert sum(sum(c.values()) for c in w["counts"][28].values()) == 1
    text = S.render([r], None, DAY)
    assert "2 video trong 28 ngày thiếu loại video (format)" in text and "**Thiếu loại video (format)**" in text
    assert "| NF1 Bài NF1 |" in text and "2 video thiếu loại video nên không cộng được" in text


def test_it_hon_base_min_n_video_moc_thi_unknown(tmp_path):
    old = [v for v in baseline_videos() if v["format"] == "long"][:S.BASE_MIN_N - 1]
    new = video("N", "long", "2026-11-25", **{"28d_views": 400, "28d_impressions": 5000, "28d_ctr": 6.0, "28d_avp": 41.0})
    export(tmp_path, "fs", "2026-12-06", old + [new])
    w = S.channel_report(tmp_path, "fs", DAY)["weekly"]
    assert w["base"]["long"] == {"ctr": None, "avp": None, "stay": None}
    assert (w["rows"][0]["stage"], w["rows"][0]["note"]) == (S.UNKNOWN, "thiếu mốc CTR của kênh")
    assert "Long CTR UNKNOWN%" in S.render([S.channel_report(tmp_path, "fs", DAY)], None, DAY)


def test_cua_so_7_va_28_ngay_khong_lay_du_mot_ngay(tmp_path):
    m = {"7d_views": 400, "28d_views": 500, "90d_views": 600}
    vids = [video("A6", "long", "2026-11-30", **m), video("A7", "long", "2026-11-29", **m),
            video("A27", "long", "2026-11-09", **m), video("A28", "long", "2026-11-08", **m)]
    export(tmp_path, "fs", "2026-12-06", vids)
    w = S.channel_report(tmp_path, "fs", DAY)["weekly"]
    assert {r["id"]: (r["age"], r["m"]["period"]) for r in w["rows"]} == {"A6": (6, "7d"), "A7": (7, "28d"), "A27": (27, "28d")}
    assert sum(w["counts"][7]["long"].values()) == 1 and sum(w["counts"][28]["long"].values()) == 3


def _short_ledger(root, ch, plans, ledger):
    d = root / "output" / "cl_staging" / ch
    d.mkdir(parents=True, exist_ok=True)
    (d / "plan_x.json").write_text(json.dumps(plans, ensure_ascii=False), encoding="utf-8")
    (d / "uploaded.json").write_text(json.dumps(ledger), encoding="utf-8")


def test_short_theo_lo_nhan_trung_vi_ty_le_va_chua_du_mau(tmp_path):
    plans = ([{"id": f"t{i}", "lane": "tuoi"} for i in range(5)]
             + [{"id": f"c{i}", "lane": "tuoi", "test_cell": "F1"} for i in range(2)] + [{"id": "z"}])
    ledger = {**{f"t{i}": f"VT{i}" for i in range(5)}, "c0": "VC0", "c1": "VC1", "z": "VZ", "gone": "VG"}
    _short_ledger(tmp_path, "fs", plans, ledger)
    export(tmp_path, "fs", "2026-12-06", baseline_videos())
    hf = {"VT0": {"views": 200}, "VT1": {"views": 1500}, "VT2": {"views": 900}, "VT3": {"views": 3000},
          "VT4": {"views": 1000}, "VC0": {"views": 50}, "VG": {"views": 10}}          # VC1, VZ chưa đóng cửa sổ
    (tmp_path / "chunks_cache" / "brief").mkdir(parents=True)
    (tmp_path / "chunks_cache" / "brief" / "metrics_fs.json").write_text(json.dumps(hf))
    r = S.channel_report(tmp_path, "fs", DAY)
    lots = {g["label"]: g for g in r["lots"]["lots"]}
    assert r["lots"]["metric"].startswith("view 7 ngày") and r["lots"]["shorts"] == 9
    t = lots["làn tuoi"]
    assert (t["n"], t["median"], t["hit_share"], t["best"], t["worst"], t["enough"]) == (5, 1000, 0.6, (3000, "t3"), (200, "t0"), True)
    assert (lots["ô thử F1"]["n"], lots["ô thử F1"]["missing"], lots["ô thử F1"]["enough"]) == (1, 1, False)
    assert lots["UNKNOWN (plan thiếu nhãn)"]["median"] is None and lots["không còn plan cục bộ"]["n"] == 1
    text = S.render([r], None, DAY)
    assert "### Short theo lô" in text
    assert "| làn tuoi | 5 | 0 | 1,000 | 60% | t3 (3,000) | t0 (200) | đủ mẫu |" in text
    assert "| ô thử F1 | 1 | 1 | 50 | 0% | c0 (50) | c0 (50) | chưa đủ mẫu (cần ≥5) |" in text
    assert "views_24h: UNKNOWN" in text


def test_short_theo_lo_khong_in_dat_thua_tung_short(tmp_path):
    export(tmp_path, "bud", "2026-12-06", baseline_videos() + [video("A", "short", "2026-11-25", **{"28d_views": 100})])
    _short_ledger(tmp_path, "bud", [{"id": "a", "lane": "doi"}], {"a": "A"})
    r = S.channel_report(tmp_path, "bud", DAY)
    assert r["weekly"]["rows"][0]["stage"] == "chưa được phát"      # vẫn đếm trong bảng giai đoạn
    text = S.render([r], None, DAY)
    assert "Short có giai đoạn thua" not in text and "| 2026-11-25 |" not in text
    assert "view trọn đời tới ngày bản xuất" in text and "| làn doi | 0 | 1 | UNKNOWN |" in text   # bản xuất thiếu lifetime_views


def test_short_theo_lo_khong_co_so_xem(tmp_path):
    _short_ledger(tmp_path, "vsd", [], [])
    (tmp_path / "pipelines" / "vsd").mkdir(parents=True)
    (tmp_path / "pipelines" / "vsd" / "uploaded.json").write_text(json.dumps([{"id": "gt_a", "video_id": "V1"}]))
    r = S.channel_report(tmp_path, "vsd", DAY)
    assert r["lots"]["metric"] is None and r["lots"]["lots"][0]["label"] == "không còn plan cục bộ"
    assert "_Không có số xem" in S.render([r], None, DAY)
