"""Short BUD v2 (khuôn PO 12/12/2026): phần thuần — spec, lịch cảnh theo mốc TTS, chia phụ đề, cổng QA, HTML."""
import itertools
import json
from pathlib import Path

import numpy as np
import pytest

from shortbuild.bud_v2 import audio as A
from shortbuild.bud_v2 import build as B
from shortbuild.bud_v2 import captions as C
from shortbuild.bud_v2 import compose as K
from shortbuild.bud_v2 import qa as Q
from shortbuild.bud_v2 import spec as S
from shortbuild.bud_v2 import timing as T

EXAMPLE = Path(__file__).resolve().parents[1] / "shortbuild/bud_v2/examples/demo_voi_chua.json"


def _spec(**kw):
    s = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    s.update(kw)
    return s


def _words(lines, seg_len=2.0, gap=0.3):
    segs, t = [], 0.0
    for _ in lines:
        segs.append({"start": t, "end": t + seg_len})
        t += seg_len + gap
    return T.word_timeline(lines, segs)


# ------------------------------------------------------------------ spec
def test_example_spec_is_valid_without_files():
    s = S.validate(_spec(), check_files=False)
    assert s["scenes"][0]["at"] == {"line": 0, "word": 0}
    assert s["scenes"][8]["at"] == {"line": 5, "word": 0, "cue": "tìm đến"}
    assert 8 <= len(s["scenes"]) <= 12


def test_title_limit_and_sutta_number():
    assert S.title_errors("Voi chúa bỏ đàn đi theo ai?") == []
    assert any("ký tự" in e for e in S.title_errors("x" * 36))
    assert any("số hiệu kinh" in e for e in S.title_errors("Khỉ chúa làm cầu (Tiền Thân 407)"))


@pytest.mark.parametrize("text", ["Kinh Trường Bộ 30 kể", "Tương Ưng 1.38", "ảnh AI by Grok", "made with ChatGPT"])
def test_onscreen_text_rejects_credit_and_sutta_numbers(text):
    assert S.onscreen_text_errors(text, "x")


def test_onscreen_text_allows_kinh_ke_label():
    assert S.onscreen_text_errors("KINH KỂ", "pill") == []
    assert S.onscreen_text_errors("Dân gian kể", "pill") == []


def test_spec_errors_are_collected():
    bad = _spec(title="Một tiêu đề rất dài vượt quá ba mươi lăm ký tự cho phép")
    bad["scenes"][0]["at"] = 1
    bad["scenes"][1]["motion"] = "spin"
    bad["packaging"] = {}
    bad["end_card"]["seconds"] = 5
    with pytest.raises(S.SpecError) as e:
        S.validate(bad, check_files=False)
    msg = str(e.value)
    for frag in ("ký tự", "câu 0 từ 0", "spin", "packaging.source", "2–3 s"):
        assert frag in msg


def test_label_too_long_rejected():
    bad = _spec()
    bad["scenes"][0]["label"] = "MỘT NHÃN QUÁ DÀI KHÔNG ĐƯỢC"
    with pytest.raises(S.SpecError, match="nhãn pill"):
        S.validate(bad, check_files=False)


def test_relative_media_resolves_against_spec_dir_then_root(tmp_path):
    (tmp_path / "a.jpg").write_bytes(b"x")
    assert S.resolve_media("a.jpg", tmp_path, Path("/nonexistent")) == str((tmp_path / "a.jpg").resolve())
    root = tmp_path / "root"
    (root / "output").mkdir(parents=True)
    (root / "output/b.jpg").write_bytes(b"x")
    assert S.resolve_media("output/b.jpg", tmp_path, root) == str((root / "output/b.jpg").resolve())


# ------------------------------------------------------------------ timing
def test_parse_line_keywords_and_glued_punctuation():
    toks = T.parse_line("Bạn tin **phép lạ**, hay **sự tĩnh lặng**?")
    assert [t["w"] for t in toks] == ["Bạn", "tin", "phép", "lạ,", "hay", "sự", "tĩnh", "lặng?"]
    assert [t["kw"] for t in toks] == [False, False, True, True, False, True, True, True]
    assert T.plain("Một **con voi** đi.") == "Một con voi đi."


def test_stitch_inserts_fixed_gaps():
    sr = 1000
    a = np.ones(3000, dtype="float32")
    segs = [{"start": 0.0, "end": 1.0, "text": "a"}, {"start": 1.2, "end": 2.0, "text": "b"}, {"start": 2.1, "end": 3.0, "text": "c"}]
    y, out = T.stitch(a, sr, segs, (0.25, 0.4))
    assert [(s["start"], s["end"]) for s in out] == [(0.0, 1.0), (1.25, 2.05), (2.45, 3.35)]
    assert len(y) == 3350
    assert float(y[1000:1250].max()) == 0.0


def test_word_timeline_offsets_and_order():
    words = _words(["Một con voi.", "Hai câu nữa đây."], seg_len=2.0, gap=0.5)
    assert [w["line"] for w in words] == [0, 0, 0, 1, 1, 1, 1]
    assert words[0]["t0"] == 0.0 and words[3]["t0"] == 2.5
    shifted = T.word_timeline(["Một con voi."], [{"start": 0, "end": 1}], offset=0.1)
    assert shifted[0]["t0"] == pytest.approx(0.1)


def test_anchor_by_word_and_cue():
    words = _words(["Một con voi chúa bỏ đàn.", "Tìm đến chỗ Ngài ở rừng."])
    assert T.anchor_time(words, {"line": 1, "word": 0}) == words[6]["t0"]
    assert T.anchor_time(words, {"line": 0, "word": 2}) == words[2]["t0"]
    assert T.anchor_time(words, {"line": 1, "word": 0, "cue": "chỗ ngài"}) == words[8]["t0"]
    with pytest.raises(ValueError):
        T.anchor_time(words, {"line": 1, "word": 0, "cue": "không có"})
    with pytest.raises(ValueError):
        T.anchor_time(words, {"line": 0, "word": 99})


def test_schedule_first_scene_at_zero_last_to_card_and_whip_every_third():
    lines = ["a b c d e f", "g h i j k l", "m n o p q r", "s t u v w x", "y z aa bb cc dd"]
    words = _words(lines, seg_len=3.0, gap=0.3)
    scenes = [{"image": f"{i}.jpg", "at": {"line": i, "word": 0}, "motion": "push_in"} for i in range(5)]
    card = 15.0
    out = T.schedule_scenes(scenes, words, card)
    assert out[0]["t0"] == 0.0 and out[-1]["t1"] == card
    assert all(a["t1"] == b["t0"] for a, b in itertools.pairwise(out))
    assert [s["transition"] for s in out] == ["cut", "whip", "cut", "cut", "whip"]


def test_schedule_splits_long_scene_with_reframe():
    words = _words(["a b c d e f g h", "i j"], seg_len=6.0, gap=0.3)
    scenes = [{"image": "x.jpg", "at": {"line": 0, "word": 0}, "motion": "push_in"},
              {"image": "y.jpg", "at": {"line": 1, "word": 0}, "motion": "pan_left"}]
    out = T.schedule_scenes(scenes, words, card_start=9.0, max_scene=4.5)
    assert max(s["t1"] - s["t0"] for s in out) <= 4.5 + 1e-6
    assert [s["reframe"] for s in out[:2]] == [False, True]
    assert out[1]["motion"] == T.ALT_MOTION["push_in"]


def test_schedule_rejects_too_short_scene():
    words = _words(["a b c d", "e f"], seg_len=2.0, gap=0.3)
    scenes = [{"image": "x.jpg", "at": {"line": 0, "word": 0}}, {"image": "y.jpg", "at": {"line": 0, "word": 1}}]
    with pytest.raises(ValueError, match="dời mốc"):
        T.schedule_scenes(scenes, words, card_start=4.0)


