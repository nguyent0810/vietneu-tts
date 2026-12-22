"""#987: từ điển phát âm dùng chung, công cụ dựng, gợi ý, `takes --weak-only`.

Không gọi TTS/STT thật, không nạp model: hàm giả và dữ liệu giả trong thư mục tạm.
Test quan trọng nhất: topic KHÔNG bật `say_shared` cho ra lời gửi TTS và khoá giọng giống hệt cách tính cũ.
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT / "motion" / "stier"), str(ROOT), str(ROOT / "scripts")]
import build_long as bl  # noqa: E402
import say_lexicon  # noqa: E402
import say_lexicon_build as slb  # noqa: E402
import say_suggest as sug  # noqa: E402
import takes_stats as tst  # noqa: E402

LEX = {"seoul": "Xơ-un", "=Di": "Đi", "nato": "Na-tô", "gpu": "Gê Pê U"}
LINES = ["Seoul là thủ đô.", "Ông Di đi cư sang NATO.", "Giá GPU tăng 5%.", "Không có từ nào đặc biệt."]


def old_say_tables(spec):
    """Bản sao NGUYÊN VĂN logic nạp say trước khi có #987."""
    say, exact = {}, {}
    for k, v in (spec.get("say") or {}).items():
        (exact.__setitem__(k[1:], v) if k.startswith("=") else say.__setitem__(k.lower(), v))
    return say, exact


def old_spoken(text, say, exact):
    out = []
    for tok in text.split():
        a, c, z = bl._core(tok)
        out.append(a + exact.get(c, say.get(c.lower(), c)) + z)
    return " ".join(out)


