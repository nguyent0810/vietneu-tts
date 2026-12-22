"""Đề xuất ảnh từ kho dùng chung 6 kênh cho một Long (#984). CHỈ ĐỌC, CHỈ ĐỀ XUẤT, không tự gắn ảnh.

    python scripts/asset_pick.py <topic> [--channel mim|ck|cl] [--per-scene 5] [--all] [--no-write]
    python scripts/asset_pick.py <topic> --share [--video-id ID --apply]

Dùng TRƯỚC khi gọi ảnh AI hay tìm stock. Với mỗi cảnh cần ảnh trong `data/long/<topic>/chNN.json` (cảnh có khoá ảnh `img`/`bg`
chưa có file `output/long/<topic>/img/<khoá>.jpg`; thêm `--all` để xét mọi cảnh có khoá ảnh), lệnh hỏi danh mục chung
(`library/assets/shared/*.jsonl`) theo mô tả cảnh (câu lời, nhãn, tiêu đề, prompt `ai_prompts.md`), loại tài sản kênh đã dùng
(sổ `shared/used/` và `video_da_dung` của manifest local nếu có), loại ảnh gần trùng nhau (pHash), rồi in vài ứng viên kèm mã
tài sản, tag, nguồn, lô. Kết quả ghi ra MỘT file: `output/long/<topic>/asset_pick.json`. Không sửa `chNN.json`, không kéo file,
không ghi gì khác (`--no-write`: chỉ in).

Người dựng chọn rồi tự chạy lệnh đã in sẵn:
    python library/tools/assets.py shared-pull --batch <lô> --pham-vi <kênh>,chung
    python library/tools/assets.py place <topic> <khoá ảnh> <mã tài sản>
`place` ghi file phụ `<khoá>.json` có `asset_id`; khi đăng, `publish_long.py` ghi "đã dùng" cho mọi ảnh có mã đó.

`--share` (chỉ đọc nếu không có `--apply`): tỉ lệ hình lấy từ kho = số ảnh của topic có mã tài sản / tổng số ảnh.
`--apply` (cần `--video-id` hoặc `pub/result.json`) ghi một dòng vào bảng mở rộng `x_kho_anh` của sổ video (#975).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import sys
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
CHANNELS = ("mim", "ck", "cl", "bud", "fs", "vsd")
MIN_SCORE = 2.0
NEAR_BITS = 6
STOP = set("""và của là có không một những các này đó cho với trong khi ra vào được đã sẽ rất nhưng thì mà cũng như
 the a an of in on at to for with and or by from is are was were this that it its""".split())


def fold(text) -> str:
    s = unicodedata.normalize("NFD", str(text or "").lower()).replace("đ", "d")
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def tokens(text) -> list[str]:
    stop = {fold(x) for x in STOP}
    return [t for t in re.findall(r"[a-z0-9]+", fold(text)) if len(t) >= 3 and t not in stop and not t.isdigit()]


CODE_REPO = Path(__file__).resolve().parents[2]   # mã của kho luôn lấy từ chính repo này (dữ liệu có thể ở repo khác khi test)


def load_assets(repo: Path | None = None):
    spec = importlib.util.spec_from_file_location("library_assets_pick", Path(repo or CODE_REPO) / "library" / "tools" / "assets.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- cảnh cần ảnh
def _jload(p: Path):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def scene_keys(scene: dict) -> list[str]:
    """Khoá ảnh của một cảnh (giống build_long._scene_image_keys, không tính video)."""
    keys = [scene.get("img"), scene.get("bg")]
    for part in (scene.get("a"), scene.get("b")):
        if isinstance(part, dict):
            keys.append(part.get("img"))
    for pin in scene.get("pins") or []:
        if isinstance(pin, dict):
            keys.append(pin.get("img"))
    for item in scene.get("items") or []:
        if isinstance(item, dict) and item.get("img"):
            keys.append(item.get("img"))
    return [k for k in dict.fromkeys(keys) if isinstance(k, str) and k]


def scene_text(scene: dict, lines: list) -> str:
    """Mô tả cảnh: câu lời ở vị trí `at` và các chữ trên cảnh (nhãn, tiêu đề, trích dẫn)."""
    parts = []
    at = scene.get("at")
    if isinstance(at, int) and 0 <= at < len(lines) and isinstance(lines[at], dict):
        parts.append(str(lines[at].get("t") or ""))
    for k in ("title", "text", "cap", "caption", "illus", "sub"):
        if isinstance(scene.get(k), str):
            parts.append(scene[k])
    label = scene.get("label")
    if isinstance(label, dict):
        parts += [str(label.get("k") or ""), str(label.get("v") or "")]
    elif isinstance(label, str):
        parts.append(label)
    for it in scene.get("kin") or scene.get("items") or []:
        if isinstance(it, dict) and isinstance(it.get("text"), str):
            parts.append(it["text"])
    return " ".join(p for p in parts if p)


def prompts_for(topic_dir: Path) -> dict:
    """{"ai05": prompt tiếng Anh} từ ai_prompts.md nếu có (cùng khuôn ai_fallback.parse_prompts_md)."""
    p = Path(topic_dir) / "ai_prompts.md"
    if not p.is_file():
        return {}
    out = {}
    for blk in re.split(r"(?m)^## ", p.read_text(encoding="utf-8"))[1:]:
        m = re.match(r"ai_?(\d+)", blk)
        pm = re.search(r"(?m)^- Prompt:\s*(.+)$", blk)
        if m and pm:
            out["ai%02d" % int(m.group(1))] = pm.group(1).strip()
    return out


def needed_scenes(topic: str, creator: Path | None = None, include_all: bool = False) -> list[dict]:
    """Cảnh cần ảnh, theo thứ tự chương/cảnh. Mỗi mục: chapter, index, type, key, text, prompt."""
    creator = creator or ROOT
    sd, od = Path(creator) / "data" / "long" / topic, Path(creator) / "output" / "long" / topic
    spec = _jload(sd / "spec.json") or {}
    names = spec.get("chapters") or sorted(f.stem for f in sd.glob("ch*.json"))
    slots = prompts_for(sd)
    out = []
    for name in names:
        ch = _jload(sd / f"{name}.json")
        if not isinstance(ch, dict):
            continue
        lines = ch.get("lines") or []
        for i, sc in enumerate(ch.get("scenes") or []):
            if not isinstance(sc, dict):
                continue
            for key in scene_keys(sc):
                if not include_all and (od / "img" / f"{key}.jpg").is_file():
                    continue
                if key in out_keys(out, name):
                    continue
                out.append({"chapter": name, "index": i, "type": sc.get("type"), "key": key,
                            "text": scene_text(sc, lines), "prompt": slots.get(key, "")})
    return out


def out_keys(out: list[dict], chapter: str) -> set:
    return {o["key"] for o in out if o["chapter"] == chapter}


# ---------------------------------------------------------------- danh mục
def catalog(repo: Path, A, channel: str, today: date | None = None) -> list[dict]:
    """Bản ghi ảnh của danh mục chung hợp phạm vi `channel` (kênh trước, rồi chung), đã trừ tài sản kênh đó đã dùng.
    Thêm `batch`, `hang` (kenh|chung), `phash` nếu có. Chỉ đọc."""
    shared = Path(repo) / "library" / "assets" / "shared"
    today = today or date.today()
    channels = A.load_channels(Path(repo) / "library" / "channels")
    qset = A.expand_pham_vi_query(channel, channels)
    loc = A.kho_loc_for(channel, channels) if hasattr(A, "kho_loc_for") else {}
    used = A.load_shared_used(shared)
    side = A.load_phash_sidecar(shared) if hasattr(A, "load_phash_sidecar") else {}
    local = {}
    manifest = Path(repo) / "library" / "assets" / "manifest.jsonl"
    if manifest.is_file():
        try:
            local = {r.get("asset_id"): r for r in A.load_manifest(manifest)}
        except (OSError, ValueError):
            local = {}
    out = []
    for batch, rec in A.shared_records(shared):
        if rec.get("kind") != "img" or not rec.get("asset_id"):
            continue
        s = A.pham_vi_set(rec)
        is_kenh, is_chung = bool((s & qset) - {"chung"}), "chung" in s
        if not (is_kenh or is_chung):
            continue
        if loc and not A.passes_kho_loc(rec, loc):
            continue
        aid = rec["asset_id"]
        if A.shared_used_blocks(used.get(aid), channel, today):
            continue
        mine = local.get(aid) or {}
        if any(isinstance(u, dict) and A.norm_kenh(u.get("kenh")) == channel for u in mine.get("video_da_dung") or []):
            continue
        row = dict(rec)
        row.update(batch=batch, hang="kenh" if is_kenh else "chung")
        if not row.get("phash") and side.get(aid):
            row["phash"] = side[aid]
        out.append(row)
    return out


GENERIC_TAGS = {"minh", "hoa", "chung", "long", "tap", "vai", "kenh", "the", "gioi"}   # tag khuôn của kho, không mô tả cảnh


def _doc_tokens(rec: dict) -> dict[str, float]:
    tags = rec.get("tags") or {}
    w: dict[str, float] = {}
    for t in tokens(" ".join(str(x).replace("_", " ") for x in (tags.get("core") or []) + (tags.get("domain") or []))):
        if t not in GENERIC_TAGS:
            w[t] = max(w.get(t, 0), 3.0)
    for t in tokens(Path(str(rec.get("file") or rec.get("path") or "")).stem.replace("_", " ")):
        w[t] = max(w.get(t, 0), 2.0)
    for t in tokens(rec.get("prompt") or ""):
        w[t] = max(w.get(t, 0), 1.0)
    return w


def rank_scene(scene: dict, pool: list[dict], docs: list[dict[str, float]], idf: dict[str, float], per_scene: int) -> list[dict]:
    # Khớp theo từ của lời Việt (tag kho là tiếng Việt không dấu) và của prompt tiếng Anh. Không nạp bảng dịch của BUD/FS:
    # bảng đó thuộc ngữ vựng kênh khác, và nạp nó phải chèn gốc repo vào sys.path của tiến trình creator_v2.
    q = tokens(scene["text"]) + tokens(scene.get("prompt", "")) * 2
    qset = dict.fromkeys(q)
    scored = []
    for rec, doc in zip(pool, docs):
        hit = sorted(t for t in qset if t in doc)
        score = sum(doc[t] * idf.get(t, 0.0) for t in hit)
        if hit and score >= MIN_SCORE:
            scored.append((-score - (0.5 if rec["hang"] == "kenh" else 0.0), str(rec["asset_id"]), rec, hit, score))
    scored.sort(key=lambda r: (r[0], r[1]))
    picked, hashes = [], []
    for _s, _a, rec, hit, score in scored:
        h = None
        if isinstance(rec.get("phash"), str):
            try:
                h = int(rec["phash"], 16)
            except ValueError:
                h = None
        if h is not None and any((h ^ o).bit_count() <= NEAR_BITS for o in hashes):
            continue   # gần trùng ảnh đã đề xuất cho cảnh này
        if h is not None:
            hashes.append(h)
        picked.append((rec, hit, score))
        if len(picked) >= per_scene:
            break
    return [candidate(r, hit, score) for r, hit, score in picked]


def candidate(rec: dict, hit: list[str], score: float) -> dict:
    tags = rec.get("tags") or {}
    src = rec.get("source") or {}
    return {"asset_id": rec["asset_id"], "score": round(score, 2), "match": hit[:8], "hang": rec["hang"],
            "pham_vi": rec.get("pham_vi"), "batch": rec["batch"], "file": rec.get("file"),
            "tags": {"core": list(tags.get("core") or [])[:6], "domain": list(tags.get("domain") or [])[:6]},
            "source": {k: src.get(k) for k in ("type", "tool", "ref") if src.get(k)}, "w": rec.get("w"), "h": rec.get("h")}


def pick(topic: str, channel: str, per_scene: int = 5, include_all: bool = False, creator: Path | None = None,
         repo: Path | None = None, today: date | None = None) -> dict:
    creator, repo = creator or ROOT, repo or REPO
    A = load_assets()
    pool = catalog(repo, A, channel, today)
    docs = [_doc_tokens(r) for r in pool]
    df: dict[str, int] = {}
    for d in docs:
        for t in d:
            df[t] = df.get(t, 0) + 1
    n = max(len(pool), 1)
    idf = {t: math.log(1 + n / c) for t, c in df.items()}
    od = Path(creator) / "output" / "long" / topic
    taken = set()
    for js in (od / "img").glob("*.json"):
        meta = _jload(js)
        if isinstance(meta, dict) and meta.get("asset_id"):
            taken.add(meta["asset_id"])
    scenes = []
    for sc in needed_scenes(topic, creator, include_all):
        rows = [r for r in rank_scene(sc, pool, docs, idf, per_scene + len(taken)) if r["asset_id"] not in taken][:per_scene]
        scenes.append({**{k: sc[k] for k in ("chapter", "index", "type", "key")}, "text": sc["text"][:200], "candidates": rows})
    batches = sorted({c["batch"] for s in scenes for c in s["candidates"]})
    return {"topic": topic, "channel": channel, "pool": len(pool), "scenes": scenes,
            "commands": {"shared_pull": [f"python library/tools/assets.py shared-pull --batch {b} --pham-vi {channel},chung" for b in batches]}}


def render(result: dict) -> str:
    out = [f"== asset_pick {result['topic']} (kênh {result['channel']}, kho {result['pool']} ảnh hợp kênh) =="]
    for s in result["scenes"]:
        out.append(f"\n[{s['chapter']} cảnh {s['index']} {s['type']}] khoá {s['key']}: {s['text'][:90]}")
        if not s["candidates"]:
            out.append("   (kho chưa có ứng viên hợp: dùng ảnh AI hoặc stock như thường)")
        for c in s["candidates"]:
            tag = ",".join(c["tags"]["core"][:3] + c["tags"]["domain"][:3])
            out.append(f"   {c['asset_id']}  điểm {c['score']}  lô {c['batch']}  {c['hang']}  tag: {tag}  khớp: {','.join(c['match'][:4])}")
            out.append(f"      place: python library/tools/assets.py place {result['topic']} {s['key']} {c['asset_id']}")
    if result["commands"]["shared_pull"]:
        out.append("\nKéo file về máy trước khi place (chạy một lần mỗi lô):")
        out += [f"   {c}" for c in result["commands"]["shared_pull"]]
    out.append("\nChỉ là đề xuất: người dựng chọn, công cụ không gắn ảnh vào cảnh.")
    return "\n".join(out)


# ---------------------------------------------------------------- tỉ lệ hình từ kho (#975)
def library_share(topic: str, creator: Path | None = None) -> dict:
    """Số ảnh của topic có mã tài sản trong file phụ trên tổng số ảnh `img/*.jpg`. Chỉ đọc."""
    creator = creator or ROOT
    img = Path(creator) / "output" / "long" / topic / "img"
    files = sorted(img.glob("*.jpg")) if img.is_dir() else []
    ids = []
    for f in files:
        meta = _jload(f.with_suffix(".json"))
        if isinstance(meta, dict) and meta.get("asset_id"):
            ids.append(str(meta["asset_id"]))
    total = len(files)
    return {"n_images": total, "n_library": len(ids), "share": round(len(ids) / total, 4) if total else 0.0,
            "asset_ids": sorted(set(ids))}


def record_share(topic: str, video_id: str, ledger_path=None, creator: Path | None = None) -> dict:
    """Ghi tỉ lệ vào bảng mở rộng `x_kho_anh` của sổ video (#975); chỉ dùng ensure_ext_table/put_ext."""
    creator = creator or ROOT
    spec = importlib.util.spec_from_file_location("video_ledger_pick", Path(creator) / "tools" / "lead" / "video_ledger.py")
    VL = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = VL
    spec.loader.exec_module(VL)
    share = library_share(topic, creator)
    conn = VL.open_ledger(ledger_path)
    try:
        VL.ensure_ext_table(conn, "kho_anh", {"n_images": "INTEGER", "n_library": "INTEGER", "share": "REAL",
                                              "asset_ids": "TEXT", "topic": "TEXT", "computed_at": "TEXT"})
        VL.put_ext(conn, "kho_anh", video_id, n_images=share["n_images"], n_library=share["n_library"],
                   share=share["share"], asset_ids=json.dumps(share["asset_ids"]), topic=topic,
                   computed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    finally:
        conn.close()
    return share


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Đề xuất ảnh từ kho chung cho một Long (chỉ đọc, không tự gắn).")
    ap.add_argument("topic")
    ap.add_argument("--channel", choices=CHANNELS, help="mặc định theo spec.json của topic")
    ap.add_argument("--per-scene", type=int, default=5)
    ap.add_argument("--all", action="store_true", help="xét cả cảnh đã có file ảnh")
    ap.add_argument("--no-write", action="store_true", help="chỉ in, không ghi asset_pick.json")
    ap.add_argument("--share", action="store_true", help="tính tỉ lệ hình từ kho thay vì đề xuất")
    ap.add_argument("--apply", action="store_true", help="với --share: ghi vào sổ video")
    ap.add_argument("--video-id", default=None)
    ap.add_argument("--ledger", default=None, help="đường dẫn sổ video (mặc định theo video_ledger.default_path)")
    args = ap.parse_args(argv)
    topic = args.topic
    if args.share:
        share = library_share(topic)
        print(json.dumps(share, ensure_ascii=False))
        if args.apply:
            vid = args.video_id or (_jload(ROOT / "output" / "long" / topic / "pub" / "result.json") or {}).get("video_id")
            if not vid:
                print("Chưa có video_id (truyền --video-id hoặc đăng xong để có pub/result.json).", file=sys.stderr)
                return 1
            record_share(topic, vid, args.ledger)
            print(f"đã ghi x_kho_anh cho {vid}")
        elif share["n_images"]:
            print("(chưa ghi sổ video: thêm --apply)", file=sys.stderr)
        return 0
    spec = _jload(ROOT / "data" / "long" / topic / "spec.json")
    channel = args.channel or str((spec or {}).get("channel") or "").lower()
    if channel not in CHANNELS:
        print(f"Không rõ kênh của {topic}: truyền --channel ({'|'.join(CHANNELS)}).", file=sys.stderr)
        return 2
    result = pick(topic, channel, args.per_scene, args.all)
    print(render(result))
    if not args.no_write:
        out = ROOT / "output" / "long" / topic / "asset_pick.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\nđã ghi {out.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from factory.console import utf8_console  # noqa: E402
    utf8_console()
    raise SystemExit(main())
