"""Ba khoảng trống của Long trước loạt tháng 1 (audit 17/12):

1. Cổng tràn chữ BẮT BUỘC cho Long: bridge đo tràn (dùng chung bộ đo của Short, #887) ở giữa mỗi cảnh có chữ,
   qa_gate đọc kết quả từ render.json và KHÔNG cho --approve khi có tràn / chưa đo.
2. Xoay biến thể giữa các Long: pick() trong longform.js ưu tiên biến thể ít dùng ở 3–6 Long gần nhất cùng kênh;
   biến thể thực dùng ghi vào sổ cái hình khi duyệt.
3. Nhạc nền: trùng quá ngưỡng hoặc hết bài hợp lệ thì tự chuyển nhạc tự soạn (gen), lý do ghi vào render.json.
"""
import json
import subprocess
from pathlib import Path

import pytest

import hf_batch_render as HBR
import hf_music
import hf_qa
import hyperframes_bridge as HB
import studio
from tools.long import qa_gate as Q
from tools.long import visual_ledger as VL

ROOT = Path(__file__).resolve().parents[1]
LONGFORM = ROOT / "hyperframes_short" / "compositions" / "longform.js"


# ---------------- 1. cổng tràn chữ ----------------

def _lines():
    return [
        {"sentence_id": 1, "start": 0.0, "end": 4.0, "chapter_no": 1},
        {"sentence_id": 2, "start": 4.0, "end": 9.0, "media": {"src": "a.jpg"}},
        {"sentence_id": 3, "start": 9.0, "end": 15.0, "visual": {"type": "quote"}},
        {"sentence_id": 4, "start": 15.0, "end": 60.0},
    ]


def test_overflow_code_is_shared_with_studio():
    # một bộ đo, không phải hai: studio (Short) dùng lại hàm của hf_qa
    assert studio.overflow_errors is hf_qa.overflow_errors
    assert studio.overflow_samples is hf_qa.overflow_samples


def test_long_samples_mid_of_text_scenes_paired_and_filler():
    samples = hf_qa.long_overflow_samples(_lines(), duration=60.0, every=20.0)
    ts = [s["t"] for s in samples]
    # giữa thẻ chương (2.0), giữa quote (12.0) + mốc cặp +0.12
    assert 2.0 in ts and 2.12 in ts and 12.0 in ts and 12.12 in ts
    by_t = {s["t"]: s for s in samples}
    assert by_t[12.0]["sid"] == 3 and by_t[12.0]["kind"] == "quote"
    assert by_t[2.0]["kind"] == "chương"
    # câu 4 dài 45 s không có chữ cảnh -> vẫn có mốc lấp (phụ đề / nhãn) cách <= 20 s
    assert any(15.0 < t < 60.0 for t in ts)
    assert ts == sorted(ts) and len(ts) == len(set(ts))


def test_long_samples_multi_line_visual_also_measured_late():
    # list kéo qua câu 3-4 (until): giữa câu 3 mục cuối còn đang bay vào -> thêm mốc 85% cảnh
    lines = [{"sentence_id": 3, "start": 10.0, "end": 14.0, "visual": {"type": "list"}},
             {"sentence_id": 4, "start": 14.0, "end": 20.0, "visual_cont": 3}]
    ts = {s["t"]: s for s in hf_qa.long_overflow_samples(lines)}
    assert 12.0 in ts and 18.5 in ts and ts[18.5]["sid"] == 3 and ts[18.5]["kind"] == "list"


def test_long_counts_text_clipped_in_its_box_short_gate_unchanged():
    f = lambda t: {"code": "text_box_overflow", "time": t, "text": "Giữ chữ tín", "overflow": {"right": 40}}
    assert hf_qa.overflow_errors([f(1.0), f(1.12)]) == []                       # Short: như cũ
    assert hf_qa.overflow_errors([f(1.0), f(1.12)], codes=hf_qa.LONG_OVERFLOW_CODES)


