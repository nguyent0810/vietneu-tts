"""Đọc kết quả Test & Compare (A/B) của YouTube Studio. CHỈ ĐỌC: không đổi trạng thái thử nghiệm nào.

    python -m webauto studio abresult <studio_cl|studio_mim|studio_ck> <video_id> [<video_id> ...] --out kq.json [--headed]

Mỗi video: mở trang chỉnh sửa, vào báo cáo thử nghiệm giống `abtest` (View test report, hoặc Experiments -> A/B test
-> Select), đọc chữ của hộp, phân tích, chụp ảnh, rồi Hủy/Đóng. Ghi JSON theo từng video kèm `raw_text` và ảnh để
Lead đối chiếu. Đọc không ra thì `status: "unknown"`, không đoán. Không tự ghi data/ab_log.json: lệnh in sẵn dòng
`python scripts/ab_log.py record ...` gợi ý cho video có kết quả rõ.

Các MẪU CHỮ dưới đây là GIẢ ĐỊNH (chưa đo trên báo cáo thật; abtest chỉ đo hộp thiết lập và dòng "Test running").
Lead chạy thử một video rồi chỉnh mẫu theo raw_text.
"""
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from . import auth, studio_abtest as ab

# Nút DUY NHẤT được bấm (khoá = tên trong code, giá trị = mô tả). Mọi nút khác (Save, Done, Apply, Set test,
# Continue, Stop test, Delete, Set as thumbnail...) bị `_press` từ chối bằng RuntimeError.
ALLOWED_CLICKS = {
    "old_ab_button": "#ab-test-button: nút A/B Testing cũ, chỉ mở hộp/báo cáo",
    "experiments": "Experiments: mở hộp Experiments",
    "select_ab": "#select-ab-test-button: mở thẻ A/B test",
    "view_report": "View test report: mở báo cáo thử nghiệm đã có",
    "cancel": "Cancel/Hủy: đóng hộp hỏi 'Start a new experiment?' mà không xoá gì",
    "close": "Close/Đóng (dấu x): đóng báo cáo",
}

STATUSES = ("running", "not_started", "winner", "tie", "inconclusive", "ended", "unknown")

# --- Mẫu chữ (GIẢ ĐỊNH, xem docstring) ---
CAPTCHA = re.compile(r"unusual traffic|not a robot|verify you are human|captcha|lưu lượng truy cập bất thường|"
                     r"xác minh bạn không phải là rô-?bốt", re.I)
S_NOT_STARTED = re.compile(r"Test hasn[’']t started|Test not started|Thử nghiệm chưa bắt đầu|Ineligible", re.I)
S_RUNNING = re.compile(r"Test running|Test in progress|Thử nghiệm đang chạy|Đang chạy thử nghiệm", re.I)
S_TIE = re.compile(r"performed (about )?the same|performed similarly|no (clear )?winner|similar performance|"
                   r"Test (result|complete)[^\n]*\bsame\b|hiệu quả tương đương|không có người chiến thắng|"
                   r"kết quả (tương tự|như nhau)|hoạt động tương tự", re.I)
S_INCONCLUSIVE = re.compile(r"inconclusive|not enough data|couldn[’']t (determine|find)|"
                            r"không đủ dữ liệu|không có kết luận|chưa có kết luận|không kết luận", re.I)
S_ENDED = re.compile(r"Test (complete|completed|ended|finished)|Thử nghiệm (đã )?(hoàn tất|kết thúc)|"
                     r"Experiment (complete|ended)", re.I)
# "Winner" kèm nhãn nhánh, vd "Winner: Thumbnail 2", "Thumbnail 2 won", "Thumbnail 2 là người chiến thắng"
_LAB = r"(?:Thumbnail|Title|Variant|Option|Hình thu nhỏ|Tiêu đề|Phương án)\s*(\d)"
S_WINNER = re.compile(rf"(?:Winner|Người chiến thắng)\s*[:\-–]?\s*{_LAB}|{_LAB}\s*(?:won|is the winner|thắng|"
                      rf"là người chiến thắng)|(?:Original|Bản gốc)\s*(?:won|thắng)", re.I)
S_WINNER_ORIG = re.compile(r"(?:Winner|Người chiến thắng)\s*[:\-–]?\s*(?:Original|Bản gốc)|"
                           r"(?:Original|Bản gốc)\s*(?:won|is the winner|thắng|là người chiến thắng)", re.I)
