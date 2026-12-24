"""engine_id: bài nào đọc bằng bản VieNeu nào. Vắng = bản cũ đang chạy trong tiến trình, khoá cache giữ nguyên từng byte.

Plan Long ghi ở `tts.engine_id`, spec Short / VSD ghi ở `tts_engine`. Lúc render chỉ đọc id trong plan: mặc định của kênh chỉ
dành cho bộ tạo plan mới, không thì đổi mặc định là bài đang dở lẫn hai bản.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

LEGACY = "vieneu-3.2.3-int8"                 # bản cũ của gốc repo; creator_v2 có bản cũ riêng thì truyền `legacy`


@lru_cache(maxsize=1)
def engines() -> dict[str, dict]:
    data = json.loads(Path(__file__).with_name("engines.json").read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def resolve(engine_id: str | None, legacy: str = LEGACY) -> str | None:
    """None = bản cũ. Id lạ thì báo lỗi, không đoán."""
    if engine_id in (None, "", legacy):
        return None
    if engine_id not in engines():
        raise ValueError(f"engine_id lạ: {engine_id!r}. Có: {', '.join([legacy, *engines()])}")
    return engine_id


def suffix(engine_id: str | None, legacy: str = LEGACY) -> str:
    """Phần nối vào chuỗi trước khi băm khoá cache."""
    eid = resolve(engine_id, legacy)
    return f"|{eid}" if eid else ""


def identity(cfg: dict) -> dict:
    """Dấu giọng của một bài Short (`_tts` trong vo.json): đổi mode, giọng hay engine đều phải đọc lại."""
    eid = resolve(cfg.get("engine_id"))
    return {"mode": cfg["mode"], "voice": cfg["voice"], **({"engine_id": eid} if eid else {})}
