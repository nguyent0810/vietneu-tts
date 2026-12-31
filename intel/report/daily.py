"""Báo cáo ngày, phần radar đề nóng (plan 4.3). T2 chỉ dựng nội dung; đưa lên PR là việc của T4 (`report/pr.py`).

Tầng CÔNG KHAI (markdown + JSON): chỉ số ai cũng xem được. Đề trùng với nội dung CHƯA công khai của kênh (video hẹn giờ,
plan chưa đăng) bị rút hẳn khỏi tầng công khai (nêu tên đề là lộ kế hoạch), chỉ đếm số lượng; chi tiết nằm ở tầng riêng tư.
Mọi payload công khai đi qua `tiers.assert_public` trước khi trả về.
"""
from __future__ import annotations

import collections
import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from .. import budget as freetier
from .. import quota
from ..score import rising as risingmod
from ..score import topics
from ..sources import niche_scan, yt_api
from ..sources.base import VN
from ..store import iso
from . import own, tiers

SCHEMA_VERSION = 1
TOP_N = 5
JSON_TOP_N = 20
RISING_TOP = 5                  # cụm đang lên mỗi kênh trong markdown (JSON giữ tới 15)
CHANNEL_ORDER = ("fs", "bud", "vsd", "cl", "mim", "ck")
CHANNEL_NAME = {"fs": "FS", "bud": "BUD", "vsd": "VSD (Văn Sử Địa)", "cl": "CL", "mim": "MIM", "ck": "CK"}
SIGNAL_NAME = {"V": "bứt phá đối thủ", "A": "tăng tốc", "S": "gợi ý tìm kiếm", "W": "Wikipedia", "T": "Trends", "N": "tin tức", "C": "lịch"}
MAX_LINES = 300


def _num(value: float | int) -> str:
    return f"{int(round(value)):,}".replace(",", ".")


def _cell(text: object) -> str:
    return str(text).replace("|", "/").replace("\n", " ").strip()


def _short(text: str, limit: int = 70) -> str:
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def _evidence(item: dict) -> str:
    kind = item["kind"]
    if kind == "V":
        return f"[video đối thủ]({item['url']}) r = {item['r']:g} lúc {item['age_h']} giờ ({_num(item['views'])} view)"
    if kind == "S":
        extra = ", mới xuất hiện" if item["new"] else ""
        more = f", {item['phrases']} cụm cùng đề" if item["phrases"] > 1 else ""
        return f"gợi ý “{item['phrase']}” hạng {item['rank']} (seed “{item['seed']}”{extra}{more})"
    if kind == "C":
        return f"lịch: {item['event']} ngày {item['date'][8:10]}/{item['date'][5:7]}, còn {item['days_left']} ngày"
    if kind == "W":
        return f"Wikipedia [{item['article']}]({item['url']}) gấp {item['ratio']:g} lần trung vị 28 ngày ({_num(item['views'])} lượt)"
    if kind == "N":
        return f"[tin]({item['url']}) từ {item['groups']} nhóm báo độc lập ({item['items']} bài)"
    if "rising" in item:
        return f"Trends VN đang tăng “{item['title']}” {item['rising'] or ''} (từ “{item['seed']}”)".replace("  ", " ")
    return f"Trends VN “{item['title']}” ~{_num(item['approx_traffic'] or 0)}+"


def _vn_date(text: str) -> str:
    return f"{text[8:10]}/{text[5:7]}" if text and len(text) >= 10 else "—"


