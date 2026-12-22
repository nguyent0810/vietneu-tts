"""Sổ video #975: chuỗi theo ngày chỉ ghi thêm, bảng đặc trưng, lệnh `learn.py by`, móc analytics_pull_183.
Dữ liệu GIẢ (id, số, tên tự bịa). Không mạng, không đọc dữ liệu thật."""
import csv
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "lead"))
import ledger_ingest as li  # noqa: E402
import learn  # noqa: E402
import video_ledger as vl  # noqa: E402


@pytest.fixture(autouse=True)
def _no_env(monkeypatch):
    monkeypatch.delenv(vl.ENV_DB, raising=False)


@pytest.fixture
def conn(tmp_path):
    c = vl.open_ledger(tmp_path / "led.sqlite")
    yield c
    c.close()


def n_obs(c):
    return c.execute("SELECT COUNT(*) FROM obs").fetchone()[0]


def test_chi_ghi_them(conn):
    assert vl.add_obs(conn, "v1", "CK", "2030-01-10", "api183", "views", 5)
    assert not vl.add_obs(conn, "v1", "CK", "2030-01-10", "api183", "views", 5)   # kéo lại: không thêm
    assert n_obs(conn) == 1
    assert vl.add_obs(conn, "v1", "CK", "2030-01-10", "api183", "views", 7)       # giá trị đổi: thêm đúng một dòng
    assert n_obs(conn) == 2
    assert [r["value"] for r in vl.get_series(conn, "v1", history=True)] == [5.0, 7.0]   # dòng cũ còn nguyên
    assert [r["value"] for r in vl.get_series(conn, "v1")] == [7.0]
    assert not vl.add_obs(conn, "v1", "CK", "2030-01-10", "api183", "views", None)    # thiếu số: không ghi 0
    assert n_obs(conn) == 2


def _write_183(d: Path, views=10):
    d.mkdir(parents=True, exist_ok=True)
    (d / "meta.json").write_text(json.dumps({"fetched_at": "2030-02-01T00:00:00+00:00", "end": "2030-01-31"}), encoding="utf-8")
    (d / "videos.json").write_text(json.dumps([
        {"id": "vL", "title": "t", "published_at": "2030-01-10T15:00:00Z", "publish_at": None, "privacy": "public",
         "duration": "PT12M5S", "views_life": 100},
        {"id": "vS", "title": "t", "published_at": "2030-01-12T15:00:00Z", "publish_at": None, "privacy": "public",
         "duration": "PT40S", "views_life": 9}]), encoding="utf-8")
    for key, n in (("d7", 7), ("d28", 28), ("d365", 365)):
        (d / f"byvideo_{key}.json").write_text(json.dumps({"start": "x", "end": "2030-01-31", "rows": [
            {"video": "vL", "views": views * n, "estimatedMinutesWatched": 3, "averageViewDuration": 50,
             "averageViewPercentage": 41.5, "subscribersGained": 1, "engagedViews": 2}]}), encoding="utf-8")
    days = {"vL": {"ok": True, "rows": [{"day": f"2030-01-{10 + i}", "views": 10 * (i + 1), "estimatedMinutesWatched": 1,
                                         "subscribersGained": 0} for i in range(8)]},
            "vS": {"ok": False, "reason": "x"}}
    (d / "video_x_day.json").write_text(json.dumps(days), encoding="utf-8")


def test_ingest_api_keo_lai(conn, tmp_path):
    d = tmp_path / "CK" / "183"
    _write_183(d)
    r1 = li.ingest_api(conn, d, "CK")
    assert r1["added"] > 0 and n_obs(conn) == r1["added"]
    assert any("video_x_day" in w for w in r1["warnings"])        # vS thiếu số theo ngày, ghi rõ thay vì 0
    assert vl.get_video_meta(conn, "vL")["duration_s"] == 725 and vl.get_video_meta(conn, "vS")["kind"] == "short"
    before = n_obs(conn)
    r2 = li.ingest_api(conn, d, "CK")                              # kéo lại cùng dữ liệu
    assert r2["added"] == 0 and n_obs(conn) == before
    _write_183(d, views=11)                                        # lần ba có giá trị đổi
    r3 = li.ingest_api(conn, d, "CK")
    assert r3["added"] == 3                                        # views_w7, views_w28, views_w365 của vL
    assert n_obs(conn) == before + 3
    old = vl.get_series(conn, "vL", metric="views_w7", history=True)
    assert [x["value"] for x in old] == [70.0, 77.0]


