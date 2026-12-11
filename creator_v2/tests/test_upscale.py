"""webauto.upscale + bing import --upscale + motion/long/cutout.py: phần thuần, không mô hình."""
import json
import sys
from pathlib import Path

import pytest

from webauto import bing as B, cli, upscale as U

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import cutout as C  # noqa: E402


def test_up_path_va_candidate():
    assert U.up_path(Path("a/x_1.jpg")) == Path("a/x_1_up2x.jpg")
    assert U.is_candidate("x_1.jpg") and U.is_candidate("x.PNG")
    assert not U.is_candidate("x_1_up2x.jpg") and not U.is_candidate("x_1_16x9.jpg")
    assert not U.is_candidate("manifest.json") and not U.is_candidate("x_1_up2x.json")


def test_collect_va_needs_work(tmp_path):
    for n in ("b_1.jpg", "a_1.jpg", "a_1_up2x.jpg", "a_1_16x9.jpg", "manifest.json"):
        (tmp_path / n).write_bytes(b"x")
    got = U.collect(tmp_path)
    assert [p.name for p in got] == ["a_1.jpg", "b_1.jpg"]
    assert U.collect(tmp_path / "a_1.jpg") == [tmp_path / "a_1.jpg"] and U.collect(tmp_path / "a_1_up2x.jpg") == []
    assert not U.needs_work(tmp_path / "a_1.jpg") and U.needs_work(tmp_path / "b_1.jpg")
    assert U.needs_work(tmp_path / "a_1.jpg", force=True)


def test_upscale_one_that_bai_khong_nem():
    logs = []
    assert U.upscale_one("x.jpg", say=logs.append, upscaler=lambda p, force=False: None) is None
    assert any("skipped" in l for l in logs)

    def boom(p, force=False):
        raise RuntimeError("hong")
    logs.clear()
    assert U.upscale_one("x.jpg", say=logs.append, upscaler=boom) is None and any("RuntimeError" in l for l in logs)


def test_cli_parse():
    a = cli.build_parser().parse_args(["upscale", "d", "--force", "--dry-run"])
    assert a.path == "d" and a.force and a.dry_run
    a = cli.build_parser().parse_args(["bing", "import", "--out", "o", "--upscale"])
    assert a.upscale is True
    a = cli.build_parser().parse_args(["bing", "import", "--out", "o"])
    assert a.upscale is False
    a = cli.build_parser().parse_args(["bing", "images", "--prompts-file", "p.txt", "--import-library", "--upscale"])
    assert a.upscale is True


def _day(tmp_path):
    d = tmp_path / "2026-12-11"
    d.mkdir()
    for n in ("a_1.jpg", "a_1_16x9.jpg", "b_1.jpg"):
        (d / n).write_bytes(b"x")
    (d / "manifest.json").write_text(json.dumps({"entries": [
        {"stem": "a", "prompt": "pa", "files": ["a_1.jpg", "a_1_16x9.jpg"]},
        {"stem": "b", "prompt": "pb", "files": ["b_1.jpg"]}]}), encoding="utf-8")
    return d


def test_import_dry_run_upscale_dang_ky_ban_up2x(tmp_path):
    _day(tmp_path)
    lines = []
    B.import_library(tmp_path, "2026-12-11", dry_run=True, say=lines.append, upscale=True)
    adds = [l for l in lines if "add " in l]
    assert len(adds) == 2 and all("_up2x.jpg" in l and "up2x" in l.split("--tags")[1] for l in adds)
    assert not any("_16x9" in l for l in adds)


def test_import_upscale_loi_thi_dang_ky_ban_goc(tmp_path, monkeypatch):
    _day(tmp_path)
    calls = []

    class R:
        returncode, stdout, stderr = 0, "", ""
    monkeypatch.setattr(B.subprocess, "run", lambda cmd, **k: calls.append(cmd) or R())
    n, failed = B.import_library(tmp_path, "2026-12-11", say=lambda *_: None, upscale=True,
                                 upscaler=lambda p, force=False: None)
    assert (n, failed) == (2, 0)
    assert [Path(c[3]).name for c in calls] == ["a_1.jpg", "b_1.jpg"] and all("up2x" not in c[-3] for c in calls)


def test_import_upscale_ok_dang_ky_up2x(tmp_path, monkeypatch):
    _day(tmp_path)
    calls = []

    class R:
        returncode, stdout, stderr = 0, "", ""
    monkeypatch.setattr(B.subprocess, "run", lambda cmd, **k: calls.append(cmd) or R())
    B.import_library(tmp_path, "2026-12-11", say=lambda *_: None, upscale=True, upscaler=lambda p, force=False: U.up_path(p))
    assert [Path(c[3]).name for c in calls] == ["a_1_up2x.jpg", "b_1_up2x.jpg"]
    assert all("up2x" in c[c.index("--tags") + 1] for c in calls)


def test_cutout_args():
    assert C.out_path("d/x.jpg") == Path("d/x_cut.png") and C.out_path("d/x.jpg", "o/y.jpg") == Path("o/y.png")
    assert C.parse_args(["i.jpg", "o.png"]) == (Path("i.jpg"), Path("o.png"), C.DEFAULT_MODEL)
    assert C.parse_args(["i.jpg", "--model", "isnet-general-use"])[2] == "isnet-general-use"
    for bad in ([], ["a", "b", "c"], ["a", "--model"]):
        with pytest.raises(ValueError):
            C.parse_args(bad)
    assert C.main([]) == 1
