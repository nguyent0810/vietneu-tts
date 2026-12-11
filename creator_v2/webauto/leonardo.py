"""Leonardo.ai (app.leonardo.ai): batch 16:9 images from a prompt list, inside a daily credit budget.

Drives the owner's signed-in Chrome through Browsentic (same client as muse/chatgpt). Nothing here types
a password, solves a captcha or buys anything. On a human check, usage limit, upgrade dialog or a
guardrail refusal the run stops and says why.

Free plan: 150 credits/day. The cost of a generation is shown on the Generate button; CATALOG holds the
numbers measured on 2026-12-11 (16:9, 1 image unless `count` is fixed) so the budget can be planned
before the browser opens. The live button price always wins over the table.

Pure parts (prompt parsing, cost, budget plan, manifest, text parsing) have no browser and are unit-tested.
The download step clicks the page's own Download button, then reads the Chrome machine's Downloads folder
over ssh (LEONARDO_SSH_HOST, default alias "mint"; LEONARDO_REMOTE_DOWNLOADS, default "Downloads"): list
before, list after, take the one new image file, scp it into the dated output folder. Read-only: the original
is left in place and nothing else there is touched. Browsentic asks before downloads: if it refuses, the owner
sets the rule to Allow in Browsentic > Guardrails; webauto will not work around it.
"""
import asyncio
import json
import os
import re
import time
from datetime import date, datetime
from pathlib import Path

from . import auth
from .browsentic import browser, run
from .common import default_out, parse_prompts, slug

URL = "https://app.leonardo.ai/generate?model=auto-preset"
DEFAULT_CAP = 150
RATIO = "16:9"
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")

# Free-plan costs measured on the Generate button, 16:9. `count`: images per generation, fixed (the
# free plan only offers that quantity for these models); otherwise 1 image and cost grows linearly (assumed
# for count > 1, not measured). `sizes`: size -> (pixel width x height, credits per generation).
CATALOG = {
    "auto":          dict(shown="Auto Image", count=None, sizes={"small": ("1344x768", 8)}),
    "flux-schnell":  dict(shown="FLUX Schnell", count=4, sizes={"small": ("1184x672", 6), "medium": ("1376x768", 8)}),
    "phoenix":       dict(shown="Phoenix 1.0", count=4, sizes={"small": ("1184x672", 16), "medium": ("1376x768", 21)}),
    "lucid-origin":  dict(shown="Lucid Origin", count=4, sizes={"small": ("1376x768", 34), "medium": ("1600x896", 46)}),
    "lucid-realism": dict(shown="Lucid Realism", count=4, sizes={"small": ("1376x768", 34), "medium": ("1600x896", 46)}),
    "flux-3.1":      dict(shown="FLUX 3.1 Image", count=None, sizes={"small": ("1360x768", 19), "medium": ("2736x1536", 51)}),
    "seedream-flash": dict(shown="Seedream 5.0 Flash", count=None, sizes={"small": ("1824x1024", 20), "medium": ("1936x1088", 20)}),
    "minimax-h3":    dict(shown="MiniMax H3 Image", count=None, sizes={"small": ("1376x768", 30), "medium": ("2720x1536", 30)}),
    "nb2-lite":      dict(shown="Nano Banana 2 Lite", count=None, sizes={"small": ("1376x768", 35)}),
    "nb3":           dict(shown="Gemini Nano Banana 3", search="Nano Banana 3", count=None,
                          sizes={"small": ("1344x756", 43), "medium": ("2720x1530", 64)}),
    "nb2":           dict(shown="Nano Banana 2", count=None, sizes={"small": ("1376x768", 80), "medium": ("2752x1536", 120)}),
    "nb-pro":        dict(shown="Nano Banana Pro", count=None, sizes={"small": ("1376x768", 140), "medium": ("2752x1536", 140)}),
    "gpt-flare":     dict(shown="GPT Image 2.6 Flare", count=None, sizes={"small": ("1376x768", 71), "medium": ("2048x1136", 155)}),
}

STOP_PHRASES = ("unusual activity", "verify you are human", "captcha", "unlock the power of leonardo",
                "daily limit", "usage limit", "not enough tokens", "insufficient tokens", "something went wrong")


