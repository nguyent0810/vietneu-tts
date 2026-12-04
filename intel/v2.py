"""Cửa dùng lại module trend của creator_v2 (PO duyệt tái dùng 04/12; plan 1.5): KHÔNG chép lại parser.

`creator_v2/` không có `__init__.py` nên được nạp như namespace package `creator_v2.factory.trend.*` (import tương đối
bên trong vẫn chạy), không đưa `creator_v2/` lên sys.path để tên `factory`, `tools`… của nó không che module gốc repo.
Module V2 viết cho Python >= 3.11 (`from datetime import UTC`); trên 3.10 gắn bí danh UTC trước khi nạp.
"""
from __future__ import annotations

import datetime as _dt
import importlib
import sys
from functools import lru_cache

from .config import REPO

_PACKAGE = "creator_v2.factory.trend"


def _load(name: str):
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    if not hasattr(_dt, "UTC"):                      # Python 3.10: datetime.UTC chưa có
        _dt.UTC = _dt.timezone.utc                   # type: ignore[attr-defined]
    return importlib.import_module(f"{_PACKAGE}.{name}")


@lru_cache(maxsize=None)
def scan():
    """parse_rss, parse_trends_rss, parse_wiki_pageviews, parse_json, robots_allows, normalize_text…"""
    return _load("scan")


@lru_cache(maxsize=None)
def report():
    """deny_reason."""
    return _load("report")


@lru_cache(maxsize=None)
def independence():
    """independent_sources."""
    return _load("independence")
