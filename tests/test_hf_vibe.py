"""hf_vibe (look PR 2, thiết kế 04/12 §3, test 10–14): lớp tắt khi thiếu mô hình, margin + ngưỡng + shadow/enforce + mở bài,
cache theo nội dung, lệch văn hoá, kiểm sha256 trọng số, lọc sáng/trời xanh stock. Scorer giả, không torch/mạng."""
import io
import json

import numpy as np
import pytest
from PIL import Image

import hf_vibe
from tests.look_fakes import PROFILES, FakeScorer, save

REAL_WEIGHTS_DIR = hf_vibe.weights_dir   # conftest thay bằng lambda: None; test 14 cần bản thật


@pytest.fixture
def fake(tmp_path, monkeypatch):
    p = tmp_path / "profiles.json"
    p.write_text(json.dumps(PROFILES), encoding="utf-8")
    monkeypatch.setattr(hf_vibe, "PROFILES", p)
    monkeypatch.setattr(hf_vibe, "_PROF", {})
    sc = FakeScorer()
    monkeypatch.setattr(hf_vibe, "SCORER", sc)
    return sc


def test_khong_trong_so_thi_bo_qua(tmp_path, capsys):
    """Test 10: không mô hình -> available False, verdict skip (coi như đạt), một dòng cảnh báo to, không ném."""
    f = save(tmp_path / "a.jpg", "warm")
    assert hf_vibe.available() is False
    assert hf_vibe.verdict(f, profile_id="fs.1")["v"] == "skip"
    assert hf_vibe.embed_file(f) is None and hf_vibe.vibe(f, "fs.1") is None and hf_vibe.is_buddha(f) is False
    err = capsys.readouterr().err
    assert err.count("lớp vibe BỎ QUA") == 1


def test_margin_nguong_shadow_mo_bai(tmp_path, fake):
    """Test 11."""
    warm, neon, mid = (save(tmp_path / f"{n}.jpg", n) for n in ("warm", "neon", "mid"))
    assert hf_vibe.vibe(warm, "t.1")["s"] > 0.5 and hf_vibe.vibe(neon, "t.1")["s"] < -0.5
    assert hf_vibe.verdict(warm, profile_id="t.1")["v"] == "pass"
    v = hf_vibe.verdict(neon, profile_id="t.1")                # shadow: reject hạ thành warn, giữ would
    assert v["v"] == "warn" and v["would"] == "reject"
    assert hf_vibe.verdict(neon, profile_id="t.enf")["v"] == "reject"
    assert hf_vibe.verdict(mid, profile_id="t.enf")["v"] == "warn"
    assert hf_vibe.verdict(mid, profile_id="t.enf", opening=True)["v"] == "reject"   # opening_strict: warn -> reject
    assert hf_vibe.verdict(neon, profile_id="t.enf", curated=True)["v"] == "warn"     # catalog tuyển tay: không loại
    assert hf_vibe.verdict(warm, profile_id="khong_co")["v"] == "skip"


def test_cache_theo_noi_dung(tmp_path, fake):
    """Test 12: gọi hai lần chỉ mã hoá một lần; đổi tên file vẫn trúng cache; chữ cũng cache."""
    a = save(tmp_path / "a.jpg", "warm")
    v1 = hf_vibe.embed_file(a)
    b = tmp_path / "doi_ten.jpg"
    b.write_bytes(a.read_bytes())
    v2 = hf_vibe.embed_file(b)
    assert fake.image_calls == 1 and np.allclose(v1, v2, atol=1e-3)
    hf_vibe.embed_texts(["warm dusk"]); hf_vibe.embed_texts(["warm dusk"])
    assert fake.text_calls == 1
    hf_vibe._TEXT.clear()
    hf_vibe.embed_texts(["warm dusk"])   # đọc lại từ đĩa
    assert fake.text_calls == 1


def test_clip_lay_trung_binh_ba_khung(tmp_path, fake, monkeypatch):
    import hf_tone
    seen = []
    monkeypatch.setattr(hf_tone, "FRAMES", lambda p, fr: seen.append(tuple(fr)) or [Image.new("RGB", (32, 18), (150, 90, 40))] * len(fr))
    clip = tmp_path / "c.mp4"
    clip.write_bytes(b"\x00fake-mp4")
    assert hf_vibe.vibe(clip, "t.1")["s"] > 0.5 and seen == [(0.2, 0.5, 0.8)]


def test_van_hoa(tmp_path, fake):
    """Test 13: lời không khớp `when` -> không xét; ảnh không qua gate -> không xét; hard thắng xa -> reject; soft -> warn."""
    thai, viet, cn, land = (save(tmp_path / f"{n}.jpg", n) for n in ("thai", "viet", "cn", "land"))
    sets = ["worship_vn"]
    assert hf_vibe.culture(thai, "Bà ấy chưa về nhà", sets) is None          # "chưa" không phải "chùa"
    assert hf_vibe.culture(land, "Ngôi chùa trên núi", sets) is None          # ảnh phong cảnh: không qua gate
    c = hf_vibe.culture(thai, "Ngôi chùa trên núi", sets)
    assert c["v"] == "reject" and c["o"] == "th"
    assert hf_vibe.culture(viet, "Ngôi chùa trên núi", sets)["v"] == "pass"
    assert hf_vibe.culture(cn, "Ngôi chùa trên núi", sets)["v"] == "warn"
    v = hf_vibe.verdict(thai, profile_id="t.1", text_vi="Ngôi chùa trên núi")   # shadow: không loại
    assert v["v"] == "warn" and v["would"] == "reject" and "văn hoá" in v["why"]


