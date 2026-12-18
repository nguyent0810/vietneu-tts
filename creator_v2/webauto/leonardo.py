"""Leonardo.ai (app.leonardo.ai): batch 16:9 images from a prompt list, inside a daily credit budget.

Two engines (`--engine`):
- `pw` (default): headless Playwright on the persistent profile ~/.webauto_profiles/leonardo (sign in once
  with `webauto leonardo login`). Downloads come through Playwright's download event straight into the
  dated output folder.
- `browsentic`: the owner's signed-in Chrome through Browsentic (same client as muse/chatgpt). The page's
  Download button saves into that Chrome's Downloads folder, which is read over ssh (LEONARDO_SSH_HOST,
  required; LEONARDO_REMOTE_DOWNLOADS, default "Downloads" under the remote home): list before, list after,
  take the one new image file, `cat` it into the dated output folder. Read-only: the original stays.
  Browsentic asks before downloads: if it refuses, the owner sets the rule to Allow in Browsentic >
  Guardrails; webauto will not work around it.

Nothing here types a password, solves a captcha or buys anything. On a human check, usage limit, upgrade
dialog or a guardrail refusal the run stops and says why.

Free plan: 150 credits/day. The cost of a generation is shown on the Generate button; CATALOG holds the
numbers measured on 2026-12-11 (16:9, 1 image unless `count` is fixed) so the budget can be planned
before the browser opens. The live button price always wins over the table, and is checked against what
is left of the budget before Generate is clicked.

Pure parts (prompt parsing, cost, budget plan, manifest, text parsing) have no browser and are unit-tested.
"""
import asyncio
import json
import os
import re
import shlex
import subprocess
import time
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path

from . import auth
from .browsentic import browser, run
from .common import add_engine_args, default_out, parse_prompts, slug

URL = "https://app.leonardo.ai/generate?model=auto-preset"
DEFAULT_CAP = 150
RATIO = "16:9"
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")

# Free-plan costs measured on the Generate button, 16:9. `count`: images per generation, fixed (the
# free plan only offers that quantity for these models); otherwise 1 image and cost grows linearly (assumed
# for count > 1, not measured). `sizes`: size -> (pixel width x height, credits per generation).
CATALOG = {
    "auto":          dict(shown="Auto Image", count=None, sizes={"small": ("1344x768", 20)}),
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
                "upgrade for more features",  # 'Unlock <model> on a plan' dialog: the model is not in the free plan
                "daily limit", "usage limit", "not enough tokens", "insufficient tokens", "something went wrong")


# ---- pure parts -------------------------------------------------------------------------------------------

MAX_COUNT = 4  # the page offers 1..4 images per generation


def _check_count(count):
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= MAX_COUNT:
        raise ValueError(f"count must be an integer 1..{MAX_COUNT}, got {count!r}")
    return count


def credits(model, size="small", count=1):
    """Credits for one generation of `count` images (fixed-count models ignore `count` and give their fixed batch)."""
    _check_count(count)
    m = CATALOG[model]
    if size not in m["sizes"]:
        raise ValueError(f"{model}: size '{size}' not offered (have {', '.join(m['sizes'])})")
    price = m["sizes"][size][1]
    return price if m["count"] else price * count


def images_per_generation(model, count=1):
    _check_count(count)
    return CATALOG[model]["count"] or count


def cost_table():
    """Rows (key, shown, size, pixels, credits, images, credits_per_image) for the doc / `costs` command."""
    rows = []
    for key, m in CATALOG.items():
        n = m["count"] or 1
        for size, (px, c) in m["sizes"].items():
            rows.append((key, m["shown"], size, px, c, n, round(c / n, 1)))
    return rows


def check_stems(jobs):
    """Output file stems: non-empty, a plain file name (no '/', '\\', '..'), unique within the batch."""
    seen = set()
    for i, j in enumerate(jobs, 1):
        stem = j["stem"]
        if not isinstance(stem, str) or not stem.strip():
            raise ValueError(f"item {i}: name must be a non-empty string")
        if "/" in stem or "\\" in stem or ".." in stem:
            raise ValueError(f"item {i}: name '{stem}' must not contain '/', '\\' or '..'")
        if stem in seen:
            raise ValueError(f"item {i}: name '{stem}' used twice in this batch")
        seen.add(stem)
    return jobs


def _field(it, key, default):
    v = it.get(key)
    return default if v is None else v


