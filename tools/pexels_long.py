"""Pexels-only Long resolution, frozen before chapter splitting.

Uses the existing credential loader and asset_safety protocol. Tests replace
both credential/network boundaries; enrichment never imports this module.
"""
from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import asset_safety
import stock_image


def _slow_video(data: bytes, duration: float, max_h: int | None = None) -> bytes:
    """Freeze a deterministic 6s center excerpt at 0.8x, with audio removed.

    MP4 từ Pexels thường đặt moov ở cuối file -> không đọc được qua pipe (cần seek);
    ghi ra file tạm rồi mới cắt (Lead 25/11, lỗi khi tải thật).
    `max_h` (Pixabay/Coverr, 03/12): hạ về ≤ max_h dòng; None = lệnh ffmpeg cũ, không đổi một ký tự."""
    import tempfile
    source_duration = max(0.0, float(duration or 0))
    excerpt = min(6.0, source_duration) if source_duration else 6.0
    start = max(0.0, (source_duration - excerpt) / 2)
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "in.mp4", Path(tmp) / "out.mp4"
        src.write_bytes(data)
        args = ["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{excerpt:.3f}",
                "-vf", "setpts=1.25*PTS" + (f",scale=-2:'min({int(max_h)},ih)'" if max_h else ""), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)]
        result = subprocess.run(args, capture_output=True, check=False)
        out = dst.read_bytes() if dst.exists() else b""
    if result.returncode or len(out) < 4096:
        raise ValueError("Pexels video không thể cắt/slow 0.8x an toàn bằng ffmpeg")
    return out


HDR_TRANSFER = ("smpte2084", "arib-std-b67")


def is_hdr(path: Path) -> bool:
    """Clip HDR (PQ/HLG). Một clip HDR làm HyperFrames dựng cả chương ở chế độ HDR: HEVC 10-bit, chậm ~10 lần,
    và ghép chung với chương H.264 thì hỏng hình (L_bud_tyluuly 18/12, L_bud_nanda 20/12). Ảnh / không có ffprobe -> False."""
    if Path(path).suffix.lower() not in (".mp4", ".mov", ".webm", ".m4v"):
        return False
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=color_transfer", "-of", "csv=p=0", str(path)],
                             capture_output=True, text=True, timeout=30, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return out.strip().lower() in HDR_TRANSFER


def has_visible_text(path: Path, min_words: int = 2) -> bool:
    """OCR (tesseract) ảnh hoặc khung giữa video: có ≥ min_words từ Latin rõ thì coi là dính chữ.

    Lead 25/11: tờ Pexels 1965 lọt "Lease Agreement", lịch tiếng Anh — luật kênh không chữ trên hình.
    Không có tesseract/ffmpeg thì trả False (không chặn), Lead vẫn soát tờ ảnh."""
    import shutil
    import tempfile
    cache = Path(str(path) + ".ocr.json")
    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    if cache.is_file():
        try:
            data = json.loads(cache.read_text())
            if data.get("sha256") == digest and data.get("min_words") == min_words:
                return bool(data["text"])
        except Exception:
            pass
    if not shutil.which("tesseract"):
        print(f"!! Pexels Long: không có tesseract, chưa lọc chữ {Path(path).name} — Lead soát tờ ảnh")
        return False
    with tempfile.TemporaryDirectory() as tmp:
        img = Path(path)
        if img.suffix.lower() == ".mp4":
            img = Path(tmp) / "frame.png"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "2", "-i", str(path), "-frames:v", "1", str(img)],
                           capture_output=True, check=False)
            if not img.exists():
                return False
        res = subprocess.run(["tesseract", str(img), "-", "--psm", "11", "tsv"], capture_output=True, text=True, check=False)
    words = 0
    for line in res.stdout.splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) >= 12 and cols[10].replace(".", "", 1).lstrip("-").isdigit() and float(cols[10]) > 75:
            w = cols[11].strip()
            if len(w) >= 4 and w.isalpha():
                words += 1
    found = words >= min_words
    cache.write_text(json.dumps({"sha256": digest, "min_words": min_words, "text": found}))
    return found