# ---- pure parts -------------------------------------------------------------------------------------------

def credits(model, size="small", count=1):
    """Credits for one generation of `count` images (fixed-count models ignore `count` and give their fixed batch)."""
    m = CATALOG[model]
    if size not in m["sizes"]:
        raise ValueError(f"{model}: size '{size}' not offered (have {', '.join(m['sizes'])})")
    price = m["sizes"][size][1]
    return price if m["count"] else price * count


def images_per_generation(model, count=1):
    return CATALOG[model]["count"] or count


def cost_table():
    """Rows (key, shown, size, pixels, credits, images, credits_per_image) for the doc / `costs` command."""
    rows = []
    for key, m in CATALOG.items():
        n = m["count"] or 1
        for size, (px, c) in m["sizes"].items():
            rows.append((key, m["shown"], size, px, c, n, round(c / n, 1)))
    return rows


def parse_jobs(path, model="auto", size="small", count=1):
    """Prompt file -> list of job dicts {stem, prompt, model, size, count}.

    `.json`: a list of strings or of objects {"prompt", "name"?, "model"?, "size"?, "count"?}.
    Anything else: one prompt per line, '#' comments, optional "name | prompt" (see common.parse_prompts).
    Per-item fields override the command-line defaults.
    """
    p = Path(path)
    if p.suffix.lower() == ".json":
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            raw = raw.get("prompts", [])
        jobs = []
        for i, it in enumerate(raw, 1):
            if isinstance(it, str):
                it = {"prompt": it}
            prompt = (it.get("prompt") or "").strip()
            if not prompt:
                raise ValueError(f"item {i}: empty prompt")
            jobs.append(dict(stem=it.get("name") or f"{i:03d}_{slug(prompt)}", prompt=prompt,
                             model=it.get("model", model), size=it.get("size", size), count=int(it.get("count", count))))
    else:
        jobs = [dict(stem=s, prompt=t, model=model, size=size, count=count) for s, t in parse_prompts(p)]
    for j in jobs:
        if j["model"] not in CATALOG:
            raise ValueError(f"unknown model '{j['model']}' (see: python -m webauto leonardo costs)")
        j["count"] = images_per_generation(j["model"], j["count"])
        j["credits"] = credits(j["model"], j["size"], j["count"])
    return jobs


def plan_budget(jobs, cap=DEFAULT_CAP, spent=0, balance=None):
    """Walk the jobs in order and keep each while it fits. Returns (run, left_out, remaining_after).

    Stops at the first job that does not fit (no reordering, so the owner's priority order holds).
    `balance` (live header number) tightens the ceiling when it is below cap - spent.
    """
    remaining = cap - spent
    if balance is not None:
        remaining = min(remaining, balance)
    run_, i = [], 0
    for i, j in enumerate(jobs):
        if j["credits"] > remaining:
            return run_, jobs[i:], remaining
        run_.append(j)
        remaining -= j["credits"]
    return run_, [], remaining


def day_dir(out, day=None):
    return Path(out) / (day or date.today().isoformat())


def load_manifest(folder):
    f = Path(folder) / "manifest.json"
    if f.is_file():
        return json.loads(f.read_text(encoding="utf-8"))
    return {"date": Path(folder).name, "entries": []}


def spent_in(manifest):
    return sum(e.get("credits", 0) for e in manifest["entries"])


def done_stems(manifest):
    return {e["stem"] for e in manifest["entries"] if e.get("files")}


def add_entry(manifest, job, files, credits_used, now=None):
    manifest["entries"].append(dict(
        stem=job["stem"], prompt=job["prompt"], model=job["model"], size=job["size"], count=job["count"],
        credits=credits_used, files=[Path(f).name for f in files],
        time=(now or datetime.now()).isoformat(timespec="seconds")))
    return manifest


def save_manifest(folder, manifest):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def file_name(stem, n, total, ext):
    return f"{stem}{ext}" if total <= 1 else f"{stem}_{n}{ext}"


