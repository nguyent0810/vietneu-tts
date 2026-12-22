"""A/B thumbnail (Test & Compare) trên YouTube Studio bằng Playwright, hồ sơ Chrome đăng nhập sẵn.

    python -m webauto studio abtest <profile> <video_id> <thumb2.jpg> [thumb3.jpg]          # chạy thử: điền, chụp, đóng không lưu
    python -m webauto studio abtest <profile> <video_id> <thumb2.jpg> [thumb3.jpg] --go     # Set test + Save + đọc lại
    ... --replace-pending                                                                    # thay bài thử chưa chạy của video hẹn giờ
    python -m webauto studio abtest-login <profile>                                         # mở cửa sổ để đăng nhập 1 lần

Hồ sơ ở ~/.webauto_profiles/<profile> (Lead 01/12/2026: `studio` = Phong Thuỷ, `studio_bud` = Phật Giáo; mỗi kênh
một hồ sơ, không chuyển tài khoản). Đo trên Studio thật 01/12/2026:
- 17/12/2026 Studio đổi giao diện: #ab-test-button bị ẩn; vào bằng nút "Experiments" -> "A/B test" Select
  (#select-ab-test-button), sau đó hộp A/B y như cũ (chip, ô Add title n, #set-test-button). Giữ nút cũ làm dự phòng.
- Nút #ab-test-button -> chip "Thumbnail only" / "Chỉ hình thu nhỏ" (giao diện theo ngôn ngữ tài khoản).
- Ô trống "Add thumbnail" / "Thêm hình thu nhỏ": bấm rồi bắt hộp chọn file (không đoán thứ tự input[type=file]:
  ô 0 là trình sửa thumbnail chính, ô 1 là thumbnail 1 của hộp A/B -> gắn nhầm là thay bản đang chạy).
- "Set test" / "Thiết lập thử nghiệm" chỉ nạp vào trang; PHẢI bấm #save, không thì thử nghiệm mất khi rời trang.
- Headless chạy được nếu đặt user-agent Chrome thường (UA "HeadlessChrome" -> Studio không dựng giao diện).
Thumbnail 1 luôn là bản đang chạy; công cụ không đổi thumbnail chính.
"""
import re
import time
from pathlib import Path

PROFILES = Path.home() / ".webauto_profiles"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/143.0.0.0 Safari/537.36")
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
PROFILE = re.compile(r"^[A-Za-z0-9_-]+$")
DIALOG = re.compile(r"Test and compare your thumbnails|Thử nghiệm và so sánh hình thu nhỏ")
THUMB_ONLY = re.compile(r"^(Thumbnail only|Chỉ hình thu nhỏ)$")
TITLE_ONLY = re.compile(r"^(Title only|Chỉ tiêu đề)$")
BOTH = re.compile(r"^(Title and thumbnail|Tiêu đề và hình thu nhỏ)$")
ADD = re.compile(r"^(Add thumbnail|Thêm hình thu nhỏ)$")
# video hẹn giờ/riêng tư: thử nghiệm đã lưu nhưng "chưa bắt đầu" tới khi video công khai
RUNNING = re.compile(r"Test running|Thử nghiệm đang chạy|Test hasn[’']t started|Test not started|Thử nghiệm chưa bắt đầu")
# chỉ khớp bài thử ĐÃ ĐẶT NHƯNG CHƯA CHẠY (video hẹn giờ): chưa có số liệu nên thay được
NOT_STARTED = re.compile(r"Test hasn[’']t started|Test not started|Thử nghiệm chưa bắt đầu")
NEW_TEST = re.compile(r"^(New test|Thử nghiệm mới)$")   # video đã có thử nghiệm KẾT THÚC: Studio mở báo cáo cũ trước
CONFIRM_NEW = re.compile(r"^(Continue|Tiếp tục)$")   # "Bắt đầu thử nghiệm mới? … sẽ xoá thử nghiệm hiện tại"
CANCEL = re.compile(r"^(Cancel|Huỷ|Hủy)$")
# Studio tiếng Anh, video hẹn giờ có thử nghiệm chưa bắt đầu: bấm A/B Testing hiện ngay hộp
# "Start a new experiment? This deletes your current experiment." thay cho báo cáo.
PENDING = re.compile(r"Start a new experiment\?|Bắt đầu thử nghiệm mới\?")
CLOSE = '[aria-label="Close"], [aria-label="Đóng"]'
# Giao diện mới (17/12/2026): nút #ab-test-button vẫn còn trong DOM nhưng ẨN. Mục "Titles and thumbnails" có nút
# "Experiments" -> hộp "Experiments" có 2 thẻ (Dynamic Thumbnails, A/B test); #select-ab-test-button mở hộp A/B cũ.
EXPERIMENTS = re.compile(r"^(Experiments|Thử nghiệm)$")
# Sau khi lưu thử nghiệm (17/12): "Experiments" đổi thành "View test report" (video hẹn giờ: thẻ ghi "Ineligible").
REPORT_BTN = re.compile(r"^(View test report|Xem báo cáo thử nghiệm)$")
SELECT_AB = "#select-ab-test-button button"


