"""Spec bản có lời của lô BUD clip một cảnh (#818)."""
import importlib.util
from pathlib import Path

from shortbuild.bud_v2 import spec as S

_p = Path(__file__).resolve().parents[1] / "builders" / "short" / "build_bud_clip_narr.py"
_spec = importlib.util.spec_from_file_location("build_bud_clip_narr", _p)
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

ROW = {"id": "bud_clip_s01_mucalinda", "day": "2027-01-01", "slot": "08:00", "lane": "canh_chuyen_bien",
       "title": "Bão bảy ngày… rắn thần che mưa", "test_cell": "BUD-4", "tags": ["Đức Phật"], "ai_faces": True}
NARR = {"script": ["Kinh kể, bảy ngày **mưa bão** trái mùa.", "Vua rắn cuộn bảy vòng.", "Trời quang."],
        "end_card": {"question": "Giữa giông bão, bạn giữ gì?", "a": "Tâm yên", "b": "Người che chở"},
        "packaging_source": "Phật Tự Thuyết (Udāna) 2.1 — suttacentral.net/ud2.1/en/sujato"}


def test_spec_keeps_schedule_and_suffix_and_validates():
    s = M.make_spec(ROW, NARR, clip=Path("/x/clip.mp4"), music="/x/bgm.mp3", old_pkg={"hashtags": ["#Shorts"]})
    assert s["id"] == "bud_clip_s01_mucalinda_narr" and s["replaces"] == ROW["id"]
    assert (s["day"], s["slot"], s["title"]) == (ROW["day"], ROW["slot"], ROW["title"])
    assert s["batch_id"] == M.BATCH != "bud_clip_0101"
    assert s["scenes"] == [{"clip": "/x/clip.mp4", "at": 0, "motion": "push_in"}]
    assert s["max_scene_s"] <= 2.5   # cổng f_events: trống ≤ 2,5 s
    assert s["audio"]["whoosh_every"] == 0 and s["audio"]["music"] == "/x/bgm.mp3"
    v = S.validate(s, check_files=False)
    assert v["end_card"]["seconds"] == 2.6 and v["packaging"]["source"].startswith("Phật Tự Thuyết")


def test_story_dir():
    assert M.story_dir("bud_clip_s12_sasa") == "s12_sasa"
