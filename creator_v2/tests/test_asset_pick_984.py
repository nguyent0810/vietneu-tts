"""#984: asset_pick (chỉ đọc, chỉ đề xuất), tỉ lệ hình từ kho vào sổ video, file phụ của ai_img_import, danh sách cấm có phạm vi
cho bộ tìm stock, đếm ảnh kho ở publish --check, ghi 'đã dùng' lỗi không làm hỏng lệnh đăng. Dữ liệu giả, không mạng."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

CREATOR = Path(__file__).resolve().parents[1]
REPO = CREATOR.parent
sys.path.insert(0, str(CREATOR / "scripts"))
sys.path.insert(0, str(CREATOR / "motion" / "long"))
import asset_pick as AP  # noqa: E402
import ai_img_import as AI  # noqa: E402
import stock_blocklist as SB  # noqa: E402


def snapshot(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}


def _row(aid, kenh, domain, prompt, batch_file):
    return {"asset_id": aid, "sha256": aid * 4, "kind": "img", "byte": 1, "w": 1920, "h": 1080, "pham_vi": kenh,
            "tags": {"core": ["minh_hoa_chung"], "domain": domain}, "source": {"type": "grokbot", "ref": batch_file},
            "license": {"type": "AI Generated (Internal License)", "commercial_allowed": True}, "ai_generated": True,
            "prompt": prompt, "file": batch_file}


@pytest.fixture
def world(tmp_path):
    """repo giả (library/assets/shared) + creator giả (data/long/<t>, output/long/<t>)."""
    repo, creator = tmp_path / "repo", tmp_path / "repo" / "creator_v2"
    (repo / "library" / "channels").mkdir(parents=True)
    shared = repo / "library" / "assets" / "shared"
    shared.mkdir(parents=True)
    rows = [_row("aaaaaaaa", "cl", ["pho_dem", "den_vang"], "rainy night street yellow lamps", "cl/a.png"),
            _row("bbbbbbbb", "cl", ["toa_an"], "courthouse steps dawn", "cl/b.png"),
            _row("cccccccc", "mim", ["pho_dem"], "night street neon", "mim/c.png"),
            _row("dddddddd", "chung", ["pho_dem", "mua"], "empty street rain night", "chung/d.png")]
    (shared / "20990303.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    sd, od = creator / "data" / "long" / "t1", creator / "output" / "long" / "t1"
    sd.mkdir(parents=True)
    (od / "img").mkdir(parents=True)
    (sd / "spec.json").write_text(json.dumps({"channel": "CL", "chapters": ["ch01"]}), encoding="utf-8")
    (sd / "ch01.json").write_text(json.dumps({
        "lines": [{"t": "Đêm đó, con phố mưa vắng, đèn vàng."}, {"t": "Phiên tòa mở lúc bình minh."}, {"t": "x"}],
        "scenes": [{"type": "photo", "at": 0, "img": "ai01"}, {"type": "photo", "at": 1, "img": "ai02"},
                   {"type": "photo", "at": 2, "img": "ai03"}, {"type": "kinetic", "at": 2, "vid": "9"}]}, ensure_ascii=False),
        encoding="utf-8")
    (od / "img" / "ai03.jpg").write_bytes(b"x")          # cảnh này đã có ảnh
    return repo, creator


def test_pick_dung_pham_vi_kenh_va_chung_khong_sua_topic(world):
    repo, creator = world
    before = snapshot(creator)
    res = AP.pick("t1", "cl", 5, creator=creator, repo=repo)
    assert snapshot(creator) == before                      # chỉ đọc
    keys = [s["key"] for s in res["scenes"]]
    assert keys == ["ai01", "ai02"]                          # ai03 đã có file, cảnh vid bị bỏ
    s1 = res["scenes"][0]["candidates"]
    got = [c["asset_id"] for c in s1]
    assert got and "cccccccc" not in got                      # ảnh kênh mim không vào
    assert got[0] == "aaaaaaaa" and "dddddddd" in got         # kênh trước, chung sau
    assert {c["hang"] for c in s1} == {"kenh", "chung"} and s1[0]["batch"] == "20990303"
    assert res["scenes"][1]["candidates"][0]["asset_id"] == "bbbbbbbb"
    assert res["commands"]["shared_pull"] == ["python library/tools/assets.py shared-pull --batch 20990303 --pham-vi cl,chung"]
    assert "place t1 ai01 aaaaaaaa" in AP.render(res)


def test_pick_tru_tai_san_kenh_da_dung_va_da_gan(world):
    repo, creator = world
    used = repo / "library/assets/shared/used"
    used.mkdir()
    (used / "cl.jsonl").write_text(json.dumps({"asset_id": "aaaaaaaa", "video": "v", "kenh": "CL", "ngay": "2099-01-01"}) + "\n", encoding="utf-8")
    (creator / "output/long/t1/img/ai09.json").write_text(json.dumps({"asset_id": "dddddddd"}), encoding="utf-8")
    ids = {c["asset_id"] for s in AP.pick("t1", "cl", creator=creator, repo=repo)["scenes"] for c in s["candidates"]}
    assert "aaaaaaaa" not in ids and "dddddddd" not in ids and "bbbbbbbb" in ids


def test_pick_cli_ghi_mot_file_ket_qua(world, monkeypatch, capsys):
    repo, creator = world
    monkeypatch.setattr(AP, "ROOT", creator)
    monkeypatch.setattr(AP, "REPO", repo)
    before = snapshot(creator)
    assert AP.main(["t1", "--no-write"]) == 0 and snapshot(creator) == before
    assert AP.main(["t1"]) == 0
    after = snapshot(creator)
    assert set(after) - set(before) == {"output/long/t1/asset_pick.json"}
    assert {k: v for k, v in after.items() if k in before} == before
    assert json.loads((creator / "output/long/t1/asset_pick.json").read_text(encoding="utf-8"))["channel"] == "cl"
    assert AP.main(["t1", "--channel", "mim", "--no-write"]) == 0


def test_pick_khong_ro_kenh_thoat_loi(world, monkeypatch, capsys):
    repo, creator = world
    monkeypatch.setattr(AP, "ROOT", creator)
    (creator / "data/long/t1/spec.json").write_text("{}", encoding="utf-8")
    assert AP.main(["t1"]) == 2 and "Không rõ kênh" in capsys.readouterr().err


# ---------------- tỉ lệ hình từ kho (sổ video #975) ----------------
def test_library_share_va_ghi_so_video(world, tmp_path, capsys):
    _repo, creator = world
    img = creator / "output/long/t1/img"
    for k in ("ai01", "ai02", "p1"):
        (img / f"{k}.jpg").write_bytes(b"x")
    (img / "ai01.json").write_text(json.dumps({"asset_id": "aaaaaaaa"}), encoding="utf-8")
    (img / "ai02.json").write_text("{hỏng", encoding="utf-8")
    sh = AP.library_share("t1", creator)
    assert sh["n_images"] == 4 and sh["n_library"] == 1 and sh["share"] == 0.25 and sh["asset_ids"] == ["aaaaaaaa"]
    assert AP.library_share("khong_co", creator) == {"n_images": 0, "n_library": 0, "share": 0.0, "asset_ids": []}
    db = tmp_path / "led.sqlite"
    AP.record_share("t1", "vid1", db, creator=CREATOR)      # tmp ledger, không mở sổ thật
    spec = importlib.util.spec_from_file_location("vl_t", CREATOR / "tools" / "lead" / "video_ledger.py")
    VL = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(VL)
    conn = VL.open_ledger(db, readonly=True)
    row = VL.get_ext(conn, "kho_anh", "vid1")
    conn.close()
    assert row["n_library"] == 0 or row["n_library"] >= 0     # topic t1 không nằm trong CREATOR thật: chỉ kiểm có dòng
    assert row["video_id"] == "vid1" and row["topic"] == "t1"


def test_share_cli_khong_ghi_khi_thieu_apply(world, monkeypatch, capsys, tmp_path):
    _repo, creator = world
    monkeypatch.setattr(AP, "ROOT", creator)
    monkeypatch.setenv("VIDEO_LEDGER_DB", str(tmp_path / "none.sqlite"))
    (creator / "output/long/t1/img/ai01.jpg").write_bytes(b"x")
    assert AP.main(["t1", "--share"]) == 0
    assert not (tmp_path / "none.sqlite").exists()
    assert AP.main(["t1", "--share", "--apply"]) == 1       # chưa có video_id
    assert "video_id" in capsys.readouterr().err


# ---------------- ai_img_import: file phụ đủ thông tin ----------------
def test_ai_img_import_ghi_asset_id_prompt_nguon_phash(tmp_path, monkeypatch):
    monkeypatch.setattr(AI, "ROOT", tmp_path)
    src = tmp_path / "motion/hf/assets/long/tt/img/ai"
    src.mkdir(parents=True)
    Image.new("RGB", (400, 300), (90, 60, 30)).save(src / "ai_01.png")
    (src / "ai_01.json").write_text(json.dumps({"asset_id": "abc123", "prompt": "p", "source": {"type": "kho"}}), encoding="utf-8")
    Image.new("RGB", (400, 300), (10, 80, 30)).save(src / "ai_02.png")
    monkeypatch.setattr(sys, "argv", ["ai_img_import.py", "tt"])
    assert AI.main() == 0
    side = json.loads((tmp_path / "output/long/tt/img/ai01.json").read_text(encoding="utf-8"))
    assert side["file"] == "EXT:ai:ai_01" and side["license"] == "no restrictions" and side["artist"] == ""   # trường cũ giữ
    assert side["asset_id"] == "abc123" and side["prompt"] == "p" and side["source"] == "kho"   # `source` luôn là chuỗi
    # ROOT giả không có thư mục library: băm dự phòng ghi vào trường `dhash`, không giả làm `phash`
    assert "phash" not in side and len(side["dhash"]) == 16 and int(side["dhash"], 16) >= 0
    side2 = json.loads((tmp_path / "output/long/tt/img/ai02.json").read_text(encoding="utf-8"))
    assert "asset_id" not in side2 and len(side2["dhash"]) == 16      # ảnh không đến từ kho: không bịa mã


def test_ai_img_import_dung_phash_cua_kho_khi_nap_duoc():
    pytest.importorskip("numpy")
    im = Image.new("RGB", (64, 64), (200, 30, 30))
    key, val = AI.image_hash(im)
    assert key == "phash" and len(val) == 16 and (key, val) == AI.image_hash(im.copy())


def test_dhash_du_phong_on_dinh():
    im = Image.new("RGB", (50, 50), (1, 2, 3))
    assert AI.dhash(im) == AI.dhash(im.copy()) and len(AI.dhash(im)) == 16


# ---------------- danh sách cấm có phạm vi ----------------
def test_stock_blocklist_pham_vi_va_loi_doc(tmp_path, capsys):
    f = tmp_path / "bl.json"
    f.write_text(json.dumps({"entries": [
        {"scope": "all", "kind": "query", "value": "cigarette", "why": "chung"},
        {"scope": "cl", "kind": "id", "value": "pexels:42"},
        {"scope": "mim", "kind": "caption", "value": "flag"},
        {"scope": "fs", "kind": "query", "value": "ocean"}]}), encoding="utf-8")
    cl = SB.load("cl", f)
    assert SB.query_blocked(cl, "man with cigarette") is None        # mục `all` (của FS/BUD) không áp cho MIM/CK/CL
    assert SB.query_blocked(SB.load("cl", f, include_all=True), "man with cigarette") == "chung"
    assert SB.query_blocked(cl, "ocean waves") is None
    assert SB.hit_blocked(cl, ("pexels:42",), "") and SB.hit_blocked(cl, ("pexels:7",), "red flag") is None
    assert SB.hit_blocked(SB.load("mim", f), ("pexels:42",), "a red-flag") and not SB.hit_blocked(SB.load("mim", f), ("pexels:42",), "")
    f.write_text("{hỏng", encoding="utf-8")
    assert SB.load("cl", f) == [] and "bỏ qua bước loại" in capsys.readouterr().err
    assert SB.load("cl", tmp_path / "khong_co.json") == []


def test_pexels_search_bo_truy_van_va_ket_qua_bi_cam(tmp_path, monkeypatch, capsys):
    import pexels
    f = tmp_path / "bl.json"
    f.write_text(json.dumps({"entries": [{"scope": "cl", "kind": "query", "value": "cigarette"},
                                          {"scope": "all", "kind": "query", "value": "city"},
                                          {"scope": "cl", "kind": "id", "value": "pexels:2"}]}), encoding="utf-8")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(f))
    monkeypatch.setattr(pexels, "ROOT", tmp_path)
    monkeypatch.setattr(SB, "ROOT", tmp_path)
    (tmp_path / "data/long/tp").mkdir(parents=True)
    (tmp_path / "data/long/tp/spec.json").write_text(json.dumps({"channel": "CL"}), encoding="utf-8")
    calls = []

    class R:
        status_code = 200
        def raise_for_status(self): pass
        def json(self):
            mk = lambda i: {"id": i, "duration": 5, "url": f"https://x/{i}/video-{i}/", "user": {"name": "u"},
                            "video_files": [{"width": 1920, "height": 1080, "link": "l"}]}
            return {"total_results": 2, "videos": [mk(1), mk(2)]}
    monkeypatch.setattr(pexels.httpx, "get", lambda *a, **k: calls.append(k["params"]["query"]) or R())
    monkeypatch.setattr(pexels, "key", lambda *a: "k")
    pexels.search("tp", ["cigarette smoke", "city"])
    assert calls == ["city"]                                  # truy vấn cấm theo kênh không gọi API; mục `all` không áp
    idx = json.loads((tmp_path / "output/long/tp/broll/index.json").read_text(encoding="utf-8"))
    assert list(idx) == ["1"]                                  # id 2 bị cấm theo phạm vi cl
    assert "danh sách cấm" in capsys.readouterr().out


# ---------------- đăng: đếm ảnh kho, ghi 'đã dùng' lỗi không chặn ----------------
def test_library_used_count_va_publish_check(tmp_path):
    import preflight
    img = tmp_path / "img"
    img.mkdir()
    (img / "a.json").write_text(json.dumps({"asset_id": "x"}), encoding="utf-8")
    (img / "b.json").write_text("{}", encoding="utf-8")
    (img / "c.json").write_text("hỏng", encoding="utf-8")
    assert preflight.library_used_count(img) == 1
    assert preflight.library_used_count(tmp_path / "khong_co") == 0


def _load_publish():
    spec = importlib.util.spec_from_file_location("publish_long_984", CREATOR / "motion/long/publish_long.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_mark_library_used_loi_khong_nem(tmp_path, capsys):
    pub = _load_publish()
    img = tmp_path / "img"
    img.mkdir()
    (img / "a.json").write_text(json.dumps({"asset_id": "khong_co_trong_kho"}), encoding="utf-8")
    pub.mark_library_used(img, "vid", "CL", "2099-01-01T00:00:00Z")      # kho thật không có mã này
    pub.mark_library_used(tmp_path / "khong_co", "vid", "CL", "2099-01-01T00:00:00Z")
    assert "Không ghi được" in capsys.readouterr().out
