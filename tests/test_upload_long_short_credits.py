"""upload_long: bậc gọn nhất khi mô tả > 5000 byte (Cấp Cô Độc 15/12, ~40 tư liệu CC BY): Commons -> curid,
gộp ColBase, bỏ ` — đã chỉnh` lặp. Không gọi mạng: _commons_pageids được thay."""
import importlib.util
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def U(monkeypatch):
    cwd = os.getcwd()
    spec = importlib.util.spec_from_file_location("upload_long_short", ROOT / "tools/publish/upload_long.py")
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    finally:
        os.chdir(cwd)
    return mod


TEXT = """Tư liệu hình ảnh:
• ColBase / Japan Search (CC BY 4.0): https://colbase.nich.go.jp/collection_items/tnm/TC-754 — đã chỉnh
• Sailko «Gandhara…» (CC BY 3.0): https://commons.wikimedia.org/wiki/File:Gandhara,_periodo_kushan.JPG — đã chỉnh
• ColBase / Japan Search (CC BY 4.0): https://colbase.nich.go.jp/collection_items/kyohaku/C%E7%94%B258 — đã chỉnh
• Zde (CC BY-SA 4.0): https://commons.wikimedia.org/wiki/File:Unknown_missing.jpg — đã chỉnh
• The Met (CC0): 24 tư liệu"""


def test_shorten_keeps_every_source(U, monkeypatch):
    monkeypatch.setattr(U, "_commons_pageids", lambda titles: {"File:Gandhara,_periodo_kushan.JPG": 33890431})
    out = U._shorten(TEXT)
    assert "https://commons.wikimedia.org/?curid=33890431" in out
    assert "File:Unknown_missing.jpg" in out                       # không tra được id -> giữ URL dài
    assert out.count("ColBase") == 1 and "tnm/TC-754" in out and "kyohaku/C%E7%94%B258" in out
    assert "— đã chỉnh" not in out and out.endswith("Các tư liệu trên đã được chỉnh (cắt khung, màu).")
    assert "The Met (CC0): 24 tư liệu" in out
    assert len(out.encode()) < len(TEXT.encode())


def test_shorten_network_error_keeps_long_urls(U, monkeypatch):
    def boom(*a, **k):
        raise OSError("offline")
    monkeypatch.setattr("urllib.request.urlopen", boom)
    out = U.shorten_commons_urls(TEXT)
    assert out == TEXT


def test_no_edit_note_when_nothing_edited(U, monkeypatch):
    monkeypatch.setattr(U, "_commons_pageids", lambda titles: {})
    out = U._shorten("Tư liệu hình ảnh:\n• The Met (CC0): 3 tư liệu")
    assert "đã được chỉnh" not in out


class _Resp:
    def __init__(self, data):
        self.data = data

    def read(self):
        import json
        return json.dumps(self.data).encode()


def test_pageids_parse_normalized_missing_and_parens(U, monkeypatch):
    api = {"query": {
        "normalized": [{"from": "File:Gandhara (1).jpg", "to": "File:Gandhara (1).jpg"},
                       {"from": "File:foo bar.jpg", "to": "File:Foo bar.jpg"}],
        "pages": {"11": {"pageid": 11, "title": "File:Gandhara (1).jpg"},
                  "22": {"pageid": 22, "title": "File:Foo bar.jpg"},
                  "-1": {"missing": "", "title": "File:Gone.jpg"}}}}
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=30: _Resp(api))
    text = ("a: https://commons.wikimedia.org/wiki/File:Gandhara_(1).jpg\n"
            "b: https://commons.wikimedia.org/wiki/File:foo_bar.jpg\n"
            "c: (https://commons.wikimedia.org/wiki/File:Gone.jpg)\n"
            "d: (https://commons.wikimedia.org/wiki/File:Gandhara_(1).jpg)")
    out = U.shorten_commons_urls(text)
    assert "a: https://commons.wikimedia.org/?curid=11" in out
    assert "b: https://commons.wikimedia.org/?curid=22" in out
    assert "c: (https://commons.wikimedia.org/wiki/File:Gone.jpg)" in out   # missing -> giữ URL dài
    assert "d: (https://commons.wikimedia.org/?curid=11)" in out            # ngoặc ngoài không bị nuốt


def test_single_colbase_keeps_direct_link(U, monkeypatch):
    monkeypatch.setattr(U, "_commons_pageids", lambda titles: {})
    out = U._shorten("• ColBase / Japan Search (CC BY 4.0): https://colbase.nich.go.jp/collection_items/tnm/TC-754 — đã chỉnh")
    assert "https://colbase.nich.go.jp/collection_items/tnm/TC-754" in out and " + " not in out


def test_short_tier_only_when_tight_still_too_long(U, monkeypatch):
    calls = []

    def fake_credits(rid, compact=False, ids=True, tight=False, short=False):
        calls.append(short)
        return "Tư liệu hình ảnh:\n" + ("x" * (6000 if not (tight and short) else 100))
    monkeypatch.setattr(U, "credits", fake_credits)
    monkeypatch.setattr(U, "chapters", lambda row: ["0:00 Mở đầu"])
    monkeypatch.setattr(U, "music_line", lambda row: "")
    row = {"id": "L_x", "series": "bud", "title": "T", "script": ["a", "b", "c"]}
    assert len(U.description(row).encode()) <= 5000 and calls == [False, False, False, False, True]

    calls.clear()

    def tight_fits(rid, **kw):
        calls.append(kw.get("short", False))
        return "Tư liệu hình ảnh:\n" + ("x" * (100 if kw.get("tight") else 6000))
    monkeypatch.setattr(U, "credits", tight_fits)
    U.description(row)
    assert calls == [False, False, False, False]                          # bậc tight vừa đủ -> không gọi short



def test_group_commons_by_author_licence(U):
    """Nan Đà 21/12 (~45 tư liệu Commons, 5690 byte): bậc cuối gộp cùng tác giả + giấy phép, GIỮ tiêu đề (CC 2.x/3.0
    bắt buộc), mã trùng ghi một lần, dòng không tác giả (pdvideo "X — «…»") và dòng khác giữ nguyên."""
    text = """Tư liệu hình ảnh:
• Bernard Gagnon «North Torana, Sanchi 01» (CC BY-SA 3.0): https://commons.wikimedia.org/?curid=1
• Anandajoti (CC BY-SA 4.0): https://commons.wikimedia.org/?curid=2
• Bernard Gagnon «East Torana…» (CC BY-SA 3.0): https://commons.wikimedia.org/?curid=3
• Bernard Gagnon «North Torana, Sanchi 01» (CC BY-SA 3.0): https://commons.wikimedia.org/?curid=1
• Bernard Gagnon «Other» (CC BY 2.0): https://commons.wikimedia.org/?curid=4
• Phim tư liệu — «Old film» (Public Domain): https://commons.wikimedia.org/?curid=5
• The Met (CC0): 24 tư liệu"""
    out = U._group_commons(text).split("\n")
    assert out == ["Tư liệu hình ảnh:",
                   "• Bernard Gagnon (CC BY-SA 3.0): https://commons.wikimedia.org/?curid=1 «North Torana, Sanchi 01», "
                   "?curid=3 «East Torana…»",
                   "• Anandajoti (CC BY-SA 4.0): https://commons.wikimedia.org/?curid=2",
                   "• Bernard Gagnon (CC BY 2.0): https://commons.wikimedia.org/?curid=4 «Other»",
                   "• Phim tư liệu — «Old film» (Public Domain): https://commons.wikimedia.org/?curid=5",
                   "• The Met (CC0): 24 tư liệu"]
