"""Soát âm tiết bị đánh vần của một topic (#987). CHỈ ĐỌC, CHỈ IN, không gọi TTS; chạy được trước `takes`.

    python scripts/say_spellcheck.py <topic>
    python scripts/say_spellcheck.py <topic> --root <thư mục creator_v2 khác>   # đọc data/long của chỗ khác (chỉ đọc)

Lời đọc cuối = lời trong chNN.json sau khi áp `say` của topic (và từ điển chung nếu spec bật `say_shared`),
đúng như `build_long.spoken`. Luôn thoát mã 0 khi soát được hoặc không có bộ phiên âm; chỉ cảnh báo, không chặn.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motion" / "long"))
from factory.console import utf8_console  # noqa: E402

import say_lexicon  # noqa: E402
import spell_check  # noqa: E402


def spoken_fn(say: dict):
    """Cùng cách thay chữ với build_long.spoken: "=X" khớp đúng hoa/thường, khoá thường hạ chữ thường."""
    exact = {k[1:]: v for k, v in say.items() if k.startswith("=")}
    low = {k.lower(): v for k, v in say.items() if not k.startswith("=")}

    def spoken(text: str) -> str:
        out = []
        for tok in text.split():
            c = say_lexicon.core(tok)
            i = tok.index(c) if c else 0
            a, z = tok[:i], tok[i + len(c):]
            out.append(a + exact.get(c, low.get(c.lower(), c)) + z)
        return " ".join(out)
    return spoken


def topic_lines(topic: str, root: Path):
    sd = root / "data" / "long" / topic
    spec = json.loads((sd / "spec.json").read_text(encoding="utf-8"))
    spoken = spoken_fn(say_lexicon.effective_say(spec))
    out = []
    for c in spec.get("chapters", []):
        f = sd / f"{c}.json"
        if not f.exists():
            continue
        for i, x in enumerate(json.loads(f.read_text(encoding="utf-8")).get("lines", []), 1):
            out.append((f"{c} câu {i}", spoken(x["t"] if isinstance(x, dict) else x)))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Soát âm tiết bị đánh vần; chỉ đọc, chỉ cảnh báo.")
    ap.add_argument("topic")
    ap.add_argument("--root", help="thư mục creator_v2 chứa data/long (mặc định: repo này)")
    a = ap.parse_args(argv)
    try:
        lines = topic_lines(a.topic, Path(a.root) if a.root else ROOT)
    except (OSError, ValueError) as e:
        print(f"không đọc được lời của topic {a.topic}: {type(e).__name__}: {e}")
        return 2
    print(f"{a.topic}: {len(lines)} câu")
    print(spell_check.report(spell_check.scan(lines), len(lines)))
    return 0


if __name__ == "__main__":
    utf8_console()
    raise SystemExit(main())