def test_labels_inherit_until_changed():
    scenes = [{"t0": 0, "t1": 2, "label": "CHUYỆN LẠ"}, {"t0": 2, "t1": 4}, {"t0": 4, "t1": 6, "label": "KINH KỂ"}, {"t0": 6, "t1": 8}]
    assert T.labels_timeline(scenes) == [{"text": "CHUYỆN LẠ", "t0": 0, "t1": 4}, {"text": "KINH KỂ", "t0": 4, "t1": 8}]


def test_sentence_gaps():
    assert T.sentence_gaps([(0, 1.0), (1.3, 2.0), (2.05, 3.0)]) == [(1.04, 1.26)]


# ------------------------------------------------------------------ captions
def test_chunks_are_1_to_3_upper_words_and_keep_keyword_phrase():
    words = _words(["Một **con voi chúa** bỏ cả đàn, chỉ để theo hầu một vị sư."])
    chunks = C.chunk_words(words)
    texts = [c["text"] for c in chunks]
    assert "CON VOI CHÚA" in texts
    assert all(1 <= len(c["words"]) <= 3 for c in chunks)
    assert all(c["text"] == c["text"].upper() for c in chunks)
    assert [w["kw"] for w in chunks[texts.index("CON VOI CHÚA")]["words"]] == [True, True, True]
    assert C.caption_errors(C.finalize(chunks, 99.0)) == []


def test_chunks_break_at_punctuation_and_drop_trailing_comma():
    chunks = C.chunk_words(_words(["Ở Kosambi, người kéo đến."]))
    assert chunks[0]["text"] == "Ở KOSAMBI"
    assert all(not c["text"].endswith((",", ".")) for c in chunks)


def test_chunk_font_size_in_6_to_7_percent_height():
    chunks = C.chunk_words(_words(["Bạn tin bên nào: phép lạ, hay hai kẻ cùng tìm sự tĩnh lặng?"]))
    for c in chunks:
        assert C.MIN_PX <= c["px"] <= C.BASE_PX
        assert 0.058 <= c["px"] / C.H <= 0.07
    assert 0.5 <= C.CENTER_Y / C.H <= 0.65


def test_finalize_first_caption_at_frame_zero_and_cut_at_card():
    chunks = C.chunk_words(_words(["Một hai ba bốn năm sáu", "bảy tám chín mười"], seg_len=2.0, gap=0.3))
    chunks[0]["t0"] = 0.2
    out = C.finalize(chunks, card_start=3.0)
    assert out[0]["t0"] == 0.0
    assert all(c["t1"] <= 3.0 for c in out)
    assert all(c["t0"] < 3.0 - 0.05 for c in out)


def test_chunks_do_not_overlap():
    chunks = C.chunk_words(_words(["a b c d e f g", "h i j k"], seg_len=1.0, gap=0.0))
    assert all(a["t1"] <= b["t0"] for a, b in itertools.pairwise(chunks))


# ------------------------------------------------------------------ QA gates
def _gates(**kw):
    base = {"motion_median": 20.0, "scene_durations": [3.0, 3.5, 4.0], "title": "Voi chúa bỏ đàn đi theo ai?",
            "lufs": -14.1, "true_peak": -1.6, "gap_db": -25.0, "voice_margin_db": 10.5,
            "events": {"n_events": 12, "max_gap_s": 1.8, "max_gap_at": 3.0, "events_per_s": 0.7}}
    base.update(kw)
    return {g.name: g for g in Q.evaluate(**base)}


def test_gates_all_pass():
    assert all(g.ok for g in _gates().values())


@pytest.mark.parametrize("kw,gate", [
    ({"motion_median": 1.1}, "a_motion"),
    ({"scene_durations": [3.0, 5.4]}, "b_scene_len"),
    ({"title": "x" * 36}, "c_title"),
    ({"lufs": -15.5}, "d_loudness"),
    ({"true_peak": -0.5}, "d_loudness"),
    ({"gap_db": -39.6}, "e_gap"),             # nhạc quá nhỏ (luật cũ ≤ −45 dB đã bỏ)
    ({"gap_db": -50.0}, "e_gap"),
    ({"gap_db": -15.0}, "e_gap"),             # nhạc quá to
    ({"voice_margin_db": 6.0}, "e_gap"),      # nhạc lấn giọng lúc đọc
    ({"events": {"n_events": 12, "max_gap_s": 2.9, "max_gap_at": 3.0, "events_per_s": 0.7}}, "f_events"),
    ({"events": {"n_events": 5, "max_gap_s": 2.0, "max_gap_at": 3.0, "events_per_s": 0.4}}, "f_events"),
])
def test_each_gate_fails(kw, gate):
    g = _gates(**kw)
    assert not g[gate].ok
    assert sum(not x.ok for x in g.values()) == 1
    assert "LỖI" in Q.report(list(g.values()))


def test_gate_results_are_json_serialisable():
    json.dumps(Q.as_json(Q.evaluate(motion_median=np.float64(20.0), scene_durations=[np.float64(3.0)],
                                    title="t", lufs=-14.0, true_peak=-2.0, gap_db=np.float64(-25.0),
                                    voice_margin_db=np.float64(10.0),
                                    events=Q.event_stats([np.float64(0.0), np.float64(1.5)], 3.0))))


def test_frame_diffs_static_vs_moving():
    static = np.full((4, 160, 90), 100, dtype=np.uint8)
    assert Q.motion_stats(Q.frame_diffs(static))["motion_median_px"] == 0.0
    rng = np.random.default_rng(0)
    moving = rng.integers(0, 255, size=(4, 160, 90), dtype=np.uint8)
    assert Q.motion_stats(Q.frame_diffs(moving))["motion_median_px"] > 15


def test_gap_level_excludes_whoosh_window():
    sr = 1000
    y = np.zeros(4000, dtype=np.float32)
    y[1000:1100] = 0.5          # whoosh ở 1,05 s
    assert A.gap_level_db(y, sr, [(0.5, 1.5)], [1.05]) <= -100
    assert A.gap_level_db(y, sr, [(0.5, 1.5)], []) > -20
    assert A.gap_level_db(y, sr, [], []) is None


def test_whoosh_times_follow_whip_cuts():
    scenes = [{"t0": 0, "transition": "cut"}, {"t0": 2, "transition": "whip"}, {"t0": 4, "transition": "cut"}]
    assert A.whoosh_times(scenes) == [2]


# ------------------------------------------------------------------ HTML + plan
def test_html_has_frame_zero_scene_and_caption_no_credit():
    from shortbuild.guards import validate as html_guard
    scenes = [{"t0": 0.0, "t1": 3.0, "transition": "cut", "kind": "image", "asset": "s00.jpg", "size": (1080, 1920),
               "motion": "push_in", "focus": [0.5, 0.5]},
              {"t0": 3.0, "t1": 6.0, "transition": "whip", "kind": "image", "asset": "s01.jpg", "size": (1620, 1920),
               "motion": "pan_left", "focus": [0.5, 0.5]}]
    caps = C.finalize(C.chunk_words(_words(["Một **con voi** chúa.", "Bỏ cả đàn."])), 6.0)
    html = K.build_html(rid="t", scenes=scenes, caps=caps, labels=[{"text": "Kinh kể", "t0": 0, "t1": 6}],
                        card={"question": "Bạn tin bên nào?", "a": "Kinh", "b": "Dân gian"}, card_start=6.0,
                        duration=8.6, media_rel="_media/x", fonts="")
    html_guard([], html)
    assert 'id="s0" class="scene clip" data-start="0.000"' in html
    assert 'id="k0" class="cap clip" data-start="0.000"' in html
    assert '<span class="kw">CON</span>' in html
    assert "KINH KỂ" in html and 'id="oa"' in html and 'id="ob"' in html
    assert 'filter:"blur(26px)"' in html            # whip
    assert 'data-duration="3.200"' in html          # cảnh trước giữ thêm WHIP_S cho whip


