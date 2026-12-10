"""Hàm dùng chung của tools/node/node.py: ssh, đồng bộ file (size + sha), QA/lưu/ảnh trên mac.

Không chứa IP, tên người dùng hay đường dẫn riêng: máy lấy từ bí danh ssh (NODE_HOST mặc định "mint", MAC_HOST mặc định "mac").
KHÔNG BAO GIỜ chép: .env, token, client_secret, rclone.conf, thư mục credentials, state.sqlite (xem NEVER).
"""
from __future__ import annotations

import fnmatch
import hashlib
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import time
from pathlib import Path

ROOT = Path(os.environ.get("NODE_LOCAL_ROOT") or Path(__file__).resolve().parents[2])   # gốc repo trên máy chính
NODE_HOST = os.environ.get("NODE_HOST", "mint")
NODE_REPO = os.environ.get("NODE_REPO_REL", "vietneu-main")       # tương đối so với thư mục nhà trên máy dựng
MAC_HOST = os.environ.get("MAC_HOST", "mac")
MAC_ARCHIVE_ROOT = os.environ.get("MAC_ARCHIVE_ROOT", "/srv/archive")
SSH_OPTS = ["-o", "BatchMode=yes", "-o", "ServerAliveInterval=30", "-o", "ConnectTimeout=15"]
SMALL_FILE = 1_000_000     # dưới mức này so cả sha256 (file json/html cùng kích thước nhưng khác nội dung)

NEVER = ("*.env", ".env*", "*client_secret*", "*token*.json", "*token*.pickle", "rclone.conf", "*credentials*",
         "*.pem", "*.key.json", "state.sqlite*", "*.sqlite-wal", "*.sqlite-shm", "*__reauth*", "*.json.bak")
NEVER_DIRS = {"credentials", ".git", "node_modules", "__pycache__", ".venv", ".grok", ".flowbot",
              ".youtube_channels", "intel_ro", "yt_ro", ".oci", ".ssh"}


def is_never(rel: str) -> bool:
    parts = rel.replace("\\", "/").split("/")
    if any(p.lower() in NEVER_DIRS for p in parts):
        return True
    return any(fnmatch.fnmatch(parts[-1].lower(), pat.lower()) for pat in NEVER)


def ssh(host: str, cmd: str, *, stdin: str | bytes | None = None, check: bool = False, timeout: int | None = None):
    """Chạy lệnh trên máy phụ. stdin gửi dạng bytes UTF-8 (Windows không đổi LF thành CRLF)."""
    data = stdin.encode("utf-8") if isinstance(stdin, str) else stdin
    r = subprocess.run(["ssh", *SSH_OPTS, host, cmd], input=data, capture_output=True, timeout=timeout)
    r.stdout = r.stdout.decode("utf-8", errors="replace")
    r.stderr = r.stderr.decode("utf-8", errors="replace")
    if check and r.returncode:
        raise RuntimeError(f"ssh '{cmd[:80]}' lỗi {r.returncode}: {r.stderr.strip()[:300]}")
    return r


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- đồng bộ máy chính -> máy dựng

def collect(dirs: list[str], excludes: list[str] | None = None, root: Path | None = None) -> list[tuple[Path, str]]:
    """Mọi file dưới các thư mục/tệp `dirs` (tương đối so với gốc repo), bỏ NEVER và excludes. Trả (đường dẫn thật, rel posix)."""
    root = root or ROOT
    out: dict[str, Path] = {}
    for d in dirs:
        base = (root / d).resolve()
        try:
            base.relative_to(root.resolve())
        except ValueError:
            raise SystemExit(f"--dir phải nằm trong repo: {d}")
        if not base.exists():
            raise SystemExit(f"không thấy {d}")
        files = [base] if base.is_file() else [p for p in base.rglob("*") if p.is_file()]
        for p in files:
            rel = p.relative_to(root.resolve()).as_posix()
            if is_never(rel) or any(fnmatch.fnmatch(rel, e) or fnmatch.fnmatch(p.name, e) for e in (excludes or [])):
                continue
            out[rel] = p
    return [(out[r], r) for r in sorted(out)]


