"""Bing Image Creator (bing.com/images/create): 4 images per prompt, 3:2, plus a local 16:9 center crop.

Same two engines as leonardo.py: `pw` (default) runs headless Playwright on ~/.webauto_profiles/bing (sign in
once with `webauto bing login`) and saves each download straight into the dated folder; `browsentic` drives
the owner's signed-in Chrome and reads its Downloads folder over ssh (leonardo.remote_list / pick_new_image /
remote_copy, LEONARDO_SSH_HOST required), leaving the original there.

Bing's own numbers (its FAQ): 15 fast creations per day, then it keeps going at standard (slower) speed,
up to 200 prompts per 24 h. One Generate = one creation = 4 images (~40 s). The tool never turns on the
"use Rewards points" setting and never touches the watermark setting. It stops on a captcha / human check,
"unusual activity", a content-policy block, or any limit / standard-speed notice, and does not retry.
"""
import asyncio
import json
import re
import subprocess
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path

from . import auth
from .browsentic import browser, run
from .common import add_engine_args, default_out, parse_prompts, slug
from .leonardo import (_ssh_host, add_entry, all_buttons, check_stems, day_dir, download_ext, load_manifest,
                       pick_new_image, remote_copy, remote_list, save_manifest)

URL = "https://www.bing.com/images/create/ai-image-generator"
MODEL = "bing-mai-2.6-flash"
RATIO = "3:2"
DEFAULT_PER_DAY = 200  # Bing's FAQ: up to 200 prompts per 24 h (15 fast, then standard speed)
DEFAULT_WAIT_S = 600  # standard speed is slower: wait up to 10 min per prompt
MAX_TIMEOUTS = 3  # consecutive timeouts before the run stops
GAP_S = 6

# Real stops: captcha / human check, "unusual activity", a limit notice. Slow ("standard speed") mode is NOT a stop.
STOP_PHRASES = ("unusual activity", "verify you are human", "captcha", "daily limit", "reached the limit",
                "reached your limit", "come back later", "try again tomorrow", "too many requests")
# A blocked prompt: skip it, log it, go on with the next one.
BLOCK_PHRASES = ("content warning", "unsafe image content", "prompt has been blocked", "has been blocked")


class PromptBlocked(Exception):
    pass


class PromptTimeout(Exception):
    pass


# ---- pure parts -------------------------------------------------------------------------------------------

def parse_prompt_file(path):
    """.json: list (or {"prompts": [...]}) of strings or {"prompt","name"?,"tags"?}; otherwise one prompt per line
    ('name | prompt' ok). -> [{stem, prompt, tags}]. Names must be plain file names, unique in the batch."""
    p = Path(path)
    if p.suffix.lower() == ".json":
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            raw = raw.get("prompts", [])
        if not isinstance(raw, list):
            raise ValueError("JSON must be a list of prompts or {\"prompts\": [...]}")
        out = []
        for i, it in enumerate(raw, 1):
            it = {"prompt": it} if isinstance(it, str) else it
            if not isinstance(it, dict):
                raise ValueError(f"item {i}: expected a string or an object")
            prompt = str(it.get("prompt") or "").strip()
            if not prompt:
                raise ValueError(f"item {i}: empty prompt")
            name = it.get("name")
            stem = f"{i:03d}_{slug(prompt)}" if name is None else (name.strip() if isinstance(name, str) else name)
            out.append(dict(stem=stem, prompt=prompt, tags=[str(t) for t in it.get("tags") or []]))
        return check_stems(out)
    return check_stems([dict(stem=s, prompt=t, tags=[]) for s, t in parse_prompts(p)])


def _entry_time(e):
    try:
        return datetime.fromisoformat(e.get("time", ""))
    except ValueError:
        return None


def recent_entries(manifests, now, hours=24):
    """Entries of the given day-manifests made within the last `hours` (the rolling window of Bing's limit)."""
    cut = now - timedelta(hours=hours)
    return [e for m in manifests for e in m["entries"] if (_entry_time(e) or datetime.min) >= cut]


