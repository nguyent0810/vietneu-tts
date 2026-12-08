"""Hồi quy đợt soát cổng + giọng 29/11/2026 (mục 11-17, 19-22). Không ffmpeg, không node, không mạng.

Luật tương thích: artifact kiểu CŨ (dấu một dòng, manifest không có `inputs`, chương chưa có voice.stamp.json, tờ soát
không có sổ, chNN.json chưa có trong lines_src.json) chỉ bị CẢNH BÁO; chỉ chặn khi trường mới có mặt mà lệch.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT / "motion" / "stier"),
                str(ROOT / "scripts"), str(ROOT)]
import build_long as BL  # noqa: E402
import clip_sheet as CS  # noqa: E402
import describe as DS  # noqa: E402
import img_sheet as IS  # noqa: E402
import long_output as LO  # noqa: E402
import publish_long as PL  # noqa: E402
import scenekit  # noqa: E402
import script_lines as SL  # noqa: E402
import sheet_stamp as SS  # noqa: E402
from scripts import prose_to_script as P2S  # noqa: E402


@pytest.fixture(autouse=True)
def _no_ffmpeg_luma(monkeypatch):
    """Cổng clip tối đo bằng ffmpeg; test không cần ffmpeg (CI không có)."""
    monkeypatch.setattr(CS, "clip_luma", lambda p: 100.0)


def _json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------- 17: lời sửa sau TTS ----------------
LINES = ["Chương một.", {"t": "Tôi vô tội.", "q": 1}, "Ông ta ra đi."]


def _voiced(tmp_path, lines=LINES, stamp=True):
    od = tmp_path / "out"
    (od / "ch01").mkdir(parents=True)
    (od / "ch01" / "voice.wav").write_bytes(b"RIFFvoice-v1")
    _json(od / "ch01" / "timing.json", {"duration": 3.0, "segments": [
        {"index": i, "text": BL.line_text(x), "start": i, "end": i + 1} for i, x in enumerate(lines)]})
    if stamp:
        BL.write_voice_stamp(od, "ch01", lines)
    return od


def test_voice_fingerprint_covers_text_pause_and_quote_flag():
    base = BL.lines_fingerprint(LINES)
    assert base == BL.lines_fingerprint(list(LINES))
    assert base != BL.lines_fingerprint(["Chương một.", {"t": "Tôi có tội.", "q": 1}, "Ông ta ra đi."])
    assert base != BL.lines_fingerprint(["Chương một.", {"t": "Tôi vô tội.", "q": 1}, {"t": "Ông ta ra đi.", "p": 1.0}])
    assert base != BL.lines_fingerprint(["Chương một.", "Tôi vô tội.", "Ông ta ra đi."])


def test_voice_stamp_matches_then_blocks_edited_lines(tmp_path):
    od = _voiced(tmp_path)
    assert BL.voice_problems("t", [("ch01", {"lines": LINES})], od) == ([], [])
    edited = ["Chương một.", {"t": "Tôi vô tội.", "q": 1}, {"t": "Ông ta ra đi.", "p": 1.0}]      # nghỉ 1.0 thêm tay sau TTS
    bad, _ = BL.voice_problems("t", [("ch01", {"lines": edited})], od)
    assert len(bad) == 1 and "tts ch01" in bad[0]
    with pytest.raises(SystemExit, match="giọng cũ"):
        BL._refuse_stale_voice("t", [("ch01", {"lines": edited})], od)
    assert BL.voice_problems("t", [("ch01", {"lines": edited})], od, only=["ch02"]) == ([], [])


def test_voice_stamp_blocks_torn_voice_or_timing(tmp_path):
    od = _voiced(tmp_path)
    (od / "ch01" / "voice.wav").write_bytes(b"RIFFvoice-v2")      # chết giữa do_tts: voice mới, timing + dấu cũ
    bad, _ = BL.voice_problems("t", [("ch01", {"lines": LINES})], od)
    assert bad and "voice.wav" in bad[0]
    od2 = _voiced(tmp_path / "b")
    _json(od2 / "ch01" / "timing.json", {"duration": 9.0, "segments": []})
    bad, _ = BL.voice_problems("t", [("ch01", {"lines": LINES})], od2)
    assert bad and "timing.json" in bad[0]


def test_voice_without_stamp_is_grandfathered_with_warning(tmp_path, capsys):
    od = _voiced(tmp_path, stamp=False)
    bad, warn = BL.voice_problems("t", [("ch01", {"lines": LINES})], od)
    assert bad == [] and len(warn) == 1 and "chưa có dấu giọng" in warn[0]
    changed = ["Chương một.", "Câu đã sửa.", "Ông ta ra đi."]
    bad, warn = BL.voice_problems("t", [("ch01", {"lines": changed})], od)
    assert bad == [] and any("câu 1" in w for w in warn)
    BL._refuse_stale_voice("t", [("ch01", {"lines": changed})], od)      # cảnh báo, không chặn
    assert "WARNING" in capsys.readouterr().out


def test_do_tts_writes_stamp_beside_unchanged_timing_format(tmp_path, monkeypatch):
    od = tmp_path / "out"
    chs = [("ch01", {"lines": LINES})]
    monkeypatch.setattr(BL, "load", lambda topic: ({"channel": "CL"}, chs, od))
    monkeypatch.setattr(BL, "is_legacy_topic", lambda topic: True)

    def fake_speak(lines, out, name):
        (out / name).mkdir(parents=True, exist_ok=True)
        (out / name / "voice.wav").write_bytes(b"RIFFfake")
        return {"duration": 2.5, "segments": [{"index": 0, "text": "Chương một.", "start": 0.0, "end": 1.0}]}

    monkeypatch.setattr(BL, "speak", fake_speak)
    BL.do_tts("t")
    timing = json.loads((od / "ch01" / "timing.json").read_text(encoding="utf-8"))
    assert set(timing) == {"duration", "segments"}      # timing.json không thêm khoá: render_key của chương cũ không đổi
    stamp = json.loads((od / "ch01" / BL.VOICE_STAMP).read_text(encoding="utf-8"))
    assert stamp["lines_sha"] == BL.lines_fingerprint(LINES, od)
    assert stamp["voice_sha256"] == LO.sha256(od / "ch01" / "voice.wav")
    assert BL.voice_problems("t", chs, od) == ([], [])


def test_html_render_final_call_the_voice_gate():
    src = (ROOT / "motion" / "long" / "build_long.py").read_text(encoding="utf-8")
    for fn in ("def do_html(", "def do_render(", "def _do_final_locked("):
        body = src[src.index(fn):]
        end = body.find("\ndef ", 10)
        body = body[:end if end > 0 else len(body)]
        assert "_refuse_stale_voice(" in body, fn


# ---------------- 13 + 14: dấu tờ soát phủ byte của asset, --ok phải khớp tờ đã dựng ----------------
def _img_topic(tmp_path):
    data, out = tmp_path / "data", tmp_path / "out"
    _json(data / "spec.json", {"imgs": {"hero": "File:Hero.jpg"}})
    _json(data / "ch00.json", {"scenes": [{"type": "photo", "img": "hero", "focus": [0.5, 0.2]},
                                           {"type": "broll", "vid": 9001, "ms": 2}]})
    (out / "img").mkdir(parents=True)
    (out / "img" / "hero.jpg").write_bytes(b"image-v1")
    (out / "broll").mkdir()
    (out / "broll" / "9001.mp4").write_bytes(b"clip-v1")
    (out / "qa_imgs.jpg").write_bytes(b"sheet-img")
    (out / "qa_clips.jpg").write_bytes(b"sheet-clip")
    return data, out


def _record(mod, data, out, uses_fn, sheet):
    uses = uses_fn(data)
    SS.write_record(mod.record_path(out), mod.uses_hash(uses), mod.assets_hash(data, out, uses), [out / sheet])


def test_asset_hash_changes_when_file_is_replaced_under_same_name(tmp_path):
    data, out = _img_topic(tmp_path)
    img_uses, clip_uses = IS.image_uses(data), CS.clip_uses(data)
    img_before, clip_before = IS.assets_hash(data, out, img_uses), CS.assets_hash(data, out, clip_uses)
    used_before = IS.uses_hash(img_uses)
    (out / "img" / "hero.jpg").write_bytes(b"image-v2")
    (out / "broll" / "9001.mp4").write_bytes(b"clip-v2")
    assert IS.assets_hash(data, out, img_uses) != img_before
    assert CS.assets_hash(data, out, clip_uses) != clip_before
    assert IS.uses_hash(img_uses) == used_before      # băm danh sách dùng giữ nguyên hợp đồng cũ
    (out / "broll" / "9001.mp4").unlink()
    assert CS.assets_hash(data, out, clip_uses) not in (clip_before,)


def test_sheet_gate_blocks_replaced_asset_only_for_new_stamps(tmp_path, monkeypatch, capsys):
    data, out = _img_topic(tmp_path)
    monkeypatch.setattr(BL, "paths", lambda topic: (data, out))
    _record(IS, data, out, IS.image_uses, "qa_imgs.jpg")
    _record(CS, data, out, CS.clip_uses, "qa_clips.jpg")
    IS.mark_ok("t", data, out)
    CS.mark_ok("t", data, out)
    assert len(IS.ok_path(out).read_text(encoding="utf-8").split()) == 3      # dòng 1 băm dùng, dòng 2 "assets <sha>"
    BL._refuse_unreviewed_sheets("t")
    assert "WARNING" not in capsys.readouterr().out
    (out / "img" / "hero.jpg").write_bytes(b"image-v2")      # GrokBot/Muse giao lại ảnh dưới cùng key
    with pytest.raises(SystemExit, match="ảnh: dấu đã cũ \\(file đã bị thay"):
        BL._refuse_unreviewed_sheets("t")
    (out / "img" / "hero.jpg").write_bytes(b"image-v1")
    (out / "broll" / "9001.mp4").write_bytes(b"clip-v2")
    with pytest.raises(SystemExit, match="clip: dấu đã cũ \\(file đã bị thay"):
        BL._refuse_unreviewed_sheets("t")


def test_sheet_gate_grandfathers_old_one_line_stamps(tmp_path, monkeypatch, capsys):
    data, out = _img_topic(tmp_path)
    monkeypatch.setattr(BL, "paths", lambda topic: (data, out))
    IS.ok_path(out).write_text(IS.uses_hash(IS.image_uses(data)) + "\n", encoding="utf-8")      # dấu kiểu cũ
    CS.ok_path(out).write_text(CS.uses_hash(CS.clip_uses(data)) + "\n", encoding="utf-8")
    (out / "img" / "hero.jpg").write_bytes(b"image-v2")      # dấu cũ không phủ byte: vẫn qua
    BL._refuse_unreviewed_sheets("t")
    text = capsys.readouterr().out
    assert text.count("WARNING") == 2 and "dấu QA kiểu cũ" in text
    _json(data / "ch00.json", {"scenes": [{"type": "photo", "img": "hero", "focus": [0.9, 0.2]}]})
    with pytest.raises(SystemExit, match="cảnh đã đổi sau khi soát"):      # luật cũ vẫn chặn như trước
        BL._refuse_unreviewed_sheets("t")


@pytest.mark.parametrize("mod, uses_fn, sheet", [(IS, IS.image_uses, "qa_imgs.jpg"), (CS, CS.clip_uses, "qa_clips.jpg")])
def test_ok_refuses_sheet_not_generated_from_current_scenes(tmp_path, capsys, mod, uses_fn, sheet):
    data, out = _img_topic(tmp_path)
    _record(mod, data, out, uses_fn, sheet)
    _json(data / "ch00.json", {"scenes": [{"type": "photo", "img": "hero", "focus": [0.9, 0.1]},
                                           {"type": "broll", "vid": 9001, "ms": 7}]})      # cảnh đổi, không dựng lại tờ
    with pytest.raises(SystemExit, match="cảnh đã đổi sau khi dựng tờ soát"):
        mod.mark_ok("t", data, out)
    assert not mod.ok_path(out).exists()
    _record(mod, data, out, uses_fn, sheet)
    (out / "img" / "hero.jpg").write_bytes(b"image-v2")
    (out / "broll" / "9001.mp4").write_bytes(b"clip-v2")
    with pytest.raises(SystemExit, match="đã bị thay sau khi dựng tờ soát"):
        mod.mark_ok("t", data, out)
    _record(mod, data, out, uses_fn, sheet)
    (out / sheet).write_bytes(b"another sheet")
    with pytest.raises(SystemExit, match="không phải tờ của lượt dựng"):
        mod.mark_ok("t", data, out)
    _record(mod, data, out, uses_fn, sheet)
    mod.mark_ok("t", data, out)
    assert SS.parse_stamp(mod.ok_path(out).read_text(encoding="utf-8"))[1] is not None


@pytest.mark.parametrize("mod", [IS, CS])
def test_ok_with_old_sheet_without_record_warns_and_stamps(tmp_path, capsys, mod):
    data, out = _img_topic(tmp_path)
    mod.mark_ok("t", data, out)      # tờ dựng bằng bản cũ: không có sổ tờ
    assert "WARNING" in capsys.readouterr().out
    used, assets = SS.parse_stamp(mod.ok_path(out).read_text(encoding="utf-8"))
    assert used and assets


def test_parse_stamp_reads_both_formats():
    assert SS.parse_stamp("") == ("", None)
    assert SS.parse_stamp("abc\n") == ("abc", None)
    assert SS.parse_stamp(SS.stamp_text("abc", "def")) == ("abc", "def")


# ---------------- 11: final.mp4 so với chNN.json lúc đăng ----------------
def _final(tmp_path, with_inputs=True):
    sd, od = tmp_path / "data" / "long" / "t", tmp_path / "output" / "long" / "t"
    _json(sd / "ch01.json", {"lines": ["Một câu."], "scenes": []})
    (od / "ch01").mkdir(parents=True)
    (od / "ch01" / "voice.wav").write_bytes(b"voice")
    _json(od / "ch01" / "timing.json", {"duration": 1.0, "segments": []})
    (od / "ch01" / "silent.key").write_text("k1")
    (od / "final.mp4").write_bytes(b"final")
    (od / "captions.vi.srt").write_text("1\n", encoding="utf-8")
    run = LO.begin_run(od)
    if with_inputs:
        LO.finish_ok(od, run, {"ch01": "k1"}, inputs=LO.chapter_inputs(sd, od, ["ch01"]))
    else:
        LO.finish_ok(od, run, {"ch01": "k1"})
    return sd, od


def test_final_inputs_block_chapter_edited_after_final(tmp_path):
    sd, od = _final(tmp_path)
    assert LO.final_problems(od, full=True) == []
    assert LO.input_problems(od, sd) == ([], [])
    _json(sd / "ch01.json", {"lines": ["Một câu đã sửa cho qua factcheck."], "scenes": []})
    bad, warn = LO.input_problems(od, sd)
    assert warn == [] and len(bad) == 1 and "ch01.json" in bad[0] and "render" in bad[0]
    assert LO.final_problems(od, full=True) == []      # cổng cũ không thấy: đúng lỗ hổng mục 11


def test_final_manifest_without_inputs_is_grandfathered(tmp_path):
    sd, od = _final(tmp_path, with_inputs=False)
    assert "inputs" not in json.loads((od / LO.MANIFEST).read_text(encoding="utf-8"))
    _json(sd / "ch01.json", {"lines": ["Đã sửa."], "scenes": []})
    bad, warn = LO.input_problems(od, sd)
    assert bad == [] and len(warn) == 1 and "kiểu cũ" in warn[0]
    (od / LO.MANIFEST).unlink()      # final dựng trước GH-170
    bad, warn = LO.input_problems(od, sd)
    assert bad == [] and len(warn) == 1


def test_qa_mark_refuses_chapter_edited_after_final(tmp_path):
    import qa_mark
    sd, od = _final(tmp_path)
    qa_mark.mark(["t"], root=tmp_path)
    (od / "qa_ok").unlink()
    (od / "ch01" / "voice.wav").write_bytes(b"voice reread")
    with pytest.raises(SystemExit, match="voice.wav"):
        qa_mark.mark(["t"], root=tmp_path)
    assert not (od / "qa_ok").exists()


def test_publish_checks_inputs_before_upload():
    src = (ROOT / "motion" / "long" / "publish_long.py").read_text(encoding="utf-8")
    assert src.index("long_output.input_problems(od, sd)") < src.index("chan.upload(u)")
    assert src.index("describe.stale_problems(topic, sd, od)") < src.index("chan.upload(u)")
    assert src.index("thumb_problems(od, thumb, topic)") < src.index("chan.upload(u)")
    assert src.index("long_output.input_problems(od, sd)") < src.index('channels.upload_mode(ch) == "manual"')


# ---------------- 19 + 21: script_lines không đè chỉnh tay; dấu {pd} tới được scenekit ----------------
MD = "## CH00 · Mở\nSúng nổ.\nÔng ta ngã xuống. {pd}\n\n## CH01 · Hai\nChương một.\nHết chuyện.\n"


def test_script_lines_refuses_to_overwrite_hand_edits(tmp_path):
    SL.write_chapters(tmp_path, SL.parse(MD), say=lambda *a: None)
    side = json.loads((tmp_path / SL.LINES_SRC).read_text(encoding="utf-8"))["chapters"]
    assert side["ch00"]["marks"] == [{"i": 1, "raw": "pd"}]
    ch = json.loads((tmp_path / "ch00.json").read_text(encoding="utf-8"))
    assert "marks" not in ch and "lines_src_sha" not in ch      # chNN.json không thêm khoá: render_key không đổi
    ch["lines"][0] = {"t": "Súng nổ.", "p": 1.0}      # người duyệt chỉnh nghỉ tay
    ch["scenes"] = [{"type": "photo", "at": 1}]
    _json(tmp_path / "ch00.json", ch)
    before = (tmp_path / "ch00.json").read_bytes(), (tmp_path / "ch01.json").read_bytes()
    edited = SL.parse(MD.replace("Hết chuyện.", "Hết chuyện rồi."))
    with pytest.raises(SystemExit, match="SỬA TAY") as stop:
        SL.write_chapters(tmp_path, edited, say=lambda *a: None)
    assert "câu 0" in str(stop.value) and '"p": 1.0' in str(stop.value)
    assert before == ((tmp_path / "ch00.json").read_bytes(), (tmp_path / "ch01.json").read_bytes())   # chưa ghi chương nào
    SL.write_chapters(tmp_path, edited, overwrite_edits=True, say=lambda *a: None)
    after = json.loads((tmp_path / "ch00.json").read_text(encoding="utf-8"))
    assert after["lines"][0] == "Súng nổ." and after["scenes"] == [{"type": "photo", "at": 1}]
    assert json.loads((tmp_path / "ch01.json").read_text(encoding="utf-8"))["lines"][-1] == "Hết chuyện rồi."


def test_script_lines_legacy_chapter_without_ledger_warns_with_diff(tmp_path):
    _json(tmp_path / "ch00.json", {"title": "Mở", "lines": ["Súng nổ.", {"t": "Ông ta ngã xuống.", "p": 1.0}], "scenes": []})
    said = []
    SL.write_chapters(tmp_path, SL.parse(MD), say=said.append)      # không có lines_src.json: không chặn
    assert any("WARNING ch00" in x for x in said) and any("câu 1" in x and '"p": 1.0' in x for x in said)
    assert json.loads((tmp_path / "ch00.json").read_text(encoding="utf-8"))["lines"][1] == "Ông ta ngã xuống."


def test_script_lines_rerun_without_change_leaves_files_untouched(tmp_path):
    SL.write_chapters(tmp_path, SL.parse(MD), say=lambda *a: None)
    stamp = (tmp_path / "ch00.json").stat().st_mtime_ns, (tmp_path / "ch00.json").read_bytes()
    SL.write_chapters(tmp_path, SL.parse(MD), say=lambda *a: None)
    assert stamp == ((tmp_path / "ch00.json").stat().st_mtime_ns, (tmp_path / "ch00.json").read_bytes())


def test_pd_marks_reach_scenekit_write(tmp_path):
    SL.write_chapters(tmp_path, SL.parse(MD), say=lambda *a: None)
    _json(tmp_path / "spec.json", {"chapters": ["ch00"]})
    scenes = [scenekit.sc("photo", 0, img="a"), scenekit.sc("photo", 1, img="b")]
    scenekit.write(tmp_path / "gen_scenes.py", {"ch00": {"scenes": scenes}}, {"a": "File:A.jpg", "b": "File:B.jpg"}, {})
    out = json.loads((tmp_path / "ch00.json").read_text(encoding="utf-8"))["scenes"]
    assert "illus" not in out[0] and out[1]["illus"] == scenekit.PD


# ---------------- 20: lời trích nhiều câu ----------------
def test_multi_sentence_quote_keeps_quote_voice_and_label():
    source = "## CH00 · Mở\nÔng đứng dậy.\n\n» Tôi vô tội! Nước Pháp muôn năm! Quân đội muôn năm! [TRÍCH DỊCH]\n\nRồi im lặng.\n"
    result = P2S.convert(source)
    assert result.count("»") == 3 and result.count("[TRÍCH DỊCH]") == 3
    lines = P2S.parse_chapters(result)[0]["lines"]
    assert lines[0] == "Ông đứng dậy." and lines[-1] == "Rồi im lặng."
    assert lines[1:4] == [{"t": t, "q": 1, "tr": 1} for t in ("Tôi vô tội!", "Nước Pháp muôn năm!", "Quân đội muôn năm!")]
    assert SL.quote_problems(P2S.parse_chapters(result)) == ([], [])


def test_quote_after_speaker_and_pause_mark():
    result = P2S.convert("## CH00 · Mở\nÔng nói: » Tôi vô tội. Tôi không làm gì cả. ‖\n")
    lines = P2S.parse_chapters(result)[0]["lines"]
    assert lines == ["Ông nói:", {"t": "Tôi vô tội.", "q": 1}, {"t": "Tôi không làm gì cả.", "q": 1, "p": 1.0}]


def test_single_sentence_quote_is_unchanged():
    source = "## CH00 · Mở\n» Lời nói thật. [TRÍCH DỊCH]\n"
    assert "» Lời nói thật. [TRÍCH DỊCH]\n" in P2S.convert(source)


def test_two_quote_marks_and_empty_chapter_are_reported():
    chs = SL.parse("## CH00 · Mở\nHắn cười » một » hai.\nCâu thường.\n## CH01 · Rỗng\n")      # trước đây: IndexError
    bad, _ = SL.quote_problems(chs)
    assert any(x.startswith("QUOTE_MARK [ch00] câu 0") for x in bad)
    assert any(x.startswith("EMPTY_CHAPTER [ch01]") for x in bad)
    assert SL.gate([{"name": "ch00", "lines": ["Câu thường.", "Câu khác hẳn."]}]) == []      # gate() của TTS không đổi luật


def test_label_on_non_quote_line_is_kept_and_warned():
    chs = SL.parse("## CH00 · Mở\nQuân đội muôn năm! [TRÍCH DỊCH]\n")
    assert chs[0]["lines"] == [{"t": "Quân đội muôn năm!", "tr": 1}]
    assert SL.quote_problems(chs)[1][0].startswith("QUOTE_LABEL [ch00] câu 0")


# ---------------- 22: prose_to_script chạy cổng trước khi ghi, không đè file đã sửa ----------------
PROSE = "## CH00 · Mở\nSúng nổ lúc nửa đêm. Không ai chạy.\n"


def test_prose_to_script_gate_failure_leaves_target_untouched(tmp_path):
    src, dst = tmp_path / "prose.md", tmp_path / "script.md"
    src.write_text("## CH00 · Mở\nXem https://example.com nhé. Rồi thôi.\n", encoding="utf-8")
    dst.write_text("BẢN ĐÃ DUYỆT\n", encoding="utf-8")
    with pytest.raises(SystemExit) as stop:
        P2S.main([str(src), str(dst), "--overwrite"])
    assert stop.value.code == 1 and dst.read_text(encoding="utf-8") == "BẢN ĐÃ DUYỆT\n"
    assert not list(tmp_path.glob("script.md.bak-*"))


def test_prose_to_script_refuses_edited_target_then_overwrites_with_backup(tmp_path, capsys):
    src, dst = tmp_path / "prose.md", tmp_path / "script.md"
    src.write_text(PROSE, encoding="utf-8")
    P2S.main([str(src), str(dst)])      # file đích chưa có: ghi như trước
    first = dst.read_text(encoding="utf-8")
    assert first == P2S.convert(PROSE)
    P2S.main([str(src), str(dst)])      # giống hệt: không đụng
    assert "không đổi" in capsys.readouterr().out
    edited = first.replace("Không ai chạy.", "Không một ai chạy. ‖ {beat: im lặng}")
    dst.write_text(edited, encoding="utf-8")
    with pytest.raises(SystemExit) as stop:
        P2S.main([str(src), str(dst)])
    assert stop.value.code == 2 and dst.read_text(encoding="utf-8") == edited
    assert "{beat: im lặng}" in capsys.readouterr().out
    P2S.main([str(src), str(dst), "--overwrite"])
    assert dst.read_text(encoding="utf-8") == first
    backups = list(tmp_path.glob("script.md.bak-*"))
    assert len(backups) == 1 and backups[0].read_text(encoding="utf-8") == edited
    dst.write_text(edited, encoding="utf-8")
    P2S.main([str(src), str(dst), "--overwrite", "--no-backup"])      # file kiểm tạm của viet_loi / flow_viet_loi
    assert len(list(tmp_path.glob("script.md.bak-*"))) == 1


# ---------------- 16: phụ đề lỗi -> mã thoát riêng ----------------
def test_captions_failure_exits_with_distinct_code_after_all_steps():
    src = (ROOT / "motion" / "long" / "publish_long.py").read_text(encoding="utf-8")
    assert PL.EXIT_CAPTIONS == 3
    tail = src[src.index("captions_failed = not res.get(\"captions\")"):]
    assert tail.index("playlists.add_for_topic") < tail.index("variety.record(") < tail.index("raise SystemExit(EXIT_CAPTIONS)")
    assert "python motion/long/publish_long.py {topic} {ch} {publish_at}" in tail


# ---------------- 12: description.txt cũ ----------------
def _described(tmp_path):
    sd, od = tmp_path / "data", tmp_path / "out"
    _json(sd / "spec.json", {"chapters": ["ch00", "ch01"], "imgs": {"a": "File:A.jpg", "b": "File:B.jpg"}})
    _json(sd / "ch00.json", {"scenes": [{"type": "photo", "img": "a"}, {"type": "broll", "vid": 12}], "bgm": {"mood": "tense"}})
    _json(sd / "ch01.json", {"scenes": [{"type": "photo", "img": "b"}]})
    for name, dur in (("ch00", 61.0), ("ch01", 120.5)):
        _json(od / name / "timing.json", {"duration": dur, "segments": []})
    (od / "description.txt").write_text("⏱ CHƯƠNG\n00:00 Mở đầu\n01:01 Hai\n", encoding="utf-8")
    return sd, od


def test_description_without_ledger_is_grandfathered(tmp_path):
    sd, od = _described(tmp_path)
    bad, warn = DS.stale_problems("t", sd, od)
    assert bad == [] and len(warn) == 1


def test_description_blocks_after_retiming_or_asset_swap(tmp_path):
    sd, od = _described(tmp_path)
    _json(od / DS.DESC_SRC, {"schema": 1, "sources": DS.source_fingerprint(sd, od)})
    assert DS.stale_problems("t", sd, od) == ([], [])
    _json(od / "ch00" / "timing.json", {"duration": 65.2, "segments": []})      # đọc lại TTS: mốc chương 2 lệch 4 giây
    bad, _ = DS.stale_problems("t", sd, od)
    assert bad and "describe.py t" in bad[0]
    _json(od / "ch00" / "timing.json", {"duration": 61.0, "segments": []})
    assert DS.stale_problems("t", sd, od) == ([], [])
    _json(sd / "ch01.json", {"scenes": [{"type": "photo", "img": "a"}]})      # đổi ảnh: ghi công CC BY sai
    assert DS.stale_problems("t", sd, od)[0]


# ---------------- 15: thumbnail ----------------
def _thumb(tmp_path, lint="ok", allowed=False):
    import hashlib
    od, thumbs = tmp_path / "out", tmp_path / "thumbs"
    od.mkdir(parents=True)
    thumbs.mkdir(parents=True)
    (thumbs / "t_t1.html").write_text("<body>mẫu v1</body>", encoding="utf-8")
    (od / "t1.jpg").write_bytes(b"jpg-v1")
    _json(od / "t1.thumb.json", {"schema": 1, "template": "t_t1.html", "lint": lint, "allowed": allowed,
                                 "template_sha256": hashlib.sha256((thumbs / "t_t1.html").read_bytes()).hexdigest(),
                                 "jpg_sha256": hashlib.sha256(b"jpg-v1").hexdigest() if lint != "pending" else None})
    return od, thumbs


def test_thumbnail_without_ledger_is_grandfathered(tmp_path):
    (tmp_path / "t1.jpg").write_bytes(b"x")
    bad, warn = PL.thumb_problems(tmp_path, tmp_path / "t1.jpg", "t", tmp_path)
    assert bad == [] and len(warn) == 1


def test_thumbnail_ledger_blocks_lint_failure_stale_template_and_swapped_jpg(tmp_path):
    od, thumbs = _thumb(tmp_path)
    assert PL.thumb_problems(od, od / "t1.jpg", "t", thumbs) == ([], [])
    (thumbs / "t_t1.html").write_text("<body>mẫu v2 sau đợt đổi tiêu đề</body>", encoding="utf-8")
    assert "đã sửa sau khi dựng" in PL.thumb_problems(od, od / "t1.jpg", "t", thumbs)[0][0]
    od, thumbs = _thumb(tmp_path / "b")
    (od / "t1.jpg").write_bytes(b"jpg-v2")
    assert "không phải file của lượt dựng" in PL.thumb_problems(od, od / "t1.jpg", "t", thumbs)[0][0]
    for n, (lint, allowed, blocked) in enumerate((("failed", False, True), ("failed", True, False), ("pending", False, True))):
        od, thumbs = _thumb(tmp_path / f"c{n}", lint, allowed)
        assert bool(PL.thumb_problems(od, od / "t1.jpg", "t", thumbs)[0]) is blocked, lint


def test_fresh_thumb_with_ledger_beats_old_pub_copy(tmp_path):
    od, _ = _thumb(tmp_path)
    (od / "pub").mkdir()
    (od / "pub" / "t1.jpg").write_bytes(b"old copy")
    assert PL.find_thumb(od) == od / "t1.jpg"
    (od / "t1.thumb.json").unlink()
    assert PL.find_thumb(od) == od / "pub" / "t1.jpg"      # không có sổ: giữ thứ tự cũ
