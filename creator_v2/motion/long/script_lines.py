"""Kịch bản đã duyệt (data/long/<topic>/script.md) -> "lines" của từng chNN.json (giữ nguyên mọi khoá khác: hud, bgm, scenes…).

    python motion/long/script_lines.py <topic> [--allow-repeat-line] [--overwrite-edits]

chNN.json đã sửa tay sau lần sinh trước thì KHÔNG bị đè im lặng: in từng câu khác và dừng, trừ khi có --overwrite-edits.

Quy ước script.md: "## CHnn · Tên chương"; mỗi dòng một câu; "‖" cuối dòng = nghỉ dài; "**[DIỄN Ý]**" = trích diễn ý; "[TRÍCH DỊCH]" = văn bản thật đã dịch;
"»" = phần sau là LỜI TRÍCH (đọc giọng trích, xem build_long.QUOTE_VOICE). Dòng "a: » b" tách thành 2 câu.
Dừng ở "## Ghi chú". Câu -> chuỗi, hoặc {"t", "p": nghỉ, "q": 1 (lời trích), "diy": 1}.

Cổng toàn vẹn (retro 2 mục 16): chạy factory.integrity.check trên LỜI ĐỌC của cả kịch bản TRƯỚC khi ghi chNN.json — câu lặp
nguyên văn ("Anh ta nghi ngờ." ×2 ở MIM #3) hay markup sót thì dừng, không để tới bước Bundle (sau khi đã render final).
Câu lặp CỐ Ý (điệp khúc kiểu "Từ địa ngục.") -> --allow-repeat-line; markup sót thì không có cờ bỏ qua.
Cuối câu được phép có một hoặc nhiều dấu cảnh `{loại: nội dung}` (sau cả `‖`); `{pd}` = câu phỏng dựng -> cảnh của câu ấy
mang nhãn PHỎNG DỰNG (scenekit.write). Dấu bị gỡ khỏi lời đọc
và nằm ở `marks` của chương: `{"i": chỉ số câu, "raw": "date: 29.07.1967"}`; khi ghi, `marks` vào sổ
`data/long/<topic>/lines_src.json` (scenekit.write đọc từ đó), không vào chNN.json.
"""
import difflib
import hashlib
import json
import os
import re
import sys
import uuid
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LONG_PAUSE = 1.0
FLOW_SOURCE_TERMS = ("được kể lại", "lời kể", "tài liệu", "nguồn", "ta chỉ có thể",
                     "không chắc", "theo hồ sơ", "người kể")
FLOW_META_TERMS = ("ta phải", "ta giữ", "ta chỉ có thể", "chúng ta phải", "phải nói chậm")
FLOW_META_PATTERN = re.compile(r"(?<!\w)(?<!anh )(?<!ông )(?<!bà )(?<!cô )(?<!người )"
                               r"(?:" + "|".join(map(re.escape, FLOW_META_TERMS)) + r")(?!\w)")
FLOW_YEAR = re.compile(r"(?<!\d)(?:1\d{3}|20\d{2})(?!\d)")
_MARK = re.compile(r"\s*\{([^{}]+)\}\s*$")


def _split_mark(s: str):
    m = _MARK.search(s)
    if not m:
        return s, None
    return s[:m.start()].rstrip(), m.group(1).strip()


def spoken_text(chs) -> str:
    """Lời sẽ đọc của cả kịch bản, mỗi câu một dòng (ranh giới câu chắc chắn, kể cả câu không có dấu chấm)."""
    return "\n".join((x if isinstance(x, str) else x["t"]) for c in chs for x in c["lines"])


# Câu lộ trình rập khuôn (retro 1 mục 14 / retro 2 mục 1: lặp ở A1, C1, D1, MIM #2 — RETENTION.md "Lời hứa lộ trình").
# Luật viết đã có; đây là chốt chặn bằng máy cho đúng cụm người xem đã nhận ra.
CLICHES = [re.compile(r"trả lời (ba|3) câu hỏi", re.I)]


# Các cụm sản xuất không thuộc lời kể; ranh giới từ tránh khớp bên trong từ khác.
# Chỉ các thuật ngữ CHẮC CHẮN là ghi chú sản xuất. Không đưa "kịch bản" (CK: "kịch bản giá tăng"), "trên màn hình"
# (MIM/CK kể về điện thoại, máy tính), "render", "agent" (MIM nói về AI agent): đã thử trên mọi Long và bắt nhầm (06/11).
META_TERMS = (
    "lời đọc", "brief", "mô-típ", "motif", "infobox", "prompt", "factcheck", "tts",
    "kịch bản này", "trên hình", "plan đã",
)
META_PATTERNS = {term: re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)", re.I)
                 for term in META_TERMS}
