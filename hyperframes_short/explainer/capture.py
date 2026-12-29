"""Chụp khung cho cảnh explainer (build.py gọi hộ; chạy được bằng .venv của repo, chỉ cần Chromium + ffmpeg).

Trang index.html phơi window.VSX.frame(t) -> ảnh JPEG base64 của ĐÚNG giây t (hàm thuần của t), nên chia khung cho nhiều
tiến trình rồi nối lại vẫn khớp.
"""
from __future__ import annotations

import argparse
import base64
import functools
import hashlib
import http.server
import importlib.util
import json
import multiprocessing
import os
import platform
import queue
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
if "explainer_cdp" not in sys.modules:                       # tên riêng, một bản duy nhất: xem build.near
    _spec = importlib.util.spec_from_file_location("explainer_cdp", HERE / "cdp.py")
    sys.modules["explainer_cdp"] = importlib.util.module_from_spec(_spec)
    try:
        _spec.loader.exec_module(sys.modules["explainer_cdp"])
    except BaseException:
        del sys.modules["explainer_cdp"]
        raise
_cdp = sys.modules["explainer_cdp"]
Page, browser_path, cpus, no_gpu, pick_workers, sandbox_off, wipe = (
    _cdp.Page, _cdp.browser_path, _cdp.cpus, _cdp.no_gpu, _cdp.pick_workers, _cdp.sandbox_off, _cdp.wipe)
FONTS = HERE.parent / "studio" / "fonts"
mp = multiprocessing.get_context("spawn")


JOB_FILES = {"timing.json", "scene.js"}                    # thứ duy nhất trong job mà trang cần
BANDO = re.compile(r"bando/[a-z0-9_]{1,40}\.(?:jpg|json)")  # ảnh nền bản đồ và toạ độ của chương Long (ngoai.bando_copy đã soát)
OURS = ("lib", "scenes", "vendor")                         # thư mục của bộ dựng mà trang được đọc


@functools.lru_cache(1)
def csp() -> str:
    """Không eval, không WebAssembly, không worker, không nguồn ngoài. Hai <script> viết thẳng trong index.html được nhận bằng mã băm."""
    inline = re.findall(r"<script[^>]*>(.*?)</script>", (HERE / "index.html").read_text(encoding="utf-8"), re.S)
    ok = " ".join("'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'" for s in inline)
    return (f"default-src 'none'; script-src 'self' {ok}; connect-src 'self'; font-src 'self'; img-src 'self' data: blob:; "
            "style-src 'unsafe-inline'; worker-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")


def local_file(path: str, job: Path) -> Path | None:
    """File trang được đọc, hoặc None. Mỗi tiền tố có gốc riêng; có '..' ở bất kỳ đâu là từ chối."""
    p = unquote(path.split("?")[0].split("#")[0]).lstrip("/")
    top, _, rest = p.partition("/")
    if ".." in p.split("/") or "\0" in p:
        return None
    if p == "index.html":
        base, rest = HERE, p
    elif top == "job" and (rest in JOB_FILES or BANDO.fullmatch(rest)):
        base = job
    elif top == "fonts" and rest:
        base = FONTS
    elif top in OURS and rest:
        base = HERE / top
    else:
        return None
    try:
        f = (base / rest.lstrip("/")).resolve()
        return f if f.is_relative_to(base.resolve()) and f.is_file() else None
    except (OSError, ValueError):
        return None


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".woff2": "font/woff2"}

    def __init__(self, *a, job: Path, **k):
        self.job = job
        super().__init__(*a, **k)

    def translate_path(self, path: str) -> str:
        """File thật trong ba gốc được phép; mọi thứ khác (thư mục, ../, không tồn tại) -> chuỗi rỗng."""
        return str(local_file(path, self.job) or "")

    def send_head(self):
        if not self.translate_path(self.path):
            self.send_error(404)
            return None
        return super().send_head()

    def end_headers(self):
        self.send_header("Content-Security-Policy", csp())
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404)

    def log_message(self, *a):
        pass


def open_page(job: Path, cpu: bool, light: bool) -> Page:
    wide = json.loads((job / "timing.json").read_text(encoding="utf-8")).get("kho") == "ngang"
    query = "&".join([*(["nhe=1"] if light else []), *(["ngang=1"] if wide else [])])
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, job=job))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}/"

    def stop() -> None:
        srv.shutdown()
        srv.server_close()

    try:
        pg = Page(browser_path(), base, cpu)
    except BaseException:
        stop()
        raise
    pg.on_close.append(stop)
    try:
        pg.open(base + "index.html" + (f"?{query}" if query else ""), "!!(window.VSX && window.VSX.ready)")
    except BaseException:
        pg.close()
        raise
    return pg


def ps_seconds(t: str) -> float:
    """[DD-][HH:]MM:SS[.xx] của ps -> giây."""
    day, _, clock = t.strip().rpartition("-")
    v = 0.0
    for part in clock.split(":"):
        v = v * 60 + float(part)
    return v + 86400 * int(day or 0)


