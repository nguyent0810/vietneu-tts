"""flow_clips.sh: ENGINE auto|flow|grok với Flow/Grok giả (không trình duyệt, không mạng)."""
import os
import shutil
import sys
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools/long/flow_clips.sh"
# flow_clips.sh là script zsh (máy dựng macOS); CI Ubuntu không cài zsh
pytestmark = pytest.mark.skipif(shutil.which("zsh") is None, reason="không có zsh")

FLOW_STUB = """#!/bin/sh
# giả `python -m webauto flow generate ... --out DIR`: STUB_FLOW=ok|credit|fail|unusual|lowbanner
out=""; while [ $# -gt 0 ]; do [ "$1" = --out ] && out=$2; shift; done
case "$STUB_FLOW" in
  ok) touch "$out/clip_01_1_1080p.mp4"; echo "saved";;
  lowbanner) echo "You're running low on Google Flow credits"; touch "$out/clip_01_1_1080p.mp4";;
  credit) echo "Not enough credits to generate"; exit 1;;
  unusual) echo "We noticed unusual activity"; exit 1;;
  *) echo "Flow: video failed"; exit 1;;
esac
"""

GROK_STUB = """#!/bin/sh
# giả grok_clip.py: STUB_GROK=ok|zdr|fail; ghi số lần gọi
echo x >> "$GROK_CALLS"
out=""; while [ $# -gt 0 ]; do [ "$1" = --out ] && out=$2; shift; done
case "$STUB_GROK" in ok) touch "$out";; zdr) exit 3;; *) exit 1;; esac
"""


def setup(tmp_path, keys=("k1", "k2")):
    g, m, wt = tmp_path / "g", tmp_path / "m", tmp_path / "wt"
    wt.mkdir()
    for k in keys:
        (g / k).mkdir(parents=True)
        (g / k / "clips.md").write_text("## clip_01\nKhung: ai_001.png\nPrompt: slow dolly-in\n", encoding="utf-8")
        (m / k).mkdir(parents=True)
        (m / k / "ai_001.png").write_bytes(b"png")
    flow = tmp_path / "flow.sh"; flow.write_text(FLOW_STUB); flow.chmod(0o755)
    grok = tmp_path / "grok.sh"; grok.write_text(GROK_STUB); grok.chmod(0o755)
    env = {**os.environ, "CLIPS_G": str(g), "CLIPS_M": str(m), "FLOW_WT": str(wt), "FLOW_PY": str(flow),
           "GROK_PY": "/bin/sh", "GROK_CLIP": str(grok), "CLIP_SLEEP": "0", "GROK_CALLS": str(tmp_path / "calls"),
           "IDS": " ".join(f"L_{k}" for k in keys), "PARSE_PY": sys.executable}
    return env, m


def run(env, **kw):
    e = {**env, **kw}
    return subprocess.run(["zsh", str(SCRIPT)], env=e, capture_output=True, text=True, timeout=60)


def calls(env):
    p = Path(env["GROK_CALLS"])
    return len(p.read_text().split()) if p.exists() else 0


def test_auto_flow_ok_khong_goi_grok_ke_ca_banner_sap_het(tmp_path):
    env, m = setup(tmp_path)
    r = run(env, STUB_FLOW="lowbanner", STUB_GROK="ok")
    assert r.returncode == 0 and calls(env) == 0
    assert (m / "k1/clip_01.mp4").exists() and (m / "k2/clip_01.mp4").exists()


def test_auto_het_credit_dung_grok_cho_clip_hien_tai_va_cac_clip_sau(tmp_path):
    env, m = setup(tmp_path)
    r = run(env, STUB_FLOW="credit", STUB_GROK="ok")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (m / "k1/clip_01.mp4").exists() and (m / "k2/clip_01.mp4").exists()
    assert calls(env) == 2 and "các clip còn lại chạy Grok" in r.stdout


def test_auto_flow_loi_thuong_thu_grok(tmp_path):
    env, m = setup(tmp_path, ("k1",))
    r = run(env, STUB_FLOW="fail", STUB_GROK="ok")
    assert r.returncode == 0 and calls(env) == 1 and (m / "k1/clip_01.mp4").exists()


def test_flow_only_het_credit_thi_dung(tmp_path):
    env, _ = setup(tmp_path)
    r = run(env, ENGINE="flow", STUB_FLOW="credit", STUB_GROK="ok")
    assert r.returncode == 4 and calls(env) == 0


def test_bat_thuong_luon_dung(tmp_path):
    env, _ = setup(tmp_path)
    r = run(env, STUB_FLOW="unusual", STUB_GROK="ok")
    assert r.returncode == 4 and calls(env) == 0


@pytest.mark.parametrize("engine", ["grok", "auto"])
def test_grok_zdr_thi_dung(tmp_path, engine):
    env, _ = setup(tmp_path)
    r = run(env, ENGINE=engine, STUB_FLOW="credit", STUB_GROK="zdr")
    assert r.returncode == 3


def test_engine_sai_bao_loi(tmp_path):
    env, _ = setup(tmp_path)
    assert run(env, ENGINE="muse").returncode == 2
