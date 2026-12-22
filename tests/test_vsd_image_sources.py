"""Ảnh thật cho Short VSD: Commons báo bận, ảnh gốc cỡ vừa, 429 của Cloudflare, thẻ nguồn phải nguyên văn."""
import io
import json
import urllib.error

import pytest
from PIL import Image

import hf_commons
from pipelines.vsd.auto import agy, media, rules, spec

BUSY = json.dumps({"error": {"code": "cirrussearch-too-busy-error"}}).encode()


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    monkeypatch.setattr(hf_commons.time, "sleep", lambda s: None)


def test_commons_busy_retries_then_raises(monkeypatch):
    replies = [BUSY, BUSY, b'{"query": {"pages": []}}']
    monkeypatch.setattr(hf_commons, "_get", lambda url: replies.pop(0))
    assert hf_commons._api(action="query") == {"query": {"pages": []}}
    monkeypatch.setattr(hf_commons, "_get", lambda url: BUSY)
    with pytest.raises(RuntimeError, match="too-busy"):
        hf_commons._api(action="query")
    monkeypatch.setattr(hf_commons, "_get", lambda url: b'{"error": {"code": "badvalue"}}')
    assert "error" in hf_commons._api(action="query")          # lỗi khác: như cũ, không thử lại


def test_busy_search_is_logged_not_silent(monkeypatch):
    monkeypatch.setattr(hf_commons, "_get", lambda url: BUSY)
    logs = []
    assert media.commons_search("Co Loa", log=lambda *a, **k: logs.append(a)) == []
    assert logs[0][2] == "commons_error" and "too-busy" in logs[0][3]


@pytest.mark.parametrize("size,want", [((900, 700), None), ((900, 600), 500), ((3000, 2000), 1920)])
def test_mid_size_original_is_not_shrunk_below_gate(monkeypatch, tmp_path, size, want):
    monkeypatch.setattr(hf_commons, "CACHE", tmp_path)
    asked, urls = [], []

    def api(**p):
        asked.append(p.get("iiurlwidth"))
        ii = {"url": "orig", "width": size[0], "height": size[1], "extmetadata": {"LicenseShortName": {"value": "CC0"}}}
        if p.get("iiurlwidth"):
            ii["thumburl"] = "thumb"
        return {"query": {"pages": [{"imageinfo": [ii]}]}}

    def get(url):
        urls.append(url)
        b = io.BytesIO()
        Image.new("RGB", (64, 48)).save(b, "JPEG")
        return b.getvalue()
    monkeypatch.setattr(hf_commons, "_api", api)
    monkeypatch.setattr(hf_commons, "_get", get)
    monkeypatch.setattr(hf_commons, "_evidence", lambda *a: None)
    hf_commons.fetch("File:X.jpg")
    assert asked == ([None] if want is None else [None, want]) and urls == ["orig" if want is None else "thumb"]


@pytest.mark.parametrize("code,body,exc,exhausted", [
    (429, b"you have used up your daily free allocation of 10,000 neurons", media.CFQuota, True),
    (429, b"rate limited, slow down", media.CFUnavailable, False),
    (429, b"", media.CFQuota, True),
    (402, b"rate limited", media.CFQuota, True),
])
def test_cloudflare_429_only_daily_quota_locks_the_day(tmp_path, monkeypatch, code, body, exc, exhausted):
    from types import SimpleNamespace
    env = tmp_path / "cf.env"
    env.write_text("CF_ACCOUNT_ID=" + "a" * 32 + "\nCF_AI_TOKEN=tok\n")
    cfg = SimpleNamespace(state_dir=tmp_path, cf_env_file=env, cf_daily_neurons=8000, cf_neurons_per_image=500,
                          cf_model="@cf/black-forest-labs/flux-2-klein-4b")

    class Opener:
        def open(self, req, timeout=0):
            raise urllib.error.HTTPError(req.full_url, code, "x", {}, io.BytesIO(body))
    with pytest.raises(exc):
        media.cf_generate(cfg, "a lotus", tmp_path / "a.jpg", opener=Opener())
    day = media.cf_usage(cfg)[media._today()]
    assert bool(day.get("exhausted")) is exhausted and day["errors"] == 1


def test_ai_review_prompt_says_what_to_draw():
    p = agy.image_prompt(["a.jpg"], "ai", {"a.jpg": "trống đồng Đông Sơn"})
    assert "trống đồng Đông Sơn" in p and "sai dáng" in p
    assert "sai dáng" not in agy.image_prompt(["a.jpg"], "ai")


def test_source_card_only_shows_verbatim_text():
    topic = {"facts": [{"id": "f1", "text": "Năm 1427 quân Minh thua ở Chi Lăng.", "source": "s1"}],
             "sources": [{"id": "s1", "name": "Đại Việt sử ký toàn thư", "where": "q10"}]}
    card = lambda text: next(c for c in spec._text_cands(1, {"text": text, "facts": ["f1"]}, topic)  # noqa: E731
                             if c["device"] == "source_card")
    assert card("quân Minh thua ở Chi Lăng")["snippet"] == "quân Minh thua ở Chi Lăng"
    assert card("Rồi ông phải rút quân về nước")["snippet"] == ""
    assert card("Rồi ông phải **rút quân về nước**.")["snippet"] == ""
    assert card("Rốt cuộc **quân Minh thua** đau")["snippet"] == "[[QUÂN MINH THUA]]"


def test_source_card_paraphrase_is_rejected_before_review():
    topic = {"facts": [{"id": "f1", "text": "Ở Yên Giang nay còn bãi cọc gỗ.", "source": "s1"}],
             "sources": [{"id": "s1", "name": "Wikipedia tiếng Việt"}]}

    def issues(snippet):
        v = {"kind": "source", "source": "WIKIPEDIA", "snippet": snippet}
        return " | ".join(rules.draft_issues({"lines": [{"text": "a."}, {"text": "b.", "facts": ["f1"], "visual": v},
                                                        {"text": "c?"}]}, topic))
    assert "nguyên văn" not in issues("Ở [[Yên Giang]] nay còn bãi cọc")
    assert "nguyên văn" in issues("Bãi cọc còn ở Yên Giang")
