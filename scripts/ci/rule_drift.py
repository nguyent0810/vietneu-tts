#!/usr/bin/env python3
"""Bộ kiểm lệch luật (chỉ đọc): tìm trong các file luật vào cửa những câu mà sổ quyết định đã thay.

Nguồn cụm từ: `docs/ops/luat-da-thay.json`. Mỗi mục có `id`, `ngay`, `muc_so` (mục của
`docs/ops/quyet-dinh-chu-kenh.md`), `pham_vi`, `tom_tat` và `mau` (biểu thức chính quy, khớp trên
MỘT dòng, không phân biệt hoa thường). Bộ kiểm không đổi gì, chỉ in: file, số dòng, id, ngày và
mục của quyết định đang có hiệu lực. Không in nội dung dòng.

File được quét: `CLAUDE.md` và `AGENTS.md` ở gốc, `creator_v2/CLAUDE.md`, `creator_v2/AGENTS.md`,
`creator_v2/README.md`, `creator_v2/docs/pm/model-routing.md`, mọi `.claude/skills/**/SKILL.md`.

Bỏ qua: thư mục tên `archive`; mục "9. Đã thay thế" (đến heading cùng cấp kế tiếp); dòng có chú
thích `rule-drift: ok` (giữ câu lịch sử có chủ ý).

Phạm vi: skill có dòng `> Phạm vi: ...` ngay sau frontmatter mà chỉ nêu FS, BUD, VSD thì chỉ áp các
mục có `pham_vi` là `chung`. Sổ quyết định này là của MIM/CK/CL nên mục `mim_ck_cl` không áp cho
skill của kênh khác.

Mã thoát: luôn 0. Với `--strict`: 1 nếu có chỗ khớp, 2 nếu file mẫu hỏng hoặc thiếu.

    python scripts/ci/rule_drift.py
    python scripts/ci/rule_drift.py --json
    python scripts/ci/rule_drift.py --strict
    python scripts/ci/rule_drift.py --root <thư mục gốc khác>
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[2]
PATTERN_FILE = "docs/ops/luat-da-thay.json"
FIXED_FILES = (
    "CLAUDE.md",
    "AGENTS.md",
    "creator_v2/CLAUDE.md",
    "creator_v2/AGENTS.md",
    "creator_v2/README.md",
    "creator_v2/docs/pm/model-routing.md",
)
SKILL_GLOB = ".claude/skills"
REQUIRED = ("id", "ngay", "muc_so", "pham_vi", "tom_tat", "mau")
SCOPES = ("chung", "mim_ck_cl")
OK_MARK = re.compile(r"rule-drift:\s*ok", re.I)
H9_RE = re.compile(r"^(#+)\s*9\.\s*Đã thay thế", re.I)
HEAD_RE = re.compile(r"^(#+)\s")
SCOPE_RE = re.compile(r"^>\s*Phạm vi:\s*(.*)$")


class PatternError(Exception):
    """File mẫu thiếu hoặc hỏng."""


def load_rules(root: Path) -> list[dict]:
    path = root / PATTERN_FILE
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PatternError(f"không đọc được {PATTERN_FILE}: {exc.strerror or exc}") from exc
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise PatternError(f"{PATTERN_FILE} không phải JSON hợp lệ: {exc}") from exc
    items = data.get("muc") if isinstance(data, dict) else None
    if not isinstance(items, list) or not items:
        raise PatternError(f"{PATTERN_FILE} cần khoá 'muc' là danh sách không rỗng")
    rules: list[dict] = []
    seen: set[str] = set()
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            raise PatternError(f"{PATTERN_FILE}: mục #{i + 1} không phải đối tượng")
        for key in REQUIRED:
            if key not in item or item[key] in ("", None, []):
                raise PatternError(f"{PATTERN_FILE}: mục #{i + 1} thiếu trường '{key}'")
        if item["pham_vi"] not in SCOPES:
            raise PatternError(f"{PATTERN_FILE}: mục '{item['id']}' có pham_vi lạ (chỉ nhận {', '.join(SCOPES)})")
        if item["id"] in seen:
            raise PatternError(f"{PATTERN_FILE}: id '{item['id']}' bị trùng")
        seen.add(item["id"])
        if not isinstance(item["mau"], list):
            raise PatternError(f"{PATTERN_FILE}: mục '{item['id']}' có 'mau' không phải danh sách")
        compiled = []
        for pat in item["mau"]:
            try:
                compiled.append(re.compile(pat, re.I))
            except (re.error, TypeError) as exc:
                raise PatternError(f"{PATTERN_FILE}: mục '{item['id']}' có mẫu không biên dịch được ({exc})") from exc
        rules.append({**item, "_re": compiled})
    return rules


def target_files(root: Path) -> list[Path]:
    out: list[Path] = []
    for rel in FIXED_FILES:
        p = root / rel
        if p.is_file():
            out.append(p)
    skills = root / SKILL_GLOB
    if skills.is_dir():
        out.extend(sorted(skills.rglob("SKILL.md")))
    return [p for p in out if "archive" not in p.relative_to(root).parts]


def skill_scope(lines: list[str]) -> str:
    """'chung' nếu skill chỉ nêu FS/BUD/VSD; 'tat_ca' trong mọi trường hợp khác (kể cả không có dòng phạm vi)."""
    idx = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                idx = j + 1
                break
    for line in lines[idx:idx + 8]:
        m = SCOPE_RE.match(line.strip())
        if m:
            text = m.group(1)
            other = re.search(r"\b(MIM|CK|CL)\b|mọi kênh", text)
            mine = re.search(r"\b(FS|BUD|VSD)\b", text)
            return "chung" if mine and not other else "tat_ca"
    return "tat_ca"


def scan_file(path: Path, root: Path, rules: list[dict]) -> list[dict]:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    rel = path.relative_to(root).as_posix()
    only_common = path.name == "SKILL.md" and skill_scope(lines) == "chung"
    active = [r for r in rules if not only_common or r["pham_vi"] == "chung"]
    found: list[dict] = []
    skip_level: int | None = None
    for no, line in enumerate(lines, 1):
        h = HEAD_RE.match(line)
        if h:
            level = len(h.group(1))
            if skip_level is not None and level <= skip_level:
                skip_level = None
            if H9_RE.match(line):
                skip_level = level
                continue
        if skip_level is not None or OK_MARK.search(line):
            continue
        for r in active:
            if any(p.search(line) for p in r["_re"]):
                found.append({
                    "file": rel, "dong": no, "id": r["id"], "ngay": r["ngay"],
                    "muc_so": r["muc_so"], "tom_tat": r["tom_tat"],
                })
    return found


def run(root: Path) -> list[dict]:
    rules = load_rules(root)
    found: list[dict] = []
    for path in target_files(root):
        found.extend(scan_file(path, root, rules))
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Tìm câu luật đã bị sổ quyết định thay (chỉ đọc).")
    ap.add_argument("--root", default=str(DEFAULT_ROOT), help="thư mục gốc repo (mặc định: gốc của script)")
    ap.add_argument("--json", action="store_true", help="in kết quả dạng JSON")
    ap.add_argument("--strict", action="store_true", help="thoát 1 nếu có chỗ khớp, 2 nếu file mẫu hỏng")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        found = run(root)
    except PatternError as exc:
        print(f"rule_drift: lỗi file mẫu: {exc}", file=sys.stderr)
        if args.json:
            print(json.dumps({"loi": str(exc), "khop": []}, ensure_ascii=False))
        return 2 if args.strict else 0
    if args.json:
        print(json.dumps({"loi": None, "khop": found}, ensure_ascii=False, indent=2))
    elif not found:
        print("rule_drift: sạch, không có câu luật nào đã bị sổ quyết định thay.")
    else:
        print(f"rule_drift: {len(found)} chỗ còn chứa câu mà sổ quyết định ghi là đã được thay:")
        for f in found:
            print(f"  {f['file']}:{f['dong']}  [{f['id']}]  hiệu lực {f['ngay']}, mục {f['muc_so']} của docs/ops/quyet-dinh-chu-kenh.md")
            print(f"      {f['tom_tat']}")
        print("Đối chiếu với sổ: sửa bản chép cho khớp (chữ của file luật thì chủ kênh duyệt), hoặc hỏi chủ kênh khi sổ chưa nói rõ. "
              "Dòng cố ý giữ làm lịch sử: thêm chú thích 'rule-drift: ok'.")
    return 1 if (args.strict and found) else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
