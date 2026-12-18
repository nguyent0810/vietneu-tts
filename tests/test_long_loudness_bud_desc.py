"""Khoá plan Long: loudness tuỳ chọn (hyperframes_bridge) + 3 khoá mô tả BUD (upload_long)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "publish"))
sys.path.insert(0, str(ROOT))

import hyperframes_bridge as HB  # noqa: E402
import upload_long  # noqa: E402
import hf_batch_render  # noqa: E402


def test_loudness_default():
    assert HB.long_loudness(None) == (-16.0, -1.0)


def test_loudness_valid():
    assert HB.long_loudness({"lufs": -15.0, "tp": -2.0}) == (-15.0, -2.0)


def test_loudness_invalid_warns_and_defaults(capsys):
    for bad in ({"lufs": -5, "tp": -1}, {"lufs": -15, "tp": 0}, {"lufs": -15}, "x", {"lufs": "a", "tp": -1}):
        assert HB.long_loudness(bad) == (-16.0, -1.0)
    assert "Loudness warning" in capsys.readouterr().err


def test_loudness_key_reaches_render_opts():
    assert hf_batch_render.base_render_opts({"loudness": {"lufs": -15, "tp": -2}})["loudness"] == {"lufs": -15, "tp": -2}
    assert "loudness" not in hf_batch_render.base_render_opts({})


def test_mux_passes_true_peak(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(HB, "normalize_loudness", lambda s, d, t, *, true_peak: seen.update(t=t, tp=true_peak) or (t, 0.0))

    class R:
        returncode = 0
        stderr = ""
    monkeypatch.setattr(HB.subprocess, "run", lambda *a, **k: R())
    out = tmp_path / "o.mp4"
    out.write_bytes(b"x")
    HB.mux_audio(tmp_path / "v.mp4", tmp_path / "n.wav", out, loudness=-15.0, true_peak=-2.0)
    assert seen == {"t": -15.0, "tp": -2.0}


# ---- mô tả BUD ----
def _row(**kw):
    return {"id": "L_bud_x", "series": "bud", "title": "Dược Sư Lưu Ly", "script": ["**Mở đầu**", "Một.", "Hai."],
            "seo": {"hook": ["Dược Sư Lưu Ly là ai?"]}, **kw}


def _patch(monkeypatch):
    monkeypatch.setattr(upload_long, "chapters", lambda r: ["0:00 A", "1:00 B", "2:00 C"])
    monkeypatch.setattr(upload_long, "credits", lambda *a, **k: "")
    monkeypatch.setattr(upload_long, "music_line", lambda r: "Nhạc: X")


def test_desc_default_unchanged(monkeypatch):
    _patch(monkeypatch)
    d = upload_long.description(_row())
    assert "Xem thêm" not in d and "🙏" not in d
    assert d.startswith("Dược Sư Lưu Ly là ai?")


def test_desc_keys_valid(monkeypatch):
    _patch(monkeypatch)
    row = _row(desc_niem="Nam Mô Dược Sư Lưu Ly Quang Như Lai 🙏", desc_cta="Bạn vừa nghe điều gì chạm nhất? Viết 1 câu bên dưới.",
               desc_xem_them=[{"title": f"T{i}", "video_id": f"id{i}"} for i in range(5)])
    d = upload_long.description(row)
    assert d.index("Dược Sư Lưu Ly là ai?") < d.index("Nam Mô") < d.index("Mục lục")
    assert d.count("https://www.youtube.com/watch?v=") == 3 and "🌸 Xem thêm" in d
    assert d.index("Viết 1 câu") < d.index("Nhạc: X")


def test_desc_series_key_from_ledger(monkeypatch):
    plan = [{"id": "a", "series_key": "k", "title": "A"}, {"id": "L_bud_x", "series_key": "k", "title": "Self"},
            {"id": "b", "series_key": "k", "title": "B"}, {"id": "c", "series_key": "z", "title": "C"},
            {"id": "d", "series_key": "k", "title": "D"}]
    ledger = {"a": "va", "L_bud_x": "vx", "b": "vb", "c": "vc"}
    assert upload_long.related_videos(_row(series_key="k"), ledger, plan) == [
        {"title": "A", "video_id": "va"}, {"title": "B", "video_id": "vb"}]
    assert upload_long.related_videos(_row(), ledger, plan) == []


def test_desc_invalid_keys_ignored_and_fs_unchanged(monkeypatch):
    _patch(monkeypatch)
    d = upload_long.description(_row(desc_niem="  ", desc_xem_them=[{"title": "x"}, 3], desc_cta=5))
    assert d == upload_long.description(_row())
    fs = {**_row(desc_niem="N 🙏", desc_cta="C"), "series": "fs"}
    assert "🙏" not in upload_long.description(fs)