# Tỷ trọng thời lượng xem: nhãn nhánh rồi, trong ~80 ký tự (gồm cả xuống dòng), một số phần trăm
S_SHARE = re.compile(rf"{_LAB}[^\d%]{{0,80}}?(\d{{1,3}}(?:[.,]\d+)?)\s*%", re.I | re.S)
S_ORIG_SHARE = re.compile(r"(?:Original|Bản gốc)[^\d%]{0,80}?(\d{1,3}(?:[.,]\d+)?)\s*%", re.I | re.S)


def parse_report(text):
    """Hàm thuần: chữ của hộp/báo cáo -> {status, shares: {t1: %}, winner: 't2'|None}. Không ra thì status unknown.
    Thứ tự ưu tiên: đã có người thắng > như nhau > không kết luận > đã kết thúc (chưa rõ) > chưa bắt đầu > đang chạy."""
    t = text or ""
    shares = {}
    for m in S_SHARE.finditer(t):
        shares.setdefault(f"t{m.group(1)}", float(m.group(2).replace(",", ".")))
    m = S_ORIG_SHARE.search(t)
    if m:
        shares.setdefault("t1", float(m.group(1).replace(",", ".")))
    winner = None
    w = S_WINNER.search(t)
    if w:
        n = next((g for g in w.groups() if g), None)
        winner = f"t{n}" if n else "t1"
    elif S_WINNER_ORIG.search(t):
        winner = "t1"
    if CAPTCHA.search(t):
        status = "unknown"
    elif winner:
        status = "winner"
    elif S_TIE.search(t):
        status = "tie"
    elif S_INCONCLUSIVE.search(t):
        status = "inconclusive"
    elif S_ENDED.search(t):
        status = "ended"
    elif S_NOT_STARTED.search(t):
        status = "not_started"
    elif S_RUNNING.search(t):
        status = "running"
    else:
        status = "unknown"
    return {"status": status, "shares": shares, "winner": winner}


def is_blocked(url, text):
    """Trang đăng nhập hoặc captcha: dừng cả lượt."""
    return auth.url_is_login(url) or bool(CAPTCHA.search(text or ""))


def suggest_record(video, parsed):
    """Dòng ab_log record gợi ý, chỉ khi kết quả rõ (winner/tie/inconclusive); còn lại None."""
    st = parsed.get("status")
    shares = parsed.get("shares") or {}
    if st == "winner" and parsed.get("winner"):
        w = parsed["winner"]
        line = f"python scripts/ab_log.py record --video {video} --result win --winner {w}"
        if w in shares:
            line += f" --share {shares[w]:g}"
        return line
    if st == "tie":
        return f"python scripts/ab_log.py record --video {video} --result tie"
    if st == "inconclusive":
        return f"python scripts/ab_log.py record --video {video} --result none"
    return None


class Blocked(RuntimeError):
    """Gặp đăng nhập/captcha: dừng cả lượt."""


def _press(page, key, locator, clicks):
    """Cửa duy nhất để bấm: chỉ khoá trong ALLOWED_CLICKS."""
    if key not in ALLOWED_CLICKS:
        raise RuntimeError(f"nút không được phép bấm: {key!r}")
    locator.first.click()
    clicks.append(key)


def _dialog_text(page):
    dlg = page.locator("tp-yt-paper-dialog, ytcp-dialog, [role=dialog]").locator("visible=true")
    if dlg.count():
        return "\n".join(dlg.nth(i).inner_text() for i in range(dlg.count()))
    return page.locator("body").inner_text()