def parse_jobs(path, model="auto", size="small", count=1):
    """Prompt file -> list of job dicts {stem, prompt, model, size, count, credits}.

    `.json`: a list (or {"prompts": [...]}) of strings or of objects {"prompt", "name"?, "model"?, "size"?,
    "count"?}; a missing or null field takes the command-line default. Anything else: one prompt per line,
    '#' comments, optional "name | prompt" (see common.parse_prompts). Raises ValueError on a bad count
    (not an integer 1..4), an unknown model/size, or a bad or repeated name.
    """
    _check_count(count)
    p = Path(path)
    if p.suffix.lower() == ".json":
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            raw = raw.get("prompts", [])
        if not isinstance(raw, list):
            raise ValueError("JSON must be a list of prompts or {\"prompts\": [...]}")
        jobs = []
        for i, it in enumerate(raw, 1):
            if isinstance(it, str):
                it = {"prompt": it}
            if not isinstance(it, dict):
                raise ValueError(f"item {i}: expected a string or an object")
            prompt = str(it.get("prompt") or "").strip()
            if not prompt:
                raise ValueError(f"item {i}: empty prompt")
            name = it.get("name")
            stem = f"{i:03d}_{slug(prompt)}" if name is None else (name.strip() if isinstance(name, str) else name)
            c = _field(it, "count", count)
            try:
                _check_count(c)
            except ValueError as e:
                raise ValueError(f"item {i}: {e}") from None
            jobs.append(dict(stem=stem, prompt=prompt, model=_field(it, "model", model),
                             size=_field(it, "size", size), count=c))
    else:
        jobs = [dict(stem=s, prompt=t, model=model, size=size, count=count) for s, t in parse_prompts(p)]
    check_stems(jobs)
    for j in jobs:
        if j["model"] not in CATALOG:
            raise ValueError(f"unknown model '{j['model']}' (see: python -m webauto leonardo costs)")
        j["count"] = images_per_generation(j["model"], j["count"])
        j["credits"] = credits(j["model"], j["size"], j["count"])
    return jobs


def budget_left(cap, spent, balance=None):
    """Credits that may still be spent today: min(cap - spent, live balance); balance None -> cap - spent."""
    left = cap - spent
    return left if balance is None else min(left, balance)


def plan_budget(jobs, cap=DEFAULT_CAP, spent=0, balance=None):
    """Walk the jobs in order and keep each while it fits. Returns (run, left_out, remaining_after).

    Stops at the first job that does not fit (no reordering, so the owner's priority order holds).
    `balance` (live header number) tightens the ceiling when it is below cap - spent.
    """
    remaining = budget_left(cap, spent, balance)
    run_ = []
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

LOGIN_URL = "https://app.leonardo.ai/"
DEFAULT_PROFILE = "leonardo"
PROMPT = "#prompt-textarea"
SEARCH = "input[placeholder^='Search models']"
MODEL_RESULT = "[id$='-content-image'] > div > div:nth-of-type(2) button"
GENERATE = {"role": "button", "text": "Generate"}
DISMISS_TEXTS = ("Close", "Let's Go!", "Got it")
QTY_TEXTS = ("1", "2", "3", "4")
LOCKED = "Premium option"
DOWNLOAD_TIMEOUT_S = 60


def find_dismiss(buttons):
    """Selector of a button that closes a "What's New" / welcome modal (they cover the page and the Model
    button is not there until they are closed). Only plain dismiss buttons: never Upgrade/Subscribe/Buy."""
    for x in buttons:
        reg = str(x.get("region", ""))
        if reg.startswith("dialog") and "Discover key features" not in reg and str(x.get("text", "")).strip() in DISMISS_TEXTS:
            return x["selector"]
    return None


def model_label_is(text, shown):
    """The Model button reads 'Model' + the model name ('ModelAuto Image' or 'Model\\nAuto Image')."""
    return re.sub(r"\s+", "", text or "") == re.sub(r"\s+", "", "Model" + shown)


FAV_RE = re.compile(r"^(?:Add|Remove)\s+(.+?)\s+(?:to|from)\s+favorites$", re.I)


