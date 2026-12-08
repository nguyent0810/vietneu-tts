"""Tra cứu thư viện SFX chung (YouTube Audio Library) cho cả 6 kênh.

Catalog (JSON, có trong repo) liệt kê id, tag, nhóm, độ dài, độ ồn, sha256. File âm thanh KHÔNG có trong repo
(giấy phép không cho phát tán lại): chúng nằm ở `<thư mục thư viện>/ytal/<id>.wav`, xem README.md.

Thư mục thư viện: biến môi trường SFX_LIB_DIR, nếu không có thì `creator_v2/output/sfx_lib`.

    from sfxlib import lookup            # cần motion/ trong sys.path
    e = lookup.pick(tags=["rain", "mưa"], kind="bed", min_len=20, exclude_recent=used_ids)
    audio = lookup.load_audio(e)         # float32 (n, 2) 48 kHz, hoặc None nếu thiếu file
    audio = lookup.loop_fill(audio, 90.0)   # bed: lặp có crossfade cho đủ 90 s
"""
from __future__ import annotations

import json
import os
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOG = HERE / "catalog_ytal.json"
SR = 48000
GROUPS = {1: "old_city_night", 2: "spy_crime", 3: "war_history", 4: "tech_space", 5: "finance_office", 6: "nature_spiritual", 7: "tension_transition"}

# Loại nền của kênh FS/BUD (hf_ambience.KINDS) -> tag tra cứu, để pipeline của họ chỉ cần đổi nguồn file.
AMBIENCE_KIND_TAGS = {
    "rain": ["rain"], "wind": ["wind"], "forest": ["songbirds", "birds"], "river": ["stream", "water"],
    "temple_bell_far": ["bell"], "market": ["marketplace", "crowd"], "night_insects": ["crickets", "night"],
    "fire": [], "cave": [],
}


def lib_dir() -> Path:
    env = os.environ.get("SFX_LIB_DIR")
    return Path(env) if env else HERE.parents[1] / "output" / "sfx_lib"


def norm(s: str) -> str:
    """Chữ thường, bỏ dấu: so khớp tag không phân biệt dấu."""
    s = unicodedata.normalize("NFD", str(s).lower().replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").strip()


def load_catalog(path: Path | None = None) -> dict:
    return json.loads((path or CATALOG).read_text(encoding="utf-8"))


def file_path(entry: dict, root: Path | None = None) -> Path:
    return (root or lib_dir()) / entry["file"]


def available(entry: dict, root: Path | None = None) -> bool:
    return file_path(entry, root).is_file()


def find(tags=None, group=None, kind=None, min_len: float = 0.0, max_len: float | None = None, exclude_recent=(),
         available_only: bool = True, catalog: dict | None = None, root: Path | None = None) -> list[dict]:
    """Danh sách mục khớp, tốt nhất trước (số tag trùng giảm dần, rồi id để tất định).
    tags: khớp BẤT KỲ tag (en hoặc vi, không phân biệt dấu); group: số 1-7 hoặc tên; kind: "bed" | "hit"."""
    cat = catalog or load_catalog()
    want = {norm(t) for t in (tags or [])}
    gid = {v: k for k, v in GROUPS.items()}.get(group, group) if isinstance(group, str) else group
    skip = set(exclude_recent or ())
    out = []
    for e in cat["items"]:
        if e["id"] in skip or (kind and e["kind"] != kind) or (gid is not None and e["group"] != gid):
            continue
        if e["duration"] < min_len or (max_len is not None and e["duration"] > max_len):
            continue
        have = {norm(t) for t in e["tags_en"] + e["tags_vi"]}
        score = len(want & have)
        if want and not score:
            continue
        if available_only and not available(e, root):
            continue
        out.append((-score, e["id"], e))
    return [e for _, _, e in sorted(out, key=lambda x: (x[0], x[1]))]


def pick(*args, seed: int = 0, **kw) -> dict | None:
    """Một mục: trong nhóm điểm cao nhất, xoay theo seed (cùng seed -> cùng kết quả)."""
    res = find(*args, **kw)
    if not res:
        return None
    want = {norm(t) for t in (kw.get("tags") or [])}
    def score(e): return len(want & {norm(t) for t in e["tags_en"] + e["tags_vi"]})
    top = [e for e in res if score(e) == score(res[0])]
    return top[seed % len(top)]


def load_audio(entry: dict, root: Path | None = None):
    """float32 (n, 2) 48 kHz hoặc None khi thiếu file / lỗi đọc (người gọi quay về tiếng thủ tục)."""
    p = file_path(entry, root)
    if not p.is_file():
        return None
    try:
        import soundfile as sf
        x, sr = sf.read(str(p), dtype="float32", always_2d=True)
    except Exception:
        return None
    if sr != SR:
        return None
    return x if x.shape[1] == 2 else x[:, :1].repeat(2, axis=1)


def loop_fill(audio, seconds: float, xfade: float = 1.5):
    """Lặp bed cho đủ `seconds`, nối bằng crossfade đều công suất `xfade` giây (đuôi trộn vào đầu)."""
    import numpy as np
    n = int(seconds * SR)
    if len(audio) >= n:
        return audio[:n]
    x = min(int(xfade * SR), len(audio) // 3)
    fi = np.sin(np.linspace(0, np.pi / 2, x))[:, None]
    out = audio.copy()
    while len(out) < n:
        head = audio[:x] * fi
        out[len(out) - x:] = out[len(out) - x:] * fi[::-1] + head
        out = np.concatenate([out, audio[x:]])
    return out[:n]


def credit_lines(used_ids, catalog: dict | None = None) -> list[str]:
    """Dòng ghi công cho mô tả video. Rỗng khi không mục nào bắt buộc ghi (YouTube Audio Library SFX: không bắt buộc)."""
    cat = catalog or load_catalog()
    ids = set(used_ids or ())
    return [e.get("credit") or f"{e['title']} ({e['source']})" for e in cat["items"] if e["id"] in ids and e.get("attribution_required")]
