"""Dòng chỉ có nhãn ("[DIỄN Ý] ‖") không được sinh câu rỗng: TTS trả âm thanh rỗng và cả chuỗi giọng dừng (20/12/2026)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motion" / "long"))

import script_lines as SL  # noqa: E402


def test_label_only_line_merges_into_previous_sentence():
    md = "## CH01 · Tên\n\nCâu đầu.\nÔng nói họ sợ.\n[DIỄN Ý] ‖\n\nCâu sau.\n"
    lines = SL.parse(md)[0]["lines"]
    assert lines[1] == {"t": "Ông nói họ sợ.", "diy": 1, "p": SL.LONG_PAUSE}
    assert lines[2] == "Câu sau." and len(lines) == 3


def test_label_only_first_line_is_dropped():
    lines = SL.parse("## CH01 · Tên\n\n[DIỄN Ý] ‖\nCâu đầu.\n")[0]["lines"]
    assert [x if isinstance(x, str) else x["t"] for x in lines] == ["Câu đầu."]
