"""Đăng video dài (HyperFrames, khổ 16:9) cho kênh Phật giáo và Phong Thuỷ.

Khác uploader short ở ba chỗ:
  * MỤC LỤC CHƯƠNG trong mô tả, lấy từ thời điểm thật của câu tiêu đề chương
    (câu in đậm trọn câu trong kịch bản). YouTube hiện thành chapter khi có
    >= 3 mốc, mốc đầu là 0:00, mỗi chương >= 10 giây.
  * Gắn thumbnail tuỳ chỉnh (short không có).
  * Mỗi kênh một bộ credential, lời miễn trừ, dòng ghi nguồn nhạc.

Dò sâu mọi khung giờ trước khi đăng (hf_coverage.occupied_slots) -- không đăng
chồng lên video nào đã hẹn giờ, kể cả của nguồn đăng khác.

Mặc định DRY-RUN. Đăng thật: python3 upload_long.py --confirm
"""
import argparse, glob, json, os, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import certifi
os.environ.setdefault("SSL_CERT_FILE", certifi.where())
from youtube_upload import QuotaExceededError, VideoMetadata, needs_ai_disclosure, synthetic_media_description, upload_video, upload_thumbnail
import hf_coverage

HERE = ROOT / "output/cl_staging/long"
OUT = HERE / "out"
LEDGER = HERE / "uploaded.json"
PREDICTIONS = HERE.parent / "ops" / "predictions.jsonl"   # cổng dự đoán #672 (vùng gitignore)
MIN_LEAD = timedelta(minutes=20)
CHANNEL = {
    "bud": {"creds": ".youtube_channels/phat_giao.json",
            "disclaimer": "Nội dung suy ngẫm, không thay cho việc học Phật pháp trực tiếp với thầy và tăng đoàn.",
            "hashtags": "#LoiPhatDay #PhatPhap #ChuaLanh"},
    "fs": {"creds": ".youtube_channels/phong_thuy.json",
           "disclaimer": "Kiến thức truyền thống, để tham khảo — không phải kết luận khoa học.",
           "hashtags": "#12ConGiap #PhamThaiTue #PhongThuy"},
}
MUSIC = {  # tên file -> tên gốc bắt buộc ghi theo CC BY 4.0 (bgm/LICENSE.txt)
    "meditation_impromptu_01.mp3": "Meditation Impromptu 01",
    "meditation_impromptu_02.mp3": "Meditation Impromptu 02",
    "meditation_impromptu_03.mp3": "Meditation Impromptu 03",
    "comfortable_mystery_4.mp3": "Comfortable Mystery 4",
    "thinking_music.mp3": "Thinking Music",
    "deliberate_thought.mp3": "Deliberate Thought",
    "asian_drums.mp3": "Asian Drums",
}


def music_line(row: dict) -> str:
    """Ghi nguồn ĐÚNG track đã trộn vào video -- lấy từ kết quả render (runner
    chọn track theo pool), không từ plan: mục video dài có thể không ghi bgm."""
    f = OUT / f"{row['id']}.render.json"
    meta = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    # Nền nhạc theo chương phát nhiều bài -> ghi nguồn ĐỦ mọi bài đã vang lên (bgm_used, từ 04/10/2026).
    used = meta.get("bgm_used") or [meta.get("bgm") or row.get("bgm", "")]
    import hf_music
    line = hf_music.credit(used)  # KeyError = track chưa có trong danh mục ghi nguồn -> dừng, không đăng thiếu
    if meta.get("sfx_used"):      # plan "sfx_source": "ytal": nền tiếng thật từ thư viện SFX chung
        import hf_ambience
        line = "\n".join(x for x in [line, *hf_ambience.ytal_credit_lines(meta["sfx_used"])] if x)
    return line


