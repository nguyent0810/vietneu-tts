"""#982: chấm dự đoán (tên trường cũ/mới, CTR/AVP từ sổ video, độ lệch), móc sau analytics_pull_183, thẻ điểm,
sổ A/B có thuộc tính (add --attr, tag, patterns --by-attr, overdue, record mở rộng). Dữ liệu GIẢ, không mạng."""
import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tools" / "lead"))
import ab_log as L  # noqa: E402
import score_predictions as sp  # noqa: E402
import video_ledger as vl  # noqa: E402


def _load(rel, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


sc = _load("tools/lead/scorecard.py", "t982_scorecard")
TODAY = date(2030, 3, 1)


def _analytics(root, views=100):
    d = root / "analytics" / "CK" / "183"
    d.mkdir(parents=True)
    (d / "meta.json").write_text(json.dumps({"end": "2030-02-28"}), encoding="utf-8")
    (d / "videos.json").write_text(json.dumps([{"id": "V1", "published_at": "2030-01-01T10:00:00Z"},
                                               {"id": "V2", "published_at": "2030-01-01T10:00:00Z"}]), encoding="utf-8")
    rows = [{"day": f"2030-01-{i:02d}", "views": views // 7} for i in range(1, 29)]
    (d / "video_x_day.json").write_text(json.dumps({"V1": {"rows": rows}, "V2": {"rows": rows}}), encoding="utf-8")
    return root / "analytics"


def _ledger(tmp_path):
    c = vl.open_ledger(tmp_path / "led.sqlite")
    vl.add_obs(c, "V1", "CK", "2030-02-20", "studio", "ctr_w28", 3.0)
    vl.add_obs(c, "V1", "CK", "2030-02-20", "studio", "avp_life", 60.0)
    return c


ROWS = [
    {"video_id": "V1", "channel": "CK", "topic": "a", "check": "2030-01-08", "khuon": "k1",
     "pred": {"views_7d": [100, 300], "ctr": [1.0, 2.0], "avp": [30, 50]}},
    {"video_id": "V1", "channel": "CK", "topic": "b", "check_at": "2030-01-08",
     "pred": {"views_7d": [10, 20], "ctr_pct": [2.0, 4.0], "avp_pct": [50, 70]}},
    {"video_id": "V2", "channel": "CK", "topic": "c", "check_at": "2030-01-08",
     "pred": {"views_7d": [1, 5], "ctr": [1.0, 2.0], "avp": [30, 50]}},
]


def test_cham_ten_truong_cu_moi_va_ctr_avp(tmp_path):
    adir = _analytics(tmp_path)
    c = _ledger(tmp_path)
    res = sp.score(ROWS, TODAY, adir, ledger=c, with_ledger=True)
    by = {(x["topic"], x["horizon"]): x for x in res}
    # views: thực tế 7 ngày đầu = 14*7 = 98
    assert by[("a", "views_7d")]["actual"] == 98 and by[("a", "views_7d")]["status"] == "thấp hơn"
    assert by[("b", "views_7d")]["status"] == "cao hơn" and by[("c", "views_7d")]["status"] == "cao hơn"
    # ctr/ctr_pct, avp/avp_pct
    assert by[("a", "ctr")]["actual"] == 3.0 and by[("a", "ctr")]["status"] == "cao hơn"
    assert by[("b", "ctr")]["actual"] == 3.0 and by[("b", "ctr")]["status"] == "trúng"
    assert by[("a", "avp")]["actual"] == 60.0 and by[("a", "avp")]["status"] == "cao hơn"
    assert by[("b", "avp")]["status"] == "trúng"
    # V2 chưa có số trong sổ video: ghi lý do, không ghi 0, không có `actual`
    for h in ("ctr", "avp"):
        assert by[("c", h)]["status"] == "chưa có số" and "actual" not in by[("c", h)]
    c.close()


def test_ti_so_lech():
    assert sp.deviation([100, 300], 98) == (0.49, "thấp hơn khoảng")
    assert sp.deviation([1.0, 2.0], 3.0) == (2.0, "cao hơn khoảng")
    assert sp.deviation([30, 50], 40) == (1.0, "trong khoảng")
    assert sp.deviation([0, 0], 5)[0] is None


def test_dong_diem_co_ratio_direction_khuon(tmp_path):
    adir = _analytics(tmp_path)
    res = sp.score(ROWS, TODAY, adir)   # không bật sổ video: không có dòng ctr/avp
    assert {x["horizon"] for x in res} == {"views_7d"}
    a = next(x for x in res if x["topic"] == "a")
    assert a["ratio"] == 0.49 and a["direction"] == "thấp hơn khoảng" and a["khuon"] == "k1"


def test_khong_co_so_video_thi_chua_co_so(tmp_path, capsys):
    adir = _analytics(tmp_path)
    pj = tmp_path / "p.jsonl"
    pj.write_text("\n".join(json.dumps(r) for r in ROWS) + "\n", encoding="utf-8")
    out = tmp_path / "scored.jsonl"
    rc = sp.main(["--predictions", str(pj), "--analytics-dir", str(adir), "--today", "2030-03-01",
                  "--out", str(out), "--ledger", str(tmp_path / "khong_co.sqlite"), "--write"])
    assert rc == 0
    text = capsys.readouterr().out
    assert "chưa có sổ video" in text and "chưa có số" in text
    written = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert {x["horizon"] for x in written} == {"views_7d"}   # chỉ dòng có số thật mới được ghi


def test_chua_toi_han_khong_cham_ctr(tmp_path):
    adir = _analytics(tmp_path)
    c = _ledger(tmp_path)
    res = sp.score(ROWS, date(2030, 1, 5), adir, ledger=c, with_ledger=True)
    assert all(x["status"] == "chưa tới hạn" for x in res if x["horizon"] in ("ctr", "avp", "views_7d"))
    c.close()


# ---- móc sau analytics_pull_183 ----
def test_loi_cham_khong_doi_ma_thoat(monkeypatch, capsys):
    ap = _load("scripts/analytics_pull_183.py", "t982_pull")

    def boom(argv=None):
        raise RuntimeError("hỏng giả")
    monkeypatch.setattr(sp, "main", boom)
    ap._score_hook(Path("data/analytics"))   # không ném
    assert "bỏ qua" in capsys.readouterr().out

    monkeypatch.setattr(sp, "main", lambda argv=None: (_ for _ in ()).throw(SystemExit(2)))
    ap._score_hook(Path("data/analytics"))   # SystemExit của argparse cũng chỉ là cảnh báo
    assert "bỏ qua" in capsys.readouterr().out


# ---- soát PR #993: số lớn không ra dạng mũ ----
def test_bang_cham_va_the_diem_in_du_chu_so_voi_so_tu_mot_trieu(tmp_path):
    assert [sp.fmt_num(v) for v in (1000000, 2500000.0, 1234567, 800, 1500.5, 1.25, 0.49, 3, 0.00001)] == \
        ["1000000", "2500000", "1234567", "800", "1500.5", "1.25", "0.49", "3", "0.00001"]
    assert f"{1234567:g}" == "1.23457e+06"      # lý do bỏ ":g": vừa ra dạng mũ vừa mất chữ số
    md = sp.render([{"key": "V1", "horizon": "views_7d", "range": [1000000.0, 2500000.0], "actual": 1234567,
                     "status": "trúng", "ratio": 0.705}])
    assert "| 1000000-2500000 | 1234567 | trúng, lệch x0.705 |" in md and "e+" not in md
    ops = tmp_path / "output/ops"
    ops.mkdir(parents=True)
    (ops / "predictions.jsonl").write_text(json.dumps({"video_id": "V1", "channel": "MIM"}) + "\n", encoding="utf-8")
    (ops / "predictions_scored.jsonl").write_text(json.dumps(
        {"key": "V1", "channel": "MIM", "topic": "a", "horizon": "views_7d", "range": [1234567, 2500000.0], "actual": 3000000,
         "status": "cao hơn", "ratio": 1.607, "scored_at": "2030-02-27"}) + "\n", encoding="utf-8")
    card = sc.build(tmp_path, tmp_path / "x.sqlite", date(2030, 3, 1), with_jobs=False)
    assert "dự đoán 1234567-2500000, thực 3000000 (cao hơn)" in card and "e+0" not in card


# ---- thẻ điểm ----
def test_scorecard_so_that_va_giu_dong_cu(tmp_path):
    ops = tmp_path / "output/ops"
    ops.mkdir(parents=True)
    (ops / "predictions.jsonl").write_text(json.dumps({"video_id": "V1", "channel": "CK", "khuon": "k1"}) + "\n", encoding="utf-8")
    md = sc.build(tmp_path, tmp_path / "x.sqlite", date(2030, 3, 1), with_jobs=False)
    assert "Chưa có dự đoán nào được chấm" in md      # chưa có file điểm: giữ dòng cũ
    scored = [
        {"key": "V1", "channel": "CK", "topic": "a", "horizon": "views_7d", "range": [100, 300], "actual": 98,
         "status": "thấp hơn", "scored_at": "2030-02-27"},                       # dòng điểm cũ, chưa có ratio/khuon
        {"key": "V9", "channel": "CK", "topic": "b", "horizon": "views_7d", "range": [10, 30], "actual": 20,
         "status": "trúng", "ratio": 1.0, "khuon": "k2", "scored_at": "2030-02-27"},
        {"key": "V8", "channel": "CL", "topic": "c", "horizon": "ctr", "range": [1, 3], "actual": 6,
         "status": "cao hơn", "scored_at": "2030-01-01"},
    ]
    (ops / "predictions_scored.jsonl").write_text("".join(json.dumps(x) + "\n" for x in scored), encoding="utf-8")
    md = sc.build(tmp_path, tmp_path / "x.sqlite", date(2030, 3, 1), with_jobs=False)
    assert "Chưa có dự đoán nào được chấm" not in md
    assert "| CK | 2 | 1 (50%) | 1 | 0 | x0.74 |" in md      # trung vị của 0.49 và 1.0
    assert "| CL | 1 | 0 (0%) | 0 | 1 | x3.00 |" in md
    assert "| k1 | 1 |" in md and "| k2 | 1 |" in md


# ---- sổ A/B ----
ALLOWED = {"title_kind": ["tu_khoa", "nghich_ly"], "thumb_kind": ["mat_lon", "vat_the"]}


def _ab():
    d = {"tests": [], "picks": {}}
    L.add(d, "A1", "CK", "x", "both", "2030-01-01", variants=["u", "v", "w"], allowed_attrs=ALLOWED,
          attrs={"t1": {"title_kind": "tu_khoa", "thumb_kind": "mat_lon"}, "t2": {"title_kind": "nghich_ly", "thumb_kind": "mat_lon"}})
    L.add(d, "A2", "CK", "y", "both", "2030-01-01", allowed_attrs=ALLOWED,
          attrs={"t1": {"title_kind": "tu_khoa"}, "t2": {"title_kind": "nghich_ly"}})
    L.add(d, "OLD", "CK", "z", "thumb", "2030-01-01")           # bản ghi cũ, không thuộc tính
    L.add(d, "TIE", "CK", "z2", "thumb", "2030-01-01", allowed_attrs=ALLOWED, attrs={"t1": {"title_kind": "tu_khoa"}})
    L.record(d, "A1", "win", "t2", 60)
    L.record(d, "A2", "win", "t1")
    L.record(d, "OLD", "win", "t1")
    L.record(d, "TIE", "tie")
    return d


def test_attrs_tu_choi_ngoai_danh_sach():
    d = {"tests": [], "picks": {}}
    with pytest.raises(ValueError):
        L.add(d, "X", "CK", "t", "both", "2030-01-01", allowed_attrs=ALLOWED, attrs={"t1": {"title_kind": "la"}})
    with pytest.raises(ValueError):
        L.add(d, "X", "CK", "t", "both", "2030-01-01", allowed_attrs=ALLOWED, attrs={"t1": {"mau_sac": "do"}})
    assert d["tests"] == []                                      # lỗi thì không ghi gì
    L.add(d, "X", "CK", "t", "both", "2030-01-01")               # không thuộc tính vẫn hợp lệ
    assert "attrs" not in d["tests"][0]


def test_danh_sach_di_kem_repo_doc_duoc_va_dung_dang():
    """File danh sách đi kèm repo phải là JSON đọc được, đúng dạng. KHÔNG ghim chữ của `_ghi_chu` hay một giá trị cụ thể:
    khi chủ kênh duyệt hoặc đổi danh sách, Lead sửa file dữ liệu là xong, CI không đỏ vì một dòng ghi chú."""
    raw = json.loads((ROOT / "data" / "ab_attrs.json").read_text(encoding="utf-8"))   # JSON hỏng thì đỏ ở đây, không âm thầm thành rỗng
    got = L.load_attrs()
    assert set(got) == set(L.ATTR_DIMS)
    for dim, group in L.ATTR_DIMS.items():
        assert isinstance(raw.get(group), list) and all(isinstance(x, str) and x.strip() for x in raw[group]), group
        assert got[dim] == raw[group], dim


def test_tag_bu_va_tu_choi():
    d = {"tests": [], "picks": {}}
    L.add(d, "A", "CK", "x", "both", "2030-01-01")
    t = L.tag(d, "A", "2", "tu_khoa", "mat_lon", ALLOWED)
    assert t["attrs"] == {"t2": {"title_kind": "tu_khoa", "thumb_kind": "mat_lon"}}
    L.tag(d, "A", "t2", thumb_kind="vat_the", allowed_attrs=ALLOWED)
    assert t["attrs"]["t2"] == {"title_kind": "tu_khoa", "thumb_kind": "vat_the"}
    with pytest.raises(ValueError):
        L.tag(d, "A", "1", "bay", allowed_attrs=ALLOWED)
    with pytest.raises(ValueError):
        L.tag(d, "ZZ", "1", "tu_khoa", allowed_attrs=ALLOWED)
    with pytest.raises(ValueError):
        L.tag(d, "A", "1", allowed_attrs=ALLOWED)


def test_patterns_theo_thuoc_tinh():
    d = _ab()
    stats, sk = L.attr_stats(d, "CK")
    # A1: thắng t2 (nghich_ly, mat_lon); thua t1 (tu_khoa, mat_lon). A2: thắng t1 (tu_khoa); thua t2 (nghich_ly)
    assert stats[("title_kind", "tu_khoa")] == [1, 1]
    assert stats[("title_kind", "nghich_ly")] == [1, 1]
    assert ("thumb_kind", "mat_lon") not in stats        # mọi nhánh cùng mat_lon: không đếm
    # hoà bị bỏ; OLD thiếu thuộc tính; A1 có thumb_kind giống nhau ở cả hai nhánh nên nhóm thumb_kind bị bỏ qua
    assert sk == {"no_result": 1, "no_attrs": 1, "same_group": 1}
    assert L.attr_stats(d, "CL") == ({}, {"no_result": 0, "no_attrs": 0, "same_group": 0})
    md = L.attr_table(d, "CK", md=True)
    assert "| title_kind | tu_khoa | 1 | 1 | 2 |" in md and "bỏ qua 1" in md and "1 lượt nhóm thuộc tính không đổi" in md
    assert "chưa có thử nghiệm" in L.attr_table(d, "CL")


def test_patterns_dang_cu_giu_nguyen(tmp_path, monkeypatch, capsys):
    f = tmp_path / "log.json"
    f.write_text(json.dumps({"tests": [{"video_id": "O", "channel": "CK", "topic": "t", "mode": "thumb", "variants": [],
                                        "start": "2030-01-01", "due": "2030-01-15", "result": "win", "winner": "t1",
                                        "share": 55.0, "notes": ""}], "picks": {}}), encoding="utf-8")
    monkeypatch.setattr(L, "LOG", f)
    assert L.main(["patterns", "--channel", "CK"]) == 0
    assert "CK: 1 kết luận" in capsys.readouterr().out
    assert L.main(["patterns", "--channel", "CK", "--md"]) == 0   # bản ghi cũ không làm hỏng lệnh mới
    assert "chưa có thử nghiệm" in capsys.readouterr().out


def test_overdue(capsys, monkeypatch, tmp_path):
    d = {"tests": [], "picks": {}}
    L.add(d, "P1", "CK", "a", "thumb", "2030-01-01", "2030-01-10")
    L.add(d, "P2", "CL", "b", "thumb", "2030-01-01", "2030-01-20")
    L.add(d, "P3", "CL", "c", "thumb", "2030-01-01", "2030-01-10")
    L.add(d, "P4", "CL", "d", "thumb", "2030-01-01", "2030-02-10")
    L.record(d, "P3", "tie")
    got = L.overdue(d, "2030-01-20")
    assert [(t["video_id"], n) for t, n in got] == [("P1", 10)]       # P2 đúng hạn thì chưa quá
    assert [t["video_id"] for t in L.due(d, "2030-01-20")] == ["P1", "P2"]
    f = tmp_path / "log.json"
    L.save(d, f)
    monkeypatch.setattr(L, "LOG", f)
    assert L.main(["overdue", "--today", "2030-01-25"]) == 0
    out = capsys.readouterr().out
    assert "2 thử nghiệm quá hạn" in out and "quá 15 ngày" in out
    assert json.loads(f.read_text(encoding="utf-8")) == json.loads(json.dumps(d))   # chỉ đọc


def test_record_mo_rong_va_ban_cu(tmp_path, monkeypatch):
    d = {"tests": [], "picks": {}}
    L.add(d, "R", "MIM", "x", "both", "2030-01-01")
    t = L.record(d, "R", "none", impressions={"t1": 1200, "2": "1100"}, ctr={"t1": 4.5}, ended="2030-01-20",
                 reason="Studio chưa chốt")
    assert t["impressions"] == {"t1": 1200.0, "t2": 1100.0} and t["ctr"] == {"t1": 4.5}
    assert t["ended"] == "2030-01-20" and t["reason"] == "Studio chưa chốt"
    with pytest.raises(ValueError):
        L.record(d, "R", "none", impressions={"t1": "abc"})
    with pytest.raises(ValueError):
        L.record(d, "R", "none", ended="không phải ngày")
    L.add(d, "S", "MIM", "y", "both", "2030-01-01")
    t2 = L.record(d, "S", "tie", share=50)
    assert not {"impressions", "ctr", "ended", "reason"} & set(t2)    # không truyền thì như cũ
    # CLI
    f = tmp_path / "log.json"
    L.save({"tests": [], "picks": {}}, f)
    monkeypatch.setattr(L, "LOG", f)
    assert L.main(["add", "--video", "C", "--channel", "CK", "--topic", "t", "--mode", "both", "--start", "2030-01-01",
                   "--attr", "t1:title_kind=tu_khoa,thumb_kind=mat_lon"]) == 0
    assert L.main(["add", "--video", "D", "--channel", "CK", "--topic", "t", "--mode", "both", "--start", "2030-01-01",
                   "--attr", "t1:title_kind=khong_co"]) == 2
    assert L.main(["tag", "D0", "--variant", "1", "--title-kind", "tu_khoa"]) == 2
    assert L.main(["record", "--video", "C", "--result", "win", "--winner", "t1", "--impressions", "t1=10",
                   "--ctr", "t1=2.5", "--ended", "2030-01-12"]) == 0
    saved = json.loads(f.read_text(encoding="utf-8"))["tests"][0]
    assert saved["attrs"]["t1"]["title_kind"] == "tu_khoa" and saved["ctr"] == {"t1": 2.5}


def test_noi_doc_so_nhan_ca_ban_ghi_cu_lan_moi():
    d = _ab()
    summary = sc.ab_summary(d, *sc.window(date(2030, 3, 1), 7))
    assert summary["done"] == 4 and summary["open"] == 0


def test_ctr_chi_cham_so_quan_sat_sau_han(tmp_path):
    adir = _analytics(tmp_path)
    c = vl.open_ledger(tmp_path / "led.sqlite")
    vl.add_obs(c, "V1", "CK", "2030-01-05", "studio", "ctr_w28", 9.0)   # thu trước hạn 2030-01-08
    row = [{"video_id": "V1", "channel": "CK", "topic": "a", "check": "2030-01-08", "pred": {"views_7d": [1, 2], "ctr": [1.0, 2.0]}},
           {"video_id": "V1", "channel": "CK", "topic": "n", "pred": {"views_7d": [1, 2], "ctr": [1.0, 2.0]}}]
    res = {(x["topic"], x["horizon"]): x for x in sp.score(row, TODAY, adir, ledger=c, with_ledger=True)}
    x = res[("a", "ctr")]
    assert x["status"] == "chưa có số" and "2030-01-05" in x["note"] and "2030-01-08" in x["note"] and "actual" not in x
    assert res[("n", "ctr")]["actual"] == 9.0                  # không có hạn thì giữ cách cũ
    vl.add_obs(c, "V1", "CK", "2030-01-20", "studio", "ctr_w28", 1.5)
    y = {(x["topic"], x["horizon"]): x for x in sp.score(row[:1], TODAY, adir, ledger=c, with_ledger=True)}[("a", "ctr")]
    assert y["actual"] == 1.5 and y["obs_day"] == "2030-01-20" and y["obs_metric"] == "ctr_w28"
    c.close()


def test_ctr_da_cham_thi_dong(tmp_path):
    adir = _analytics(tmp_path)
    c = vl.open_ledger(tmp_path / "led.sqlite")
    vl.add_obs(c, "V1", "CK", "2030-02-01", "studio", "ctr_w28", 3.0)
    row = [{"video_id": "V1", "channel": "CK", "topic": "a", "check": "2030-01-08", "pred": {"views_7d": [1, 2], "ctr": [1.0, 2.0]}}]
    out = tmp_path / "scored.jsonl"
    sp.write_scored(out, sp.score(row, TODAY, adir, ledger=c, with_ledger=True))
    vl.add_obs(c, "V1", "CK", "2030-02-20", "studio", "ctr_w28", 7.0)   # số trong sổ đổi
    sp.write_scored(out, sp.score(row, TODAY, adir, ledger=c, with_ledger=True))
    got = {json.loads(x)["horizon"]: json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()}
    assert got["ctr"]["actual"] == 3.0                         # không trôi
    assert got["views_7d"]["actual"] == 98
    c.close()
