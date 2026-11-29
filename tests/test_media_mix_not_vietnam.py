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
