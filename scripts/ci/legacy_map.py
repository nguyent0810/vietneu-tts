#!/usr/bin/env python3
"""Bảng "module đang dùng / mã đời trước" của các file .py ở gốc repo (phân tích tĩnh).

    python scripts/ci/legacy_map.py                 # in bảng markdown ra màn hình
    python scripts/ci/legacy_map.py --out file.md   # ghi ra file
    python scripts/ci/legacy_map.py --root DIR      # phân tích repo ở DIR (mặc định: repo chứa script này)

Cách làm: lấy các điểm vào đang dùng (Makefile, deploy/, .github/, pipelines/, tools/,
docs/ops/, .claude/skills/, scripts/), tìm module gốc nào được gọi tên ở đó (`import x`,
`python x.py`, `-m x`, chuỗi "x.py"), rồi đi theo đồ thị import giữa các module gốc.
Module không với tới được là "chưa thấy dùng". Đây là phân tích TĨNH: không thấy được
nạp động (importlib, tên ghép chuỗi) hay lệnh gõ tay trong phiên của Lead. Kết quả là
danh sách để rà, không phải kết luận xoá. Script chỉ đọc file, không sửa gì.
"""
from __future__ import annotations

import argparse
import ast
import os
import re
import subprocess
import sys
import warnings
from collections import defaultdict
from pathlib import Path

ENTRY_ITEMS = ("Makefile", "deploy", ".github", "pipelines", "tools", "docs/ops", ".claude/skills", "scripts")
SKIP_PARTS = ("node_modules", ".git", "__pycache__", ".venv")
TEXT_SUFFIXES = {".py", ".md", ".yml", ".yaml", ".sh", ".ps1", ".service", ".toml", ".txt", ".json", ".env", ".example", ".cfg", ".plist", ""}


def list_files(root: Path) -> list[str]:
    """File của repo (đường dẫn tương đối, dấu /). Ưu tiên `git ls-files`; không có git thì duyệt thư mục."""
    try:
        out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True)
        return [l for l in out.stdout.splitlines() if l.strip()]
    except (OSError, subprocess.CalledProcessError):
        found: list[str] = []
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d not in SKIP_PARTS]
            for f in fn:
                found.append(Path(dp, f).relative_to(root).as_posix())
        return found


