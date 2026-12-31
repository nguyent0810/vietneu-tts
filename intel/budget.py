"""Free tier: ước lượng dùng tài nguyên mỗi ngày theo cấu hình + số đã dùng hôm nay (#856 v3). Chỉ stdlib, không gọi mạng.

    python3 -m intel status        # in bảng ước lượng + đã dùng; ước lượng vượt giới hạn thì báo CẢNH BÁO (mã thoát 1)
    python3 -m intel selftest      # bước "budget" hỏng nếu cấu hình kênh đẩy ước lượng vượt free tier

Giới hạn (không đổi trần cứng nào ở đây; trần thật nằm ở quota.py / sources/*.py):
  - YouTube Data API: trần cứng 8.000 đơn vị/ngày PT (quota.py), mục tiêu ước tính <= 4.000; search.list <= 60 lượt/ngày.
  - Gợi ý tìm kiếm YouTube: <= 300 truy vấn/ngày (sources/suggest.py).
  - Google Trends "đang tăng": <= 30 request/ngày (sources/trends_rising.py).
  - Cloudflare Workers AI (bản tin): gói miễn phí 10.000 neuron/ngày.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime

from . import quota
from .sources import niche_scan, suggest, trends_rising, yt_api
from .sources.base import VN

CF_FREE_NEURONS = 10_000
# Neuron trên một triệu token của mô hình mặc định @cf/meta/llama-3.3-70b-instruct-fp8-fast (bảng giá Workers AI, đọc
# 16/12/2026; mô hình dự phòng 8B rẻ hơn). Ước lượng thận trọng: mỗi lượt gọi tối đa ~3.000 token vào + MAX_TOKENS ra.
CF_NEURONS_PER_M_IN, CF_NEURONS_PER_M_OUT = 26_668, 204_805
BRIEF_CALLS = 3                                # mỗi kênh một lượt "điều có thể học"; đề do code chọn (31/12)
BRIEF_IN_TOKENS, BRIEF_OUT_TOKENS = 3_000, 900


def cf_neurons(calls: int | None = None, retries: int = 1) -> int:
    """Neuron/ngày của bản tin: mỗi kênh tối đa `1 + retries` mô hình (mô hình đầu hỏng thì thử mô hình sau)."""
    calls = BRIEF_CALLS if calls is None else calls
    per_call = BRIEF_IN_TOKENS * CF_NEURONS_PER_M_IN / 1e6 + BRIEF_OUT_TOKENS * CF_NEURONS_PER_M_OUT / 1e6
    return int(round(per_call * calls * (1 + retries)))


def estimate(configs: dict) -> list[dict]:
    """Bảng ước lượng/ngày theo cấu hình kênh hiện tại."""
    api = yt_api.daily_budget()
    niche = niche_scan.weekly_units(configs)
    reserve = api["rows"].get(yt_api.RESERVE_ROW, 0)
    # Dò ngách tuần chạy TRONG phần "dành sẵn search.list theo cầu"; phần vượt (nếu cấu hình nở ra) cộng thêm vào tổng.
    data_api = api["total"] + max(0, niche["peak_day"] - reserve)
    plan = suggest.daily_plan_size(configs)
    trend_seeds = len(trends_rising.seeds(configs))
    return [
        {"resource": "YouTube Data API", "unit": "đơn vị/ngày", "estimate": data_api, "limit": api["target"],
         "hard_cap": quota.DEFAULT_DAILY_CAP,
         "note": f"gồm {reserve} dành sẵn search.list theo cầu; dò ngách tuần {niche['search_calls']} lượt search = "
                 f"{niche['peak_day']} đơn vị một ngày/tuần (~{niche['per_day']}/ngày)"},
        {"resource": "Dò ngách tuần", "unit": "lượt search.list/tuần", "estimate": niche["demand_calls"],
         "limit": niche_scan.MAX_SEARCH_CALLS, "hard_cap": niche_scan.MAX_SEARCH_CALLS,
         "note": f"truy vấn scan của các kênh + {niche_scan.RISING_EXTRA} cụm đang lên; vượt thì phần thừa bị cắt"},
        # Tầng seed không xoay vòng được (hỏi mỗi ngày): seed > trần là thiếu độ phủ thật, nên ước lượng không kẹp theo trần.
        {"resource": "Gợi ý tìm kiếm YouTube", "unit": "truy vấn/ngày", "estimate": max(plan["seed"], plan["per_day"]),
         "limit": suggest.DAILY_QUERY_CAP, "hard_cap": suggest.DAILY_QUERY_CAP,
         "note": f"{plan['seed']} truy vấn seed + {plan['expand']} truy vấn bung chữ cái (xoay vòng ~{plan['expand_cycle_days']:g} ngày)"},
        {"resource": "Google Trends (đang tăng)", "unit": "request/ngày", "estimate": 2 * trend_seeds,
         "limit": trends_rising.DAILY_REQUEST_CAP, "hard_cap": trends_rising.DAILY_REQUEST_CAP,
         "note": f"{trend_seeds} từ hạt giống × 2 request; 429 thì dừng cả ngày"},
        {"resource": "Cloudflare Workers AI", "unit": "neuron/ngày", "estimate": cf_neurons(), "limit": CF_FREE_NEURONS,
         "hard_cap": CF_FREE_NEURONS, "note": f"{BRIEF_CALLS} lượt gọi bản tin, tính cả một lần thử mô hình dự phòng"},
    ]


USED_KEY = {"YouTube Data API": "data_api", "Gợi ý tìm kiếm YouTube": "suggest", "Google Trends (đang tăng)": "trends"}


def warnings(rows: list[dict], used: dict | None = None) -> list[str]:
    """Cảnh báo: ước lượng theo cấu hình vượt giới hạn free tier; hoặc (khi có `used`) hôm nay đã dùng vượt ước lượng."""
    out = [f"{row['resource']}: ước lượng {row['estimate']} {row['unit']} vượt giới hạn {row['limit']}"
           for row in rows if row["estimate"] > row["limit"]]
    if used is not None:
        for row in rows:
            key = USED_KEY.get(row["resource"])
            if key and used.get(key, 0) > row["estimate"]:
                out.append(f"{row['resource']}: hôm nay đã dùng {used[key]} > ước lượng {row['estimate']} {row['unit']}")
    return out


def usage(conn: sqlite3.Connection, now: datetime, daily_cap: int = quota.DEFAULT_DAILY_CAP) -> dict:
    """Đã dùng hôm nay (Data API theo ngày PT; nguồn không khoá theo ngày giờ VN) + nguồn đang dừng trong ngày."""
    day = now.astimezone(VN).date().isoformat()
    ledger = quota.QuotaLedger(conn, daily_cap=daily_cap)
    calls = dict(conn.execute("SELECT source, COUNT(*) FROM source_call WHERE day = ? GROUP BY source", (day,)).fetchall())
    halted = dict(conn.execute("SELECT source, reason FROM source_halt WHERE day = ?", (day,)).fetchall())
    return {"data_api": ledger.used(now), "data_api_cap": ledger.daily_cap, "search_calls": ledger.calls("search.list", now),
            "suggest": int(calls.get("suggest", 0)), "trends": int(calls.get("trends_rising", 0)), "halted": halted}


def render(rows: list[dict], used: dict | None = None) -> list[str]:
    """Bảng markdown ngắn (dùng ở `intel status` và báo cáo ngày)."""
    lines = ["| Tài nguyên | Ước lượng/ngày | Giới hạn | Hôm nay đã dùng | Ghi chú |", "|---|---|---|---|---|"]
    for row in rows:
        key = USED_KEY.get(row["resource"])
        done = str(used[key]) if used is not None and key else "—"
        limit = f"{row['limit']}" + (f" (trần cứng {row['hard_cap']})" if row["hard_cap"] != row["limit"] else "")
        lines.append(f"| {row['resource']} | {row['estimate']} {row['unit']} | {limit} | {done} | {row['note']} |")
    return lines
