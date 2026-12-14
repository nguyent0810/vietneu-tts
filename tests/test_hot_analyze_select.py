"""tools/hot_analyze/select.py: đọc intel JSON giả, chọn 2 Short + 1 Long / kênh, bỏ video 14 ngày, nghỉ sau khi bị chặn."""
from datetime import date

import pytest

from tools.hot_analyze import select as SEL
from tools.hot_analyze.fetch import BotBlocked

INTEL = {
    "breakouts": [
        {"video_id": "AAAAAAAAAA1", "kenh": "fs", "r": 14.7, "views": 19154, "age_h": 24, "title": "A"},
        {"video_id": "BBBBBBBBBB2", "kenh": "fs", "r": 11.9, "views": 2181, "age_h": 24, "title": "B"},
        {"video_id": "ZZZZZZZZZZ9", "kenh": "xx", "r": 99, "views": 1, "title": "kênh lạ"},
    ],
    "channels": {
        "fs": {"candidates": [
            {"evidence": [{"kind": "V", "url": "https://youtu.be/BBBBBBBBBB2", "r": 12.5, "views": 2300, "title": "B"},
                          {"kind": "C", "event": "lễ"},
                          {"kind": "V", "url": "https://youtu.be/CCCCCCCCCC3", "r": 3.0, "views": 50000, "title": "C"},
                          {"kind": "V", "url": "https://www.youtube.com/watch?v=DDDDDDDDDD4&t=3", "r": 3.0,
                           "views": 90000, "title": "D"}]},
            {"evidence": [{"kind": "W", "url": "https://vi.wikipedia.org/wiki/X"}]},
        ]},
        "bud": {"candidates": [{"evidence": [{"kind": "V", "url": "https://youtu.be/EEEEEEEEEE5", "r": 8.0,
                                              "views": 9, "title": "E"}]}]},
        "mim": {"candidates": []},
    },
}


def test_video_id_from_url():
    assert SEL.video_id_from_url("https://youtu.be/is7CmvBsNoo") == "is7CmvBsNoo"
    assert SEL.video_id_from_url("https://www.youtube.com/shorts/is7CmvBsNoo?x=1") == "is7CmvBsNoo"
    assert SEL.video_id_from_url("https://www.youtube.com/watch?v=is7CmvBsNoo") == "is7CmvBsNoo"
    assert SEL.video_id_from_url("https://vi.wikipedia.org/wiki/X") is None


def test_load_candidates_merges_and_ranks():
    c = SEL.load_candidates(INTEL)
    assert set(c) == set(SEL.CHANNELS)
    fs = c["fs"]
    assert [x["video_id"] for x in fs] == ["AAAAAAAAAA1", "BBBBBBBBBB2", "DDDDDDDDDD4", "CCCCCCCCCC3"]
    b = fs[1]
    assert b["r"] == 12.5 and b["views"] == 2300 and set(b["sources"]) == {"breakout", "candidate"}
    assert c["bud"][0]["video_id"] == "EEEEEEEEEE5"
    assert c["mim"] == [] and all(x["kenh"] != "xx" for v in c.values() for x in v)


def _probe(durs):
    calls = []

    def probe(vid):
        calls.append(vid)
        d = durs.get(vid)
        return None if d is None else {"id": vid, "duration": d}
    return probe, calls


def test_select_quota_per_channel_and_skip_recent():
    cands = SEL.load_candidates(INTEL)
    probe, calls = _probe({"AAAAAAAAAA1": 50, "BBBBBBBBBB2": 900, "DDDDDDDDDD4": 1200, "CCCCCCCCCC3": 30,
                           "EEEEEEEEEE5": 59})
    chosen, skipped = SEL.select_videos(cands, probe, skip_ids={"AAAAAAAAAA1"})
    ids = {(c["video_id"], c["format"]) for c in chosen}
    assert ("BBBBBBBBBB2", "long") in ids and ("CCCCCCCCCC3", "short") in ids and ("EEEEEEEEEE5", "short") in ids
    assert ("DDDDDDDDDD4", "long") not in ids          # đủ suất Long của fs
    assert "AAAAAAAAAA1" not in calls                  # đã phân tích -> không hỏi mạng
    assert any(s["video_id"] == "DDDDDDDDDD4" and "đủ suất" in s["reason"] for s in skipped)
    assert all("info" in c and c["duration_s"] for c in chosen)


def test_select_respects_max_total_and_probe_cap():
    cands = SEL.load_candidates(INTEL)
    probe, calls = _probe({k: 30 for k in ("AAAAAAAAAA1", "BBBBBBBBBB2", "CCCCCCCCCC3", "DDDDDDDDDD4", "EEEEEEEEEE5")})
    chosen, _ = SEL.select_videos(cands, probe, set(), max_total=2)
    assert len(chosen) == 2
    assert {c["kenh"] for c in chosen} == {"fs", "bud"}   # xen kẽ kênh, không dồn hết cho fs
    chosen, _ = SEL.select_videos(cands, probe, set(), max_probes_per_channel=1)
    assert sum(1 for c in chosen if c["kenh"] == "fs") == 1


def test_same_video_two_channels_probed_once():
    intel = {"breakouts": [{"video_id": "SAMEVIDEO01", "kenh": "fs", "r": 5, "views": 1},
                           {"video_id": "SAMEVIDEO01", "kenh": "bud", "r": 4, "views": 1}]}
    probe, calls = _probe({"SAMEVIDEO01": 30})
    chosen, skipped = SEL.select_videos(SEL.load_candidates(intel), probe, set())
    assert calls == ["SAMEVIDEO01"] and [c["kenh"] for c in chosen] == ["fs"]
    assert any(s["kenh"] == "bud" and "trùng" in s["reason"] for s in skipped)


def test_select_skips_live_and_missing_duration():
    assert SEL.classify({"duration": 30, "live_status": "is_upcoming"})[0] is None
    assert SEL.classify({"title": "x"}) == (None, "metadata không có độ dài")
    assert SEL.classify({"duration": 180})[0] == "short"
    assert SEL.classify({"duration": 181})[0] == "long"
    assert SEL.classify(None)[0] is None


def test_select_propagates_bot_block():
    cands = SEL.load_candidates(INTEL)

    def probe(vid):
        raise BotBlocked("metadata", "Sign in to confirm you're not a bot")
    with pytest.raises(BotBlocked):
        SEL.select_videos(cands, probe, set())


def test_state_recent_and_cooldown(tmp_path):
    p = tmp_path / "state.json"
    st = SEL.load_state(p)
    assert st["analyzed"] == {} and not SEL.in_cooldown(st, date(2026, 12, 14))
    st["analyzed"] = {"old": "2026-11-29", "new": "2026-12-01", "today": "2026-12-14"}
    assert SEL.recently_analyzed(st, date(2026, 12, 14)) == {"new", "today"}
    st["last_blocked"] = "2026-12-14"
    SEL.save_state(p, st, date(2026, 12, 14))
    st2 = SEL.load_state(p)
    assert SEL.in_cooldown(st2, date(2026, 12, 14))          # chạy lại cùng ngày bị chặn cũng phải nghỉ
    assert SEL.in_cooldown(st2, date(2026, 12, 15))
    assert SEL.in_cooldown(st2, date(2026, 12, 16))
    assert not SEL.in_cooldown(st2, date(2026, 12, 17))
    assert SEL.in_cooldown(st2, date(2026, 12, 13))          # ngày trước last_blocked (lùi --date) vẫn nghỉ
