"""Nhãn đứng sau dấu đóng câu của lời trích không được thành một câu rỗng: TTS trả âm thanh rỗng và `takes` dừng giữa chừng."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.prose_to_script import convert, quote_sentences  # noqa: E402


@pytest.mark.parametrize("quote", ['"Hôm đó tôi không ở đấy."', "Câu một ở đây. Câu hai ở đây.", "Chỉ một câu thôi."])
@pytest.mark.parametrize("label", ["[DIỄN Ý]", "[TRÍCH DỊCH]"])
def test_label_never_becomes_its_own_line(quote, label):
    out = convert(f"## CH00 · Mở\n\nÔng nói:\n\n» {quote} {label}\n\nCâu kể tiếp theo.\n")
    lines = [x for x in out.splitlines() if x.startswith("»")]
    assert lines and all(label in x for x in lines)
    assert all(x.replace("»", "").replace(label, "").strip() for x in lines)


def test_pause_on_dropped_label_moves_to_previous_line():
    assert quote_sentences([("» Câu trích.", None), ("[DIỄN Ý] ‖", None)]) == [("» Câu trích. [DIỄN Ý] ‖", None)]
