"""Đăng video dài lên kênh: upload (private + publishAt) → thumbnail → phụ đề SRT → playlist mới.

    python motion/long/publish_long.py <topic> <CH> <publishAt ISO, nên ghi Z hoặc +07:00> [--wait] [--playlist "Tên" "mô tả" id1 id2 ...] [--add-to <playlistId>] [--allow-edit-published]

--check (#983): chạy mọi phép kiểm của lệnh đăng (nhánh, floor, duyệt, final, thumbnail, mô tả, dự đoán, đóng gói, trùng giờ,
trùng tiêu đề, đã đăng chưa) mà KHÔNG gọi API và KHÔNG ghi sổ/file; in "sẵn sàng đăng" hoặc danh sách việc còn thiếu (mã thoát 0/1).

--wait (retro 2 mục 15): chưa tới lượt giãn nhịp thì NGỦ tới Channel.next_upload_at() (in mốc đích) rồi upload, thay vì
ném PacingHold. Chuỗi tự động dùng cờ này, không viết vòng "thử lại N lần".

Mỗi bước ghi vào output/long/<topic>/pub/result.json: chạy lại sẽ BỎ QUA bước đã xong
(không upload trùng, không tạo playlist trùng). Không bao giờ public ngay.

Upload (video + category + thumbnail) đi qua factory/channel.py: cùng luật giãn nhịp,
cùng sổ chống upload trùng (slug "long-<topic>") với mọi đường đăng khác.

Video dài cũng có Bundle (render.engine="casewide") và một hàng trong kho `item`
như short (05/10/2026, docs/audit/2026-10-05-one-store-design.md): status_report và
vòng phản hồi thấy nó như mọi video khác. (Kênh upload tay chưa xuất gói video dài:
export_manual chỉ lấy slug theo tiền tố kênh.)
"""
import json
import importlib.util
import re
from datetime import date
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motion"))
sys.path.insert(0, str(ROOT / "motion" / "long"))
import branch_gate  # noqa: E402
from factory import channels, publish as P, store, timeutil  # noqa: E402
from factory.bundle import Bundle  # noqa: E402
from factory.channel import Channel, Upload, upload_when_free, wait_turn  # noqa: E402



def chosen_title(spec: dict) -> str:
    """Chọn tiêu đề YouTube đã duyệt, hoặc tiêu đề hồ sơ nếu chưa có."""
    titles = (spec.get("youtube") or {}).get("titles") or []
    selected = titles[0] if titles and titles[0] else spec["title"]
    if titles and titles[0] != spec["title"]:
        print(f"! Tiêu đề YouTube khác tiêu đề hồ sơ; đang dùng: {selected}", flush=True)
    return selected

def long_slug(topic: str, spec: dict) -> str:
    """Slug trong sổ. Bản dựng lại để thay một video private đã lên kênh khai `youtube.rev` ("r2", "r3"): sổ
    chống trùng theo slug, giữ slug cũ thì upload trả về ngay video cũ mà không đăng bản mới."""
    rev = (spec.get("youtube") or {}).get("rev")
    if rev and not re.fullmatch(r"r[2-9]", str(rev)):
        raise SystemExit(f'youtube.rev phải là "r2".."r9", đang là {rev!r}')
    return f"long-{topic}-{rev}" if rev else f"long-{topic}"


def mark_library_used(img_dir: Path, video_id: str, channel: str, publish_at: str) -> None:
    """Record library images after upload; failures must not interrupt publishing."""
    try:
        spec = importlib.util.spec_from_file_location("library_assets", ROOT.parent / "library" / "tools" / "assets.py")
        assets = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(assets)
    except Exception as exc:
        print(f"! Không tải được kho ảnh: {exc}", flush=True)
        return
    for sidecar in sorted(img_dir.glob("*.json")):
        try:
            meta = json.loads(sidecar.read_text(encoding="utf-8"))
            if meta.get("asset_id"):
                assets.mark_used(meta["asset_id"], video_id, channel, date.today().isoformat(),
                                 ngay_public=publish_at[:10])
        except Exception as exc:
            print(f"! Không ghi được lần dùng ảnh {sidecar}: {exc}", flush=True)


