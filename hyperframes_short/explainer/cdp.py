"""Điều khiển Chromium headless bằng DevTools Protocol qua ống (--remote-debugging-pipe). Chỉ dùng thư viện chuẩn.

Vì .venv của repo không cài playwright (render Studio đi qua hyperframes/puppeteer), làn này nói thẳng với trình duyệt,
máy nào có Chromium là chạy. Trang chỉ được gọi máy chủ 127.0.0.1 của chính nó: chặn ở hai lớp (bảng tên miền + Fetch).
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
BASE_ARGS = ["--headless=new", "--remote-debugging-pipe", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
             "--disable-background-networking", "--disable-component-update", "--disable-sync", "--mute-audio", "--hide-scrollbars",
             "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-dev-shm-usage", "--disable-breakpad",
             "--disable-features=MacAppCodeSignClone",      # Mac: không để lại bản sao Chrome trong thư mục tạm khi bị giết
             "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"]
CPU_ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-accelerated-2d-canvas", "--disable-gpu-rasterization"]


def browser_path(env: dict | None = None, platform: str | None = None) -> str:
    """HYPERFRAMES_BROWSER_PATH -> Chrome của Mac -> cách chọn chung của làn VSD (pipelines/vsd/browser.py)."""
    env = os.environ if env is None else env
    if env.get("HYPERFRAMES_BROWSER_PATH"):
        return env["HYPERFRAMES_BROWSER_PATH"]
    if (platform or sys.platform) == "darwin" and os.access(MAC_CHROME, os.X_OK):
        return MAC_CHROME
    sys.path.insert(0, str(ROOT))
    from pipelines.vsd.browser import resolve  # noqa: PLC0415
    exe = resolve(env)
    if not exe:
        raise SystemExit("không tìm thấy Chromium: đặt HYPERFRAMES_BROWSER_PATH")
    return exe


def no_gpu(platform: str | None = None, env: dict | None = None) -> bool:
    """Mac có GPU; máy khác mặc định vẽ bằng CPU (máy ảo có /dev/dri vẫn thường không có GPU thật). VSX_GPU=1 để dùng GPU."""
    return (platform or sys.platform) != "darwin" and (os.environ if env is None else env).get("VSX_GPU") != "1"


def clean_env(env: dict | None = None) -> dict[str, str]:
    """Trình duyệt chỉ nhận vài biến cần để chạy: token trong môi trường của tiến trình gọi không theo sang."""
    env = os.environ if env is None else env
    return {k: env[k] for k in ("PATH", "HOME", "USER", "LANG", "LC_ALL", "TMPDIR", "XDG_RUNTIME_DIR") if k in env}


def sandbox_off(exe: str, platform: str | None = None, run=subprocess.run) -> bool:
    """True nếu Chromium trên máy này không mở được sandbox (Ubuntu 24.04 chặn user namespace). Thử thật một lần, nhớ kết quả
    trong VSX_NO_SANDBOX cho các tiến trình con."""
    if not (platform or sys.platform).startswith("linux"):
        return False
    if os.environ.get("VSX_NO_SANDBOX") in ("0", "1"):
        return os.environ["VSX_NO_SANDBOX"] == "1"
    try:
        p = run([exe, "--headless=new", "--disable-gpu", "--dump-dom", "data:text/html,<p>vsx-ok</p>"], capture_output=True, text=True,
                timeout=60, stdin=subprocess.DEVNULL, env=clean_env())
        off = p.returncode != 0 or "vsx-ok" not in (p.stdout or "")
    except (OSError, subprocess.TimeoutExpired):
        off = True
    os.environ["VSX_NO_SANDBOX"] = "1" if off else "0"
    return off


def cpus() -> int:
    return len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1


def pick_workers(cpu: bool, webgl: bool, n: int | None = None) -> int:
    """SwiftShader tự chia luồng nên cảnh 3D không GPU mở ít trang; cảnh 2D mỗi trang ăn một nhân."""
    n = n or cpus()
    if cpu and webgl:
        return max(1, n // 4)
    return max(1, min(4, n if cpu else n // 2))


def allowed(url: str, base: str) -> bool:
    return url.startswith((base, "data:", "blob:")) or url == "about:blank"


def wipe(d: str) -> None:
    for _ in range(30):                                    # Chromium vừa bị giết có thể còn nhả file trong chốc lát
        shutil.rmtree(d, ignore_errors=True)
        if not os.path.exists(d):
            return
        time.sleep(.1)


class Page:
    def __init__(self, exe: str, base: str, cpu: bool, size: tuple[int, int] = (540, 960)):
        self.base, self.errs, self.n, self.buf, self.sid = base, [], 0, b"", None
        self.pid, self.w, self.r, self.on_close = None, None, None, []
        self.tmp = tempfile.mkdtemp(prefix="vsx-", dir=os.environ.get("VSX_TMP"))      # capture.run đặt gốc chung để dọn hộ worker chết
        args = [exe, *BASE_ARGS, f"--user-data-dir={self.tmp}", f"--window-size={size[0]},{size[1]}"]
        args += CPU_ARGS if cpu else ["--use-angle=metal"] if sys.platform == "darwin" else []
        if sandbox_off(exe):                               # chỉ bỏ khi máy không cho; bù bằng CSP, chặn mạng, môi trường sạch
            args += ["--no-sandbox", "--disable-setuid-sandbox"]
        try:
            self._spawn(exe, args)
            t = self.call("Target.createTarget", {"url": "about:blank"}, timeout=120)["targetId"]
            self.sid = self.call("Target.attachToTarget", {"targetId": t, "flatten": True})["sessionId"]
            for m in ("Page.enable", "Runtime.enable"):
                self.call(m)
            self.call("Fetch.enable", {"patterns": [{"urlPattern": "*"}]})
        except BaseException as e:
            tail = self._log()
            self.close()
            if not isinstance(e, Exception):               # Ctrl+C, SIGTERM: dọn xong thì cho đi tiếp nguyên dạng
                raise
            raise RuntimeError(f"không mở được trình duyệt {exe}: {e} | {tail}") from None

    def _spawn(self, exe: str, args: list[str]) -> None:
        """Chromium đọc lệnh ở fd 3, trả lời ở fd 4. Tiến trình này chỉ giữ hai đầu của mình: còn cầm đầu ghi của
        Chromium thì khi nó chết sẽ không bao giờ đọc thấy hết ống (EOF)."""
        raw, high, log = (*os.pipe(), *os.pipe()), [], -1
        try:
            high = [fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 20) for fd in raw]      # số cao để dup2 vào 3, 4 không giẫm nhau
            cr, self.w, self.r, cw = high
            log = os.open(os.path.join(self.tmp, "chrome.log"), os.O_CREAT | os.O_WRONLY, 0o600)
            self.pid = os.posix_spawn(exe, args, clean_env(), setpgroup=0, file_actions=[
                (os.POSIX_SPAWN_OPEN, 0, os.devnull, os.O_RDONLY, 0), (os.POSIX_SPAWN_DUP2, log, 1), (os.POSIX_SPAWN_DUP2, log, 2),
                (os.POSIX_SPAWN_DUP2, cr, 3), (os.POSIX_SPAWN_DUP2, cw, 4)])
        finally:
            for fd in (*raw, *high, log):
                if fd >= 0 and fd not in (self.w, self.r):
                    os.close(fd)

    def _log(self) -> str:
        try:
            return Path(self.tmp, "chrome.log").read_text(errors="replace")[-400:]
        except OSError:
            return ""

    def _send(self, method: str, params: dict | None = None) -> int:
        self.n += 1
        msg = {"id": self.n, "method": method, "params": params or {}, **({"sessionId": self.sid} if self.sid else {})}
        data = json.dumps(msg).encode() + b"\0"
        try:
            while data:
                data = data[os.write(self.w, data):]
        except BrokenPipeError:
            raise RuntimeError("trình duyệt đã tắt") from None
        return self.n

    def _event(self, m: dict) -> None:
        p = m.get("params", {})
        if m["method"] == "Fetch.requestPaused":
            if allowed(p["request"]["url"], self.base):
                self._send("Fetch.continueRequest", {"requestId": p["requestId"]})
            else:
                self.errs.append("chặn: " + p["request"]["url"][:120])
                self._send("Fetch.failRequest", {"requestId": p["requestId"], "errorReason": "BlockedByClient"})
        elif m["method"] == "Runtime.exceptionThrown":
            d = p["exceptionDetails"]
            self.errs.append(d.get("exception", {}).get("description") or d.get("text", "lỗi trang"))
        elif m["method"] == "Runtime.consoleAPICalled" and p.get("type") == "error":
            self.errs.append(" ".join(str(a.get("value") or a.get("description")) for a in p["args"]))

    def call(self, method: str, params: dict | None = None, timeout: float = 600) -> dict:
        want, end = self._send(method, params), time.monotonic() + timeout
        while True:
            while b"\0" in self.buf:
                raw, self.buf = self.buf.split(b"\0", 1)
                m = json.loads(raw)
                if m.get("id") == want:
                    if "error" in m:
                        raise RuntimeError(f"{method}: {m['error'].get('message')}")
                    return m["result"]
                if "method" in m:
                    self._event(m)
            left = end - time.monotonic()
            if left <= 0 or not select.select([self.r], [], [], left)[0]:
                raise TimeoutError(f"{method} quá {timeout:.0f} s")
            chunk = os.read(self.r, 1 << 20)
            if not chunk:
                raise RuntimeError("trình duyệt đã tắt")
            self.buf += chunk

    def eval(self, js: str, timeout: float = 600):
        r = self.call("Runtime.evaluate", {"expression": js, "returnByValue": True, "awaitPromise": True}, timeout)
        if "exceptionDetails" in r:
            d = r["exceptionDetails"]
            raise RuntimeError(d.get("exception", {}).get("description") or d.get("text"))
        return r["result"].get("value")

    def open(self, url: str, ready: str, timeout: float = 300) -> None:
        self.call("Page.navigate", {"url": url})
        end = time.monotonic() + timeout
        while True:
            try:
                ok = self.eval(ready, max(1.0, end - time.monotonic()))
            except RuntimeError as e:                      # trang đang đổi từ about:blank sang index.html: hỏi lại
                if not re.search(r"context|navigated", str(e), re.I):
                    raise
                ok = False
            if ok:
                return
            if time.monotonic() > end or self.errs:
                raise RuntimeError(f"cảnh không khởi động: {self.errs or 'quá giờ'}")
            time.sleep(.1)

    def close(self) -> None:
        """Gọi nhiều lần được. Đóng ống thì Chromium tự thoát; quá 2 giây thì giết cả nhóm tiến trình của riêng trang này."""
        for fd in (self.w, self.r):
            if fd is not None:
                os.close(fd)
        self.w = self.r = None
        pid, self.pid = self.pid, None
        if pid:
            end, gone = time.monotonic() + 2, False
            while not gone and time.monotonic() < end:
                gone = os.waitpid(pid, os.WNOHANG)[0] == pid
                time.sleep(0 if gone else .05)
            try:
                os.killpg(pid, signal.SIGKILL)             # tiến trình con còn sót, hoặc cả nhóm nếu chưa thoát
            except (ProcessLookupError, PermissionError):
                pass
            if not gone:
                os.waitpid(pid, 0)
        while self.on_close:
            self.on_close.pop()()
        wipe(self.tmp)
