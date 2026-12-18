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
               desc_xem_them=[{"title": f"T{i}", "video_id": f"abcdefghi{i:02d}"} for i in range(5)])
    d = upload_long.description(row)
    assert d.index("Dược Sư Lưu Ly là ai?") < d.index("Nam Mô") < d.index("Mục lục")
    assert d.count("https://www.youtube.com/watch?v=") == 3 and "🌸 Xem thêm" in d
    assert d.index("Viết 1 câu") < d.index("Nhạc: X")


def _p(i, key="k", series="bud", day="2026-12-01", slot="10:00", title=None):
    return {"id": i, "series": series, "series_key": key, "day": day, "slot": slot, "title": title or i.upper()}


def test_desc_series_key_from_ledger():
    plan = [_p("a"), _p("L_bud_x", day="2026-12-10"), _p("b", day="2026-12-02"), _p("c", key="z"),
            _p("d", day="2026-12-03"), _p("e", day="2026-12-04"), _p("f", day="2026-12-05"),
            _p("late", day="2026-12-20"), _p("fs1", series="fs"), _p("nolink")]
    ledger = {k: f"v{k:0<10}"[:11] for k in ["a", "L_bud_x", "b", "c", "d", "e", "f", "late", "fs1"]}
    got = upload_long.related_videos(_row(series_key="k", day="2026-12-10", slot="10:00"), ledger, plan)
    assert [x["title"] for x in got] == ["A", "B", "D"]   # tối đa 3; bỏ chính nó, series khác, key khác, hẹn sau, chưa đăng
    assert upload_long.related_videos(_row(day="2026-12-10", slot="10:00"), ledger, plan) == []
    assert upload_long.related_videos(_row(series_key="k"), ledger, plan) == []   # không biết giờ hẹn -> không đoán


def test_series_key_reads_plan_files_without_plan_rows(monkeypatch, tmp_path):
    import json
    (tmp_path / "plan_a.json").write_text(json.dumps([_p("a")]), encoding="utf-8")
    (tmp_path / "plan_b.json").write_text(json.dumps([_p("b", day="2026-12-02")]), encoding="utf-8")
    (tmp_path / "uploaded.json").write_text(json.dumps({"a": "aaaaaaaaaaa", "b": "bbbbbbbbbbb"}), encoding="utf-8")
    monkeypatch.setattr(upload_long, "HERE", tmp_path)
    monkeypatch.setattr(upload_long, "LEDGER", tmp_path / "uploaded.json")
    got = upload_long.related_videos(_row(series_key="k", day="2026-12-10", slot="10:00"))
    assert [x["video_id"] for x in got] == ["aaaaaaaaaaa", "bbbbbbbbbbb"]


def test_xem_them_id_validation(capsys):
    row = _row(desc_xem_them=[
        {"title": "ok", "video_id": "abcdefghijk"},
        {"title": "u1", "video_id": "https://youtu.be/ABCDEFGHIJ_?si=x"},
        {"title": "u2", "video_id": "https://www.youtube.com/watch?v=ABCDEFGHI-9&t=3"},
        {"title": "bad", "video_id": "short"}, {"title": "bad2", "video_id": "https://evil.com/watch?v=abcdefghijk"}])
    got = upload_long.related_videos(row)
    assert [x["video_id"] for x in got] == ["abcdefghijk", "ABCDEFGHIJ_", "ABCDEFGHI-9"]
    assert "CẢNH BÁO" in capsys.readouterr().err


def test_angle_brackets_stripped(monkeypatch):
    _patch(monkeypatch)
    d = upload_long.description(_row(desc_niem="Nam Mô <b>X</b>", desc_cta="Viết <3 nhé",
                                     desc_xem_them=[{"title": "A<script>", "video_id": "abcdefghijk"}]))
    assert "<" not in d and ">" not in d


def test_qa_final_target_from_plan(capsys):
    from tools.long import qa_final
    assert qa_final.target_for_row(None) == qa_final.loud_target() == -16.0
    assert qa_final.target_for_row({"id": "x"}) == -16.0
    assert qa_final.target_for_row({"loudness": {"lufs": -15.0, "tp": -2.0}}) == -15.0
    assert qa_final.target_for_row({"loudness": {"lufs": -3, "tp": -2.0}}) == -16.0
    rep = {"black": [], "silence": [], "lufs": -15.2, "duration": 100}
    assert qa_final.issues(rep, False, -15.0) == [] and qa_final.issues(rep, False, -18.0)


def test_desc_invalid_keys_ignored_and_fs_unchanged(monkeypatch):
    _patch(monkeypatch)
    d = upload_long.description(_row(desc_niem="  ", desc_xem_them=[{"title": "x"}, 3], desc_cta=5))
    assert d == upload_long.description(_row())
    fs = {**_row(desc_niem="N 🙏", desc_cta="C"), "series": "fs"}
    assert "🙏" not in upload_long.description(fs)
