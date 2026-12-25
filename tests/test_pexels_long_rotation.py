"""pexels_long: xoay nhà video stock lúc đóng băng (thiết kế 03/12 §2.8). Fetch giả, không mạng, không ffmpeg."""
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

import asset_safety
import hf_stockvideo
import stock_image
from tools import pexels_long as P
from tools.long import source_capacity as SC


@pytest.fixture
def env(tmp_path, monkeypatch):
    e = tmp_path / ".env"
    e.write_text("PEXELS_API_KEY=SECRET-a\nPIXABAY_API_KEY=SECRET-b\nCOVERR_API_KEY=SECRET-c\n", encoding="utf-8")
    monkeypatch.setattr(stock_image, "ENV_FILE", e)
    monkeypatch.setattr(stock_image, "CACHE_DIR", tmp_path / "beat_assets")
    monkeypatch.setattr(hf_stockvideo, "CACHE", None)
    monkeypatch.setenv("SOURCE_CAPACITY", str(tmp_path / "sc.json"))
    bl = tmp_path / "bl.json"
    bl.write_text(json.dumps({"entries": []}), encoding="utf-8")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(bl))
    monkeypatch.setattr(asset_safety, "assert_asset_safe_for_assembly", lambda p: None)
    calls = []

    def _file(provider, query):
        root = stock_image.CACHE_DIR / ("pexels_long" if provider == "pexels" else f"stock_video/{provider}")
        root.mkdir(parents=True, exist_ok=True)
        f = root / f"{hashlib.sha1(query.encode()).hexdigest()[:8]}_{provider}.mp4"
        f.write_bytes(f"{provider}|{query}".encode() * 500)
        return f, {"provider": provider, "id": f"{provider[:2]}{len(calls)}", "page": f"https://{provider}/x", "author": "A",
                   "query": query, "filename": f.name}

    def pexels_fetch(kind, query, used, avoid_ids=(), channel=None, world=None):
        calls.append(("pexels", kind, query))
        return _file("pexels", query)

    def other_fetch(provider, query, used, avoid_ids=(), channel=None, world=None):
        calls.append((provider, "video", query))
        return _file(provider, query)

    monkeypatch.setattr(P, "fetch", pexels_fetch)
    monkeypatch.setattr(hf_stockvideo, "fetch", other_fetch)
    return calls


def _row(n=3, image=False):
    media = {str(i): {"kind": "video", "provider": "pexels", "query": f"mist {i}"} for i in range(1, n + 1)}
    if image:
        media[str(n + 1)] = {"kind": "image", "provider": "pexels", "query": "lotus"}
    return {"id": "L_rot", "series": "fs", "script": ["Câu " + " ".join(["chữ"] * 20)] * 30, "media": media}


def test_khong_stock_order_thi_y_nhu_cu(env):
    out = P.prepare(_row(3, image=True))
    assert [c[0] for c in env] == ["pexels"] * 4
    assert all(v["stock_source"]["provider"] == "pexels" for v in out["media"].values())


def test_xoay_nha_theo_chi_so_clip(env, monkeypatch):
    monkeypatch.setitem(__import__("tools.long.rebalance_config", fromlist=["x"]).SOURCE_REGISTRY["coverr"], "enabled", True)
    out = P.prepare(_row(3, image=True), stock_order=("pixabay", "pexels", "coverr"))
    vids = [out["media"][str(i)] for i in (1, 2, 3)]
    assert [v["stock_source"]["provider"] for v in vids] == ["pixabay", "pexels", "coverr"]
    assert all(v["provider"] == "pexels" for v in vids)                       # làn stock giữ nguyên trong plan
    assert out["media"]["4"]["stock_source"]["provider"] == "pexels"           # ảnh: luôn Pexels
    side = P.stock_sidecar(out)
    assert [s.get("provider", "pexels") for s in side] == ["pixabay", "pexels", "coverr", "pexels"]
    assert "provider" not in side[1]
    for v in vids:
        assert P.frozen_asset(v).is_file()


def test_coverr_tat_thi_bo_qua(env):
    out = P.prepare(_row(3), stock_order=("pixabay", "pexels", "coverr"))
    assert "coverr" not in {c[0] for c in env}
    assert [out["media"][str(i)]["stock_source"]["provider"] for i in (1, 2, 3)] == ["pixabay", "pexels", "pixabay"]


