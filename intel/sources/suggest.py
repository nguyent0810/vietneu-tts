"""Gợi ý tìm kiếm YouTube (plan 2.1): endpoint không chính thức, tự giới hạn <= 300 truy vấn/ngày; hỏng thì bỏ tín hiệu S."""
from __future__ import annotations

import json
from datetime import timedelta
from urllib.parse import quote

from . import registry
from .base import Ctx, Skip, SourceError

DAILY_QUERY_CAP = 300
SEED_MIN_GAP = timedelta(hours=6)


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


def collect(ctx: Ctx) -> tuple[int, str]:
    endpoint = registry.endpoint("suggest")
    if not registry.enabled(endpoint):
        raise Skip("suggest tắt trong sổ nguồn", "tos_blocked")
    day = ctx.stamp[:10]
    # Đếm theo sổ nhập raw (mỗi truy vấn thành công là một dòng), vì seed trả danh sách rỗng không để lại dòng suggest_obs nào.
    used = ctx.conn.execute("SELECT COUNT(*) FROM import_log WHERE snapshot_id LIKE 'raw:suggest:%' AND invoked_at LIKE ?",
                            (day + "%",)).fetchone()[0]
    count, failures, asked, partial = 0, 0, 0, False
    answers: dict[str, list[str]] = {}          # hai kênh chung một seed thì hỏi một lần
    for kenh, cfg in sorted(ctx.configs.items()):
        for seed in cfg.seeds:
            url = endpoint["url"].format(q=quote(seed))
            if seed not in answers:
                if ctx.fetched_within(url, SEED_MIN_GAP.total_seconds()):
                    continue
                if used + asked >= DAILY_QUERY_CAP:     # chạm trần: thôi hỏi seed mới, seed đã có câu trả lời vẫn ghi cho kênh sau
                    partial = True
                    continue
                asked += 1
                try:
                    body = ctx.fetch("suggest", url, conditional=False)
                    _, answers[seed] = parse(body or b"[]")
                except (SourceError, ValueError) as exc:
                    failures += 1
                    partial = True          # dù chỉ một seed hỏng cũng phải hiện ở "Sức khoẻ nguồn"
                    if failures >= 3:       # endpoint không có cam kết: hỏng liên tiếp thì thôi, không gõ cửa tiếp
                        raise SourceError(f"suggest hỏng {failures} lần liên tiếp: {exc}", getattr(exc, "note", "parse_error")) from None
                    continue
                failures = 0
            for rank, phrase in enumerate(answers[seed], start=1):
                ctx.conn.execute("INSERT OR IGNORE INTO suggest_obs (kenh, seed, phrase, rank, observed_at) VALUES (?, ?, ?, ?, ?)",
                                 (kenh, seed, phrase, rank, ctx.stamp))
                count += 1
    return count, "partial" if partial else ""
