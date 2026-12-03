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

