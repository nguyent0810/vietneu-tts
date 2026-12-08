"""Google Flow (flow.google.com): generate images or videos (text-to-video, image-to-video) and download them.

Drives a Playwright persistent Chrome profile kept in ~/.webauto/profiles/flow (log in once with
`webauto flow login`). Google does not challenge it, unlike chatgpt.com.

On a server (no window to sign in, no Google Chrome on Linux ARM) export the session from a signed-in
profile with `webauto flow export-session` and pass it with `--session` (or WEBAUTO_FLOW_SESSION).

Selectors are English-UI selectors; the dedicated profile keeps Flow in English. Flow has no public
API, so these selectors are the fragile part: when the UI changes, fix them here.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

from . import auth
from .common import default_out, parse_prompts, profile_dir, slug

FLOW_URL = "https://flow.google.com/"
EDITOR = "flow-rich-text-editor div[role=textbox]"
GENERATE = "flow-generate-icon-button button"
SETTINGS = "button[aria-label='Settings trigger']"
DEFAULT_MODEL = {"image": "Nano Banana Pro", "video": "Omni 1.2 Flash"}
NEW_PROJECT = re.compile("Dự án mới|New project")
VIDEO_DONE = "flow-video-tile img[alt='Generated video thumbnail']"
VIDEO_FAILED = "failed to generate"
# 30/11/2026: Nano Banana Pro hết lượt trong ngày -> chat báo "You've reached your daily limit" và không ra ảnh
# nào; cả 24 prompt còn lại FAIL. Gặp câu này thì đổi sang model dự phòng và làm lại đúng prompt đó.
LIMIT_RE = re.compile(r"reached your (daily |usage )?limit|(daily|usage) limit (has been )?reached|"
                      r"exceeded your (daily |usage )?(limit|quota)|not enough credits|out of credits", re.I)
# Chủ kênh 30/11/2026: ảnh chỉ dùng Nano Banana Pro (chất lượng tốt nhất), không tự hạ model khi hết lượt.
# Đổi model chỉ khi gọi rõ --fallback-model (tên đúng như panel Flow: "Nano Banana 2.1", "Nano Banana 2 Lite").
IMAGE_FALLBACK_MODELS = ()


LIMIT_EXIT = 75   # distinct exit code: model usage limit hit and --wait-limit 0 (chains: scripts/ai_images.py reacts)


class LimitReached(SystemExit):
    """Model ảnh hết lượt (ngày / gói): dừng cả lô, không đánh FAIL từng prompt còn lại."""
# 30/11/2026: Flow chặn clip mở đầu Nguyễn Trãi ("might violate our policies") ba lần dù prompt vô hại.
POLICY_RE = re.compile(r"violate our policies|harmful content", re.I)


def next_fallback_model(current, fallbacks):
    """Model dự phòng kế tiếp sau `current` (None = model mặc định), hoặc None khi đã hết."""
    chain = [m for m in fallbacks if m]
    if not chain:
        return None
    cur = (current or "").strip().lower()
    names = [m.lower() for m in chain]
    if cur in names:
        i = names.index(cur) + 1
        return chain[i] if i < len(chain) else None
    return chain[0]


def limit_reached(page):
    """Chat Flow đang báo hết lượt dùng model (ngày / gói)."""
    try:
        return page.get_by_text(LIMIT_RE).count() > 0
    except Exception:
        return False


def is_policy_block(message):
    return bool(POLICY_RE.search(str(message or "")))


def still_clip(frame, dst, duration=8, fps=30):
    """Clip 1080p đẩy máy chậm từ ảnh tĩnh: thay cho shot Flow bị chặn, để chuỗi dựng vẫn đi tiếp."""
    import subprocess
    frames = int(duration * fps)
    vf = (f"scale=3840:2160:force_original_aspect_ratio=increase,crop=3840:2160,"
          f"zoompan=z='min(1+0.10*on/{frames},1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
          f":d={frames}:s=1920x1080:fps={fps},format=yuv420p")
    dst = Path(dst)
    part = dst.with_name(dst.stem + ".part.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(frame), "-vf", vf, "-frames:v", str(frames),
                    "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-an", str(part)], check=True, timeout=600)
    os.replace(part, dst)
    return dst
IMAGE_TILE = "flow-grid-tile-container"
# Image tile menu > Download offers 1K (original, = the tile's preview src), 2K and 4K (upscaled).
# 2K is free on this account (0 credits, ~15 s) but only works with a Chrome window: headless,
# Flow answers "Upscaling failed!" (its reCAPTCHA check). 4K needs a higher plan ("Upgrade").
# Agent-session UI (30/11/2026): same tile and menu. The preview src is a 1376 px webp with an "AI"
# pill in the corner; the 2K download is a 2752 px file with a large sparkle (see imagefix).
IMAGE_SIZES = ("1K", "2K")


# Google Chrome has no Linux ARM build; Playwright's own Chromium works for Flow there
CHANNEL = None if sys.platform.startswith("linux") else "chrome"
ARGS = ["--disable-blink-features=AutomationControlled"]
VIEWPORT = {"width": 1400, "height": 900}


def session_file(session=None):
    s = session or os.environ.get("WEBAUTO_FLOW_SESSION")
    return Path(s).expanduser() if s else None


def launch(p, headless=False, session=None):
    """Persistent profile, or a fresh context loaded from an exported session file. The browser behind a
    session context closes when sync_playwright() exits."""
    state = session_file(session)
    if state:
        if not state.exists():
            raise SystemExit(f"session file not found: {state} (make it with `webauto flow export-session`)")
        browser = p.chromium.launch(channel=CHANNEL, headless=headless, args=ARGS)
        return browser.new_context(storage_state=str(state), viewport=VIEWPORT, accept_downloads=True)
    return p.chromium.launch_persistent_context(
        str(profile_dir("flow")), channel=CHANNEL, headless=headless, accept_downloads=True,
        viewport=VIEWPORT, args=ARGS)


def close_context(ctx, page=None):
    """Close the browser, leaving the project page first. Measured 30/11/2026 on Windows: `ctx.close()`
    on an open agent-session project took 6 to 12+ minutes to return (Chrome itself was gone at
    once, the Playwright driver kept waiting); from about:blank it took 40-130 seconds. Still slow:
    the files are already saved when this runs."""
    if page is not None:
        try:
            page.goto("about:blank", timeout=10000)
        except Exception:
            pass
    ctx.close()


def login():
    """Open the profile so the owner can sign in to Google. Close the whole Chrome window when done:
    a Chrome left running keeps the profile locked and the next run cannot start."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        ctx = launch(p)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(FLOW_URL)
        print("Sign in to Google in the opened window, then close it.")
        page.wait_for_event("close", timeout=0)
        close_context(ctx)