def remote_stat(host: str, rels: list[str], remote_dir: str = NODE_REPO, run=ssh) -> dict[str, tuple[int, str | None]]:
    """{rel: (size, sha256 hoặc None)} của các file đã có trên máy dựng. sha chỉ tính cho file nhỏ."""
    if not rels:
        return {}
    script = (f"cd ~/{remote_dir} 2>/dev/null || exit 0; xargs -d '\\n' -r stat -c '%s %n' 2>/dev/null | "
              f"while read -r sz name; do if [ \"$sz\" -lt {SMALL_FILE} ]; then h=$(sha256sum \"$name\" | cut -d' ' -f1); "
              f"else h=-; fi; printf '%s\\t%s\\t%s\\n' \"$sz\" \"$h\" \"$name\"; done")
    r = run(host, script, stdin="\n".join(rels) + "\n")
    res: dict[str, tuple[int, str | None]] = {}
    for line in r.stdout.splitlines():
        parts = line.split("\t", 2)
        if len(parts) == 3 and parts[0].isdigit():
            res[parts[2]] = (int(parts[0]), None if parts[1] == "-" else parts[1])
    return res


def select_changed(files: list[tuple[Path, str]], remote: dict[str, tuple[int, str | None]]) -> list[tuple[Path, str]]:
    """File cần gửi: chưa có, khác kích thước, hoặc (file nhỏ) khác sha256."""
    todo = []
    for p, rel in files:
        size = p.stat().st_size
        got = remote.get(rel)
        if got is None or got[0] != size or (size < SMALL_FILE and got[1] != sha256(p)):
            todo.append((p, rel))
    return todo


def push(host: str, files: list[tuple[Path, str]], dry: bool = False, remote_dir: str = NODE_REPO, run=ssh) -> list[tuple[Path, str]]:
    todo = select_changed(files, remote_stat(host, [r for _, r in files], remote_dir, run))
    mb = sum(p.stat().st_size for p, _ in todo) / 1e6
    print(f"đồng bộ: {len(files)} file, cần gửi {len(todo)} ({mb:.1f} MB){' [dry-run]' if dry else ''}", flush=True)
    if dry or not todo:
        return todo
    proc = subprocess.Popen(["ssh", *SSH_OPTS, host, f"mkdir -p ~/{shlex.quote(remote_dir)} && tar -xf - -C ~/{shlex.quote(remote_dir)}"], stdin=subprocess.PIPE)
    with tarfile.open(fileobj=proc.stdin, mode="w|") as tf:
        for p, rel in todo:
            tf.add(p, arcname=rel)
    proc.stdin.close()
    if proc.wait():
        raise SystemExit("tar/ssh lỗi khi gửi")
    return todo


def remote_glob(host: str, patterns: list[str], remote_dir: str = NODE_REPO, run=ssh) -> list[tuple[str, int]]:
    code = ("import glob,os,sys\nfor p in sys.argv[1:]:\n for f in glob.glob(p,recursive=True):\n"
            "  if os.path.isfile(f): print(os.path.getsize(f),f,sep='\\t')\n")
    quoted = " ".join(shlex.quote(p) for p in patterns)
    r = run(host, f"cd ~/{shlex.quote(remote_dir)} && python3 -c \"{code}\" {quoted}")
    out = []
    for line in r.stdout.splitlines():
        sz, _, name = line.partition("\t")
        if sz.isdigit() and name and ".." not in name.split("/") and not name.startswith("/") and not is_never(name):
            out.append((name, int(sz)))
    return out