def _read_one(page, video, shots, clicks, wait=ab._wait):
    page.goto(f"https://studio.youtube.com/video/{video}/edit", wait_until="domcontentloaded")
    if is_blocked(page.url, ""):
        raise Blocked(f"trang đăng nhập: {video}")
    old = page.locator("#ab-test-button button").locator("visible=true")
    exp = page.get_by_role("button", name=ab.EXPERIMENTS).and_(page.locator(":not(#preview-button)")).locator("visible=true")
    rep = page.get_by_role("button", name=ab.REPORT_BTN).locator("visible=true")
    if not wait(lambda: old.count() > 0 or exp.count() > 0 or rep.count() > 0, 45):
        if is_blocked(page.url, page.locator("body").inner_text()):
            raise Blocked(f"đăng nhập/captcha: {video}")
        raise RuntimeError("không thấy nút A/B Testing, Experiments lẫn View test report")
    time.sleep(3)
    sel = page.locator(ab.SELECT_AB).locator("visible=true")
    opened = page.get_by_text(re.compile("|".join(r.pattern for r in (ab.DIALOG, ab.RUNNING, ab.PENDING, S_ENDED.pattern,
                                                                       S_TIE.pattern)))).locator("visible=true")
    if rep.count() and not old.count():
        _press(page, "view_report", rep, clicks)
        time.sleep(4)
    else:
        start = old if old.count() else exp
        for _ in range(4):
            if opened.count():
                break
            if not sel.count() and start.count():
                _press(page, "old_ab_button" if old.count() else "experiments", start, clicks)
                wait(lambda: sel.count() > 0 or opened.count() > 0, 8)
            time.sleep(2)
            if sel.count():
                _press(page, "select_ab", sel, clicks)
            wait(lambda: opened.count() > 0, 8)
    text = _dialog_text(page)
    if is_blocked(page.url, text):
        raise Blocked(f"đăng nhập/captcha: {video}")
    shot = shots / f"{video}_result.png"
    page.screenshot(path=str(shot))
    # đóng không lưu: hộp "Start a new experiment?" thì Hủy; còn lại dấu x hoặc rời trang ở video kế
    cancel = page.get_by_role("button", name=ab.CANCEL).locator("visible=true")
    close = page.locator(ab.CLOSE).locator("visible=true")
    if ab.is_pending(text) and cancel.count():
        _press(page, "cancel", cancel, clicks)
    elif close.count():
        _press(page, "close", close, clicks)
    return text, shot


def run_abresult(profile, videos, out, headless=True, shots=None, say=print):
    if not ab.PROFILE.fullmatch(profile or ""):
        raise ValueError(f"profile không hợp lệ: {profile!r}")
    bad = [v for v in videos if not ab.VIDEO_ID.fullmatch(v or "")]
    if bad or not videos:
        raise ValueError(f"video id không hợp lệ hoặc rỗng: {bad or videos}")
    ab.check_profile(profile)
    from playwright.sync_api import sync_playwright
    shots = Path(shots or Path("output") / "studio_abresult")
    shots.mkdir(parents=True, exist_ok=True)
    results, stopped = [], None
    with sync_playwright() as p:
        ctx = ab._context(p, profile, headless)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            for v in videos:
                clicks = []
                row = {"video_id": v, "status": "unknown", "winner": None, "shares": {}, "raw_text": "",
                       "screenshot": None, "error": None, "suggest": None, "clicks": clicks}
                try:
                    text, shot = _read_one(page, v, shots, clicks)
                    row.update(parse_report(text))
                    row["raw_text"], row["screenshot"] = text, str(shot)
                    row["suggest"] = suggest_record(v, row)
                except Blocked as e:
                    row["error"] = str(e)
                    results.append(row)
                    stopped = str(e)
                    break
                except Exception as e:  # một video lỗi: ghi lại, chạy tiếp
                    row["error"] = f"{type(e).__name__}: {e}"
                    try:
                        page.screenshot(path=str(shots / f"{v}_error.png"))
                        row["screenshot"] = str(shots / f"{v}_error.png")
                    except Exception:
                        pass
                results.append(row)
                say(f"{row['status']} {v}" + (f"  ({row['error']})" if row["error"] else ""))
        finally:
            ctx.close()
    doc = {"profile": profile, "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "stopped": stopped, "results": results}
    Path(out).write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in results:
        if r["suggest"]:
            say(r["suggest"])
    if stopped:
        say(f"DỪNG CẢ LƯỢT: {stopped}")
    return doc


def _cmd_abresult(args):
    doc = run_abresult(args.profile, args.videos, args.out, headless=not args.headed)
    if doc["stopped"]:
        raise SystemExit(2)


def add_parser(sub):
    p = sub.add_parser("abresult", help="CHỈ ĐỌC kết quả Test & Compare của các video, ghi JSON (không đổi gì trên Studio)")
    p.add_argument("profile", help="studio_cl | studio_mim | studio_ck (thư mục hồ sơ trong ~/.webauto_profiles)")
    p.add_argument("videos", nargs="+")
    p.add_argument("--out", required=True, help="file JSON kết quả")
    p.add_argument("--headed", action="store_true")
    p.set_defaults(func=_cmd_abresult)