def done_stems(entries):
    """Stems that need no rerun: images downloaded, or the prompt was blocked (logged, skipped)."""
    return {e["stem"] for e in entries if e.get("files") or e.get("blocked")}


def plan_day(jobs, recent, per_day=DEFAULT_PER_DAY):
    """Jobs not done in the last 24 h, cut to what is left of the prompt budget (every attempt in the window
    counts, blocked ones too). -> (run, left_over)."""
    done = done_stems(recent)
    todo = [j for j in jobs if j["stem"] not in done]
    left = max(per_day - len(recent), 0)
    return todo[:left], todo[left:]


def library_tags(job, base=("minh_hoa_chung", "bing"), extra=()):
    """Tags for the asset library: fixed ones, --tags, then the prompt file's own, without repeats, order kept."""
    seen, out = set(), []
    for t in [*base, *extra, *job.get("tags", [])]:
        t = str(t).strip()
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def library_add_cmd(assets_py, file, job, pham_vi="chung", extra_tags=(), python=None):
    """argv of `library/tools/assets.py add` for one downloaded original. --allow-near: the 4 images of one
    prompt are near-duplicates of each other and must not be rejected as such."""
    return [python or sys.executable, str(assets_py), "add", str(file), "--pham-vi", pham_vi, "--ai",
            "--prompt", job["prompt"], "--tags", ",".join(library_tags(job, extra=extra_tags)), "--allow-near"]


def is_original(name):
    return not Path(name).stem.endswith("_16x9")


def crop_box_16x9(w, h):
    """Center crop box (l, t, r, b) of a w x h image to 16:9, full width kept, height even."""
    nh = round(w * 9 / 16 / 2) * 2
    if nh >= h:  # already as wide as 16:9 or wider: crop the width instead
        nw = round(h * 16 / 9 / 2) * 2
        l = (w - nw) // 2
        return (l, 0, l + nw, h)
    t = (h - nh) // 2
    return (0, t, w, t + nh)


def pick_result_controls(buttons):
    """From the result page's button list: ([thumbnail selectors in order], download selector or None)."""
    thumbs = [x["selector"] for x in buttons
              if "aigc-media-viewer > div:nth-of-type(1)" in x.get("selector", "") and "> button:nth-of-type(" in x.get("selector", "")]
    dl = next((x["selector"] for x in buttons if x.get("text") == "Download" and "aigc-action-bar" in x.get("selector", "")), None)
    return thumbs, dl


def stop_reason(page_text):
    t = (page_text or "").lower()
    return next((ph for ph in STOP_PHRASES if ph in t), None)


def block_reason(page_text):
    t = (page_text or "").lower()
    return next((ph for ph in BLOCK_PHRASES if ph in t), None)


def file_name(stem, n, ext, tag=""):
    return f"{stem}_{n}{tag}{ext}"


# ---- browser steps ----------------------------------------------------------------------------------------

DEFAULT_PROFILE = "bing"
LOGIN_URL = "https://www.bing.com/images/create"
TEXTAREA = "gm-composer-input > textarea"
GENERATE = "gm-generate-btn > button"
PW_THUMBS = "aigc-media-viewer button[aria-label='AI Generated Image']"  # checked live 2026-12-11
DOWNLOAD_WAIT_S = 100  # Bing can take ~60 s to hand the file over


def crop_to_16x9(src, dst):
    try:
        from PIL import Image
    except ImportError:
        return None
    with Image.open(src) as im:
        im.crop(crop_box_16x9(*im.size)).save(dst, quality=95)
    return dst


