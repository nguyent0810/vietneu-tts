"""Cổng clip tối trước render (tools/long/dark_clips.py, gọi trong media_plan.py check)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

import long_script_lint  # noqa: F401  (nạp bản repo trước khi đổi ROOT)
from tools.long import dark_clips as DC
from tools.long import media_plan as M

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="không có ffmpeg/ffprobe")


def make_clip(path: Path, color: str, pix_fmt: str = "yuv420p", codec: tuple = ()) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={color}:s=64x36:d=2:r=10",
                    *codec, "-pix_fmt", pix_fmt, str(path)], check=True)
    return path


@pytest.fixture
def repo(tmp_path, monkeypatch):
    data = tmp_path / "output/cl_staging/long"
    (data / "research/ai_media/fs_t").mkdir(parents=True)
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "DATA", data)
    monkeypatch.setattr(M, "GROK", tmp_path / "output/cl_staging/grokbot")
    monkeypatch.setattr(DC, "MEASURE", None)
    return tmp_path


def rel(root: Path, name: str) -> str:
    return f"output/cl_staging/long/research/ai_media/fs_t/{name}"


def row_with(media: dict, **extra) -> dict:
    return {"id": "L_fs_t", "series": "fs", "script": ["Một.", "Hai.", "Ba."], "media": media, **extra}


def write_plan(root: Path, row: dict) -> None:
    (root / "output/cl_staging/long/plan_L_fs_t.json").write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")


@needs_ffmpeg
def test_do_that_clip_toi_va_sang(tmp_path):
    dark = make_clip(tmp_path / "dark.mp4", "0x020202")
    bright = make_clip(tmp_path / "bright.mp4", "0x808080")
    assert DC.measure_luma(dark) < DC.DARK_YAVG
    assert DC.measure_luma(bright) > 100


@needs_ffmpeg
def test_check_chan_clip_toi_qua_media_plan(repo, capsys):
    make_clip(repo / rel(repo, "clip_01.mp4"), "black")
    make_clip(repo / rel(repo, "ai_002.mp4"), "0x808080")
    media = {"1": {"kind": "local", "path": rel(repo, "clip_01.mp4")},
             "2": {"kind": "local", "path": rel(repo, "ai_002.mp4")}}
    errs, notes = M.dark_clip_problems(row_with(media))
    assert len(errs) == 1 and errs[0].startswith("CLIP_TOI: câu 1 (clip_01.mp4)")
    assert any("đo 2 clip" in n for n in notes)
    assert (repo / "chunks_cache/dark_clips.json").is_file()


@needs_ffmpeg
def test_file_hong_khong_chan(repo):
    p = repo / rel(repo, "clip_01.mp4")
    p.write_bytes(b"not a video")
    errs, notes = M.dark_clip_problems(row_with({"1": {"kind": "local", "path": rel(repo, "clip_01.mp4")}}))
    assert errs == [] and any("không đo được" in n for n in notes)
    assert not (repo / "chunks_cache/dark_clips.json").exists()   # không đo được -> không ghi cache


def stub(values: dict, calls: list):
    def f(p: Path):
        calls.append(p.name)
        return values[p.name]
    return f


def local_media(repo, names):
    out = {}
    for i, n in enumerate(names, 1):
        f = repo / rel(repo, n)
        f.write_bytes(n.encode())
        out[str(i)] = {"kind": "local", "path": rel(repo, n)}
    return out


def test_dark_ok_co_ly_do_thi_mien(repo, monkeypatch):
    calls = []
    monkeypatch.setattr(DC, "MEASURE", stub({"a.mp4": 5.0, "b.mp4": 6.0, "c.mp4": 90.0}, calls))
    media = local_media(repo, ["a.mp4", "b.mp4", "c.mp4"])
    row = row_with(media, dark_ok=[{"line": 1, "why": "cảnh đêm trăng cố ý"}, {"id": "b.mp4", "why": "thẻ tối"}])
    errs, _ = M.dark_clip_problems(row)
    assert errs == []


def test_dark_ok_thieu_ly_do_khong_mien(repo, monkeypatch):
    monkeypatch.setattr(DC, "MEASURE", stub({"a.mp4": 5.0}, []))
    row = row_with(local_media(repo, ["a.mp4"]), dark_ok=[1, {"line": 1}])
    errs, _ = M.dark_clip_problems(row)
    assert any("CLIP_TOI: câu 1" in e for e in errs)
    assert sum("dark_ok" in e for e in errs) == 3   # 2 khai báo hỏng + gợi ý trong CLIP_TOI


def test_tap_dem_dung_nguong_thap(repo, monkeypatch):
    monkeypatch.setattr(DC, "MEASURE", stub({"a.mp4": 18.5, "b.mp4": 16.0}, []))
    media = local_media(repo, ["a.mp4", "b.mp4"])
    errs, _ = M.dark_clip_problems(row_with(media))
    assert len(errs) == 2
    errs, notes = M.dark_clip_problems(row_with(media, kind="night"))
    assert len(errs) == 1 and "câu 2" in errs[0] and f"< {DC.DARK_YAVG_NIGHT:g}" in errs[0]
    assert any("tập đêm" in n for n in notes)
    assert DC.is_night({"title": "Đêm nghe lời Phật dạy 90 phút"})
    assert not DC.is_night({"title": "Chuyện Patacara"})


def test_cache_dung_lai_khi_chay_lai(repo, monkeypatch):
    calls = []
    monkeypatch.setattr(DC, "MEASURE", stub({"a.mp4": 50.0, "b.mp4": 4.0}, calls))
    row = row_with(local_media(repo, ["a.mp4", "b.mp4"]))
    first = M.dark_clip_problems(row)
    assert sorted(calls) == ["a.mp4", "b.mp4"]
    calls.clear()
    assert M.dark_clip_problems(row) == first and calls == []
    f = repo / rel(repo, "a.mp4")   # file đổi (kích thước/mtime) -> đo lại đúng file đó
    f.write_bytes(b"changed content")
    M.dark_clip_problems(row)
    assert calls == ["a.mp4"]


def test_clip_chua_tai_chi_ghi_chu(repo, monkeypatch):
    monkeypatch.setattr(DC, "MEASURE", stub({}, []))
    media = {"1": {"kind": "video", "provider": "pexels", "query": "misty forest"},
             "2": {"kind": "pdvideo", "ref": "commons:File:X.webm", "start": 0, "dur": 6},
             "3": {"kind": "image", "provider": "pexels", "query": "lotus"}}
    errs, notes = M.dark_clip_problems(row_with(media))
    assert errs == [] and any("2 clip chưa tải" in n for n in notes)


def test_pexels_da_dong_bang_va_cuts_duoc_do(repo, monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(DC, "MEASURE", stub({"px.mp4": 9.0, "cut.mp4": 80.0}, calls))
    px = tmp_path / "px.mp4"; px.write_bytes(b"1")
    cut = repo / rel(repo, "cut.mp4"); cut.write_bytes(b"2")
    media = {"1": {"kind": "video", "provider": "pexels", "query": "q", "stock_path": str(px),
                   "stock_source": {"id": 123}, "cuts": [{"kind": "local", "path": rel(repo, "cut.mp4")}]}}
    errs, _ = M.dark_clip_problems(row_with(media))
    assert sorted(calls) == ["cut.mp4", "px.mp4"]
    assert len(errs) == 1 and "câu 1 (123)" in errs[0]


def test_cmd_check_tra_1_khi_clip_toi(repo, monkeypatch):
    monkeypatch.setattr(DC, "MEASURE", stub({"a.mp4": 3.0}, []))
    monkeypatch.setattr(M, "problems", lambda pid, row: [])
    monkeypatch.setattr(M, "opening_repeat_problems", lambda pid, row: [])
    monkeypatch.setattr(M, "load_shotlist", lambda pid: None)
    monkeypatch.setattr(M, "_shotlist", lambda pid, row: {})
    write_plan(repo, row_with(local_media(repo, ["a.mp4"])))
    assert M.cmd_check("L_fs_t", write=False) == 1
    write_plan(repo, row_with(local_media(repo, ["a.mp4"]), dark_ok=[{"line": 1, "why": "cố ý"}]))
    assert M.cmd_check("L_fs_t", write=False) == 0


def test_hf_batch_render_canh_bao_pexels_toi(monkeypatch, tmp_path):
    import hf_batch_render as R
    monkeypatch.setattr(R, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(DC, "MEASURE", lambda p: 4.0)
    px = tmp_path / "px.mp4"; px.write_bytes(b"1")
    row = row_with({"1": {"kind": "video", "provider": "pexels", "query": "q", "stock_path": str(px)},
                    "2": {"kind": "local", "path": "x.png"}})
    w = R.stock_dark_warnings(row)
    assert len(w) == 1 and w[0].startswith("CLIP_TOI: câu 1")
    assert R.stock_dark_warnings(row_with({"1": {"kind": "local", "path": "x.png"}})) == []


@needs_ffmpeg
def test_clip_10bit_do_theo_thang_8bit(tmp_path):
    """signalstats đo theo bit-depth gốc (đen 10-bit = 64): phải ép về yuv420p trước khi đo."""
    try:
        clip = make_clip(tmp_path / "dark10.mov", "black", "yuv422p10le", ("-c:v", "prores_ks"))
    except subprocess.CalledProcessError:
        pytest.skip("ffmpeg không có prores_ks")
    assert DC.measure_luma(clip) < DC.DARK_YAVG_NIGHT


@pytest.mark.parametrize("bad", [True, 3, "1", {"line": 1, "why": "x"}])
def test_dark_ok_sai_kieu_thi_chan_khong_tat_cong(repo, monkeypatch, bad):
    monkeypatch.setattr(DC, "MEASURE", stub({"a.mp4": 5.0}, []))
    errs, _ = M.dark_clip_problems(row_with(local_media(repo, ["a.mp4"]), dark_ok=bad))
    assert any(e.startswith("dark_ok phải là danh sách") for e in errs)
    assert any(e.startswith("CLIP_TOI: câu 1") for e in errs)


def test_so_unicode_khong_lam_sap_cong(repo, monkeypatch):
    monkeypatch.setattr(DC, "MEASURE", stub({"a.mp4": 5.0}, []))
    media = local_media(repo, ["a.mp4"])
    media["²"] = {"kind": "local", "path": rel(repo, "a.mp4")}
    errs, _ = M.dark_clip_problems(row_with(media, dark_ok=[{"line": "²", "why": "x"}]))
    assert any("thiếu `line` hoặc `id`" in e for e in errs)
    assert sum(e.startswith("CLIP_TOI: câu") for e in errs) == 1


def test_loi_bat_ngo_thi_chan(repo, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("hỏng")
    monkeypatch.setattr(DC, "check", boom)
    errs, notes = M.dark_clip_problems(row_with({}))
    assert errs and errs[0].startswith("CLIP_TOI_LOI") and notes == []


def test_tieu_de_nfd_van_la_tap_dem():
    import unicodedata
    title = unicodedata.normalize("NFD", "Đêm nghe lời Phật dạy")
    assert "đêm nghe" not in title.lower()   # NFD thật sự khác NFC
    assert DC.is_night({"title": title})
    assert DC.threshold({"title": title}) == DC.DARK_YAVG_NIGHT
