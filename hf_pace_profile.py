"""Hồ sơ nhịp hình cho Long (`pace_profile`), opt-in theo plan. Plan không có khoá -> mọi hàm trả mặc định cũ.

`"pace_profile": "listen"` (Long giảng / thế giới quan, docs/research/2026-12-18-bud-render-dot-pha.md H3):
- 0–90 s: nhịp cũ (cổng mở đầu 40 s, cổng nhịp 120 s vẫn chạy y như cũ).
- 90 s – 5 phút: phễu, nhịp cũ nhưng không thêm luật.
- từ phút 5: ảnh hero giữ 20–45 s (bridge cho phép giữ tới 45 s thay vì 22 s), máy chậm theo độ dài giữ;
  KHÔNG lấp chỗ bằng b-roll chung: media plan bỏ b-roll chung ở vùng này để hero giữ qua, và cảnh báo (không lấp)
  khi một hero phải giữ quá 45 s (thiếu ảnh hero).

Mọi hàm thuần, không đọc đĩa.
"""
from __future__ import annotations

PROFILES = ("listen",)
LISTEN_OPEN_S = 90.0
LISTEN_FROM_S = 300.0
LISTEN_HOLD_MIN_S = 20.0
LISTEN_HOLD_MAX_S = 45.0
STOCK_PROVIDERS = ("pexels", "pixabay", "coverr", "unsplash")


def profile(row_or_opts: dict | None) -> str | None:
    """'listen' hoặc None. Giá trị lạ -> ValueError (chặn sớm, không âm thầm rơi về nhịp cũ)."""
    v = (row_or_opts or {}).get("pace_profile")
    if not v:
        return None
    if v not in PROFILES:
        raise ValueError(f"pace_profile {v!r} lạ (có: {', '.join(PROFILES)})")
    return v


def listen_from_local(opts: dict | None) -> float | None:
    """Giây (theo đồng hồ của lần render này, đã trừ seg_off) bắt đầu vùng giữ hero. None khi không bật listen."""
    if profile(opts) != "listen":
        return None
    return max(0.0, LISTEN_FROM_S - float((opts or {}).get("seg_off") or 0.0))


def listen_from_row(row: dict | None) -> float | None:
    """Mốc giây (cả video) cho `media_holds(listen_from=...)` khi tính trên plan (cổng nhịp, visual_mix, media_plan)."""
    return LISTEN_FROM_S if profile(row) == "listen" else None


def hold_cap(t_local: float, listen_from: float | None, default: float) -> float:
    """Trần giây giữ ảnh cho câu bắt đầu ở `t_local`."""
    if listen_from is not None and t_local >= listen_from:
        return LISTEN_HOLD_MAX_S
    return default


def is_filler(spec) -> bool:
    """B-roll chung lấp chỗ (stock/truy vấn, mix_auto). Ảnh AI/tư liệu local, ảnh khoá tay (`lock`), `hero` -> không."""
    if not isinstance(spec, dict) or spec.get("lock") or spec.get("hero"):
        return False
    if spec.get("provider") in STOCK_PROVIDERS or spec.get("mix_auto"):
        return True
    return spec.get("kind") in ("video", "image") and bool(spec.get("query"))


def _is_heading(text: str) -> bool:
    t = str(text).strip()
    return t.startswith("**") and t.endswith("**") and t.count("**") == 2


def listen_prune(row: dict, starts: dict[int, float], ends: dict[int, float] | None = None) -> tuple[list[int], list[str]]:
    """Vùng từ phút 5: bỏ b-roll chung khỏi `row["media"]` (sửa tại chỗ) để hero câu trước giữ qua.
    Trả (câu đã bỏ, cảnh báo). Cảnh báo khi một hero giữ > 45 s, hoặc chương không có hero nào sau phút 5
    (thiếu ảnh hero -> cần thêm ảnh, KHÔNG lấp b-roll). Plan không bật listen -> ([], [])."""
    if profile(row) != "listen":
        return [], []
    script = [str(x) for x in row.get("script") or []]
    media = row.setdefault("media", {})
    visuals = row.get("visuals") or {}
    dropped: list[int] = []
    for k in sorted((k for k in media if str(k).isdigit()), key=int):
        n = int(k)
        if starts.get(n, 0.0) >= LISTEN_FROM_S and is_filler(media[k]):
            del media[k]
            dropped.append(n)
    warns: list[str] = []
    n_lines = len(script)
    if not n_lines:
        return dropped, warns
    end_of = ends or {}

    def t_end(i: int) -> float:
        if i in end_of:
            return end_of[i]
        return starts.get(i + 1, starts.get(i, 0.0))

    owner, own_t0 = None, 0.0
    for i in range(1, n_lines + 1):
        t0 = starts.get(i, 0.0)
        heading = _is_heading(script[i - 1])
        has_media = str(i) in media
        has_vis = str(i) in visuals
        if heading or has_media or has_vis:
            if owner is not None:
                _check(owner, own_t0, t0, warns)
            # sơ đồ đứng qua vài câu (visual_cont) -> không báo câu trần ngay sau nó (-i = đã có thứ giữ màn)
            owner, own_t0 = (i, t0) if has_media else (-i, t0)
            if heading:
                owner = None
            continue
        if owner is None and t0 >= LISTEN_FROM_S:
            warns.append(f"câu {i} ({t0 / 60:.1f}'): không có ảnh hero nào đang giữ -> thêm ảnh hero (listen không lấp b-roll)")
            owner, own_t0 = -i, t0   # gom các câu trần liền nhau thành một cảnh báo
    if owner is not None and owner > 0:
        _check(owner, own_t0, t_end(n_lines), warns)
    return dropped, warns


def _check(owner: int, t0: float, t1: float, warns: list[str]) -> None:
    if owner > 0 and t0 >= LISTEN_FROM_S and t1 - t0 > LISTEN_HOLD_MAX_S:
        warns.append(f"câu {owner} ({t0 / 60:.1f}'): hero phải giữ {t1 - t0:.0f}s > {LISTEN_HOLD_MAX_S:.0f}s "
                     f"-> thiếu ảnh hero, thêm một ảnh (không lấp b-roll)")


def long_hold_ok(row: dict, t0: float, seconds: float) -> bool:
    """Cổng 'cảnh đứng > 25 s' (hf_batch_render.pacing): listen cho phép giữ tới 45 s từ phút 5."""
    return profile(row) == "listen" and t0 >= LISTEN_FROM_S and seconds <= LISTEN_HOLD_MAX_S