def test_motion_tweens_are_linear_and_known():
    for m in S.MOTIONS:
        tw = K.motion_tween("#p0", m, 0.0, 3.0, K.PREP[m], (0.5, 0.5))
        assert "tl.fromTo" in tw
    assert 'ease:"none"' in K.motion_tween("#p0", "pan_left", 0, 3, K.PREP["pan_left"], (0.5, 0.5))


def test_prepare_image_cover_crop(tmp_path):
    from PIL import Image
    src = tmp_path / "in.jpg"
    Image.new("RGB", (1280, 720), (200, 100, 50)).save(src)
    size = K.prepare_image(src, tmp_path / "o.jpg", "pan_left", (0.5, 0.5))
    assert size == K.PREP["pan_left"]
    assert Image.open(tmp_path / "o.jpg").size == (round(size[0] * K.OVERSAMPLE), round(size[1] * K.OVERSAMPLE))


def test_plan_row_and_packaging_fit_upload_bud():
    s = S.validate(_spec(), check_files=False)
    tl = {"duration": 23.4}
    row = B.plan_row(s, tl)
    for k in ("id", "day", "slot", "title", "script", "source", "style", "lane", "tags", "tags_vi", "ai_faces"):
        assert k in row, k
    assert all("**" not in x for x in row["script"])
    pkg = B.packaging(s)
    for k in ("title", "insight", "tags", "tags_vi", "hashtags", "cta", "source", "media_credits", "ai_faces"):
        assert k in pkg, k


def test_write_plan_merges_rows_and_packaging(tmp_path):
    s = S.validate(_spec(), check_files=False)
    plan, side = B.write_plan_and_packaging(s, {"duration": 23.4}, tmp_path)
    s2 = S.validate(_spec(id="bv2_demo_2", slot="09:00"), check_files=False)
    B.write_plan_and_packaging(s2, {"duration": 20.0}, tmp_path)
    rows = json.loads(plan.read_text(encoding="utf-8"))
    assert [r["id"] for r in rows] == ["bv2_demo_voi", "bv2_demo_2"]
    side_d = json.loads(side.read_text(encoding="utf-8"))
    assert side_d["title"] == s["title"] and side_d["slot_utc"] == "2026-12-20T08:00:00Z"


# ================================================================== vòng sửa review (11 điểm)
def _tmp_spec(tmp_path, **kw):
    """Spec mẫu với ảnh thật trong tmp (để check_files) và nhạc tắt."""
    from PIL import Image
    img = tmp_path / "img.jpg"
    if not img.exists():
        Image.new("RGB", (64, 36), (120, 90, 40)).save(img)
    s = _spec(**kw)
    for sc in s["scenes"]:
        sc["image"] = str(img)
    s["audio"]["music"] = "none"
    return s


def _write_spec(tmp_path, s, name="spec.json"):
    p = tmp_path / name
    p.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    return p


def _fake_gates(ok=True):
    return Q.evaluate(motion_median=30.0 if ok else 1.0, scene_durations=[3.0], title="t", lufs=-14.0,
                      true_peak=-2.0, gap_db=-25.0)


def _fake_tl(spec):
    return {"duration": 20.0, "card_start": 17.4,
            "scenes": [{"t0": 0.0, "t1": 17.4, "transition": "cut", "motion": "push_in", "image": "x.jpg", "reframe": False}],
            "captions": [{"words": [{"w": "A", "kw": False}], "text": "A", "t0": 0.0, "t1": 1.0, "px": 128}],
            "labels": [], "gaps": [], "whooshes": [], "spans": [(0.0, 19.4)]}


@pytest.fixture
def fake_pipeline(monkeypatch, tmp_path):
    """Thay TTS/render/trộn âm bằng đồ giả: thử luồng ghi file của build() mà không cần model/Chrome."""
    state = {"ok": True, "renders": 0}

    def fake_render(comp, hf, silent, timeout=0):
        state["renders"] += 1
        Path(silent).write_bytes(b"v")

    def fake_qa(spec, tl, mp4):
        return _fake_gates(state["ok"]), {"motion_median_px": 30.0, "lufs": -14.0, "true_peak": -2.0, "gap_db": -50.0}

    monkeypatch.setattr(B, "tts", lambda spec, work: (work / "v.wav", []))
    monkeypatch.setattr(B, "timeline", lambda spec, v, segs: _fake_tl(spec))
    monkeypatch.setattr(B, "compose", lambda spec, tl, hf: hf / "c.html")
    monkeypatch.setattr(B, "render", fake_render)
    monkeypatch.setattr(B, "free_gb", lambda path=None: 99.0)
    monkeypatch.setattr(B, "to_trash", lambda p: None)
    monkeypatch.setattr(A, "sfx_track", lambda *a, **k: None)
    monkeypatch.setattr(A, "mix_with_gap_target", lambda **k: {"voice_lufs": -18.0, "music_gain": 0.0})
    monkeypatch.setattr(A, "mux", lambda silent, wav, out: Path(out).write_bytes(b"mp4"))
    monkeypatch.setattr(A, "true_peak", lambda p: -2.0)
    monkeypatch.setattr(Q, "qa_sheet", lambda mp4, out, **k: out)
    monkeypatch.setattr(B, "run_qa", fake_qa)
    return state


def _run_build(tmp_path, spec_path):
    return B.build(spec_path, out_root=tmp_path / "bud", work_root=tmp_path / "work", hf_dir=tmp_path / "hf")


# #1 trượt QA thì không có gì ở out/, plan, packaging; mp4 trượt nằm ở qa/<id>/
def test_failed_qa_writes_nothing_publishable(tmp_path, fake_pipeline):
    fake_pipeline["ok"] = False
    s = _tmp_spec(tmp_path)
    assert _run_build(tmp_path, _write_spec(tmp_path, s)) == 3
    root = tmp_path / "bud"
    assert not (root / "out").exists()
    assert not (root / "plan_bud_v2_demo.json").exists()
    assert not (root / "packaging").exists()
    assert (root / "qa" / s["id"] / f"{s['id']}.mp4").exists()


def test_passed_qa_publishes_with_content_sha_and_upload_gate_passes(tmp_path, fake_pipeline):
    from tools.short.frozen_plan import load_rows, upload_block_reason
    s = _tmp_spec(tmp_path)
    assert _run_build(tmp_path, _write_spec(tmp_path, s)) == 0
    root = tmp_path / "bud"
    assert (root / "out" / f"{s['id']}.mp4").exists()
    assert not (root / "qa" / s["id"] / f"{s['id']}.mp4").exists()
    meta = json.loads((root / "out" / f"{s['id']}.render.json").read_text(encoding="utf-8"))
    assert meta["ok"] is True and meta["content_sha1"]
    row = load_rows(root / "plan_bud_v2_demo.json")[0]
    assert upload_block_reason(root / "out", row, packaging_dir=root / "packaging", strict=True) is None


