"""Chuẩn bị chương mẫu so sánh cinematic v3 với v1 (#674) cho MỘT topic đã có giọng + ảnh. Không ghi gì vào data/output của topic nguồn.

  python scripts/v3_sample.py prepare <topic> <chNN> [--data-from <thư mục data/long của checkout có topic>]

Tạo data/long/<topic>-v3test (spec "cinematic": "v3") và <topic>-v1test (v1, đối chứng), cùng "transitions": "v2" nên chỉ khác cinematic.
Media của chương đó đi vào output/long/<topic>-{v3,v1}test bằng hardlink (không tốn chỗ, không sửa file nguồn): img/, bgm/, các tệp
json/csv gốc, tts/*.json (picks), voice.wav + timing.json của mọi chương, b-roll. Sau đó in lệnh html/render (Lead chạy tay, KHÔNG tự render).
"""
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from factory.console import utf8_console  # noqa: E402

utf8_console()  # console Windows cp1252 không in được tiếng Việt


def link(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def link_tree(src: Path, dst: Path):
    for p in src.rglob("*"):
        if p.is_file():
            link(p, dst / p.relative_to(src))


def trim_to_chapter(spec: dict, dst: Path, chapter: str):
    """Chỉ giữ chương mẫu + ảnh nó dùng: bước html kiểm ảnh thừa toàn topic và trộn tiếng mọi chương (hàng GB, từng làm đầy ổ đĩa)."""
    text = (dst / f"{chapter}.json").read_text(encoding="utf-8")
    spec["chapters"] = [chapter]
    spec["imgs"] = {k: v for k, v in (spec.get("imgs") or {}).items() if json.dumps(k, ensure_ascii=False) in text}
    spec.pop("endcard", None)


def prepare(topic: str, chapter: str, data_from: Path):
    out_src = ROOT / "output" / "long" / topic
    if not (out_src / "img").is_dir() or not (out_src / chapter / "voice.wav").is_file():
        raise SystemExit(f"{topic}: thiếu img/ hoặc {chapter}/voice.wav trong output/long")
    for suffix, mode in (("v3test", "v3"), ("v1test", "v1")):
        name = f"{topic}-{suffix}"
        dst = ROOT / "data" / "long" / name
        if dst.exists():
            raise SystemExit(f"{name} đã có, xoá tay nếu muốn tạo lại")
        shutil.copytree(data_from / topic, dst)
        spec = json.loads((dst / "spec.json").read_text(encoding="utf-8"))
        spec.update(cinematic=mode, transitions="v2")
        trim_to_chapter(spec, dst, chapter)
        if mode == "v3":
            spec["cinematic_chapters"] = [chapter]
        for key in ("approved", "publishAt", "playlist"):
            spec.pop(key, None)
        (dst / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
        od = ROOT / "output" / "long" / name
        link_tree(out_src / "img", od / "img")
        if (out_src / "bgm").is_dir():
            link_tree(out_src / "bgm", od / "bgm")
        for f in out_src.iterdir():
            if f.is_file() and f.suffix in (".json", ".csv", ".txt") and not f.name.startswith("final"):
                link(f, od / f.name)
        for f in (out_src / "tts").glob("*.json") if (out_src / "tts").is_dir() else []:   # picks.json: dấu giọng băm cả bản best-of-N đã chọn
            link(f, od / "tts" / f.name)
        for ch in spec["chapters"]:   # bước html đọc timing mọi chương (kiểm tham số cảnh toàn topic)
            for f in ("voice.wav", "timing.json", "voice.stamp.json"):
                if (out_src / ch / f).is_file():
                    link(out_src / ch / f, od / ch / f)
        if (out_src / "broll").is_dir():   # html probe mọi clip của topic; hardlink nên không tốn chỗ
            link_tree(out_src / "broll", od / "broll")
    print(f"""Đã tạo {topic}-v3test và {topic}-v1test; output/data của {topic} không bị đụng.
Chạy từ creator_v2/ (spec chỉ còn chương mẫu + ảnh nó dùng (html mọi chương làm đầy ổ đĩa). Render nặng, chỉ chạy khi máy rảnh):
  python motion/long/build_long.py {topic}-v3test html --allow-opening
  python motion/long/build_long.py {topic}-v3test render {chapter} --draft
  python motion/long/build_long.py {topic}-v1test html --allow-opening
  python motion/long/build_long.py {topic}-v1test render {chapter} --draft
So khung: output/long/{topic}-v3test/{chapter} với output/long/{topic}-v1test/{chapter}.""")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 3 or a[0] != "prepare":
        raise SystemExit(__doc__)
    src = Path(a[a.index("--data-from") + 1]) if "--data-from" in a else ROOT / "data" / "long"
    prepare(a[1], a[2], src)
