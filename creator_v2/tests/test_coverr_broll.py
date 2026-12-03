import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import broll_search  # noqa: E402
import coverr  # noqa: E402
import describe  # noqa: E402

HIT = {"id": "aIWKDyCvD8", "base_filename": "coverr-woods-covered-by-fog-8066", "slug": "woods-covered-by-fog-aiwkdycvd8",
       "duration": "15.265250", "max_width": 3840, "max_height": 2160, "is_vertical": False, "is_premium": False,
       "is_ai_generated": False, "urls": {"mp4": "https://cdn.coverr.co/videos/x/1080p.mp4"}}


def test_catalog_id_digits_from_filename():
    assert coverr.cat_id(HIT) == "800008066"
    no_num = {**HIT, "base_filename": "coverr-foggy"}
    i = coverr.cat_id(no_num)
    assert i.isdigit() and 800_000_000 <= int(i) < 900_000_000   # dưới dải Pixabay 9xxxxxxxx


def test_entry_and_filters():
    e = coverr.entry(HIT, "fog")
    assert e["src"] == "coverr" and e["cid"] == "aIWKDyCvD8" and e["dur"] == 15 and e["q"] == "fog"
    assert e["files"] == [{"w": 1920, "h": 1080, "link": "https://cdn.coverr.co/videos/x/1080p.mp4"}]
    assert coverr.usable(HIT)
    assert not coverr.usable({**HIT, "is_premium": True})
    assert not coverr.usable({**HIT, "is_ai_generated": True})
    assert not coverr.usable({**HIT, "is_vertical": True})


def test_key_env_then_file(tmp_path, monkeypatch):
    monkeypatch.setenv("COVERR_API_KEY", "env")
    assert coverr.key(files=()) == "env"
    monkeypatch.delenv("COVERR_API_KEY")
    f = tmp_path / ".local.env"
    f.write_text("COVERR_API_KEY=file\n", encoding="utf-8")
    assert coverr.key(files=(f,)) == "file"


def test_describe_coverr_credit():
    idx = {"800008066": {"src": "coverr", "user": "Coverr"}}
    text = "\n".join(describe.broll_credit({"800008066"}, idx))
    assert "Coverr (coverr.co)" in text and "Pexels" not in text


def test_pool_queries_read_literal(tmp_path, monkeypatch):
    d = tmp_path / "data" / "long" / "t"
    d.mkdir(parents=True)
    (d / "gen_scenes.py").write_text('import x\n_Q = {\n    "fog": ["fog forest", "mist"],\n    "c": ["candle", "fog forest"],\n}\nboom()\n', encoding="utf-8")
    monkeypatch.setattr(broll_search, "ROOT", tmp_path)
    assert broll_search.pool_queries("t") == ["fog forest", "mist", "candle"]


def test_one_source_failing_does_not_stop_others(monkeypatch):
    import types
    calls = []
    def ok(topic, qs): calls.append(topic)
    def bad(topic, qs): raise SystemExit("HTTP 429")
    mods = {"pexels": types.SimpleNamespace(search=bad), "pixabay": types.SimpleNamespace(search=ok),
            "coverr": types.SimpleNamespace(search=ok)}
    import importlib
    monkeypatch.setattr(importlib, "import_module", lambda n: mods[n])
    r = broll_search.run("t", ["q"])
    assert r == {"pexels": "HTTP 429", "pixabay": "ok", "coverr": "ok"} and calls == ["t", "t"]