def pick_model_card(buttons, shown):
    """Selector of the model card named exactly `shown` in the open model picker, or None.

    A card is a button whose text is '<name><description>' with no separator ('Seedream 5.5Edit one image...'),
    so matching the start of the text picks the wrong card ('Seedream 5.0 Flash' vs 'Seedream 5.5', the first
    hit). Each card's sibling star button is named exactly 'Add <name> to favorites' (nth-of-type(2) next to the
    card's nth-of-type(1)): the exact name comes from there and the card is its sibling."""
    want = re.sub(r"\s+", " ", shown or "").strip().lower()
    for x in buttons:
        m = FAV_RE.match(str(x.get("text", "")).strip())
        sel = str(x.get("selector", ""))
        if m and re.sub(r"\s+", " ", m.group(1)).strip().lower() == want and sel.endswith("button:nth-of-type(2)"):
            return sel[: -len("button:nth-of-type(2)")] + "button:nth-of-type(1)"
    return None


def check_live_price(live, expected, shown):
    """Price on the Generate button vs the catalog price of the wanted model. A dearer button means the page is
    on another model/size than asked: SystemExit (never silently pay more). A cheaper or absent one passes."""
    if live is not None and live > expected:
        raise SystemExit(f"STOP: Generate shows {live} credits but '{shown}' is expected at {expected}. Wrong model/size "
                         "selected or prices changed; not clicked.")


def count_action(options, want):
    """Pick the image-count button. `options`: [{"text", "on", "ref"}] for the quantity buttons on the page
    ('1'..'4'; locked ones read 'Premium option' and are never clicked).
    -> ("click", ref) | ("selected", ref) | ("default", None) when the page has no quantity picker and 1 is wanted.
    SystemExit when `want` cannot be selected and is not already selected."""
    want = str(want)
    exact = [o for o in options if str(o.get("text", "")).strip() == want]
    if exact:
        return ("selected", exact[0]["ref"]) if exact[0].get("on") else ("click", exact[0]["ref"])
    if not options and want == "1":
        return ("default", None)
    raise SystemExit(f"STOP: {want} image(s) per generation cannot be selected here (button missing or "
                     f"'{LOCKED}' on this plan/model). Use a --count / \"count\" the page offers.")


def _is_on(button):
    """Browsentic button record says it is pressed/selected (field names vary; any truthy marker counts)."""
    for k in ("pressed", "checked", "selected", "active", "ariaPressed", "ariaChecked", "ariaSelected", "state", "dataState"):
        v = button.get(k)
        if v is True or str(v).lower() in ("true", "on", "checked", "selected", "active"):
            return True
    return False


async def all_buttons(b, start=200, limit=6400):
    """Every button page_getPageInfo can list: ask again with a bigger maxPerKind while the answer is full,
    so a long gallery is never cut to a fixed slice."""
    n = start
    while True:
        info = await b.call("page_getPageInfo", maxPerKind=n)
        btns = info.get("interactive", {}).get("buttons", [])
        if len(btns) < n or n >= limit:
            return btns
        n = min(n * 4, limit)


class Session:
    """Leonardo page steps shared by both engines, written against the Browsentic call API (the Playwright
    adapter implements the same calls). Engine-specific: model picker, count picker, completion, download."""

    def __init__(self, b, headless=False, profile=None):
        self.b, self.headless, self.profile = b, headless, profile
        self.tab_id = None
        self.settle_s = 6
        self.generated = None  # after Generate: True once a new generation shows, False if none did, None unknown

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
                await self.b.call("page_waitForElement", target={"selector": PROMPT})
                return True
            except RuntimeError:
                return False

        if self.headless:  # nobody can sign in in a window that is not shown
            if not await ok():
                raise auth.LoginRequired(f"Leonardo.ai: profile '{self.profile}' is not signed in. Run "
                                         f"`python -m webauto leonardo login --profile {self.profile}` once.")
            return
        await auth.ensure(ok, "Leonardo.ai", URL)

    async def check_stop(self):
        reason = stop_reason(await self.b.text())
        if reason:
            raise SystemExit(f"STOP: Leonardo shows '{reason}'. Not retrying, not changing model or account.")

    async def read_balance(self):
        return parse_balance(await self.b.text(target={"selector": "header"}))

    async def read_model(self):
        """Text of the Model chip ('Model' + name), None if unreadable. Base: not available."""
        return None

    async def read_cost(self):
        data = await self.b.call("page_extractText", target=GENERATE, maxLength=60)
        return parse_generate_cost(data.get("content", ""))

    async def prepare(self, job):
        """Model, 16:9, size, image count, prompt. Clicks nothing that spends credits."""
        await self.select_model(job["model"])
        await self.click_radio(RATIO)
        if job["model"] != "auto":  # Auto Image has one fixed size and no size radios
            px = CATALOG[job["model"]]["sizes"][job["size"]][0].split("x")[0]
            await self.click_radio(job["size"].capitalize(), px)
        await self.pick_count(images_per_generation(job["model"], job["count"]))
        await self.b.call("page_fillInput", target={"selector": PROMPT}, value=job["prompt"])
        await asyncio.sleep(1)

    async def click_radio(self, *parts):
        await self.b.call("page_clickElement", target={"role": "radio", "text": "".join(parts)})

    async def click_generate(self):
        await self.snapshot()
        await self.b.call("page_clickElement", target=GENERATE)


