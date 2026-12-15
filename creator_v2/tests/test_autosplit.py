"""Tự tách cảnh quá dài (motion/long/autosplit.py) + giới hạn thẻ chữ (scene_params.MAX_CARD_S). Offline."""
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT / "motion" / "stier"), str(ROOT)]
import autosplit as AS  # noqa: E402
import build_long as BL  # noqa: E402
import scene_params as SP  # noqa: E402
from build import Anchors  # noqa: E402

TEXT = "Ông bước vào phòng, nhìn quanh, rồi nói khẽ với người hầu về chuyến đi đêm nay".split()


def make_lines(n=6, step=0.4):
    """n câu, mỗi câu len(TEXT) từ, cách nhau `step` s; có dấu phẩy sau từ 3 và 5."""
    out, t = [], 0.0
    for _ in range(n):
        words = []
        for w in TEXT:
            words.append({"w": w, "t": round(t, 3), "d": step * 0.8})
            t += step
        out.append({"text": " ".join(TEXT), "start": words[0]["t"], "end": t, "words": words})
        t += 0.3
    return out


LINES = make_lines()
END = LINES[-1]["end"] + 1.0


def base(a, *mid):
    """chapter (câu 0) + cảnh `a` neo câu 1 (dài tới câu 3 = ~13,6 s) + cảnh `mid`... + ảnh cuối neo câu 5."""
    return [{"type": "chapter", "k": "x"}, a, photo(at=[3, None], img="b"), *mid, photo(at=[4, None], img="c"), photo(at=[5, None], img="d")]


def run(scenes, dur=END):
    return AS.apply(scenes, LINES, dur, Anchors(LINES))


def photo(**kw):
    return {"type": "photo", "img": "a", "move": "in", "focus": [0.3, 0.3], **kw}


def test_short_scene_untouched():
    scenes = [{"type": "chapter", "k": "x"}, photo(at=[1, None]), photo(at=[2, None]), photo(at=[3, None]), photo(at=[4, None]), photo(at=[5, None])]
    out, n = run(scenes)
    assert out == scenes and n == {}


def test_long_photo_split_in_two_valid_parts():
    scenes = base(photo(at=[1, None]))
    out, n = run(scenes)
    assert n == {"photo": 1} and len(out) == 6
    a, b = out[1], out[2]
    assert a["img"] == b["img"] == "a"
    assert b["at"] == round(b["at"], 3) and isinstance(b["at"], float)
    t0, t_next = Anchors(LINES)([1, None]), Anchors(LINES)([3, None])
    assert t0 + SP.MIN_SHOT_S <= b["at"] <= t_next - SP.MIN_SHOT_S
    assert b["cam"] != a.get("cam") and "move" not in b       # khung khác
    assert b["focus"] != a["focus"]


def test_cut_prefers_clause_boundary_near_midpoint():
    comma = {"text": "x", "start": 0.0, "end": 12.0, "words": [{"w": w, "t": k * 0.9, "d": 0.5} for k, w in enumerate("a b c d e, f g h i j k l m".split())]}
    # giữa = 5,85 s; "f" bắt đầu 4,5 s sau dấu phẩy (gần giữa 1,35 s), "g" (5,4 s) gần giữa hơn nhưng không phải ranh giới mệnh đề
    assert AS.choose_cut([comma], 0.0, 11.7) == round(4.5 - AS.CUT_LEAD_S, 3)
    # scene = câu 1..2 (7,1 -> 21,3): giữa = đầu câu 2 (ranh giới câu = ranh giới mệnh đề) -> cắt ngay đó (trừ CUT_LEAD_S)
    a, b = LINES[1]["start"], LINES[3]["start"]
    assert AS.choose_cut(LINES, a, b) == round(LINES[2]["start"] - AS.CUT_LEAD_S, 3)
    # giữa rơi vào giữa câu, không có dấu phẩy trong cửa sổ: cắt ở từ gần giữa nhất
    cut = AS.choose_cut(LINES, 0.0, 9.5)
    assert SP.MIN_SHOT_S <= cut <= 9.5 - SP.MIN_SHOT_S and abs(cut - 4.75) < 0.5


