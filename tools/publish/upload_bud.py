"""Đăng loạt short ngày 1 lên kênh Phật giáo: private + hẹn giờ.

Cùng khuôn với upload_oct.py của kênh Hình Sự, khác ba chỗ: credential của
kênh Phật giáo, lời miễn trừ riêng, và phần GHI CÔNG NGUỒN ẢNH -- loạt này
là loạt đầu dùng ảnh/clip Pexels nên mô tả phải dẫn nguồn.

Mặc định DRY-RUN. Đăng thật: python3 upload_bud.py --confirm
Chạy lại an toàn: mục nào đã đăng được ghi vào uploaded.json và bỏ qua.
"""
import argparse, glob, json, os, re, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
import certifi
os.environ.setdefault("SSL_CERT_FILE", certifi.where())
from short_upload import upload_short
from youtube_upload import QuotaExceededError, synthetic_media_description

# YouTube từ chối publishAt đã qua; sát quá thì video có thể lên trước khi
# kịp xử lý xong. Khung nào gần hơn mức này thì để lại, không đăng.
MIN_LEAD = timedelta(minutes=20)
MAX_AHEAD_DAYS = 7
# 22/10: người dùng bảo "khoan" -- tắt chặn cuốn chiếu tới khi phân tích xong tỉ lệ thắng/thua dạng mới. Bật lại = True.
ROLLING_GUARD = False


def is_too_far(
    r: dict,
    when: datetime | str | None = None,
    now: datetime | None = None,
    max_ahead_days: int = MAX_AHEAD_DAYS,
) -> bool:
    """Kiểm tra khung publish_at có vượt quá ngưỡng cuốn chiếu (MAX_AHEAD_DAYS = 7 ngày) không.

    Ngoại lệ:
    - lane 'ngaytot': bài cưới hỏi cần đăng trước 3–5 tháng.
    - bài có 'allow_far': True trong plan.
    """
    if isinstance(r, (datetime, str)) and isinstance(when, dict):
        r, when = when, r
    if str(r.get("lane") or "").strip().lower() == "ngaytot" or bool(r.get("allow_far")):
        return False
    if when is None:
        if "publish_at" in r:
            pub = r["publish_at"]
        else:
            pub = f"{r['day']}T{r['slot']}:00Z"
        when = datetime.fromisoformat(pub.replace("Z", "+00:00"))
    elif isinstance(when, str):
        when = datetime.fromisoformat(when.replace("Z", "+00:00"))
    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when - now > timedelta(days=max_ahead_days)


should_skip_far = is_too_far

HERE = ROOT / "output/cl_staging/bud"
OUT = HERE / "out"
LEDGER = HERE / "uploaded.json"
CREDS = ".youtube_channels/phat_giao.json"

BGM_CC = ('Nhạc nền: "Meditation Impromptu 01" by Kevin MacLeod (incompetech.com), '
          "licensed under Creative Commons: By Attribution 4.0 License "
          "(http://creativecommons.org/licenses/by/4.0/)")
BGM_OWN = "Nhạc nền: nhạc tự soạn của kênh."


def music_cc(rid: str, row: dict | None = None) -> str:
    """Ghi nguồn ĐÚNG bài đã trộn (render.json): từ lịch 18/11 mỗi short một bài (hf_music.short_pick).
    Builder tự trộn nhạc thì render.json không có `bgm`: đọc `music_credit` của packaging, là "tự soạn · …" (nhạc của kênh)
    hoặc tên bài CC BY trong danh mục. Khai mà không nhận ra thì dừng, không đăng ghi sai tác giả."""
    f = OUT / f"{rid}.render.json"
    bgm = (json.loads(f.read_text(encoding="utf-8")).get("bgm") if f.exists() else "") or ""
    said = str((row or {}).get("music_credit") or "")
    if not bgm and not said:
        return BGM_CC
    if not bgm and "tự soạn" in said:
        return BGM_OWN
    import hf_music
    if not bgm:
        name = re.split(r"·|\bby\b|Kevin MacLeod", said)[0].strip().strip('"“”').lower()        # '"Starry" Kevin MacLeod…', 'Starry · …'
        bgm = next((f for f, title in hf_music.TITLES.items() if title.lower() == name), "")
        if not bgm:
            raise KeyError(f"{rid}: không nhận ra bài nhạc trong music_credit: {said[:80]!r}")
    return hf_music.credit([bgm])  # KeyError = bài chưa có trong danh mục ghi nguồn -> dừng, không đăng thiếu


