"""Cổng dự đoán trước khi upload Long (#672).

Trước khi upload, output/ops/predictions.jsonl phải có một dòng JSON khớp video (khoá `topic`, `video` hoặc `slug`;
dòng cũ dùng `video_id` thì khớp được sau khi upload) với ít nhất `views_7d` [lo, hi] và `check` (ngày, hoặc `check_at`).
`views_7d` đặt trong `pred` hoặc ở cấp cao nhất. Sau upload `record_video_id` ghi thêm `video_id` vào dòng đó.
Bỏ qua có chủ đích: --no-prediction "<lý do>" (lý do được in ra).
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
REL = Path("output") / "ops" / "predictions.jsonl"
SAMPLE = ('{"topic":"<topic>","channel":"<KÊNH>","made":"AAAA-BB-CC","check":"AAAA-BB-CC",'
          '"pred":{"views_7d":[lo,hi],"ctr_pct":[lo,hi],"avp_pct":[lo,hi]},"why":"..."}')


def _rows(path: Path) -> list[tuple[int, dict]]:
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


def _matches(d: dict, topic: str, video_id: str | None) -> bool:
    keys = {d.get("topic"), d.get("video"), d.get("slug")}
    if topic in keys or f"long-{topic}" in keys:
        return True
    return bool(video_id and d.get("video_id") == video_id)


def _valid(d: dict) -> list[str]:
    bad = []
    v = (d.get("pred") or {}).get("views_7d", d.get("views_7d"))
    if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)
            and v[0] <= v[1]):
        bad.append("`views_7d` phải là [lo, hi] (hai số, lo <= hi)")
    c = d.get("check") or d.get("check_at")
    try:
        date.fromisoformat(str(c)[:10])
    except ValueError:
        bad.append("`check` phải là ngày AAAA-BB-CC")
    return bad


def problems(topic: str, root: Path = ROOT, video_id: str | None = None) -> list[str]:
    path = root / REL
    found = [d for _, d in _rows(path) if _matches(d, topic, video_id)]
    if not found:
        return [f"chưa có dòng dự đoán cho `{topic}` trong {REL.as_posix()}"]
    errs = [_valid(d) for d in found]
    if any(not e for e in errs):
        return []
    return errs[-1]


def gate(topic: str, root: Path = ROOT, skip_reason: str | None = None, video_id: str | None = None) -> None:
    bad = problems(topic, root, video_id)
    if not bad:
        return
    if skip_reason:
        print(f"  ! WARNING --no-prediction ({skip_reason}): bỏ qua cổng dự đoán: " + "; ".join(bad), flush=True)
        return
    raise SystemExit(f"KHÔNG ĐĂNG {topic}: thiếu dự đoán (#672):\n  " + "\n  ".join(bad)
                     + f"\nThêm một dòng JSON vào {REL.as_posix()}, ví dụ:\n  {SAMPLE}"
                     + "\nhoặc dùng --no-prediction \"<lý do>\" (chủ kênh cho phép).")


def record_video_id(topic: str, video_id: str, root: Path = ROOT) -> bool:
    """Ghi thêm video_id vào dòng dự đoán khớp topic (chưa có video_id). Trả True nếu đã ghi."""
    path = root / REL
    if not path.exists() or not video_id:
        return False
    lines = path.read_text(encoding="utf-8").splitlines()
    for i, d in _rows(path):
        if _matches(d, topic, None) and not d.get("video_id") and not _valid(d):
            d["video_id"] = video_id
            lines[i] = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return True
    return False


def pop_skip(rest) -> tuple[list, str | None]:
    rest = list(rest)
    if "--no-prediction" not in rest:
        return rest, None
    i = rest.index("--no-prediction")
    reason = rest[i + 1] if i + 1 < len(rest) and not rest[i + 1].startswith("--") else ""
    if not reason.strip():
        raise SystemExit('--no-prediction cần lý do: --no-prediction "<lý do>"')
    del rest[i:i + 2]
    return rest, reason.strip()
