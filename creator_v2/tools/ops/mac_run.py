"""Chạy lệnh (mặc định: pytest creator_v2) trên máy phụ từ một git worktree ở máy chính.

    python tools/ops/mac_run.py <worktree_dir> [--with-state] [--keep] [-- <lệnh...>]

Cách làm: máy phụ giữ một bản clone công khai ở ~/work/repo. Lệnh này lấy `git diff` (nhị phân) của worktree so với
merge-base với origin/main (gồm file mới chưa add, tôn trọng .gitignore), gửi lên, dựng một worktree sạch
~/work/<tên-worktree> ở đúng commit gốc, áp patch rồi chạy lệnh trong creator_v2/ với venv ~/ops/venv (cài theo danh
sách của CI). Output stream về, trả mã thoát của lệnh.

Không bao giờ gửi: .env*, thư mục credentials, rclone.conf, *token*, *oauth*, khoá/chứng chỉ; state.sqlite* chỉ gửi
khi có --with-state (copy riêng, không qua patch).
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _macssh import HOST, SSH_OPTS, scp_to, say, ssh  # noqa: E402

REPO_URL = os.environ.get("MAC_REPO_URL", "https://github.com/nguyent0810/vietneu-tts")
# Danh sách gói CI cài cho creator_v2 (.github/workflows/ci.yml, job creator-v2-tests). Đổi ở CI thì đổi ở đây.
# numpy/scipy/pillow/soundfile lấy từ apt (python3-numpy ...) vì CPU máy phụ (Core 2) thiếu X86_V2 nên wheel numpy 2.x không chạy;
# venv tạo với --system-site-packages để thấy chúng. Phần còn lại cài bằng pip.
CI_DEPS = ['pytest>=8.0', 'httpx>=0.27', 'vnlunar==1.0.4', 'requests']
DEFAULT_CMD = ["python", "-m", "pytest", "-q", "tests", "-x", "--tb=short"]
EXCLUDE = [".env", ".env.*", "**/.env", "**/.env.*", "**/credentials*", "**/*credential*", "**/rclone.conf",
           "**/*token*", "**/*oauth*", "**/*.pem", "**/*.key", "**/*.p12", "**/client_secret*",
           "**/*.sqlite", "**/*.sqlite-*", "**/*.db", "output/**", "**/output/**", "**/node_modules/**",
           "**/.venv/**", "**/*.mp4", "**/*.wav", "**/*.mov", "**/*.mkv"]


def git(wt: Path, *args: str, env=None, check=True) -> str:
    r = subprocess.run(["git", "-C", str(wt), *args], capture_output=True, env=env)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args[:2])}: {r.stderr.decode(errors='replace')[:300]}")
    return r.stdout.decode("utf-8", errors="replace") if args[0] != "diff" else r.stdout  # diff giữ bytes


def make_patch(wt: Path) -> tuple[bytes, str]:
    git(wt, "fetch", "-q", "origin", "main", check=False)
    base = git(wt, "merge-base", "HEAD", "origin/main").strip()
    with tempfile.TemporaryDirectory() as td:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(td) / "idx")}
        git(wt, "read-tree", "HEAD", env=env)
        spec = ["."] + [f":(exclude,glob){p}" for p in EXCLUDE]
        git(wt, "add", "-A", "--", *spec, env=env)
        patch = git(wt, "diff", "--cached", "--binary", base, "--", *spec, env=env)
    return patch, base


def main() -> int:
    argv = sys.argv[1:]
    cmd = DEFAULT_CMD
    if "--" in argv:
        i = argv.index("--")
        argv, cmd = argv[:i], argv[i + 1:] or DEFAULT_CMD
    ap = argparse.ArgumentParser()
    ap.add_argument("worktree"); ap.add_argument("--with-state", action="store_true")
    ap.add_argument("--keep", action="store_true", help="giữ worktree trên máy phụ sau khi chạy")
    a = ap.parse_args(argv)
    wt = Path(a.worktree).resolve()
    name = wt.name.replace(" ", "_")
    t0 = time.time()
    patch, base = make_patch(wt)
    say(f"[mac_run] worktree={name} base={base[:9]} patch={len(patch)//1024} KB")
    ssh(f"mkdir -p ~/work && ( [ -d ~/work/repo/.git ] || git clone -q {REPO_URL} ~/work/repo ) && "
        f"cd ~/work/repo && git fetch -q origin main && git worktree prune && "
        f"{{ git worktree remove --force ../{name} 2>/dev/null || rm -rf ../{name}; }}; "
        f"cd ~/work/repo && git worktree add -q --detach ../{name} {base}",
        timeout=1800)   # lần đầu phải clone cả repo trên máy cũ: 300 s mặc định không đủ
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "wt.patch").write_bytes(patch)
        ssh(f"mkdir -p ~/work/{name}.patch.d")
        scp_to(["wt.patch"], f"work/{name}.patch.d", cwd=Path(td))
        if a.with_state:
            st = wt / "state.sqlite"
            if st.is_file():
                scp_to(["state.sqlite"], f"work/{name}/", cwd=wt)
    if patch:
        ssh(f"cd ~/work/{name} && git apply --whitespace=nowarn ../{name}.patch.d/wt.patch")
    h = hashlib.sha256(" ".join(CI_DEPS).encode()).hexdigest()[:12]
    deps = " ".join(shlex.quote(d) for d in CI_DEPS)
    ssh(f"[ -x ~/ops/venv/bin/python ] || python3 -m venv --system-site-packages ~/ops/venv; "
        f"[ -f ~/ops/venv/.deps-{h} ] || (~/ops/venv/bin/pip -q install {deps} && touch ~/ops/venv/.deps-{h})",
        timeout=1800)
    remote = (f"cd ~/work/{name}/creator_v2 && export PATH=$HOME/ops/venv/bin:$PATH PYTHONUNBUFFERED=1 && "
              f"nice -n 5 {shlex.join(cmd)}")
    say(f"[mac_run] chạy: {shlex.join(cmd)}")
    rc = subprocess.run(["ssh", *SSH_OPTS, HOST, remote], stdin=subprocess.DEVNULL).returncode
    if not a.keep:
        ssh(f"cd ~/work/repo && git worktree remove --force ../{name}; rm -rf ~/work/{name}.patch.d", check=False)
    say(f"[mac_run] mã thoát {rc}, {time.time()-t0:.0f}s")
    return rc


if __name__ == "__main__":
    sys.exit(main())
