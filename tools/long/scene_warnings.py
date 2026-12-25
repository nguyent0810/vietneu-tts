"""Cảnh báo (không chặn) về cảnh sơ đồ của Long mà máy render không kêu: nền trống đầu cảnh, chữ cụt, quá nhiều mục.

Rút từ đợt soát tay 5 Long FS 23/12/2026. Quy tắc mốc chép từ `when()` của longform.js: {"at": câu, "word": từ, "offset": giây};
không thấy từ thì hiện ở đầu câu + offset (mặc định 0,3 giây).
"""
from __future__ import annotations

import re

LATE_WORD = 3                  # `word` nằm trong chừng này từ đầu câu thì coi như hiện ngay
YEARS_MAX = 5                  # thẻ 310 px, cách 30 px: 6 thẻ cần 2.010 px, khung có 1920
LIST_CHARS = 38                # mục dài hơn thì xuống dòng, chữ 46 px chật ô


def _norm(s) -> str:
    return str(s or "").replace("**", "").strip().lower()


def _num(x) -> int | None:
    """Số câu của `at` như JS hiểu (3, 3.0, "3"); thứ khác thì None: phần tử hiện ngay đầu cảnh."""
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return int(x) if x == int(x) else None
    return int(x) if isinstance(x, str) and x.strip().isdigit() else None


def _step(x, sid: int) -> dict | None:
    """Mốc của một phần tử -> {"at","word","offset"}; None = không tự đặt mốc (thiết bị hiện ngay đầu cảnh)."""
    if isinstance(x, str) and len(x) > 1 and x[0] == "@":
        return {"at": sid, "word": x[1:]}
    if isinstance(x, int) and not isinstance(x, bool):
        return {"at": x}
    return x if isinstance(x, dict) and x.get("at") else None


def _wait(step: dict | None, sid: int, script: list[str], dur) -> tuple[float, str]:
    """(giây trống tính từ đầu câu mở cảnh, vì sao). 0 = hiện ngay."""
    at = _num(step.get("at")) if step else None
    if at is None or not sid <= at <= len(script):
        return 0.0, ""
    before = sum(dur(script[k - 1]) for k in range(sid, at))
    words = _norm(script[at - 1]).split()
    key = _norm(step.get("word"))
    i = next((n for n, w in enumerate(words) if key and key in w), None)
    if at == sid and (i is None or i < LATE_WORD):
        return 0.0, ""
    off = step.get("offset")
    inside = (off if isinstance(off, (int, float)) else .3) if i is None else dur(script[at - 1]) * i / max(1, len(words))
    return before + inside, f"chờ câu {at}" if i is None else f"chờ từ “{step['word']}” ở câu {at}"


def _first_steps(spec: dict, sid: int) -> list[dict | None]:
    """Mốc của mọi phần tử tạo hình đầu tiên cho cảnh; [] = loại cảnh không xét."""
    kind, items = spec.get("type"), [x for x in spec.get("items") or [] if isinstance(x, dict)]
    if kind == "compare" and spec.get("preset") != "contrast_split":     # preset ấy là chữ kinetic, không đọc mốc left/right
        return [_step(spec.get(s) if isinstance(spec.get(s), dict) else {}, sid) for s in ("left", "right")]
    if kind in ("years", "timeline"):                       # hai cảnh này tự chờ theo `yr` khi thiếu `word`
        return [{"at": x.get("at") or sid, "word": x.get("word") or x.get("yr"), **({"offset": x["offset"]} if "offset" in x else {})} for x in items]
    if kind == "list" and spec.get("variant") != "spotlight":    # spotlight: cả danh sách hiện mờ sẵn
        return [_step(x, sid) for x in items]
    if kind == "studio" and spec.get("device") == "list_build":
        out = []
        for x in items:
            at = x.get("at")
            bare = isinstance(at, int) and not isinstance(at, bool)
            out.append({"at": at, "word": x.get("word"), **({"offset": x["offset"]} if "offset" in x else {})} if bare else _step(at, sid))
        return out
    return []


def _em(text: str, bold: bool) -> float:
    """Bề rộng ước theo em, đo trên Be Vietnam Pro."""
    w = sum(.23 if c.isspace() else .67 if c.isdigit() else .65 if c in "+–—" else .68 if c.isupper() else .59 if c.isalpha() else .36 for c in text)
    return w * (.95 if bold else .92)


def _xl_em(text: str) -> float:
    """Như xlEm trong longform.js: Be Vietnam Pro 700, ước dư."""
    return sum(.27 if c.isspace() else .92 if c in "mM—…%" else 1.08 if c in "Ww" else .72 if c.isdigit() else .84 if c.isupper()
               else .69 if c.isalpha() else .72 if c in "–+=×-?&" else .55 for c in text)


