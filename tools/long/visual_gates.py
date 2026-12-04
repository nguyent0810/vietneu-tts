"""Cổng đo được của lớp đạo diễn hình (PR6, bảng 2.8 báo cáo 29/11). Chỉ có nghĩa khi plan CÓ shotlist.

Mức: `warn` in ở `media_plan check` / `long_script_lint`; `block` chỉ chặn ở `tools/long/qa_gate.py` (plan cũ không shotlist
không bị chặn thêm). Mọi ngưỡng là hằng số ở đầu file; đo tất định từ plan + shotlist, không gọi mạng/LLM.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "output/cl_staging/long"

ROLE_MIN = 7            # ≥ 7 vai / video
ROLE_MAX_SECONDS = .50  # không vai nào > 50 % giây
CHAR_MAX_BEATS = .35
RUN_WARN, RUN_BLOCK = 2, 4      # cùng vai liên tiếp > 2 cảnh báo, > 4 chặn
SOURCE_RUN_WARN = 3             # cùng nguồn liên tiếp > 3
SHARE_TOL = .10                 # nguồn lệch mục tiêu quá 10 điểm
HOLD_MIN_S, HOLD_STATIC_MAX_S, HOLD_MOVING_MAX_S = 2.5, 9.0, 15.0
PERSON_ROLES = {"CHAR", "REACT"}


def _runs(seq: list[str]) -> list[tuple[str, int, int]]:
    """[(giá trị, chỉ số đầu, độ dài)] các chuỗi liên tiếp."""
    out, i = [], 0
    while i < len(seq):
        j = i
        while j + 1 < len(seq) and seq[j + 1] == seq[i]:
            j += 1
        out.append((seq[i], i, j - i + 1)); i = j + 1
    return out


def gates(row: dict, sl: dict) -> list[tuple[str, str, str]]:
    """-> [(mức, mã, nội dung)] theo bảng 2.8. Không ném lỗi: cổng nào đo không được thì bỏ qua cổng đó."""
    from tools.long import media_plan as M, prompt_builder as PB, shotlist as S
    out: list[tuple[str, str, str]] = []
    script = [str(x) for x in row.get("script") or []]
    beats = [b for b in sl.get("beats", []) if b.get("lines")]
    if not beats:
        return out
    # 0. shotlist lệch kịch bản
    if sl.get("script_sha1") and sl["script_sha1"] != S.sha1_lines(script):
        out.append(("block", "shotlist_lech", "kịch bản đã đổi sau khi sinh shotlist -> chạy lại `media_plan.py shotlist --write`"))
    # 1. đa dạng vai
    roles = [b["role"] for b in beats]
    n = len(beats); secs = Counter(); tot = 0.0
    for b in beats:
        d = float(b.get("hold_s") or 0); secs[b["role"]] += d; tot += d
    if len(set(roles)) < ROLE_MIN:
        out.append(("warn", "vai_it", f"chỉ {len(set(roles))} vai (cần ≥ {ROLE_MIN}): {dict(Counter(roles))}"))
    char = roles.count("CHAR") / n
    if char > CHAR_MAX_BEATS:
        out.append(("warn", "vai_char", f"CHAR {char:.0%} beat > {CHAR_MAX_BEATS:.0%}"))
    for role, s in secs.items():
        if tot and s / tot > ROLE_MAX_SECONDS:
            out.append(("warn", "vai_tron", f"vai {role} chiếm {s / tot:.0%} giây > {ROLE_MAX_SECONDS:.0%}"))
    # 2. run vai / nguồn
    for role, i, length in _runs(roles):
        if length > RUN_BLOCK and role != "DATA":
            out.append(("block", "vai_run", f"{length} beat liên tiếp vai {role} từ beat {beats[i]['b']}"))
        elif length > RUN_WARN and role != "DATA":
            out.append(("warn", "vai_run", f"{length} beat liên tiếp vai {role} từ beat {beats[i]['b']}"))
    for src, i, length in _runs([str(b.get("source")) for b in beats]):
        if length > SOURCE_RUN_WARN and src in ("pexels", "text", "hf", "public", "reuse", "library"):
            out.append(("warn", "nguon_run", f"{length} beat liên tiếp nguồn {src} từ beat {beats[i]['b']}"))
    # 3. câu factpack mang vai có người
    for b in beats:
        if b.get("fact_terms") and b["role"] in PERSON_ROLES:
            out.append(("block", "fact_char", f"beat {b['b']} (câu {b['lines'][0]}) có thuật ngữ {b['fact_terms'][:2]} nhưng vai {b['role']}"))
    # 4. giữ cảnh
    moving = {"ESTAB", "PLACE", "BREATH"}
    for b in beats:
        d = float(b.get("hold_s") or 0)
        if b["role"] == "CHAPTER" or d <= 0:   # chưa có thời lượng đo -> không báo giả
            continue
        if d < HOLD_MIN_S:
            out.append(("warn", "giu_ngan", f"beat {b['b']} giữ {d:.1f} s < {HOLD_MIN_S} s"))
        elif d > HOLD_MOVING_MAX_S or (d > HOLD_STATIC_MAX_S and b["role"] not in moving and b.get("source") != "flow"):
            out.append(("warn", "giu_dai", f"beat {b['b']} vai {b['role']} giữ {d:.1f} s"))
    # 5. tỉ lệ nguồn theo giây (đo bằng adapter runner) so mục tiêu shotlist; đã cân lại thì so `quota.effective`
    #    (ảnh reuse là ảnh AI local nên "AI tĩnh" so với ai + reuse hiệu lực)
    try:
        shares = M._mix_shares(row)
        q = sl.get("quota") or {}
        eff = q.get("effective")
        target = ({"pexels": eff.get("pexels", 0), "ai": eff.get("ai", 0) + eff.get("reuse", 0) + eff.get("library", 0), "hf": eff.get("hf", 0)}
                  if isinstance(eff, dict) else q.get("target") or {})
        label = "mục tiêu hiệu lực" if isinstance(eff, dict) else "mục tiêu"
        for key, tk in (("Pexels", "pexels"), ("AI tĩnh", "ai"), ("cảnh HF", "hf")):
            if tk in target and abs(shares.get(key, 0) - target[tk]) > SHARE_TOL:
                out.append(("warn", "nguon_lech", f"{key} {shares.get(key, 0):.0%} lệch {label} {target[tk]:.0%} quá {SHARE_TOL:.0%}"))
    except Exception:  # noqa: BLE001
        pass
    # 6. dHash liền kề (ảnh local, ≤ 3 câu)
    try:
        pairs = M.similar_pairs(row)
        for a, c in pairs:
            out.append(("block", "anh_lap_ke", f"câu {a} và {c}: ảnh gần giống (dHash ≤ 10 bit) -> `media_plan.py reshoot`"))
    except Exception:  # noqa: BLE001
        pass
    # 7. thẻ chương chữ trần (Long mới có shotlist thì mọi thẻ chương phải có nền)
    bg = row.get("chapter_bg") if isinstance(row.get("chapter_bg"), dict) else {}
    for i, text in enumerate(script, 1):
        if S.is_heading(text) and not bg.get(str(i)):
            out.append(("block", "chuong_chu_tran", f"thẻ chương câu {i} không có nền ảnh (`media_plan.py fill` ghi chapter_bg)"))
    # 8. prompt lint
    try:
        errs = PB.lint(sl, PB.prompts_for(sl, script))
        for e in errs[:12]:
            out.append(("block", "prompt", e))
    except Exception:  # noqa: BLE001
        pass
    # 9. cảnh báo của chính shotlist (sổ cái, quota)
    for w in sl.get("warnings") or []:
        out.append(("warn", "shotlist", str(w)))
    # 10. look (thiết kế 04/12 §6.3): chỉ khi shotlist có `look`; plan/shotlist cũ không có mã look_* nào
    if sl.get("look"):
        try:
            out += look_gates(row, sl)
        except Exception as e:  # noqa: BLE001
            out.append(("warn", "look_loi", f"không đo được cổng look ({type(e).__name__}: {e})"))
    return out


def look_gates(row: dict, sl: dict) -> list[tuple[str, str, str]]:
    """Cổng look: look_chua_tone, look_memory_le, look_gentle (block); look_lech_tong, look_memory_nhieu, look_vibe (warn,
    PR 2). Đọc plan + sidecar
    cache của hf_tone; không mạng, không mô hình. `media_plan fill --write` chạy lại là tự sửa được ba cổng block."""
    from tools.long import media_plan as M, rebalance_config as RC
    out: list[tuple[str, str, str]] = []
    lk = sl.get("look") or {}
    tone = lk.get("tone")
    script = [str(x) for x in row.get("script") or []]
    starts = M._line_starts(script)
    opening = lambda line: starts.get(line, 0.0) < RC.OPENING_S  # noqa: E731
    shots = M._tone_shots(row)
    if tone:
        miss = sorted({line for line, s in shots if M.tone_eligible(s) and s.get("tone") != tone})
        if miss:
            out.append(("block", "look_chua_tone", f"{len(miss)} câu có media chưa đóng dấu tone {tone} (tập nửa chỉnh nửa "
                                                  f"không): {miss[:12]} -> `media_plan.py fill --write`"))
        off = sorted({line for line, s in shots if s.get("tone") is False})
        if [x for x in off if opening(x)]:
            out.append(("block", "look_chua_tone", f"`tone: false` trong 0–40 s ở câu {[x for x in off if opening(x)]}"))
        if [x for x in off if not opening(x)]:
            out.append(("warn", "look_chua_tone", f"`tone: false` (Lead tắt tay) ở câu {[x for x in off if not opening(x)][:12]}"))
    groups: dict = {}
    for i, (line, s) in enumerate(shots):
        if s.get("tone_mode") in ("memory", "sepia") and opening(line):
            out.append(("block", "look_memory_le", f"câu {line}: {s['tone_mode']} trong 0–40 s"))
        if s.get("tone_mode") == "memory":
            groups.setdefault((s.get("memory") or {}).get("id"), []).append((i, line))
    chap = M.chapter_of(row)
    vis_lines = {int(k) for k in (row.get("visuals") or {}) if str(k).isdigit()} | M.visual_covered(row)
    for gid, items in groups.items():
        idx = [i for i, _ in items]
        lines = [ln for _, ln in items]
        split = len({chap.get(ln) for ln in lines}) > 1 or any(lines[0] < v < lines[-1] for v in vis_lines)
        if (gid is None or split or not RC.MEMORY_BLOCK_MIN <= len(idx) <= RC.MEMORY_BLOCK_MAX
                or idx != list(range(idx[0], idx[0] + len(idx)))):
            out.append(("block", "look_memory_le", f"khối ký ức {gid}: câu {[ln for _, ln in items]} không là dãy 2–3 shot liền nhau"))
    # look PR 2: số khối ký ức vượt trần / hai khối quá gần (warn)
    from tools.long.shotlist import est_duration
    total = sum(est_duration(t) for t in script)
    spans = {}
    beat_of = {n: b for b in sl.get("beats") or [] if b.get("lines") for n in b["lines"]}
    for gid, items in groups.items():
        if gid is None:
            continue
        lines = [ln for _, ln in items]
        mx = max(lines)
        last = max(beat_of.get(mx, {}).get("lines") or [mx])   # media chỉ khoá ở câu đầu beat: khối kết thúc ở câu cuối beat
        spans[gid] = (starts.get(min(lines), 0.0),
                      starts.get(last, 0.0) + (est_duration(script[last - 1]) if 0 < last <= len(script) else 0.0))
    limit = max(1, int(total // RC.MEMORY_SECONDS_PER_BLOCK))
    if len(spans) > limit:
        out.append(("warn", "look_memory_nhieu", f"{len(spans)} khối ký ức > {limit} (tối đa 1 khối / "
                                                 f"{RC.MEMORY_SECONDS_PER_BLOCK // 60} phút)"))
    seq = sorted(spans.items(), key=lambda kv: kv[1][0])
    close = [f"{a}–{b}" for (a, (_, ea)), (b, (sb, _)) in zip(seq, seq[1:]) if sb - ea < RC.MEMORY_MIN_GAP_S]
    if close:
        out.append(("warn", "look_memory_nhieu", f"khối ký ức cách nhau < {RC.MEMORY_MIN_GAP_S:.0f} s: {close}"))
    # look PR 2: media có cảnh báo vibe (shadow: kể cả ảnh SẼ bị loại khi enforce)
    warns = []
    for line, s in shots:
        vb = s.get("vibe") if isinstance(s.get("vibe"), dict) else None
        if vb and vb.get("v") == "warn":
            cul = vb.get("culture") or {}
            warns.append(f"{line} ({vb.get('s') if vb.get('s') is not None else '?'}"
                         f"{', SẼ LOẠI' if vb.get('would') == 'reject' else ''}"
                         f"{', văn hoá ' + str(cul.get('o')) if cul else ''}"
                         f"{': ' + str(vb.get('why'))[:60] if vb.get('why') else ''})")
    if warns:
        out.append(("warn", "look_vibe", f"{len(warns)} media lệch vibe (xem `look_sheet`): {warns[:10]}"))
    flags = M.gentle_flags(row, sl)   # cùng luật với assign_tone_modes (mọi kênh: ảnh Phật; BUD: hiện vật CHAR/INSERT/SYMBOL)
    for line, s in shots:
        if isinstance(s.get("tone"), str) and flags.get(id(s)) and (s.get("tone_mode") or "std") != "gentle":
            out.append(("block", "look_gentle", f"câu {line}: ảnh Phật / hiện vật phải tone_mode gentle (đang "
                                                f"{s.get('tone_mode') or 'std'}; không bao giờ đơn sắc/ký ức)"))
    if tone:
        import math
        import hf_tone
        try:
            ref = hf_tone.profile(tone)["ref"]["mean"]
        except (ValueError, OSError, KeyError):
            ref = None
        drift = []
        for line, s in shots if ref else []:
            if not isinstance(s.get("tone"), str):
                continue
            f = M.media_file(s)
            sc = hf_tone.sidecar(f, s["tone"], s.get("tone_mode") or "std", M.tone_source(s)) if f is not None else None
            after = (sc or {}).get("stats_after") or {}
            if not after.get("mean"):
                continue
            dl = after["mean"][0] - ref[0]
            dab = math.hypot(after["mean"][1] - ref[1], after["mean"][2] - ref[2])
            if abs(dl) > RC.LOOK_TONE_DRIFT["L"] or dab > RC.LOOK_TONE_DRIFT["ab"]:
                drift.append(f"{line} (ΔL {dl:+.0f}, Δab {dab:.0f})")
        if drift:
            out.append(("warn", "look_lech_tong", f"{len(drift)} media sau tone vẫn lệch tham chiếu xa: {drift[:10]}"))
    return out


def block_issues(row: dict, sl: dict) -> list[str]:
    return [f"{code}: {msg}" for lvl, code, msg in gates(row, sl) if lvl == "block"]


def report(row: dict, sl: dict) -> list[str]:
    out = gates(row, sl)
    lines = [f"cổng hình (vai/run/dHash/nguồn/giữ cảnh/thẻ chương/prompt): {sum(l == 'block' for l, _, _ in out)} chặn-ở-qa_gate, "
             f"{sum(l == 'warn' for l, _, _ in out)} cảnh báo"]
    for lvl, code, msg in out:
        lines.append(f"  {'!!' if lvl == 'block' else '!'} {code}: {msg}")
    if not out:
        lines.append("  đạt: vai đa dạng, không run, không ảnh lặp kề, thẻ chương có nền, prompt sạch")
    return lines


def load_shotlist_for(row: dict, data_root: Path | None = None) -> dict | None:
    p = (data_root or DATA) / "shotlist" / f"{row.get('id')}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def warnings_for_row(row: dict, data_root: Path | None = None) -> list[tuple[str, str]]:
    """Cho `long_script_lint`: mọi cổng (kể cả mức block) đều là CẢNH BÁO ở lint; không shotlist -> rỗng."""
    sl = load_shotlist_for(row, data_root)
    if not sl:
        return []
    return [(f"shot_{code}", msg) for _, code, msg in gates(row, sl)]
