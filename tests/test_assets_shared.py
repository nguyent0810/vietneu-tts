"""Kho ảnh AI chung (#650): shared-import, shared-pull, find loại trùng chéo kênh, mark-used."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("assets_shared_mod", ROOT / "library" / "tools" / "assets.py")
am = importlib.util.module_from_spec(spec)
spec.loader.exec_module(am)

BATCH = "20990101"
TODAY = date(2099, 1, 20)


def _rec(kenh: str, n: int, data: bytes) -> dict:
    sha = hashlib.sha256(data).hexdigest()
    ref = f"sdxl-{BATCH}-{kenh}-{n:04d}"
    return {
        "schema_version": "1.2.0", "asset_id": sha[:16], "kind": "img",
        "path": f"library_ai/{BATCH}/{kenh}/{ref}.jpg", "sha256": sha, "byte": len(data),
        "w": 1920, "h": 1080, "pham_vi": kenh, "tags": {"core": ["minh_hoa_chung"], "domain": ["nha_thanh"]},
        "source": {"type": "comfyui_sdxl", "ref": ref, "model": "m", "seed": n},
        "license": {"type": "AI Generated (Internal License)", "commercial_allowed": True},
        "ai_generated": True, "strip_mark": None, "video_da_dung": [], "prompt": "p " + ref,
        "host": "may-tao-anh", "hang_pham_vi": "kenh",
    }


@pytest.fixture
def batch(tmp_path: Path) -> Path:
    d = tmp_path / "src" / BATCH
    rows = []
    for kenh, n in (("bud", 1), ("bud", 2), ("fs", 1), ("cl", 1)):
        data = f"anh-{kenh}-{n}".encode()
        r = _rec(kenh, n, data)
        f = d / kenh / Path(r["path"]).name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
        rows.append(r)
    (d / "manifest.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return d


@pytest.fixture
def repo(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "repo"
    (root / "library" / "channels").mkdir(parents=True)
    return root, root / "library" / "assets" / "manifest.jsonl"


def test_shared_import_ghi_danh_muc_chep_anh_khong_nhan_doi(batch, repo):
    root, manifest = repo
    res = am.shared_import(batch, root=root, manifest_path=manifest, drop=[f"sdxl-{BATCH}-cl-0001"])
    assert res["imported"] == 3 and res["added"] == 3 and res["dropped"] == [f"sdxl-{BATCH}-cl-0001"]
    cat = [json.loads(x) for x in (root / "library/assets/shared" / f"{BATCH}.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(cat) == 3
    text = json.dumps(cat)
    assert "may-tao-anh" not in text and "library_ai" not in text and '"path"' not in text
    local = am.load_manifest(manifest)
    assert all(r["path"].startswith(f"output/asset_library/sdxl{BATCH}/") and (root / r["path"]).is_file() for r in local)
    assert am.check_assets(manifest, root)["status"] == "PASS"
    again = am.shared_import(batch, root=root, manifest_path=manifest, drop=[f"sdxl-{BATCH}-cl-0001"])
    assert again["added"] == 0 and again["total"] == 3


def test_shared_import_sha_lech_khong_ghi(batch, repo):
    root, manifest = repo
    (batch / "fs" / f"sdxl-{BATCH}-fs-0001.jpg").write_bytes(b"hong")
    res = am.shared_import(batch, root=root, manifest_path=manifest)
    assert res["errors"][0]["error"] == "sha_mismatch" and res["imported"] == 0
    assert not (root / "library/assets/shared").exists()


def test_shared_pull_thu_muc_gia_loc_pham_vi_va_kiem_sha(batch, repo, tmp_path, monkeypatch):
    root, manifest = repo
    am.shared_import(batch, root=root, manifest_path=manifest)
    # máy khác: chỉ có danh mục trong git, không có ảnh, manifest local rỗng
    other = tmp_path / "other"
    (other / "library" / "channels").mkdir(parents=True)
    cat_dir = other / "library/assets/shared"
    cat_dir.mkdir(parents=True)
    (cat_dir / f"{BATCH}.jsonl").write_bytes((root / "library/assets/shared" / f"{BATCH}.jsonl").read_bytes())
    om = other / "library/assets/manifest.jsonl"
    monkeypatch.setenv("AIGEN_SRC", str(batch.parent))
    res = am.shared_pull(BATCH, "bud,fs", root=other, manifest_path=om)
    assert res["fetched"] == 3 and res["added"] == 3 and not res["errors"]
    assert {r["pham_vi"] for r in am.load_manifest(om)} == {"bud", "fs"}
    assert am.check_assets(om, other)["status"] == "PASS"
    assert am.shared_pull(BATCH, "bud,fs", root=other, manifest_path=om)["already_present"] == 3
    # nguồn hỏng sha: bị từ chối
    (batch / "cl" / f"sdxl-{BATCH}-cl-0001.jpg").write_bytes(b"x")
    bad = am.shared_pull(BATCH, "cl", root=other, manifest_path=om)
    assert bad["errors"][0]["error"] == "sha_mismatch" and bad["added"] == 0


def test_shared_pull_thieu_aigen_src(repo, monkeypatch):
    root, manifest = repo
    monkeypatch.delenv("AIGEN_SRC", raising=False)
    with pytest.raises(ValueError, match="AIGEN_SRC"):
        am.shared_pull(BATCH, root=root, manifest_path=manifest)


def test_mark_used_ghi_dung_file_kenh_va_find_loai_trung_cheo_kenh(batch, repo):
    root, manifest = repo
    am.shared_import(batch, root=root, manifest_path=manifest)
    bud = [r for r in am.load_manifest(manifest) if r["pham_vi"] == "bud"]
    a, b = sorted(r["asset_id"] for r in bud)
    am.mark_used(a, "vid1", "fs", "2099-01-10", manifest_path=manifest)
    used = root / "library/assets/shared/used"
    assert [p.name for p in used.glob("*.jsonl")] == ["fs.jsonl"]
    row = json.loads((used / "fs.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert row == {"asset_id": a, "video": "vid1", "kenh": "fs", "ngay": "2099-01-10"}

    def ids(channel, **kw):
        return {r["asset_id"] for r in am.find_assets(pham_vi="bud", channel=channel, manifest_path=manifest,
                                                      root=root, today=TODAY, **kw)}
    # kênh khác dùng trong 30 ngày -> bị loại; kênh khác sau 30 ngày -> lại được
    assert a not in ids("bud") and b in ids("bud")
    assert a in ids("bud", allow_reuse=True)
    late = date(2099, 3, 1)
    got = {r["asset_id"] for r in am.find_assets(pham_vi="bud", channel="bud", manifest_path=manifest,
                                                 root=root, today=late)}
    assert a in got
    # cùng kênh: loại bất kể ngày
    got = {r["asset_id"] for r in am.find_assets(pham_vi="bud", channel="fs", manifest_path=manifest,
                                                 root=root, today=late)}
    assert a not in got
    # mỗi kênh một file riêng, không đụng nhau
    am.mark_used(b, "vid2", "bud", "2099-01-11", manifest_path=manifest)
    assert sorted(p.name for p in used.glob("*.jsonl")) == ["bud.jsonl", "fs.jsonl"]


def test_mark_used_khong_ghi_so_chung_cho_anh_ngoai_danh_muc(repo):
    root, manifest = repo
    am.write_manifest(manifest, [{"asset_id": "zz", "sha256": "0" * 64, "kind": "img", "path": "a.jpg",
                                  "pham_vi": "chung", "video_da_dung": []}])
    am.mark_used("zz", "v", "mim", "2099-01-01", manifest_path=manifest)
    assert not (root / "library/assets/shared").exists()


def test_cli_shared_import_va_find_allow_reuse(batch, repo, capsys):
    root, manifest = repo
    assert am.main(["shared-import", str(batch), "--root", str(root), "--manifest", str(manifest)]) == 0
    assert json.loads(capsys.readouterr().out)["imported"] == 4
    assert am.main(["find", "--pham-vi", "bud", "--allow-reuse", "--json", "--manifest", str(manifest), "--root", str(root)]) == 0
    assert len(json.loads(capsys.readouterr().out)) == 2


def test_mark_plan_used_ghi_so_chung_cho_anh_danh_muc_chung(batch, repo, monkeypatch):
    """Long đăng xong (upload_long -> asset_library.mark_plan_used) phải ghi shared/used/<kênh>.jsonl."""
    from tools.long import asset_library as AL
    monkeypatch.delenv("ASSET_MANIFEST", raising=False)
    root, manifest = repo
    am.shared_import(batch, root=root, manifest_path=manifest)
    recs = am.load_manifest(manifest)
    shared = sorted((r for r in recs if r["pham_vi"] == "bud"), key=lambda r: r["asset_id"])[0]
    local = {"asset_id": "rieng01", "sha256": "1" * 64, "kind": "img", "path": "output/rieng01.png",
             "pham_vi": "bud", "video_da_dung": []}
    am.write_manifest(manifest, recs + [local])            # ảnh riêng của kênh, không thuộc danh mục chung
    row = {"id": "L_bud_77", "series": "bud", "media": {
        "1": {"kind": "local", "path": shared["path"], "asset_id": shared["asset_id"]},
        "2": {"kind": "local", "path": local["path"], "asset_id": "rieng01"}}}
    res = AL.mark_plan_used(row, "L_bud_77", day="2099-01-10", root=root, manifest=manifest)
    assert set(res["marked"]) == {shared["asset_id"], "rieng01"}
    used = root / "library/assets/shared/used"
    assert [p.name for p in used.glob("*.jsonl")] == ["bud.jsonl"]
    lines = [json.loads(x) for x in (used / "bud.jsonl").read_text(encoding="utf-8").splitlines()]
    assert lines == [{"asset_id": shared["asset_id"], "video": "L_bud_77", "kenh": "bud", "ngay": "2099-01-10"}]
    AL.mark_plan_used(row, "L_bud_77", day="2099-01-11", root=root, manifest=manifest)   # chạy lại: không nhân đôi
    assert len((used / "bud.jsonl").read_text(encoding="utf-8").splitlines()) == 1