def parse_balance(header_text):
    """Token balance from the page header text ('AI Creation 150 Upgrade ...'); None if absent."""
    m = re.search(r"(?<![\d,.])(\d[\d,]*)\s*\n*\s*Upgrade", header_text or "")
    return int(m.group(1).replace(",", "")) if m else None


def parse_generate_cost(button_text):
    """'Generate\\n34' -> 34. None when the button shows no number (e.g. Auto Image): use the table."""
    m = re.search(r"(\d+)\s*$", (button_text or "").strip())
    return int(m.group(1)) if m else None


def stop_reason(page_text):
    t = (page_text or "").lower()
    for ph in STOP_PHRASES:
        if ph in t:
            return ph
    return None


# ---- browser steps ----------------------------------------------------------------------------------------

SEARCH = "input[placeholder^='Search models']"
GENERATE = {"role": "button", "text": "Generate"}


async def check_stop(b, say=print):
    reason = stop_reason(await b.text())
    if reason:
        raise SystemExit(f"STOP: Leonardo shows '{reason}'. Not retrying, not changing model or account.")


async def ensure_login(b):
    async def ok():
        try:
            await b.call("page_waitForElement", target={"selector": "#prompt-textarea"})
            return True
        except RuntimeError:
            return False

    await auth.ensure(ok, "Leonardo.ai", URL)


async def read_balance(b):
    return parse_balance(await b.text(target={"selector": "header"}))


async def read_cost(b):
    data = await b.call("page_extractText", target=GENERATE, maxLength=60)
    return parse_generate_cost(data.get("content", ""))


def find_dismiss(buttons):
    """Selector of a button that closes a "What's New" / welcome modal (they cover the page and the Model
    button is not there until they are closed). Only plain dismiss buttons: never Upgrade/Subscribe/Buy."""
    for x in buttons:
        reg = str(x.get("region", ""))
        if reg.startswith("dialog") and "Discover key features" not in reg and str(x.get("text", "")).strip() in ("Close", "Let's Go!", "Got it"):
            return x["selector"]
    return None


