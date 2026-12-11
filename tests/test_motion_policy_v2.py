"""Chuyển động Long v2 cho BUD/FS (hf_motion_v2, port creator_v2 #675/#680/#728): bộ chọn chuyển cảnh,
đóng dấu plan mới, plan cũ không đổi, letterbox PHỎNG DỰNG, JS gác theo biến mp."""
import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import hf_batch_render as HBR  # noqa: E402
import hf_motion_v2 as MV  # noqa: E402

COMP = ROOT / "hyperframes_short" / "compositions"


def ln(i, start, **kw):
    return {"sentence_id": i, "start": float(start), "end": float(start) + 3.8, "words": [], "key_parts": [], **kw}


def cine_ln(i, start, text="", src=None, w=1920, h=1080, **kw):
    words = [{"w": t} for t in text.split()]
    m = {"layout": "full", "src": src or f"assets/img{i}.png", "w": w, "h": h, "cine": {"cam": "push_in", "transition_in": "cut"}}
    return ln(i, start, words=words, media=m, **kw)


def plain(n=150, step=6.0):
    return [cine_ln(k + 1, k * step) for k in range(n)]


# ---------- bộ chọn chuyển cảnh ----------

def test_default_is_cut_and_effects_are_spaced():
    lines = plain(150)                       # 900 s, toàn ảnh cine cùng bố cục
    st = MV.plan_transitions(lines, {})
    trs = [(l["start"], l["media"]["cine"]["transition_in"]) for l in lines[1:]]
    fx = [t for t, n in trs if n != "cut"]
    assert sum(1 for _, n in trs if n == "cut") > 100          # đa số cắt thẳng
    assert all(b - a >= MV.FX_GAP for a, b in zip(fx, fx[1:]))  # không hiệu ứng nào dồn dưới 20 s
    assert not any(n == "flash_white" for _, n in trs)          # không câu đỉnh -> không flash
    assert st["flash_white"] == 0 and st["cut"] > 100


def test_flash_only_after_shock_and_max_one_per_180s():
    lines = plain(150)
    for k in range(10, 150, 12):             # thẻ hỏi đều đặn đứng trước ảnh
        lines[k] = ln(k + 1, lines[k]["start"], visual={"type": "ask", "text": "?"})
    MV.plan_transitions(lines, {})
    flashes = [l["start"] for l in lines if (l.get("media") or {}).get("cine", {}).get("transition_in") == "flash_white"]
    assert flashes
    assert all(b - a >= MV.FLASH_GAP for a, b in zip(flashes, flashes[1:]))
    for l in lines:                          # mọi flash đứng ngay sau thẻ hỏi
        if (l.get("media") or {}).get("cine", {}).get("transition_in") == "flash_white":
            prev = lines[lines.index(l) - 1]
            assert prev["visual"]["type"] == "ask"


def test_shock_flag_on_media_spec():
    lines = [cine_ln(1, 0), cine_ln(2, 200)]
    MV.plan_transitions(lines, {"2": {"kind": "local", "shock": True}})
    assert lines[1]["media"]["cine"]["transition_in"] == "flash_white"


def test_light_leak_on_year_change_and_dissolve_same_layout():
    lines = [cine_ln(1, 0, "Năm 1995 ngôi chùa"), cine_ln(2, 40, "Đến năm 2003 mọi thứ"), cine_ln(3, 80, "Cảnh sau")]
    MV.plan_transitions(lines, {})
    assert lines[1]["media"]["cine"]["transition_in"] == "light_leak"
    assert lines[2]["media"]["cine"]["transition_in"] == "match_dissolve"


def test_dissolve_needs_same_orientation():
    lines = [cine_ln(1, 0), cine_ln(2, 40, w=800, h=1200)]
    MV.plan_transitions(lines, {})
    assert lines[1]["media"]["cine"]["transition_in"] in ("dip_black", "whip")   # khác chiều -> chuyển mềm thường


def test_handwritten_transition_is_kept():
    lines = [cine_ln(1, 0), cine_ln(2, 100), cine_ln(3, 200)]
    lines[1]["media"]["cine"]["transition_in"] = "whip"
    media = {"2": {"cine": {"cam": "pan_left", "transition_in": "whip"}}, "3": {"transition_in": "cut"}}
    MV.plan_transitions(lines, media)
    assert lines[1]["media"]["cine"]["transition_in"] == "whip"
    assert lines[2]["media"]["cine"]["transition_in"] == "cut"


