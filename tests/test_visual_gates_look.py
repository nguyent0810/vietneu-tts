"""Cổng look PR 1 (thiết kế 04/12 §6.3, test 26): mỗi mã một ca đạt, một ca vi phạm; shotlist không `look` -> không mã look_*."""
import json

import numpy as np
import pytest
from PIL import Image

import hf_tone
from tools.long import media_plan as M
from tools.long import visual_gates as G

WORDS = " ".join(["chữ"] * 20)


def row_sl(media, profile="fs", tone="fs.1", roles=None, n=40):
    row = {"id": "L_x", "series": "bud" if profile.startswith("bud") else "fs",
           "script": [f"Câu {i} {WORDS}." for i in range(1, n + 1)], "media": media}
    beats = [{"b": i, "lines": [i], "role": (roles or {}).get(i, "PLACE"), "source": "ai", "hold_s": 7.6} for i in range(1, n + 1)]
    return row, {"id": "L_x", "beats": beats, "look": {"v": 1, "profile": profile, "tone": tone, "memory": []}}


def codes(row, sl, level=None):
    return [(lvl, c) for lvl, c, _ in G.look_gates(row, sl) if level is None or lvl == level]


def test_khong_look_khong_ma_look(monkeypatch):
    row, sl = row_sl({"10": {"kind": "museum", "ref": "met:1"}})
    sl.pop("look")
    assert not [c for _, c, _ in G.gates(row, sl) if c.startswith("look")]


def test_look_chua_tone():
    row, sl = row_sl({"10": {"kind": "museum", "ref": "met:1"}, "11": {"kind": "museum", "ref": "met:2", "tone": "fs.1"}})
    assert ("block", "look_chua_tone") in codes(row, sl)
    M.stamp_tone(row, sl)
    assert not codes(row, sl)
    row["media"]["12"] = {"kind": "museum", "ref": "met:3", "tone": False}
    assert codes(row, sl) == [("warn", "look_chua_tone")]
    row["media"]["2"] = {"kind": "museum", "ref": "met:4", "tone": False}
    assert ("block", "look_chua_tone") in codes(row, sl)


def test_look_memory_le():
    good = {str(i): {"kind": "pdvideo", "ref": f"r{i}", "tone": "fs.1", "tone_mode": "memory",
                     "memory": {"id": 1, "pos": i - 10, "n": 2}} for i in (10, 11)}
    row, sl = row_sl(good)
    assert not codes(row, sl)
    lone = {"10": good["10"], "11": {"kind": "museum", "ref": "m", "tone": "fs.1"}, "12": good["11"]}
    row, sl = row_sl(lone)
    assert ("block", "look_memory_le") in codes(row, sl)
    row, sl = row_sl({"2": {"kind": "museum", "ref": "m", "tone": "fs.1", "tone_mode": "sepia"}})
    assert codes(row, sl) == [("block", "look_memory_le")]


def test_look_gentle():
    media = {"10": {"kind": "museum", "ref": "met:1", "tone": "bud.1"}}
    row, sl = row_sl(media, "bud", "bud.1", roles={10: "CHAR"})
    assert codes(row, sl) == [("block", "look_gentle")]
    media["10"]["tone_mode"] = "gentle"
    assert not codes(row, sl)
    row, sl = row_sl({"10": {"kind": "museum", "ref": "met:1", "tone": "fs.1"}}, "fs", roles={10: "CHAR"})
    assert not codes(row, sl)   # FS: không áp


def test_look_lech_tong(tmp_path, monkeypatch):
    bright = tmp_path / "b.jpg"
    Image.fromarray(np.full((90, 160, 3), 245, np.uint8)).save(bright)
    dark = tmp_path / "d.jpg"
    Image.fromarray(np.full((90, 160, 3), [70, 55, 40], np.uint8)).save(dark)
    monkeypatch.setattr(M, "media_file", lambda spec, fetch=False, **_kw: tmp_path / spec["ref"])
    row, sl = row_sl({"10": {"kind": "museum", "ref": "b.jpg", "tone": "fs.1"}, "11": {"kind": "museum", "ref": "d.jpg", "tone": "fs.1"}})
    assert not codes(row, sl)   # chưa có sidecar -> bỏ qua
    assert hf_tone.ensure(bright, "fs.1") and hf_tone.ensure(dark, "fs.1")
    got = G.look_gates(row, sl)
    assert [(lvl, c) for lvl, c, _ in got] == [("warn", "look_lech_tong")]
    assert "10 (" in got[0][2] and "11 (" not in got[0][2]


