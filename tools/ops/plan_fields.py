"""Cổng 5 trường plan cho Long MỚI của FS/BUD — port từ creator_v2/motion/long/plan_fields.py (#672).

Năm trường: dạng, khuôn (có thể kèm mã thử nghiệm H<số>), cụm cầu, lăng kính, bằng chứng cầu. Nhận một trong hai nơi
(gộp lại, trường nào có ở một nơi là đủ):
  * `row["plan_fields"] = {"dang","khuon","cum_cau","lang_kinh","bang_chung_cau"}` trong plan_*.json;
  * 5 dòng trong <thư mục plan>/research/<id>/plan.md (`dạng: ...`, cho phép gạch đầu dòng / in đậm).
Chỉ chặn RENDER (hf_batch_render.render_one). Chỉ đọc: không sửa row, không đụng khoá chương hay chữ ký engine.
Được miễn: id trong library/long_legacy_ids.json (tools/ops/make_long_legacy.py), đã có out/<id>.mp4, đã có trong
uploaded.json, hoặc row không đến từ một thư mục plan (thư mục cha của out/ không có plan_*.json).
Bỏ qua có chủ đích: --skip-plan-fields "<lý do>".

    python tools/ops/plan_fields.py <id> [thư_mục_plan]      # mã thoát 1 nếu thiếu
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEGACY = ROOT / "library" / "long_legacy_ids.json"
FIELDS = ("dạng", "khuôn", "cụm cầu", "lăng kính", "bằng chứng cầu")
ROW_KEYS = {"dang": "dạng", "khuon": "khuôn", "cum_cau": "cụm cầu", "lang_kinh": "lăng kính",
            "bang_chung_cau": "bằng chứng cầu"}
FLAG = "--skip-plan-fields"
_EXPERIMENT = re.compile(r"\bH\d+\b")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip().lower()


def parse(text: str) -> dict[str, str]:
    """Trả {trường: giá trị} cho các trường có mặt VÀ không rỗng trong plan.md."""
    found: dict[str, str] = {}
    for line in unicodedata.normalize("NFC", text).splitlines():
        m = re.match(r"^\s*(?:[-*+]\s+)?(?:\*\*|__)?\s*([^:*_]+?)\s*(?::\s*(?:\*\*|__)|(?:\*\*|__)\s*:|:)\s*(.*)$", line)
        if not m:
            continue
        key, val = _norm(m.group(1)), m.group(2).strip().strip("*_").strip()
        if key in FIELDS and val and key not in found:
            found[key] = val
    return found


def missing(text: str) -> list[str]:
    got = parse(text)
    return [f for f in FIELDS if f not in got]


def row_fields(row: dict) -> dict[str, str]:
    """{trường: giá trị} từ row["plan_fields"] (khoá không dấu), bỏ giá trị rỗng / không phải chuỗi."""
    pf = row.get("plan_fields")
    if not isinstance(pf, dict):
        return {}
    return {ROW_KEYS[k]: v.strip() for k, v in pf.items() if k in ROW_KEYS and isinstance(v, str) and v.strip()}


def experiment_code(fields: dict[str, str]) -> str | None:
    m = _EXPERIMENT.search(fields.get("khuôn", ""))
    return m.group(0) if m else None


def legacy_ids(path: Path | None = None) -> set[str]:
    path = path or LEGACY
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {x for x in data if isinstance(x, str)} if isinstance(data, list) else set()


def applies(row: dict, out_dir: Path) -> bool:
    """Cổng chỉ xét Long FS/BUD lấy từ một thư mục plan thật (cha của out/ có plan_*.json)."""
    return (row.get("lane") == "long" and row.get("series") in ("fs", "bud")
            and any(Path(out_dir).parent.glob("plan_*.json")))


def exempt_reason(row: dict, out_dir: Path, legacy_path: Path | None = None) -> str | None:
    """Lý do được miễn (None = Long mới, phải đủ trường)."""
    rid, out_dir = str(row.get("id")), Path(out_dir)
    if not applies(row, out_dir):
        return "không phải Long FS/BUD trong thư mục plan"
    if rid in legacy_ids(legacy_path):
        return "id nằm trong library/long_legacy_ids.json"
    if (out_dir / f"{rid}.mp4").is_file():
        return "đã có mp4 trong out/"
    try:
        ledger = json.loads((out_dir.parent / "uploaded.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):   # sổ thiếu/hỏng: không coi là đã đăng
        ledger = {}
    if isinstance(ledger, dict) and rid in ledger:
        return "đã có trong uploaded.json"
    return None


def fields_for(row: dict, out_dir: Path) -> dict[str, str]:
    got = {}
    md = Path(out_dir).parent / "research" / str(row.get("id")) / "plan.md"
    if md.is_file():
        got.update(parse(md.read_text(encoding="utf-8")))
    got.update(row_fields(row))
    return got


def problems(row: dict, out_dir: Path, legacy_path: Path | None = None) -> list[str]:
    """Danh sách trường thiếu (rỗng = đạt hoặc được miễn)."""
    if exempt_reason(row, out_dir, legacy_path):
        return []
    got = fields_for(row, out_dir)
    return [f for f in FIELDS if f not in got]


def block_reason(row: dict, out_dir: Path, skip_reason: str | None = None, legacy_path: Path | None = None) -> str | None:
    """None = được render (đủ trường / được miễn / bỏ qua có lý do -- khi đó in cảnh báo). Chuỗi = lý do dừng."""
    miss = problems(row, out_dir, legacy_path)
    if not miss:
        return None
    rid = row.get("id")
    if skip_reason:
        print(f"    CẢNH BÁO: {FLAG} ({skip_reason}) bỏ qua cổng plan cho {rid}: thiếu " + ", ".join(miss), flush=True)
        return None
    keys = ", ".join(k for k, v in ROW_KEYS.items() if v in miss)
    return (f"plan thiếu trường bắt buộc của Long mới (#672): {', '.join(miss)} -- thêm dòng `<trường>: ...` vào "
            f"research/{rid}/plan.md hoặc khoá plan_fields ({keys}) trong plan JSON; hoặc {FLAG} \"<lý do>\" (PO cho phép)")


def clean_reason(value: str | None) -> str | None:
    """None = không dùng cờ; chuỗi rỗng -> ValueError (bắt buộc có lý do)."""
    if value is None:
        return None
    if not str(value).strip():
        raise ValueError(f'{FLAG} cần lý do: {FLAG} "<lý do>"')
    return str(value).strip()


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        return 2
    plan_dir = Path(argv[1]) if len(argv) > 1 else ROOT / "output" / "cl_staging" / "long"
    row = None
    for f in sorted(plan_dir.glob("plan_*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):   # một file plan hỏng không được chặn việc kiểm id khác
            print(f"  (bỏ qua, không đọc được) {f.name}", file=sys.stderr)
            continue
        row = next((r for r in data if isinstance(r, dict) and r.get("id") == argv[0]), None) if isinstance(data, list) else None
        if row is not None:
            break
    if row is None:
        print(f"{argv[0]}: không thấy trong {plan_dir}/plan_*.json")
        return 1
    out = plan_dir / "out"
    bad = problems(row, out)
    why = exempt_reason(row, out)
    print(f"{argv[0]}: thiếu " + ", ".join(bad) if bad
          else f"{argv[0]}: plan đủ trường" + (f" (được miễn: {why})" if why else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
