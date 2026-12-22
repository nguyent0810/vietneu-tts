"""#984: kho chung nối sáu kênh: channel_of mở rộng, sổ đã dùng không phân biệt hoa thường, pHash file phụ, near-dup,
tìm theo nghĩa (bộ giả, không nạp model). Dữ liệu giả trong tmp; không mạng."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import random
from datetime import date
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("assets_984_mod", ROOT / "library" / "tools" / "assets.py")
am = importlib.util.module_from_spec(spec)
spec.loader.exec_module(am)

from tools.long import asset_library as AL  # noqa: E402

BATCH = "20990202"
TODAY = date(2099, 2, 20)


def _png(seed: int) -> bytes:
    import io
    rnd = random.Random(seed)
    im = Image.new("RGB", (64, 36))
    im.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(64 * 36)])
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def _rec(kenh: str, n: int, tags: list[str], prompt: str) -> tuple[dict, bytes]:
    data = _png(hash((kenh, n)) % 10_000)
    sha = hashlib.sha256(data).hexdigest()
    ref = f"sdxl-{BATCH}-{kenh}-{n:04d}"
    return {
        "schema_version": "1.2.0", "asset_id": sha[:16], "kind": "img",
        "path": f"library_ai/{BATCH}/{kenh}/{ref}.png", "sha256": sha, "byte": len(data), "w": 1920, "h": 1080,
        "pham_vi": kenh, "tags": {"core": ["minh_hoa_chung"], "domain": tags},
        "source": {"type": "comfyui_sdxl", "ref": ref}, "license": {"type": "AI Generated (Internal License)", "commercial_allowed": True},
        "ai_generated": True, "strip_mark": None, "video_da_dung": [], "prompt": prompt, "host": "x", "hang_pham_vi": "kenh",
    }, data


@pytest.fixture
def kho(tmp_path: Path):
    """repo giả có danh mục chung 1 lô (cl x2, mim x1, bud x1, chung x1), đã shared-import (có file ảnh trên máy)."""
    src = tmp_path / "src" / BATCH
    rows = []
    for kenh, n, tags, prompt in (("cl", 1, ["pho_dem", "den_vang"], "rainy night street with yellow lamps"),
                                  ("cl", 2, ["toa_an"], "courthouse steps at dawn"),
                                  ("mim", 1, ["may_chu"], "server room blue light"),
                                  ("bud", 1, ["quan_am"], "white statue pagoda"),
                                  ("chung", 1, ["pho_dem"], "empty night street rain")):
        r, data = _rec(kenh, n, tags, prompt)
        f = src / kenh / Path(r["path"]).name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
        rows.append(r)
    (src / "manifest.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    root = tmp_path / "repo"
    (root / "library" / "channels").mkdir(parents=True)
    manifest = root / "library" / "assets" / "manifest.jsonl"
    res = am.shared_import(src, root=root, manifest_path=manifest)
    assert not res["errors"]
    return root, manifest, rows


def sha_all(shared: Path) -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(shared.glob("*.jsonl"))}


def ids(root, manifest, **kw):
    return [r["asset_id"] for r in am.find_assets(manifest_path=manifest, root=root, today=TODAY, **kw)]


# ---------------- 1. bộ chọn nhận sáu kênh, BUD/FS giữ nguyên ----------------
def test_channel_of_giu_nguyen_bud_fs_va_nhan_kenh_ro_rang():
    for profile in ("bud", "bud_ancient", "bud_x"):
        assert AL.channel_of(profile) == "bud"
    for profile in ("fs", "fs_x", "mim", "cl", ""):
        assert AL.channel_of(profile) == "fs"          # không truyền kênh: hành vi cũ
    for ch in ("mim", "ck", "cl", "vsd", "bud", "fs"):
        assert AL.channel_of("fs", ch) == ch
        assert AL.channel_of("bud", ch.upper()) == ch   # chữ hoa vẫn nhận
    assert AL.channel_of("bud", "khac") == "bud"        # kênh lạ: về suy theo profile


def _pool(lib):
    return [(c["rec"]["asset_id"], c["kenh"]) for c in lib.pool]


def test_library_bud_fs_truoc_sau_giong_het(kho):
    root, manifest, rows = kho
    for profile in ("bud", "fs", "bud_ancient"):
        old = AL.Library("L_x_t", profile, root=root, manifest=manifest, today=TODAY)
        new = AL.Library("L_x_t", profile, root=root, manifest=manifest, today=TODAY, channel=AL.channel_of(profile))
        assert old.channel == new.channel
        assert _pool(old) == _pool(new) and old.rejected == new.rejected
        q = "đêm mưa phố night street pagoda"
        assert [(r["asset"], r["score"]) for r in old.rank(q)] == [(r["asset"], r["score"]) for r in new.rank(q)]
        scopes = {r["pham_vi"] for r in rows if r["asset_id"] in {a for a, _ in _pool(old)}}
        assert scopes <= ({"bud", "chung"} if old.channel == "bud" else {"chung"})   # BUD/FS đúng phạm vi cũ
    assert AL.Library("L_x_t", "bud", root=root, manifest=manifest, today=TODAY).channel == "bud"


def test_library_kenh_moi_dung_pham_vi_kenh_va_chung(kho):
    root, manifest, rows = kho
    lib = AL.Library("L_x_t", "fs", root=root, manifest=manifest, today=TODAY, channel="mim")
    scopes = {r["pham_vi"] for r in rows if r["asset_id"] in {a for a, _ in _pool(lib)}}
    assert lib.channel == "mim" and scopes == {"mim", "chung"}
    cl = AL.Library("L_x_t", "fs", root=root, manifest=manifest, today=TODAY, channel="cl")
    assert {r["pham_vi"] for r in rows if r["asset_id"] in {a for a, _ in _pool(cl)}} == {"cl", "chung"}


# ---------------- 2. sổ đã dùng không phân biệt hoa thường ----------------
def test_ban_ghi_cu_viet_hoa_van_loai_tai_san(kho):
    root, manifest, rows = kho
    cl_ids = [r["asset_id"] for r in rows if r["pham_vi"] == "cl"]
    a = cl_ids[0]
    used = root / "library/assets/shared/used"
    used.mkdir(parents=True, exist_ok=True)
    (used / "cl.jsonl").write_text(json.dumps({"asset_id": a, "video": "v", "kenh": "CL", "ngay": "2099-02-01"}) + "\n", encoding="utf-8")
    assert a not in ids(root, manifest, pham_vi="cl", channel="cl")
    # ghi bằng video_da_dung của manifest (đường cũ), kênh viết hoa
    (used / "cl.jsonl").unlink()
    recs = am.load_manifest(manifest)
    for r in recs:
        if r["asset_id"] == a:
            r["video_da_dung"] = [{"video_id": "v", "kenh": "CL", "ngay": "2099-02-10"}]
    am.write_manifest(manifest, recs)
    assert a not in ids(root, manifest, pham_vi="cl", channel="cl", exclude_used_days=365)
    assert a not in ids(root, manifest, pham_vi="cl", channel="CL", exclude_used_days=365)


def test_mark_used_luon_ghi_chu_thuong(kho):
    root, manifest, rows = kho
    a = next(r["asset_id"] for r in rows if r["pham_vi"] == "cl")
    am.mark_used(a, "vid", "CL", "2099-02-03", manifest_path=manifest, ngay_public="2099-02-05")
    am.mark_used(a, "vid", "cl", "2099-02-04", manifest_path=manifest)     # cùng video+kênh: không nhân đôi
    rec = next(r for r in am.load_manifest(manifest) if r["asset_id"] == a)
    assert [u["kenh"] for u in rec["video_da_dung"]] == ["cl"] and len(rec["video_da_dung"]) == 1
    assert (root / "library/assets/shared/used/cl.jsonl").is_file()


# ---------------- 3. pHash file phụ, near-dup ----------------
def test_phash_backfill_mac_dinh_khong_ghi_apply_ghi_file_phu(kho, capsys):
    root, manifest, rows = kho
    shared = root / "library/assets/shared"
    before = sha_all(shared)
    base = ["phash-backfill", "--shared", "--manifest", str(manifest), "--root", str(root)]
    assert am.main(base) == 0
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out["mode"] == "dry-run" and out["file_found"] == 5 and out["written"] == 0
    assert not (shared / "phash" / "phash.jsonl").exists() and sha_all(shared) == before
    assert am.main(base + ["--apply", "--scope", "cl"]) == 0
    side = am.load_phash_sidecar(shared)
    cl_ids = {r["asset_id"] for r in rows if r["pham_vi"] == "cl"}
    assert set(side) == cl_ids and all(len(h) == 16 for h in side.values())
    assert sha_all(shared) == before                                     # .jsonl cũ không đổi một byte
    assert "phash" not in {p.stem for p in shared.glob("*.jsonl")}      # file phụ không lẫn vào danh mục
    # find đọc thêm file phụ KHI ĐƯỢC BẬT (phash_sidecar=True); chạy lại apply không tính lại
    got = am.find_assets(pham_vi="cl", manifest_path=manifest, root=root, today=TODAY, phash_sidecar=True)
    assert all(g.get("phash") == side[g["asset_id"]] for g in got if g["asset_id"] in side)
    assert am.main(base + ["--apply", "--scope", "cl"]) == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1])["missing_hash"] == 0
    assert am.shared_catalog_ids(shared) == {r["asset_id"] for r in rows}


def test_phash_backfill_shared_cu_khong_doi_hanh_vi(kho, capsys):
    root, manifest, _ = kho
    assert am.main(["phash-backfill", "--manifest", str(manifest), "--root", str(root)]) == 0
    assert "phash_backfilled" in capsys.readouterr().out      # lệnh cũ ghi vào manifest local như trước
    assert not (root / "library/assets/shared/phash").exists()


def test_near_dup_in_cap_gan_nhau(kho, capsys):
    root, manifest, rows = kho
    shared = root / "library/assets/shared"
    cl = sorted(r["asset_id"] for r in rows if r["pham_vi"] == "cl")
    am._write_jsonl(am.phash_sidecar_path(shared), [{"asset_id": cl[0], "phash": "ffff0000ffff0000"},
                                                    {"asset_id": cl[1], "phash": "ffff0000ffff0001"},
                                                    {"asset_id": "xa", "phash": "0000ffff0000ffff"}, ])
    assert am.main(["near-dup", "--manifest", str(manifest), "--root", str(root)]) == 0
    cap = capsys.readouterr()
    assert f"{cl[0]} {cl[1]} khoảng cách 1" in cap.out and "xa" not in cap.out
    assert am.shared_near_dups(shared, 0) == []


def test_phash_sidecar_hong_khong_lam_hong_find(kho):
    root, manifest, _ = kho
    side = am.phash_sidecar_path(root / "library/assets/shared")
    side.parent.mkdir(parents=True)
    side.write_text("khong phai json\n{\"asset_id\": \"a\"}\n{\"asset_id\": \"b\", \"phash\": \"zz\"}\n", encoding="utf-8")
    assert am.load_phash_sidecar(side.parent.parent) == {}
    assert ids(root, manifest, pham_vi="cl")
    assert ids(root, manifest, pham_vi="cl", phash_sidecar=True)


def test_find_chi_doc_file_phu_khi_duoc_bat(kho):
    """Mặc định `find_assets` không đọc file phụ pHash: lời gọi cũ (BUD/FS) ra đúng kết quả cũ dù file phụ có hay không."""
    root, manifest, rows = kho
    recs = am.load_manifest(manifest)
    for r in recs:
        r.pop("phash", None)
    am.write_manifest(manifest, recs)
    before = am.find_assets(manifest_path=manifest, root=root, today=TODAY, pham_vi="bud", channel="bud")
    am._write_jsonl(am.phash_sidecar_path(root / "library/assets/shared"),
                    [{"asset_id": r["asset_id"], "phash": "ffff0000ffff0000"} for r in rows])
    after = am.find_assets(manifest_path=manifest, root=root, today=TODAY, pham_vi="bud", channel="bud")
    assert before == after and all(not r.get("phash") for r in after)
    on = am.find_assets(manifest_path=manifest, root=root, today=TODAY, pham_vi="bud", channel="bud", phash_sidecar=True)
    assert [r["asset_id"] for r in on] == [r["asset_id"] for r in after]
    assert on and all(r["phash"] == "ffff0000ffff0000" for r in on)


# ---------------- 4. tìm theo nghĩa (bộ giả) ----------------
class FakeEmbedder:
    name = "fake"

    def __init__(self, qvec):
        self.q = qvec

    def embed_text(self, text):
        return self.q

    def embed_images(self, paths):
        return [[1.0, 0.0] for _ in paths]


def test_semantic_find_xep_dung_thu_tu(kho):
    root, manifest, rows = kho
    emb = am._sibling("asset_embed")
    cl = sorted(r["asset_id"] for r in rows if r["pham_vi"] == "cl")
    cands = am.find_assets(pham_vi="cl", manifest_path=manifest, root=root, today=TODAY)
    vectors = {cl[0]: [0.0, 1.0], cl[1]: [1.0, 0.0]}
    out = am.semantic_find("x", cands, FakeEmbedder([1.0, 0.1]), vectors)
    got = [r["asset_id"] for r in out]
    assert got[0] == cl[1] and got.index(cl[1]) < got.index(cl[0])
    assert all("semantic_score" in r for r in out if r["asset_id"] in vectors)
    assert got[-1] not in vectors or len(got) == 2        # ảnh không có vector xếp cuối
    assert len(am.semantic_find("x", cands, FakeEmbedder([0.0, 1.0]), vectors, top=1)) == 1
    assert emb.cosine([1, 0], [0, 1]) == 0.0 and emb.cosine([], [1]) == 0.0


def test_find_semantic_cli_khong_vector_roi_ve_tag(kho, capsys):
    root, manifest, rows = kho
    args = ["find", "--pham-vi", "cl", "--semantic", "pho dem", "--json", "--manifest", str(manifest), "--root", str(root),
            "--embed-dir", str(root / "khong_co")]
    assert am.main(args) == 0
    cap = capsys.readouterr()
    assert "rơi về tìm theo tag" in cap.err
    got = json.loads(cap.out)
    assert got and all("pho_dem" in (r["tags"]["domain"]) for r in got)


def test_find_semantic_cli_co_vector_dung_bo_gia(kho, capsys, monkeypatch):
    root, manifest, rows = kho
    emb = am._sibling("asset_embed")
    cl = sorted(r["asset_id"] for r in rows if r["pham_vi"] == "cl")
    d = root / "vec"
    emb.save_vectors(d, emb.DEFAULT_MODEL, {cl[0]: [0.0, 1.0], cl[1]: [1.0, 0.0]})
    emb.get_embedder = lambda name=emb.DEFAULT_MODEL, root=None: FakeEmbedder([1.0, 0.0])
    monkeypatch.setattr(am, "_sibling", lambda name: emb)
    assert am.main(["find", "--pham-vi", "cl", "--semantic", "bat ky", "--json", "--manifest", str(manifest),
                    "--root", str(root), "--embed-dir", str(d)]) == 0
    assert json.loads(capsys.readouterr().out)[0]["asset_id"] == cl[1]


def test_embed_mac_dinh_chi_in_ke_hoach_va_thieu_model_thoat_khac_0(kho, capsys):
    root, manifest, rows = kho
    base = ["embed", "--manifest", str(manifest), "--root", str(root), "--embed-dir", str(root / "vec")]
    assert am.main(base) == 0
    out = json.loads(capsys.readouterr().out.splitlines()[0])
    assert out["mode"] == "dry-run" and out["can_tinh"] == 5 and not (root / "vec").exists()
    assert am.main(base + ["--apply"]) == 3                     # không có model CLIP trong repo giả
    assert "KHÔNG BẬT ĐƯỢC" in capsys.readouterr().err and not (root / "vec").exists()


def test_embed_missing_ghi_vector_voi_bo_gia(tmp_path):
    emb = am._sibling("asset_embed")
    f = tmp_path / "a.png"
    f.write_bytes(b"x")
    res = emb.embed_missing([("a1", f), ("a2", f)], FakeEmbedder([1, 0]), tmp_path / "v")
    assert res == {"computed": 2, "failed": 0, "had": 0}
    assert set(emb.load_vectors(tmp_path / "v", "fake")) == {"a1", "a2"}
    assert emb.embed_missing([("a1", f)], FakeEmbedder([1, 0]), tmp_path / "v")["had"] == 1
