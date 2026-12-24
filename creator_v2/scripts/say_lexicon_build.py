"""Dựng từ điển phát âm dùng chung (#987) từ bảng `say` của các topic có sẵn. Lặp lại được; MẶC ĐỊNH CHỈ IN.

    python scripts/say_lexicon_build.py                       # in thống kê, không ghi gì
    python scripts/say_lexicon_build.py --src <thư mục data/long> # đọc spec từ chỗ khác (chỉ đọc)
    python scripts/say_lexicon_build.py --write               # ghi data/say_lexicon.json (hoặc --out <file>)
    python scripts/say_lexicon_build.py --conflicts           # in tờ đối chiếu markdown (từ có nhiều cách đọc)
    python scripts/say_lexicon_build.py --conflicts --conflicts-out output/say_conflicts.md

Vào từ điển: cặp (từ, cách đọc) xuất hiện ở từ 2 topic trở lên, từ đó KHÔNG có cách đọc nào khác ở bất kỳ topic nào,
và khoá qua được `say_lexicon.risk` (không trùng hình âm tiết Việt như "ma", "san"; không chỉ có số; không nhiều chữ).
Lý do của lớp lọc: từ điển chung áp cho mọi topic bật cờ, còn "ma" thành "em a" chỉ đúng trong loạt chứng khoán.
Từ có từ 2 cách đọc trở lên, và từ bị lọc, nằm ở tờ đối chiếu để Lead chọn (script không tự chọn).
Mục Lead tự thêm vào file từ điển với `"manual": true` được giữ nguyên qua các lần `--write` và thắng mục tự gom.
Không sửa spec.json của topic nào.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motion" / "long"))
from factory.console import utf8_console  # noqa: E402

import say_lexicon  # noqa: E402
import spell_check  # noqa: E402


def collect(src: Path) -> dict[str, dict[str, set[str]]]:
    """{khoá chuẩn: {cách đọc: {tên topic}}} từ mọi <src>/*/spec.json. Spec hỏng hoặc không có say thì bỏ qua."""
    table: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for sp in sorted(Path(src).glob("*/spec.json")):
        try:
            say = json.loads(sp.read_text(encoding="utf-8")).get("say") or {}
        except (OSError, ValueError, AttributeError):
            continue
        if not isinstance(say, dict):
            continue
        for k, v in say.items():
            if isinstance(k, str) and isinstance(v, str) and k.strip("=") and v.strip():
                table[say_lexicon.norm_key(k)][v].add(sp.parent.name)
    return table


def split(table: dict, min_topics: int = 2) -> tuple[dict, dict]:
    """(vào từ điển, xung đột). Vào: đúng một cách đọc và có từ min_topics topic dùng."""
    keep, conflicts = {}, {}
    for k, readings in table.items():
        if len(readings) > 1:
            conflicts[k] = readings
        else:
            (v, topics), = readings.items()
            if len(topics) >= min_topics:
                keep[k] = {"say": v, "topics": len(topics)}
    return keep, conflicts


def screen(keep: dict) -> tuple[dict, dict]:
    """(an toàn để áp chung, {khoá: (mục, lý do loại)}). Xem `say_lexicon.risk`."""
    safe, risky = {}, {}
    ph = spell_check.load_phonemizer()      # None (không có vieneu): bỏ qua lớp soát đánh vần, không báo lỗi
    for k, v in keep.items():
        why = say_lexicon.risk(k)
        if not why and ph is not None and spell_check.scan([("", v["say"])], ph):
            why = "cách đọc có âm tiết bị TTS đánh vần (spell_check)"
        if why:
            risky[k] = (v, why)
        else:
            safe[k] = v
    return safe, risky


def manual_entries(path: Path) -> dict:
    """Mục Lead tự thêm (`"manual": true`) trong file từ điển đang có. File thiếu hoặc hỏng: {}."""
    try:
        old = json.loads(Path(path).read_text(encoding="utf-8")).get("entries") or {}
    except (OSError, ValueError, AttributeError):
        return {}
    return {say_lexicon.norm_key(k): v for k, v in old.items()
            if isinstance(k, str) and isinstance(v, dict) and v.get("manual") and v.get("say")}