def test_long_overflow_maps_static_overflow_to_scene_with_global_time(monkeypatch):
    finding = lambda t, px: {"code": "canvas_overflow", "severity": "info", "time": t, "text": "TÂM KINH BÁT NHÃ",
                             "selector": "div.lf-quote", "overflow": {"right": px}}
    report = {"layout": {"findings": [finding(12.0, 38.0), finding(12.12, 38.0)], "samples": [1, 2, 3]}}
    monkeypatch.setattr(hf_qa, "_long_check", lambda comp, vars_path, at: report)
    rep = hf_qa.long_overflow(Path("x.html"), Path("v.json"), _lines(), seg_off=600.0)
    assert rep["ok"] is False and rep["checked"] is True
    (err,) = rep["errors"]
    assert err["t"] == 612.0 and err["sid"] == 3 and err["kind"] == "quote"
    line = hf_qa.overflow_issue_lines(rep)[0]
    assert "10:12" in line and "câu 3" in line and "quote" in line and "TÂM KINH" in line


def test_long_overflow_moving_text_passes(monkeypatch):
    f = lambda t, px: {"code": "canvas_overflow", "time": t, "text": "X", "overflow": {"right": px}}
    rep = {"layout": {"findings": [f(12.0, 90.0), f(12.12, 20.0)], "samples": [1]}}
    monkeypatch.setattr(hf_qa, "_long_check", lambda *a: rep)
    out = hf_qa.long_overflow(Path("x.html"), Path("v.json"), _lines())
    assert out["ok"] is True and out["errors"] == []


def test_long_overflow_unmeasurable_is_not_a_pass(monkeypatch):
    monkeypatch.setattr(hf_qa, "_long_check", lambda *a: {"ok": False, "error": "node chết"})
    out = hf_qa.long_overflow(Path("x.html"), Path("v.json"), _lines())
    assert out["ok"] is None and "node chết" in out["error"]
    monkeypatch.setattr(hf_qa, "_long_check", lambda *a: {"layout": {"findings": [], "samples": []}})
    assert hf_qa.long_overflow(Path("x.html"), Path("v.json"), _lines())["ok"] is None


def test_bridge_long_checks_collects_overflow_and_variants(monkeypatch):
    monkeypatch.setattr(hf_qa, "long_overflow", lambda c, v, lines, seg_off=0.0: {"ok": True, "checked": True, "seg_off": seg_off})
    monkeypatch.setattr(hf_qa, "long_variants", lambda c, v: {"chapter": {"ink": 1}})
    monkeypatch.delenv("HF_OVERFLOW", raising=False)
    got = HB.long_checks(Path("c.html"), Path("v.json"), _lines(), lane="long", seg_off=30.0)
    assert got == {"overflow": {"ok": True, "checked": True, "seg_off": 30.0}, "variants": {"chapter": {"ink": 1}}}
    assert HB.long_checks(Path("c.html"), Path("v.json"), _lines(), lane=None) == {}
    monkeypatch.setenv("HF_OVERFLOW", "0")
    assert HB.long_checks(Path("c.html"), Path("v.json"), _lines(), lane="long") == {}


def test_bridge_long_checks_variant_probe_failure_does_not_block(monkeypatch):
    monkeypatch.setattr(hf_qa, "long_overflow", lambda *a, **k: {"ok": True, "checked": True})
    def boom(*a):
        raise RuntimeError("không thấy Chrome")
    monkeypatch.setattr(hf_qa, "long_variants", boom)
    monkeypatch.delenv("HF_OVERFLOW", raising=False)
    got = HB.long_checks(Path("c.html"), Path("v.json"), _lines(), lane="long")
    assert got["overflow"]["ok"] is True and got["variants"] == {}


def test_merge_chapter_checks_shifts_sentence_ids_and_sums():
    metas = [
        (0, {"overflow": {"ok": True, "checked": True, "samples": 10, "errors": [], "fit": []},
             "variants": {"chapter": {"ink": 1}, "trans": {"wipe": 2}}}),
        (40, {"overflow": {"ok": False, "checked": True, "samples": 8, "fit": [],
                           "errors": [{"t": 612.0, "sid": 3, "kind": "quote", "text": "X", "overflow": {"right": 38}}]},
              "variants": {"trans": {"wipe": 1, "iris": 3}}}),
    ]
    got = HBR.merge_chapter_checks(metas)
    assert got["overflow"]["ok"] is False and got["overflow"]["samples"] == 18
    assert got["overflow"]["errors"][0]["sid"] == 43
    assert got["variants"] == {"chapter": {"ink": 1}, "trans": {"wipe": 3, "iris": 3}}
    # một chương chưa đo -> cả video coi như chưa đo
    got = HBR.merge_chapter_checks([(0, {"overflow": {"ok": True, "checked": True}}), (5, {})])
    assert got["overflow"]["ok"] is None


