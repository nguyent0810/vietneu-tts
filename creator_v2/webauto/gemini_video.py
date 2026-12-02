"""Clip image-to-video bằng Gemini web (chế độ Videos, Gemini Omni) qua Playwright — nguồn clip thứ 2 sau Flow (PO 02/12/2026).

    python -m webauto gemini-video generate --image <khung đầu> --prompt "<chuyển động EN>" --out <clip.mp4>
        [--profile ~/creator_v2/gemini_profile] [--ratio 16:9|9:16] [--headless]

- Cần tài khoản Gemini có gói trả phí (Pro): tài khoản free không có "Create video". Hồ sơ mặc định là hồ sơ Pro
  đang dùng viết lời (`GEMINI_VIDEO_PROFILE` hoặc `--profile` để đổi; mỗi kênh một hồ sơ riêng nếu có nhiều tài khoản).
- Đo 02/12: khoảng 60 s ra clip 1280x720, 10 s, có tiếng, logo ✦ ở góc dưới phải. Hậu kỳ: bỏ tiếng, cắt 12,5% bên phải
  giữ 16:9 từ góc trên trái (logo nằm ngoài), phóng 1920x1080.
- Hết lượt trong ngày (gói Pro ~3 clip) -> exit 5 (`LIMIT_EXIT`) kèm câu Gemini báo, để luồng gọi chuyển sang nguồn khác.
"""
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

URL = "https://gemini.google.com/app"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
DEFAULT_PROFILE = Path(os.environ.get("GEMINI_VIDEO_PROFILE") or Path.home() / "creator_v2" / "gemini_profile")
LIMIT_EXIT = 5
# câu Gemini trả khi hết lượt / không tạo được video (không tạo clip nào)
# câu Gemini trả khi hết lượt (không tạo clip). Hẹp có chủ ý: lỗi tạm hay từ chối nội dung KHÔNG được coi là hết lượt.
LIMIT_RE = re.compile(r"(reached|hit) (your|the) (daily |video )?(limit|quota)|limit (for|on) (video|generations)|"
                      r"come back tomorrow|out of (video )?generations|no (more )?video generations left", re.I)
KEEP = 0.875  # phần giữ lại theo mỗi chiều: logo ✦ ở ~x 0.886–0.926, y 0.79–0.87 của khung


def crop_filter(w=1920, h=1080, keep=KEEP):
    """Bỏ phần phải/dưới chứa logo, giữ 16:9 từ góc trên trái, phóng lại w x h."""
    return (f"crop=trunc(iw*{keep}/2)*2:trunc(ih*{keep}/2)*2:0:0,"
            f"scale={w}:{h}:flags=lanczos,fps=30,format=yuv420p")


def finish_cmd(src, dst, vertical=False):
    w, h = (1080, 1920) if vertical else (1920, 1080)
    return ["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-an", "-vf", crop_filter(w, h),
            "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-movflags", "+faststart", str(dst)]


ERROR_RE = re.compile(r"something went wrong|couldn.t (create|generate)|unable to (create|generate)|"
                      r"can.t help with (that|this)|violat", re.I)
CHAT_URL = re.compile(r"/app/[0-9a-f]{8,}")


def is_limit(text):
    return bool(LIMIT_RE.search(text or ""))


def response_kind(text):
    """'limit' (hết lượt -> nguồn khác), 'error' (lỗi lần này: 02/12 'Something went wrong. Please try again
    later.'), hoặc None (đang tạo). Hết lượt xét trước: câu hết lượt cũng có thể chứa 'try again'."""
    t = text or ""
    if is_limit(t):
        return "limit"
    if ERROR_RE.search(t):
        return "error"
    return None


def video_prompt(prompt):
    return ("Animate the attached image as the first frame (image-to-video). " + prompt.strip().rstrip(".") +
            ". No text, no captions, no watermark.")


