"""upload_long.credits: render có `media_evidence` -> khối "Tư liệu hình ảnh:" (thiết kế 03/12 §2.9). Render cũ: xem
tests/test_upload_long_pexels_credits.py và tests/test_backcompat_stock_credits.py (giữ nguyên)."""
import importlib.util
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def U(tmp_path, monkeypatch):
    cwd = os.getcwd()
    spec = importlib.util.spec_from_file_location("upload_long_ev", ROOT / "tools/publish/upload_long.py")
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    finally:
        os.chdir(cwd)
    monkeypatch.setattr(mod, "OUT", tmp_path)
    return mod


def _ev(source, asset, title, licence, family, url, page, line, author="", mods=(), credit=None):
    return {"schema": 1, "source": source, "asset_id": asset, "page_url": page, "title": title, "author": author,
            "licence": {"name": licence, "url": url, "family": family, "attribution_required": family in ("by", "by-sa")},
            "modifications": list(mods), "line": line, "credit": credit or f"{title} — {licence}"}


SI = _ev("smithsonian", "si:1", "Seated Buddha", "CC0 1.0", "cc0", "https://creativecommons.org/publicdomain/zero/1.0/",
         "https://asia.si.edu/object/F1/", 3, credit="Seated Buddha — Smithsonian, CC0")
SA = _ev("pdvideo", "commons:File:X.webm", "Hanoi street 1925", "CC BY-SA 4.0", "by-sa",
         "https://creativecommons.org/licenses/by-sa/4.0/", "https://commons.wikimedia.org/wiki/File:X.webm", 7,
         author="Ng. Văn B", mods=("cut", "audio_removed"), credit="Hanoi street 1925 — Ng. Văn B, CC BY-SA 4.0, Wikimedia Commons")
PX = [_ev("pixabay", f"pixabay:{i}", "", "Pixabay Content License", "platform", "https://pixabay.com/service/license-summary/",
          f"https://pixabay.com/videos/id-{i}/", 10 + i, author=f"Tác giả {i}", credit=f"Pixabay: Tác giả {i} (https://pixabay.com/videos/id-{i}/)")
      for i in range(15)]


def _write(tmp_path, ev, extra=()):
    (tmp_path / "L_e.render.json").write_text(json.dumps(
        {"media_credits": [e["credit"] for e in ev] + list(extra), "media_evidence": ev}, ensure_ascii=False), encoding="utf-8")


def test_evidence_ra_dinh_dang_moi(U, tmp_path):
    _write(tmp_path, [SI])
    text = U.credits("L_e")
    assert text.startswith("Tư liệu hình ảnh:\n")
    assert "• Smithsonian — Seated Buddha (CC0 1.0): https://asia.si.edu/object/F1/" in text


def test_by_sa_co_ghi_chu_chinh_sua(U, tmp_path):
    _write(tmp_path, [SA])
    text = U.credits("L_e")
    assert "(CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/)" in text
    assert "đã cắt đoạn, bỏ tiếng; phần đã chỉnh phát hành theo CC BY-SA 4.0" in text


def test_credit_khong_co_evidence_van_duoc_ghi_theo_kieu_cu(U, tmp_path):
    _write(tmp_path, [SI], extra=["Pexels: An Bình (https://www.pexels.com/video/b-2/)", "Bình gốm — The Met, CC0", SI["credit"]])
    text = U.credits("L_e")
    lines = text.splitlines()
    assert "Ảnh Pexels: An Bình" in lines and "Bình gốm — The Met, CC0" in lines
    assert sum("Seated Buddha" in ln for ln in lines) == 1          # credit có bằng chứng không bị ghi lặp kiểu cũ
    assert len(lines) == len(set(lines))


def test_ban_gon_gom_stock_giu_tung_dong_bat_buoc_ghi_cong(U, tmp_path):
    _write(tmp_path, [SI, SA, *PX])
    text = U.credits("L_e", compact=True)
    assert "• Pixabay (Pixabay Content License): Tác giả 0" in text and "và 3 tác giả khác" in text
    assert "— mã: " + ", ".join(str(i) for i in range(15)) in text      # mỗi clip vẫn nhận diện được
    assert "Hanoi street 1925" in text and "phát hành theo CC BY-SA 4.0" in text
    assert "• Smithsonian (CC0 1.0): 1 tư liệu" in text


def test_ban_gon_khong_con_cau_tren_khung_hinh(U, tmp_path):
    _write(tmp_path, [SI], extra=["Bình gốm — The Met, CC0"])
    assert "khung hình" not in U.credits("L_e", compact=True)
    (tmp_path / "L_old.render.json").write_text(json.dumps({"media_credits": ["Bình gốm — The Met, CC0"]}), encoding="utf-8")
    old = U.credits("L_old", compact=True)
    assert "khung hình" not in old and "Giấy phép từng tư liệu lưu kèm hồ sơ video." in old



def test_ban_gon_bo_ma_khi_ids_false(U, tmp_path):
    _write(tmp_path, [SI, SA, *PX])
    text = U.credits("L_e", compact=True, ids=False)
    assert "• Pixabay (Pixabay Content License): Tác giả 0" in text and "và 3 tác giả khác" in text
    assert "— mã: " not in text
    assert "Hanoi street 1925" in text and "phát hành theo CC BY-SA 4.0" in text   # BY-SA vẫn đủ dòng


