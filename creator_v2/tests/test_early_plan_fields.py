"""F3: cổng plan_fields chạy sớm ở sync_topic_to_node (thất bại trước khi chép)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "tools" / "ops"), str(ROOT)]
import sync_topic_to_node as S  # noqa: E402


def make_root(tmp, plan):
    d = tmp / "data/long"
    (d / "t").mkdir(parents=True)
    (d / "_legacy_topics.json").write_text("[]", encoding="utf-8")
    (d / "t/spec.json").write_text(json.dumps({"channel": "CL"}), encoding="utf-8")
    if plan is not None:
        (d / "t/plan.md").write_text(plan, encoding="utf-8")


def test_sync_check_fails_on_missing_fields(tmp_path, monkeypatch):
    make_root(tmp_path, "dạng: a\n")
    monkeypatch.setattr(S, "ROOT", tmp_path)
    with pytest.raises(SystemExit) as e:
        S.check_plan_fields("t")
    assert "plan.md thiếu" in str(e.value)


def test_sync_check_skip_and_legacy(tmp_path, monkeypatch, capsys):
    make_root(tmp_path, "dạng: a\n")
    monkeypatch.setattr(S, "ROOT", tmp_path)
    S.check_plan_fields("t", "chủ kênh cho phép")
    assert "WARNING" in capsys.readouterr().out
    (tmp_path / "data/long/_legacy_topics.json").write_text('["t"]', encoding="utf-8")
    S.check_plan_fields("t")      # topic cũ: miễn
