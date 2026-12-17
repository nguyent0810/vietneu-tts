"""Tải b-roll đã có trong danh mục về thư mục của bài."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def flag_dark(topic: str, dest: Path, vids: list[str], measure=None) -> list[str]:
    """Đo độ sáng clip vừa tải (cùng ngưỡng và cache với clip_sheet); clip gần đen tự thêm vào data/long/<t>/ban.txt
    (bỏ qua id trong spec "dark_ok"). Máy không có ffmpeg: luma_of trả -1, bỏ qua. Trả danh sách id đã cấm."""
    sys.path.insert(0, str(ROOT / "motion" / "long"))
    import clip_sheet
    data = ROOT / "data" / "long" / topic
    try:
        ok = {str(x) for x in json.loads((data / "spec.json").read_text(encoding="utf-8")).get("dark_ok", [])}
    except (OSError, ValueError):
        ok = set()
    ban_p = data / "ban.txt"
    banned = set(re.findall(r"\d+", ban_p.read_text(encoding="utf-8"))) if ban_p.exists() else set()
    bad = []
    for vid in vids:
        if vid in ok or vid in banned or not (dest / f"{vid}.mp4").is_file():
            continue
        y = clip_sheet.luma_of(dest / f"{vid}.mp4", dest.parent, measure)
        if 0 <= y < clip_sheet.DARK_YAVG:
            print(f"  DARK {vid} YAVG={y:.0f} < {clip_sheet.DARK_YAVG:g}: thêm vào ban.txt (chạy lại gen_scenes để chọn clip khác; "
                  f"nếu cố ý tối, ghi id vào spec dark_ok)", flush=True)
            bad.append(vid)
    if bad:
        with ban_p.open("a", encoding="utf-8") as f:
            f.write(("" if not ban_p.exists() or ban_p.stat().st_size == 0 or ban_p.read_text(encoding="utf-8").endswith("\n") else "\n")
                    + "# clip gần đen (tự thêm bởi fetch_broll)\n" + " ".join(bad) + "\n")
    return bad


def main() -> int:
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console
    utf8_console()
    parser = argparse.ArgumentParser()
    parser.add_argument("topic")
    args = parser.parse_args()
    vids, chapter_only = set(), set()
    for path in (ROOT / "data" / "long" / args.topic).glob("ch*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        vids.update(str(scene["vid"]) for scene in data.get("scenes", []) if scene.get("vid"))
        chapter_only.update(str(scene["vid"]) for scene in data.get("scenes", []) if scene.get("vid") and scene.get("type") == "chapter")
    chapter_only -= {str(scene["vid"]) for path in (ROOT / "data" / "long" / args.topic).glob("ch*.json")
                     for scene in json.loads(path.read_text(encoding="utf-8")).get("scenes", [])
                     if scene.get("vid") and scene.get("type") != "chapter"}
    fresh = []     # clip vừa tải trong lần chạy này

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
                    fresh.append(vid)
                except (httpx.HTTPError, OSError):
                    if part.exists():
                        try:
                            part.unlink()
                        except OSError:
                            pass
                    missing.append(vid)
                    continue
            index[vid] = entry
    dark = flag_dark(args.topic, dest, [v for v in fresh if v not in chapter_only])
    index_part = dest / "index.json.part"
    index_part.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(index_part, dest / "index.json")
    print(f"clip {len(vids)} ok {len(index)} tự đặt {len(local)} thiếu {missing}" + (f" tối {dark}" if dark else ""), flush=True)
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