def test_generic_scenes_get_fx_only_when_spaced_and_chapters_count():
    lines = [ln(k + 1, k * 4.0) for k in range(30)]      # thẻ chữ mỗi 4 s
    lines[15]["chapter_no"] = 2
    MV.plan_transitions(lines, {})
    fx = [l["start"] for l in lines[1:] if l.get("tr") == "fx"]
    assert lines[15]["tr"] == "fx"
    assert sum(1 for l in lines[1:] if l.get("tr") == "cut") >= 20
    others = [t for t in fx if t != lines[15]["start"]]
    assert all(b - a >= MV.SOFT_GAP for a, b in zip(others, others[1:]))
    # visual ghi transition_in thì luôn được hiệu ứng
    forced = [ln(1, 0), ln(2, 4, visual={"type": "list", "transition_in": "iris"})]
    MV.plan_transitions(forced, {})
    assert forced[1]["tr"] == "fx"


def test_continuations_are_not_scene_changes():
    lines = [cine_ln(1, 0), ln(2, 4, media_cont=1), ln(3, 8, media_cont=1)]
    st = MV.plan_transitions(lines, {})
    assert st["scenes"] == 0 and "tr" not in lines[1] and "tr" not in lines[2]


def test_deterministic():
    a, b = plain(60), plain(60)
    MV.plan_transitions(a, {}, seed="L_x")
    MV.plan_transitions(b, {}, seed="L_x")
    assert a == b


# ---------- letterbox ----------

def test_letterbox_detection():
    assert MV.is_reenactment({"label": "PHỎNG DỰNG"})
    assert MV.is_reenactment({"tag": "Phỏng dựng · thế kỷ 5"})
    assert not MV.is_reenactment({"label": "ẢNH MINH HOẠ"})
    assert not MV.is_reenactment({})
    assert MV.is_reenactment({"letterbox": True})
    assert not MV.is_reenactment({"label": "PHỎNG DỰNG", "letterbox": False})


def test_apply_letterbox_marks_media_lines_only():
    lines = [cine_ln(1, 0), cine_ln(2, 4), ln(3, 8, media_cont=2)]
    n = MV.apply_letterbox(lines, {"2": {"label": "PHỎNG DỰNG"}})
    assert n == 1 and lines[1]["media"]["lb"] is True and lines[1]["media"]["lb_label"] == "PHỎNG DỰNG"
    assert "lb" not in lines[0]["media"]


# ---------- gác plan: mới đóng dấu, cũ không đổi ----------

def _fresh(**kw):
    return {"id": "L_fs_new", "lane": "long", "series": "fs", "style": "studio_long", "script": ["Một câu."],
            "tts": {"voice": "Thái Sơn", "style": "doc_truyen", "tempo": 0.96}, "sound": {"reverb": 0.0}, **kw}


def test_new_long_plan_stamped_v2_old_kept():
    assert HBR.wire_plan_row(_fresh(), legacy=False)["motion_policy"] == "v2"
    assert HBR.wire_plan_row(_fresh(motion_policy="v1"), legacy=False)["motion_policy"] == "v1"
    old = {"id": "L_bud_old", "lane": "long", "style": "inkwash_long", "series": "bud", "script": ["Lời."],
           "tts": {"voice": "Binh", "engine": "standard", "tempo": 0.91}, "sound": {"reverb": 0.045}}
    assert "motion_policy" not in HBR.wire_plan_row(copy.deepcopy(old))
    assert "motion_policy" not in HBR.wire_plan_row(_fresh(legacy=True))
    assert "motion_policy" not in HBR.wire_plan_row({"id": "S", "series": "bud", "script": ["Câu."]}, legacy=False)
    assert "motion_policy" not in HBR.wire_plan_row(_fresh(), legacy=False, force=True)


def test_existing_row_on_disk_not_stamped(tmp_path):
    plan = tmp_path / "plan_x.json"
    old = _fresh(id="L_on_disk")
    plan.write_text(json.dumps([old], ensure_ascii=False), encoding="utf-8")
    HBR.save_plan_rows(plan, [copy.deepcopy(old)])
    saved = json.loads(plan.read_text(encoding="utf-8"))
    assert "motion_policy" not in saved[0]


def test_chapter_key_unchanged_without_key_and_changes_with_it(monkeypatch):
    monkeypatch.setattr(HBR, "_engine_sig", lambda: "x")
    row = {"id": "L", "script": ["a", "b"], "style": "laban_long", "series": "fs"}
    base = HBR.chapter_key(row, 0, 2, 0.0, 8.0, "draft")
    assert HBR.chapter_key(dict(row), 0, 2, 0.0, 8.0, "draft") == base
    assert HBR.chapter_key(dict(row, motion_policy="v2"), 0, 2, 0.0, 8.0, "draft") != base