class BrowsenticSession(Session):
    async def wait_ready(self, timeout_s=90):
        """Wait until the settings panel is there (page renders in ~20 s), closing welcome modals on the way."""
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            info = await self.b.call("page_getPageInfo", maxPerKind=80)
            buttons = info.get("interactive", {}).get("buttons", [])
            if any(str(x.get("text", "")).startswith("Model") for x in buttons):
                return buttons
            sel = find_dismiss(buttons)
            if sel:
                await self.b.call("page_clickElement", target={"selector": sel})
            await asyncio.sleep(2)
        raise SystemExit("STOP: Leonardo model picker not found after 90s (page layout changed or not signed in?).")

    async def read_model(self):
        btns = [x for x in await all_buttons(self.b, start=100) if str(x.get("text", "")).startswith("Model")]
        return btns[0]["text"] if btns else None

    async def select_model(self, key):
        m = CATALOG[key]
        btns = [x for x in await self.wait_ready() if str(x.get("text", "")).startswith("Model")]
        if model_label_is(btns[0]["text"], m["shown"]):
            return
        await self.b.call("page_clickElement", target={"selector": btns[0]["selector"]})
        await self.b.call("page_waitForElement", target={"selector": SEARCH})
        await self.b.call("page_fillInput", target={"selector": SEARCH}, value=m.get("search", m["shown"]))
        await asyncio.sleep(1.5)
        sel = pick_model_card(await all_buttons(self.b), m["shown"])
        if not sel:
            raise SystemExit(f"STOP: model '{m['shown']}' not found in the model picker (renamed or not on this plan?).")
        await self.b.call("page_clickElement", target={"selector": sel})
        got = None
        for _ in range(8):  # the dialog closes and the chip re-renders within a few seconds
            await asyncio.sleep(1.5)
            got = await self.read_model()
            if got and model_label_is(got, m["shown"]):
                return
        raise SystemExit(f"STOP: could not select model '{m['shown']}' (got '{(got or '?').strip()}').")

    async def pick_count(self, want):
        opts = [dict(text=str(x.get("text", "")).strip(), on=_is_on(x), ref=x.get("selector"))
                for x in await all_buttons(self.b)
                if str(x.get("text", "")).strip() in QTY_TEXTS or LOCKED in str(x.get("text", ""))]
        action, ref = count_action(opts, want)
        if action == "click":
            await self.b.call("page_clickElement", target={"selector": ref})

    async def download_selectors(self):
        return [x["selector"] for x in await all_buttons(self.b) if x.get("text") == "Download"]

    async def snapshot(self):
        self.before = len(await self.download_selectors())
        self.generated = False

    async def collect(self, job, folder, files, wait_s=240, say=print):
        """Wait until the gallery holds this generation's Download buttons, then fetch each image from the
        Chrome machine's Downloads over ssh. Appends to `files` as they arrive."""
        n_img = images_per_generation(job["model"], job["count"])
        deadline = time.time() + wait_s
        while True:
            await asyncio.sleep(4)
            await self.check_stop()
            sels = await self.download_selectors()
            if len(sels) >= self.before + n_img:
                self.generated = True
                await asyncio.sleep(3)  # let the gallery settle (the new card may still be swapping its placeholder)
                sels = await self.download_selectors()
                break
            if time.time() > deadline:
                raise SystemExit(f"STOP: no result for '{job['stem']}' within {wait_s}s (check the page).")
        claimed = set()
        for n, sel in enumerate(sels[:n_img], 1):  # newest generation is on top
            got = await self._download_one(sel, claimed, say)
            claimed.add(got)
            dest = Path(folder) / file_name(job["stem"], n, n_img, Path(got).suffix.lower())
            await asyncio.to_thread(remote_copy, got, dest)
            files.append(dest)

    async def _download_one(self, sel, claimed, say=print, attempts=3, wait_s=45):
        """Click one image's Download button and find the file it left on the Chrome machine. The click is
        repeated (never Generate) when nothing lands; the name may differ from the usual one, so the file is
        found by mtime (newer than the click, not seen before, not already taken by this generation)."""
        for attempt in range(1, attempts + 1):
            before_now, before = await asyncio.to_thread(remote_list)
            try:
                await self.b.call("page_clickElement", target={"selector": sel})
            except RuntimeError as e:
                raise SystemExit(f"STOP: download refused ({str(e)[:120]}). Set downloads to Allow in Browsentic > Guardrails; "
                                 "webauto does not work around it.")
            deadline = time.time() + wait_s
            got = None
            while time.time() < deadline:
                await asyncio.sleep(1.5)
                _, now_files = await asyncio.to_thread(remote_list)
                got = pick_new_image(set(before), now_files, before_now, before, claimed)
                if got and not has_partial(now_files, before_now):
                    return got
                got = None
            say(f"    download {attempt}/{attempts}: no new file yet, clicking Download again (no new generation).")
        raise SystemExit("STOP: download missing in the remote downloads folder (LEONARDO_REMOTE_DOWNLOADS). The image IS generated "
                         "and charged: fetch it by hand from the Leonardo gallery, do NOT generate again.")


