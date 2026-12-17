"""In khối luật kênh + gói "ĐỌC TRƯỚC KHI VIẾT" để dán vào lời giao Claude Sonnet (đường dự phòng khi agy hết lượt).

    creator_v2/.venv/bin/python creator_v2/scripts/claude_viet_loi_goi.py <KÊNH>     # từ gốc repo
    .venv/bin/python scripts/claude_viet_loi_goi.py <KÊNH>                           # từ creator_v2/

KÊNH: FS, BUD, CL, MIM, CK (mục trong kenh_luat.md) hoặc VSD.
Mẫu lời giao: docs/prompts/viet_loi/claude_viet_loi.md (chỗ {LUAT_KENH} và {DOC_TRUOC}).
Lấy luật từ cùng nguồn với `viet_loi_v3.py` (kenh_luat.md, doc_truoc_khi_viet.md) nên hai đường không lệch nhau.
VSD chưa có mục trong kenh_luat.md thì báo và chỉ in gói đọc trước; luật VSD ở docs/script/profiles/vsd.md.
Kênh lạ, hoặc mục kênh thiếu 'Luật kênh:'/'Giọng:', thì thoát mã khác 0.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import viet_loi_v3 as V  # noqa: E402

CHANNELS = ("FS", "BUD", "CL", "MIM", "CK", "VSD")
NO_SECTION_OK = ("VSD",)   # kênh được phép chưa có mục trong kenh_luat.md


def has_section(channel: str) -> bool:
    text = (V.TEMPLATES / "kenh_luat.md").read_text(encoding="utf-8")
    return re.search(rf"(?m)^## {re.escape(channel)} \(", text) is not None


def build_pack(channel: str) -> tuple[str, str]:
    """(LUAT_KENH, DOC_TRUOC). LUAT_KENH rỗng chỉ khi kênh thuộc NO_SECTION_OK và chưa có mục.
    Kênh lạ: ValueError. Mục thiếu 'Luật kênh:'/'Giọng:': SystemExit từ viet_loi_v3.channel_rules."""
    if channel not in CHANNELS:
        raise ValueError(f"kênh lạ {channel!r}; chỉ nhận {', '.join(CHANNELS)}")
    if channel in NO_SECTION_OK and not has_section(channel):
        return "", V.doc_truoc()
    luat, giong = V.channel_rules(channel)
    return f"LUẬT KÊNH {channel}\n{luat}\nGiọng: {giong}", V.doc_truoc()


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    channel = args[0].upper()
    try:
        luat_kenh, doc = build_pack(channel)
    except ValueError as e:
        print(f"[x] {e}", file=sys.stderr)
        return 2
    if not luat_kenh:
        print(f"[!] kenh_luat.md chưa có mục {channel}; luật lấy tay từ docs/script/profiles/{channel.lower()}.md",
              file=sys.stderr)
    print("=== {LUAT_KENH} ===")
    print(luat_kenh)
    print()
    print("=== {DOC_TRUOC} ===")
    print(doc)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()  # console Windows cp1252 không in được tiếng Việt
    raise SystemExit(main())
