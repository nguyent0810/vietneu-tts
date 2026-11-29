"""Tạo ảnh AI cho Long trực tiếp qua `muse-cli` (agent muse.ai của chủ kênh), không qua webhook bot (#539).

    python scripts/muse_img_request.py <topic> [--only ai_03,ai_07] [--wait 1200] [--faces]

- Đọc `data/long/<topic>/ai_prompts.md` (mục `## ai_NN.png …` như ai_img_request.py), mỗi ảnh còn thiếu gửi MỘT tin
  vào một side chat riêng của topic (thread id lưu ở `output/long/<topic>/muse_thread.txt`), chờ agent trả ảnh,
  tải về `motion/hf/assets/long/<topic>/img/ai/ai_NN.png`, cuối cùng chạy `scripts/ai_img_import.py` như đường cũ.
- Muse trả ảnh sau ~30 s (đo 27/11/2026); script dò `muse-cli files` thay vì `send --wait` (không nhận ra ảnh).
- Hết giờ chờ thì ghi MỐC vào `muse_pending.json` (thread + các seq ảnh đã có trước khi gửi). Lần chạy sau chỉ nhận ảnh
  có seq mới hơn mốc trong đúng thread ấy; không có thì gửi lại prompt. Sau một lần hết giờ/lỗi, ảnh kế tiếp đi luồng
  chat mới để ảnh về muộn không bị gán nhầm tên (29/11/2026).
- Ảnh tải về trùng sha256 với ảnh đã có trong img/ai bị từ chối: mở luồng mới, thử lại đúng một lần. Luồng chat cũng
  được đổi mỗi `MUSE_ROTATE_EVERY` ảnh (mặc định 8; 0 = tắt), như tools/long/muse_images.py (#575).
- muse-cli hết phiên đăng nhập (401/cookie): dừng cả lượt ngay, in một dòng, thoát mã 4. Lỗi gửi/tải của từng ảnh chỉ
  tính ảnh đó là hỏng; import vẫn chạy cho các ảnh đã lấy được.
- Không in thông tin tài khoản; muse-cli tự giữ phiên đăng nhập.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUSE = shutil.which("muse-cli") or "muse-cli"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")
RULE = ("Create exactly ONE image, 16:9 landscape, 1920x1080. No text, no letters, no numbers, no logos, "
        "no watermark, no signature. Reply with only the image.")
EXIT_AUTH = 4       # muse-cli hết phiên đăng nhập: dừng cả lượt (khác mã 1 = thiếu vài ảnh)
AUTH_MSG = "!! muse-cli hết phiên đăng nhập (401): đăng nhập lại muse-cli rồi chạy lại lệnh này"
AUTH_RE = re.compile(r"\b401\b|unauthori[sz]ed|unauthenticated|cookie|not logged in|log ?in required|please log ?in|"
                     r"session expired|hết phiên|chưa đăng nhập", re.I)
# 29/11: cùng một luồng chat, Muse hay gửi lại NGUYÊN ảnh vừa vẽ cho prompt sau. Mở luồng mới mỗi ROTATE_EVERY ảnh.
ROTATE_EVERY = int(os.environ.get("MUSE_ROTATE_EVERY", "8") or 0)
BEAT = 60           # in tiến độ chờ ít nhất mỗi BEAT giây
POLL_ERRORS = 3     # số lần dò `files` lỗi liên tiếp thì bỏ ảnh đang chờ


class MuseAuthError(RuntimeError):
    """muse-cli báo hết phiên/cookie/401: không ảnh nào lấy được nữa, phải dừng cả lượt."""


def sections(text: str) -> dict[str, str]:
    """{ai_NN.png: khối prompt của mục ấy}."""
    out = {}
    for m in re.finditer(r"(?ms)^#+[ \t]+(ai_\d+\.png)\b[^\n]*\n(.*?)(?=^#+[ \t]+|\Z)", text):
        out[m.group(1)] = m.group(2).strip()
    return out


def common_style(text: str) -> str:
    """Mục 'Phong cách chung' / 'Hồ sơ chung' (nếu có) áp cho mọi ảnh."""
    m = re.search(r"(?ms)^#+[ \t]+(?:Phong cách chung|Hồ sơ chung)[^\n]*\n(.*?)(?=^#+[ \t]+|\Z)", text)
    return m.group(1).strip() if m else ""


def prompt_for(block: str, style: str) -> str:
    """Ưu tiên dòng '- Prompt…:' (tiếng Anh); không có thì dùng cả khối."""
    m = re.search(r"(?m)^-?\s*Prompt[^:]*:\s*(.+)$", block)
    body = m.group(1).strip() if m else block
    return f"{RULE}\n\nStyle: {style}\n\nImage: {body}" if style else f"{RULE}\n\nImage: {body}"


def muse(*args: str, timeout: int = 120) -> str:
    r = subprocess.run([MUSE, *args], capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=timeout)
    if r.returncode:
        detail = (r.stderr or r.stdout or "")[-400:]
        if AUTH_RE.search(detail):
            raise MuseAuthError(f"muse-cli {args[0]}: hết phiên đăng nhập")
        raise RuntimeError(f"muse-cli {args[0]} lỗi: {detail}")
    return r.stdout


def start_thread(topic: str) -> str:
    out = muse("session-start", "--title", f"Ảnh Long {topic}")
    m = re.search(r'"(?:thread_id|id|session_id)"\s*:\s*"([^"]+)"', out)
    if not m:
        raise RuntimeError(f"không đọc được thread id từ session-start: {out[:200]}")
    return m.group(1)


def thread_for(topic: str, od: Path) -> str:
    f = od / "muse_thread.txt"
    if f.is_file() and f.read_text(encoding="utf-8").strip():
        return f.read_text(encoding="utf-8").strip()
    try:
        thread = start_thread(topic)
    except MuseAuthError:
        raise
    except RuntimeError as e:
        raise SystemExit(str(e))
    f.write_text(thread, encoding="utf-8")
    return thread


def new_thread(topic: str, od: Path) -> str | None:
    """Mở luồng chat mới và ghi vào muse_thread.txt. Lỗi thường -> None (giữ luồng cũ); lỗi đăng nhập thì ném tiếp."""
    try:
        thread = start_thread(topic)
    except MuseAuthError:
        raise
    except (RuntimeError, subprocess.TimeoutExpired):
        return None
    (od / "muse_thread.txt").write_text(thread, encoding="utf-8")
    return thread


def thread_images(thread: str) -> list[dict]:
    """Ảnh agent đã tạo trong side chat (muse-cli files), cũ -> mới.

    Lỗi muse-cli KHÔNG còn bị nuốt thành danh sách rỗng: trước đây 401 trông y như "chưa có ảnh", và một lần chụp
    `seen` lỗi làm mọi ảnh cũ thành "ảnh mới" (lưu ảnh cũ dưới tên mới)."""
    try:
        rows = json.loads(muse("files", "--thread", thread, "--limit", "50"))
    except json.JSONDecodeError as e:
        raise RuntimeError(f"muse-cli files trả dữ liệu không đọc được: {e}") from e
    except subprocess.TimeoutExpired as e:
        raise RuntimeError("muse-cli files quá giờ") from e
    return sorted((r for r in rows if r.get("kind") == "image"), key=lambda r: r.get("seq", 0))


def wait_new_image(thread: str, seen: set, wait: int, poll: int = 8) -> dict | None:
    """Dò `files` mỗi `poll` giây tới khi có ảnh mới (seq chưa thấy). muse-cli `send --wait` không nhận ra
    câu trả lời dạng ảnh (delta.presentation) nên chờ hết giờ dù ảnh có sau ~30 s (#539, 27/11/2026).
    Lỗi dò lẻ tẻ được bỏ qua; POLL_ERRORS lần liên tiếp thì ném RuntimeError. Lỗi đăng nhập ném ngay."""
    t0 = last_beat = time.time()
    errors = 0
    while time.time() - t0 < wait:
        try:
            rows = thread_images(thread)
            errors = 0
        except MuseAuthError:
            raise
        except RuntimeError:
            errors += 1
            if errors >= POLL_ERRORS:
                raise
            rows = []
        new = [r for r in rows if r.get("seq") not in seen]
        if new:
            return new[-1]
        if time.time() - last_beat >= BEAT:
            last_beat = time.time()
            print(f"  … vẫn chờ ảnh, {last_beat - t0:.0f}s", flush=True)
        time.sleep(poll)
    return None


def newest_image(d: Path) -> Path | None:
    files = [p for p in d.iterdir() if p.suffix.lower() in IMG_EXT and p.stat().st_size > 0]  # file 0 byte = tai hong
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_pending(mark: dict, tmp: Path) -> Path | None:
    """Lần trước hết giờ: tìm ảnh về muộn trong đúng thread đã gửi, chỉ nhận seq KHÔNG nằm trong mốc `seen`.
    Lấy ảnh mới cũ nhất (ảnh trả lời prompt đang chờ). Không có ảnh mới -> None (người gọi gửi lại prompt)."""
    seen = set(mark.get("seen") or [])
    new = [r for r in thread_images(mark["thread"]) if r.get("seq") not in seen]
    if not new:
        return None
    muse("download", new[0]["message_id"], "--thread", mark["thread"], "-o", str(tmp), timeout=300)
    return newest_image(tmp)


def run(a, secs: dict, style: str, want: list[str], out: Path, od: Path, failed: list, saved: list) -> None:
    pend_f = od / "muse_pending.json"
    try:
        pending = json.loads(pend_f.read_text(encoding="utf-8")) if pend_f.is_file() else {}
    except (OSError, ValueError):
        pending = {}
    if not isinstance(pending, dict):
        pending = {}

    def save_pending():
        pend_f.write_text(json.dumps(pending, indent=1), encoding="utf-8")

    todo = []
    for name in want:
        dest = out / name
        if dest.is_file():
            if dest.stat().st_size > 0:
                continue
            dest.unlink()   # anh 0 byte tu lan truoc: tai lai
        if name not in secs:
            print(f"!! {name}: không có trong ai_prompts.md")
            failed.append(name)
            continue
        todo.append((name, 0))
    if not todo:
        return
    thread = thread_for(a.topic, od)
    try:
        on_thread = len(thread_images(thread))      # cũng là phép thử đăng nhập trước khi gửi bất cứ gì
    except MuseAuthError:
        raise
    except RuntimeError:
        on_thread = 0
    hashes = {sha256(p) for p in out.iterdir() if p.is_file() and p.suffix.lower() in IMG_EXT and p.stat().st_size > 0}
    # Luồng "bẩn": đã có prompt hết giờ/lỗi hoặc vừa trả ảnh trùng -> ảnh về muộn có thể rơi vào đó. Không gửi tiếp vào luồng ấy.
    dirty = {v["thread"] for v in pending.values() if isinstance(v, dict) and v.get("thread")}
    stopped = False
    while todo:
        name, retry = todo.pop(0)
        dest = out / name
        if stopped:
            failed.append(name)
            continue
        try:
            with tempfile.TemporaryDirectory() as tmp:   # mỗi lượt một thư mục tạm riêng: không dính file tải cũ (#569)
                t = Path(tmp)
                img = None
                mark = pending.get(name)
                if retry == 0 and isinstance(mark, dict) and mark.get("thread"):
                    img = fetch_pending(mark, t)
                    if img:
                        print(f"  {name}: lấy ảnh về muộn từ lần chạy trước", flush=True)
                elif mark is not None and not isinstance(mark, dict):
                    # Mốc kiểu cũ (message id của ảnh TRƯỚC đó): bỏ, gửi lại prompt.
                    pending.pop(name, None)
                    save_pending()
                if img is None:
                    if thread in dirty or (ROTATE_EVERY and on_thread >= ROTATE_EVERY):
                        fresh = new_thread(a.topic, od)
                        if fresh:
                            thread, on_thread = fresh, 0
                        elif thread in dirty:
                            print(f"!! {name}: không mở được luồng chat mới sau lần hết giờ/ảnh trùng; dừng gửi "
                                  "để ảnh về muộn không bị gán nhầm tên", flush=True)
                            stopped = True
                            failed.append(name)
                            continue
                    t0 = time.time()
                    seen = {r.get("seq") for r in thread_images(thread)}   # lỗi ở đây -> không gửi (except bên dưới)
                    mark = {"thread": thread, "seen": sorted(s for s in seen if isinstance(s, int))}
                    print(f"gửi {name}…", flush=True)
                    try:
                        # --wait 0 (fire-and-forget) làm tin bị rơi; giữ kết nối ~60 s cho tin vào chat, rồi dò files.
                        muse("send", "--thread", thread, "--wait", "60", prompt_for(secs[name], style), timeout=200)
                        got = wait_new_image(thread, seen, a.wait)
                        if got:
                            muse("download", got["message_id"], "--thread", thread, "-o", str(t), timeout=300)
                    except MuseAuthError:
                        raise
                    except (RuntimeError, subprocess.TimeoutExpired) as e:
                        # Tin có thể đã vào chat: ghi mốc để lần sau tìm ảnh về muộn, và bỏ luồng này.
                        pending[name] = mark
                        save_pending()
                        dirty.add(thread)
                        print(f"!! {name}: lỗi gửi/tải ({type(e).__name__}: {str(e)[:200]}); đã ghi mốc để lần sau lấy lại", flush=True)
                        failed.append(name)
                        continue
                    print(f"  {name}: {time.time() - t0:.0f}s", flush=True)
                    img = newest_image(t)
                    if not img:
                        pending[name] = mark
                        save_pending()
                        dirty.add(thread)
                        print(f"!! {name}: chưa có ảnh trong {a.wait}s (đã ghi mốc để lần sau tải lại)", flush=True)
                        failed.append(name)
                        continue
                digest = sha256(img)
                if digest in hashes:
                    dirty.add(thread)       # luồng này đang trả lại ảnh cũ: lần gửi kế tiếp phải sang luồng mới
                    if retry == 0:
                        print(f"  {name}: TRÙNG ảnh đã có trong img/ai -> mở luồng mới, thử lại một lần", flush=True)
                        pending.pop(name, None)
                        save_pending()
                        todo.insert(0, (name, 1))
                    else:
                        print(f"!! {name}: vẫn TRÙNG ảnh đã có sau khi thử lại; bỏ, lần chạy sau tạo lại", flush=True)
                        failed.append(name)
                    continue
                part = dest.with_name(dest.name + ".part")
                shutil.copyfile(img, part)
                os.replace(part, dest)
                hashes.add(digest)
                on_thread += 1
                saved.append(name)
                pending.pop(name, None)
                save_pending()
                print(f"  {name} <- {img.name}", flush=True)
        except MuseAuthError:
            raise
        except (RuntimeError, subprocess.TimeoutExpired, OSError) as e:
            print(f"!! {name}: lỗi ({type(e).__name__}: {str(e)[:200]}); bỏ qua ảnh này", flush=True)
            failed.append(name)


def main() -> int:
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("topic")
    ap.add_argument("--only", help="ai_03,ai_07 …")
    ap.add_argument("--wait", type=int, default=600, help="giây chờ tối đa mỗi ảnh (thường ~30 s)")
    ap.add_argument("--no-import", action="store_true")
    ap.add_argument("--faces", action="store_true",
                    help="nhận cho khớp cách gọi ai_img_request.py; Muse vẽ đúng theo prompt và 'Hồ sơ chung' trong "
                         "ai_prompts.md nên cờ này không đổi nội dung gửi đi")
    a = ap.parse_args()
    text = (ROOT / "data" / "long" / a.topic / "ai_prompts.md").read_text(encoding="utf-8")
    secs, style = sections(text), common_style(text)
    want = [n if n.endswith(".png") else n + ".png" for n in (a.only.split(",") if a.only else secs)]
    out = ROOT / "motion" / "hf" / "assets" / "long" / a.topic / "img" / "ai"
    od = ROOT / "output" / "long" / a.topic
    out.mkdir(parents=True, exist_ok=True)
    od.mkdir(parents=True, exist_ok=True)
    failed, saved, auth = [], [], False
    try:
        run(a, secs, style, want, out, od, failed, saved)
    except MuseAuthError:
        auth = True
        print(AUTH_MSG, flush=True)
    if failed and not auth:
        print(f"!! thiếu {len(failed)}: {', '.join(failed)} — chạy lại lệnh để lấy tiếp")
    imported = 0
    if not a.no_import and (saved or not auth):   # hết phiên mà chưa lấy được ảnh nào thì không có gì để import
        imported = subprocess.run([sys.executable, str(ROOT / "scripts" / "ai_img_import.py"), a.topic]).returncode
    if auth:
        return EXIT_AUTH
    return 1 if failed else imported


if __name__ == "__main__":
    raise SystemExit(main())