def long_bundle(topic: str, ch: str, publish_at: str, sd: Path, od: Path) -> Bundle:
    """Bundle của video dài, suy từ spec + description.txt đã có. Lời đọc =
    các câu của mọi chương (để truy vết/đếm từ); dựng vẫn đi theo spec."""
    spec = json.loads((sd / "spec.json").read_text(encoding="utf-8"))
    y = spec["youtube"]
    said = []
    for c in spec["chapters"]:
        p = sd / f"{c}.json"
        if p.exists():
            said += [ln["t"] if isinstance(ln, dict) else ln
                     for ln in json.loads(p.read_text(encoding="utf-8")).get("lines", [])]
    return Bundle(channel=ch, kind="long", slug=long_slug(topic, spec), script=" ".join(said), title=chosen_title(spec),
                  description=(od / "description.txt").read_text(encoding="utf-8"), tags=list(y["tags"]),
                  # thumbnail dựng sẵn (pub/<thumb>); chữ trên đó là tiêu đề hồ sơ
                  thumbnail_text=spec["title"][:60], publish_at=publish_at,
                  voice={"MIM": "Thanh Bình", "CK": "Ngọc Huyền"}.get(spec.get("channel", "CL"), "Anh Khôi"), bgm="",
                  broll_queries=[], render={"engine": "casewide", "spec": f"data/long/{topic}/spec.json"},
                  source_note="; ".join(y.get("sources", [])))


def register(conn, b: Bundle, res: dict, video: Path, chan: Channel, bundles: Path | None = None) -> None:
    """Ghi Bundle + hàng `item`. Chạy lại vô hại: KHÔNG BAO GIỜ hạ `published`
    về `assembled` (lần chạy thứ hai để thêm playlist không được làm video đã
    lên kênh trông như đang chờ upload). result.json có video_id = đã đăng:
    ghi cả sổ upload_log (Channel.adopt, idempotent) -- vòng phản hồi chỉ đo
    video trong sổ, mà video dài cũ upload trước khi có sổ."""
    store.refuse_slot(conn, b.channel, b.publish_at, exclude_slug=b.slug)
    if not store.bundle_path(b, bundles).exists():     # Bundle bất biến: giữ bản đầu
        store.save_bundle(b, bundles)
    store.enqueue(b, conn)
    row = conn.execute("SELECT stage, video_id FROM item WHERE id = ?", (b.id,)).fetchone()
    if res.get("video_id"):
        chan.adopt(b.slug, res["video_id"])
        if (row["stage"], row["video_id"]) != ("published", res["video_id"]):
            store.mark(conn, b.id, "published", video_id=res["video_id"])
    elif row["stage"] != "published":
        store.mark(conn, b.id, "assembled", video_path=str(video))


def captions_insert(tok, vid, srt: Path, name="Tiếng Việt"):
    meta = json.dumps({"snippet": {"videoId": vid, "language": "vi", "name": name, "isDraft": False}}).encode()
    bnd = uuid.uuid4().hex
    body = (f"--{bnd}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n").encode() + meta + \
           (f"\r\n--{bnd}\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + srt.read_bytes() + f"\r\n--{bnd}--\r\n".encode()
    req = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/captions?part=snippet&uploadType=multipart", data=body, method="POST")
    req.add_header("Authorization", f"Bearer {tok}")
    req.add_header("Content-Type", f"multipart/related; boundary={bnd}")
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)["id"]
    except urllib.error.HTTPError as e:
        raise P.PublishError(f"captions HTTP {e.code}: {e.read().decode()[:400]}")


EXIT_CAPTIONS = 3      # video đã upload nhưng phụ đề chưa lên: chạy lại đúng lệnh là đủ (result.json bỏ qua bước đã xong)


def find_thumb(od: Path, name: str = "t1.jpg") -> Path:
    """Thumbnail: pub/<name> (C1 trở về trước, PM chép vào pub/) hoặc <topic>/<name> (thumb.py ghi thẳng, từ D1 07/10).
    Trước đây chỉ nhìn pub/ -> MIM #2 lên kênh KHÔNG có thumbnail rồi sập (retro 2 mục 19)."""
    p = od / "pub" / name
    if (od / name).exists() and (od / f"{Path(name).stem}.thumb.json").exists():
        return od / name      # thumb.py vừa dựng (có sổ): bản pub/ chép tay từ trước là bản cũ
    return p if p.exists() or not (od / name).exists() else od / name


