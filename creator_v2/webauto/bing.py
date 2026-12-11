"""Bing Image Creator (bing.com/images/create): 4 images per prompt, 3:2, plus a local 16:9 center crop.

Same machinery as leonardo.py: Browsentic drives the owner's signed-in Chrome, the downloaded files are
read from the Chrome machine's Downloads folder over ssh (leonardo.remote_list / pick_new_image /
remote_copy, LEONARDO_SSH_HOST), the original there is left in place.

Bing's own numbers (its FAQ): 15 fast creations per day, then it keeps going at standard (slower) speed,
up to 200 prompts per 24 h. One Generate = one creation = 4 images (~40 s). The tool never turns on the
"use Rewards points" setting and never touches the watermark setting. It stops on a captcha / human check,
"unusual activity", a content-policy block, or any limit / standard-speed notice, and does not retry.
"""
import asyncio
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from . import auth
from .browsentic import browser, run
from .common import default_out, parse_prompts, slug
from .leonardo import (add_entry, day_dir, load_manifest, pick_new_image, remote_copy, remote_list,
                       save_manifest)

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
    """.json: list of strings or {"prompt","name"?}; otherwise one prompt per line ('name | prompt' ok). -> [{stem, prompt}]."""
    p = Path(path)
    if p.suffix.lower() == ".json":
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            raw = raw.get("prompts", [])
        out = []
        for i, it in enumerate(raw, 1):
            it = {"prompt": it} if isinstance(it, str) else it
            prompt = (it.get("prompt") or "").strip()
            if not prompt:
                raise ValueError(f"item {i}: empty prompt")
            out.append(dict(stem=it.get("name") or f"{i:03d}_{slug(prompt)}", prompt=prompt,
                            tags=[str(t) for t in it.get("tags", [])]))
        return out
    return [dict(stem=s, prompt=t, tags=[]) for s, t in parse_prompts(p)]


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

TEXTAREA = "gm-composer-input > textarea"
GENERATE = "gm-generate-btn > button"


async def check_stop(b):
    text = await b.text(target={"selector": "body"})
    reason = stop_reason(text)
    if reason:
        raise SystemExit(f"STOP: Bing shows '{reason}'. Not retrying, not changing settings or account.")
    blocked = block_reason(text)
    if blocked:
        raise PromptBlocked(blocked)


async def ensure_login(b):
    async def ok():
        try:
            await b.call("page_waitForElement", target={"selector": TEXTAREA})
            return True
        except RuntimeError:
            return False

    await auth.ensure(ok, "Bing Image Creator", URL)


async def ensure_ratio(b):
    info = await b.call("page_extractText", target={"text": "Aspect Ratio"}, maxLength=60)
    if RATIO in info.get("content", ""):
        return
    await b.call("page_clickElement", target={"text": "Aspect Ratio"})
    await asyncio.sleep(1)
    await b.call("page_clickElement", target={"role": "option", "text": RATIO})
    await asyncio.sleep(1)


async def wait_results(b, wait_s=DEFAULT_WAIT_S):
    deadline = time.time() + wait_s
    while time.time() < deadline:
        await asyncio.sleep(5)
        await check_stop(b)
        info = await b.call("page_getPageInfo", maxPerKind=60)
        thumbs, dl = pick_result_controls(info.get("interactive", {}).get("buttons", []))
        if dl and len(thumbs) >= 4:
            return thumbs[:4], dl
    raise PromptTimeout(f"no result within {wait_s}s")


def crop_to_16x9(src, dst):
    try:
        from PIL import Image
    except ImportError:
        return None
    with Image.open(src) as im:
        im.crop(crop_box_16x9(*im.size)).save(dst, quality=95)
    return dst


async def one_prompt(b, job, folder, say=print, max_images=4, wait_s=DEFAULT_WAIT_S):
    await b.call("page_navigate", url=URL)
    await asyncio.sleep(3)
    await ensure_ratio(b)
    await b.call("page_fillInput", target={"selector": TEXTAREA}, value=job["prompt"])
    await asyncio.sleep(1)
    await check_stop(b)
    t0 = time.time()
    await b.call("page_clickElement", target={"selector": GENERATE})
    thumbs, dl = await wait_results(b, wait_s)
    took = round(time.time() - t0)
    files = []
    for n, tsel in enumerate(thumbs[:max_images], 1):
        await b.call("page_clickElement", target={"selector": tsel})
        await asyncio.sleep(4)  # the big image swaps a moment after the thumbnail click
        before_now, before = await asyncio.to_thread(remote_list)
        names = set(before)
        try:
            await b.call("page_clickElement", target={"selector": dl})
        except RuntimeError as e:
            raise SystemExit(f"STOP: download refused ({str(e)[:120]}). Browsentic > Guardrails must allow downloads.")
        got = None
        for _ in range(100):  # Bing can take ~60 s to hand the file over
            await asyncio.sleep(1)
            _, now_files = await asyncio.to_thread(remote_list)
            got = pick_new_image(names, now_files, before_now)
            if got:
                break
        if not got:
            if files:
                say(f"    WARNING: image {n} never arrived in the downloads folder; keeping the {n - 1} before it.")
                break
            raise SystemExit("STOP: download missing in the remote downloads folder.")
        dest = Path(folder) / file_name(job["stem"], n, Path(got).suffix.lower())
        await asyncio.to_thread(remote_copy, got, dest)
        files.append(dest)
        crop = await asyncio.to_thread(crop_to_16x9, dest, Path(folder) / file_name(job["stem"], n, dest.suffix, "_16x9"))
        if crop:
            files.append(crop)
    return files, took