class Session:
    """Bing page steps shared by both engines (Browsentic call API; the Playwright adapter implements it).
    Engine-specific: waiting for the 4 results and downloading them."""

    def __init__(self, b, headless=False, profile=None):
        self.b, self.headless, self.profile = b, headless, profile
        self.tab_id = None
        self.settle_s = 5

    async def open(self):
        self.tab_id = (await self.b.call("page_openTab", url=URL)).get("tabId")
        await asyncio.sleep(self.settle_s)
        await self.ensure_login()

    async def close(self):
        if self.tab_id:
            try:
                await self.b.call("page_closeTab", tabId=self.tab_id)
            except Exception:
                pass

    async def ensure_login(self):
        async def ok():
            try:
                await self.b.call("page_waitForElement", target={"selector": TEXTAREA})
                return True
            except RuntimeError:
                return False

        if self.headless:  # nobody can sign in in a window that is not shown
            if not await ok():
                raise auth.LoginRequired(f"Bing Image Creator: profile '{self.profile}' is not signed in. Run "
                                         f"`python -m webauto bing login --profile {self.profile}` once.")
            return
        await auth.ensure(ok, "Bing Image Creator", URL)

    async def check_stop(self):
        text = await self.b.text(target={"selector": "body"})
        reason = stop_reason(text)
        if reason:
            raise SystemExit(f"STOP: Bing shows '{reason}'. Not retrying, not changing settings or account.")
        blocked = block_reason(text)
        if blocked:
            raise PromptBlocked(blocked)

    async def ratio_text(self):
        return (await self.b.call("page_extractText", target={"text": "Aspect Ratio"}, maxLength=60)).get("content", "")

    async def ensure_ratio(self):
        if RATIO in await self.ratio_text():
            return
        await self.b.call("page_clickElement", target={"text": "Aspect Ratio"})
        await asyncio.sleep(1)
        await self.b.call("page_clickElement", target={"role": "option", "text": RATIO})
        await asyncio.sleep(1)
        if RATIO not in await self.ratio_text():
            raise SystemExit(f"STOP: could not set the aspect ratio to {RATIO} (page layout changed?).")

    async def prepare(self, job):
        """Fresh page, 3:2, prompt typed. Clicks nothing that uses a creation."""
        await self.b.call("page_navigate", url=URL)
        await asyncio.sleep(3)
        await self.ensure_ratio()
        await self.b.call("page_fillInput", target={"selector": TEXTAREA}, value=job["prompt"])
        await asyncio.sleep(1)
        await self.check_stop()

    async def click_generate(self):
        await self.b.call("page_clickElement", target={"selector": GENERATE})

    async def collect(self, job, folder, files, max_images=4, wait_s=DEFAULT_WAIT_S, say=print):
        """Wait for the results, download up to `max_images` (+ 16:9 crops) into `folder`, appending to `files`.
        Returns the seconds it took for the results to show."""
        t0 = time.time()
        thumbs = await self.wait_results(wait_s)
        took = round(time.time() - t0)
        for n in range(1, min(max_images, len(thumbs)) + 1):
            await self.show(thumbs, n)
            await asyncio.sleep(4)  # the big image swaps a moment after the thumbnail click
            dest = await self.download(job, folder, n)
            if dest is None:
                if files:
                    say(f"    WARNING: image {n} never arrived; keeping the {n - 1} before it.")
                    break
                raise SystemExit("STOP: download missing.")
            files.append(dest)
            crop = await asyncio.to_thread(crop_to_16x9, dest, Path(folder) / file_name(job["stem"], n, dest.suffix, "_16x9"))
            if crop:
                files.append(crop)
        return took


class BrowsenticSession(Session):
    async def wait_results(self, wait_s):
        deadline = time.time() + wait_s
        while time.time() < deadline:
            await asyncio.sleep(5)
            await self.check_stop()
            thumbs, dl = pick_result_controls(await all_buttons(self.b, start=100))
            if dl and len(thumbs) >= 4:
                self.dl = dl
                return thumbs[:4]
        raise PromptTimeout(f"no result within {wait_s}s")

    async def show(self, thumbs, n):
        await self.b.call("page_clickElement", target={"selector": thumbs[n - 1]})

    async def download(self, job, folder, n):
        before_now, before = await asyncio.to_thread(remote_list)
        try:
            await self.b.call("page_clickElement", target={"selector": self.dl})
        except RuntimeError as e:
            raise SystemExit(f"STOP: download refused ({str(e)[:120]}). Browsentic > Guardrails must allow downloads.")
        for _ in range(DOWNLOAD_WAIT_S):
            await asyncio.sleep(1)
            _, now_files = await asyncio.to_thread(remote_list)
            got = pick_new_image(set(before), now_files, before_now)
            if got:
                dest = Path(folder) / file_name(job["stem"], n, Path(got).suffix.lower())
                await asyncio.to_thread(remote_copy, got, dest)
                return dest
        return None


