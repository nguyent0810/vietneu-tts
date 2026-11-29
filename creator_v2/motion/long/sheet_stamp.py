"""Dấu QA của tờ soát ảnh/clip (img_sheet.py, clip_sheet.py): gắn dấu với BYTE của asset và với tờ đã dựng.

Dấu `qa_*.ok`:
    dòng 1 = băm danh sách dùng (key/focus hoặc id/ms), như trước 29/11/2026;
    dòng 2 = `assets <sha256>`: băm nội dung file ảnh/clip đang dùng. Dấu cũ không có dòng này.
Sổ tờ `qa_*.sheet.json` do bước dựng tờ ghi: tờ ấy vẽ từ danh sách dùng + file nào, và sha256 của từng trang tờ.
`--ok` chỉ ghi dấu khi sổ tờ khớp hiện trạng.

Tương thích: dấu cũ một dòng và tờ cũ không có sổ vẫn được nhận, kèm MỘT dòng cảnh báo. Chỉ chặn khi trường mới
có mặt mà lệch.
"""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from pathlib import Path


def file_sha(path: Path | None) -> str:
    """sha256 nội dung file; file thiếu là một giá trị riêng (thiếu rồi có = đã đổi)."""
    if path is None or not Path(path).is_file():
        return "missing"
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def items_hash(items) -> str:
    raw = json.dumps(items, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def stamp_text(uses_hash: str, assets_hash: str) -> str:
    return f"{uses_hash}\nassets {assets_hash}\n"


def parse_stamp(text: str) -> tuple[str, str | None]:
    """(băm danh sách dùng, băm asset hoặc None với dấu cũ một dòng)."""
    lines = [x.strip() for x in (text or "").splitlines() if x.strip()]
    if not lines:
        return "", None
    assets = next((x.split(None, 1)[1].strip() for x in lines[1:] if x.startswith("assets ") and len(x.split(None, 1)) == 2), None)
    return lines[0], assets


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(f".{path.stem}-{uuid.uuid4().hex[:8]}{path.suffix}")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def write_stamp(path: Path, uses_hash: str, assets_hash: str) -> None:
    _atomic_write(path, stamp_text(uses_hash, assets_hash))


def write_record(path: Path, uses_hash: str, assets_hash: str, sheets: list[Path]) -> None:
    """Ghi SAU khi mọi trang tờ đã lưu xong."""
    record = {"schema": 1, "uses": uses_hash, "assets": assets_hash,
              "sheets": {p.name: file_sha(p) for p in sheets}}
    _atomic_write(path, json.dumps(record, ensure_ascii=False, indent=1) + "\n")


def record_problem(path: Path, uses_hash: str, assets_hash: str, command: str) -> tuple[str | None, str | None]:
    """(lỗi chặn, cảnh báo) cho `--ok`. Không có sổ tờ = tờ dựng bằng bản cũ: cảnh báo rồi cho qua."""
    if not path.is_file():
        return None, (f"{path.name} chưa có (tờ dựng trước 29/11/2026): không kiểm được tờ có đúng với cảnh hiện tại không; "
                      f"dựng lại bằng `{command}` để có sổ tờ")
    again = f"dựng lại tờ bằng `{command}`, XEM tờ, rồi mới chạy lại với --ok"
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return f"{path.name} không đọc được ({e}); {again}", None
    if record.get("uses") != uses_hash:
        return f"cảnh đã đổi sau khi dựng tờ soát (tờ trên đĩa vẽ danh sách cũ); {again}", None
    if record.get("assets") != assets_hash:
        return f"file ảnh/clip đã bị thay sau khi dựng tờ soát (tờ trên đĩa vẽ file cũ); {again}", None
    for name, want in (record.get("sheets") or {}).items():
        if file_sha(path.parent / name) != want:
            return f"{name} không phải tờ của lượt dựng đã ghi sổ; {again}", None
    return None, None