# ---------- JS: chỉ chạy khi biến mp = v2, tất định ----------

def test_js_gated_and_deterministic():
    js = (COMP / "longform.js").read_text(encoding="utf-8")
    eng = (COMP / "engine.js").read_text(encoding="utf-8")
    assert 'V.mp === "v2"' in eng and "LONG.motion2" in eng
    start = js.index("function motion2(")
    body = js[start:js.index("window.HF_LONG =", start)]
    assert '"#kicker-row", "#badge"' in body and "HUD_HOLD = 4.5" in js and "scaleY" in body
    assert not re.search(r"Math\.random|Date\.now|setTimeout|requestAnimationFrame|fetch\(", body)
    # mọi tween động trong motion2 không vẽ sớm lúc dựng
    for m in re.finditer(r"tl\.fromTo\([^;]*\);", body):
        assert "immediateRender: false" in m.group(0), m.group(0)
    assert 'inTr === "light_leak"' in js and "ctx.V.mp === \"v2\"" in js
    css = (COMP / "longform.css").read_text(encoding="utf-8")
    assert ".lf-lbx" in css and ".lf-cine-trans-leak" in css


def test_bridge_accepts_light_leak():
    import hyperframes_bridge as HB
    assert "light_leak" in HB.CINE_TRANSITIONS
    assert HB.parse_cine({"cam": "push_in", "transition_in": "light_leak"})["transition_in"] == "light_leak"


# ---------- vòng sửa review (7 điểm) ----------

def test_tag_label_not_shown_twice():
    lines = [cine_ln(1, 0)]
    lines[0]["media"]["tag"] = "PHỎNG DỰNG"
    MV.apply_letterbox(lines, {"1": {"tag": "PHỎNG DỰNG"}})
    assert lines[0]["media"]["lb_label"] == "PHỎNG DỰNG" and "tag" not in lines[0]["media"]
    other = [cine_ln(1, 0)]
    other[0]["media"]["tag"] = "TƯỢNG NGỌC · THE MET"
    MV.apply_letterbox(other, {"1": {"tag": "TƯỢNG NGỌC · THE MET", "label": "PHỎNG DỰNG"}})
    assert other[0]["media"]["tag"] == "TƯỢNG NGỌC · THE MET"     # thẻ khác nội dung giữ nguyên


def test_flash_budget_across_chapters_and_not_after_chapter_card():
    starts = [k * 6.0 for k in range(60)]
    visuals = {"10": {"type": "ask"}, "30": {"type": "ask", "until": 31}}
    media = {"11": {"kind": "local", "cine": {}}, "32": {"kind": "local", "cine": {}}}
    assert MV.flash_slots([""] * 60, visuals, media, starts) == [11]          # 32 cách 11 chỉ 126 s
    assert MV.flash_slots([""] * 60, visuals, media, [k * 10.0 for k in range(60)]) == [11, 32]
    row = {"motion_policy": "v2", "script": [""] * 60, "visuals": visuals, "media": media}
    sl = HBR.motion_flash_slots(row, [{"start": t} for t in starts])
    # chương sau (câu 25..60) nhận danh sách rỗng -> bridge không flash dù ngay sau thẻ hỏi
    assert HBR.motion_chapter_opts(row, sl, 24, 60) == {"motion_policy": "v2", "mv2_flash": []}
    assert HBR.motion_chapter_opts(row, sl, 0, 24) == {"motion_policy": "v2", "mv2_flash": [11]}
    assert HBR.motion_chapter_opts({}, sl, 0, 24) == {} and HBR.motion_flash_slots({}, []) is None
    ok = [ln(1, 0), ln(2, 24, visual={"type": "ask"}), cine_ln(3, 28)]
    MV.plan_transitions(ok, {}, flash_ok=[3])
    assert ok[2]["media"]["cine"]["transition_in"] == "flash_white"
    blocked = [ln(1, 0), ln(2, 24, visual={"type": "ask"}), cine_ln(3, 28)]
    MV.plan_transitions(blocked, {}, flash_ok=[])
    assert blocked[2]["media"]["cine"]["transition_in"] != "flash_white"
    after_card = [ln(1, 0, chapter_no=2), ln(2, 4, visual={"type": "ask"}), cine_ln(3, 8)]
    MV.plan_transitions(after_card, {})
    assert after_card[2]["media"]["cine"]["transition_in"] != "flash_white"   # < 20 s sau thẻ chương


