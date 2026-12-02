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
