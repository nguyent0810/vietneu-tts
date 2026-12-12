"""fetch_stock_imgs: tải EXT:pexels/pixabay còn thiếu, bỏ qua key đã có, sidecar đúng, không gọi mạng thật."""
import io
import json
import sys
from pathlib import Path

from PIL import Image

R = Path(__file__).resolve().parents[1]
for p in (R, R / "scripts", R / "motion" / "long"):
    sys.path.insert(0, str(p))
import fetch_stock_imgs as F  # noqa: E402


class Resp:
    def __init__(self, js=None, content=b""):
        self._js, self.content = js, content

    def json(self):
        return self._js


def _png(w, h):
    b = io.BytesIO()
    Image.new("RGB", (w, h), (10, 120, 200)).save(b, "PNG")
    return b.getvalue()


def _setup(tmp_path, imgs):
    d = tmp_path / "data" / "long" / "t"
    d.mkdir(parents=True)
    (d / "spec.json").write_text(json.dumps({"imgs": imgs}), encoding="utf-8")
    return tmp_path / "output" / "long" / "t" / "img"


def test_fetch_missing_only(tmp_path, monkeypatch):
    img = _setup(tmp_path, {"a": "EXT:pexels:11", "b": "EXT:pexels:12", "c": "File:X.jpg", "d": "EXT:pixabay:5"})
    img.mkdir(parents=True)
    (img / "b.jpg").write_bytes(b"keep")
    calls = []

    def fake(url, headers=None, params=None):
        calls.append(url)
        if url == "https://api.pexels.com/v1/photos/11":
            assert headers["Authorization"] == "K"
            return Resp({"photographer": "Ann", "alt": "cafe", "url": "https://p/11", "src": {"large2x": "https://img/11"}})
        if "pixabay.com/api" in url:
            assert params["id"] == "5"
            return Resp({"hits": [{"largeImageURL": "https://img/5", "user": "Bo", "tags": "a, b", "pageURL": "https://px/5"}]})
        return Resp(content=_png(3000, 1500))

    import pexels, pixabay
    monkeypatch.setattr(pexels, "key", lambda: "K")
    monkeypatch.setattr(pixabay, "key", lambda: "PK")
    monkeypatch.setattr(F, "_get", fake)
    assert F.run("t", root=tmp_path, log=lambda *_: None) == 0
    assert (img / "b.jpg").read_bytes() == b"keep" and not (img / "b.json").exists()
    assert Image.open(img / "a.jpg").width == 2400
    side = json.loads((img / "a.json").read_text(encoding="utf-8"))
    assert side == {"file": "EXT:pexels:11", "license": "Pexels License", "artist": "Ann", "title": "cafe",
                    "source": "pexels", "page": "https://p/11"}
    assert json.loads((img / "d.json").read_text(encoding="utf-8"))["license"] == "Pixabay Content License"
    assert not (img / "c.jpg").exists()
    assert not any("/12" in c for c in calls)


def test_failure_reports_nonzero(tmp_path, monkeypatch):
    _setup(tmp_path, {"a": "EXT:pexels:11"})
    import pexels
    monkeypatch.setattr(pexels, "key", lambda: "K")

    def boom(*a, **k):
        raise RuntimeError("429")
    monkeypatch.setattr(F, "_get", boom)
    assert F.run("t", root=tmp_path, log=lambda *_: None) == 1
