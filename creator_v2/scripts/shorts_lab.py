"""Sổ thí nghiệm Shorts: ghi khuôn + biến đổi + giả thuyết, chấm view 24 h, báo cáo.

    python scripts/shorts_lab.py add <video_id> --channel MIM|CK|CL --publish 2026-12-10T03:00:00Z \
        --format "<khuôn>" --variable "<biến đổi duy nhất>" --hypothesis "<giả thuyết>" [--spec p] [--title t] \
        [--style-sheet <tên>] [--exp 6 --arm A|B]     # khuôn rút từ data/style_sheets/<tên>/ (scripts/style_sheet.py); báo cáo gom thêm theo tên này
    python scripts/shorts_lab.py add --from-store <slug-trong-store> --format ... --variable ... --hypothesis ...
        # lấy video_id/publish/title/kênh từ factory.store (slug CL = "cl-hs-<spec>"); đây là đường dùng cho Shorts
    python scripts/shorts_lab.py add --from-result output/.../result.json --channel CK --format ... \
        --variable ... --hypothesis ...      # chỉ cho result.json của video DÀI (motion/long/publish_long.py); Shorts không ghi file này
    python scripts/shorts_lab.py add-batch data/stier/lab_batch_X.json [spec-hoặc-glob ...] [--dry]
        # ghi cả lô một lần: video_id + publish_at từ store, format/variable/hypothesis/style_sheet từ sidecar
        # (thiếu thì lấy spec["lab"]); bỏ qua Short đã có trong sổ hoặc chưa upload (chưa có video_id)
    python scripts/shorts_lab.py check [--now ISO] [--threshold 1000]   # CHỈ ĐỌC YouTube (videos.list statistics)
    python scripts/shorts_lab.py report [--days 7]                      # in + ghi output/ops/shorts_lab_report.md
    python scripts/shorts_lab.py hide [--verdict fail] [--channel X] [--video ID ...] [--apply]
        # ẩn (private) các Short verdict fail KHÔNG có style_sheet (khuôn cũ); mặc định chạy khô, --apply mới ghi

Sổ: output/ops/shorts_lab.jsonl (mỗi dòng một Short; output/ nằm trong gitignore).
`check` dùng factory.analytics.HttpAnalytics (client đã xác thực của repo). Mỗi Short đủ 24 h
sau giờ đăng mà chưa có verdict thì ghi views_24h, likes, comments, verdict pass/fail, checked_at.
Chạy lại `check` không đổi dòng đã chấm. Lưu ý: views_24h lấy từ viewCount tại lúc check
(xấp xỉ, lớn hơn 24 h nếu check muộn); lúc ghi có kèm hours_at_check.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

LEDGER = ROOT / "output/ops/shorts_lab.jsonl"
REPORT = ROOT / "output/ops/shorts_lab_report.md"
CHANNELS = ("MIM", "CK", "CL")
DEFAULT_THRESHOLD = 1000
WINDOW = timedelta(hours=24)


def parse_ts(s: str) -> datetime:
    d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)


def iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def load(path: Path | None = None) -> list[dict]:
    path = path or LEDGER
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def save(rows: list[dict], path: Path | None = None) -> None:
    path = path or LEDGER
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def from_result(p: Path) -> dict:
    """Đọc result.json do luồng upload ghi; chấp nhận vài tên khoá."""
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    pub = next((d[k] for k in ("publish_at", "publishAt", "scheduled_at", "published_at", "publishedAt") if d.get(k)), None)
    return {"video_id": d.get("video_id") or d.get("id"), "publish": pub,
            "title": d.get("title"), "channel": d.get("channel")}


SPECS = ROOT / "data/stier/specs"
THEME_CHANNEL = {"mim": "MIM", "gridcard": "MIM", "ck": "CK", "case": "CL"}


def store_slug(channel: str, spec_name: str) -> str:
    """Slug trong factory.store: Short CL có tiền tố cl-hs-, MIM/CK dùng đúng tên spec."""
    return f"cl-hs-{spec_name}" if channel == "CL" else spec_name


def from_store(conn, channel: str | None, slug: str) -> dict | None:
    """Đọc video_id/publish_at/channel từ bảng item; None nếu chưa có hàng."""
    q, args = "SELECT channel, slug, stage, video_id, publish_at FROM item WHERE slug = ?", [slug]
    if channel:
        q, args = q + " AND channel = ?", args + [channel]
    r = conn.execute(q, args).fetchone()
    return None if r is None else {"channel": r[0], "slug": r[1], "stage": r[2], "video_id": r[3], "publish": r[4]}


def batch_entries(targets: list[str], specs_dir: Path | None = None) -> list[dict]:
    """Mỗi target: file sidecar lab_batch_*.json (danh sách mục) hoặc tên/glob spec. Trả danh sách mục {spec, ...}."""
    specs_dir = specs_dir or SPECS
    out, seen = [], set()
    for t in targets:
        p = Path(t)
        found = []
        if p.suffix == ".json" and p.is_file():
            data = json.loads(p.read_text(encoding="utf-8"))
            found = data if isinstance(data, list) else data.get("entries", [])
        else:
            found = [{"spec": q.stem} for q in sorted(specs_dir.glob(f"{t}.json"))]
            if not found:
                raise SystemExit(f"{t}: không phải file sidecar cũng không khớp spec nào trong {specs_dir}")
        for e in found:
            if e["spec"] not in seen:
                seen.add(e["spec"])
                out.append(e)
    return out


def collect_batch(entries: list[dict], rows: list[dict], conn, specs_dir: Path | None = None) -> tuple[list[dict], list[tuple[str, str]]]:
    """(các tham số add_row sẵn sàng, [(spec, lý do bỏ qua)]). Không ghi gì."""
    specs_dir = specs_dir or SPECS
    todo, skipped = [], []
    for e in entries:
        name = e["spec"]
        sp = specs_dir / f"{name}.json"
        spec = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
        lab = spec.get("lab") or {}
        ch = e.get("channel") or THEME_CHANNEL.get(spec.get("theme"))
        if ch not in CHANNELS:
            skipped.append((name, "không xác định được kênh")); continue
        st = from_store(conn, ch, store_slug(ch, name))
        if not st or not st["video_id"] or st["stage"] in ("failed", "replaced"):
            skipped.append((name, "chưa upload (store chưa có video_id)")); continue
        if any(r["video_id"] == st["video_id"] for r in rows) or any(r.get("spec") == name for r in rows):
            skipped.append((name, "đã có trong sổ")); continue
        pick = lambda k: e.get(k) or lab.get(k)
        fmt, var, hyp = pick("format"), pick("variable"), pick("hypothesis")
        if not (fmt and var and hyp):
            skipped.append((name, "thiếu format/variable/hypothesis ở sidecar và spec.lab")); continue
        todo.append({"video_id": st["video_id"], "channel": ch, "publish": st["publish"], "fmt": fmt, "variable": var,
                     "hypothesis": hyp, "spec": name, "title": spec.get("title"), "style_sheet": pick("style_sheet"),
                     "exp": pick("exp"), "arm": pick("arm")})
    return todo, skipped


def add_row(rows: list[dict], *, video_id: str, channel: str, publish: str, fmt: str, variable: str,
            hypothesis: str, spec: str | None = None, title: str | None = None, style_sheet: str | None = None,
            exp: str | None = None, arm: str | None = None) -> dict:
    if channel not in CHANNELS:
        raise SystemExit(f"kênh phải thuộc {CHANNELS}")
    if any(r["video_id"] == video_id for r in rows):
        raise SystemExit(f"{video_id} đã có trong sổ")
    row = {"video_id": video_id, "channel": channel, "publish_at": iso(parse_ts(publish)), "format": fmt,
           "variable": variable, "hypothesis": hypothesis, "spec": spec, "title": title,
           "status": "pending", "added_at": iso(datetime.now(timezone.utc))}
    if style_sheet:   # tuỳ chọn: dòng không có style sheet giữ nguyên khuôn cũ
        row["style_sheet"] = style_sheet
    if exp not in (None, ""):   # tuỳ chọn (v5): thí nghiệm + nhánh; dòng cũ không có khoá này
        row["exp"] = str(exp)
    if arm:
        row["arm"] = str(arm).upper()
    rows.append(row)
    return row


def default_fetcher(channel: str):
    """Trả hàm ids -> {id: {"views","likes","comments"}} qua HttpAnalytics (đọc, 1 đơn vị quota/50 id)."""
    from factory.analytics import VIDEOS, HttpAnalytics
    import urllib.parse
    a = HttpAnalytics.open(channel)

    def fetch(ids: list[str]) -> dict[str, dict]:
        out = {}
        for i in range(0, len(ids), 50):
            q = urllib.parse.urlencode({"part": "statistics", "id": ",".join(ids[i:i + 50])})
            for it in a._http.get_json(f"{VIDEOS}?{q}").get("items", []):
                s = it.get("statistics", {})
                out[it["id"]] = {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                                 "comments": int(s.get("commentCount", 0))}
        return out
    return fetch


def run_check(rows: list[dict], now: datetime, threshold: int = DEFAULT_THRESHOLD, fetcher_for=default_fetcher) -> int:
    due = [r for r in rows if not r.get("verdict") and now >= parse_ts(r["publish_at"]) + WINDOW]
    done = 0
    for ch in CHANNELS:
        mine = [r for r in due if r["channel"] == ch]
        if not mine:
            continue
        stats = fetcher_for(ch)([r["video_id"] for r in mine])
        for r in mine:
            s = stats.get(r["video_id"])
            if s is None:                      # video vắng (xoá/riêng tư): để pending, không chấm bừa
                r["note"] = "không thấy video khi check"
                continue
            r.update(views_24h=s["views"], likes=s.get("likes"), comments=s.get("comments"),
                     hours_at_check=round((now - parse_ts(r["publish_at"])).total_seconds() / 3600, 1),
                     verdict="pass" if s["views"] >= threshold else "fail", threshold=threshold,
                     status="checked", checked_at=iso(now))
            r.pop("note", None)
            done += 1
    return done


def _summ(rs: list[dict]) -> str:
    v = [r["views_24h"] for r in rs]
    best, worst = max(rs, key=lambda r: r["views_24h"]), min(rs, key=lambda r: r["views_24h"])
    t = lambda r: f"{(r.get('title') or r['video_id'])[:40]} ({r['views_24h']})"
    return (f"{len(rs)} | {sum(r['verdict'] == 'pass' for r in rs)} | {int(statistics.median(v))} | {t(best)} | {t(worst)}")


def make_report(rows: list[dict], days: int, now: datetime) -> str:
    since = now - timedelta(days=days)
    rs = [r for r in rows if r.get("verdict") and parse_ts(r["publish_at"]) >= since]
    pend = sum(1 for r in rows if not r.get("verdict") and parse_ts(r["publish_at"]) >= since)
    out = [f"# Shorts lab: {days} ngày gần nhất (đến {iso(now)})", "",
           f"Đã chấm: {len(rs)}, chờ chấm: {pend}", ""]
    head = "| n | pass | median views_24h | tốt nhất | tệ nhất |\n|---|---|---|---|---|"
    out += ["## Theo kênh", "", "| kênh | " + head.split("\n")[0][2:], "|---" + head.split("\n")[1], ]
    for ch in CHANNELS:
        g = [r for r in rs if r["channel"] == ch]
        if g:
            out.append(f"| {ch} | {_summ(g)} |")
    out += ["", "## Theo khuôn", "", "| kênh | khuôn | biến đổi | " + head.split("\n")[0][2:],
            "|---|---|---" + head.split("\n")[1]]
    keys = sorted({(r["channel"], r["format"]) for r in rs})
    for ch, f in keys:
        g = [r for r in rs if r["channel"] == ch and r["format"] == f]
        out.append(f"| {ch} | {f} | {'; '.join(sorted({r['variable'] for r in g}))} | {_summ(g)} |")
    out += ["", "## Giả thuyết", ""]
    for ch, f in keys:
        for h in sorted({r["hypothesis"] for r in rs if r["channel"] == ch and r["format"] == f}):
            g = [r for r in rs if r["channel"] == ch and r["format"] == f and r["hypothesis"] == h]
            out.append(f"- {ch} / {f}: {h} -> {sum(r['verdict'] == 'pass' for r in g)}/{len(g)} pass")
    sheets = sorted({(r["channel"], r["style_sheet"]) for r in rs if r.get("style_sheet")})
    if sheets:   # chỉ in khi có Short ghi style sheet (scripts/style_sheet.py)
        out += ["", "## Theo style sheet", "", "| kênh | style sheet | " + head.split("\n")[0][2:], "|---|---" + head.split("\n")[1]]
        for ch, name in sheets:
            out.append(f"| {ch} | {name} | {_summ([r for r in rs if r['channel'] == ch and r.get('style_sheet') == name])} |")
    out += _arm_block(rs)
    return "\n".join(out) + "\n"


def select_hide(rows: list[dict], verdict: str = "fail", channel: str | None = None,
                video_ids: list[str] | None = None) -> list[dict]:
    """Dòng sổ cần ẩn: verdict khớp (mặc định fail), không style_sheet (khuôn cũ), chưa hidden. Không gọi API."""
    want = set(video_ids or [])
    return [r for r in rows
            if r.get("verdict") == verdict and not r.get("style_sheet") and r.get("status") != "hidden"
            and (not channel or r["channel"] == channel) and (not want or r["video_id"] in want)]


def run_hide(rows: list[dict], todo: list[dict], now: datetime, apply: bool = False,
             channel_for=None, save_fn=None, out=print) -> dict:
    """Ẩn từng kênh một; dừng khi hết quota. Dòng đã private chỉ ghi sổ, không gọi ghi lên YouTube."""
    from factory.publish import QuotaExceeded, PublishError
    res = {"hidden": 0, "already_private": 0, "missing": 0, "quota_stop": False, "errors": 0}
    if not apply:
        for r in todo:
            out(f"sẽ ẩn {r['video_id']} ({r['channel']}) {(r.get('title') or '')[:50]}")
        return res
    for ch in CHANNELS:
        mine = [r for r in todo if r["channel"] == ch]
        if not mine:
            continue
        chan = channel_for(ch)
        for r in mine:
            try:
                cur = chan.api.get_video(r["video_id"], "status")
                if cur is None:
                    out(f"bỏ qua {r['video_id']}: không thấy video trên kênh")
                    res["missing"] += 1
                    continue
                if cur["status"].get("privacyStatus") == "private":
                    res["already_private"] += 1
                else:
                    chan.hide(r["video_id"])
                    res["hidden"] += 1
            except QuotaExceeded as exc:
                out(f"DỪNG: hết quota ở kênh {ch} ({str(exc)[:80]})")
                res["quota_stop"] = True
                return res
            except PublishError as exc:
                out(f"lỗi {r['video_id']}: {str(exc)[:120]}")
                res["errors"] += 1
                continue
            r.update(status="hidden", hidden_at=iso(now))
            out(f"đã ẩn {r['video_id']} ({ch})")
            if save_fn:
                save_fn(rows)
    return res


MIN_ARM_N = 5


def _arm_block(rs: list[dict]) -> list[str]:
    """Median views_24h và tỷ lệ >= ngưỡng theo (exp, arm). Chỉ in khi có Short gắn exp/arm; n < 5 ghi 'chưa đủ mẫu'."""
    keys = sorted({(r["exp"], r.get("arm") or "-") for r in rs if r.get("exp")})
    if not keys:
        return []
    out = ["", "## Theo thí nghiệm / nhánh (median theo lô, không phán từng Short)", "",
           "| exp | nhánh | n | median views_24h | % đạt ngưỡng | ghi chú |", "|---|---|---|---|---|---|"]
    for e, arm in keys:
        g = [r for r in rs if r.get("exp") == e and (r.get("arm") or "-") == arm]
        v = [r["views_24h"] for r in g]
        share = 100 * sum(x >= DEFAULT_THRESHOLD for x in v) / len(v)
        note = "chưa đủ mẫu" if len(g) < MIN_ARM_N else ""
        out.append(f"| {e} | {arm} | {len(g)} | {int(statistics.median(v))} | {share:.0f}% | {note} |")
    return out


def main(argv=None) -> int:
    from factory.console import utf8_console
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("video_id", nargs="?")
    a.add_argument("--channel", choices=CHANNELS)
    a.add_argument("--publish")
    a.add_argument("--format", dest="fmt", required=True)
    a.add_argument("--variable", required=True)
    a.add_argument("--hypothesis", required=True)
    a.add_argument("--spec")
    a.add_argument("--title")
    a.add_argument("--from-result", help="result.json của video DÀI (publish_long.py); Shorts dùng --from-store")
    a.add_argument("--from-store", help="slug trong factory.store: lấy video_id/publish/title/kênh từ đó")
    a.add_argument("--style-sheet", help="tên thư mục trong data/style_sheets/ mà khuôn này rút ra (tuỳ chọn)")
    a.add_argument("--exp", help="số thí nghiệm v5 (tuỳ chọn), ví dụ 6")
    a.add_argument("--arm", choices=("A", "B", "a", "b"), help="nhánh của thí nghiệm (tuỳ chọn)")
    b = sub.add_parser("add-batch")
    b.add_argument("targets", nargs="+", help="file lab_batch_*.json hoặc tên/glob spec")
    b.add_argument("--dry", action="store_true", help="chỉ in, không ghi sổ")
    c = sub.add_parser("check")
    c.add_argument("--now")
    c.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD)
    h = sub.add_parser("hide")
    h.add_argument("--verdict", default="fail", choices=("fail",), help="chỉ fail; pass không bao giờ bị đụng")
    h.add_argument("--channel", choices=CHANNELS)
    h.add_argument("--video", action="append", default=[], help="video_id cụ thể (lặp được)")
    h.add_argument("--apply", action="store_true", help="ghi thật; mặc định chạy khô")
    r = sub.add_parser("report")
    r.add_argument("--days", type=int, default=7)
    r.add_argument("--now")
    ns = ap.parse_args(argv)
    rows = load()
    if ns.cmd == "add-batch":
        from factory import store
        with store.connect() as conn:
            todo, skipped = collect_batch(batch_entries(ns.targets), rows, conn)
        for kw in todo:
            if not ns.dry:
                add_row(rows, **kw)
            print(f"{'sẽ thêm' if ns.dry else 'đã thêm'} {kw['video_id']} ({kw['channel']}) {kw['spec']}")
        for name, why in skipped:
            print(f"bỏ qua {name}: {why}")
        if todo and not ns.dry:
            save(rows)
        print(f"{len(todo)} thêm, {len(skipped)} bỏ qua")
    elif ns.cmd == "add":
        fr = from_result(Path(ns.from_result)) if ns.from_result else {}
        if ns.from_store:
            from factory import store
            with store.connect() as conn:
                st = from_store(conn, ns.channel, ns.from_store)
            if not st or not st["video_id"]:
                ap.error(f"{ns.from_store}: store chưa có video_id (chưa upload?)")
            fr = {"video_id": st["video_id"], "publish": st["publish"], "channel": st["channel"], "title": fr.get("title")}
        vid, ch = ns.video_id or fr.get("video_id"), ns.channel or fr.get("channel")
        pub, title = ns.publish or fr.get("publish"), ns.title or fr.get("title")
        if ns.from_store and not title and ns.spec and (SPECS / f"{ns.spec}.json").is_file():
            title = json.loads((SPECS / f"{ns.spec}.json").read_text(encoding="utf-8")).get("title")
        if not (vid and ch and pub):
            ap.error("thiếu video_id/--channel/--publish (hoặc --from-store / --from-result chứa đủ)")
        row = add_row(rows, video_id=vid, channel=ch, publish=pub, fmt=ns.fmt, variable=ns.variable,
                      hypothesis=ns.hypothesis, spec=ns.spec, title=title, style_sheet=ns.style_sheet,
                      exp=ns.exp, arm=ns.arm)
        save(rows)
        print(f"đã thêm {row['video_id']} ({row['channel']}), pending")
    elif ns.cmd == "hide":
        todo = select_hide(rows, ns.verdict, ns.channel, ns.video)
        now = datetime.now(timezone.utc)
        if ns.apply and todo:
            from factory import store
            from factory.channel import Channel
            with store.connect() as conn:   # cùng đường auth với unschedule.py: Channel.open
                res = run_hide(rows, todo, now, True, lambda c: Channel.open(c, conn), save)
        else:
            res = run_hide(rows, todo, now, False)
        print(f"{len(todo)} Short khuôn cũ verdict {ns.verdict} " + ("" if ns.apply else "(CHẠY KHÔ, thêm --apply để ẩn thật) ") + str(res))
    elif ns.cmd == "check":
        now = parse_ts(ns.now) if ns.now else datetime.now(timezone.utc)
        n = run_check(rows, now, ns.threshold)
        save(rows)
        print(f"đã chấm {n} Short")
    else:
        now = parse_ts(ns.now) if ns.now else datetime.now(timezone.utc)
        md = make_report(rows, ns.days, now)
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(md, encoding="utf-8")
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