class PwSession(Session):
    """Same steps on a Playwright page, with direct locators where Browsentic needed page_getPageInfo.
    Selectors checked against the live page on 2026-12-11 (free plan, Auto Image)."""

    GEN_IMG = "img[src*='/users/'][src*='/generations/']"  # finished images of the owner's generations (cdn)
    PENDING_IMG = "img[src*='pending-loader']"  # placeholder while a generation runs

    @property
    def page(self):
        return self.b.page

    def _model_button(self):
        return self.page.get_by_role("button", name=re.compile(r"^\s*Model"))

    def _generate(self):
        return self.page.get_by_role("button", name="Generate", exact=True)  # aria-label; text is 'Generate\n<cost>'

    async def read_balance(self):
        btn = self.page.get_by_role("button", name="View token balance")
        if await btn.count():
            m = re.search(r"\d[\d,]*", await btn.first.inner_text())
            if m:
                return int(m.group(0).replace(",", ""))
        return await super().read_balance()

    async def read_cost(self):
        return parse_generate_cost(await self._generate().first.inner_text())

    async def read_model(self):
        b = self._model_button()
        return await b.first.inner_text() if await b.count() else None

    async def click_radio(self, *parts):
        """Ratio radios are named '16:9'; size radios 'Small\\n1184×672' (the pixels change with the ratio), so
        sizes are matched on the word only."""
        name = re.compile(rf"^\s*{re.escape(parts[0])}\s*$") if len(parts) == 1 else re.compile(rf"^\s*{re.escape(parts[0])}\b", re.I)
        await self.page.get_by_role("radio", name=name).first.click()

    async def dismiss_popovers(self):
        """Close onboarding popovers ('Start here', 'What's New') that sit over the controls. Never an upgrade
        or purchase dialog (those are stop conditions) and never the model picker."""
        for d in await self.page.get_by_role("dialog").all():
            try:
                text = await d.inner_text(timeout=2000)
            except Exception:
                continue
            low = text.lower()
            if stop_reason(text) or any(k in low for k in ("search models", "upgrade", "unlock")):
                continue
            for t in DISMISS_TEXTS:
                btn = d.get_by_role("button", name=t, exact=True)
                if await btn.count():
                    await btn.first.click()
                    await asyncio.sleep(0.5)
                    break

    async def click_generate(self):
        await self.dismiss_popovers()
        await self.snapshot()
        await self._generate().first.click()

    async def wait_ready(self, timeout_s=90):
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            if await self._model_button().count():
                await self.dismiss_popovers()
                return
            await self.dismiss_popovers()
            await asyncio.sleep(2)
        raise SystemExit("STOP: Leonardo model picker not found after 90s (page layout changed or not signed in?).")

    async def select_model(self, key):
        m = CATALOG[key]
        await self.wait_ready()
        btn = self._model_button().first
        if model_label_is(await btn.inner_text(), m["shown"]):
            return
        await btn.click()
        dialog = self.page.get_by_role("dialog").filter(has=self.page.get_by_role("textbox", name="Search models"))
        await dialog.first.wait_for(state="visible", timeout=30000)
        await dialog.get_by_role("textbox", name="Search models").fill(m.get("search", m["shown"]))
        await asyncio.sleep(1.5)
        cards = dialog.get_by_role("button")
        for i in range(await cards.count()):  # a model card reads '<name>\n<badge>\n<description>'
            if (await cards.nth(i).inner_text()).strip().split("\n")[0].strip() == m["shown"]:
                await cards.nth(i).click()
                break
        else:
            raise SystemExit(f"STOP: model '{m['shown']}' not found in the model picker.")
        await asyncio.sleep(1.5)
        got = await self._model_button().first.inner_text() if await self._model_button().count() else "?"
        if not model_label_is(got, m["shown"]):
            raise SystemExit(f"STOP: could not select model '{m['shown']}' (got '{got.strip()}').")

    async def pick_count(self, want):
        """Quantity buttons: text '1'..'4'; a locked one carries aria-label 'Premium option'; the chosen one
        has aria-pressed=true."""
        loc = self.page.get_by_role("button", name=re.compile(rf"^\s*([1-4]|{LOCKED})\s*$"))
        opts = []
        for i in range(await loc.count()):
            el = loc.nth(i)
            label = await el.get_attribute("aria-label")
            opts.append(dict(text=(label or await el.inner_text()).strip(), ref=i,
                             on=str(await el.get_attribute("aria-pressed")).lower() == "true"))
        action, ref = count_action(opts, want)
        if action == "click":
            await loc.nth(ref).click()

    async def _gen_srcs(self):
        return await self.page.locator(self.GEN_IMG).evaluate_all("els => els.map(e => e.getAttribute('src'))")

    async def snapshot(self):
        self.before = set(await self._gen_srcs())
        self.generated = False

    async def collect(self, job, folder, files, wait_s=240, say=print):
        """Done when `n` new generation images (cdn .../generations/...) are in the gallery and no placeholder
        is left. Then each image's own Download button is clicked (after hovering its card) and the
        Playwright download is saved straight into `folder`; `files` grows as they land."""
        n_img = images_per_generation(job["model"], job["count"])
        deadline = time.time() + wait_s
        while True:
            await asyncio.sleep(3)
            await self.check_stop()
            new = [s for s in dict.fromkeys(await self._gen_srcs()) if s not in self.before]
            pending = await self.page.locator(self.PENDING_IMG).count()
            if new or pending:
                self.generated = True
            if len(new) >= n_img and not pending:
                break
            if time.time() > deadline:
                raise SystemExit(f"STOP: no result for '{job['stem']}' within {wait_s}s (check the page).")
        Path(folder).mkdir(parents=True, exist_ok=True)
        for n, src in enumerate(new[:n_img], 1):
            img = self.page.locator(f"img[src={json.dumps(src)}]").first
            card = img.locator("xpath=ancestor::*[.//button[@aria-label='Download']][1]")
            await card.hover()
            await asyncio.sleep(0.5)
            async with self.page.expect_download(timeout=DOWNLOAD_TIMEOUT_S * 1000) as pending_dl:
                await card.locator("button[aria-label='Download']").first.click()
            d = await pending_dl.value
            dest = Path(folder) / file_name(job["stem"], n, n_img, download_ext(d.suggested_filename))
            await d.save_as(str(dest))
            files.append(dest)