async def wait_ready(b, timeout_s=90, say=print):
    """Wait until the settings panel is there (page renders in ~20 s), closing welcome modals on the way."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        info = await b.call("page_getPageInfo", maxPerKind=80)
        buttons = info.get("interactive", {}).get("buttons", [])
        if any(str(x.get("text", "")).startswith("Model") for x in buttons):
            return buttons
        sel = find_dismiss(buttons)
        if sel:
            await b.call("page_clickElement", target={"selector": sel})
        await asyncio.sleep(2)
    raise SystemExit("STOP: Leonardo model picker not found after 90s (page layout changed or not signed in?).")


async def select_model(b, key):
    m = CATALOG[key]
    btns = [x for x in await wait_ready(b) if str(x.get("text", "")).startswith("Model")]
    if btns[0]["text"] == "Model" + m["shown"]:
        return
    await b.call("page_clickElement", target={"selector": btns[0]["selector"]})
    await b.call("page_waitForElement", target={"selector": SEARCH})
    await b.call("page_fillInput", target={"selector": SEARCH}, value=m.get("search", m["shown"]))
    await asyncio.sleep(1.5)
    await b.call("page_clickElement", target={"selector": "[id$='-content-image'] > div > div:nth-of-type(2) button", "nth": 0})
    await asyncio.sleep(1.5)
    info = await b.call("page_getPageInfo", maxPerKind=60)
    now = [x for x in info.get("interactive", {}).get("buttons", []) if str(x.get("text", "")).startswith("Model")]
    if not now or now[0]["text"] != "Model" + m["shown"]:
        raise SystemExit(f"STOP: could not select model '{m['shown']}' (got '{now[0]['text'] if now else '?'}').")


async def set_options(b, job):
    m = CATALOG[job["model"]]
    await b.call("page_clickElement", target={"role": "radio", "text": RATIO})
    if job["model"] != "auto":  # Auto Image has one fixed size and no size radios
        px = m["sizes"][job["size"]][0].split("x")[0]
        await b.call("page_clickElement", target={"role": "radio", "text": f"{job['size'].capitalize()}{px}"})
    info = await b.call("page_getPageInfo", maxPerKind=80)
    want = str(images_per_generation(job["model"], job["count"]))
    q = [x for x in info.get("interactive", {}).get("buttons", []) if x.get("text") == want]
    # quantity buttons read "1".."4"; locked ones read "Premium option" and are never clicked
    if q:
        await b.call("page_clickElement", target={"selector": q[0]["selector"]})


async def download_buttons(b):
    info = await b.call("page_getPageInfo", maxPerKind=200)
    return [x["selector"] for x in info.get("interactive", {}).get("buttons", []) if x.get("text") == "Download"]


def parse_remote_listing(text):
    """Output of `date +%s; find <dir> -maxdepth 1 -type f -printf '%f\t%T@\n'` -> (remote_now, {name: mtime})."""
    lines = (text or "").splitlines()
    now = float(lines[0]) if lines and lines[0].strip() else 0.0
    files = {}
    for ln in lines[1:]:
        name, _, mt = ln.rpartition("\t")
        if name:
            files[name] = float(mt)
    return now, files


def pick_new_image(before_names, files, since):
    """Newest image file that was not in `before_names` and is not older than `since` (remote clock).
    Partial Chrome downloads (.crdownload) and non-image files are never picked."""
    cand = [(mt, n) for n, mt in files.items()
            if n not in before_names and mt >= since and Path(n).suffix.lower() in IMAGE_EXT
            and "/" not in n and ".." not in n]
    return max(cand)[1] if cand else None


def _ssh_host():
    return os.environ.get("LEONARDO_SSH_HOST") or "mint"


def _remote_dir():
    return os.environ.get("LEONARDO_REMOTE_DOWNLOADS") or "Downloads"  # relative to the remote home


def remote_list():
    """Read-only listing of the remote downloads folder over ssh. Returns (remote_now, {name: mtime})."""
    import subprocess
    cmd = f"date +%s; find {_remote_dir()} -maxdepth 1 -type f -printf '%f\\t%T@\\n'"
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", _ssh_host(), cmd],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode != 0:
        raise SystemExit(f"STOP: ssh to the Chrome machine failed ({(r.stderr or '').strip()[:120]}).")
    return parse_remote_listing(r.stdout)


def remote_copy(name, dest):
    """scp one file out of the remote downloads folder. The original stays where it is (never deleted)."""
    import subprocess
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["scp", "-q", "-o", "BatchMode=yes", f"{_ssh_host()}:{_remote_dir()}/{name}", str(dest)],
                       capture_output=True, text=True, encoding="utf-8", timeout=180)
    if r.returncode != 0:
        raise SystemExit(f"STOP: scp of '{name}' failed ({(r.stderr or '').strip()[:120]}).")


async def generate_one(b, job, out_dir, wait_s=240, say=print):
    """Fill the prompt, click Generate, wait for the images, download them into `out_dir`. Returns (files, credits)."""
    await select_model(b, job["model"])
    await set_options(b, job)
    await b.call("page_fillInput", target={"selector": "#prompt-textarea"}, value=job["prompt"])
    await asyncio.sleep(1)
    cost = await read_cost(b)
    cost = job["credits"] if cost is None else cost
    before = len(await download_buttons(b))
    n_img = images_per_generation(job["model"], job["count"])
    await check_stop(b)
    t0 = time.time()
    await b.call("page_clickElement", target=GENERATE)
    deadline = time.time() + wait_s
    while True:
        await asyncio.sleep(4)
        await check_stop(b)
        if len(await download_buttons(b)) >= before + n_img:
            break
        if time.time() > deadline:
            raise SystemExit(f"STOP: no result for '{job['stem']}' within {wait_s}s (credits may be spent; check the page).")
    sels = (await download_buttons(b))[:n_img]  # newest generation is on top
    files = []
    for n, sel in enumerate(sels, 1):
        before_now, before = await asyncio.to_thread(remote_list)
        before_names = set(before)
        try:
            await b.call("page_clickElement", target={"selector": sel})
        except RuntimeError as e:
            raise SystemExit(f"STOP: download refused ({str(e)[:120]}). Set downloads to Allow in Browsentic > Guardrails; "
                             "webauto does not work around it.")
        got = None
        for _ in range(30):
            await asyncio.sleep(1)
            _, now_files = await asyncio.to_thread(remote_list)
            got = pick_new_image(before_names, now_files, before_now)
            if got:
                break
        if not got:
            raise SystemExit("STOP: download missing in the remote downloads folder (LEONARDO_REMOTE_DOWNLOADS).")
        dest = Path(out_dir) / file_name(job["stem"], n, n_img, Path(got).suffix.lower())
        await asyncio.to_thread(remote_copy, got, dest)
        files.append(dest)
    return files, cost


async def images(jobs, out, cap=DEFAULT_CAP, say=print):
    folder = day_dir(out)
    manifest = load_manifest(folder)
    todo = [j for j in jobs if j["stem"] not in done_stems(manifest)]
    async with browser() as b:
        tab_id = (await b.call("page_openTab", url=URL)).get("tabId")
        try:
            await asyncio.sleep(6)
            await ensure_login(b)
            for k, job in enumerate(todo, 1):
                balance = await read_balance(b)
                spent = spent_in(manifest)
                if job["credits"] > cap - spent or (balance is not None and job["credits"] > balance):
                    say(f"STOP (budget): next job needs {job['credits']}, cap left {cap - spent}, balance {balance}.")
                    break
                say(f"[{k}/{len(todo)}] {job['stem']} ({job['model']} {job['size']} x{job['count']}, ~{job['credits']} credits)")
                files, used = await generate_one(b, job, folder, say=say)
                add_entry(manifest, job, files, used)
                save_manifest(folder, manifest)  # after every job: a crash loses at most one
                say(f"    saved {len(files)} file(s), {used} credits; day total {spent_in(manifest)}/{cap}")
        finally:
            if tab_id:
                try:
                    await b.call("page_closeTab", tabId=tab_id)
                except Exception:
                    pass
    return manifest


# ---- CLI --------------------------------------------------------------------------------------------------

def add_parser(sub):
    ap = sub.add_parser("leonardo", help="Leonardo.ai: 16:9 images from a prompt list within a daily credit budget")
    s = ap.add_subparsers(dest="cmd", required=True)
    s.add_parser("costs", help="print the cost table").set_defaults(func=_run_costs)
    r = s.add_parser("images", help="generate and download images")
    r.add_argument("--prompts-file", required=True, help=".txt (one prompt per line, 'name | prompt') or .json")
    r.add_argument("--model", default="auto", choices=sorted(CATALOG), help="default model (items in a .json can override)")
    r.add_argument("--size", default="small", choices=("small", "medium"))
    r.add_argument("--count", type=int, default=1, choices=(1, 2, 3, 4), help="images per prompt (ignored for fixed-count models)")
    r.add_argument("--cap", type=int, default=DEFAULT_CAP, help="credits per day to spend at most (default %(default)s)")
    r.add_argument("--out", default=str(default_out("leonardo")), help="output root; images go to <out>/<date>/")
    r.add_argument("--dry-run", action="store_true", help="only print the plan, open no browser")
    r.set_defaults(func=_run_images)


def _run_costs(a):
    print(f"{'key':14} {'model':22} {'size':7} {'pixels':10} {'credits':>7} {'imgs':>4} {'per img':>7}")
    for key, shown, size, px, c, n, per in cost_table():
        print(f"{key:14} {shown:22} {size:7} {px:10} {c:>7} {n:>4} {per:>7}")


def _run_images(a):
    jobs = parse_jobs(a.prompts_file, a.model, a.size, a.count)
    folder = day_dir(a.out)
    manifest = load_manifest(folder)
    done = done_stems(manifest)
    todo = [j for j in jobs if j["stem"] not in done]
    plan, left, remaining = plan_budget(todo, a.cap, spent_in(manifest))
    print(f"{len(jobs)} prompts, {len(jobs) - len(todo)} already done today, {len(plan)} fit the budget "
          f"({sum(j['credits'] for j in plan)} credits, {remaining} left of cap {a.cap}), {len(left)} left for another day.")
    if a.dry_run:
        for j in plan:
            print(f"  {j['stem']}: {j['model']} {j['size']} x{j['count']} = {j['credits']}")
        return
    run(images(plan, a.out, a.cap))
