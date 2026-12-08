"""Hàm dùng chung cho các script ops: gọi ssh/scp tới máy phụ (alias MAC_HOST, mặc định "mac").

Không chứa IP, tên người dùng hay đường dẫn riêng của máy: tất cả nằm trong ~/.ssh/config của người chạy.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

HOST = os.environ.get("MAC_HOST", "mac")
ARCHIVE_ROOT = os.environ.get("MAC_ARCHIVE_ROOT", "/srv/archive")
SSH_OPTS = ["-o", "BatchMode=yes", "-o", "ServerAliveInterval=30", "-o", "ConnectTimeout=15"]
CREATOR_ROOT = Path(os.environ.get("CREATOR_V2_ROOT") or Path(__file__).resolve().parents[2])


def ssh(cmd: str, *, stdin: str | None = None, check: bool = True, timeout: int | None = None):
    # stdin gui dang bytes UTF-8 de Windows khong doi LF thanh CRLF (lam hong script bash ben kia)
    r = subprocess.run(["ssh", *SSH_OPTS, HOST, cmd], input=stdin.encode("utf-8") if stdin is not None else None,
                       capture_output=True, timeout=timeout)
    r.stdout = r.stdout.decode("utf-8", errors="replace")
    r.stderr = r.stderr.decode("utf-8", errors="replace")
    if check and r.returncode:
        raise RuntimeError(f"ssh '{cmd[:80]}' lỗi {r.returncode}: {r.stderr.strip()[:300]}")
    return r


def scp_to(local_names: list[str], remote_dir: str, cwd: Path, recursive: bool = False) -> None:
    """Gửi file/thư mục (tên tương đối so với cwd, tránh 'D:' bị hiểu là host) lên remote_dir."""
    if shutil.which("rsync") and os.name != "nt":
        cmd = ["rsync", "-a", "-e", "ssh " + " ".join(SSH_OPTS), *local_names, f"{HOST}:{remote_dir}/"]
    else:
        cmd = ["scp", *SSH_OPTS, "-q", *(["-r"] if recursive else []), *local_names, f"{HOST}:{remote_dir}/"]
    r = subprocess.run(cmd, cwd=cwd)
    if r.returncode:
        raise RuntimeError(f"gửi file lỗi ({cmd[0]}) mã {r.returncode}")


def scp_from(remote_path: str, local_dir: Path) -> None:
    local_dir.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["scp", *SSH_OPTS, "-q", "-r", f"{HOST}:{remote_path}", "."], cwd=local_dir)
    if r.returncode:
        raise RuntimeError(f"lấy file lỗi: {remote_path}")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    return h.hexdigest()


def say(msg: str) -> None:
    print(msg, flush=True)
    sys.stdout.flush()
