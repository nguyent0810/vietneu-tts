"""Hồi quy PR 2 (video cộng đồng, 03/12): plan đã render (shotlist KHÔNG có `rebalance.stock_order`) qua làn stock và mô tả
YouTube cho ra ĐÚNG kết quả của code trước PR. Golden `tests/fixtures/stock_credits_backcompat.json` sinh bằng chính hai
harness dưới đây chạy trên `tools/pexels_long.py` + `tools/publish/upload_long.py` của origin/main 1d57382.

- Làn stock, cache ấm (sidecar `.source.json` kiểu cũ): `prepare` + `stock_sidecar` y hệt từng byte.
- Làn stock, cache lạnh (tải mới qua mạng giả): y hệt, chỉ thêm khoá `evidence` (thiết kế §2.8: Pexels tải mới ghi bằng chứng).
- Mô tả: bản đầy đủ y hệt; bản gọn chỉ đổi câu "…ghi ngay trên khung hình." (sai luật 04/11) thành câu mới.
"""
import hashlib
import importlib.util
import json
import os
import sys
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = Path(__file__).parent / "fixtures/stock_credits_backcompat.json"
OLD_NOTE = "Tác giả, giấy phép của từng tư liệu ghi ngay trên khung hình."
NEW_NOTE = "Giấy phép từng tư liệu lưu kèm hồ sơ video."

QUERIES = ["misty mountain forest", "lotus pond morning", "incense smoke close", "river boat dawn"]
ROW = {"id": "L_fs_bc2", "series": "fs", "script": ["a", "b", "c", "d"],
       "media": {"1": {"kind": "video", "provider": "pexels", "query": QUERIES[0]},
                 "2": {"kind": "image", "provider": "pexels", "query": QUERIES[1]},
                 "3": {"kind": "video", "provider": "pexels", "query": QUERIES[2],
                       "cuts": [{"kind": "video", "provider": "pexels", "query": QUERIES[3], "at": 1.5}]},
                 "4": {"kind": "museum", "ref": "met:5"}}}

CREDITS = [
    "Hanoi Old Quarter (25) (37601234) — Nguyen Van A, CC BY-SA 4.0, Wikimedia Commons",
    "Hanoi Old Quarter (12) (37605678) — Nguyen Van A, CC BY-SA 4.0, Wikimedia Commons",
    "Temple of Literature.jpg — Public domain, Wikimedia Commons",
    "Lotus — Jane Doe, CC BY 2.0 via Openverse",
    "Pexels: Tác giả 1 (https://www.pexels.com/video/clip-1/)",
    "Ảnh: Tác giả 2 — Pexels",
    "Bình gốm hoa lam — The Met, CC0",
    "Seated Buddha — Smithsonian National Museum of Asian Art, CC0",
    "",
]


def stock_harness(P, tmp: Path, warm: bool) -> dict:
    """Chạy `P.prepare` (mô-đun pexels_long bất kỳ) trên ROW với mạng giả; trả kết quả đã chuẩn hoá đường dẫn."""
    import asset_safety
    import stock_image
    from tools.long import media_blocklist  # noqa: F401
    saved = (stock_image.CACHE_DIR, stock_image.ENV_FILE, stock_image._get_json, urllib.request.urlopen,
             asset_safety.assert_asset_safe_for_assembly, asset_safety.write_asset_safety_record, P.has_visible_text,
             P._slow_video, os.environ.get("MEDIA_BLOCKLIST"), os.environ.get("SOURCE_CAPACITY"))
    cache = tmp / "beat_assets"
    env = tmp / ".env"
    env.write_text("PEXELS_API_KEY=SECRET-pexels\n", encoding="utf-8")
    bl = tmp / "bl.json"
    bl.write_text(json.dumps({"entries": []}), encoding="utf-8")
    calls = []

    def get_json(url, headers=None):
        calls.append(url)
        q = [x for x in QUERIES if x.replace(" ", "+") in url][0]
        n = QUERIES.index(q)
        if "videos/search" in url:
            return {"videos": [{"id": 1000 + n, "url": f"https://www.pexels.com/video/v-{n}/", "duration": 12,
                                "user": {"name": f"Tác giả {n}"},
                                "video_files": [{"file_type": "video/mp4", "width": 1920, "height": 1080, "link": f"https://cdn/v{n}.mp4"}]}]}
        return {"photos": [{"id": 2000 + n, "url": f"https://www.pexels.com/photo/p-{n}/", "photographer": f"Nhiếp ảnh {n}",
                            "width": 4000, "height": 3000, "alt": "lotus",
                            "src": {"original": f"https://cdn/p{n}.jpg", "large2x": f"https://cdn/p{n}.jpg"}}]}

    class _R:
        def __init__(self, b):
            self.b = b

        def read(self):
            return self.b

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    try:
        stock_image.CACHE_DIR = cache
        stock_image.ENV_FILE = env
        stock_image._get_json = get_json
        urllib.request.urlopen = lambda req, timeout=None: _R(hashlib.sha256(req.full_url.encode()).digest() * 200)
        asset_safety.assert_asset_safe_for_assembly = lambda p: None
        asset_safety.write_asset_safety_record = lambda *a, **k: None
        P.has_visible_text = lambda p: False
        P._slow_video = lambda data, dur, *a, **k: b"SLOW" + data
        os.environ["MEDIA_BLOCKLIST"] = str(bl)
        os.environ["SOURCE_CAPACITY"] = str(tmp / "sc.json")
        if warm:   # cache ấm: sidecar kiểu cũ (không evidence), như mọi file đã đóng băng trước PR
            folder = cache / "pexels_long"
            folder.mkdir(parents=True, exist_ok=True)
            for n, q in enumerate(QUERIES):
                kind = "image" if n == 1 else "video"
                key = hashlib.sha256(f"pexels|{kind}|{q}".encode()).hexdigest()[:20]
                aid = str((2000 if kind == "image" else 1000) + n)
                f = folder / f"{key}_{aid}.{'jpg' if kind == 'image' else 'mp4'}"
                f.write_bytes(f"cached {q}".encode() * 600)
                f.with_suffix(".source.json").write_text(json.dumps(
                    {"provider": "pexels", "id": aid, "page": f"https://www.pexels.com/x/{n}/", "author": f"Cũ {n}",
                     "query": q, "filename": f.name}, ensure_ascii=False))
        out = P.prepare(json.loads(json.dumps(ROW)), avoid_ids=set())
        side = P.stock_sidecar(out)
    finally:
        (stock_image.CACHE_DIR, stock_image.ENV_FILE, stock_image._get_json, urllib.request.urlopen,
         asset_safety.assert_asset_safe_for_assembly, asset_safety.write_asset_safety_record, P.has_visible_text,
         P._slow_video, bl_env, sc_env) = saved
        for k, v in (("MEDIA_BLOCKLIST", bl_env), ("SOURCE_CAPACITY", sc_env)):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    text = json.dumps({"media": out["media"], "sidecar": side, "net_calls": len(calls)}, ensure_ascii=False, sort_keys=True)
    return json.loads(text.replace(str(cache.resolve()), "<CACHE>").replace(str(cache), "<CACHE>"))


