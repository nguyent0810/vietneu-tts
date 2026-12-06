"""Kiểm 5 trường bắt buộc của plan.md cho Long MỚI (#672).

    python motion/long/plan_fields.py <topic>      # mã thoát 1 nếu thiếu

plan.md phải có 5 dòng: `dạng:`, `khuôn:` (có thể kèm mã thử nghiệm H<số>), `cụm cầu:`, `lăng kính:`,
`bằng chứng cầu:`. Cho phép tiền tố gạch đầu dòng / in đậm (`- **dạng:** ...`).
Topic cũ (danh sách _legacy_topics.json), đã có final.mp4 hoặc đã có trong upload_log thì bỏ qua.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
FIELDS = ("dạng", "khuôn", "cụm cầu", "lăng kính", "bằng chứng cầu")
_EXPERIMENT = re.compile(r"\bH\d+\b")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip().lower()


def parse(text: str) -> dict[str, str]:
    """Trả {trường: giá trị} cho các trường có mặt VÀ không rỗng."""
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


def experiment_code(text: str) -> str | None:
    m = _EXPERIMENT.search(parse(text).get("khuôn", ""))
    return m.group(0) if m else None


def exempt_reason(topic: str, root: Path = ROOT, conn=None) -> str | None:
    """Lý do được bỏ qua cổng (None = topic mới, phải đủ trường)."""
    lp = root / "data" / "long" / "_legacy_topics.json"
    sp = root / "data" / "long" / topic / "spec.json"
    if not lp.exists() or not sp.exists():
        return "topic cũ/giả (không có danh sách legacy hoặc spec)"
    if topic in json.loads(lp.read_text(encoding="utf-8")):
        return "topic nằm trong _legacy_topics.json"
    if (root / "output" / "long" / topic / "final.mp4").exists():
        return "đã có final.mp4"
    if conn is not None:
        try:
            ch = json.loads(sp.read_text(encoding="utf-8")).get("channel", "CL")
            if conn.execute("SELECT 1 FROM upload_log WHERE channel = ? AND slug = ? AND state = 'done'",
                            (ch, f"long-{topic}")).fetchone():
                return "đã có trong upload_log"
        except Exception:   # noqa: BLE001  # sổ lỗi/thiếu bảng: không coi là đã đăng
            pass
    return None


def problems(topic: str, root: Path = ROOT, conn=None) -> list[str]:
    """Danh sách lỗi (rỗng = đạt hoặc được miễn)."""
    if exempt_reason(topic, root, conn):
        return []
    p = root / "data" / "long" / topic / "plan.md"
    if not p.exists():
        return [f"{topic}: thiếu plan.md"]
    miss = missing(p.read_text(encoding="utf-8"))
    return [f"plan.md thiếu dòng `{f}:`" for f in miss]


def gate(topic: str, root: Path = ROOT, skip_reason: str | None = None, conn=None) -> None:
    """Dừng (SystemExit) nếu Long mới thiếu trường; --skip-plan-fields <lý do> thì chỉ in cảnh báo."""
    bad = problems(topic, root, conn)
    if not bad:
        return
    if skip_reason:
        print(f"  ! WARNING --skip-plan-fields ({skip_reason}): bỏ qua cổng plan: " + "; ".join(bad), flush=True)
        return
    raise SystemExit(f"KHÔNG RENDER {topic}: plan.md thiếu trường bắt buộc (#672):\n  " + "\n  ".join(bad)
                     + "\nThêm đủ 5 dòng `dạng:`, `khuôn:` (có thể kèm mã H<số>), `cụm cầu:`, `lăng kính:`, `bằng chứng cầu:`"
                     + " vào plan.md, hoặc dùng --skip-plan-fields \"<lý do>\" (chủ kênh cho phép).")


def pop_skip(rest) -> tuple[list, str | None]:
    """Tách `--skip-plan-fields <lý do>` khỏi danh sách đối số; thiếu lý do -> SystemExit."""
    rest = list(rest)
    if "--skip-plan-fields" not in rest:
        return rest, None
    i = rest.index("--skip-plan-fields")
    reason = rest[i + 1] if i + 1 < len(rest) and not rest[i + 1].startswith("--") else ""
    if not reason.strip():
        raise SystemExit('--skip-plan-fields cần lý do: --skip-plan-fields "<lý do>"')
    del rest[i:i + 2]
    return rest, reason.strip()


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()  # console Windows cp1252 không in được tiếng Việt
    t = sys.argv[1]
    bad = problems(t)
    print("\n".join(bad) if bad else f"{t}: plan đủ trường (hoặc được miễn: {exempt_reason(t)})")
    raise SystemExit(1 if bad else 0)
