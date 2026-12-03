"""hf_extmedia: khoá Europeana từ video_tool_clone/.env, `strict` (thiết kế 03/12 §2.4). HTTP giả, không mạng."""
import json
import urllib.error

import pytest

import hf_extmedia
import stock_image


class _Resp:
    def __init__(self, b):
        self._b = b

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


@pytest.fixture
def net(monkeypatch, tmp_path):
    monkeypatch.setattr(hf_extmedia, "CACHE", tmp_path / "ext")
    monkeypatch.setattr(hf_extmedia.time, "sleep", lambda *_a, **_k: None)
    monkeypatch.delenv("EUROPEANA_KEY", raising=False)
    seen = []
    state = {"body": {"items": []}}

    def urlopen(req, timeout=90):
        seen.append(req.full_url)
        if isinstance(state["body"], Exception):
            raise state["body"]
        return _Resp(json.dumps(state["body"]).encode())
    monkeypatch.setattr(hf_extmedia.urllib.request, "urlopen", urlopen)
    return seen, state


def test_europeana_dung_khoa_trong_env_file(net, tmp_path, monkeypatch, capsys):
    seen, _ = net
    env = tmp_path / ".env"
    env.write_text("EUROPEANA_KEY=SECRET-eu\n", encoding="utf-8")
    monkeypatch.setattr(stock_image, "ENV_FILE", env)
    hf_extmedia.search("pagoda tonkin", srcs=("europeana",))
    assert "wskey=SECRET-eu" in seen[-1]
    monkeypatch.setattr(stock_image, "ENV_FILE", tmp_path / "khong-co.env")
    hf_extmedia.search("pagoda tonkin", srcs=("europeana",))
    assert "wskey=api2demo" in seen[-1]
    assert "SECRET" not in capsys.readouterr().out


def test_search_strict(net, tmp_path, monkeypatch, capsys):
    _, state = net
    monkeypatch.setattr(stock_image, "ENV_FILE", tmp_path / "khong-co.env")
    state["body"] = urllib.error.HTTPError("https://api/?wskey=SECRET-1", 503, "down", {}, None)
    assert hf_extmedia.search("x", srcs=("wellcome",)) == []
    assert "wellcome lỗi" in capsys.readouterr().out
    with pytest.raises(urllib.error.HTTPError):
        hf_extmedia.search("x", srcs=("wellcome",), strict=True)
