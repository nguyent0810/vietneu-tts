"""Đẩy / kéo thư viện SFX qua kho Drive chung (rclone), dùng lại cơ chế của library/tools/assets.py.

    python motion/sfxlib/remote.py push [--group N | --all]       # tải lên file thiếu/khác, kiểm sha256 trên remote
    python motion/sfxlib/remote.py pull [--group N | --all] [--dest <thư mục>]   # kéo file thiếu về, kiểm sha256, chạy lại an toàn
    python motion/sfxlib/remote.py status                          # thiếu gì ở máy này

Cần biến môi trường ASSET_REMOTE (cùng remote rclone dùng cho ảnh/video chung), tuỳ chọn ASSET_REMOTE_ROOT. Không in giá trị.
Khoá trên remote: <remote_base>/sfx/ytal/<id>.wav (= `remote_path` trong catalog). Drive riêng của chủ kênh: không phát tán công khai.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "library" / "tools"))
from sfxlib import lookup, ytal_verify  # noqa: E402


def _assets():
    import assets
    return assets


def _select(cat: dict, group: int | None) -> list[dict]:
    return [e for e in cat["items"] if group is None or e["group"] == group]


def push(root: Path | None = None, group: int | None = None, catalog: dict | None = None) -> dict:
    A = _assets()
    cat = catalog or lookup.load_catalog()
    done, skipped = [], []
    for e in _select(cat, group):
        local = lookup.file_path(e, root)
        if not local.is_file():
            raise FileNotFoundError(f"thiếu file cục bộ: {e['id']}")
        if ytal_verify.sha256(local) != e["sha256"]:
            raise ValueError(f"sha256 cục bộ lệch catalog: {e['id']}")
        dest = A.remote_url(e["remote_path"])
        try:
            if A.remote_sha(dest) == e["sha256"]:
                skipped.append(e["id"]); continue
        except (subprocess.SubprocessError, ValueError, OSError):
            pass                                        # chưa có trên remote
        subprocess.run(["rclone", "copyto", str(local), dest], check=True, capture_output=True)
        if A.remote_sha(dest) != e["sha256"]:
            raise ValueError(f"sha256 trên remote lệch: {e['id']}")
        done.append(e["id"])
    return {"pushed": done, "already": skipped}


def pull(root: Path | None = None, group: int | None = None, catalog: dict | None = None) -> dict:
    A = _assets()
    cat = catalog or lookup.load_catalog()
    done, have = [], []
    for e in _select(cat, group):
        dst = lookup.file_path(e, root)
        if dst.is_file() and ytal_verify.sha256(dst) == e["sha256"]:
            have.append(e["id"]); continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(dst.suffix + ".part")
        try:
            subprocess.run(["rclone", "copyto", A.remote_url(e["remote_path"]), str(tmp)], check=True, capture_output=True)
            if ytal_verify.sha256(tmp) != e["sha256"]:
                raise ValueError(f"sha256 tải về lệch: {e['id']}")
            tmp.replace(dst)
        finally:
            if tmp.exists():
                tmp.unlink()
        done.append(e["id"])
    return {"pulled": done, "already": have}


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("push", "pull", "status"))
    ap.add_argument("--group", type=int)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dest", type=Path, help="thư mục sfx_lib (mặc định SFX_LIB_DIR hoặc output/sfx_lib)")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "status":
            r = ytal_verify.verify(a.dest)
            print(f"ok {len(r['ok'])} · thiếu {len(r['missing'])} · sai {len(r['bad'])}")
            return 0 if not (r["missing"] or r["bad"]) else 1
        r = (push if a.cmd == "push" else pull)(a.dest, a.group)
    except (ValueError, FileNotFoundError, subprocess.SubprocessError) as exc:
        print(f"lỗi: {exc}")
        return 1
    print({k: len(v) for k, v in r.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