def test_handwritten_visual_cut_stays_cut():
    lines = [ln(1, 0), ln(2, 40, visual={"type": "list", "transition_in": "cut"}),
             ln(3, 80, visual={"type": "list", "transition_in": "none"}), ln(4, 120, visual={"type": "list", "transition_in": "zoom"})]
    st = MV.plan_transitions(lines, {})
    assert [x["tr"] for x in lines[1:]] == ["cut", "cut", "fx"] and st["fixed"] == 3


def test_media_cont_after_overlay_ask_is_a_scene_change():
    lines = [cine_ln(1, 0), ln(2, 200, media_cont=1, visual={"type": "ask"}), ln(3, 204, media_cont=1), cine_ln(4, 208)]
    MV.plan_transitions(lines, {})
    assert "tr" in lines[2]                                   # engine.js chuyển cảnh ở đây (cảnh trước có visual)
    assert lines[3]["media"]["cine"]["transition_in"] != "flash_white"   # không còn "ngay sau ask"


def test_base_render_opts_forwards_key_only_when_present():
    assert HBR.base_render_opts({"motion_policy": "v2", "wordts": True}) == {"motion_policy": "v2", "wordts": True}
    assert "motion_policy" not in HBR.base_render_opts({"wordts": True})
    src = Path(HBR.__file__).read_text(encoding="utf-8")
    body = src[src.index("def render_one("):src.index("def ", src.index("def render_one(") + 10)]
    assert "opts = base_render_opts(row)" in body


def test_render_chapters_forwards_motion_opts(tmp_path, monkeypatch):
    import types
    import numpy as np
    import soundfile
    seen = []
    row = {"id": "Lx", "script": ["**Chương**", "Câu một.", "Câu hai."], "lane": "long", "series": "fs", "style": "laban_long"}
    wav = tmp_path / "Lx.wav"
    wav.with_suffix(".json").write_text(json.dumps({"segments": [{"start": 0, "end": 1}, {"start": 1, "end": 2},
                                                                  {"start": 2, "end": 3}], "duration_s": 3}), encoding="utf-8")
    monkeypatch.setattr(soundfile, "read", lambda *a, **kw: (np.zeros(48000 * 3, dtype="float32"), 48000))
    for name, fn in (("_cut_aligned_segments", lambda r, s, w: s), ("layout_v2_choices", lambda *a: None),
                     ("chapter_spans", lambda *a, **kw: [(0, 3, 0.0, 3.0)]), ("pacing", lambda *a: ({}, [])),
                     ("visual_mix_check", lambda *a: []), ("classify_mp4", lambda p: "missing")):
        monkeypatch.setattr(HBR, name, fn)

    def fake_run(cmd, *a, **kw):
        seen.append(json.loads(Path(cmd[cmd.index("--opts") + 1]).read_text(encoding="utf-8")))
        return types.SimpleNamespace(returncode=1, stdout="", stderr="stop")
    monkeypatch.setattr(HBR.subprocess, "run", fake_run)
    HBR.render_chapters(dict(row), tmp_path, "draft", tmp_path / "Lx.txt", wav, "")
    HBR.render_chapters(dict(row, motion_policy="v2"), tmp_path, "draft", tmp_path / "Lx.txt", wav, "")
    assert "motion_policy" not in seen[0] and "mv2_flash" not in seen[0]
    assert seen[1]["motion_policy"] == "v2" and seen[1]["mv2_flash"] == []


def _prepare(tmp_path, opts):
    import hyperframes_bridge as HB
    txt = tmp_path / "s.txt"
    txt.write_text("Câu một năm 1995.\nCâu hai.\n", encoding="utf-8")
    wav = tmp_path / "s.wav"
    wav.write_bytes(b"")
    wav.with_suffix(".json").write_text(json.dumps({"duration_s": 8.0, "segments": [
        {"start": 0.0, "end": 3.8, "text": "Câu một năm 1995."}, {"start": 4.0, "end": 7.8, "text": "Câu hai."}]}), encoding="utf-8")
    res = HB.render(txt, wav, "fs", tmp_path / "s.mp4", style="laban_long", footer="x", opts={**opts, "prepare_only": True})
    v = json.loads(Path(res["variables"]).read_text(encoding="utf-8"))
    html = Path(res["composition"]).read_text(encoding="utf-8")
    Path(res["variables"]).unlink()
    Path(res["composition"]).unlink()
    return v, html


