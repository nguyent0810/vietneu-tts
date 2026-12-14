"""13/12/2026: ghép cuối Long nối chương thẳng (concat) vào mux_audio, có thể nén lại ở bitrate cho trước. Chạy ffmpeg thật."""
import json
import shutil
import subprocess
from pathlib import Path

import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import hf_batch_render as HBR  # noqa: E402
import hyperframes_bridge as HB  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="cần ffmpeg")


@pytest.fixture
def lock_dir(tmp_path, monkeypatch):
    d = tmp_path / "locks"
    monkeypatch.setenv("VIENEU_LOCK_DIR", str(d))
    monkeypatch.delenv("VIENEU_FINAL_MIX_RAM_GATE", raising=False)
    monkeypatch.delenv("VIENEU_FINAL_MIX_LOCK_TIMEOUT_S", raising=False)
    return d


def _clip(path: Path, color: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={color}:s=320x180:r=30:d=1",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True)


def _probe(path: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@needs_ffmpeg
@pytest.mark.parametrize("rate", [None, "1M"])
def test_mux_concat_chuong_ra_file_co_hinh_va_tieng(tmp_path, rate):
    parts = [tmp_path / "ch00.mp4", tmp_path / "ch01.mp4"]
    _clip(parts[0], "red")
    _clip(parts[1], "blue")
    lst = HBR.write_concat_list(tmp_path, parts)
    wav = tmp_path / "mix.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=2", "-ar", "48000", str(wav)],
                   check=True)
    out = tmp_path / "final.mp4"
    HB.mux_audio(lst, wav, out, duration=2.0, loudness=HB.LOUD_TARGET["long"], video_concat=True, video_bitrate=rate)
    info = _probe(out)
    assert {s["codec_type"] for s in info["streams"]} == {"video", "audio"}
    assert abs(float(info["format"]["duration"]) - 2.0) < 0.2
    assert not (tmp_path / "silent.mp4").exists()


# ---------------- unit: bộ mã, kế hoạch đĩa, remix ----------------
def test_h264_encode_args_videotoolbox_va_libx264(monkeypatch):
    monkeypatch.setattr(HB, "h264_encoder", lambda: "h264_videotoolbox")
    assert HB.h264_encode_args(8000000) == ["-c:v", "h264_videotoolbox", "-b:v", "8000000", "-pix_fmt", "yuv420p",
                                            "-profile:v", "high"]
    monkeypatch.setattr(HB, "h264_encoder", lambda: "libx264")
    assert HB.h264_encode_args("8M")[-2:] == ["-preset", "medium"]


def test_h264_encoder_roi_ve_libx264_khi_khong_co_ffmpeg(monkeypatch):
    def boom(*_a, **_k):
        raise OSError("no ffmpeg")
    monkeypatch.setattr(HB.subprocess, "run", boom)
    assert HB.h264_encoder() == "libx264"


GiB = 1024 ** 3


def test_plan_ep_bitrate_khong_du_cho():
    rate, msg = HBR.final_video_plan(GiB, 3600, GiB, GiB, "8M")
    assert rate is None and msg.startswith("đĩa không đủ chỗ")


def test_plan_ep_bitrate_chuan_hoa():
    assert HBR.final_video_plan(GiB, 60, 1000, 100 * GiB, " 6M ") == ("6M", None)
    assert HBR.final_video_plan(GiB, 60, 1000, 100 * GiB, "  ") == (None, None)


def test_plan_chuong_nhe_bao_muc_chep_luong():
    parts = int(2e6 * 7200 / 8)            # 2 Mbps, nhẹ hơn 8M
    audio = int(GiB * (1 + 8 / 3))
    copy_need = HBR.disk_need_with_margin(audio + parts)
    rate, msg = HBR.final_video_plan(parts, 7200, GiB, copy_need - 1)
    assert rate is None and f"cần ~{copy_need / GiB:.2f} GB" in msg


def test_bien_dia_toi_thieu_4gb_va_25_phan_tram():
    assert HBR.disk_need_with_margin(GiB) == 5 * GiB
    assert HBR.disk_need_with_margin(40 * GiB) == 50 * GiB


def test_long_2h12_con_35gb_khong_chep_luong():
    """14/12: A Di Đà 2h12, chương 20 GB, mix.wav 2,28 GB, đĩa trống 35 GB -> chép luồng từng đầy đĩa; giờ phải nén 8M."""
    rate, msg = HBR.final_video_plan(20 * GiB, 7930, int(2.28 * GiB), 35 * GiB)
    assert (rate, msg) == ("8M", None)


