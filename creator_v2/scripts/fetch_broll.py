"""Tải b-roll đã có trong danh mục về thư mục của bài."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    import sys
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console
    utf8_console()
    parser = argparse.ArgumentParser()
    parser.add_argument("topic")
    args = parser.parse_args()
    vids = set()
    for path in (ROOT / "data" / "long" / args.topic).glob("ch*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        vids.update(str(scene["vid"]) for scene in data.get("scenes", []) if scene.get("vid"))

    catalog = {}
    # Danh mục = broll/index.json (clip đã tải) + broll_cands.json (ứng viên tìm kiếm, gen_scenes cũng chọn từ đây).
    # Bài đang làm đọc trước (setdefault giữ bản đầu), rồi tới các bài khác.
    long_dir = ROOT / "output" / "long"
    cat_files = [long_dir / args.topic / "broll" / "index.json", long_dir / args.topic / "broll_cands.json"]
    others = sorted(p for pat in ("*/broll/index.json", "*/broll_cands.json") for p in long_dir.glob(pat))
    for path in cat_files + [p for p in others if p not in cat_files]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            for key, value in data.items():
                catalog.setdefault(str(key), value)

    dest = ROOT / "output" / "long" / args.topic / "broll"
    dest.mkdir(parents=True, exist_ok=True)
    index, missing, local = {}, [], []
    with httpx.Client(follow_redirects=True, timeout=120, headers={"User-Agent": "Mozilla/5.0"}) as client:
        for vid in sorted(vids):
            entry = catalog.get(vid)
            if not isinstance(entry, dict):
                # Clip tự đặt vào broll/ (Flow mở đầu, wire 99060101): không có trong danh mục Pexels,
                # không ghi vào index.json (describe ghi công Pexels theo index), nhưng không phải là thiếu.
                own = dest / f"{vid}.mp4"
                if own.is_file() and own.stat().st_size > 10 * 1024:
                    local.append(vid)
                else:
                    missing.append(vid)
                continue
            files = [f for f in entry.get("files", [])
                     if f.get("w") and f.get("h") and f.get("link")
                     and f["h"] <= f["w"] <= 1920]
            if not files:
                missing.append(vid)
                continue
            target = dest / f"{vid}.mp4"
            if not target.is_file() or target.stat().st_size <= 10 * 1024:
                # Ghi vào .part rồi os.replace: tiến trình bị giết giữa lúc ghi không để lại clip cụt
                # mà lần chạy sau tưởng là đã tải xong (chỉ kiểm > 10 KB).
                part = dest / f"{vid}.mp4.part"
                try:
                    response = client.get(max(files, key=lambda f: f["w"])["link"])
                    response.raise_for_status()
                    part.write_bytes(response.content)
                    if part.stat().st_size <= 10 * 1024:
                        part.unlink()
                        missing.append(vid)
                        continue
                    os.replace(part, target)
                except (httpx.HTTPError, OSError):
                    if part.exists():
                        try:
                            part.unlink()
                        except OSError:
                            pass
                    missing.append(vid)
                    continue
            index[vid] = entry
    index_part = dest / "index.json.part"
    index_part.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(index_part, dest / "index.json")
    print(f"clip {len(vids)} ok {len(index)} tự đặt {len(local)} thiếu {missing}", flush=True)
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
