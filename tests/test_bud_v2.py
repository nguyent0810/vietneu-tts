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
            "lufs": -14.1, "true_peak": -1.6, "gap_db": -50.0}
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
    ({"gap_db": -39.6}, "e_gap"),
])
def test_each_gate_fails(kw, gate):
    g = _gates(**kw)
    assert not g[gate].ok
    assert sum(not x.ok for x in g.values()) == 1
    assert "LỖI" in Q.report(list(g.values()))


def test_gate_results_are_json_serialisable():
    json.dumps(Q.as_json(Q.evaluate(motion_median=np.float64(20.0), scene_durations=[np.float64(3.0)],
                                    title="t", lufs=-14.0, true_peak=-2.0, gap_db=np.float64(-50.0))))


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
                      true_peak=-2.0, gap_db=-50.0)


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
    monkeypatch.setattr(K, "prepare_clip", lambda src, dst, seconds: got.append(seconds))
    s = S.validate(_spec(), check_files=False)
    tl = {"duration": 10.6, "card_start": 8.0, "labels": [], "captions": [],
          "scenes": [{"t0": 0.0, "t1": 4.0, "transition": "cut", "clip": "a.mp4", "motion": "push_in"},
                     {"t0": 4.0, "t1": 8.0, "transition": "whip", "clip": "b.mp4", "motion": "push_in"}]}
    comp = B.compose(s, tl, hf)
    assert got == [pytest.approx(4.0 + K.WHIP_S), pytest.approx(6.6)]
    html = comp.read_text(encoding="utf-8")
    assert '<video id="s0" class="scene clip"' in html and 'data-duration="6.600"' in html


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


def test_mix_with_gap_target_lowers_music_until_quiet(tmp_path, monkeypatch):
    calls = []

    def fake_mix(*, music_under_db, **kw):
        calls.append(music_under_db)
        return {"voice_lufs": -18.0}
    levels = iter([-38.0, -44.0, -50.0])
    monkeypatch.setattr(A, "mix", fake_mix)
    monkeypatch.setattr(A, "decode_mono", lambda p: np.zeros(10, dtype=np.float32))
    monkeypatch.setattr(A, "gap_level_db", lambda *a, **k: next(levels))
    info = A.mix_with_gap_target(gaps=[(1.0, 1.5)], whooshes=[], voice=Path("v"), voice_delay=0.0, duration=5.0,
                                 music=Path("m.mp3"), sfx=None, out_wav=tmp_path / "o.wav")
    assert info["gap_db"] == -50.0
    assert calls[0] < calls[1] < calls[2]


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
