"""Pure tests for the Playwright/Browsentic adapter; no browser or network is started."""
import asyncio

import pytest

from webauto import pw_browser, studio


class Locator:
    def __init__(self, kind, value, nth_value=None, page=None):
        self.kind, self.value, self.nth_value = kind, value, nth_value
        self.page = page
        self.first = self

    def nth(self, n):
        return Locator(self.kind, self.value, n, self.page)

    async def wait_for(self, **kwargs):
        self.page.events.append(("wait_for", self.kind, self.value, kwargs))

    async def inner_text(self):
        return self.page.content

    async def click(self):
        self.page.events.append(("locator_click", self.kind, self.value, self.nth_value))


class FakePage:
    def __init__(self, url="about:blank"):
        self.url, self.content = url, "hello world"
        self.events, self.closed = [], False
        self.mouse = type("Mouse", (), {"click": self._mouse_click})()

    def locator(self, selector):
        return Locator("selector", selector, page=self)

    def get_by_text(self, text):
        return Locator("text", text, page=self)

    async def _mouse_click(self, x, y):
        self.events.append(("mouse_click", x, y))

    async def goto(self, url, **kwargs):
        self.events.append(("goto", url, kwargs))
        self.url = url

    async def reload(self): self.events.append(("reload",))
    async def go_back(self): self.events.append(("back",))
    async def close(self): self.closed = True


class FakeContext:
    def __init__(self, pages=()): self.pages, self.created = list(pages), []
    async def new_page(self):
        page = FakePage()
        self.pages.append(page)
        self.created.append(page)
        return page


def make_browser(pages=(FakePage("https://studio.test"),)):
    context = FakeContext(pages)
    return pw_browser.PlaywrightBrowser(context), context


def test_target_selector_text_and_nth_map_to_locator():
    page = FakePage()
    selector = pw_browser.PlaywrightBrowser.locator(page, {"selector": "button.export", "nth": 2})
    text = pw_browser.PlaywrightBrowser.locator(page, {"text": "(.csv)"})
    assert (selector.kind, selector.value, selector.nth_value) == ("selector", "button.export", 2)
    assert (text.kind, text.value, text.nth_value) == ("text", "(.csv)", None)
    with pytest.raises(ValueError, match="selector or text"):
        pw_browser.PlaywrightBrowser.locator(page, {})


def test_unknown_tool_is_runtime_error():
    browser = pw_browser.PlaywrightBrowser(type("Context", (), {"pages": [FakePage()]})())
    with pytest.raises(RuntimeError, match="unsupported Browsentic tool"):
        asyncio.run(browser.call("not_a_tool"))


def test_empty_context_opens_tab_and_tab_lifecycle():
    async def run():
        browser, context = make_browser(())
        assert browser.active is None
        opened = await browser.call("page_openTab", url="https://new.test")
        assert opened == {"tabId": 1}
        assert context.created[0].url == "https://new.test"
        assert await browser.call("browsentic_status") == {"activeTab": {"url": "https://new.test"}}
        await browser.call("page_closeTab", tabId=1)
        assert context.created[0].closed and browser.active is None
        again = await browser.call("page_openTab")
        assert again == {"tabId": 2}
    asyncio.run(run())


def test_navigation_wait_extract_and_click_tools():
    async def run():
        browser, _ = make_browser()
        page = browser.page
        await browser.call("page_navigate", url="https://next.test")
        await browser.call("page_navigate", action="reload")
        await browser.call("page_navigate", action="back")
        await browser.call("page_waitForElement", target={"text": "Export"}, state="attached", timeoutMs=12)
        assert await browser.call("page_extractText") == {"content": "hello world"}
        assert await browser.call("page_extractText", target={"selector": "main"}, maxLength=0) == {"content": ""}
        await browser.call("page_trustedClick", target={"selector": "button", "nth": 1})
        await browser.call("page_trustedClick", point={"x": 4, "y": 7})
        assert ("reload",) in page.events and ("back",) in page.events
        assert ("mouse_click", 4, 7) in page.events
    asyncio.run(run())


def test_playwright_failures_are_runtime_errors_and_first_falls_back():
    class BrokenLocator(Locator):
        async def inner_text(self): raise ValueError("timeout")
    class Page(FakePage):
        def locator(self, selector):
            return BrokenLocator("selector", selector, page=self)
    async def run():
        browser, _ = make_browser((Page(),))
        with pytest.raises(RuntimeError, match="page_extractText: timeout"):
            await browser.call("page_extractText", target={"selector": "bad"})
        # first catches adapter RuntimeErrors and tries the next candidate.
        browser.page.locator = lambda s: BrokenLocator("selector", s, page=browser.page)
        with pytest.raises(RuntimeError, match="page_extractText"):
            await browser.first("page_extractText", ["one", "two"])
    asyncio.run(run())


