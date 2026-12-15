"""A/B một chương golden (hoặc chương bất kỳ) giữa cinematic v1 và v3 đầy đủ P1-P9 (#674). KHÔNG render.

  python scripts/cine_ab.py prepare <topic> <chNN> [--data-from <thư mục data/long>] [--html]
  python scripts/cine_ab.py summary <topic> <chNN>

prepare: gọi scripts/v3_sample.py (clone <topic>-v3test / <topic>-v1test, media hardlink, spec chỉ còn chương mẫu), rồi với --html
chạy `build_long.py <t>-{v3,v1}test html --allow-opening` để sinh HTML + data.js của hai bản (chưa render). summary: đếm cảnh
theo loại và các tính năng v3 (depth, letterbox, chartcam, cardfill, desk) trong data.js hai bản, kèm lệnh render nháp để so khung.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from factory.console import utf8_console  # noqa: E402

FEATURE_KEYS = ("depth", "lb", "chartcam", "cardfill")


def load_case(data_js: Path) -> dict:
    return json.loads(data_js.read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))


def summarize(case: dict) -> dict:
    scenes = case.get("scenes") or []
    types: dict = {}
    for s in scenes:
        types[s.get("type")] = types.get(s.get("type"), 0) + 1
    feats = {k: sum(1 for s in scenes if s.get(k) is not None and s.get(k) is not False) for k in FEATURE_KEYS}
    feats["desk"] = types.get("desk", 0)
    return {"scenes": len(scenes), "types": types, "features": feats, "cv3": bool(case.get("cv3"))}


def summary(topic: str, chapter: str) -> int:
    rows = {}
    for suffix in ("v3test", "v1test"):
        path = ROOT / "output" / "long" / f"{topic}-{suffix}" / chapter / "data.js"
        if not path.is_file():
            print(f"thiếu {path.relative_to(ROOT)}: chạy prepare --html trước")
            return 1
        rows[suffix] = summarize(load_case(path))
    for suffix, r in rows.items():
        print(f"{suffix}: {r['scenes']} cảnh · v3={r['cv3']} · " + " · ".join(f"{k}={v}" for k, v in r["features"].items()))
    print("Lệnh render nháp để so khung (chạy khi máy rảnh):")
    for suffix in ("v3test", "v1test"):
        print(f"  python motion/long/build_long.py {topic}-{suffix} render {chapter} --draft")
    print(f"So khung: output/long/{topic}-v3test/{chapter} với output/long/{topic}-v1test/{chapter}")
    return 0


def prepare(topic: str, chapter: str, data_from: Path, run_html: bool) -> int:
    import v3_sample
    try:
        v3_sample.prepare(topic, chapter, data_from)
    except SystemExit as exc:
        print(f"prepare dừng: {exc}")
        if "đã có" not in str(exc):
            return 1
    if run_html:
        for suffix in ("v3test", "v1test"):
            cmd = [sys.executable, str(ROOT / "motion" / "long" / "build_long.py"), f"{topic}-{suffix}", "html", "--allow-opening"]
            print("chạy:", " ".join(cmd[1:]), flush=True)
            if subprocess.run(cmd, cwd=ROOT).returncode:
                return 1
        return summary(topic, chapter)
    return 0


if __name__ == "__main__":
    utf8_console()
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == "prepare":
        src = Path(a[a.index("--data-from") + 1]) if "--data-from" in a else ROOT / "data" / "long"
        raise SystemExit(prepare(a[1], a[2], src, "--html" in a))
    if len(a) >= 3 and a[0] == "summary":
        raise SystemExit(summary(a[1], a[2]))
    raise SystemExit(__doc__)
