"""Test tools/scene_regress.py (#986): ảnh tổng hợp bằng Pillow và bộ chụp giả, không mở trình duyệt."""
from __future__ import annotations

import io
import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import scene_regress as SR  # noqa: E402

PIL = pytest.importorskip("PIL.Image")
from PIL import Image, ImageDraw  # noqa: E402


def scene_img(margin=200, seed=0, noise=0, bg=(18, 22, 30)):
    """Cảnh giả 640x360: nền tối, khối chữ (các thanh sáng) lùi vào từ lề trái `margin`/1920."""
    im = Image.new("RGB", (640, 360), bg)
    d = ImageDraw.Draw(im)
    x0 = int(margin / 1920 * 640)
    for i, w in enumerate((300, 240, 280, 180)):
        y = 60 + i * 60
        d.rectangle((x0, y, x0 + w, y + 28), fill=(235, 235, 220))
    d.ellipse((470, 220, 600, 340), fill=(200, 60, 50))
    if noise:
        rnd = random.Random(seed)
        px = im.load()
        for _ in range(3000):
            x, y = rnd.randrange(640), rnd.randrange(360)
            r, g, b = px[x, y]
            n = rnd.randint(-noise, noise)
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    return im


def jpeg_roundtrip(im, q=60):
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


# ---------- băm ----------

def test_hash_identical_is_zero():
    assert SR.hamming(SR.dhash(scene_img()), SR.dhash(scene_img())) == 0


def test_hash_margin_change_exceeds_threshold():
    d = SR.hamming(SR.dhash(scene_img(margin=200)), SR.dhash(scene_img(margin=420)))
    assert d > SR.DEFAULT_THRESHOLD, d


def test_hash_noise_and_jpeg_below_threshold():
    base = SR.dhash(scene_img())
    assert SR.hamming(base, SR.dhash(scene_img(seed=1, noise=6))) <= SR.DEFAULT_THRESHOLD
    assert SR.hamming(base, SR.dhash(jpeg_roundtrip(scene_img(), 55))) <= SR.DEFAULT_THRESHOLD


def test_hash_hex_roundtrip_width():
    h = SR.dhash(scene_img())
    s = SR.hash_hex(h)
    assert len(s) == 64 and SR.hamming(s, h) == 0


# ---------- bộ chụp giả ----------

class FakeCapturer(SR.Capturer):
    """Mẫu nào có trong `margins` thì dùng lề đó; còn lại lề 200. `flaky`: thêm nhiễu mạnh khác nhau mỗi lần chụp (không tất định).
    `order_dependent`: ảnh mốc `end` đổi khi nó không phải mốc chụp cuối."""

    def __init__(self, margins=None, flaky=False, order_dependent=False, fail=()):
        self.margins = margins or {}
        self.flaky = flaky
        self.order_dependent = order_dependent
        self.fail = set(fail)
        self.calls = 0

    def capture(self, sample, order):
        self.calls += 1
        if sample["id"] in self.fail:
            raise RuntimeError("giả lập lỗi chụp")
        base = self.margins.get(sample["id"], 200)
        out = {}
        for i, m in enumerate(order):
            mg = base + {"start": 0, "mid": 30, "end": 60}[m]
            if self.flaky:
                mg += random.randint(0, 600)
            if self.order_dependent and m == "end" and i != len(order) - 1:
                mg += 500
            out[m] = scene_img(margin=mg)
        return out


