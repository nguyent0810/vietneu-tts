"""Hiệu chỉnh look (thiết kế 04/12 §6.1). Không tự ghi cấu hình: enforce = người thêm id vibe MỚI (`fs.2`, `mode: enforce`,
`calibrated`) vào `library/look/profiles.json` theo số `dist` in ra.

    .venv/bin/python tools/long/look_calibrate.py fetch-model                 # tải trọng số CLIP một lần (chunks_cache/models)
    .venv/bin/python tools/long/look_calibrate.py collect fs [--episodes 8]   # gom asset tập đã duyệt + ứng viên đã chấm lúc fill
    .venv/bin/python tools/long/look_calibrate.py sheet fs [out.jpg] [--all]  # tờ ảnh đánh số các dòng chưa có nhãn
    .venv/bin/python tools/long/look_calibrate.py label fs 12,13,40=bad 77=culture:th 5-9=good
    .venv/bin/python tools/long/look_calibrate.py dist fs [--vibe fs.1]       # phân bố điểm + ngưỡng đề xuất
    .venv/bin/python tools/long/look_calibrate.py tone-ref fs [--episodes 6]  # mean/std LAB ảnh AI kênh (tone)

Bộ nhãn `library/look/calib_<kênh>.jsonl` (trong git: sha + đường dẫn tương đối + nhãn, không ảnh). Mục tiêu trước enforce
(PO 04/12): ~200 ảnh có nhãn mỗi kênh (≥ 150 good, ≥ 40 bad, ≥ 15 culture:* với FS); ngưỡng loại oan ≤ 2 % ảnh tốt.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CALIB_DIR = ROOT / "library" / "look"
FP_MAX = 0.02            # loại oan tối đa (PO 04/12)
BAD_MIN = 0.30           # ngưỡng đó phải loại được ≥ 30 % ảnh xấu, không thì "vibe không tách được, giữ shadow"
VIBE_DEFAULT = {"fs": "fs.1", "bud": "bud.1"}


def ai_images(channel: str, episodes: int = 6, per: int = 10) -> list[Path]:
    """Ảnh AI `ai_b*.png` của `episodes` plan gần nhất cùng kênh (theo giờ sửa plan), tối đa `per` ảnh/tập, rải đều."""
    from tools.long import media_plan as M
    plans = sorted(M.DATA.glob("plan_L_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    out: list[Path] = []
    n = 0
    for p in plans:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        rows = data if isinstance(data, list) else [data]
        row = next((r for r in rows if isinstance(r, dict) and r.get("id")), None)
        if not row or str(row.get("series") or "fs").lower() != channel:
            continue
        files = sorted((M.ROOT / M.media_rel(row["id"])).glob("ai_b*.png"))
        if not files:
            continue
        step = max(1, len(files) // per)
        out += files[::step][:per]
        n += 1
        if n >= episodes:
            break
    return out


def tone_ref(channel: str, episodes: int = 6, per: int = 10) -> dict | None:
    import hf_tone
    stats = [s for s in (hf_tone.measure(p) for p in ai_images(channel, episodes, per)) if s]
    if not stats:
        return None
    med = lambda k, c: round(statistics.median(s[k][c] for s in stats), 1)  # noqa: E731
    return {"mean": [med("mean", c) for c in range(3)], "std": [med("std", c) for c in range(3)], "n": len(stats)}


# ---------------- bộ nhãn vibe (PR 2) ----------------
def calib_path(channel: str) -> Path:
    return CALIB_DIR / f"calib_{channel}.jsonl"


def load_rows(channel: str) -> list[dict]:
    p = calib_path(channel)
    if not p.is_file():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def save_rows(channel: str, rows: list[dict]) -> Path:
    p = calib_path(channel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    return p


def _rel(p: Path) -> str:
    try:
        return str(Path(p).resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return str(p)


def _abs(s: str) -> Path:
    p = Path(s)
    return p if p.is_absolute() else ROOT / p


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def merge(rows: list[dict], new: list[dict]) -> list[dict]:
    """Thêm dòng mới theo sha256 (giữ nhãn đã gắn tay); đánh số `n` tăng dần, ổn định qua các lần collect."""
    have = {r["sha256"]: r for r in rows}
    nxt = max([int(r.get("n") or 0) for r in rows] + [0]) + 1
    out = list(rows)
    for r in new:
        old = have.get(r["sha256"])
        if old is not None:
            if old.get("label") is None and r.get("label"):
                old["label"] = r["label"]
            continue
        r = {**r, "n": nxt}
        nxt += 1
        have[r["sha256"]] = r
        out.append(r)
    return out


def _stock_file(item: dict) -> Path | None:
    import hf_stockvideo
    import stock_image
    prov = str(item.get("provider") or "pexels")
    folder = stock_image.CACHE_DIR / "pexels_long" if prov == "pexels" else hf_stockvideo._cache() / prov
    if not folder.is_dir():
        return None
    return next((f for f in sorted(folder.glob(f"*_{item.get('id')}.*")) if f.suffix in (".jpg", ".jpeg", ".png", ".mp4")), None)


def collect(channel: str, episodes: int = 8) -> list[dict]:
    """Asset thật của `episodes` tập gần nhất trong sổ cái hình (đã qua qa_gate --approve) -> `good` (id trong thư viện chặn
    -> `bad`), cộng ứng viên đã chấm lúc fill/prepare (log hf_vibe, chưa nhãn) của kênh."""
    from tools.long import media_blocklist as MB, media_plan as M, visual_ledger as VL
    blocked = MB.ids(channel, None)
    script_of: dict[str, list[str]] = {}
    out: list[dict] = []
    for pid, _ent in VL.recent(channel, n=episodes):
        try:
            _, row = M.load(pid)
        except Exception:  # noqa: BLE001
            continue
        script = script_of.setdefault(pid, [str(x) for x in row.get("script") or []])
        for line, s in M._tone_shots(row):
            if s.get("kind") == "asset" or s.get("provider") == "pexels":
                continue
            f = M.media_file(s, upscaled=False)
            if f is None or not Path(f).is_file():
                continue
            sid = M._spec_id(s) if s.get("kind") != "local" else ""
            out.append({"sha256": _sha(f), "path": _rel(f), "source": M.tone_source(s), "role": s.get("role"),
                        "episode": pid, "line": line, "text_vi": script[line - 1] if 0 < line <= len(script) else "",
                        "label": "bad" if sid and sid in blocked else "good"})
        for item in VL.stock_sidecar(pid):
            f = _stock_file(item)
            if f is not None:
                bad = str(item.get("id")) in blocked or f"{item.get('provider') or 'pexels'}:{item.get('id')}" in blocked
                line = int(item.get("line") or 0)
                out.append({"sha256": _sha(f), "path": _rel(f), "source": str(item.get("provider") or "pexels"),
                            "episode": pid, "line": line, "text_en": item.get("query"),
                            "text_vi": script[line - 1] if 0 < line <= len(script) else "", "label": "bad" if bad else "good"})
    import hf_vibe
    log = hf_vibe.CACHE / "scores.jsonl"
    for x in log.read_text(encoding="utf-8").splitlines() if log.is_file() else []:
        try:
            r = json.loads(x)
        except ValueError:
            continue
        f = Path(str(r.get("path") or ""))
        vid = str(r.get("vibe") or "")
        if (vid.split(".")[0] if channel == "fs" else vid.split(".")[0][:3]) != channel or not f.is_file():
            continue
        text_vi = str(r.get("text_vi") or "")
        if not text_vi and r.get("pid") and r.get("line"):   # log cũ không ghi lời: tra kịch bản tập
            pid = str(r["pid"])
            if pid not in script_of:
                try:
                    script_of[pid] = [str(x) for x in M.load(pid)[1].get("script") or []]
                except Exception:  # noqa: BLE001
                    script_of[pid] = []
            sc, ln = script_of[pid], int(r["line"])
            text_vi = sc[ln - 1] if 0 < ln <= len(sc) else ""
        out.append({"sha256": _sha(f), "path": _rel(f), "source": r.get("kind") or "public", "role": r.get("role"),
                    "episode": r.get("pid"), "line": r.get("line"), "text_en": r.get("q"), "text_vi": text_vi, "label": None})
    return out


def parse_labels(args: list[str]) -> dict[int, str]:
    """`12,13,40=bad 77=culture:th 5-9=good` -> {12: bad, 13: bad, 40: bad, 77: culture:th, 5..9: good}; `=none` gỡ nhãn."""
    out: dict[int, str] = {}
    for a in args:
        if "=" not in a:
            raise ValueError(f"nhãn thiếu '=': {a!r}")
        nums, lab = a.split("=", 1)
        if not re.fullmatch(r"good|bad|culture:\w+|none", lab):
            raise ValueError(f"nhãn lạ {lab!r} (good | bad | culture:<mã> | none)")
        for part in nums.split(","):
            if "-" in part:
                lo, hi = (int(x) for x in part.split("-", 1))
                out.update({k: lab for k in range(lo, hi + 1)})
            elif part.strip():
                out[int(part)] = lab
    return out


def apply_labels(rows: list[dict], labels: dict[int, str]) -> int:
    n = 0
    for r in rows:
        if int(r.get("n") or 0) in labels:
            lab = labels[int(r["n"])]
            r["label"] = None if lab == "none" else lab
            n += 1
    return n


def _thumb(path: Path, w: int, h: int):
    try:
        import hf_vibe
        if path.suffix.lower() in hf_vibe.VIDEO_EXT:
            ims = hf_vibe._frames(path, (0.5,))
            if not ims:
                return None
            t = ims[0]
        else:
            t = hf_vibe._open_image(path)
        t = t.copy()
        t.thumbnail((w, h))
        return t
    except Exception:  # noqa: BLE001
        return None


def sheet(rows: list[dict], out: Path, scores: dict | None = None, title: str = "") -> Path:
    """Tờ ảnh 384×216, 5 cột: số dòng `n` + nguồn + nhãn (+ điểm vibe) để gắn nhãn tay bằng `label`."""
    from PIL import Image, ImageDraw
    from tools.long.look_sheet import _font
    W, H, C = 384, 216, 5
    nrow = max(1, (len(rows) + C - 1) // C)
    im = Image.new("RGB", (W * C, 40 + nrow * (H + 26)), (18, 18, 20))
    d = ImageDraw.Draw(im)
    d.text((8, 10), title or f"{len(rows)} dòng", fill=(230, 230, 230), font=_font(20))
    f = _font(16)
    for k, r in enumerate(rows):
        x, y = (k % C) * W, 40 + (k // C) * (H + 26)
        tile = _thumb(_abs(r["path"]), W, H)
        if tile is not None:
            im.paste(tile, (x + (W - tile.width) // 2, y + (H - tile.height) // 2))
        s = (scores or {}).get(r["sha256"])
        d.text((x + 6, y + H + 3), f"#{r['n']} {r.get('source') or ''} {r.get('label') or ''}"
               + (f" s={s:+.3f}" if s is not None else ""), fill=(240, 220, 150), font=f)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=88)
    return out


def _pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def scores_for(rows: list[dict], vibe_id: str) -> dict[str, float]:
    import hf_vibe
    out = {}
    for r in rows:
        v = hf_vibe.vibe(_abs(r["path"]), vibe_id)
        if v is not None:
            out[r["sha256"]] = v["s"]
    return out


def dist(rows: list[dict], scores: dict[str, float]) -> dict:
    """Phân bố + ngưỡng đề xuất: reject_below = ngưỡng CAO nhất loại oan ≤ FP_MAX ảnh `good`; warn_below = p15 của good.
    Ở ngưỡng đó loại được < BAD_MIN ảnh `bad` -> separable False ("vibe không tách được, giữ shadow")."""
    good = [scores[r["sha256"]] for r in rows if r.get("label") == "good" and r["sha256"] in scores]
    bad = [scores[r["sha256"]] for r in rows if r.get("label") == "bad" and r["sha256"] in scores]
    qs = (0.02, 0.05, 0.25, 0.5, 0.75, 0.95)
    by: dict[str, list[float]] = {}
    for r in rows:
        if r["sha256"] in scores:
            for key in (f"label:{r.get('label')}", f"source:{r.get('source')}"):
                by.setdefault(key, []).append(scores[r["sha256"]])
    table, best = [], None
    for t in sorted(set(round(x, 4) for x in good + bad)) + [round(max(good + bad, default=0) + 1e-4, 4)]:
        fp = sum(x < t for x in good) / len(good) if good else 0.0
        tp = sum(x < t for x in bad) / len(bad) if bad else 0.0
        table.append({"t": t, "fp_good": round(fp, 4), "caught_bad": round(tp, 4)})
        if fp <= FP_MAX:
            best = (t, fp, tp)
    out = {"n_good": len(good), "n_bad": len(bad), "table": table,
           "pct": {k: {**{f"p{int(q * 100)}": round(_pct(v, q), 4) for q in qs}, "n": len(v)} for k, v in sorted(by.items())}}
    out["separable"] = False
    if best and good:
        out.update(reject_below=best[0], fp_good=round(best[1], 4), caught_bad=round(best[2], 4),
                   warn_below=round(_pct(good, 0.15), 4), separable=bool(bad) and best[2] >= BAD_MIN)
    return out


def _culture_report(rows: list[dict], vibe_id: str) -> list[str]:
    import hf_vibe
    sets = hf_vibe.profile(vibe_id).get("culture") or []
    lines = []
    for r in rows:
        lab = str(r.get("label") or "")
        if lab.startswith("culture:") or (lab == "good" and r.get("text_vi")):
            c = hf_vibe.culture(_abs(r["path"]), str(r.get("text_vi") or ""), sets)
            if c or lab.startswith("culture:"):
                lines.append(f"  #{r['n']} nhãn {lab} -> {(c['v'] + ' ' + str(c['o'])) if c else 'không xét (lời/gate)'}")
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["tone-ref", "collect", "sheet", "label", "dist", "fetch-model"])
    ap.add_argument("channel", nargs="?", choices=["fs", "bud"])
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--episodes", type=int, default=None)
    ap.add_argument("--per", type=int, default=10)
    ap.add_argument("--vibe", default=None)
    ap.add_argument("--all", action="store_true", help="sheet: cả dòng đã có nhãn")
    a = ap.parse_args(argv)
    if a.cmd == "fetch-model":   # đường DUY NHẤT tải trọng số CLIP (fill/prepare không bao giờ gọi mạng cho mô hình)
        import hf_vibe
        return hf_vibe.main(["--fetch-model"])
    if not a.channel:
        ap.error("thiếu kênh (fs | bud)")
    ch = a.channel
    if a.cmd == "tone-ref":
        ref = tone_ref(ch, a.episodes or 6, a.per)
        if ref is None:
            print(f"không tìm thấy ảnh AI kênh {ch}")
            return 1
        print(json.dumps({"ref": {**ref, "from": f"AI {ch}, {a.episodes or 6} tập gần nhất"}}, ensure_ascii=False))
        print("(chép vào id tone MỚI trong library/look/profiles.json nếu muốn đổi tham chiếu; không sửa id đã phát hành)")
        return 0
    rows = load_rows(ch)
    if a.cmd == "collect":
        merged = merge(rows, collect(ch, a.episodes or 8))
        p = save_rows(ch, merged)
        labs = [r.get("label") for r in merged]
        print(f"{p}: {len(merged)} dòng (+{len(merged) - len(rows)}); good {labs.count('good')}, bad {labs.count('bad')}, "
              f"culture {sum(1 for x in labs if str(x).startswith('culture:'))}, chưa nhãn {labs.count(None)}")
        return 0
    if a.cmd == "label":
        n = apply_labels(rows, parse_labels(a.rest))
        save_rows(ch, rows)
        print(f"gắn {n} nhãn")
        return 0
    vibe_id = a.vibe or VIBE_DEFAULT[ch]
    if a.cmd == "sheet":
        pick = rows if a.all else [r for r in rows if r.get("label") is None]
        out = Path(a.rest[0]) if a.rest else ROOT / "output" / f"look_calib_{ch}.jpg"
        sc = scores_for(pick, vibe_id)
        pick.sort(key=lambda r: sc.get(r["sha256"], 9.0))
        print(sheet(pick, out, sc, f"calib {ch} · vibe {vibe_id} · {len(pick)} dòng (điểm thấp trước)"))
        return 0
    res = dist(rows, scores_for(rows, vibe_id))
    print(f"vibe {vibe_id}: good {res['n_good']}, bad {res['n_bad']}")
    for k, v in res["pct"].items():
        print(f"  {k:24s} n={v['n']:4d}  " + "  ".join(f"{q} {x:+.3f}" for q, x in v.items() if q != "n"))
    if "reject_below" in res:
        print(f"đề xuất: reject_below {res['reject_below']:+.3f} (loại oan {res['fp_good']:.1%} good, bắt {res['caught_bad']:.1%} "
              f"bad); warn_below {res['warn_below']:+.3f}")
    if not res["separable"]:
        print("vibe không tách được, giữ shadow")
    for x in _culture_report(rows, vibe_id) if ch == "fs" else []:
        print(x)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