def test_mo_ta_qua_dai_thu_bo_ma_truoc_khi_dung(U, tmp_path, monkeypatch):
    many = [_ev("pexels", f"pexels:{10000000 + i}", "", "Pexels License", "platform", "https://www.pexels.com/license/",
                f"https://www.pexels.com/photo/{10000000 + i}/", 20 + i, author=f"Người chụp {i}",
                credit=f"Pexels: Người chụp {i} (https://www.pexels.com/photo/{10000000 + i}/)") for i in range(600)]
    _write(tmp_path, [SA, *many])
    monkeypatch.setattr(U, "chapters", lambda row: ["0:00 Mở đầu"])
    monkeypatch.setattr(U, "music_line", lambda row: "Nhạc: x")
    row = {"id": "L_e", "series": "bud", "title": "T", "script": ["a", "b", "c"], "seo": {}}
    out = U.description(row)
    assert len(out.encode("utf-8")) <= 5000
    assert "— mã: " not in out and "Hanoi street 1925" in out


def _pexels(n):
    return [_ev("pexels", f"pexels:{10000000 + i}", "", "Pexels License", "platform", "https://www.pexels.com/license/",
                f"https://www.pexels.com/photo/{10000000 + i}/", 20 + i, author=f"Người chụp {i}",
                credit=f"Pexels: Người chụp {i} (https://www.pexels.com/photo/{10000000 + i}/)") for i in range(n)]


def _row(monkeypatch, U, summary=""):
    monkeypatch.setattr(U, "chapters", lambda row: ["0:00 Mở đầu"])
    monkeypatch.setattr(U, "music_line", lambda row: "Nhạc: x")
    return {"id": "L_e", "series": "bud", "title": "T", "script": ["a", "b", "c"], "seo": {"summary": summary} if summary else {}}


def test_mo_ta_vua_ban_gon_muc_2_thi_giu_ma(U, tmp_path, monkeypatch):
    _write(tmp_path, [SA, *_pexels(60)])
    row = _row(monkeypatch, U)
    assert len(U.credits("L_e").encode("utf-8")) > 5000          # bản đầy đủ quá dài -> phải xuống mức 2
    out = U.description(row)
    assert len(out.encode("utf-8")) <= 5000
    assert "— mã: " in out                      # mức 2 đủ chỗ: không bỏ mã


def test_muc_3_van_qua_dai_thi_dung(U, tmp_path, monkeypatch):
    _write(tmp_path, [SA, *_pexels(600)])
    with pytest.raises(SystemExit):
        U.description(_row(monkeypatch, U, summary="dài " * 2000))


def test_platform_khong_tac_gia_khong_ma_ra_dem_so():
    spec = importlib.util.spec_from_file_location("hf_evidence_t", ROOT / "hf_evidence.py")
    E = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(E)
    lic = ("Pexels License", "platform", "https://www.pexels.com/license/", "https://www.pexels.com/photo/1/")
    no_id = [_ev("pexels", "", "", *lic, 3)]
    with_id = [_ev("pexels", "pexels:1", "", *lic, 3)]
    assert "• Pexels (Pexels License): 1 tư liệu" in E.description_lines(no_id, compact=True, ids=False)
    assert "• Pexels (Pexels License): 1 tư liệu" in E.description_lines(with_id, compact=True, ids=False)
    assert "• Pexels (Pexels License):  — mã: 1" in E.description_lines(with_id, compact=True)   # mức 2 giữ nguyên


def test_ban_tight_gom_link_giay_phep_va_dem_nen_tang():
    """14/12: Long 2h12 có 25 ảnh CC BY/BY-SA -> bản gọn vẫn 6,9 KB. Bậc tight: CC giữ tác giả + giấy phép + trang,
    link giấy phép một lần ở cuối, bảo tàng không tác giả gom một dòng theo tiền tố URL, nền tảng chỉ đếm."""
    import hf_evidence
    cb = [_ev("japansearch", f"cb:{i}", f"Amida {i}", "CC BY 4.0", "by", "https://creativecommons.org/licenses/by/4.0/",
              f"https://colbase.nich.go.jp/collection_items/tnm/A-{i}", 20 + i) for i in range(3)]
    sa_img = _ev("commons", "commons:File:Y.jpg", "Stone gate", "CC BY-SA 4.0", "by-sa",
                 "https://creativecommons.org/licenses/by-sa/4.0", "https://commons.wikimedia.org/wiki/File:Y.jpg", 9,
                 author="Basile Morin", mods=("resize",))
    lines = hf_evidence.description_lines([*cb, sa_img, *PX], compact=True, ids=False, tight=True)
    text = "\n".join(lines)
    assert "• Basile Morin (CC BY-SA 4.0): https://commons.wikimedia.org/wiki/File:Y.jpg — đã chỉnh" in lines
    assert ("• ColBase / Japan Search (CC BY 4.0): https://colbase.nich.go.jp/collection_items/tnm/A-0, "
            "https://colbase.nich.go.jp/collection_items/tnm/A-1, https://colbase.nich.go.jp/collection_items/tnm/A-2") in lines
    assert "• Pixabay (Pixabay Content License): 15 tư liệu" in lines
    assert "Tác giả 1" not in text
    assert lines[-1].startswith("Giấy phép: CC BY 4.0 https://creativecommons.org/licenses/by/4.0/; CC BY-SA 4.0 ")
    assert "phần chỉnh phát hành theo cùng giấy phép" in lines[-1]
    assert text.count("creativecommons.org/licenses/by/4.0") == 1


