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


def test_new_project_flag_and_env():
    c = fl.load_config(env={"FLOW_LIB": "/tmp/fl"}, argv=["--video", "--queue", "q.md", "--new-project"], today="2026-12-10")
    assert c["new_project"] and fl.validate_config(c) == []
    c = fl.load_config(env={"FLOW_LIB": "/tmp/fl", "FLOW_NEW_PROJECT": "1"}, argv=["--video", "--queue", "q.md"], today="2026-12-10")
    assert c["new_project"] and fl.validate_config(c) == []
    assert not cfg(argv=["--probe"])["new_project"]
    c = fl.load_config(env={"FLOW_LIB": "/tmp/fl", "FLOW_NEW_PROJECT": "0"}, argv=["--video", "--queue", "q.md"], today="2026-12-10")
    assert not c["new_project"] and any("FLOW_PROJECT_URL" in e for e in fl.validate_config(c))


def test_project_url_from_info():
    info = '{"document":{"url":"https://flow.google.com/project/abc-123?x=1","title":"t"}}'
    assert fl.project_url_from_info(info) == "https://flow.google.com/project/abc-123"
    assert fl.project_url_from_info('{"document":{"url":"https://flow.google.com/"}}') == ""
