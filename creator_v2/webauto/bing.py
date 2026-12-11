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
import time
from pathlib import Path

from . import auth
from .browsentic import browser, run
from .common import default_out, parse_prompts, slug
from .leonardo import (add_entry, day_dir, done_stems, load_manifest, pick_new_image, remote_copy, remote_list,
                       save_manifest)

URL = "https://www.bing.com/images/create/ai-image-generator"
MODEL = "bing-mai-2.6-flash"
RATIO = "3:2"
DEFAULT_PER_DAY = 15  # = Bing's free fast creations; raise with --per-day only knowingly (hard cap 200/24 h)
GAP_S = 6

STOP_PHRASES = ("unusual activity", "verify you are human", "captcha", "content warning", "unsafe image content",
                "prompt has been blocked", "daily limit", "reached the limit", "reached your limit",
                "standard speed", "standard creation", "try again tomorrow", "use rewards points",
                "too many requests")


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
            out.append(dict(stem=it.get("name") or f"{i:03d}_{slug(prompt)}", prompt=prompt))
        return out
    return [dict(stem=s, prompt=t) for s, t in parse_prompts(p)]


def plan_day(jobs, done_today, per_day=DEFAULT_PER_DAY):
    """Jobs not yet done today, cut to what is left of the daily prompt budget. -> (run, left_over)."""
    todo = [j for j in jobs if j["stem"] not in done_today]
    left = max(per_day - len(done_today), 0)
    return todo[:left], todo[left:]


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


def file_name(stem, n, ext, tag=""):
    return f"{stem}_{n}{tag}{ext}"


# ---- browser steps ----------------------------------------------------------------------------------------

TEXTAREA = "gm-composer-input > textarea"
GENERATE = "gm-generate-btn > button"


async def check_stop(b):
    reason = stop_reason(await b.text(target={"selector": "body"}))
    if reason:
        raise SystemExit(f"STOP: Bing shows '{reason}'. Not retrying, not changing settings or account.")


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


async def wait_results(b, wait_s=180):
    deadline = time.time() + wait_s
    while time.time() < deadline:
        await asyncio.sleep(4)
        await check_stop(b)
        info = await b.call("page_getPageInfo", maxPerKind=60)
        thumbs, dl = pick_result_controls(info.get("interactive", {}).get("buttons", []))
        if dl and len(thumbs) >= 4:
            return thumbs[:4], dl
    raise SystemExit(f"STOP: no result within {wait_s}s (check the Bing page).")


def crop_to_16x9(src, dst):
    try:
        from PIL import Image
    except ImportError:
        return None
    with Image.open(src) as im:
        im.crop(crop_box_16x9(*im.size)).save(dst, quality=95)
    return dst


async def one_prompt(b, job, folder, say=print, max_images=4):
    await b.call("page_navigate", url=URL)
    await asyncio.sleep(3)
    await ensure_ratio(b)
    await b.call("page_fillInput", target={"selector": TEXTAREA}, value=job["prompt"])
    await asyncio.sleep(1)
    await check_stop(b)
    t0 = time.time()
    await b.call("page_clickElement", target={"selector": GENERATE})
    thumbs, dl = await wait_results(b)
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


async def images(jobs, out, per_day=DEFAULT_PER_DAY, say=print, max_images=4):
    folder = day_dir(out, None)
    manifest = load_manifest(folder)
    todo, _ = plan_day(jobs, done_stems(manifest), per_day)
    async with browser() as b:
        tab_id = (await b.call("page_openTab", url=URL)).get("tabId")
        try:
            await asyncio.sleep(5)
            await ensure_login(b)
            for k, job in enumerate(todo, 1):
                say(f"[{k}/{len(todo)}] {job['stem']}")
                files, took = await one_prompt(b, job, folder, say=say, max_images=max_images)
                add_entry(manifest, dict(job, model=MODEL, size=RATIO, count=4), files, 0)
                manifest["entries"][-1]["seconds"] = took
                save_manifest(folder, manifest)
                say(f"    {len(files)} file(s) in {took}s (Generate to results); prompts today {len(done_stems(manifest))}/{per_day}")
                if k < len(todo):
                    await asyncio.sleep(GAP_S)
        finally:
            if tab_id:
                try:
                    await b.call("page_closeTab", tabId=tab_id)
                except Exception:
                    pass
    return manifest


# ---- CLI --------------------------------------------------------------------------------------------------

def add_parser(sub):
    ap = sub.add_parser("bing", help="Bing Image Creator: 4 images per prompt (3:2 + local 16:9 crop)")
    s = ap.add_subparsers(dest="cmd", required=True)
    r = s.add_parser("images", help="generate and download images")
    r.add_argument("--prompts-file", required=True, help=".txt (one prompt per line, 'name | prompt') or .json")
    r.add_argument("--out", default=str(default_out("bing")), help="output root; images go to <out>/<date>/")
    r.add_argument("--per-day", type=int, default=DEFAULT_PER_DAY, help="prompts per day at most (default %(default)s)")
    r.add_argument("--max-images", type=int, default=4, choices=(1, 2, 3, 4), help="download only the first N of the 4 images")
    r.add_argument("--dry-run", action="store_true", help="only print the plan, open no browser")
    r.set_defaults(func=_run_images)


def _run_images(a):
    jobs = parse_prompt_file(a.prompts_file)
    manifest = load_manifest(day_dir(a.out))
    done = done_stems(manifest)
    plan, left = plan_day(jobs, done, a.per_day)
    print(f"{len(jobs)} prompts, {len(done)} done today, {len(plan)} to run (per-day {a.per_day}), {len(left)} left for another day.")
    if a.dry_run:
        for j in plan:
            print(f"  {j['stem']}")
        return
    run(images(plan, a.out, a.per_day, max_images=a.max_images))
