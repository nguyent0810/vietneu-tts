"""Từ khoá đang lên theo kênh (#856 v3): cụm gợi ý tìm kiếm MỚI (S) + truy vấn Google Trends đang tăng (T).

Cụm gợi ý "mới" so với hai cửa sổ:
  - mới 7 ngày : chuỗi lần thấy hiện tại bắt đầu trong 7 ngày qua (trước đó vắng >= 7 ngày hoặc chưa từng thấy), và bắt đầu
                 SAU lần hỏi đầu tiên của truy vấn sinh ra nó (ở lần hỏi đầu, cụm nào cũng "lạ": không tính);
  - mới 28 ngày: như trên và không thấy lần nào trong 28 ngày trước đó.
"Theo dõi N ngày" = tuổi của truy vấn lâu nhất sinh ra cụm: dưới 28 ngày thì nhãn 28 ngày mới chỉ là "chưa thấy từ khi theo dõi".

"Kênh mình có bài chưa" dùng đúng phép so của chống trùng (`novelty.assess`): cụm trùng video chưa công khai hay plan chưa
đăng bị rút khỏi tầng công khai (chỉ đếm), như đề nóng ở báo cáo ngày.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from .. import config, deny, noise
from ..sources.base import VN
from ..store import iso
from . import novelty, topics

RECENT = timedelta(hours=26)            # "đang có mặt": thấy trong lượt quét của ngày gần nhất
# Truy vấn bung chữ cái xoay vòng theo trần 300/ngày (chu kỳ tới ~2 ngày): một cụm chỉ đến từ nhánh expand có thể chưa được
# hỏi lại tới 36–48 giờ. Cửa sổ "còn có mặt" của gợi ý vì vậy là 48 giờ, không phải 26.
SUGGEST_RECENT = timedelta(hours=48)
GAP = timedelta(days=7)
WINDOW_28 = timedelta(days=28)
TREND_RECENT = timedelta(hours=48)
TOP = 15


def _dt(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def streak(times: list[str], now: datetime, recent: timedelta = RECENT) -> dict | None:
    """Chuỗi lần thấy hiện tại của một cụm. None nếu lần thấy cuối cũ hơn `recent` (mặc định: ngày gần nhất).
    -> {"since": thời điểm đầu chuỗi, "prev": lần thấy cuối trước chỗ đứt (None nếu chưa từng)}."""
    moments = sorted(_dt(t) for t in times)
    if not moments or moments[-1] < now - recent:
        return None
    since, prev = moments[-1], None
    for moment in reversed(moments[:-1]):
        if since - moment <= GAP:
            since = moment
        else:
            prev = moment
            break
    return {"since": since, "prev": prev}


def novelty_flags(times: list[str], first_query: str | None, now: datetime, recent: timedelta = RECENT) -> dict | None:
    """Nhãn mới 7/28 ngày của một cụm (hàm thuần, tất định)."""
    run = streak(times, now, recent)
    if run is None:
        return None
    first = _dt(first_query) if first_query else run["since"]
    new7 = run["since"] >= now - GAP and run["since"] > first
    new28 = new7 and (run["prev"] is None or run["since"] - run["prev"] > WINDOW_28)
    return {"since": run["since"].astimezone(VN).date().isoformat(), "new7": new7, "new28": new28,
            "tracked_days": max(0, (now - first).days)}


def _first_asked(conn, kenh: str, seeds: set[str]) -> dict[str, str]:
    """Lần hỏi đầu tiên của từng truy vấn: lượt hỏi thành công trong `source_call` hoặc dòng gợi ý cũ nhất (dữ liệu trước v3)."""
    out: dict[str, str] = {}
    for seed in seeds:
        call = conn.execute("SELECT MIN(called_at) FROM source_call WHERE source = 'suggest' AND query = ? AND status = 200",
                            (seed,)).fetchone()[0]
        obs = conn.execute("SELECT MIN(observed_at) FROM suggest_obs WHERE kenh = ? AND seed = ?", (kenh, seed)).fetchone()[0]
        found = [value for value in (call, obs) if value]
        if found:
            out[seed] = min(found)
    return out


def suggest_items(conn, cfg: config.IntelConfig, now: datetime) -> list[dict]:
    """Cụm gợi ý mới 7 ngày của một kênh (chưa lọc ngách/deny)."""
    since = iso(now - GAP - WINDOW_28 - SUGGEST_RECENT)
    phrases: dict[str, dict] = {}
    for row in conn.execute("SELECT phrase, seed, rank, observed_at FROM suggest_obs WHERE kenh = ? AND observed_at >= ? "
                            "AND observed_at <= ? ORDER BY observed_at", (cfg.kenh, since, iso(now))):
        entry = phrases.setdefault(row["phrase"], {"times": set(), "seeds": set(), "rank": 99, "latest": ""})
        entry["times"].add(row["observed_at"])
        entry["seeds"].add(row["seed"])
        if row["observed_at"] > entry["latest"]:
            entry["latest"], entry["rank"] = row["observed_at"], row["rank"]
        elif row["observed_at"] == entry["latest"]:
            entry["rank"] = min(entry["rank"], row["rank"])
    seeds = {" ".join(s.lower().split()) for s in tuple(cfg.seeds) + cfg.discovery.expand}
    first = _first_asked(conn, cfg.kenh, {seed for entry in phrases.values() for seed in entry["seeds"]})
    out = []
    for phrase, entry in phrases.items():
        if phrase in seeds:
            continue
        origin = [first[s] for s in entry["seeds"] if s in first]
        flags = novelty_flags(sorted(entry["times"]), min(origin) if origin else None, now, SUGGEST_RECENT)
        if not flags or not flags["new7"]:
            continue
        out.append({"phrase": phrase, "sources": ["S"], "rank": entry["rank"], "queries": len(entry["seeds"]), **flags})
    return out


def trend_items(conn, cfg: config.IntelConfig, now: datetime) -> list[dict]:
    """Truy vấn Trends đang tăng của kênh thấy trong 48 giờ qua; nhãn mới 7/28 ngày so với các lần Trends trả trước đó."""
    since = iso(now - GAP - WINDOW_28 - RECENT)
    rows: dict[str, dict] = {}
    for row in conn.execute("SELECT query, seed, value, formatted, observed_at FROM trend_rising WHERE kenh = ? AND observed_at >= ? "
                            "AND observed_at <= ? ORDER BY observed_at, seed, query", (cfg.kenh, since, iso(now))):
        entry = rows.setdefault(row["query"], {"times": set(), "seeds": set(), "latest": "", "formatted": "", "value": None,
                                               "key": None})
        entry["times"].add(row["observed_at"])
        entry["seeds"].add(row["seed"])
        key = topics.rising_pick_key(row["observed_at"], row["value"], row["formatted"], row["seed"])
        if entry["key"] is None or key > entry["key"]:      # mới nhất; hoà giờ thì tín hiệu mạnh nhất (tất định)
            entry.update(latest=row["observed_at"], formatted=row["formatted"] or "", value=row["value"], key=key)
    # Lần Trends đầu tiên trả kết quả cho từng từ hạt giống của kênh: trước mốc này không có gì để so "mới".
    first = dict(conn.execute("SELECT seed, MIN(observed_at) FROM trend_rising WHERE kenh = ? GROUP BY seed", (cfg.kenh,)).fetchall())
    out = []
    for query, entry in rows.items():
        if _dt(entry["latest"]) < now - TREND_RECENT:
            continue
        origin = [first[s] for s in entry["seeds"] if s in first]
        # Thấy trong 48 giờ nhưng không trong lượt của ngày gần nhất: vẫn là "đang tăng", chỉ không có nhãn mới.
        flags = novelty_flags(sorted(entry["times"]), min(origin) if origin else None, now) or {
            "since": _dt(min(entry["times"])).astimezone(VN).date().isoformat(), "new7": False, "new28": False, "tracked_days": None}
        out.append({"phrase": query, "sources": ["T"], "rank": 99, "queries": len(entry["seeds"]), "trend": entry["formatted"],
                    **flags})
    return out


def channel(conn, cfg: config.IntelConfig, now: datetime, corpus: novelty.Corpus | None = None,
            env: dict | None = None) -> dict:
    """{"items": [cụm công khai, tối đa 15], "hidden": số cụm trùng nội dung chưa công khai, "blocked": số cụm dính deny}."""
    merged: dict[str, dict] = {}
    for item in suggest_items(conn, cfg, now) + trend_items(conn, cfg, now):
        key = " ".join(item["phrase"].split())
        if key in merged:
            old = merged[key]
            old["sources"] = sorted(set(old["sources"]) | set(item["sources"]))
            old["since"] = min(old["since"], item["since"])
            # tracked_days đi theo nguồn khẳng định new28: nguồn có lịch sử dài (S, new28=False) không được gán tuổi theo dõi
            # của mình cho nhãn "mới 28 ngày" do nguồn khác (T, mới theo dõi 2 ngày) đưa ra.
            if item["new28"] and not old["new28"]:
                old["tracked_days"] = item["tracked_days"]
            elif item["new28"] and old["new28"]:
                days = [d for d in (old["tracked_days"], item["tracked_days"]) if d is not None]
                old["tracked_days"] = max(days) if days else None
            old["new28"] = old["new28"] or item["new28"]
            old.setdefault("trend", item.get("trend"))
            if item.get("trend"):
                old["trend"] = item["trend"]
            old["rank"] = min(old["rank"], item["rank"])
        else:
            merged[key] = dict(item)
    corpus = corpus if corpus is not None else novelty.build(conn, cfg, now, env)
    items, hidden, blocked = [], 0, 0
    stems = noise.serial_stems(merged)
    for phrase, item in merged.items():
        if noise.serial(phrase, stems):           # truyện/phim nối tiếp ("... tập 694"), #897: không phải từ khoá của kênh
            continue
        if deny.reason(phrase, cfg):
            blocked += 1
            continue
        if not cfg.niche_match(phrase):
            continue
        verdict = novelty.assess(corpus, phrase)
        if verdict.hidden and not verdict.public_links and verdict.status != "moi":
            hidden += 1                     # nêu cụm này là lộ plan/video chưa công khai: chỉ đếm
            continue
        own = "chưa" if verdict.status == "moi" else ("có: " + ", ".join(verdict.public_links) if verdict.public_links
                                                      else "đề Lead đã lấy" if verdict.status == "da_lay" else "có")
        items.append({"phrase": phrase, "sources": item["sources"], "since": item["since"], "new7": item["new7"],
                      "new28": item["new28"], "tracked_days": item["tracked_days"], "rank": item["rank"],
                      "queries": item["queries"], "trend": item.get("trend") or "", "own": own})
    items.sort(key=lambda i: (i["own"] != "chưa", not i["new28"], -len(i["sources"]), -i["queries"], i["rank"], i["phrase"]))
    return {"items": items[:TOP], "hidden": hidden, "blocked": blocked}


def build_all(conn, configs: dict, now: datetime, env: dict | None = None) -> dict[str, dict]:
    """Mọi kênh; kênh nào lỗi thì {"items": [], "error": True} (không kéo kênh khác)."""
    out = {}
    for kenh in sorted(configs):
        try:
            out[kenh] = channel(conn, configs[kenh], now, env=env)
        except Exception:  # noqa: BLE001 - chi tiết lỗi là riêng tư; báo cáo vẫn dựng
            out[kenh] = {"items": [], "hidden": 0, "blocked": 0, "error": True}
    return out


def scan_candidates(conn, configs: dict, now: datetime) -> list[tuple[str, str]]:
    """Cụm đang lên đáng dò kênh/ngách (mới so với 28 ngày, khớp ngách, không dính deny): [(cụm, kênh)], mạnh trước."""
    pool = []
    for kenh, cfg in sorted(configs.items()):
        for item in suggest_items(conn, cfg, now):
            if item["new28"] and cfg.niche_match(item["phrase"]) and not deny.reason(item["phrase"], cfg):
                pool.append((-item["queries"], item["rank"], item["phrase"], kenh))
    return [(phrase, kenh) for _, _, phrase, kenh in sorted(pool)]