def test_ingest_api_file_hong_va_thieu(conn, tmp_path):
    d = tmp_path / "CK" / "183"
    _write_183(d)
    (d / "video_x_day.json").write_text("{khong phai json", encoding="utf-8")
    (d / "byvideo_d28.json").unlink()
    rep = li.ingest_api(conn, d, "CK")
    msg = " | ".join(rep["warnings"])
    assert "video_x_day.json hỏng" in msg and "byvideo_d28.json" in msg
    assert vl.get_metric(conn, "vL", "avp") == 41.5                # phần còn lại vẫn nạp
    rep2 = li.ingest_api(conn, tmp_path / "khong_co", "CK")        # cả thư mục thiếu: báo, không ném lỗi
    assert rep2["seen"] == 0 and rep2["warnings"]


def test_views_7d_theo_adr_0015(conn):
    # 12:00 UTC 10/01 = 04:00 PT 10/01. Cửa sổ 10..16/01.
    vl.put_video_meta(conn, "v1", "CK", published_at="2030-01-10T12:00:00Z")
    rows = [("v1", "CK", f"2030-01-{10 + i}", "api183", "views", 10) for i in range(6)]   # mới tới 15/01
    vl.add_obs_many(conn, rows)
    assert vl.get_metric(conn, "v1", "views_7d") is None           # chưa có số của ngày cuối: không đoán
    vl.add_obs(conn, "v1", "CK", "2030-01-16", "api183", "views", 5)
    assert vl.get_metric(conn, "v1", "views_7d") == 65.0
    vl.add_obs(conn, "v1", "CK", "2030-01-17", "api183", "views", 999)   # ngoài cửa sổ: không tính
    assert vl.get_metric(conn, "v1", "views_7d") == 65.0
    # 03:00 UTC 10/01 = 19:00 PT 09/01: ngày PT là 09/01
    assert vl.pt_day("2030-01-10T03:00:00Z") == "2030-01-09"


def test_pt_day_tu_tinh_gio_he_khi_thieu_tzdata(monkeypatch):
    """Máy không có tzdata: tự tính giờ hè Mỹ, kết quả phải như khi có tzdata."""
    import builtins
    real_import = builtins.__import__

    def no_zoneinfo(name, *a, **k):
        if name == "zoneinfo":
            raise ImportError("giả lập thiếu tzdata")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", no_zoneinfo)
    # mùa hè (PDT = UTC-7): 07:30Z là 00:30 PDT cùng ngày; UTC-8 cố định sẽ lùi sai một ngày
    assert vl.pt_day("2030-07-10T07:30:00Z") == "2030-07-10"
    assert vl.pt_day("2030-07-10T06:59:00Z") == "2030-07-09"
    # mùa đông (PST = UTC-8)
    assert vl.pt_day("2030-01-10T07:30:00Z") == "2030-01-09"
    assert vl.pt_day("2030-01-10T08:00:00Z") == "2030-01-10"
    # ranh giới đổi giờ 2030: bắt đầu 10/3 10:00Z, kết thúc 3/11 09:00Z
    assert vl._us_dst(vl.datetime(2030, 3, 10, 9, 59, tzinfo=vl.timezone.utc)) is False
    assert vl._us_dst(vl.datetime(2030, 3, 10, 10, 0, tzinfo=vl.timezone.utc)) is True
    assert vl._us_dst(vl.datetime(2030, 11, 3, 8, 59, tzinfo=vl.timezone.utc)) is True
    assert vl._us_dst(vl.datetime(2030, 11, 3, 9, 0, tzinfo=vl.timezone.utc)) is False


