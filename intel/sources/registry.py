"""Sổ nguồn: feed đã audit ở V2 (`creator_v2/factory/trend/sources.json`) + nguồn riêng của intel (`intel/data/sources.json`).

Luật plan 2.3: chỉ nguồn `tos_status = ok` được quét; `blocked` là quyết định điều khoản/robots, code không tự mở.
"""
from __future__ import annotations

import json
from functools import lru_cache

from .. import config

V2_SOURCES = config.REPO / "creator_v2" / "factory" / "trend" / "sources.json"
_REQUIRED = frozenset({"id", "url", "kind", "owner_group", "channels", "tos_status", "tos_note", "role"})
_STATUS = frozenset({"ok", "pending", "blocked"})
ENDPOINTS = ("yt_api", "yt_rss", "suggest", "calendar", "trends_rising")


@lru_cache(maxsize=1)
def _own() -> dict:
    data = config.data_file("sources")
    if not isinstance(data, dict) or not isinstance(data.get("feeds"), list) or not isinstance(data.get("endpoints"), dict):
        raise config.ConfigError("intel/data/sources.json cần hai khoá endpoints (object) và feeds (list)")
    for feed in data["feeds"]:
        missing = _REQUIRED - set(feed)
        if missing or feed["tos_status"] not in _STATUS:
            raise config.ConfigError(f"nguồn {feed.get('id')!r} thiếu {sorted(missing)} hoặc tos_status sai")
    for name in ENDPOINTS:
        entry = data["endpoints"].get(name)
        if not isinstance(entry, dict) or entry.get("tos_status") not in _STATUS or not entry.get("tos_note"):
            raise config.ConfigError(f"endpoint {name!r} thiếu hoặc không có tos_status/tos_note")
    return data


@lru_cache(maxsize=1)
def feeds() -> dict[str, dict]:
    """{id: nguồn} của cả hai file; trùng id là lỗi."""
    merged = {item["id"]: item for item in json.loads(V2_SOURCES.read_text(encoding="utf-8-sig"))}
    for feed in _own()["feeds"]:
        if feed["id"] in merged:
            raise config.ConfigError(f"nguồn trùng id với V2: {feed['id']}")
        merged[feed["id"]] = feed
    return merged


def endpoint(name: str) -> dict:
    return _own()["endpoints"][name]


def enabled(source: dict) -> bool:
    return source.get("tos_status") == "ok"


def channel_feeds(configs: dict, kinds: tuple[str, ...]) -> dict[str, dict]:
    """Feed (đúng loại, đang `ok`) mà ít nhất một kênh khai trong hồ sơ: {id: nguồn + 'kenh': [kênh dùng]}."""
    out: dict[str, dict] = {}
    known = feeds()
    for kenh, cfg in sorted(configs.items()):
        for feed_id in cfg.feeds:
            source = known.get(feed_id)
            if source is None:
                raise config.ConfigError(f"{kenh}: feed {feed_id!r} không có trong sổ nguồn")
            if source["kind"] in kinds and enabled(source):
                out.setdefault(feed_id, {**source, "kenh": []})["kenh"].append(kenh)
    return out