def blocklist_world(row):
    """`bud_ancient` khi bài BUD có thế giới cổ (row.world_en hoặc bible.world_en của shotlist) -> luật chặn riêng truyện cổ."""
    if str(row.get("series", "")).lower() != "bud":
        return None
    world = str(row.get("world_en") or "")
    if not world:
        sl = Path(__file__).resolve().parents[1] / "output/cl_staging/long/shotlist" / f"{row.get('id')}.json"
        try:
            world = str((json.loads(sl.read_text(encoding="utf-8")).get("bible") or {}).get("world_en") or "")
        except (OSError, ValueError):
            world = ""
    from tools.long_media_mix import ANCIENT_WORLD
    return "bud_ancient" if ANCIENT_WORLD.search(world) else None


# Look PR 2 (lọc vibe + lọc sáng/trời xanh cho stock, thiết kế 04/12 §3.5): hook trong lượt `prepare(look=...)`; None = tắt
# (mọi plan không bật vibe chạy y như cũ). callable(path, kind, query) -> {"v": pass|warn|reject, ...}; reject -> ứng viên kế.
VIBE = None
_VIBE_SEEN: dict = {}     # đường dẫn -> phán quyết cuối (prepare ghi `vibe` vào spec khi warn)
_VIBE_TEXT = {"text": "", "opening": False}  # lời + mở bài (0–40 s) của câu đang tìm stock (văn hoá FS, opening_strict)
_VIBE_STATE = {"n": 0, "seen": {}, "force": None}   # theo từng spec: số lần loại, phán quyết bị loại, chế độ ép nhận


class VibeCap(Exception):
    """Đủ LOOK_MAX_FETCH_PER_BEAT lần loại cho một spec: dừng tìm, `_vibe_fetch` ép nhận ứng viên ít tệ nhất. Không là
    ValueError/OSError để không bị vòng xoay nhà hiểu nhầm là "nhà hết clip"."""


def vibe_reject(path, kind, query) -> bool:
    """Ứng viên stock bị lọc vibe loại? Hook tắt / lỗi -> False (không bao giờ chặn vì lỗi). Chế độ ép (`_vibe_fetch`): nhận
    đúng ứng viên ít tệ nhất (hoặc bất kỳ) và đánh dấu `forced`."""
    if VIBE is None:
        return False
    st = _VIBE_STATE
    if st["force"] is not None:
        if st["force"] == "any" or str(path) == st["force"]:
            _VIBE_SEEN[str(path)] = {**(st["seen"].get(str(path)) or {}), "v": "warn", "forced": True}
            return False
        return True
    try:
        vd = VIBE(Path(path), kind, query) or {}
    except Exception as e:  # noqa: BLE001
        print(f"  ! vibe stock lỗi ({type(e).__name__}: {str(e)[:80]}) -> bỏ qua", flush=True)
        return False
    _VIBE_SEEN[str(path)] = vd
    if vd.get("v") != "reject":
        return False
    st["n"] += 1
    st["seen"][str(path)] = vd
    print(f"  stock: vibe loại {Path(path).name} ({vd.get('why')}) -> ứng viên kế", flush=True)
    from tools.long import rebalance_config as RC  # noqa: PLC0415
    if st["n"] >= RC.LOOK_MAX_FETCH_PER_BEAT:
        raise VibeCap(f"đã loại {st['n']} ứng viên")
    return True


def _badness(vd: dict) -> tuple:
    b = vd.get("bright") or {}
    return (1 if b.get("bad") else 0, -(vd.get("s") if vd.get("s") is not None else 0.0), float(b.get("L") or 0))


def _vibe_fetch(fn, vibe: bool):
    """Một lần tìm stock cho một spec. Lọc vibe loại tới trần (VibeCap) hoặc loại hết ứng viên (ValueError) -> KHÔNG chết đói:
    ép nhận ứng viên ít tệ nhất đã thấy (không sáng trước, điểm vibe cao trước), không được thì ứng viên bất kỳ; spec ghi
    `vibe: {v: warn, forced: true}`. Không có lần loại nào -> lỗi gốc như cũ (render_one / _degrade xử lý như trước)."""
    if not vibe:
        return fn()
    st = _VIBE_STATE
    st.update(n=0, seen={}, force=None)
    try:
        try:
            return fn()
        except (VibeCap, ValueError) as exc:
            if not st["seen"]:
                raise
            best = min(st["seen"], key=lambda p: _badness(st["seen"][p]))
            print(f"  !! stock: lọc vibe loại {len(st['seen'])} ứng viên ({exc}) -> ép nhận ứng viên ít tệ nhất", flush=True)
            for force in (best, "any"):
                st["force"] = force
                try:
                    return fn()
                except (VibeCap, ValueError):
                    continue
            raise ValueError(f"stock: hết ứng viên sau lọc vibe ({exc})") from None
    finally:
        st.update(n=0, seen={}, force=None)