def test_views_28d_va_avp_ctr(conn):
    vl.put_video_meta(conn, "v1", "CK", published_at="2030-01-10T12:00:00Z")
    vl.add_obs(conn, "v1", "CK", "2030-02-01", "api183", "views_w28", 500)     # 22 ngày tuổi: chưa đủ
    assert vl.get_metric(conn, "v1", "views_28d") is None
    vl.add_obs(conn, "v1", "CK", "2030-02-10", "api183", "views_w28", 900)
    assert vl.get_metric(conn, "v1", "views_28d") == 900.0
    vl.add_obs(conn, "v1", "CK", "2030-02-10", "api183", "avp_w28", 30)
    vl.add_obs(conn, "v1", "CK", "2030-02-10", "api183", "avp_w365", 35)
    assert vl.get_metric(conn, "v1", "avp") == 35.0                            # ưu tiên cửa sổ dài
    assert vl.get_metric(conn, "v1", "ctr") is None
    vl.add_obs(conn, "v1", "CK", "2030-02-10", "studio", "ctr_w28", 4.2)
    assert vl.get_metric(conn, "v1", "ctr") == 4.2


def test_bang_mo_rong(conn):
    t = vl.ensure_ext_table(conn, "retention", {"drop_s": "REAL"})
    assert t == "x_retention"
    vl.ensure_ext_table(conn, "retention", {"drop_s": "REAL", "note": "TEXT"})   # thêm cột sau
    vl.put_ext(conn, "retention", "v1", drop_s=12.5)
    vl.put_ext(conn, "retention", "v1", note="ok")
    assert vl.get_ext(conn, "retention", "v1") == {"video_id": "v1", "drop_s": 12.5, "note": "ok"}
    with pytest.raises(ValueError):
        vl.ensure_ext_table(conn, "x; drop table obs", {})
    with pytest.raises(ValueError):
        vl.put_ext(conn, "retention", "v1", cot_la=1)
    with pytest.raises(ValueError):
        vl.put_features(conn, "v1", cot_la=1)


def test_median_ci():
    med, lo, hi = vl.median_ci([1, 2, 3, 4, 5, 6, 7, 8, 9])
    assert med == 5 and lo <= med <= hi and lo >= 1 and hi <= 9
    assert vl.median_ci([4]) == (4, 4, 4)


# ── đặc trưng ───────────────────────────────────────────────────────────────