def _clear(page):
    for _ in range(3):
        bd = page.locator(".cdk-overlay-backdrop")
        if not bd.count():
            break
        bd.first.click(force=True)
        page.wait_for_timeout(500)


def _launch(p, profile, headless):
    if not Path(profile).is_dir():
        raise SystemExit(f"không thấy hồ sơ Gemini {profile} (đăng nhập: python -m webauto gemini-video login)")
    return p.chromium.launch_persistent_context(
        str(profile), channel="chrome", headless=headless, viewport={"width": 1400, "height": 900}, user_agent=UA,
        accept_downloads=True, args=["--disable-blink-features=AutomationControlled"])


def _video_mode(page, ratio):
    _clear(page)
    page.get_by_role("button", name="Upload & tools").click(timeout=15000)
    page.wait_for_timeout(1000)
    item = page.locator(".cdk-overlay-container [role=menuitemcheckbox]", has_text="Create video").first
    if not item.count():  # tài khoản free: không có công cụ video
        print("[gemini-video] tài khoản này không có 'Create video' (gói free?) -> coi như hết lượt", file=sys.stderr)
        raise SystemExit(LIMIT_EXIT)
    if item.get_attribute("aria-disabled") == "true":
        # 02/12 đo: Pro ~5 clip/ngày; hết lượt thì mục "Create video" mờ (aria-disabled), không có câu báo
        print("[gemini-video] hết lượt: mục 'Create video' bị khoá (aria-disabled)", file=sys.stderr)
        raise SystemExit(LIMIT_EXIT)
    item.click(timeout=10000)
    page.wait_for_timeout(1500)
    intro = page.get_by_role("button", name="Try it")  # hộp giới thiệu "Create videos with Gemini Omni" lần đầu
    if intro.count():
        intro.first.click()
        page.wait_for_timeout(1000)
    _clear(page)
    if not page.get_by_role("button", name="Deselect Videos").count():
        raise RuntimeError("Gemini: không bật được chế độ Videos (tài khoản free không có Create video)")
    want = "Portrait" if ratio == "9:16" else "Landscape"
    chip = page.get_by_role("button", name=re.compile(r"^Aspect ratio"))
    if chip.count() and want not in (chip.first.get_attribute("aria-label") or ""):
        chip.first.click()
        page.wait_for_timeout(800)
        page.locator(".cdk-overlay-container").get_by_text(re.compile(want)).first.click()
        page.wait_for_timeout(800)


def _attach(page, image):
    page.get_by_role("button", name="Upload & tools").click(timeout=10000)
    page.wait_for_timeout(1000)
    with page.expect_file_chooser(timeout=30000) as fc:
        page.locator(".cdk-overlay-container").get_by_text("Upload files", exact=True).click()
        page.wait_for_timeout(1500)
        agree = page.get_by_role("button", name="Agree")  # lần đầu: "Creating content from images and files"
        if agree.count():
            agree.first.click()
    fc.value.set_files(str(Path(image).resolve()))
    for _ in range(30):  # ảnh hiện thành thẻ xem trước trong ô soạn
        page.wait_for_timeout(1000)
        if page.locator("uploader-file-preview, [data-test-id*='file-preview'], img[src^='blob:']").count():
            return
    raise RuntimeError(f"Gemini: không đính được ảnh {image}")


