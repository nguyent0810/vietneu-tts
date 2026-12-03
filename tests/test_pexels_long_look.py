"""prepare + lọc vibe stock (look PR 2, thiết kế 04/12 §3.5, test 27): look=None y như cũ; có vibe -> ứng viên bị loại nhường
ứng viên kế (cache trước), tone vẫn tính cho file đóng băng, `stock_sha256` là sha file GỐC; shadow ghi `vibe` vào spec."""
import hashlib
import json

import numpy as np
import pytest
from PIL import Image

import hf_tone
import hf_vibe
from tools import pexels_long as P

LOOK = {"v": 1, "profile": "fs", "tone": "fs.2", "vibe": "fs.1", "vibe_mode": "enforce", "memory": []}


@pytest.fixture
def cache(tmp_path, monkeypatch):
    import asset_safety
    import stock_image
    monkeypatch.setattr(stock_image, "CACHE_DIR", tmp_path / "beat_assets")
    monkeypatch.setattr(asset_safety, "assert_asset_safe_for_assembly", lambda p: None)
    monkeypatch.setattr(P, "has_visible_text", lambda p, min_words=2: False)
    monkeypatch.setattr(stock_image, "load_keys", lambda: ("", ""))   # không mạng: hết cache -> ValueError
    folder = stock_image.CACHE_DIR / "pexels_long"
    folder.mkdir(parents=True)
    key = hashlib.sha256(b"pexels|image|misty mountain").hexdigest()[:20]
    files = []
    for k, rgb in enumerate([(235, 235, 240), (60, 50, 40)]):   # ứng viên 1 sáng (trời trắng), ứng viên 2 tối ấm
        f = folder / f"{key}_{k + 1}.jpg"
        a = np.clip(np.full((90, 160, 3), rgb, np.float32) + np.random.default_rng(k).normal(0, 6, (90, 160, 3)), 0, 255)
        Image.fromarray(a.astype(np.uint8)).save(f)
        (folder / f"{key}_{k + 1}.source.json").write_text(json.dumps({"provider": "pexels", "id": str(k + 1),
                                                                       "filename": f.name, "query": "misty mountain"}))
        files.append(f)
    return files


def row():
    return {"series": "fs", "script": ["Câu một."], "media": {"1": {"kind": "image", "provider": "pexels", "query": "misty mountain",
                                                                   "tone": "fs.2"}}}


def test_look_none_y_nhu_cu(cache, monkeypatch):
    monkeypatch.setattr(hf_vibe, "stock_verdict", lambda *a, **k: pytest.fail("không vibe thì không chấm"))
    out = P.prepare(row())
    assert out["media"]["1"]["stock_source"]["id"] == "1" and "vibe" not in out["media"]["1"]
    out = P.prepare(row(), look={**LOOK, "vibe": None})
    assert out["media"]["1"]["stock_source"]["id"] == "1"


def test_vibe_loai_ung_vien_dau_lay_ke(cache, monkeypatch):
    seen = []

    def fake(path, kind, query):
        seen.append((path.name, kind, query))
        return {"v": "reject", "why": "trời trắng"} if path == cache[0] else {"v": "pass"}
    monkeypatch.setattr(P, "VIBE", fake)
    out = P.prepare(row(), look=LOOK)
    spec = out["media"]["1"]
    assert spec["stock_source"]["id"] == "2" and seen[0][1:] == ("image", "misty mountain")
    assert spec["stock_sha256"] == hashlib.sha256(cache[1].read_bytes()).hexdigest()   # sha của file GỐC
    assert list(hf_tone.CACHE.rglob(f"{spec['stock_sha256']}_std*.jpg"))                # tone tính sau khi đóng băng
    assert P.VIBE is fake   # hook test giữ nguyên sau lượt


def test_loc_sang_that_shadow_ghi_canh_bao_enforce_loai(cache):
    """Hook thật (hf_vibe.stock_verdict, không mô hình): shadow -> giữ ứng viên sáng + `vibe` warn; enforce -> lấy ứng viên kế."""
    out = P.prepare(row(), look={**LOOK, "vibe_mode": "shadow"})
    spec = out["media"]["1"]
    assert spec["stock_source"]["id"] == "1" and spec["vibe"]["v"] == "warn" and spec["vibe"]["would"] == "reject"
    assert P.VIBE is None
    out = P.prepare(row(), look=LOOK)
    assert out["media"]["1"]["stock_source"]["id"] == "2" and "vibe" not in out["media"]["1"]


# ---------------- vòng sửa review 04/12 ----------------
def _mk_cache(folder, kind, query, n, ext):
    key = hashlib.sha256(f"pexels|{kind}|{query}".encode()).hexdigest()[:20]
    out = []
    for k in range(n):
        f = folder / f"{key}_{k + 1}.{ext}"
        f.write_bytes(f"{kind}-{k}".encode() * 50)
        (folder / f"{key}_{k + 1}.source.json").write_text(json.dumps({"provider": "pexels", "id": str(k + 1),
                                                                       "filename": f.name, "query": query}))
        out.append(f)
    return out