def _make_root(tmp_path: Path) -> Path:
    root = tmp_path / "creator"
    t = root / "data" / "long" / "demo-topic"
    t.mkdir(parents=True)
    (t / "spec.json").write_text(json.dumps({"title": "x", "channel": "CK", "look": "mono",
                                             "youtube": {"tags": ["a", "b"]}}), encoding="utf-8")
    (t / "plan.md").write_text("- **dạng:** Nghịch lý tiền (cold open)\n- **khuôn:** Số tiền + câu hỏi (H3)\n"
                               "cụm cầu: kiếm tiền\nlăng kính: người mới\n", encoding="utf-8")
    (t / "script.md").write_text("# Tiêu đề\none two three\nfour five\n", encoding="utf-8")
    (t / "ch00.json").write_text(json.dumps({"scenes": [{"type": "photo"}, {"type": "photo"}, {"type": "kinetic"}],
                                             "bgm": {"file": "m1.mp3"}}), encoding="utf-8")
    (t / "ch01.json").write_text(json.dumps({"scenes": [{"type": "map"}], "bgm": {"file": "m1.mp3"}}), encoding="utf-8")
    (t / "ch02.json").write_text("{hong", encoding="utf-8")
    t2 = root / "data" / "long" / "bare-topic"
    t2.mkdir()
    (t2 / "spec.json").write_text(json.dumps({"title": "y", "channel": "CK"}), encoding="utf-8")
    (root / "data" / "variety").mkdir(parents=True)
    (root / "data" / "variety" / "ledger.json").write_text(json.dumps(
        [{"topic": "bare-topic", "channel": "CK", "look": "ink", "bgm": ["z.mp3"]}]), encoding="utf-8")
    db = sqlite3.connect(root / "state.sqlite")
    db.executescript("""CREATE TABLE upload_log (channel TEXT, slug TEXT, title TEXT, state TEXT, video_id TEXT,
        session_uri TEXT, publish_at TEXT, started_at TEXT, done_at TEXT, attempt TEXT, lease_until TEXT);""")
    ins = "INSERT INTO upload_log (channel, slug, state, video_id, publish_at, started_at) VALUES (?,?,?,?,?,'t')"
    for row in [("CK", "long-demo-topic", "done", "vA", "2030-01-10T13:00:00Z"),
                ("CK", "long-bare-topic", "done", "vB", "2030-01-11T01:00:00Z"),
                ("CK", "short-xyz", "done", "vC", "2030-01-12T05:00:00Z"),
                ("CK", "long-chua-xong", "started", "vD", None),
                ("MIM", "long-khac-kenh", "done", "vE", None)]:
        db.execute(ins, row)
    db.commit(); db.close()
    return root


def test_features_moi_video_done_co_mot_dong(conn, tmp_path):
    root = _make_root(tmp_path)
    vl.put_video_meta(conn, "vA", "CK", duration_s=600.0)
    rep = li.build_features(conn, root, ("CK",))
    assert rep["added"] == 3 and rep["seen"] == 3
    ids = {r[0] for r in conn.execute("SELECT video_id FROM features")}
    assert ids == {"vA", "vB", "vC"}                                # không có 'started', không có kênh khác
    a = vl.get_features(conn, "vA")
    assert (a["kind"], a["khuon"], a["dang"], a["cum_cau"], a["lang_kinh"]) == ("long", "Số tiền + câu hỏi", "Nghịch lý tiền", "kiếm tiền", "người mới")
    assert a["khuon_raw"] == "Số tiền + câu hỏi (H3)" and a["hook_type"] == a["dang"]
    assert a["look"] == "mono" and a["bgm"] == "m1.mp3" and a["visuals_count"] == 4
    assert json.loads(a["scene_counts"]) == {"kinetic": 1, "map": 1, "photo": 2}
    assert a["script_word_count"] == 5 and a["pacing_wpm"] == 0.5 and a["publish_hour"] == 13
    assert a["voice"] is None and a["writer"] is None and a["src_mix"] is None   # không có nguồn: NULL
    b = vl.get_features(conn, "vB")
    assert b["look"] == "ink" and b["bgm"] == "z.mp3" and b["khuon"] is None and b["duration_s"] is None
    c = vl.get_features(conn, "vC")
    assert c["kind"] == "short" and c["topic"] is None and c["look"] is None and c["publish_hour"] == 5
    assert any("ch02.json" in w for w in rep["warnings"])           # chNN hỏng được báo, không làm dừng
    assert li.build_features(conn, root, ("CK",))["added"] == 3     # dựng lại: vẫn 3 dòng
    assert conn.execute("SELECT COUNT(*) FROM features").fetchone()[0] == 3


def test_features_thieu_state(conn, tmp_path):
    rep = li.build_features(conn, tmp_path, ("CK",))
    assert rep["seen"] == 0 and any("state.sqlite" in w for w in rep["warnings"])


def test_short_label():
    assert li.short_label("Số tiền + câu hỏi (H3)") == "Số tiền + câu hỏi"
    assert li.short_label("A — giải thích dài") == "A"
    assert li.short_label("") is None and li.short_label(None) is None


# ── learn.py by / show ──────────────────────────────────────────────────────