def cpu_used() -> float:
    """Giây CPU của worker và mọi tiến trình con (Chromium headless + ffmpeg), đọc ps theo cây tiến trình."""
    rows = [x.split(None, 2) for x in subprocess.run(["ps", "-axo", "pid=,ppid=,time="], capture_output=True, text=True).stdout.splitlines()]
    kids: dict[int, list[int]] = {}
    sec: dict[int, float] = {}
    for pid, ppid, t in rows:
        kids.setdefault(int(ppid), []).append(int(pid))
        sec[int(pid)] = ps_seconds(t)
    todo, total = [os.getpid()], 0.0
    while todo:
        p = todo.pop()
        total += sec.get(p, 0)
        todo += kids.get(p, [])
    return total


def grab(pg: Page, t: float) -> bytes:
    return base64.b64decode(pg.eval(f"window.VSX.frame({t:.6f})").split(",", 1)[1])


def shot(pg: Page, t: float) -> bytes:
    """grab, lỗi thì nói rõ khung ở giây nào để người viết cảnh chụp lại đúng chỗ."""
    try:
        return grab(pg, t)
    except Exception as e:
        raise RuntimeError(f"giây {t:.2f}: {type(e).__name__}: {e}") from e


def quiet(on: bool = True) -> None:
    """Đang dọn thì không để SIGTERM/Ctrl+C lần hai cắt ngang."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN if on else on_term)
    signal.signal(signal.SIGINT, signal.SIG_IGN if on else signal.default_int_handler)


def on_term(*_) -> None:
    sys.exit(143)                                          # biến SIGTERM thành ngoại lệ để các khối finally được chạy


def work(job: str, a: int, z: int, fps: int, seg: str, cpu: bool, light: bool, q) -> None:
    signal.signal(signal.SIGTERM, on_term)
    pg = ff = None
    boss = os.getppid()
    try:
        pg = open_page(Path(job), cpu, light)
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
                               "-vf", "scale=in_range=pc:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                               "-r", str(fps), "-movflags", "+faststart", seg], stdin=subprocess.PIPE)
        shot(pg, a / fps)                                  # khung làm nóng, không tính giờ
        texts, step = {}, max(1, fps // 2)                 # sổ chữ mỗi nửa giây cho cổng vùng an toàn
        c0, t0 = cpu_used(), time.perf_counter()
        for i in range(a, z):
            if os.getppid() != boss:
                raise RuntimeError("tiến trình mẹ đã chết")
            ff.stdin.write(shot(pg, i / fps))
            if i % step == 0:
                texts[f"{i / fps:.2f}"] = pg.eval("window.VSX.texts()")
            if a == 0 and i and i % 150 == 0:
                print(f"  khung {i}/{z} ({(time.perf_counter() - t0) / i:.2f} s/khung)", flush=True)
        cpu_s = cpu_used() - c0
        ff.stdin.close()
        rc = ff.wait()
        res = {"frames": z - a, "wall": time.perf_counter() - t0, "cpu": cpu_s, "errs": pg.errs[:3], "rc": rc, "texts": texts}
    except BaseException as e:                             # báo về tiến trình mẹ, không để nó chờ vô hạn
        res = {"frames": 0, "wall": 0, "cpu": 0, "errs": [f"{type(e).__name__}: {e}"[:500]], "rc": 1}
    finally:
        quiet()
        if ff and ff.poll() is None:
            ff.kill()
            ff.wait()
        if pg:
            pg.close()
        if os.getppid() != boss:                           # mẹ bị giết cứng: không còn ai dọn gốc tạm chung, cũng không ai nghe kết quả
            try:
                os.rmdir(os.environ["VSX_TMP"])            # chỉ xoá được khi các worker khác đã dọn phần của mình
            except (KeyError, OSError):
                pass
            os._exit(1)
    q.put(res)


def collect(ps: list, q, wait: float = 1) -> list[dict]:
    """Đủ kết quả thì trả; một tiến trình báo lỗi hoặc chết không kịp báo thì dừng ngay."""
    res = []
    while len(res) < len(ps):
        dead = sum(not p.is_alive() for p in ps)           # đếm TRƯỚC khi đọc hàng đợi: kết quả gửi trước lúc thoát vẫn đọc được
        try:
            r = q.get(timeout=wait)
        except queue.Empty:
            if dead > len(res):
                raise SystemExit("một tiến trình chụp chết giữa chừng (hết bộ nhớ?)") from None
            continue
        if r["rc"] or r["errs"]:
            raise SystemExit(f"lỗi khi chụp: {r['errs'] or r}")
        res.append(r)
    return res


def split(a: int, z: int, workers: int) -> list[tuple[int, int]]:
    """Chia [a, z) thành các đoạn liền nhau, không đoạn nào rỗng."""
    if z <= a:
        raise SystemExit(f"không có khung nào để chụp ({a}..{z})")
    n = max(1, min(workers, z - a))
    return [(a + (z - a) * k // n, a + (z - a) * (k + 1) // n) for k in range(n)]


def stop(ps: list, grace: float = 8) -> None:
    """Cho worker thời gian tự đóng Chromium + ffmpeg của nó rồi mới giết."""
    for p in ps:
        if p.is_alive():
            p.terminate()
    end = time.monotonic() + grace
    for p in ps:
        p.join(max(.1, end - time.monotonic()))
        if p.is_alive():
            p.kill()
            p.join()


def run(job: Path, out: Path, a: int, z: int, fps: int, workers: int, cpu: bool, light: bool = False) -> dict:
    parts = split(a, z, workers)
    q, workers = mp.Queue(), len(parts)
    segs = [job / f"seg{k}.mp4" for k in range(workers)]
    t0, ps = time.perf_counter(), []
    root = os.environ["VSX_TMP"] = tempfile.mkdtemp(prefix="vsx-")
    try:
        for (x, y), s in zip(parts, segs):
            p = mp.Process(target=work, args=(str(job), x, y, fps, str(s), cpu, light, q))
            p.start()
            ps.append(p)
        res = collect(ps, q)
        [p.join() for p in ps]
    except BaseException:
        quiet()
        stop(ps)
        for s in segs:
            s.unlink(missing_ok=True)
        quiet(False)
        raise
    finally:
        os.environ.pop("VSX_TMP", None)
        wipe(root)
    lst = job / "segs.txt"
    lst.write_text("".join(f"file '{s}'\n" for s in segs), encoding="utf-8")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)], check=True)
    for s in segs:
        s.unlink()
    wall, sec = time.perf_counter() - t0, (z - a) / fps
    (job / "texts.json").write_text(json.dumps({k: v for r in res for k, v in r.get("texts", {}).items()}, ensure_ascii=False), encoding="utf-8")
    return {"gpu": not cpu, "sandbox": not sandbox_off(browser_path()), "light": light, "workers": workers, "frames": z - a, "video_s": round(sec, 2), "wall_s": round(wall, 1),
            "wall_per_video_s": round(wall / sec, 2), "capture_wall_per_video_s": round(max(r["wall"] for r in res) / sec, 2),
            "cpu_s_per_video_s": round(sum(r["cpu"] for r in res) / sec, 2)}


def note(job: Path, rec: dict) -> dict:
    rec = {"machine": f"{platform.system()} {platform.machine()}", "cpus": cpus(), **rec}
    f = job / "bench.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    f.write_text(json.dumps([*old, rec], indent=1), encoding="utf-8")
    print(rec)
    return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", type=Path, required=True)
    ap.add_argument("cmd", choices=["snap", "render", "bench"])
    ap.add_argument("--at", default="0")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--frames", help="render: chỉ chụp khung a:z (z không tính)")
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--webgl", action="store_true")
    ap.add_argument("--seconds", type=float, default=2)
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--light", action="store_true")
    a = ap.parse_args()
    signal.signal(signal.SIGTERM, on_term)
    a.job, cpu = a.job.resolve(), a.cpu or no_gpu()
    if sandbox_off(browser_path()):
        print("  !! Chromium chạy KHÔNG sandbox (máy chặn user namespace)", flush=True)
    workers = a.workers or pick_workers(cpu, a.webgl)
    tm = json.loads((a.job / "timing.json").read_text(encoding="utf-8"))
    fps, n = tm["fps"], round(tm["duration"] * tm["fps"])
    if a.cmd == "snap":
        d = a.job / "snap"
        d.mkdir(exist_ok=True)
        pg, texts = open_page(a.job, cpu, a.light), {}
        try:
            for s in a.at.split(","):
                (d / f"{float(s):06.2f}.jpg").write_bytes(grab(pg, float(s)))
                texts[f"{float(s):.2f}"] = pg.eval("window.VSX.texts()")
            (d / "texts.json").write_text(json.dumps(texts, ensure_ascii=False), encoding="utf-8")
            print("lỗi:", pg.errs) if pg.errs else print("ảnh:", d)
        finally:
            pg.close()
    elif a.cmd == "render":
        x, z = map(int, a.frames.split(":")) if a.frames else (0, n)
        r = run(a.job, a.out, x, min(z, n), fps, workers, cpu, a.light)
        (a.job / "capture.json").write_text(json.dumps(r), encoding="utf-8")
        print(r)
    else:                                                  # 6 đoạn rải đều bài, không chỉ đoạn đầu
        k = max(4, round(a.seconds * fps / 6))
        tot = [run(a.job, a.job / "bench.mp4", s, s + k, fps, workers, cpu, a.light) for s in (int(n * (j + .5) / 6) for j in range(6))]
        avg = {x: round(sum(t[x] for t in tot) / 6, 2) for x in ("capture_wall_per_video_s", "cpu_s_per_video_s")}
        note(a.job, {"gpu": not cpu, "light": a.light, "workers": workers, "frames": 6 * k, **avg})


if __name__ == "__main__":
    main()
