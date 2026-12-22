"""Test các script nhẹ trong scripts/ci/ (#977): skip_summary, check_hf_version, check_js, legacy_map."""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
CI_DIR = REPO_ROOT / "scripts" / "ci"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"ci_{name}", CI_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


skip_summary = _load("skip_summary")
check_hf_version = _load("check_hf_version")
check_js = _load("check_js")
legacy_map = _load("legacy_map")

JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" tests="6">
<testcase classname="t.a" name="ok1"/>
<testcase classname="t.a" name="ok2"/>
<testcase classname="t.a" name="s1"><skipped type="pytest.skip" message="thiếu font Be Vietnam">x</skipped></testcase>
<testcase classname="t.a" name="s2"><skipped type="pytest.skip" message="thiếu font Be Vietnam"/></testcase>
<testcase classname="t.b" name="s3"><skipped type="pytest.skip" message="Skipped: cần ffmpeg"/></testcase>
<testcase classname="t.b" name="f1"><failure message="x"/></testcase>
</testsuite></testsuites>
"""


# ---- skip_summary ----
def test_skip_summary_counts_and_groups_by_reason(tmp_path: Path, capsys) -> None:
    xml = tmp_path / "j.xml"
    xml.write_text(JUNIT, encoding="utf-8")
    total, skipped, reasons = skip_summary.summarize([str(xml)])
    assert (total, skipped) == (6, 3)
    assert reasons["thiếu font Be Vietnam"] == 2 and reasons["cần ffmpeg"] == 1
    text = skip_summary.render(total, skipped, reasons)
    assert text.startswith("đã chạy 3, skip 3")
    assert "thiếu font Be Vietnam" in text


def test_skip_summary_writes_github_step_summary(tmp_path: Path, monkeypatch) -> None:
    xml = tmp_path / "j.xml"
    xml.write_text(JUNIT, encoding="utf-8")
    out = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(out))
    assert skip_summary.main([str(xml)]) == 0
    body = out.read_text(encoding="utf-8")
    assert "| 2 | thiếu font Be Vietnam |" in body and "đã chạy 3, skip 3" in body


def test_skip_summary_tolerates_missing_or_broken_file(tmp_path: Path, capsys) -> None:
    bad = tmp_path / "bad.xml"
    bad.write_text("<not xml", encoding="utf-8")
    assert skip_summary.main([str(tmp_path / "none.xml"), str(bad)]) == 0
    assert "CẢNH BÁO" in capsys.readouterr().err


def test_skip_summary_without_arguments_is_harmless() -> None:
    assert skip_summary.main([]) == 0


# ---- check_hf_version ----
def _fake_repo(tmp_path: Path, canon: str, others: dict[str, str]) -> Path:
    root = tmp_path / "r"
    (root / "creator_v2/motion/long").mkdir(parents=True)
    (root / "creator_v2/motion/long/build_long.py").write_text(f"LONG_HYPERFRAMES = 'hyperframes@{canon}'\n", encoding="utf-8")
    for rel, body in others.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return root


def test_hf_version_reads_canonical_constant_without_import(tmp_path: Path) -> None:
    root = _fake_repo(tmp_path, "1.2.3", {})
    assert check_hf_version.canonical_version(root) == "1.2.3"
    assert check_hf_version.canonical_version(tmp_path / "khong-co") is None


def test_hf_version_finds_only_mismatches(tmp_path: Path) -> None:
    hf = "hyper" + "frames@"      # ghép lúc chạy: bộ kiểm quét mọi file đã track, kể cả chính file test này
    root = _fake_repo(tmp_path, "1.2.3", {
        "a.md": f"npx {hf}1.2.3 render\nnpx {hf}latest render\n",
        "b.sh": f"x\nnpx -y {hf}1.2.4 render\n",
        "docs/archive/c.md": f"{hf}0.0.1\n",
    })
    bad = check_hf_version.find_mismatches(root, ["a.md", "b.sh", "docs/archive/c.md"], "1.2.3")
    assert bad == [("b.sh", 2)]


def _hf_cli(root: Path | None = None) -> subprocess.CompletedProcess:
    # Bỏ GITHUB_ACTIONS: không để lượt chạy của test tự gắn chú thích cảnh báo lên PR.
    env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_ACTIONS", "HF_VERSION_ROOT")}
    if root is not None:
        env["HF_VERSION_ROOT"] = str(root)
    return subprocess.run([sys.executable, str(CI_DIR / "check_hf_version.py")], cwd=root or REPO_ROOT, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=env)


def test_hf_version_real_repo_runs_and_mismatch_is_not_red() -> None:
    """Trên repo thật, bộ kiểm phải CHẠY ĐƯỢC: thoát 0 (trùng) hoặc 1 (có chỗ lệch), không bao giờ 2 (lỗi chạy).

    Lệch KHÔNG làm đỏ test này. guard.yml ghi bước đó chỉ cảnh báo, vì một nhóm kênh có thể nâng HyperFrames trước
    nhóm kia; một test đòi mã 0 trong job `test` sẽ biến cảnh báo ấy thành cổng chặn (Lead FS/BUD/VSD soát PR #993)."""
    res = _hf_cli()
    assert res.returncode in (0, 1), res.stdout + res.stderr
    assert ("HF VERSION: OK" in res.stdout) == (res.returncode == 0)
    assert ("HF VERSION: FAIL" in res.stdout) == (res.returncode == 1)


def test_hf_version_cli_exit_codes_on_fake_repo(tmp_path: Path) -> None:
    hf = "hyper" + "frames@"      # ghép lúc chạy, như test phía trên
    root = _fake_repo(tmp_path, "1.2.3", {"a.md": f"npx {hf}1.2.3 render\n", "b.sh": f"x\nnpx -y {hf}1.2.4 render\n"})
    subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
    lech = _hf_cli(root)
    assert lech.returncode == 1 and "HF_VERSION_MISMATCH b.sh:2" in lech.stdout and "HF VERSION: FAIL" in lech.stdout
    assert "1.2.4" not in lech.stdout and "::warning" not in lech.stdout      # không in nội dung dòng; không chú thích ngoài CI
    (root / "b.sh").write_text(f"x\nnpx -y {hf}1.2.3 render\n", encoding="utf-8")
    khop = _hf_cli(root)
    assert khop.returncode == 0 and "HF VERSION: OK" in khop.stdout
    (root / "creator_v2/motion/long/build_long.py").write_text("x = 1\n", encoding="utf-8")
    assert _hf_cli(root).returncode == 2                                      # mất nguồn chuẩn mới là lỗi chạy


# ---- check_js ----
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="thiếu node trong PATH")


