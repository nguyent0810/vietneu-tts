import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("chant_video", Path(__file__).resolve().parents[1] / "tools/long/chant/chant_video.py")
CV = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CV)


def test_cycle_filter_noi_xfade_va_mo_hai_dau():
    f = CV.cycle_filter(3, 180, 8)
    assert "[0:v][1:v]xfade=transition=fade:duration=8:offset=172.00[v1]" in f
    assert "[v1][2:v]xfade=transition=fade:duration=8:offset=344.00[v2]" in f
    # tổng 3*180 - 2*8 = 524 s -> mờ ra bắt đầu 521
    assert f.endswith("[v2]fade=t=in:st=0:d=3,fade=t=out:st=521.00:d=3[vo]")


def test_title_png_trong_suot_khi_khong_co_chu(tmp_path):
    from PIL import Image
    p = tmp_path / "t.png"
    CV.title_png(p, "")
    im = Image.open(p)
    assert im.size == (1920, 1080) and im.getextrema()[3] == (0, 0)
    CV.title_png(p, "Tụng Kinh Chiều")
    assert Image.open(p).getextrema()[3][1] > 0


def test_can_smoke():
    import pytest
    with pytest.raises(SystemExit):
        CV.main(["--audio", "a.wav", "--images", "x.png", "--out", "o.mp4"])


def test_cycle_filter_mot_anh_van_mo_hai_dau_va_bien():
    import pytest
    assert CV.cycle_filter(1, 180, 8) == "[0:v]fade=t=in:st=0:d=3,fade=t=out:st=177.00:d=3[vo]"
    assert CV.cycle_filter(1, 4, 0).endswith("fade=t=out:st=2.00:d=2[vo]")  # clip ngắn: mờ ≤ nửa vòng
    for bad in ((0, 10, 1), (2, 10, 10), (2, 10, -1), (1, 0, 0)):
        with pytest.raises(ValueError):
            CV.cycle_filter(*bad)


def test_parser_mac_dinh_va_thieu_smoke(capsys):
    import pytest
    a = CV.build_parser().parse_args(["--audio", "a.wav", "--images", "x.png", "y.png", "--smoke", "s.mp4", "--out", "o.mp4"])
    assert (a.seg, a.xfade, a.fps, a.drone_db, a.limit) == (180, 8, 24, None, None)
    assert a.images == ["x.png", "y.png"]
    with pytest.raises(SystemExit) as e:
        CV.build_parser().parse_args(["--audio", "a.wav", "--images", "x.png", "--out", "o.mp4"])
    assert e.value.code == 2 and "--smoke" in capsys.readouterr().err


def test_main_bao_loi_tham_so_truoc_khi_tron_am():
    import pytest
    with pytest.raises(ValueError):
        CV.main(["--audio", "khong_co.wav", "--images", "x.png", "y.png", "--smoke", "s.mp4", "--out", "o.mp4", "--seg", "5", "--xfade", "5"])
