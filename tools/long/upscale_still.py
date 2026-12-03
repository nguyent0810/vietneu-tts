"""Xem trước phóng to 2× (Real-ESRGAN x2plus, hf_upscale.py) cho một ảnh tĩnh — Lead dùng tay, không ghi plan.

    .venv/bin/python tools/long/upscale_still.py <vào.jpg> <ra.jpg>
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import hf_upscale  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(hf_upscale.main())
