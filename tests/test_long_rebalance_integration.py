"""Tích hợp không mạng (thiết kế 02/12 §6): bản SAO plan thật L_bw_c1_axathe (AI thiếu 306 ảnh) và L_fs_2027_kichhinh
(0/3 clip) -> rebalance -> mix -> fill -> todo -> (tạo ảnh giả) -> fill -> clips -> check.

Dữ liệu thật nằm ở output/ (gitignored) của checkout chính; không có (CI) thì bỏ qua. Chỉ ĐỌC dữ liệu gốc, mọi ghi vào
tmp_path. Ảnh giả là nhiễu theo tên (dHash khác nhau), Pexels/bảo tàng/pdvideo không gọi mạng, tách lớp giả."""
import os
import random
import shutil
from pathlib import Path

import pytest
from PIL import Image

import long_script_lint  # noqa: F401
from tools.long import media_plan as M
from tools.long import visual_gates as G


def _src_root() -> Path | None:
    cands = [os.environ.get("LONG_DATA_SRC"), Path(__file__).resolve().parents[1] / "output/cl_staging/long",
             Path(__file__).resolve().parents[2] / "Vietneu-TTS/output/cl_staging/long"]
    return next((Path(c) for c in cands if c and (Path(c) / "plan_L_bw_c1_axathe.json").is_file()), None)


SRC = _src_root()
pytestmark = pytest.mark.skipif(SRC is None, reason="không có dữ liệu plan thật (output/ gitignored)")


def noise(p: Path, seed):
    rnd = random.Random(str(seed))
    im = Image.new("RGB", (48, 27))
    im.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(48 * 27)])
    im.save(p)


def copy_plan(root: Path, pid: str) -> Path:
    key = pid[2:]
    data, grok = root / "output/cl_staging/long", root / "output/cl_staging/grokbot"
    for d in (data / "shotlist", data / "out", grok / key):
        d.mkdir(parents=True, exist_ok=True)
    shutil.copy(SRC / f"plan_{pid}.json", data / f"plan_{pid}.json")
    shutil.copy(SRC / "shotlist" / f"{pid}.json", data / "shotlist" / f"{pid}.json")
    stamp = SRC / "out" / f"{pid}.script.sha1"   # có cache TTS -> mix không đổi script (như máy thật)
    if stamp.is_file():
        shutil.copy(stamp, data / "out" / stamp.name)
    for f in ("clips.md", "prompt.md"):
        src = SRC.parent / "grokbot" / key / f
        if src.is_file():
            shutil.copy(src, grok / key / f)
    md = data / "research/ai_media" / key
    md.mkdir(parents=True, exist_ok=True)
    for f in sorted((SRC / "research/ai_media" / key).iterdir()):
        if f.suffix == ".png" and f.stem.startswith("ai_b"):
            noise(md / f.name, f.name)
    return md


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "DATA", tmp_path / "output/cl_staging/long")
    monkeypatch.setattr(M, "GROK", tmp_path / "output/cl_staging/grokbot")
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", lambda *a, **k: None)   # không mạng: công cộng hỏng -> lùi về reuse
    monkeypatch.setattr(M, "DEPTH_READY", lambda p: True)
    monkeypatch.setattr(M, "FRAMES", lambda p: None)
    def pano(left, right, out):   # ghép giả 2:1+ (nhiễu theo tên: mỗi pano một file khác)
        rnd = random.Random(out.name)
        im = Image.new("RGB", (96, 27))
        im.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(96 * 27)])
        im.save(out)
        return True
    monkeypatch.setattr(M, "PANO_MAKER", pano)
    monkeypatch.setenv("SOURCE_CAPACITY", str(tmp_path / "source_capacity.json"))
    return tmp_path


