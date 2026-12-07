"""tools/ops/scorecard.py, mục "Soát trước YPP" (07/12/2026): rủi ro reused / inauthentic content của kênh CHƯA vào YPP.
Dữ liệu GIẢ trong thư mục tạm; không mạng, không số thật."""
import json
from datetime import date

from tools.ops import scorecard as S

DAY = date(2026, 12, 7)


def staging(root, lane, rows, ledger, hidden=None):
    d = root / "output" / "cl_staging" / lane
    d.mkdir(parents=True, exist_ok=True)
    (d / "plan_test.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    (d / "uploaded.json").write_text(json.dumps(ledger), encoding="utf-8")
    if hidden is not None:
        (d / "hidden_2026-10-27.json").write_text(json.dumps([{"id": v} for v in hidden]), encoding="utf-8")


def ypp_file(root, **status):
    p = root / "library" / "ypp_status.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"_ghi_chu": "giả", **{k: {"in_ypp": v} for k, v in status.items()}}), encoding="utf-8")


GIANG = ["Câu này nghe quen, nhưng ý của nó không như ta vẫn tưởng.", "Hãy nhìn vào bối cảnh lúc Đức Phật nói câu ấy.",
         "Điều đó áp vào một ngày đi làm của bạn ra sao?", "Thử một lần dừng lại trước khi đáp lời."]
KE = ["“Ý dẫn đầu các pháp, ý làm chủ, ý tạo tác.”", "“Nếu với ý ô nhiễm, nói lên hay hành động.”",
      "“Khổ não bước theo sau, như xe, chân vật kéo.”", "“Nếu với ý thanh tịnh, nói lên hay hành động.”"]


def test_quote_stats_nhan_cau_trich_tu_giong_kinh_canh_quote_va_ngoac_kep():
    q = S.quote_stats({"script": ["**Mở** bài của kênh.", "câu kinh một", "câu kinh hai", "“Câu trong ngoặc.”", "Lời giảng.", "kệ"],
                       "tts": {"alt": {"lines": [2, 3]}}, "visuals": {"6": {"type": "quote"}, "1": {"type": "stat"}}})
    assert (q["lines"], q["quote_lines"], q["run"]) == (6, 4, 3)
    assert S.quote_stats({"script": ["a b", "c"], "voices": ["ke", "kinh"]})["quote_lines"] == 1
    assert S.quote_stats({"script": ["a", "b"], "voices": ["ke", "ta"]})["quote_lines"] == 0       # "ta" = ngôi kể thứ hai, không phải kinh
    assert S.quote_stats({"script": ["Ngài nói “buông” rồi im lặng."]})["quote_lines"] == 0        # trích một chữ giữa câu: không tính
    assert S.quote_stats({})["share"] == 0.0 and S.quote_stats({"script": "một chuỗi"})["lines"] == 0


def test_audit_row_khong_bao_bai_giang_co_vai_cau_ke():
    assert S.audit_row({"script": GIANG * 10 + KE[:2]}, "long") == []
    assert S.audit_row({"script": GIANG + KE[:1], "style": "dustbeam"}, "short") == []          # một câu kệ trong Short là bình thường
    assert S.audit_row({"title": "Vì sao tụng kinh buổi chiều?", "script": GIANG * 10}, "long") == []   # BÀN về tụng kinh, có lời của kênh


def test_audit_bud_liet_ke_ba_loai_rui_ro_va_bo_qua_bai_an_toan(tmp_path):
    ypp_file(tmp_path, bud=False, fs=True)
    long_rows = [
        {"id": "L_bud_giang", "series": "bud", "day": "2026-11-20", "title": "Lời Phật dạy về buông bỏ", "script": GIANG * 10 + KE[:2]},
        {"id": "L_bud_doc", "series": "bud", "day": "2026-11-10", "title": "Kinh Pháp Cú phẩm Song Yếu", "script": KE * 6 + GIANG},
        {"id": "L_bud_doan", "series": "bud", "day": "2026-12-20", "title": "Bài kinh về tâm", "script": GIANG * 12,
         "tts": {"alt": {"lines": list(range(5, 14))}}},
        {"id": "L_bud_tung", "series": "bud", "day": "2026-12-03", "title": "Tụng Kinh Chiều · 30 phút", "script": [],
         "source": "Bản tụng: Wikimedia Commons, CC BY-SA 4.0"},
        {"id": "L_fs_doc", "series": "fs", "day": "2026-11-10", "title": "FS không soát ở đây", "script": KE * 6},
        {"id": "L_bud_chua_dang", "series": "bud", "day": "2026-12-30", "title": "Chưa đăng", "script": KE * 6},
    ]
    staging(tmp_path, "long", long_rows, {"L_bud_giang": "vG", "L_bud_doc": "vD", "L_bud_doan": "vR", "L_bud_tung": "vT",
                                           "L_fs_doc": "vF", "L_bud_kinhchieu": "vK", "L_fs_kinhdich": "vX"})
    short_rows = [
        {"id": "s_anh", "series": "bud", "day": "2026-11-01", "title": "Tượng Phật nằm", "style": "statue_cards",
         "script": ["Tượng Phật nằm.", "Ngài nhập Niết bàn."], "media": {"1": {"kind": "image", "query": "x"}}},
        {"id": "s_anh_vua", "series": "bud", "day": "2026-11-02", "title": "Bốn tư thế", "style": "ai_cards",
         "script": ["Một câu đủ dài để vượt qua ngưỡng chuyển riêng tư nhưng vẫn ít lời giảng lắm đó nha bạn ơi thật vậy mà thôi nhé."]},
        {"id": "s_giang", "series": "bud", "day": "2026-11-03", "title": "Năm phút đầu ngày", "style": "statue_cards", "script": GIANG * 2},
        {"id": "s_clip", "series": "bud", "day": "2026-11-04", "title": "Có clip", "style": "ai_cards", "script": ["Ngắn."],
         "media": {"1": {"kind": "video", "query": "x"}}},
        {"id": "s_an", "series": "bud", "day": "2026-11-05", "title": "Đã ẩn", "style": "statue_cards", "script": ["Ngắn."]},
    ]
    staging(tmp_path, "bud", short_rows, {r["id"]: "v_" + r["id"] for r in short_rows}, hidden=["v_s_an"])
    a = S.channel_report(tmp_path, "bud", DAY)["audit"]
    got = {x["plan"]: x for x in a["items"]}
    assert set(got) == {"L_bud_tung", "L_bud_kinhchieu", "L_bud_doc", "L_bud_doan", "s_anh", "s_anh_vua"}
    assert a["scanned"] == {"long": 4, "short": 4} and a["hidden"] == 1 and a["no_plan"] == 1
    assert "CC BY-SA" in got["L_bud_tung"]["reason"] and got["L_bud_tung"]["action"].startswith(S.A_PRIVATE)
    assert got["L_bud_kinhchieu"]["title"] == S.UNKNOWN and "đăng ngoài plan" in got["L_bud_kinhchieu"]["reason"]
    assert "đọc nguyên văn chiếm" in got["L_bud_doc"]["reason"] and got["L_bud_doc"]["status"] == "công khai"
    assert got["L_bud_doc"]["action"].startswith(S.A_COMMENT) and S.A_PRIVATE in got["L_bud_doc"]["action"]
    assert "trích liền 9 câu" in got["L_bud_doan"]["reason"] and got["L_bud_doan"]["status"] == "hẹn giờ 2026-12-20"
    assert got["L_bud_doan"]["action"] == S.A_COMMENT
    assert got["s_anh"]["action"] == S.A_PRIVATE and "Short ảnh tĩnh" in got["s_anh"]["reason"]
    assert got["s_anh_vua"]["action"].startswith(S.A_KEEP)
    assert [x["rank"] for x in a["items"]] == sorted(x["rank"] for x in a["items"])        # nặng nhất lên đầu
    text = S.render([S.channel_report(tmp_path, "bud", DAY)], None, DAY)
    assert "### Soát trước YPP: rủi ro reused / inauthentic content" in text and "_chưa có bản xuất_" in text
    assert "| L_bud_doc | vD | Long | công khai | Kinh Pháp Cú phẩm Song Yếu |" in text
    assert "Đã soát 4 Long và 4 Short có plan cục bộ; bỏ 1 video đã ẩn; 1 bài trong sổ đăng không còn plan cục bộ" in text
    assert "vF" not in text and "L_bud_giang" not in text and "s_giang" not in text and "L_bud_chua_dang" not in text


def test_audit_chi_in_cho_kenh_chua_vao_ypp(tmp_path):
    ypp_file(tmp_path, bud=False, fs=True)
    staging(tmp_path, "long", [{"id": "L_fs_doc", "series": "fs", "day": "2026-11-10", "title": "T", "script": KE * 6}], {"L_fs_doc": "vF"})
    fs, bud, vsd = (S.channel_report(tmp_path, c, DAY) for c in ("fs", "bud", "vsd"))
    assert fs["in_ypp"] is True and "audit" not in fs
    assert bud["in_ypp"] is False and bud["audit"]["items"] == []
    assert "in_ypp" not in vsd and "audit" not in vsd                     # chưa khai trạng thái: UNKNOWN, không đoán
    text = S.render([fs, bud, vsd], None, DAY)
    assert text.count("### Soát trước YPP") == 1 and "_Không thấy dấu hiệu nào theo ngưỡng hiện tại._" in text
    assert "Chưa khai trạng thái YPP của kênh" in text.split("## VSD")[1]
    assert "Soát trước YPP" not in text.split("## BUD")[0]
    ypp_file(tmp_path, bud=True, fs=False)                               # đổi cấu hình là đổi kênh được soát
    assert "audit" not in S.channel_report(tmp_path, "bud", DAY)
    assert [x["plan"] for x in S.channel_report(tmp_path, "fs", DAY)["audit"]["items"]] == ["L_fs_doc"]


def test_cau_hinh_ypp_cua_repo_fs_da_vao_bud_chua(tmp_path):
    st = S.ypp_status(tmp_path)                                           # thư mục tạm không có file: đọc file của repo
    assert st["fs"] is True and st["bud"] is False and st.get("vsd") is None


def test_audit_nam_trong_file_scorecard_va_chi_doc_du_lieu(tmp_path):
    ypp_file(tmp_path, bud=False)
    staging(tmp_path, "long", [{"id": "L_bud_doc", "series": "bud", "day": "2026-11-10", "title": "Đọc kinh", "script": KE * 6}],
            {"L_bud_doc": "vD"})
    before = {p: p.read_bytes() for p in (tmp_path / "output").rglob("*") if p.is_file()}
    out = tmp_path / "ops_out"
    assert S.main(["--channels", "bud", "--date", "2026-12-07", "--root", str(tmp_path), "--out", str(out)]) == 0
    text = (out / "2026-12-07" / "scorecard.md").read_text(encoding="utf-8")
    assert "| L_bud_doc | vD | Long | công khai | Đọc kinh |" in text
    assert {p: p.read_bytes() for p in (tmp_path / "output").rglob("*") if p.is_file()} == before


def test_so_dang_hoac_plan_hong_khong_lam_do_bang_diem(tmp_path):
    ypp_file(tmp_path, bud=False)
    d = tmp_path / "output" / "cl_staging" / "bud"
    d.mkdir(parents=True)
    (d / "plan_hong.json").write_text("{", encoding="utf-8")
    (d / "plan_dict.json").write_text(json.dumps({"khuon": 1}), encoding="utf-8")
    (d / "uploaded.json").write_text(json.dumps({"a": "v1", "b": None}), encoding="utf-8")
    (d / "hidden_x.json").write_text("[1, {\"id\": \"v9\"}]", encoding="utf-8")
    a = S.channel_report(tmp_path, "bud", DAY)["audit"]
    assert a["items"] == [] and a["no_plan"] == 1 and a["scanned"] == {"long": 0, "short": 0}


def test_audit_vsd_doc_so_list_va_muc_hang_doi_dung_lines(tmp_path):
    ypp_file(tmp_path, vsd=False)
    d = tmp_path / "output" / "cl_staging" / "vsd"
    (d / "queue" / "uploaded").mkdir(parents=True)
    (d / "specs").mkdir()
    doc = {"id": "vsd_doc", "channel": "vsd", "lines": KE * 2 + GIANG[:1], "packaging": {"title": "Bình Ngô đại cáo", "publish_slot_utc": "2026-12-20T05:00:00Z"}}
    giang = {"channel": "vsd", "lines": GIANG * 3, "packaging": {"title": "Vì sao Thăng Long đổi tên?"}}      # không có khoá id: lấy tên file
    (d / "queue" / "uploaded" / "vsd_doc.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    (d / "queue" / "uploaded" / "vsd_doc.log.json").write_text("{}", encoding="utf-8")
    (d / "specs" / "vsd_giang.json").write_text(json.dumps(giang, ensure_ascii=False), encoding="utf-8")
    (d / "uploaded.json").write_text(json.dumps([
        {"id": "vsd_doc", "video_id": "vD", "publish_at": "2026-11-20T05:00:00+00:00"},
        {"id": "vsd_giang", "video_id": "vG", "publish_at": "2026-11-21T05:00:00+00:00"},
        {"id": "vsd_mat", "video_id": "vM"}, {"id": "hong"}, "rác"]), encoding="utf-8")
    a = S.channel_report(tmp_path, "vsd", DAY)["audit"]
    assert a["scanned"] == {"long": 0, "short": 2} and a["no_plan"] == 1          # không còn âm thầm báo 0 video
    assert [(x["plan"], x["video"], x["title"], x["status"]) for x in a["items"]] == [
        ("vsd_doc", "vD", "Bình Ngô đại cáo", "hẹn giờ 2026-12-20")]
    assert "đọc nguyên văn chiếm" in a["items"][0]["reason"]
    assert "| vsd_doc | vD | Short |" in S.render([S.channel_report(tmp_path, "vsd", DAY)], None, DAY)


def test_audit_vsd_doc_ca_thu_muc_pipeline_va_lay_ngay_tu_so(tmp_path):
    ypp_file(tmp_path, vsd=False)
    d = tmp_path / "pipelines" / "vsd"
    (d / "queue" / "uploaded").mkdir(parents=True)
    (d / "queue" / "uploaded" / "v1.json").write_text(json.dumps({"id": "v1", "lines": KE * 2, "packaging": {"title": "Chiếu dời đô"}},
                                                                 ensure_ascii=False), encoding="utf-8")
    (d / "uploaded.json").write_text(json.dumps([{"id": "v1", "video_id": "vA", "publish_at": "2026-11-20T05:00:00+00:00"}]), encoding="utf-8")
    a = S.channel_report(tmp_path, "vsd", DAY)["audit"]
    assert [(x["plan"], x["status"]) for x in a["items"]] == [("v1", "công khai")] and a["scanned"]["short"] == 1