DISCLAIMER = ("Nội dung suy ngẫm, không thay cho việc học Phật pháp trực tiếp "
              "với thầy và tăng đoàn.")


def credits_for(rid: str, row: dict | None = None) -> str:
    """Ghi công đọc từ kết quả render, không dựng lại; render không ghi thì lấy `media_credits` của packaging. Pexels không
    bắt buộc ghi công, nhưng kênh công khai thì nên."""
    f = OUT / f"{rid}.render.json"
    try:
        lines = json.loads(f.read_text(encoding="utf-8")).get("media_credits") if f.exists() else None
    except (OSError, json.JSONDecodeError):
        lines = None
    if not lines:              # ảnh AI đã có câu báo riêng ở cuối mô tả (synthetic_media_description)
        said = (row or {}).get("media_credits")
        lines = []
        for c in said if isinstance(said, list) else []:
            if isinstance(c, dict) and c.get("credit") and c.get("kind") != "ai":
                extra = [str(c[k]) for k in ("license", "url") if c.get(k) and str(c[k]) not in str(c["credit"])]
                lines.append(" ".join([str(c["credit"]), *extra]))
    seen, uniq = set(), []
    for c in lines:
        if isinstance(c, dict):   # render mới ghi {credit, license, ...}; CC BY bắt buộc ghi công
            c = c.get("credit") or ""
        if c and c not in seen:
            seen.add(c); uniq.append(c)
    return "Hình ảnh trong video:\n" + "\n".join(uniq) if uniq else ""


HASHTAGS = ["#Shorts", "#phậtpháp", "#lờiphậtdạy"]
CTA = "Bạn đã từng gặp chuyện này chưa? Kể mình nghe ở phần bình luận nhé."


def content_gate(r: dict) -> str | None:
    """PR8: None = nội dung plan/packaging khớp video đã render (hoặc video render bằng builder chưa khoá); chuỗi = lý do chặn.
    Tự gộp `packaging/<id>.json` nên đúng cả khi gọi trước/sau bước `r.update(sidecar)` của main()."""
    from tools.short.frozen_plan import upload_block_reason
    return upload_block_reason(OUT, r, packaging_dir=HERE / "packaging")


def description(r: dict) -> str:
    # Short v2 (04/10/2026): dòng đầu = câu trả lời một câu + hashtag có dấu (kiểu bài nguồn ngoài có
    # lượt đăng ký/1k view gấp đôi), thêm lời mời bình luận. Row cũ không có `insight` giữ khuôn cũ.
    if r.get("insight"):
        tags = r.get("hashtags") or HASHTAGS
        parts = [r["insight"] + " " + " ".join(tags), r.get("cta") or CTA]
    else:
        parts = [r["title"]]
    if r.get("source"):
        parts.append(r["source"])
    parts.append(DISCLAIMER)
    if (c := credits_for(r["id"], r)):
        parts.append(c)
    parts.append(music_cc(r["id"], r))
    if not r.get("insight"):
        parts.append("#Shorts")
    # YouTube từ chối mô tả có < > (400 invalidDescription, lô thay 26/10: "->" trong dòng nguồn làm trống khung vài phút).
    desc = "\n\n".join(parts).replace("->", "→").replace("<", "‹").replace(">", "›")
    return synthetic_media_description(desc, r.get("ai_faces") is True, r.get("ai_realistic") is True)