def pull(host: str, patterns: list[str], overwrite: bool = False, remote_dir: str = NODE_REPO, run=ssh, root: Path | None = None) -> int:
    root = root or ROOT
    n = 0
    for rel, size in remote_glob(host, patterns, remote_dir, run):
        dst = root / rel
        if dst.exists() and dst.stat().st_size == size and not overwrite:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(dst.name + ".part")
        with open(tmp, "wb") as f:
            rc = subprocess.run(["ssh", *SSH_OPTS, host, f"cat ~/{shlex.quote(remote_dir + '/' + rel)}"], stdout=f).returncode
        if rc or tmp.stat().st_size != size:
            tmp.unlink(missing_ok=True)
            raise SystemExit(f"kéo {rel} lỗi")
        os.replace(tmp, dst)
        print(f"  kéo {rel} ({size/1e6:.1f} MB)", flush=True)
        n += 1
    return n


# ---------------------------------------------------------------- QA trên mac

QA_REMOTE = r"""set -e
f="$1"; w="$2"; mkdir -p "$w"; cd "$w"
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$f")
echo "$dur" > dur.txt
nice -n 10 ffmpeg -nostdin -hide_banner -nostats -threads 2 -i "$f" \
  -vf "blackdetect=d=2:pix_th=0.08" \
  -af "ebur128=peak=true,silencedetect=n=-50dB:d=2" -f null - 2> pass.log
rm -f g_*.jpg
for i in $(seq 0 15); do
  t=$(python3 -c "print(round($dur*($i+0.5)/16,2))")
  nice -n 10 ffmpeg -nostdin -hide_banner -loglevel error -threads 2 -ss "$t" -i "$f" -frames:v 1 -vf scale=480:-2 -y $(printf 'g_%02d.jpg' $i)
done
ffmpeg -nostdin -hide_banner -loglevel error -framerate 1 -i g_%02d.jpg -vf tile=4x4 -frames:v 1 -y grid.jpg
echo done
"""


def parse_qa(log: str, dur: float) -> dict:
    blacks = [{"start": float(s), "end": float(e)} for s, e in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)]
    sil = [{"start": float(s), "end": float(e)} for s, e in re.findall(r"silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+)", log)]
    summ = log[log.rfind("Summary:"):] if "Summary:" in log else ""

    def g(p):
        m = re.search(p, summ)
        return float(m.group(1)) if m else None
    return {"duration_s": dur, "blackdetect": blacks, "silencedetect": sil,
            "loudness": {"integrated_lufs": g(r"I:\s+(-?[\d.]+) LUFS"), "lra": g(r"LRA:\s+([\d.]+) LU"),
                         "true_peak_dbfs": g(r"Peak:\s+(-?[\d.]+) dBFS")}}


def scp_to(host: str, local: Path, remote_dir: str) -> None:
    r = subprocess.run(["scp", *SSH_OPTS, "-q", local.name, f"{host}:{remote_dir}/"], cwd=local.parent)
    if r.returncode:
        raise RuntimeError(f"gửi {local.name} lỗi")


def scp_from(host: str, remote_path: str, local_dir: Path) -> None:
    local_dir.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["scp", *SSH_OPTS, "-q", f"{host}:{remote_path}", "."], cwd=local_dir)
    if r.returncode:
        raise RuntimeError(f"lấy {remote_path} lỗi")


