"""Gợi ý tìm kiếm YouTube (plan 2.1, #856 v3): endpoint không chính thức, tự giới hạn <= 300 truy vấn/ngày giờ VN.

Mỗi ngày hỏi theo thứ tự:
  1. tầng "seed": `seeds` của mọi kênh + cụm trong `discovery.expand` (hỏi trơn), mỗi truy vấn tối đa một lần THÀNH CÔNG/ngày;
  2. tầng "expand": cụm `discovery.expand` + một chữ cái ("tuổi 2027 a" … "tuổi 2027 y"), xoay vòng: truy vấn lâu chưa hỏi
     nhất đi trước, nên phần không vừa trần hôm nay được hỏi đầu tiên ngày mai.
Hai kênh chung một truy vấn thì hỏi một lần, ghi cho cả hai. Lịch sử cụm nằm ở `suggest_obs` (đánh dấu cụm mới so với 7 và
28 ngày: `intel/score/rising.py`).

Lịch sự, không lách: >= 2,5 giây giữa hai truy vấn, mỗi lượt radar <= 150 truy vấn, không thử lại khi lỗi (attempts=1).
Gặp 429/403 thì dừng nguồn đến hết ngày (`source_halt`); 3 lượt hỏng liên tiếp (mạng, 5xx, đổi khuôn) cũng dừng trong ngày.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from urllib.parse import quote

from . import registry
from .base import HALT_STATUS, Ctx, DayBudget, Skip, SourceError

DAILY_QUERY_CAP = 300
RUN_QUERY_CAP = 150
MIN_INTERVAL = 2.5
FAIL_STREAK = 3
RETRY_PER_DAY = 2               # truy vấn hỏng (404, khuôn lạ) được hỏi lại tối đa 2 lần/ngày
# 23 chữ cái tiếng Việt gõ không dấu (ă â ê ô ơ ư trùng chữ gốc khi gõ một phím): đủ để bung các nhánh gợi ý chính.
LETTERS = tuple("abcdđeghiklmnopqrstuvxy")


@dataclass(frozen=True)
class Query:
    text: str
    kenhs: tuple[str, ...]
    tier: str                   # 'seed' | 'expand'
    order: int


def parse(payload: bytes) -> tuple[str, list[str]]:
    """Thân dạng `["truy vấn", ["gợi ý 1", …], …]` -> (truy vấn, [gợi ý chữ thường, bỏ trùng, giữ thứ tự])."""
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError:
        text = payload.decode("latin-1")
    data = json.loads(text)
    if not isinstance(data, list) or len(data) < 2 or not isinstance(data[0], str) or not isinstance(data[1], list):
        raise ValueError("gợi ý: sai khuôn")
    phrases = [" ".join(item.lower().split()) for item in data[1] if isinstance(item, str) and item.strip()]
    return data[0], list(dict.fromkeys(phrases))


def plan(configs: dict) -> list[Query]:
    """Mọi truy vấn có thể hỏi (chưa áp trần): tầng seed trước theo thứ tự kênh + thứ tự trong hồ sơ, rồi tầng expand."""
    owners: dict[tuple[str, str], list[str]] = {}
    order: list[tuple[str, str]] = []

    def add(text: str, kenh: str, tier: str) -> None:
        key = (" ".join(text.lower().split()), tier)
        if key not in owners:
            owners[key] = []
            order.append(key)
        if kenh not in owners[key]:
            owners[key].append(kenh)

    for kenh, cfg in sorted(configs.items()):
        for seed in tuple(cfg.seeds) + cfg.discovery.expand:
            add(seed, kenh, "seed")
    for kenh, cfg in sorted(configs.items()):
        for seed in cfg.discovery.expand:
            for letter in LETTERS:
                add(f"{seed} {letter}", kenh, "expand")
    seed_texts = {text for text, tier in order if tier == "seed"}
    out = []
    for index, (text, tier) in enumerate(order):
        if tier == "expand" and text in seed_texts:
            continue
        out.append(Query(text, tuple(sorted(owners[(text, tier)])), tier, index))
    return out


def _done_today(budget: DayBudget, text: str) -> bool:
    """Đã có câu trả lời hôm nay, hoặc đã hỏng đủ số lần hỏi lại trong ngày."""
    rows = budget.ctx.conn.execute("SELECT status FROM source_call WHERE source = ? AND day = ? AND query = ?",
                                   (budget.source, budget.day, text)).fetchall()
    return any(row[0] == 200 for row in rows) or len(rows) >= RETRY_PER_DAY


def collect(ctx: Ctx) -> tuple[int, str]:
    endpoint = registry.endpoint("suggest")
    if not registry.enabled(endpoint):
        raise Skip("suggest tắt trong sổ nguồn", "tos_blocked")
    budget = DayBudget(ctx, "suggest", DAILY_QUERY_CAP)
    budget.skip_if_halted()
    queries = plan(ctx.configs)
    seeds = [q for q in queries if q.tier == "seed"]
    expands = sorted((q for q in queries if q.tier == "expand"), key=lambda q: (budget.last_asked(q.text), q.order))
    count, failures, asked, partial = 0, 0, 0, False
    for query in seeds + expands:
        if _done_today(budget, query.text):
            continue
        if budget.left() <= 0 or asked >= RUN_QUERY_CAP:
            # Chạm trần mà tầng seed còn sót là mất độ phủ thật: báo "partial". Tầng expand xoay vòng sang ngày mai là
            # thiết kế (không phải sự cố), không báo.
            partial = partial or query.tier == "seed"
            break
        asked += 1
        try:
            body = ctx.fetch("suggest", endpoint["url"].format(q=quote(query.text)), conditional=False,
                             min_interval=MIN_INTERVAL, attempts=1)
        except SourceError as exc:
            if exc.note in ("robots_blocked", "circuit_open"):
                # Không request nào được gửi (robots cấm / host đang ngắt mạch): không ghi sổ lượt hỏi, dừng cả ngày.
                budget.halt(exc.note)
                if not count:
                    raise Skip(f"suggest dừng trong ngày: {exc}", exc.note) from None
                return count, exc.note
            budget.log(query.text, exc.status)
            failures, partial = failures + 1, True
            if exc.status in HALT_STATUS:       # bị giới hạn/chặn: dừng cả ngày, giữ phần đã thu
                budget.halt("rate_limited")
                if not count:                   # chưa thu được gì: báo nguồn không chạy, thống nhất với robots/circuit
                    raise Skip(f"suggest dừng trong ngày: {exc}", "rate_limited") from None
                return count, "rate_limited"
            if failures >= FAIL_STREAK:         # endpoint không có cam kết: hỏng liên tiếp thì thôi gõ cửa đến mai
                budget.halt(exc.note)
                raise SourceError(f"suggest hỏng {failures} lần liên tiếp: {exc}", exc.note) from None
            continue
        budget.log(query.text, 200)
        try:
            _, phrases = parse(body or b"[]")
        except ValueError as exc:
            failures, partial = failures + 1, True     # đổi khuôn: tính như hỏng
            if failures >= FAIL_STREAK:
                budget.halt("parse_error")
                raise SourceError(f"suggest đổi khuôn {failures} lần liên tiếp: {exc}", "parse_error") from None
            continue
        failures = 0
        for kenh in query.kenhs:
            for rank, phrase in enumerate(phrases, start=1):
                ctx.conn.execute("INSERT OR IGNORE INTO suggest_obs (kenh, seed, phrase, rank, observed_at) VALUES (?, ?, ?, ?, ?)",
                                 (kenh, query.text, phrase, rank, ctx.stamp))
                count += 1
    return count, "partial" if partial else ""


def daily_plan_size(configs: dict) -> dict:
    """Số truy vấn mỗi ngày theo cấu hình (cho bảng free tier): tầng seed, tầng expand, số hỏi được/ngày, chu kỳ xoay."""
    queries = plan(configs)
    seed = sum(1 for q in queries if q.tier == "seed")
    expand = len(queries) - seed
    per_day = min(DAILY_QUERY_CAP, seed + expand)
    room = max(0, DAILY_QUERY_CAP - seed)
    cycle = 1.0 if expand <= room else (expand / room if room else float("inf"))
    return {"seed": seed, "expand": expand, "per_day": per_day, "cap": DAILY_QUERY_CAP, "expand_cycle_days": round(cycle, 2)}
