"""Lớp chặn mỏng cho script đọc `sys.argv` thô (#978, bẫy 12).

Các script này không dùng argparse, nên `-h` KHÔNG in hướng dẫn mà chạy thật (11/12: ghi 7 mục vào
hàng đợi). Gọi `guard(__doc__, cờ_hợp_lệ)` ở đầu `main()`, trước mọi thao tác ghi:

  - `-h` hoặc `--help` ở bất cứ đâu: in docstring của script, thoát 0, không đụng dữ liệu;
  - cờ lạ (bắt đầu bằng `--` mà script không khai): in lỗi ra stderr, thoát 2;
  - mọi lời gọi hợp lệ khác: không đổi một ly, `guard` trả về ngay.
"""
from __future__ import annotations

import sys
from typing import Iterable


def guard(doc: str | None, flags: Iterable[str] = (), argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    if any(a in ("-h", "--help") for a in args):
        print((doc or "(script chưa có docstring)").strip())
        raise SystemExit(0)
    known = set(flags)
    for a in args:
        if a.startswith("--") and len(a) > 2 and a.split("=", 1)[0] not in known:
            print(f"cờ lạ {a!r}; không chạy gì. Cờ hợp lệ: {', '.join(sorted(known)) or '(không có)'}. "
                  "Xem docstring đầu file.", file=sys.stderr)
            raise SystemExit(2)
