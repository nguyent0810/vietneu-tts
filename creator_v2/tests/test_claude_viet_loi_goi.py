import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import claude_viet_loi_goi as G  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PROMPT = REPO / "docs" / "prompts" / "viet_loi" / "claude_viet_loi.md"


def test_bud_pack_takes_third_person_rule_from_kenh_luat():
    luat, doc = G.build_pack("BUD")
    assert luat.startswith("LUẬT KÊNH BUD\nCác điều bắt buộc:")
    assert "kể chủ yếu ngôi thứ ba" in luat
    assert "Giọng:" in luat
    assert doc.startswith("ĐỌC TRƯỚC KHI VIẾT")


def test_fs_pack_keeps_ban_viewpoint():
    luat, _ = G.build_pack("FS")
    assert 'kể ngôi "bạn"' in luat


def test_channel_without_section_returns_only_doc(capsys):
    luat, doc = G.build_pack("VSD")
    assert luat == "" and doc
    assert G.main(["vsd"]) == 0
    assert "chưa có mục VSD" in capsys.readouterr().err


def test_unknown_channel_exits_nonzero(capsys):
    assert G.main(["xyz"]) != 0
    assert "kênh lạ" in capsys.readouterr().err
    with pytest.raises(ValueError):
        G.build_pack("GPT")


def _tpl_with(tmp_path, monkeypatch, kenh_luat_text):
    tpl = tmp_path / "tpl"
    tpl.mkdir()
    (tpl / "kenh_luat.md").write_text(kenh_luat_text, encoding="utf-8")
    (tpl / "doc_truoc_khi_viet.md").write_text("đầu\n\n---\n\nĐỌC TRƯỚC KHI VIẾT\nx\n", encoding="utf-8")
    monkeypatch.setattr(G.V, "TEMPLATES", tpl)


def test_section_missing_giong_raises(tmp_path, monkeypatch):
    _tpl_with(tmp_path, monkeypatch, "## BUD (Phật giáo)\nLuật kênh:\nCác điều bắt buộc: x\n")
    with pytest.raises(SystemExit):
        G.build_pack("BUD")


def test_missing_section_only_tolerated_for_vsd(tmp_path, monkeypatch):
    _tpl_with(tmp_path, monkeypatch, "## FS (Phong Thuỷ)\nLuật kênh:\nCác điều bắt buộc: y\nGiọng: z\n")
    assert G.build_pack("VSD")[0] == ""
    with pytest.raises(SystemExit):
        G.build_pack("CK")


def test_vsd_with_section_uses_it(tmp_path, monkeypatch):
    _tpl_with(tmp_path, monkeypatch, "## VSD (Văn Sử Địa)\nLuật kênh:\nCác điều bắt buộc: v\nGiọng: g\n")
    assert G.build_pack("VSD")[0] == "LUẬT KÊNH VSD\nCác điều bắt buộc: v\nGiọng: g"


def test_prompt_has_placeholders_and_no_forced_ban():
    text = PROMPT.read_text(encoding="utf-8")
    assert "{LUAT_KENH}" in text and "{DOC_TRUOC}" in text
    assert 'Người kể nói với "bạn"' not in text
    assert "claude_viet_loi_goi.py" in text