def test_anh_phat(tmp_path, fake):
    assert hf_vibe.is_buddha(save(tmp_path / "b.jpg", "buddha")) is True
    assert hf_vibe.is_buddha(save(tmp_path / "l.jpg", "land")) is False


def test_trong_so_sai_sha(tmp_path, monkeypatch):
    """Test 14: file sai sha256 -> đổi tên .bad, None; không download thì không gọi mạng."""
    monkeypatch.setattr(hf_vibe, "weights_dir", REAL_WEIGHTS_DIR)
    monkeypatch.setattr(hf_vibe, "MODEL", {**hf_vibe.MODEL, "files": {"x.bin": ("rev", "0" * 64, 10)}})
    monkeypatch.setattr(hf_vibe.urllib.request, "urlopen", lambda *a, **k: pytest.fail("không được gọi mạng"))
    assert hf_vibe.weights_dir(download=False) is None
    monkeypatch.setattr(hf_vibe.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"0123456789"))
    assert hf_vibe.weights_dir(download=True) is None
    d = hf_vibe.MODEL_DIR / hf_vibe.MODEL["dir"]
    assert (d / "x.bin.bad").is_file() and not (d / "x.bin").exists()


def test_loc_sang_troi_xanh(tmp_path):
    """Lọc tất định cho stock (Lead 04/12): ảnh sáng -> bright; trời xanh 1/3 trên -> blue_sky; ảnh tối ấm -> đạt."""
    cfg = {"L": 55.0, "sky_frac": 0.30, "sky_b": -12.0, "sky_L": 45.0}
    sky = np.zeros((90, 160, 3), np.uint8)
    sky[:30] = (90, 150, 230)
    sky[30:] = (60, 50, 40)
    Image.fromarray(sky).save(tmp_path / "sky.jpg")
    Image.new("RGB", (160, 90), (235, 230, 220)).save(tmp_path / "bright.jpg")
    Image.new("RGB", (160, 90), (70, 50, 35)).save(tmp_path / "dark.jpg")
    s = hf_vibe.stock_bright(tmp_path / "sky.jpg", cfg)
    assert s["blue_sky"] and not s["bright"] and s["bad"]
    b = hf_vibe.stock_bright(tmp_path / "bright.jpg", cfg)
    assert b["bright"] and b["L"] > 80
    assert hf_vibe.stock_bright(tmp_path / "dark.jpg", cfg)["bad"] is False