def test_prepare_only_with_and_without_key(tmp_path):
    old, h_old = _prepare(tmp_path, {})
    new, h_new = _prepare(tmp_path, {"motion_policy": "v2"})
    assert "mp" not in old and new["mp"] == "v2" and h_old == h_new
    lo, ln_ = json.loads(old["lines"]), json.loads(new["lines"])
    assert all("tr" not in x for x in lo)                     # plan cũ: lines y nguyên
    assert ln_[1]["tr"] in ("cut", "fx")
    assert {k: v for k, v in new.items() if k not in ("mp", "lines")} == {k: v for k, v in old.items() if k != "lines"}


def _run_motion2(lines, V, dur):
    """Chạy motion2 (trích từ longform.js) trong node với tl giả: trả [kind, target, at, duration, vars]."""
    import shutil
    import subprocess
    import pytest
    if not shutil.which("node"):
        pytest.skip("không có node")
    js = (COMP / "longform.js").read_text(encoding="utf-8")
    src = js[js.index("  const HUD_HOLD = 4.5"):js.index("  window.HF_LONG = PORTRAIT")]
    code = r"""
const calls = [];
const tgt = (x) => Array.isArray(x) ? x.map((e) => e.id || e.cls).join("+") : (x.id || x.cls);
const tl = { set: (t, v, at) => calls.push(["set", tgt(t), at, 0, JSON.stringify(v)]),
             fromTo: (t, a, b, at) => calls.push(["fromTo", tgt(t), at, b.duration, JSON.stringify(b)]) };
const mk = (id) => ({ id, cls: "", children: [], style: {}, appendChild(c) { this.children.push(c); } });
const nodes = { "#kicker-row": mk("kicker"), "#badge": mk("badge"), capzone: mk("capzone") };
global.document = { querySelector: (q) => nodes[q], getElementById: (id) => nodes[id] || null };
global.getComputedStyle = () => ({ bottom: "64px" });
const el = (t, c) => { const n = mk(""); n.cls = c; return n; };
const root = { insertBefore() {} };
""" + src.replace('["#kicker-row", "#badge"].filter((q) => document.querySelector(q))',
                  '["#kicker-row", "#badge"].map((q) => document.querySelector(q))') + f"""
motion2(tl, {dur}, {{ LINES: {json.dumps(lines)}, root, V: {json.dumps(V)} }});
console.log(JSON.stringify(calls));
"""
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_hud_chapter_render_starts_hidden_no_flicker():
    lines = [{"sentence_id": 1, "start": 0.3, "chapter_no": 2}, {"sentence_id": 2, "start": 4.0}]
    calls = [c for c in _run_motion2(lines, {"seg_off": 120}, 60) if "kicker" in c[1]]
    assert calls[0][:3] == ["set", "kicker+badge", 0] and "opacity(0)" in calls[0][4]
    assert [c[2] for c in calls if c[0] == "fromTo" and "opacity(1)" in c[4]] == [0.3]   # hiện một lần, đúng thẻ chương
    assert not any(c[0] == "fromTo" and c[2] == 0 for c in calls)
    single = [c for c in _run_motion2([{"sentence_id": 1, "start": 0.0}, {"sentence_id": 2, "start": 3.0, "chapter_no": 2}],
                                      {"seg_off": 0}, 60) if "kicker" in c[1]]
    assert "opacity(1)" in single[0][4]
    assert not any(c[0] == "fromTo" and "opacity(1)" in c[4] for c in single)   # chưa ẩn thì không bật lại
    assert [c[2] for c in single if c[0] == "fromTo"] == [7.5]


def test_letterbox_tweens_never_overlap():
    lb = {"lb": True, "lb_label": "PHỎNG DỰNG"}
    lines = [{"sentence_id": 1, "start": 0.0}, {"sentence_id": 2, "start": 5.0, "media": lb},
             {"sentence_id": 3, "start": 5.6}, {"sentence_id": 4, "start": 6.0, "media": lb},   # hở 0,4 s -> gộp
             {"sentence_id": 5, "start": 6.5}, {"sentence_id": 6, "start": 9.0, "media": lb},   # chuỗi ngắn 0,8 s
             {"sentence_id": 7, "start": 9.8}]
    calls = [c for c in _run_motion2(lines, {}, 30) if c[0] == "fromTo" and "kicker" not in c[1]]
    by = {}
    for _, t, at, d, _v in calls:
        by.setdefault(t, []).append((at, at + d))
    for t, spans in by.items():
        spans.sort()
        assert all(b0 >= a1 - 1e-9 for (_, a1), (b0, _) in zip(spans, spans[1:])), (t, spans)
    assert len(by["t+b"]) == 4                                # 2 chuỗi sau khi gộp: mở + đóng mỗi chuỗi


