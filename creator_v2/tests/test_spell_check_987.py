"""#987: soát âm tiết bị đánh vần (chỉ cảnh báo). Không gọi TTS/STT thật; bộ phiên âm giả hoặc bị tắt."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT / "motion" / "stier"), str(ROOT), str(ROOT / "scripts")]
import build_long as bl  # noqa: E402
import spell_check as sc  # noqa: E402
import say_lexicon  # noqa: E402
import say_spellcheck as ssc  # noqa: E402

# Phiên âm giả: chữ nào trong FAKE thì ra chuỗi đó, còn lại ra một chuỗi vô hại.
FAKE = {"Phrăng": "pˈehˈaɜt ɹˈaŋ.", "Jeff": "dʒˈɛf.", "em": "ˈɛm.", "Xơ-un": "sˈəː ˈu2n.", "ích": "ˈiɜc."}


def fake_ph(w):
    return FAKE.get(w, "bˈaː")


def test_flags_letter_name_cluster_and_x_consonant_but_not_valid_words():
    r = sc.scan([("c1", "Phrăng và Xtê, Jeff, em, Xơ-un, ích, GPU")], fake_ph)
    assert {h["word"] for h in r} == {"Phrăng", "Xtê"}      # Jeff (ef trong chữ dài), em (chữ Việt), GPU (viết tắt) không bị cờ


def test_report_lists_line_and_fix_pattern():
    r = sc.scan([("ch01 câu 3", "Ông Phrăng đến.")], fake_ph)
    txt = sc.report(r, 10)
    assert "CẢNH BÁO" in txt and "Phrăng" in txt and "ch01 câu 3" in txt and "Cách sửa" in txt and "không chặn" in txt


def test_clean_text_reports_nothing_found():
    assert "không thấy" in sc.report(sc.scan([("c", "Câu bình thường.")], fake_ph), 1)


def test_no_phonemizer_returns_none_and_report_is_one_line(monkeypatch):
    monkeypatch.setattr(sc, "load_phonemizer", lambda: None)
    assert sc.scan([("c", "Phrăng")]) is None
    assert "\n" not in sc.report(None, 1) and "bỏ qua" in sc.report(None, 1)


def test_warn_never_raises_even_if_phonemizer_explodes():
    def boom(w):
        raise RuntimeError("espeak")
    out = []
    sc.warn_before_takes([("ch01", {"lines": ["Phrăng"]})], lambda t: t, bl.line_text, phonemize=boom, printer=out.append)
    assert out       # in một dòng, không ném lỗi
    out2 = []
    sc.warn_before_takes([("ch01", {"lines": [None]})], lambda t: 1 / 0, bl.line_text, printer=out2.append)
    assert "bỏ qua do lỗi" in out2[0]


def test_x_cluster_found_without_any_phonemizer_dictionary():
    r = sc.scan([("c", "Xtê")], lambda w: "")
    assert [h["word"] for h in r] == ["Xtê"]


def _setup_takes(tmp_path, monkeypatch, lines):
    od = tmp_path / "out"
    (od / "tts").mkdir(parents=True)
    spec = {"title": "demo", "channel": "mim", "chapters": ["ch01"]}
    chs = [("ch01", {"lines": lines})]
    monkeypatch.setattr(bl, "ensure_lines", lambda t, runner=None: False)
    monkeypatch.setattr(bl, "load", lambda t: (spec, chs, od))
    monkeypatch.setattr(bl, "line_voice", lambda x: "V")
    events = []
    monkeypatch.setattr(bl, "tts_line", lambda text, cache, take=0, voice="V": events.append(("tts", text)))
    return od, events


def test_takes_prints_spell_warning_before_any_tts_and_spoken_text_unchanged(tmp_path, monkeypatch, capsys):
    od, events = _setup_takes(tmp_path, monkeypatch, ["Ông Phrăng đến.", "Câu hai."])
    monkeypatch.setattr(sc, "load_phonemizer", lambda: fake_ph)
    monkeypatch.setattr(bl, "spoken", lambda t: t)
    real_print = sc.report

    def spy(f, n, limit=40):
        events.append(("warn", None))
        return real_print(f, n, limit)
    monkeypatch.setattr(sc, "report", spy)
    bl.do_takes("demo", 2)
    assert events[0] == ("warn", None)                      # cảnh báo TRƯỚC lượt TTS đầu tiên
    assert "Phrăng" in capsys.readouterr().out
    rows = json.loads((od / "tts" / "takes.json").read_text(encoding="utf-8"))
    assert [r["text"] for r in rows] == ["Ông Phrăng đến.", "Câu hai."]       # cảnh báo không đổi lời đọc, không chặn
    assert [e[1] for e in events if e[0] == "tts"].count("Ông Phrăng đến.") == 2


def test_takes_still_runs_when_phonemizer_unavailable(tmp_path, monkeypatch, capsys):
    od, events = _setup_takes(tmp_path, monkeypatch, ["Câu một."])
    monkeypatch.setattr(sc, "load_phonemizer", lambda: None)
    monkeypatch.setattr(bl, "spoken", lambda t: t)
    bl.do_takes("demo", 1)
    assert "bỏ qua" in capsys.readouterr().out and ("tts", "Câu một.") in events


def test_old_topic_spoken_text_same_with_and_without_check(tmp_path, monkeypatch):
    """Hook chỉ đọc: lời đọc (khoá giọng) của topic không bật say_shared không đổi so với cách tính cũ."""
    spec = {"say": {"nato": "Na-tô", "=GPU": "Gờ Pê U"}}
    texts = ["NATO và GPU.", "Seoul đẹp.", "Phrăng nói."]
    old = []
    say = {"nato": "Na-tô"}
    exact = {"GPU": "Gờ Pê U"}
    for t in texts:
        out = []
        for tok in t.split():
            a, c, z = bl._core(tok)
            out.append(a + exact.get(c, say.get(c.lower(), c)) + z)
        old.append(" ".join(out))
    new = ssc.spoken_fn(say_lexicon.effective_say(spec))
    assert [new(t) for t in texts] == old
    assert say_lexicon.effective_say(spec) is spec["say"]


def test_cli_reads_topic_and_reports(tmp_path, capsys, monkeypatch):
    sd = tmp_path / "data" / "long" / "t"
    sd.mkdir(parents=True)
    (sd / "spec.json").write_text(json.dumps({"chapters": ["ch01"], "say": {"seoul": "Xtê-un"}}), encoding="utf-8")
    (sd / "ch01.json").write_text(json.dumps({"lines": ["Seoul đẹp."]}, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(sc, "load_phonemizer", lambda: fake_ph)
    assert ssc.main(["t", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Xtê" in out and "ch01 câu 1" in out
    assert ssc.main(["khong-co", "--root", str(tmp_path)]) == 2


def test_shipped_lexicon_readings_not_spelled_out():
    f = sc.load_phonemizer()
    if f is None:
        pytest.skip("không có bộ phiên âm vieneu trong môi trường này")
    ent = json.loads(say_lexicon.LEXICON_PATH.read_text(encoding="utf-8"))["entries"]
    bad = {k: v["say"] for k, v in ent.items() if not v.get("manual") and sc.scan([("", v["say"])], f)}
    assert not bad, f"cách đọc trong từ điển chung bị TTS đánh vần: {bad}"
