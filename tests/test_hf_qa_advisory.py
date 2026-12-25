"""#901: hf_qa cảnh báo chồng chữ và cảnh đứng yên; chỉ cảnh báo, không bao giờ thành lỗi ở --strict."""
import hf_qa


def el(sel, x, y, w, h, **k):
    return {"selector": sel, "has_text": True, "opacity": 1, "rect": {"x": x, "y": y, "w": w, "h": h}, **k}


def test_overlap_flagged_and_nested_ignored():
    hits = hf_qa.text_collision_hits([el("#a > .t", 0, 0, 400, 100), el("#a > .u", 50, 20, 300, 60)])
    assert [h["code"] for h in hits] == ["text_collision"] and hits[0]["advisory"]
    assert hf_qa.text_collision_hits([el("#a", 0, 0, 400, 100), el("#a > span", 10, 10, 100, 40)]) == []


def test_faded_caption_and_small_overlap_ignored():
    assert hf_qa.text_collision_hits([el("#a", 0, 0, 400, 100), el("#b", 10, 10, 300, 60, opacity=0.3)]) == []
    assert hf_qa.text_collision_hits([el("#a", 0, 0, 400, 100), el("#b", 380, 80, 300, 60)]) == []
    assert hf_qa.text_collision_hits([el("#a", 0, 0, 400, 100), el("#b", 10, 10, 300, 60, in_caption=True)]) == []


def test_advisory_never_strict_error():
    f = [{"code": "text_collision", "advisory": True, "scene": 1, "selector": "a x b", "ratio": 0.5}]
    assert "0 lỗi, 1 cảnh báo" in hf_qa.scene_summary(f, True).replace("QA Scenes: ĐẠT -- ", "") or "ĐẠT" in hf_qa.scene_summary(f, True)
    assert "error" not in hf_qa.scene_summary(f, True).split("\n", 1)[1][:10]