def _remix_env(tmp_path, monkeypatch, silent=False, chapters=("ch00", "ch100", "ch20")):
    import hf_foley
    out = tmp_path / "out"
    cdir = out / "L_x_chapters"
    cdir.mkdir(parents=True)
    (out / "L_x.txt").write_text("a\n", encoding="utf-8")
    (out / "L_x.wav").write_bytes(b"wav")
    (out / "L_x.json").write_text(json.dumps({"duration_s": 3.0}), encoding="utf-8")
    for c in chapters:
        (cdir / f"{c}.mp4").write_bytes(b"c")
    if silent:
        (cdir / "silent.mp4").write_bytes(b"STALE")
    seen = {}
    monkeypatch.setattr(HBR, "pick_bgm", lambda row, wav: ("", 0))
    monkeypatch.setattr(HBR, "long_pool", lambda row: None)
    monkeypatch.setattr(HBR, "note_bgm", lambda row, mixed: [])
    monkeypatch.setattr(HB, "build_lines", lambda *a, **k: [])
    monkeypatch.setattr(HB, "apply_visuals", lambda *a, **k: None)
    monkeypatch.setattr(hf_foley, "mix_long", lambda *a, **k: None)

    def mux(video, _mixed, tmp, **k):
        seen.update(k, video=Path(video))
        Path(tmp).write_bytes(b"NEW")
    monkeypatch.setattr(HB, "mux_audio", mux)
    return out, cdir, seen


def test_remix_uu_tien_chuong_hon_silent_cu(tmp_path, monkeypatch, lock_dir):
    out, cdir, seen = _remix_env(tmp_path, monkeypatch, silent=True)
    ok, _ = HBR.remix_long({"id": "L_x", "series": "fs", "final_video_bitrate": "6M"}, out)
    assert ok and seen["video"].name == "concat.txt" and seen["video_concat"] is True and seen["video_bitrate"] == "6M"
    assert (cdir / "concat.txt").read_text(encoding="utf-8").splitlines() == [
        "file 'ch00.mp4'", "file 'ch20.mp4'", "file 'ch100.mp4'"]


def test_remix_khong_chuong_dung_silent(tmp_path, monkeypatch, lock_dir):
    out, cdir, seen = _remix_env(tmp_path, monkeypatch, silent=True, chapters=())
    ok, _ = HBR.remix_long({"id": "L_x", "series": "fs"}, out)
    assert ok and seen["video"].name == "silent.mp4" and seen.get("video_bitrate") is None


def test_remix_thieu_ca_hai_thi_bo_qua(tmp_path, monkeypatch, lock_dir):
    out, cdir, seen = _remix_env(tmp_path, monkeypatch, chapters=())
    ok, msg = HBR.remix_long({"id": "L_x", "series": "fs"}, out)
    assert ok and msg.startswith("bỏ qua") and not seen


@pytest.mark.parametrize("bad", ["8Mbps", "abc", "nan", "inf", "0", "-8M", 0, "8_000", "1e6M"])
def test_plan_bitrate_sai_bao_loi_khong_sap(bad):
    rate, msg = HBR.final_video_plan(GiB, 60, 1000, 100 * GiB, bad)
    assert rate is None and "không hợp lệ" in msg


def test_plan_bitrate_chu_thuong_viet_hoa():
    assert HBR.final_video_plan(GiB, 60, 1000, 100 * GiB, "8m") == ("8M", None)
    assert HBR.parse_bitrate(8000000) == ("8000000", 8e6)


def test_remix_bitrate_sai_dung_truoc_khi_tron(tmp_path, monkeypatch, lock_dir):
    out, cdir, seen = _remix_env(tmp_path, monkeypatch)
    ok, msg = HBR.remix_long({"id": "L_x", "series": "fs", "final_video_bitrate": 0}, out)
    assert not ok and "không hợp lệ" in msg and not seen


def test_remix_bitrate_chu_thuong(tmp_path, monkeypatch, lock_dir):
    out, cdir, seen = _remix_env(tmp_path, monkeypatch)
    ok, _ = HBR.remix_long({"id": "L_x", "series": "fs", "final_video_bitrate": "6m"}, out)
    assert ok and seen["video_bitrate"] == "6M"