class PwSession(Session):
    """Same steps on a Playwright page: locators for the results, the download event for the files."""

    @property
    def page(self):
        return self.b.page

    def _thumbs(self):
        return self.page.locator(PW_THUMBS)

    async def ratio_text(self):  # the picker reads 'Aspect Ratio: 3:2'
        loc = self.page.get_by_text(re.compile(r"Aspect Ratio:"))
        return await loc.first.inner_text() if await loc.count() else ""

    def _download_button(self):
        return self.page.locator("aigc-action-bar").get_by_role("button", name="Download").first

    async def viewer_state(self):
        """(data-status of aigc-media-viewer, its data-error-scenario, ready thumbnails). While generating the
        viewer reads data-status="pending" and the 4 thumbnails are disabled with an empty <img src> (lazy
        images never load headless, so the src attribute is what counts)."""
        viewer = self.page.locator("aigc-media-viewer").first
        if not await viewer.count():
            return None, None, 0
        ready = await self._thumbs().evaluate_all(
            "els => els.filter(b => !b.disabled && [...b.querySelectorAll('img')].some(i => i.getAttribute('src'))).length")
        return await viewer.get_attribute("data-status"), await viewer.get_attribute("data-error-scenario"), ready

    async def wait_results(self, wait_s):
        deadline = time.time() + wait_s
        status = scenario = None
        ready = 0
        settled = None
        while time.time() < deadline:
            await asyncio.sleep(5)
            await self.check_stop()
            status, scenario, ready = await self.viewer_state()
            if status and any(w in status.lower() for w in ("error", "fail")):
                raise SystemExit(f"STOP: Bing result status '{status}' ({scenario}). Not retrying.")
            if status == "pending" or not await self._download_button().count():
                continue
            if ready >= 4:
                return list(range(4))
            settled = settled or time.time()
            if time.time() - settled > 15:  # finished, but fewer thumbnails usable: take what there is
                idx = await self._thumbs().evaluate_all("els => els.map((b, i) => b.disabled ? -1 : i).filter(i => i >= 0)")
                return idx or [None]  # None: only the image already shown
        raise PromptTimeout(f"no result within {wait_s}s (viewer status {status}, {ready} thumbnails ready)")

    async def show(self, thumbs, n):
        if thumbs[n - 1] is not None:
            await self._thumbs().nth(thumbs[n - 1]).click()

    async def download(self, job, folder, n):
        Path(folder).mkdir(parents=True, exist_ok=True)
        try:
            async with self.page.expect_download(timeout=DOWNLOAD_WAIT_S * 1000) as pending:
                await self._download_button().click()
            d = await pending.value
        except Exception as e:  # Playwright TimeoutError: the file never came
            if "timeout" in type(e).__name__.lower() or "timeout" in str(e).lower():
                return None
            raise
        dest = Path(folder) / file_name(job["stem"], n, download_ext(d.suggested_filename))
        await d.save_as(str(dest))
        return dest


@asynccontextmanager
async def open_session(engine="pw", profile=DEFAULT_PROFILE, headed=False):
    """pw: Playwright on ~/.webauto_profiles/<profile> (headless unless `headed`); browsentic: the owner's Chrome."""
    if engine == "pw":
        from . import pw_browser
        profile = profile or DEFAULT_PROFILE
        async with pw_browser.pw_browser(profile, headless=not headed) as b:
            yield PwSession(b, headless=not headed, profile=profile)
    elif engine == "browsentic":
        _ssh_host()  # refuse before any browser opens
        async with browser() as b:
            yield BrowsenticSession(b)
    else:
        raise ValueError(f"unknown engine '{engine}' (pw or browsentic)")


