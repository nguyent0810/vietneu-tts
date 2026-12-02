"""Flow composer UI (02/12/2026): Start/End khung + popover Settings trigger. Phần thuần + trang giả, không trình duyệt."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from webauto import flow


class FakeLoc:
    def __init__(self, page, name, n=1, text=""):
        self.page, self.name, self.n, self.text = page, name, n, text
        self.first = self

    def count(self):
        return self.n

    def all(self):
        return [self] if self.n else []

    def all_inner_texts(self):
        return []

    def click(self, **kw):
        self.page.log.append(("click", self.name))

    def focus(self):
        self.page.log.append(("focus", self.name))

    def inner_text(self):
        return self.text() if callable(self.text) else self.text

    def get_by_text(self, t, **kw):
        return FakeLoc(self.page, f"text:{getattr(t, 'pattern', t)}")

    def get_by_role(self, role, name=None, **kw):
        return FakeLoc(self.page, f"role:{role}:{getattr(name, 'pattern', name)}")

    def locator(self, sel):
        if sel == "[aria-label='Select model family']":
            return FakeLoc(self.page, sel, 1, self.page.current_model)
        return FakeLoc(self.page, sel)


class FakeKeyboard:
    def __init__(self, page):
        self.page = page

    def press(self, k):
        self.page.keys.append(k)


class FakeComposerPage:
    """Composer: popover text shows '<n> Sec' after the arrow presses and the credit line."""

    def __init__(self, model="Omni 1.2 Flash"):
        self.log, self.keys, self.current_model = [], [], model
        self.keyboard = FakeKeyboard(self)

    def wait_for_timeout(self, ms):
        pass

    def locator(self, sel):
        if sel == flow.COMPOSER:
            return FakeLoc(self, sel, 1)
        if sel == ".cdk-overlay-container":
            def text():  # đọc lúc gọi, như DOM thật
                secs = 3 + self.keys.count("ArrowRight")
                return f"Length {secs} Sec x1 x2 Generating will use {secs * 3} credits"
            return FakeLoc(self, sel, 1, text)
        return FakeLoc(self, sel, 0)


def test_length_steps_tu_3_den_15_giay():
    # thanh Length là input range 0..12 = 3..15 giây
    assert flow.length_steps(3) == 0
    assert flow.length_steps(6) == 3
    assert flow.length_steps(15) == 12
    assert flow.length_steps("8") == 5
    for bad in (2, 16):
        with pytest.raises(ValueError):
            flow.length_steps(bad)


def test_validate_duration_cho_3_giay():
    assert flow.validate_duration(3) == 3
    with pytest.raises(ValueError):
        flow.validate_duration(2)


def test_doc_credit_flow_bao_truoc():
    assert flow.parse_composer_credits("Length 6 Sec x1 x2 Generating will use 18 credits") == 18
    assert flow.parse_composer_credits("no cost line") is None


def test_chon_model_dung_ten_khong_nham_phien_ban():
    rows = ["Omni 1.2 Flash", "Omni 1.1 Flash\nLeaving Dec 5", "Veo 3.1 - Lite", "Veo 3.1 - Fast\nLeaving Dec 5",
            "Veo 3.1 - Quality\nLeaving Dec 5"]
    assert flow.pick_model_option(rows, "Omni 1.2 Flash") == 0
    assert flow.pick_model_option(rows, "Omni 1.2") == 0           # tiền tố duy nhất
    assert flow.pick_model_option(rows, "Veo 3.1 - Fast") == 3     # bỏ dòng "Leaving Dec 5"
    assert flow.pick_model_option(rows, "Veo 3.1") is None         # trùng 3 dòng
    assert flow.pick_model_option(rows, "Imagen") is None
    imgs = ["🍌 Nano Banana Pro", "🍌 Nano Banana 2", "🍌 Nano Banana 2 Lite"]
    assert flow.pick_model_option(imgs, "Nano Banana 2") == 1      # đúng tên, không nhầm "2 Lite"
    assert flow.pick_model_option(imgs, "Nano Banana Pro") == 0


def test_dong_upload_khop_dung_ten_file():
    rx = flow.upload_option_re("1.png")
    assert rx.search("1.png") and rx.search("thumb\n1.png")
    assert not rx.search("11.png")
    assert not rx.search("Uploading\n1.png x")


def test_apply_settings_composer_keo_thanh_length_va_tra_credit():
    page = FakeComposerPage()
    credits = flow.apply_settings(page, "video", None, 1, 6, "16:9", "720p")
    assert credits == 18
    assert page.keys.count("Home") == 1 and page.keys.count("ArrowRight") == 3
    clicks = [n for _, n in page.log]
    assert "text:Video" in clicks and "text:Frames" in clicks and "text:16:9" in clicks
    assert "text:720p" in clicks and "text:x1" in clicks


def test_apply_settings_composer_bao_loi_khi_length_lech():
    class Stuck(FakeComposerPage):
        def locator(self, sel):
            if sel == ".cdk-overlay-container":
                return FakeLoc(self, sel, 1, "Length 6 Sec")  # thanh không nhúc nhích
            return super().locator(sel)

    with pytest.raises(RuntimeError):
        flow.apply_settings(Stuck(), "video", None, 1, 9, None, None)


def test_nhan_dien_giao_dien_va_khung_dau():
    class P:
        def __init__(self, sel):
            self.sel = sel

        def locator(self, s):
            return FakeLoc(self, s, self.sel.get(s, 0))

    composer = P({flow.COMPOSER: 1, flow.COMPOSER_FRAME: 1})
    agent = P({flow.AGENT_SETTINGS: 1})
    assert flow.is_composer_ui(composer) and not flow.is_composer_ui(agent)
    assert flow.verify_start_frame_chip(composer)
    assert not flow.verify_start_frame_chip(P({flow.COMPOSER: 1}))


def test_doi_model_khi_dang_de_ban_khac():
    # đang để "Nano Banana 2 Lite", muốn "Nano Banana 2" -> phải mở danh sách, không chấp nhận tiền tố
    page = FakeComposerPage(model="Nano Banana 2 Lite")
    with pytest.raises(SystemExit):  # trang giả không có danh sách model -> báo lỗi thay vì chạy nhầm bản
        flow.apply_settings(page, "image", "Nano Banana 2", 1, None, None, None)
    assert ("click", "[aria-label='Select model family']") in page.log


def test_go_khung_cu_khong_duoc_thi_dung():
    class Stuck:
        def __init__(self):
            self.log, self.keys = [], []
            self.keyboard = FakeKeyboard(self)

        def wait_for_timeout(self, ms):
            pass

        def locator(self, sel):  # chip khung cũ không bao giờ biến mất
            n = 1 if sel in (flow.COMPOSER_FRAME, "button[aria-label='Image ingredient']") else 0
            return FakeLoc(self, sel, n)

    with pytest.raises(RuntimeError, match="khung đầu cũ"):
        flow.set_composer_start_frame(Stuck(), "a.png")