def title_box(n):
    """Ô nhập tiêu đề thứ n trong hộp A/B (đo 01/12: contenteditable aria-label "Add title n" / "Thêm tiêu đề n")."""
    return f'[contenteditable=true][aria-label="Add title {n}"], [contenteditable=true][aria-label="Thêm tiêu đề {n}"]'


def check_titles(titles):
    raw = list(titles or ())
    if any(t is None for t in raw):
        raise ValueError("tiêu đề không được rỗng")
    out = [str(t).strip() for t in raw]
    if len(out) > 2:
        raise ValueError("tối đa 2 tiêu đề thử (ô 2 và 3); ô 1 luôn là tiêu đề đang chạy")
    for t in out:
        if not t or len(t) > 100 or "<" in t or ">" in t or "\n" in t or "\r" in t:
            raise ValueError(f"tiêu đề rỗng, > 100 ký tự, xuống dòng hoặc có < >: {t!r}")
    if len(set(out)) != len(out):
        raise ValueError("hai tiêu đề thử giống hệt nhau")
    return out


def mode_for(n_files, n_titles):
    """Chip Studio: chỉ thumbnail / chỉ tiêu đề / cả hai (cả hai thì mỗi ô một cặp, số lượng phải bằng nhau)."""
    if n_files and n_titles:
        if n_files != n_titles:
            raise ValueError("thử cả tiêu đề và thumbnail thì số tiêu đề phải bằng số thumbnail")
        return "both"
    if n_titles:
        return "title"
    if n_files:
        return "thumb"
    raise ValueError("cần ít nhất 1 thumbnail hoặc 1 tiêu đề thử")


def check_args(profile, video, files, titles=()):
    """Kiểm đầu vào trước khi mở trình duyệt; trả danh sách Path tuyệt đối."""
    if not PROFILE.fullmatch(profile or ""):
        raise ValueError(f"profile không hợp lệ: {profile!r}")
    if not VIDEO_ID.fullmatch(video or ""):
        raise ValueError(f"video id không hợp lệ: {video!r}")
    mode_for(len(files), len(check_titles(titles)))
    if len(files) > 2:
        raise ValueError("cần 1 hoặc 2 thumbnail thử (ô 2 và 3); ô 1 luôn là bản đang chạy")
    out = []
    for f in files:
        p = Path(f).expanduser().resolve()
        if not p.is_file() or p.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            raise ValueError(f"thumbnail không tồn tại hoặc sai định dạng: {f}")
        if p.stat().st_size == 0:
            raise ValueError(f"thumbnail rỗng: {f}")
        if p.stat().st_size > 2 * 1024 * 1024:
            raise ValueError(f"thumbnail > 2 MB (YouTube từ chối): {f}")
        out.append(p)
    if len({p.read_bytes() for p in out}) != len(out):
        raise ValueError("hai thumbnail thử giống hệt nhau")
    return out


def is_running(text):
    return bool(RUNNING.search(text or ""))