def test_nha_chet_nhuong_nha_ke(env, monkeypatch):
    def down(provider, query, used, avoid_ids=(), channel=None, world=None):
        env.append((provider, "video", query))
        raise SC.SourceDown("pixabay:shared", "limited", "2026-12-04T07:00:00")
    monkeypatch.setattr(hf_stockvideo, "fetch", down)
    out = P.prepare(_row(3), stock_order=("pixabay", "pexels", "coverr"))
    assert all(out["media"][str(i)]["stock_path"] for i in (1, 2, 3))
    assert [c[0] for c in env].count("pixabay") == 1
    assert {out["media"][str(i)]["stock_source"]["provider"] for i in (1, 2, 3)} == {"pexels"}


def test_plan_cu_moi_nha_hong_van_dung_nhu_truoc_pr(env, monkeypatch):
    def bad(*a, **k):
        raise ValueError("Pexels video: hết file")
    monkeypatch.setattr(P, "fetch", bad)
    with pytest.raises(ValueError):        # origin/main: ValueError -> render_one báo "Pexels Long: …" (giữ cho plan cũ)
        P.prepare(_row(1))


def _all_video_bad(monkeypatch, image_ok=False):
    def pex(kind, query, used, avoid_ids=(), channel=None, world=None):
        if kind == "image" and image_ok:
            f = stock_image.CACHE_DIR / "pexels_long" / f"img_{query}.jpg"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(query.encode() * 900)
            return f, {"provider": "pexels", "id": "img", "query": query, "filename": f.name}
        raise ValueError("hết")

    def other(provider, *a, **k):
        raise SC.SourceDown(f"{provider}:shared", "limited")
    monkeypatch.setattr(P, "fetch", pex)
    monkeypatch.setattr(hf_stockvideo, "fetch", other)


def test_plan_can_lai_moi_nha_hong_ha_xuong_anh_stock(env, monkeypatch, capsys):
    _all_video_bad(monkeypatch, image_ok=True)
    out = P.prepare(_row(1), stock_order=("pixabay", "pexels"))
    spec = out["media"]["1"]
    assert spec["kind"] == "image" and spec["stock_fallback"] == "image" and P.frozen_asset(spec)
    assert "KHÔNG dừng render" in capsys.readouterr().out


def test_plan_can_lai_het_anh_stock_thi_reuse_anh_estab(env, monkeypatch):
    _all_video_bad(monkeypatch)
    row = _row(3)
    row["media"]["9"] = {"kind": "local", "path": "output/cl_staging/long/research/ai_media/x/ai_b001.png", "layout": "full"}
    out = P.prepare(row, stock_order=("pixabay", "pexels"))
    got = [out["media"][str(i)] for i in (1, 2)]
    assert all(g["kind"] == "local" and g["stock_fallback"] == "reuse" and g["path"].endswith("ai_b001.png") for g in got)
    assert len({tuple(g["crop"]) for g in got}) == 2                    # hai khung cắt khác nhau: không trùng byte
    assert "3" not in out["media"]          # ảnh đã đủ REUSE_MAX_USES (gốc + 2 reuse) -> beat thứ ba bỏ media, không lặp


def test_reuse_khong_lay_beat_vua_ha_va_sang_anh_ke(env, monkeypatch):
    """Review agy vòng cuối: beat vừa hạ xuống reuse không được thành nguồn reuse; ảnh thứ hai phải tới lượt."""
    _all_video_bad(monkeypatch)
    row = _row(4)
    row["media"]["9"] = {"kind": "local", "path": "output/cl_staging/long/research/ai_media/x/a.png", "layout": "full"}
    row["media"]["10"] = {"kind": "local", "path": "output/cl_staging/long/research/ai_media/x/b.png", "layout": "full"}
    out = P.prepare(row, stock_order=("pixabay", "pexels"))
    got = [out["media"][str(i)] for i in (1, 2, 3, 4)]
    assert [g["path"].rsplit("/", 1)[1] for g in got] == ["a.png", "a.png", "b.png", "b.png"]
    assert len({(g["path"], tuple(g["crop"])) for g in got}) == 4       # không trùng cặp (ảnh, khung cắt)


