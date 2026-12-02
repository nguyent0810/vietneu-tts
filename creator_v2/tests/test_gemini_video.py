"""webauto gemini-video: phần thuần (không trình duyệt)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from webauto import cli, gemini_video as G


def test_phan_loai_phan_hoi():
    assert G.response_kind("Something went wrong. Please try again later.") == "error"  # 02/12 thật
    assert G.response_kind("You've reached your daily limit for video generations. Come back tomorrow.") == "limit"
    assert G.response_kind("I can't help with that request.") == "error"          # từ chối nội dung != hết lượt
    assert G.response_kind("Please try again later.") is None or G.response_kind("Please try again later.") != "limit"
    assert G.response_kind("You've hit the limit for video generations") == "limit"
    assert G.response_kind("Your video is ready! 0:00 / 0:10") is None
    assert G.response_kind("Generating your video...") is None


def test_cat_logo_giu_16_9_va_bo_tieng():
    vf = G.crop_filter()
    assert vf.startswith("crop=trunc(iw*0.875/2)*2:trunc(ih*0.875/2)*2:0:0")
    assert "scale=1920:1080:flags=lanczos" in vf
    cmd = G.finish_cmd("a.mp4", "b.mp4")
    assert "-an" in cmd and cmd[-1] == "b.mp4"
    assert "scale=1080:1920" in G.finish_cmd("a.mp4", "b.mp4", vertical=True)[G.finish_cmd("a.mp4", "b.mp4", vertical=True).index("-vf") + 1]


def test_logo_nam_ngoai_phan_giu():
    # logo đo trên 1280x720: x 1135–1185, y 570–625 -> phải nằm ngoài vùng giữ 0..0.875
    assert 1135 / 1280 > G.KEEP


def test_prompt_noi_ro_khung_dau():
    p = G.video_prompt("Slow dolly-in, smoke drifts.  ")
    assert p.startswith("Animate the attached image as the first frame")
    assert "Slow dolly-in, smoke drifts. No text" in p


def test_cli_co_lenh_gemini_video():
    a = cli.build_parser().parse_args(["gemini-video", "generate", "--image", "a.png", "--prompt", "x", "--out", "o.mp4"])
    assert a.ratio == "16:9" and a.func is G._run_generate


def test_cat_anh_bo_logo_giu_16_9():
    x0, y0, x1, y1 = G.image_crop_box(2752, 1536)
    assert (x0, y0) == (0, 0)
    assert x1 < int(2752 * 0.94)                 # logo ✦ bắt đầu ~x 0,94
    assert abs(x1 / y1 - 16 / 9) < 0.01


def test_finish_image_ra_1920x1080(tmp_path):
    from PIL import Image
    src = tmp_path / "raw.png"
    Image.new("RGBA", (2752, 1536), (10, 20, 30, 255)).save(src)
    out = G.finish_image(src, tmp_path / "k" / "ai_b001.png")
    im = Image.open(out)
    assert im.size == (1920, 1080) and im.mode == "RGB"
    assert not (tmp_path / "k" / "ai_b001.tmp.png").exists()


def test_doc_todo_chan_duong_dan_la():
    rows = G.parse_todo("fs_2027_a/ai_b001 | cảnh một\n../etc/x | xấu\nfs_2027_a/../b | xấu\nkhông có gạch\n"
                        "fs_2027_a/ai_b002 | cảnh | có gạch đứng trong prompt\n")
    assert rows == [("fs_2027_a", "ai_b001", "cảnh một"), ("fs_2027_a", "ai_b002", "cảnh | có gạch đứng trong prompt")]


def test_cli_co_lenh_images():
    a = cli.build_parser().parse_args(["gemini-video", "images", "--todo", "t.txt", "--media-root", "m"])
    assert a.func is G._run_images


def test_ten_file_bat_dau_bang_cham_bi_chan():
    assert G.parse_todo("k/.. | x\nk/.hidden | x\nk/ai_b001.v2 | ok\n") == [("k", "ai_b001.v2", "ok")]


def test_het_luot_anh():
    assert G.response_kind("You've reached the limit for image generations today") == "limit"
    assert G.response_kind("No more image generations left, come back tomorrow") == "limit"


class _Ctx:
    pages = []

    def new_page(self):
        return type("P", (), {"goto": lambda s, u: None, "wait_for_timeout": lambda s, ms: None})()

    def close(self):
        pass


class _CM:
    def __enter__(self):
        return object()

    def __exit__(self, *a):
        return False


def _patch(monkeypatch, mode=None, one=None):
    import playwright.sync_api as pw
    monkeypatch.setattr(pw, "sync_playwright", lambda: _CM())
    monkeypatch.setattr(G, "_launch", lambda p, prof, h: _Ctx())
    monkeypatch.setattr(G, "_image_mode", mode or (lambda page: None))
    monkeypatch.setattr(G, "_one_image", one or (lambda page, pr, out: out.parent.mkdir(parents=True, exist_ok=True) or out.write_bytes(b"x")))


def test_khong_con_anh_thi_khong_mo_trinh_duyet(tmp_path, monkeypatch):
    (tmp_path / "k").mkdir()
    (tmp_path / "k" / "a.png").write_bytes(b"x")
    monkeypatch.setattr(G, "_launch", lambda *a: (_ for _ in ()).throw(AssertionError("mở trình duyệt")))
    assert G.images([("k", "a", "p")], tmp_path, pause_s=0) == (0, 0, 0)


def test_loi_tam_khong_dung_lo_het_luot_thi_dung(tmp_path, monkeypatch):
    calls = []

    def one(page, pr, out):
        calls.append(pr)
        if pr == "loi":
            raise RuntimeError("Something went wrong")
        if pr == "het":
            raise SystemExit(G.LIMIT_EXIT)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"x")

    _patch(monkeypatch, one=one)
    rows = [("k", "a", "loi"), ("k", "b", "ok"), ("k", "c", "het"), ("k", "d", "ok2")]
    assert G.images(rows, tmp_path, pause_s=0) == (1, 1, G.LIMIT_EXIT)
    assert calls == ["loi", "ok", "het"]                    # dừng ở ảnh hết lượt, không thử "ok2"


def test_het_luot_ngay_khi_bat_che_do_anh(tmp_path, monkeypatch):
    def mode(page):
        raise SystemExit(G.LIMIT_EXIT)
    _patch(monkeypatch, mode=mode)
    assert G.images([("k", "a", "p"), ("k", "b", "p")], tmp_path, pause_s=0) == (0, 0, G.LIMIT_EXIT)
