"""Cổng dự đoán trước khi upload (FS/BUD Long, VSD Short) — port từ creator_v2/motion/long/prediction_gate.py (#672).

Trước khi upload, output/cl_staging/ops/predictions.jsonl (vùng gitignore, không commit số liệu) phải có một dòng JSON
khớp video (khoá `topic`, `video` hoặc `slug` = id trong plan / id trong hàng đợi; `long-<id>` cũng khớp) với ít nhất
`views_7d` [lo, hi] (trong `pred` hoặc cấp cao nhất) và `check` (ngày AAAA-BB-CC, hoặc `check_at`).
Sau upload `record_video_id` ghi thêm `video_id` vào đúng dòng đó (ghi nguyên tử) để tools/ops/score_predictions.py ghép.
Bỏ qua có chủ đích: --no-prediction "<lý do>" (lý do được in ra).
"""
from __future__ import annotations

import fcntl
import json
import math
import os
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REL = Path("output") / "cl_staging" / "ops" / "predictions.jsonl"
FLAG = "--no-prediction"


def default_path(root: Path = ROOT) -> Path:
    return root / REL


def template(key: str, channel: str = "<KÊNH>", made: str | None = None, check: str = "AAAA-BB-CC") -> str:
    """Dòng mẫu đã điền id; `lo`,`hi` cố ý không phải JSON hợp lệ: dán nguyên xi thì cổng vẫn chặn."""
    return ('{"topic":"%s","channel":"%s","made":"%s","check":"%s",'
            '"pred":{"views_7d":[lo,hi],"views_28d":[lo,hi],"ctr_pct":[lo,hi],"avp_pct":[lo,hi]},"why":"một câu giả thuyết"}'
            % (key, channel, made or date.today().isoformat(), check))


def rows(path: Path) -> list[tuple[int, dict]]:
    """[(chỉ số dòng, dict)] cho các dòng JSON hợp lệ; dòng hỏng bị bỏ qua (không khớp video nào)."""
    out = []
    if path.exists():
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
            if line.strip():
                try:
                    d = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(d, dict):
                    out.append((i, d))
    return out


def _keys(d: dict) -> list[str]:
    """Khoá dạng chuỗi khác rỗng của dòng; giá trị kiểu khác (list, dict, số) bị bỏ qua như dòng hỏng."""
    return [v for v in (d.get("topic"), d.get("video"), d.get("slug")) if isinstance(v, str) and v]


def row_key(d: dict) -> str | None:
    keys = _keys(d)
    return keys[0] if keys else None


def matches(d: dict, key: str, video_id: str | None = None) -> bool:
    keys = set(_keys(d))
    if key in keys or f"long-{key}" in keys:
        return True
    return bool(video_id and d.get("video_id") == video_id)


def view_range(d: dict, name: str = "views_7d") -> tuple[float, float] | None:
    pred = d.get("pred") if isinstance(d.get("pred"), dict) else {}
    v = pred.get(name, d.get(name))
    if (isinstance(v, list) and len(v) == 2
            and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0 for x in v)
            and v[0] <= v[1]):
        return float(v[0]), float(v[1])
    return None


def check_date(d: dict) -> date | None:
    try:
        return date.fromisoformat(str(d.get("check") or d.get("check_at"))[:10])
    except ValueError:
        return None


def invalid(d: dict) -> list[str]:
    bad = []
    if view_range(d) is None:
        bad.append("`views_7d` phải là [lo, hi] (hai số hữu hạn >= 0, lo <= hi)")
    if check_date(d) is None:
        bad.append("`check` phải là ngày AAAA-BB-CC")
    return bad


def problems(key: str, path: Path | None = None, video_id: str | None = None) -> list[str]:
    """Danh sách lỗi (rỗng = có ít nhất một dòng khớp và hợp lệ)."""
    path = path or default_path()
    found = [d for _, d in rows(path) if matches(d, key, video_id)]
    if not found:
        return [f"chưa có dòng dự đoán cho `{key}` trong {REL.as_posix()}"]
    errs = [invalid(d) for d in found]
    return [] if any(not e for e in errs) else errs[-1]


def block_reason(key: str, path: Path | None = None, skip_reason: str | None = None, channel: str = "<KÊNH>",
                 check: str = "AAAA-BB-CC") -> str | None:
    """None = được đăng (đủ dự đoán, hoặc bỏ qua có lý do -- khi đó in cảnh báo). Chuỗi = lý do dừng kèm dòng mẫu."""
    bad = problems(key, path)
    if not bad:
        return None
    if skip_reason:
        print(f"  ! CẢNH BÁO {FLAG} ({skip_reason}): bỏ qua cổng dự đoán cho {key}: " + "; ".join(bad), flush=True)
        return None
    return ("thiếu dự đoán (#672): " + "; ".join(bad)
            + f"\n       Thêm một dòng vào {REL.as_posix()} (điền lo/hi):\n       {template(key, channel, check=check)}"
            + f'\n       hoặc dùng {FLAG} "<lý do>" (PO cho phép).')


def clean_reason(value: str | None) -> str | None:
    """Chuẩn hoá giá trị cờ --no-prediction: None = không dùng cờ; chuỗi rỗng -> ValueError (bắt buộc có lý do)."""
    if value is None:
        return None
    if not str(value).strip():
        raise ValueError(f'{FLAG} cần lý do: {FLAG} "<lý do>"')
    return str(value).strip()


def atomic_write_text(path: Path, text: str) -> None:
    """Ghi file tạm cùng thư mục rồi os.replace: tiến trình bị ngắt giữa chừng không để lại file cụt."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def record_video_id(key: str, video_id: str, path: Path | None = None) -> bool:
    """Ghi thêm video_id vào dòng dự đoán hợp lệ MỚI NHẤT khớp `key`. True nếu đã ghi.

    File dùng chung giữa upload_long và hàng đợi VSD: giữ khoá độc quyền trên <file>.lock, đọc file MỘT lần, sửa trong bộ
    nhớ rồi ghi nguyên tử. Dòng hợp lệ mới nhất đã có video_id thì thôi (không gắn vào dòng cũ hơn)."""
    path = path or default_path()
    if not path.exists() or not video_id:
        return False
    with path.with_name(path.name + ".lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
            for i in range(len(lines) - 1, -1, -1):
                if not lines[i].strip():
                    continue
                try:
                    d = json.loads(lines[i])
                except json.JSONDecodeError:
                    continue
                if not isinstance(d, dict) or not matches(d, key) or invalid(d):
                    continue
                if d.get("video_id"):
                    return False
                d["video_id"] = video_id
                lines[i] = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
                atomic_write_text(path, "\n".join(lines) + "\n")
                return True
            return False
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
