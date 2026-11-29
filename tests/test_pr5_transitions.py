"""PR5: chuyển cảnh theo quan hệ hai beat, thẻ chương có nền, CALLBACK giữa/kết. Test đỏ trước khi viết code."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import hf_batch_render as R  # noqa: E402
import hyperframes_bridge as HB  # noqa: E402
from tests.test_shotlist import FACT, SCRIPT, row  # noqa: E402
from tools.long import shotlist as S  # noqa: E402


def _beats(spec):
    """[(role, text)] -> beats tối thiểu."""
    out, script = [], []
    for i, (role, text) in enumerate(spec, 1):
        script.append(text)
        out.append({"b": i, "lines": [i], "role": role, "source": "ai", "cast": [], "fact_terms": [], "hold_s": 4.0, "role_reason": ""})
    return out, script


def test_assign_transitions_by_relation_fs_and_bud():
    beats, script = _beats([("ESTAB", "Tối nay trong tiệm may."), ("CHAR", "Chú Hòa ngồi xuống."), ("INSERT", "Tay cầm mảnh phấn."),
                            ("SYMBOL", "Tựa như ngọn lửa ủ trong lò."), ("DATA", "Năm 1986 Bính Dần."), ("DATA", "Tuổi mụ 42."),
                            ("CHAR", "Thảo nhìn chú."), ("CHAPTER", "**Chương hai**"), ("ESTAB", "Sáng hôm sau ngoài sân."),
                            ("KEY", "Còn đúng **hai mươi lăm ngày** đếm ngược."), ("PLACE", "Nhiều nhà trên phố."), ("CALLBACK", "Tờ lịch vẫn còn đó.")])
    S.assign_transitions(beats, script, "fs")
    got = [b["transition_in"] for b in beats]
    assert got == ["none", "cut", "cut", "match_dissolve", "iris", "cut", "cut", "dip_black", "cut", "whip", "dip_black", "match_dissolve"]
    S.assign_transitions(beats, script, "bud")
    assert beats[10]["transition_in"] == "match_dissolve" and beats[9]["transition_in"] == "cut"   # BUD: đổi nơi êm, không whip
    assert set(got) <= set(json.loads((ROOT / "library/schema/shotlist.json").read_text())["properties"]["beats"]["items"]["properties"]["transition_in"]["enum"])


def test_build_writes_transitions_and_callbacks_mid_end():
    sl = S.build(row(), FACT)
    assert all(b.get("transition_in") for b in sl["beats"]) and sl["beats"][0]["transition_in"] == "none"
    beats, script = _beats([("ESTAB", "Tờ lịch trên tường tiệm may.")] + [("CHAR", f"Chú Hòa nói câu {i}.") for i in range(2, 8)]
                           + [("INSERT", "Tay đặt mảnh phấn xuống bàn.")] + [("CHAR", f"Chú Hòa nói câu {i}.") for i in range(9, 12)]
                           + [("SYMBOL", "Như ngọn gió qua hiên."), ("CHAR", "Thảo gật đầu."), ("INSERT", "Tay đặt cốc nước."), ("BREATH", "Đêm xuống.")])
    for b in beats:
        b["hold_s"] = 6.0
    changed = S.ensure_callbacks(beats, script, [{"name": "tờ_lịch", "prop": "tờ lịch", "lines": [1, 15]}])
    roles = [b["role"] for b in beats]
    n = len(beats)
    assert any(r == "CALLBACK" for r in roles[int(n * .4):int(n * .6) + 1])          # giữa bài
    assert roles[-1] == "CALLBACK" or roles[-2] == "CALLBACK"                          # kết bài
    assert all(b.get("motif") == "tờ lịch" for b in beats if b["role"] == "CALLBACK")
    assert changed and all(b["role"] != "CALLBACK" or b["source"] == "ai" for b in beats)


def test_bridge_media_transition_only_for_auto_cine():
    auto = {"cam": "push_in", "depth": False, "fx": [], "grade": "", "intensity": .5, "transition_in": "cut"}
    assert HB.media_transition_cine({"transition_in": "whip"}, auto, auto=True)["transition_in"] == "whip"
    assert HB.media_transition_cine({"transition_in": "none"}, auto, auto=True)["transition_in"] == "cut"
    assert HB.media_transition_cine({"transition_in": "iris"}, auto, auto=True)["transition_in"] == "cut"      # iris chỉ cho visual
    assert HB.media_transition_cine({"transition_in": "whip"}, auto, auto=False)["transition_in"] == "cut"    # cine ghi tay giữ nguyên
    assert HB.media_transition_cine({}, auto, auto=True) == auto                                               # plan cũ: y như nay


def test_bridge_apply_chapter_bg_copies_asset_only_for_headings(tmp_path):
    from PIL import Image
    src = tmp_path / "ai_b001.png"; Image.new("RGB", (32, 18), (9, 9, 9)).save(src)
    lines = [{"sentence_id": 1, "heading": False}, {"sentence_id": 2, "heading": True}, {"sentence_id": 3, "heading": True}]
    assets = tmp_path / "assets"
    HB.apply_chapter_bg(lines, {"2": str(src), "1": str(src), "3": str(tmp_path / "khong_co.png")}, assets, uid="t")
    assert lines[1]["chapter_bg"].startswith("assets/") and (assets / Path(lines[1]["chapter_bg"]).name).is_file()
    assert "chapter_bg" not in lines[0] and "chapter_bg" not in lines[2]


def test_chapter_key_hashes_chapter_bg_only_in_range(tmp_path):
    from PIL import Image
    p = tmp_path / "bg.png"; Image.new("RGB", (32, 18)).save(p)
    base = {"id": "L_t", "style": "dongho_long", "script": [f"Câu {i}." for i in range(1, 9)], "media": {}, "visuals": {}}
    segs = [{"start": i * 3.0, "end": i * 3.0 + 2.5} for i in range(8)]
    k0 = R.chapter_key(base, 2, 5, 6.0, 15.0, "looks", segments=segs)
    with_bg = {**base, "chapter_bg": {"4": str(p)}}
    assert R.chapter_key(with_bg, 2, 5, 6.0, 15.0, "looks", segments=segs) != k0
    outside = {**base, "chapter_bg": {"7": str(p)}}
    assert R.chapter_key(outside, 2, 5, 6.0, 15.0, "looks", segments=segs) == k0


# ---------------- vòng sửa ----------------
def test_assign_transitions_callback_after_data_is_match_dissolve():
    beats, script = _beats([("ESTAB", "Tối nay."), ("DATA", "Năm 1986 Bính Dần."), ("CALLBACK", "Tờ lịch vẫn còn đó."), ("CHAR", "Thảo nhìn.")])
    S.assign_transitions(beats, script, "fs")
    assert [b["transition_in"] for b in beats] == ["none", "iris", "match_dissolve", "cut"]


def _repo(tmp_path, monkeypatch):
    """Gốc repo giả: kho ảnh đúng chỗ bridge chấp nhận; cwd đổi sang nơi khác."""
    from PIL import Image
    root = tmp_path / "repo"
    lib = root / "output/cl_staging/long/research/ai_media/t"
    lib.mkdir(parents=True)
    Image.new("RGB", (160, 90), (20, 30, 40)).save(lib / "ai_b001.png")
    monkeypatch.setattr(HB, "REPO_ROOT", root)
    monkeypatch.setattr(HB, "PROJECT_ROOT", root)
    other = tmp_path / "elsewhere"; other.mkdir(); monkeypatch.chdir(other)
    return root, "output/cl_staging/long/research/ai_media/t/ai_b001.png"


def test_apply_chapter_bg_relative_path_resolves_repo_root(tmp_path, monkeypatch):
    _, rel = _repo(tmp_path, monkeypatch)
    lines = [{"sentence_id": 1, "heading": False}, {"sentence_id": 2, "heading": True}]
    assets = tmp_path / "assets"
    HB.apply_chapter_bg(lines, {"2": rel}, assets, uid="t")
    assert lines[1]["chapter_bg"].startswith("assets/") and (assets / Path(lines[1]["chapter_bg"]).name).is_file()
    HB.apply_chapter_bg(lines, None, assets, uid="t")           # opts None -> không lỗi


def test_render_prepare_only_chapter_bg_relative(tmp_path, monkeypatch):
    import pytest
    root, rel = _repo(tmp_path, monkeypatch)
    project = tmp_path / "hf"; (project / "compositions").mkdir(parents=True)
    src = Path(HB.__file__).parent / "hyperframes_short/compositions/inkwash_long.html"
    (project / "compositions/inkwash_long.html").write_text(src.read_text())
    assets = project / "assets"; assets.mkdir()
    monkeypatch.setattr(HB, "HF_PROJECT", project); monkeypatch.setattr(HB, "HF_ASSETS", assets)
    monkeypatch.setattr(HB.subprocess, "run", lambda *a, **k: pytest.fail("prepare_only launched subprocess"))
    script_lines = ["Câu mở đầu trong tiệm may nhỏ buổi tối.", "**Chương một**", "Câu ba kể tiếp chuyện nhà."]
    segs = [{"start": 0.0, "end": 4.0, "words": []}, {"start": 4.5, "end": 6.5, "words": []}, {"start": 7.0, "end": 11.0, "words": []}]
    script, wav = tmp_path / "script.txt", tmp_path / "audio.wav"
    script.write_text("\n".join(script_lines), encoding="utf-8")
    wav.with_suffix(".json").write_text(json.dumps({"segments": segs, "duration_s": 11}))
    media = {"1": {"kind": "local", "path": rel, "role": "ESTAB", "transition_in": "dip_black"}}
    result = HB.render(script, wav, "fs", tmp_path / "t.mp4", style="inkwash_long", lane="long", media=media,
                       opts={"prepare_only": True, "chapter_bg": {"2": rel}, "layout_policy": "v2", "layout_seed": "t"})
    variables = json.loads(Path(result["variables"]).read_text())
    lines = json.loads(variables["lines"])
    assert lines[1].get("chapter_no") == 1 and lines[1]["chapter_bg"].startswith("assets/")
    assert (assets / Path(lines[1]["chapter_bg"]).name).is_file()
    assert "lf-chap-bg" in (Path(HB.__file__).parent / "hyperframes_short/compositions/longform.js").read_text()
    assert lines[0]["media"]["cine"]["transition_in"] == "dip_black"           # media.transition_in -> cine tự động
    assert result["prepared"] and not (tmp_path / "t.mp4").exists()
