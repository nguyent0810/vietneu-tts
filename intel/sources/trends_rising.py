"""Google Trends: "truy vấn liên quan — đang tăng" cho từ hạt giống của từng kênh (#856 v3). Tín hiệu T theo kênh.

Hai bước công khai cho mỗi từ hạt giống (không khoá, không cookie, không proxy):
  1. `/trends/api/explore?req=…`        -> widget RELATED_QUERIES (kèm `request` + `token` dùng một lần của chính Trends);
  2. `/trends/api/widgetdata/relatedsearches?req=…&token=…` -> danh sách "top" và "rising"; chỉ lấy "rising".
robots.txt của trends.google.com (đọc 16/12/2026) chỉ cấm `/explore?` và `/trends/explore?` (trang HTML), không cấm
`/trends/api/`. PoliteClient vẫn đọc robots mỗi 24 giờ: đổi luật thì tự dừng.

Lịch sự, không lách: <= 30 request/ngày giờ VN (15 từ hạt giống), >= 6 giây giữa hai request, không thử lại (attempts=1).
Gặp 429/403 (Trends thường trả 429 cho client không cookie) hay khuôn đổi: dừng nguồn đến hết ngày, bỏ tín hiệu T (Skip),
không đổi User-Agent, không thêm cookie.
"""
from __future__ import annotations

import json
from urllib.parse import urlencode

from . import registry
from .base import HALT_STATUS, Ctx, DayBudget, Skip, SourceError

DAILY_REQUEST_CAP = 30
MIN_INTERVAL = 6.0
RETRY_PER_DAY = 2
GEO, TIMEFRAME, HL, TZ = "VN", "now 7-d", "vi", "-420"
MAX_KEEP = 25                   # mỗi từ hạt giống giữ <= 25 truy vấn đang tăng


def _json(payload: bytes) -> object:
    """Thân Trends có tiền tố chống XSSI `)]}'` (đôi khi kèm dấu phẩy): bỏ tới dấu `{` đầu tiên rồi đọc JSON."""
    text = payload.decode("utf-8", errors="replace")
    start = text.find("{")
    if start < 0:
        raise ValueError("Trends: không thấy JSON")
    return json.loads(text[start:])


def parse_explore(payload: bytes) -> dict:
    """-> {"request": dict, "token": str} của widget RELATED_QUERIES. Thiếu widget hoặc sai kiểu -> ValueError (đổi khuôn)."""
    data = _json(payload)
    widgets = data.get("widgets") if isinstance(data, dict) else None
    if not isinstance(widgets, list):
        raise ValueError("Trends explore: thiếu widgets")
    for widget in widgets:
        if isinstance(widget, dict) and widget.get("id") == "RELATED_QUERIES":
            if not isinstance(widget.get("request"), dict) or not isinstance(widget.get("token"), str) or not widget["token"]:
                raise ValueError("Trends explore: RELATED_QUERIES thiếu request/token")
            return {"request": widget["request"], "token": widget["token"]}
    raise ValueError("Trends explore: không có widget RELATED_QUERIES")


def parse_rising(payload: bytes) -> list[dict]:
    """-> [{query, value, formatted}] của danh sách "rising" (phần tử thứ hai của rankedList, như pytrends đọc)."""
    data = _json(payload)
    ranked = (data.get("default") or {}).get("rankedList") if isinstance(data, dict) else None
    if not isinstance(ranked, list) or len(ranked) < 2 or not isinstance(ranked[1], dict):
        raise ValueError("Trends relatedsearches: thiếu rankedList[1]")
    keywords = ranked[1].get("rankedKeyword")
    if not isinstance(keywords, list):
        raise ValueError("Trends relatedsearches: rankedKeyword không phải list")
    out, seen = [], set()
    for item in keywords:
        if not isinstance(item, dict) or not isinstance(item.get("query"), str):
            continue
        query = " ".join(item["query"].lower().split())
        if not query or query in seen:
            continue
        seen.add(query)
        value = item.get("value")
        out.append({"query": query, "value": int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None,
                    "formatted": str(item.get("formattedValue") or "")[:20]})
    return out[:MAX_KEEP]


