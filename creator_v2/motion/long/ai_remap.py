"""Remap AI slots that were replaced by stock images (Google Flow usage limit), without hand-editing gen_scenes.

When Flow runs out of quota, `scripts/ai_images.py` fills every missing `aiNN` slot with a public image
(`motion/long/ai_fallback.py`): `output/long/<t>/img/stkNN.jpg` + `.json`, and records the mapping in
`data/long/<t>/ai_remap.json` as {"ai05": "stk05", ...}.

This module makes the engine use those images without touching `gen_scenes.py`:

- `apply_loaded(topic, spec, chs, od)`  in memory; called from `build_long.load()` and `describe.main()`.
  A mapping entry is active only when `img/aiNN.jpg` (+ json) is MISSING and `img/stkNN.jpg` (+ json) exists, so a
  real AI image dropped in later wins automatically.
- `bake(topic)`  the same rewrite, saved to `data/long/<t>/spec.json` and `ch*.json` (idempotent). `ai_images.py`
  runs it so every other reader of those files (gates, publish) sees the stock keys too.

The rewrite: `spec.imgs[aiNN]` is replaced by `spec.imgs[stkNN] = <sidecar "file">` (EXT:pexels:<id>, EXT:pixabay:<id>,
File:<Commons title>); every scene field `img` / `bg` equal to `aiNN` becomes `stkNN`; the scene label (`illus`)
becomes MINH HOA CHUNG (generic illustration); a CC BY Commons image also switches the on-screen credit on.
Topics already remapped by hand (stkNN keys in gen_scenes) have no `aiNN` keys left, so they are untouched.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LABEL = "MINH HỌA CHUNG"
SLOT = re.compile(r"^ai(\d+)$")
KEY_FIELDS = ("img", "bg")
FREE_NO_CREDIT = re.compile(r"public domain|^pd|cc0|no restrictions|pexels|pixabay", re.I)


def map_path(topic: str) -> Path:
    return ROOT / "data" / "long" / topic / "ai_remap.json"


def load_map(topic: str) -> dict:
    p = map_path(topic)
    if not p.exists():
        return {}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, str) and SLOT.match(k)} if isinstance(d, dict) else {}


def _has(od: Path, key: str) -> bool:
    jpg, js = od / "img" / f"{key}.jpg", od / "img" / f"{key}.json"
    try:
        return jpg.is_file() and jpg.stat().st_size > 0 and js.is_file()
    except OSError:
        return False


def active(topic: str, od: Path) -> dict:
    """{"ai05": "stk05"} for entries whose AI image is missing and whose stock image exists."""
    return {a: s for a, s in load_map(topic).items() if not _has(od, a) and _has(od, s)}


def _sidecar(od: Path, key: str) -> dict:
    try:
        return json.loads((od / "img" / f"{key}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _rewrite(node, mapping: dict, touched: list) -> None:
    """Replace img/bg keys in a scene tree; mark the owning scene dict in `touched`."""
    if isinstance(node, dict):
        hit = False
        for f in KEY_FIELDS:
            v = node.get(f)
            if isinstance(v, str) and v in mapping:
                node[f] = mapping[v]
                hit = True
        if hit:
            touched.append(node)
        for v in node.values():
            _rewrite(v, mapping, touched)
    elif isinstance(node, list):
        for v in node:
            _rewrite(v, mapping, touched)


def remap_spec(spec: dict, chs, mapping: dict, od: Path) -> bool:
    """Rewrite `spec` and the chapter dicts in `chs` ([(name, dict)]) in place. Returns True when anything changed."""
    if not mapping:
        return False
    changed = False
    imgs = spec.get("imgs")
    if isinstance(imgs, dict):
        for a, s in mapping.items():
            if a in imgs:
                imgs.pop(a)
                imgs[s] = _sidecar(od, s).get("file") or f"EXT:stock:{s}"
                changed = True
    for _, ch in chs:
        for scene in ch.get("scenes") or []:
            touched: list = []
            _rewrite(scene, mapping, touched)
            if not touched:
                continue
            changed = True
            scene["illus"] = LABEL
            for node in touched:
                for f in KEY_FIELDS:
                    k = node.get(f)
                    if isinstance(k, str) and k in mapping.values():
                        lic = str(_sidecar(od, k).get("license", ""))
                        if lic and not FREE_NO_CREDIT.search(lic) and "credit" in scene:
                            scene["credit"] = True
    return changed


def apply_loaded(topic: str, spec: dict, chs, od: Path) -> bool:
    """In-memory remap used by build_long.load() / describe.main()."""
    return remap_spec(spec, chs, active(topic, od), od)


def _indent_of(text: str):
    lines = text.splitlines()
    if len(lines) > 1:
        n = len(lines[1]) - len(lines[1].lstrip(" "))
        return n or None
    return None


def bake(topic: str) -> bool:
    """Save the remap into data/long/<t>/spec.json and ch*.json. Idempotent."""
    sd, od = ROOT / "data" / "long" / topic, ROOT / "output" / "long" / topic
    mapping = active(topic, od)
    sp = sd / "spec.json"
    if not mapping or not sp.exists():
        return False
    spec_text = sp.read_text(encoding="utf-8")
    spec = json.loads(spec_text)
    files = {c: sd / f"{c}.json" for c in spec.get("chapters", []) if (sd / f"{c}.json").exists()}
    texts = {c: p.read_text(encoding="utf-8") for c, p in files.items()}
    chs = [(c, json.loads(t)) for c, t in texts.items()]
    if not remap_spec(spec, chs, mapping, od):
        return False
    sp.write_text(json.dumps(spec, ensure_ascii=False, indent=_indent_of(spec_text)), encoding="utf-8")
    for c, ch in chs:
        files[c].write_text(json.dumps(ch, ensure_ascii=False, indent=_indent_of(texts[c])), encoding="utf-8")
    return True


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console
    utf8_console()
    print("baked" if bake(sys.argv[1]) else "nothing to do")