META_STRUCTURE = re.compile(
    r"(?<!\w)(?:(?:sẽ\s+)?(?:quay lại|đóng|mở)\s+ở\s+chương\s+"
    r"(?:\d+|[\w]+)|vòng\s+thứ\s+(?:\d+|[\w]+)\s+đóng|"
    r"cảnh\s+ấy\s+ta\s+không\s+dựng)(?!\w)", re.I)
SOURCE_PATTERN = re.compile(
    r"(?<!\w)(?:wikipedia|bách khoa|bài tiếng việt|bài tiếng anh|cùng trang)(?!\w)", re.I)


def _meta_leak(text: str) -> bool:
    for term, pattern in META_PATTERNS.items():
        if pattern.search(text):
            return True
    return bool(META_STRUCTURE.search(text))



def flow_warnings(chs) -> list[tuple[str, str, int, str]]:
    """Cảnh báo mạch kể; chỉ số câu bắt đầu từ 0 như các neo cảnh."""
    out = []
    for chapter_index, c in enumerate(chs):
        lines = [x if isinstance(x, str) else x["t"] for x in c["lines"]]
        lowered = [line.casefold() for line in lines]
        source_indices = [i for i, line in enumerate(lowered)
                          if any(term in line for term in FLOW_SOURCE_TERMS)]
        # Gom các cửa sổ tám câu chồng nhau, tránh báo lặp cùng một đoạn.
        groups = []
        for start in range(max(1, len(lines) - 7)):
            hits = [i for i in source_indices if start <= i < start + 8]
            if len(hits) >= 3:
                if groups and start <= groups[-1][1]:
                    groups[-1] = (groups[-1][0], max(groups[-1][1], hits[-1]))
                else:
                    groups.append((hits[0], hits[-1]))
        for first, last in groups:
            out.append(("RAO_NGUON", c["name"], first, f"câu {first}–{last}"))
        start = None
        for i in range(len(lines) + 1):
            short = i < len(lines) and len(lines[i].split()) < 9
            if short and start is None:
                start = i
            elif not short and start is not None:
                if i - start >= 5:
                    out.append(("NHIP_DEU", c["name"], start, f"câu {start}–{i - 1}"))
                start = None
        for i, line in enumerate(lowered):
            if FLOW_META_PATTERN.search(line):
                out.append(("META_NGUOI_KE", c["name"], i, lines[i]))
        if c["name"].lower() == "ch00" or chapter_index == len(chs) - 1:
            continue
        title_year = FLOW_YEAR.search(c.get("title", ""))
        first_year = title_year or next((m for line in lines if (m := FLOW_YEAR.search(line))), None)
        if first_year:
            baseline = int(first_year.group())
            for i, line in enumerate(lines[:-3]):
                for match in FLOW_YEAR.finditer(line):
                    if int(match.group()) > baseline + 10:
                        out.append(("NHAY_MOC", c["name"], i,
                                    f"{match.group()} sau mốc {baseline} hơn 10 năm"))
    return out


def beat_warnings(chs):
    """Ước lượng 4,2 âm tiết/s; dấu beat là metadata, người duyệt kiểm nghĩa."""
    now, beats = 0.0, []
    for chapter in chs:
        marks = {m['i'] for m in chapter.get('marks', []) if re.match(r'beat\s*:\s*\S', m.get('raw', ''), re.I)}
        for i, line in enumerate(chapter['lines']):
            text = line if isinstance(line, str) else line['t']
            if i in marks or (isinstance(line, dict) and line.get('beat')):
                beats.append(now)
            now += len(text.split()) / 4.2
            now += (line.get('p', 0.6 if text.rstrip().endswith('?') else 0.32) if isinstance(line, dict) else (0.6 if text.rstrip().endswith('?') else 0.32))
    out, start = [], 60.0
    while start < now:
        end = min(start + 30.0, now)
        if not any(start <= t < end for t in beats):
            out.append(f"NHIP_30S: {start:.0f}–{end:.0f}s ước lượng chưa có beat; người duyệt kiểm")
        start += 30.0
    return out


def is_legacy_topic(topic):
    path = ROOT / 'data' / 'long' / '_legacy_topics.json'
    return topic in json.loads(path.read_text(encoding='utf-8')) if path.exists() else False


