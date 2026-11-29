"""Tạo ảnh Long qua muse-cli (Muse agent), từng ảnh một, lưu 1920×1080 vào research/ai_media/<key>/.

Port từ grokbot/d25_muse.py (ngoài git, 28/11). Danh sách việc do `tools/long/media_plan.py todo <id>` ghi:
mỗi dòng `<key>/ai_NN | prompt EN`. Ảnh đã có thì bỏ qua; ảnh trùng hệt ảnh đã có trong cùng thư mục thì không lưu.

    MUSE_THREAD_FILE=thread2.txt .venv/bin/python tools/long/muse_images.py output/cl_staging/grokbot/grok_fill/todo_fs_d25_c27thin.txt

MUSE_THREAD_FILE: đường dẫn tuyệt đối, hoặc tên file trong output/cl_staging/grokbot/muse_fill/ (mặc định thread.txt).
Mỗi luồng Muse một file thread riêng; hai tiến trình không dùng chung một thread.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MEDIA = ROOT / "output/cl_staging/long/research/ai_media"
TMP = ROOT / "output/cl_staging/grokbot/muse_fill"
SUFFIX = (" Photorealistic, natural light, Vietnamese people only. No text, letters, digits, captions, "
          "subtitles, letterbox bars, dark bands, watermark, extra limbs or distorted hands.")
WAIT_S = 300
EXTS = ("png", "jpg", "jpeg", "webp")


def parse_todo(lines: list[str]) -> list[tuple[str, str, str]]:
    """-> [(key, ai_NN, prompt)]; bỏ dòng sai khuôn."""
    out = []
    for line in lines:
        if "|" not in line:
            continue
        name, prompt = (x.strip() for x in line.split("|", 1))
        # key là MỘT thư mục con của ai_media (không "/", không ".."): todo sai không được ghi ra ngoài.
        m = re.fullmatch(r"([A-Za-z0-9_][A-Za-z0-9_.-]*)/(ai_\w+)", name)
        if m and ".." in m.group(1):
            m = None
        if m and prompt:
            out.append((m.group(1), m.group(2), prompt))
    return out


def to_16x9(im):
    from PIL import Image
    im = im.convert("RGB")
    w, h = im.size
    th = int(w * 9 / 16)
    if h > th:
        t = (h - th) // 2
        im = im.crop((0, t, w, t + th))
    elif h < th:
        tw = int(h * 16 / 9)
        left = (w - tw) // 2
        im = im.crop((left, 0, left + tw, h))
    return im.resize((1920, 1080), Image.Resampling.LANCZOS)


class DupIndex:
    """md5 điểm ảnh theo TỪNG thư mục (bản cũ nhớ một thư mục duy nhất -> todo nhiều bài thì so sai chỗ)."""

    def __init__(self):
        self._by_dir: dict[Path, set[str]] = {}

    def _load(self, d: Path) -> set[str]:
        if d not in self._by_dir:
            from PIL import Image
            self._by_dir[d] = {hashlib.md5(Image.open(f).convert("RGB").tobytes()).hexdigest()
                               for f in d.glob("ai_*.png")} if d.exists() else set()
        return self._by_dir[d]

    def seen(self, d: Path, digest: str) -> bool:
        return digest in self._load(d)

    def add(self, d: Path, digest: str) -> None:
        self._load(d).add(digest)


def thread_id() -> str:
    raw = os.environ.get("MUSE_THREAD_FILE", "thread.txt")
    p = Path(raw) if os.path.isabs(raw) else TMP / raw
    return p.read_text(encoding="utf-8").strip()


def cli(*a, timeout=120) -> str:
    return subprocess.run(["muse-cli", *a], capture_output=True, text=True, errors="ignore", timeout=timeout).stdout


def last_seq(thread: str) -> int | None:
    # Lỗi đọc danh sách thì thử lại; trả 0 sẽ coi ảnh cũ là ảnh mới -> tải trùng (28/11).
    for _ in range(5):
        try:
            return max((f["seq"] for f in json.loads(cli("files", "--thread", thread, "--limit", "5"))), default=0)
        except Exception:
            time.sleep(10)
    return None


# 29/11: cùng một luồng chat, Muse hay gửi lại NGUYÊN ảnh vừa vẽ cho prompt sau (91/207 "TRÙNG").
# Mở luồng mới mỗi ROTATE_EVERY ảnh và ngay khi gặp ảnh trùng (thử lại đúng 1 lần trên luồng mới).
ROTATE_EVERY = int(os.environ.get("MUSE_ROTATE_EVERY", "8"))


def new_thread(tag: str) -> str | None:
    try:
        return json.loads(cli("session-start", "--title", f"muse-img {tag}"))["session_id"]
    except Exception:
        return None


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("todo")
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args(argv)
    items = parse_todo(Path(a.todo).read_text(encoding="utf-8").splitlines())
    limit = a.limit if a.limit is not None else len(items)
    thread = thread_id()
    (TMP / "_saved").mkdir(parents=True, exist_ok=True)
    dups, used_seq, done, fails = DupIndex(), set(), 0, 0
    from PIL import Image
    queue = [(k, n, p, 0) for k, n, p in items]
    on_thread = 0
    while queue:
        key, name, prompt, retry = queue.pop(0)
        if done >= limit:
            break
        out = MEDIA / key / f"{name}.png"
        if out.exists():
            continue
        d = TMP / f"{key.replace('/', '_')}_{name}"
        have = [f for e in EXTS for f in d.glob(f"*.{e}")] if d.exists() else []
        t0 = time.time()
        if not have:
            before = last_seq(thread)
            if before is None:
                print(f"{time.strftime('%H:%M')} {key}/{name} không đọc được danh sách file -- bỏ qua", flush=True)
                fails += 1
                continue
            cli("send", "--thread", thread, "--wait", "30",
                "Generate exactly ONE photorealistic 16:9 landscape image, nothing else: " + prompt + SUFFIX)
            got = None
            while time.time() - t0 < WAIT_S and not got:
                time.sleep(20)
                try:
                    files = json.loads(cli("files", "--thread", thread, "--limit", "10"))  # ảnh có thể bị chữ đẩy xuống
                except Exception:
                    continue
                new = [f for f in files if f["seq"] > before and f.get("kind") == "image" and f["seq"] not in used_seq]
                got = max(new, key=lambda f: f["seq"]) if new else None
            if not got:
                print(f"{time.strftime('%H:%M')} {key}/{name} HẾT HẠN {WAIT_S}s", flush=True)
                fails += 1
                continue
            used_seq.add(got["seq"])
            d.mkdir(parents=True, exist_ok=True)
            cli("download", got.get("message_id") or str(got["seq"]), "--thread", thread, "-o", str(d))
        files = sorted(f for e in EXTS for f in d.glob(f"*.{e}"))
        if not files:
            print(f"{time.strftime('%H:%M')} {key}/{name} tải lỗi", flush=True)
            fails += 1
            continue
        im = to_16x9(Image.open(files[-1]))
        digest = hashlib.md5(im.tobytes()).hexdigest()
        if dups.seen(out.parent, digest) and retry == 0 and (fresh := new_thread(f"{key}/{name}")):
            print(f"{time.strftime('%H:%M')} {key}/{name} TRÙNG -> mở luồng mới, thử lại", flush=True)
            shutil.move(str(d), str(TMP / f"_trung_{d.name}_{int(time.time())}"))
            thread, on_thread, used_seq = fresh, 0, set()
            queue.insert(0, (key, name, prompt, 1))
            continue
        if dups.seen(out.parent, digest):
            print(f"{time.strftime('%H:%M')} {key}/{name} TRÙNG ảnh đã có -- bỏ, lượt sau tạo lại", flush=True)
            shutil.move(str(d), str(TMP / f"_trung_{d.name}_{int(time.time())}"))
            fails += 1
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        im.save(out)
        dups.add(out.parent, digest)
        # Dọn thư mục tải tạm: để lại thì lần tạo lại cùng tên (ảnh đã chuyển vào Thùng rác) dùng luôn file cũ
        # mà không gửi prompt mới -- "OK 0s" với ảnh cũ (29/11: 18 ảnh cold open C27 dính).
        shutil.move(str(d), str(TMP / "_saved" / f"{d.name}_{int(time.time())}")) if d.exists() else None
        done += 1
        print(f"{time.strftime('%H:%M')} {key}/{name} OK {time.time() - t0:.0f}s", flush=True)
        on_thread += 1
        if ROTATE_EVERY and on_thread >= ROTATE_EVERY and (fresh := new_thread(f"{key}/{name}+")):
            thread, on_thread, used_seq = fresh, 0, set()
    print(f"MUSE_DONE ok={done} lỗi={fails}", flush=True)
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
