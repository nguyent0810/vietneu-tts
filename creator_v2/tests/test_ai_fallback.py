"""AI shortage fallback (Flow usage limit): query building, source order, remap, duplicates, describe credit, exit codes."""
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

R = Path(__file__).resolve().parents[1]
for p in (R, R / "motion" / "long", R / "scripts"):
    sys.path.insert(0, str(p))
import ai_fallback as F  # noqa: E402
import ai_images as AI  # noqa: E402
import ai_remap as RM  # noqa: E402
import describe as D  # noqa: E402

MD = """# x

## Hồ sơ chung (mọi ảnh)
profile

## ai_03.png — bàn tay đặt phiếu lương
Dùng ở: x
- Prompt: A hand laying a single paper payslip beside a small pocket calculator on a worn wooden table at dawn. Painterly.

## ai_04.png — cầu thang
- Prompt: A stone staircase of exactly five wide steps seen from the side, warm light.
"""


def jpg_bytes():
    import io
    b = io.BytesIO()
    Image.new("RGB", (2000, 1200), (90, 120, 60)).save(b, "JPEG")
    return b.getvalue()


@pytest.fixture
def env(tmp_path, monkeypatch):
    for m in (F, RM, AI):
        monkeypatch.setattr(m, "ROOT", tmp_path)
    t = "tp"
    (tmp_path / "data" / "long" / t).mkdir(parents=True)
    (tmp_path / "output" / "long" / t / "img").mkdir(parents=True)
    (tmp_path / "data" / "long" / t / "ai_prompts.md").write_text(MD, encoding="utf-8")
    monkeypatch.setattr(F, "_get_bytes", lambda url, headers=None: jpg_bytes())
    return tmp_path, t


def cand(src, i, **k):
    base = {"source": src, "id": str(i), "file": {"commons": f"File:A{i}.jpg"}.get(src, f"EXT:{src}:{i}"),
            "license": {"commons": "CC BY 4.0", "pexels": "Pexels License", "pixabay": "Pixabay Content License"}[src],
            "artist": "Ann", "title": f"t{i}", "page": f"https://x/{src}/{i}", "url": "http://u/x.jpg", "tags": ""}
    return {**base, **k}


def test_build_queries():
    qs = F.build_queries("t", "A hand laying a single paper payslip beside a small pocket calculator on a worn wooden table at dawn. Painterly.")
    assert qs[0] == "hand laying paper payslip pocket calculator"
    assert qs[1] == "hand laying paper"
    assert F.build_queries("t", "", "  red door  ") == ["red door"]
    assert F.build_queries("t", "") == []


def test_parse_prompts_md():
    s = F.parse_prompts_md(MD)
    assert set(s) == {"ai03", "ai04"} and s["ai03"]["title"].startswith("bàn tay")


def test_source_order_and_skip(monkeypatch):
    calls = []
    monkeypatch.setitem(F.SEARCHERS, "commons", lambda q: calls.append("commons") or [])
    monkeypatch.setitem(F.SEARCHERS, "pexels", lambda q: calls.append("pexels") or (_ for _ in ()).throw(SystemExit("no key")))
    monkeypatch.setitem(F.SEARCHERS, "pixabay", lambda q: calls.append("pixabay") or [cand("pixabay", 7)])
    c = F.find(["a b", "a"], set(), {"ids": set(), "caption": [], "query": []}, log=lambda m: None)
    assert c["source"] == "pixabay" and calls == ["commons", "commons", "pexels", "pixabay"]


def test_commons_first_and_blocklist_and_dupes(monkeypatch):
    bl = {"ids": {"pexels:1"}, "caption": ["flag"], "query": ["ocean"]}
    monkeypatch.setitem(F.SEARCHERS, "commons", lambda q: [cand("commons", 1)])
    monkeypatch.setitem(F.SEARCHERS, "pexels", lambda q: [cand("pexels", 1), cand("pexels", 2, title="a flag"), cand("pexels", 3)])
    assert F.find(["x"], {"File:A1.jpg"}, bl, log=lambda m: None)["id"] == "3"
    assert F.find(["ocean waves"], set(), bl, log=lambda m: None) is None