def gate(chs, allow_repeat: bool = False, spec: dict | None = None) -> list[str]:
    """Lỗi CHẶN của factory.integrity trên toàn kịch bản (rỗng = qua). allow_repeat: câu lặp chỉ còn là cảnh báo.
    Kèm cụm lộ trình rập khuôn (CLICHES) — không có cờ bỏ qua: đổi hình thức lộ trình (RETENTION.md)."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from factory import integrity
    publish_at = str((spec or {}).get("youtube", {}).get("publish_at") or "")[:10]
    new_plan = bool(publish_at and publish_at >= "2026-11-18")
    markup = re.compile(r'https?://|www\.|"\w+"\s*:|\{[^{}]*\}|\[PAUSE(?:\b[^\]]*)?\]|\*\*|__|`|(?<!\w)\*[^*\n]+\*|(?<!\w)_[^_\n]+_|^\s*(?:#{1,6}\s|[-*+]\s)|\[[^\]]+\]\([^)]*\)', re.I)
    markup_errors = []
    out = [f"ROADMAP_CLICHE [{c['name']}] «{t}»" for c in chs for x in c["lines"]
           for t in [x if isinstance(x, str) else x["t"]] if any(p.search(t) for p in CLICHES)]
    for c in chs:
        lines = [x if isinstance(x, str) else x["t"] for x in c["lines"]]
        for i, line in enumerate(lines):
            if markup.search(line):
                markup_errors.append(f"MARKUP_LEAK [{c['name']}] câu {i}: {line}")
            clean = re.sub(r"\{[^{}]*\}|\[TRÍCH DỊCH\]|\[DIỄN Ý\]|\*\*", "", line, flags=re.I).strip()
            if clean.rstrip('"”’»\')').rstrip().endswith(","):
                note = f"CAU_TRON [{c['name']}] câu {i}: {line}"
                if new_plan:
                    out.append(note)
                else:
                    warnings.warn(note, stacklevel=2)
        out.extend(f"META_LEAK [{c['name']}] «{t}»" for t in lines if _meta_leak(t))
        source_count = sum(len(SOURCE_PATTERN.findall(t)) for t in lines)
        if source_count > 1:
            warnings.warn(f"SOURCE_DENSITY [{c['name']}] {source_count} lần", stacklevel=2)
    for code, chapter, index, note in flow_warnings(chs):
        warnings.warn(f"{code} [{chapter}] câu {index}: {note}", stacklevel=2)
    for f in integrity.check(spoken_text(chs)):
        if f.blocking and not (allow_repeat and f.code == "INT_REPEATED_SENTENCE"):
            where = next((c["name"] for c in chs for x in c["lines"] if f.span.strip() in (x if isinstance(x, str) else x["t"])), "?")
            out.append(f"{f.code} [{where}] «{f.span.strip()}»")
    return out + markup_errors


def parse(md: str):
    chs, cur = [], None
    for raw in md.split("\n"):
        s = raw.strip()
        if s.startswith("## Ghi chú"):
            break
        m = re.match(r"^## (CH\d\d) · (.+)$", s)
        if m:
            cur = {"name": m.group(1).lower(), "title": m.group(2), "lines": [], "marks": []}
            chs.append(cur)
            continue
        if not cur or not s or s == "---" or s.startswith("#"):
            continue
        # Nhãn có hoặc không có ** (ripper ch12 ghi "[DIỄN Ý]" trần -> lọt vào lời đọc, TTS đọc thành tiếng).
        diy = bool(re.search(r"\**\[DIỄN Ý\]\**", s))
        tr = "[TRÍCH DỊCH]" in s            # văn bản thật dịch sang tiếng Việt (nhãn TRÍCH DỊCH trên cảnh quote)
        s = re.sub(r"\**\[DIỄN Ý\]\**", "", s).replace("[TRÍCH DỊCH]", "").strip()
        marks_here = []
        while True:   # một câu có thể mang nhiều dấu cảnh, vd `{beat: bằng chứng} {pd}` (#431 mục B)
            s2, mk = _split_mark(s)
            if not mk:
                break
            marks_here.insert(0, mk)
            s = s2
        if not s:
            continue
        pause = s.endswith("‖")
        s = s.rstrip("‖").strip()
        if not s:      # dòng chỉ còn nhãn/dấu nghỉ (vd "[DIỄN Ý] ‖"): gộp vào câu trước, không sinh câu rỗng làm TTS lỗi
            if cur["lines"]:
                last = cur["lines"][-1]
                last.update({**({"diy": 1} if diy else {}), **({"tr": 1} if tr else {}), **({"p": LONG_PAUSE} if pause else {})})
                for mark in marks_here:
                    cur["marks"].append({"i": len(cur["lines"]) - 1, "raw": mark})
            continue
        parts = [p.strip() for p in s.split("»")]
        out = []
        if s.startswith("HỎI:"):           # câu hỏi của người xem, đọc bằng giọng "người hỏi" (kênh có CHAN["ask"])
            out.append({"t": s[4:].strip(), "ask": 1})
        elif len(parts) == 2:
            if parts[0]:
                out.append({"t": parts[0]})
            q = parts[1][:1].upper() + parts[1][1:]
            out.append({"t": q, "q": 1, **({"diy": 1} if diy else {}), **({"tr": 1} if tr else {})})
        else:      # không có `»` (hoặc có hơn một: quote_problems báo QUOTE_MARK); nhãn TRÍCH DỊCH vẫn được giữ
            out.append({"t": s, **({"diy": 1} if diy else {}), **({"tr": 1} if tr else {})})
        if pause:
            out[-1]["p"] = LONG_PAUSE
        cur["lines"] += out
        for mark in marks_here:
            cur["marks"].append({"i": len(cur["lines"]) - 1, "raw": mark})
    for c in chs:
        if not c["lines"]:      # chương rỗng: quote_problems báo EMPTY_CHAPTER, không ném IndexError
            continue
        x0 = c["lines"][0]
        if c["name"] != "ch00" and set(x0) == {"t"}:     # "Chương N. Tên." -> nghỉ để màn tên chương thở
            x0["p"] = 0.8
        c["lines"] = [x["t"] if set(x) == {"t"} else x for x in c["lines"]]
    return chs


def quote_problems(chs) -> tuple[list[str], list[str]]:
    """(lỗi, cảnh báo) lúc SINH lời từ script.md / văn xuôi. Không nằm trong gate(): gate còn chạy trên chNN.json
    đã có trước mỗi lượt TTS, luật mới không được chặn các Long đang làm dở.

    QUOTE_MARK: dòng có hơn một `»` -> parse() coi cả dòng là lời kể và `»` lọt vào lời đọc.
    EMPTY_CHAPTER: chương không có câu nào. Cảnh báo: nhãn TRÍCH DỊCH trên câu không phải lời trích (thiếu `»`)."""
    bad, warn = [], []
    for c in chs:
        if not c["lines"]:
            bad.append(f"EMPTY_CHAPTER [{c['name']}] chương không có câu nào")
        for i, x in enumerate(c["lines"]):
            t = x if isinstance(x, str) else x["t"]
            if "»" in t:
                bad.append(f"QUOTE_MARK [{c['name']}] câu {i}: hơn một dấu » trên một dòng (mỗi dòng một lời trích): {t}")
            if isinstance(x, dict) and x.get("tr") and not x.get("q"):
                warn.append(f"QUOTE_LABEL [{c['name']}] câu {i}: [TRÍCH DỊCH] trên câu không có » (sẽ đọc bằng giọng kể): {t}")
    return bad, warn


# ---------------- ghi chNN.json: không đè chỉnh tay, ghi nguyên tử ----------------
# Sổ `lines_src.json` cạnh script.md: sha của `lines` lần sinh gần nhất + dấu cảnh (`marks`) từng chương. Sổ nằm NGOÀI
# chNN.json có chủ ý: render_key băm cả file chNN.json, thêm khoá vào đó sẽ buộc mọi chương đã render phải render lại.
LINES_SRC = "lines_src.json"


def lines_sha(lines) -> str:
    raw = json.dumps(lines, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(f".{path.stem}-{uuid.uuid4().hex[:8]}{path.suffix}")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def load_lines_src(sd: Path) -> dict:
    try:
        return json.loads((sd / LINES_SRC).read_text(encoding="utf-8")).get("chapters", {})
    except (OSError, ValueError, AttributeError):
        return {}


def line_diff(old, new, limit: int = 12) -> list[str]:
    """Các câu khác nhau giữa chNN.json đang có (cũ) và bản sinh từ script.md (mới), kèm chỉ số câu."""
    show = lambda x: json.dumps(x, ensure_ascii=False)
    a, b = [show(x) for x in old], [show(x) for x in new]
    rows = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        for k in range(max(i2 - i1, j2 - j1)):
            left = a[i1 + k] if i1 + k < i2 else "(không có)"
            right = b[j1 + k] if j1 + k < j2 else "(bị xoá)"
            rows.append(f"câu {min(i1 + k, i2)}: {left}  ->  {right}")
    return rows[:limit] + ([f"… và {len(rows) - limit} câu khác"] if len(rows) > limit else [])


def write_chapters(sd: Path, chs, overwrite_edits: bool = False, say=print) -> list[tuple[str, int, int]]:
    """Ghi `title` + `lines` vào từng chNN.json (giữ mọi khoá khác). Trả về [(tên, số câu, âm tiết)].

    chNN.json đã bị sửa tay sau lần sinh trước (sha `lines` hiện có khác sổ) mà bản mới lại khác: DỪNG trước khi ghi
    bất cứ chương nào, in từng câu sẽ mất, đòi --overwrite-edits. Chương chưa có trong sổ (sinh trước 29/11/2026):
    chỉ in diff cảnh báo rồi ghi như cũ."""
    side = load_lines_src(sd)
    plans, blocked = [], []
    for c in chs:
        f = sd / f"{c['name']}.json"
        raw = f.read_text(encoding="utf-8") if f.exists() else None
        d = json.loads(raw) if raw is not None else {}
        old = d.get("lines")
        if old is not None and old != c["lines"]:
            diff = line_diff(old, c["lines"])
            stored = (side.get(c["name"]) or {}).get("sha")
            if stored is None:
                say(f"  ! WARNING {c['name']}: lines đang có khác bản sinh từ script.md ({len(diff)} chỗ; chương chưa có sổ nên không chặn):")
                for row in diff:
                    say(f"      {row}")
            elif lines_sha(old) != stored:
                if overwrite_edits:
                    say(f"  ! WARNING {c['name']}: ĐÈ chỉnh tay trong chNN.json (--overwrite-edits), {len(diff)} chỗ:")
                    for row in diff:
                        say(f"      {row}")
                else:
                    blocked.append((c["name"], diff))
        d["title"] = c["title"]
        d["lines"] = c["lines"]
        d.setdefault("scenes", [])
        plans.append((c, f, raw, json.dumps(d, ensure_ascii=False, indent=1)))
    if blocked:
        msg = ["chNN.json đã được SỬA TAY sau lần chạy script_lines trước; chạy lại sẽ xoá các chỉnh này (cũ -> mới):"]
        for name, diff in blocked:
            msg.append(f"  {name}:")
            msg += [f"    {row}" for row in diff]
        msg.append("Chép chỉnh tay vào script.md (nghỉ dài = `‖` cuối dòng) rồi chạy lại, hoặc thêm --overwrite-edits nếu cố ý bỏ. "
                   "Chưa ghi chương nào.")
        raise SystemExit("\n".join(msg))
    rows = []
    for c, f, raw, text in plans:
        if raw != text:      # không đổi thì không đụng file (mtime, render_key giữ nguyên)
            _atomic_write(f, text)
        side[c["name"]] = {"sha": lines_sha(c["lines"]), "marks": c.get("marks", [])}
        syl = sum(len((x if isinstance(x, str) else x["t"]).split()) for x in c["lines"])
        rows.append((c["name"], len(c["lines"]), syl))
    _atomic_write(sd / LINES_SRC, json.dumps({"schema": 1, "chapters": side}, ensure_ascii=False, indent=1) + "\n")
    return rows


if __name__ == "__main__":
    import pathlib, sys  # noqa: E401
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()  # console Windows cp1252 không in được tiếng Việt (retro 2 mục 7)
    topic = sys.argv[1]
    sd = ROOT / "data" / "long" / topic
    chs = parse((sd / "script.md").read_text(encoding="utf-8"))
    if not is_legacy_topic(topic):
        for note in beat_warnings(chs):
            warnings.warn(note, stacklevel=1)
    spec_path = sd / "spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8")) if spec_path.exists() else {}
    bad = gate(chs, allow_repeat="--allow-repeat-line" in sys.argv, spec=spec) if all(c["lines"] for c in chs) else []
    quote_bad, quote_warn = quote_problems(chs)
    bad = quote_bad + bad
    for note in quote_warn:
        print(f"  ! WARNING {note}")
    if bad:      # dừng TRƯỚC khi ghi chNN.json -> không có gì để TTS đọc nhầm
        raise SystemExit("integrity: kịch bản chưa qua cổng (sửa script.md rồi chạy lại):\n  " + "\n  ".join(bad)
                         + "\n(câu lặp cố ý: thêm --allow-repeat-line)")
    tot = 0
    titles = {c["name"]: c["title"] for c in chs}
    for name, n, syl in write_chapters(sd, chs, overwrite_edits="--overwrite-edits" in sys.argv):
        tot += syl
        print(f"{name}: {n} câu, {syl} âm tiết, ~{syl / 200:.1f} phút  {titles[name]}")
    print(f"TỔNG {sum(len(c['lines']) for c in chs)} câu, {tot} âm tiết")