# #2 khoá frozen_plan: đổi title/packaging/lời của row đã duyệt -> dừng trước TTS/render, không đụng out/
@pytest.mark.parametrize("change", ["title", "cta", "script"])
def test_frozen_row_change_blocks_before_render(tmp_path, fake_pipeline, change):
    from tools.short.frozen_plan import freeze
    s = _tmp_spec(tmp_path)
    sp = _write_spec(tmp_path, s)
    assert _run_build(tmp_path, sp) == 0
    root = tmp_path / "bud"
    freeze(root / "plan_bud_v2_demo.json", root / "packaging", approve=True)
    mp4 = root / "out" / f"{s['id']}.mp4"
    mp4.write_bytes(b"approved video")
    side = root / "packaging" / f"{s['id']}.json"
    side_before = side.read_text(encoding="utf-8")
    s2 = json.loads(sp.read_text(encoding="utf-8"))
    if change == "title":
        s2["title"] = "Voi chúa đi theo ai thật?"
    elif change == "cta":
        s2["packaging"]["cta"] = "Một lời mời khác."
    else:
        s2["script"][1] = "Nhiều người tin, voi được cảm hoá bằng **phép lạ**."
    sp.write_text(json.dumps(s2, ensure_ascii=False), encoding="utf-8")
    renders = fake_pipeline["renders"]
    assert _run_build(tmp_path, sp) == 5
    assert fake_pipeline["renders"] == renders
    assert mp4.read_bytes() == b"approved video"
    assert side.read_text(encoding="utf-8") == side_before


def test_frozen_row_unchanged_rebuilds_fine(tmp_path, fake_pipeline):
    from tools.short.frozen_plan import freeze, load_rows
    s = _tmp_spec(tmp_path)
    sp = _write_spec(tmp_path, s)
    assert _run_build(tmp_path, sp) == 0
    root = tmp_path / "bud"
    freeze(root / "plan_bud_v2_demo.json", root / "packaging", approve=True)
    assert _run_build(tmp_path, sp) == 0          # lời giữ nguyên thì dựng lại được
    assert load_rows(root / "plan_bud_v2_demo.json")[0]["approved"] is True


def test_write_plan_and_packaging_restores_sidecar_on_frozen_error(tmp_path):
    from tools.short.frozen_plan import FrozenContentError, freeze
    s = S.validate(_spec(), check_files=False)
    plan, side = B.write_plan_and_packaging(s, {"duration": 20.0}, tmp_path)
    freeze(plan, tmp_path / "packaging", approve=True)
    before = side.read_text(encoding="utf-8")
    s2 = S.validate(_spec(title="Tiêu đề khác hẳn"), check_files=False)
    assert B.frozen_conflict(s2, {"duration": 20.0}, tmp_path)
    with pytest.raises(FrozenContentError):
        B.write_plan_and_packaging(s2, {"duration": 20.0}, tmp_path)
    assert side.read_text(encoding="utf-8") == before


# #3 clip cảnh cuối đủ dài như data-duration (nền thẻ kết)
def test_shown_seconds_last_scene_and_whip_tail():
    scenes = [{"t0": 0.0, "t1": 3.0, "transition": "cut"}, {"t0": 3.0, "t1": 6.0, "transition": "whip"},
              {"t0": 6.0, "t1": 8.0, "transition": "cut"}]
    assert K.shown_seconds(scenes, 0, 10.6) == pytest.approx(3.0 + K.WHIP_S)
    assert K.shown_seconds(scenes, 2, 10.6) == pytest.approx(4.6)


def test_compose_clip_scene_gets_full_shown_duration(tmp_path, monkeypatch):
    hf = tmp_path / "hf"
    (hf / "studio/fonts").mkdir(parents=True)
    (hf / "studio/fonts/faces.json").write_text("[]", encoding="utf-8")
    (hf / "compositions").mkdir()
    got = []
    monkeypatch.setattr(K, "prepare_clip", lambda src, dst, seconds, **kw: got.append(seconds))
    s = S.validate(_spec(), check_files=False)
    tl = {"duration": 10.6, "card_start": 8.0, "labels": [], "captions": [],
          "scenes": [{"t0": 0.0, "t1": 4.0, "transition": "cut", "clip": "a.mp4", "motion": "push_in"},
                     {"t0": 4.0, "t1": 8.0, "transition": "whip", "clip": "b.mp4", "motion": "push_in"}]}
    comp = B.compose(s, tl, hf)
    assert got == [pytest.approx(4.0 + K.WHIP_S), pytest.approx(6.6)]
    html = comp.read_text(encoding="utf-8")
    assert '<video id="s0" class="scene clip"' in html and 'data-duration="6.600"' in html


# Short clip một cảnh có lời (#818): cảnh clip dài bị tách reframe phải phát nối tiếp, không quay lại giây 0
def test_clip_plan_reframes_continue_and_slow_short_clip():
    scenes = [{"t0": 0.0, "t1": 4.0, "transition": "cut", "clip": "a.mp4", "src_index": 0},
              {"t0": 4.0, "t1": 8.0, "transition": "cut", "clip": "a.mp4", "src_index": 0, "reframe": True},
              {"t0": 8.0, "t1": 12.0, "transition": "cut", "clip": "a.mp4", "src_index": 0, "reframe": True}]
    plan = K.clip_plan(scenes, 15.0, {"a.mp4": 10.0})
    assert [plan[j]["start"] for j in range(3)] == [0.0, 4.0, 8.0]
    assert [plan[j]["k"] for j in range(3)] == [0, 1, 2]
    assert plan[0]["slow"] == pytest.approx(1.5)          # cần 15 s, clip 10 s -> chậm 1,5 lần (trần), phần dư giữ khung
    assert K.clip_plan(scenes, 15.0, {"a.mp4": 12.0})[2]["slow"] == pytest.approx(1.25)
    assert K.clip_plan(scenes, 15.0, {"a.mp4": 30.0})[0]["slow"] == 1.0   # clip đủ dài: không làm chậm


def test_clip_plan_separate_scenes_start_at_zero():
    scenes = [{"t0": 0.0, "t1": 4.0, "transition": "cut", "clip": "a.mp4", "src_index": 0},
              {"t0": 4.0, "t1": 8.0, "transition": "whip", "clip": "b.mp4", "src_index": 1}]
    plan = K.clip_plan(scenes, 10.6, {"a.mp4": 10.0, "b.mp4": 10.0})
    assert plan[0]["start"] == plan[1]["start"] == 0.0 and plan[1]["k"] == 0


def test_clip_filter_trims_from_offset_and_holds_last_frame():
    vf = K.clip_filter(4.0, start=8.0, slow=1.5)
    assert vf.startswith("setpts=1.5000*(PTS-STARTPTS),minterpolate")
    assert "tpad=stop_mode=clone" in vf and "trim=start=8.000:duration=4.40" in vf
    assert "minterpolate" not in K.clip_filter(4.0)


def test_clip_reframe_zoom_alternates(tmp_path, monkeypatch):
    hf = tmp_path / "hf"
    (hf / "studio/fonts").mkdir(parents=True)
    (hf / "studio/fonts/faces.json").write_text("[]", encoding="utf-8")
    (hf / "compositions").mkdir()
    calls = []
    monkeypatch.setattr(K, "prepare_clip", lambda src, dst, seconds, **kw: calls.append(kw))
    monkeypatch.setattr(K, "media_seconds", lambda p: 10.0)
    clip = tmp_path / "a.mp4"
    clip.write_bytes(b"x")
    s = S.validate(_spec(), check_files=False)
    tl = {"duration": 10.6, "card_start": 8.0, "labels": [], "captions": [],
          "scenes": [{"t0": 0.0, "t1": 4.0, "transition": "cut", "clip": str(clip), "motion": "push_in", "src_index": 0},
                     {"t0": 4.0, "t1": 8.0, "transition": "cut", "clip": str(clip), "motion": "pan_left", "src_index": 0,
                      "reframe": True}]}
    html = B.compose(s, tl, hf).read_text(encoding="utf-8")
    assert [c["start"] for c in calls] == [0.0, 4.0]
    assert calls[0]["slow"] == pytest.approx(1.06)
    assert '{scale:1.0}, {scale:1.1, duration:4.000' in html and '{scale:1.1}, {scale:1.0, duration:6.600' in html