def test_reuse_giu_cuts_cua_beat(env, monkeypatch):
    _all_video_bad(monkeypatch)
    row = _row(1)
    row["media"]["9"] = {"kind": "local", "path": "output/cl_staging/long/research/ai_media/x/a.png", "layout": "full"}
    row["media"]["1"]["cuts"] = [{"at": 1.5, "kind": "local", "path": "output/cl_staging/long/research/ai_media/x/c.png"}]
    out = P.prepare(row, stock_order=("pixabay", "pexels"))
    assert out["media"]["1"]["stock_fallback"] == "reuse"
    assert out["media"]["1"]["cuts"] and out["media"]["1"]["cuts"][0]["path"].endswith("c.png")


def test_plan_can_lai_khong_con_gi_thi_bo_media_khong_dung(env, monkeypatch):
    _all_video_bad(monkeypatch)
    row = _row(2)
    row["media"]["2"]["cuts"] = [{"at": 1.5, "kind": "video", "provider": "pexels", "query": "cut q"}]
    out = P.prepare(row, stock_order=("pixabay", "pexels"))
    assert "1" not in out["media"] and "2" not in out["media"]


def test_tran_mem_nha_duoi_tran_hong_thi_dung_nha_da_day(env, monkeypatch):
    from tools.long import shotlist as S
    total = sum(S.est_duration(x) for x in _row()["script"])
    frozen = stock_image.CACHE_DIR / "stock_video/pixabay/old.mp4"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"old" * 500)
    row = _row(2)
    row["media"]["1"].update(stock_path=str(frozen), stock_sha256=hashlib.sha256(frozen.read_bytes()).hexdigest(),
                             stock_source={"provider": "pixabay", "id": "9"})

    def pex_down(*a, **k):
        raise SC.SourceDown("pexels:shared", "limited")
    monkeypatch.setattr(P, "fetch", pex_down)
    out = P.prepare(row, stock_order=("pixabay", "pexels"), per_source_cap=7.5 * 1.5 / total)   # pixabay đã đủ 1 clip
    assert out["media"]["2"]["stock_source"]["provider"] == "pixabay"     # vượt trần mềm thay vì dừng


def test_pexels_429_qua_guard_ghi_so_va_nhuong_pixabay(env, monkeypatch):
    import email.message
    import io
    import urllib.error

    def pex(kind, *a, **k):
        raise urllib.error.HTTPError("https://api.pexels.com/videos/search", 429, "x", email.message.Message(), io.BytesIO(b""))
    monkeypatch.setattr(P, "fetch", pex)
    out = P.prepare(_row(2), stock_order=("pexels", "pixabay"))
    assert [out["media"][str(i)]["stock_source"]["provider"] for i in (1, 2)] == ["pixabay", "pixabay"]
    assert SC.view("pexels:shared", SC.load())["state"] == "limited"


def test_pexels_5xx_ghi_loi_va_nhuong_pixabay(env, monkeypatch):
    import email.message
    import io
    import urllib.error

    def pex(kind, *a, **k):
        raise urllib.error.HTTPError("https://api.pexels.com/videos/search", 503, "x", email.message.Message(), io.BytesIO(b""))
    monkeypatch.setattr(P, "fetch", pex)
    out = P.prepare(_row(1), stock_order=("pexels", "pixabay"))
    assert out["media"]["1"]["stock_source"]["provider"] == "pixabay"
    assert SC.load()["pexels:shared"]["fails"] == 1


def test_http_404_khong_phan_loai_sang_nha_ke(env, monkeypatch):
    import email.message
    import io
    import urllib.error

    def other(provider, *a, **k):
        raise urllib.error.HTTPError("https://cdn/x.mp4", 404, "x", email.message.Message(), io.BytesIO(b""))
    monkeypatch.setattr(hf_stockvideo, "fetch", other)
    out = P.prepare(_row(1), stock_order=("pixabay", "pexels"))
    assert out["media"]["1"]["stock_source"]["provider"] == "pexels"
    assert SC.view("pixabay:shared", SC.load())["state"] == "ok"