def test_description_xuong_bac_tight_khi_ban_gon_van_qua_5000(U, monkeypatch):
    calls = []

    def fake(rid, compact=False, ids=True, tight=False):
        calls.append((compact, ids, tight))
        return "Tư liệu hình ảnh:\n" + ("x" * 6000 if not tight else "gọn")
    monkeypatch.setattr(U, "credits", fake)
    row = {"id": "L_x", "series": "bud", "title": "T", "script": ["**Mở**", "a", "b"], "seo": {}}
    monkeypatch.setattr(U, "chapters", lambda r: ["0:00 Mở"])
    monkeypatch.setattr(U, "music_line", lambda r: "Nhạc")
    out = U.description(row)
    assert calls == [(False, True, False), (True, True, False), (True, False, False), (True, False, True)]
    assert "gọn" in out


def _tight(evs):
    import hf_evidence
    return hf_evidence.description_lines(evs, compact=True, ids=False, tight=True)


def test_tight_nhanh_bien():
    by_resize = _ev("commons", "c:1", "A", "CC BY 4.0", "by", "https://creativecommons.org/licenses/by/4.0/",
                    "https://commons.wikimedia.org/wiki/File:A.jpg", 1, author="An", mods=("resize",))
    by_crop = _ev("commons", "c:2", "B", "CC BY 4.0", "by", "https://creativecommons.org/licenses/by/4.0/",
                  "https://commons.wikimedia.org/wiki/File:B.jpg", 2, author="Bình", mods=("crop",))
    sa_plain = _ev("commons", "c:3", "C", "CC BY-SA 4.0", "by-sa", "https://creativecommons.org/licenses/by-sa/4.0",
                   "https://commons.wikimedia.org/wiki/File:C.jpg", 3, author="Chi")
    lines = _tight([by_resize, by_crop, sa_plain])
    assert "• An (CC BY 4.0): https://commons.wikimedia.org/wiki/File:A.jpg" in lines
    assert "• Bình (CC BY 4.0): https://commons.wikimedia.org/wiki/File:B.jpg — đã chỉnh" in lines
    assert "phát hành theo cùng giấy phép" not in lines[-1]   # BY-SA không chỉnh, BY đã chỉnh -> không câu SA


def test_tight_sa_chinh_khong_tac_gia_khong_bi_gom_va_giu_cau_sa_khi_thieu_link():
    sa = _ev("commons", "c:4", "D", "CC BY-SA 4.0", "by-sa", "", "https://commons.wikimedia.org/wiki/File:D.jpg", 4,
             mods=("resize",))
    lines = _tight([sa])
    assert lines[0] == "• Wikimedia Commons (CC BY-SA 4.0): https://commons.wikimedia.org/wiki/File:D.jpg — đã chỉnh"
    assert lines[-1] == "Tư liệu CC BY-SA đã chỉnh, phần chỉnh phát hành theo cùng giấy phép."


def test_tight_cc3_giu_ten_tac_pham_va_link_giay_phep_theo_cap():
    a = _ev("commons", "c:5", "Tian Tan Buddha by Beria", "CC BY-SA 3.0", "by-sa",
            "https://creativecommons.org/licenses/by-sa/3.0", "https://commons.wikimedia.org/wiki/File:T.jpg", 5)
    b = _ev("commons", "c:6", "Dom", "CC BY-SA 3.0", "by-sa", "https://creativecommons.org/licenses/by-sa/3.0/de/",
            "https://commons.wikimedia.org/wiki/File:D.jpg", 6, author="Hans")
    lines = _tight([a, b])
    assert lines[0] == "• Wikimedia Commons «Tian Tan Buddha by Beria» (CC BY-SA 3.0): https://commons.wikimedia.org/wiki/File:T.jpg"
    assert "• Hans «Dom» (CC BY-SA 3.0): https://commons.wikimedia.org/wiki/File:D.jpg" in lines
    assert "by-sa/3.0;" in lines[-1] and "by-sa/3.0/de/" in lines[-1]


def test_tight_gom_bao_tang_khu_trung_url():
    cb = [_ev("japansearch", f"cb:{i}", "", "CC BY 4.0", "by", "https://creativecommons.org/licenses/by/4.0/",
              "https://colbase.nich.go.jp/collection_items/tnm/A-1", 10 + i) for i in range(2)]
    lines = _tight(cb)
    assert lines[0] == "• ColBase / Japan Search (CC BY 4.0): https://colbase.nich.go.jp/collection_items/tnm/A-1"
