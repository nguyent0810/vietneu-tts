"""PR6: cổng đo được (bảng 2.8) + sổ cái hình. Test đỏ trước khi viết code."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.test_shotlist import FACT, SCRIPT, row  # noqa: E402
from tools.long import media_plan as M, shotlist as S  # noqa: E402
from tools.long import visual_gates as G  # noqa: E402
from tools.long import visual_ledger as VL  # noqa: E402

REL = "output/cl_staging/long/research/ai_media/fs_t/"


@pytest.fixture
def env(tmp_path, monkeypatch):
    data = tmp_path / "output/cl_staging/long"
    (data / "research/ai_media/fs_t").mkdir(parents=True); (data / "out").mkdir(); (data / "shotlist").mkdir()
    monkeypatch.setattr(M, "ROOT", tmp_path); monkeypatch.setattr(M, "DATA", data); monkeypatch.setattr(M, "GROK", tmp_path / "grok")
    monkeypatch.setattr(VL, "LEDGER", data / "visual_ledger.json")
    monkeypatch.setattr(G, "DATA", data)
    return tmp_path, data


def _img(root, name, color):
    p = root / REL / f"{name}.png"; Image.new("RGB", (32, 18), color).save(p); return f"{REL}{name}.png"


def test_gates_levels_on_fixture(env):
    root, data = env
    r = row(); sl = S.build(r, FACT)
    # ảnh beat: hai ảnh giống hệt ở hai câu liền -> dHash chặn; thẻ chương không nền -> chặn; câu factpack vai CHAR -> chặn
    r["media"] = {"1": {"kind": "local", "path": _img(root, "ai_b001", (10, 10, 10)), "role": "ESTAB"},
                  "2": {"kind": "local", "path": _img(root, "ai_b002", (10, 10, 10)), "role": "CHAR"}}
    bad = {**sl, "beats": [dict(b) for b in sl["beats"]]}
    fact_beat = next(b for b in bad["beats"] if b["fact_terms"]); fact_beat["role"] = "CHAR"
    for b in bad["beats"][:6]:
        b["role"] = "CHAR"                                   # run > 4 cùng vai
    out = G.gates(r, bad)
    codes = {(lvl, code) for lvl, code, _ in out}
    assert ("block", "anh_lap_ke") in codes
    assert ("block", "fact_char") in codes
    assert ("block", "chuong_chu_tran") in codes
    assert ("block", "vai_run") in codes
    assert ("warn", "shotlist_lech") not in codes            # script chưa đổi
    r["script"][0] += " thêm chữ"
    assert ("block", "shotlist_lech") in {(l, c) for l, c, _ in G.gates(r, bad)}
    assert G.block_issues(r, bad) and all(x.split(":")[0] for x in G.block_issues(r, bad))


def test_gates_warn_only_and_report(env):
    r = row(); sl = S.build(r, FACT)
    out = G.gates(r, sl)
    assert all(lvl in ("warn", "block") for lvl, _, _ in out)
    lines = G.report(r, sl)
    assert any("vai" in x.lower() for x in lines)


def test_qa_gate_blocks_only_with_shotlist(env, monkeypatch):
    root, data = env
    sys.path.insert(0, str(ROOT))
    import importlib
    Q = importlib.import_module("tools.long.qa_gate")
    monkeypatch.setattr(Q, "DATA", data); monkeypatch.setattr(Q, "ROOT", root)
    r = row(); r["media"] = {}
    (data / "plan_L_fs_test.json").write_text(json.dumps([r], ensure_ascii=False), encoding="utf-8")
    assert Q.shotlist_digest("L_fs_test") is None
    base = Q.plan_issues("L_fs_test")                        # plan cũ: như cũ (không chặn thêm)
    sl = S.build(r, FACT); S.write(sl, data)
    assert Q.shotlist_digest("L_fs_test")
    with_sl = Q.plan_issues("L_fs_test")
    assert len(with_sl) > len(base) and any(x.startswith("chuong_chu_tran") or x.startswith("vai_") or x.startswith("fact_") or x.startswith("prompt") for x in with_sl)
    # approve: shotlist đổi sau QA -> dừng; không đổi -> ghi sổ
    rep = {"id": "L_fs_test", "status": "pending_review", "mp4_sha256": "m", "plan_sha256": Q.plan_digest("L_fs_test"),
           "shotlist_sha1": Q.shotlist_digest("L_fs_test"), "issues": []}
    Q.qa_path("L_fs_test").write_text(json.dumps(rep), encoding="utf-8")
    monkeypatch.setattr(Q, "mp4_digest", lambda _p: "m")
    out = Q.approve("L_fs_test")
    assert out["approved"] and VL.ledger().get("L_fs_test", {}).get("channel") == "fs"
    sl["bible"]["world"] = "khác"; S.write(sl, data)
    rep["status"] = "pending_review"; Q.qa_path("L_fs_test").write_text(json.dumps(rep), encoding="utf-8")
    with pytest.raises(SystemExit):
        Q.approve("L_fs_test")


def test_lint_hook_warns_only_with_shotlist(env):
    root, data = env
    import long_script_lint as L
    r = {**row(), "day": "2026-11-30"}
    assert L.shotlist_gate_warnings(r) == []
    S.write(S.build(r, FACT), data)
    out = L.shotlist_gate_warnings(r)
    assert out and all(isinstance(c, str) and isinstance(m, str) for c, m in out)


def test_ledger_record_recent_avoid_and_shotlist_rotation(env):
    root, data = env
    for i in range(5):
        r = {**row(), "id": f"L_fs_{i}", "day": f"2026-11-{20 + i:02d}"}
        sl = S.build(r, FACT)
        r["media"] = {"4": {"kind": "image", "provider": "pexels", "query": "wall calendar close up", "mix_auto": True, "role": "PLACE"},
                      "9": {"kind": "video", "provider": "pexels", "query": f"q{i}", "mix_auto": True, "role": "SYMBOL", "pexels_id": 1000 + i}}
        VL.record(r["id"], r, sl, channel="fs", day=r["day"])
    led = VL.ledger()
    assert len(led) == 5 and all(v["channel"] == "fs" for v in led.values())
    recent = VL.recent("fs", n=8)
    assert len(recent) == 5
    av = VL.avoid("fs")
    assert "wall calendar close up" in av["pexels_queries"] and "1004" in av["pexels_ids"] and av["opening_signatures"]
    assert av["motifs"]["tờ lịch"] == 5
    # shotlist thứ 6 cùng kênh: cảnh mở trùng -> cảnh báo; mô-típ đổi sang cái chưa dùng nếu có; ghi né Pexels
    r6 = {**row(), "id": "L_fs_6", "day": "2026-11-30"}
    sl6 = S.build(r6, FACT, ledger=av)
    assert any("mở" in w and "trùng" in w for w in sl6["warnings"])
    assert "wall calendar close up" in sl6["ledger"]["warn_pexels_queries"] and "1004" in sl6["ledger"]["avoid_pexels_ids"]
    assert sl6["bible"]["motifs"][0]["prop"] != "tờ lịch" or len(sl6["bible"]["motifs"]) == 1   # xoay mô-típ khi có lựa chọn
    assert VL.recent("bud") == []


def test_enrich_stock_keeps_queries_even_if_in_ledger():
    """#8: query trùng sổ KHÔNG bị bỏ (chỉ cảnh báo ở mix); né theo id ảnh lúc render."""
    from tools.long_media_mix import enrich_stock
    script = ["Hoa sen.", "Tờ lịch trên tường vẫn còn đó.", "Tựa như cơn mưa tạt mái hiên."]
    spans = [(60 + i * 5.0, 65 + i * 5.0) for i in range(3)]
    beats = [{"b": 1, "lines": [1], "role": "CHAR"}, {"b": 2, "lines": [2], "role": "BREATH"}, {"b": 3, "lines": [3], "role": "SYMBOL"}]
    bible = {"world": "", "props": ["tờ lịch"]}
    base = {"id": "L_t", "script": script, "media": {}, "visuals": {}, "series": "fs",
            "media_mix": {"enabled": True, "stock_video_share": .5, "stock_image_share": .5}}
    r1 = json.loads(json.dumps(base)); enrich_stock(r1, "fs", spans, {}, beats=beats, bible=bible)
    got = {k: v["query"] for k, v in r1["media"].items() if v.get("provider") == "pexels"}
    assert got
    r2 = json.loads(json.dumps(base)); enrich_stock(r2, "fs", spans, {}, beats=beats, bible=bible, avoid_queries=set(got.values()))
    assert {k: v["query"] for k, v in r2["media"].items() if v.get("provider") == "pexels"} == got