@pytest.fixture
def gate(tmp_path, monkeypatch):
    data = tmp_path / "long"
    (data / "out").mkdir(parents=True)
    monkeypatch.setattr(Q, "DATA", data)
    monkeypatch.setattr(Q, "ROOT", tmp_path)
    monkeypatch.setattr(Q, "plan_issues", lambda pid: [])
    monkeypatch.setattr(Q, "scan_stds", lambda p: [40.0] * 20)
    monkeypatch.setattr(Q, "duration_s", lambda p: 10.0)
    monkeypatch.setattr(Q, "contact_sheet", lambda *a, **k: 1)
    monkeypatch.setattr(Q, "find_row", lambda pid: {"id": pid, "series": "bud", "day": "2027-01-05"})
    monkeypatch.setattr(VL, "LEDGER", tmp_path / "visual_ledger.json")
    monkeypatch.setattr(VL, "VARIANT_LEDGER", tmp_path / "variant_ledger.json")
    (data / "out" / "L_x.mp4").write_bytes(b"mp4")
    return data / "out"


def _rj(out: Path, **kw):
    (out / "L_x.render.json").write_text(json.dumps({"ok": True, **kw}), encoding="utf-8")


def test_qa_gate_blocks_overflow_with_time_and_scene(gate):
    _rj(gate, overflow={"ok": False, "checked": True, "samples": 9, "fit": [],
                        "errors": [{"t": 754.2, "sid": 87, "kind": "list", "text": "Ba điều nên tránh", "overflow": {"right": 38}}]})
    rep = Q.run("L_x")
    assert rep["status"] == "fail"
    assert any("tràn chữ" in x and "12:34" in x and "câu 87" in x for x in rep["issues"]), rep["issues"]
    with pytest.raises(SystemExit):
        Q.approve("L_x")


def test_qa_gate_blocks_when_overflow_not_measured(gate):
    _rj(gate)
    rep = Q.run("L_x")
    assert rep["status"] == "fail" and any("chưa kiểm tràn" in x for x in rep["issues"])
    _rj(gate, overflow={"ok": None, "error": "hyperframes check hỏng"})
    rep = Q.run("L_x")
    assert rep["status"] == "fail" and any("không đo được" in x for x in rep["issues"])


def test_qa_gate_passes_clean_overflow_and_records_variants(gate, tmp_path):
    _rj(gate, overflow={"ok": True, "checked": True, "samples": 12, "errors": [], "fit": []},
        variants={"chapter": {"ink": 1}, "trans": {"wipe": 2}})
    rep = Q.run("L_x")
    assert rep["status"] == "pending_review", rep["issues"]
    Q.approve("L_x")
    led = json.loads((tmp_path / "variant_ledger.json").read_text(encoding="utf-8"))
    assert led["L_x"]["variants"] == {"chapter": {"ink": 1}, "trans": {"wipe": 2}}
    assert led["L_x"]["channel"] == "bud"


# ---------------- 2. xoay biến thể giữa các Long ----------------

