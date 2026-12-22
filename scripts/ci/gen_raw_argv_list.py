"""Sinh danh sách script "đọc `sys.argv` thô" cho hook `.claude/hooks/pretool_guard.py` (#978, bẫy 12).

    python scripts/ci/gen_raw_argv_list.py            # in danh sách ra stdout, không ghi
    python scripts/ci/gen_raw_argv_list.py --write    # ghi .claude/hooks/raw_argv_scripts.json
    python scripts/ci/gen_raw_argv_list.py --check    # thoát 1 nếu file đang commit lệch kết quả sinh lại

Soát mọi file .py trong creator_v2/scripts, creator_v2/motion, creator_v2/tools. Một file vào danh sách khi:
dùng `sys.argv` (hoặc `from sys import argv`), KHÔNG dùng argparse/optparse/click/typer, KHÔNG nhắc chuỗi
"-h" hay "--help" (tự xử lý) và KHÔNG gọi `factory.safe_cli` (lớp chặn của #978). Chỉ đọc mã, không chạy script nào.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCAN_DIRS = ("creator_v2/scripts", "creator_v2/motion", "creator_v2/tools")
SKIP_DIRS = {"__pycache__", "node_modules", "tests", "output", ".venv", "venv", ".git"}
OUT = REPO / ".claude" / "hooks" / "raw_argv_scripts.json"
ARG_LIBS = {"argparse", "optparse", "click", "typer"}


def is_raw_argv(source: str) -> bool:
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return False
    uses_argv = uses_lib = handles_help = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr == "argv" and isinstance(node.value, ast.Name) \
                and node.value.id == "sys":
            uses_argv = True
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod == "sys" and any(a.name == "argv" for a in node.names):
                uses_argv = True
            if mod.split(".")[0] in ARG_LIBS or mod.endswith("safe_cli") \
                    or any(a.name == "safe_cli" for a in node.names):
                uses_lib = True
        elif isinstance(node, ast.Import):
            if any(a.name.split(".")[0] in ARG_LIBS or a.name.endswith("safe_cli") for a in node.names):
                uses_lib = True
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in ("-h", "--help"):
            handles_help = True
    return uses_argv and not uses_lib and not handles_help


def generate(repo: Path = REPO) -> list[str]:
    found: list[str] = []
    for rel in SCAN_DIRS:
        root = repo / rel
        if not root.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for name in sorted(filenames):
                if not name.endswith(".py"):
                    continue
                path = Path(dirpath) / name
                try:
                    source = path.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
                if is_raw_argv(source):
                    found.append(path.relative_to(repo).as_posix())
    return sorted(found)


def render(scripts: list[str]) -> str:
    data = {"generated_by": "scripts/ci/gen_raw_argv_list.py", "scripts": scripts}
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="ghi .claude/hooks/raw_argv_scripts.json")
    ap.add_argument("--check", action="store_true", help="thoát 1 nếu file đang commit lệch")
    args = ap.parse_args(argv)
    text = render(generate())
    if args.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8", newline="\n")
        print(f"đã ghi {OUT.relative_to(REPO).as_posix()}", file=sys.stderr)
        return 0
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current.replace("\r\n", "\n") != text:
            print("raw_argv_scripts.json lệch kết quả sinh lại; chạy với --write.", file=sys.stderr)
            return 1
        return 0
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
