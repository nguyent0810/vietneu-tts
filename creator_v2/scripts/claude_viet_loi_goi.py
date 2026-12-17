"""In khối luật kênh + gói "ĐỌC TRƯỚC KHI VIẾT" để dán vào lời giao Claude Sonnet (đường dự phòng khi agy hết lượt).

    python scripts/claude_viet_loi_goi.py <KÊNH>        # FS, BUD, CL, MIM, CK (mục trong kenh_luat.md)

Mẫu lời giao: docs/prompts/viet_loi/claude_viet_loi.md (chỗ {LUAT_KENH} và {DOC_TRUOC}).
Lấy luật từ cùng nguồn với `viet_loi_v3.py` (kenh_luat.md, doc_truoc_khi_viet.md) nên hai đường không lệch nhau.
Kênh chưa có mục trong kenh_luat.md (VSD) thì báo và chỉ in gói đọc trước; luật VSD ở docs/script/profiles/vsd.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import viet_loi_v3 as V  # noqa: E402


def build_pack(channel: str) -> tuple[str, str]:
    """(LUAT_KENH, DOC_TRUOC). LUAT_KENH rỗng nếu kenh_luat.md chưa có mục kênh."""
    try:
        luat, giong = V.channel_rules(channel)
        luat_kenh = f"LUẬT KÊNH {channel}\n{luat}\nGiọng: {giong}"
    except SystemExit:
        luat_kenh = ""
    return luat_kenh, V.doc_truoc()


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    channel = args[0].upper()
    luat_kenh, doc = build_pack(channel)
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
    raise SystemExit(main())
