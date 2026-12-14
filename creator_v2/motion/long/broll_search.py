"""Tìm b-roll trên mọi nguồn có khóa (Pexels, Pixabay, Coverr) một lần, ghi chung vào broll/index.json của bài.

    python motion/long/broll_search.py <topic> "candle flame dark" "fog forest" ...
    python motion/long/broll_search.py <topic> --pools          # lấy mọi câu query trong _Q của data/long/<topic>/gen_scenes.py
    thêm --src pexels,pixabay  để chỉ chạy một số nguồn

Ứng viên còn được gộp vào output/long/<topic>/broll_cands.json (fetch_broll ghi đè index.json nên không mất).
Hồ cảnh trong gen_scenes chọn clip theo trường "q", nên clip của cả ba nguồn vào cùng hồ với câu query giống nhau.
Một nguồn lỗi (hết hạn mức, thiếu key, mạng) chỉ in cảnh báo, các nguồn còn lại vẫn chạy. Không in key.
Sau đó: gen_scenes -> scripts/fetch_broll.py -> clip_sheet.py, soát và ghi id hỏng vào ban.txt.
"""
import ast
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

SOURCES = ("pexels", "pixabay", "coverr")


def pool_queries(topic: str) -> list[str]:
    """Các câu query trong `_Q = {...}` của gen_scenes.py (đọc literal, không chạy file)."""
    src = (ROOT / "data" / "long" / topic / "gen_scenes.py").read_text(encoding="utf-8")
    m = re.search(r"^_Q\s*=\s*(\{.*?^\})", src, re.M | re.S)
    if not m:
        raise SystemExit(f"{topic}: gen_scenes.py không có khối _Q = {{...}}")
    qs = ast.literal_eval(m.group(1))
    return list(dict.fromkeys(q for v in qs.values() for q in v))


def merge_cands(topic: str) -> int:
    """Gộp broll/index.json của bài vào broll_cands.json (giữ ứng viên cũ, mục mới ghi đè cùng id)."""
    base = Path(topic) if Path(topic).is_absolute() else ROOT / "output" / "long" / topic
    idx_p = base / "broll" / "index.json"
    if not idx_p.exists():
        return 0
    cands_p = base / "broll_cands.json"
    cands = json.loads(cands_p.read_text(encoding="utf-8")) if cands_p.exists() else {}
    cands.update(json.loads(idx_p.read_text(encoding="utf-8")))
    cands_p.write_text(json.dumps(cands, ensure_ascii=False, indent=0), encoding="utf-8")
    return len(cands)


def run(topic: str, queries: list[str], sources=SOURCES) -> dict:
    import importlib
    done = {}
    for name in sources:
        mod = importlib.import_module(name)
        try:
            mod.search(topic, queries)
            done[name] = "ok"
        except SystemExit as e:          # thiếu key / HTTP lỗi: báo rồi đi tiếp
            done[name] = str(e)
            print(f"!! {name}: {e}")
        except Exception as e:           # noqa: BLE001 - lỗi một nguồn không dừng các nguồn khác
            done[name] = type(e).__name__
            print(f"!! {name}: {type(e).__name__}")
    merge_cands(topic)
    return done


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    args = sys.argv[1:]
    srcs = SOURCES
    if "--src" in args:
        i = args.index("--src")
        srcs = tuple(s for s in args[i + 1].split(",") if s in SOURCES)
        del args[i:i + 2]
    topic, *rest = args
    qs = pool_queries(topic) if rest == ["--pools"] else rest
    print({k: v for k, v in run(topic, qs, srcs).items()})