def qa_mp4(mp4: Path, host: str = MAC_HOST) -> Path:
    """Gửi mp4 lên mac, chạy blackdetect/loudness/silence + lưới 4x4, ghi <mp4 không đuôi>_qa/{report.json,grid.jpg,pass.log} cạnh file."""
    mp4 = mp4.resolve()
    if not mp4.is_file():
        raise SystemExit(f"không thấy {mp4}")
    key = hashlib.sha1(str(mp4).encode()).hexdigest()[:10]
    rdir = f"qa/{key}"
    t0 = time.time()
    ssh(host, f"mkdir -p ~/{rdir}", check=True)
    scp_to(host, mp4, rdir)
    r = ssh(host, f"bash -s -- \"$HOME\"/{shlex.quote(rdir + '/' + mp4.name)} \"$HOME\"/{rdir}/work", stdin=QA_REMOTE)
    if r.returncode:
        raise SystemExit("QA lỗi: " + r.stderr[-400:])
    out = mp4.with_name(mp4.stem + "_qa")
    scp_from(host, f"{rdir}/work/pass.log", out)
    scp_from(host, f"{rdir}/work/grid.jpg", out)
    dur = float(ssh(host, f"cat ~/{rdir}/work/dur.txt", check=True).stdout.strip())
    rep = parse_qa((out / "pass.log").read_text(encoding="utf-8", errors="replace"), dur)
    rep["elapsed_s"] = round(time.time() - t0)
    (out / "report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    ssh(host, f"rm -rf ~/{rdir}")      # chỉ thư mục tạm của chính lượt này
    return out


# ---------------------------------------------------------------- lưu trữ trên mac

def archive_dir(src: Path, team: str, host: str = MAC_HOST, root: str = MAC_ARCHIVE_ROOT) -> str:
    """Chép src -> <root>/<team>/<tên thư mục>/ qua tar, kiểm sha256 từng file ở bên kia. KHÔNG xoá gì ở máy chính."""
    src = src.resolve()
    if not src.is_dir():
        raise SystemExit(f"không thấy thư mục {src}")
    if not re.match(r"^[A-Za-z0-9._-]+$", team or ""):
        raise SystemExit("--team chỉ gồm chữ, số, . _ -")
    files = [(p, p.relative_to(src).as_posix()) for p in sorted(src.rglob("*")) if p.is_file()]
    files = [(p, r) for p, r in files if not is_never(r)]
    if not files:
        raise SystemExit("thư mục rỗng (hoặc chỉ có file bị cấm)")
    dest = f"{root}/{team}/{src.name}"
    ssh(host, f"mkdir -p {shlex.quote(dest)}", check=True)
    proc = subprocess.Popen(["ssh", *SSH_OPTS, host, f"tar -xf - -C {shlex.quote(dest)}"], stdin=subprocess.PIPE)
    sums = []
    with tarfile.open(fileobj=proc.stdin, mode="w|") as tf:
        for p, rel in files:
            tf.add(p, arcname=rel)
            sums.append(f"{sha256(p)}  {rel}")
    proc.stdin.close()
    if proc.wait():
        raise SystemExit("tar/ssh lỗi khi lưu")
    r = ssh(host, f"cd {shlex.quote(dest)} && sha256sum -c --quiet -", stdin="\n".join(sums) + "\n")
    if r.returncode:
        raise SystemExit("LỖI sha256 không khớp: " + (r.stdout + r.stderr)[-400:])
    ssh(host, f"cd {shlex.quote(dest)} && cat > .manifest.sha256", stdin="\n".join(sums) + "\n", check=True)
    return f"{dest} ({len(files)} file, sha256 khớp)"


# ---------------------------------------------------------------- ảnh Grok trên mac

def grok_images(md: Path, out_name: str, local_out: Path, host: str = MAC_HOST, wait: bool = True) -> None:
    if not re.match(r"^[A-Za-z0-9._-]+$", out_name):
        raise SystemExit("--out chỉ gồm chữ, số, . _ -")
    md = md.resolve()
    ssh(host, "mkdir -p ~/grokimg/queue", check=True)
    scp_to(host, md, "grokimg/queue")
    r = ssh(host, f"~/grokimg/run.sh {shlex.quote(out_name)} --md {shlex.quote(md.name)}", check=True)
    print(r.stdout.strip(), flush=True)
    if not wait:
        return
    for _ in range(720):   # tối đa 6 giờ, 30 giây một lần
        log = ssh(host, f"tail -n 3 ~/grokimg/{shlex.quote(out_name)}/run.log 2>/dev/null").stdout
        if "XONG:" in log or "DỪNG:" in log:
            print(log.strip(), flush=True)
            break
        time.sleep(30)
    local_out.mkdir(parents=True, exist_ok=True)
    names = ssh(host, f"cd ~/grokimg/{shlex.quote(out_name)} && ls -1 *.png *.jpg *.jpeg *.webp 2>/dev/null").stdout.split()
    for n in names:
        if not (local_out / n).exists():
            scp_from(host, f"grokimg/{out_name}/{n}", local_out)
    print(f"đã kéo {len(names)} ảnh vào {local_out}", flush=True)