def fetch(kind, query, used, avoid_ids=(), channel=None, world=None):
    """`avoid_ids` (PR6, sổ cái hình): id Pexels 8 bài gần cùng kênh đã dùng -> coi như đã dùng, lấy kết quả kế.
    `channel`: thư viện chặn (library/media_blocklist.json, PO 02/12) — id bị cấm và kết quả có alt/đường dẫn chứa từ cấm bị bỏ."""
    from hf_stockvideo import tag_reject
    from tools.long import media_blocklist as MB
    avoid = {str(x) for x in (avoid_ids or ())} | MB.ids(channel, world)
    def banned(entry):
        text = " ".join(str(entry.get(k) or "") for k in ("alt", "url", "page", "query_alt"))
        return MB.caption_blocked(text, channel, world) or tag_reject(text, world)
    key = hashlib.sha256(f"pexels|{kind}|{query}".encode()).hexdigest()[:20]
    folder = stock_image.CACHE_DIR / "pexels_long"
    folder.mkdir(parents=True, exist_ok=True)
    # Query metadata lets repeated queries choose different IDs and reuse cache
    # on a later full render, without a random provider fallback.
    for meta in sorted(folder.glob(f"{key}_*.source.json")):
        data = json.loads(meta.read_text())
        path = folder / data["filename"]
        if str(data.get("id")) in avoid or banned(data):
            continue
        if path.is_file():
            asset_safety.assert_asset_safe_for_assembly(path)
            if (not has_visible_text(path) and not is_hdr(path)
                    and hashlib.sha256(path.read_bytes()).hexdigest() not in used
                    and not vibe_reject(path, kind, query)):
                return path, data
    pexels_key, _ = stock_image.load_keys()
    if not pexels_key:
        raise ValueError("Pexels Long chưa có cấu hình khoá")
    endpoint = "v1/search" if kind == "image" else "videos/search"
    for page in range(1, 4):
        url = f"https://api.pexels.com/{endpoint}?" + urllib.parse.urlencode(
            {"query": query, "orientation": "landscape", "per_page": 80, "page": page})
        payload = stock_image._get_json(url, headers={"Authorization": pexels_key})
        entries = payload.get("photos" if kind == "image" else "videos") or []
        for entry in entries:
            if str(entry.get("id")) in avoid or banned(entry):
                continue
            if kind == "image":
                hit = stock_image.pick_pexels({"photos": [entry]})
                if not hit:
                    continue
                src, author = hit["url"], hit["author"]
            else:
                files = [f for f in entry.get("video_files", []) if f.get("file_type") == "video/mp4"
                         and f.get("width", 0) >= 1280 and f.get("height", 0) >= 720 and f.get("link")]
                if not files:
                    continue
                src = min(files, key=lambda f: f["width"] * f["height"])["link"]
                author = (entry.get("user") or {}).get("name", "")
            asset_id = str(entry["id"])
            if asset_id in avoid:
                continue
            path = folder / f"{key}_{asset_id}.{'jpg' if kind == 'image' else 'mp4'}"
            asset_safety.assert_asset_safe_for_assembly(path)
            fresh = None
            if not path.exists():
                req = urllib.request.Request(src, headers={"User-Agent": stock_image.USER_AGENT})
                try:
                    with urllib.request.urlopen(req, timeout=stock_image.TIMEOUT_S) as response:
                        data = response.read()
                except urllib.error.HTTPError as exc:
                    from tools.long import source_capacity as SC  # noqa: PLC0415
                    if SC.classify_exc(exc) is None:
                        continue          # một file CDN hỏng (404/410...): bỏ ứng viên, lấy kết quả kế
                    raise                 # 429/401/403/5xx: lỗi nguồn (guard phân loại khi đang xoay nhà)
                fresh = data
                if len(data) < 4096:
                    continue
                if kind == "video":
                    data = _slow_video(data, float(entry.get("duration") or 0))
                path.write_bytes(data)
                asset_safety.assert_asset_safe_for_assembly(path)
                asset_safety.write_asset_safety_record(
                    path, asset_safety.AssetSafetyStatus.SAFE,
                    reason=f"Pexels {kind} id {asset_id}; chưa duyệt nội dung bằng mắt",
                    source="fetched_stock_no_content_review")
            asset_safety.assert_asset_safe_for_assembly(path)
            metadata = {"provider": "pexels", "id": asset_id, "page": entry.get("url", ""),
                        "author": author, "query": query, "filename": path.name}
            if fresh is not None:   # tải mới (03/12): bằng chứng giấy phép; file cache cũ giữ sidecar như cũ
                import hf_stockvideo  # noqa: PLC0415
                ev = hf_stockvideo.evidence("pexels", {"id": asset_id, "page": metadata["page"], "author": author,
                                                       "url": src, "duration": entry.get("duration") or 0,
                                                       "title": entry.get("alt") or ""}, fresh, path, video=kind == "video")
                if ev:
                    metadata["evidence"] = ev
            else:
                try:
                    old_ev = json.loads(path.with_suffix(".source.json").read_text()).get("evidence")
                except (OSError, ValueError):
                    old_ev = None
                if old_ev:
                    metadata["evidence"] = old_ev
            path.with_suffix(".source.json").write_text(json.dumps(metadata, ensure_ascii=False))
            if has_visible_text(path):
                continue  # dính chữ (OCR) -> lấy kết quả kế tiếp
            if is_hdr(path):
                continue  # HDR -> chương render HEVC 10-bit, hỏng khi ghép -> kết quả kế
            if hashlib.sha256(path.read_bytes()).hexdigest() not in used:
                if vibe_reject(path, kind, query):
                    continue  # look PR 2: trời xanh / quá sáng / lệch vibe (chỉ khi enforce hoặc ép) -> kết quả kế
                return path, metadata
        if len(entries) < 80:
            break
    raise ValueError(f"Pexels {kind}: hết file khác nhau cho {query!r}; đổi query hoặc giảm media_mix")