def test_idempotent_and_deterministic():
    scenes = base(photo(at=[1, None]))
    out1, _ = run(scenes)
    out2, _ = run(copy.deepcopy(scenes))
    assert out1 == out2
    out3, n3 = run(out1)        # chạy lại trên kết quả: không tách thêm
    assert n3 == {} and out3 == out1


def test_anchor_in_second_part_moves_with_it():
    scenes = base(photo(at=[1, None], kin=[{"text": "A", "at": 8.0}, {"text": "B", "at": 18.0}], circles=[{"x": .5, "y": .5, "at": 17.8}]))
    out, _ = run(scenes)
    first, second = out[1], out[2]
    assert [k["text"] for k in first["kin"]] == ["A"] and [k["text"] for k in second["kin"]] == ["B"]
    assert "circles" not in first and second["circles"][0]["at"] == 17.8
    assert all(k["at"] >= second["at"] - AS.LATE_EDGE_S for k in second["kin"])


def test_broll_continues_clip():
    scenes = base({"type": "broll", "vid": "v1", "ms": 2.0, "at": [1, None]})
    out, _ = run(scenes)
    b = out[2]
    assert b["type"] == "broll" and b["vid"] == "v1"
    assert abs(b["ms"] - (2.0 + b["at"] - Anchors(LINES)([1, None]))) < 0.01
    assert b["cam"] in ("push_in", "pull_out")


def test_print_flips_side_and_keeps_late_side_lines():
    scenes = base({"type": "print", "img": "p", "right": False, "at": [1, None], "side": {"k": "K", "lines": [{"text": "x", "at": 8.0}, {"text": "y", "at": 18.0}]}})
    out, _ = run(scenes)
    a, b = out[1], out[2]
    assert b["right"] is True and a["right"] is False
    assert [l["text"] for l in b["side"]["lines"]] == ["y"] and [l["text"] for l in a["side"]["lines"]] == ["x"]


def test_reading_card_up_to_12s_is_not_split_and_gate_accepts_it():
    # date neo câu 1 tới câu 2 + 4 từ (~ 10,5 s)
    scenes = [{"type": "chapter", "k": "x"}, {"type": "date", "date": "1916", "at": [1, None]}, photo(at=[2, "người"], img="b"), photo(at=[3, None], img="c"),
              photo(at=[4, None], img="d"), photo(at=[5, None], img="e")]
    out, n = run(scenes)
    assert n == {} and out == scenes
    assert SP.validate_topic([("c", [{"type": "date", "date": "1916", "t0": 0, "t1": 11.9}])], None, "noir")["errors"] == []
    err = SP.validate_topic([("c", [{"type": "date", "date": "1916", "t0": 0, "t1": 12.5}])], None, "noir")["errors"]
    assert any("thời lượng" in e for e in err)


def test_gate_still_strict_for_media():
    err = SP.validate_topic([("c", [{"type": "photo", "img": "a", "t0": 0, "t1": 9.5}])], {"a": {}}, "noir")["errors"]
    assert any("thời lượng 9.50s" in e for e in err)
    assert SP.MAX_SHOT_S == 9.0 and SP.MIN_SHOT_S == 2.5


def test_overlong_card_with_background_gets_hold_part_and_clamped_anchors():
    scenes = base({"type": "date", "date": "1916", "bg": "a", "at": [1, None], "dayAt": 18.0}, photo(at=[4, None], img="d"))
    scenes[2]["at"] = [3, None]
    scenes = [scenes[0], scenes[1], photo(at=[4, "nhìn"], img="b"), scenes[-1]]   # thẻ chạy câu 1 -> câu 4 (~ 21 s)
    out, n = run(scenes)
    assert n.get("date", 0) >= 1
    card, hold = out[1], out[2]
    assert card["type"] == "date" and hold["type"] == "photo" and hold["img"] == "a"
    assert card["dayAt"] <= hold["at"]            # mốc bị kẹp về trước điểm cắt
    A = Anchors(LINES)
    starts = [0.0] + [A(x["at"]) for x in out[1:]] + [END]
    assert all(b - a <= SP.MAX_SHOT_S for (a, b), x in zip(zip(starts, starts[1:]), out) if x["type"] != "date")


