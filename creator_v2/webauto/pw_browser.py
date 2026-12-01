"""Playwright adapter implementing the subset of Browsentic used by studio collect."""
from contextlib import asynccontextmanager
from pathlib import Path
import re

from .browsentic import DOWNLOAD_DIR
from .studio_abtest import PROFILES, UA


class PlaywrightBrowser:
    """Async Browsentic-compatible browser backed by a persistent Playwright context."""

    def __init__(self, context, page=None):
        self.context = context
        self.pages = {}
        self.next_tab_id = 1
        self.active = None
        for p in context.pages:
            self._remember(p)
        if page is not None:
            self._remember(page)

    def _remember(self, page):
        for tab_id, existing in self.pages.items():
            if existing is page:
                self.active = tab_id
                return tab_id
        tab_id = self.next_tab_id
        self.next_tab_id += 1
        self.pages[tab_id] = page
        self.active = tab_id
        return tab_id

    @property
    def page(self):
        if self.active not in self.pages:
            raise RuntimeError("no active browser tab")
        return self.pages[self.active]

    @staticmethod
    def locator(page, target=None):
        target = target or {}
        if "selector" in target:
            loc = page.locator(target["selector"])
        elif "text" in target:
            loc = page.get_by_text(target["text"])
        else:
            raise ValueError("target must contain selector or text")
        if "nth" in target:
            loc = loc.nth(int(target["nth"]))
        return loc

    async def call(self, tool, **args):
        if tool == "browsentic_status":
            page = self.page
            return {"activeTab": {"url": page.url}}
        if tool == "page_navigate":
            page = self.page
            action = args.get("action")
            try:
                if action == "reload":
                    await page.reload()
                elif action == "back":
                    await page.go_back()
                else:
                    await page.goto(args["url"], wait_until="domcontentloaded")
            except Exception as e:
                raise RuntimeError(f"page_navigate: {e}") from e
            return {}
        if tool == "page_openTab":
            new_page = await self.context.new_page()
            try:
                if args.get("url"):
                    await new_page.goto(args["url"], wait_until="domcontentloaded")
            except Exception as e:
                await new_page.close()
                raise RuntimeError(f"page_openTab: {e}") from e
            tab_id = self._remember(new_page)
            return {"tabId": tab_id}
        if tool == "page_closeTab":
            tab_id = int(args["tabId"])
            tab = self.pages.pop(tab_id, None)
            if tab is None:
                raise RuntimeError(f"unknown tabId: {tab_id}")
            await tab.close()
            if self.active == tab_id:
                self.active = next(reversed(self.pages), None)
            return {}
        if tool == "page_waitForElement":
            page = self.page
            target = args.get("target")
            loc = self.locator(page, target)
            state = args.get("state", "visible")
            timeout = args.get("timeoutMs", 30000)
            try:
                await loc.first.wait_for(state=state, timeout=timeout)
            except Exception as e:
                raise RuntimeError(f"page_waitForElement: {e}") from e
            return {}
        if tool == "page_extractText":
            page = self.page
            target = args.get("target")
            loc = self.locator(page, target) if target else page.locator("body")
            try:
                content = await loc.first.inner_text()
            except Exception as e:
                raise RuntimeError(f"page_extractText: {e}") from e
            maximum = args.get("maxLength")
            return {"content": content[:maximum] if maximum is not None else content}
        if tool == "page_trustedClick":
            page = self.page
            target = args.get("target")
            try:
                if target:
                    await self.locator(page, target).first.click()
                else:
                    point = args.get("point") or args
                    await page.mouse.click(point["x"], point["y"])
            except Exception as e:
                raise RuntimeError(f"page_trustedClick: {e}") from e
            return {}
        if tool == "page_captureDownload":
            page = self.page
            target = args.get("target")
            timeout = args.get("timeoutMs", 30000)
            DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
            try:
                async with page.expect_download(timeout=timeout) as pending:
                    if target:
                        await self.locator(page, target).first.click()
                    elif args.get("url"):
                        try:
                            await page.goto(args["url"], wait_until="domcontentloaded")
                        except Exception as e:
                            if "download is starting" not in str(e).lower():
                                raise
                    else:
                        raise ValueError("page_captureDownload requires target or url")
                download = await pending.value
                filename = Path(download.suggested_filename or "download").name or "download"
                dest = DOWNLOAD_DIR / filename
                await download.save_as(str(dest))
            except Exception as e:
                raise RuntimeError(f"page_captureDownload: {e}") from e
            return {"name": dest.name, "size": dest.stat().st_size, "savedTo": str(dest)}
        raise RuntimeError(f"unsupported Browsentic tool: {tool}")

    async def first(self, tool, selectors, **args):
        last = None
        for selector in selectors:
            try:
                return await self.call(tool, target={"selector": selector}, **args)
            except RuntimeError as e:
                last = e
        if last:
            raise last
        raise RuntimeError("no selectors provided")

    async def text(self, **target):
        return (await self.call("page_extractText", **target)).get("content", "")


@asynccontextmanager
async def pw_browser(profile, headless=True):
    """Open ~/.webauto_profiles/<profile>; create no profile implicitly."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", profile or ""):
        raise ValueError(f"invalid profile name: {profile!r}")
    profile_dir = PROFILES / profile
    if not profile_dir.is_dir():
        raise ValueError(f"profile not found: {profile_dir}; run `webauto studio abtest-login {profile}` first")
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            str(profile_dir), channel="chrome", headless=headless, user_agent=UA,
            viewport={"width": 1400, "height": 950},
            args=["--disable-blink-features=AutomationControlled"], accept_downloads=True,
        )
        try:
            yield PlaywrightBrowser(context)
        finally:
            await context.close()
