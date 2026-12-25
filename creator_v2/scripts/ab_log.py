"""Sổ A/B (Test & Compare): ghi thử nghiệm, nhập kết quả, in bài đến hạn, chọn bài theo lượt hiển thị (#657).

    python scripts/ab_log.py list [--channel CL] [--open]
    python scripts/ab_log.py due [--today 2026-12-24]
    python scripts/ab_log.py overdue [--today 2026-12-24]
    python scripts/ab_log.py add --video ID --channel CL --topic "..." --mode thumb --start 2026-12-17 [--due-days 14] [--variant "t1 ..."]... [--exp 4] [--angle "số nghịch lý"] [--attr "t1:title_kind=tu_khoa,thumb_kind=mat_lon"]...
    python scripts/ab_log.py tag ID --variant 2 --title-kind nghich_ly --thumb-kind mat_lon
    python scripts/ab_log.py record --video ID --result win|tie|none --winner t2 --share 41.5 [--notes "..."]
        [--impressions t1=1200 --impressions t2=1180] [--ctr t1=4.1 --ctr t2=4.6] [--ended 2026-12-20] [--reason "Studio chưa chốt"]
    python scripts/ab_log.py patterns [--channel CL] [--write] [--by-attr] [--md]
    python scripts/ab_log.py pick --impressions imp.json [--week 2026-12-14] [--per-channel 3]

`patterns`: sau mỗi 5 kết luận mới của một kênh thì cảnh báo cần cập nhật docs/pm/title-patterns-<kênh>.md;
`--write` chép bảng kết quả vào mục "Kết quả A/B" của file đó (không commit, Lead xem diff rồi mới commit).
Studio chưa có API đọc kết quả: Lead đọc báo cáo Test & Compare rồi nhập bằng `record`.
`overdue`: thử nghiệm đã quá `due` mà chưa có kết quả, kèm số ngày quá hạn (chỉ đọc; `due` thì tính cả đúng ngày hạn).
Thuộc tính phương án (data/ab_attrs.json, danh sách ĐỀ XUẤT chờ chủ kênh duyệt): kiểu tiêu đề và kiểu thumbnail của từng nhánh,
gán lúc `add --attr` hoặc gán bù từng thử nghiệm cũ bằng `tag` (không đoán từ chuỗi chữ). `patterns --by-attr` (hoặc `--md`, bảng markdown)
gộp số lần thắng/thua theo thuộc tính cho từng kênh, luôn kèm n; chỉ để tham khảo khi viết ba phương án, không phải công thức.
`pick`: imp.json là {"CL": {"video_id": lượt_hiển_thị_28_ngày, ...}, "MIM": {...}}; mỗi kênh lấy tối đa 3
video/tuần, nhiều lượt hiển thị trước; bỏ video đã có thử nghiệm hoặc đã được chọn ở tuần trước.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "data" / "ab_log.json"
MODES = ("thumb", "title", "both")
RESULTS = ("win", "tie", "none")  # thắng / như nhau / không kết luận
PER_CHANNEL_PER_WEEK = 3
DEFAULT_DUE_DAYS = 14
ATTRS = ROOT / "data" / "ab_attrs.json"
ATTR_DIMS = {"title_kind": "title_kinds", "thumb_kind": "thumb_kinds"}   # tên thuộc tính -> nhóm trong ab_attrs.json
FIELDS = ("video_id", "channel", "topic", "mode", "variants", "start", "due", "result", "winner", "share", "notes")


def load(path: Path | None = None) -> dict:
    path = path or LOG
    if not path.exists():
        return {"tests": [], "picks": {}}
    d = json.loads(path.read_text(encoding="utf-8"))
    d.setdefault("tests", [])
    d.setdefault("picks", {})
    return d


def save(data: dict, path: Path | None = None) -> None:
    path = path or LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_attrs(path: Path | None = None) -> dict[str, list[str]]:
    """{"title_kind": [...], "thumb_kind": [...]}. Thiếu file thì danh sách rỗng (mọi giá trị đều bị từ chối)."""
    path = path or ATTRS
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return {dim: [str(x) for x in d.get(group, [])] for dim, group in ATTR_DIMS.items()}


def _label(v) -> str:
    """'2' | 't2' -> 't2'."""
    v = str(v).strip().lower()
    return v if v.startswith("t") else f"t{v}"


def check_attrs(attrs: dict, allowed: dict[str, list[str]] | None = None) -> dict:
    """attrs = {nhãn: {title_kind|thumb_kind: giá trị}}; trả bản chuẩn hoá, ValueError khi lạ khoá hoặc giá trị ngoài danh sách."""
    allowed = allowed if allowed is not None else load_attrs()
    out: dict = {}
    for lab, kv in (attrs or {}).items():
        for dim, val in kv.items():
            if dim not in ATTR_DIMS:
                raise ValueError(f"thuộc tính lạ {dim!r}; chỉ có {tuple(ATTR_DIMS)}")
            if val in (None, ""):
                continue
            if val not in allowed.get(dim, []):
                raise ValueError(f"{dim}={val!r} ngoài danh sách {allowed.get(dim, [])} (data/ab_attrs.json)")
            out.setdefault(_label(lab), {})[dim] = val
    return out


def _d(s) -> date:
    return s if isinstance(s, date) else date.fromisoformat(str(s))


def find(data: dict, video_id: str) -> dict | None:
    return next((t for t in data["tests"] if t["video_id"] == video_id), None)


def add(data: dict, video_id, channel, topic, mode, start, due=None, variants=None, notes="", exp=None, angle=None,
        attrs=None, allowed_attrs=None) -> dict:
    if mode not in MODES:
        raise ValueError(f"mode phải thuộc {MODES}")
    if find(data, video_id):
        raise ValueError(f"{video_id} đã có trong sổ")
    attrs = check_attrs(attrs, allowed_attrs) if attrs else None   # kiểm trước khi ghi gì vào sổ
    start = _d(start)
    t = {
        "video_id": video_id, "channel": channel.upper(), "topic": topic, "mode": mode,
        "variants": list(variants or []), "start": start.isoformat(),
        "due": (_d(due) if due else start + timedelta(days=DEFAULT_DUE_DAYS)).isoformat(),
        "result": None, "winner": None, "share": None, "notes": notes,
    }
    if exp not in (None, ""):   # tuỳ chọn (v5): nhãn thí nghiệm + góc; sổ cũ không có khoá này vẫn đọc bình thường
        t["exp"] = str(exp)
    if angle:
        t["angle"] = angle
    if attrs:
        t["attrs"] = attrs
    data["tests"].append(t)
    return t


def tag(data: dict, video_id, variant, title_kind=None, thumb_kind=None, allowed_attrs=None) -> dict:
    """Gán (bù) thuộc tính cho một nhánh của thử nghiệm đã có. Chỉ ghi giá trị được nêu, không đoán."""
    t = find(data, video_id)
    if not t:
        raise ValueError(f"{video_id} chưa có trong sổ")
    if not title_kind and not thumb_kind:
        raise ValueError("cần --title-kind hoặc --thumb-kind")
    new = check_attrs({_label(variant): {"title_kind": title_kind, "thumb_kind": thumb_kind}}, allowed_attrs)
    for lab, kv in new.items():
        t.setdefault("attrs", {}).setdefault(lab, {}).update(kv)
    return t


def _num_map(m, name: str) -> dict | None:
    out = {}
    for k, v in (m or {}).items():
        try:
            out[_label(k)] = float(v)
        except (TypeError, ValueError):
            raise ValueError(f"{name}: {k}={v!r} không phải số") from None
        if out[_label(k)] < 0:
            raise ValueError(f"{name}: {k} không âm")
    return out or None


def record(data: dict, video_id, result, winner=None, share=None, notes=None,
           impressions=None, ctr=None, ended=None, reason=None) -> dict:
    """impressions/ctr: {nhãn: số} từng nhánh; ended: ngày kết thúc thật; reason: lý do khi để trống kết quả. Đều tuỳ chọn."""
    if result not in RESULTS:
        raise ValueError(f"result phải thuộc {RESULTS}")
    t = find(data, video_id)
    if not t:
        raise ValueError(f"{video_id} chưa có trong sổ")
    if result == "win" and not winner:
        raise ValueError("result=win cần --winner")
    if share is not None and not 0 <= float(share) <= 100:
        raise ValueError("share là tỷ trọng thời gian xem, 0-100")
    t["result"] = result
    t["winner"] = winner if result == "win" else None
    imp, c = _num_map(impressions, "impressions"), _num_map(ctr, "ctr")
    if ended:
        ended = _d(ended).isoformat()
    t["share"] = float(share) if share is not None else None
    if notes:
        t["notes"] = notes
    if imp:
        t["impressions"] = imp
    if c:
        t["ctr"] = c
    if ended:
        t["ended"] = ended
    if reason:
        t["reason"] = reason
    return t


def due(data: dict, today=None) -> list[dict]:
    today = _d(today or date.today())
    out = [t for t in data["tests"] if t["result"] is None and _d(t["due"]) <= today]
    return sorted(out, key=lambda t: (t["due"], t["channel"]))


def overdue(data: dict, today=None) -> list[tuple[dict, int]]:
    """[(thử nghiệm, số ngày quá hạn)]: result còn trống và due < today. Chỉ đọc, lâu nhất trước."""
    today = _d(today or date.today())
    out = [(t, (today - _d(t["due"])).days) for t in data["tests"] if t.get("result") is None and _d(t["due"]) < today]
    return sorted(out, key=lambda x: (-x[1], x[0]["channel"], x[0]["video_id"]))


def week_key(day) -> str:
    y, w, _ = _d(day).isocalendar()
    return f"{y}-W{w:02d}"


def pick(data: dict, impressions: dict, week=None, per_channel: int = PER_CHANNEL_PER_WEEK) -> dict:
    """Tối đa per_channel video mỗi kênh trong tuần, theo lượt hiển thị 28 ngày giảm dần."""
    wk = week_key(week or date.today())
    taken = data["picks"].setdefault(wk, {})
    tested = {t["video_id"] for t in data["tests"]}
    tested |= {v for w in data["picks"].values() for vs in w.values() for v in vs}
    chosen: dict[str, list[str]] = {}
    for ch, vids in impressions.items():
        ch = ch.upper()
        already = taken.setdefault(ch, [])
        room = max(0, per_channel - len(already))
        cands = sorted(((int(n), v) for v, n in vids.items() if v not in tested), reverse=True)
        new = [v for _, v in cands[:room]]
        already.extend(new)
        chosen[ch] = new
    return chosen


PATTERN_EVERY = 5
SEC_BEGIN, SEC_END = "<!-- ab-log:begin -->", "<!-- ab-log:end -->"
DOCS = ROOT / "docs" / "pm"


def concluded(data: dict, channel: str) -> list[dict]:
    """Thử nghiệm đã có kết luận; `cancelled` (chưa từng chạy, hoặc bản cũ đã thay) không phải kết luận."""
    return [t for t in data["tests"] if t["channel"] == channel.upper() and t["result"] in RESULTS]


def patterns_section(data: dict, channel: str) -> str:
    rows = ["| Video | Chế độ | Kết quả | Thắng | Tỷ trọng | Chủ đề |", "|---|---|---|---|---:|---|"]
    for t in concluded(data, channel):
        rows.append(f"| {t['video_id']} | {t['mode']} | {t['result']} | {t['winner'] or ''} | "
                    f"{'' if t['share'] is None else format(t['share'], 'g') + '%'} | {t['topic']} |")
    return (f"{SEC_BEGIN}\n## Kết quả A/B (sổ data/ab_log.json)\n\n" + "\n".join(rows) +
            f"\n\nTự sinh bởi `scripts/ab_log.py patterns --write`; tỷ trọng là tỷ trọng thời gian xem của bản thắng.\n{SEC_END}\n")


def patterns(data: dict, channel: str, write: bool = False, docs: Path | None = None) -> tuple[bool, str]:
    """(cần_cập_nhật, thông_báo). Cần cập nhật khi có >= 5 kết luận mới kể từ lần --write trước. Không commit."""
    docs = docs or DOCS
    n = len(concluded(data, channel))
    mark = data.setdefault("patterns_marks", {}).get(channel.upper(), 0)
    need = n - mark >= PATTERN_EVERY
    msg = f"{channel.upper()}: {n} kết luận, {n - mark} mới từ lần cập nhật trước"
    if need:
        msg += f"; CẢNH BÁO: đủ {PATTERN_EVERY}, cập nhật title-patterns-{channel.lower()}.md"
    if write:
        f = docs / f"title-patterns-{channel.lower()}.md"
        if not f.exists():
            raise ValueError(f"không có {f.name}")
        text, sec = f.read_text(encoding="utf-8"), patterns_section(data, channel)
        if SEC_BEGIN in text and SEC_END in text:
            a, b = text.index(SEC_BEGIN), text.index(SEC_END) + len(SEC_END)
            text = text[:a] + sec.rstrip("\n") + text[b:]
        else:
            text = text.rstrip("\n") + "\n\n" + sec
        f.write_text(text, encoding="utf-8", newline="\n")
        data["patterns_marks"][channel.upper()] = n
        msg += f"; đã ghi {f.name} (chưa commit)"
    return need, msg


def attr_stats(data: dict, channel: str) -> tuple[dict, dict]:
    """({(nhóm, giá trị): [thắng, thua]}, bỏ qua). Nhánh thắng tính một thắng cho thuộc tính của nó, nhánh còn lại có
    thuộc tính thì tính một thua. Hoà, không kết luận, chưa gán thuộc tính, hoặc nhóm mà mọi nhánh cùng một giá trị
    (không phải thứ được thử) thì không tính (đếm vào `bỏ qua`)."""
    stats: dict = {}
    skipped = {"no_result": 0, "no_attrs": 0, "same_group": 0}
    for t in data["tests"]:
        if t["channel"] != channel.upper():
            continue
        if t.get("result") != "win" or not t.get("winner"):
            skipped["no_result"] += 1
            continue
        attrs = t.get("attrs") or {}
        if not attrs:
            skipped["no_attrs"] += 1
            continue
        win = _label(t["winner"])
        for dim in ATTR_DIMS:
            vals = {kv[dim] for kv in attrs.values() if kv.get(dim)}
            if len(vals) == 1:      # mọi nhánh cùng giá trị: nhóm này không phải thứ được thử
                skipped["same_group"] += 1
        for lab, kv in attrs.items():
            for dim, val in kv.items():
                if len({x[dim] for x in attrs.values() if x.get(dim)}) < 2:
                    continue
                cell = stats.setdefault((dim, val), [0, 0])
                cell[0 if _label(lab) == win else 1] += 1
    return stats, skipped


def attr_table(data: dict, channel: str, md: bool = False) -> str:
    stats, sk = attr_stats(data, channel)
    ch = channel.upper()
    note = (f"bỏ qua {sk['no_result']} thử nghiệm chưa có kết quả thắng/thua (hoà, không kết luận, đang chạy) "
            f"và {sk['no_attrs']} chưa gán thuộc tính; {sk['same_group']} lượt nhóm thuộc tính không đổi giữa các nhánh")
    if not stats:
        return f"{ch}: chưa có thử nghiệm nào đủ thuộc tính và kết quả; {note}"
    rows = sorted(stats.items(), key=lambda kv: (kv[0][0], -sum(kv[1]), kv[0][1]))
    if md:
        L = [f"**{ch}** (tư liệu tham khảo, không phải công thức)", "", "| nhóm | thuộc tính | thắng | thua | n |", "|---|---|---:|---:|---:|"]
        L += [f"| {d} | {v} | {w} | {l} | {w + l} |" for (d, v), (w, l) in rows]
        L += ["", f"Ghi chú: {note}."]
        return "\n".join(L)
    L = [f"{ch}: thuộc tính theo số lần thắng/thua ({note})"]
    L += [f"  {d:<10} {v:<12} thắng {w} thua {l} n={w + l}" for (d, v), (w, l) in rows]
    return "\n".join(L)


def _kv(items, name: str) -> dict:
    out = {}
    for it in items or []:
        k, sep, v = it.partition("=")
        if not sep:
            raise ValueError(f"{name}: cần dạng nhãn=số, nhận {it!r}")
        out[k.strip()] = v.strip()
    return out


def _parse_attr(items) -> dict:
    """'t1:title_kind=tu_khoa,thumb_kind=mat_lon' -> {'t1': {...}}."""
    out: dict = {}
    for it in items or []:
        lab, sep, rest = it.partition(":")
        if not sep:
            raise ValueError(f"--attr cần dạng nhãn:khoá=giá trị,..., nhận {it!r}")
        out.setdefault(lab.strip(), {}).update(_kv(rest.split(","), "--attr"))
    return out


def _row(t: dict) -> str:
    res = t["result"] or "đang chạy"
    if t["winner"]:
        res += f" {t['winner']}"
    if t["share"] is not None:
        res += f" {t['share']:g}%"
    return f"{t['video_id']:<13} {t['channel']:<4} {t['mode']:<5} {t['start']}→{t['due']}  {res:<18} {t['topic']}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="ab_log")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list")
    p.add_argument("--channel")
    p.add_argument("--open", action="store_true")
    p = sub.add_parser("due")
    p.add_argument("--today")
    p = sub.add_parser("add")
    p.add_argument("--video", required=True)
    p.add_argument("--channel", required=True)
    p.add_argument("--topic", required=True)
    p.add_argument("--mode", required=True, choices=MODES)
    p.add_argument("--start", required=True)
    p.add_argument("--due")
    p.add_argument("--due-days", type=int, default=DEFAULT_DUE_DAYS)
    p.add_argument("--variant", action="append", default=[])
    p.add_argument("--notes", default="")
    p.add_argument("--exp", help="số/nhãn thí nghiệm v5 (tuỳ chọn), ví dụ 4")
    p.add_argument("--angle", help="góc của biến thể (tuỳ chọn), ví dụ 'số nghịch lý'")
    p.add_argument("--attr", action="append", default=[], help="thuộc tính một nhánh, ví dụ t1:title_kind=tu_khoa,thumb_kind=mat_lon")
    p = sub.add_parser("overdue")
    p.add_argument("--today")
    p = sub.add_parser("tag")
    p.add_argument("video")
    p.add_argument("--variant", required=True, help="số nhánh (2) hoặc nhãn (t2)")
    p.add_argument("--title-kind")
    p.add_argument("--thumb-kind")
    p = sub.add_parser("record")
    p.add_argument("--video", required=True)
    p.add_argument("--result", required=True, choices=RESULTS)
    p.add_argument("--winner")
    p.add_argument("--share", type=float)
    p.add_argument("--notes")
    p.add_argument("--impressions", action="append", default=[], help="lượt hiển thị từng nhánh, nhãn=số (lặp được)")
    p.add_argument("--ctr", action="append", default=[], help="CTR %% từng nhánh, nhãn=số (lặp được)")
    p.add_argument("--ended", help="ngày kết thúc thật YYYY-MM-DD")
    p.add_argument("--reason", help="lý do khi để trống kết quả")
    p = sub.add_parser("patterns")
    p.add_argument("--channel")
    p.add_argument("--write", action="store_true")
    p.add_argument("--by-attr", action="store_true", help="gộp thắng/thua theo thuộc tính phương án")
    p.add_argument("--md", action="store_true", help="như --by-attr, in bảng markdown")
    p = sub.add_parser("pick")
    p.add_argument("--impressions", required=True)
    p.add_argument("--week")
    p.add_argument("--per-channel", type=int, default=PER_CHANNEL_PER_WEEK)
    a = ap.parse_args(argv)

    data = load()
    try:
        if a.cmd == "list":
            for t in data["tests"]:
                if (a.channel and t["channel"] != a.channel.upper()) or (a.open and t["result"]):
                    continue
                print(_row(t))
        elif a.cmd == "due":
            rows = due(data, a.today)
            print(f"{len(rows)} thử nghiệm đến hạn nhập kết quả")
            for t in rows:
                print(_row(t))
        elif a.cmd == "add":
            due_d = a.due or (_d(a.start) + timedelta(days=a.due_days)).isoformat()
            print(_row(add(data, a.video, a.channel, a.topic, a.mode, a.start, due_d, a.variant, a.notes, a.exp, a.angle,
                           _parse_attr(a.attr) or None)))
            save(data)
        elif a.cmd == "record":
            print(_row(record(data, a.video, a.result, a.winner, a.share, a.notes,
                              _kv(a.impressions, "--impressions"), _kv(a.ctr, "--ctr"), a.ended, a.reason)))
            save(data)
        elif a.cmd == "tag":
            print(_row(tag(data, a.video, a.variant, a.title_kind, a.thumb_kind)))
            save(data)
        elif a.cmd == "overdue":
            rows = overdue(data, a.today)
            print(f"{len(rows)} thử nghiệm quá hạn chưa có kết quả")
            for t, n in rows:
                print(f"{_row(t)}  (quá {n} ngày)")
        elif a.cmd == "patterns":
            for ch in ([a.channel] if a.channel else ["CL", "MIM", "CK"]):
                if a.by_attr or a.md:
                    print(attr_table(data, ch, a.md) + ("\n" if a.md else ""))
                else:
                    print(patterns(data, ch, a.write)[1])
            if a.write:
                save(data)
        elif a.cmd == "pick":
            imp = json.loads(Path(a.impressions).read_text(encoding="utf-8"))
            for ch, vids in pick(data, imp, a.week, a.per_channel).items():
                print(f"{ch}: {', '.join(vids) or '(không còn chỗ / không còn video)'}")
            save(data)
    except ValueError as e:
        print(f"lỗi: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    sys.exit(main())