def test_overlong_card_without_background_left_for_gate():
    scenes = [{"type": "chapter", "k": "x"}, {"type": "date", "date": "1916", "at": [1, None]}, photo(at=[4, "nhìn"], img="b"), photo(at=[5, None], img="c")]
    out, n = run(scenes)
    assert "date" not in n and out[1] == scenes[1]


def test_pano_never_split():
    scenes = base({"type": "pano", "img": "w", "at": [1, None], "stops": []})
    out, n = run(scenes)
    assert out[1] == scenes[1] and "pano" not in n


def test_plan_integration_passes_duration_gate_and_keeps_alignment():
    ch = {"lines": [" ".join(TEXT)] * 6,
          "scenes": [{"type": "chapter", "k": "x", "title": "T", "no": 1},
                     photo(at=[1, None]), photo(at=[3, None], img="b"), photo(at=[4, None], img="c"), photo(at=[5, None], img="d")]}
    sc = BL.plan(ch, LINES, END, "ch99")
    errs = [e for e in SP.validate_topic([("ch99", sc)], None, "noir")["errors"] if "thời lượng" in e]
    assert errs == []
    assert len(ch["scenes"]) == 5 and len(BL.aligned_source(ch)) == len(sc) > 3   # spec gốc nguyên vẹn, bản khớp chỉ số có cảnh tách
    sc2 = BL.plan(ch, LINES, END, "ch99")
    assert sc2 == sc


# ---- merge_short ----
def msh(scenes, dur=END):
    return AS.merge_short(scenes, LINES, dur, Anchors(LINES))


def test_merge_short_extends_previous_media():
    scenes = [{"type": "chapter", "k": "x"}, photo(at=2.0), photo(at=5.0, img="b", kin=[{"at": 5.2, "t": "x"}]), photo(at=6.5, img="c"), photo(at=10.0)]
    out, log, bad = msh(scenes)
    assert len(out) == 4 and len(log) == 1 and bad == []
    assert out[1]["kin"] == [{"at": 5.2, "t": "x"}]          # mốc chữ chuyển sang cảnh nhận, không mất
    assert scenes[2].get("kin")                              # không đụng bản gốc


def test_merge_short_pulls_next_back_when_prev_is_card():
    scenes = [{"type": "chapter", "k": "x"}, {"type": "kinetic", "at": 2.0, "items": []}, photo(at=5.0, img="b"), photo(at=6.5, img="c"), photo(at=10.0)]
    out, log, bad = msh(scenes)
    assert [s["type"] for s in out] == ["chapter", "kinetic", "photo", "photo"]
    assert out[2]["img"] == "c" and out[2]["at"] == 5.0 and len(log) == 1


def test_merge_short_never_drops_text_cards():
    scenes = [{"type": "chapter", "k": "x"}, photo(at=2.0), {"type": "slam", "at": 5.0, "text": "A"}, photo(at=6.5), photo(at=10.0)]
    out, log, bad = msh(scenes)
    assert len(out) == len(scenes) and log == [] and len(bad) == 1 and "slam" in bad[0]


def test_merge_short_noop_when_all_long_enough():
    scenes = [{"type": "chapter", "k": "x"}, photo(at=3.0), photo(at=7.0), photo(at=12.0)]
    out, log, bad = msh(scenes)
    assert out == scenes and log == [] and bad == []


def test_plan_reports_all_short_scenes_at_once():
    import pytest
    ch = {"title": "t", "scenes": [{"type": "chapter", "k": "x"}, {"type": "slam", "at": 3.0, "text": "A"}, {"type": "slam", "at": 3.0, "text": "B"},
                                    {"type": "slam", "at": 6.0, "text": "C"}, {"type": "slam", "at": 6.0, "text": "D"}]}
    with pytest.raises(ValueError) as e:
        BL.plan(ch, LINES, END)
    assert str(e.value).count("quá ngắn") >= 2