# #4 render dùng đường dẫn tuyệt đối, có quote
def test_render_quotes_absolute_paths(tmp_path, monkeypatch):
    seen = {}

    class P:
        returncode, stdout, stderr = 0, "", ""

    def fake_run(cmd, **k):
        seen["cmd"] = cmd[-1]
        return P()
    monkeypatch.setattr(B.subprocess, "run", fake_run)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(RuntimeError):           # file không được tạo -> báo lỗi
        B.render(Path("c x.html"), Path("hf dir"), Path("work/s.mp4"))
    assert str((tmp_path / "work/s.mp4").resolve()) in seen["cmd"]
    assert f"cd '{(tmp_path / 'hf dir').resolve()}'" in seen["cmd"]


# #5 seed sfx theo toàn bộ id
def test_sfx_seed_uses_whole_id():
    assert B.sfx_seed("bv2_demo_voi") != B.sfx_seed("bv2_demo_2")
    assert B.sfx_seed("bv2_demo_voi") == B.sfx_seed("bv2_demo_voi")


# #6 cache TTS: khoá theo giọng; lỗi TTS không dùng wav/manifest cũ
def test_tts_cache_key_depends_on_voice():
    assert B.tts_cache_key("a\n", "Binh") != B.tts_cache_key("a\n", "Son")


def test_tts_failure_never_reuses_stale_files(tmp_path, monkeypatch):
    import hf_batch_render as HBR
    s = S.validate(_spec(), check_files=False)
    rid = s["id"]
    (tmp_path / f"{rid}_tts.wav").write_bytes(b"old")
    (tmp_path / f"{rid}_tts.json").write_text(json.dumps({"segments": [{"start": 0, "end": 1}] * 7}), encoding="utf-8")

    class P:
        returncode, stdout, stderr = 1, "", "boom"
    monkeypatch.setattr(B.subprocess, "run", lambda *a, **k: P())
    monkeypatch.setattr(HBR, "MAX_TTS_ATTEMPTS", 2)
    with pytest.raises(RuntimeError, match="TTS hỏng"):
        B.tts(s, tmp_path)
    assert not (tmp_path / f"{rid}_tts.wav").exists()
    assert not (tmp_path / f"{rid}_tts.json").exists()


# #7 câu cuối ngắn: thẻ kết vẫn đủ end_card.seconds, cảnh neo câu cuối thành nền thẻ kết
def test_short_last_line_keeps_full_card(tmp_path):
    import soundfile as sf
    s = S.validate(_spec(), check_files=False)
    s["script"][-1] = "Bạn tin bên nào?"
    sr = 16000
    segs, t = [], 0.0
    for i in range(len(s["script"])):
        d = 0.9 if i == len(s["script"]) - 1 else 2.4
        segs.append({"start": t, "end": t + d})
        t += d + 0.3
    y = np.zeros(int(t * sr), dtype="float32")
    for sg in segs:
        y[int(sg["start"] * sr):int(sg["end"] * sr)] = 0.3
    wav = tmp_path / "v.wav"
    sf.write(wav, y, sr)
    tl = B.timeline(s, wav, segs)
    assert tl["duration"] - tl["card_start"] == pytest.approx(s["end_card"]["seconds"], abs=0.002)
    assert tl["scenes"][-1].get("under_card") is True
    assert all(sc["t1"] > sc["t0"] for sc in tl["scenes"])


# #8 số ngăn nghìn không phải số kinh
@pytest.mark.parametrize("text", ["2.500 năm trước", "84.000 pháp môn", "1.250 vị tỳ-kheo", "1.000.000 người",
                                  "bình an 3 ngày"])
def test_thousand_separators_allowed(text):
    assert S.onscreen_text_errors(text, "x") == []


@pytest.mark.parametrize("text", ["Tương Ưng 1.38", "Ud 4.5", "kinh số 30", "J 407"])
def test_sutta_numbers_still_blocked(text):
    assert S.onscreen_text_errors(text, "x")


# #9 whoosh_every=1, reframe không whip, ranh giới khớp
def test_whoosh_every_one_and_zero():
    words = _words(["a b c d e f", "g h i j k l", "m n o p q r", "s t u v w x", "y z aa bb cc dd"], seg_len=3.0, gap=0.3)
    scenes = [{"image": f"{i}.jpg", "at": {"line": i, "word": 0}} for i in range(5)]
    assert [s["transition"] for s in T.schedule_scenes(scenes, words, 15.0, whoosh_every=1)] == ["cut"] + ["whip"] * 4
    assert [s["transition"] for s in T.schedule_scenes(scenes, words, 15.0, whoosh_every=0)] == ["cut"] * 5


def test_spec_rejects_negative_whoosh_every():
    bad = _spec()
    bad["audio"]["whoosh_every"] = -1
    with pytest.raises(S.SpecError, match="whoosh_every"):
        S.validate(bad, check_files=False)


def test_reframe_never_whips_and_bounds_are_exact():
    words = _words(["a b c d e f g h", "i j"], seg_len=6.0, gap=0.3)
    scenes = [{"image": "x.jpg", "at": {"line": 0, "word": 0}, "transition": "whip"},
              {"image": "y.jpg", "at": {"line": 1, "word": 0}, "transition": "whip"}]
    card = 6.3 + 4.7
    out = T.schedule_scenes(scenes, words, card, max_scene=2.0)
    reframes = [sc for sc in out if sc["reframe"]]
    assert reframes and all(sc["transition"] == "cut" for sc in reframes)
    assert all(a["t1"] == b["t0"] for a, b in itertools.pairwise(out))
    assert out[-1]["t1"] == round(card, 3)


# #10 label "" ẩn pill, cảnh sau không ghi nhãn không làm nhãn cũ hiện lại
def test_empty_label_hides_pill():
    scenes = [{"t0": 0, "t1": 2, "label": "KINH KỂ"}, {"t0": 2, "t1": 4, "label": ""}, {"t0": 4, "t1": 6},
              {"t0": 6, "t1": 8, "label": "DÂN GIAN KỂ"}, {"t0": 8, "t1": 9}]
    assert T.labels_timeline(scenes) == [{"text": "KINH KỂ", "t0": 0, "t1": 2}, {"text": "DÂN GIAN KỂ", "t0": 6, "t1": 9}]


# #11 CLI check/qa exit code, nhạc auto thiếu thư mục bgm, vòng hạ nhạc
def test_cli_check_exit_codes(tmp_path, capsys):
    ok = _write_spec(tmp_path, _tmp_spec(tmp_path))
    assert B.main(["check", str(ok)]) == 0
    bad = _tmp_spec(tmp_path)
    bad["title"] = "x" * 40
    assert B.main(["check", str(_write_spec(tmp_path, bad, "bad.json"))]) == 2
    assert "SPEC LỖI" in capsys.readouterr().err


@pytest.mark.parametrize(("ok", "code"), [(True, 0), (False, 3)])
def test_cli_qa_exit_codes(tmp_path, monkeypatch, ok, code):
    s = _tmp_spec(tmp_path)
    sp = _write_spec(tmp_path, s)
    work = tmp_path / "work"
    (work / s["id"]).mkdir(parents=True)
    (work / s["id"] / "timeline.json").write_text(json.dumps(_fake_tl(s)), encoding="utf-8")
    monkeypatch.setattr(B, "run_qa", lambda spec, tl, mp4: (_fake_gates(ok), {"diff_series": []}))
    assert B.main(["qa", str(sp), str(tmp_path / "x.mp4"), "--work", str(work)]) == code