def thumb_problems(od: Path, thumb: Path, topic: str, thumbs_dir: Path | None = None) -> tuple[list[str], list[str]]:
    """(lỗi chặn, cảnh báo): thumbnail sắp đăng có đúng là bản thumb.py dựng từ mẫu hiện tại và đã qua THUMB LINT.
    Không có sổ tN.thumb.json (dựng trước 29/11/2026): cảnh báo một dòng, không chặn."""
    import hashlib
    stem = thumb.stem
    side = od / f"{stem}.thumb.json"
    redo = f"chạy lại `python motion/long/thumb.py {topic} {stem}`"
    if not side.is_file():
        return [], [f"{topic}: {thumb.name} chưa có sổ {side.name}, không kiểm được thumbnail có khớp mẫu và đã qua lint"]
    try:
        rec = json.loads(side.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"{side.name} không đọc được ({e}); {redo}"], []
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    if rec.get("lint") == "pending":
        return [f"{thumb.name}: lượt dựng thumbnail gần nhất chưa xong (render hỏng?), file đang có là bản cũ; {redo}"], []
    if rec.get("lint") != "ok" and not rec.get("allowed"):
        return [f"{thumb.name}: THUMB LINT lỗi; sửa mẫu rồi {redo} (cố ý thì thêm --allow-thumb)"], []
    if rec.get("jpg_sha256") != sha(thumb):
        return [f"{thumb.name} không phải file của lượt dựng đã ghi sổ; {redo}"], []
    template = (thumbs_dir or ROOT / "motion" / "long" / "thumbs") / str(rec.get("template") or f"{topic}_{stem}.html")
    if template.is_file() and rec.get("template_sha256") != sha(template):
        return [f"{thumb.name}: mẫu {template.name} đã sửa sau khi dựng thumbnail; {redo}"], []
    return [], []


def preflight(od: Path, thumb: Path) -> list[str]:
    """Đủ đồ trước khi upload: video, mô tả, phụ đề, thumbnail. Trả về tên file thiếu (rỗng = đi tiếp)."""
    return [p.name for p in (od / "final.mp4", od / "description.txt", od / "captions.vi.srt", thumb) if not p.exists()]


def qa_tech_notice(od: Path) -> list[str]:
    """#979: in tóm tắt qa_tech.json trước khi upload; trả các dòng cảnh báo (cho `--check`). KHÔNG BAO GIỜ từ chối đăng."""
    try:
        import qa_tech
        lines, warns = qa_tech.publish_notes(od)
    except Exception as e:      # noqa: BLE001
        lines, warns = [], [f"không đọc được QA kỹ thuật ({type(e).__name__}: {e})"]
    for ln in lines:
        print(f"  {ln}", flush=True)
    for w in warns:
        print(f"  CẢNH BÁO {w}", flush=True)
    return warns


def live_guard(video_id: str, existing_publish_at: str | None, requested: str | None, *,
               allow: bool = False, now=None) -> None:
    """Dừng NGAY nếu video đã công khai (giờ hẹn của nó đã qua). Sự cố 05/12: Long đã lên sóng 01/12,
    upload trả reused=True rồi publish_long vẫn set_thumbnail/captions/playlist trên video đã đăng.
    allow=True (--allow-edit-published) chỉ khi chủ kênh đã duyệt sửa video đã đăng."""
    at = store.norm_utc(existing_publish_at)
    if allow or not at or not video_id:
        return
    from datetime import datetime, timezone
    now_s = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    if at > now_s:
        return
    diff = ""
    if requested and store.norm_utc(requested) != at:
        diff = f" (giờ hẹn yêu cầu {requested} khác giờ đã đăng {at})"
    raise SystemExit(f"DỪNG: video {video_id} đã lên sóng {at[:10]}{diff}; không sửa video đã đăng khi chủ kênh "
                     f"chưa duyệt. Không gọi thumbnail/edit/phụ đề/playlist. Đã duyệt thì thêm --allow-edit-published.")


def logged_publish_at(conn, ch: str, video_id: str) -> str | None:
    row = conn.execute("SELECT publish_at FROM upload_log WHERE channel = ? AND video_id = ? AND state = 'done'",
                       (ch, video_id)).fetchone()
    return row["publish_at"] if row else None


KNOWN_FLAGS = {"--wait", "--playlist", "--add-to", "--allow-edit-published", "--no-prediction", "--skip-meta-lint", "--check"}