def _xl_small(rows: list[dict], cols: list, widths: list[float], n: int) -> list[str]:
    """Bảng "size": "xl" tự lùi chữ nên không cắt; nhắc ô nào kéo chữ cả bảng xuống dưới 34 px, đầu cột nào xuống dưới 22 px, hay quá nhiều dòng."""
    two = len(rows) > 8
    per = max(1, -(-len(rows) // 2) if two else len(rows))
    w = [widths[k] if k < len(widths) and widths[k] > 0 else 1 for k in range(n)]
    room = ((1920 - 160 - 44) / 2 if two else 1920 - 260) - 46
    cell = [room * x / sum(w) - 12 for x in w]
    out = [str(c) for r in rows for k, c in enumerate(r.get("cells") or []) if cell[k] / max(.6, _xl_em(str(c))) < 34]
    out += [str(c) for k, c in enumerate(cols) if cell[k] / max(1, len(str(c)) * .66) < 22]
    if (650 - (58 if cols else 0) - 10 * per) // per * .6 < 34:
        out.append(f"{len(rows)} dòng")
    return out


def ledger_clipped(spec: dict) -> list[str]:
    """Ô của bảng ledger có nguy cơ bị cắt "…": cùng phép tính bề rộng với visuals.ledger + .lf-led trong longform."""
    rows, cols, big = [r for r in spec.get("rows") or [] if isinstance(r, dict)], spec.get("cols") or [], bool(spec.get("big"))
    n = max([len(cols), *(len(r.get("cells") or []) for r in rows)], default=0)
    if not n:
        return []
    try:
        ws = [float(w) for w in spec.get("widths") or [1] * n]
    except (TypeError, ValueError):
        return []
    if spec.get("size") == "xl":
        return _xl_small(rows, cols, ws, n)
    if sum(ws) <= 0:
        return []
    two = len(rows) > 8
    per = -(-len(rows) // 2) if two else len(rows)
    room = ((1920 - 220 - 44) / 2 if two else 1920 - 460) - 2 * (16 if big else 26) - 2
    rh = min(88, (620 - (50 if cols else 0) - 6 * (per - 1)) // max(1, per)) if big else min(66, 640 // (per + 1))
    size, out = rh * (.42 if two else .44), []
    for r in rows:
        for k, c in enumerate(r.get("cells") or []):
            if k < len(ws) and _em(str(c), k == 0) * size > room * ws[k] / sum(ws):
                out.append(str(c))
    for k, c in enumerate(cols):                             # đầu cột: JetBrains Mono, rộng .6em + giãn chữ
        if k < len(ws) and len(str(c)) * (24 * .66 if big else 20 * .74) > room * ws[k] / sum(ws):
            out.append(str(c))
    return out


def _bare_marks(node, path: str = "") -> list[str]:
    """Mốc của thiết bị studio ghi số trần mà không đổi được sang câu: số thực ở `at` (cả 2.0: khâu tách chương chỉ trừ số nguyên), mọi số ở `hlAt`, `sealAt`... (máy hiểu là GIÂY)."""
    if isinstance(node, list):
        return [y for i, x in enumerate(node) for y in _bare_marks(x, f"{path}[{i}]")]
    if not isinstance(node, dict):
        return []
    out = []
    for k, v in node.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and (k.endswith("At") or k == "at" and isinstance(v, float)):
            out.append(f"{path}.{k}={v}".lstrip("."))
        out += _bare_marks(v, f"{path}.{k}")
    return out


def _on_image(row: dict, sid: int, spec: dict) -> bool:
    """Thẻ `overlay` phủ lên ảnh đang chạy: ảnh của chính câu, ảnh giữ từ câu trước, hoặc `src` riêng."""
    import hyperframes_bridge as HB
    from tools.long import media_plan as M
    if not HB.is_overlay_visual(spec):                       # loại khác có ghi overlay thì longform cũng bỏ qua
        return False
    media = row.get("media") or {}
    return bool(spec.get("src")) or M.media_ok(media.get(str(sid), media.get(sid))) or sid in M.held_lines(row)


def warnings(row: dict, dur=None) -> list[str]:
    if dur is None:
        from tools.long.shotlist import est_duration as dur
    script, out = row.get("script") or [], []
    vis = [(int(k), v) for k, v in (row.get("visuals") or {}).items() if str(k).isdigit() and isinstance(v, dict)]
    for sid, v in sorted(vis, key=lambda kv: kv[0]):
        if not 1 <= sid <= len(script):
            continue
        name = v.get("device") if v.get("type") == "studio" else v.get("type")
        waits = [_wait(s, sid, script, dur) for s in _first_steps(v, sid)]
        if waits and min(waits)[0] > 0 and not _on_image(row, sid, v):
            sec, why = min(waits)
            out.append(f"NEN_TRONG: câu {sid} ({name}): phần tử đầu {why}, nền trống ~{sec:.1f} giây -> `at` = {sid}, `word` là từ đầu câu"
                       + (" (không có `word` thì tự chờ theo `yr`)" if name in ("years", "timeline") else " hoặc bỏ `word`"))
        items = [x for x in v.get("items") or [] if isinstance(x, dict)]
        if name == "years" and len(items) > YEARS_MAX:
            out.append(f"TRAN_THE: câu {sid} (years): {len(items)} thẻ, quá {YEARS_MAX} thì thẻ bị bóp, số đè nhau")
        if name == "ledger" and v.get("type") == "ledger" and (cut := ledger_clipped(v)):
            out.append(f"CUT_CHU: câu {sid} (ledger): có thể cụt “…” ở {len(cut)} ô: {'; '.join(cut[:4])}")
        if name == "list" and (long := [str(x.get("text") or "") for x in items if len(_norm(x.get("text"))) > LIST_CHARS]):
            out.append(f"DAI_MUC: câu {sid} (list): {len(long)} mục quá {LIST_CHARS} ký tự: “{long[0]}”")
        if v.get("type") == "studio" and (bare := _bare_marks(v)):
            out.append(f"MOC_SO_TRAN: câu {sid} ({name}): {', '.join(bare[:4])} không được tính là số câu của chương (hiểu thành giây hoặc lệch mốc); ghi {{\"at\": số câu}}")
    return out
