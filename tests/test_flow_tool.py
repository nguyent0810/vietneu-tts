"""Test phần thuần của tools/flow/flowloop.py: không mạng, không MCP, không Chrome."""
import importlib.util
import json
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "tools" / "flow" / "flowloop.py"
_spec = importlib.util.spec_from_file_location("flowloop", _P)
fl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fl)

URL = "https://flow.google.com/project/abc-123"


def cfg(env=None, argv=()):
    e = {"FLOW_PROJECT_URL": URL, "FLOW_LIB": "/tmp/fl"}
    e.update(env or {})
    return fl.load_config(env=e, argv=list(argv), today="2026-12-10")


def test_defaults():
    c = cfg()
    assert c["model"] == "nano banana 3"
    assert c["day_budget"] == 50 and c["clip_budget"] == 10
    assert c["mcp_cmd"] == ["browsentic", "mcp"]
    assert c["ledger"].endswith("credits_2026-12-10.jsonl")
    assert c["out"].endswith("2026-12-10")


def test_env_overrides():
    c = cfg({"FLOW_MCP_CMD": "ssh box browsentic mcp", "FLOW_DAILY_CREDITS": "30",
             "FLOW_CLIP_CREDITS": "10", "FLOW_MODEL": "Nano Banana Pro", "FLOW_BATCH": "b.md"})
    assert c["mcp_cmd"] == ["ssh", "box", "browsentic", "mcp"]
    assert c["day_budget"] == 30
    assert c["model"] == "nano banana pro"
    assert c["batch"] == "b.md"


def test_args_beat_env_and_nums():
    c = cfg({"FLOW_BATCH": "env.md"}, ["11", "12", "--batch", "arg.md", "--out", "o"])
    assert c["batch"] == "arg.md" and c["out"] == "o" and c["nums"] == [11, 12]


def test_bad_int_env():
    with pytest.raises(SystemExit):
        cfg({"FLOW_DAILY_CREDITS": "abc"})


def test_project_url_required():
    c = fl.load_config(env={}, argv=["--batch", "b.md"], today="2026-12-10")
    assert any("FLOW_PROJECT_URL" in e for e in fl.validate_config(c))
    assert fl.validate_config(cfg(argv=["--batch", "b.md"])) == []


def test_validate_modes():
    assert any("--queue" in e for e in fl.validate_config(cfg(argv=["--video"])))
    assert fl.validate_config(cfg(argv=["--video", "--queue", "q.md"])) == []
    assert any("--batch" in e for e in fl.validate_config(cfg()))
    assert any("lớn hơn" in e for e in fl.validate_config(cfg({"FLOW_CLIP_CREDITS": "60"}, ["--batch", "b"])))


def test_project_id():
    assert fl.project_id(URL + "/") == "abc-123"


BATCH = """# lô
## chung011 — cảnh một
- Prompt (tiếng Anh): A quiet harbor at dawn.
- Tags: a
- Khung: 16:9

## chung012 — cảnh hai
- Tags: không có prompt

## chung013 — cảnh ba
- Prompt (tiếng Anh): Old map on a table.
"""


def test_parse_batch():
    got = fl.parse_batch(BATCH)
    assert got == [("chung011", 11, "A quiet harbor at dawn."), ("chung013", 13, "Old map on a table.")]


QUEUE = """## clip01 — mở đầu
- Prompt (tiếng Anh): Slow push-in on a ledger.
- Dùng cho: long-a

## clip02 — giữa
- Prompt (tiếng Anh): Rain on a window.
- Dùng cho: long-a
"""


def test_parse_clips():
    assert fl.parse_clips(QUEUE) == [("clip01", "Slow push-in on a ledger."), ("clip02", "Rain on a window.")]


def test_ledger_total(tmp_path):
    p = tmp_path / "l.jsonl"
    assert fl.ledger_total(str(p)) == 0
    p.write_text("\n".join(json.dumps({"clip": "c%d" % i, "credits": 10}) for i in range(3)) + "\n\n", encoding="utf-8")
    assert fl.ledger_total(str(p)) == 30


def test_credit_cap():
    assert fl.credit_decision(10, 40, 10, 50) == (True, "")
    ok, why = fl.credit_decision(10, 41, 10, 50)
    assert not ok and "day budget" in why
    ok, why = fl.credit_decision(20, 0, 10, 50)
    assert not ok and "per-clip" in why
    assert fl.credit_decision(10, 50, 10, 50)[0] is False


def test_stop_phrases():
    for p in ("unusual activity", "captcha", "quota", "limit reached", "failed", "sign in"):
        assert fl.text_hits_stop("Some text " + p.upper() + " here") == p
    assert fl.text_hits_stop("all good, generating 42%") is None


def test_parse_video_settings_new_ui():
    low = ("image\nvideocam\nvideo\ncrop_free\nframes\ncrop_16_9\n16:9\ncrop_9_16\n9:16\n"
           "veo 3.1 - lite\narrow_drop_down\nx1\nx2\nx3\nx4\ngenerating will use 10 credits")
    assert fl.parse_video_settings(low) == (10, None)


def test_parse_video_settings_rejects():
    cr, why = fl.parse_video_settings("videocam video 16:9 veo 3.1 - fast will use 20 credits")
    assert cr is None and "mismatch" in why
    assert fl.parse_video_settings("videocam veo 3.1 - lite 9:16 will use 10 credits")[0] is None


def test_duplicate_of(tmp_path):
    d = tmp_path / "clips"
    d.mkdir()
    (d / "clip01.mp4").write_bytes(b"AAA")
    (d / "clip02.mp4").write_bytes(b"BBB")
    new = tmp_path / "dl.mp4"
    new.write_bytes(b"BBB")
    assert fl.duplicate_of(str(new), str(d), "clip03") == "clip02"
    assert fl.duplicate_of(str(new), str(d), "clip02") is None  # ghi đè chính nó thì không tính
    new.write_bytes(b"CCC")
    assert fl.duplicate_of(str(new), str(d), "clip03") is None