def download_ext(suggested):
    """Extension for a downloaded image: the site's own if it is an image type, '.png' when there is none."""
    ext = Path(suggested or "").suffix.lower()
    if not ext:
        return ".png"
    if ext not in IMAGE_EXT:
        raise SystemExit(f"STOP: download '{suggested}' is not an image ({', '.join(IMAGE_EXT)}).")
    return ext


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


# ---- ssh downloads (browsentic engine only) ---------------------------------------------------------------

def parse_remote_listing(text):
    """Output of `date +%s; find -- <dir> -maxdepth 1 -type f -printf '%f\t%T@\n'` -> (remote_now, {name: mtime})."""
    lines = (text or "").splitlines()
    now = float(lines[0]) if lines and lines[0].strip() else 0.0
    files = {}
    for ln in lines[1:]:
        name, _, mt = ln.rpartition("\t")
        if name:
            files[name] = float(mt)
    return now, files


def pick_new_image(before_names, files, since, before_mtimes=None, skip=()):
    """Newest image file that is new (name not in `before_names`, or, when `before_mtimes` is given, the same name
    rewritten later) and not older than `since` (remote clock). Names in `skip` (already taken by this
    generation) are ignored. Partial Chrome downloads (.crdownload) and non-image files are never picked."""
    def fresh(n, mt):
        if n not in before_names:
            return True
        return bool(before_mtimes) and mt > before_mtimes.get(n, mt)

    cand = [(mt, n) for n, mt in files.items()
            if fresh(n, mt) and n not in skip and mt >= since and Path(n).suffix.lower() in IMAGE_EXT
            and "/" not in n and ".." not in n]
    return max(cand)[1] if cand else None