NODE_PICK = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[1], 'utf8');
const m = src.match(/\/\* PICK_PURE_START \*\/([\s\S]*?)\/\* PICK_PURE_END \*\//);
if (!m) { console.error('no PICK_PURE block'); process.exit(2); }
const HF = { rng(seed) { let a = seed >>> 0; return () => { a |= 0; a = (a + 0x6D2B79F5) | 0;
  let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; },
  hashSeed(s) { let h = 2166136261; for (let i = 0; i < (s || '').length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; } };
eval(m[1]);
const LINES = [{ words: [{ w: 'Mot' }] }, { words: [{ w: 'Hai' }] }];
const run = (V, n) => { begin(LINES, V); const out = []; for (let i = 0; i < n; i++) out.push(pick('fam', ['a', 'b', 'c', 'd'])); return out; };
const res = {
  plain: run({}, 8), plain2: run({}, 8),
  hist: run({ vhist: JSON.stringify({ fam: { a: 5, b: 0, c: 3, d: 4 } }) }, 4),
  histObj: run({ vhist: { fam: { a: 5, b: 0, c: 3, d: 4 } } }, 1),
};
begin(LINES, {});
pick('fam', ['a', 'b']); pick('fam', ['a', 'b']);
variantOf('chap', { variant: 'ink' }, ['ink', 'gold']);
res.tally = tally();
process.stdout.write(JSON.stringify(res));
"""


def _node_pick() -> dict:
    res = subprocess.run(["node", "-e", NODE_PICK, str(LONGFORM)], capture_output=True, text=True, cwd=ROOT)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_pick_prefers_variants_least_used_in_recent_longs():
    r = _node_pick()
    assert r["plain"] == r["plain2"]                       # tất định
    assert sorted(r["plain"][:4]) == ["a", "b", "c", "d"]  # trong video: vẫn đi hết vòng trước khi lặp
    # lịch sử 3–6 Long gần: b chưa dùng -> b trước, rồi c (3), d (4), a (5)
    assert r["hist"] == ["b", "c", "d", "a"]
    assert r["histObj"] == ["b"]


def test_pick_tally_counts_plan_pinned_variants():
    r = _node_pick()
    assert r["tally"] == {"fam": {"a": 1, "b": 1}, "chap": {"ink": 1}}


def test_ledger_variant_history_window_same_channel(tmp_path, monkeypatch):
    monkeypatch.setattr(VL, "VARIANT_LEDGER", tmp_path / "variants.json")
    for i in range(8):
        VL.record_variants(f"L_bud_{i}", {"trans": {f"v{i}": 1, "wipe": 1}}, channel="bud", day=f"2027-01-{i + 1:02d}")
    VL.record_variants("L_fs_1", {"trans": {"iris": 9}}, channel="fs", day="2027-01-09")
    h = VL.variant_history("bud", exclude="L_bud_7", day="2027-01-08")
    assert h["trans"]["wipe"] == VL.VARIANT_WINDOW
    assert "iris" not in h["trans"] and "v7" not in h["trans"]
    assert VL.VARIANT_WINDOW == 6


def test_variant_rows_do_not_take_slots_of_visual_ledger(tmp_path, monkeypatch):
    # review #906: bản ghi chỉ-biến-thể không được chiếm chỗ recent(ch, 8) của avoid()/look_calibrate
    monkeypatch.setattr(VL, "LEDGER", tmp_path / "vl.json")
    monkeypatch.setattr(VL, "VARIANT_LEDGER", tmp_path / "variants.json")
    for i in range(10):
        VL.record_variants(f"L_v{i}", {"chapter": {"ink": 1}}, channel="bud", day=f"2027-01-{i + 1:02d}")
    assert VL.recent("bud") == [] and VL.avoid("bud")["ids"] == []
    assert not (tmp_path / "vl.json").exists()
    assert VL.variant_history("bud")["chapter"]["ink"] == VL.VARIANT_WINDOW


def test_batch_freezes_variant_history_per_long(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(VL, "variant_history", lambda ch, exclude=None, day=None, n=6: calls.append(ch) or {"t": {"a": 2}})
    row = {"id": "L_bud_9", "series": "bud", "day": "2027-01-09"}
    assert HBR.frozen_variant_history(row, tmp_path) == {"t": {"a": 2}}
    monkeypatch.setattr(VL, "variant_history", lambda *a, **k: {"t": {"b": 7}})
    assert HBR.frozen_variant_history(row, tmp_path) == {"t": {"a": 2}}   # render lại ra y hệt
    assert (tmp_path / "L_bud_9.vhist.json").exists() and calls == ["bud"]


def test_bridge_passes_variant_history_variable():
    assert HB.variant_vars({"variant_hist": {"t": {"a": 1}}}) == {"vhist": json.dumps({"t": {"a": 1}})}
    assert HB.variant_vars({}) == {}


# ---------------- 3. nhạc nền tự chuyển gen ----------------

def _fake_gen(monkeypatch):
    monkeypatch.setattr(hf_music, "gen_track", lambda series, rid, i, seconds=0, root=None: f"chunks_cache/bgm_gen/gen_{rid}_{i}.wav")
    monkeypatch.setattr(hf_music, "gen_engine", lambda name, root=None: "synth")


def _ledger(monkeypatch, d):
    monkeypatch.setattr(hf_music, "ledger", lambda: d)
    monkeypatch.setattr(hf_music, "_save", lambda x: None)


def test_pool_auto_gen_when_no_valid_track(tmp_path, monkeypatch):
    _fake_gen(monkeypatch)
    d = {}
    _ledger(monkeypatch, d)
    (tmp_path / "bgm").mkdir()
    row = {"id": "L_bud_n", "series": "bud", "day": "2027-01-05"}
    pool = hf_music.pool_for(row, tmp_path)
    assert pool and all(hf_music.is_generated(p) for p in pool)
    assert d["L_bud_n"]["source"] == "gen" and "không còn bài" in d["L_bud_n"]["auto_gen"]
    assert hf_music.auto_gen_reason("L_bud_n") == d["L_bud_n"]["auto_gen"]


def test_pool_auto_gen_when_overlap_over_threshold_and_stays_gen(tmp_path, monkeypatch):
    _fake_gen(monkeypatch)
    only = ["white_lotus.mp3", "peace_of_mind.mp3", "garden_music.mp3", "ripples.mp3"]
    d = {"L_bud_prev": {"series": "bud", "day": "2027-01-01", "pool": [f"bgm/{f}" for f in only], "used": only}}
    _ledger(monkeypatch, d)
    (tmp_path / "bgm").mkdir()
    for f in only:
        (tmp_path / "bgm" / f).write_bytes(b"")
    row = {"id": "L_bud_n", "series": "bud", "day": "2027-01-03"}
    pool = hf_music.pool_for(row, tmp_path)
    assert all(hf_music.is_generated(p) for p in pool)
    assert "trùng" in d["L_bud_n"]["auto_gen"] and "L_bud_prev" in d["L_bud_n"]["auto_gen"]
    # lần sau (render lại/trộn lại): giữ gen, không chọn lại kho
    assert hf_music.pool_for(row, tmp_path) == pool and d["L_bud_n"]["auto_gen"]


def test_pool_without_conflict_stays_catalog(tmp_path, monkeypatch):
    _fake_gen(monkeypatch)
    d = {}
    _ledger(monkeypatch, d)
    (tmp_path / "bgm").mkdir()
    for f, _ in hf_music.CATALOG["bud"]:
        (tmp_path / "bgm" / f).write_bytes(b"")
    pool = hf_music.pool_for({"id": "L_bud_n", "series": "bud", "day": "2027-01-03"}, tmp_path)
    assert all(p.startswith("bgm/") for p in pool) and "auto_gen" not in d["L_bud_n"]


def test_after_mix_audit_over_threshold_switches_to_gen(tmp_path, monkeypatch):
    _fake_gen(monkeypatch)
    (tmp_path / "uploaded.json").write_text("{}", encoding="utf-8")   # có sổ, Long chưa đăng
    monkeypatch.setattr(HBR, "LONG_UPLOADED", tmp_path / "uploaded.json")
    d = {"L_bud_prev": {"series": "bud", "day": "2027-01-01", "used": ["a.mp3", "b.mp3"]},
         "L_bud_n": {"series": "bud", "day": "2027-01-02", "pool": ["bgm/a.mp3", "bgm/b.mp3"], "used": ["a.mp3", "b.mp3"]}}
    _ledger(monkeypatch, d)
    row = {"id": "L_bud_n", "series": "bud", "day": "2027-01-02", "chapters": True}
    reason = HBR.audit_switch_gen(row)
    assert reason and "trùng" in reason
    assert d["L_bud_n"]["source"] == "gen" and d["L_bud_n"]["auto_gen"] == reason
    assert HBR.audit_switch_gen(row) is None            # đã là gen: không chuyển nữa


def test_after_mix_audit_clean_keeps_catalog(tmp_path, monkeypatch):
    (tmp_path / "uploaded.json").write_text("{}", encoding="utf-8")   # có sổ, Long chưa đăng
    monkeypatch.setattr(HBR, "LONG_UPLOADED", tmp_path / "uploaded.json")
    d = {"L_bud_prev": {"series": "bud", "day": "2027-01-01", "used": ["x.mp3"]},
         "L_bud_n": {"series": "bud", "day": "2027-01-02", "pool": ["bgm/a.mp3"], "used": ["a.mp3"]}}
    _ledger(monkeypatch, d)
    assert HBR.audit_switch_gen({"id": "L_bud_n", "series": "bud", "chapters": True}) is None
    assert "source" not in d["L_bud_n"]


def test_plan_pinned_bgm_source_gen_has_no_auto_reason(monkeypatch):
    _fake_gen(monkeypatch)
    d = {"L_fs_g": {"series": "fs", "day": "2027-01-02", "pool": [], "source": "gen", "auto_gen": "cũ"}}
    _ledger(monkeypatch, d)
    hf_music.pool_for({"id": "L_fs_g", "series": "fs", "day": "2027-01-02", "bgm_source": "gen"})
    assert d["L_fs_g"]["source"] == "gen" and hf_music.auto_gen_reason("L_fs_g") is None


# ---------------- review #906 ----------------

def test_long_overflow_has_no_dead_fit_branch_and_says_inspect(monkeypatch):
    monkeypatch.setattr(hf_qa, "_long_check", lambda *a: {"layout": {"findings": [], "samples": []}})
    out = hf_qa.long_overflow(Path("x.html"), Path("v.json"), _lines())
    assert "inspect" in out["error"] and "check " not in out["error"]
    monkeypatch.setattr(hf_qa, "_long_check", lambda *a: {"layout": {"findings": [], "samples": [1]}})
    assert "fit" not in hf_qa.long_overflow(Path("x.html"), Path("v.json"), _lines())


@pytest.mark.parametrize("meta,need", [
    ({"overflow": {"ok": True, "checked": True}}, False),
    ({"overflow": {"ok": False, "checked": True, "errors": [1]}}, False),   # tràn thật: sửa plan -> khoá đổi -> render lại
    ({"overflow": {"ok": None, "error": "timeout"}}, True),                # inspect lỗi tạm
    ({}, True),                                                            # HF_OVERFLOW=0 / chương cũ
])
def test_cached_chapter_without_valid_overflow_needs_recheck(meta, need):
    assert HBR.chapter_needs_recheck(meta) is need


def test_recheck_chapter_runs_checks_only_and_updates_meta(tmp_path, monkeypatch):
    meta = tmp_path / "ch01.render.json"
    m0 = {"ok": True, "input_sha1": "K", "media_credits": ["x"]}
    meta.write_text(json.dumps(m0), encoding="utf-8")
    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        out = json.dumps({"checks_only": True, "overflow": {"ok": True, "checked": True, "samples": 3, "errors": []},
                          "variants": {"chapter": {"ink": 1}}})
        return subprocess.CompletedProcess(cmd, 0, stdout="log\n" + out + "\n", stderr="")
    monkeypatch.setattr(HBR.subprocess, "run", fake_run)
    got = HBR.recheck_chapter(["py", "hyperframes_bridge.py"], meta, m0, env={})
    assert got["overflow"]["ok"] is True and got["variants"] == {"chapter": {"ink": 1}}
    assert got["input_sha1"] == "K" and got["media_credits"] == ["x"]          # khoá chương giữ nguyên: không render lại hình
    assert json.loads(meta.read_text(encoding="utf-8"))["overflow"]["ok"] is True
    assert "checks_only" not in json.loads(meta.read_text(encoding="utf-8"))


def test_recheck_chapter_failure_keeps_meta_unmeasured(tmp_path, monkeypatch):
    meta = tmp_path / "ch01.render.json"
    m0 = {"ok": True, "input_sha1": "K"}
    monkeypatch.setattr(HBR.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, stdout="", stderr="boom"))
    got = HBR.recheck_chapter(["py"], meta, m0, env={})
    assert got["overflow"]["ok"] is None and "boom" in got["overflow"]["error"]


def test_checks_only_cmd_marks_opts_without_touching_render_opts(tmp_path):
    side = tmp_path / "ch00.opts.json"
    side.write_text(json.dumps({"video_only": True, "seg_off": 30.0}), encoding="utf-8")
    cmd = ["py", "hyperframes_bridge.py", "--opts", str(side)]
    cmd2 = HBR.checks_only_cmd(cmd)
    opts2 = json.loads(Path(cmd2[cmd2.index("--opts") + 1]).read_text(encoding="utf-8"))
    assert opts2["checks_only"] is True and opts2["seg_off"] == 30.0
    assert json.loads(side.read_text(encoding="utf-8")).get("checks_only") is None   # opts render gốc không đổi


def test_bridge_checks_only_result():
    assert HB.checks_only_result({"checks_only": True}, {"overflow": {"ok": True}}, 12.0) == \
        {"checks_only": True, "duration_s": 12.0, "overflow": {"ok": True}}
    assert HB.checks_only_result({}, {"overflow": {"ok": True}}, 12.0) is None


def test_refresh_render_json_after_recheck(tmp_path):
    (tmp_path / "L_x.render.json").write_text(json.dumps({"ok": True, "bgm_used": ["a"], "overflow": {"ok": None}}),
                                               encoding="utf-8")
    HBR.refresh_render_checks(tmp_path, "L_x", [(0, {"overflow": {"ok": True, "checked": True, "samples": 2, "errors": []},
                                                     "variants": {"t": {"a": 1}}})])
    rj = json.loads((tmp_path / "L_x.render.json").read_text(encoding="utf-8"))
    assert rj["overflow"]["ok"] is True and rj["variants"] == {"t": {"a": 1}} and rj["bgm_used"] == ["a"]


def test_variant_history_in_chapter_key():
    row = {"id": "L", "script": ["a", "b"], "style": "ember_long", "series": "bud"}
    k0 = HBR.chapter_key(row, 0, 2, 0.0, 5.0, "looks")
    assert HBR.chapter_key(row, 0, 2, 0.0, 5.0, "looks", vhist={}) == k0       # không lịch sử: khoá như cũ
    assert HBR.chapter_key(row, 0, 2, 0.0, 5.0, "looks", vhist={"t": {"a": 1}}) != k0


def test_overflow_allow_in_plan_with_reason(gate, monkeypatch):
    _rj(gate, overflow={"ok": False, "checked": True, "samples": 9, "errors": [
        {"t": 754.2, "sid": 87, "kind": "list", "text": "Ba điều", "overflow": {"right": 38}},
        {"t": 900.0, "sid": 95, "kind": "quote", "text": "Lời kinh", "overflow": {"right": 12}}]})
    row = {"id": "L_x", "series": "bud", "overflow_allow": {"87": "chữ chạy ngang cố ý", "900s": "  "}}
    monkeypatch.setattr(Q, "find_row", lambda pid: row)
    rep = Q.run("L_x")
    assert rep["status"] == "fail"                                   # lý do rỗng không được bỏ qua (câu 95)
    assert not any("câu 87" in x for x in rep["issues"]) and any("câu 95" in x for x in rep["issues"])
    assert any("câu 87" in x and "chữ chạy ngang cố ý" in x for x in rep["overflow_allowed"])
    row["overflow_allow"]["900s"] = "trích kinh dài, đã xem tờ khung"
    rep = Q.run("L_x")
    assert rep["status"] == "pending_review" and len(rep["overflow_allowed"]) == 2


def test_overflow_allow_changes_plan_digest(monkeypatch):
    row = {"id": "L_x", "script": ["a"]}
    monkeypatch.setattr(Q, "find_row", lambda pid: row)
    base = Q.plan_digest("L_x")
    row["overflow_allow"] = {"87": "cố ý"}
    assert Q.plan_digest("L_x") != base


def test_auto_gen_skips_published_long(tmp_path, monkeypatch):
    _fake_gen(monkeypatch)
    up = tmp_path / "uploaded.json"
    up.write_text(json.dumps({"L_bud_n": "vid123"}), encoding="utf-8")
    monkeypatch.setattr(HBR, "LONG_UPLOADED", up)
    d = {"L_bud_prev": {"series": "bud", "day": "2027-01-01", "used": ["a.mp3", "b.mp3"]},
         "L_bud_n": {"series": "bud", "day": "2027-01-02", "pool": ["bgm/a.mp3", "bgm/b.mp3"], "used": ["a.mp3", "b.mp3"]}}
    _ledger(monkeypatch, d)
    assert HBR.audit_switch_gen({"id": "L_bud_n", "series": "bud", "chapters": True}) is None
    assert "source" not in d["L_bud_n"]


def test_auto_gen_only_against_earlier_videos(tmp_path, monkeypatch):
    _fake_gen(monkeypatch)
    (tmp_path / "uploaded.json").write_text("{}", encoding="utf-8")   # có sổ, Long chưa đăng
    monkeypatch.setattr(HBR, "LONG_UPLOADED", tmp_path / "uploaded.json")
    # video sau (đăng 05/01) trùng nhạc video cũ (02/01): video cũ không bị đổi
    d = {"L_bud_old": {"series": "bud", "day": "2027-01-02", "pool": ["bgm/a.mp3", "bgm/b.mp3"], "used": ["a.mp3", "b.mp3"]},
         "L_bud_new": {"series": "bud", "day": "2027-01-05", "used": ["a.mp3", "b.mp3"]}}
    _ledger(monkeypatch, d)
    assert HBR.audit_switch_gen({"id": "L_bud_old", "series": "bud", "chapters": True}) is None


def test_pool_clash_only_against_earlier_videos(tmp_path, monkeypatch):
    _fake_gen(monkeypatch)
    only = ["white_lotus.mp3", "peace_of_mind.mp3", "garden_music.mp3", "ripples.mp3"]
    d = {"L_bud_later": {"series": "bud", "day": "2027-01-09", "pool": [f"bgm/{f}" for f in only], "used": only}}
    _ledger(monkeypatch, d)
    (tmp_path / "bgm").mkdir()
    for f in only:
        (tmp_path / "bgm" / f).write_bytes(b"")
    pool = hf_music.pool_for({"id": "L_bud_n", "series": "bud", "day": "2027-01-03"}, tmp_path)
    assert all(p.startswith("bgm/") for p in pool)


def test_fitwidth_measures_legend_not_fixed_720():
    src = LONGFORM.read_text(encoding="utf-8")
    assert "fitWidth(chip, 720" not in src and "legend.clientWidth" in src


# ---------------- follow-up #906 ----------------

def test_missing_upload_ledger_counts_as_published(tmp_path, monkeypatch, capsys):
    # máy không có sổ đăng (Oracle): không biết Long đã lên kênh chưa -> coi như đã đăng, không tự đổi nhạc
    monkeypatch.setattr(HBR, "LONG_UPLOADED", tmp_path / "khong_co" / "uploaded.json")
    assert HBR.is_published("L_bud_n") is True
    assert "uploaded.json" in capsys.readouterr().out


def test_auto_gen_skipped_without_upload_ledger(tmp_path, monkeypatch):
    _fake_gen(monkeypatch)
    monkeypatch.setattr(HBR, "LONG_UPLOADED", tmp_path / "uploaded.json")
    d = {"L_bud_prev": {"series": "bud", "day": "2027-01-01", "used": ["a.mp3", "b.mp3"]},
         "L_bud_n": {"series": "bud", "day": "2027-01-02", "pool": ["bgm/a.mp3", "bgm/b.mp3"], "used": ["a.mp3", "b.mp3"]}}
    _ledger(monkeypatch, d)
    assert HBR.audit_switch_gen({"id": "L_bud_n", "series": "bud", "chapters": True}) is None
    assert "source" not in d["L_bud_n"]


def test_recheck_skipped_when_overflow_disabled(capsys):
    unmeasured = {"ok": True, "input_sha1": "K"}
    assert HBR.overflow_recheck_wanted(unmeasured, {}, "ch01") is True
    assert HBR.overflow_recheck_wanted(unmeasured, {"HF_OVERFLOW": "1"}, "ch01") is True
    assert HBR.overflow_recheck_wanted(unmeasured, {"HF_OVERFLOW": "0"}, "ch01") is False
    out = capsys.readouterr().out
    assert "HF_OVERFLOW=0" in out and "ch01" in out
    measured = {"overflow": {"ok": True, "checked": True}}
    assert HBR.overflow_recheck_wanted(measured, {}, "ch01") is False


def test_qa_gate_warns_when_plan_allows_many_overflows(gate, monkeypatch):
    errs = [{"t": 10.0 * i, "sid": i, "kind": "list", "text": f"c{i}", "overflow": {"right": 5}} for i in range(1, 8)]
    _rj(gate, overflow={"ok": False, "checked": True, "samples": 9, "errors": errs})
    row = {"id": "L_x", "series": "bud", "overflow_allow": {str(i): "cố ý" for i in range(1, 6)}}
    monkeypatch.setattr(Q, "find_row", lambda pid: row)
    rep = Q.run("L_x")
    assert not rep.get("warnings")                                   # 5 chỗ: chưa cảnh báo
    row["overflow_allow"] = {str(i): "cố ý" for i in range(1, 8)}
    rep = Q.run("L_x")
    assert rep["status"] == "pending_review"                         # cảnh báo, không chặn
    assert any("overflow_allow" in w and "7" in w for w in rep["warnings"]), rep.get("warnings")
