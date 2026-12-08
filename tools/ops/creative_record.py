"""Hồ sơ dấu vết sáng tạo cho từng video đã đăng (07/12/2026).

YouTube Help answer/1311392: "If you use automated tools or templates to help create your content, the final product
must still demonstrate your creative vision". Khi kênh bị soát lại hoặc phải kháng nghị, hồ sơ này gom bằng chứng người
làm đã chọn đề, chọn cách kể, sửa lời và soát chất lượng. Nên giữ ít nhất 12 tháng.

Không chạy tay: `tools/publish/upload_long.py`, `upload_bud.py`, `upload_fs.py` (Short) và `pipelines/vsd/pipeline.py`
gọi `write_safe` ngay sau khi video lên và đã vào sổ. Ghi `output/cl_staging/ops/creative/<id>.json` (vùng gitignore), ghi nguyên tử (file tạm + os.replace).
`write_safe` không bao giờ ném lỗi: ghi hỏng thì báo qua `log`, không chặn việc đăng.

Hồ sơ chỉ chứa đường dẫn + mã băm, không chép nội dung brief/lời; không đọc file bí mật nào.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = 1
UNKNOWN = "UNKNOWN"
# Tên file bằng chứng nhận ra được trong thư mục research của plan (quy ước của skill long-script / long-video).
EVIDENCE_KINDS = {"brief": ("brief",), "source_notes": ("source_notes", "sources", "source_", "factpack", "factcheck"),
                  "draft": ("prose", "nhap", "outline", "beats")}
EVIDENCE_EXT = (".md", ".txt", ".json")
MODE_KEYS = ("cách triển khai", "cách kể", "cách")              # dòng trong plan.md
SOURCE_KEYS = ("nguồn lời", "người viết", "nguồn kịch bản")     # dòng trong plan.md
ROW_MODE_KEYS = ("cach", "cach_trien_khai", "narrative_structure")
ROW_SOURCE_KEYS = ("script_source", "nguon_loi", "writer")
MAX_EVIDENCE = 40


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def _md_value(text: str, keys: tuple[str, ...]) -> str | None:
    """Giá trị dòng `<khoá>: ...` đầu tiên trong plan.md (cho phép gạch đầu dòng / in đậm), khoá so không phân biệt hoa thường."""
    for line in unicodedata.normalize("NFC", text).splitlines():
        m = re.match(r"^\s*(?:[-*+]\s+)?[*_]*\s*([^:*_]+?)\s*[*_]*\s*:\s*[*_]*\s*(.+?)\s*[*_]*\s*$", line)
        if m and m.group(1).strip().lower() in keys:
            return m.group(2)
    return None


def script_digest(row: dict) -> dict:
    """Mã băm của lời đọc đúng như trong plan lúc đăng: plan Long/Short có `script`, mục VSD có `lines`."""
    key = next((k for k in ("script", "lines") if row.get(k)), None)
    lines = row.get(key) if key else []
    if not isinstance(lines, list):
        lines = [lines]
    blob = "\n".join(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, sort_keys=True) for x in lines)
    return {"field": key, "lines": len(lines), "words": len(blob.split()),
            "sha256": hashlib.sha256(blob.encode("utf-8")).hexdigest() if lines else None}


def evidence(row: dict, plan_dir: Path | None) -> dict:
    """Đường dẫn bằng chứng có thật trên đĩa: research/<id>/plan.md, brief, ghi chú nguồn, bản nháp, tờ QA.
    Chỉ ghi file tồn tại; tìm trong research/<id>/ và các file trong research/ (sâu 2 cấp) có id trong tên."""
    out: dict = {"plan_md": None, "brief": [], "source_notes": [], "draft": [], "qa": []}
    rid = str(row.get("id") or "")
    if not plan_dir or not rid:
        return out
    plan_dir = Path(plan_dir)
    research = plan_dir / "research"
    own = research / rid
    if (own / "plan.md").is_file():
        out["plan_md"] = _rel(own / "plan.md")
    found: list[Path] = [p for p in sorted(own.glob("*")) if p.is_file()] if own.is_dir() else []
    short = rid[2:] if rid.startswith("L_") else rid            # L_fs_tv05 -> fs_tv05: file hay đặt tên không có tiền tố
    # Khớp theo ranh giới chữ-số: id fs_tv1 không được gom file của fs_tv10. Mã ngắn dưới 4 ký tự không dùng để tìm.
    toks = [t for t in dict.fromkeys((rid, short)) if len(t) >= 4]
    rx = re.compile("|".join(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])" for t in toks), re.I) if toks else None
    if research.is_dir():
        for sub in [research, *sorted(d for d in research.iterdir() if d.is_dir() and d != own)]:
            try:
                names = sorted(sub.iterdir())
            except OSError:
                continue
            found += [p for p in names if p.is_file() and rx and rx.search(p.name)]
    if rx:
        found += [p for p in sorted(plan_dir.glob("brief*")) if p.is_file() and rx.search(p.name)]
    for p in found:
        name = p.name.lower()
        if p.suffix.lower() not in EVIDENCE_EXT or p.name == "plan.md":
            continue
        for kind, marks in EVIDENCE_KINDS.items():
            if any(m in name for m in marks) and _rel(p) not in out[kind] and len(out[kind]) < MAX_EVIDENCE:
                out[kind].append(_rel(p))
                break
    for name in (f"{rid}.qa_gate.json", f"{rid}.qa.json", f"{rid}.qa_sheet.jpg"):
        if (plan_dir / "out" / name).is_file():
            out["qa"].append(_rel(plan_dir / "out" / name))
    return out


def qa_summary(row: dict, plan_dir: Path | None) -> dict | None:
    """Tóm tắt tờ cổng QA sau render (tools/long/qa_gate.py) nếu có: trạng thái, đã duyệt chưa, lỗi, mã băm mp4."""
    if not plan_dir:
        return None
    p = Path(plan_dir) / "out" / f"{row.get('id')}.qa_gate.json"
    try:
        rep = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(rep, dict):
        return None
    return {k: rep.get(k) for k in ("status", "approved", "issues", "duration_s", "mp4_sha256", "plan_sha256") if k in rep}


def narrative_mode(row: dict, channel: str, plan_md: str) -> dict:
    """Cách kể đã dùng: khoá trong plan > dòng trong plan.md > sổ xoay cách kể (tools/long/cach_ledger.py)."""
    for k in ROW_MODE_KEYS:
        if isinstance(row.get(k), str) and row[k].strip():
            return {"cach": row[k].strip(), "from": f"plan.{k}"}
    v = _md_value(plan_md, MODE_KEYS) if plan_md else None
    if v:
        return {"cach": v, "from": "plan.md"}
    try:
        from tools.long import cach_ledger  # noqa: PLC0415
        got = cach_ledger.lookup(channel, str(row.get("id")))
    except BaseException as exc:  # noqa: BLE001 -- sổ xoay thiếu / hỏng / kênh lạ (SystemExit): ghi UNKNOWN, không chặn
        if isinstance(exc, KeyboardInterrupt):
            raise
        return {"cach": UNKNOWN, "from": None, "note": f"không đọc được sổ xoay: {type(exc).__name__}"}
    if got.get("cach"):
        return {"cach": got["cach"], "from": "sổ xoay cách kể", "date": got.get("date")}
    return {"cach": UNKNOWN, "from": None, "note": "sổ xoay không có dòng cho tập này",
            "recent_of_channel": got.get("recent") or []}


def script_source(row: dict, plan_md: str) -> str:
    for k in ROW_SOURCE_KEYS:
        if isinstance(row.get(k), str) and row[k].strip():
            return row[k].strip()
    return (_md_value(plan_md, SOURCE_KEYS) if plan_md else None) or UNKNOWN


def build(row: dict, video_id: str, *, channel: str, publish_at: str | None = None, plan_dir: Path | None = None,
          gates: dict | None = None, disclosure: dict | None = None, now: datetime | None = None, kind: str = "long") -> dict:
    """`kind`: "long" (plan Long FS/BUD: xét thiếu 5 trường plan) | "short" (Short BUD/FS, VSD: không xét)."""
    from tools.ops import plan_fields  # noqa: PLC0415
    rid = str(row.get("id") or "")
    md_path = Path(plan_dir) / "research" / rid / "plan.md" if plan_dir and rid else None
    try:
        plan_md = md_path.read_text(encoding="utf-8") if md_path and md_path.is_file() else ""
    except OSError:
        plan_md = ""
    fields = {**(plan_fields.parse(plan_md) if plan_md else {}), **plan_fields.row_fields(row)}
    packaging = row.get("packaging") if isinstance(row.get("packaging"), dict) else {}
    return {
        "schema": SCHEMA,
        "id": rid, "video_id": video_id, "channel": channel.lower(),
        "title": row.get("title") or packaging.get("title"),
        "kind": kind, "lane": row.get("lane"), "format": row.get("format"),
        "publish_at": publish_at,
        "recorded_at": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
        "plan_fields": fields,
        # 5 trường là cổng của Long FS/BUD; Short và mục không đến từ thư mục plan (VSD) thì không xét thiếu.
        "plan_fields_missing": [f for f in plan_fields.FIELDS if f not in fields] if plan_dir and kind == "long" else None,
        "experiment": plan_fields.experiment_code(fields),
        "narrative_mode": narrative_mode(row, channel, plan_md),
        "script_source": script_source(row, plan_md),
        "script": script_digest(row),
        "evidence": evidence(row, plan_dir),
        "gates": {**(gates or {}), "qa_gate_file": qa_summary(row, plan_dir)},
        "disclosure": disclosure or {},
        "policy": "YouTube Help answer/1311392 (creative vision), answer/14328491 (AI disclosure); giữ >= 12 tháng",
    }


def write(out_dir: Path, record: dict) -> Path:
    """Ghi nguyên tử <out_dir>/<id>.json. Đăng lại cùng id (video khác) thì giữ bản cũ trong `history`;
    ghi lại cùng video thì `history` sẵn có được giữ nguyên. `history` sai kiểu (không phải list) coi như rỗng."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^\w.-]+", "_", record["id"]) or "unknown"
    path = out_dir / f"{name}.json"
    try:
        old = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = None
    prev_hist = old.get("history") if isinstance(old, dict) and isinstance(old.get("history"), list) else []
    if isinstance(old, dict) and old.get("video_id") != record.get("video_id"):
        record = {**record, "history": [*prev_hist, {k: v for k, v in old.items() if k != "history"}]}
    elif prev_hist:                  # ghi lại cùng video: không được làm mất lịch sử các lần đăng trước
        record = {**record, "history": prev_hist}
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=out_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=2, default=str)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return path


def write_safe(out_dir: Path, row: dict, video_id: str, *, log: Callable[[str], None] = print, **kwargs) -> Path | None:
    """build + write; mọi lỗi chỉ báo qua `log` rồi trả None (video đã lên: không được làm hỏng lượt đăng)."""
    try:
        return write(out_dir, build(row, video_id, **kwargs))
    except BaseException as exc:  # noqa: BLE001
        if isinstance(exc, KeyboardInterrupt):
            raise
        try:
            log(f"ghi hồ sơ sáng tạo lỗi: {type(exc).__name__}: {str(exc)[:200]}")
        except Exception:  # noqa: BLE001
            pass
        return None
