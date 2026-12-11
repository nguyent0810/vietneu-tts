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
SSH_OPTS = ["-o", "BatchMode=yes", "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=4", "-o", "ConnectTimeout=15"]
CREATOR_ROOT = Path(os.environ.get("CREATOR_V2_ROOT") or Path(__file__).resolve().parents[2])


SSH_TIMEOUT = 300          # giây: mặc định cho mọi lệnh ssh ngắn
SCP_TIMEOUT_MIN = 600      # giây: sàn cho scp/rsync
SCP_TIMEOUT_MAX = 4 * 3600  # giây: trần 4 giờ cho video lớn


def _run(cmd: list[str], what: str, timeout: float, **kw):
    """subprocess.run có timeout; hết giờ thì giết tiến trình và báo lỗi rõ thay vì treo hàng giờ.

    ssh.exe trên Windows kế thừa stdin của console cha và có thể chờ nó mãi, nên gọi nơi này luôn
    truyền stdin=DEVNULL khi không có dữ liệu để gửi.
    """
    try:
        return subprocess.run(cmd, timeout=timeout, **kw)
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"{what} quá {timeout:.0f}s không xong, đã dừng (ssh/scp treo?)") from e


def ssh(cmd: str, *, stdin: str | None = None, check: bool = True, timeout: int | None = None):
    # stdin gui dang bytes UTF-8 de Windows khong doi LF thanh CRLF (lam hong script bash ben kia)
    kw = {"input": stdin.encode("utf-8")} if stdin is not None else {"stdin": subprocess.DEVNULL}
    r = _run(["ssh", *SSH_OPTS, HOST, cmd], f"ssh '{cmd[:60]}'", timeout or SSH_TIMEOUT, capture_output=True, **kw)
    r.stdout = r.stdout.decode("utf-8", errors="replace")
    r.stderr = r.stderr.decode("utf-8", errors="replace")
    if check and r.returncode:
        raise RuntimeError(f"ssh '{cmd[:80]}' lỗi {r.returncode}: {r.stderr.strip()[:300]}")
    return r


def _size_of(path: Path) -> int:
    try:
        if path.is_file():
            return path.stat().st_size
        return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    except OSError:
        return 0


def _scp_timeout(total_bytes: int) -> float:
    return min(SCP_TIMEOUT_MAX, max(SCP_TIMEOUT_MIN, total_bytes / 5e5))  # ~1 s mỗi 0,5 MB (đo 11/12: Mac nhận ~2 MB/s, chừa 4 lần)


def scp_to(local_names: list[str], remote_dir: str, cwd: Path, recursive: bool = False) -> None:
    """Gửi file/thư mục (tên tương đối so với cwd, tránh 'D:' bị hiểu là host) lên remote_dir."""
    if shutil.which("rsync") and os.name != "nt":
        cmd = ["rsync", "-a", "-e", "ssh " + " ".join(SSH_OPTS), *local_names, f"{HOST}:{remote_dir}/"]
    else:
        cmd = ["scp", *SSH_OPTS, "-q", *(["-r"] if recursive else []), *local_names, f"{HOST}:{remote_dir}/"]
    total = sum(_size_of(Path(cwd) / n) for n in local_names)
    r = _run(cmd, f"gửi file ({cmd[0]})", _scp_timeout(total), cwd=cwd, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError(f"gửi file lỗi ({cmd[0]}) mã {r.returncode}")


def scp_from(remote_path: str, local_dir: Path, timeout: float = SCP_TIMEOUT_MAX) -> None:
    local_dir.mkdir(parents=True, exist_ok=True)
    r = _run(["scp", *SSH_OPTS, "-q", "-r", f"{HOST}:{remote_path}", "."], f"lấy file {remote_path}", timeout,
             cwd=local_dir, stdin=subprocess.DEVNULL)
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