@pytest.mark.parametrize("n", [3, 8])
def test_moi_ung_vien_anh_bi_loai_ep_nhan_it_te_nhat(cache, monkeypatch, n):
    """Review 04/12 #3 (không xoay nhà, ảnh): mọi ứng viên bị loại (ít hơn / nhiều hơn trần) -> KHÔNG raise; nhận ứng viên ít
    tệ nhất (điểm cao nhất, không sáng) đã thấy, spec `vibe: {v: warn, forced: true}`."""
    import stock_image
    files = _mk_cache(stock_image.CACHE_DIR / "pexels_long", "image", "dark alley", n, "jpg")
    score = {f.name: -0.5 + 0.01 * k for k, f in enumerate(files)}
    score[files[1].name] = -0.07   # ít tệ nhất trong các ứng viên được chấm
    seen = []

    def fake(path, kind, query):
        seen.append(path.name)
        return {"v": "reject", "s": score[path.name], "why": "lệch vibe"}
    monkeypatch.setattr(P, "VIBE", fake)
    r = {"series": "fs", "script": ["Câu."], "media": {"1": {"kind": "image", "provider": "pexels", "query": "dark alley"}}}
    out = P.prepare(r, look=LOOK)
    spec = out["media"]["1"]
    assert spec["stock_source"]["id"] == "2" and spec["vibe"]["forced"] is True and spec["vibe"]["v"] == "warn"
    from tools.long import rebalance_config as RC
    assert len(seen) == min(n, RC.LOOK_MAX_FETCH_PER_BEAT)


def test_moi_clip_bi_loai_duong_xoay_nha(cache, monkeypatch, tmp_path):
    """Review 04/12 #3 (xoay nhà, video): mọi clip bị loại -> vẫn nhận clip (forced), không hạ beat, không raise."""
    import stock_image
    from tools.long import source_capacity as SC
    monkeypatch.setenv("SOURCE_CAPACITY", str(tmp_path / "cap.json"))
    monkeypatch.setattr(SC, "ready", lambda *a, **k: True)
    monkeypatch.setattr(P, "_slow_video", lambda data, d, max_h=None: data)
    _mk_cache(stock_image.CACHE_DIR / "pexels_long", "video", "river", 2, "mp4")
    monkeypatch.setattr(P, "VIBE", lambda path, kind, query: {"v": "reject", "s": -0.3, "why": "x"})
    r = {"series": "fs", "script": ["Câu."], "media": {"1": {"kind": "video", "provider": "pexels", "query": "river"}}}
    out = P.prepare(r, stock_order=("pexels",), look=LOOK)
    spec = out["media"]["1"]
    assert spec["kind"] == "video" and spec["vibe"]["forced"] is True and "stock_fallback" not in spec


def test_stock_ghi_van_hoa_va_mo_bai(cache, monkeypatch):
    """agy #4, #5: spec stock giữ `culture` của phán quyết; hook nhận cờ mở bài (câu 1 < 40 s) và lời câu."""
    got = []

    def verdict(path, *, look, query, text_vi, opening):
        got.append((text_vi, opening))
        return {"v": "warn", "s": -0.02, "why": "văn hoá", "culture": {"v": "warn", "set": "worship_vn", "o": "th", "p_o": 0.8, "p_e": 0.1}}
    monkeypatch.setattr(hf_vibe, "stock_verdict", verdict)
    r = row()
    r["script"] = ["Ngôi chùa cổ."]
    spec = P.prepare(r, look={**LOOK, "vibe_mode": "shadow"})["media"]["1"]
    assert spec["vibe"]["culture"]["o"] == "th" and got[0] == ("Ngôi chùa cổ.", True)


def test_hf_stockvideo_dung_loc_vibe(tmp_path, monkeypatch):
    import asset_safety
    import hf_stockvideo
    monkeypatch.setattr(hf_stockvideo, "CACHE", tmp_path / "sv")
    monkeypatch.setattr(asset_safety, "assert_asset_safe_for_assembly", lambda p: None)
    monkeypatch.setattr(P, "has_visible_text", lambda p, min_words=2: False)
    folder = tmp_path / "sv" / "pixabay"
    folder.mkdir(parents=True)
    key = hashlib.sha256(b"pixabay|video|river").hexdigest()[:20]
    for k in (1, 2):
        (folder / f"{key}_{k}.mp4").write_bytes(b"v%d" % k * 100)
        (folder / f"{key}_{k}.source.json").write_text(json.dumps({"id": str(k), "filename": f"{key}_{k}.mp4"}))
    monkeypatch.setattr(P, "VIBE", lambda path, kind, query: {"v": "reject" if path.name.endswith("_1.mp4") else "pass"})
    path, meta = hf_stockvideo.fetch("pixabay", "river", set())
    assert meta["id"] == "2"


def test_shotlist_look(tmp_path):
    import hf_batch_render as HB
    p = tmp_path / "sl.json"
    p.write_text(json.dumps({"look": {"tone": "fs.2", "vibe": None}}))
    assert HB.shotlist_look(p) is None
    p.write_text(json.dumps({"look": {"tone": "fs.2", "vibe": "fs.1"}}))
    assert HB.shotlist_look(p)["vibe"] == "fs.1"
    assert HB.shotlist_look(tmp_path / "khong_co.json") is None