def test_open_tab_failure_closes_page_and_preserves_active_tab():
    class BadPage(FakePage):
        async def goto(self, url, **kwargs): raise ValueError("navigation failed")
    class Context(FakeContext):
        async def new_page(self):
            page = BadPage()
            self.created.append(page)
            return page
    async def run():
        old = FakePage("https://old.test")
        context = Context((old,))
        browser = pw_browser.PlaywrightBrowser(context)
        with pytest.raises(RuntimeError, match="page_openTab: navigation failed"):
            await browser.call("page_openTab", url="https://bad.test")
        assert context.created[0].closed
        assert browser.page is old
    asyncio.run(run())


def test_capture_download_target_and_url(monkeypatch, tmp_path):
    class Download:
        suggested_filename = ""
        async def save_as(self, dest):
            from pathlib import Path
            Path(dest).write_bytes(b"csv")
    class Page(FakePage):
        class Expect:
            def __init__(self, download):
                async def completed(): return download
                self.value = completed()
            async def __aenter__(self): return self
            async def __aexit__(self, *args): pass
        def expect_download(self, **kwargs): return self.Expect(Download())
    async def run():
        monkeypatch.setattr(pw_browser, "DOWNLOAD_DIR", tmp_path)
        browser, _ = make_browser((Page(),))
        for args in ({"target": {"text": "CSV"}}, {"url": "https://files.test/a.csv"}):
            result = await browser.call("page_captureDownload", **args)
            assert set(result) == {"name", "size", "savedTo"}
            assert result["name"] == "download" and result["size"] == 3
            assert (tmp_path / "download").read_bytes() == b"csv"
    asyncio.run(run())


def test_invalid_profile_name_is_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr(pw_browser, "PROFILES", tmp_path)
    async def open_profile():
        async with pw_browser.pw_browser("../bad"):
            pass
    with pytest.raises(ValueError, match="invalid profile name"):
        asyncio.run(open_profile())


def test_profile_missing_has_login_hint(monkeypatch, tmp_path):
    monkeypatch.setattr(pw_browser, "PROFILES", tmp_path)
    with pytest.raises(ValueError, match="abtest-login sample"):
        async def open_profile():
            async with pw_browser.pw_browser("sample"):
                pass
        asyncio.run(open_profile())


def test_browser_selection_preserves_browsentic_by_default(monkeypatch):
    from webauto import browsentic
    assert studio._browser_context() is not None
    # The default is the original Browsentic context manager; no Playwright import is needed.
    assert studio._browser_context().__class__ is browsentic.browser().__class__


def test_profile_flag_selects_playwright_and_maps_headed(monkeypatch):
    calls = []
    class CM:
        pass
    def fake(profile, headless=True):
        calls.append((profile, headless))
        return CM()
    monkeypatch.setattr(pw_browser, "pw_browser", fake)
    selected = studio._browser_context("studio", headed=True)
    assert isinstance(selected, CM)
    assert calls == [("studio", False)]


def test_cli_profile_flags_exist_on_collect_and_channels():
    import argparse
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers()
    studio.add_parser(sub)
    collect = parser.parse_args(["studio", "collect", "--profile", "studio", "--headed"])
    channels = parser.parse_args(["studio", "channels", "--profile", "studio"])
    assert (collect.profile, collect.headed) == ("studio", True)
    assert (channels.profile, channels.headed) == ("studio", False)


def test_role_target_fill_and_click_element():
    class RolePage(FakePage):
        def get_by_role(self, role, name=None, exact=False):
            loc = Locator("role", (role, name, exact), page=self)

            async def fill(value):
                self.events.append(("fill", role, name, value))
            loc.fill = fill
            return loc

    page = RolePage()
    browser = pw_browser.PlaywrightBrowser(FakeContext([page]))
    asyncio.run(browser.call("page_clickElement", target={"role": "radio", "text": "16:9"}))
    asyncio.run(browser.call("page_fillInput", target={"role": "textbox", "text": "Prompt"}, value="hi"))
    assert page.events == [("locator_click", "role", ("radio", "16:9", False), None), ("fill", "textbox", "Prompt", "hi")]