def risky_md(risky: dict) -> str:
    out = ["# Từ đủ điều kiện nhưng KHÔNG vào từ điển chung (lớp lọc an toàn)", "",
           "Muốn dùng: ghi vào `say` của topic. Chắc chắn muốn áp chung: thêm tay vào file từ điển kèm `\"manual\": true`.", "",
           "| Từ | Cách đọc | Số topic | Lý do |", "|---|---|---|---|"]
    for k in sorted(risky):
        v, why = risky[k]
        cell = v["say"].replace("|", "\\|")
        out.append(f"| `{k}` | {cell} | {v['topics']} | {why} |")
    return "\n".join(out) + "\n"


def lexicon_json(keep: dict) -> str:
    data = {"version": say_lexicon.VERSION, "entries": {k: keep[k] for k in sorted(keep)}}
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def conflicts_md(conflicts: dict) -> str:
    out = ["# Từ có nhiều cách đọc giữa các topic", "",
           "Script không chọn cách đọc chuẩn. Từ nào khác nhau có chủ ý theo ngữ cảnh thì để nguyên ở topic.", "",
           f"Tổng: {len(conflicts)} từ.", ""]
    for k in sorted(conflicts):
        out.append(f"## `{k}`")
        out.append("")
        out.append("| Cách đọc | Số topic | Topic |")
        out.append("|---|---|---|")
        for v, topics in sorted(conflicts[k].items(), key=lambda kv: (-len(kv[1]), kv[0])):
            names = ", ".join(sorted(topics)[:6]) + (f" (+{len(topics) - 6})" if len(topics) > 6 else "")
            cell = v.replace("|", "\\|")
            out.append(f"| {cell} | {len(topics)} | {names} |")
        out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Dựng từ điển phát âm dùng chung; mặc định chỉ in.")
    ap.add_argument("--src", default=str(ROOT / "data" / "long"), help="thư mục chứa <topic>/spec.json (chỉ đọc)")
    ap.add_argument("--out", default=str(say_lexicon.LEXICON_PATH), help="file từ điển khi --write")
    ap.add_argument("--write", action="store_true", help="ghi file từ điển (mặc định chỉ in)")
    ap.add_argument("--min-topics", type=int, default=2)
    ap.add_argument("--conflicts", action="store_true", help="in tờ đối chiếu markdown các từ có nhiều cách đọc")
    ap.add_argument("--conflicts-out", help="ghi tờ đối chiếu ra file này thay vì stdout")
    a = ap.parse_args(argv)
    src = Path(a.src)
    if not src.is_dir():
        print(f"không thấy thư mục nguồn: {src}")
        return 2
    table = collect(src)
    topics = {t for r in table.values() for ts in r.values() for t in ts}
    keep, conflicts = split(table, a.min_topics)
    keep, risky = screen(keep)
    manual = manual_entries(Path(a.out))
    keep = {**keep, **manual}
    pairs = sum(len(r) for r in table.values())
    print(f"{len(topics)} topic có say; {len(table)} từ, {pairs} cặp (từ, cách đọc)")
    print(f"vào từ điển: {len(keep)} từ (>= {a.min_topics} topic, không mâu thuẫn, qua lớp lọc an toàn"
          f"{f'; gồm {len(manual)} mục thêm tay' if manual else ''}); xung đột: {len(conflicts)} từ; "
          f"bị lọc vì an toàn: {len(risky)} từ")
    if a.conflicts:
        md = conflicts_md(conflicts) + "\n" + risky_md(risky)
        if a.conflicts_out:
            dst = Path(a.conflicts_out)
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(md + "\n", encoding="utf-8")
            print(f"đã ghi tờ đối chiếu: {dst}")
        else:
            print(md)
    if a.write:
        dst = Path(a.out)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(lexicon_json(keep), encoding="utf-8")
        print(f"đã ghi {len(keep)} mục: {dst}")
    else:
        print("(chỉ in; thêm --write để ghi từ điển)")
    return 0


if __name__ == "__main__":
    utf8_console()
    raise SystemExit(main())
