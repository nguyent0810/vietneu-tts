"""hf_stockvideo: Pixabay + Coverr (thiết kế 03/12 §2.7). HTTP giả, khoá giả SECRET-…, không ffmpeg/tesseract, không mạng."""
import email.message
import io
import json
import urllib.error

import pytest

import asset_safety
import hf_stockvideo as SV
import stock_image
from tools import pexels_long as PL
from tools.long import source_capacity as SC


class _Resp:
    def __init__(self, body):
        self._b = body

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def _http(code, body=b"", headers=None):
    h = email.message.Message()
    for k, v in (headers or {}).items():
        h[k] = v
    return urllib.error.HTTPError("https://pixabay.com/api/videos/?key=SECRET-px", code, "x", h, io.BytesIO(body))


@pytest.fixture
def net(monkeypatch, tmp_path):
    env = tmp_path / ".env"
    env.write_text("PIXABAY_API_KEY=SECRET-px\nCOVERR_API_KEY=SECRET-cv\n", encoding="utf-8")
    monkeypatch.setattr(stock_image, "ENV_FILE", env)
    monkeypatch.setattr(SV, "CACHE", tmp_path / "stock_video")
    monkeypatch.setattr(SV.time, "sleep", lambda *_a, **_k: None)
    monkeypatch.setattr(SV, "_LAST", {})
    monkeypatch.setenv("SOURCE_CAPACITY", str(tmp_path / "sc.json"))
    bl = tmp_path / "bl.json"
    bl.write_text(json.dumps({"entries": []}), encoding="utf-8")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(bl))
    monkeypatch.setattr(asset_safety, "assert_asset_safe_for_assembly", lambda p: None)
    monkeypatch.setattr(asset_safety, "write_asset_safety_record", lambda *a, **k: None)
    monkeypatch.setattr(PL, "has_visible_text", lambda p: False)
    monkeypatch.setattr(PL, "_slow_video", lambda data, dur, max_h=None: b"CUT" + data[:8] + b"\0" * 5000)
    state = {"handler": None, "seen": [], "headers": [], "methods": []}

    def urlopen(req, timeout=60):
        state["seen"].append(req.full_url)
        state["headers"].append(dict(req.header_items()))
        state["methods"].append(req.get_method())
        body = state["handler"](req.full_url)
        if isinstance(body, Exception):
            raise body
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        return _Resp(body)

    monkeypatch.setattr(SV.urllib.request, "urlopen", urlopen)
    return state


def _px_hit(i, tags="temple, pond, garden", w=(1920, 1080), large=(3840, 2160), **kw):
    return {"id": i, "pageURL": f"https://pixabay.com/videos/temple-{i}/", "type": "film", "tags": tags, "duration": 20,
            "user": f"user{i}", "isAiGenerated": False, "isGRated": True, "isLowQuality": False, "name": f"clip {i}",
            "description": "", "videos": {"large": {"url": f"https://cdn.pixabay.com/{i}/large.mp4", "width": large[0], "height": large[1]},
                                          "medium": {"url": f"https://cdn.pixabay.com/{i}/medium.mp4", "width": 1280, "height": 720},
                                          "small": {"url": f"https://cdn.pixabay.com/{i}/small.mp4", "width": w[0], "height": w[1]},
                                          "tiny": {"url": "t", "width": 640, "height": 360}}, **kw}


def test_pixabay_loc_ai_doc_va_do_phan_giai(net):
    hits = [_px_hit(1),                                                              # đền 4K ngang
            _px_hit(2, w=(1080, 1920), large=(2160, 3840)),                         # chùa dọc
            _px_hit(3, isAiGenerated=True),
            _px_hit(4, tags="temple, ai generated"),
            _px_hit(5, isLowQuality=True)]
    net["handler"] = lambda url: {"hits": hits}
    got = SV.search("pixabay", "temple pond")
    assert [c["id"] for c in got] == ["1"]
    assert got[0]["url"].endswith("/small.mp4") and (got[0]["w"], got[0]["h"]) == (1920, 1080)
    url = net["seen"][0]
    assert "video_type=film" in url and "safesearch=true" in url and "key=SECRET-px" in url


