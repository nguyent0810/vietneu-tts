"""Nạp dữ liệu vào sổ video (#975). Đọc file đã có trên đĩa, KHÔNG gọi API, không mở trình duyệt.

  ingest_api(conn, dir183, channel)        bản chụp của scripts/analytics_pull_183.py -> chuỗi theo ngày (nguồn api183)
  ingest_studio(conn, folder, channel)     thư mục `webauto studio collect` -> lượt hiển thị, CTR... (nguồn studio)
  build_features(conn, root, channels)     spec.json, plan.md, chNN.json, sổ đa dạng, upload_log -> bảng features
  after_pull(out_root, channel)            móc cho analytics_pull_183.py: không bao giờ ném lỗi ra ngoài

Mỗi hàm trả dict báo cáo {"added", "seen", "warnings": [...]}. File thiếu hoặc hỏng thì ghi vào warnings và làm
tiếp phần còn lại. Số liệu thiếu thì KHÔNG ghi (không ghi số 0).
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import video_ledger as vl  # noqa: E402

ROOT = _HERE.parents[1]
CHANNELS = ("MIM", "CK", "CL")
SHORT_MAX_S = 180   # cùng ngưỡng webauto/studio_summary.py: heuristic, chỉ dùng khi không có slug

# cột API -> tên số đo
_API_WINDOW = {"views": "views", "estimatedMinutesWatched": "minutes", "averageViewDuration": "avd",
               "averageViewPercentage": "avp", "subscribersGained": "subs", "engagedViews": "engaged"}
_API_DAY = {"views": "views", "estimatedMinutesWatched": "minutes", "subscribersGained": "subs"}
_STUDIO_PERIOD = {"7d": "w7", "28d": "w28", "90d": "w90", "365d": "w365", "lifetime": "life"}
_STUDIO_METRIC = {"views": "views", "watch_h": "hours", "subs": "subs", "impressions": "impressions",
                  "ctr": "ctr", "avp": "avp", "avd_s": "avd"}


def _report() -> dict:
    return {"added": 0, "seen": 0, "warnings": []}


def _read_json(path: Path, rep: dict):
    if not path.is_file():
        rep["warnings"].append(f"thiếu file {path.name}")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        rep["warnings"].append(f"file {path.name} hỏng ({type(e).__name__})")
        return None


def _iso_seconds(d) -> float | None:
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", str(d or ""))
    if not m or not any(m.groups()):
        return None
    h, mi, s = m.groups()
    return int(h or 0) * 3600 + int(mi or 0) * 60 + float(s or 0)


def _record_pull(conn, channel, source, end_day, fetched_at, rep):
    conn.execute("INSERT INTO pull (channel, source, end_day, fetched_at, added, seen, note) VALUES (?,?,?,?,?,?,?)",
                 (channel, source, end_day, fetched_at, rep["added"], rep["seen"],
                  "; ".join(rep["warnings"]) or None))
    conn.commit()


# ── API 183 ─────────────────────────────────────────────────────────────────

def ingest_api(conn, dir183: Path, channel: str) -> dict:
    rep = _report()
    dir183 = Path(dir183)
    meta = _read_json(dir183 / "meta.json", rep) or {}
    end = meta.get("end")
    fetched = meta.get("fetched_at") or vl._now()
    rows: list[tuple] = []

    vids = _read_json(dir183 / "videos.json", rep)
    for v in vids if isinstance(vids, list) else []:
        if not isinstance(v, dict) or not v.get("id"):
            continue
        dur = _iso_seconds(v.get("duration"))
        kind = None if dur is None else ("short" if dur <= SHORT_MAX_S else "long")
        vl.put_video_meta(conn, v["id"], channel, published_at=v.get("published_at"), duration_s=dur,
                          privacy=v.get("privacy"), kind=kind)
        if end:
            rows.append((v["id"], channel, end, "api183", "views_life", v.get("views_life")))

    for key, n in (("d7", 7), ("d28", 28), ("d365", 365)):
        blob = _read_json(dir183 / f"byvideo_{key}.json", rep)
        if not isinstance(blob, dict):
            continue
        day = blob.get("end") or end
        if not day:
            rep["warnings"].append(f"byvideo_{key}.json không có ngày kết thúc")
            continue
        for r in blob.get("rows") or []:
            if not isinstance(r, dict) or not r.get("video"):
                continue
            for col, name in _API_WINDOW.items():
                rows.append((r["video"], channel, day, "api183", f"{name}_w{n}", r.get(col)))

    days = _read_json(dir183 / "video_x_day.json", rep)
    if isinstance(days, dict):
        bad = 0
        for vid, rec in days.items():
            if not isinstance(rec, dict) or not rec.get("ok"):
                bad += 1
                continue
            for r in rec.get("rows") or []:
                if not isinstance(r, dict) or not r.get("day"):
                    continue
                for col, name in _API_DAY.items():
                    rows.append((vid, channel, str(r["day"])[:10], "api183", name, r.get(col)))
        if bad:
            rep["warnings"].append(f"video_x_day: {bad} video không có số theo ngày (API từ chối hoặc lỗi), không ghi 0")

    rep["added"], rep["seen"] = vl.add_obs_many(conn, rows, fetched)
    _record_pull(conn, channel, "api183", end, fetched, rep)
    return rep


# ── Studio ──────────────────────────────────────────────────────────────────

def ingest_studio(conn, folder: Path, channel: str) -> dict:
    rep = _report()
    folder = Path(folder)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    try:
        from webauto import studio_summary as ss
        manifest, data = ss.load(folder)
        videos, _totals, truncated = ss.merge_videos(data)
    except Exception as e:  # noqa: BLE001  # thư mục thiếu/manifest hỏng/CSV lạ: báo, không ném
        rep["warnings"].append(f"không đọc được thư mục Studio ({type(e).__name__}: {e})")
        return rep
    failed = [f"{i.get('report')}/{i.get('period')}" for i in manifest.get("reports", []) if i.get("status") != "ok"]
    if failed:
        rep["warnings"].append("báo cáo Studio thiếu (cào hỏng): " + ", ".join(sorted(set(failed))[:12]))
    if truncated:
        rep["warnings"].append("bảng cắt ở 500 dòng: " + ", ".join(truncated))
    if not videos:
        rep["warnings"].append("không có bảng `videos` nào trong thư mục Studio")
        return rep
    day = str(manifest.get("collected") or vl._now())[:10]
    fetched = str(manifest.get("collected") or vl._now())
    missing: Counter = Counter()
    rows = []
    for vid, v in videos.items():
        if v.get("duration_s") is not None or v.get("published"):
            old = vl.get_video_meta(conn, vid) or {}
            if not old:   # Studio chỉ bổ sung video chưa có trong API; giờ đăng Studio chỉ có ngày nên không ghi đè
                vl.put_video_meta(conn, vid, channel, duration_s=v.get("duration_s"),
                                  kind=v.get("format"))
        for per, suffix in _STUDIO_PERIOD.items():
            m = v.get(per)
            if not m:
                continue
            for key, name in _STUDIO_METRIC.items():
                val = m.get(key)
                if val is None:
                    missing[f"{name}_{suffix}"] += 1
                else:
                    rows.append((vid, channel, day, "studio", f"{name}_{suffix}", val))
    for name, n in sorted(missing.items()):
        if name.split("_")[0] in ("impressions", "ctr"):
            rep["warnings"].append(f"thiếu {name}: {n} video không có số (không ghi 0)")
    rep["added"], rep["seen"] = vl.add_obs_many(conn, rows, fetched)
    _record_pull(conn, channel, "studio", day, fetched, rep)
    return rep


# ── đặc trưng ───────────────────────────────────────────────────────────────

_CUT = re.compile(r"\s+\(|\s+[—–]\s+|\s+-\s+|;|\.\s|:\s")


def short_label(raw: str | None, limit: int = 60) -> str | None:
    """Nhãn gọn để gom nhóm: bỏ phần giải thích sau ' (', dấu gạch, ';' hoặc ':'. Bản đầy đủ nằm ở cột *_raw."""
    if not raw:
        return None
    s = re.sub(r"\s+", " ", str(raw)).strip()
    s = _CUT.split(s, maxsplit=1)[0].strip(" .,:*_")
    return s[:limit] or None


def _plan_fields_module():
    p = ROOT / "motion" / "long" / "plan_fields.py"
    spec = importlib.util.spec_from_file_location("_ledger_plan_fields", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _ro(path: Path) -> sqlite3.Connection:
    c = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=30.0)
    c.row_factory = sqlite3.Row
    return c


def _load_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _topic_features(root: Path, topic: str, ledger_rows: list, channel: str, pf, rep) -> dict:
    d = root / "data" / "long" / topic
    out: dict = {"topic": topic, "production_id": topic}
    spec = _load_json(d / "spec.json") if (d / "spec.json").is_file() else None
    if spec is None:
        rep["warnings"].append(f"{topic}: thiếu hoặc hỏng spec.json")
        spec = {}
    led = next((r for r in reversed(ledger_rows) if r.get("topic") == topic and r.get("channel") == channel), {})
    out["look"] = spec.get("look") or led.get("look") or None
    out["style"] = out["look"]
    out["theme"] = spec.get("theme") or led.get("theme") or None
    out["voice"] = spec.get("voice") or None
    yt = spec.get("youtube") if isinstance(spec.get("youtube"), dict) else {}
    tags = yt.get("tags")
    if isinstance(tags, list) and tags:
        out["tags"] = ", ".join(str(t) for t in tags)
    plan = d / "plan.md"
    if plan.is_file():
        try:
            fields = pf.parse(plan.read_text(encoding="utf-8"))
        except OSError:
            fields = {}
        for key, col in (("dạng", "dang"), ("khuôn", "khuon"), ("cụm cầu", "cum_cau"), ("lăng kính", "lang_kinh")):
            if key in fields:
                out[col + "_raw"] = fields[key]
                out[col] = short_label(fields[key])
        out["hook_type"] = out.get("dang")
        out["topic_cluster"] = out.get("cum_cau")
    scenes: Counter = Counter()
    bgm: Counter = Counter()
    for f in sorted(d.glob("ch*.json")) if d.is_dir() else []:
        if not re.fullmatch(r"ch\d+\.json", f.name):
            continue
        c = _load_json(f)
        if not isinstance(c, dict):
            rep["warnings"].append(f"{topic}/{f.name} hỏng")
            continue
        for s in c.get("scenes") or []:
            if isinstance(s, dict) and s.get("type"):
                scenes[str(s["type"])] += 1
        b = c.get("bgm")
        if isinstance(b, dict) and b.get("file"):
            bgm[str(b["file"])] += 1
    if scenes:
        out["scene_counts"] = json.dumps(dict(sorted(scenes.items())), ensure_ascii=False)
        out["visuals_count"] = sum(scenes.values())
    if bgm:
        out["bgm"] = bgm.most_common(1)[0][0]
    elif led.get("bgm"):
        out["bgm"] = str(led["bgm"][0]) if isinstance(led["bgm"], list) else str(led["bgm"])
    script = d / "script.md"
    if script.is_file():
        try:
            words = sum(len(ln.split()) for ln in script.read_text(encoding="utf-8").splitlines()
                        if ln.strip() and not ln.lstrip().startswith("#"))
            out["script_word_count"] = words or None
        except OSError:
            pass
    return out


def build_features(conn, root: Path | None = None, channels=CHANNELS, state_db: Path | None = None) -> dict:
    """Mỗi dòng upload_log state `done` (có video_id) của các kênh -> một dòng features. Không suy ra được: NULL."""
    rep = _report()
    root = Path(root or ROOT)
    state_db = Path(state_db or root / "state.sqlite")
    if not state_db.is_file():
        rep["warnings"].append("thiếu state.sqlite: không dựng được đặc trưng")
        return rep
    pf = _plan_fields_module()
    led = _load_json(root / "data" / "variety" / "ledger.json") if (root / "data" / "variety" / "ledger.json").is_file() else None
    if not isinstance(led, list):
        rep["warnings"].append("thiếu hoặc hỏng data/variety/ledger.json (look/nhạc chỉ lấy từ spec và chNN.json)")
        led = []
    try:
        st = _ro(state_db)
        ups = st.execute("SELECT channel, slug, video_id, publish_at FROM upload_log WHERE state='done' "
                         "AND video_id IS NOT NULL AND video_id<>'' AND channel IN (%s)" % ",".join("?" * len(channels)),
                         tuple(channels)).fetchall()
        st.close()
    except sqlite3.Error as e:
        rep["warnings"].append(f"không đọc được upload_log ({type(e).__name__})")
        return rep
    now = vl._now()
    for r in ups:
        ch, slug, vid, pub = r["channel"], r["slug"] or "", r["video_id"], r["publish_at"]
        is_long = slug.startswith("long-")
        f: dict = {"channel": ch, "kind": "long" if is_long else "short", "lane": "long" if is_long else "short",
                   "publish_at": pub, "built_at": now}
        if pub:
            try:
                f["publish_hour"] = datetime.fromisoformat(str(pub).replace("Z", "+00:00")).astimezone(timezone.utc).hour
            except ValueError:
                pass
        if is_long:
            f.update(_topic_features(root, slug[5:], led, ch, pf, rep))
        meta = vl.get_video_meta(conn, vid)
        if meta and meta.get("duration_s"):
            f["duration_s"] = meta["duration_s"]
            if f.get("script_word_count"):
                f["pacing_wpm"] = round(f["script_word_count"] / (meta["duration_s"] / 60), 1)
        vl.put_features(conn, vid, **f)
        rep["added"] += 1
    rep["seen"] = len(ups)
    return rep


# ── móc cho analytics_pull_183.py ───────────────────────────────────────────

def after_pull(out_root: Path, channel: str) -> None:
    """Gọi sau khi kéo xong một kênh. In tóm tắt; mọi lỗi thành một dòng cảnh báo, không bao giờ ném ra ngoài."""
    try:
        out_root = Path(out_root)
        conn = vl.open_ledger(os.environ.get(vl.ENV_DB) or out_root / "video_ledger.sqlite")
        try:
            rep = ingest_api(conn, out_root / channel / "183", channel)
        finally:
            conn.close()
        print(f"  sổ video: +{rep['added']} dòng mới ({rep['seen']} quan sát)", flush=True)
        for w in rep["warnings"]:
            print(f"  ! sổ video: {w}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"  ! sổ video: bỏ qua ({type(e).__name__}: {e})", flush=True)