def _stock_roots() -> tuple[Path, ...]:
    import hf_stockvideo  # noqa: PLC0415
    return ((stock_image.CACHE_DIR / "pexels_long").resolve(), hf_stockvideo._cache().resolve())


def frozen_asset(spec):
    """File stock đã đóng băng: chỉ trong cache `beat_assets/pexels_long` hoặc `beat_assets/stock_video` (mọi cấp con)."""
    path = Path(spec["stock_path"]).resolve()
    if not any(root in path.parents for root in _stock_roots()) or not path.is_file():
        raise ValueError("stock_path phải là cache Pexels Long / stock_video đã đóng băng")
    asset_safety.assert_asset_safe_for_assembly(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != spec.get("stock_sha256"):
        raise ValueError("File stock thay đổi sau khi đóng băng")
    return path


def stock_sidecar(row):
    """[{line, kind, query, id[, provider]}] các shot stock đã đóng băng (ghi `out/<id>.stock.json` để sổ cái hình đọc khi
    duyệt). `provider` chỉ ghi khi nhà thật khác Pexels (Pixabay/Coverr); thiếu = "pexels" (visual_ledger đọc như vậy)."""
    out = []
    for key, spec in sorted(((k, v) for k, v in (row.get("media") or {}).items() if str(k).isdigit()), key=lambda kv: int(kv[0])):
        if not isinstance(spec, dict):
            continue
        for shot in [spec, *spec.get("cuts", [])]:
            src = shot.get("stock_source") if isinstance(shot, dict) else None
            if src and src.get("id"):
                item = {"line": int(key), "kind": shot.get("kind"), "query": shot.get("query"), "id": str(src["id"])}
                if str(src.get("provider") or "pexels") != "pexels":   # Pexels: không thêm khoá -> .stock.json cũ y nguyên
                    item["provider"] = str(src["provider"])
                out.append(item)
    return out


def _provider_of_path(path: Path) -> str:
    import hf_stockvideo  # noqa: PLC0415
    root = hf_stockvideo._cache().resolve()
    p = Path(path).resolve()
    if root in p.parents:
        return p.relative_to(root).parts[0]
    return "pexels"


def _est_total_s(row) -> float:
    from tools.long import shotlist as S  # noqa: PLC0415
    return float(sum(S.est_duration(str(x)) for x in row.get("script") or []))


def prepare(row, avoid_ids=(), stock_order=None, per_source_cap=None, look=None, fill_order=None, on_pick=None):
    """Resolve once per whole Long; never reset used files at a chapter boundary.

    `stock_order=None` (mọi plan/test cũ): chỉ Pexels, y như trước. Có `stock_order` (shotlist có `rebalance.stock_order`,
    thiết kế 03/12 §2.8): clip video chưa đóng băng thứ k thử `stock_order` xoay trái k vị trí, rồi "pexels"; bỏ nhà chưa
    sẵn sàng (`source_capacity.ready`), nhà đã đủ trần giây (`per_source_cap` × tổng giây / PEXELS_CLIP_MAX_S) và nhà đã
    SourceDown trong lượt. `spec["provider"]` giữ "pexels" (làn stock); nhà thật ở `stock_source.provider`.

    `look` (sl["look"], look PR 2): có `vibe` -> ứng viên stock CHƯA đóng băng qua lọc vibe + lọc sáng/trời xanh (shadow: chỉ
    cảnh báo, ghi `vibe` vào spec); file đã đóng băng không chấm lại. None / vibe null -> y như cũ.

    `fill_order` (= `rebalance.priority` của shotlist): "archival_first" (PO 18/12) -> `_degrade` không crop tái dùng ngoài
    mô-típ và giữ trần tái dùng RC.REUSE_FILL_CAP. None -> như cũ.

    `on_pick(spec, temporary)`: gọi ngay sau khi chọn xong từng shot (sổ đóng băng, tools/long/stock_freeze.py)."""
    global VIBE
    hook = _stock_vibe_hook(look)
    if hook is None:
        return _prepare(row, avoid_ids, stock_order, per_source_cap, fill_order=fill_order, on_pick=on_pick)
    old = VIBE
    VIBE = hook
    try:
        return _prepare(row, avoid_ids, stock_order, per_source_cap, vibe=True, fill_order=fill_order, on_pick=on_pick)
    finally:
        VIBE = old
        _VIBE_SEEN.clear()
        _VIBE_TEXT.update(text="", opening=False)


def _stock_vibe_hook(look):
    """Hook thật cho prepare: hf_vibe.stock_verdict (CLIP + lọc sáng/trời xanh). look không vibe -> None. Hook test đã đặt
    (VIBE khác None trước khi gọi prepare) được giữ."""
    if not (isinstance(look, dict) and isinstance(look.get("vibe"), str) and look["vibe"]):
        return None
    if VIBE is not None:
        return VIBE
    import hf_vibe  # noqa: PLC0415

    def run(path, kind, query):
        return hf_vibe.stock_verdict(Path(path), look=look, query=query, text_vi=_VIBE_TEXT["text"],
                                     opening=bool(_VIBE_TEXT["opening"]))
    return run


def _prepare(row, avoid_ids=(), stock_order=None, per_source_cap=None, vibe=False, fill_order=None, on_pick=None):
    from hyperframes_bridge import sanitize_query
    out, used = copy.deepcopy(row), set()
    # Include every cut, not just the first shot. Existing frozen files are
    # reserved before fetching new entries, so editing order cannot reuse them.
    specs = []
    for _, spec in sorted((out.get("media") or {}).items(), key=lambda kv: int(kv[0])):
        specs.extend([spec, *spec.get("cuts", [])])
    specs = [s for s in specs if s.get("provider") == "pexels" and s.get("kind") in {"image", "video"}]
    counts: dict[str, int] = {}
    for spec in specs:
        if spec.get("stock_path"):
            found = frozen_asset(spec)
            digest = hashlib.sha256(found.read_bytes()).hexdigest()
            if digest in used:
                raise ValueError("Pexels Long: file trùng giữa các câu/chương")
            used.add(digest)
            if spec.get("kind") == "video":
                prov = _provider_of_path(found)
                counts[prov] = counts.get(prov, 0) + 1
    order = tuple(stock_order) if stock_order else None
    cap_clips = None
    if order and per_source_cap:
        from tools.long import rebalance_config as RC  # noqa: PLC0415
        cap_clips = int(float(per_source_cap) * _est_total_s(out) // RC.PEXELS_CLIP_MAX_S)
    down: set[str] = set()
    k = 0
    channel, world = str(out.get("series", "fs")).lower(), blocklist_world(out)
    texts, opens = {}, {}
    if vibe:   # lời của câu mỗi spec (kiểm văn hoá FS) + câu bắt đầu trong 0–40 s (opening_strict)
        from tools.long import rebalance_config as RC  # noqa: PLC0415
        from tools.long import shotlist as S  # noqa: PLC0415
        script = [str(x) for x in out.get("script") or []]
        t, start = 0.0, {}
        for i, line in enumerate(script, 1):
            start[i] = t; t += S.est_duration(line)
        for key, spec in (out.get("media") or {}).items():
            if str(key).isdigit() and 0 < int(key) <= len(script):
                for s2 in [spec, *spec.get("cuts", [])]:
                    texts[id(s2)] = script[int(key) - 1]
                    opens[id(s2)] = start[int(key)] < RC.OPENING_S
    for spec in specs:
        if spec.get("stock_path"):
            continue
        _VIBE_TEXT.update(text=texts.get(id(spec), ""), opening=opens.get(id(spec), False))
        query = sanitize_query(spec["query"], str(out.get("series", "fs")).upper())
        if order is None or spec["kind"] != "video":
            path, meta = _vibe_fetch(lambda: fetch(spec["kind"], query, used, avoid_ids, channel=channel, world=world), vibe)
        else:
            k += 1
            try:
                path, meta = _vibe_fetch(lambda: _fetch_rotating(order, k - 1, query, used, avoid_ids, channel, world, counts,
                                                                 cap_clips, down), vibe)
            except ValueError as exc:   # plan đã cân lại: KHÔNG dừng render vì nguồn stock (PR 2, review 03/12)
                _degrade(spec, out, query, used, avoid_ids, channel, world, down, exc, fill_order=fill_order)
                if on_pick:
                    from tools.long import source_capacity as SC  # noqa: PLC0415
                    homes = {*order, "pexels"}               # một nhà đang nghỉ (kể cả từ lượt trước) là chưa hỏi hết: lần sau hỏi lại
                    on_pick(spec, bool(down) or any(not SC.is_ok(f"{p}:shared") for p in homes) or not any(SC.ready(p) for p in homes))
                continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in used:
            raise ValueError("Pexels Long: file trùng (kể cả query khác)")
        used.add(digest)
        spec.update(stock_path=str(path.resolve()), stock_sha256=digest, stock_source=meta)
        vd = _VIBE_SEEN.get(str(path)) if vibe else None
        if vd and vd.get("v") == "warn":   # §2.2: chỉ ghi khi warn (shadow: would=reject; ép nhận: forced)
            mark = {k2: vd[k2] for k2 in ("s", "v", "would", "forced") if vd.get(k2) is not None}
            if vd.get("why"):
                mark["why"] = str(vd["why"])[:200]
            cul = vd.get("culture") or {}
            if cul.get("v") in ("warn", "reject"):
                mark["culture"] = {k2: cul[k2] for k2 in ("set", "o", "p_o", "p_e") if k2 in cul}
            spec["vibe"] = mark
        if on_pick:
            on_pick(spec, False)
    _tone_frozen(specs)
    if order is not None:   # chốt cuối của _degrade: bỏ media hỏng (beat giữ chữ/phụ đề như câu không có media)
        for key in [k2 for k2, v in (out.get("media") or {}).items() if isinstance(v, dict) and v.get("_drop")]:
            del out["media"][key]
        for v in (out.get("media") or {}).values():
            if isinstance(v, dict) and v.get("cuts"):
                v["cuts"] = [c for c in v["cuts"] if not c.get("_drop")]
    return out


def _tone_frozen(specs):
    """Look (thiết kế 04/12 §4.2): stock có `tone` -> tính sẵn bản chỉnh tông ngay sau khi đóng băng (hf_tone, cache theo
    sha256 file gốc; `stock_sha256` vẫn là sha của file GỐC). Spec không có `tone` -> không làm gì (plan cũ y nguyên)."""
    toned = [s for s in specs if isinstance(s.get("tone"), str) and s.get("stock_path") and not s.get("_drop")]
    if not toned:
        return
    import hf_tone  # noqa: PLC0415
    for s in toned:
        src = str((s.get("stock_source") or {}).get("provider") or "pexels")
        hf_tone.ensure(Path(s["stock_path"]), s["tone"], mode=s.get("tone_mode") or "std", source=src)


def _reuse_share(row, extra_spec=None) -> float:
    """Tỉ lệ giây (ước) các câu có media tái dùng (`stock_fallback: reuse`, `rebalance: reuse/...`) + câu của `extra_spec`."""
    from tools.long.shotlist import est_duration  # noqa: PLC0415
    script = [str(x) for x in row.get("script") or []]
    total = sum(est_duration(t) for t in script) or 1.0
    reuse = 0.0
    for k, v in (row.get("media") or {}).items():
        if not (str(k).isdigit() and isinstance(v, dict) and 0 < int(k) <= len(script)):
            continue
        if (v is extra_spec or v.get("stock_fallback") == "reuse" or str(v.get("rebalance") or "").startswith("reuse/")
                or any(isinstance(c, dict) and c is extra_spec for c in v.get("cuts") or [])):
            reuse += est_duration(script[int(k) - 1])
    return reuse / total


def _line_text(row, spec) -> str:
    script = [str(x) for x in row.get("script") or []]
    for k, v in (row.get("media") or {}).items():
        if str(k).isdigit() and 0 < int(k) <= len(script) and isinstance(v, dict) and (
                v is spec or any(c is spec for c in v.get("cuts") or [])):
            return script[int(k) - 1]
    return ""


def _degrade(spec, row, query, used, avoid_ids, channel, world, down, exc, fill_order=None):
    """Mọi nhà video stock chết/hết clip cho một spec (chỉ plan có `stock_order`): theo chuỗi thay của thiết kế
    (`FALLBACK`/`FINAL_FALLBACK`: ảnh stock, rồi reuse ảnh ESTAB gần nhất của bài), chốt cuối bỏ media của beat.
    Plan cũ (không `stock_order`) vẫn dừng như trước PR 2 (origin/main: ValueError -> render_one báo lỗi)."""
    from tools.long import rebalance_config as RC  # noqa: PLC0415
    from tools.long import source_capacity as SC  # noqa: PLC0415
    print(f"!! STOCK: không có clip cho {query!r} ({exc}) -> hạ beat xuống ảnh tĩnh/reuse, KHÔNG dừng render", flush=True)
    if "pexels" not in down and SC.ready("pexels"):
        try:
            path, meta = SC.guard("pexels:shared", lambda: _vibe_fetch(
                lambda: fetch("image", query, used, avoid_ids, channel=channel, world=world), VIBE is not None))
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest not in used:
                used.add(digest)
                spec.update(kind="image", stock_path=str(path.resolve()), stock_sha256=digest, stock_source=meta,
                            stock_fallback="image")
                print(f"   -> ảnh Pexels {meta.get('id')}", flush=True)
                return
        except SC.SourceDown:
            down.add("pexels")
        except (ValueError, OSError):
            pass
    if fill_order == "archival_first":   # PO 18/12: b-roll chung theo cảm xúc câu trước; tái dùng chỉ mô-típ, trong trần
        from tools.long_media_mix import broll_query  # noqa: PLC0415
        mood = broll_query(_line_text(row, spec), {"b": 0}, {"world_en": "ancient" if world == "bud_ancient" else ""}, channel)
        if mood and mood != query and "pexels" not in down and SC.ready("pexels"):
            try:
                path, meta = SC.guard("pexels:shared", lambda: _vibe_fetch(
                    lambda: fetch("image", mood, used, avoid_ids, channel=channel, world=world), VIBE is not None))
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if digest not in used:
                    used.add(digest)
                    spec.update(kind="image", query=mood, stock_path=str(path.resolve()), stock_sha256=digest,
                                stock_source=meta, stock_fallback="image")
                    print(f"   -> ảnh b-roll chung {mood!r} ({meta.get('id')})", flush=True)
                    return
            except SC.SourceDown:
                down.add("pexels")
            except (ValueError, OSError):
                pass
        if not spec.get("motif") or _reuse_share(row, spec) > RC.REUSE_FILL_CAP + 1e-9:
            spec["_drop"] = True   # câu giữ ảnh câu trước (hold), không crop tái dùng
            print("   -> archival_first: không crop tái dùng (ngoài mô-típ / vượt trần 10%) -> giữ ảnh câu trước", flush=True)
            return
    stills = [v for _, v in sorted(((int(a), b) for a, b in (row.get("media") or {}).items() if str(a).isdigit()),
                                   key=lambda kv: kv[0])
              if isinstance(v, dict) and v.get("kind") == "local" and v.get("path")
              and not str(v["path"]).lower().endswith((".mp4", ".mov", ".webm")) and v is not spec
              and not v.get("stock_fallback")]          # chỉ ảnh gốc của bài, không lấy beat vừa hạ xuống reuse
    seen: set[str] = set()
    stills = [v for v in stills if not (str(v["path"]) in seen or seen.add(str(v["path"])))]   # khử trùng theo path, giữ lần đầu
    crops = RC.REUSE_CROPS["estab"]
    per = max(1, min(len(crops), RC.REUSE_MAX_USES - 1))   # mỗi ảnh ≤ REUSE_MAX_USES lần (tính lần gốc), crop khác nhau
    n = sum(1 for v in (row.get("media") or {}).values() if isinstance(v, dict)
            for x in [v, *[c for c in v.get("cuts") or [] if isinstance(c, dict)]] if x.get("stock_fallback") == "reuse")
    if stills and n < per * len(stills):
        src = stills[n // per]
        keep = {k2: spec[k2] for k2 in ("at", "layout", "cuts", "tone", "_fz") if k2 in spec}   # tone: tập bật look giữ dấu
        if spec.get("tone_mode") == "gentle":   # ảnh AI thay chỗ: chỉ giữ gentle (memory/sepia là của tư liệu đen trắng)
            keep["tone_mode"] = "gentle"
        spec.clear()
        spec.update({"kind": "local", "path": src["path"], "crop": list(crops[n % per]), "layout": "full",
                     "cine": {"cam": RC.REUSE_CAMS[n % len(RC.REUSE_CAMS)]}, **keep, "stock_fallback": "reuse"})
        print(f"   -> reuse {src['path']} (crop {spec['crop']})", flush=True)
        return
    spec["_drop"] = True
    print("   -> không có ảnh để reuse: bỏ media câu này", flush=True)


def _fetch_rotating(order, k, query, used, avoid_ids, channel, world, counts, cap_clips, down):
    """Một clip: nhà dưới trần theo thứ tự xoay, rồi nhà đã đủ trần; SourceDown/ValueError/HTTPError -> nhà kế; hết nhà ->
    ValueError (prepare hạ beat bằng `_degrade`, không dừng render)."""
    from tools.long import source_capacity as SC  # noqa: PLC0415
    import hf_stockvideo  # noqa: PLC0415
    n = len(order)
    seq = list(order[k % n:] + order[:k % n]) if n else []
    if "pexels" not in seq:
        seq.append("pexels")
    tried = []
    live = [p for p in seq if p not in down and SC.ready(p)]
    under = [p for p in live if cap_clips is None or counts.get(p, 0) < cap_clips]
    over = [p for p in live if p not in under]   # trần mềm: nhà dưới trần trước, rồi nhà đã đủ trần (có cảnh báo)
    for prov in under + over:
        if prov in down:
            continue
        if prov in over:
            print(f"  stock: {prov} đã đủ trần {cap_clips} clip/nhà -> vượt trần cho {query!r}", flush=True)
        tried.append(prov)
        try:
            if prov == "pexels":   # bọc guard: Pexels 429/5xx cũng nhường nhà kế thay vì dừng render
                path, meta = SC.guard("pexels:shared", lambda: fetch("video", query, used, avoid_ids, channel=channel, world=world))
            else:
                path, meta = hf_stockvideo.fetch(prov, query, used, avoid_ids, channel=channel, world=world)
        except SC.SourceDown as exc:
            down.add(prov)   # noqa: B909
            print(f"  stock: {prov} tạm nghỉ ({exc}) -> nhà kế", flush=True)
            continue
        except (ValueError, OSError):   # hết clip, file trùng, HTTPError không phân loại (404 một file CDN)
            continue
        counts[prov] = counts.get(prov, 0) + 1
        return path, meta
    raise ValueError(f"Stock video: hết file cho {query!r}; đã thử {', '.join(tried) or 'không nhà nào sẵn sàng'}")