@needs_node
def test_check_js_flags_syntax_error_in_a_copy(tmp_path: Path) -> None:
    good = tmp_path / "good.js"
    good.write_text("const a = 1;\nfunction f(){ return a; }\n", encoding="utf-8")
    bad = tmp_path / "casewide_copy.js"
    bad.write_text("function f( {\n", encoding="utf-8")
    assert check_js.main([str(good)]) == 0
    assert check_js.main([str(good), str(bad)]) == 1


@needs_node
def test_check_js_keeps_error_location_when_bad_line_has_vietnamese(tmp_path: Path, capsys) -> None:
    """Soát PR #993: node in lại dòng lỗi; có chữ Việt thì bảng mã mặc định của Windows làm vỡ luồng đọc, mất file:dòng."""
    bad = tmp_path / "hong.js"
    bad.write_text('const loi = "chờ một phút" +;\n', encoding="utf-8")
    assert check_js.main([str(bad)]) == 1
    out = capsys.readouterr().out
    assert "JS_SYNTAX_ERROR" in out and "hong.js:1" in out


@needs_node
def test_check_js_real_engine_files_pass() -> None:
    engine = REPO_ROOT / "creator_v2/motion/hf/assets/engine/casewide.js"
    if not engine.exists():
        pytest.skip("thiếu casewide.js")
    assert check_js.main([str(engine)]) == 0


def test_check_js_reports_missing_node(monkeypatch, capsys) -> None:
    monkeypatch.setattr(check_js.shutil, "which", lambda _n: None)
    assert check_js.main([]) == 2
    assert "node" in capsys.readouterr().out


# ---- legacy_map ----
def test_legacy_map_marks_unreachable_modules(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    (root / "tools").mkdir(parents=True)
    (root / "live_a.py").write_text("import live_b\n", encoding="utf-8")
    (root / "live_b.py").write_text("x = 1\n", encoding="utf-8")
    (root / "old_c.py").write_text("import old_d\n", encoding="utf-8")
    (root / "old_d.py").write_text("y = 2\n", encoding="utf-8")
    (root / "Makefile").write_text("run:\n\tpython live_a.py\n", encoding="utf-8")
    (root / "test_old_c.py").write_text("import old_c\n", encoding="utf-8")
    (root / "test_live_b.py").write_text("import live_b\n", encoding="utf-8")
    res = legacy_map.analyze(root)
    assert res["live"] == {"live_a", "live_b"}
    assert res["legacy"] == {"old_c", "old_d"}
    assert res["tests"]["legacy"] == ["test_old_c.py"]
    assert res["tests"]["live"] == ["test_live_b.py"]
    md = legacy_map.render(res)
    assert "chưa phải kết luận xoá" in md and "`old_c`" in md


def test_legacy_map_cli_writes_file(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "m.py").write_text("x = 1\n", encoding="utf-8")
    out = tmp_path / "out.md"
    assert legacy_map.main(["--root", str(root), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("# Bản đồ mã đời trước")
