"""Flow image mode on the "agent session" UI (30/11/2026): the pure parts, no browser, no DOM."""
import io
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from webauto import cli, common, flow


# --- lời nhắn gửi agent ---

def test_image_prompt_asks_for_exactly_one_image_and_keeps_the_prompt():
    msg = flow.agent_prompt("  a lamp on a balcony  ", ratio="16:9", mode="image")
    assert msg == ("Generate exactly one image now, without asking me anything. "
                   "Aspect ratio 16:9. Image: a lamp on a balcony")


def test_image_prompt_never_mentions_video_length_or_start_frame():
    msg = flow.agent_prompt("x", duration=8, ratio="9:16", has_frame=True, mode="image")
    assert "video" not in msg.lower()
    assert "seconds" not in msg and "start frame" not in msg
    assert "Aspect ratio 9:16." in msg


def test_image_prompt_without_ratio_leaves_it_to_the_defaults():
    assert "Aspect ratio" not in flow.agent_prompt("x", mode="image")


def test_image_prompt_states_the_count_when_more_than_one():
    msg = flow.agent_prompt("x", ratio="16:9", mode="image", count=3)
    assert msg.startswith("Generate exactly 3 images now, without asking me anything.")


def test_video_prompt_is_unchanged_by_the_image_variant():
    msg = flow.agent_prompt("slow dolly", duration=5, ratio="16:9", has_frame=True)
    assert msg.startswith("Generate exactly one video now")
    assert "exactly 5 seconds" in msg and msg.endswith("Scene and camera: slow dolly")


# --- tên file và bỏ qua file đã có ---

def test_image_name_first_output_is_the_bare_stem():
    assert flow.image_name("ai_03") == "ai_03.png"
    assert flow.image_name("ai_03", 1) == "ai_03.png"
    assert flow.image_name("ai_03", 2) == "ai_03_2.png"


def test_pending_prompts_skips_names_already_saved(tmp_path):
    (tmp_path / "ai_03.png").write_bytes(b"png")
    (tmp_path / "ai_04_raw.png").write_bytes(b"png")  # bản raw của tên khác không tính là đã có
    prompts = [("ai_03", "a"), ("ai_04", "b"), ("ai_05", "c")]
    todo, skipped = flow.pending_prompts(prompts, tmp_path)
    assert todo == [("ai_04", "b"), ("ai_05", "c")]
    assert skipped == [("ai_03", "a")]


def test_pending_prompts_redoes_an_empty_file_and_a_missing_folder(tmp_path):
    (tmp_path / "ai_03.png").write_bytes(b"")  # lần chạy trước chết giữa chừng
    todo, skipped = flow.pending_prompts([("ai_03", "a")], tmp_path)
    assert todo == [("ai_03", "a")] and skipped == []
    todo, skipped = flow.pending_prompts([("ai_03", "a")], tmp_path / "chua_co")
    assert todo == [("ai_03", "a")] and skipped == []


def test_generate_all_done_never_opens_a_browser(tmp_path, monkeypatch, capsys):
    (tmp_path / "ai_03.png").write_bytes(b"png")

    def boom(*a, **kw):
        raise AssertionError("browser must not start when every name exists")

    monkeypatch.setattr(flow, "launch", boom)
    assert flow.generate([("ai_03", "a")], tmp_path, mode="image") == []
    assert "ai_03.png already exists, skipped" in capsys.readouterr().out


# --- đọc file prompt 'name | prompt' ---

def test_prompts_file_names_and_prompts(tmp_path):
    f = tmp_path / "p.txt"
    f.write_text("# ghi chú\n\nai_03 | a woman, wide 16:9 frame\n  ai_04|bathroom | no text \nmột bà cụ bán hàng\n",
                 encoding="utf-8")
    got = common.parse_prompts(f)
    assert got[0] == ("ai_03", "a woman, wide 16:9 frame")
    assert got[1] == ("ai_04", "bathroom | no text")  # chỉ dấu | đầu tiên tách tên
    assert got[2] == ("003_mot-ba-cu-ban-hang", "một bà cụ bán hàng")  # dòng trơn: số thứ tự + slug


def test_prompts_file_to_output_names(tmp_path):
    f = tmp_path / "p.txt"
    f.write_text("ai_03 | x\nai_04 | y\n", encoding="utf-8")
    assert [flow.image_name(stem) for stem, _ in common.parse_prompts(f)] == ["ai_03.png", "ai_04.png"]


# --- Image defaults trong Agent settings ---

def test_model_name_re_matches_the_emoji_row_and_only_the_full_name():
    rx = flow.model_name_re("Nano Banana Pro")
    assert rx.search("🍌 Nano Banana Pro")
    assert rx.search("Nano Banana Pro")
    assert not rx.search("🍌 Nano Banana Pro Max")
    two = flow.model_name_re("Nano Banana 2")
    assert not two.search("🍌 Nano Banana 2.1") and not two.search("🍌 Nano Banana 2 Lite")
    assert flow.model_name_re("Omni 1.2 Flash").search("Omni 1.2 Flash")


