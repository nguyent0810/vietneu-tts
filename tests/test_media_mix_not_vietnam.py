from tools import long_media_mix as m


def test_tables_have_no_non_vietnam_queries():
    qs = [q for rules in m.CONCEPT_BROLL.values() for _, q in rules]
    qs += list(m.ALTERNATES) + [a for alts in m.ALTERNATES.values() for a in alts]
    assert not [q for q in qs if m.NOT_VIETNAM.search(q)]


def test_not_vietnam_word_bounds():
    assert m.NOT_VIETNAM.search("red lanterns night")
    assert m.NOT_VIETNAM.search("temple bell close up")
    assert not m.NOT_VIETNAM.search("indochinese style house")


def test_beat_query_drops_lantern_prop_keeps_others(monkeypatch):
    from tools.long.prompt_builder import PROP_EN
    monkeypatch.setitem(PROP_EN, "đèn lồng", "red lantern")
    monkeypatch.setitem(PROP_EN, "bàn trà", "tea table")
    assert m.beat_query("Chiếc bàn trà trước cửa.", {"role": "SYMBOL"}, {"props": ["bàn trà"], "world": ""}, "fs")
    assert m.beat_query("Chiếc đèn lồng treo trước cửa.", {"role": "SYMBOL"}, {"props": ["đèn lồng"], "world": ""}, "fs") is None


def test_incense_and_pagoda_roof_blocked():
    assert m.NOT_VIETNAM.search("incense coil smoke")
    assert m.NOT_VIETNAM.search("incense coils hanging")
    assert m.NOT_VIETNAM.search("incense smoke temple vietnam")
    assert m.NOT_VIETNAM.search("vietnam pagoda roof")
    assert not m.NOT_VIETNAM.search("buddhist incense smoke no people")


def test_fs_rain_and_thai_tue_lines_get_no_incense():
    # Bảng cũ: "hình dung" khớp luật thái tuế|xung|hình|… -> "incense smoke temple vietnam" (Thìn câu 27).
    for line in ("Hãy hình dung một cơn mưa lớn từ trên trời cao đổ xuống mặt đất.",
                 "Năm nay tuổi này không phạm Thái Tuế, cũng không xung."):
        q = m.concept_query(line, "fs")
        assert q is None or "incense" not in q
        q = m.beat_query(line, {"role": "PLACE"}, {"props": [], "world": ""}, "fs")
        assert q is None or ("incense" not in q and not m.NOT_VIETNAM.search(q))


def test_keys_prop_query_is_door_keys_not_keyboard():
    # Lead 01/12: Pexels "keys close up" trả về bàn phím máy tính (Long Tuất câu 17/44/55).
    q = m.beat_query("Ông đặt chùm chìa khóa lên bàn.", {"role": "SYMBOL"}, {"props": ["chìa khóa"], "world": ""}, "fs")
    assert q and "door keys" in q and q != "keys close up"
