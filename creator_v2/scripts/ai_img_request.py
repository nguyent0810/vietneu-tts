"""Nhờ bot tạo ảnh (Grok Bot, routine "CLI Trigger") tạo các ảnh AI trong ai_prompts.md, chờ ảnh về rồi chép vào engine (26/10/2026).

    python scripts/ai_img_request.py <topic> [--wait 900] [--stall 900]

- Đọc `GROKBOT_WEBHOOK_URL` / `GROKBOT_WEBHOOK_KEY`: lấy từ biến môi trường, nếu không có thì đọc registry cấp User (Windows).
  Không in giá trị ra màn hình, không ghi vào repo. Hướng dẫn: `docs/tools/grokbot-webhook.md`.
- POST tới webhook: `data/long/<topic>/ai_prompts.md` -> ảnh lưu vào `motion/hf/assets/long/<topic>/img/ai/`.
- Chờ đủ số ảnh `## ai_NN.png` khai trong prompt, rồi chạy `scripts/ai_img_import.py`.
- Bot mất khoảng 2 phút cho mỗi ảnh. Ảnh về vẫn phải được soát bằng mắt trước khi render.
- Trong lúc chờ, script in tiến độ mỗi khi có file mới và ít nhất mỗi ~60 giây. Hết `--wait` (mã thoát 1) hoặc không có
  file mới trong `--stall` giây (mã thoát 3) thì vẫn chép các file đã về đủ và chạy import; chạy lại chỉ xin phần còn thiếu.
- File trong thư mục chia sẻ chỉ tính là đã về khi kích thước > 0, không đổi qua hai lần dò và (với ảnh) PIL mở được.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXIT_STALL = 3      # bot im lặng quá --stall giây (khác mã 1 của hết --wait)
POLL = 15           # giây giữa hai lần dò thư mục chia sẻ
BEAT = 60           # in tiến độ ít nhất mỗi BEAT giây
PER_FILE = 150      # giây chờ mặc định cho mỗi file (bot ~2 phút/ảnh)
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")


def env(name: str) -> str:
    v = os.environ.get(name)
    if not v and sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                v = winreg.QueryValueEx(k, name)[0]
        except OSError:
            v = None
    if not v:
        raise SystemExit(f"thiếu {name} (xem docs/tools/grokbot-webhook.md)")
    return v


def have(path: Path) -> bool:
    """File đích đã có và không rỗng (file 0 byte coi như chưa có)."""
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def image_ok(path: Path) -> bool:
    """Ảnh dùng được: có byte và PIL verify() qua (file ghi dở, 0 byte hoặc hỏng -> False)."""
    try:
        if path.stat().st_size <= 0:
            return False
        from PIL import Image
        with Image.open(path) as im:
            im.verify()
        return True
    except Exception:
        return False


def file_ok(path: Path) -> bool:
    """File bot giao dùng được: ảnh thì PIL phải mở được, clip thì chỉ cần có byte."""
    if path.suffix.lower() in IMG_EXT:
        return image_ok(path)
    return have(path)


def copy_atomic(src: Path, dest: Path) -> None:
    """Chép qua file tạm rồi os.replace: không bao giờ để lại file đích ghi dở."""
    part = dest.with_name(dest.name + ".part")
    try:
        shutil.copy2(src, part)
        os.replace(part, dest)
    finally:
        if part.exists():
            part.unlink()


def wait_delivery(names: list[str], share_out: Path, wait: float, stall: float,
                  poll: float = POLL, beat: float = BEAT) -> tuple[list[str], str | None]:
    """Chờ bot giao `names` vào share_out. Trả (các file đã về đủ, lý do dừng): None = đủ, "timeout", "stall".

    Một file tính là đã về khi kích thước > 0, không đổi qua hai lần dò liên tiếp và file_ok() qua.
    In tiến độ mỗi khi số file về thay đổi và ít nhất mỗi `beat` giây (29/11/2026: về 2/44 rồi im 50 phút, log trống)."""
    sizes: dict[str, int] = {}
    ready: list[str] = []
    t0 = last_change = last_beat = time.time()
    shown, newest, final = None, "", False
    while True:
        changed = False
        for n in names:
            if n in ready:
                continue
            p = share_out / n
            try:
                size = p.stat().st_size if p.is_file() else -1
            except OSError:
                size = -1
            if size > 0 and sizes.get(n) == size:
                if file_ok(p):
                    ready.append(n)
                    newest, changed = n, True
            elif size != sizes.get(n, -1):
                changed = True          # file mới xuất hiện hoặc đang lớn dần: bot còn sống
            sizes[n] = size
        now = time.time()
        if changed:
            last_change = now
        if len(ready) != shown or now - last_beat >= beat:
            print(f"có {len(ready)}/{len(names)}, mới nhất {newest or '-'}, {now - t0:.0f}s", flush=True)
            shown, last_beat = len(ready), now
        if len(ready) == len(names):
            return ready, None
        why = "timeout" if now - t0 >= wait else "stall" if stall and now - last_change >= stall else None
        fresh = changed and any(sizes[n] > 0 for n in names if n not in ready)   # vừa thấy/đổi cỡ: cần dò lại để xác nhận
        if why:
            if fresh and not final:     # cho đúng một lượt dò nữa để xác nhận kích thước rồi mới bỏ cuộc
                final = True
                time.sleep(2)
                continue
            return ready, why
        time.sleep(2 if fresh else poll)


def main() -> int:
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("topic")
    ap.add_argument("--wait", type=int, default=None,
                    help=f"giây chờ tối đa (mặc định 900, hoặc {PER_FILE} giây x số file còn thiếu nếu lớn hơn)")
    ap.add_argument("--stall", type=int, default=1800,
                    help=f"dừng sớm (mã thoát {EXIT_STALL}) khi không có file mới trong ngần này giây; 0 = tắt")
    ap.add_argument("--no-send", action="store_true", help="chỉ chờ ảnh đã yêu cầu và chép về")
    ap.add_argument("--redo", help="tên ảnh cần tạo lại, cách nhau bằng dấu phẩy")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--images-only", action="store_true")
    mode.add_argument("--videos-only", action="store_true")
    ap.add_argument("--faces", action="store_true",
                    help="vẽ rõ mặt, giữ đúng 'Hồ sơ nhân vật' trong prompt_file: nhân vật giả định (CK 27/10/2026) "
                         "hoặc nhân vật lịch sử phỏng tác theo tư liệu (storytelling-guide §15, 17/11/2026)")
    a = ap.parse_args()
    if a.redo and a.no_send:
        ap.error("--redo không thể dùng cùng --no-send")
    prompts = ROOT / "data" / "long" / a.topic / "ai_prompts.md"
    out = ROOT / "motion" / "hf" / "assets" / "long" / a.topic / "img" / "ai"
    share_root = Path(os.environ.get("GROKBOT_SHARE_DIR") or (Path(os.environ.get("USERPROFILE") or Path.home()) / "Downloads" / "grokbot"))
    share = (share_root / a.topic).resolve()
    share_out = share / "out"
    text = prompts.read_text(encoding="utf-8")
    # Tiêu đề mục có thể có đuôi mô tả: "## ai_01.png — CH00: …" (hoa-than, 06/11).
    images = [] if a.videos_only else re.findall(r"^#+[ \t]+(ai_\d+\.png)\b", text, re.M)
    videos = [] if a.images_only else re.findall(r"^#+[ \t]+(vid_\d+\.mp4)\b", text, re.M)
    if not images and not videos:
        raise SystemExit(f"{prompts}: không có mục ảnh hoặc clip được chọn")
    redo = []
    if a.redo:
        for item in a.redo.split(","):
            name = item.strip()
            if not name.endswith(".png"):
                name += ".png"
            if name not in images:
                ap.error(f"ảnh --redo không có trong prompt đã chọn: {name}")
            if name not in redo:
                redo.append(name)
    video_out = ROOT / "output" / "long" / a.topic / "broll"
    share_out.mkdir(parents=True, exist_ok=True)
    shared_prompts = share / "ai_prompts.md"
    shutil.copy2(prompts, shared_prompts)
    if images:
        out.mkdir(parents=True, exist_ok=True)

    if redo:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        for directory in (out, share_out):
            backup = directory / "_old" / stamp
            # Preserve previous backups if invoked twice in one second.
            suffix = 1
            while backup.exists():
                backup = directory / "_old" / f"{stamp}-{suffix}"
                suffix += 1
            for name in redo:
                source = directory / name
                if source.is_file():
                    backup.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(source), str(backup / name))

    def local_name(name):
        """vid_NN.mp4 -> 9000NN.mp4: build_long chỉ nhận id b-roll toàn chữ số (regex broll/(\\d+)...)."""
        if name.startswith("vid_"):
            num = int(re.search(r"\d+", name).group())   # Python 3.11: f-string không chứa được dấu \
            return f"{900000 + num}.mp4"
        return name

    def missing(names, dest):
        # File 0 byte hoặc ảnh hỏng (ở đích hay ở thư mục chia sẻ) coi như chưa có: xin bot tạo lại.
        return [n for n in names if not have(dest / local_name(n)) and not file_ok(share_out / n)]

    requests = [
        ("generate_images", missing(images, out),
         "Mỗi ảnh 16:9 cỡ 1920x1080, phong cách tranh minh hoạ, không chữ, không số, không logo, "
         + ("vẽ rõ mặt nhân vật, mọi ảnh giữ cùng một gương mặt theo 'Hồ sơ nhân vật' trong file (nếu có ảnh tham chiếu ghi trong file thì bám sát nét mặt đó), phong cách tranh, không giống ảnh chụp. "
            if a.faces else "không thấy rõ mặt người (người chỉ vẽ nghiêng quay đi hoặc từ phía sau). ")),
        ("generate_videos", missing(videos, video_out), "Tạo clip theo mô tả trong prompt_file. "),
    ]
    if not a.no_send:
        for task, names, instruction in requests:
            if not names:
                continue
            body = json.dumps({
                "task": task, "prompt_file": str(shared_prompts), "output_dir": str(share_out),
                "instructions": f"Đọc prompt_file, tạo đúng các file còn thiếu: {', '.join(names)}. "
                                + instruction + "Lưu đúng tên file vào output_dir.",
            }, ensure_ascii=False).encode("utf-8")
            key = env("GROKBOT_WEBHOOK_KEY")
            req = urllib.request.Request(env("GROKBOT_WEBHOOK_URL"), data=body, method="POST", headers={
                "Content-Type": "application/json; charset=utf-8", "Authorization": f"Bearer {key}", "X-Webhook-Secret": key})
            try:
                with urllib.request.urlopen(req, timeout=30) as response:
                    print(f"đã gửi bot: HTTP {response.status}, {len(names)} file ({task})", flush=True)
            except urllib.error.HTTPError as e:
                # Chỉ in mã và lý do của máy chủ; không in URL, header hay khoá.
                hint = " — khoá webhook sai hoặc hết hạn (GROKBOT_WEBHOOK_KEY)" if e.code in (401, 403) else ""
                print(f"không gửi được webhook: HTTP {e.code} {e.reason}{hint}", file=sys.stderr, flush=True)
                return 1
            except Exception as e:
                # URLError/timeout/DNS: chỉ in tên lớp lỗi (chuỗi lỗi có thể chứa địa chỉ máy chủ).
                reason = getattr(e, "reason", None)
                kind = type(reason).__name__ if isinstance(reason, BaseException) else type(e).__name__
                print(f"không gửi được webhook ({kind}); kiểm tra cấu hình và kết nối", file=sys.stderr, flush=True)
                return 1
    need_img = [n for n in images if not have(out / n)]
    need_vid = [n for n in videos if not have(video_out / local_name(n))]
    need = need_img + need_vid
    ready, why, wait = [], None, a.wait
    if need:
        if wait is None:
            wait = max(900, PER_FILE * len(need))
        ready, why = wait_delivery(need, share_out, wait, a.stall)
    rc = 0
    if why:
        left = [n for n in need if n not in ready]
        if why == "stall":
            print(f"bot im lặng: không có file mới trong {a.stall}s, dừng sớm; còn thiếu {len(left)}: {left}", flush=True)
            rc = EXIT_STALL
        else:
            print(f"hết {wait}s, còn thiếu {len(left)}: {left}", flush=True)
            rc = 1
        print(f"đã về {len(ready)}/{len(need)}: vẫn chép và import phần đã có; chạy lại lệnh để xin phần còn thiếu", flush=True)
    # Hết giờ hay bot im vẫn chép mọi file đã về đủ, để lần chạy sau chỉ xin phần còn thiếu.
    for name in need_img:
        if name in ready:
            copy_atomic(share_out / name, out / name)
    if any(n in ready for n in need_vid):
        from webauto.videofix import strip_video
        video_out.mkdir(parents=True, exist_ok=True)
        for name in need_vid:
            if name not in ready:
                continue
            dest = video_out / local_name(name)
            with tempfile.TemporaryDirectory(dir=video_out) as tmp:
                staged = Path(tmp) / dest.name
                shutil.copy2(share_out / name, staged)
                strip_video(staged, "crop")
                metadata = {"ai_generated": True, "credit": False, "source_name": name}
                (video_out / (dest.stem + ".json")).write_text(
                    json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                staged.replace(dest)
    if images and (not why or any(have(out / n) for n in images)):
        imported = subprocess.run([sys.executable, str(ROOT / "scripts" / "ai_img_import.py"), a.topic]).returncode
        return rc or imported
    return rc


if __name__ == "__main__":
    sys.exit(main())
