"""Công cụ look PR 1: look_sheet (test 28), look_calibrate tone-ref, prepare stock gọi tone, hf_cleanup thấy cache tone."""
import hashlib
import json
import os
import time

import numpy as np
from PIL import Image

import hf_cleanup
import hf_tone
from tools.long import look_calibrate as LC
from tools.long import look_sheet as LS
from tools.long import media_plan as M

WORDS = " ".join(["chữ"] * 20)


def _img(p, rgb, seed=0):
    a = np.clip(np.full((90, 160, 3), rgb, np.float32) + np.random.default_rng(seed).normal(0, 10, (90, 160, 3)), 0, 255)
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(a.astype(np.uint8)).save(p, quality=92)
    return p


def test_look_sheet_bon_media(tmp_path, monkeypatch):
    """Test 28: plan tạm 4 media (xem thử --tone, plan không bật look) -> JPEG đúng cỡ, plan không bị ghi."""
    monkeypatch.setattr(M, "ROOT", tmp_path)
    rel = "output/cl_staging/long/research/ai_media/fs_t/"
    files = {"1": _img(tmp_path / rel / "ai_b001.png", (60, 45, 35)), "2": _img(tmp_path / "c" / "m.jpg", (200, 190, 170), 1),
             "3": _img(tmp_path / "c" / "bw.jpg", (130, 130, 130), 2), "4": _img(tmp_path / "c" / "px.jpg", (90, 130, 170), 3)}
    gray = files["3"]
    Image.fromarray(np.tile(np.linspace(0, 255, 160, dtype=np.uint8)[None, :, None], (90, 1, 3))).save(gray)
    media = {"1": {"kind": "local", "path": rel + "ai_b001.png"}, "12": {"kind": "museum", "ref": "m"},
             "20": {"kind": "commons", "file": "File:bw.jpg"}, "30": {"kind": "image", "provider": "pexels", "query": "q"}}
    paths = {"local": files["1"], "museum": files["2"], "commons": files["3"], "image": files["4"]}
    monkeypatch.setattr(M, "media_file", lambda s, fetch=False, **_kw: paths.get(s.get("kind")))
    row = {"id": "L_fs_t", "series": "fs", "script": [f"Câu {i} {WORDS}." for i in range(1, 41)], "media": media}
    before = json.dumps(row, sort_keys=True)
    items = LS.collect(row, None, tone="fs.1")
    assert json.dumps(row, sort_keys=True) == before   # xem thử: không đóng dấu plan thật
    assert [i["cat"] for i in items] == ["ai", "community", "archival", "stock"]
    assert [i["mode"] for i in items] == ["std", "std", "sepia", "std"]
    res = LS.summary(items, "fs.1")
    assert res["n"] == 4 and len(res["spread_before"]) == 3 and res["worst"]
    out = LS.draw(items, tmp_path / "sheet.jpg", "thử")
    with Image.open(out) as im:
        assert im.format == "JPEG" and im.width == LS.PAIRS_PER_ROW * (LS.CELL_W * 2 + 4) + (LS.PAIRS_PER_ROW + 1) * LS.GAP
        assert im.height > 2 * (LS.CELL_H + LS.LABEL_H)
    assert any(line.startswith("4 media") for line in LS.report_lines(res))


def test_spread():
    assert LS.spread([{"mean": [10, 0, 0]}, {"mean": [20, 2, 4]}]) == [5.0, 1.0, 2.0]
    assert LS.spread([{"mean": [10, 0, 0]}]) == [0.0, 0.0, 0.0]


def test_tone_ref(tmp_path, monkeypatch):
    data = tmp_path / "output/cl_staging/long"
    data.mkdir(parents=True)
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "DATA", data)
    for pid, series, rgb in (("L_fs_a", "fs", (70, 50, 35)), ("L_bud_b", "bud", (200, 200, 200))):
        (data / f"plan_{pid}.json").write_text(json.dumps([{"id": pid, "series": series}]), encoding="utf-8")
        for k in range(3):
            _img(tmp_path / M.media_rel(pid) / f"ai_b{k:03d}.png", rgb, k)
    ref = LC.tone_ref("fs")
    assert ref["n"] == 3 and 15 < ref["mean"][0] < 35 and ref["mean"][2] > 5
    assert LC.main(["dist", "fs"]) == 2


def test_prepare_stock_tinh_tone_giu_sha_goc(tmp_path, monkeypatch):
    import asset_safety
    import stock_image
    from tools import pexels_long as P
    monkeypatch.setattr(stock_image, "CACHE_DIR", tmp_path / "beat_assets")
    monkeypatch.setattr(asset_safety, "assert_asset_safe_for_assembly", lambda p: None)
    f = _img(stock_image.CACHE_DIR / "pexels_long" / "1.jpg", (90, 130, 170))
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    spec = {"kind": "image", "provider": "pexels", "query": "q", "stock_path": str(f), "stock_sha256": sha, "tone": "fs.1",
            "stock_source": {"provider": "pexels", "id": "1"}}
    out = P.prepare({"series": "fs", "media": {"1": spec}})
    assert out["media"]["1"]["stock_sha256"] == sha
    assert list(hf_tone.CACHE.rglob(f"{sha}_std.jpg"))
    shutil_free = P.prepare({"series": "fs", "media": {"1": {k: v for k, v in spec.items() if k != "tone"}}})
    assert "tone" not in shutil_free["media"]["1"]


def test_cleanup_thay_cache_tone(tmp_path, monkeypatch):
    old = tmp_path / "tone" / "fs.1" / "ab" / "x_std.jpg"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"x")
    new = old.with_name("y_std.jpg")
    new.write_bytes(b"y")
    t = time.time() - 50 * 86400
    os.utime(old, (t, t))
    assert hf_cleanup.stale_tree(tmp_path / "tone", 45) == [old]
    assert hf_cleanup.stale_tree(tmp_path / "khong_co", 45) == []