class _Loc:
    def __init__(self, log, name):
        self.log, self.name = log, name
        self.first = self

    def click(self, **kw):
        self.log.append(self.name)


class _SettingsPage:
    def __init__(self):
        self.log = []
        self.keyboard = type("K", (), {"press": lambda s, k: None})()

    def wait_for_timeout(self, ms):
        pass

    def locator(self, sel):
        return _Loc(self.log, sel)

    def get_by_role(self, role, name=None, **kw):
        return _Loc(self.log, f"role:{role}:{getattr(name, 'pattern', name)}")

    def get_by_text(self, pattern, **kw):
        return _Loc(self.log, f"text:{getattr(pattern, 'pattern', pattern)}")


def test_apply_settings_image_opens_image_defaults():
    page = _SettingsPage()
    assert flow.apply_settings(page, "image", None, 1, None, "16:9") is None  # không ước credit cho ảnh
    log = page.log
    assert "button:has-text('Never')" in log
    assert any("Image defaults" in x for x in log) and not any("Video defaults" in x for x in log)
    assert any(x.startswith("text:") and "Banana" in x and "Pro" in x for x in log)
    assert "button:has-text('16:9')" in log and "button:has-text('x1')" in log
    assert log.count("role:button:Back") == 2


def test_apply_settings_unknown_mode_stops():
    with pytest.raises(SystemExit):
        flow.apply_settings(_SettingsPage(), "audio")


# --- credit ---

def test_parse_credits_from_account_panel_text():
    assert flow.parse_credits("Caramel\n768 Google Flow credits\nResets Dec 23") == 768
    assert flow.parse_credits("1,050 Google Flow credits") == 1050
    assert flow.parse_credits("1.050 Google Flow credits") == 1050
    assert flow.parse_credits("Upgrade") is None
    assert flow.parse_credits("") is None and flow.parse_credits(None) is None


def test_credits_spent():
    assert flow.credits_spent(768, 768) == (0, 768)
    assert flow.credits_spent(768, 766) == (2, 766)
    assert flow.credits_spent(768, 800) == (0, 800)      # hạn mức vừa reset: không tính âm
    assert flow.credits_spent(None, 700) == (None, 700)  # không đọc được: không đoán
    assert flow.credits_spent(700, None) == (None, 700)


# --- định dạng file tải về ---

