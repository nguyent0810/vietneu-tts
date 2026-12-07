"""seo_check.ad_lint: cổng chữ hợp quảng cáo (YouTube Help answer/6162278). Đường đăng thật: tests/test_ypp_safety_uploads.py."""
import json

import pytest

import seo_check


def codes(title="", description="", thumb=None):
    return {(i["level"], i["code"]) for i in seo_check.ad_lint({"tiêu đề": title, "mô tả": description, "chữ thumbnail": thumb})}


# Tiêu đề kiểu thật của kênh: KHÔNG được báo gì (kể cả WARN).
CLEAN = [
    "Tuổi Mão 2027: vận hạn, tài lộc, tình duyên cả năm",
    "Lời Phật dạy về buông bỏ",
    "Lời Phật dạy về sinh tử: vì sao không nên sợ cái chết?",
    "Tuổi Dần năm Đinh Mùi 2027: đại hạn hay đại vận?",
    "Con số may mắn của 12 con giáp tháng Giêng",
    "Phạm Thái Tuế 2027: tuổi nào cần cẩn trọng sức khoẻ?",
    "Thiền buông thư 60 phút: chữa lành tâm, ngủ sâu",
    "Kisa Gotami và hạt cải: khi người mẹ mất con",
    "Ngày tốt cưới hỏi tháng 3 năm 2027 cho tuổi Tý",
    "Đức Phật dạy gì về bệnh và thuốc?",
    "Một số đề mục trong kinh Pháp Cú",
    "Buổi sáng niệm Phật, buổi tối ngủ ngon",
    "Trần Hưng Đạo ba lần đánh thắng quân Nguyên",
    "Tuổi Hợi phát tài năm 2027 nhờ đâu?",
    "Vừa hết bệnh, người thợ gốm tìm đến tịnh xá",
    "Khi chưa hết bệnh, Đức Phật vẫn đi khất thực",
    "Vừa khỏi bệnh, vị sư vào phố nghèo",          # kể chuyện, không phải lời hứa chữa bệnh (bud001b_03)
]


@pytest.mark.parametrize("title", CLEAN)
def test_tu_vung_phat_phap_phong_thuy_binh_thuong_khong_bi_bao(title):
    assert codes(title, f"{title}\nKiến thức truyền thống, để tham khảo — không phải kết luận khoa học.") == set()


@pytest.mark.parametrize("text,code", [
    ("Niệm câu này chữa khỏi mất ngủ", "AD_MEDICAL_CLAIM"),
    ("Bài thuốc TRỊ DỨT ĐIỂM đau lưng", "AD_MEDICAL_CLAIM"),
    ("Nghe kinh này là khỏi bệnh", "AD_MEDICAL_CLAIM"),
    ("Niệm đủ 108 lần là hết bệnh", "AD_MEDICAL_CLAIM"),
    ("Đặt vật này đầu giường giúp hết bệnh", "AD_MEDICAL_CLAIM"),
    ("Mẹo trị hết bệnh mất ngủ", "AD_MEDICAL_CLAIM"),
    ("Thiền mỗi ngày, không cần uống thuốc nữa", "AD_MEDICAL_CLAIM"),
    ("Tuổi Mão mua xổ số ngày nào?", "AD_LOTTERY"),
    ("Soi cầu lô đề theo tuổi", "AD_LOTTERY"),
    ("Con số may mắn  trúng lớn hôm nay", "AD_LOTTERY"),          # nhiều khoảng trắng vẫn khớp
    ("Tuổi Thân sắp trúng số độc đắc", "AD_LOTTERY"),
    ("Đm cái số phận", "AD_PROFANITY"),
    ("Cảnh chém đầu ở pháp trường", "AD_GORE"),
    ("Hiện trường máu me sau trận đánh", "AD_GORE"),
])
def test_error_o_tieu_de_mo_ta_va_chu_thumbnail(text, code):
    assert ("ERROR", code) in codes(title=text)
    assert ("ERROR", code) in codes(description="Dòng đầu.\n" + text)
    assert ("ERROR", code) in codes(thumb=["TUỔI MÃO", text])


