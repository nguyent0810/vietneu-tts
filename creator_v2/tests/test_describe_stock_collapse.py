import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import describe  # noqa: E402


def test_many_pexels_collapse_keeps_real_sources(tmp_path):
    img = tmp_path / "img"
    img.mkdir()
    imgs, used = {}, []
    for i in range(61):
        k = f"p{i:02d}"
        imgs[k] = f"EXT:pexels:{i}"
        used.append(k)
        (img / f"{k}.json").write_text(json.dumps({"license": "Pexels License", "artist": f"Tác giả {i}",
            "title": f"Ảnh stock số {i} " + "x" * 30, "page": f"https://www.pexels.com/photo/{i}/"}), encoding="utf-8")
    imgs["c1"] = "File:Tay chatbot.jpg"
    used.append("c1")
    (img / "c1.json").write_text(json.dumps({"license": "CC BY-SA 4.0", "artist": "Nguyen Van A"}), encoding="utf-8")
    src = [f"Báo {i} — bài báo số {i} rất dài: https://example.com/{i}" for i in range(12)]
    spec = {"channel": "MIM", "imgs": imgs}
    meta = {"summary": "Tóm tắt", "sources": src, "hashtags": ["a"]}
    L = describe.mim_lines(spec, meta, ["0:00 Mở đầu"], used, [], [], tmp_path)
    text = "\n".join(L)
    assert len(text.encode("utf-8")) < 5000
    assert "61 ảnh stock từ Pexels" in text
    assert text.count("pexels.com/photo") == 0
    assert "Nguyen Van A" in text and "CC BY-SA 4.0" in text   # Commons giữ từng dòng, đủ ghi công
    for x in src:
        assert x in text
    assert "nguồn khác" not in text


def test_own_art_is_one_line_without_fake_commons_link(tmp_path):
    img = tmp_path / "img"
    img.mkdir()
    imgs = {f"dg{i:02d}": f"EXT:own:dg{i:02d}" for i in range(1, 15)}
    for k in imgs:
        (img / f"{k}.json").write_text(json.dumps({"license": "own", "artist": "Kênh thử"}), encoding="utf-8")
    meta = {"summary": "Tóm tắt", "sources": ["Báo A: https://example.com/a"]}
    for compact in (False, True):
        text = "\n".join(describe.mim_lines({"channel": "CK", "imgs": imgs}, meta, ["0:00 Mở đầu"], list(imgs), [], [],
                                            tmp_path, compact=compact))
        assert "14 hình vẽ và sơ đồ do kênh tự dựng" in text
        assert "EXT:own" not in text and "Giấy phép own" not in text
