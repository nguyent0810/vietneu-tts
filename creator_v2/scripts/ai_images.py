"""One chain step for a Long's AI images: Flow -> import -> public-source fallback. Never waits on the Flow limit.

    python scripts/ai_images.py <topic> [--prompts-file F] [flow args...]

1. Runs `python -m webauto flow generate --mode image --prompts-file F --out motion/hf/assets/long/<t>/img/ai
   --wait-limit 0 ...` (extra args are passed through; `--wait-limit` is dropped). Without --prompts-file a
   `output/long/<t>/flow/ai_prompts.txt` ("ai_NN | prompt") is built from `data/long/<t>/ai_prompts.md`.
   Skipped when every slot already has an image. A Flow failure (usage limit = exit 75, failed prompts, crash)
   does NOT fail the chain.
2. Imports whatever exists (`scripts/ai_img_import.py`).
3. Every slot still missing goes through `motion/long/ai_fallback.py` (Commons -> Pexels -> Pixabay -> reuse):
   `img/stkNN.*`, `data/long/<t>/ai_remap.json`, then `ai_remap.bake` rewrites spec/chapters (label MINH HOA CHUNG),
   and `output/long/<t>/ai_fallback_sheet.jpg` is written for Lead review.

Exit 0: every slot is filled (AI or fallback). Exit 2: at least one slot could not be filled at all.
Chain example:  python scripts/ai_images.py <topic> --headless ;  then the render steps.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motion" / "long"))
EXIT_UNFILLED = 2


def slot_keys(topic: str) -> list[str]:
    """Slots the topic needs: spec imgs mapped to EXT:ai plus the slots in ai_prompts.md."""
    keys = set()
    try:
        spec = json.loads((ROOT / "data" / "long" / topic / "spec.json").read_text(encoding="utf-8"))
        keys |= {k for k, v in (spec.get("imgs") or {}).items() if str(v).startswith("EXT:ai")}
    except (OSError, ValueError):
        pass
    import ai_fallback
    keys |= set(ai_fallback.load_slots(topic))
    return sorted(k for k in keys if re.fullmatch(r"ai\d+", k))


def _filled(od: Path, key: str) -> bool:
    return (od / "img" / f"{key}.jpg").is_file() and (od / "img" / f"{key}.json").is_file()


def missing_slots(topic: str) -> list[str]:
    import ai_remap
    od = ROOT / "output" / "long" / topic
    mp = ai_remap.load_map(topic)
    return [k for k in slot_keys(topic) if not _filled(od, k) and not (k in mp and _filled(od, mp[k]))]


def make_prompts_file(topic: str) -> Path | None:
    import ai_fallback
    slots = ai_fallback.load_slots(topic)
    lines = [f"ai_{v['n']:02d} | {v['prompt']}" for _, v in sorted(slots.items()) if v.get("prompt")]
    if not lines:
        return None
    p = ROOT / "output" / "long" / topic / "flow" / "ai_prompts.txt"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def strip_wait_limit(args: list[str]) -> list[str]:
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a == "--wait-limit":
            skip = True
        elif not a.startswith("--wait-limit="):
            out.append(a)
    return out


def run_flow(topic: str, prompts_file: Path, extra: list[str]) -> int:
    out = ROOT / "motion" / "hf" / "assets" / "long" / topic / "img" / "ai"
    out.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "webauto", "flow", "generate", "--mode", "image", "--prompts-file", str(prompts_file),
           "--out", str(out), "--wait-limit", "0", *strip_wait_limit(extra)]
    return subprocess.run(cmd, cwd=ROOT).returncode


def run_import(topic: str) -> int:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "ai_img_import.py"), topic], cwd=ROOT).returncode


def main(argv=None) -> int:
    from factory.console import utf8_console
    utf8_console()
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 1
    topic, rest = argv[0], argv[1:]
    prompts = None
    if "--prompts-file" in rest:
        i = rest.index("--prompts-file")
        prompts = Path(rest[i + 1])
        rest = rest[:i] + rest[i + 2:]
    miss = missing_slots(topic)
    if miss:
        pf = prompts or make_prompts_file(topic)
        if pf:
            rc = run_flow(topic, pf, rest)
            print(f"ai_images: Flow exit {rc}" + (" (usage limit)" if rc == 75 else ""), flush=True)
        else:
            print("ai_images: no prompts file and no ai_prompts.md: skipping Flow", flush=True)
        run_import(topic)
        miss = missing_slots(topic)
    if not miss:
        print("ai_images: all slots filled")
        return 0
    print(f"ai_images: {len(miss)} slot(s) without AI image, using public sources: {', '.join(miss)}", flush=True)
    import ai_fallback
    import ai_remap
    res = ai_fallback.fill(topic, miss, log=lambda m: print(m, flush=True))
    ai_remap.bake(topic)
    sheet = ai_fallback.contact_sheet(topic)
    print(f"ai_images: review sheet {sheet}" if sheet else "ai_images: no sheet")
    bad = [k for k, v in res.items() if not v]
    if bad:
        print(f"!! ai_images: could not fill {', '.join(bad)}", flush=True)
        return EXIT_UNFILLED
    return 0


if __name__ == "__main__":
    sys.exit(main())