def load_recent(out, now=None):
    now = now or datetime.now()
    days = [(now - timedelta(days=d)).date().isoformat() for d in (0, 1)]
    return recent_entries([load_manifest(day_dir(out, d)) for d in days], now)


async def images(jobs, out, per_day=DEFAULT_PER_DAY, say=print, max_images=4, wait_s=DEFAULT_WAIT_S,
                 engine="pw", profile=DEFAULT_PROFILE, headed=False):
    folder = day_dir(out, None)
    manifest = load_manifest(folder)
    todo, _ = plan_day(jobs, load_recent(out), per_day)
    if not todo:
        say("Nothing to run (all done in the last 24 h, or the per-day budget is used up).")
        return manifest
    timeouts = 0
    async with open_session(engine, profile, headed) as s:
        try:
            await s.open()
            for k, job in enumerate(todo, 1):
                say(f"[{k}/{len(todo)}] {job['stem']}")
                t0 = time.time()
                entry_job = dict(job, model=MODEL, size=RATIO, count=4)
                files, extra, attempted = [], {}, False
                try:
                    await s.prepare(job)
                    await s.click_generate()
                    attempted = True  # the creation now counts against Bing's limit: log it whatever happens
                    extra["seconds"] = await s.collect(job, folder, files, max_images=max_images, wait_s=wait_s, say=say)
                    timeouts = 0
                except PromptBlocked as e:
                    attempted = True  # logged, so a rerun skips it
                    extra.update(blocked=str(e), seconds=round(time.time() - t0))
                    say(f"    BLOCKED by Bing ({e}); logged, skipping this prompt.")
                    timeouts = 0
                except PromptTimeout as e:
                    timeouts += 1
                    extra.update(timeout=str(e), seconds=round(time.time() - t0))
                    say(f"    TIMEOUT {timeouts}/{MAX_TIMEOUTS}: {e} (logged as an attempt, not as done; a rerun retries it).")
                    if timeouts >= MAX_TIMEOUTS:
                        raise SystemExit(f"STOP: {MAX_TIMEOUTS} timeouts in a row.")
                finally:
                    if attempted:
                        add_entry(manifest, entry_job, files, 0)
                        manifest["entries"][-1].update(extra)
                        if job.get("tags"):
                            manifest["entries"][-1]["tags"] = job["tags"]
                        save_manifest(folder, manifest)
                if "blocked" in extra or "timeout" in extra:
                    continue
                say(f"    {len(files)} file(s), {extra.get('seconds')}s to results; prompts in last 24 h: "
                    f"{len(load_recent(out))}/{per_day}")
                if k < len(todo):
                    await asyncio.sleep(GAP_S)
        finally:
            await s.close()
    return manifest


def assets_py():
    return Path(__file__).resolve().parents[2] / "library" / "tools" / "assets.py"


def import_library(out, day=None, pham_vi="chung", extra_tags=(), dry_run=False, say=print, upscale=False, upscaler=None):
    """Register the downloaded originals (not the 16:9 crops) of a day in the asset library, one `assets.py add`
    per file. Files must sit inside the repo checkout (assets.py refuses others); `--out` has to point there.
    upscale=True: each original also gets `<stem>_up2x.jpg` (hf_upscale, 2x); the library then registers the up2x file INSTEAD
    of the original (assets.py add registers in place; the original stays on disk beside it). Failure -> original is registered."""
    from . import upscale as U
    folder = day_dir(out, day)
    manifest = load_manifest(folder)
    tool = assets_py()
    n = failed = 0
    for e in manifest["entries"]:
        for name in e.get("files", []):
            if not is_original(name):
                continue
            f = Path(folder) / name
            tags = list(extra_tags)
            if upscale:
                if dry_run:
                    up = U.up_path(f)
                else:
                    up = U.upscale_many([f], say=say, upscaler=upscaler).get(f)
                if up:
                    f, tags = Path(up), tags + ["up2x"]
            cmd = library_add_cmd(tool, f, e, pham_vi, tags)
            if dry_run:
                say("  " + " ".join(cmd[2:]))
                continue
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=str(tool.parents[2]))
            if r.returncode == 0:
                n += 1
            else:
                failed += 1
                say(f"    assets.py add failed for {name}: {(r.stderr or r.stdout).strip()[-200:]}")
    say(f"imported {n} file(s), {failed} failed.")
    return n, failed


