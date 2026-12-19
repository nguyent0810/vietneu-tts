"""Nhiều ảnh CC BY: mô tả MIM/CK gom theo giấy phép, vẫn đủ tên, tác giả và link từng ảnh (Y2K 19/12/2026)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import describe  # noqa: E402


def _lines(tmp_path, compact):
    img = tmp_path / "img"
    img.mkdir(exist_ok=True)
    imgs = {}
    for i in range(30):
        imgs[f"c{i:02d}"] = f"File:Anh so {i}.jpg"
        (img / f"c{i:02d}.json").write_text(json.dumps({"license": "CC BY 2.0" if i % 3 else "CC BY 4.0", "artist": f"Tac gia {i}"}),
                                            encoding="utf-8")
    return "\n".join(describe.mim_lines({"channel": "MIM", "imgs": imgs}, {"summary": "Tóm tắt", "sources": [], "hashtags": ["a"]},
                                        ["00:00 Mở đầu"], list(imgs), [], [], tmp_path, compact=compact))


def test_gom_giay_phep_van_du_ghi_cong(tmp_path):
    full, short = _lines(tmp_path, False), _lines(tmp_path, True)
    assert len(short.encode("utf-8")) < len(full.encode("utf-8")) - 1000
    assert short.count("creativecommons.org/licenses/by/2.0/") == 1
    assert short.count("creativecommons.org/licenses/by/4.0/") == 1
    for i in range(30):
        assert f"Anh so {i} — Tac gia {i} — https://commons.wikimedia.org/wiki/File:Anh_so_{i}.jpg" in short