def argv_problem(argv: list[str]) -> str | None:
    """Chỉ là chốt an toàn: -h/--help, cờ lạ hoặc thiếu đối số -> in cách dùng rồi thoát, KHÔNG upload.
    Trả None khi argv hợp lệ (cách đọc đối số bình thường bên dưới giữ nguyên)."""
    if any(a in ("-h", "--help") for a in argv):
        return ""
    unknown = [a for a in argv if a.startswith("--") and a not in KNOWN_FLAGS]
    if unknown:
        return "cờ không biết: " + " ".join(unknown)
    if len(argv) < 3:
        return "thiếu đối số <topic> <CH> <publishAt>"
    return None


def main():
    bad = argv_problem(sys.argv[1:])
    if bad is not None:
        print((f"! {bad}\n" if bad else "") + "\n".join((__doc__ or "").split("\n")[:3]), flush=True)
        raise SystemExit(0 if not bad else 2)
    topic, ch, publish_at, *rest = sys.argv[1:]
    publish_at = timeutil.announce_publish_at(publish_at, strict=True)      # #985: nhận +07:00 hoặc Z, quy về UTC Z, in cả hai dạng; thiếu múi giờ thì dừng kèm cách ghi đúng
    if "--check" in rest:      # #983: chỉ đọc, không API, không ghi sổ/file; logic ở motion/long/preflight.py
        import preflight as _pf
        raise SystemExit(_pf.publish_check_cli([topic, ch, publish_at], sys.modules[__name__]))
    branch_gate.refuse(ROOT)
    wait = "--wait" in rest
    allow_pub = "--allow-edit-published" in rest
    rest = [x for x in rest if x not in ("--wait", "--allow-edit-published")]      # --playlist đọc các đối số SAU nó theo vị trí
    import prediction_gate
    rest, no_pred = prediction_gate.pop_skip(rest)      # --no-prediction "<lý do>" (#672)
    import meta_lint
    rest, skip_meta = meta_lint.pop_skip(rest)          # --skip-meta-lint "<lý do>" (#663)
    sd, od = ROOT / "data" / "long" / topic, ROOT / "output" / "long" / topic
    spec = json.loads((sd / "spec.json").read_text(encoding="utf-8"))
    y = spec["youtube"]
    rp = od / "pub" / "result.json"
    rp.parent.mkdir(parents=True, exist_ok=True)     # MIM #2 07/10: pub/ chưa có -> upload XONG rồi sập ở save()
    res = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else {}
    # Sàn sản xuất + duyệt của chủ kênh: không đăng một Long kém các Long đã đăng, không đăng kịch bản chưa ai duyệt.
    sys.path.insert(0, str(ROOT / "motion" / "long"))
    import floor
    _spec = json.loads((ROOT / "data" / "long" / topic / "spec.json").read_text(encoding="utf-8"))
    _chs = [(n, json.loads((ROOT / "data" / "long" / topic / f"{n}.json").read_text(encoding="utf-8"))) for n in _spec["chapters"]]
    _bad = floor.problems(_chs, _spec.get("channel", "CL"), topic)
    if not _spec.get("approved"):
        _bad.append('spec thiếu "approved": chỉ Lead ghi ngày và lời duyệt, sau khi Long qua cổng và QA khung hình '
                    '(lời duyệt là quyết định đứng của chủ kênh về hẹn lịch, bước 8 của CLAUDE.md); agent sản xuất không tự điền')
    if not res.get("video_id"):
        import factcheck_lint
        _bad.extend(factcheck_lint.lint(topic))
    if _bad and not res.get("video_id"):   # video đã upload từ trước thì chạy lại các bước sau vẫn được
        raise SystemExit(f"KHÔNG ĐĂNG {topic}:\n  " + "\n  ".join(_bad))
    save = lambda: rp.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    thumb = find_thumb(od, y.get("thumb", "t1.jpg"))
    if not res.get("video_id"):      # GH-170: lượt final thất bại/đang chạy thì final.mp4 còn đó KHÔNG phải kết quả -> chưa đăng, chưa vào kho
        import long_output
        _fb = long_output.final_problems(od, full=True)
        _ib, _iw = long_output.input_problems(od, sd)      # chNN.json/voice/timing sửa sau final -> video là bản cũ
        for _w in _iw:
            print(f"  ! WARNING {_w}", flush=True)
        _fb += _ib
        if _fb:
            raise SystemExit(f"KHÔNG ĐĂNG {topic}: final không hợp lệ:\n  " + "\n  ".join(_fb))
        _sb, _sw = thumb_problems(od, thumb, topic) if thumb.exists() else ([], [])
        if (od / "description.txt").exists():      # thiếu file thì preflight báo
            import describe
            _db, _dw = describe.stale_problems(topic, sd, od)
            _sb, _sw = _sb + _db, _sw + _dw
        for _w in _sw:
            print(f"  ! WARNING {_w}", flush=True)
        if _sb:
            raise SystemExit(f"KHÔNG ĐĂNG {topic}: mô tả/thumbnail đã cũ:\n  " + "\n  ".join(_sb))
    if not res.get("video_id") and (od / "description.txt").exists():
        meta_lint.gate(topic, ROOT, skip_meta)      # #663: lỗi metadata (mốc chương, hashtag, phụ đề, ghi chú nội bộ) dừng TRƯỚC mọi lệnh API
    if not res.get("video_id"):
        prediction_gate.gate(topic, ROOT, no_pred)      # #672: phải có dự đoán views_7d + ngày check trước khi upload
        qa_tech_notice(od)      # #979: in tóm tắt/cảnh báo QA kỹ thuật (mọi kênh, kể cả upload tay); không bao giờ chặn
    if channels.upload_mode(ch) == "manual":
        # Kênh upload TAY (MIM): ghi kho (bundle + video + thumbnail), ghi sổ đa dạng, rồi xuất gói -- KHÔNG gọi API upload.
        b = long_bundle(topic, ch, publish_at, sd, od)
        with store.connect() as conn:
            register(conn, b, res, od / "final.mp4", Channel.open(ch, conn))
            if thumb.exists():
                conn.execute("UPDATE item SET thumb_path = ? WHERE id = ?", (str(thumb), b.id))
        import variety
        variety.record(topic, publish_at[:10])
        print(f"đã vào kho: {b.slug}. Xuất gói upload tay:  python scripts/export_manual.py --channel {ch}")
        return
    creds = json.loads(channels.creds_path(ch).read_text(encoding="utf-8"))
    tok = P.access_token(creds)       # cho các bước còn lại (phụ đề, playlist)

    if not res.get("video_id"):
        missing = preflight(od, thumb)
        if missing:      # upload là bước KHÔNG rút lại được: thiếu gì thì dừng TRƯỚC, không đăng nửa vời
            raise SystemExit(f"preflight: thiếu {', '.join(missing)} trong {od} — chưa upload gì")
        qa = od / "qa_ok"      # retro 15/10/2026: qa_ok đánh dấu tay, không gắn với file -> có thể đăng bản đã đổi sau QA
        if qa.exists():
            import hashlib
            h = hashlib.sha256((od / "final.mp4").read_bytes()).hexdigest()
            if qa.read_text(encoding="utf-8").strip() != h:
                raise SystemExit(f"qa_ok không khớp final.mp4 hiện tại (đã dựng lại sau QA?) — QA lại rồi: python scripts/qa_mark.py {topic}")
    b = long_bundle(topic, ch, publish_at, sd, od)
    with store.connect() as conn:
        register(conn, b, res, od / "final.mp4", Channel.open(ch, conn))
        if not res.get("video_id"):
            if wait:      # ngủ tới lượt TRƯỚC khi chụp tiêu đề kênh + lấy token mới (chờ có thể nhiều giờ)
                wait_turn(Channel.open(ch, conn))
                tok = P.access_token(creds)
            titles = P.channel_titles(P.uploads_playlist_id(tok), tok)
            chan = Channel.open(ch, conn, channel_titles=titles)
            print("upload…", flush=True)
            try:
                u = Upload(
                    slug=long_slug(topic, spec), video=od / "final.mp4", title=chosen_title(spec),
                    description=(od / "description.txt").read_text(encoding="utf-8"),
                    tags=tuple(y["tags"]), kind="long", publish_at=publish_at,
                    category=y.get("category", "24"), thumbnail=thumb,
                    ai_faces=spec.get("ai_faces") is True)
                up = upload_when_free(chan, u) if wait else chan.upload(u)
            except P.PublishError as e:
                # PacingHold / UploadInterrupted: chạy lại lệnh này là đủ (nối
                # tiếp phiên cũ, không upload lại). UploadInDoubt: xem Studio rồi
                # `publish_batch.py resolve long-<topic> <video_id|none> --channel <CH>`.
                raise SystemExit(f"{type(e).__name__}: {e}")
            if up.reused:      # video đã có trong sổ: nếu đã lên sóng thì KHÔNG đụng vào nữa
                live_guard(up.video_id, up.publish_at or logged_publish_at(conn, ch, up.video_id), publish_at,
                           allow=allow_pub)
            res.update(video_id=up.video_id, publish_at=up.publish_at, meta_fixed=True)
            if up.thumbnail_error is None and not up.reused:
                res["thumb"] = thumb.name
            save()
            if up.video_id:
                prediction_gate.record_video_id(topic, up.video_id, ROOT)
                mark_library_used(od / "img", up.video_id, ch, up.publish_at or publish_at)
            store.mark(conn, b.id, "published", video_id=up.video_id)
            print("video", res["video_id"], flush=True)
        else:
            chan = Channel.open(ch, conn)
            live_guard(res["video_id"], logged_publish_at(conn, ch, res["video_id"]) or res.get("publish_at"),
                       publish_at, allow=allow_pub)
        vid = res["video_id"]

        if not res.get("meta_fixed"):   # video upload trước khi có Channel: category còn là 22
            chan.edit(vid, categoryId=y.get("category", "24"))
            res["meta_fixed"] = True
            save()
            print("category OK", flush=True)

        if not res.get("thumb"):
            chan.set_thumbnail(vid, thumb)
            res["thumb"] = thumb.name
            save()
            print("thumbnail OK", flush=True)

    tok = P.access_token(creds)       # upload dài có thể quá hạn token cũ
    if not res.get("captions"):
        try:
            res["captions"] = captions_insert(tok, vid, od / "captions.vi.srt")
            res.pop("captions_error", None)
            print("phụ đề OK", flush=True)
        except P.PublishError as e:
            res["captions_error"] = str(e)
            print("phụ đề LỖI:", e, flush=True)
        save()
    captions_failed = not res.get("captions")

    if "--playlist" in rest and not res.get("playlist_id"):
        i = rest.index("--playlist")
        name, desc, *ids = rest[i + 1:]
        pl = P._api(tok, "POST", "playlists", {"part": "snippet,status"},
                    {"snippet": {"title": name, "description": desc, "defaultLanguage": "vi"}, "status": {"privacyStatus": "public"}})
        res["playlist_id"] = pl["id"]
        res["playlist_items"] = []
        save()
        print("playlist", pl["id"], flush=True)
    if res.get("playlist_id") and "--playlist" in rest:
        ids = rest[rest.index("--playlist") + 3:]
        for v in [vid] + [x for x in ids if x != vid]:
            if v in res["playlist_items"]:
                continue
            P.add_to_playlist(v, res["playlist_id"], tok)
            res["playlist_items"].append(v)
            save()
        print("playlist items", len(res["playlist_items"]), flush=True)
    if "--add-to" in rest:   # thêm vào playlist CÓ SẴN (vd. PLM35iHclYa34 "Thế Giới Ngầm Toàn Cầu")
        pid = rest[rest.index("--add-to") + 1]
        done = res.setdefault("added_to", [])
        if pid not in done:
            P.add_to_playlist(vid, pid, tok)
            done.append(pid)
            save()
            print("added to playlist", pid, flush=True)
    try:     # playlist theo chuỗi (data/playlists.json): video vừa đăng tự vào đúng playlist; lỗi ở đây KHÔNG làm hỏng lần đăng
        sys.path.insert(0, str(ROOT / "scripts"))
        import playlists
        playlists.add_for_topic(topic, ch, tok, P, res, save)
    except Exception as e:      # noqa: BLE001
        print(f"! CHƯA XONG playlist theo chuỗi ({e}) — chạy: python scripts/playlists.py sync --channel {ch}", flush=True)
    import variety   # sổ đa dạng: video sau sẽ được so với video này (nhạc nền, look)
    variety.record(topic, publish_at[:10])
    print(json.dumps(res, ensure_ascii=False))
    if captions_failed:      # các bước sau vẫn chạy hết; mã thoát riêng để chuỗi lệnh không coi lần đăng là trọn vẹn
        again = f"python motion/long/publish_long.py {topic} {ch} {publish_at}"
        print(f"CHƯA XONG {topic}: video {vid} đã lên (private + lịch) nhưng PHỤ ĐỀ chưa lên: {res.get('captions_error')}\n"
              f"  chạy lại (chỉ làm bước còn thiếu, không upload lại): {again}", flush=True)
        raise SystemExit(EXIT_CAPTIONS)


if __name__ == "__main__":
    from factory.console import utf8_console  # noqa: E402
    utf8_console()  # console Windows cp1252 không in được tiếng Việt (retro 2 mục 7)
    main()