def seeds(configs: dict) -> list[tuple[str, tuple[str, ...]]]:
    """[(từ hạt giống, (kênh…))] theo thứ tự kênh + hồ sơ; hai kênh chung một từ thì hỏi một lần."""
    owners: dict[str, list[str]] = {}
    for kenh, cfg in sorted(configs.items()):
        for seed in cfg.discovery.trends:
            owners.setdefault(seed, [])
            if kenh not in owners[seed]:
                owners[seed].append(kenh)
    return [(seed, tuple(kenhs)) for seed, kenhs in owners.items()]


def explore_url(base: str, seed: str) -> str:
    req = {"comparisonItem": [{"keyword": seed, "geo": GEO, "time": TIMEFRAME}], "category": 0, "property": ""}
    return f"{base}/explore?" + urlencode({"hl": HL, "tz": TZ, "req": json.dumps(req, ensure_ascii=False, separators=(",", ":"))})


def related_url(base: str, widget: dict) -> str:
    return f"{base}/widgetdata/relatedsearches?" + urlencode({
        "hl": HL, "tz": TZ, "req": json.dumps(widget["request"], ensure_ascii=False, separators=(",", ":")), "token": widget["token"]})


def _done_today(budget: DayBudget, seed: str) -> bool:
    rows = budget.ctx.conn.execute("SELECT query, status FROM source_call WHERE source = ? AND day = ? AND query IN (?, ?)",
                                   (budget.source, budget.day, f"explore:{seed}", f"related:{seed}")).fetchall()
    return any(row[0].startswith("related:") and row[1] == 200 for row in rows) or \
        sum(1 for row in rows if row[1] != 200) >= RETRY_PER_DAY


def _stop(budget: DayBudget, count: int, note: str, why: str) -> tuple[int, str]:
    budget.halt(note)
    if not count:
        raise Skip(f"trends_rising dừng trong ngày: {why}", note)
    return count, note


def collect(ctx: Ctx) -> tuple[int, str]:
    endpoint = registry.endpoint("trends_rising")
    if not registry.enabled(endpoint):
        raise Skip("trends_rising tắt trong sổ nguồn", "tos_blocked")
    todo = seeds(ctx.configs)
    if not todo:
        raise Skip("không kênh nào khai intel.discovery.trends", "no_config")
    budget = DayBudget(ctx, "trends_rising", DAILY_REQUEST_CAP)
    budget.skip_if_halted()
    base = endpoint["url"].rstrip("/")
    count, partial = 0, False
    for seed, kenhs in todo:
        if _done_today(budget, seed):
            continue
        if budget.left() < 2:               # mỗi từ cần trọn 2 request: không mở đầu một cặp không xong được
            partial = True
            break
        step = f"explore:{seed}"
        try:
            widget = parse_explore(ctx.fetch("trends_rising", explore_url(base, seed), conditional=False,
                                             min_interval=MIN_INTERVAL, attempts=1) or b"")
            budget.log(step, 200)
            step = f"related:{seed}"
            rising = parse_rising(ctx.fetch("trends_rising", related_url(base, widget), conditional=False,
                                            min_interval=MIN_INTERVAL, attempts=1) or b"")
            budget.log(step, 200)
        except SourceError as exc:
            if exc.note not in ("robots_blocked", "circuit_open"):     # hai mã này: không request nào được gửi
                budget.log(step, exc.status)
            if exc.status in HALT_STATUS or exc.note in ("rate_limited", "robots_blocked", "circuit_open"):
                return _stop(budget, count, "rate_limited" if exc.status == 429 else exc.note, str(exc))
            partial = True
            continue
        except ValueError as exc:            # đổi khuôn: bỏ tín hiệu cả ngày, không đoán
            budget.log(step, 200)
            return _stop(budget, count, "parse_error", str(exc))
        for kenh in kenhs:
            for item in rising:
                ctx.conn.execute(
                    "INSERT OR IGNORE INTO trend_rising (kenh, seed, query, value, formatted, observed_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (kenh, seed, item["query"], item["value"], item["formatted"], ctx.stamp))
                count += 1
    return count, "partial" if partial else ""