def test_pexels_fetch_file_404_bo_ung_vien(tmp_path, monkeypatch):
    import email.message
    import io
    import urllib.error
    import urllib.request
    env_f = tmp_path / ".env"
    env_f.write_text("PEXELS_API_KEY=SECRET-a\n", encoding="utf-8")
    monkeypatch.setattr(stock_image, "ENV_FILE", env_f)
    monkeypatch.setattr(stock_image, "CACHE_DIR", tmp_path / "ba")
    monkeypatch.setattr(asset_safety, "assert_asset_safe_for_assembly", lambda p: None)
    monkeypatch.setattr(asset_safety, "write_asset_safety_record", lambda *a, **k: None)
    monkeypatch.setattr(P, "has_visible_text", lambda p: False)
    monkeypatch.setattr(P, "_slow_video", lambda d, dur, *a, **k: d)
    bl = tmp_path / "bl.json"
    bl.write_text(json.dumps({"entries": []}), encoding="utf-8")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(bl))
    vids = [{"id": i, "url": f"https://www.pexels.com/video/{i}/", "duration": 10, "user": {"name": "A"},
             "video_files": [{"file_type": "video/mp4", "width": 1920, "height": 1080, "link": f"https://cdn/{i}.mp4"}]}
            for i in (1, 2)]
    monkeypatch.setattr(stock_image, "_get_json", lambda url, headers=None: {"videos": vids})

    class R:
        def __init__(self, b):
            self.b = b

        def read(self):
            return self.b

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(req, timeout=None):
        if req.full_url.endswith("/1.mp4"):
            raise urllib.error.HTTPError(req.full_url, 404, "x", email.message.Message(), io.BytesIO(b""))
        return R(b"v" * 9000)
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    path, meta = P.fetch("video", "mist", set())
    assert meta["id"] == "2"


def test_tran_moi_nha_theo_giay(env):
    # 30 câu ~ vài trăm giây; per_source_cap nhỏ -> mỗi nhà tối đa 1 clip
    from tools.long import shotlist as S
    total = sum(S.est_duration(x) for x in _row()["script"])
    cap = 7.5 * 1.5 / total
    out = P.prepare(_row(3), stock_order=("pixabay", "pexels"), per_source_cap=cap)
    provs = [out["media"][str(i)]["stock_source"]["provider"] for i in (1, 2, 3)]
    assert provs == ["pixabay", "pexels", "pixabay"]    # cả hai đủ trần ở clip 3 -> không dừng render, về thứ tự xoay


def test_tran_bo_qua_nha_da_day(env):
    from tools.long import shotlist as S
    total = sum(S.est_duration(x) for x in _row()["script"])
    frozen = stock_image.CACHE_DIR / "stock_video/pixabay/old.mp4"      # clip Pixabay đã đóng băng sẵn trong bài
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"old" * 500)
    row = _row(2)
    row["media"]["1"].update(stock_path=str(frozen), stock_sha256=hashlib.sha256(frozen.read_bytes()).hexdigest(),
                             stock_source={"provider": "pixabay", "id": "9"})
    out = P.prepare(row, stock_order=("pixabay", "pexels"), per_source_cap=7.5 * 1.5 / total)   # 1 clip/nhà
    assert out["media"]["2"]["stock_source"]["provider"] == "pexels"     # xoay bắt đầu ở pixabay nhưng pixabay đã đủ
    assert [c[0] for c in env] == ["pexels"]


def test_frozen_asset_nhan_thu_muc_stock_video_va_chan_ngoai_cache(env, tmp_path):
    good = stock_image.CACHE_DIR / "stock_video/pixabay/a.mp4"
    good.parent.mkdir(parents=True)
    good.write_bytes(b"x" * 100)
    spec = {"stock_path": str(good), "stock_sha256": hashlib.sha256(good.read_bytes()).hexdigest()}
    assert P.frozen_asset(spec) == good.resolve()
    bad = tmp_path / "elsewhere.mp4"
    bad.write_bytes(b"x" * 100)
    with pytest.raises(ValueError):
        P.frozen_asset({"stock_path": str(bad), "stock_sha256": spec["stock_sha256"]})


