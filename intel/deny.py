"""Danh sách chặn cứng theo kênh (plan 3.2: đề dính deny-list thì loại, in riêng ở mục "Đã chặn" kèm lý do).

Định nghĩa nhóm = 9 nhóm của `creator_v2/factory/trend/deny.json` + nhóm riêng của intel ở `intel/data/deny.json`.
Kênh dùng nhóm nào khai trong khối `intel.deny_groups` của hồ sơ kênh. Hàm khớp là `deny_reason` của V2 (khớp nguyên cụm
theo từ, phân biệt dấu: bão khác báo), dùng lại nguyên.
"""
from __future__ import annotations

import json
from functools import lru_cache

from . import config, v2

V2_DENY = config.REPO / "creator_v2" / "factory" / "trend" / "deny.json"


@lru_cache(maxsize=1)
def groups() -> dict:
    """{tên nhóm: {"label", "keywords"}}; nhóm trùng tên giữa hai file là lỗi."""
    merged = dict(json.loads(V2_DENY.read_text(encoding="utf-8-sig"))["groups"])
    own = (config.data_file("deny") or {}).get("groups", {})
    clash = set(merged) & set(own)
    if clash:
        raise config.ConfigError(f"nhóm chặn trùng tên với V2: {sorted(clash)}")
    merged.update(own)
    return merged


def for_channel(cfg: config.IntelConfig) -> dict:
    """Bảng chặn của một kênh, đúng khuôn mà `deny_reason` của V2 nhận. Nhóm chưa có từ khoá -> ConfigError (không chặn hụt)."""
    terms = config.deny_terms(cfg, groups())
    return {"channels": [cfg.kenh], "groups": {name: {"label": groups()[name].get("label", name), "keywords": words}
                                               for name, words in terms.items()}}


def reason(text: str, cfg: config.IntelConfig) -> str | None:
    """'nhãn nhóm: từ khoá' nếu văn bản trúng danh sách chặn của kênh, None nếu sạch."""
    return v2.report().deny_reason(text or "", for_channel(cfg), cfg.kenh)
