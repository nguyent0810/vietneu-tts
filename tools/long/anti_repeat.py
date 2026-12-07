"""Chống lặp giữa các Long MỚI cùng kênh (PO 07/12/2026). Chỉ đọc plan và sổ cái, không đụng khoá render.

- `is_legacy(row)`: tập đã viết trước 07/12 (id nằm trong `library/long_legacy_ids.json`, hoặc `day` < 2026-12-08)
  thì mọi cổng ở đây bỏ qua, giữ nguyên hành vi cũ.
- `opening_repeat(row, sig, ledger)`: chữ ký cảnh mở (`shotlist.opening_signature`) trùng bài gần cùng kênh trong
  sổ cái hình -> lỗi CHẶN ở `media_plan.py check`. Mở khoá từng plan: `"opening_repeat_ok": "<lý do>"`.
  Chữ ký chỉ gồm một mốc giờ trong ngày (vd `dem`) quá thô nên không chặn, vẫn là cảnh báo của shotlist.
- `khuon_lap(row, data_root)`: câu khuôn lặp gần nguyên văn so với 5 plan gần nhất cùng series -> CẢNH BÁO
  `cau_khuon_lap` trong `long_script_lint.py`.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LONG = ROOT / "output" / "cl_staging" / "long"
LEGACY_FILE = ROOT / "library" / "long_legacy_ids.json"
CUTOFF_DAY = "2026-12-08"   # plan có `day` trước ngày này là tập cũ
RECENT_N = 5                # số plan gần nhất cùng series để so câu
MIN_TIENG = 8               # câu thân bài ngắn hơn thì không xét (câu ngắn trùng nhau là thường)
MIN_TIENG_OPEN = 5
OPEN_N = 5                  # số câu mở đầu đem so
SIM = 0.9
MIN_EPISODES = 2            # câu thân bài phải lặp ở ít nhất chừng này tập gần đây
MAX_REPORT = 8

_WORD = re.compile(r"[^\W_]+", re.UNICODE)
_cache: dict = {}


# ---------------------------------------------------------------- tập cũ

def legacy_ids(path: Path | None = None) -> set[str] | None:
    """Id tập cũ trong file (list, hoặc {"ids": [...]}); không có file / file hỏng -> None."""
    p = path or LEGACY_FILE
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    ids = data.get("ids") if isinstance(data, dict) else data
    return {str(x) for x in ids} if isinstance(ids, list) else None


def is_legacy(row: dict, path: Path | None = None) -> bool:
    ids = legacy_ids(path)
    if ids is not None and str(row.get("id") or "") in ids:
        return True
    day = str(row.get("day") or "")[:10]
    return bool(day) and day < CUTOFF_DAY


# ---------------------------------------------------------------- cảnh mở (chặn)

# Cụm chỉ giờ trong `shotlist._ESTAB` (phần còn lại của _ESTAB là nơi chốn / hành động, đủ riêng để chặn).
_TIME_PHRASES = ("tối nay", "đêm ấy", "sáng hôm", "giữa trưa", "buổi tối", "buổi sáng", "buổi chiều", "buổi trưa")


def time_only(sig: str) -> bool:
    """Mọi phần của chữ ký (tách theo `|`) đều là mốc giờ trong ngày: không đạo cụ, không nơi chốn."""
    from tools.long.shotlist import _TIME_TOKENS, fold
    times = {fold(t) for t in (*_TIME_TOKENS, *_TIME_PHRASES)}
    parts = [p for p in str(sig).split("|") if p]
    return bool(parts) and all(p in times for p in parts)


def opening_repeat(row: dict, sig: str, ledger: dict | None, legacy_path: Path | None = None) -> str | None:
    """Dòng lỗi chặn khi chữ ký cảnh mở trùng bài gần cùng kênh; None nếu ổn, tập cũ, hoặc plan đã ghi lý do."""
    if not sig or not isinstance(ledger, dict) or sig not in set(ledger.get("opening_signatures") or ()):
        return None
    if is_legacy(row, legacy_path) or str(row.get("opening_repeat_ok") or "").strip():
        return None
    if time_only(sig):   # chữ ký chỉ gồm mốc giờ ("dem", "toi|toi nay", "khuya|dem"): quá thô để chặn, shotlist vẫn cảnh báo
        return None
    return (f"MO_DAU_LAP: cảnh mở trùng chữ ký `{sig}` với bài gần cùng kênh ({len(ledger.get('ids') or [])} bài trong sổ) "
            f"-> viết lại câu mở (đổi nơi/giờ/hành động), hoặc ghi \"opening_repeat_ok\": \"<lý do>\" trong plan")


# ---------------------------------------------------------------- câu khuôn (cảnh báo)

def _is_heading(line: str) -> bool:
    s = str(line).strip()
    return s.startswith("**") and s.endswith("**") and s.count("**") == 2


def norm(sent: str) -> tuple[str, ...]:
    return tuple(_WORD.findall(unicodedata.normalize("NFC", str(sent)).replace("**", "").lower()))


def script_sentences(script: list) -> list[tuple[int, str, tuple[str, ...]]]:
    """[(số dòng 1-based, câu, tiếng đã chuẩn hoá)], bỏ tiêu đề chương."""
    from tools.prose_split import split_sentences
    out = []
    for i, line in enumerate(script or [], 1):
        if not str(line).strip() or _is_heading(str(line)):
            continue
        for s in split_sentences(str(line).replace("**", "")):
            toks = norm(s)
            if toks:
                out.append((i, s.strip(), toks))
    return out


def _corpus(d: Path) -> list[dict]:
    """Mọi row có script trong plan_*.json của thư mục; nhớ theo (tên, mtime, cỡ) để lint nhiều lần vẫn nhanh."""
    try:
        files = sorted(d.glob("plan_*.json"))
        stamp = tuple((f.name, f.stat().st_mtime_ns, f.stat().st_size) for f in files)
    except OSError:
        return []
    hit = _cache.get(str(d))
    if hit and hit[0] == stamp:
        return hit[1]
    best: dict[str, tuple[tuple, dict]] = {}   # id -> (hạng, row): plan riêng `plan_<id>.json` thắng plan tuần, rồi tới file mới hơn
    for f, (_, mtime, _) in zip(files, stamp):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for r in (data if isinstance(data, list) else [data]):
            if isinstance(r, dict) and r.get("id") and r.get("script") and r.get("series"):
                pid = str(r["id"])
                rank = (f.name == f"plan_{pid}.json", mtime)
                if pid not in best or rank > best[pid][0]:
                    best[pid] = (rank, {"id": pid, "series": str(r["series"]).lower(), "day": str(r.get("day") or "")[:10],
                                        "script": r["script"]})
    rows = [row for _, row in best.values()]
    _cache.clear()
    _cache[str(d)] = (stamp, rows)
    return rows


def recent_rows(row: dict, d: Path, n: int = RECENT_N) -> list[dict]:
    """n plan cùng series gần nhất theo `day` (không sau ngày của bài đang xét, nếu bài có ngày)."""
    series, pid, day = str(row.get("series") or "").lower(), str(row.get("id") or ""), str(row.get("day") or "")[:10]
    rows = [r for r in _corpus(d) if r["series"] == series and r["id"] != pid and r["day"] and (not day or r["day"] <= day)]
    return sorted(rows, key=lambda r: (r["day"], r["id"]), reverse=True)[:n]


def _grams(toks: tuple[str, ...], k: int = 3) -> set[tuple[str, ...]]:
    return {toks[i:i + k] for i in range(len(toks) - k + 1)} or {toks}


def _similar(a: tuple[str, ...], b: tuple[str, ...]) -> bool:
    if a == b:
        return True
    if min(len(a), len(b)) / max(len(a), len(b)) < SIM / (2 - SIM):   # lệch độ dài quá thì không thể đạt SIM
        return False
    if 2 * sum((Counter(a) & Counter(b)).values()) / (len(a) + len(b)) < SIM:   # chồng tiếng (không xét thứ tự) là trần của ratio
        return False
    return SequenceMatcher(None, a, b, autojunk=False).ratio() >= SIM


def _sents(r: dict) -> list:
    """Câu đã tách của một plan gần đây; nhớ ngay trên row của `_corpus` nên chỉ tách một lần cho mỗi lần đọc thư mục."""
    if "_sents" not in r:
        r["_sents"] = script_sentences(r["script"])
    return r["_sents"]


def khuon_lap(row: dict, data_root: Path | None = None, legacy_path: Path | None = None) -> list[tuple[str, str]]:
    """[(mã, nội dung)] mức CẢNH BÁO; rỗng khi không có series, tập cũ, hoặc không có plan gần đây."""
    if not row.get("series") or not data_root or is_legacy(row, legacy_path):
        return []
    recent = recent_rows(row, Path(data_root))
    if not recent:
        return []
    mine = script_sentences(row.get("script") or [])
    index: dict[tuple[str, ...], list[tuple[str, tuple[str, ...]]]] = {}   # cụm 3 tiếng -> [(id, câu)]
    openings: list[tuple[str, tuple[str, ...]]] = []
    for r in recent:
        sents = _sents(r)
        openings += [(r["id"], t) for _, _, t in sents[:OPEN_N] if len(t) >= MIN_TIENG_OPEN]
        for t in {t for _, _, t in sents if len(t) >= MIN_TIENG}:
            for g in _grams(t):
                index.setdefault(g, []).append((r["id"], t))
    out: list[tuple[str, str]] = []
    seen: set[tuple[str, ...]] = set()
    for k, (line, sent, toks) in enumerate(mine):
        if toks in seen:
            continue
        if k < OPEN_N and len(toks) >= MIN_TIENG_OPEN:
            ids = sorted({pid for pid, t in openings if _similar(toks, t)})
            if ids:
                seen.add(toks)
                out.append(("cau_khuon_lap", f"câu {line} (mở bài): «{sent[:80]}» lặp câu mở của {', '.join(ids)} -> viết câu mở khác"))
                continue
        if len(toks) < MIN_TIENG:
            continue
        cands = {c for g in _grams(toks) for c in index.get(g, ())}
        if len({pid for pid, _ in cands}) < MIN_EPISODES:   # không đủ số tập để thành "khuôn": khỏi so
            continue
        hit: set[str] = set()
        for pid, t in cands:
            if pid not in hit and _similar(toks, t):
                hit.add(pid)
        ids = sorted(hit)
        if len(ids) >= MIN_EPISODES:
            seen.add(toks)
            out.append(("cau_khuon_lap", f"câu {line}: «{sent[:80]}» gần nguyên văn ở {len(ids)} tập gần đây ({', '.join(ids)}) -> diễn đạt lại"))
    if len(out) > MAX_REPORT:
        out = out[:MAX_REPORT] + [("cau_khuon_lap", f"còn {len(out) - MAX_REPORT} câu khuôn lặp khác (so {len(recent)} plan gần nhất)")]
    return out