def test_stock_sidecar_co_provider():
    row = {"media": {"1": {"kind": "video", "query": "q", "stock_source": {"id": "5", "provider": "pixabay"}},
                     "2": {"kind": "video", "query": "r", "stock_source": {"id": "6"}}}}
    assert P.stock_sidecar(row) == [{"line": 1, "kind": "video", "query": "q", "id": "5", "provider": "pixabay"},
                                    {"line": 2, "kind": "video", "query": "r", "id": "6"}]


def test_slow_video_max_h_none_giu_lenh_cu(monkeypatch):
    seen = []

    def run(args, **kw):
        seen.append(args)
        Path(args[-1]).write_bytes(b"o" * 5000)
        return subprocess.CompletedProcess(args, 0)
    monkeypatch.setattr(P.subprocess, "run", run)
    P._slow_video(b"d" * 10, 20)
    P._slow_video(b"d" * 10, 20, max_h=1080)
    vf0 = seen[0][seen[0].index("-vf") + 1]
    vf1 = seen[1][seen[1].index("-vf") + 1]
    assert vf0 == "setpts=1.25*PTS"
    assert vf1 == "setpts=1.25*PTS,scale=-2:'min(1080,ih)'"
    def norm(a, vf):
        return ["VF" if x == vf else Path(x).name if x.endswith(("in.mp4", "out.mp4")) else x for x in a]
    assert norm(seen[0], vf0) == norm(seen[1], vf1)                    # ngoài -vf, lệnh giữ nguyên


def test_pexels_the_gioi_co_bo_clip_doi_nay(tmp_path, monkeypatch):
    """bud_ancient: Pexels cũng theo STOCK_TAG_REJECT của thế giới, ở cả kết quả tìm mới lẫn bản đã cache; tập thường không đổi."""
    env_f = tmp_path / ".env"
    env_f.write_text("PEXELS_API_KEY=SECRET-a\n", encoding="utf-8")
    monkeypatch.setattr(stock_image, "ENV_FILE", env_f)
    monkeypatch.setattr(stock_image, "CACHE_DIR", tmp_path / "ba")
    monkeypatch.setattr(asset_safety, "assert_asset_safe_for_assembly", lambda p: None)
    monkeypatch.setattr(asset_safety, "write_asset_safety_record", lambda *a, **k: None)
    monkeypatch.setattr(P, "has_visible_text", lambda p: False)
    monkeypatch.setattr(P, "is_hdr", lambda p: False)
    monkeypatch.setattr(P, "vibe_reject", lambda *a: False)
    monkeypatch.setattr(P, "_slow_video", lambda d, dur, *a, **k: d)
    bl = tmp_path / "bl.json"
    bl.write_text(json.dumps({"entries": []}), encoding="utf-8")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(bl))
    vids = [{"id": i, "url": f"https://www.pexels.com/video/{slug}-{i}/", "duration": 10, "user": {"name": "A"},
             "video_files": [{"file_type": "video/mp4", "width": 1920, "height": 1080, "link": f"https://cdn/{i}.mp4"}]}
            for i, slug in ((1, "a-person-walking-on-the-road"), (2, "mist-over-the-forest"))]
    monkeypatch.setattr(stock_image, "_get_json", lambda url, headers=None: {"videos": vids})

    class R:
        def __init__(self, b):
            self.b = b

        def read(self):
            return self.b

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=None: R(req.full_url.encode() * 900))
    assert str(P.fetch("video", "mist", set(), channel="bud")[1]["id"]) == "1"
    # clip 1 nay đã nằm trong cache của cùng câu truy vấn
    assert str(P.fetch("video", "mist", set(), channel="bud", world="bud_ancient")[1]["id"]) == "2"


def test_freezer_pexels_the_gioi_co(tmp_path, monkeypatch):
    from tools.long.stock_freeze import Freezer
    bl = tmp_path / "bl.json"
    bl.write_text(json.dumps({"entries": []}), encoding="utf-8")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(bl))
    f = Freezer(tmp_path, "x")
    src = {"provider": "pexels", "id": 1, "url": "https://www.pexels.com/video/a-person-walking-on-the-road-1/"}
    assert "bud_ancient" in f._blocked(src, "bud", "bud_ancient")
    assert f._blocked(src, "bud", None) is None
    assert f._blocked({**src, "url": "https://www.pexels.com/video/mist-over-the-forest-2/"}, "bud", "bud_ancient") is None