def test_look_lech_tong_fs2_doc_sidecar_theo_lop(tmp_path, monkeypatch):
    """fs.2: sidecar có lớp trong tên (`_std_still`) -> cổng phải truyền nguồn của spec mới thấy được."""
    bright = tmp_path / "b.jpg"
    Image.fromarray(np.full((90, 160, 3), 245, np.uint8)).save(bright)
    monkeypatch.setattr(M, "media_file", lambda spec, fetch=False, **_kw: tmp_path / spec["ref"])
    row, sl = row_sl({"10": {"kind": "museum", "ref": "b.jpg", "tone": "fs.2"}}, tone="fs.2")
    assert not codes(row, sl)
    out = hf_tone.ensure(bright, "fs.2", source="museum")
    assert out and out.name.endswith("_std_still.jpg")
    got = G.look_gates(row, sl)
    assert [(lvl, c) for lvl, c, _ in got] == [("warn", "look_lech_tong")] and "10 (" in got[0][2]


def test_look_memory_le_qua_chuong_hoac_visual():
    good = {str(i): {"kind": "pdvideo", "ref": f"r{i}", "tone": "fs.1", "tone_mode": "memory",
                     "memory": {"id": 1, "pos": i - 10, "n": 2}} for i in (10, 12)}
    row, sl = row_sl(good)
    assert not codes(row, sl)
    row["script"][10] = "**Chương hai**"
    assert ("block", "look_memory_le") in codes(row, sl)
    row, sl = row_sl(good)
    row["visuals"] = {"11": {"type": "illus", "scene": "road"}}
    assert ("block", "look_memory_le") in codes(row, sl)


def test_look_memory_nhieu():
    """PR 2: tập ngắn (40 câu ~5 phút) chỉ được 1 khối ký ức; hai khối cách nhau < 180 s -> warn."""
    def blk(gid, lines):
        return {str(n): {"kind": "pdvideo", "ref": f"r{n}", "tone": "fs.1", "tone_mode": "memory",
                         "memory": {"id": gid, "pos": k, "n": len(lines)}} for k, n in enumerate(lines)}
    row, sl = row_sl(blk(1, [10, 11]))
    assert "look_memory_nhieu" not in [c for _, c in codes(row, sl)]
    row, sl = row_sl({**blk(1, [10, 11]), **blk(2, [20, 21])})
    got = [m for lvl, c, m in G.look_gates(row, sl) if c == "look_memory_nhieu"]
    assert len(got) == 2 and all(lvl == "warn" for lvl, c in codes(row, sl) if c == "look_memory_nhieu")


def test_look_vibe():
    ok = {"10": {"kind": "museum", "ref": "m1", "tone": "fs.1"}}
    row, sl = row_sl(ok)
    assert "look_vibe" not in [c for _, c in codes(row, sl)]
    bad = {**ok, "12": {"kind": "museum", "ref": "m2", "tone": "fs.1",
                        "vibe": {"s": -0.08, "v": "warn", "would": "reject", "why": "vibe -0.080 < -0.06",
                                 "culture": {"set": "worship_vn", "o": "th", "p_o": 0.9, "p_e": 0.05}}}}
    row, sl = row_sl(bad)
    msg = [m for lvl, c, m in G.look_gates(row, sl) if c == "look_vibe"]
    assert msg and "12" in msg[0] and "SẼ LOẠI" in msg[0] and "th" in msg[0]
    assert ("warn", "look_vibe") in codes(row, sl)


def test_look_memory_nhieu_tinh_het_beat_nhieu_cau():
    """agy #8: khối kết thúc ở câu cuối của BEAT chứa shot cuối (media chỉ khoá ở câu đầu beat)."""
    def blk(gid, lines):
        return {str(n): {"kind": "pdvideo", "ref": f"r{n}", "tone": "fs.1", "tone_mode": "memory",
                         "memory": {"id": gid, "pos": k, "n": len(lines)}} for k, n in enumerate(lines)}
    row, sl = row_sl({**blk(1, [10, 11]), **blk(2, [50, 51])}, n=160)
    assert not [m for _, c, m in G.look_gates(row, sl) if c == "look_memory_nhieu"]
    sl["beats"] = [b for b in sl["beats"] if not 12 <= b["b"] <= 40]
    next(b for b in sl["beats"] if b["b"] == 11)["lines"] = list(range(11, 41))
    got = [m for _, c, m in G.look_gates(row, sl) if c == "look_memory_nhieu"]
    assert got and "cách nhau" in got[0]