def export_session(out):
    """Write the signed-in profile's cookies + storage to `out` (owner-only) for `--session` elsewhere.
    The file signs in as you: keep it private, never commit it."""
    from playwright.sync_api import sync_playwright

    out = Path(out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx = launch(p, headless=True)
        page = None
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(FLOW_URL)
            page.wait_for_timeout(3000)
            if auth.url_is_login(page.url) or page.get_by_role("button", name=NEW_PROJECT).count() == 0:
                raise SystemExit("the flow profile is not signed in: run `webauto flow login` first")
            old = os.umask(0o077)
            try:
                ctx.storage_state(path=str(out))
            finally:
                os.umask(old)
        finally:
            close_context(ctx, page)
    out.chmod(0o600)
    print(f"session written to {out} (owner-only; it signs in as you, do not share or commit it)")


def new_project(page, headless=False):
    page.goto(FLOW_URL)
    page.wait_for_timeout(3000)

    def signed_in():
        return not auth.url_is_login(page.url) and page.get_by_role("button", name=NEW_PROJECT).count() > 0

    # the window is the owner's to sign in to (Google may also ask for 2-step); webauto only waits.
    # Headless has no window to sign in to, so fail at once: run `webauto flow login` first.
    auth.ensure_sync(signed_in, "Google Flow", FLOW_URL, wait_s=0 if headless else None)
    page.get_by_role("button", name=NEW_PROJECT).click(timeout=60000)
    page.wait_for_url(re.compile(r"/project/"), timeout=30000)
    page.wait_for_selector(EDITOR, timeout=30000)


def validate_duration(duration, has_slider=True):
    """Validate video duration.
    For slider models (Omni 1.2 Flash): 3 <= d <= 15 (thanh Length của composer 12/2026 có 3 s).
    For radio models (Omni 1.1 Flash): integer > 0 (typically 4, 6, 8, 10).
    """
    if not isinstance(duration, int):
        try:
            duration = int(duration)
        except (ValueError, TypeError):
            raise ValueError(f"duration must be an integer, got {duration!r}")
    if has_slider:
        if not (3 <= duration <= 15):
            raise ValueError(f"duration for slider models must be 3..15 seconds (3 <= d <= 15), got {duration}")
    else:
        if duration <= 0:
            raise ValueError(f"duration must be positive, got {duration}")
    return duration


def estimate_credits(model_name, duration=8):
    """Estimated Flow credits for generating one clip."""
    m = (model_name or "").lower()
    if "1.2" in m or "12" in m:
        d = duration if duration is not None else 8
        if d <= 10:
            return d * 3
        return 30 + (d - 10) * 6
    if "1.1" in m:
        return 12 if duration == 8 else 10
    return 24


def get_ledger_path():
    env_p = os.environ.get("FLOW_CREDIT_LEDGER")
    if env_p:
        return Path(env_p).expanduser()
    for base in [Path.cwd(), *Path.cwd().parents, Path(__file__).resolve().parent.parent.parent]:
        target = base / "output" / "cl_staging" / "long" / "research" / "flow_credit_ledger.jsonl"
        if target.parent.is_dir():
            return target
    return Path("output/cl_staging/long/research/flow_credit_ledger.jsonl")


def record_credit_ledger(model, duration, credits_reported, prompt_tag, file, purpose="library"):
    """Append one JSON record to the credit ledger."""
    from datetime import datetime

    ledger_path = get_ledger_path()
    ledger_path.parent.mkdir(parents=True, exist_ok=True)

    file_str = str(file)
    try:
        # ledger_path: <repo_root>/output/cl_staging/long/research/flow_credit_ledger.jsonl
        # parents[0]=research, [1]=long, [2]=cl_staging, [3]=output, [4]=repo_root
        resolved_ledger = ledger_path.resolve()
        if len(resolved_ledger.parents) >= 5 and "cl_staging" in resolved_ledger.parts:
            repo_root = resolved_ledger.parents[4]
            rel = Path(file).resolve().relative_to(repo_root)
            file_str = str(rel)
        else:
            rel = Path(file).resolve().relative_to(Path.cwd().resolve())
            file_str = str(rel)
    except Exception:
        pass

    entry = {
        "ts": datetime.now().astimezone().isoformat(),
        "model": model,
        "duration": duration,
        "credits_reported": credits_reported,
        "prompt_tag": prompt_tag,
        "file": file_str,
        "purpose": purpose or "library",
    }
    with open(ledger_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(f"[credit ledger] logged: {entry}")
    return entry


AGENT_BOX = "div[role=textbox][aria-label*='What do you want' i], flow-rich-text-editor div[role=textbox]"
SUBMIT = "button[aria-label='Start generation']"
INGREDIENT = "button[aria-label='Ingredient']"
AGENT_SETTINGS = "button[aria-label='Agent settings']"
# Flow turned the project page into an "agent session" chat on 23/11/2026 (#524): there is no
# settings popup, mode / duration / start-frame controls any more. Defaults live in Agent settings >
# Video defaults (model, aspect ratio, outputs); the duration and the start frame travel with the
# prompt: the frame is an ingredient (+ > Upload media) and the length is written in the message.


# 02/12/2026: Flow bỏ chat agent, quay về ô soạn có Start/End (khung đầu/cuối) và nút "Settings trigger"
# (chip "Video · 720p · 6s · x1"): popover chọn Image/Video, Frames/Ingredients, 16:9/9:16, model, 360p/720p,
# thanh Length (input range 0..12 = 3..15 giây) và x1..x4, có dòng "Generating will use N credits".
COMPOSER = "button[aria-label='Settings trigger']"
LENGTH_MIN_S, LENGTH_MAX_S = 3, 15
COMPOSER_CREDITS_RE = re.compile(r"will use\s+(\d+)\s+credits", re.I)


def is_composer_ui(page):
    """True on the 12/2026 composer UI (Settings trigger chip), False on the 23/11 agent chat."""
    try:
        return page.locator(COMPOSER).count() > 0
    except Exception:
        return False


def length_steps(duration):
    """Arrow-key steps from the slider's minimum for `duration` seconds (slider 0..12 = 3..15 s)."""
    d = int(round(float(duration)))
    if not LENGTH_MIN_S <= d <= LENGTH_MAX_S:
        raise ValueError(f"Flow: độ dài {duration}s ngoài khoảng {LENGTH_MIN_S}-{LENGTH_MAX_S}s")
    return d - LENGTH_MIN_S


def parse_composer_credits(text):
    m = COMPOSER_CREDITS_RE.search(text or "")
    return int(m.group(1)) if m else None


def first_line(text):
    """Model rows read 'Omni 1.2 Flash' or 'Veo 3.1 - Fast\\nLeaving Dec 5' (image rows may carry an emoji)."""
    return re.sub(r"^[^\w]+", "", (text or "").strip().split("\n")[0]).strip()


def pick_model_option(texts, model):
    """Index of the row for `model`: exact name first, else the ONLY row that starts with it
    ('Omni 1.2' -> 'Omni 1.2 Flash'). Ambiguous ('Veo 3.1' -> Lite/Fast/Quality) or missing -> None."""
    want = model.strip().lower()
    names = [first_line(t).lower() for t in texts]
    exact = [i for i, n in enumerate(names) if n == want]
    if exact:
        return exact[0]
    pref = [i for i, n in enumerate(names) if n.startswith(want + " ")]
    return pref[0] if len(pref) == 1 else None


def set_composer_ratio(page, ov, ratio):
    """Tỉ lệ khung. Giao diện 12/2026: nút thả xuống `Aspect ratio: 16:9` (bấm chữ "16:9" chỉ mở menu và để backdrop
    `settings-menu-backdrop` chặn các nút sau). Đã đúng tỉ lệ thì bỏ qua; khác thì mở menu, chọn dòng, chờ menu đóng.
    Giao diện cũ (nút bật/tắt từng tỉ lệ) vẫn bấm thẳng chữ."""
    drop = ov.locator("[aria-label^='Aspect ratio']").first
    if not drop.count():
        ov.get_by_text(ratio, exact=True).first.click(timeout=10000)
        return
    if (drop.get_attribute("aria-label") or "").split(":", 1)[-1].strip() == ratio:
        return
    drop.click(timeout=10000)
    page.wait_for_timeout(600)
    opts = page.locator("[role=option], [role=menuitem], [role=menuitemradio], mat-option").filter(
        has_text=re.compile(rf"(?<!\d){re.escape(ratio)}(?!\d)"))
    if not opts.count():
        page.keyboard.press("Escape")
        raise SystemExit(f"webauto flow: không thấy tỉ lệ {ratio!r} trong menu Aspect ratio")
    opts.first.click(timeout=10000)
    page.wait_for_timeout(600)
    if page.locator(".settings-menu-backdrop").count():   # menu chưa tự đóng
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)


def apply_composer_settings(page, mode, model=None, count=1, duration=8, ratio=None, res=None):
    """Set mode / frames / ratio / model / resolution / length / count in the composer popover.
    Returns the credits Flow says the generation will use (None if not shown)."""
    target_model = model or DEFAULT_MODEL[mode]
    close_overlays(page)
    try:
        page.locator(COMPOSER).click(timeout=10000)
    except Exception:
        # hộp thoại hiện muộn sau khi tạo project: đóng rồi thử lại một lần; vẫn kẹt thì chụp màn hình để soát
        dismiss_dialog(page)
        try:
            page.locator(COMPOSER).click(timeout=10000)
        except Exception:
            shot = Path.home() / ".webauto" / "flow_composer_blocked.png"
            try:
                page.screenshot(path=str(shot), timeout=5000)
                print(f"  composer bị chặn, ảnh màn hình: {shot}")
            except Exception:
                pass
            raise
    page.wait_for_timeout(1000)
    ov = page.locator(".cdk-overlay-container")
    ov.get_by_text("Video" if mode == "video" else "Image", exact=True).first.click(timeout=10000)
    page.wait_for_timeout(500)
    if mode == "video":
        ov.get_by_text("Frames", exact=True).first.click(timeout=10000)
    if ratio:
        set_composer_ratio(page, ov, ratio)
    trigger = ov.locator("[aria-label='Select model family']").first
    current = trigger.inner_text() if trigger.count() else ""
    if first_line(current).lower() != target_model.strip().lower():  # tên rút gọn cũng mở danh sách để đối chiếu
        (trigger if trigger.count() else ov.get_by_text(re.compile(r"Omni|Veo|Nano|Imagen")).first).click(timeout=10000)
        page.wait_for_timeout(800)
        opts = page.locator("[role=option], [role=menuitem], [role=menuitemradio], mat-option")
        texts = opts.all_inner_texts()
        i = pick_model_option(texts, target_model)
        if i is None:
            raise SystemExit(f"webauto flow: không chọn được model {target_model!r} (không có hoặc trùng nhiều dòng) "
                             f"trong Flow: {[first_line(t) for t in texts]}")
        opts.nth(i).click(timeout=10000)
        page.wait_for_timeout(800)
    if mode == "video":
        if res:
            ov.get_by_text(res, exact=True).first.click(timeout=10000)
        if duration:
            slider = ov.locator("input[type=range][aria-label='Length']").first
            slider.focus()
            page.keyboard.press("Home")
            for _ in range(length_steps(duration)):
                page.keyboard.press("ArrowRight")
            page.wait_for_timeout(500)
            shown = ov.inner_text()
            if not re.search(rf"\b{int(round(float(duration)))}\s*Sec", shown):
                raise RuntimeError(f"Flow: thanh Length không về {duration} giây")
    ov.get_by_text(f"x{count}", exact=True).first.click(timeout=10000)
    page.wait_for_timeout(500)
    credits = parse_composer_credits(ov.inner_text())
    print(f"settings (composer): {mode} | {target_model} | {ratio or 'default ratio'} | {res or 'default res'} | "
          f"{duration if mode == 'video' else '-'}s | x{count} | Flow báo {credits} credits")
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    return credits


COMPOSER_FRAME = "button[aria-label='Image ingredient'] img"


def composer_frame_set(page):
    """True when the Start slot holds an image: the slot turns into an 'Image ingredient' chip."""
    return page.locator(COMPOSER_FRAME).count() > 0


def composer_frame_src(page):
    loc = page.locator(COMPOSER_FRAME)
    return loc.first.get_attribute("src") if loc.count() else None


def upload_option_re(name):
    """The uploaded file's row in the picker, by exact file name (not 'Uploading\\n<name>')."""
    return re.compile(rf"(?:^|\n)\s*{re.escape(name)}\s*$")


def set_composer_start_frame(page, image):
    """Start slot (or the current frame chip) > Upload media > pick the uploaded file > Add to prompt.
    The previous clip's frame is removed first (and must be gone), so an image in the slot afterwards is ours."""
    close_overlays(page)
    image = Path(image).resolve()
    chip = page.locator("button[aria-label='Image ingredient']")
    if chip.count():  # khung của clip trước: bấm vào chip là gỡ nó, ô Start trống lại
        chip.first.click(timeout=10000)
        for _ in range(10):
            page.wait_for_timeout(500)
            if not composer_frame_set(page):
                break
        if composer_frame_set(page):
            raise RuntimeError("Flow: không gỡ được khung đầu cũ — dừng để không dùng nhầm ảnh clip trước.")
    page.get_by_role("button", name="Start", exact=True).click(timeout=10000)
    page.wait_for_timeout(1200)
    ov = page.locator(".cdk-overlay-container")
    with page.expect_file_chooser(timeout=30000) as fc:
        ov.get_by_role("button", name=re.compile("Upload media")).first.click()
    fc.value.set_files(str(image))
    agree = page.get_by_role("button", name="I agree")  # one-off "Rights to use this image" dialog
    want = upload_option_re(image.name)
    added = False
    for _ in range(120):
        page.wait_for_timeout(1000)
        if agree.count():
            agree.first.click()
        rows = [o for o in ov.get_by_role("option").all() if want.search(o.inner_text() or "")]
        if not rows:
            continue  # still "Uploading" or not listed yet
        if rows[0].get_attribute("aria-selected") != "true":
            rows[0].click()
            page.wait_for_timeout(800)
        add = ov.get_by_role("button", name="Add to prompt")
        if add.count() and add.first.is_enabled():
            add.first.click()
            added = True
            break
    ok = False
    for _ in range(60 if added else 0):  # ô Start đã trống trước khi tải: có ảnh lúc này là ảnh mới
        page.wait_for_timeout(1000)
        if composer_frame_set(page):
            ok = True
            break
    print("Start frame (composer) verified:", ok)
    if not ok:
        raise RuntimeError(f"Flow: không gắn được khung đầu {image} — dừng để không ra text-to-video.")


def agent_prompt(prompt, duration=None, ratio=None, has_frame=False, mode="video", count=1):
    """The chat message sent to Flow's agent: ask for exactly one clip (or `count` images), state the
    length / ratio and say the attached ingredient is the first frame, so the agent does not ask
    questions back."""
    if mode == "image":
        many = "one image" if count == 1 else f"{count} images"
        bits = [f"Generate exactly {many} now, without asking me anything."]
        if ratio:
            bits.append(f"Aspect ratio {ratio}.")
        bits.append("Image: " + prompt.strip())
        return " ".join(bits)
    bits = ["Generate exactly one video now, without asking me anything."]
    if duration:
        bits.append(f"Length: exactly {duration} seconds.")
    if ratio:
        bits.append(f"Aspect ratio {ratio}.")
    if has_frame:
        bits.append("Use the attached image as the start frame (image-to-video).")
    bits.append("Scene and camera: " + prompt.strip())
    return " ".join(bits)


def _click_text_button(page, text, timeout=10000):
    page.locator(f"button:has-text('{text}')").first.click(timeout=timeout)


DEFAULTS_PANEL = {"image": "Image defaults", "video": "Video defaults"}


def model_name_re(model):
    """Match a model row of the defaults panel by its full name. Image rows carry an emoji prefix
    ("🍌 Nano Banana Pro") and "Nano Banana 2" must not match "Nano Banana 2.1" / "2 Lite"."""
    return re.compile(rf"(?:^|\s){re.escape(model.strip())}\s*$")


def apply_settings(page, mode, model=None, count=1, duration=8, ratio=None, res=None):
    """Agent settings: confirm-before-generating = Never, then Image / Video defaults (model / ratio /
    outputs). The video duration cannot be set in the UI any more: it is written into the prompt
    (`agent_prompt`). Returns the estimated credits for video (the agent chat shows no cost before
    sending) and None for image (measured from the account balance instead, see `read_credits`)."""
    if is_composer_ui(page):
        return apply_composer_settings(page, mode, model, count, duration, ratio, res)
    if mode not in DEFAULTS_PANEL:
        raise SystemExit(f"webauto flow: mode {mode!r} không có trong Agent settings")
    target_model = model or DEFAULT_MODEL[mode]
    for attempt in range(3):
        page.keyboard.press("Escape")
        page.wait_for_timeout(800)
        try:
            page.locator(AGENT_SETTINGS).click(timeout=10000)
            break
        except Exception:
            if attempt == 2:
                raise
    # Never ask for permission: the agent would otherwise stop at a "Generate?" confirmation
    _click_text_button(page, "Never")
    page.wait_for_timeout(500)
    page.get_by_role("button", name=re.compile(DEFAULTS_PANEL[mode])).click(timeout=10000)
    page.wait_for_timeout(800)
    page.get_by_text(model_name_re(target_model)).first.click(timeout=10000)
    page.wait_for_timeout(500)
    if ratio:
        _click_text_button(page, ratio)
    page.locator(f"button:has-text('x{count}')").first.click(timeout=10000)
    page.wait_for_timeout(500)
    tail = f"{duration}s in prompt" if mode == "video" else "image"
    print(f"settings: Never confirm | {target_model} | {ratio or 'default ratio'} | x{count} | {tail}")
    page.get_by_role("button", name="Back").click(timeout=10000)  # to Agent settings
    page.wait_for_timeout(500)
    page.get_by_role("button", name="Back").click(timeout=10000)  # to the chat
    page.wait_for_timeout(800)
    if mode == "image":
        return None
    return estimate_credits(target_model, duration) * count


CREDITS_RE = re.compile(r"([\d][\d.,\xa0 ]*)\s+Google Flow credits", re.I)


def parse_credits(text):
    """Balance from the account panel text ("768 Google Flow credits"), else None."""
    m = CREDITS_RE.search(text or "")
    if not m:
        return None
    digits = re.sub(r"\D", "", m.group(1))
    return int(digits) if digits else None


def credits_spent(before, after):
    """(spent, new balance) from two balance reads; spent is None when either read failed."""
    if before is None or after is None:
        return None, after if after is not None else before
    return max(0, before - after), after


def read_credits(page):
    """Open the account panel (PRO chip), read the credit balance, close it. None when not shown."""
    try:
        close_overlays(page)
        page.locator("[aria-label='Account details']").first.click(timeout=5000)
        credits = None
        for _ in range(10):
            page.wait_for_timeout(500)
            credits = parse_credits(page.evaluate("document.body.innerText"))
            if credits is not None:
                break
        close_overlays(page)  # the panel ignores Escape: its own Close button
        return credits
    except Exception as e:
        print(f"[flow] could not read the credit balance ({type(e).__name__})")
        try:
            close_overlays(page)
        except Exception:
            pass
        return None


def verify_start_frame_chip(page):
    """True if an ingredient (the start frame) is attached to the prompt box."""
    if is_composer_ui(page):
        return composer_frame_set(page)
    return page.locator(f"{INGREDIENT}, .frame-trigger flow-image-ingredient-chip").count() > 0


def clear_prompt_box(page):
    """Remove the previous shot's ingredient and text (the 'Clear prompt' button, when shown)."""
    btn = page.get_by_role("button", name="Clear prompt")
    if btn.count():
        try:
            btn.first.click(timeout=3000)
            page.wait_for_timeout(500)
        except Exception:
            pass


def set_start_frame(page, image):
    """Prompt box > + > Upload media: attach `image` as an ingredient (the agent uses it as first frame)."""
    if is_composer_ui(page):
        return set_composer_start_frame(page, image)
    close_overlays(page)
    clear_prompt_box(page)
    image_resolved = str(Path(image).resolve())
    page.get_by_role("button", name="Add ingredients to the prompt box").click(timeout=10000)
    page.wait_for_timeout(1500)
    with page.expect_file_chooser(timeout=30000) as fc:
        page.get_by_role("button", name="Upload media").click()  # get_by_text also matches a tooltip
    fc.value.set_files(image_resolved)
    page.wait_for_timeout(1500)
    agree = page.get_by_role("button", name="I agree")  # one-off "Rights to use this image" dialog
    if agree.count():
        agree.first.click()
    dialog = page.locator(".cdk-overlay-container")
    for _ in range(90):
        if page.locator(INGREDIENT).count():  # Flow attaches the upload by itself
            break
        thumbs = dialog.locator("button:has(img)")
        if thumbs.count():  # picker still open: choose the uploaded thumbnail
            thumbs.first.click()
            page.wait_for_timeout(1000)
            add = dialog.get_by_role("button", name="Add to prompt")
            if add.count() and add.first.is_enabled():
                add.first.click()
        page.wait_for_timeout(1000)
    page.wait_for_timeout(1000)
    chip_ok = verify_start_frame_chip(page)
    print("Start frame ingredient verified:", chip_ok)
    if not chip_ok:
        raise RuntimeError(f"UI failed to confirm the start frame ingredient for {image}. Aborting to prevent text-to-video generation.")


def media_srcs(page):
    """media-id -> signed CDN url of every generated image tile on the page."""
    return dict(page.eval_on_selector_all(
        "img[data-media-id], video[data-media-id]", "els => els.map(e => [e.dataset.mediaId, e.currentSrc || e.src])"))


def image_size_for(size, headless):
    """Resolve `--image-size`: None means 2K with a window, 1K headless (upscaling fails there)."""
    if size is None:
        return "1K" if headless else "2K"
    if size not in IMAGE_SIZES:
        raise SystemExit(f"--image-size chỉ nhận {', '.join(IMAGE_SIZES)}")
    if size != "1K" and headless:
        raise SystemExit(f"--image-size {size} cần cửa sổ Chrome: chạy ẩn thì Flow báo "
                         "'Upscaling failed!'. Bỏ --headless hoặc dùng --image-size 1K")
    return size


def close_overlays(page):
    """Dismiss toasts ("...downloaded!"), banners and leftover menus."""
    # only toasts / dialogs: a bare [aria-label*=close] would also hit the agent panel's "Close" button
    for b in page.locator(".cdk-overlay-container :is(button:has-text('Dismiss'), [aria-label*='dismiss' i], [aria-label*='close' i]), "
                          "snack-bar-container :is(button, [aria-label*='close' i])").all():
        try:
            b.click(timeout=1000)
        except Exception:
            pass
    for _ in range(3):
        if page.locator(".cdk-overlay-backdrop").count() == 0:
            break
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
    if page.locator(".cdk-overlay-backdrop").count():   # hộp thoại mờ nền (thông báo/credit 12/2026) không đóng bằng Escape
        dismiss_dialog(page)


DIALOG_BUTTONS = re.compile(r"^\s*(got it|ok|okay|close|dismiss|continue|skip|not now|no thanks|maybe later|done|đã hiểu|đóng|bỏ qua)\s*$", re.I)


def dismiss_dialog(page):
    """Đóng hộp thoại modal (backdrop `blurred-backdrop` chặn click vào composer, 08/12/2026): bấm nút kiểu "Got it" /
    "Close" trong overlay, không được thì bấm ra backdrop. In nội dung hộp thoại để lần sau thêm luật nếu cần."""
    ov = page.locator(".cdk-overlay-container")
    try:
        print("  hộp thoại Flow:", " | ".join(ov.inner_text(timeout=2000).split("\n"))[:300])
    except Exception:
        pass
    for b in ov.locator("button, [role=button]").all():
        try:
            aria = b.get_attribute("aria-label", timeout=500) or ""
            text = b.inner_text(timeout=500) or ""
            if DIALOG_BUTTONS.match(text) or DIALOG_BUTTONS.match(aria) or re.search(r"\b(close|dismiss|đóng)\b", f"{aria} {text}", re.I):
                b.click(timeout=1500)
                page.wait_for_timeout(500)
                if page.locator(".cdk-overlay-backdrop").count() == 0:
                    return True
        except Exception:
            pass
    try:
        page.locator(".cdk-overlay-backdrop").first.click(position={"x": 5, "y": 5}, timeout=1500, force=True)
        page.wait_for_timeout(500)
    except Exception:
        pass
    return page.locator(".cdk-overlay-backdrop").count() == 0


def size_item_name(size):
    """Accessible name of a Download submenu item: "1K Original size", "2K Upscaled", ..."""
    return re.compile(rf"^\s*{re.escape(size)}\b")


def size_menu_item(page, size):
    """The `size` item of the open Download submenu (the last opened menu), else the first
    menuitem on the page whose name starts with `size`."""
    name = size_item_name(size)
    menus = page.get_by_role("menu")
    if menus.count():
        item = menus.last.get_by_role("menuitem", name=name)
        if item.count():
            return item.first
    return page.get_by_role("menuitem", name=name).first


def download_image(page, mid, size, timeout_s=180):
    """Tile menu > Download > `size` (2K = upscale, then Flow starts the download itself). Return the Download."""
    tile = page.locator(IMAGE_TILE).filter(has=page.locator(f"img[data-media-id='{mid}']"))
    tile.hover()
    tile.get_by_role("button", name="More options").click()
    page.get_by_role("menuitem", name=re.compile("Download")).click()
    got = []

    def on_download(d):  # Playwright needs a Python function, not a builtin like list.append
        got.append(d)

    page.on("download", on_download)
    try:
        size_menu_item(page, size).click()
        deadline = time.time() + timeout_s
        while not got:
            if page.get_by_text("Upscaling failed").count():
                raise RuntimeError(f"Flow: Upscaling failed ({size})")
            if time.time() > deadline:
                raise TimeoutError(f"no {size} download started")
            page.wait_for_timeout(500)
    finally:
        page.remove_listener("download", on_download)
    close_overlays(page)
    return got[0]


def image_name(stem, n=1, ext=".png"):
    """Output file name of the n-th image of a prompt: `<stem>.png`, then `<stem>_2.png`, ..."""
    return f"{stem}{ext}" if n <= 1 else f"{stem}_{n}{ext}"


def pending_prompts(prompts, out, ext=".png"):
    """Split [(stem, prompt)] into (todo, skipped): a stem whose `<stem>.png` is already in `out`
    (non-empty) is skipped, so a rerun of the same prompts file resumes where it stopped."""
    out = Path(out)
    todo, skipped = [], []
    for stem, prompt in prompts:
        f = out / image_name(stem, 1, ext)
        (skipped if f.is_file() and f.stat().st_size > 0 else todo).append((stem, prompt))
    return todo, skipped


def image_ext(data):
    """File suffix from the magic bytes (the tile src is served as webp, the menu download as jpg/png)."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return ".bin"


def write_png(data, path):
    """Write image bytes as a real PNG at `path` (re-encode when Flow sent jpg / webp)."""
    path = Path(path)
    if image_ext(data) == ".png":
        path.write_bytes(data)
        return path
    import io

    from PIL import Image
    with Image.open(io.BytesIO(data)) as im:
        im.convert("RGB").save(path, "PNG")
    return path


def wait_agent_idle(page, timeout_s=90):
    """Wait until the agent stopped writing (no Stop button / thinking dots, Start generation is back).
    True when idle. The image tile shows up before the agent's closing message is done."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        busy = page.locator("flow-stop-icon-button, flow-chat-thinking-indicator").count()
        if not busy and page.locator(SUBMIT).count():
            return True
        page.wait_for_timeout(1000)
    return False


def save_image_tile(page, mid, url, out, stem, n=1, size="1K", strip_mark="crop", keep_raw=False):
    """Save one generated tile as `<stem>.png` (`<stem>_2.png`, ...). 1K fetches the tile's src;
    2K goes through the tile menu (falls back to 1K when the upscale fails). The sparkle is then
    removed by `finish_image` (agent-session marks: "AI" pill at 1K, large sparkle at 2K)."""
    data = None
    if size != "1K":
        try:
            dl = download_image(page, mid, size)
            tmp = Path(out) / f".{stem}_{n}.download"
            dl.save_as(str(tmp))
            data = tmp.read_bytes()
            tmp.unlink()
        except Exception as e:
            print(f"{size} download failed ({e}), falling back to 1K...")
            close_overlays(page)
    if data is None:
        data = page.context.request.get(url).body()
    f = Path(out) / image_name(stem, n)
    try:
        write_png(data, f)
        return finish_image(f, strip_mark, keep_raw, known_flow="agent")
    except BaseException:
        f.unlink(missing_ok=True)  # never leave a half-made file: a rerun would skip it
        raise


def generate_images(page, prompt, out, tag, timeout_s=240, strip_mark="crop", keep_raw=False, size="1K",
                    ratio=None, count=1):
    """Ask the agent for `count` image(s) in the chat, then save every new grid tile as `<tag>.png`
    (`<tag>_2.png`, ... for the further outputs)."""
    out = Path(out)
    before = media_srcs(page)
    if is_composer_ui(page):  # composer: ratio/count are in the settings popover
        submit_agent_prompt(page, prompt.strip())
    else:
        submit_agent_prompt(page, agent_prompt(prompt, ratio=ratio, mode="image", count=count))
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if any(v for k, v in media_srcs(page).items() if k not in before):
            time.sleep(3)  # let the other variants settle
            new = {k: v for k, v in media_srcs(page).items() if k not in before and v}
            return [save_image_tile(page, mid, url, out, tag, n, size, strip_mark, keep_raw)
                    for n, (mid, url) in enumerate(new.items(), 1)]
        time.sleep(2)
    raise TimeoutError("no new image appeared")


def finish_image(path, mode="crop", keep_raw=False, known_flow=True):
    """Drop the corner mark on a file just downloaded.

    `off` does nothing. `fill` / `crop` are `imagefix.strip_mark` with
    `known_flow` set, because a fresh Flow download always has the mark
    in the fixed corner. `crop` therefore cuts that corner even when the
    detector misses it. `fill` still skips (and warns) when nothing is
    detected. `known_flow="agent"` (what `save_image_tile` passes) uses the
    marks of the agent-session UI: the "AI" pill at 1K, the large sparkle at
    2K. With `keep_raw`, the untouched bytes are also written as
    `<stem>_raw<suffix>`, and only when the file actually changed.
    """
    path = Path(path)
    if mode == "off":
        return path
    original = path.read_bytes()
    try:
        from .imagefix import strip_mark as _strip
    except ImportError as e:
        raise SystemExit(
            "flow --strip-mark needs pillow and opencv-python-headless "
            "(pip install -e '.[webauto]')") from e
    _strip(path, mode, known_flow=known_flow)
    if keep_raw and path.read_bytes() != original:
        path.with_name(path.stem + "_raw" + path.suffix).write_bytes(original)
    return path


def quality_item_name(quality):
    """Accessible name of a Download submenu quality item: "720p", "1080p", ..."""
    return re.compile(rf"^\s*{re.escape(quality)}\b", re.I)


def quality_menu_item(page, quality):
    """The `quality` entry of the open Download submenu. Since 23/11/2026 the entries are plain
    buttons ("1080p Upscaled", "720p Original size", "4K Upscaled"); the old UI used menuitems."""
    name = quality_item_name(quality)
    for sel in ("[role=menuitem]", "button"):
        item = page.locator(sel).filter(has_text=name)
        if item.count():
            return item.first
    return None


def _is_disabled(item):
    """Flow 12/2026 shows "1080p" as a disabled menuitem (upscale unavailable) instead of hiding it."""
    try:
        return item.is_disabled() or (item.get_attribute("disabled") not in (None, "false"))             or item.get_attribute("aria-disabled") == "true"
    except Exception:
        return False


def download_video_tile(page, tile, out_path, quality="720p", timeout_s=180):
    """Download a video tile via its More options menu > Download > quality (fallback to 720p if 1080p unavailable)."""
    tile.scroll_into_view_if_needed()
    tile.hover()
    page.wait_for_timeout(400)
    more_btn = tile.get_by_role("button", name=re.compile(r"More options|Tùy chọn khác|More", re.I))
    if not more_btn.count():
        more_btn = tile.locator("button[aria-label*='More'], button[aria-label*='options'], button[aria-label*='tùy chọn']")
    try:
        more_btn.first.click(timeout=8000)
    except Exception:
        tile.hover()
        more_btn.first.click(force=True, timeout=8000)
    page.wait_for_timeout(300)
    page.locator("[role=menuitem], button").filter(has_text=re.compile(r"^\s*(download\s*)?(Download|Tải xuống)\s*$", re.I)).first.click()
    page.wait_for_timeout(500)

    target_item = quality_menu_item(page, quality)
    if target_item and quality == "1080p" and _is_disabled(target_item):
        print("[download_video_tile] 1080p is disabled in the Flow download menu, falling back to 720p...")
        target_item = None
    if not target_item and quality == "1080p":
        print("[download_video_tile] 1080p not found in Flow download menu, falling back to 720p...")
        target_item = quality_menu_item(page, "720p")
    if not target_item:
        raise RuntimeError(f"Flow: no {quality} / 720p entry in the Download menu")

    with page.expect_download(timeout=timeout_s * 1000) as dl:
        target_item.click()
    dl.value.save_as(str(out_path))
    close_overlays(page)
    return out_path


class SubmitBlocked(RuntimeError):
    """'Start generation' stayed disabled (nothing was sent, no credits spent). Safe to reload and retry."""


SUBMIT_WAIT_S = 45


def prompt_text(page):
    """Text currently in the prompt box ('' when empty / not readable)."""
    try:
        return (page.locator(AGENT_BOX).first.inner_text() or "").strip()
    except Exception:
        return ""


def frame_ready(page):
    """The attached start frame chip finished loading (img decoded). True when no chip is expected/visible."""
    try:
        return bool(page.evaluate(
            "() => { const i = document.querySelector(\"button[aria-label='Image ingredient'] img\");"
            " return !i || (i.complete && i.naturalWidth > 0); }"))
    except Exception:
        return True


def submit_diagnostics(page):
    try:
        return (f"prompt_chars={len(prompt_text(page))} frame_chip={page.locator(COMPOSER_FRAME).count()} "
                f"frame_ready={frame_ready(page)} submit_buttons={page.locator(SUBMIT).count()}")
    except Exception:
        return "diagnostics unavailable"


def submit_agent_prompt(page, message, wait_s=None):
    """Type `message` into the prompt box and press Start generation.

    Waits for the real preconditions instead of one blind click: the text is really in the box (the
    editor can lose focus right after the frame upload, leaving the box empty and the button disabled),
    the start frame finished loading, then the button enabled. A usage-limit message in the page raises
    LimitReached; a button that stays disabled raises SubmitBlocked (nothing was sent)."""
    wait_s = SUBMIT_WAIT_S if wait_s is None else wait_s
    box = page.locator(AGENT_BOX).first
    for _ in range(3):
        box.click()
        page.keyboard.press("Control+A")
        page.keyboard.press("Delete")
        page.keyboard.insert_text(message)
        page.wait_for_timeout(500)
        if prompt_text(page):
            break
    deadline = time.time() + wait_s
    while True:
        if limit_reached(page):
            raise LimitReached("webauto flow: Flow reports the usage limit (no generation was started)")
        if frame_ready(page) and page.locator(f"{SUBMIT}:not([disabled])").count() > 0:
            break
        if time.time() > deadline:
            raise SubmitBlocked(f"Flow: Start generation stayed disabled for {wait_s}s ({submit_diagnostics(page)})")
        if not prompt_text(page):  # emptied meanwhile (re-render): type it again
            box.click()
            page.keyboard.insert_text(message)
        page.wait_for_timeout(1000)
    page.click(SUBMIT)


def generate_video(page, prompt, out, tag, quality="720p", timeout_s=900, strip_mark="crop", keep_raw=False,
                   duration=None, ratio=None, has_frame=False):
    """Videos have no direct URL: ask the agent in the chat, then use the tile menu > Download > quality
    (720p is the original; 1080p is Flow's upscale)."""
    before = page.locator(VIDEO_DONE).count()
    failed_before = page.locator("flow-error-tile, .error-tile").count() + page.get_by_text(VIDEO_FAILED).count()
    if is_composer_ui(page):  # composer: settings carry length/ratio; send the scene prompt as is
        submit_agent_prompt(page, prompt.strip())
    else:
        submit_agent_prompt(page, agent_prompt(prompt, duration, ratio, has_frame))
    deadline = time.time() + timeout_s
    while page.locator(VIDEO_DONE).count() <= before:
        err_count = page.locator("flow-error-tile, .error-tile").count() + page.get_by_text(VIDEO_FAILED).count()
        if err_count > failed_before:
            err_msg = ""
            if page.locator("flow-error-tile").count():
                err_msg = page.locator("flow-error-tile").first.inner_text().replace("\n", " ")
            raise TimeoutError(f"Flow: video failed to generate ({err_msg or 'unknown error'})")
        if time.time() > deadline:
            raise TimeoutError("no new video appeared")
        time.sleep(5)
    time.sleep(2)
    saved = []
    for n in range(page.locator(VIDEO_DONE).count() - before):
        tile = page.locator("flow-grid-tile-container").filter(has=page.locator("flow-video-tile")).nth(n)  # newest first
        f = out / f"{tag}_{n + 1}_{quality}.mp4"
        try:
            download_video_tile(page, tile, f, quality=quality)
        finally:
            close_overlays(page)
        original = f.read_bytes() if keep_raw else None
        if quality == "1080p":
            from .videofix import _probe, upscale_video_1080p
            w, h = _probe(f)
            if w < 1920 and h < 1920:  # Flow's own 1080p download is already 1920x1080
                print(f"[generate_video] clip is {w}x{h}, upscaling to 1080p via ffmpeg lanczos...")
                upscale_video_1080p(f)
                w_new, h_new = _probe(f)
                print(f"[generate_video] successfully upscaled to {w_new}x{h_new}")
        if strip_mark != "off":
            from .videofix import strip_video
            strip_video(f, strip_mark)
        if keep_raw and f.read_bytes() != original:
            f.with_name(f.stem + "_raw" + f.suffix).write_bytes(original)
        saved.append(f)
    return saved


IMAGE_MAX_PER_PROJECT = 20


def generate(prompts, out, mode="image", model=None, count=1, duration=None, ratio=None, res=None,
             quality="720p", image=None, timeout=None, headless=False, session=None, strip_mark="crop",
             keep_raw=False, image_size=None, max_per_project=None, purpose="library",
             max_image_credits=None, fallback_models=IMAGE_FALLBACK_MODELS):
    """Generate for each (stem, prompt) in `prompts` inside Flow project(s); return saved files.

    `image` (video mode only) is uploaded once as the start frame, so every prompt animates that image.
    `strip_mark` applies to images (crop/fill/off) and videos (crop/delogo/off).
    `image_size` (image mode): 1K or 2K; None = 2K with a window, 1K headless.
    `max_per_project`: open a new project after N clips (video, default 2: the 3rd-clip menu bug) or
    N images (image, default IMAGE_MAX_PER_PROJECT: a long chat gets slow); 0 = never.
    `purpose`: clip purpose recorded in the credit ledger (e.g. long_id or library).
    Image mode saves `<stem>.png`, skips stems already in `out` (rerun = resume), goes on after a
    prompt that gave no image and stops with an error at the end listing those. `max_image_credits`:
    stop when one prompt took more credits than this off the account balance.
    `fallback_models` (image): when the chat says the model's limit is reached, switch to the next model
    of this list and retry that prompt (empty = old behaviour, the prompt just fails).
    """
    if image and mode != "video":
        raise SystemExit("--image needs --mode video")
    if mode == "video" and strip_mark == "fill":
        raise SystemExit("video --strip-mark chỉ nhận crop, delogo hoặc off")
    if mode == "image" and strip_mark == "delogo":
        raise SystemExit("image --strip-mark chỉ nhận crop, fill hoặc off")
    if max_per_project is None:
        max_per_project = 2 if mode == "video" else IMAGE_MAX_PER_PROJECT
    out = Path(out)
    if mode == "image":
        image_size = image_size_for(image_size, headless)
        print("image size:", image_size)
        prompts, skipped = pending_prompts(prompts, out)
        for stem, _ in skipped:
            print(f"{stem}: {image_name(stem)} already exists, skipped")
        if not prompts:
            print("nothing to generate")
            return []
    if mode == "video":
        target_model = model or DEFAULT_MODEL[mode]
        is_omni11 = "1.1" in target_model.lower()
        if duration is None:
            duration = 6 if is_omni11 else 8
        validate_duration(duration, has_slider=not is_omni11)
    else:
        if duration is None:
            duration = 8
    from playwright.sync_api import sync_playwright

    out.mkdir(parents=True, exist_ok=True)
    files = []
    failed = []
    prompts = list(prompts)  # a prompt retried on a fallback model is appended at the end
    with sync_playwright() as p:
        ctx = launch(p, headless, session)
        page = None
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            new_project(page, headless)
            credits_reported = apply_settings(page, mode, model, count, duration, ratio, res)
            clips_in_project = 0
            fresh_project = False  # set after a failed image prompt: leave that chat behind
            balance = None
            if mode == "image":
                balance = read_credits(page)
                print("credit balance:", balance)
            for stem, prompt in prompts:
                if fresh_project or (max_per_project and clips_in_project >= max_per_project):
                    fresh_project = False
                    unit = "clip(s)" if mode == "video" else "image(s)"
                    print(f"[flow] reached {clips_in_project} {unit} in project (max {max_per_project}), opening new project...")
                    new_project(page, headless)
                    credits_reported = apply_settings(page, mode, model, count, duration, ratio, res)
                    clips_in_project = 0

                if mode == "video" and image:
                    print(f"[{stem}] setting start frame -> {image}")
                    set_start_frame(page, Path(image).resolve())
                    if not verify_start_frame_chip(page):
                        raise RuntimeError(f"UI failed to confirm start frame chip for {image}. Aborting to prevent text-to-video.")
                    print(f"[{stem}] start frame ref attached and verified -> {image} (chip verified: True)")

                try:
                    if mode == "video":
                        got = generate_video(page, prompt, out, stem, quality, timeout or 900, strip_mark, keep_raw,
                                             duration=duration, ratio=ratio or '16:9', has_frame=bool(image))
                        clips_in_project += len(got)
                        for saved_file in got:
                            record_credit_ledger(
                                model=model or DEFAULT_MODEL[mode],
                                duration=duration,
                                credits_reported=credits_reported or estimate_credits(model or DEFAULT_MODEL[mode], duration),
                                prompt_tag=stem,
                                file=saved_file,
                                purpose=purpose,
                            )
                    else:
                        got = generate_images(page, prompt, out, stem, timeout or 240, strip_mark, keep_raw,
                                              image_size, ratio=ratio or "16:9", count=count)
                        clips_in_project += 1
                except TimeoutError as e:
                    fail = f"fail_{stem}" if mode == "image" else "fail"
                    (out / f"{fail}.html").write_text(page.content(), encoding="utf-8")
                    try:
                        page.screenshot(path=str(out / f"{fail}.png"), timeout=5000)  # can hang while a video plays
                    except Exception:
                        pass
                    if mode != "image":
                        raise
                    nxt = next_fallback_model(model, fallback_models) if limit_reached(page) else None
                    if nxt:
                        print(f"{stem}: {model or DEFAULT_MODEL[mode]} hết lượt, đổi sang {nxt} và làm lại")
                        model = nxt
                        prompts.append((stem, prompt))
                        fresh_project = True
                        continue
                    if limit_reached(page):
                        raise LimitReached(f"webauto flow: {model or DEFAULT_MODEL[mode]} hết lượt ở {stem}; dừng lô "
                                           f"(đã lưu {len(files)} file; chạy lại sau để làm tiếp, hoặc --wait-limit)")
                    # one refused / unanswered prompt must not end a long batch: fresh project, next prompt
                    print(f"{stem}: FAILED ({e}); see {fail}.png / {fail}.html")
                    failed.append(stem)
                    fresh_project = True
                    continue
                print(f"{stem}: saved {len(got)} file(s)", *got, sep="\n  ")
                files += got
                if mode == "image":
                    wait_agent_idle(page)
                    spent, balance = credits_spent(balance, read_credits(page))
                    print(f"{stem}: credits spent {spent if spent is not None else 'unknown'} (balance {balance})")
                    if spent:
                        for saved_file in got:
                            record_credit_ledger(model=model or DEFAULT_MODEL[mode], duration=None,
                                                 credits_reported=spent / len(got), prompt_tag=stem,
                                                 file=saved_file, purpose=purpose)
                    if max_image_credits is not None and spent is not None and spent > max_image_credits:
                        raise SystemExit(f"webauto flow: {stem} tốn {spent} credit, quá --max-image-credits "
                                         f"{max_image_credits}: dừng")
        finally:
            close_context(ctx, page)
    if failed:
        raise SystemExit(f"webauto flow: {len(failed)} prompt không ra ảnh: {', '.join(failed)} "
                         f"(đã lưu {len(files)} file; chạy lại lệnh để làm tiếp các tên còn thiếu)")
    return files


def parse_shots_file(shots_path, default_ref=None):
    """Parse shots file: each line is 'name | prompt [| frame=<path>]'.

    Lines starting with '#' or empty lines are ignored.
    If frame is not specified, uses default_ref.
    """
    shots_file = Path(shots_path)
    if not shots_file.exists():
        raise SystemExit(f"shots file not found: {shots_path}")
    default_ref_path = Path(default_ref).resolve() if default_ref else None
    if default_ref_path and not default_ref_path.is_file():
        raise SystemExit(f"--ref file not found: {default_ref}")

    shots = []
    for line_num, raw_line in enumerate(shots_file.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if not parts or not parts[0]:
            continue
        name = parts[0]
        custom_frame = None
        prompt_parts = []
        for part in parts[1:]:
            if part.lower().startswith("frame="):
                custom_frame = part.split("=", 1)[1].strip()
            else:
                prompt_parts.append(part)
        prompt = " | ".join(prompt_parts) if prompt_parts else name

        if custom_frame:
            cf = Path(custom_frame)
            if cf.is_file():
                frame_path = cf.resolve()
            elif (shots_file.parent / custom_frame).is_file():
                frame_path = (shots_file.parent / custom_frame).resolve()
            else:
                raise SystemExit(f"line {line_num}: frame image not found: {custom_frame}")
        else:
            if not default_ref_path:
                raise SystemExit(f"line {line_num}: shot '{name}' has no frame= and no --ref provided")
            frame_path = default_ref_path

        shots.append({
            "name": name,
            "prompt": prompt,
            "frame": str(frame_path)
        })
    if not shots:
        raise SystemExit(f"no valid shots found in {shots_path}")
    return shots


def resolve_model_info(model_str=None, duration=None):
    """Resolve model string to Flow UI model name, credit estimate, and default duration."""
    m = (model_str or "omni12").strip().lower()
    if "1.1" in m:
        dur = 6 if duration is None else duration
        validate_duration(dur, has_slider=False)
        return "Omni 1.1 Flash", estimate_credits("Omni 1.1 Flash", dur), dur
    dur = 8 if duration is None else duration
    validate_duration(dur, has_slider=True)
    return "Omni 1.2 Flash", estimate_credits("Omni 1.2 Flash", dur), dur


SHOT_RETRY_BACKOFF_S = (30, 60, 120)


def save_fail_artifacts(page, out, name):
    """fail_<name>.html / .png next to the clips (best effort)."""
    try:
        (Path(out) / f"fail_{name}.html").write_text(page.content(), encoding="utf-8")
    except Exception:
        pass
    try:
        page.screenshot(path=str(Path(out) / f"fail_{name}.png"), timeout=5000)
    except Exception:
        pass


def generate_shot_with_retry(page, out, name, run, recover, backoff=SHOT_RETRY_BACKOFF_S):
    """run() -> clips. On SubmitBlocked (nothing sent): save fail_<name>.png/.html, wait backoff[i],
    recover() (reload + settings + start frame again) and retry; after the last wait, re-raise.
    LimitReached propagates immediately."""
    for attempt in range(len(backoff) + 1):
        try:
            return run()
        except SubmitBlocked as e:
            save_fail_artifacts(page, out, name)
            if attempt == len(backoff):
                raise
            wait = backoff[attempt]
            print(f"[shot] {name}: {e}; retry {attempt + 1}/{len(backoff)} after {wait}s (reload)", flush=True)
            time.sleep(wait)
            recover()


def shots_generate(shots, out, ref=None, model="omni12", duration=None, ratio=None, res=None,
                   quality="1080p", timeout=None, headless=False, session=None,
                   strip_mark="crop", keep_raw=False, max_per_project=2, purpose="library",
                   still_on_block=True):
    """Generate image-to-video clips from a list of shots and write manifest.json.

    `still_on_block`: a shot Flow refuses as a policy violation becomes a slow push-in clip of its
    start frame (`still_clip`, manifest "fallback": "still") instead of ending the run."""
    from playwright.sync_api import sync_playwright

    model_name, est_credits_per_clip, dur = resolve_model_info(model, duration)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)

    manifest_shots = []
    with sync_playwright() as p:
        ctx = launch(p, headless, session)
        page = None
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            current_frame = None
            clips_in_project = 0
            credits_reported = est_credits_per_clip

            for shot in shots:
                name = shot["name"]
                prompt = shot["prompt"]
                frame = shot["frame"]
                target_file = out / f"{name}_1_{quality}.mp4"

                if target_file.is_file():
                    print(f"[shot] {name}: already exists ({target_file.name}), reusing")
                    is_upscaled = False
                    if quality == "1080p":
                        from .videofix import _probe, upscale_video_1080p
                        w, h = _probe(target_file)
                        if w < 1920 and h < 1920:
                            print(f"[shot] {name}: reusing {target_file.name} ({w}x{h}), upscaling to 1080p via ffmpeg lanczos...")
                            upscale_video_1080p(target_file)
                            is_upscaled = True
                    manifest_shots.append({
                        "name": name,
                        "prompt": prompt,
                        "frame": str(frame),
                        "model": model_name,
                        "duration": dur,
                        "estimated_credits": est_credits_per_clip,
                        "file": target_file.name,
                        "purpose": purpose,
                        "ai_generated": True,
                        "upscaled": is_upscaled,
                    })
                    continue

                need_new_project = (
                    clips_in_project == 0
                    or (max_per_project and clips_in_project >= max_per_project)
                )

                if need_new_project:
                    if clips_in_project >= max_per_project and max_per_project:
                        print(f"[flow shots] reached {clips_in_project} clip(s) in project, starting fresh project...")
                    new_project(page, headless)
                    cr = apply_settings(page, "video", model_name, count=1, duration=dur, ratio=ratio, res=res)
                    if cr:
                        credits_reported = cr
                    clips_in_project = 0

                # BLOCKER FIX: Set and verify start frame for EVERY shot
                print(f"[shot] {name}: attaching start frame ref -> {frame}")
                set_start_frame(page, Path(frame).resolve())
                current_frame = frame

                # Strict UI verification before generating
                if not verify_start_frame_chip(page):
                    raise RuntimeError(
                        f"UI failed to confirm start frame chip for shot '{name}' ({frame}). "
                        f"Aborting shot to prevent unintended text-to-video generation."
                    )
                print(f"[shot] {name}: start frame ref successfully attached -> {frame} (chip verified: True)")

                def recover(name=name, frame=frame):
                    page.reload()
                    page.wait_for_selector(EDITOR, timeout=30000)
                    apply_settings(page, "video", model_name, count=1, duration=dur, ratio=ratio, res=res)
                    set_start_frame(page, Path(frame).resolve())
                    if not verify_start_frame_chip(page):
                        raise RuntimeError(f"UI failed to confirm start frame chip for shot '{name}' after reload")

                try:
                    got = generate_shot_with_retry(
                        page, out, name,
                        lambda: generate_video(page, prompt, out, name, quality=quality,
                                               timeout_s=timeout or 900, strip_mark=strip_mark,
                                               keep_raw=keep_raw, duration=dur, ratio=ratio or "16:9",
                                               has_frame=True),
                        recover)
                    clips_in_project += len(got)
                except TimeoutError as e:
                    (out / f"fail_{name}.html").write_text(page.content(), encoding="utf-8")
                    try:
                        page.screenshot(path=str(out / f"fail_{name}.png"), timeout=5000)
                    except Exception:
                        pass
                    if not (still_on_block and is_policy_block(e)):
                        raise
                    # Flow từ chối (không tốn credit): dựng clip đẩy máy chậm từ chính khung đầu, ghi rõ
                    # vào manifest, rồi sang shot sau ở project mới.
                    still_clip(frame, target_file, dur)
                    print(f"[shot] {name}: Flow chặn ({e}); thay bằng clip ảnh tĩnh {target_file.name}")
                    manifest_shots.append({"name": name, "prompt": prompt, "frame": str(frame), "model": None,
                                           "duration": dur, "estimated_credits": 0, "file": target_file.name,
                                           "purpose": purpose, "ai_generated": True, "upscaled": False,
                                           "fallback": "still", "blocked": str(e)[:300]})
                    clips_in_project = max_per_project or 1
                    continue

                saved_file = got[0] if got else None
                file_rel = str(saved_file.name) if saved_file else None

                # Check if upscaled
                upscaled = False
                if saved_file and quality == "1080p":
                    from .videofix import _probe, upscale_video_1080p
                    w, h = _probe(saved_file)
                    if w < 1920 and h < 1920:
                        print(f"[shot] {name}: downloaded {w}x{h}, upscaling to 1080p via ffmpeg lanczos...")
                        upscale_video_1080p(saved_file)
                        upscaled = True
                        w_new, h_new = _probe(saved_file)
                        print(f"[shot] {name}: upscaled successfully to {w_new}x{h_new}")
                    else:
                        print(f"[shot] {name}: video is 1080p ({w}x{h}) from Flow")

                if saved_file:
                    record_credit_ledger(
                        model=model_name,
                        duration=dur,
                        credits_reported=credits_reported or est_credits_per_clip,
                        prompt_tag=name,
                        file=saved_file,
                        purpose=purpose,
                    )

                manifest_shots.append({
                    "name": name,
                    "prompt": prompt,
                    "frame": str(frame),
                    "model": model_name,
                    "duration": dur,
                    "estimated_credits": credits_reported or est_credits_per_clip,
                    "file": file_rel,
                    "purpose": purpose,
                    "ai_generated": True,
                    "upscaled": upscaled,
                })
                print(f"[shot] {name}: saved {file_rel} (est. {credits_reported or est_credits_per_clip} credits, upscaled: {upscaled})")

                # Save intermediate manifest
                manifest_data = {
                    "ref": str(Path(ref).resolve()) if ref else None,
                    "model": model_name,
                    "duration": dur,
                    "purpose": purpose,
                    "estimated_credits_per_clip": credits_reported or est_credits_per_clip,
                    "total_estimated_credits": len(manifest_shots) * (credits_reported or est_credits_per_clip),
                    "ai_generated": True,
                    "upscaled": any(s.get("upscaled", False) for s in manifest_shots),
                    "shots": manifest_shots,
                }
                (out / "manifest.json").write_text(json.dumps(manifest_data, indent=2, ensure_ascii=False), encoding="utf-8")
        finally:
            close_context(ctx, page)

    manifest_data = {
        "ref": str(Path(ref).resolve()) if ref else None,
        "model": model_name,
        "duration": dur,
        "purpose": purpose,
        "estimated_credits_per_clip": credits_reported or est_credits_per_clip,
        "total_estimated_credits": len(manifest_shots) * (credits_reported or est_credits_per_clip),
        "ai_generated": True,
        "upscaled": any(s.get("upscaled", False) for s in manifest_shots),
        "shots": manifest_shots,
    }
    manifest_path = out / "manifest.json"
    manifest_path.write_text(json.dumps(manifest_data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"manifest written to {manifest_path} (total {manifest_data['total_estimated_credits']} credits)")
    return manifest_shots


def add_parser(sub):
    ap = sub.add_parser("flow", help="Google Flow: generate images / videos (Playwright)")
    s = ap.add_subparsers(dest="cmd", required=True)
    s.add_parser("login", help="sign in to Google once in the webauto profile").set_defaults(func=lambda a: login())
    e = s.add_parser("export-session", help="save the signed-in profile's session to a file, for --session on a server")
    e.add_argument("--out", required=True)
    e.set_defaults(func=lambda a: export_session(a.out))
    g = s.add_parser("generate", help="generate and download")
    g.add_argument("--mode", choices=["image", "video"], default="image")
    src = g.add_mutually_exclusive_group(required=True)
    src.add_argument("--prompt")
    src.add_argument("--prompts-file", help="'name | prompt' per line, '#' comments. Image mode saves "
                     "<name>.png and skips names already in --out (rerun = resume)")
    g.add_argument("--out", default=str(default_out("flow")))
    g.add_argument("--model", help="substring of the model name (default Nano Banana Pro / Omni 1.2 Flash)")
    g.add_argument("--count", type=int, choices=[1, 2, 3, 4], default=1, help="outputs per prompt")
    g.add_argument("--duration", type=int, default=8, help="video seconds (4-15 for slider models, 4/6/8/10 for radio models)")
    g.add_argument("--ratio", choices=["16:9", "4:3", "1:1", "3:4", "9:16"])
    g.add_argument("--res", choices=["360p", "720p"], help="video generation resolution")
    g.add_argument("--quality", choices=["720p", "1080p", "4K"], default="720p", help="video download quality")
    g.add_argument("--image-size", choices=list(IMAGE_SIZES),
                   help="image download size: 1K = original 1376 px (preview src), 2K = Flow upscale 2752 px "
                        "(free, ~15 s, needs a window). Default 2K, or 1K with --headless")
    g.add_argument("--image", help="video mode: start-frame image (image-to-video)")
    g.add_argument("--timeout", type=int, help="seconds per prompt (default 240 image / 900 video)")
    g.add_argument("--headless", action="store_true", help="no Chrome window (the profile must be signed in already)")
    g.add_argument("--session", help="session file from `flow export-session` instead of the profile "
                   "(default: WEBAUTO_FLOW_SESSION)")
    g.add_argument("--strip-mark", choices=["crop", "fill", "delogo", "off"], default="crop",
                   help="remove the corner mark (agent UI: 'AI' pill at 1K, large sparkle at 2K; fill cannot "
                        "patch those, use crop). Image: crop/fill/off; crop cuts the known corner box even if "
                        "detection misses, keeping aspect (measured 1K/2K 16:9 and 9:16 cut right OR bottom, other "
                        "sizes right AND bottom); fill inpaints only a detected sparkle, else warns and leaves the "
                        "file. Video: crop (cut right and bottom, scale back) / delogo / off. Default crop")
    g.add_argument("--keep-raw", action="store_true",
                   help="also keep the untouched download as *_raw when a sparkle was removed")
    g.add_argument("--max-per-project", type=int,
                   help="open a new Flow project after N outputs: default 2 for video (avoids the 3rd clip "
                        f"bug), {IMAGE_MAX_PER_PROJECT} for image; 0 = never")
    g.add_argument("--max-image-credits", type=float,
                   help="image mode: stop when one prompt took more than this many credits off the balance")
    g.add_argument("--purpose", default="library", help="clip purpose for credit ledger (e.g. long_id or library)")
    g.add_argument("--fallback-model", action="append",
                   help="image mode: model to switch to when the current one hits its limit (repeatable; "
                        "default none: images stay on Nano Banana Pro, owner rule 30/11)")
    g.add_argument("--wait-limit", type=float, default=0,
                   help="image mode: when the model hits its limit, close the browser and retry every "
                        "--limit-poll minutes for up to this many hours (default 0 = stop)")
    g.add_argument("--limit-poll", type=float, default=60, help="minutes between retries with --wait-limit")
    g.set_defaults(func=_run_generate)

    sh = s.add_parser("shots", help="generate video shots from reference image and shots file")
    sh.add_argument("--ref", required=True, help="reference character image (image-to-video)")
    sh.add_argument("--shots", required=True, help="path to shots file ('name | prompt [| frame=<path>]')")
    sh.add_argument("--out", default=str(default_out("flow")), help="output directory")
    sh.add_argument("--model", default="omni12", help="omni12 / Omni 1.2 Flash (default 24 credit/8s) or omni1.1 / Omni 1.1 Flash")
    sh.add_argument("--duration", type=int, default=8, help="video duration in seconds (default 8, 4-15)")
    sh.add_argument("--ratio", choices=["16:9", "4:3", "1:1", "3:4", "9:16"])
    sh.add_argument("--res", choices=["360p", "720p"], help="video generation resolution")
    sh.add_argument("--quality", choices=["720p", "1080p", "4K"], default="1080p", help="video download quality (default 1080p)")
    sh.add_argument("--timeout", type=int, help="seconds per shot (default 900)")
    sh.add_argument("--headless", action="store_true", help="no Chrome window")
    sh.add_argument("--session", help="session file from `flow export-session`")
    sh.add_argument("--strip-mark", choices=["crop", "delogo", "off"], default="crop", help="remove the Gemini sparkle (default crop)")
    sh.add_argument("--keep-raw", action="store_true", help="also keep the untouched download as *_raw")
    sh.add_argument("--max-per-project", type=int, default=2, help="max clips per Flow project before creating a new one (default 2)")
    sh.add_argument("--purpose", default="library", help="clip purpose for credit ledger and manifest (e.g. long_id or library)")
    sh.add_argument("--no-still", action="store_true",
                    help="stop on a policy-blocked shot instead of making a still push-in clip")
    sh.set_defaults(func=_run_shots)


def _run_generate(a):
    prompts = [(slug(a.prompt, 30) or "p1", a.prompt)] if a.prompt else parse_prompts(a.prompts_file)
    deadline = time.time() + (a.wait_limit or 0) * 3600
    while True:
        try:
            generate(prompts, a.out, a.mode, a.model, a.count, a.duration, a.ratio, a.res, a.quality, a.image,
                     a.timeout, a.headless, a.session, strip_mark=a.strip_mark, keep_raw=a.keep_raw,
                     image_size=a.image_size, max_per_project=a.max_per_project, purpose=a.purpose,
                     max_image_credits=a.max_image_credits, fallback_models=_fallbacks(a.fallback_model))
            return
        except LimitReached as e:
            if time.time() + a.limit_poll * 60 > deadline:
                _exit_limit(e, prompts, a)
            # trình duyệt đã đóng (generate thoát khỏi with); chờ rồi chạy lại: ảnh đã có được bỏ qua
            print(f"{e}\nchờ {a.limit_poll} phút rồi thử lại...", flush=True)
            time.sleep(a.limit_poll * 60)


def _exit_limit(e, prompts, a):
    """Usage limit with no waiting left: print the stems still without an image and exit LIMIT_EXIT (not 1)."""
    todo, _ = pending_prompts(prompts, a.out) if a.mode == "image" else (prompts, [])
    print(e, file=sys.stderr, flush=True)
    print("LIMIT_MISSING: " + " ".join(stem for stem, _ in todo), flush=True)
    raise SystemExit(LIMIT_EXIT)


def _fallbacks(values):
    if not values:
        return IMAGE_FALLBACK_MODELS
    return tuple(v for v in values if v.strip().lower() != "none")


def _run_shots(a):
    shots = parse_shots_file(a.shots, a.ref)
    try:
        shots_generate(shots, a.out, ref=a.ref, model=a.model, duration=a.duration, ratio=a.ratio, res=a.res,
                       quality=a.quality, timeout=a.timeout, headless=a.headless, session=a.session,
                       strip_mark=a.strip_mark, keep_raw=a.keep_raw, max_per_project=a.max_per_project,
                       purpose=a.purpose, still_on_block=not a.no_still)
    except LimitReached as e:
        print(e, file=sys.stderr, flush=True)
        raise SystemExit(LIMIT_EXIT)
