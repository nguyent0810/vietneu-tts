import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("grok_clip", Path(__file__).resolve().parents[1] / "tools/long/grok_clip.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)


def test_prompt_dung_cong_cu_va_khung_dau():
    p = G.grok_prompt("  slow dolly-in, smoke drifts.  ", 6.4)
    assert "image_to_video" in p and "frame.png" in p and "start frame" in p
    assert "slow dolly-in, smoke drifts." in p and "about 6 seconds" in p and "No text" in p
    assert "clip.mp4" in p


def test_hau_ky_bo_tieng_phu_kin_1080p():
    cmd = G.upscale_cmd(Path("a.mp4"), Path("b.mp4"))
    assert "-an" in cmd
    vf = cmd[cmd.index("-vf") + 1]
    assert "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos" in vf and "crop=1920:1080" in vf
    assert cmd[-1] == "b.mp4"


def test_thieu_anh_bao_loi(tmp_path):
    import pytest
    with pytest.raises(SystemExit):
        G.main(["--image", str(tmp_path / "khong_co.png"), "--prompt", "x", "--out", str(tmp_path / "o.mp4")])


class R:
    def __init__(self, out=""):
        self.stdout, self.stderr = out, ""


def test_zdr_thi_exit_3(tmp_path, monkeypatch):
    import pytest
    img = tmp_path / "a.png"; img.write_bytes(b"x")
    monkeypatch.setattr(G.subprocess, "run", lambda *a, **k: R("Video generation tools are unavailable under zero data retention (ZDR)"))
    with pytest.raises(SystemExit) as e:
        G.make_clip(img, "pan", tmp_path / "o.mp4")
    assert e.value.code == 3


def test_khong_co_clip_thi_loi_va_khong_dong_file_dich(tmp_path, monkeypatch):
    import pytest
    img = tmp_path / "a.png"; img.write_bytes(b"x")
    out = tmp_path / "o.mp4"; out.write_bytes(b"cu")
    monkeypatch.setattr(G.subprocess, "run", lambda *a, **k: R("done"))
    with pytest.raises(RuntimeError):
        G.make_clip(img, "pan", out)
    assert out.read_bytes() == b"cu"


def test_clip_sau_xu_ly_sai_thi_giu_file_cu(tmp_path, monkeypatch):
    import pytest
    img = tmp_path / "a.png"; img.write_bytes(b"x")
    out = tmp_path / "o.mp4"; out.write_bytes(b"cu")

    def fake_run(cmd, **k):
        if cmd[0] == "grok":
            (Path(k["cwd"]) / "clip.mp4").write_bytes(b"v" * 20000)
        else:  # ffmpeg ghi file tạm
            Path(cmd[-1]).write_bytes(b"moi")
        return R()

    monkeypatch.setattr(G.subprocess, "run", fake_run)
    monkeypatch.setattr(G, "probe", lambda p: (736, 400, 6.0))
    with pytest.raises(RuntimeError):
        G.make_clip(img, "pan", out)
    assert out.read_bytes() == b"cu" and not (tmp_path / "o.tmp.mp4").exists()