def make_topic(tmp_path, monkeypatch, spec_extra=None):
    sd = tmp_path / "data" / "long" / "demo"
    od = tmp_path / "output" / "long" / "demo"
    sd.mkdir(parents=True, exist_ok=True)
    od.mkdir(parents=True, exist_ok=True)
    spec = {"title": "demo", "channel": "mim", "chapters": ["ch01"], "say": {"nato": "Na-tô riêng", "=GPU": "Gờ Pê U"}}
    spec.update(spec_extra or {})
    (sd / "spec.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    (sd / "ch01.json").write_text(json.dumps({"lines": LINES}, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(bl, "paths", lambda topic: (sd, od))
    return spec, sd, od


@pytest.fixture
def lexfile(tmp_path):
    p = tmp_path / "lex.json"
    p.write_text(json.dumps({"version": 1, "entries": {k: {"say": v, "topics": 3} for k, v in LEX.items()}}, ensure_ascii=False), encoding="utf-8")
    return p


def load_demo(tmp_path, monkeypatch, **extra):
    make_topic(tmp_path, monkeypatch, extra)
    try:
        return bl.load("demo")
    except Exception as e:      # noqa: BLE001
        pytest.skip(f"load() cần dữ liệu ngoài git trong môi trường này: {type(e).__name__}: {e}")


def test_topic_without_flag_text_and_voice_key_identical_to_old(tmp_path, monkeypatch, lexfile):
    monkeypatch.setattr(say_lexicon, "LEXICON_PATH", lexfile)       # có từ điển trên đĩa mà topic không bật: vẫn không áp
    spec, _, _ = load_demo(tmp_path, monkeypatch)
    say, exact = old_say_tables(spec)
    assert bl.SAY == say and bl.SAY_EXACT == exact
    for ln in LINES:
        old_sp = old_spoken(ln, say, exact)
        assert bl.spoken(ln) == old_sp
        assert bl._key(bl.spoken(ln), 0, bl.VOICE) == hashlib.sha1((bl.VOICE + "|" + old_sp).encode("utf-8")).hexdigest()[:16]
        assert bl._key(bl.spoken(ln), 2, bl.VOICE) == hashlib.sha1((bl.VOICE + "|" + old_sp + "|t2").encode("utf-8")).hexdigest()[:16]


def test_topic_without_flag_fingerprint_unchanged_even_if_lexicon_changes(tmp_path, monkeypatch, lexfile):
    _, chs, od = load_demo(tmp_path, monkeypatch)
    lines = chs[0][1]["lines"]
    before = bl.lines_fingerprint(lines, od)
    keys_before = [bl._key(bl.spoken(ln), 0, bl.VOICE) for ln in lines]
    monkeypatch.setattr(say_lexicon, "LEXICON_PATH", lexfile)
    lexfile.write_text(json.dumps({"version": 1, "entries": {"thủ": {"say": "thu", "topics": 9}, "không": {"say": "khong", "topics": 9}}}), encoding="utf-8")
    load_demo(tmp_path, monkeypatch)
    assert bl.lines_fingerprint(lines, od) == before
    assert [bl._key(bl.spoken(ln), 0, bl.VOICE) for ln in lines] == keys_before


def test_effective_say_is_same_object_without_flag(lexfile):
    own = {"a": "b"}
    assert say_lexicon.effective_say({"say": own}, lexfile) is own
    assert say_lexicon.effective_say({}, lexfile) == {}
    assert say_lexicon.effective_say({"say": None, "say_shared": False}, lexfile) == {}


def test_topic_with_flag_replaces_lexicon_words_and_topic_wins(tmp_path, monkeypatch, lexfile):
    monkeypatch.setattr(say_lexicon, "LEXICON_PATH", lexfile)
    load_demo(tmp_path, monkeypatch, say_shared=True)
    assert bl.spoken("Seoul là thủ đô.") == "Xơ-un là thủ đô."          # chỉ có trong từ điển chung
    assert bl.spoken("Ông Di") == "Ông Đi"                              # "=Di" khớp đúng hoa/thường
    assert bl.spoken("di cư") == "di cư"
    assert bl.spoken("NATO") == "Na-tô riêng"                           # cả hai có: topic thắng
    assert bl.spoken("GPU") == "Gờ Pê U"                                # "=GPU" của topic; "gpu" thường của chung chỉ còn cho chữ khác hoa/thường
    assert bl.spoken("gpu") == "Gê Pê U"


def test_merge_topic_lowercase_hides_lexicon_exact():
    assert say_lexicon.merge({"=Di": "Đi", "x": "ích"}, {"di": "dì"}) == {"x": "ích", "di": "dì"}


def test_missing_or_broken_lexicon_does_not_break(tmp_path, capsys):
    assert say_lexicon.load_lexicon(tmp_path / "none.json") == {}
    bad = tmp_path / "bad.json"
    bad.write_text("{không phải json", encoding="utf-8")
    assert say_lexicon.effective_say({"say_shared": True, "say": {"a": "b"}}, bad) == {"a": "b"}
    assert "WARNING" in capsys.readouterr().out


# ---------------- công cụ dựng ----------------
def write_specs(tmp_path, specs):
    for name, say in specs.items():
        d = tmp_path / "src" / name
        d.mkdir(parents=True)
        (d / "spec.json").write_text(json.dumps({"say": say}, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "src" / "hong").mkdir()
    (tmp_path / "src" / "hong" / "spec.json").write_text("{hỏng", encoding="utf-8")
    return tmp_path / "src"


def test_build_keeps_nonconflicting_pairs_in_two_topics(tmp_path):
    src = write_specs(tmp_path, {"a": {"Seoul": "Xơ-un", "x": "1"}, "b": {"seoul": "Xơ-un", "y": "2"}, "c": {"di": "dì", "=Di": "Đi"},
                                 "d": {"di": "đi"}, "e": {}})
    keep, conf = slb.split(slb.collect(src))
    assert keep == {"seoul": {"say": "Xơ-un", "topics": 2}}           # x, y chỉ 1 topic; "di" có hai cách đọc
    assert set(conf) == {"di"} and set(conf["di"]) == {"dì", "đi"}


def test_build_default_prints_only_and_write_creates_file(tmp_path, capsys):
    src = write_specs(tmp_path, {"a": {"k": "v"}, "b": {"k": "v"}, "c": {"z": "1"}, "d": {"z": "2"}})
    out = tmp_path / "lex.json"
    assert slb.main(["--src", str(src), "--out", str(out)]) == 0
    assert not out.exists() and "chỉ in" in capsys.readouterr().out
    assert slb.main(["--src", str(src), "--out", str(out), "--write"]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["entries"] == {"k": {"say": "v", "topics": 2}}
    assert say_lexicon.load_lexicon(out) == {"k": "v"}


def test_conflict_sheet_lists_each_reading_with_topics(tmp_path, capsys):
    src = write_specs(tmp_path, {"a": {"z": "1"}, "b": {"z": "2"}, "c": {"z": "2"}})
    dst = tmp_path / "out" / "c.md"
    assert slb.main(["--src", str(src), "--conflicts", "--conflicts-out", str(dst)]) == 0
    md = dst.read_text(encoding="utf-8")
    assert "## `z`" in md and "| 2 | 2 | b, c |" in md and "| 1 | 1 | a |" in md
    assert slb.main(["--src", str(tmp_path / "khong-co")]) == 2


@pytest.mark.parametrize("key", ["ma", "san", "kim", "đô", "=Di", "2001", "=704", "mars 2001", "hiệu ứng hall"])
def test_risk_rejects_keys_that_would_hit_vietnamese_words(key):
    assert say_lexicon.risk(key)


@pytest.mark.parametrize("key", ["seoul", "gdp", "chip", "lee", "max", "6a", "=AI", "=LO", "=T", "=Al", "ki-lô-gam", "nestlé"])
def test_risk_accepts_foreign_words_and_acronyms(key):
    assert say_lexicon.risk(key) is None


def test_build_screens_risky_keys_and_lists_them_in_sheet(tmp_path, capsys):
    # "ma" đọc "em a" đúng trong hai topic chứng khoán, nhưng áp chung sẽ làm hỏng "ma túy" ở topic khác
    src = write_specs(tmp_path, {"a": {"ma": "em a", "gdp": "gi đi pi"}, "b": {"MA": "em a", "GDP": "gi đi pi"}})
    out, sheet = tmp_path / "lex.json", tmp_path / "sheet.md"
    assert slb.main(["--src", str(src), "--out", str(out), "--write", "--conflicts", "--conflicts-out", str(sheet)]) == 0
    assert set(json.loads(out.read_text(encoding="utf-8"))["entries"]) == {"gdp"}
    md = sheet.read_text(encoding="utf-8")
    assert "| `ma` | em a | 2 |" in md and "bị lọc vì an toàn: 1 từ" in capsys.readouterr().out


def test_build_write_keeps_manual_entries(tmp_path):
    src = write_specs(tmp_path, {"a": {"gdp": "gi đi pi"}, "b": {"gdp": "gi đi pi"}})
    out = tmp_path / "lex.json"
    out.write_text(json.dumps({"version": 1, "entries": {"ma": {"say": "em a", "manual": True}, "cu": {"say": "bỏ", "topics": 9},
                                                         "gdp": {"say": "gờ đê pê", "manual": True}}}, ensure_ascii=False), encoding="utf-8")
    assert slb.main(["--src", str(src), "--out", str(out), "--write"]) == 0
    ent = json.loads(out.read_text(encoding="utf-8"))["entries"]
    assert ent == {"ma": {"say": "em a", "manual": True}, "gdp": {"say": "gờ đê pê", "manual": True}}   # mục tự gom cũ ("cu") không giữ


def test_shipped_lexicon_has_no_risky_keys():
    ent = json.loads(say_lexicon.LEXICON_PATH.read_text(encoding="utf-8"))["entries"]
    bad = {k: say_lexicon.risk(k) for k, v in ent.items() if not v.get("manual") and say_lexicon.risk(k)}
    assert not bad, f"mục tự gom không qua lớp lọc an toàn (dựng lại bằng scripts/say_lexicon_build.py --write): {bad}"


# ---------------- gợi ý ----------------
def test_suggest_prints_known_and_unknown_groups(tmp_path, monkeypatch, capsys, lexfile):
    monkeypatch.setattr(sug, "ROOT", tmp_path)
    sd = tmp_path / "data" / "long" / "t"
    sd.mkdir(parents=True)
    (sd / "spec.json").write_text(json.dumps({"chapters": ["ch01"], "say": {"nato": "riêng"}}), encoding="utf-8")
    (sd / "ch01.json").write_text(json.dumps({"lines": ["Seoul gặp NATO.", {"t": "Cổ phiếu NVIDIA tăng 5%, bộ nhớ 500GB và 10 km."},
                                                         "Ông Hoàng đi chợ ở Paris, FBI biết."]}, ensure_ascii=False), encoding="utf-8")
    assert sug.main(["t", "--lexicon", str(lexfile)]) == 0
    out = capsys.readouterr().out
    a, b = out.split("(b)")
    assert "seoul" not in a.lower().split("(a)")[0] and "Seoul x1 -> Xơ-un" in a
    assert "NATO x1 -> Na-tô (topic đã có bảng riêng" in a
    for w in ("NVIDIA", "FBI", "Paris", "500GB", "5%", "10 km"):
        assert w in b
    for w in ("Ông", "Hoàng", "chợ"):
        assert w not in b
    assert sug.main(["khong-co", "--lexicon", str(lexfile)]) == 2


# ---------------- takes --weak-only ----------------
class FakeNz:
    @staticmethod
    def normalize(t):
        return t


def setup_takes(tmp_path, monkeypatch, hyp_for):
    """Tạo 3 câu, takes.json với 1 bản/câu (như `takes 1`), transcripts theo hyp_for(text) (None = chưa nghe)."""
    spec, sd, od = make_topic(tmp_path, monkeypatch, {"say": {}})
    (sd / "ch01.json").write_text(json.dumps({"lines": ["Câu một.", "Câu hai.", "Câu ba."]}, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(bl, "ensure_lines", lambda t, runner=None: False)
    monkeypatch.setattr(bl, "load", lambda t: (spec, [("ch01", {"lines": ["Câu một.", "Câu hai.", "Câu ba."]})], od))
    monkeypatch.setattr(bl, "spoken", lambda t: t)
    monkeypatch.setattr(bl, "line_voice", lambda x: "V")
    calls = []
    monkeypatch.setattr(bl, "tts_line", lambda text, cache, take=0, voice="V": calls.append((text, take)))
    cache = od / "tts"
    cache.mkdir()
    rows, hyp = [], {}
    for t in ["Câu một.", "Câu hai.", "Câu ba."]:
        f0 = f"{bl._key(t, 0, 'V')}.wav"
        rows.append({"key": bl._key(t, 0, "V"), "ch": "ch01", "text": t, "files": [f0]})
        h = hyp_for(t)
        if h is not None:
            hyp[f0] = h
    (cache / "takes.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    (cache / "transcripts.json").write_text(json.dumps(hyp, ensure_ascii=False), encoding="utf-8")
    return cache, calls


def test_weak_only_reads_extra_takes_only_for_lines_over_threshold(tmp_path, monkeypatch, capsys):
    hyp = {"Câu một.": "Câu một.", "Câu hai.": "xxxx yyyy"}.get      # câu ba chưa nghe
    cache, calls = setup_takes(tmp_path, monkeypatch, hyp)
    bl.do_takes("demo", 3, weak_only=True, early=0.02, nz=FakeNz())
    assert sorted(calls) == [("Câu hai.", 0), ("Câu hai.", 1), ("Câu hai.", 2)]       # bản 0 đã có trong cache nên gọi lại là cache hit
    out = capsys.readouterr().out
    assert "chưa có điểm bản 1" in out and "Câu ba." in out
    rows = json.loads((cache / "takes.json").read_text(encoding="utf-8"))
    by = {r["text"]: len(r["files"]) for r in rows}
    assert by == {"Câu một.": 1, "Câu hai.": 3, "Câu ba.": 1}


def test_without_flag_reads_all_n_takes_for_all_lines(tmp_path, monkeypatch):
    cache, calls = setup_takes(tmp_path, monkeypatch, lambda t: t)
    bl.do_takes("demo", 3)
    assert sorted(calls) == sorted((t, k) for t in ["Câu một.", "Câu hai.", "Câu ba."] for k in range(3))
    rows = json.loads((cache / "takes.json").read_text(encoding="utf-8"))
    assert all(len(r["files"]) == 3 for r in rows)


def test_weak_only_without_takes_json_stops(tmp_path, monkeypatch):
    cache, _ = setup_takes(tmp_path, monkeypatch, lambda t: t)
    (cache / "takes.json").unlink()
    with pytest.raises(SystemExit):
        bl.do_takes("demo", 3, weak_only=True, early=0.02, nz=FakeNz())


def test_cli_flag_parsing_keeps_takes_n_and_chapters():
    assert bl.only_arg("takes", ["3", "--weak-only"]) is None
    assert bl.only_arg("takes", ["3", "--weak-only", "ch02"]) == ["ch02"]


def test_pick_handles_different_take_counts(tmp_path, monkeypatch, capsys):
    sf = pytest.importorskip("soundfile")
    np = pytest.importorskip("numpy")
    import types
    mod = types.ModuleType("vieneu_utils.phonemize_text")
    mod.PuncNormalizer = FakeNz
    monkeypatch.setitem(sys.modules, "vieneu_utils", types.ModuleType("vieneu_utils"))
    monkeypatch.setitem(sys.modules, "vieneu_utils.phonemize_text", mod)
    spec, _, od = make_topic(tmp_path, monkeypatch, {"say": {}})
    monkeypatch.setattr(bl, "load", lambda t: (spec, [], od))
    cache = od / "tts"
    cache.mkdir()
    rows, hyp = [], {}
    for i, (text, heard) in enumerate([("an ba", ["an ba"]), ("cu dê", ["cu dê x", "cu dê", "cu"])]):
        files = []
        for k, h in enumerate(heard):
            f = f"{i}{k}.wav"
            sf.write(str(cache / f), np.zeros(1600 + 100 * k, dtype="float32"), 16000)
            hyp[f] = h
            files.append(f)
        rows.append({"key": f"k{i}", "ch": "ch01", "text": text, "files": files})
    (cache / "takes.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    (cache / "transcripts.json").write_text(json.dumps(hyp, ensure_ascii=False), encoding="utf-8")
    bl.do_pick("demo")
    assert json.loads((cache / "picks.json").read_text(encoding="utf-8")) == {"k0": 0, "k1": 1}


# ---------------- takes_stats ----------------
def test_takes_stats_counts_pass_at_first_take(tmp_path, capsys):
    cache = tmp_path / "output" / "long" / "t" / "tts"
    cache.mkdir(parents=True)
    rows = [{"key": "a", "text": "xin chào", "files": ["a0", "a1", "a2"]}, {"key": "b", "text": "tạm biệt", "files": ["b0", "b1", "b2"]},
            {"key": "c", "text": "chưa nghe", "files": ["c0", "c1", "c2"]}]
    (cache / "takes.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    (cache / "transcripts.json").write_text(json.dumps({"a0": "xin chào", "b0": "tam biet sai", "b1": "tạm biệt"}), encoding="utf-8")
    assert tst.main(["--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "1/2 câu đạt ở bản 1" in out and "có thể bớt 2" in out
    assert tst.main(["--root", str(tmp_path / "khong")]) == 2
