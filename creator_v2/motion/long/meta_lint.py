"""Lint metadata (tiêu đề, mô tả, phụ đề) của một Long TRƯỚC khi đăng (#663).

    python motion/long/meta_lint.py <topic> [<topic> ...]      # mã thoát 1 nếu có LỖI
    python motion/long/meta_lint.py --recent 10                # 10 Long có output/long/<t>/description.txt mới nhất

LỖI (publish_long dừng trước mọi lệnh gọi API):
  - mô tả không có mốc chương, thiếu 00:00, dưới 3 mốc, mốc không tăng, hai mốc cách nhau dưới 10 giây, tên chương rỗng/chung chung
  - quá 3 hashtag (tiêu đề + mô tả)
  - captions.vi.srt thiếu hoặc không có dòng phụ đề nào
  - còn ghi chú nội bộ trong tiêu đề/mô tả: CẦN KIỂM, <...>, data/long, TODO
CẢNH BÁO (chỉ in): tiêu đề không có tên riêng trong 45 ký tự đầu; hai dòng đầu mô tả không có tên riêng;
  mốc chương cuối vượt thời lượng phụ đề.
Bỏ qua có chủ đích: --skip-meta-lint "<lý do>" (lý do được in ra).
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
MIN_MARKS = 3
MIN_GAP_S = 10
MAX_HASHTAGS = 3
TITLE_NAME_WINDOW = 45

_TS = re.compile(r"^\s*(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\s+(\S.*?)\s*$")
_HASHTAG = re.compile(r"(?<![\w#])#[^\W\d_]\w*")
_GENERIC_CH = re.compile(r"^(chương|chuong|chapter|phần|phan|part|ch|mục)\s*\d*$", re.I)
_NOTES = [
    (re.compile(r"CẦN KIỂM|CAN KIEM", re.I), "ghi chú nội bộ `CẦN KIỂM`"),
    (re.compile(r"<[^<>\n]{1,80}>"), "chỗ giữ chỗ `<...>` chưa điền"),
    (re.compile(r"data/long", re.I), "đường dẫn nội bộ `data/long`"),
    (re.compile(r"\bTODO\b|\bTBD\b"), "dấu việc dở `TODO`/`TBD`"),
]
_SRT_TIME = re.compile(r"(\d+):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d+):(\d{2}):(\d{2})[,.](\d{3})")


def chapter_marks(description: str) -> list[tuple[int, str]]:
    out = []
    for line in unicodedata.normalize("NFC", description).splitlines():
        m = _TS.match(line)
        if m:
            h, mi, s, name = m.groups()
            out.append((int(h or 0) * 3600 + int(mi) * 60 + int(s), name))
    return out


def srt_info(text: str) -> tuple[int, float]:
    """(số dòng phụ đề, giây kết thúc dòng cuối)."""
    n, end = 0, 0.0
    for m in _SRT_TIME.finditer(text):
        n += 1
        g = [int(x) for x in m.groups()]
        end = max(end, g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000)
    return n, end


def proper_names(text: str) -> list[tuple[int, str]]:
    """Từ viết hoa đầu chữ KHÔNG đứng đầu câu (hoặc sigla toàn hoa >= 2 chữ): (vị trí, từ). Gần đúng, dùng cho cảnh báo."""
    out = []
    for m in re.finditer(r"[^\W\d_][\w'’-]*", text):
        w = m.group(0)
        before = text[:m.start()].rstrip()
        sentence_start = not before or before[-1] in ".!?:\n" or before.endswith("—")
        if w.isupper() and len(w) >= 2:
            out.append((m.start(), w))
        elif w[0].isupper() and not sentence_start:
            out.append((m.start(), w))
    return out


def _title_case_ratio(title: str) -> float:
    words = re.findall(r"[^\W\d_]\w*", title)
    return sum(w[0].isupper() for w in words) / len(words) if words else 0.0


def lint(title: str, description: str, srt_text: str | None, key_names: list[str] | None = None) -> tuple[list[str], list[str]]:
    """(lỗi, cảnh báo)."""
    errs: list[str] = []
    warns: list[str] = []
    title = unicodedata.normalize("NFC", title or "")
    description = unicodedata.normalize("NFC", description or "")

    marks = chapter_marks(description)
    if not marks:
        errs.append("mô tả không có mốc chương (dòng `MM:SS Tên chương`)")
    else:
        if marks[0][0] != 0:
            errs.append("mốc chương đầu tiên phải là 00:00")
        if len(marks) < MIN_MARKS:
            errs.append(f"chỉ có {len(marks)} mốc chương, cần >= {MIN_MARKS}")
        for (a, _), (b, name) in zip(marks, marks[1:]):
            if b <= a:
                errs.append(f"mốc chương không tăng dần: `{name}` ({b // 60:02d}:{b % 60:02d})")
            elif b - a < MIN_GAP_S:
                errs.append(f"mốc chương `{name}` cách mốc trước {b - a} giây, cần >= {MIN_GAP_S} giây")
        for _, name in marks:
            if len(name) < 3 or _GENERIC_CH.match(name):
                errs.append(f"tên chương không có nghĩa: `{name}`")

    tags = set(m.group(0).lower() for m in _HASHTAG.finditer(title + "\n" + description))
    if len(tags) > MAX_HASHTAGS:
        errs.append(f"{len(tags)} hashtag, tối đa {MAX_HASHTAGS}")

    if srt_text is None:
        errs.append("thiếu captions.vi.srt (phụ đề)")
    else:
        n, end = srt_info(srt_text)
        if n == 0:
            errs.append("captions.vi.srt không có dòng phụ đề nào")
        elif marks and marks[-1][0] > end + 60:
            warns.append(f"mốc chương cuối ({marks[-1][0] // 60:02d}:{marks[-1][0] % 60:02d}) vượt thời lượng phụ đề "
                         f"({int(end) // 60:02d}:{int(end) % 60:02d})")

    for where, text in (("tiêu đề", title), ("mô tả", description)):
        for rx, label in _NOTES:
            m = rx.search(text)
            if m:
                errs.append(f"{where} còn {label}: `{m.group(0)[:40]}`")

    head = title[:TITLE_NAME_WINDOW]
    if key_names:
        if not any(k.lower() in head.lower() for k in key_names):
            warns.append(f"tên chính ({', '.join(key_names)}) không nằm trong {TITLE_NAME_WINDOW} ký tự đầu của tiêu đề")
    elif _title_case_ratio(title) < 0.7 and not any(p < TITLE_NAME_WINDOW for p, _ in proper_names(title)):
        warns.append(f"không thấy tên riêng trong {TITLE_NAME_WINDOW} ký tự đầu của tiêu đề")

    first = "\n".join([ln for ln in description.splitlines() if ln.strip()][:2])
    if first and not proper_names(first):
        warns.append("hai dòng đầu mô tả không có tên riêng")
    return errs, warns


def lint_topic(topic: str, root: Path = ROOT) -> tuple[list[str], list[str]]:
    """Đọc spec/mô tả/phụ đề của topic rồi chạy lint."""
    sd, od = root / "data" / "long" / topic, root / "output" / "long" / topic
    spec = json.loads((sd / "spec.json").read_text(encoding="utf-8"))
    y = spec.get("youtube") or {}
    titles = y.get("titles") or []
    title = titles[0] if titles and titles[0] else spec.get("title", "")     # cùng cách chọn với publish_long.chosen_title
    dp = od / "description.txt"
    if not dp.exists():
        return [f"thiếu description.txt trong {od.name}"], []
    sp = od / "captions.vi.srt"
    return lint(title, dp.read_text(encoding="utf-8"), sp.read_text(encoding="utf-8") if sp.exists() else None,
                y.get("key_names"))


def gate(topic: str, root: Path = ROOT, skip_reason: str | None = None) -> None:
    """Dừng (SystemExit) nếu có LỖI; cảnh báo chỉ in. --skip-meta-lint <lý do> thì lỗi chỉ in."""
    errs, warns = lint_topic(topic, root)
    for w in warns:
        print(f"  ! WARNING meta: {w}", flush=True)
    if not errs:
        return
    if skip_reason:
        print(f"  ! WARNING --skip-meta-lint ({skip_reason}): bỏ qua lỗi metadata: " + "; ".join(errs), flush=True)
        return
    raise SystemExit(f"KHÔNG ĐĂNG {topic}: metadata lỗi (#663):\n  " + "\n  ".join(errs)
                     + f"\nSửa spec.youtube / chạy lại `python motion/long/describe.py {topic}`, "
                       "hoặc dùng --skip-meta-lint \"<lý do>\" (chủ kênh cho phép).")


def pop_skip(rest) -> tuple[list, str | None]:
    rest = list(rest)
    if "--skip-meta-lint" not in rest:
        return rest, None
    i = rest.index("--skip-meta-lint")
    reason = rest[i + 1] if i + 1 < len(rest) and not rest[i + 1].startswith("--") else ""
    if not reason.strip():
        raise SystemExit('--skip-meta-lint cần lý do: --skip-meta-lint "<lý do>"')
    del rest[i:i + 2]
    return rest, reason.strip()


def recent_topics(n: int, root: Path = ROOT) -> list[str]:
    ds = [p for p in (root / "output" / "long").glob("*/description.txt")]
    ds.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return [p.parent.name for p in ds[:n]]


def main(argv: list[str]) -> int:
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console
    utf8_console()
    if argv[:1] == ["--recent"]:
        topics = recent_topics(int(argv[1]) if len(argv) > 1 else 10)
    else:
        topics = [a for a in argv if not a.startswith("--")]
    if not topics:
        print(__doc__)
        return 2
    bad = 0
    for t in topics:
        try:
            errs, warns = lint_topic(t)
        except (OSError, ValueError, KeyError) as e:
            errs, warns = [f"không đọc được spec/mô tả: {e}"], []
        print(f"{t}: {'LỖI' if errs else 'đạt'}")
        for e in errs:
            print("  ERROR:", e)
        for w in warns:
            print("  warn:", w)
        bad += bool(errs)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