# ---- CLI --------------------------------------------------------------------------------------------------

def add_parser(sub):
    ap = sub.add_parser("bing", help="Bing Image Creator: 4 images per prompt (3:2 + local 16:9 crop)")
    s = ap.add_subparsers(dest="cmd", required=True)
    lg = s.add_parser("login", help="open a window on the Playwright profile to sign in once")
    lg.add_argument("--profile", default=DEFAULT_PROFILE, help="profile name in ~/.webauto_profiles (default %(default)s)")
    lg.set_defaults(func=_run_login)
    r = s.add_parser("images", help="generate and download images")
    r.add_argument("--prompts-file", required=True, help=".txt (one prompt per line, 'name | prompt') or .json")
    r.add_argument("--out", default=str(default_out("bing")), help="output root; images go to <out>/<date>/")
    r.add_argument("--per-day", type=int, default=DEFAULT_PER_DAY, help="prompts per day at most (default %(default)s)")
    r.add_argument("--max-images", type=int, default=4, choices=(1, 2, 3, 4), help="download only the first N of the 4 images")
    r.add_argument("--wait", type=int, default=DEFAULT_WAIT_S, help="max seconds to wait for one prompt's images (default %(default)s)")
    r.add_argument("--import-library", action="store_true", help="afterwards register the originals in library/tools/assets.py (out must be inside the repo)")
    r.add_argument("--tags", default="", help="extra library tags, comma separated (with --import-library)")
    r.add_argument("--upscale", action="store_true", help="with --import-library: 2x upscale each original and register the up2x file")
    r.add_argument("--dry-run", action="store_true", help="only print the plan, open no browser")
    add_engine_args(r, DEFAULT_PROFILE)
    r.set_defaults(func=_run_images)
    i = s.add_parser("import", help="register already downloaded originals in the asset library (assets.py add)")
    i.add_argument("--out", required=True, help="the output root used for `bing images` (must be inside the repo)")
    i.add_argument("--date", default=None, help="day folder YYYY-MM-DD (default today)")
    i.add_argument("--pham-vi", default="chung")
    i.add_argument("--tags", default="")
    i.add_argument("--dry-run", action="store_true")
    i.add_argument("--upscale", action="store_true", help="also write <stem>_up2x.jpg (Real-ESRGAN 2x) and register that instead of the original")
    i.set_defaults(func=_run_import)


def _extra_tags(text):
    return [t.strip() for t in (text or "").split(",") if t.strip()]


def _run_images(a):
    jobs = parse_prompt_file(a.prompts_file)
    recent = load_recent(a.out)
    plan, left = plan_day(jobs, recent, a.per_day)
    print(f"{len(jobs)} prompts, {len(recent)} attempts in the last 24 h, {len(plan)} to run (per-day {a.per_day}), "
          f"{len(left)} left for another day.")
    if a.dry_run:
        for j in plan:
            print(f"  {j['stem']}")
        return
    if plan:
        run(images(plan, a.out, a.per_day, max_images=a.max_images, wait_s=a.wait,
                   engine=a.engine, profile=a.profile, headed=a.headed))
    else:
        print("Nothing to run; no browser opened.")
    if a.import_library:
        import_library(a.out, pham_vi="chung", extra_tags=_extra_tags(a.tags), upscale=a.upscale)


def _run_login(a):
    from .pw_browser import login_window
    run(login_window(a.profile, LOGIN_URL))


def _run_import(a):
    n, failed = import_library(a.out, a.date, a.pham_vi, _extra_tags(a.tags), a.dry_run, upscale=a.upscale)
    if failed:
        raise SystemExit(1)