def test_bud_loai_ton_giao_khac_theo_tags(net):
    for tag in ("hindu", "shiva", "krishna", "iskcon", "jain", "church", "mosque", "christian", "islam"):
        c = {"provider": "pixabay", "id": "9", "tags": f"temple, {tag}, prayer", "title": "", "page": ""}
        assert SV.acceptable(c, "bud", None), tag
    ok = {"provider": "pixabay", "id": "9", "tags": "buddhist temple, lotus, pond", "title": "", "page": ""}
    assert SV.acceptable(ok, "bud", None) is None
    # đường dẫn trang cũng được soi (slug Pixabay)
    assert SV.acceptable({"provider": "pixabay", "id": "1", "tags": "temple", "page": "https://pixabay.com/videos/iskcon-temple-1/"},
                         "bud", None)


def test_fs_loai_dia_danh_ngoai_va_bud_ancient_loai_canh_hien_dai(net):
    assert SV.acceptable({"id": "1", "tags": "kyoto, temple"}, "fs", None)
    assert SV.acceptable({"id": "1", "tags": "kyoto, temple"}, "bud", None) is None
    assert SV.acceptable({"id": "1", "tags": "river, city, traffic"}, "bud", "bud_ancient")
    assert SV.acceptable({"id": "1", "tags": "river, forest, mist"}, "bud", "bud_ancient") is None


def test_pixabay_cache_24h(net, monkeypatch):
    net["handler"] = lambda url: {"hits": [_px_hit(1)]}
    t = [1_000_000.0]
    monkeypatch.setattr(SV.time, "time", lambda: t[0])
    SV.search("pixabay", "mist")
    SV.search("pixabay", "mist")
    assert len(net["seen"]) == 1
    t[0] += 23 * 3600
    SV.search("pixabay", "mist")
    assert len(net["seen"]) == 1
    t[0] += 2 * 3600
    SV.search("pixabay", "mist")
    assert len(net["seen"]) == 2
    cached = next((SV.CACHE / "pixabay" / "_search").glob("*.json")).read_text()
    assert "SECRET" not in cached


def test_pixabay_cloudflare_thanh_source_down(net, capsys):
    net["handler"] = lambda url: _http(429, b"<title>Just a moment...</title>", {"cf-mitigated": "challenge"})
    with pytest.raises(SC.SourceDown):
        SV.fetch("pixabay", "mist", set())
    assert SC.view("pixabay:shared", SC.load())["state"] == "limited"
    n = len(net["seen"])
    with pytest.raises(SC.SourceDown):       # lần kế: không gọi mạng
        SV.fetch("pixabay", "other query", set())
    assert len(net["seen"]) == n
    assert "SECRET" not in capsys.readouterr().out
    assert "SECRET" not in (SV.CACHE.parent / "sc.json").read_text() if (SV.CACHE.parent / "sc.json").exists() else True


def _cv_hit(i, **kw):
    return {"id": f"cv{i}", "title": f"Misty mountains {i}", "slug": f"misty-mountains-{i}", "description": "fog", "tags": ["mist", "mountain"],
            "duration": "14.5", "max_width": 3840, "max_height": 2160, "is_vertical": False, "is_ai_generated": False,
            "is_premium": False, "urls": {"mp4_download": f"https://cdn.coverr.co/{i}.mp4?token=TOK&key=SECRET-cv"}, **kw}


def test_coverr_bearer_va_loc_premium_ai_doc(net):
    hits = [_cv_hit(1, is_premium=True), _cv_hit(2, is_ai_generated=True), _cv_hit(3, is_vertical=True),
            _cv_hit(4, max_width=1280), _cv_hit(5, duration="3.0"), _cv_hit(6)]
    net["handler"] = lambda url: {"hits": hits, "total": 6, "page": 0, "pages": 1}
    got = SV.search("coverr", "misty mountains")
    assert [c["id"] for c in got] == ["cv6"] and got[0]["duration"] == 14.5
    assert net["headers"][0].get("Authorization") == "Bearer SECRET-cv"
    assert got[0]["page"] == "https://coverr.co/videos/misty-mountains-6-cv6"


def test_coverr_bang_chung_khong_chua_token(net):
    def handler(url):
        if url.startswith("https://api.coverr.co/videos?"):
            return {"hits": [_cv_hit(6)]}
        if "/stats/downloads" in url:
            return b"{}"
        return b"MP4" * 3000
    net["handler"] = handler
    path, meta = SV.fetch("coverr", "misty mountains", set(), channel="fs")
    ev = meta["evidence"]
    assert ev["file"]["source_url"] == "https://cdn.coverr.co/6.mp4"
    side = path.with_suffix(".source.json").read_text()
    assert "SECRET" not in side and "TOK" not in side
    assert "PATCH" in net["methods"]                 # báo lượt tải (khuyến nghị)
    assert ev["licence"]["family"] == "platform" and ev["snapshot"]["kind"] == "tracked_copy"


