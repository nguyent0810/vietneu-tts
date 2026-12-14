import importlib.util
import json
import sys
import uuid
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "fetch_broll.py"


@pytest.fixture
def tmp_path():
    path = Path.cwd() / ("gh786-test-" + uuid.uuid4().hex)
    path.mkdir()
    return path


def test_vid_only_in_broll_cands_is_downloaded_and_indexed(tmp_path, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("fetch_broll_cands_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["fetch_broll.py", "topic"])
    chapter = tmp_path / "data/long/topic/ch01.json"
    chapter.parent.mkdir(parents=True)
    chapter.write_text(json.dumps({"scenes": [{"vid": 7}, {"vid": 8}]}), encoding="utf-8")
    topic_dir = tmp_path / "output/long/topic"
    topic_dir.mkdir(parents=True)
    (topic_dir / "broll_cands.json").write_text(json.dumps(
        {"7": {"files": [{"w": 1920, "h": 1080, "link": "cand-link"}]}}), encoding="utf-8")
    other = tmp_path / "output/long/other"
    other.mkdir(parents=True)
    (other / "broll_cands.json").write_text(json.dumps(
        {"8": {"files": [{"w": 1280, "h": 720, "link": "other-cand-link"}]}}), encoding="utf-8")
    calls = []

    class Response:
        content = b"y" * 11000
        def raise_for_status(self):
            pass

    class Client:
        def __init__(self, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def get(self, url):
            calls.append(url)
            return Response()

    monkeypatch.setattr(mod.httpx, "Client", Client)
    assert mod.main() == 0
    assert sorted(calls) == ["cand-link", "other-cand-link"]
    assert (topic_dir / "broll" / "7.mp4").is_file()
    index = json.loads((topic_dir / "broll" / "index.json").read_text(encoding="utf-8"))
    assert set(index) == {"7", "8"}
    assert "thiếu []" in capsys.readouterr().out
