"""Khoá các luật an toàn của hf_cleanup: chỉ dọn video YouTube xác nhận đã xử lý + công khai/hẹn giờ,
đúng id (không kéo theo id có tiền tố trùng), giữ metadata nhỏ, không đụng kênh Hình Sự."""
import os
import time

import hf_cleanup as C


def _mk(p, data=b"x"):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


def _setup(tmp_path, monkeypatch, status):
    st = tmp_path / "output" / "cl_staging"
    out = st / "fs" / "out"
    for name in ("f01_a.mp4", "f01_a.wav", "f01_a.json", "f01_a.srt", "f01_ab.mp4", "f02_a.mp4", "f03_a.mp4"):
        _mk(out / name)
    (st / "fs" / "uploaded.json").write_text('{"f01_a": "V1", "f02_a": "V2", "f03_a": "V3"}', encoding="utf-8")
    _mk(st / "hyperframes_oct" / "out" / "o01_a.mp4")             # kênh Hình Sự
    (st / "hyperframes_oct" / "uploaded.json").write_text('{"o01_a": "V9"}', encoding="utf-8")
    monkeypatch.setattr(C, "STAGING", st)
    monkeypatch.setattr(C, "ROOT", tmp_path)
    monkeypatch.setattr(C, "LANES", {"fs": ["x"]})
    monkeypatch.setattr(C, "youtube_status", lambda ids, creds: status)
    return out


def test_only_processed_and_scheduled_are_cleaned(tmp_path, monkeypatch):
    out = _setup(tmp_path, monkeypatch, {
        "V1": {"processed": True, "live_or_scheduled": True, "privacy": "private"},
        "V2": {"processed": False, "live_or_scheduled": True, "privacy": "private"},
        "V3": {"processed": True, "live_or_scheduled": False, "privacy": "private"}})
    todo, notes = C.published_candidates()
    names = sorted(p.name for p, _ in todo)
    assert names == ["f01_a.mp4", "f01_a.wav"]          # f01_ab (tiền tố trùng) và json/srt không bị kéo theo
    assert any("f02_a" in n for n in notes) and any("f03_a" in n for n in notes)
    assert (out / "f01_a.json").exists()


def test_unknown_on_channel_is_kept(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, {})
    todo, notes = C.published_candidates()
    assert todo == [] and len(notes) == 3


def test_stale_respects_pattern_and_age(tmp_path):
    old = time.time() - 5 * 86400
    a = _mk(tmp_path / "L_bud_06_s12.jpg"); os.utime(a, (old, old))
    b = _mk(tmp_path / "logo.png"); os.utime(b, (old, old))           # không phải file render sinh ra
    c = _mk(tmp_path / "ch01_s3.jpg")                                  # mới
    assert C.stale(tmp_path, 2, C.HF_ASSET_RE) == [a]


def test_apply_trash_moves_and_keeps_structure(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "ROOT", tmp_path)
    monkeypatch.setattr(C.Path, "home", classmethod(lambda cls: tmp_path / "home"))
    monkeypatch.setattr(C.sys, "platform", "darwin")  # đường thùng rác Mac; Linux có test riêng
    monkeypatch.delenv("VIENEU_TRASH_DIR", raising=False)
    f = _mk(tmp_path / "output" / "x" / "a.mp4", b"12345")
    d = tmp_path / "output" / "x" / "a_chapters"; _mk(d / "ch00.mp4", b"123")
    freed = C.apply([(f, "t"), (d, "t")], delete=False)
    assert freed == 8 and not f.exists() and not d.exists()
    moved = list((tmp_path / "home" / ".Trash" / "vieneu_tu_don").rglob("a.mp4"))
    assert moved and moved[0].read_bytes() == b"12345"


def test_rerender_newer_than_upload_is_kept(tmp_path):
    """Bản render lại (sửa lỗi) chờ thay video cũ: mp4 mới hơn lúc video lên YouTube -> không dọn (sự cố F10/B10 04/10/2026)."""
    out = tmp_path / "out"
    mp4 = _mk(out / "L_fs_15.mp4")
    now = time.time()
    os.utime(mp4, (now, now))
    old = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 86400))
    new = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now + 60))
    assert C.rendered_after_upload(out, "L_fs_15", old) is True
    assert C.rendered_after_upload(out, "L_fs_15", new) is False
    assert C.rendered_after_upload(out, "L_fs_15", None) is False