def _seed(c, vid, ch, khuon, views, kind="long"):
    vl.put_video_meta(c, vid, ch, published_at="2030-01-10T12:00:00Z")
    vl.add_obs_many(c, [(vid, ch, f"2030-01-{10 + i}", "api183", "views", views if i == 0 else 0) for i in range(7)])
    vl.put_features(c, vid, channel=ch, kind=kind, khuon=khuon)


def test_by_trung_vi_va_chua_du_mau(tmp_path, capsys):
    db = tmp_path / "l.sqlite"
    c = vl.open_ledger(db)
    for i, v in enumerate([10, 20, 30, 40, 50]):
        _seed(c, f"a{i}", "CK", "Khuôn A", v)
    for i, v in enumerate([1000, 2000]):
        _seed(c, f"b{i}", "CK", "Khuôn B", v)
    _seed(c, "x0", "MIM", "Khuôn A", 99999)                       # kênh khác: bị lọc
    _seed(c, "n0", "CK", "Khuôn A", 1)
    c.execute("UPDATE features SET khuon=NULL WHERE video_id='n0'")
    vl.put_video_meta(c, "noview", "CK", published_at="2030-01-10T12:00:00Z")
    vl.put_features(c, "noview", channel="CK", kind="long", khuon="Khuôn A")   # chưa có số: bị bỏ qua
    c.commit(); c.close()
    assert learn.main(["--db", str(db), "by", "khuon", "--metric", "views_7d", "--channel", "CK"]) == 0
    out = capsys.readouterr().out
    la = next(x for x in out.splitlines() if "Khuôn A" in x)
    lb = next(x for x in out.splitlines() if "Khuôn B" in x)
    assert " 5 " in la and "30" in la and "chưa đủ mẫu" not in la    # n=5, trung vị 30, có xếp hạng
    assert " 2 " in lb and "chưa đủ mẫu" in lb and "1.500" in lb
    assert "(trống)" in out and "Bỏ qua 1 video" in out
    assert "99.999" not in out and "khoảng tin cậy" in out


def test_by_loi(tmp_path, capsys):
    db = tmp_path / "l.sqlite"
    vl.open_ledger(db).close()
    assert learn.main(["--db", str(db), "by", "cot_khong_co", "--metric", "avp"]) == 2
    assert learn.main(["--db", str(tmp_path / "khong_co.sqlite"), "by", "khuon", "--metric", "avp"]) == 1
    assert not (tmp_path / "khong_co.sqlite").exists()              # lệnh đọc không tạo kho


def test_show(tmp_path, capsys):
    db = tmp_path / "l.sqlite"
    c = vl.open_ledger(db)
    _seed(c, "v1", "CK", "K", 10)
    vl.add_obs(c, "v1", "CK", "2030-01-10", "api183", "views", 12)
    c.close()
    assert learn.main(["--db", str(db), "show", "v1", "--history"]) == 0
    out = capsys.readouterr().out
    assert "views_7d: 12" in out and "chưa có" in out and out.count("kéo ") == 8
    assert learn.main(["--db", str(db), "show", "khong-co"]) == 1


# ── Studio ──────────────────────────────────────────────────────────────────