def test_music_auto_without_bgm_dir_is_clear_error(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(B, "ROOT", tmp_path)
    s = _tmp_spec(tmp_path)
    s["audio"]["music"] = "auto"
    with pytest.raises(B.MusicError, match="không thấy nhạc"):
        B.music_for(S.validate(s))
    called = []
    monkeypatch.setattr(B, "tts", lambda *a: called.append(1))
    code = B.main(["build", str(_write_spec(tmp_path, s)), "--out-root", str(tmp_path / "bud"),
                   "--work", str(tmp_path / "w"), "--hf-dir", str(tmp_path / "hf")])
    assert code == 2
    assert not called
    assert "NHẠC LỖI" in capsys.readouterr().err


def test_spec_rejects_missing_music_file(tmp_path):
    s = _tmp_spec(tmp_path)
    s["audio"]["music"] = str(tmp_path / "khong_co.mp3")
    with pytest.raises(S.SpecError, match="audio.music"):
        S.validate(s)


def test_mix_with_gap_target_moves_music_into_window(tmp_path, monkeypatch):
    calls = []

    def fake_mix(*, music_under_db, **kw):
        calls.append(music_under_db)
        return {"voice_lufs": -18.0}
    levels = iter([-14.0, -38.0, -26.0])         # quá to -> quá nhỏ -> vừa
    monkeypatch.setattr(A, "mix", fake_mix)
    monkeypatch.setattr(A, "decode_mono", lambda p: np.zeros(10, dtype=np.float32))
    monkeypatch.setattr(A, "gap_level_db", lambda *a, **k: next(levels))
    info = A.mix_with_gap_target(gaps=[(1.0, 1.5)], whooshes=[], voice=Path("v"), voice_delay=0.0, duration=5.0,
                                 music=Path("m.mp3"), sfx=None, out_wav=tmp_path / "o.wav")
    assert info["gap_db"] == -26.0
    assert calls[0] == A.MUSIC_UNDER_VOICE_DB
    assert calls[1] > calls[0] and calls[2] < calls[1]   # nhạc nhỏ đi rồi to lên lại


# review vòng 2: immediateRender, reframe không ăn lượt whip, cue ở cảnh 1
def test_second_tweens_do_not_render_immediately():
    js = K.motion_tween("#p0", "punch_in", 0.0, 3.0, (1200, 2100), (0.5, 0.5))
    first, second = js.split("\n")
    assert "immediateRender" not in first and "immediateRender:false" in second


def test_reframe_does_not_consume_whip_turn():
    words = _words(["a b c d e f g h", "i j k l", "m n o p"], seg_len=6.0, gap=0.3)
    scenes = [{"image": f"{i}.jpg", "at": {"line": i, "word": 0}} for i in range(3)]
    out = T.schedule_scenes(scenes, words, card_start=18.0, max_scene=4.5, whoosh_every=3)
    real = [s for s in out[1:] if not s["reframe"]]
    assert all(s["transition"] == "cut" for s in out if s["reframe"])
    assert real[0]["transition"] == "whip"


def test_first_scene_cue_rejected():
    s = _spec()
    s["scenes"][0]["at"] = {"line": 0, "cue": "voi"}
    with pytest.raises(S.SpecError):
        S.validate(s, check_files=False)


# ------------------------------------------------------------------ lớp vẽ đè + nhịp sự kiện + nhạc khe (#BUD v2 overlay)
def _ov_spec(overlays, scene=3):
    s = _spec()
    s["scenes"][scene]["overlays"] = overlays
    return s


def test_overlay_spec_accepts_all_types_and_normalises():
    s = S.validate(_ov_spec([
        {"type": "circle", "at": 0.4, "box": [0.3, 0.2, 0.3, 0.15]},
        {"type": "circle", "at": {"cue": "khác"}, "point": [0.5, 0.3], "r": 0.12},
        {"type": "strike", "at": [2, 1], "from": [0.2, 0.4], "to": [0.8, 0.42]},
        {"type": "arrow", "at": {"line": 2, "cue": "kể"}, "from": [0.2, 0.75], "to": [0.6, 0.72], "hold": 1.0},
        {"type": "sticker", "at": 0.2, "text": "Hoá ra…", "pos": [0.5, 0.2]},
    ]), check_files=False)
    ovs = s["scenes"][3]["overlays"]
    assert [o["type"] for o in ovs] == ["circle", "circle", "strike", "arrow", "sticker"]
    assert ovs[0]["at"] == {"sec": 0.4}
    assert ovs[1]["at"] == {"cue": "khác"} and len(ovs[1]["box"]) == 4
    assert ovs[2]["at"] == {"line": 2, "word": 1}
    assert ovs[4]["tone"] == "red"


@pytest.mark.parametrize("ov,msg", [
    ({"type": "scribble", "at": 0}, "type"),
    ({"type": "circle", "at": 0}, "circle cần"),
    ({"type": "circle", "at": -1, "box": [0.3, 0.2, 0.3, 0.15]}, "âm"),
    ({"type": "circle", "at": 0, "box": [0.3, 0.45, 0.3, 0.15]}, "phụ đề"),          # đè dải phụ đề
    ({"type": "arrow", "at": 0, "from": [0.2, 0.3], "to": [0.6, 0.6]}, "phụ đề"),
    ({"type": "strike", "at": 0, "from": [0.2, 0.9], "to": [0.8, 0.9]}, "vùng an toàn"),
    ({"type": "strike", "at": 0, "from": [0.5, 0.3], "to": [0.52, 0.3]}, "quá ngắn"),
    ({"type": "sticker", "at": 0, "text": "Một câu dài quá nhiều chữ", "pos": [0.5, 0.2]}, "quá dài"),
    ({"type": "sticker", "at": 0, "text": "ChatGPT", "pos": [0.5, 0.2]}, "ghi công"),
    ({"type": "sticker", "at": 0, "text": "Sai!", "pos": [0.5, 0.2], "tone": "blue"}, "tone"),
    ({"type": "sticker", "at": 0, "text": "Sai!", "pos": [0.5, 0.2], "hold": 0.2}, "hold"),
])
def test_overlay_spec_rejects(ov, msg):
    with pytest.raises(S.SpecError, match=msg):
        S.validate(_ov_spec([ov]), check_files=False)


def test_overlay_bbox_of_circle_covers_drawn_path():
    import re as _re
    box = [0.3, 0.2, 0.3, 0.15]
    x0, y0, x1, y1 = S.overlay_bbox({"type": "circle", "box": box})
    nums = [float(v) for v in _re.findall(r"-?\d+\.\d", K.circle_path(box, seed=3))]
    xs, ys = nums[0::2], nums[1::2]
    assert x0 * K.W <= min(xs) and max(xs) <= x1 * K.W
    assert y0 * K.H <= min(ys) and max(ys) <= y1 * K.H


def _ov_timeline(overlays):
    lines = ["a b c d e f", "g h i j", "k l m n"]
    words = _words(lines, seg_len=3.0, gap=0.3)
    spec_scenes = [{"image": "0.jpg", "at": {"line": 0, "word": 0}},
                   {"image": "1.jpg", "at": {"line": 1, "word": 0}, "overlays": overlays},
                   {"image": "2.jpg", "at": {"line": 2, "word": 0}}]
    sched = T.schedule_scenes(spec_scenes, words, card_start=9.0, max_scene=4.5)
    return T.overlays_timeline(spec_scenes, sched, words, 9.0), sched, words


def test_overlays_timeline_resolves_seconds_cue_and_word_and_holds_to_cut():
    ovs, sched, words = _ov_timeline([
        {"type": "sticker", "text": "Sai!", "pos": [0.5, 0.2], "at": {"sec": 0.5}},
        {"type": "circle", "box": [0.3, 0.2, 0.3, 0.1], "at": {"cue": "i"}, "hold": 0.8},
        {"type": "strike", "from": [0.2, 0.3], "to": [0.8, 0.3], "at": {"line": 1, "word": 1}},
    ])
    s1 = next(x for x in sched if x["src_index"] == 1)
    by = {o["type"]: o for o in ovs}
    assert by["sticker"]["t0"] == pytest.approx(s1["t0"] + 0.5, abs=1e-3)
    assert by["sticker"]["t1"] == s1["t1"]                         # tới lần cắt kế tiếp
    i_word = next(w for w in words if w["w"] == "i")
    assert by["circle"]["t0"] == i_word["t0"] and by["circle"]["t1"] == pytest.approx(i_word["t0"] + 0.8, abs=1e-3)
    assert by["strike"]["t0"] == next(w for w in words if w["w"] == "h")["t0"]
    assert [o["t0"] for o in ovs] == sorted(o["t0"] for o in ovs)
    assert "overlays" not in s1                                    # không chép nét vẽ vào từng khung cảnh


@pytest.mark.parametrize("at", [{"sec": 2.9}, {"cue": "zzz"}, {"line": 0, "word": 1}])
def test_overlays_timeline_rejects_outside_scene(at):
    with pytest.raises(ValueError):
        _ov_timeline([{"type": "sticker", "text": "Sai!", "pos": [0.5, 0.2], "at": at}])


def test_overlay_html_is_deterministic_and_draws_on():
    ovs = [{"type": "circle", "box": [0.3, 0.2, 0.3, 0.1], "t0": 1.0, "t1": 3.0},
           {"type": "arrow", "from": [0.2, 0.75], "to": [0.6, 0.72], "t0": 1.5, "t1": 3.0},
           {"type": "strike", "from": [0.2, 0.3], "to": [0.8, 0.3], "t0": 3.0, "t1": 4.0},
           {"type": "sticker", "text": "Hoá ra…", "tone": "yellow", "pos": [0.5, 0.2], "t0": 3.2, "t1": 4.0}]
    assert K.overlay_tracks(ovs) == [8, 9, 8, 9]
    scenes = [{"t0": 0.0, "t1": 6.0, "transition": "cut", "kind": "image", "asset": "s00.jpg", "size": (1080, 1920),
               "motion": "push_in", "focus": [0.5, 0.5]}]
    kw = dict(rid="t", scenes=scenes, caps=[], labels=[], card={"question": "Q?", "a": "A", "b": "B"},
              card_start=6.0, duration=8.6, media_rel="_media/x", fonts="", overlays=ovs)
    html = K.build_html(**kw)
    assert html == K.build_html(**kw)
    assert "Math.random" not in html and "Date" not in html
    assert 'id="o0" class="ov clip" data-start="1.000" data-duration="2.000" data-track-index="8"' in html
    assert html.count('pathLength="100"') == 2 * 3 + 2           # nét + bóng; mũi tên thêm đầu
    assert f'strokeDashoffset:{K.DASH_HIDE}}}, {{strokeDashoffset:0' in html
    assert "stroke-dasharray: 101 102" in html and K.DASH_HIDE > 101   # dash nằm hẳn trước điểm đầu: không chấm đầu nét
    assert "immediateRender:false" not in html.split("#o1 .hd")[1].split(";")[0]
    assert ".hd" in html and "HOÁ RA…" in html
    assert 'xPercent:-50, yPercent:-50, scale:0' in html


def test_visual_events_and_stats():
    tl = {"card_start": 10.0,
          "scenes": [{"t0": 0.0, "transition": "cut"}, {"t0": 2.5, "transition": "whip"}, {"t0": 5.0, "transition": "cut"}],
          "overlays": [{"t0": 3.6, "type": "circle"}, {"t0": 5.05, "type": "sticker"}],
          "captions": [{"t0": 0.0, "words": [{"w": "A", "kw": True}]}, {"t0": 1.2, "words": [{"w": "B", "kw": False}]},
                       {"t0": 7.0, "words": [{"w": "C", "kw": True}]}],
          "labels": [{"t0": 0.0, "text": "X"}, {"t0": 9.9, "text": "Y"}, {"t0": 10.0, "text": "Z"}]}
    ev = Q.visual_events(tl)
    assert [e["t"] for e in ev] == [0.0, 2.5, 3.6, 5.0, 7.0, 9.9]   # gộp 5,0/5,05; bỏ ≥ thẻ kết; chụm thường không tính
    assert ev[3]["kind"] == "cut+sticker"
    two = Q.visual_events({"card_start": 5.0, "scenes": [{"t0": 1.0, "transition": "cut"}, {"t0": 1.15, "transition": "cut"}]})
    assert [e["t"] for e in two] == [1.0, 1.15]                       # cách đúng 0,15 s: không gộp
    st = Q.event_stats([e["t"] for e in ev], 10.0)
    assert st["n_events"] == 6 and st["max_gap_s"] == pytest.approx(2.9) and st["max_gap_at"] == 7.0
    assert st["events_per_s"] == 0.6
    assert Q.event_stats([], 4.0)["max_gap_s"] == 4.0


def test_motion_gate_soft_only_when_events_pass():
    ok_ev = {"n_events": 12, "max_gap_s": 1.8, "max_gap_at": 0.0, "events_per_s": 0.7}
    bad_ev = {"n_events": 3, "max_gap_s": 4.0, "max_gap_at": 0.0, "events_per_s": 0.3}
    g = _gates(motion_median=11.0, events=ok_ev)
    assert g["a_motion"].ok and g["a_motion"].warn and "CẢNH BÁO" in Q.report(list(g.values()))
    assert not _gates(motion_median=11.0, events=bad_ev)["a_motion"].ok
    assert not _gates(motion_median=5.0, events=ok_ev)["a_motion"].ok     # dưới sàn 8 px/s
    assert not _gates(motion_median=11.0, events=None)["a_motion"].ok     # timeline cũ: cổng cứng
    assert "f_events" not in _gates(events=None)


def test_gap_gate_window_and_no_music():
    assert _gates(gap_db=-18.0)["e_gap"].ok and _gates(gap_db=-32.0)["e_gap"].ok
    assert not _gates(gap_db=-17.9)["e_gap"].ok and not _gates(gap_db=-32.1)["e_gap"].ok
    assert _gates(gap_db=-110.0, has_music=False)["e_gap"].ok
    assert _gates(gap_db=None)["e_gap"].ok


def test_voice_over_music_estimate():
    # giọng cao hơn nhạc đúng 8 dB: đoạn đọc = 10·log10(10^0,8 + 1) ≈ 8,64 dB trên khe
    assert Q.voice_over_music_db(-26.0 + 8.64, -26.0) == pytest.approx(8.0, abs=0.05)
    assert Q.voice_over_music_db(-30.0, -26.0) == -99.0
    assert Q.voice_over_music_db(None, -26.0) is None


@pytest.mark.parametrize("gap,margin,sign", [(-26.0, 11.0, 0), (-17.0, 11.0, 1), (-34.0, 11.0, -1), (-26.0, 8.5, 0), (-26.0, 7.0, 1),
                                             (None, None, 0)])
def test_music_correction_direction(gap, margin, sign):
    d = A.music_correction(gap, margin)
    assert (d > 0) - (d < 0) == sign


def test_default_mix_aims_inside_window():
    assert Q.GAP_MIN_DB < A.GAP_AIM_DB < Q.GAP_MAX_DB
    assert -14.0 - A.MUSIC_UNDER_VOICE_DB == pytest.approx(A.GAP_AIM_DB, abs=2.0)   # khe ≈ −14 LUFS − độ hạ nhạc


# ------------------------------------------------------------------ vòng sửa review (7 điểm)
def test_music_correction_does_not_spend_more_than_margin():
    # bản trộn đã đạt cổng thì không chỉnh nữa (khe −31,5 / biên 10,5 từng nhảy về −26 / 5 rồi trượt)
    assert A.music_correction(-31.5, 10.5) == 0.0
    assert A.music_correction(-31.5, 9.5) == 0.0
    assert A.music_correction(-31.7, 8.3) == 0.0                       # đạt sát sàn: không hạ nhạc ra ngoài cửa sổ
    assert 0 < A.music_correction(-17.0, -99.0) <= 15.0                # nhạc lấn giọng (sentinel): hạ có chừng, ≥ sàn
    assert A.music_correction(-30.0, 5.0) == pytest.approx(1.5)        # biên hụt: hạ nhưng khe không dưới −31,5
    assert A.music_correction(-34.0, 9.0) == pytest.approx(-0.5)     # khe dưới sàn: chừa biên 0,5 dB
    assert A.music_correction(-34.0, None) < -7


def test_mix_with_gap_target_no_ping_pong_with_spans(tmp_path, monkeypatch):
    """Mô hình: khe = −14 − under, đoạn đọc RMS −21 dBFS (giọng khẽ). Bản cũ nhảy −26/−31,5 rồi kết thúc ở bản trượt."""
    state = {"under": None}
    calls = []

    def fake_mix(*, music_under_db, **kw):
        state["under"] = music_under_db
        calls.append(music_under_db)
        return {"voice_lufs": -18.0}
    monkeypatch.setattr(A, "mix", fake_mix)
    monkeypatch.setattr(A, "decode_mono", lambda p: np.zeros(10, dtype=np.float32))
    monkeypatch.setattr(A, "gap_level_db", lambda *a, **k: round(-14.0 - state["under"], 2))
    monkeypatch.setattr(A, "speech_level_db", lambda *a, **k: -21.0)
    info = A.mix_with_gap_target(gaps=[(1.0, 1.5)], whooshes=[], spans=[(0.1, 0.9), (1.6, 3.0)], voice=Path("v"),
                                 voice_delay=0.0, duration=5.0, music=Path("m.mp3"), sfx=None, out_wav=tmp_path / "o.wav")
    assert info["voice_over_music_db"] is not None and 1 <= len(calls) <= 3
    g = {x.name: x for x in Q.evaluate(motion_median=20, scene_durations=[3], title="t", lufs=-14, true_peak=-2,
                                       gap_db=info["gap_db"], voice_margin_db=info["voice_over_music_db"])}
    assert g["e_gap"].ok, info


def test_overlay_in_reframed_scene_stops_at_reframe_cut():
    lines = ["a b c d e f", "g h i j k l m n o p", "q r s t"]
    words = _words(lines, seg_len=6.0, gap=0.3)
    spec_scenes = [{"image": "0.jpg", "at": {"line": 0, "word": 0}},
                   {"image": "1.jpg", "at": {"line": 1, "word": 0},
                    "overlays": [{"type": "sticker", "text": "Sai!", "pos": [0.5, 0.2], "at": {"sec": 0.5}}]},
                   {"image": "2.jpg", "at": {"line": 2, "word": 0}}]
    sched = T.schedule_scenes(spec_scenes, words, card_start=18.0, max_scene=4.5)
    frames = [x for x in sched if x["src_index"] == 1]
    assert len(frames) == 2 and frames[1]["reframe"]
    (ov,) = T.overlays_timeline(spec_scenes, sched, words, 18.0)
    assert ov["t1"] == frames[0]["t1"]                     # tắt ở lần cắt reframe, không kéo sang khung sau
    near = round(frames[0]["t1"] - frames[0]["t0"] - 0.3, 3)
    spec_scenes[1]["overlays"][0]["at"] = {"sec": near}
    with pytest.raises(ValueError, match="< 0.5"):
        T.overlays_timeline(spec_scenes, sched, words, 18.0)


def test_overlay_exactly_min_seconds_before_end_is_accepted():
    words = [{"line": 0, "i": 0, "w": "a", "kw": False, "t0": 0.0, "t1": 0.5}]
    spec_scenes = [{"overlays": [{"type": "sticker", "text": "x", "pos": [0.5, 0.2], "at": {"sec": 0.9}}]}]
    sched = [{"src_index": 0, "t0": 0.0, "t1": 1.4}]
    (ov,) = T.overlays_timeline(spec_scenes, sched, words, 9.0)   # 1,4 − 0,5 = 0,8999… trong IEEE-754
    assert ov["t0"] == 0.9 and ov["t1"] == 1.4


def test_overlay_cue_uses_rounded_word_time_and_ignores_empty_tokens():
    words = [{"line": 0, "i": 0, "w": "trước", "kw": False, "t0": 1.0, "t1": 2.0},
             {"line": 0, "i": 1, "w": "phép", "kw": False, "t0": 2.3446, "t1": 2.6},
             {"line": 0, "i": 2, "w": "—", "kw": False, "t0": 2.6, "t1": 2.7},
             {"line": 0, "i": 3, "w": "lạ.", "kw": False, "t0": 2.7, "t1": 3.0}]
    sched = [{"src_index": 0, "t0": 0.0, "t1": 2.345}, {"src_index": 1, "t0": 2.345, "t1": 5.0}]
    spec_scenes = [{}, {"overlays": [{"type": "sticker", "text": "x", "pos": [0.5, 0.2], "at": {"cue": "phép — lạ"}}]}]
    (ov,) = T.overlays_timeline(spec_scenes, sched, words, 9.0)
    assert ov["t0"] == 2.345
    spec_scenes[1]["overlays"][0]["at"] = {"cue": "…"}
    with pytest.raises(ValueError, match="cue"):
        T.overlays_timeline(spec_scenes, sched, words, 9.0)


def test_validate_is_idempotent_with_overlays():
    s1 = S.validate(_ov_spec([
        {"type": "circle", "at": 0.4, "box": [0.3, 0.2, 0.3, 0.15]},
        {"type": "sticker", "at": {"cue": "kinh"}, "text": "Hoá ra…", "pos": [0.5, 0.3]},
        {"type": "arrow", "at": [2, 1], "from": [0.2, 0.72], "to": [0.6, 0.74]},
    ]), check_files=False)
    assert S.validate(s1, check_files=False) == s1


@pytest.mark.parametrize("ov", [
    {"type": "sticker", "at": 0, "text": "Hoá ra thật?", "pos": [0.5, 0.48]},   # thẳng thì vừa, xoay 6° thì chạm
    {"type": "strike", "at": 0, "from": [0.1, 0.51], "to": [0.9, 0.51]},         # cong + bóng chạm dải
    {"type": "sticker", "at": 0, "text": None, "pos": [0.5, 0.2]},
    {"type": "sticker", "at": 0, "text": 12, "pos": [0.5, 0.2]},
])
def test_overlay_bbox_counts_tilt_bow_and_text_type(ov):
    with pytest.raises(S.SpecError):
        S.validate(_ov_spec([ov]), check_files=False)


def test_run_qa_with_old_timeline_without_events(monkeypatch):
    tl = {"duration": 10.0, "card_start": 8.0, "gaps": [[1.0, 1.3]], "whooshes": [],
          "scenes": [{"t0": 0.0, "t1": 4.0}, {"t0": 4.0, "t1": 8.0}], "captions": [], "labels": []}
    rng = np.random.default_rng(1)
    monkeypatch.setattr(Q, "probe_frames", lambda mp4: rng.integers(0, 255, size=(5, 160, 90), dtype=np.uint8))
    monkeypatch.setattr(A, "decode_mono", lambda p: np.full(A.SR * 10, 0.03, dtype=np.float32))
    monkeypatch.setattr(A, "lufs", lambda p: -14.0)
    monkeypatch.setattr(A, "true_peak", lambda p: -2.0)
    s = S.validate(_spec(), check_files=False)
    gates, metrics = B.run_qa(s, tl, Path("x.mp4"))
    names = [g.name for g in gates]
    assert "f_events" not in names and metrics["events"] is None
    assert metrics["voice_over_music_db"] is None and metrics["n_overlays"] == 0
    tl2 = dict(tl, events=[], overlays=[], spans=[[0.1, 0.9]])
    gates2, _ = B.run_qa(s, tl2, Path("x.mp4"))
    assert "f_events" in [g.name for g in gates2]