def credits_harness(U, tmp: Path) -> dict:
    saved = U.OUT
    try:
        U.OUT = tmp
        (tmp / "L_c.render.json").write_text(json.dumps({"media_credits": CREDITS}, ensure_ascii=False), encoding="utf-8")
        return {"full": U.credits("L_c"), "compact": U.credits("L_c", compact=True), "missing": U.credits("L_none")}
    finally:
        U.OUT = saved


def load_module(path: Path, name: str):
    cwd = os.getcwd()
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    finally:
        os.chdir(cwd)   # upload_long chdir về gốc repo khi nạp
    return mod


def _strip_evidence(x):
    if isinstance(x, dict):
        return {k: _strip_evidence(v) for k, v in x.items() if k != "evidence"}
    if isinstance(x, list):
        return [_strip_evidence(v) for v in x]
    return x


@pytest.fixture
def golden():
    return json.loads(GOLDEN.read_text(encoding="utf-8"))


def test_lan_stock_cache_am_y_het_truoc_pr(tmp_path, golden):
    from tools import pexels_long as P
    assert stock_harness(P, tmp_path, warm=True) == golden["stock_warm"]


def test_lan_stock_cache_lanh_chi_them_evidence(tmp_path, golden):
    from tools import pexels_long as P
    got = stock_harness(P, tmp_path, warm=False)
    assert _strip_evidence(got) == golden["stock_cold"]
    srcs = [s.get("stock_source") or {} for v in got["media"].values() for s in [v, *v.get("cuts", [])] if s.get("provider") == "pexels"]
    assert srcs and all(s.get("evidence", {}).get("licence", {}).get("family") == "platform" for s in srcs)


def test_mo_ta_render_cu_y_het_truoc_pr(tmp_path, golden):
    U = load_module(ROOT / "tools/publish/upload_long.py", "upload_long_now")
    got = credits_harness(U, tmp_path)
    assert got["full"] == golden["credits"]["full"]
    assert got["missing"] == golden["credits"]["missing"]
    assert OLD_NOTE in golden["credits"]["compact"]
    assert got["compact"] == golden["credits"]["compact"].replace(OLD_NOTE, NEW_NOTE)
    assert "khung hình" not in got["compact"]


if __name__ == "__main__":   # sinh golden: python tests/test_backcompat_stock_credits.py <thư mục chứa bản origin/main>
    base = Path(sys.argv[1])
    sys.path.insert(0, str(ROOT))
    import tempfile
    P = load_module(base / "tools/pexels_long.py", "pexels_long_main")
    U = load_module(base / "tools/publish/upload_long.py", "upload_long_main")
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b, tempfile.TemporaryDirectory() as c:
        res = {"_note": "sinh từ origin/main 1d57382 bằng harness trong tests/test_backcompat_stock_credits.py",
               "stock_warm": stock_harness(P, Path(a), True), "stock_cold": stock_harness(P, Path(b), False),
               "credits": credits_harness(U, Path(c))}
    GOLDEN.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("ghi", GOLDEN)
