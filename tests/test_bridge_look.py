"""Bridge + tone (thiết kế 04/12 §4.4, test 23–25): stock có `tone` không nhận HOUSE_GRADE; media có `tone` đi bản dẫn xuất
của hf_tone (sau phóng to); composition không có `tone` ra HTML y như trước PR (golden dựng bằng code origin/main)."""
import hashlib
import json
import re
import shutil
from pathlib import Path

import pytest

import asset_safety
import hyperframes_bridge as HB
import stock_image

FIX = Path(__file__).parent / "fixtures" / "bridge_look_golden.json"


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Project HF tạm + cache stock tạm + fetch bảo tàng giả (không mạng, không ffmpeg)."""
    from PIL import Image
    project = tmp_path / "hf"
    (project / "compositions").mkdir(parents=True)
    src = Path(HB.__file__).parent / "hyperframes_short/compositions/inkwash_long.html"
    (project / "compositions/inkwash_long.html").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    assets = project / "assets"
    assets.mkdir()
    monkeypatch.setattr(HB, "HF_PROJECT", project)
    monkeypatch.setattr(HB, "HF_ASSETS", assets)
    monkeypatch.setattr(stock_image, "CACHE_DIR", tmp_path / "beat_assets")
    monkeypatch.setattr(asset_safety, "assert_asset_safe_for_assembly", lambda p: None)
    monkeypatch.setattr(HB, "_shrink_image", lambda s, d, max_h=2560: shutil.copy2(s, d))
    monkeypatch.setattr(HB.subprocess, "run", lambda *a, **k: pytest.fail("không được chạy tiến trình"))
    museum = tmp_path / "museum"
    museum.mkdir()
    for name, col in (("a", (200, 190, 170)), ("b", (90, 120, 160)), ("c", (40, 60, 50))):
        Image.new("RGB", (320, 180), col).save(museum / f"{name}.jpg", quality=95)
    import hf_museum
    from hf_evidence import Credit

    def fetch(ref):
        n = ref.split(":")[-1]
        return museum / f"{n}.jpg", Credit(f"Vật {n} — The Met, CC BY-SA 4.0",
                                            {"source": "met", "asset_id": ref, "licence": {"family": "by-sa", "name": "CC BY-SA 4.0"},
                                             "modifications": [], "file": {}})
    monkeypatch.setattr(hf_museum, "fetch", fetch)
    clip = stock_image.CACHE_DIR / "pexels_long" / "v1.mp4"
    clip.parent.mkdir(parents=True)
    clip.write_bytes(b"\x00fakevideo" * 500)
    stock = {"kind": "video", "provider": "pexels", "query": "mist river", "layout": "full", "stock_path": str(clip),
             "stock_sha256": hashlib.sha256(clip.read_bytes()).hexdigest(),
             "stock_source": {"provider": "pexels", "id": "1", "author": "An", "page": "https://www.pexels.com/video/a-1/"}}
    return {"tmp": tmp_path, "project": project, "stock": stock}


def compose(env, media: dict) -> dict:
    """Dựng composition (prepare_only) cho 3 câu -> {"tags": [thẻ media], "lines": [media của dòng]} (bỏ đường dẫn tạm)."""
    tmp = env["tmp"]
    script, wav = tmp / "s.txt", tmp / "a.wav"
    texts = ["Câu một ở đây.", "Câu hai ở đây.", "Câu ba ở đây."]
    script.write_text("\n".join(texts) + "\n", encoding="utf-8")
    segs = [{"start": 4. * k, "end": 4. * k + 4, "words": [{"w": w, "t": 4. * k + i * .5, "d": .5} for i, w in enumerate(t.split())]}
            for k, t in enumerate(texts)]
    wav.with_suffix(".json").write_text(json.dumps({"segments": segs, "duration_s": 12}), encoding="utf-8")
    res = HB.render(script, wav, "fs", tmp / "o.mp4", style="inkwash_long", lane="long", media=json.loads(json.dumps(media)),
                    opts={"prepare_only": True}, hold_media=False)
    html = Path(res["composition"]).read_text(encoding="utf-8")
    tags = [t for t in html.splitlines() if 'id="mediaclip' in t]
    lines = json.loads(json.loads(Path(res["variables"]).read_text(encoding="utf-8"))["lines"])
    out = {"tags": tags, "lines": [ln.get("media") for ln in lines], "credits": [str(c) for c in res["media_credits"]]}
    return json.loads(re.sub(r"o_[0-9a-f]{8}_", "o_UID_", json.dumps(out, ensure_ascii=False)))   # uid băm đường dẫn tạm


def plain_media(env) -> dict:
    return {"1": dict(env["stock"]), "2": {"kind": "museum", "ref": "met:a", "layout": "full"},
            "3": {"kind": "museum", "ref": "met:b", "layout": "pinned"}}


def test_khong_tone_html_y_nhu_truoc_pr(env):
    """Test 25a: không có khoá `tone` -> thẻ media + dữ liệu dòng giống hệt bản dựng bằng bridge origin/main."""
    got = compose(env, plain_media(env))
    assert got == json.loads(FIX.read_text(encoding="utf-8"))


def test_grade_stock_theo_tone(env):
    """Test 23: stock không tone -> HOUSE_GRADE; có tone -> rỗng; tone + treatment -> treatment."""
    spec = dict(env["stock"])
    assert HB.resolve_media(spec, 1, "t", "FS", "landscape")[3] == HB.HOUSE_GRADE["FS"]
    toned = {**spec, "tone": "fs.1"}
    assert HB.resolve_media(toned, 2, "t", "FS", "landscape")[3] == ""
    hand = {**spec, "tone": "fs.1", "treatment": "saturate(0.8)"}
    assert HB.resolve_media(hand, 3, "t", "FS", "landscape")[3] == "saturate(0.8)"


def test_museum_tone_ban_dan_xuat_va_thu_tu(env, monkeypatch):
    """Test 24: museum có tone -> asset là bản dẫn xuất (khác byte gốc), evidence có edits; thứ tự upscale -> tone."""
    import hf_tone
    order = []
    real_up, real_tone = HB._upscaled_media, HB._toned_media
    monkeypatch.setattr(HB, "_upscaled_media", lambda *a, **k: (order.append("up"), real_up(*a, **k))[1])
    monkeypatch.setattr(HB, "_toned_media", lambda *a, **k: (order.append("tone"), real_tone(*a, **k))[1])
    local, ref, credit, grade = HB.resolve_media({"kind": "museum", "ref": "met:a", "tone": "fs.1"}, 5, "t", "FS", "landscape")
    assert order == ["up", "tone"] and grade == "" and ref == "met:a"
    orig = env["tmp"] / "museum" / "a.jpg"
    assert local.read_bytes() != orig.read_bytes()
    ev = credit.evidence
    assert "tone:fs.1:std" in ev["edits"] and ev["modifications"][:2] == ["color", "grain"]
    assert ev["file"]["toned"]["tone"] == "fs.1"
    assert hf_tone.CACHE in Path(ev["file"]["toned"]["local"]).parents
    # không tone -> y nguyên gốc
    local2, *_ = HB.resolve_media({"kind": "museum", "ref": "met:a"}, 6, "t", "FS", "landscape")
    assert local2.read_bytes() == orig.read_bytes()


def test_vignette_chi_tren_full_co_tone(env):
    """Test 25b: có tone -> đúng một data-look-vig trên media layout full, không trên pinned."""
    media = plain_media(env)
    for k in media:
        media[k]["tone"] = "fs.1"
    got = compose(env, media)
    vig = [t for t in got["tags"] if "data-look-vig" in t]
    assert len(vig) == 2   # câu 1 (clip full) + câu 2 (ảnh full); câu 3 pinned không có
    assert all(re.search(r'data-look-vig="0\.22"', t) for t in vig)
    assert "data-look-vig" not in got["tags"][2]
    assert "filter" not in got["tags"][0]   # stock có tone: không còn HOUSE_GRADE


@pytest.mark.skipif(not shutil.which("node"), reason="cần node")
def test_longform_vignette_dom():
    """longform.js: vignette chèn đầu cảnh (dưới chữ/nhãn); media không có data-look-vig -> không có phần tử vignette."""
    import subprocess
    root = Path(HB.__file__).parent
    r = subprocess.run(["node", "tests/test_longform_look_vig.js"], cwd=root, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_tone_lui_ve_goc_thi_giu_house_grade(env, monkeypatch):
    import hf_tone
    monkeypatch.setattr(hf_tone, "ensure", lambda *a, **k: None)
    assert HB.resolve_media({**env["stock"], "tone": "fs.1"}, 4, "t", "FS", "landscape")[3] == HB.HOUSE_GRADE["FS"]


@pytest.mark.parametrize("tone,want", [("fs.2", ["0.3", "0.3"]), ("bud.2", ["0.22", "0.22"]), ("fs.1", ["0.22", "0.22"])])
def test_vignette_theo_lop_nguon(env, tone, want):
    """Strength 04/12: fs.2 stock + cộng đồng .30 (AI .22); bud.2 .22 mọi nguồn; fs.1 như cũ. Vẫn chỉ layout full/depth."""
    media = plain_media(env)
    for k in media:
        media[k]["tone"] = tone
    got = compose(env, media)
    vig = [re.search(r'data-look-vig="([0-9.]+)"', t).group(1) for t in got["tags"] if "data-look-vig" in t]
    assert vig == want   # câu 1 stock clip, câu 2 museum; câu 3 pinned không có
    assert HB._look_vig({"kind": "local", "path": "a.png", "tone": tone}, "full") == ' data-look-vig="0.22"'
    for mode in ("gentle", "sepia"):   # ảnh Phật / sepia lẻ: số cấp profile (.22), không theo lớp nguồn
        assert HB._look_vig({"kind": "museum", "ref": "met:a", "tone": tone, "tone_mode": mode}, "full") == ' data-look-vig="0.22"'
