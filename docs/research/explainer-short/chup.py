"""Chụp thử cảnh mẫu của bản nghiên cứu explainer cho Short 6 kênh (27/12/2026), khung dọc 1080x1920. Không nối vào đường dựng nào.

    python docs/research/explainer-short/chup.py fs_kimlau --at 0,3,6,9,12,15
    python docs/research/explainer-short/chup.py bud_lasen --at 0,2,4,6,8 --mp4   (thêm bản mp4 câm)

Mỗi cảnh gồm <tên>.js (cùng khuôn với hyperframes_short/explainer/scenes/*.js) và <tên>.json (lời, để gắn chuyển động vào từ).
Mốc giây là ƯỚC LƯỢNG 0,24 s mỗi tiếng như build.estimate(): đủ để xem bố cục, chưa phải giọng thật.
Dùng nguyên máy chụp của VSD (capture.py); việc làm ở thư mục tạm, chỉ tờ khung nén được chép về khung/.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CAPTURE = ROOT / "hyperframes_short" / "explainer" / "capture.py"


def timing(spec: dict, name: str) -> dict:
    t, lines = 0.0, []
    for text in spec["lines"]:
        ws, a = [], t
        for w in text.split():
            ws.append({"w": w, "t": round(t, 3), "d": .25})
            t += .24 + (.18 if w[-1] in ",.?!:" else 0)
        lines.append({"text": text, "start": round(a, 3), "end": round(t, 3), "words": ws})
        t += .12
    return {"id": name, "scene": name, "fps": 30, "duration": round(t + spec.get("tail", 1.2), 2), "lines": lines,
            "uoc_luong": True, "ngoai": True, **({"kho": "ngang"} if spec.get("ngang", False) else {}), **({"loai": spec["loai"]} if spec.get("loai") else {})}


def sheet(frames: list[Path], out: Path, cols: int, width: int) -> None:
    from PIL import Image
    ims = [Image.open(f).convert("RGB") for f in frames]
    w = width // cols
    h = round(w * ims[0].height / ims[0].width)
    rows = -(-len(ims) // cols)
    big = Image.new("RGB", (cols * w + (cols - 1) * 6, rows * h + (rows - 1) * 6), (16, 14, 12))
    for i, im in enumerate(ims):
        big.paste(im.resize((w, h), Image.LANCZOS), ((i % cols) * (w + 6), (i // cols) * (h + 6)))
    big.save(out, quality=72, optimize=True, progressive=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("--at", default="0,3,6,9,12,15")
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--width", type=int, default=1620)
    ap.add_argument("--keep", type=Path, help="chép khung gốc vào thư mục này để soi kỹ")
    ap.add_argument("--mp4", action="store_true", help="dựng thêm mp4 câm vào --keep (một tiến trình, chạy nhẹ)")
    a = ap.parse_args()
    spec = json.loads((HERE / f"{a.name}.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="ex6_") as tmp:
        job = Path(tmp)
        tm = timing(spec, a.name)
        (job / "timing.json").write_text(json.dumps(tm, ensure_ascii=False), encoding="utf-8")
        shutil.copy(HERE / f"{a.name}.js", job / "scene.js")
        at = ",".join(str(min(float(x), tm["duration"])) for x in a.at.split(","))
        print(f"{a.name}: {tm['duration']} s (ước lượng)")
        subprocess.run([sys.executable, str(CAPTURE), "--job", str(job), "snap", "--at", at], check=True)
        frames = sorted((job / "snap").glob("*.jpg"))
        sheet(frames, HERE / "khung" / f"{a.name}.jpg", a.cols, a.width)
        if a.keep:
            a.keep.mkdir(parents=True, exist_ok=True)
            for f in frames:
                shutil.copy(f, a.keep / f"{a.name}_{f.name}")
            shutil.copy(job / "snap" / "texts.json", a.keep / f"{a.name}_texts.json")
            if a.mp4:
                subprocess.run([sys.executable, str(CAPTURE), "--job", str(job), "render", "--out", str(a.keep / f"{a.name}.mp4"), "--workers", "1"], check=True)
    print("tờ khung:", HERE / "khung" / f"{a.name}.jpg")


if __name__ == "__main__":
    main()