def ts(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


def chapters(row: dict) -> list[str]:
    m = json.loads((OUT / f"{row['id']}.json").read_text(encoding="utf-8"))
    segs = m.get("segments") or m.get("lines")
    out = ["0:00 Mở đầu"]
    for s, seg in zip(row["script"], segs):
        t = s.strip()
        if t.startswith("**") and t.endswith("**") and t.count("**") == 2:
            out.append(f"{ts(seg['start'])} {t.strip('*').rstrip('.')}")
    # Kịch bản mở bằng tiêu đề chương (F4): chương ấy đã ở 0:00 -> bỏ "Mở đầu", hai mốc 0:00 làm YouTube bỏ cả mục lục.
    if len(out) > 1 and out[1].startswith("0:0"):
        out.pop(0)
        out[0] = "0:00 " + out[0].split(" ", 1)[1]
    return out


COMMONS_FILE_URL = re.compile(r"https://commons\.wikimedia\.org/wiki/(File:(?:[^\s()]|\([^\s()]*\))+)")


def _commons_pageids(titles: list[str]) -> dict[str, int]:
    """{tiêu đề File:... (dạng URL) -> pageid} qua API Commons, 50 tiêu đề/lượt. Lỗi mạng -> {} (giữ URL dài)."""
    import urllib.parse, urllib.request  # noqa: E401,PLC0415
    out: dict[str, int] = {}
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        names = [urllib.parse.unquote(t).replace("_", " ") for t in chunk]
        q = urllib.parse.urlencode({"action": "query", "format": "json", "titles": "|".join(names)})
        req = urllib.request.Request("https://commons.wikimedia.org/w/api.php", data=q.encode("utf-8"),   # POST: 50 tên dài vượt trần URL
                                     headers={"User-Agent": "long-uploader/1.0"})
        try:
            data = json.loads(urllib.request.urlopen(req, timeout=30).read())
        except Exception as e:  # noqa: BLE001
            print(f"  (không rút được link Commons: {e})")
            return out
        q_ = data.get("query") or {}
        norm = {n["from"]: n["to"] for n in q_.get("normalized") or []}
        by_title = {p["title"]: int(p["pageid"]) for p in (q_.get("pages") or {}).values()
                    if int(p.get("pageid") or 0) > 0 and p.get("title")}
        for t, n in zip(chunk, names):
            if pid := by_title.get(norm.get(n, n)):
                out[t] = pid
    return out


def shorten_commons_urls(text: str) -> str:
    """`https://commons.wikimedia.org/wiki/File:<tên dài>` -> `https://commons.wikimedia.org/?curid=<id>` (cùng trang).
    Bậc cuối trước khi dừng vì mô tả > 5000 byte: vẫn đủ link nguồn từng tư liệu CC BY, chỉ ngắn hơn ~100 byte/dòng."""
    titles = list(dict.fromkeys(COMMONS_FILE_URL.findall(text)))
    ids = _commons_pageids(titles) if titles else {}
    return COMMONS_FILE_URL.sub(lambda m: f"https://commons.wikimedia.org/?curid={ids[m.group(1)]}"
                                if m.group(1) in ids else m.group(0), text)


def credits(rid: str, compact: bool = False, ids: bool = True, tight: bool = False, short: bool = False) -> str:
    """Khối ghi công trong mô tả. Render có `media_evidence` (bằng chứng có cấu trúc, từ 03/12): "Tư liệu hình ảnh:" mỗi
    dòng `• Nguồn — tiêu đề/tác giả (giấy phép): URL` (hf_evidence.description_lines), credit chưa có bằng chứng ghi theo
    kiểu cũ ngay sau. Render cũ (không có `media_evidence`): y như trước (`_legacy_credits`)."""
    f = OUT / f"{rid}.render.json"
    if not f.exists():
        return ""
    data = json.loads(f.read_text(encoding="utf-8"))
    ev = [e for e in data.get("media_evidence") or [] if isinstance(e, dict)]
    if not ev:
        return _legacy_credits(data, compact)
    import hf_evidence  # noqa: PLC0415
    have = {str(e.get("credit")) for e in ev}
    rest = [c for c in dict.fromkeys(data.get("media_credits") or []) if c and c not in have]
    lines = hf_evidence.description_lines(ev, compact, ids=ids, tight=tight) + _legacy_parts(rest, compact, tail_note=False)
    out = "Tư liệu hình ảnh:\n" + "\n".join(lines) if lines else ""
    return _shorten(out) if short and out else out


# Dòng `tight` CC BY/BY-SA: "• Tác giả «tiêu đề…» (giấy phép): curid". Tác giả không chứa " — " (dòng pdvideo/CC0
# "• Phim tư liệu — «…»" giữ nguyên).
COMMONS_CURID_LINE = re.compile(r"^• ((?:(?! — ).)+?)( «[^»]*»)? \(([^)]+)\): https://commons\.wikimedia\.org/\?curid=(\d+)$")


def _group_commons(text: str) -> str:
    """Bậc cuối (Long nhiều tư liệu Commons, mô tả vẫn > 5000 byte): gộp dòng Commons cùng tác giả + giấy phép thành
    `• Tác giả (giấy phép): https://commons.wikimedia.org/?curid=<id> «tiêu đề», ?curid=<id> «tiêu đề»`. Giữ tiêu đề
    (CC 2.x/3.0 bắt buộc ghi tên tác phẩm), chỉ bỏ tên tác giả + tiền tố URL lặp; mã trùng ghi một lần."""
    out, groups = [], {}
    for ln in text.split("\n"):
        m = COMMONS_CURID_LINE.match(ln)
        if not m:
            out.append(ln)
            continue
        key = (m.group(1), m.group(3))
        if key not in groups:
            groups[key] = {}
            out.append(key)
        groups[key].setdefault(m.group(4), (m.group(2) or "").strip())

    def render(ln):
        if not isinstance(ln, tuple):
            return ln
        items = [f"?curid={i}" + (f" {t}" if t else "") for i, t in groups[ln].items()]
        return f"• {ln[0]} ({ln[1]}): https://commons.wikimedia.org/" + ", ".join(items)
    return "\n".join(render(ln) for ln in out)


COLBASE_LINE = re.compile(r"^• ColBase / Japan Search \(([^)]+)\): https://colbase\.nich\.go\.jp/collection_items/(\S+)( — đã chỉnh)?$")


def _shorten(text: str) -> str:
    """Bậc gọn nhất: link Commons dạng curid, gộp ColBase một dòng (gốc URL + mã từng tư liệu), bỏ ` — đã chỉnh` lặp
    mỗi dòng thay bằng một câu cuối khối. Vẫn đủ nguồn + giấy phép + đường dẫn từng tư liệu."""
    text = shorten_commons_urls(text)
    edited = " — đã chỉnh" in text
    out, colbase = [], {}
    for ln in text.split("\n"):
        m = COLBASE_LINE.match(ln)
        if m:
            colbase.setdefault(m.group(1), []).append(m.group(2))
            if len(colbase) == 1 and len(colbase[m.group(1)]) == 1:
                out.append("\0colbase")
            continue
        out.append(ln.replace(" — đã chỉnh", ""))
    cb = [f"• ColBase / Japan Search ({lic}): https://colbase.nich.go.jp/collection_items/"
          + (codes[0] if len(codes) == 1 else f" + {', '.join(codes)}") for lic, codes in colbase.items()]
    out = [x for ln in out for x in (cb if ln == "\0colbase" else [ln])]
    if edited:
        out.append("Các tư liệu trên đã được chỉnh (cắt khung, màu).")
    return "\n".join(out)


def _legacy_credits(data: dict, compact: bool = False) -> str:
    """Ghi công gọn (mô tả chỉ 5000 byte): tư liệu Commons theo tên ngắn + giấy phép, ảnh Pexels theo tên
    tác giả (giấy phép Pexels không bắt buộc ghi, ghi tên là lịch sự). Không bỏ sót nguồn nào."""
    parts = _legacy_parts(data.get("media_credits") or [], compact)
    return "Hình ảnh trong video:\n" + "\n".join(parts) if parts else ""


def _legacy_parts(media_credits: list, compact: bool = False, tail_note: bool = True) -> list[str]:
    """Thân `credits` trước 03/12, chuyển nguyên văn (trừ câu ghi chú bản gọn, xem cuối hàm)."""
    import re as _re
    commons, pexels, other, openv = {}, [], [], []
    authors: dict[str, list[str]] = {}       # bản gọn: giấy phép -> tác giả (CC BY/BY-SA bắt buộc ghi tác giả)
    for c in dict.fromkeys(media_credits or []):
        if not c:
            continue
        if c.endswith("Wikimedia Commons"):
            name, _, rest = c.partition(" — ")
            lic = rest.rsplit(", ", 2)[-2] if rest.count(", ") >= 1 else rest
            short = _re.sub(r"\.(jpe?g|png|tiff?)$", "", name, flags=_re.I)
            short = _re.sub(r",? (schist|DSC\d+|BM OA[\d.\-]+).*$", "", short)[:60].strip(" ,-")
            commons.setdefault(lic, []).append(short)
            who = rest.rsplit(", ", 2)[0].strip() if rest.count(", ") >= 2 else ""
            if who and who != lic:
                authors.setdefault(lic, []).append(who[:40])
        elif c.endswith(" via Openverse"):
            body = c.split(" — ", 1)[-1].replace(" via Openverse", "")
            openv.append(body)
        elif (m := _re.match(r"Ảnh: (.+?) — Pexels", c)) or (m := _re.match(r"Pexels: (.+?) \(https?://", c)):
            pexels.append(m.group(1).strip())   # #537 ghi "Pexels: tên (url)"; giấy phép Pexels không bắt buộc url
        else:
            other.append(c)
    def _series(names: list[str]) -> list[str]:
        """Gộp loạt ảnh cùng tên gốc: "Old Quarter, Hanoi (25) (3760...)", "(12) (...)" -> "Old Quarter, Hanoi (25, 12)"."""
        groups: dict[str, list[tuple[str, str]]] = {}
        for n in dict.fromkeys(names):
            m = _re.match(r"^(.*?)(?:[\s\-]*\(?(?:CN-)?(?<!\d)(\d{1,3})\)?)?(?: \((\d{6,})\))?$", n)
            groups.setdefault(m.group(1).strip(" ,-"), []).append((n, m.group(2) or ""))
        out = []
        for k, items in groups.items():
            nums = [x for _, x in items if x]
            if len(items) == 1:
                out.append(items[0][0])
            elif len(nums) == len(items):
                out.append(f"{k} ({', '.join(nums)})")
            else:                                  # loạt ảnh chỉ khác mã số Flickr
                out.append(f"{k} ({len(items)} ảnh)")
        return out

    parts = []
    for lic, names in commons.items():
        if compact:   # mô tả quá 5000 byte (tập 50+ phút, hàng trăm tư liệu): số tư liệu + tác giả theo giấy phép
            who = list(dict.fromkeys(authors.get(lic, [])))
            parts.append(f"Tư liệu Wikimedia Commons ({lic}): {len(set(names))} tư liệu" + (" -- tác giả: " + ", ".join(who[:25]) if who else ""))
        else:
            parts.append(f"Tư liệu Wikimedia Commons ({lic}): " + "; ".join(_series(names)))
    if openv:
        parts.append("Ảnh giấy phép mở qua Openverse: " + "; ".join(dict.fromkeys(openv)))
    if pexels:
        px = list(dict.fromkeys(pexels))
        if compact and len(px) > 12:   # giấy phép Pexels không bắt buộc ghi tên: bản gọn giữ 12 tên + số còn lại
            parts.append(f"Ảnh/video Pexels ({len(px)} tác giả): " + ", ".join(px[:12]) + f" và {len(px) - 12} tác giả khác")
        else:
            parts.append("Ảnh Pexels: " + ", ".join(px))
    if compact:
        parts += [c.split(" — ")[-1][:160] for c in dict.fromkeys(other)]
        if parts and tail_note:   # luật 04/11: credit KHÔNG lên hình -> không viết "ghi ngay trên khung hình" (sai)
            parts.append("Giấy phép từng tư liệu lưu kèm hồ sơ video.")
    else:
        parts += other
    return parts


AI_MEDIA_DIRS = ("output/cl_staging/long/research/ai_media/", "output/cl_staging/grokbot/")


AI_FLAGS = {   # khoá plan phải khai rõ true/false khi plan dùng ảnh/clip AI (YouTube Help answer/14328491)
    "ai_faces": "ảnh có mặt người/nhân vật thì đặt true, không thì false",
    "ai_realistic": "cảnh AI trông như thật về người, sự kiện, địa điểm có thật (phỏng dựng lịch sử, hiện trường) "
                    "hoặc nhạc AI thì đặt true; tranh/minh hoạ rõ ràng không thật thì false",
}


def ai_media_missing_flags(row: dict) -> list[str]:
    """Plan dùng ảnh/clip local từ kho AI (kể cả trong `cuts`) mà chưa khai đủ `ai_faces` + `ai_realistic` -> trả các
    khoá còn thiếu; upload_long dừng (28/11 cho ai_faces, 07/12 thêm ai_realistic). Phải là true/false thật:
    null hay chuỗi không tính là đã khai."""
    blob = json.dumps(row.get("media") or {}, ensure_ascii=False)
    if not any(d in blob for d in AI_MEDIA_DIRS):
        return []
    return [k for k in AI_FLAGS if not isinstance(row.get(k), bool)]


def ai_media_missing_flag(row: dict) -> bool:
    return bool(ai_media_missing_flags(row))


_YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def _yt_id(value) -> str | None:
    """Id video YouTube 11 ký tự, hoặc tách từ URL youtu.be/<id> | youtube.com/watch?v=<id>. Sai -> None."""
    v = str(value or "").strip()
    if _YT_ID.match(v):
        return v
    m = re.match(r"^https?://(?:www\.|m\.)?(?:youtu\.be/([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])|youtube\.com/watch\?(?:[^#]*&)?v=([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-]))", v)
    return (m.group(1) or m.group(2)) if m else None


def _clean_desc_text(text) -> str:
    """YouTube từ chối mô tả có < >; bỏ luôn xuống dòng để mục luôn là một dòng."""
    return " ".join(str(text).replace("<", "").replace(">", "").split())


def _publish_dt(r: dict):
    try:
        return datetime.fromisoformat(f"{str(r['day'])[:10]}T{r['slot']}:00+00:00")
    except (KeyError, TypeError, ValueError):
        return None


def related_videos(row: dict, ledger: dict | None = None, plan_rows: list | None = None) -> list[dict]:
    """Mục "Xem thêm" (BUD): `desc_xem_them` trong plan (tối đa 3, id sai thì bỏ + cảnh báo); không ghi mà có `series_key`
    -> tối đa 3 Long cùng series, cùng series_key, đã đăng (uploaded.json) và có giờ hẹn SỚM HƠN video này
    (không link tới video còn riêng tư). Ledger/plan chỉ đọc (mọi plan_*.json)."""
    explicit = row.get("desc_xem_them")
    if isinstance(explicit, list) and explicit:
        out = []
        for x in explicit:
            vid = _yt_id(x.get("video_id")) if isinstance(x, dict) else None
            title = _clean_desc_text(x.get("title", "")) if isinstance(x, dict) else ""
            if vid and title:
                out.append({"title": title, "video_id": vid})
            else:
                print(f"  CẢNH BÁO {row.get('id')}: bỏ mục desc_xem_them không hợp lệ {x!r}", file=sys.stderr)
        return out[:3]
    key = row.get("series_key")
    mine = _publish_dt(row)
    if not key or mine is None:
        return []
    if ledger is None:
        ledger = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {}
    if plan_rows is None:
        plan_rows = []
        for f in sorted(glob.glob(str(HERE / "plan_*.json"))):
            plan_rows += json.loads(Path(f).read_text(encoding="utf-8"))
    out = []
    for r in plan_rows:
        vid = _yt_id(ledger.get(r.get("id")))
        when = _publish_dt(r)
        if (r.get("series_key") == key and r.get("series") == row.get("series") and r.get("id") != row.get("id")
                and vid and r.get("title") and when and when < mine):
            out.append({"title": _clean_desc_text(r["title"]), "video_id": vid})
    return out[:3]


def description(row: dict) -> str:
    """SEO (học từ V2 motion/long/describe.py): 2 dòng đầu chứa từ khoá (YouTube chỉ hiện chừng ấy
    trước "xem thêm"), mục lục chương, phần tóm tắt giá trị (bảng 12 tuổi...), link xem tiếp, nguồn.
    YouTube giới hạn mô tả 5000 BYTE (tiếng Việt có dấu tốn 2-3 byte/ký tự) -> kiểm cứng."""
    ch = CHANNEL[row["series"]]
    seo = row.get("seo") or {}
    hook = "\n".join(seo["hook"]) if seo.get("hook") else " ".join(s.replace("**", "") for s in row["script"][:3])
    parts = [hook if seo.get("hook") else row["title"]]
    if not seo.get("hook"):
        parts.append(hook)
    bud = row.get("series") == "bud"
    if bud and isinstance(row.get("desc_niem"), str) and _clean_desc_text(row["desc_niem"]):
        parts.append(_clean_desc_text(row["desc_niem"]))   # một dòng niệm ngay sau đoạn mở (keyword vẫn nằm trước)
    parts.append("Mục lục:\n" + "\n".join(chapters(row)))
    if seo.get("summary"):
        parts.append(seo["summary"])
    if seo.get("more"):
        parts.append("Xem tiếp:\n" + "\n".join(seo["more"]))
    if bud:
        if rel := related_videos(row):
            parts.append("🌸 Xem thêm:\n" + "\n".join(f"{x['title']}\nhttps://www.youtube.com/watch?v={x['video_id']}" for x in rel))
        if isinstance(row.get("desc_cta"), str) and _clean_desc_text(row["desc_cta"]):
            parts.append(_clean_desc_text(row["desc_cta"]))
    parts.append(ch["disclaimer"])
    if (c := credits(row["id"])):
        parts.append(c)
    parts.append(music_line(row))
    parts.append(seo.get("hashtags") or ch["hashtags"])
    out = synthetic_media_description("\n\n".join(parts), row.get("ai_faces") is True, row.get("ai_realistic") is True)
    if c:
        i = parts.index(c)
        # thử bản ghi nguồn gọn trước khi dừng; Long ~2 giờ hàng trăm ảnh stock: bỏ thêm danh sách mã nền tảng
        for kw in ({"compact": True}, {"compact": True, "ids": False}, {"compact": True, "ids": False, "tight": True},
                   {"compact": True, "ids": False, "tight": True, "short": True}):
            if len(out.encode("utf-8")) <= 5000:
                break
            parts[i] = credits(row["id"], **kw)
            out = synthetic_media_description("\n\n".join(parts), row.get("ai_faces") is True, row.get("ai_realistic") is True)
        if len(out.encode("utf-8")) > 5000:   # bậc cuối: gộp Commons theo tác giả trên bản đã rút (không gọi lại API)
            parts[i] = _group_commons(parts[i])
            out = synthetic_media_description("\n\n".join(parts), row.get("ai_faces") is True, row.get("ai_realistic") is True)
    if len(out.encode("utf-8")) > 5000:
        raise SystemExit(f"Mô tả {row['id']} dài {len(out.encode('utf-8'))} byte > 5000 -- rút gọn seo.summary/credits")
    return out


def srt(row: dict) -> str:
    """Phụ đề tiếng Việt từ mốc từng câu của TTS: câu dài cắt ở dấu phẩy / ~12 chữ, chia giờ theo số ký tự."""
    import re as _re
    m = json.loads((OUT / f"{row['id']}.json").read_text(encoding="utf-8"))
    cues = []
    for text, seg in zip(row["script"], m["segments"]):
        t = text.replace("**", "").strip()
        parts, cur = [], []
        for w in t.split():
            cur.append(w)
            if (_re.search(r"[,.;:?!]$", w) and len(cur) >= 5) or len(cur) >= 12:
                parts.append(" ".join(cur)); cur = []
        if cur:
            parts.append(" ".join(cur))
        total = sum(len(x) for x in parts) or 1
        t0, dur = float(seg["start"]), float(seg["end"]) - float(seg["start"])
        for x in parts:
            d = dur * len(x) / total
            cues.append((t0, t0 + d, x)); t0 += d

    def stamp(sec):
        ms = int(round(sec * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    return "\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{x}\n" for i, (a, b, x) in enumerate(cues, 1))


def upload_captions(vid: str, row: dict, creds: str) -> None:
    import urllib.request, uuid  # noqa: E401
    from youtube_auth import get_valid_access_token
    body_srt = srt(row).encode("utf-8")
    meta = json.dumps({"snippet": {"videoId": vid, "language": "vi", "name": "Tiếng Việt", "isDraft": False}}).encode()
    bnd = uuid.uuid4().hex
    body = (f"--{bnd}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode() + meta +
            f"\r\n--{bnd}\r\nContent-Type: application/x-subrip\r\n\r\n".encode() + body_srt + f"\r\n--{bnd}--".encode())
    req = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/captions?part=snippet&uploadType=multipart",
                                 data=body, method="POST",
                                 headers={"Authorization": f"Bearer {get_valid_access_token(creds)}",
                                          "Content-Type": f"multipart/related; boundary={bnd}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        json.loads(r.read())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--show", action="store_true", help="In đầy đủ mô tả")
    ap.add_argument("--only", default=None, help="Chỉ xử lý các id chính xác, phân cách bằng dấu phẩy")
    ap.add_argument("--include-hold", action="store_true", help="Cho phép xử lý cả mục hold")
    ap.add_argument("--playlist", action="store_true", help="Tự thêm video vào playlist theo series (mặc định tắt)")
    ap.add_argument("--seo-ok", action="store_true", help="Đăng dù seo_check báo ERROR (ticket 69)")
    ap.add_argument("--qa-skip", default=None, metavar="LÝ_DO",
                    help="Đăng khi chưa qua cổng QA (tools/long/qa_gate.py) -- chỉ khi PO cho, ghi lý do")
    ap.add_argument("--no-prediction", default=None, metavar="LÝ_DO",
                    help="Đăng khi chưa có dòng dự đoán (tools/ops/prediction_gate.py, #672) -- PO cho, ghi lý do")
    args = ap.parse_args()
    from tools.ops import prediction_gate  # noqa: PLC0415
    try:
        no_prediction = prediction_gate.clean_reason(getattr(args, "no_prediction", None))
    except ValueError as exc:
        ap.error(str(exc))
    rows = []
    for f in sorted(glob.glob(str(HERE / "plan_*.json"))):
        rows += json.loads(Path(f).read_text(encoding="utf-8"))
    ledger = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {}
    taken: dict[str, set[str]] = {}  # dò sâu MỘT lần mỗi kênh -- mỗi lần tốn lượt search/ngày
    if args.only:
        rows = filter_only_ids(rows, args.only)
    for r in rows:
        if skip_held(r, getattr(args, "include_hold", False)):
            print(f"  (giữ lại) {r['id']} -- {r['hold']} (cần --include-hold để vượt hold)"); continue
        if r["id"] in ledger:
            print(f"  (đã đăng) {r['id']} -> {ledger[r['id']]}")
            if args.confirm and args.playlist:
                add_playlists(r, ledger[r["id"]])
            continue
        mp4, thumb = OUT / f"{r['id']}.mp4", HERE / "thumbs" / r["thumbnail"]
        if not mp4.exists() or not thumb.exists():
            print(f"  THIẾU {r['id']}: video={mp4.exists()} thumbnail={thumb.exists()}"); continue
        creds = CHANNEL[r["series"]]["creds"]
        publish_at = f"{r['day']}T{r['slot']}:00Z"
        if creds not in taken:
            taken[creds] = hf_coverage.occupied_slots(creds)
        if publish_at[:16] in taken[creds]:
            print(f"  (bỏ qua) {r['id']} {publish_at} -- khung này ĐÃ CÓ video"); continue
        if datetime.fromisoformat(publish_at.replace("Z", "+00:00")) - datetime.now(timezone.utc) < MIN_LEAD:
            print(f"  (bỏ qua) {r['id']} {publish_at} -- khung giờ đã qua hoặc quá sát"); continue
        if len(r["title"]) > 100 or "<" in r["title"] or ">" in r["title"]:   # YouTube: <= 100 ký tự, không < >
            raise SystemExit(f"Tiêu đề {r['id']} dài {len(r['title'])} ký tự (> 100) hoặc có < > -- rút gọn")
        desc = description(r)
        ai_missing = ai_media_missing_flags(r)
        if ai_missing:
            # 28/11: 1960/1958 lên kênh thiếu nhãn nội dung AI vì đây chỉ là lời nhắc -> nay chặn.
            # 07/12: thêm ai_realistic (cảnh AI như thật về người/sự kiện/địa điểm có thật, nhạc AI) -- cũng phải khai rõ.
            print(f"  (dừng) {r['id']} có ảnh/clip từ kho AI mà chưa khai "
                  + "; ".join(f'"{k}" -- {AI_FLAGS[k]}' for k in ai_missing)); continue
        # 28/11: cổng QA sau render (khung trống, visual rác, Lead đã xem tờ khung) phải duyệt đúng bản mp4 này.
        sys.path.insert(0, str(ROOT))
        from tools.long.qa_gate import upload_block_reason  # noqa: PLC0415
        qa_reason = upload_block_reason(r["id"], mp4)
        if qa_reason and not args.qa_skip:
            print(f"  (dừng) {r['id']} -- {qa_reason}"); continue
        if qa_reason:
            print(f"       BỎ QUA cổng QA cho {r['id']}: {args.qa_skip} ({qa_reason})")
        gates = {"qa": {"blocked_reason": qa_reason, "skipped_with": args.qa_skip if qa_reason else None}}
        # #672: phải có dòng dự đoán (views_7d + ngày chấm) trước khi đăng; thiếu thì dừng và in dòng mẫu.
        try:
            pred_check = str(datetime.fromisoformat(str(r["day"])[:10]).date() + timedelta(days=7))
        except ValueError:
            pred_check = "AAAA-BB-CC"
        pred_reason = prediction_gate.block_reason(r["id"], PREDICTIONS, no_prediction,
                                                   channel=str(r["series"]).upper(), check=pred_check)
        if pred_reason:
            print(f"  (dừng) {r['id']} -- {pred_reason}"); continue
        # Ticket 69: soát SEO trước khi đăng (keyword đầu tiêu đề/mô tả/lời 30 giây đầu, chương, hashtag, tag, thumbnail).
        sys.path.insert(0, str(ROOT))
        import seo_check  # noqa: PLC0415
        seo = seo_check.check_row(dict(r, description=desc), str(HERE / "plan.json"))
        for i in seo:
            print(f"       seo {i['level']} {i['code']}: {i['message']}")
        if any(i["level"] == "ERROR" for i in seo) and not args.seo_ok:
            print(f"  (dừng) {r['id']} -- seo_check báo ERROR; sửa plan hoặc chạy lại với --seo-ok"); continue
        gates["seo"] = {"issues": seo, "seo_ok_flag": bool(args.seo_ok)}
        gates["prediction"] = {"skipped_with": no_prediction}
        print(f'{"ĐĂNG " if args.confirm else "[DRY]"} {publish_at} | {mp4.stat().st_size/1e6:5.1f}MB | {r["title"]}')
        if args.playlist:
            targets = playlist_targets(r)
            print(f"       playlist: {', '.join(t['title'] for t in targets) if targets else '(chưa ánh xạ series)'}")
        print("       " + " | ".join(chapters(r)))
        if args.show:
            print(desc)
        if not args.confirm:
            continue
        meta = VideoMetadata(title=r["title"], description=desc, tags=r["tags"], category_id="22",
                             privacy_status="private", publish_at=publish_at, language="vi",
                             contains_synthetic_media=True if needs_ai_disclosure(r) else None)
        try:
            vid = upload_video(str(mp4), meta, creds)["id"]
        except QuotaExceededError:
            print("\nHẾT QUOTA YouTube hôm nay -- dừng. Quota reset lúc 00:00 giờ Thái Bình Dương; chạy lại là đăng tiếp.")
            return 2
        ledger[r["id"]] = vid
        taken[creds].add(publish_at[:16])   # hai row trùng khung trong cùng lần chạy không đăng đôi
        LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"   -> https://youtu.be/{vid}", flush=True)
        # 07/12: hồ sơ dấu vết sáng tạo (answer/1311392, bằng chứng khi kháng nghị). Lỗi chỉ in, không chặn.
        try:
            from tools.ops import creative_record  # noqa: PLC0415
            rec = creative_record.write_safe(
                PREDICTIONS.parent / "creative", r, vid, channel=str(r["series"]), publish_at=publish_at, plan_dir=HERE,
                gates=gates, disclosure={"ai_faces": r.get("ai_faces"), "ai_realistic": r.get("ai_realistic"),
                                         "contains_synthetic_media": needs_ai_disclosure(r)},
                log=lambda m: print(f"   !! {m}"))
            if rec:
                print(f"   -> hồ sơ sáng tạo: {rec}")
        except Exception as e:  # noqa: BLE001 -- video đã lên và đã vào sổ
            print(f"   !! ghi hồ sơ sáng tạo lỗi: {str(e)[:200]}")
        try:
            if prediction_gate.record_video_id(r["id"], vid, PREDICTIONS):
                print("   -> đã ghi video_id vào dòng dự đoán")
        except Exception as e:  # noqa: BLE001 -- video đã lên; bộ chấm vẫn ghép được qua uploaded.json
            print(f"   !! ghi video_id vào dự đoán lỗi: {str(e)[:200]}")
        try:
            upload_thumbnail(vid, thumb, creds)
            print("   -> đã gắn thumbnail")
        except Exception as e:  # noqa: BLE001 -- video đã lên, chỉ thiếu thumbnail
            print(f"   !! gắn thumbnail lỗi: {e}")
        if r.get("captions"):
            try:
                upload_captions(vid, r, creds)
                print("   -> đã tải phụ đề tiếng Việt")
            except Exception as e:  # noqa: BLE001 -- video đã lên; phụ đề thêm sau được
                print(f"   !! phụ đề lỗi: {str(e)[:200]}")
        if args.playlist:
            add_playlists(r, vid)
        mark_library_used(r)
    return 0


def mark_library_used(row: dict) -> None:
    """PO 04/12: đăng xong (đã qua cổng QA) thì (1) nạp vào kho tài sản ảnh/clip AI mà plan vừa đăng đang dùng — chỉ file
    plan trỏ tới, không quét thư mục, không tính lại pHash cả kho (`media_plan.py ingest`, cờ RC.LIBRARY_AUTO_INGEST); (2) ghi
    lần dùng (`video_da_dung`, như `assets.py mark-used`) cho ảnh kho gắn qua nguồn library (`asset_id` trong media) và ảnh
    AI của tập (cờ RC.LIBRARY_MARK_USED). `find --exclude-used-days` và nguồn kho của rebalance đọc sổ này để không lặp ảnh
    trên kênh. Lỗi chỉ in: video đã lên rồi. (Trước đây chỉ pipeline CL — creator_v2/motion/long/publish_long.py, #198.)"""
    try:
        from tools.long import asset_library as AL, media_plan as MP, rebalance_config as RC  # noqa: PLC0415
        if not AL.manifest_path(ROOT).is_file():
            return
        if RC.LIBRARY_AUTO_INGEST:
            try:
                MP.cmd_ingest(row["id"], True, root=ROOT, row=row)   # ROOT + row của upload_long, không phải của media_plan
            except BaseException as e:  # noqa: BLE001 -- nạp hỏng vẫn ghi lần dùng cho ảnh đã có trong kho
                if isinstance(e, KeyboardInterrupt):
                    raise
                print(f"   !! nạp kho lỗi: {str(e)[:200]}")
        if not RC.LIBRARY_MARK_USED:
            return
        res = AL.mark_plan_used(row, row["id"], public_day=str(row.get("day") or "")[:10] or None, root=ROOT)
        print(f"   -> kho ảnh: ghi lần dùng {len(res['marked'])} tài sản"
              + (f" ({len(res['not_in_library'])} file local chưa có trong kho)" if res["not_in_library"] else ""))
    except Exception as e:  # noqa: BLE001
        print(f"   !! ghi lần dùng kho ảnh lỗi: {str(e)[:200]}")


def filter_only_ids(rows: list[dict], only: str) -> list[dict]:
    ids = {x.strip() for x in only.split(",") if x.strip()}
    return [r for r in rows if r.get("id") in ids]


def skip_held(row: dict, include_hold: bool = False) -> bool:
    return bool(row.get("hold")) and not include_hold


def add_playlists(row: dict, vid: str) -> None:
    """Playlist tạo CÔNG KHAI: video riêng tư/hẹn giờ trong đó tự ẩn với người
    xem tới giờ lên sóng, nên không cần ai quay lại bật playlist."""
    creds = CHANNEL[row["series"]]["creds"]
    sys.path.insert(0, str(ROOT / "tools/publish"))
    targets = playlist_targets(row)
    if not targets:
        print(f"   (không có ánh xạ playlist cho {row['series']}/{row.get('lane')})")
        return
    from youtube_catalog import ensure_playlist_and_add
    for pl in targets:
        try:
            res = ensure_playlist_and_add(creds, pl["title"], vid, description=pl.get("description", ""),
                                          privacy_status="public", playlist_id_hint=pl.get("id"))
            print(f"   -> playlist {pl['title']!r}: {res.get('action')}")
        except Exception as e:  # noqa: BLE001 -- chạy lại là thêm tiếp (hàm idempotent)
            print(f"   !! playlist {pl['title']!r} lỗi: {e}")


def plan_playlists(row: dict) -> list[dict]:
    """Playlist ghi trong plan (`playlists: [{title, id?, description?}]`) thắng ánh xạ theo lane/series.
    03/12: plan FS 2027 ghi playlist chuỗi mà uploader bỏ qua, video vào nhầm "Tử vi trọn đời".
    Ghi `id` khi tên playlist thật khác tên trong plan (tra theo tên CHÍNH XÁC, không có thì tạo mới)."""
    raw = row.get("playlists")
    if isinstance(raw, (str, dict)):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    out = []
    for p in raw:
        if isinstance(p, str):
            p = {"title": p}
        if not isinstance(p, dict):
            continue
        item = {k: str(p[k]).strip() for k in ("title", "id", "description") if isinstance(p.get(k), str) and str(p[k]).strip()}
        if item.get("title"):
            out.append(item)
    return out


def playlist_targets(row: dict) -> list[dict]:
    """Plan có `playlists` thì dùng; không có thì ánh xạ lane/series cũ (playlist_apply)."""
    targets = plan_playlists(row)
    if targets:
        return targets
    sys.path.insert(0, str(ROOT / "tools/publish"))
    from playlist_apply import playlist_for_row
    pl = playlist_for_row(row["series"], row)
    return [{"title": pl["title"]}] if pl else []


if __name__ == "__main__":
    sys.exit(main())