def test_fill_remap_and_no_duplicate(env, monkeypatch):
    root, t = env
    monkeypatch.setitem(F.SEARCHERS, "commons", lambda q: [])
    monkeypatch.setitem(F.SEARCHERS, "pexels", lambda q: [cand("pexels", 11), cand("pexels", 12)])
    monkeypatch.setitem(F.SEARCHERS, "pixabay", lambda q: [])
    res = F.fill(t, ["ai03", "ai04"], log=lambda m: None)
    assert res["ai03"]["stk"] == "stk03"
    m3 = json.loads((root / "output/long" / t / "img/stk03.json").read_text(encoding="utf-8"))
    m4 = json.loads((root / "output/long" / t / "img/stk04.json").read_text(encoding="utf-8"))
    assert m3["file"] == "EXT:pexels:11" and m4["file"] == "EXT:pexels:12"
    assert json.loads((root / "data/long" / t / "ai_remap.json").read_text()) == {"ai03": "stk03", "ai04": "stk04"}
    with Image.open(root / "output/long" / t / "img/stk03.jpg") as im:
        assert im.size == (1920, 1080)
    assert F.contact_sheet(t).is_file()


def test_reuse_when_nothing_found(env, monkeypatch):
    root, t = env
    for k in ("SEARCHERS",):
        for s in F.SOURCES:
            monkeypatch.setitem(F.SEARCHERS, s, lambda q: [])
    d = root / "output/long" / t / "img"
    Image.new("RGB", (1920, 1080), (200, 10, 10)).save(d / "x1.jpg")
    (d / "x1.json").write_text(json.dumps({"file": "File:X.jpg", "license": "CC BY 4.0", "artist": "Z"}), encoding="utf-8")
    res = F.fill(t, ["ai03"], log=lambda m: None)
    assert res["ai03"]["source"] == "reuse" and res["ai03"]["reuse_of"] == "x1"


def test_unfillable(env, monkeypatch):
    root, t = env
    for s in F.SOURCES:
        monkeypatch.setitem(F.SEARCHERS, s, lambda q: [])
    assert F.fill(t, ["ai03"], log=lambda m: None)["ai03"] is None


def _topic_files(root, t, pexels=True):
    sd, od = root / "data/long" / t, root / "output/long" / t
    (sd / "spec.json").write_text(json.dumps({"chapters": ["ch00"], "imgs": {"ai03": "EXT:ai:ai_03", "x": "File:X.jpg"}}, indent=1), encoding="utf-8")
    (sd / "ch00.json").write_text(json.dumps({"scenes": [{"type": "photo", "img": "ai03", "illus": "MINH HỌA", "credit": False},
                                                         {"type": "photo", "img": "x"}]}, indent=1), encoding="utf-8")
    Image.new("RGB", (1920, 1080)).save(od / "img/stk03.jpg")
    (od / "img/stk03.json").write_text(json.dumps({"file": "EXT:pexels:11", "license": "Pexels License", "artist": "Ann"}), encoding="utf-8")
    (sd / "ai_remap.json").write_text(json.dumps({"ai03": "stk03"}), encoding="utf-8")


def test_remap_apply_and_bake(env):
    root, t = env
    _topic_files(root, t)
    sd, od = root / "data/long" / t, root / "output/long" / t
    spec = json.loads((sd / "spec.json").read_text())
    chs = [("ch00", json.loads((sd / "ch00.json").read_text()))]
    assert RM.apply_loaded(t, spec, chs, od)
    assert "ai03" not in spec["imgs"] and spec["imgs"]["stk03"] == "EXT:pexels:11"
    sc = chs[0][1]["scenes"]
    assert sc[0]["img"] == "stk03" and sc[0]["illus"] == RM.LABEL and sc[1]["img"] == "x" and "illus" not in sc[1]
    assert RM.bake(t) and not RM.bake(t)   # idempotent
    assert json.loads((sd / "ch00.json").read_text(encoding="utf-8"))["scenes"][0]["img"] == "stk03"