def test_pexels_fetch_and_prepare_skip_avoid_ids(tmp_path, monkeypatch):
    import hashlib
    import stock_image
    from tools import pexels_long as PX
    monkeypatch.setattr(stock_image, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(PX, "has_visible_text", lambda *_a, **_k: False)
    monkeypatch.setattr(PX.asset_safety, "assert_asset_safe_for_assembly", lambda *_a, **_k: None)
    q = "wall calendar close up"; key = hashlib.sha256(f"pexels|image|{q}".encode()).hexdigest()[:20]
    folder = tmp_path / "pexels_long"; folder.mkdir()
    for aid, payload in (("111", b"a" * 5000), ("222", b"b" * 5000)):
        (folder / f"{key}_{aid}.jpg").write_bytes(payload)
        (folder / f"{key}_{aid}.source.json").write_text(json.dumps({"provider": "pexels", "id": aid, "query": q, "filename": f"{key}_{aid}.jpg"}))
    path, meta = PX.fetch("image", q, set())
    assert meta["id"] == "111"
    path, meta = PX.fetch("image", q, set(), avoid_ids={"111"})
    assert meta["id"] == "222"
    row = {"id": "L_t", "script": ["a"], "media": {"1": {"kind": "image", "provider": "pexels", "query": q}}}
    out = PX.prepare(row, avoid_ids={"111"})
    assert out["media"]["1"]["stock_source"]["id"] == "222"
    assert PX.stock_sidecar(out) == [{"line": 1, "kind": "image", "query": q, "id": "222"}]


def test_ledger_reads_ids_from_render_sidecar(env):
    root, data = env
    monkeypatch_out = data / "out"
    r = {**row(), "id": "L_fs_s"}; sl = S.build(r, FACT)
    (monkeypatch_out / "L_fs_s.stock.json").write_text(json.dumps([{"line": 4, "kind": "image", "query": "q", "id": "999"}]), encoding="utf-8")
    VL.OUT = monkeypatch_out
    rec = VL.record("L_fs_s", r, sl, channel="fs", day="2026-11-30")
    assert rec["pexels_ids"] == ["999"] and "q" in rec["pexels_queries"]
    assert "999" in VL.avoid("fs")["pexels_ids"]


def test_gates_hold_skips_unmeasured_beats(env):
    r = row(); sl = S.build(r, FACT)
    for b in sl["beats"]:
        b["hold_s"] = 0
    assert not [c for _, c, _ in G.gates(r, sl) if c in ("giu_ngan", "giu_dai")]


def test_recent_invalid_day_last_and_insertion_tiebreak(env):
    VL._save({"L_a": {"channel": "fs", "day": "2026-11-20"}, "L_bad": {"channel": "fs", "day": "??"},
              "L_b": {"channel": "fs", "day": "2026-11-20"}, "L_c": {"channel": "fs", "day": "2026-11-21"}, 7: {"channel": "fs", "day": "2026-11-19"}})
    ids = [k for k, _ in VL.recent("fs", n=8)]
    assert ids == ["L_c", "L_b", "L_a", "7", "L_bad"]          # ngày mới trước; cùng ngày: chèn sau trước; ngày hỏng cuối
    assert VL.avoid("fs")["ids"] == ids


def test_shotlist_ledger_missing_keys_and_no_motifs():
    r = {"id": "L_x", "series": "fs", "script": ["Tối nay chú Hòa ghé qua.", "Chú nói về chuyện nhà.", "Thảo gật đầu."]}
    for led in ({}, {"motifs": {}}, {"opening_signatures": set(), "motifs": None}, {"ids": ["L_1"]}):
        sl = S.build(r, "", ledger=led)
        assert sl["bible"]["motifs"] == [] and "ledger" in sl
    sl = S.build(row(), FACT, ledger={"motifs": {"tờ lịch": 3}})
    assert sl["bible"]["motifs"]


def test_lint_hook_uses_plan_dir_as_data_root(tmp_path, env):
    import long_script_lint as L
    other = tmp_path / "khac"; (other / "shotlist").mkdir(parents=True)
    r = {**row(), "day": "2026-11-30"}
    S.write(S.build(r, FACT), other)
    assert L.shotlist_gate_warnings(r) == []                                  # thư mục mặc định không có
    assert L.shotlist_gate_warnings(r, data_root=other)
    plan_path = other / "plan_L_fs_test.json"; plan_path.write_text(json.dumps([r], ensure_ascii=False), encoding="utf-8")
    rep = L.lint(r, plan_path)
    assert any(code.startswith("shot_") for _, code, _ in rep["issues"])


def test_cmd_check_prints_gates_and_keeps_exit(env, capsys):
    root, data = env
    r = row(); r["media"] = {}
    (data / "plan_L_fs_test.json").write_text(json.dumps([r], ensure_ascii=False), encoding="utf-8")
    rc0 = M.cmd_check("L_fs_test", write=False); out0 = capsys.readouterr().out
    assert "cổng hình" not in out0
    S.write(S.build(r, FACT), data)
    rc1 = M.cmd_check("L_fs_test", write=False); out1 = capsys.readouterr().out
    assert "cổng hình" in out1 and "chuong_chu_tran" in out1
    assert rc1 == rc0