def test_fetch_ghi_source_json_co_evidence_va_cut(net):
    import hf_evidence as E
    net["handler"] = lambda url: {"hits": [_px_hit(214940)]} if "api/videos" in url else b"V" * 9000
    path, meta = SV.fetch("pixabay", "temple pond garden", set(), channel="bud")
    assert path.parent == SV.CACHE / "pixabay"
    side = json.loads(path.with_suffix(".source.json").read_text())
    assert side["provider"] == "pixabay" and side["id"] == "214940" and side["author"] == "user214940"
    ev = side["evidence"]
    assert E.validate(ev) == [] and ev["cut"]["speed"] == 0.8 and ev["cut"]["audio"] == "removed"
    assert ev["flags"]["ai_generated"] is False and ev["asset_id"] == "pixabay:214940"
    assert ev["credit"] == "Pixabay: user214940 (https://pixabay.com/videos/temple-214940/)"
    assert "SECRET" not in path.with_suffix(".source.json").read_text()
    # lần hai: cache file đóng băng, không gọi mạng
    n = len(net["seen"])
    p2, m2 = SV.fetch("pixabay", "temple pond garden", set(), channel="bud")
    assert p2 == path and len(net["seen"]) == n and m2["evidence"] == ev


def test_fetch_bo_id_da_dung_va_file_trung(net):
    net["handler"] = lambda url: {"hits": [_px_hit(1), _px_hit(2)]} if "api/videos" in url else (b"A" if "/1/" in url else b"B") * 9000
    path, meta = SV.fetch("pixabay", "mist", set(), avoid_ids={"pixabay:1"})
    assert meta["id"] == "2"


def test_fetch_file_404_bo_ung_vien_khong_khoa_nguon(net):
    def handler(url):
        if "api/videos" in url:
            return {"hits": [_px_hit(1), _px_hit(2)]}
        return _http(404) if "/1/" in url else b"B" * 9000
    net["handler"] = handler
    path, meta = SV.fetch("pixabay", "mist", set())
    assert meta["id"] == "2" and SC.view("pixabay:shared", SC.load())["state"] == "ok"


def test_fetch_bo_file_trung_sha256_trong_used(net):
    net["handler"] = lambda url: {"hits": [_px_hit(1), _px_hit(2)]} if "api/videos" in url else (b"A" if "/1/" in url else b"B") * 9000
    first, _ = SV.fetch("pixabay", "mist", set())
    import hashlib
    path, meta = SV.fetch("pixabay", "mist", {hashlib.sha256(first.read_bytes()).hexdigest()})
    assert meta["id"] == "2" and path != first


def test_coverr_loai_clip_vuong_hoac_doc_thieu_co(net):
    net["handler"] = lambda url: {"hits": [_cv_hit(1, max_width=3840, max_height=3840), _cv_hit(2, max_width=2160, max_height=3840),
                                           _cv_hit(3)]}
    assert [c["id"] for c in SV.search("coverr", "mist")] == ["cv3"]


def test_cache_tim_khong_ghi_token_va_tai_lai_url_moi(net):
    calls = {"single": 0}

    def handler(url):
        if url.startswith("https://api.coverr.co/videos?"):
            return {"hits": [_cv_hit(6)]}
        if url.startswith("https://api.coverr.co/videos/cv6?"):
            calls["single"] += 1
            return {"id": "cv6", "urls": {"mp4_download": "https://cdn.coverr.co/6.mp4?token=NEW"}}
        if "/stats/downloads" in url:
            return b"{}"
        return b"MP4" * 3000
    net["handler"] = handler
    SV.search("coverr", "mist")                       # ghi cache
    for f in (SV.CACHE / "coverr" / "_search").glob("*.json"):
        text = f.read_text()
        assert "TOK" not in text and "SECRET" not in text and "token=" not in text and "?" not in text
    path, meta = SV.fetch("coverr", "mist", set())    # ứng viên từ cache (không token) -> lấy URL mới qua API
    assert calls["single"] == 1 and any(u.endswith("6.mp4?token=NEW") for u in net["seen"])
    assert "NEW" not in path.with_suffix(".source.json").read_text()
    for f in SV.CACHE.rglob("*.json"):
        assert "token=" not in f.read_text()
