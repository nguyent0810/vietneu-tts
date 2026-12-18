"""Trình duyệt cho `hyperframes check` của VSD (check_layout.sh + preflight của autoloop): MỘT nơi chọn, MỘT nơi thử.

Thứ tự: HYPERFRAMES_BROWSER_PATH đã đặt -> Chromium của Playwright (`chromium.executable_path`, rồi glob
~/.cache/ms-playwright làm dự phòng) -> /usr/bin/chromium. Trên Oracle /usr/bin/chromium là snap, chết dưới systemd
NoNewPrivileges ("snap-confine ... cap_dac_override", đo 18/12); Chromium Playwright không cần setuid nên chạy được.

CLI (check_layout.sh gọi bằng .venv/bin/python): `python pipelines/vsd/browser.py path` in đường dẫn (rỗng nếu không có).
"""
from __future__ import annotations

import glob
import os
import re
import subprocess
import sys
from pathlib import Path

SNAP_CHROMIUM = "/usr/bin/chromium"
# Cùng cờ hyperframes truyền cho puppeteer (--no-sandbox, --disable-setuid-sandbox): thử đúng điều kiện check sẽ gặp.
PROBE_ARGS = ["--headless=new", "--no-sandbox", "--disable-setuid-sandbox", "--disable-gpu", "--dump-dom",
              "data:text/html,<p id=vsdprobe>vsd-ok</p>"]


def _playwright_path() -> str:
    try:
        from playwright.sync_api import sync_playwright  # noqa: PLC0415
        with sync_playwright() as p:
            return p.chromium.executable_path or ""
    except Exception:  # noqa: BLE001  không có playwright / không khởi được driver -> dùng glob
        return ""


def _ver_key(path: str) -> list[int]:
    return [int(x) for x in re.findall(r"\d+", path)]


def resolve(env: dict | None = None, pw_path=_playwright_path, home: str | None = None,
            snap: str = SNAP_CHROMIUM) -> str:
    env = os.environ if env is None else env
    if env.get("HYPERFRAMES_BROWSER_PATH"):
        return env["HYPERFRAMES_BROWSER_PATH"]
    cand = pw_path()
    if cand and os.access(cand, os.X_OK):
        return cand
    home = home or str(Path.home())
    found = [p for p in glob.glob(f"{home}/.cache/ms-playwright/chromium-*/chrome-*/chrome") if os.access(p, os.X_OK)]
    if found:
        return max(found, key=_ver_key)
    return snap if os.access(snap, os.X_OK) else ""


def probe(path: str, timeout: int = 90, run=subprocess.run) -> tuple[bool, str]:
    """Khởi Chromium headless, nạp một trang tối giản. (ok, chi tiết). Không gọi mạng."""
    if not path:
        return False, "không tìm thấy Chromium nào (HYPERFRAMES_BROWSER_PATH / Playwright / /usr/bin/chromium)"
    try:
        p = run([path, *PROBE_ARGS], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"{path}: {type(exc).__name__}"
    if p.returncode == 0 and "vsd-ok" in (p.stdout or ""):
        return True, path
    err = " ".join(((p.stderr or "") + " " + (p.stdout or "")).split())
    return False, f"{path}: exit {p.returncode}: {err[-240:]}"


if __name__ == "__main__":
    if sys.argv[1:] == ["path"]:
        print(resolve())
    elif sys.argv[1:] == ["probe"]:
        ok, detail = probe(resolve())
        print(("OK " if ok else "FAIL ") + detail)
        sys.exit(0 if ok else 1)
    else:
        sys.exit("dùng: browser.py path | probe")
