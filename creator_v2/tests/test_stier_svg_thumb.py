"""SVG nhỏ trên Commons: luôn xin PNG thu nhỏ, không tải .svg thô."""
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "stier"), str(ROOT / "motion"), str(ROOT)]
import build as B  # noqa: E402


class _Resp:
    def __init__(self, data):
        self._d = data

    def read(self):
        return self._d

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_small_svg_requests_raster_thumb(tmp_path, monkeypatch):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (10, 20, 30)).save(buf, "PNG")
    png = buf.getvalue()
    seen = []

    def fake_open(req, timeout=0):
        url = req.full_url
        seen.append(url)
        if "api.php" in url:
            ii = {"width": 145, "height": 145, "url": "https://x/At_sign.svg",
                  "extmetadata": {"LicenseShortName": {"value": "CC0"}, "Artist": {"value": "a"}}}
            if "iiurlwidth=1280" in url:
                ii["thumburl"] = "https://x/1280px-At_sign.svg.png"
            return _Resp(json.dumps({"query": {"pages": [{"imageinfo": [ii]}]}}).encode())
        assert url.endswith(".png"), url
        return _Resp(png)

    monkeypatch.setattr(B.urllib.request, "urlopen", fake_open)
    monkeypatch.setattr(B.time, "sleep", lambda *_: None)
    monkeypatch.setattr(B, "license_ok", lambda lic, mode: True)
    dst = tmp_path / "i1.jpg"
    B.fetch_img("File:At sign.svg", dst)
    assert dst.exists()
    assert any("iiurlwidth=1280" in u for u in seen)