def skip_held(row: dict) -> bool:
    """Hàng plan (đã gộp packaging/<id>.json) có hold truthy thì không đăng, như upload_long."""
    return bool(row.get("hold"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--confirm", action="store_true", help="Đăng thật (mặc định chỉ in kế hoạch)")
    ap.add_argument("--day", default=None, help="Chỉ đăng 1 ngày, vd 2026-09-29")
    ap.add_argument("--only", default=None, help="Chỉ đăng các id liệt kê, cách nhau bằng dấu phẩy")
    ap.add_argument("--playlist", action="store_true", help="Tự thêm video vào playlist theo lane (mặc định tắt)")
    ap.add_argument("--seo-ok", action="store_true", help="Đăng dù cổng quảng cáo (seo_check.ad_lint) báo ERROR")
    args = ap.parse_args()

    rows = []
    for f in sorted(glob.glob(str(HERE / "plan_*.json"))):
        data = json.loads(Path(f).read_text(encoding="utf-8"))
        # Plan khuôn/chờ (dict, phần tử không có id) không phải danh sách bài -- bỏ qua thay vì KeyError (28–29/11).
        rows += [r for r in (data if isinstance(data, list) else []) if isinstance(r, dict) and r.get("id")]
    # 03/11: đóng gói Lead điền nằm ở packaging/<id>.json (builder sinh lại plan làm mất); trường sidecar thắng.
    for r in rows:
        side = HERE / "packaging" / f"{r['id']}.json"
        if side.exists():
            r.update(json.loads(side.read_text(encoding="utf-8")))
    if args.day:
        # Nhiều ngày một lần chạy (vd 2026-10-29,2026-10-30): dò khung giờ (search.list,
        # 100 lượt/ngày) chỉ một lần thay vì mỗi ngày một lần.
        days = set(args.day.split(","))
        rows = [r for r in rows if r["day"] in days]
    if args.only:
        want = set(args.only.split(","))
        rows = [r for r in rows if r["id"] in want]
    rows.sort(key=lambda r: (r["day"], r["slot"]))

    ledger = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {}
    # Bài đã đăng thì mp4 đã được dọn khỏi out/ -- chỉ xét bài chưa đăng.
    missing = [r["id"] for r in rows if r["id"] not in ledger and not skip_held(r) and not (OUT / f"{r['id']}.mp4").exists()]
    if missing:
        print(f"THIẾU {len(missing)} video chưa render: {', '.join(missing)}", file=sys.stderr)
        if args.confirm:
            return 1

    # Dò sâu MỌI khung đã có video trên kênh (kể cả video riêng tư của nguồn
    # đăng khác mà playlist bỏ sót) -- không đăng chồng lên khung nào.
    import hf_coverage
    taken = hf_coverage.occupied_slots(CREDS)
    mine_ids = set(ledger.values())
    print(f"  (đã dò {len(taken)} khung đang có video trên kênh)")

    n = 0
    would_post = 0
    for r in rows:
        from library.tools.lib import enforce_lane
        enforce_lane("bud", r.get("lane"))
        if r["id"] in ledger:
            print(f"  (đã đăng) {r['id']} -> {ledger[r['id']]}")
            continue
        if skip_held(r):
            print(f"  GIỮ {r['id']} -- {r['hold']} (plan hoặc packaging có hold: true, không đăng)")
            continue
        mp4 = OUT / f"{r['id']}.mp4"
        publish_at = f"{r['day']}T{r['slot']}:00Z"
        when = datetime.fromisoformat(publish_at.replace("Z", "+00:00"))
        if publish_at[:16] in taken:
            print(f"  (bỏ qua) {r['id']} {publish_at} -- khung này ĐÃ CÓ video trên kênh")
            continue
        if when - datetime.now(timezone.utc) < MIN_LEAD:
            print(f"  (bỏ qua) {r['id']} {publish_at} -- khung giờ đã qua hoặc quá sát")
            continue
        if ROLLING_GUARD and is_too_far(r, when):
            print(f"  (bỏ qua) {r['id']} {publish_at} -- BỎ QUA (quá 7 ngày)")
            continue
        size = mp4.stat().st_size / 1e6 if mp4.exists() else 0
        print(f'{"ĐĂNG " if args.confirm else "[DRY]"} {publish_at} | {r["style"]:11s} | '
              f'{size:5.1f}MB | {r["title"]}')
        playlist = None
        if args.playlist:
            sys.path.insert(0, str(ROOT / "tools/publish"))
            from playlist_apply import playlist_for_row
            playlist = playlist_for_row("bud", r)
            print(f"       playlist: {playlist['title'] if playlist else '(chưa ánh xạ lane)'}")
        # Cổng độ to (29/11): Short lệch quá 1,5 LU so với -14 LUFS thì không đăng (YouTube không nâng bài nhỏ).
        sys.path.insert(0, str(ROOT / "tools/publish"))
        from short_loudness import assert_ok as loud_ok
        loud = loud_ok(mp4) if mp4.exists() else None
        if loud:
            print(f"       CHẶN độ to: {loud}")
            if args.confirm:
                continue
        # Cổng nội dung (PR8, sự cố bud001c 29/11): render.json có content_sha1 mà plan/packaging hiện tại khác -> không đăng
        # tiêu đề/lời lệch video. Chưa có sha (builder cũ) thì giữ hành vi cũ.
        frozen = content_gate(r)
        if frozen:
            print(f"       CHẶN nội dung lệch video: {frozen}")
            if args.confirm:
                continue
        # Cổng quảng cáo (07/12, YouTube Help answer/6162278): tiêu đề / mô tả / chữ thumbnail có cụm hứa chữa bệnh,
        # xổ số - lô đề, tục tĩu, máu me -> không đăng; cùng danh sách với seo_check của Long. Vượt bằng --seo-ok.
        import seo_check  # noqa: PLC0415
        ad = seo_check.ad_lint(seo_check.ad_fields(r, description(r)))
        for i in ad:
            print(f"       quảng cáo {i['level']} {i['code']}: {i['message']}")
        if seo_check.ad_block_reason(ad) and not getattr(args, "seo_ok", False):
            print("       CHẶN quảng cáo: sửa chữ hoặc chạy lại với --seo-ok")
            if args.confirm:
                continue
        would_post += 1
        if not args.confirm:
            continue
        try:
            vid = upload_short(str(mp4), r["title"], description(r), r["tags"] + r.get("tags_vi", []), publish_at, CREDS, language="vi", channel="bud", lane=r.get("lane"), ai_faces=r.get("ai_faces") is True, ai_realistic=r.get("ai_realistic") is True)
        except QuotaExceededError:
            left = [x["id"] for x in rows if x["id"] not in ledger]
            print(f"\nHẾT QUOTA YouTube hôm nay -- dừng. Còn {len(left)} bài chờ: {', '.join(left)}")
            print("Quota reset lúc 00:00 giờ Thái Bình Dương; chạy lại lệnh này là đăng tiếp.")
            return 2
        ledger[r["id"]] = vid
        LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"   -> https://youtu.be/{vid}", flush=True)
        # 07/12: hồ sơ dấu vết sáng tạo (answer/1311392), như upload_long. Lỗi chỉ in: video đã lên và đã vào sổ.
        try:
            from tools.ops import creative_record  # noqa: PLC0415
            from youtube_upload import needs_ai_disclosure  # noqa: PLC0415
            rec = creative_record.write_safe(
                HERE.parent / "ops" / "creative", r, vid, channel="bud", publish_at=publish_at, plan_dir=HERE, kind="short",
                gates={"seo": {"issues": ad, "seo_ok_flag": bool(getattr(args, "seo_ok", False))},
                       "loudness": {"blocked_reason": loud}, "content": {"blocked_reason": frozen}},
                disclosure={"ai_faces": r.get("ai_faces"), "ai_realistic": r.get("ai_realistic"),
                            "contains_synthetic_media": needs_ai_disclosure(r)},
                log=lambda m: print(f"   !! {m}"))
            if rec:
                print(f"   -> hồ sơ sáng tạo: {rec}")
        except Exception as e:  # noqa: BLE001
            print(f"   !! ghi hồ sơ sáng tạo lỗi: {str(e)[:200]}")
        if playlist:
            from youtube_catalog import ensure_playlist_and_add
            ensure_playlist_and_add(CREDS, playlist["title"], vid, privacy_status="public", dry_run=False)
        n += 1
        time.sleep(2)
    print(f"\n{'Đã đăng' if args.confirm else 'Sẽ đăng'} {n if args.confirm else would_post} video.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
