"""summary.md tiếng Việt, viết TẤT ĐỊNH từ số (không LLM). Máy research sẽ để LLM đọc file này và đổi thành lời khuyên."""
from __future__ import annotations

from .compare import FMT, LABEL, flatten, fmt_num

CH_NAME = {"fs": "FS (Phong Thuỷ)", "bud": "BUD (Phật giáo)", "vsd": "VSD (Văn Sử Địa)", "cl": "CL", "mim": "MIM",
           "ck": "CK"}
STATUS_VI = {"ok": "đủ", "partial": "một phần", "blocked_by_bot": "BỊ CHẶN BOT — đã dừng cả lượt",
             "no_input": "không có đầu vào", "skipped_cooldown": "nghỉ (đêm trước bị chặn)",
             "error": "lỗi công cụ (xem errors trong status.json)"}
DAY_TABLE = ["duration_s", "first_voice_s_mix", "first_word_s", "words_per_s_3s", "wpm", "pauses_per_min",
             "bgm_present", "music_under_voice_db", "cuts_per_10s_0_15", "cuts_per_10s_15_60", "text_frame_share",
             "lufs", "thumb_ocr_words", "thumb_legibility_168", "title_chars", "like_rate"]


def _cut(s: str | None, n: int) -> str:
    s = (s or "").replace("|", "/").replace("\n", " ")
    return s if len(s) <= n else s[: n - 1] + "…"


def _v(flat: dict, key: str) -> str:
    return fmt_num(flat.get(key), FMT.get(key, "0.0"))


def render(day: str, status: dict, videos: list[dict], comp: dict) -> str:
    L = [f"# Phân tích video đối thủ nóng — {day}", ""]
    st = status.get("status")
    L.append(f"Trạng thái: **{st}** ({STATUS_VI.get(st, st)}). Đã phân tích {status.get('analyzed', 0)} video, "
             f"lỗi {status.get('failed', 0)}, yêu cầu yt-dlp {status.get('ytdlp_requests', 0)}.")
    if status.get("blocked"):
        b = status["blocked"]
        L.append(f"Bị chặn ở bước `{b.get('stage')}`: `{b.get('line')}`. Nghỉ tới hết {status.get('cooldown_until')}.")
    L += ["", "Số đo bằng heuristic, n nhỏ: đọc như tín hiệu, không phải kết luận. Ô `—` = không đo được (xem "
          "`null_reasons` trong JSON). Long chỉ đo 300 s đầu.", ""]
    by_ch: dict = {}
    for v in videos:
        by_ch.setdefault(v["kenh"], []).append(v)
    chans = [k for k in ("fs", "bud", "vsd", "cl", "mim", "ck") if k in by_ch or k in comp.get("channels", {})]
    for k in chans:
        L += [f"## {CH_NAME.get(k, k)}", ""]
        vs = by_ch.get(k) or []
        if vs:
            L.append("| video | dạng | r | view | tiêu đề | " + " | ".join(LABEL.get(c, c) for c in DAY_TABLE) + " | móc mở đầu |")
            L.append("|" + "---|" * (6 + len(DAY_TABLE)))
            for v in vs:
                f = flatten(v)
                hooks = ", ".join(((v.get("analysis") or {}).get("script", {}).get("values") or {}).get("hook_types") or []) or "—"
                L.append(f"| {v['video_id']} | {v.get('format')} | {fmt_num(v.get('r'), '0.0')} | "
                         f"{fmt_num(v.get('views'), '0')} | {_cut(v.get('title'), 60)} | "
                         + " | ".join(_v(f, c) for c in DAY_TABLE) + f" | {hooks} |")
            L.append("")
            quotes = []
            for v in vs:
                sv = ((v.get("analysis") or {}).get("script") or {}).get("values") or {}
                if sv.get("first15_quote"):
                    quotes.append(f"- {v['video_id']} (15 s đầu): \"{sv['first15_quote']}\"")
            if quotes:
                L += ["Câu mở đầu (trích ngắn):", *quotes, ""]
        else:
            L += ["Hôm nay không phân tích video nào của kênh này.", ""]
        L += ["### Điểm chung của video thắng", ""]
        cc = comp.get("channels", {}).get(k, {})
        any_line = False
        for fmt in ("short", "long"):
            c = cc.get(fmt) or {}
            n = c.get("rolling14_n", 0)
            if n < comp.get("min_n", 3):
                L.append(f"- {fmt.capitalize()}: chưa đủ mẫu (14 ngày có {n} video, cần >= {comp.get('min_n', 3)}).")
                continue
            ws = c.get("winners_share") or []
            any_line = True
            if not ws:
                L.append(f"- {fmt.capitalize()} (14 ngày, n={n}): không có chỉ số nào đồng đều rõ.")
            for w in ws:
                L.append(f"- {fmt.capitalize()} (14 ngày): {w['text']}")
        if not any_line:
            L.append("")
        L.append("")
        if k in comp.get("ours_vs_competitors", {}):
            L += [f"### So với kênh mình (Short; của mình: `{comp.get('ours_csv')}`, đối thủ: Short 14 ngày)", "",
                  "| chỉ số | mình (trung vị, n) | đối thủ nóng (trung vị, n) | chênh | ghi chú |", "|---|---|---|---|---|"]
            for r in comp["ours_vs_competitors"][k]:
                L.append(f"| {r['metric']} | {fmt_num(r['ours_median'], r['fmt'])} (n={r['ours_n']}) | "
                         f"{fmt_num(r['comp_median'], r['fmt'])} (n={r['comp_n']}) | {fmt_num(r['diff'], r['fmt'])} | "
                         f"{r['note']} |")
            L.append("")
        elif k in ("fs", "bud", "vsd"):
            L += ["### So với kênh mình", "", "Không có bảng đo Short của mình (output/cl_staging/ops/short_opening/"
                  "<ngày>.csv, 7 ngày gần nhất) — bỏ qua.", ""]
    return "\n".join(L).rstrip() + "\n"
