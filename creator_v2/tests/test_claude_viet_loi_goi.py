import sys
from pathlib import Path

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


def test_prompt_has_placeholders_and_no_forced_ban():
    text = PROMPT.read_text(encoding="utf-8")
    assert "{LUAT_KENH}" in text and "{DOC_TRUOC}" in text
    assert 'Người kể nói với "bạn"' not in text
    assert "claude_viet_loi_goi.py" in text
