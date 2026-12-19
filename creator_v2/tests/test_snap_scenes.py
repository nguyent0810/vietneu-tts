from tools.lead.snap_scenes import load_case, problems


def test_at_must_not_go_back():
    s = {"type": "ledger", "rows": [{"at": 0.15}, {"at": 0.65}, {"at": 0.05}]}
    assert problems(s) == ["rows: mốc at lùi"]
    assert problems({"type": "ledger", "rows": [{"at": 1}, {"at": 2}], "total": {"at": 3}}) == []


def test_redact_needs_marked_phrase_and_myth_newline():
    assert problems({"type": "source", "variant": "redact", "snippet": "cả câu"})
    assert not problems({"type": "source", "variant": "redact", "snippet": "cả [[câu]]"})
    assert problems({"type": "myth", "myth": "A\nB", "truth": "C"})


def test_load_case(tmp_path):
    f = tmp_path / "data.js"
    f.write_text('window.CASE = {"scenes": []};\n', encoding="utf-8")
    assert load_case(f) == {"scenes": []}