def test_image_ext_by_magic_bytes():
    assert flow.image_ext(b"\x89PNG\r\n\x1a\n....") == ".png"
    assert flow.image_ext(b"\xff\xd8\xff\xe0....") == ".jpg"
    assert flow.image_ext(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == ".webp"
    assert flow.image_ext(b"<html>") == ".bin"


def test_write_png_reencodes_jpeg_and_keeps_png_bytes(tmp_path):
    from PIL import Image

    im = Image.new("RGB", (32, 18), (10, 40, 90))
    jpg, png = io.BytesIO(), io.BytesIO()
    im.save(jpg, "JPEG")
    im.save(png, "PNG")
    a = flow.write_png(jpg.getvalue(), tmp_path / "a.png")
    assert flow.image_ext(a.read_bytes()) == ".png"  # tên .png thì bên trong phải là PNG
    with Image.open(a) as got:
        assert got.size == (32, 18)
    b = flow.write_png(png.getvalue(), tmp_path / "b.png")
    assert b.read_bytes() == png.getvalue()


# --- CLI ---

def test_cli_image_options():
    p = cli.build_parser()
    a = p.parse_args(["flow", "generate", "--prompts-file", "f.txt"])
    assert a.mode == "image" and a.max_per_project is None and a.max_image_credits is None
    b = p.parse_args(["flow", "generate", "--prompts-file", "f.txt", "--max-per-project", "10",
                      "--max-image-credits", "2"])
    assert b.max_per_project == 10 and b.max_image_credits == 2


# --- dấu trên ảnh của giao diện agent (đo 30/11/2026) ---

def test_agent_mark_box_covers_the_measured_marks():
    pytest.importorskip("numpy")
    from webauto.imagefix import agent_mark_box, agent_measured_frame

    # 2K: dấu ✦ ~102 px, đo được bbox (2445, 1229)-(2547, 1331) trên 2752×1536
    x0, y0, x1, y1 = agent_mark_box(2752, 1536)
    assert x0 <= 2445 - 10 and y0 <= 1229 - 10 and x1 >= 2547 + 10 and y1 >= 1331 + 10
    # 1K: nhãn "AI" ~48×35 px, đo được bbox (1296, 701)-(1344, 736) trên 1376×768
    x0, y0, x1, y1 = agent_mark_box(1376, 768)
    assert x0 <= 1296 - 5 and y0 <= 701 - 5 and x1 >= 1344 + 5 and y1 >= 736 + 5
    assert agent_measured_frame(2752, 1536) and agent_measured_frame(1376, 768)
    assert not agent_measured_frame(1536, 2752) and not agent_measured_frame(1024, 1024)


@pytest.mark.parametrize("w,h,expect,mark", [
    (2752, 1536, (2428, 1355), (2445, 1229, 2547, 1331)),
    (1376, 768, (1286, 718), (1296, 701, 1344, 736)),
])
def test_strip_mark_agent_crop_drops_the_mark_and_keeps_the_ratio(tmp_path, w, h, expect, mark):
    pytest.importorskip("cv2")
    from PIL import Image, ImageDraw

    from webauto.imagefix import strip_mark

    im = Image.new("RGB", (w, h), (20, 40, 80))
    ImageDraw.Draw(im).rectangle(mark, fill=(230, 230, 230))  # chỗ dấu đo được
    path = tmp_path / "x.png"
    im.save(path)
    strip_mark(path, "crop", known_flow="agent")
    with Image.open(path) as got:
        assert got.size == expect
        assert abs(got.size[0] - got.size[1] * w / h) <= 1
        assert got.size[0] <= mark[0] or got.size[1] <= mark[1]
        assert got.convert("L").getextrema()[1] < 100  # không còn điểm sáng nào của dấu


def test_strip_mark_agent_unmeasured_frame_cuts_both_edges(tmp_path):
    pytest.importorskip("cv2")
    from PIL import Image

    from webauto.imagefix import agent_mark_box, strip_mark

    w, h = 1536, 2752  # 2K dọc: chưa đo trên giao diện agent
    path = tmp_path / "x.png"
    Image.new("RGB", (w, h), (20, 40, 80)).save(path)
    strip_mark(path, "crop", known_flow="agent")
    box = agent_mark_box(w, h)
    with Image.open(path) as got:
        assert got.size[0] <= box[0] and got.size[1] <= box[1]
        assert abs(got.size[0] - got.size[1] * w / h) <= 1


def test_strip_mark_agent_fill_warns_and_leaves_the_file(tmp_path, capsys):
    pytest.importorskip("cv2")
    from PIL import Image

    from webauto.imagefix import strip_mark

    path = tmp_path / "x.png"
    Image.new("RGB", (2752, 1536), (20, 40, 80)).save(path)
    raw = path.read_bytes()
    strip_mark(path, "fill", known_flow="agent")
    assert path.read_bytes() == raw
    assert "Flow agent" in capsys.readouterr().err


def test_save_image_tile_uses_the_agent_marks(tmp_path, monkeypatch):
    """Ảnh tải từ giao diện agent phải đi qua hộp dấu mới, không phải hộp ✦ 55 px cũ."""
    from PIL import Image

    png = io.BytesIO()
    Image.new("RGB", (64, 36), (1, 2, 3)).save(png, "PNG")
    seen = {}

    def fake_finish(path, mode="crop", keep_raw=False, known_flow=True):
        seen.update(path=path, mode=mode, keep_raw=keep_raw, known_flow=known_flow)
        return path

    class Page:
        class context:
            class request:
                @staticmethod
                def get(url):
                    return type("R", (), {"body": lambda self: png.getvalue()})()

    monkeypatch.setattr(flow, "finish_image", fake_finish)
    f = flow.save_image_tile(Page(), "mid", "https://x/y", tmp_path, "ai_03", 1, "1K", "crop", True)
    assert f == tmp_path / "ai_03.png" and f.is_file()
    assert seen["known_flow"] == "agent" and seen["mode"] == "crop" and seen["keep_raw"] is True


def test_save_image_tile_leaves_no_half_file_when_strip_fails(tmp_path, monkeypatch):
    from PIL import Image

    png = io.BytesIO()
    Image.new("RGB", (64, 36), (1, 2, 3)).save(png, "PNG")

    class Page:
        class context:
            class request:
                @staticmethod
                def get(url):
                    return type("R", (), {"body": lambda self: png.getvalue()})()

    def boom(*a, **kw):
        raise RuntimeError("strip failed")

    monkeypatch.setattr(flow, "finish_image", boom)
    with pytest.raises(RuntimeError):
        flow.save_image_tile(Page(), "mid", "https://x/y", tmp_path, "ai_03", 1, "1K")
    assert not (tmp_path / "ai_03.png").exists()  # chạy lại sẽ làm lại tên này


# --- đóng trình duyệt ---

def test_close_context_leaves_the_project_page_first():
    log = []

    class Page:
        def goto(self, url, **kw):
            log.append(("goto", url))

    class Ctx:
        def close(self):
            log.append(("close",))

    flow.close_context(Ctx(), Page())
    assert log == [("goto", "about:blank"), ("close",)]


def test_close_context_still_closes_when_the_page_is_dead_or_missing():
    log = []

    class Dead:
        def goto(self, url, **kw):
            raise RuntimeError("page crashed")

    class Ctx:
        def close(self):
            log.append("close")

    flow.close_context(Ctx(), Dead())
    flow.close_context(Ctx())
    assert log == ["close", "close"]