@pytest.mark.parametrize("text", ["Tuổi này năm sau dễ chết sớm?", "3 con giáp coi chừng đột tử", "Dấu hiệu bệnh nan y theo tướng mặt"])
def test_cau_doa_chet_benh_chi_canh_bao(text):
    got = codes(title=text)
    assert ("WARN", "AD_FEAR_BAIT") in got and not any(level == "ERROR" for level, _ in got)


def test_khop_nguyen_cum_theo_ranh_gioi_tu_va_chuan_unicode():
    import unicodedata
    assert codes("Xem lồng đèn Trung thu") == set() and codes("Buổi lễ cầu an") == set()       # không khớp nửa chữ
    assert ("ERROR", "AD_MEDICAL_CLAIM") in codes(unicodedata.normalize("NFD", "Chữa khỏi mất ngủ"))   # dấu tổ hợp vẫn khớp
    msg = seo_check.ad_lint({"tiêu đề": "Trúng số nhờ xổ số"})[0]["message"]
    assert "tiêu đề: “xổ số”" in msg and "tiêu đề: “trúng số”" in msg


def test_check_row_goi_ad_lint_va_soat_ca_chu_thumbnail():
    row = {"id": "x", "title": "Tuổi Mão 2027 tài lộc", "seo": {"keyword": "Tuổi Mão 2027", "summary": "Tuổi Mão 2027 thế nào"},
           "script": ["Tuổi Mão 2027 có gì."], "tags": ["Tuổi Mão 2027"] + [f"t{i}" for i in range(8)]}
    assert not any(i["code"].startswith("AD_") for i in seo_check.check_row(row))
    for extra, code in (({"title": "Tuổi Mão 2027 trúng số"}, "AD_LOTTERY"), ({"kicker": "CHỮA KHỎI"}, "AD_MEDICAL_CLAIM"),
                        ({"thumb_text": {"a": "xác chết"}}, "AD_GORE"), ({"description": "Tuổi Mão 2027. Ghi đề theo tuổi."}, "AD_LOTTERY")):
        issues = seo_check.check_row({**row, **extra})
        assert {"level": "ERROR", "code": code} in [{"level": i["level"], "code": i["code"]} for i in issues]


def test_cli_seo_check_tra_ma_1_khi_co_loi_quang_cao(tmp_path, monkeypatch, capsys):
    p = tmp_path / "plan.json"
    p.write_text(json.dumps([{"id": "a", "title": "Bài thuốc chữa khỏi mất ngủ", "tags": []}]), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["seo_check.py", str(p)])
    assert seo_check.main() == 1 and "ERROR AD_MEDICAL_CLAIM" in capsys.readouterr().out


def test_file_danh_sach_hong_thi_bao_loi_khong_lang_le_tat(tmp_path):
    bad = tmp_path / "terms.json"
    assert seo_check.ad_lint({"tiêu đề": "x"}, tmp_path / "khong_co.json")[0]["code"] == "AD_TERMS_UNREADABLE"
    bad.write_text("{", encoding="utf-8")
    got = seo_check.ad_lint({"tiêu đề": "x"}, bad)
    assert got[0]["level"] == "ERROR" and seo_check.ad_block_reason(got)


def test_file_danh_sach_trong_repo_co_ghi_nguon_va_du_nhom():
    data = json.loads(seo_check.AD_TERMS.read_text(encoding="utf-8"))
    assert "6162278" in data["_nguon"]
    assert set(data["error"]) == {"AD_MEDICAL_CLAIM", "AD_LOTTERY", "AD_PROFANITY", "AD_GORE"} and set(data["warn"]) == {"AD_FEAR_BAIT"}
    for group in (*data["error"].values(), *data["warn"].values()):
        assert group["cum"] and all(isinstance(x, str) and x == x.strip().lower() for x in group["cum"])