def test_ingest_studio(conn, tmp_path):
    f = tmp_path / "studio"
    (f / "raw").mkdir(parents=True)
    head = ["Content", "Video title", "Video publish time", "Duration", "Views", "Thumbnail impressions",
            "Thumbnail click-through rate (%)", "Average percentage viewed (%)"]
    with open(f / "raw" / "videos.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(head)
        w.writerow(["Total", "", "", "", "30", "1000", "3", "40"])
        w.writerow(["vL", "t", "Jan 10, 2030", "0:12:05", "20", "800", "4.5", "42"])
        w.writerow(["vX", "t", "Jan 11, 2030", "0:11:00", "10", "", "", "38"])      # thiếu lượt hiển thị và CTR
    (f / "manifest.json").write_text(json.dumps({"channel_id": "UCfake", "collected": "2030-02-02T10:00:00", "reports": [
        {"report": "videos", "period": "28d", "status": "ok", "files": {"table": "raw/videos.csv"}},
        {"report": "traffic_source", "period": "28d", "status": "failed", "reason": "giao diện đổi"}]}), encoding="utf-8")
    rep = li.ingest_studio(conn, f, "CK")
    msg = " | ".join(rep["warnings"])
    assert "traffic_source/28d" in msg and "thiếu impressions_w28: 1" in msg and "thiếu ctr_w28: 1" in msg
    assert vl.get_metric(conn, "vL", "ctr") == 4.5 and vl.get_metric(conn, "vX", "ctr") is None   # thiếu: không phải 0
    assert vl.get_metric(conn, "vX", "avp") == 38.0
    assert li.ingest_studio(conn, f, "CK")["added"] == 0
    bad = li.ingest_studio(conn, tmp_path / "khong_co", "CK")
    assert bad["seen"] == 0 and bad["warnings"]


# ── móc vào analytics_pull_183 ──────────────────────────────────────────────

def _load_pull():
    spec = importlib.util.spec_from_file_location("analytics_pull_183", ROOT / "scripts" / "analytics_pull_183.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _FakePuller:
    def __init__(self, ch, out):
        self.out = out
        out.mkdir(parents=True, exist_ok=True)

    def save(self, name, obj):
        (self.out / name).write_text(json.dumps(obj), encoding="utf-8")

    def video_list(self):
        v = [{"id": "vL", "title": "t", "published_at": "2030-01-10T15:00:00Z", "publish_at": None, "privacy": "public",
              "duration": "PT10M", "views_life": 5}]
        self.save("videos.json", v)
        return v

    def try_q(self, **p):
        return {"ok": True, "rows": []}

    def q(self, **p):
        return []

    def q_videos(self, ids, **p):
        return [{"video": "vL", "views": 7, "estimatedMinutesWatched": 1, "averageViewDuration": 5,
                 "averageViewPercentage": 20.0, "subscribersGained": 0, "engagedViews": 3}]


def _run_pull(monkeypatch, tmp_path):
    pull = _load_pull()
    monkeypatch.setattr(pull, "Puller", _FakePuller)
    monkeypatch.setattr(sys, "argv", ["x", "--channel", "CK", "--end", "2030-01-31", "--out", str(tmp_path / "an")])
    pull.main()


def test_hook_ghi_so_va_khong_doi_file_chup(monkeypatch, tmp_path, capsys):
    _run_pull(monkeypatch, tmp_path)
    assert (tmp_path / "an" / "CK" / "183" / "meta.json").is_file()
    c = sqlite3.connect(tmp_path / "an" / "video_ledger.sqlite")
    assert c.execute("SELECT COUNT(*) FROM obs WHERE video_id='vL' AND metric='views_w28'").fetchone()[0] == 1
    assert "sổ video" in capsys.readouterr().out
    c.close()


def test_hook_loi_khong_lam_hong_lenh_keo(monkeypatch, tmp_path, capsys):
    def boom(*a, **k):
        raise RuntimeError("hỏng giả")
    monkeypatch.setattr(li, "after_pull", boom)
    _run_pull(monkeypatch, tmp_path)                                  # không ném lỗi: mã thoát giữ nguyên
    assert "bỏ qua (RuntimeError" in capsys.readouterr().out
    assert (tmp_path / "an" / "CK" / "183" / "meta.json").is_file()   # file chụp vẫn ghi
    assert not (tmp_path / "an" / "video_ledger.sqlite").exists()


def test_hook_kho_hong_khong_lam_hong_lenh_keo(monkeypatch, tmp_path, capsys):
    (tmp_path / "an").mkdir()
    (tmp_path / "an" / "video_ledger.sqlite").write_bytes(b"day khong phai sqlite" * 50)
    _run_pull(monkeypatch, tmp_path)
    assert "sổ video" in capsys.readouterr().out
