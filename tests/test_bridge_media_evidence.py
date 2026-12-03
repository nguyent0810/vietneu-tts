"""Bằng chứng giấy phép tới kết quả render (thiết kế 03/12 §2.9): credit stock theo nhà thật, `media_evidence` song song
`media_credits`, batch render dời số câu chương và bỏ trùng."""
import hashlib
import json
from pathlib import Path

import pytest

import asset_safety
import hf_batch_render as B
import hyperframes_bridge as HB
import stock_image
from hf_evidence import Credit


@pytest.fixture
def stock(tmp_path, monkeypatch):
    monkeypatch.setattr(stock_image, "CACHE_DIR", tmp_path / "beat_assets")
    monkeypatch.setattr(HB, "HF_ASSETS", tmp_path / "assets")
    (tmp_path / "assets").mkdir()
    monkeypatch.setattr(asset_safety, "assert_asset_safe_for_assembly", lambda p: None)

    def make(provider, sub):
        f = stock_image.CACHE_DIR / sub / f"{provider}.mp4"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(provider.encode() * 2000)
        return {"kind": "video", "provider": "pexels", "query": "mist", "stock_path": str(f),
                "stock_sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
    return make


def test_resolve_media_stock_credit_theo_provider(stock):
    px = stock("pexels", "pexels_long")
    px["stock_source"] = {"provider": "pexels", "id": "1", "author": "An", "page": "https://www.pexels.com/video/a-1/"}
    _, _, credit, _ = HB.resolve_media(px, 1, "t", "FS", "landscape")
    assert credit == "Pexels: An (https://www.pexels.com/video/a-1/)" and credit.evidence is None   # chuỗi cũ y nguyên
    ev = {"source": "pixabay", "asset_id": "pixabay:7"}
    pb = stock("pixabay", "stock_video/pixabay")
    pb["stock_source"] = {"provider": "pixabay", "id": "7", "author": "Kanenori", "page": "https://pixabay.com/videos/id-7/",
                          "evidence": ev}
    _, _, credit, _ = HB.resolve_media(pb, 2, "t", "FS", "landscape")
    assert credit == "Pixabay: Kanenori (https://pixabay.com/videos/id-7/)" and credit.evidence == ev
    assert HB.evidence_of(credit, 2) == {**ev, "credit": str(credit), "line": 2}
    assert HB.evidence_of("chuỗi thường", 2) is None


def test_media_evidence_song_song_media_credits(tmp_path, monkeypatch):
    from PIL import Image
    project = tmp_path / "hf"
    (project / "compositions").mkdir(parents=True)
    src = Path(HB.__file__).parent / "hyperframes_short/compositions/inkwash_long.html"
    (project / "compositions/inkwash_long.html").write_text(src.read_text())
    assets = project / "assets"
    assets.mkdir()
    for i in (1, 2):
        Image.new("RGB", (160, 90), ("red", "blue")[i - 1]).save(assets / f"{i}.jpg")
    monkeypatch.setattr(HB, "HF_PROJECT", project)
    monkeypatch.setattr(HB, "HF_ASSETS", assets)
    ev = {"source": "smithsonian", "asset_id": "si:1"}

    def fake(spec, sid, *a, **k):
        credit = Credit("Seated Buddha — Smithsonian, CC0", ev) if sid == 1 else "Bình — The Met, CC0"
        return assets / f"{sid}.jpg", str(sid), credit, ""
    monkeypatch.setattr(HB, "resolve_media", fake)
    monkeypatch.setattr(HB.subprocess, "run", lambda *a, **k: pytest.fail("prepare_only không được chạy tiến trình"))
    script, wav = tmp_path / "s.txt", tmp_path / "a.wav"
    script.write_text("Câu một ở đây.\nCâu hai ở đây.\n")
    segs = [{"start": 0., "end": 4., "words": [{"w": w, "t": i * .5, "d": .5} for i, w in enumerate("Câu một ở đây.".split())]},
            {"start": 4., "end": 8., "words": [{"w": w, "t": 4 + i * .5, "d": .5} for i, w in enumerate("Câu hai ở đây.".split())]}]
    wav.with_suffix(".json").write_text(json.dumps({"segments": segs, "duration_s": 8}))
    media = {"1": {"kind": "museum", "ref": "si:1", "layout": "full"}, "2": {"kind": "museum", "ref": "met:2", "layout": "full"}}
    res = HB.render(script, wav, "bud", tmp_path / "o.mp4", style="inkwash_long", lane="long", media=media,
                    opts={"prepare_only": True})
    assert res["media_credits"] == ["Seated Buddha — Smithsonian, CC0", "Bình — The Met, CC0"]
    assert res["media_evidence"] == [{**ev, "credit": "Seated Buddha — Smithsonian, CC0", "line": 1}]
    json.dumps(res)   # Credit là str: kết quả vẫn ghi JSON được


def test_khong_evidence_thi_khong_them_khoa():
    assert HB._evidence_key([]) == {}


def test_batch_render_doi_so_cau_va_bo_trung():
    evs = B.shift_evidence([{"asset_id": "a", "cut": None, "line": 2}, {"asset_id": "b", "line": 3}], 40)
    assert [e["line"] for e in evs] == [42, 43]
    d = B.dedupe_evidence(evs + [{"asset_id": "a", "cut": None, "line": 50}])
    assert [(e["asset_id"], e["line"]) for e in d] == [("a", 42), ("b", 43)]


def test_stock_rotation_kw_chi_khi_shotlist_co_stock_order(tmp_path, monkeypatch):
    sl = tmp_path / "L.json"
    sl.write_text(json.dumps({"rebalance": {"caps": {"pexels": .28}}}))
    assert B.stock_rotation_kw(sl, {"series": "fs"}, "L") == {}
    from tools.long import visual_ledger as VL
    monkeypatch.setattr(VL, "community_refs", lambda *a, **k: {"pixabay:1", "si:2", "coverr:x", "pexels:3"})
    sl.write_text(json.dumps({"rebalance": {"stock_order": ["pixabay", "pexels"], "caps": {"stock_video_per_source": .12}}}))
    kw = B.stock_rotation_kw(sl, {"series": "fs"}, "L")
    assert kw == {"stock_order": ("pixabay", "pexels"), "per_source_cap": .12, "community_avoid": {"pixabay:1", "coverr:x"}}