def check_profile(profile):
    d = PROFILES / profile
    if not d.is_dir():
        raise ValueError(f"chưa có hồ sơ {d}: chạy `webauto studio abtest-login {profile}` trước")
    return d


def _wait(cond, timeout=20.0, step=0.5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(step)
    return bool(cond())  # lần kiểm cuối đúng lúc hết giờ


def _running_shown(page, timeout=6.0):
    """Chỉ tin dòng 'Test running' đang HIỆN (báo cáo A/B), không quét chữ toàn trang."""
    loc = page.get_by_text(RUNNING).locator("visible=true")
    return _wait(lambda: loc.count() > 0, timeout)


def is_not_started(text):
    return bool(NOT_STARTED.search(text or ""))


def is_pending(text):
    return bool(PENDING.search(text or ""))


def _pending_shown(page, timeout=3.0):
    """Hộp hỏi xoá thử nghiệm hiện ra NGAY khi bấm A/B = đã có thử nghiệm (chưa bắt đầu). Bấm Huỷ để giữ."""
    loc = page.get_by_text(PENDING).locator("visible=true")
    if not _wait(lambda: loc.count() > 0, timeout):
        return False
    page.get_by_role("button", name=CANCEL).locator("visible=true").first.click()
    return True


def _close(page):
    btn = page.locator(CLOSE).locator("visible=true")
    if btn.count():
        btn.first.click()
    else:
        page.keyboard.press("Escape")


def _context(p, profile, headless):
    return p.chromium.launch_persistent_context(
        str(PROFILES / profile), channel="chrome", headless=headless, user_agent=UA,
        viewport={"width": 1400, "height": 950}, args=["--disable-blink-features=AutomationControlled"])


def _visible(locator):
    return locator.locator("visible=true").first


def _open_ab(page, timeout=45.0):
    """Trả "report" nếu video đã có thử nghiệm (nút View test report), không thì None. Mở hộp A/B: nút cũ #ab-test-button nếu đang hiện, không thì Experiments -> thẻ "A/B test" -> Select."""
    old = page.locator("#ab-test-button button").locator("visible=true")
    exp = page.get_by_role("button", name=EXPERIMENTS).and_(page.locator(":not(#preview-button)")).locator("visible=true")
    rep = page.get_by_role("button", name=REPORT_BTN).locator("visible=true")
    if not _wait(lambda: old.count() > 0 or exp.count() > 0 or rep.count() > 0, timeout):
        raise RuntimeError("không thấy nút A/B Testing cũ, Experiments lẫn View test report (Studio đổi giao diện?)")
    time.sleep(3)
    # đã có thử nghiệm: không bấm gì thêm. Chú ý: ảnh ghép thumbnail (#preview-button) cũng mang aria-label
    # "Experiments" nên không được dùng sự có mặt của "Experiments" để loại nhánh này.
    if rep.count() and not old.count():
        return "report"
    # 22/12: nút cũ hiện lại nhưng có lúc mở màn "Chọn" như Experiments, nên cả hai đi chung vòng chờ dưới
    start = old if old.count() else exp
    sel = page.locator(SELECT_AB).locator("visible=true")
    # hộp A/B, báo cáo bài thử cũ, hoặc hộp hỏi xoá bài chưa chạy: một trong ba là đã mở xong
    opened = page.get_by_text(re.compile("|".join(r.pattern for r in (DIALOG, RUNNING, PENDING)))).locator("visible=true")
    # Studio vẽ lại hộp ngay sau khi mở nên cú bấm có thể rơi vào khoảng trống (22/12): chỉ dừng khi THẤY hộp,
    # không suy ra từ việc nút "Chọn" biến mất.
    for _ in range(4):
        if opened.count():
            break
        if not sel.count() and start.count():
            start.first.click()
            _wait(lambda: sel.count() > 0 or opened.count() > 0, 8)
        time.sleep(2)
        if sel.count():
            sel.first.click()
        _wait(lambda: opened.count() > 0, 8)
    return None


def run_abtest(profile, video, files, go=False, headless=True, shots=None, titles=(), replace_pending=False):
    """Trả "running" (đã có thử nghiệm, không làm gì), "dry" (điền xong, đóng không lưu) hoặc "set".
    replace_pending: thay bài thử đã đặt nhưng CHƯA CHẠY; bài đang chạy vẫn trả "running"."""
    paths = check_args(profile, video, files, titles)
    titles = check_titles(titles)
    mode = mode_for(len(paths), len(titles))
    chip = {"thumb": THUMB_ONLY, "title": TITLE_ONLY, "both": BOTH}[mode]
    check_profile(profile)
    from playwright.sync_api import sync_playwright
    shots = Path(shots or Path("output") / "studio_abtest")
    shots.mkdir(parents=True, exist_ok=True)

    def shot(page, tag):
        page.screenshot(path=str(shots / f"{video}_{tag}.png"))

    with sync_playwright() as p:
        ctx = _context(p, profile, headless)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(f"https://studio.youtube.com/video/{video}/edit", wait_until="domcontentloaded")
            if _open_ab(page) == "report":
                if not replace_pending:
                    shot(page, "already")
                    return "running"
                _visible(page.get_by_role("button", name=REPORT_BTN)).click()
            time.sleep(4)
            pending = False
            if replace_pending:
                # chỉ đi tiếp khi Studio ghi rõ bài thử chưa bắt đầu
                pending = _wait(lambda: page.get_by_text(NOT_STARTED).locator("visible=true").count() > 0, 10) or _pending_shown(page)
            if pending:
                shot(page, "pending")
            elif _running_shown(page):
                shot(page, "already")
                return "running"
            if not pending and _pending_shown(page):
                shot(page, "already")
                return "running"
            new = page.get_by_role("button", name=NEW_TEST).locator("visible=true")
            if new.count() or pending:
                shot(page, "report")
                if new.count():     # không có nút: Studio đã mở thẳng hộp hỏi "Start a new experiment?"
                    new.first.click()
                    time.sleep(3)
                ok = page.get_by_role("button", name=CONFIRM_NEW).locator("visible=true")
                if ok.count():
                    shot(page, "confirm_new")
                    if not go:   # chạy thử không được xoá báo cáo thử nghiệm cũ
                        page.get_by_role("button", name=CANCEL).locator("visible=true").first.click()
                        return "old-test"
                    ok.first.click()
                    time.sleep(3)
                    # Studio xoá bài cũ rồi quay về trang chi tiết, lớp phủ còn che nút: tải lại rồi mở hộp mới
                    if not page.get_by_text(DIALOG).locator("visible=true").count():
                        page.reload(wait_until="domcontentloaded")
                        _open_ab(page)
            try:
                _visible(page.get_by_text(DIALOG)).wait_for(timeout=20000)
            except Exception:
                shot(page, "no_dialog")     # có ảnh để biết Studio đang ở màn nào
                raise
            _visible(page.get_by_text(chip)).click()
            time.sleep(1.5)
            for i, t in enumerate(titles):
                box = _visible(page.locator(title_box(i + 2)))
                box.wait_for(timeout=15000)
                box.click()
                page.keyboard.press("Meta+A")   # ô còn chữ cũ thì xoá trước, không ghép nối
                page.keyboard.press("Backspace")
                page.keyboard.type(t, delay=5)
                if not _wait(lambda: box.inner_text().strip() == t, 10):
                    raise RuntimeError(f"ô tiêu đề {i + 2} không khớp: {box.inner_text().strip()!r}")
            adds = page.get_by_text(ADD).locator("visible=true")
            for path in paths:
                before = adds.count()
                if before == 0:
                    raise RuntimeError("không còn ô 'Add thumbnail' trống")
                with page.expect_file_chooser(timeout=15000) as fc:
                    adds.first.click()
                fc.value.set_files(str(path))
                # chờ ô vừa chọn nhận ảnh (bớt một ô trống) rồi mới tải ảnh kế: không ghi đè cùng một ô
                if not _wait(lambda: adds.count() < before, 30):
                    raise RuntimeError(f"ô thumbnail chưa nhận {path.name} sau 30 s")
            shot(page, "filled")
            set_test = _visible(page.locator("#set-test-button button"))
            # ô vừa nhận ảnh còn "Đang tải lên…": nút Set test chỉ bật khi tải xong (01/12: 2 MB mất > 4 s)
            if not _wait(set_test.is_enabled, 90):
                raise RuntimeError("Set test vẫn khoá sau khi tải thumbnail (xem ảnh filled)")
            shot(page, "ready")
            if not go:
                _close(page)
                return "dry"
            set_test.click()
            time.sleep(4)
            save = page.locator("#save button").first
            if not save.is_enabled():
                raise RuntimeError("Set test xong nhưng nút Save không bật")
            save.click()
            # chỉ tải lại khi Studio đã lưu xong (Save khoá lại); tải lại sớm là mất thử nghiệm
            if not _wait(lambda: not save.is_enabled(), 30):
                raise RuntimeError("Save chưa xong sau 30 s")
            time.sleep(2)
            page.reload()
            reported = _open_ab(page) == "report"
            time.sleep(5)
            shot(page, "verify")
            if not (reported or _running_shown(page, 15) or _pending_shown(page)):
                raise RuntimeError("Đã Save nhưng mở lại không thấy thử nghiệm đang chạy (xem ảnh verify)")
            return "set"
        finally:
            ctx.close()


def login(profile):
    """Mở cửa sổ có giao diện để chủ kênh đăng nhập; đóng cửa sổ là lưu."""
    from playwright.sync_api import sync_playwright
    if not PROFILE.fullmatch(profile or ""):
        raise ValueError(f"profile không hợp lệ: {profile!r}")
    (PROFILES / profile).mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx = _context(p, profile, headless=False)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto("https://studio.youtube.com/")
            page.wait_for_event("close", timeout=0)
        finally:
            ctx.close()


def cli_titles(title2, title3):
    """--title3 cần --title2 (ô 3 không được dồn sang ô 2); chuỗi rỗng là lỗi, không bỏ qua im lặng."""
    if title3 is not None and title2 is None:
        raise ValueError("có --title3 thì phải có --title2")
    out = [t for t in (title2, title3) if t is not None]
    if any(not t.strip() for t in out):
        raise ValueError("--title2/--title3 không được rỗng")
    return out


def _cmd_abtest(args):
    titles = cli_titles(args.title2, args.title3)
    state = run_abtest(args.profile, args.video, args.thumbs, go=args.go, headless=not args.headed, titles=titles,
                       replace_pending=args.replace_pending)
    print(f"{state} {args.video}")


def _cmd_login(args):
    login(args.profile)


def add_parser(sub):
    p = sub.add_parser("abtest", help="A/B thumbnail (Test & Compare) cho một video; mặc định chạy thử không lưu")
    p.add_argument("profile", help="thư mục hồ sơ trong ~/.webauto_profiles (vd studio, studio_bud)")
    p.add_argument("video")
    p.add_argument("thumbs", nargs="*", help="0–2 ảnh cho ô thumbnail 2 và 3")
    p.add_argument("--title2", help="tiêu đề thử ô 2 (thử tiêu đề, hoặc cặp với thumbnail 1 khi có thumbnail)")
    p.add_argument("--title3", help="tiêu đề thử ô 3")
    p.add_argument("--go", action="store_true", help="bấm Set test + Save (mặc định chỉ điền rồi đóng)")
    p.add_argument("--headed", action="store_true", help="hiện cửa sổ (mặc định headless)")
    p.add_argument("--replace-pending", action="store_true",
                   help="thay bài thử đã đặt nhưng CHƯA CHẠY (video hẹn giờ); bài đang chạy vẫn bị từ chối")
    p.set_defaults(func=_cmd_abtest)
    lg = sub.add_parser("abtest-login", help="mở cửa sổ để đăng nhập hồ sơ Studio một lần")
    lg.add_argument("profile")
    lg.set_defaults(func=_cmd_login)