def test_stock_verdict_shadow_va_ep(tmp_path, monkeypatch):
    """LOOK_STOCK_BRIGHT_REJECT None: shadow -> warn (would reject), enforce -> reject; True ép loại cả shadow. Không mô hình
    (vibe skip) vẫn lọc sáng."""
    from tools.long import rebalance_config as RC
    Image.new("RGB", (160, 90), (235, 230, 220)).save(tmp_path / "bright.jpg")
    f = tmp_path / "bright.jpg"
    monkeypatch.setattr(RC, "LOOK_STOCK_BRIGHT_REJECT", None)
    v = hf_vibe.stock_verdict(f, look={"vibe": "fs.1", "vibe_mode": "shadow"}, query="q")
    assert v["v"] == "warn" and v["would"] == "reject" and "quá sáng" in v["why"]
    assert hf_vibe.stock_verdict(f, look={"vibe": "fs.1", "vibe_mode": "enforce"})["v"] == "reject"
    monkeypatch.setattr(RC, "LOOK_STOCK_BRIGHT_REJECT", True)
    assert hf_vibe.stock_verdict(f, look={"vibe": "fs.1", "vibe_mode": "shadow"})["v"] == "reject"
    monkeypatch.setattr(RC, "LOOK_STOCK_BRIGHT_REJECT", False)
    assert hf_vibe.stock_verdict(f, look={"vibe": "fs.1", "vibe_mode": "enforce"})["v"] == "warn"
    log = (hf_vibe.CACHE / "scores.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(log) == 4 and json.loads(log[0])["kind"] == "stock"


# ---------------- vòng sửa review 04/12 ----------------
def test_thu_muc_trong_so_tu_worktree_ve_ban_chinh(tmp_path, monkeypatch):
    """Lead dời trọng số sang chunks_cache/models của bản checkout CHÍNH: worktree đọc file `.git` (gitdir: …/worktrees/x)
    để tìm; VIETNEU_MODEL_DIR thắng tất; repo đã có mô hình riêng thì dùng của nó."""
    main, wt = tmp_path / "main", tmp_path / "wt"
    (main / ".git" / "worktrees" / "wt").mkdir(parents=True)
    (main / "chunks_cache/models/clip-vit-base-patch32").mkdir(parents=True)
    wt.mkdir()
    (wt / ".git").write_text(f"gitdir: {main}/.git/worktrees/wt\n", encoding="utf-8")
    monkeypatch.delenv("VIETNEU_MODEL_DIR", raising=False)
    assert hf_vibe._model_dir(wt) == main / "chunks_cache/models"
    (wt / "chunks_cache/models/clip-vit-base-patch32").mkdir(parents=True)
    assert hf_vibe._model_dir(wt) == wt / "chunks_cache/models"
    assert hf_vibe._model_dir(main) == main / "chunks_cache/models"
    monkeypatch.setenv("VIETNEU_MODEL_DIR", str(tmp_path / "x"))
    assert hf_vibe._model_dir(wt) == tmp_path / "x"


def test_nap_mo_hinh_khong_doi_env(tmp_path, monkeypatch):
    """Review 04/12: không đặt HF_HUB_OFFLINE/TRANSFORMERS_OFFLINE vào os.environ (ảnh hưởng tiến trình khác); chỉ
    local_files_only=True. Torch/transformers giả (CI không có torch)."""
    import os
    import sys
    import types
    calls = []

    class FakeModel:
        def eval(self):
            return self

        def parameters(self):
            return []

    def pre(cls_name):
        def f(path, **kw):
            calls.append((cls_name, kw))
            return FakeModel()
        return staticmethod(f)
    tr = types.ModuleType("transformers")
    tr.CLIPModel = type("CLIPModel", (), {"from_pretrained": pre("model")})
    tr.CLIPProcessor = type("CLIPProcessor", (), {"from_pretrained": pre("proc")})
    th = types.ModuleType("torch")
    th.backends = types.SimpleNamespace(mps=types.SimpleNamespace(is_available=lambda: False))
    th.cuda = types.SimpleNamespace(is_available=lambda: False)
    monkeypatch.setitem(sys.modules, "transformers", tr)
    monkeypatch.setitem(sys.modules, "torch", th)
    monkeypatch.setattr(hf_vibe, "weights_dir", lambda download=False: tmp_path)
    before = dict(os.environ)
    assert hf_vibe._model() is not None and hf_vibe._STATE["device"] == "cpu"
    assert dict(os.environ) == before
    assert calls and all(kw.get("local_files_only") is True for _, kw in calls)


def test_float16_lan_dau_bang_lan_doc_cache(tmp_path, fake):
    a = save(tmp_path / "a.jpg", "mid")
    v1 = hf_vibe.embed_file(a)
    v2 = hf_vibe.embed_file(a)
    assert v1.dtype == v2.dtype and np.array_equal(v1, v2)


def test_verdict_nguong_null_khong_nem(tmp_path, fake, monkeypatch):
    prof = json.loads(hf_vibe.PROFILES.read_text(encoding="utf-8"))
    prof["vibe"]["t.null"] = {"pos": ["warm"], "neg": ["neon"], "reject_below": None, "warn_below": None}
    prof["vibe"]["t.hong"] = {"pos": ["warm"], "neg": ["neon"], "reject_below": "abc"}
    hf_vibe.PROFILES.write_text(json.dumps(prof), encoding="utf-8")
    monkeypatch.setattr(hf_vibe, "_PROF", {})
    neon = save(tmp_path / "n.jpg", "neon")
    assert hf_vibe.verdict(neon, profile_id="t.null")["v"] == "pass"
    assert hf_vibe.verdict(neon, profile_id="t.hong")["v"] == "skip"


@pytest.mark.parametrize("text,hit", [("Cả gia đình cùng ngồi ăn cơm.", False), ("Tiền đền bù giải phóng mặt bằng.", False),
                                      ("Họ đền ơn cha mẹ.", False), ("Bà ấy chưa về.", False),
                                      ("Sân đình làng rộn ràng ngày hội.", True), ("Ngôi chùa trên núi.", True)])
def test_when_that_khong_khop_gia_dinh_den_bu(text, hit):
    """agy #6: profiles.json THẬT: 'gia đình', 'đền bù', 'đền ơn', 'chưa' không kích hoạt worship_vn."""
    import re
    import unicodedata
    when = hf_vibe.culture_set("worship_vn")["when"]
    assert bool(re.search(rf"\b(?:{when})\b", unicodedata.normalize("NFC", text).lower())) is hit


def test_stock_verdict_mo_bai_va_text_vi_trong_log(tmp_path, fake):
    """agy #3, #5: stock trong 0–40 s: warn -> reject khi opening_strict (enforce); log ghi lời."""
    mid = save(tmp_path / "m.jpg", "mid")
    look = {"vibe": "t.enf", "vibe_mode": "enforce"}
    assert hf_vibe.stock_verdict(mid, look=look, text_vi="câu x")["v"] == "warn"
    assert hf_vibe.stock_verdict(mid, look=look, opening=True)["v"] == "reject"
    rec = json.loads((hf_vibe.CACHE / "scores.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert rec["text_vi"] == "câu x"