def read_text(root: Path, rel: str) -> str:
    try:
        return (root / rel).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def py_imports(text: str) -> set[str]:
    """Tên module cấp 1 được import (kể cả trong hàm). Lỗi cú pháp thì trả rỗng."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return set()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names


def refs_in_text(text: str, mods: set[str]) -> set[str]:
    """Module gốc được gọi tên trong text: `x.py`, `-m x`, `python x`."""
    found = set()
    for m in re.finditer(r"\b([A-Za-z_][\w]*)\.py\b", text):
        if m.group(1) in mods:
            found.add(m.group(1))
    for m in re.finditer(r"-m\s+([A-Za-z_][\w]*)\b", text):
        if m.group(1) in mods:
            found.add(m.group(1))
    return found


def is_entry(rel: str) -> bool:
    return any(rel == item or rel.startswith(item + "/") for item in ENTRY_ITEMS)


def analyze(root: Path) -> dict:
    files = list_files(root)
    # File test_*.py nằm phẳng ở gốc là test, không phải module: tính riêng ở phần test.
    root_mods = {f[:-3] for f in files if f.endswith(".py") and "/" not in f and not f.startswith("test_")}
    # Đồ thị giữa các module gốc.
    edges: dict[str, set[str]] = {}
    lines: dict[str, int] = {}
    for m in sorted(root_mods):
        text = read_text(root, m + ".py")
        lines[m] = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
        edges[m] = ((py_imports(text) | refs_in_text(text, root_mods)) & root_mods) - {m}
    # Điểm vào: module gốc được gọi tên từ file thuộc ENTRY_ITEMS.
    entry_refs: dict[str, set[str]] = defaultdict(set)
    for rel in files:
        if not is_entry(rel) or Path(rel).suffix not in TEXT_SUFFIXES or any(p in rel.split("/") for p in SKIP_PARTS):
            continue
        text = read_text(root, rel)
        names = refs_in_text(text, root_mods)
        if rel.endswith(".py"):
            names |= py_imports(text) & root_mods
        for n in names:
            entry_refs[n].add(rel.split("/")[0] if rel != "Makefile" else "Makefile")
    live: set[str] = set()
    stack = list(entry_refs)
    while stack:
        cur = stack.pop()
        if cur in live:
            continue
        live.add(cur)
        stack.extend(edges.get(cur, ()))
    legacy = root_mods - live
    # Test ở tests/ (gốc): phân loại theo module gốc mà nó import.
    tests = {"live": [], "legacy": [], "other": []}
    test_lines = {"live": 0, "legacy": 0, "other": 0}
    for rel in files:
        flat_test = rel.startswith("test_") and rel.endswith(".py") and "/" not in rel
        if not (flat_test or (rel.startswith("tests/") and rel.endswith(".py") and rel.count("/") == 1)):
            continue
        text = read_text(root, rel)
        used = (py_imports(text) | refs_in_text(text, root_mods)) & root_mods
        if not used:
            kind = "other"
        elif used <= legacy:
            kind = "legacy"
        else:
            kind = "live"
        tests[kind].append(rel)
        test_lines[kind] += text.count("\n")
    return {
        "root_mods": root_mods, "live": live, "legacy": legacy, "lines": lines,
        "entry_refs": entry_refs, "tests": tests, "test_lines": test_lines,
    }


def cluster(name: str) -> str:
    return name.split("_")[0] + "_*" if "_" in name else name


def render(res: dict) -> str:
    live, legacy, lines = res["live"], res["legacy"], res["lines"]
    total = lambda s: sum(lines[m] for m in s)  # noqa: E731
    out = [
        "# Bản đồ mã đời trước (phân tích tĩnh)",
        "",
        f"Tổng cộng {len(res['root_mods'])} module `.py` ở gốc repo. Với tới được từ điểm vào đang dùng: "
        f"{len(live)} module ({total(live)} dòng). Chưa thấy dùng: {len(legacy)} module ({total(legacy)} dòng).",
        "",
        "Đây là phân tích tĩnh từ đồ thị import, **chưa phải kết luận xoá**. Không thấy được nạp động "
        "(`importlib`, tên ghép chuỗi), lệnh gõ tay, hay module chỉ được `creator_v2/` gọi. Mỗi module phải được "
        "Lead kênh liên quan xác nhận trước khi tách job test hay đụng tới.",
        "",
        "Điểm vào dùng để xuất phát: " + ", ".join(f"`{i}`" for i in ENTRY_ITEMS) + ".",
        "",
        "## Chưa thấy dùng, theo cụm tên",
        "",
        "| Cụm | Số module | Số dòng | Module |",
        "|---|---:|---:|---|",
    ]
    groups: dict[str, list[str]] = defaultdict(list)
    for m in sorted(legacy):
        groups[cluster(m)].append(m)
    for g, mods in sorted(groups.items(), key=lambda kv: -sum(lines[m] for m in kv[1])):
        out.append(f"| `{g}` | {len(mods)} | {sum(lines[m] for m in mods)} | " + ", ".join(f"`{m}`" for m in mods) + " |")
    weak = sorted(m for m in live if res["entry_refs"].get(m) and set(res["entry_refs"][m]) <= {"tools", "scripts"})
    indirect = sorted(m for m in live if not res["entry_refs"].get(m))
    out += [
        "", "## Đang dùng nhưng bằng chứng yếu (nên soát tay trước)", "",
        f"- {len(weak)} module chỉ được `tools/` hoặc `scripts/` gọi tên, không có Makefile, deploy, workflow, "
        "pipelines, runbook hay skill nào nhắc: " + (", ".join(f"`{m}`" for m in weak) or "(không có)"),
        f"- {len(indirect)} module không được điểm vào nào gọi trực tiếp, chỉ với tới nhờ import của module khác: "
        + (", ".join(f"`{m}`" for m in indirect) or "(không có)"),
    ]
    out += ["", "## Đang dùng", "", "| Module | Số dòng | Được gọi từ |", "|---|---:|---|"]
    for m in sorted(live):
        src = ", ".join(sorted(res["entry_refs"].get(m, ()))) or "qua import của module khác"
        out.append(f"| `{m}` | {lines[m]} | {src} |")
    t, tl = res["tests"], res["test_lines"]
    out += [
        "", "## Test ở gốc repo (`tests/` và `test_*.py` phẳng) theo module nó import", "",
        "| Loại | Số file | Số dòng |", "|---|---:|---:|",
        f"| Chỉ import mã chưa thấy dùng | {len(t['legacy'])} | {tl['legacy']} |",
        f"| Import ít nhất một module đang dùng | {len(t['live'])} | {tl['live']} |",
        f"| Không import module gốc nào | {len(t['other'])} | {tl['other']} |",
        "", "### Test chỉ import mã chưa thấy dùng", "",
    ]
    out += [f"- `{r}`" for r in sorted(t["legacy"])] or ["(không có)"]
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Bảng module đang dùng / mã đời trước (phân tích tĩnh, chỉ đọc).")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--out", help="ghi ra file thay vì in màn hình")
    args = ap.parse_args(argv)
    md = render(analyze(Path(args.root).resolve()))
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
        print(f"đã ghi {args.out}")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass
    sys.exit(main(sys.argv[1:]))