def generate(image, prompt, out, profile=DEFAULT_PROFILE, ratio="16:9", headless=True, timeout_s=600):
    """Một clip; trả đường dẫn clip đã hậu kỳ. Hết lượt -> SystemExit(LIMIT_EXIT)."""
    from playwright.sync_api import sync_playwright
    out = Path(out)
    raw = out.with_name(out.stem + ".gemini_raw.mp4")
    with sync_playwright() as p:
        ctx = _launch(p, profile, headless)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(URL)
            page.wait_for_timeout(5000)
            _video_mode(page, ratio)
            _attach(page, image)
            box = page.locator("rich-textarea div[contenteditable=true], div[contenteditable=true][role=textbox]").first
            box.click()
            page.keyboard.insert_text(video_prompt(prompt))
            page.wait_for_timeout(800)
            page.get_by_role("button", name=re.compile(r"^Send")).first.click(timeout=10000)
            t0, text = time.time(), ""
            while time.time() - t0 < timeout_s:
                page.wait_for_timeout(5000)
                if not CHAT_URL.search(page.url):  # chat mới mở ở /app/<id> sau khi gửi
                    continue
                resp = page.locator("model-response")
                if not resp.count():
                    continue
                last = resp.last
                text = last.inner_text() or ""
                if last.locator("video").count() and last.get_by_role("button", name="Download video").count():
                    break
                kind = response_kind(text)
                if kind == "limit":
                    print(f"[gemini-video] hết lượt: {text.strip()[:200]}", file=sys.stderr)
                    raise SystemExit(LIMIT_EXIT)
                if kind == "error":
                    raise RuntimeError(f"Gemini báo lỗi: {text.strip()[:160]}")
            else:
                raise TimeoutError(f"Gemini: quá {timeout_s}s chưa ra video ({text.strip()[:120]})")
            last = page.locator("model-response").last
            last.hover(force=True)
            with page.expect_download(timeout=180000) as dl:
                last.get_by_role("button", name="Download video").first.click(force=True)
            out.parent.mkdir(parents=True, exist_ok=True)
            dl.value.save_as(str(raw))
            print(f"[gemini-video] tải {dl.value.suggested_filename} sau {int(time.time() - t0)} s; chat {page.url}")
        except Exception:  # SystemExit (hết lượt) không cần ảnh
            try:  # ảnh màn hình lúc hỏng, cạnh file đích, để xem Gemini đang hiện gì
                out.parent.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(out.with_name(out.stem + ".gemini_fail.png")))
            except Exception:
                pass
            raise
        finally:
            ctx.close()
    tmp = out.with_name(out.stem + ".tmp.mp4")
    try:
        subprocess.run(finish_cmd(raw, tmp, ratio == "9:16"), check=True)
        os.replace(tmp, out)
    finally:
        tmp.unlink(missing_ok=True)
        raw.unlink(missing_ok=True)
    return out


def login(profile=DEFAULT_PROFILE):
    """Mở Gemini có cửa sổ để đăng nhập tài khoản Pro vào hồ sơ; đóng cửa sổ là xong."""
    from playwright.sync_api import sync_playwright
    Path(profile).mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx = _launch(p, profile, False)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(URL)
        try:
            page.wait_for_event("close", timeout=1_200_000)
        except Exception:
            pass
        ctx.close()


def add_parser(sub):
    g = sub.add_parser("gemini-video", help="clip image-to-video bằng Gemini web (gói Pro)")
    gs = g.add_subparsers(dest="action", required=True)
    lg = gs.add_parser("login", help="đăng nhập tài khoản Gemini Pro vào hồ sơ")
    lg.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    lg.set_defaults(func=lambda a: login(a.profile) or 0)
    gen = gs.add_parser("generate", help="một clip từ ảnh khung đầu")
    gen.add_argument("--image", required=True, type=Path)
    gen.add_argument("--prompt", required=True)
    gen.add_argument("--out", required=True, type=Path)
    gen.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    gen.add_argument("--ratio", choices=["16:9", "9:16"], default="16:9")
    gen.add_argument("--headless", action="store_true")
    gen.add_argument("--timeout", type=int, default=600)
    gen.set_defaults(func=_run_generate)


def _run_generate(a):
    if not a.image.is_file():
        raise SystemExit(f"không thấy ảnh {a.image}")
    if not shutil.which("ffmpeg"):
        raise SystemExit("cần ffmpeg")
    out = generate(a.image, a.prompt, a.out, a.profile, a.ratio, a.headless, a.timeout)
    print(f"OK {out}")
    return 0