@pytest.mark.parametrize("catalog", [True, False], ids=["co_catalog_cong_cong", "khong_cong_cong"])
def test_axathe_ai_can_60_anh_render_duoc(env, monkeypatch, catalog):
    pid = "L_bw_c1_axathe"
    md = copy_plan(env, pid)
    if catalog:   # giả lập catalog bảo tàng/Commons đã duyệt: mỗi beat một ref khác
        monkeypatch.setattr(M, "PUBLIC_RESOLVER", lambda b, t, prof, via, used:
                            None if via == "pdvideo" or f"aic:{b['b']}" in used else {"kind": "museum", "ref": f"aic:{b['b']}"})
    assert M.main(["rebalance", pid, "--ai-images", "60", "--clips", "0", "--write"]) == 0
    rb = M.load_shotlist(pid)["rebalance"]
    if rb["demand"] <= 60:
        pytest.skip(f"dữ liệu thật đã đổi: chỉ còn thiếu {rb['demand']} ảnh")
    assert rb["community"] > 0 and rb["ai_needed"] < rb["demand"]
    assert len(rb["kept"]) == min(60, rb["ai_needed"])   # cộng đồng lấp nhiều hơn (trần 04/12) -> AI chỉ giữ phần cần
    assert M.main(["mix", pid, "--write"]) == 0
    M.main(["fill", pid, "--write"])
    M.main(["todo", pid])
    todo = (env / "output/cl_staging/grokbot/grok_fill" / f"todo_{pid[2:]}.txt").read_text().splitlines()
    sl = M.load_shotlist(pid)
    rb = sl["rebalance"]
    assert not rb.get("over_cap_after_fill")                       # không loại nào vượt trần, kể cả sau khi gắn
    if catalog:
        assert len(todo) == min(60, rb["ai_needed"])                # đúng số lượt AI thật cần
    else:   # công cộng không có: beat không nguồn nào vừa trần ở lại AI (cần thêm ảnh), báo degraded — không vượt trần
        assert len(todo) > 60 and rb["degraded"]
    assert len(todo) == sum(1 for b in sl["beats"] if b["source"] in ("ai", "flow") and not (md / f"ai_b{b['b']:03d}.png").exists())
    for ln in todo:   # "tạo" các ảnh trong todo
        noise(md / f"{ln.split(' | ')[0].split('/')[1]}.png", "new" + ln)
    assert M.main(["fill", pid, "--write"]) == 0
    assert M.main(["clips", pid, "--write"]) == 0
    _, row = M.load(pid)
    assert M.problems(pid, row) == []
    assert G.block_issues(row, M.load_shotlist(pid)) == []
    assert M.main(["check", pid]) == 0


def test_kichhinh_het_clip_gan_du_phong_va_mo_bai_dong(env):
    import hf_batch_render as H
    import long_script_lint as L
    pid = "L_fs_2027_kichhinh"
    copy_plan(env, pid)
    assert M.main(["rebalance", pid, "--ai-images", "60", "--clips", "0", "--write"]) == 0
    rb = M.load_shotlist(pid)["rebalance"]
    assert rb["demoted"] == 0 and set(rb["clip_fallback"]) == {"clip_01", "clip_02", "clip_03"}
    assert rb["motion"]["missing"] == 0
    for cmd in ("mix", "fill"):
        assert M.main([cmd, pid, "--write"]) == 0
    assert M.main(["clips", pid, "--write"]) == 0
    _, row = M.load(pid)
    assert set(row["clip_fallback"]) == {"clip_01", "clip_02", "clip_03"}
    assert row["media"]["1"]["rebalance"] == "clip/pano"
    assert M.problems(pid, row) == [] and G.block_issues(row, M.load_shotlist(pid)) == []
    segs, t = [], 0.0
    for s in row["script"]:
        d = max(1.0, len(s.replace("**", "").split()) / 185 * 60); segs.append((t, t + d)); t += d + .5
    codes = {c for c, _ in L.opening_visual_issues(row, [str(x) for x in row["script"]], segs)}
    assert "mo_40s_an_tuong" not in codes and "mo_cau1_clip_pano" not in codes
    from tools import visual_mix as V
    m = V.measure(H.visual_mix_scenes(row))
    assert m["clip_count"] + m["pano_count"] + m["parallax_count"] >= rb["motion"]["required"]
