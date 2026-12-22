"""Tờ soát clip Pexels và dấu xác nhận QA của một video dài.

    python motion/long/clip_sheet.py <topic>        # -> qa_clips.jpg
    python motion/long/clip_sheet.py <topic> --ok   # sau khi đã xem tờ
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from factory.console import utf8_console
import sheet_stamp  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DARK_YAVG = 20.0   # YAVG trung bình (0-255) dưới mức này = clip gần đen; lượt QA kỹ thuật sau final (qa_tech.py, blackdetect) BÁO từ ~20, không chặn
PAGE_ROWS = 60   # 60 hàng x 360 px = 21.600 px, dưới trần JPEG 65.500 px


def clip_uses(data: Path) -> list[dict]:
    """Danh sách tối thiểu quyết định nội dung tờ clip, theo thứ tự ổn định."""
    uses = []
    for f in sorted(data.glob("ch[0-9][0-9].json")):
        scenes = json.loads(f.read_text(encoding="utf-8")).get("scenes", [])
        for scene in scenes:
            if scene.get("vid") is not None:
                uses.append({"id": str(scene["vid"]), "ms": float(scene.get("ms", 0))})
    return sorted(uses, key=lambda x: (x["id"], x["ms"]))


def uses_hash(uses: list[dict]) -> str:
    raw = json.dumps(uses, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def assets_hash(data: Path, out: Path, uses: list[dict]) -> str:
    """Băm BYTE của từng broll/<id>.mp4 đang dùng: clip tải lại/sinh lại dưới cùng id làm dấu hết hiệu lực."""
    items = [[vid, sheet_stamp.file_sha(out / "broll" / f"{vid}.mp4")] for vid in sorted({u["id"] for u in uses})]
    return sheet_stamp.items_hash(items)


_WARNED = []


def clip_luma(src: Path) -> float:
    """Độ sáng trung bình (0-255) của clip: lấy 3 khung ở 15/50/85% thời lượng.
    -1 nếu không đọc được hoặc máy không có ffmpeg/ffprobe (cảnh báo một lần, không làm sập)."""
    try:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                                   capture_output=True, text=True).stdout.strip() or 0)
        vals = []
        for frac in (0.15, 0.5, 0.85):
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{dur * frac:.2f}", "-i", str(src), "-frames:v", "1",
                                  "-vf", "scale=64:-1,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
            if raw:
                vals.append(sum(raw) / len(raw))
    except (OSError, ValueError) as e:
        if not _WARNED:
            _WARNED.append(1)
            print(f"  ! bỏ qua đo độ sáng clip: không chạy được ffmpeg/ffprobe ({e.__class__.__name__})", flush=True)
        return -1.0
    return sum(vals) / len(vals) if vals else -1.0


def luma_of(src: Path, out: Path, measure=None) -> float:
    """Độ sáng có cache theo (kích thước, mtime) trong output/<topic>/broll_luma.json."""
    cache_p = out / "broll_luma.json"
    try:
        cache = json.loads(cache_p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    st = src.stat()
    key = f"{st.st_size}:{int(st.st_mtime)}"
    hit = cache.get(src.name)
    if hit and hit.get("k") == key:
        return float(hit["y"])
    y = (measure or clip_luma)(src)
    if y < 0:
        return y      # không đo được: không ghi cache để lần sau đo lại
    cache[src.name] = {"k": key, "y": round(y, 1)}
    try:
        cache_p.write_text(json.dumps(cache), encoding="utf-8")
    except OSError:
        pass
    return y


def dark_clips(data: Path, out: Path, threshold: float = DARK_YAVG, measure=None) -> list[str]:
    """Các cảnh dùng clip gần đen. Bỏ qua cảnh type=chapter (thẻ chương nền tối có chủ ý) và id trong
    spec.json "dark_ok": [ids] (đã duyệt tay). Trả danh sách dòng mô tả 'chNN cảnh K: clip ID YAVG=..'."""
    try:
        ok = {str(x) for x in json.loads((data / "spec.json").read_text(encoding="utf-8")).get("dark_ok", [])}
    except (OSError, ValueError):
        ok = set()
    bad = []
    for f in sorted(data.glob("ch[0-9][0-9].json")):
        for k, scene in enumerate(json.loads(f.read_text(encoding="utf-8")).get("scenes", [])):
            vid = scene.get("vid")
            if vid is None or scene.get("type") == "chapter" or str(vid) in ok:
                continue
            src = out / "broll" / f"{vid}.mp4"
            if not src.exists():
                continue
            y = luma_of(src, out, measure)
            if 0 <= y < threshold:
                bad.append(f"{f.stem} cảnh {k}: clip {vid} YAVG={y:.0f} < {threshold:g}")
    return bad


def ok_path(out: Path) -> Path:
    return out / "qa_clips.ok"


def record_path(out: Path) -> Path:
    return out / "qa_clips.sheet.json"


def mark_ok(topic: str, data: Path | None = None, out: Path | None = None) -> Path:
    data = data or ROOT / "data" / "long" / topic
    out = out or ROOT / "output" / "long" / topic
    if not clip_uses(data):
        raise SystemExit(f"{topic}: không có clip nào, không cần qa_clips.ok")
    sheet = out / "qa_clips.jpg"
    if not sheet.exists():
        raise SystemExit(f"thiếu {sheet} -- chạy python motion/long/clip_sheet.py {topic}, xem tờ rồi mới thêm --ok")
    uses = clip_uses(data)
    dark = dark_clips(data, out)
    if dark:
        raise SystemExit(f"{topic}: clip gần đen (lượt QA kỹ thuật sau final sẽ báo đoạn đen, không chặn), thay clip hoặc ghi spec dark_ok:\n  " + "\n  ".join(dark))
    used, assets = uses_hash(uses), assets_hash(data, out, uses)
    bad, warn = sheet_stamp.record_problem(record_path(out), used, assets, f"python motion/long/clip_sheet.py {topic}")
    if bad:      # --ok không được biến một tờ cũ thành dấu cho cảnh/file chưa ai xem
        raise SystemExit(f"{topic}: chưa ghi dấu: {bad}")
    if warn:
        print(f"  ! WARNING {warn}", flush=True)
    path = ok_path(out)
    sheet_stamp.write_stamp(path, used, assets)
    print(f"{path}  (đã ghi dấu sau khi soát)")
    return path


def render_sheet(topic: str, data: Path | None = None, out: Path | None = None) -> Path:
    data = data or ROOT / "data" / "long" / topic
    out = out or ROOT / "output" / "long" / topic
    uses = clip_uses(data)
    if not uses:
        raise SystemExit(f"{topic}: không có clip nào trong ch*.json")
    by_video: dict[str, list[float]] = {}
    for item in uses:
        by_video.setdefault(item["id"], []).append(item["ms"])
    tmp = out / "qa_clips"
    tmp.mkdir(parents=True, exist_ok=True)
    rows = []
    for vid, starts in by_video.items():
        src = out / "broll" / f"{vid}.mp4"
        if not src.exists():
            raise SystemExit(f"thiếu {src} -- chạy pexels.py get {topic} {vid}")
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                                   capture_output=True, text=True).stdout or 0)
        ms = min(starts)
        cells = []
        for k, t in enumerate((ms + 0.5, (ms + dur) / 2, max(ms, dur - 1))):
            p = tmp / f"{vid}_{k}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(src), "-vf", "scale=640:360,setsar=1",
                            "-frames:v", "1", str(p)], check=True)
            cells.append(p)
        row = tmp / f"{vid}_row.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", *sum((["-i", str(c)] for c in cells), []), "-filter_complex", "hstack=3", str(row)], check=True)
        rows.append(row)
        print(f"{vid}: {dur:.1f}s  dùng ở {', '.join(f'{m:g}s' for m in starts)}")
    # JPEG tối đa 65.500 px mỗi chiều (hàng 360 px -> ~181 hàng). Long nhiều clip chia trang PAGE_ROWS hàng:
    # qa_clips.jpg, qa_clips_p2.jpg, ... (trang cũ dư từ lần trước bị xoá).
    for old in out.glob("qa_clips_p*.jpg"):
        old.unlink()
    sheets = []
    for n, i in enumerate(range(0, len(rows), PAGE_ROWS), 1):
        page = rows[i:i + PAGE_ROWS]
        sheet = out / ("qa_clips.jpg" if n == 1 else f"qa_clips_p{n}.jpg")
        args = sum((["-i", str(r)] for r in page), [])
        subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", f"vstack={len(page)}" if len(page) > 1 else "null", str(sheet)], check=True)
        sheets.append(sheet)
    for line in dark_clips(data, out):
        print(f"  ! CLIP TỐI {line}", flush=True)
    sheet_stamp.write_record(record_path(out), uses_hash(uses), assets_hash(data, out, uses), sheets)
    print(f"{', '.join(s.name for s in sheets)}  ({len(rows)} clip, thứ tự như trên) -- soát logo / mã cổ phiếu / tên công ty / chữ đọc được")
    return sheets[0]


def main(argv=None):
    utf8_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("topic")
    parser.add_argument("--ok", action="store_true", help="ghi dấu sau khi đã xem tờ soát")
    args = parser.parse_args(argv)
    if args.ok:
        mark_ok(args.topic)
    else:
        render_sheet(args.topic)


if __name__ == "__main__":
    main()
