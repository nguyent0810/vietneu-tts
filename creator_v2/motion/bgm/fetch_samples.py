"""Tải thư viện mẫu âm thanh VSCO-2 Community Edition (CC0 1.0) vào output/music/_samples/vsco2ce (thư mục gitignored).

  python motion/bgm/fetch_samples.py            # tải phần còn thiếu, kiểm sha256 theo samples_manifest.json
  python motion/bgm/fetch_samples.py --init     # (người bảo trì) ghi sha256 vào manifest sau khi tải lần đầu

Nguồn: https://github.com/sgossner/VSCO-2-CE (commit ghim trong manifest). Không commit file mẫu.
"""
import argparse
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "samples_manifest.json"
SAMPLES_DIR = HERE.parents[1] / "output" / "music" / "_samples" / "vsco2ce"


def _url(m, path):
    return f"https://raw.githubusercontent.com/{m['repo']}/{m['commit']}/" + urllib.parse.quote(path)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _get(args):
    m, path, want = args
    dst = SAMPLES_DIR / path
    if dst.exists() and (not want or _sha(dst) == want):
        return path, _sha(dst), False
    dst.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(_url(m, path), timeout=120) as r:
        dst.write_bytes(r.read())
    got = _sha(dst)
    if want and got != want:
        dst.unlink()
        raise SystemExit(f"sha256 sai: {path}")
    return path, got, True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--init", action="store_true")
    a = ap.parse_args(argv)
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    files = m["files"]
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(_get, [(m, p, "" if a.init else h) for p, h in files.items()]))
    if a.init:
        m["files"] = {p: h for p, h, _ in res}
        MANIFEST.write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(res)} file ({sum(1 for r in res if r[2])} moi) -> output/music/_samples/vsco2ce")
    return 0


if __name__ == "__main__":
    sys.exit(main())