def has_partial(files, since):
    """A Chrome download is still running: a '.crdownload' file newer than `since`."""
    return any(n.lower().endswith(".crdownload") and mt >= since for n, mt in files.items())


def _ssh_host():
    host = os.environ.get("LEONARDO_SSH_HOST")
    if not host:
        raise SystemExit("STOP: --engine browsentic reads downloads over ssh and needs LEONARDO_SSH_HOST (the ssh "
                         "alias of the Chrome machine). Or use the default --engine pw.")
    return host


def _remote_dir():
    return os.environ.get("LEONARDO_REMOTE_DOWNLOADS") or "Downloads"  # relative to the remote home


def _ssh(cmd, **kw):
    kw.setdefault("stdin", subprocess.DEVNULL)  # ssh.exe on Windows otherwise waits on the parent's console stdin
    kw.setdefault("timeout", 300)
    return subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=4",
                           "-o", "ConnectTimeout=10", _ssh_host(), cmd], **kw)


def remote_list():
    """Read-only listing of the remote downloads folder over ssh. Returns (remote_now, {name: mtime})."""
    cmd = f"date +%s; find -- {shlex.quote(_remote_dir())} -maxdepth 1 -type f -printf '%f\\t%T@\\n'"
    r = _ssh(cmd, capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode != 0:
        raise SystemExit(f"STOP: ssh to the Chrome machine failed ({(r.stderr or '').strip()[:120]}).")
    return parse_remote_listing(r.stdout)


def remote_copy(name, dest):
    """Copy one file out of the remote downloads folder (`cat` over ssh). The original stays where it is."""
    if not name or "/" in name or name in (".", ".."):
        raise SystemExit(f"STOP: refusing remote file name {name!r}.")
    _ssh_host()  # refuse before touching the disk
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    try:
        with open(part, "wb") as fh:
            r = _ssh(f"cat -- {shlex.quote(_remote_dir().rstrip('/') + '/' + name)}", stdout=fh, stderr=subprocess.PIPE, timeout=180)
        if r.returncode != 0:
            err = (r.stderr or b"").decode("utf-8", "replace").strip()[:120]
            raise SystemExit(f"STOP: copying '{name}' from the Chrome machine failed ({err}).")
        part.replace(dest)
    except BaseException:
        part.unlink(missing_ok=True)
        raise


# ---- run --------------------------------------------------------------------------------------------------

BALANCE_SETTLE_S = 3  # the header balance updates a few seconds after Generate is accepted


def credits_used(before, after, quoted, generated):
    """Credits to log for one Generate click, from the live balance read before and after.
    - balance dropped: the real drop;
    - balance unchanged and no new generation appeared (e.g. an upgrade dialog): None = Generate was not
      accepted, log nothing;
    - otherwise (balance unreadable, or not refreshed yet while images appeared): the quoted price."""
    if before is not None and after is not None:
        if after < before:
            return before - after
        if not generated:
            return None
    return quoted


async def run_job(s, job, folder, manifest, cap, say=print, wait_s=240):
    """One generation. Returns False when the budget says stop (nothing clicked). Once Generate is accepted
    the credits are spent, so the manifest gets the entry (real balance drop, with whatever files arrived)
    even if waiting or downloading fails; a click the site did not accept is not logged."""
    balance = await s.read_balance()
    left = budget_left(cap, spent_in(manifest), balance)
    if job["credits"] > left:
        say(f"STOP (budget): next job needs {job['credits']}, {left} left (cap {cap}).")
        return False
    await s.prepare(job)
    fresh = await s.read_balance()          # the header may mount only after prepare() waited for the page
    if fresh is not None:
        balance = fresh
        left = budget_left(cap, spent_in(manifest), balance)
    live = await s.read_cost()
    cost = job["credits"] if live is None else live
    if cost > left:
        say(f"STOP (budget): Generate shows {cost} credits for '{job['stem']}', {left} left (cap {cap}). Not clicked.")
        return False
    chip = await s.read_model()
    if chip is not None and not model_label_is(chip, CATALOG[job["model"]]["shown"]):
        raise SystemExit(f"STOP: Model chip reads '{chip.strip()}', wanted '{CATALOG[job['model']]['shown']}'. Not clicked.")
    if CATALOG[job["model"]]["count"] or job["count"] == 1:  # multi-image price of 1-image models is only assumed linear
        check_live_price(live, job["credits"], CATALOG[job["model"]]["shown"])
    await s.check_stop()
    files = []
    await s.click_generate()
    try:
        await s.collect(job, folder, files, wait_s=wait_s, say=say)
    finally:
        after = await _balance_after(s, balance)
        used = credits_used(balance, after, cost, s.generated)
        if used is None:
            say(f"    Generate was not accepted (balance {balance} unchanged, no new image); nothing logged.")
        else:
            add_entry(manifest, job, files, used)
            save_manifest(folder, manifest)  # after every job: a crash loses at most one
    say(f"    saved {len(files)} file(s), {used} credits (balance {balance} -> {after}); day total {spent_in(manifest)}/{cap}")
    return True


async def _balance_after(s, before, tries=5):
    """Balance after a Generate; waits a little for the header to catch up when images appeared."""
    after = None
    for k in range(tries):
        try:
            after = await s.read_balance()
        except Exception:
            return None
        if before is None or after is None or after != before or not s.generated:
            return after
        if k + 1 < tries:
            await asyncio.sleep(BALANCE_SETTLE_S)
    return after


async def images(jobs, out, cap=DEFAULT_CAP, say=print, engine="pw", profile=DEFAULT_PROFILE, headed=False, wait_s=240):
    folder = day_dir(out)
    manifest = load_manifest(folder)
    done = done_stems(manifest)
    todo = [j for j in jobs if j["stem"] not in done]
    if not todo:
        say("Nothing to run: every prompt is done today.")
        return manifest
    if todo[0]["credits"] > cap - spent_in(manifest):
        say(f"Nothing to run: {todo[0]['stem']} needs ~{todo[0]['credits']} credits, {cap - spent_in(manifest)} left of cap {cap}; no browser opened.")
        return manifest
    async with open_session(engine, profile, headed) as s:
        try:
            await s.open()
            for k, job in enumerate(todo, 1):
                say(f"[{k}/{len(todo)}] {job['stem']} ({job['model']} {job['size']} x{job['count']}, ~{job['credits']} credits)")
                if not await run_job(s, job, folder, manifest, cap, say=say, wait_s=wait_s):
                    break
        finally:
            await s.close()
    return manifest


# ---- CLI --------------------------------------------------------------------------------------------------

def add_parser(sub):
    ap = sub.add_parser("leonardo", help="Leonardo.ai: 16:9 images from a prompt list within a daily credit budget")
    s = ap.add_subparsers(dest="cmd", required=True)
    s.add_parser("costs", help="print the cost table").set_defaults(func=_run_costs)
    lg = s.add_parser("login", help="open a window on the Playwright profile to sign in once")
    lg.add_argument("--profile", default=DEFAULT_PROFILE, help="profile name in ~/.webauto_profiles (default %(default)s)")
    lg.set_defaults(func=_run_login)
    r = s.add_parser("images", help="generate and download images")
    r.add_argument("--prompts-file", required=True, help=".txt (one prompt per line, 'name | prompt') or .json")
    r.add_argument("--model", default="auto", choices=sorted(CATALOG), help="default model (items in a .json can override)")
    r.add_argument("--size", default="small", choices=("small", "medium"))
    r.add_argument("--count", type=int, default=1, choices=(1, 2, 3, 4), help="images per prompt (ignored for fixed-count models)")
    r.add_argument("--cap", type=int, default=DEFAULT_CAP, help="credits per day to spend at most (default %(default)s)")
    r.add_argument("--out", default=str(default_out("leonardo")), help="output root; images go to <out>/<date>/")
    r.add_argument("--dry-run", action="store_true", help="only print the plan, open no browser")
    add_engine_args(r, DEFAULT_PROFILE)
    r.set_defaults(func=_run_images)


def _run_costs(a):
    print(f"{'key':14} {'model':22} {'size':7} {'pixels':10} {'credits':>7} {'imgs':>4} {'per img':>7}")
    for key, shown, size, px, c, n, per in cost_table():
        print(f"{key:14} {shown:22} {size:7} {px:10} {c:>7} {n:>4} {per:>7}")


def _run_login(a):
    from .pw_browser import login_window
    run(login_window(a.profile, LOGIN_URL))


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
    if not plan:
        print("Nothing to run; no browser opened.")
        return
    run(images(plan, a.out, a.cap, engine=a.engine, profile=a.profile, headed=a.headed))