def _long(tmp_path, monkeypatch, uploaded_at):
    st = tmp_path / "cl_staging"
    out = st / "long" / "out"
    _mk(out / "L_a.wav"), _mk(out / "L_a_chapters" / "ch00.mp4"), _mk(out / "L_a.mp4")
    (st / "long" / "uploaded.json").write_text('{"L_a": "V1"}', encoding="utf-8")
    monkeypatch.setattr(C, "STAGING", st)
    monkeypatch.setattr(C, "TIKTOK_PLAN", st / "khong_co.json")
    monkeypatch.setattr(C, "LANES", {"long": ["x"]})
    monkeypatch.setattr(C, "youtube_status", lambda ids, creds: {v: {"processed": True, "live_or_scheduled": True, "uploaded_at": uploaded_at} for v in ids})
    old = time.time() - 9 * 86400
    for f in out.rglob("*"):
        if f.is_file():
            os.utime(f, (old, old))
    return out


def _iso(days):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + days * 86400))


def test_long_dang_dung_lai_khong_bi_don(tmp_path, monkeypatch):
    """23/12: id còn trong sổ (video cũ) nhưng wav và chương mới đang dựng, mp4 chưa ghép: bản cũ chỉ nhìn mp4 nên dọn nhầm."""
    out = _long(tmp_path, monkeypatch, _iso(-5))
    assert {p.name for p, _ in C.published_candidates()[0]} == {"L_a.mp4", "L_a.wav", "L_a_chapters"}      # không dựng lại: dọn như cũ
    for moi in (out / "L_a.wav", out / "L_a_chapters" / "ch00.mp4"):
        os.utime(moi)
        todo, notes = C.published_candidates()
        assert todo == [] and "MỚI HƠN" in notes[0], moi.name
        os.utime(moi, (time.time() - 9 * 86400,) * 2)


def test_dau_dung_lai_giu_file_toi_khi_so_tro_video_moi(tmp_path, monkeypatch):
    """Video cũ công khai SAU khi dựng lại thì publishedAt mới hơn mọi file: chỉ dấu của hf_batch_render mới biết."""
    import hf_batch_render as R
    out = _long(tmp_path, monkeypatch, _iso(0))
    ledger = tmp_path / "cl_staging" / "long" / "uploaded.json"
    monkeypatch.setattr(R, "LONG_UPLOADED", ledger)
    R.mark_rebuild("L_a", out, None), R.mark_rebuild("L_khac", out, "chưa đăng bao giờ")
    assert not list(out.glob("*.dung_lai.json"))
    R.mark_rebuild("L_a", out, "thay giọng")
    todo, notes = C.published_candidates()
    assert todo == [] and "đang dựng lại" in notes[0]
    ledger.write_text('{"L_a": "V2"}', encoding="utf-8")                                                      # đã đăng bản mới
    assert len(C.published_candidates()[0]) == 3
    (out / "L_a.dung_lai.json").write_text("{hỏng", encoding="utf-8")
    assert C.published_candidates()[0] == []


def test_render_allow_published_co_ghi_dau(tmp_path, monkeypatch):
    import hf_batch_render as R
    ledger = tmp_path / "uploaded.json"
    ledger.write_text('{"L_a": "V1"}', encoding="utf-8")
    monkeypatch.setattr(R, "LONG_UPLOADED", ledger)
    out, dau = tmp_path / "out", tmp_path / "out" / "L_a.dung_lai.json"
    ok = {"allow_published": "chủ kênh duyệt"}
    assert R.remix_audio({"id": "L_a"}, out)[0] is False and not out.exists()                   # bị chặn: không ghi
    assert "bỏ qua" in R.remix_audio({"id": "L_a"}, out, **ok)[1] and "bỏ qua" in R.remix_audio({"id": "L_a", "chapters": True}, out, **ok)[1]
    assert not dau.exists()                                                                      # chưa render: không có gì để trộn
    row = {"id": "L_a", "series": "vsd", "lane": "x", "style": "s", "script": ["Tâm ở đâu thì đời ở đó nhé bạn."]}
    assert R.render_one({**row, "script": ["Xem https://x.y nhé."]}, out, "draft", **ok)[0] is False and not dau.exists()      # cổng chặn
    monkeypatch.setattr(R, "render_tts", lambda *a: (dau.is_file(), [])[1])
    assert "TTS hỏng" in R.render_one(row, out, "draft", **ok)[1] and dau.is_file()               # qua cổng, đang dựng dở: có dấu
    dau.unlink()
    monkeypatch.setattr(R, "render_tts", lambda txt, wav, *a: bool(wav.write_bytes(b"w")) or True)
    monkeypatch.setattr(R, "pick_bgm", lambda *a: ("", 0.0))
    ket = ["đã có"]
    monkeypatch.setattr(R, "render_chapters", lambda *a: (True, ket[0]))
    R.render_one({**row, "chapters": True}, out, "draft", **ok)
    assert not dau.exists()                                                                      # chương nào cũng khớp, không dựng gì
    ket[0] = "xong"
    R.render_one({**row, "chapters": True}, out, "draft", **ok)
    ket[0] = "đã có"
    R.render_one({**row, "chapters": True}, out, "draft", **ok)
    assert dau.is_file()                                                                         # chạy lại sau khi đã dựng: dấu còn nguyên