def load_recent(out, now=None):
    now = now or datetime.now()
    days = [(now - timedelta(days=d)).date().isoformat() for d in (0, 1)]
    return recent_entries([load_manifest(day_dir(out, d)) for d in days], now)


async def images(jobs, out, per_day=DEFAULT_PER_DAY, say=print, max_images=4, wait_s=DEFAULT_WAIT_S):
    folder = day_dir(out, None)
    manifest = load_manifest(folder)
    recent = load_recent(out)
    todo, _ = plan_day(jobs, recent, per_day)
    timeouts = 0
    async with browser() as b:
        tab_id = (await b.call("page_openTab", url=URL)).get("tabId")
        try:
            await asyncio.sleep(5)
            await ensure_login(b)
            for k, job in enumerate(todo, 1):
                say(f"[{k}/{len(todo)}] {job['stem']}")
                t0 = time.time()
                entry_job = dict(job, model=MODEL, size=RATIO, count=4)
                try:
                    files, took = await one_prompt(b, job, folder, say=say, max_images=max_images, wait_s=wait_s)
                except PromptBlocked as e:
                    add_entry(manifest, entry_job, [], 0)
                    manifest["entries"][-1].update(blocked=str(e), seconds=round(time.time() - t0))
                    save_manifest(folder, manifest)
                    say(f"    BLOCKED by Bing ({e}); logged, skipping this prompt.")
                    timeouts = 0
                    continue
                except PromptTimeout as e:
                    timeouts += 1
                    say(f"    TIMEOUT {timeouts}/{MAX_TIMEOUTS}: {e} (not logged as done; a rerun retries it).")
                    if timeouts >= MAX_TIMEOUTS:
                        raise SystemExit(f"STOP: {MAX_TIMEOUTS} timeouts in a row.")
                    continue
                timeouts = 0
                add_entry(manifest, entry_job, files, 0)
                manifest["entries"][-1]["seconds"] = took
                if job.get("tags"):
                    manifest["entries"][-1]["tags"] = job["tags"]
                save_manifest(folder, manifest)
                say(f"    {len(files)} file(s), {took}s to results; prompts in last 24 h: {len(load_recent(out))}/{per_day}")
                if k < len(todo):
                    await asyncio.sleep(GAP_S)
        finally:
            if tab_id:
                try:
                    await b.call("page_closeTab", tabId=tab_id)
                except Exception:
                    pass
    return manifest


def assets_py():
    return Path(__file__).resolve().parents[2] / "library" / "tools" / "assets.py"


def import_library(out, day=None, pham_vi="chung", extra_tags=(), dry_run=False, say=print):
    """Register the downloaded originals (not the 16:9 crops) of a day in the asset library, one `assets.py add`
    per file. Files must sit inside the repo checkout (assets.py refuses others); `--out` has to point there."""
    folder = day_dir(out, day)
    manifest = load_manifest(folder)
    tool = assets_py()
    n = failed = 0
    for e in manifest["entries"]:
        for name in e.get("files", []):
            if not is_original(name):
                continue
            cmd = library_add_cmd(tool, Path(folder) / name, e, pham_vi, extra_tags)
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
    r = s.add_parser("images", help="generate and download images")
    r.add_argument("--prompts-file", required=True, help=".txt (one prompt per line, 'name | prompt') or .json")
    r.add_argument("--out", default=str(default_out("bing")), help="output root; images go to <out>/<date>/")
    r.add_argument("--per-day", type=int, default=DEFAULT_PER_DAY, help="prompts per day at most (default %(default)s)")
    r.add_argument("--max-images", type=int, default=4, choices=(1, 2, 3, 4), help="download only the first N of the 4 images")
    r.add_argument("--wait", type=int, default=DEFAULT_WAIT_S, help="max seconds to wait for one prompt's images (default %(default)s)")
    r.add_argument("--import-library", action="store_true", help="afterwards register the originals in library/tools/assets.py (out must be inside the repo)")
    r.add_argument("--tags", default="", help="extra library tags, comma separated (with --import-library)")
    r.add_argument("--dry-run", action="store_true", help="only print the plan, open no browser")
    r.set_defaults(func=_run_images)
    i = s.add_parser("import", help="register already downloaded originals in the asset library (assets.py add)")
    i.add_argument("--out", required=True, help="the output root used for `bing images` (must be inside the repo)")
    i.add_argument("--date", default=None, help="day folder YYYY-MM-DD (default today)")
    i.add_argument("--pham-vi", default="chung")
    i.add_argument("--tags", default="")
    i.add_argument("--dry-run", action="store_true")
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
    run(images(plan, a.out, a.per_day, max_images=a.max_images, wait_s=a.wait))
    if a.import_library:
        import_library(a.out, pham_vi="chung", extra_tags=_extra_tags(a.tags))


def _run_import(a):
    n, failed = import_library(a.out, a.date, a.pham_vi, _extra_tags(a.tags), a.dry_run)
    if failed:
        raise SystemExit(1)