def test_real_ai_image_wins(env):
    root, t = env
    _topic_files(root, t)
    od = root / "output/long" / t
    Image.new("RGB", (10, 10)).save(od / "img/ai03.jpg")
    (od / "img/ai03.json").write_text("{}", encoding="utf-8")
    assert RM.active(t, od) == {}


def test_describe_credit_lines():
    spec = {"channel": "MIM", "imgs": {"a": "EXT:pexels:11", "b": "EXT:pixabay:5", "c": "File:Foo bar.jpg"}}
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        od = Path(td)
        (od / "img").mkdir()
        (od / "img/a.json").write_text(json.dumps({"license": "Pexels License", "artist": "Ann", "title": "Street", "page": "https://www.pexels.com/photo/1/"}), encoding="utf-8")
        (od / "img/b.json").write_text(json.dumps({"license": "Pixabay Content License", "artist": "Bob", "title": "Sea", "page": "https://pixabay.com/p/5/"}), encoding="utf-8")
        (od / "img/c.json").write_text(json.dumps({"license": "CC BY 4.0", "artist": "Cy"}), encoding="utf-8")
        lines = D.mim_lines(spec, {"summary": "s", "sources": []}, [], {"a", "b", "c"}, set(), [], od)
    text = lines if isinstance(lines, str) else "\n".join(str(x) for x in lines)
    assert "ẢNH (Wikimedia Commons, Pexels, Pixabay)" in text
    assert "Street — Ann — Pexels License — https://www.pexels.com/photo/1/" in text
    assert "Sea — Bob — Pixabay Content License — https://pixabay.com/p/5/" in text
    assert "commons.wikimedia.org/wiki/File:Foo_bar.jpg" in text
    assert "commons.wikimedia.org/wiki/EXT" not in text


def test_strip_wait_limit():
    assert AI.strip_wait_limit(["--headless", "--wait-limit", "24", "--x=1", "--wait-limit=3"]) == ["--headless", "--x=1"]


def _fake_flow(monkeypatch, rc=75):
    monkeypatch.setattr(AI, "run_flow", lambda *a, **k: rc)
    monkeypatch.setattr(AI, "run_import", lambda t: 0)


def test_exit_codes(env, monkeypatch, capsys):
    root, t = env
    _fake_flow(monkeypatch)
    for s in F.SOURCES:
        monkeypatch.setitem(F.SEARCHERS, s, lambda q: [])
    assert AI.main([t]) == AI.EXIT_UNFILLED
    monkeypatch.setitem(F.SEARCHERS, "pexels", lambda q: [cand("pexels", 21), cand("pexels", 22)])
    assert AI.main([t]) == 0
    assert (root / "output/long" / t / "ai_fallback_sheet.jpg").is_file()
    assert AI.main([t]) == 0   # all filled now: flow not needed
    assert "all slots filled" in capsys.readouterr().out


def test_flow_limit_exit_code(tmp_path, monkeypatch, capsys):
    """webauto flow: usage limit with --wait-limit 0 exits 75 and prints the stems still missing."""
    from types import SimpleNamespace
    from webauto import flow
    (tmp_path / "ai_01.png").write_bytes(b"x")
    pf = tmp_path / "p.txt"
    pf.write_text("ai_01 | one\nai_02 | two\n", encoding="utf-8")

    def boom(*a, **k):
        raise flow.LimitReached("limit")
    monkeypatch.setattr(flow, "generate", boom)
    a = SimpleNamespace(prompt=None, prompts_file=str(pf), wait_limit=0, limit_poll=60, mode="image", model=None, count=1,
                        duration=None, ratio=None, res=None, quality=None, image=None, timeout=None, headless=True,
                        session=None, strip_mark="crop", keep_raw=False, image_size=None, max_per_project=None,
                        purpose="x", max_image_credits=None, fallback_model=None, out=str(tmp_path))
    with pytest.raises(SystemExit) as e:
        flow._run_generate(a)
    assert e.value.code == flow.LIMIT_EXIT == 75
    assert "LIMIT_MISSING: ai_02" in capsys.readouterr().out