def mk_manifest(tmp_path, ids=("a", "b", "c")):
    samples = [{"id": f"casewide-{i}", "engine": "casewide", "type": f"type_{i}", "variant": None, "gen": {}, "marks": dict(SR.CASEWIDE_MARKS)} for i in ids]
    man = {"version": 1, "marks": list(SR.MARKS), "engines": {
        "casewide": {"types": 3, "types_with_sample": 3, "missing": [], "samples": samples},
        "longform": {"types": 0, "types_with_sample": 0, "missing": [], "samples": []}}}
    (tmp_path / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    return samples


def run(tmp_path, argv, cap, engine="casewide"):
    return SR.main(argv + ["--golden-dir", str(tmp_path), "--out", str(tmp_path / "out"), "--engine", engine], {engine: cap})


def test_accept_writes_hash_and_thumbs_then_check_clean(tmp_path, capsys):
    mk_manifest(tmp_path)
    assert run(tmp_path, ["accept", "--machine", "may-a"], FakeCapturer()) == 0
    gold = json.loads((tmp_path / "casewide" / "golden.json").read_text(encoding="utf-8"))
    assert gold["machine"] == "may-a" and gold["os"]
    ent = gold["samples"]["casewide-a"]["mid"]
    assert len(ent["hash"]) == 64
    th = tmp_path / "casewide" / ent["thumb"]
    assert th.is_file()
    assert max(Image.open(th).size) == SR.THUMB_LONG_SIDE
    out = capsys.readouterr().out
    assert "casewide-" not in out and "type_a" in out and "(mới)" in out   # danh sách markdown
    assert run(tmp_path, ["check", "--machine", "may-a"], FakeCapturer()) == 0


def test_check_reports_only_changed_sample(tmp_path, capsys):
    mk_manifest(tmp_path)
    run(tmp_path, ["accept", "--machine", "m"], FakeCapturer())
    capsys.readouterr()
    rc = run(tmp_path, ["check", "--machine", "m"], FakeCapturer(margins={"casewide-b": 520}))
    out = capsys.readouterr().out
    assert rc == 1
    assert "LỆCH casewide type_b" in out
    assert "LỆCH casewide type_a" not in out and "LỆCH casewide type_c" not in out
    assert (tmp_path / "out" / "drift_sheet.jpg").is_file()


def test_check_sample_without_golden_not_drift(tmp_path, capsys):
    samples = mk_manifest(tmp_path, ids=("a", "b"))
    run(tmp_path, ["accept", "--machine", "m"], FakeCapturer())
    # thêm mẫu mới vào manifest, chưa có khung vàng
    man = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    man["engines"]["casewide"]["samples"].append({**samples[0], "id": "casewide-new", "type": "type_new"})
    (tmp_path / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    capsys.readouterr()
    rc = run(tmp_path, ["check", "--machine", "m"], FakeCapturer())
    out = capsys.readouterr().out
    assert rc == 0
    assert "type_new: chưa có khung vàng" in out


def test_check_no_golden_at_all_does_not_capture(tmp_path, capsys):
    mk_manifest(tmp_path)
    cap = FakeCapturer()
    assert run(tmp_path, ["check"], cap) == 0
    assert cap.calls == 0 and "chưa có khung vàng" in capsys.readouterr().out


def test_check_warns_on_machine_mismatch(tmp_path, capsys):
    mk_manifest(tmp_path)
    run(tmp_path, ["accept", "--machine", "may-a"], FakeCapturer())
    capsys.readouterr()
    run(tmp_path, ["check", "--machine", "may-b"], FakeCapturer())
    assert "khác máy" in capsys.readouterr().out


def test_check_capture_error_exit_code_and_message(tmp_path, capsys):
    mk_manifest(tmp_path)
    run(tmp_path, ["accept", "--machine", "m"], FakeCapturer())
    capsys.readouterr()
    rc = run(tmp_path, ["check", "--machine", "m"], FakeCapturer(fail={"casewide-c"}))
    assert rc == 2 and "lỗi chụp" in capsys.readouterr().out


def test_accept_requires_machine(tmp_path, capsys):
    mk_manifest(tmp_path)
    assert run(tmp_path, ["accept"], FakeCapturer()) == 2


def test_accept_only_changed_listed_second_time(tmp_path, capsys):
    mk_manifest(tmp_path)
    run(tmp_path, ["accept", "--machine", "m"], FakeCapturer())
    capsys.readouterr()
    run(tmp_path, ["accept", "--machine", "m", "--only", "type_b"], FakeCapturer(margins={"casewide-b": 520}))
    out = capsys.readouterr().out
    assert "type_b" in out and "lệch" in out and "type_a" not in out


def test_corrupt_golden_treated_as_missing(tmp_path, capsys):
    mk_manifest(tmp_path)
    (tmp_path / "casewide").mkdir()
    (tmp_path / "casewide" / "golden.json").write_text("{không phải json", encoding="utf-8")
    assert run(tmp_path, ["check"], FakeCapturer()) == 0


def test_list_does_not_capture(tmp_path, capsys):
    mk_manifest(tmp_path)
    cap = FakeCapturer()
    for cmd in ("check", "accept", "determinism", "seekorder"):
        assert run(tmp_path, [cmd, "--list"], cap) == 0
    assert cap.calls == 0
    assert "type_a" in capsys.readouterr().out


# ---------- tất định và thứ tự seek ----------

def test_determinism_ok_and_flaky_red(tmp_path, capsys):
    mk_manifest(tmp_path)
    assert run(tmp_path, ["determinism"], FakeCapturer()) == 0
    random.seed(3)
    assert run(tmp_path, ["determinism"], FakeCapturer(flaky=True)) == 1
    assert "KHÔNG TẤT ĐỊNH" in capsys.readouterr().out


def test_seekorder_ok_and_order_dependent_red(tmp_path, capsys):
    mk_manifest(tmp_path)
    assert run(tmp_path, ["seekorder"], FakeCapturer()) == 0
    assert run(tmp_path, ["seekorder"], FakeCapturer(order_dependent=True)) == 1


# ---------- manifest ----------

def test_manifest_build_on_repo_reports_counts(tmp_path, capsys):
    pytest.importorskip("numpy")
    try:
        rc = SR.main(["manifest", "--build", "--list"])
    except Exception as e:   # noqa: BLE001  thiếu phụ thuộc của creator_v2 (CI gốc repo)
        pytest.skip(f"không nạp được casewide_showreel: {e}")
    out = capsys.readouterr().out
    assert rc == 0 and "casewide:" in out and "longform:" in out and "loại cảnh có mẫu" in out


SHOWREEL_GIA = '''
import pathlib
import subprocess
pathlib.Path(r"{mark}").write_text("da chay", encoding="utf-8")   # script thật chạy lệnh ngoài ngay khi nạp
subprocess.run(["ffmpeg", "-version"])
yrs = ["2019", "2020"]
L = ["Câu một **đậm**.", "Câu hai.", "Câu ba."]
visuals = {{"1": {{"type": "wheel", "variant": "a"}}, "2": {{"type": "khong_co", "x": 1}}}}
visuals["3"] = dict(type="quote", text="x")
if SECTION == "phu":
    L = ["Dòng phụ."]
    visuals = {{"1": {{"type": "list", "items": yrs}}}}
raise SystemExit(3)
'''


def test_longform_extractor_reads_specs_without_running_the_script(tmp_path, monkeypatch):
    """Script showreel chạy ffmpeg khi nạp: trích bằng ast phải không chạy gì.

    Dùng file GIẢ, để test không gắn vào nội dung hf_showreel.py của nhóm FS/BUD: họ thêm bớt cảnh trong cuộn mẫu
    thì CI không đỏ."""
    import subprocess

    def boom(*a, **k):
        raise AssertionError("không được chạy lệnh ngoài")
    monkeypatch.setattr(subprocess, "run", boom)
    mark = tmp_path / "da_chay.txt"
    src = tmp_path / "showreel_gia.py"
    src.write_text(SHOWREEL_GIA.format(mark=mark), encoding="utf-8")
    found = SR.extract_showreel_specs(src, {"wheel", "quote", "list"})
    assert not mark.exists()                                        # không dòng nào của script được chạy
    by = {(f["section"], f["key"]): f for f in found}
    assert {k: f["spec"]["type"] for k, f in by.items()} == {("base", "1"): "wheel", ("base", "3"): "quote", ("phu", "1"): "list"}
    assert by[("base", "1")]["line"] == "Câu một đậm." and by[("phu", "1")]["line"] == "Dòng phụ."
    assert by[("phu", "1")]["spec"]["items"] == ["2019", "2020"]    # tên phụ `yrs` tính được mà không chạy script


def test_longform_extractor_copes_with_real_showreel(monkeypatch):
    """Chạy thử trên hf_showreel.py thật: chỉ đòi không chạy lệnh ngoài và chỉ trả loại cảnh có trong kho.

    KHÔNG ghim cảnh nào phải có mặt. Không đọc được file thật (nhóm FS/BUD đổi cách viết) thì NHẮC bằng skip:
    scene_regress là công cụ chạy tay, sửa bộ trích khi cần, không chặn PR của nhóm khác."""
    import subprocess

    def boom(*a, **k):
        raise AssertionError("không được chạy lệnh ngoài")
    monkeypatch.setattr(subprocess, "run", boom)
    try:
        known = set(SR.longform_types())
        found = SR.extract_showreel_specs(ROOT / "hf_showreel.py", known)
    except AssertionError:
        raise
    except Exception as e:   # noqa: BLE001
        pytest.skip(f"scene_regress không đọc được longform.js / hf_showreel.py hiện tại ({type(e).__name__}: {e}); "
                    "sửa bộ trích trong tools/scene_regress.py khi cần dựng lại mẫu chuẩn")
    assert all(f["spec"]["type"] in known for f in found)


def test_committed_manifest_is_consistent():
    p = SR.GOLDEN / "manifest.json"
    man = json.loads(p.read_text(encoding="utf-8"))
    for name, e in man["engines"].items():
        ids = [s["id"] for s in e["samples"]]
        assert len(ids) == len(set(ids)), name
        assert set(e["missing"]).isdisjoint({s["type"] for s in e["samples"]}), name
        assert all(set(s["marks"]) == set(SR.MARKS) for s in e["samples"])
    assert "D:\\" not in p.read_text(encoding="utf-8")
