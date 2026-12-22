"""Đóng ảnh của bot tạo ảnh (GrokBot...) thành một lô kho chung (#650) để `assets.py shared-import`.

Bot lưu ảnh phẳng trong một thư mục, tên file có tiền tố kênh (`fs_congiap_0001.png`, `bud_c001_quan_am.png`...).
Script này chép ảnh vào `<đích>/<lô>/<kênh>/<file>`, tính sha256/kích thước, gắn nhãn `{core, domain}` và prompt
từ file CSV prompt (cột `file, channel, group, tags, prompt`), rồi ghi `<đích>/<lô>/manifest.jsonl`.

    python library/tools/pack_bot_batch.py <thư mục ảnh bot> --batch grok20261223 --prompts all_prompts.csv \
        --out ~/Downloads/lib_ai [--drop 048,099] [--retag 003=tang_si,khat_thuc]
    python library/tools/assets.py shared-import ~/Downloads/lib_ai/grok20261223

Lead soát ảnh trước (tờ ảnh), ghi số ảnh hỏng vào `--drop`. Ảnh không có dòng trong CSV vẫn được nhận (nhãn theo
tên file), nhưng in cảnh báo. Không xoá ảnh nguồn.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

CHANNELS = {"fs", "bud", "vsd", "mim", "ck", "cl", "chung"}
CORE = {"fs": "phong_thuy", "bud": "phat_giao", "vsd": "van_su_dia", "mim": "cong_nghe", "ck": "tien_bac",
        "cl": "toi_pham", "chung": "minh_hoa_chung"}
_LICENSE_BASE = {
    "name": "AI Generated (GrokBot: ChatGPT/Grok)",
    "type": "AI Generated (Internal License)",
    "commercial_allowed": True,
    "thuong_mai": True,
    "attribution_required": False,
    "attribution_text": None,
    "basis": "tool_tos",
    "basis_ref": "chủ kênh tạo bằng bot của mình; điều khoản công cụ cho người dùng quyền dùng ảnh đầu ra",
    "url": None,
}
LICENSE = _LICENSE_BASE
TOOLS = {
    "grokbot": {"license": LICENSE, "source_type": "grokbot"},
    "codex": {
        "license": {**_LICENSE_BASE, "name": "AI Generated (Codex image tool)",
                    "basis_ref": "chủ kênh tạo bằng công cụ ảnh của Codex/OpenAI; điều khoản cho người dùng quyền dùng ảnh đầu ra"},
        "source_type": "codex_image",
    },
}


def load_prompts(path: Path | None) -> dict[str, dict]:
    """Đọc CSV prompt (file, channel, group, tags, prompt) hoặc file .md dạng `N. \\`tên.png\\` — prompt`."""
    if not path:
        return {}
    out: dict[str, dict] = {}
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if (row.get("file") or "").strip():
                    out[Path(row["file"].strip()).stem] = row
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\d+\. `([^`]+)\.(?:png|jpe?g|webp)` — (.*)$", line.strip(), re.I)
        if m:
            out[m.group(1)] = {"prompt": m.group(2)}
    return out


def channel_of(stem: str) -> str:
    ch, sep, rest = stem.partition("_")
    if ch not in CHANNELS or not sep or not rest:
        raise ValueError(f"không đọc được kênh từ tên file {stem!r} (cần tiền tố {'/'.join(sorted(CHANNELS))} + _)")
    return ch


def number_of(stem: str) -> str:
    """Số thứ tự trong tên: `bud_c048_quan_am` -> 048, `fs_congiap_0001` -> 0001."""
    for pat in (r"_c(\d{3,4})(?:_|$)", r"_(\d{3,4})$"):
        m = re.search(pat, stem)
        if m:
            return m.group(1)
    nums = re.findall(r"(?<!\d)\d{3,4}(?!\d)", stem)
    return nums[-1] if nums else stem


def tags_for(stem: str, ch: str, row: dict | None, retag: list[str] | None) -> dict:
    def clean(ts):
        return sorted({t.strip().replace(" ", "_") for t in ts if t and t.strip() and t.strip() not in CHANNELS and t.strip() != "ai"})
    if retag:
        domain = clean(retag)
    else:
        raw = []
        if row and row.get("tags"):
            raw += row["tags"].split(",")
        if row and (row.get("group") or "").strip():
            raw.append(row["group"])
        domain = clean(raw)
        if not domain:  # theo tên file: bud_c001_phat_thich_ca -> phat_thich_ca
            domain = clean([re.sub(r"^c?\d+_|_\d+$", "", stem.split("_", 1)[1]) or stem])
    return {"core": [CORE[ch], "ai"], "domain": domain}


def pack(src: Path, batch: str, out: Path, prompts: dict[str, dict], drop: set[str],
         retag: dict[str, list[str]], tool: str = "grokbot") -> dict:
    from PIL import Image

    if tool not in TOOLS:
        raise ValueError(f"--tool không hợp lệ {tool!r}: chọn {sorted(TOOLS)}")
    cfg = TOOLS[tool]
    dest = out / batch
    rows, dropped, missing_prompt, duplicates, seen, used = [], [], [], [], set(), set()
    for f in sorted(src.iterdir()):
        if not f.is_file() or f.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp") or f.name.startswith("."):
            continue
        stem = f.stem
        num = number_of(stem)
        ch = channel_of(stem)
        if num in drop or stem in drop:
            used.add(num if num in drop else stem)
            dropped.append(f.name)
            (dest / ch / f.name).unlink(missing_ok=True)  # bỏ bản đã chép ở lần đóng trước
            continue
        target = dest / ch / f.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, target)
        data = target.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        if sha in seen:
            target.unlink()
            duplicates.append(f.name)
            continue
        seen.add(sha)
        with Image.open(target) as im:
            w, h = im.size
        row = prompts.get(stem)
        used.update(k for k in (stem, num) if k in retag)
        if row is None:
            missing_prompt.append(f.name)
        rows.append({
            "asset_id": sha[:16], "sha256": sha, "kind": "img", "byte": len(data), "w": w, "h": h,
            "pham_vi": ch, "tags": tags_for(stem, ch, row, retag.get(stem) or retag.get(num)),
            "source": {"type": cfg["source_type"], "ref": f"{batch}/{ch}/{f.name}", "tool": tool, "batch": batch},
            "license": dict(cfg["license"]), "ai_generated": True, "prompt": (row or {}).get("prompt", ""),
            "file": f"{ch}/{f.name}",
        })
    unmatched = sorted((set(drop) | set(retag)) - used)
    if unmatched:
        raise ValueError(f"--drop/--retag không khớp ảnh nào: {unmatched}")
    dest.mkdir(parents=True, exist_ok=True)
    with (dest / "manifest.jsonl").open("w", encoding="utf-8") as o:
        for r in rows:
            o.write(json.dumps(r, ensure_ascii=False) + "\n")
    return {"batch": batch, "dir": str(dest), "packed": len(rows), "dropped": dropped,
            "missing_prompt": missing_prompt, "duplicates": duplicates}


def parse_retag(values: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in values:
        num, sep, tags = v.partition("=")
        tag_list = [t.strip() for t in tags.split(",") if t.strip()]
        if not sep or not num.strip() or not tag_list:
            raise ValueError(f"--retag sai cú pháp {v!r}: cần <số hoặc tên>=nhãn1,nhãn2")
        out[num.strip()] = tag_list
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Đóng ảnh bot thành lô kho chung cho shared-import")
    ap.add_argument("src", type=Path, help="thư mục ảnh bot (phẳng)")
    ap.add_argument("--batch", required=True, help="tên lô, vd grok20261223")
    ap.add_argument("--out", type=Path, required=True, help="thư mục chứa các lô (vd ~/Downloads/lib_ai)")
    ap.add_argument("--prompts", type=Path, help="CSV prompt (file,channel,group,tags,prompt) hoặc file .md")
    ap.add_argument("--drop", default="", help="số thứ tự hoặc tên ảnh hỏng, phân cách dấu phẩy")
    ap.add_argument("--tool", choices=sorted(TOOLS), default="grokbot", help="công cụ tạo ảnh (quyết định license/source)")
    ap.add_argument("--retag", action="append", default=[], help="số=nhãn1,nhãn2 (thay nhãn domain)")
    a = ap.parse_args(argv)
    res = pack(a.src.expanduser(), a.batch, a.out.expanduser(), load_prompts(a.prompts.expanduser() if a.prompts else None),
               {d.strip() for d in a.drop.split(",") if d.strip()}, parse_retag(a.retag), a.tool)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if res["missing_prompt"]:
        print(f"CẢNH BÁO: {len(res['missing_prompt'])} ảnh không có prompt trong file prompt", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