def _int(value: object) -> int | None:
    """Số nguyên thật (bool không được giả làm số), còn lại None."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def rising_source(item: dict) -> str:
    """'S', 'T (+250%)', 'S+T (Breakout)'."""
    sources = item.get("sources")
    label = "+".join(s for s in sources if isinstance(s, str)) if isinstance(sources, list) else ""
    trend = item.get("trend")
    return f"{label} ({trend})" if isinstance(trend, str) and trend else label


def rising_window(item: dict) -> str:
    """'28 ngày' | '7 ngày' | '—' (truy vấn Trends đang tăng nhưng đã thấy trước đó, hoặc ngày đầu theo dõi)."""
    tracked = _int(item.get("tracked_days"))
    young = f" (mới theo dõi {tracked} ngày)" if tracked is not None and tracked < 28 else ""
    if item.get("new28") is True:
        return "28 ngày" + young
    if item.get("new7") is True:
        return "7 ngày"
    return "—" + (" (ngày đầu theo dõi)" if tracked == 0 else "")


def rising_lines(data: dict, top: int = RISING_TOP) -> list[str]:
    """Mục "Từ khoá đang lên" của một kênh (markdown). `data` = {"items", "hidden", "error"?} công khai."""
    lines = ["### Từ khoá đang lên (S gợi ý tìm kiếm YouTube, T Google Trends)"]
    items = data.get("items") if isinstance(data.get("items"), list) else []
    hidden = _int(data.get("hidden")) or 0
    if data.get("error"):
        lines.append("Tính cụm đang lên lỗi, xem log trên máy.")
    elif not items:
        lines.append("- chưa có cụm mới so với 7 ngày qua")
    else:
        lines += ["| Cụm | Nguồn | Mới từ | Mới so với | Kênh mình có bài? |", "|---|---|---|---|---|"]
        lines += [f"| {_cell(_short(i['phrase'], 60))} | {_cell(rising_source(i))} | {_vn_date(i['since'])} | {rising_window(i)} | "
                  f"{_cell(i['own'])} |" for i in items[:top]]
        if len(items) > top:
            lines.append(f"- … và {len(items) - top} cụm khác (xem file JSON)")
    if hidden > 0:
        lines.append(f"- {hidden} cụm trùng nội dung chưa công khai của kênh (đã ẩn)")
    return lines


def niche_lines(scan: dict, per_kenh: int = 3) -> list[str]:
    """Mục "Kênh/ngách mới" (tuần): kênh lạ có video 7 ngày vượt xa số người đăng ký. Đề xuất, Lead duyệt."""
    if not scan.get("scan_date"):
        return ["## Kênh/ngách mới (dò tuần)", "Chưa có lượt dò trong 8 ngày qua (chạy tuần một lần khi có khoá Data API)."]
    lines = [f"## Kênh/ngách mới (dò tuần {_vn_date(scan['scan_date'])}, đề xuất: Lead duyệt)"]
    channels = scan.get("channels") if isinstance(scan.get("channels"), dict) else {}
    order = [k for k in CHANNEL_ORDER if k in channels] + sorted(k for k in channels if k not in CHANNEL_ORDER and isinstance(k, str))
    rows = [(kenh, entry) for kenh in order if isinstance(channels[kenh], list)
            for entry in channels[kenh][:per_kenh] if isinstance(entry, dict)]
    if not rows:
        return lines + ["- không có kênh lạ nào có video vượt xa số người đăng ký (r >= 3) trong lượt dò này"]
    lines += ["| Kênh mình | Kênh lạ (channel_id) | Video 7 ngày | r = view/sub | View | Sub | Truy vấn |", "|---|---|---|---|---|---|---|"]
    for kenh, e in rows:
        subs = _num(e["ext_subs"]) if _int(e.get("ext_subs")) is not None else "ẩn"
        lines.append(f"| {kenh.upper()} | {_cell(_short(e['channel'], 40))} (`{e['channel_id']}`) | "
                     f"[{_cell(_short(e['title'], 50))}](https://youtu.be/{e['video_id']}) | {e['r']:g} | {_num(e['views'])} | "
                     f"{subs} | {_cell(e['query'])} |")
    lines.append("Thêm vào danh sách theo dõi (máy không tự thêm): `python3 -m intel competitor add <kênh> <channel_id> --name \"…\"`.")
    return lines


def free_tier_line(used: dict) -> str:
    halted = ", ".join(f"{name} {reason}" for name, reason in sorted((used.get("halted") or {}).items()))
    return (f"Free tier hôm nay: Data API {_num(used['data_api'])}/{_num(used['data_api_cap'])} đơn vị "
            f"(search.list {used['search_calls']} lượt) · gợi ý tìm kiếm {used['suggest']}/300 truy vấn · "
            f"Trends {used['trends']}/30 request" + (f" · dừng trong ngày: {halted}" if halted else ""))


def _candidate(cand: topics.Candidate) -> dict:
    return {"topic_id": cand.topic_id, "label": cand.label, "score": cand.score, "fit": cand.fit,
            "novelty": cand.novelty.factor, "novelty_status": cand.novelty.status, "components": cand.components,
            "confidence": cand.confidence, "format_hint": cand.format_hint, "flags": list(cand.flags),
            "evidence": cand.evidence, "items": cand.items, "own_links": list(cand.novelty.public_links)}


def _own(conn: sqlite3.Connection, cfg, now: datetime, fresh: list, breakouts: list[dict]) -> dict:
    """Số nhà của một kênh, kèm bài nhà cùng đề với từng video đối thủ trong báo cáo. Hỏng thì mục này rỗng."""
    outside = {item["video_id"]: item["title"] for item in breakouts if item["kenh"] == cfg.kenh}
    outside |= {item["url"].rsplit("/", 1)[-1]: item["title"] for cand in fresh[:JSON_TOP_N] for item in cand.evidence
                if item["kind"] == "V" and item.get("title")}
    try:
        return own.summary(conn, cfg, now, outside)
    except sqlite3.Error:
        return {"stats": [], "best": [], "same": {}}


def _sources(conn: sqlite3.Connection) -> list[dict]:
    """Lượt chạy gần nhất của từng nguồn: chỉ cột công khai của job_run (job, status, note, finished_at)."""
    rows = conn.execute(
        "SELECT job, status, note, finished_at FROM job_run WHERE job LIKE 'source:%' AND run_id IN "
        "(SELECT MAX(run_id) FROM job_run WHERE job LIKE 'source:%' GROUP BY job) ORDER BY job").fetchall()
    return [{"source": row["job"][7:], "status": row["status"], "note": row["note"] or "", "finished_at": row["finished_at"]}
            for row in rows]


def build(conn: sqlite3.Connection, configs: dict, now: datetime, *, scores: dict | None = None, env: dict | None = None,
          persist: bool = True) -> dict:
    """Trả {"date", "markdown", "public", "private", "latest": {kênh: markdown}}."""
    scores = topics.score_all(conn, configs, now, env=env, persist=persist) if scores is None else scores
    day = now.astimezone(VN).date()
    ledger = quota.QuotaLedger(conn, daily_cap=quota.daily_cap_from_env(env))
    sources = _sources(conn)
    budget = yt_api.daily_budget()
    public: dict = {"schema_version": SCHEMA_VERSION, "date": day.isoformat(), "generated_at": iso(now),
                    "weights_version": topics.WEIGHTS_VERSION, "channels": {}, "sources": sources,
                    "quota": {"api": ledger.api, "used_today_pt": ledger.used(now), "daily_cap": ledger.daily_cap,
                              "estimate_per_day": budget["total"], "estimate_target": budget["target"]}}
    private: dict = {"date": day.isoformat(), "hidden_duplicates": {}}
    sections: dict[str, list[str]] = {}
    decide: list[tuple[float, str]] = []
    # #856 v3: từ khoá đang lên, kênh/ngách mới (tuần), dùng free tier hôm nay. Chỉ đọc DB; hỏng thì mục đó rỗng.
    try:
        rising = risingmod.build_all(conn, configs, now, env=env)
    except sqlite3.Error:
        rising = {kenh: {"items": [], "hidden": 0, "error": True} for kenh in configs}
    try:
        scan = niche_scan.proposals(conn, configs, now)
    except sqlite3.Error:
        scan = {"scan_date": None, "channels": {}}
    try:
        used = freetier.usage(conn, now, ledger.daily_cap)
    except sqlite3.Error:
        used = {"data_api": ledger.used(now), "data_api_cap": ledger.daily_cap, "search_calls": 0, "suggest": 0, "trends": 0,
                "halted": {}}
    public["free_tier"] = used
    public["niche_scan"] = scan

    breakouts = topics.top_breakouts(conn, configs, now, ratios=topics.breakout_ratios(conn, now))
    for kenh in [k for k in CHANNEL_ORDER if k in configs] + sorted(set(configs) - set(CHANNEL_ORDER)):
        result = scores.get(kenh) or topics.ChannelResult(kenh)
        lines = [f"## {CHANNEL_NAME.get(kenh, kenh.upper())}"]
        error = result.error
        visible = [c for c in result.candidates if not (c.novelty.hidden and not c.novelty.public_links and c.novelty.status != "moi")]
        hidden = [c for c in result.candidates if c not in visible]
        fresh = [c for c in visible if c.novelty.status in ("moi", "nhan_khuon") and c.score > 0
                 and c.confidence != "chưa có tín hiệu"]        # chỉ có A (tăng tốc) mà không có tín hiệu độc lập nào: bỏ
        already = [c for c in visible if c.novelty.status in ("da_co", "da_lay")]
        private["hidden_duplicates"][kenh] = [{"topic_id": c.topic_id, "label": c.label, "hidden": c.novelty.hidden} for c in hidden]

        lines.append(f"### Đề nóng (top {TOP_N})")
        if error:
            lines.append("Chấm điểm kênh này lỗi, xem log trên máy (báo cáo các kênh khác không bị ảnh hưởng).")
        elif not fresh:
            lines.append("Chưa có đề nào đủ tín hiệu hôm nay.")
        else:
            lines += ["| # | Đề | Điểm | Vì sao (bằng chứng) | Tin cậy | Định dạng gợi ý |", "|---|---|---|---|---|---|"]
            for rank, cand in enumerate(fresh[:TOP_N], start=1):
                why = "; ".join(_evidence(e) for e in cand.evidence) or "—"
                flags = f" ({', '.join(cand.flags)})" if cand.flags else ""
                lines.append(f"| {rank} | {_cell(_short(cand.label))}{flags} | {cand.score:g} | {_cell(why)} | {cand.confidence} | {cand.format_hint} |")
            decide.append((fresh[0].score, f"- [ ] {CHANNEL_NAME.get(kenh, kenh).split()[0]}: xem đề “{_short(fresh[0].label, 60)}” "
                                           f"(điểm {fresh[0].score:g}, tin cậy {fresh[0].confidence})"))
        lines.append("### Đã có trên kênh (không đề xuất lại)")
        if already:
            for cand in already[:5]:
                links = ", ".join(cand.novelty.public_links) or "đề Lead đã lấy"
                lines.append(f"- {_short(cand.label)}: {links}")
            if len(already) > 5:
                lines.append(f"- … và {len(already) - 5} đề khác (xem file JSON)")
        else:
            lines.append("- không có")
        if hidden:
            lines.append(f"- {len(hidden)} đề trùng nội dung chưa công khai của kênh: chỉ có ở bản riêng tư")
        channel_rising = rising.get(kenh) or {"items": [], "hidden": 0}
        lines += rising_lines(channel_rising)
        found = _own(conn, configs[kenh], now, fresh, breakouts)
        lines.append("### Kênh mình")
        lines += own.section(found, lambda text, limit: _cell(_short(text, limit)))[1:] or ["Chưa có số (cần khoá Data API và một lượt corpus-sync)."]
        today = day.isoformat()
        events = conn.execute("SELECT event_date, name FROM calendar_event WHERE kenh = ? AND event_date >= ? AND event_date <= ? "
                              "ORDER BY event_date, name", (kenh, today, (day + timedelta(days=21)).isoformat())).fetchall()
        lines.append("### Lịch: sự kiện 21 ngày tới")
        lines += [f"- {row['event_date'][8:10]}/{row['event_date'][5:7]}: {row['name']}" for row in events[:8]] or ["- không có sự kiện trong bảng"]
        reasons = collections.Counter(item["reason"].split(":")[0] for item in result.blocked)
        public["channels"][kenh] = {
            "candidates": [_candidate(c) for c in fresh[:JSON_TOP_N]],
            "already_on_channel": [_candidate(c) for c in already[:JSON_TOP_N]],
            "hidden_duplicates": len(hidden),
            "blocked": {"count": len(result.blocked), "by_group": dict(sorted(reasons.items())),
                        "examples": [{"kind": b["kind"], "title": b["text"], "reason": b["reason"]} for b in result.blocked[:3]]},
            "dropped_off_niche": result.dropped_fit,
            "dropped_noise": result.dropped_noise,
            "calendar": [{"event_date": row["event_date"], "name": row["name"]} for row in events],
            "error": bool(error),
            "rising": [{key: item[key] for key in ("phrase", "sources", "since", "new7", "new28", "tracked_days", "trend", "own")}
                       for item in channel_rising.get("items") or []],
            "own": found,
            "rising_hidden": int(channel_rising.get("hidden") or 0),
        }
        sections[kenh] = lines

    public["breakouts"] = breakouts
    ok = sum(1 for s in sources if s["status"] == "ok")
    bad = [f"{s['source']} ({s['note'] or s['status']})" for s in sources if s["status"] != "ok" or s["note"] not in ("", "not_modified")]
    head = [f"# Intel {day:%d/%m/%Y}",
            f"Trạng thái: {ok}/{len(sources)} nguồn OK · quota Data API {_num(public['quota']['used_today_pt'])}/"
            f"{_num(ledger.daily_cap)} (ước tính đủ ngày ~{_num(budget['total'])}, mục tiêu ≤ {_num(budget['target'])}) · "
            f"nguồn không chạy/hỏng một phần: {', '.join(bad) or 'không'}",
            free_tier_line(used),
            "Phạm vi bản này: radar đề nóng (T2). Token, sao lưu, CPU: T4. Máy không viết tiêu đề hay góc kể.", "",
            "## Việc cần Lead quyết hôm nay (tối đa 5 dòng)"]
    head += [text for _, text in sorted(decide, key=lambda pair: -pair[0])[:5]] or ["- không có"]
    tail = ["", "## Đối thủ: 10 video bứt phá nhất 72 giờ (mọi ngách)"]
    if breakouts:
        tail += ["| Kênh mình | Video | r | Tuổi | View |", "|---|---|---|---|---|"]
        tail += [f"| {b['kenh'].upper()} | [{_cell(_short(b['title'], 60))}](https://youtu.be/{b['video_id']}) ({_cell(b['channel'] or '')}) | "
                 f"{b['r']:g} | {b['age_h']} giờ | {_num(b['views'])} |" for b in breakouts]
    else:
        tail.append("Chưa đủ snapshot để tính r (cần >= 5 video nền cùng kênh, cùng định dạng có số ở cùng tuổi).")
    tail += [""] + niche_lines(scan)
    tail += ["", "## Đã chặn (deny-list)"]
    for kenh, data in public["channels"].items():
        blocked = data["blocked"]
        if blocked["count"]:
            groups = ", ".join(f"{name} {count}" for name, count in blocked["by_group"].items())
            sample = "; ".join(f"“{_short(e['title'], 50)}” ({e['reason']})" for e in blocked["examples"][:2])
            tail.append(f"- {kenh.upper()}: {blocked['count']} mục ({groups}). Ví dụ: {sample}")
    if not any(d["blocked"]["count"] for d in public["channels"].values()):
        tail.append("- không có")
    tail += ["", "## Sức khoẻ nguồn", "| Nguồn | Trạng thái | Ghi chú | Lần chạy |", "|---|---|---|---|"]
    tail += [f"| {s['source']} | {s['status']} | {s['note'] or '—'} | {s['finished_at'] or '—'} |" for s in sources] or ["| — | chưa chạy | — | — |"]
    open_hosts = [row[0] for row in conn.execute("SELECT host FROM http_host WHERE open_until > ? ORDER BY host", (now.timestamp(),))]
    if open_hosts:
        tail.append(f"Host đang ngắt mạch 24 giờ: {', '.join(open_hosts)}")
    tail += ["", "## Ghi chú phương pháp",
             "- Điểm = 100 × Khớp ngách × Mới × Σ trọng số × tín hiệu (V bứt phá đối thủ, A tăng tốc, S gợi ý tìm kiếm, W Wikipedia, "
             "T Trends, N tin tức, C lịch). Trọng số và ngưỡng là giả thuyết khởi điểm, chưa hiệu chỉnh.",
             "- r = view tại tuổi 24 giờ/72 giờ/7 ngày chia trung vị cùng tuổi của 20 video cùng định dạng gần nhất của chính kênh đó; "
             "cần tối thiểu 5 video nền nên những ngày đầu V thường bằng 0.",
             "- Video đối thủ phát trực tiếp hoặc tổng hợp/playlist không làm nguồn tín hiệu (danh sách: intel/data/noise_filter.json).",
             "- Tin cậy = số loại tín hiệu độc lập có mặt (1 thấp, 2 vừa, từ 3 cao). Định dạng gợi ý chỉ là luật máy, Lead quyết.",
             "- yt_rss tắt vì robots.txt của YouTube cấm /feeds/videos.xml; video đối thủ lấy qua Data API khi có khoá.",
             "- Từ khoá đang lên: cụm gợi ý tìm kiếm YouTube (hạt giống + bung chữ cái, <= 300 truy vấn/ngày) mới xuất hiện "
             "trong 7 ngày (và chưa thấy 28 ngày trước đó nếu ghi \"28 ngày\"), cộng truy vấn Google Trends đang tăng; "
             "\"Kênh mình có bài?\" so bằng bộ chống trùng. Kênh/ngách mới: search.list tuần một lần, r = view/sub >= 3."]

    body: list[str] = []
    for kenh, lines in sections.items():
        body += [""] + lines
    markdown_lines = head + body + tail
    if len(markdown_lines) > MAX_LINES:
        markdown_lines = markdown_lines[:MAX_LINES - 1] + ["(đã cắt bớt cho vừa 300 dòng; bản đầy đủ ở file JSON)"]
    tiers.assert_public(public)
    latest = {kenh: "\n".join([f"<!-- intel {day.isoformat()} -->"] + lines) + "\n" for kenh, lines in sections.items()}
    return {"date": day.isoformat(), "markdown": "\n".join(markdown_lines) + "\n", "public": public, "private": private,
            "latest": latest}


def write(report: dict, out_dir: Path) -> dict[str, Path]:
    """Ghi `public/daily/YYYY/MM/<ngày>.{md,json}`, `public/latest/<kênh>.md`, `private/<ngày>.json` dưới `out_dir`.
    T4 chỉ được chép thư mục `public/` vào `docs/intel/`."""
    day = report["date"]
    daily = out_dir / "public" / "daily" / day[:4] / day[5:7]
    paths = {"md": daily / f"{day}.md", "json": daily / f"{day}.json", "private": out_dir / "private" / f"{day}.json"}
    daily.mkdir(parents=True, exist_ok=True)
    paths["md"].write_text(report["markdown"], encoding="utf-8")
    paths["json"].write_text(json.dumps(report["public"], ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    latest = out_dir / "public" / "latest"
    latest.mkdir(parents=True, exist_ok=True)
    for kenh, text in report["latest"].items():
        (latest / f"{kenh}.md").write_text(text, encoding="utf-8")
    paths["private"].parent.mkdir(parents=True, exist_ok=True)
    paths["private"].write_text(json.dumps(report["private"], ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return paths