def test_letterbox_open_at_zero_single_state():
    """Chuỗi letterbox mở ngay t=0: chỉ một trạng thái ở mốc 0 cho mỗi phần tử (không set trái ngược cùng mốc)."""
    lb = {"lb": True, "lb_label": "PHỎNG DỰNG"}
    lines = [{"sentence_id": 1, "start": 0.0, "media": lb}, {"sentence_id": 2, "start": 4.0}]
    sets0 = [c for c in _run_motion2(lines, {}, 20) if c[0] == "set" and c[2] == 0 and "kicker" not in c[1]]
    by = {}
    for _, t, _at, _d, v in sets0:
        by.setdefault(t, []).append(v)
    assert by and all(len(v) == 1 for v in by.values()), by
    assert "scaleY\":1" in by["t+b"][0]


def test_flash_slots_skip_ineligible_and_respect_manual_and_chapters():
    starts = [k * 6.0 for k in range(80)]
    script = [""] * 80
    script[0] = "**Chương một**"
    # ask ở câu 1 -> câu 2 (6 s sau thẻ chương < 20 s): không được, không ăn ngân sách của câu 22
    visuals = {"1": {"type": "ask"}, "21": {"type": "ask"}, "41": {"type": "ask"}}
    media = {"2": {"kind": "local", "cine": {}}, "22": {"kind": "local", "cine": {}}, "42": {"kind": "local", "cine": {}}}
    assert MV.flash_slots(script, visuals, media, starts) == [22]
    # ứng viên là clip / pan / chuyển cảnh ghi tay / layout khung: không ăn ngân sách
    for bad in ({"kind": "pdvideo"}, {"kind": "local", "path": "x.mp4"}, {"kind": "local", "pan": {"dir": "l"}},
                {"kind": "local", "transition_in": "cut"}, {"kind": "local", "layout": "polaroid"}):
        m = dict(media, **{"22": bad})
        assert MV.flash_slots(script, visuals, m, [k * 10.0 for k in range(80)]) == [42], bad
    # flash ghi tay ở câu 30 (174 s) chặn flash tự động trong vòng 180 s
    m = dict(media, **{"30": {"kind": "local", "cine": {"transition_in": "flash_white"}}})
    assert MV.flash_slots(script, visuals, m, starts) == []


def test_flash_slots_follow_layout_v2_choices():
    """Plan layout v2: ảnh bị gán khung/depth/pan (cine None) không ăn ngân sách flash của ảnh full+cine kế tiếp."""
    starts = [k * 10.0 for k in range(40)]
    visuals = {"10": {"type": "ask"}, "20": {"type": "ask"}}
    media = {"11": {"kind": "local"}, "21": {"kind": "local"}}
    for bad in ({"layout": "polaroid", "cine": None}, {"layout": "depth", "cine": None},
                {"layout": "full", "cine": None, "pan": {"dir": "l"}}):
        chosen = {11: bad, 21: {"layout": "full", "cine": {"cam": "push_in"}}}
        assert MV.flash_slots([""] * 40, visuals, media, starts, layout_chosen=chosen) == [21], bad
    # không có map (plan cũ): chỉ ảnh có cine ghi tay
    assert MV.flash_slots([""] * 40, visuals, media, starts) == []
    assert MV.flash_slots([""] * 40, visuals, dict(media, **{"21": {"kind": "local", "cine": {}}}), starts) == [21]


def test_plan_transitions_no_auto_flash_near_later_manual_flash():
    lines = [{"sentence_id": 1, "start": 0.0, "visual": {"type": "ask"}},
             {"sentence_id": 2, "start": 54.0, "media": {"src": "a.jpg", "cine": {"transition_in": "cut"}}},
             {"sentence_id": 3, "start": 120.0, "media": {"src": "b.jpg", "cine": {"transition_in": "flash_white"}}}]
    media = {"3": {"kind": "local", "cine": {"transition_in": "flash_white"}}}
    MV.plan_transitions(lines, media)
    assert lines[1]["media"]["cine"]["transition_in"] != "flash_white"
    assert lines[2]["media"]["cine"]["transition_in"] == "flash_white"
