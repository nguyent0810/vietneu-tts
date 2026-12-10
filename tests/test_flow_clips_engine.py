"""flow_clips.sh: thứ tự Gemini -> Flow -> Grok (PO 02/12), ENGINE auto|gemini|flow|grok, với nguồn giả."""
import json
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
# giả `python -m webauto flow|gemini-video generate ... --out X`: STUB_FLOW=ok|credit|fail|unusual|lowbanner,
# STUB_GEM=ok|limit|fail (gemini-video ghi thẳng --out); STUB_GEM_LIMIT_FOR=<hồ sơ> chỉ hồ sơ đó hết lượt
tool=$3; out=""; prof=""
while [ $# -gt 0 ]; do [ "$1" = --out ] && out=$2; [ "$1" = --profile ] && prof=$2; shift; done
if [ "$tool" = gemini-video ]; then
  echo "$prof" >> "$GEM_CALLS"
  [ -n "$STUB_GEM_LIMIT_FOR" ] && [ "$prof" = "$STUB_GEM_LIMIT_FOR" ] && exit 5
  case "$STUB_GEM" in ok) touch "$out"; exit 0;; limit) echo "reached your daily limit" >&2; exit 5;; *) exit 1;; esac
fi
case "$STUB_FLOW" in
  ok) touch "$out/clip_01_1_1080p.mp4"; echo "saved";;
  lowbanner) echo "You're running low on Google Flow credits"; touch "$out/clip_01_1_1080p.mp4";;
  credit) echo "Not enough credits to generate"; exit 1;;
  limit75) echo "Flow: usage limit"; exit 75;;
  limitmissing) echo "LIMIT_MISSING: clip_01"; exit 1;;
  unusual) echo "We noticed unusual activity"; exit 1;;
  *) echo "Flow: video failed"; exit 1;;
esac
"""

GROK_STUB = """#!/bin/sh
# giả grok_clip.py: STUB_GROK=ok|zdr|fail; ghi số lần gọi
echo x >> "$GROK_CALLS"
out=""; while [ $# -gt 0 ]; do [ "$1" = --out ] && out=$2; shift; done
case "$STUB_GROK" in ok) touch "$out";; zdr) exit 3;; balance) echo "HTTP 402: insufficient balance"; exit 1;; *) exit 1;; esac
"""


def setup(tmp_path, keys=("k1", "k2"), gem_profile=False):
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
           "IDS": " ".join(f"L_{k}" for k in keys), "PARSE_PY": sys.executable,
           "GEM_CALLS": str(tmp_path / "gem_calls"), "STUB_GEM": "fail",
           "SOURCE_CAPACITY": str(tmp_path / "source_capacity.json"),   # sổ hạn mức riêng mỗi test
           "CLIPS_SL": str(tmp_path / "sl")}
    prof, bud = tmp_path / "gem_fs", tmp_path / "gem_bud"
    if gem_profile:
        prof.mkdir()
    if gem_profile == "both":
        bud.mkdir()
    env["GEMINI_PROFILE_FS"] = str(prof)
    env["GEMINI_PROFILE_BUD"] = str(bud)
    return env, m


def run(env, **kw):
    e = {**env, **kw}
    return subprocess.run(["zsh", str(SCRIPT)], env=e, capture_output=True, text=True, timeout=60)


def calls(env, key="GROK_CALLS"):
    p = Path(env[key])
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
    assert calls(env) == 2 and "các clip sau bỏ Flow" in r.stdout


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


def test_gemini_lam_truoc_khong_goi_flow_grok(tmp_path):
    env, m = setup(tmp_path, ("fs_a", "fs_b"), gem_profile=True)
    r = run(env, STUB_FLOW="unusual", STUB_GEM="ok", STUB_GROK="ok")  # gọi Flow là exit 4
    assert r.returncode == 0, r.stdout + r.stderr
    assert calls(env, "GEM_CALLS") == 2 and calls(env) == 0
    assert "OK gemini" in r.stdout
    assert (m / "fs_a/clip_01.mp4").exists() and (m / "fs_b/clip_01.mp4").exists()


def test_gemini_het_luot_xuong_flow(tmp_path):
    env, m = setup(tmp_path, ("fs_a", "fs_b"), gem_profile=True)
    r = run(env, STUB_FLOW="ok", STUB_GEM="limit", STUB_GROK="ok")
    assert r.returncode == 0, r.stdout + r.stderr
    assert calls(env, "GEM_CALLS") == 1 and calls(env) == 0   # clip 2 không thử Gemini nữa, Flow làm cả hai
    assert "hết lượt hôm nay" in r.stdout and r.stdout.count("OK flow") == 2


def test_gemini_va_flow_deu_het_thi_grok(tmp_path):
    env, m = setup(tmp_path, ("fs_a", "fs_b"), gem_profile=True)
    r = run(env, STUB_FLOW="credit", STUB_GEM="limit", STUB_GROK="ok")
    assert r.returncode == 0, r.stdout + r.stderr
    assert calls(env, "GEM_CALLS") == 1 and calls(env) == 2 and r.stdout.count("OK grok") == 2


def test_kenh_khong_co_ho_so_gemini_thi_bo_qua(tmp_path):
    env, m = setup(tmp_path, ("bud_a",))
    r = run(env, STUB_FLOW="fail", STUB_GEM="ok", STUB_GROK="ok")
    assert r.returncode == 0 and calls(env, "GEM_CALLS") == 0 and calls(env) == 1


def test_engine_gemini_het_luot_thi_dung(tmp_path):
    env, _ = setup(tmp_path, ("fs_a", "fs_b"), gem_profile=True)
    r = run(env, ENGINE="gemini", STUB_GEM="limit", STUB_GROK="ok")
    assert r.returncode == 5 and calls(env) == 0


def test_het_luot_tinh_rieng_tung_tai_khoan(tmp_path):
    # FS hết lượt không được làm BUD bỏ Gemini (mỗi kênh một tài khoản)
    env, m = setup(tmp_path, ("fs_a", "bud_b", "fs_c", "bud_d"), gem_profile="both")
    r = run(env, STUB_FLOW="ok", STUB_GEM="ok", STUB_GROK="ok", STUB_GEM_LIMIT_FOR=env["GEMINI_PROFILE_FS"])
    assert r.returncode == 0, r.stdout + r.stderr
    tried = Path(env["GEM_CALLS"]).read_text().split()
    assert tried.count(env["GEMINI_PROFILE_FS"]) == 1 and tried.count(env["GEMINI_PROFILE_BUD"]) == 2
    assert r.stdout.count("OK gemini") == 2 and r.stdout.count("OK flow") == 2


# ---- sổ hạn mức + clip dự phòng (thiết kế 02/12 §2, §4): CHỈ id đã cân lại (shotlist có `rebalance` / CLIP_FALLBACK=1) ----
def ledger(env):
    p = Path(env["SOURCE_CAPACITY"])
    return json.loads(p.read_text()) if p.exists() else {}


def rebal(env, tmp_path, *ids):
    sl = tmp_path / "sl"
    sl.mkdir(exist_ok=True)
    for i in ids:
        (sl / f"{i}.json").write_text(json.dumps({"id": i, "rebalance": {"profile": "fs"}}))
    env["CLIPS_SL"] = str(sl)
    return env


def test_chua_can_lai_ba_nguon_hong_giu_nguyen_hanh_vi_cu(tmp_path):
    env, m = setup(tmp_path, ("fs_a",), gem_profile=True)
    env["CLIPS_SL"] = str(tmp_path / "khong_co")
    r = run(env, STUB_FLOW="fail", STUB_GEM="fail", STUB_GROK="fail")
    assert r.returncode == 0 and "LỖI: không nguồn nào tạo được" in r.stdout
    assert "CLIP_FALLBACK" not in r.stdout and not (tmp_path / "g/fs_a/flow/clip_01.fallback").exists()
    assert run(env, STUB_FLOW="unusual").returncode == 4          # như origin/main: vẫn dừng lô


def test_da_can_lai_ba_nguon_hong_co_clip_fallback_va_ghi_so(tmp_path):
    env, m = setup(tmp_path, ("fs_a",), gem_profile=True)
    rebal(env, tmp_path, "L_fs_a")
    r = run(env, STUB_FLOW="fail", STUB_GEM="fail", STUB_GROK="fail")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "CLIP_FALLBACK L_fs_a clip_01" in r.stdout and "FLOW_DONE" in r.stdout
    assert (tmp_path / "g/fs_a/flow/clip_01.fallback").exists()
    led = ledger(env)
    assert led["gemini_clip:fs"]["fails"] == 1 and led["flow:shared"]["fails"] == 1 and led["grok_clip:shared"]["fails"] == 1


def test_da_can_lai_so_bao_can_thi_khong_goi_nguon(tmp_path):
    env, m = setup(tmp_path, ("fs_a",), gem_profile=True)
    env["CLIP_FALLBACK"] = "1"
    r = run(env, STUB_FLOW="credit", STUB_GEM="limit", STUB_GROK="balance")
    assert r.returncode == 0 and "CLIP_FALLBACK" in r.stdout
    led = ledger(env)
    assert led["gemini_clip:fs"]["state"] == "limited" and led["flow:shared"]["state"] == "exhausted"
    assert led["grok_clip:shared"]["state"] == "exhausted"
    gem_before, grok_before = calls(env, "GEM_CALLS"), calls(env)
    r2 = run(env, STUB_FLOW="unusual", STUB_GEM="ok", STUB_GROK="ok")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert calls(env, "GEM_CALLS") == gem_before and calls(env) == grok_before and "CLIP_FALLBACK" in r2.stdout


def test_da_can_lai_dung_het_cap_gemini_thi_khong_goi(tmp_path):
    env, m = setup(tmp_path, ("fs_a",), gem_profile=True)
    env["CLIP_FALLBACK"] = "1"
    sys.path.insert(0, str(SCRIPT.parents[2]))
    from tools.long import rebalance_config as C
    ok = {"state": "ok", "used": C.DEFAULT_CAPS["gemini_clip:*"]}
    import datetime as dt
    from tools.long import source_capacity as SC
    ok["day"] = SC.quota_day(dt.datetime.now())
    Path(env["SOURCE_CAPACITY"]).write_text(json.dumps({"gemini_clip:fs": ok}))
    r = run(env, STUB_FLOW="ok", STUB_GEM="ok", STUB_GROK="ok")
    assert r.returncode == 0 and calls(env, "GEM_CALLS") == 0 and "OK flow" in r.stdout


def test_da_can_lai_flow_bat_thuong_va_zdr_khong_dung_lo(tmp_path):
    env, m = setup(tmp_path, ("k1", "k2"))
    env["CLIP_FALLBACK"] = "1"
    r = run(env, STUB_FLOW="unusual", STUB_GROK="zdr")
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("CLIP_FALLBACK") == 2 and calls(env) == 1   # Grok bị bỏ sau ZDR ở clip đầu
    led = ledger(env)
    assert led["flow:shared"]["state"] == "blocked" and led["grok_clip:shared"]["state"] == "blocked"


def test_clip_tao_xong_co_src_json_bam_file(tmp_path):
    import hashlib
    env, m = setup(tmp_path, ("fs_a",), gem_profile=True)
    r = run(env, STUB_GEM="ok", STUB_FLOW="unusual", STUB_GROK="ok")
    assert r.returncode == 0
    meta = json.loads((m / "fs_a/clip_01.src.json").read_text())
    assert meta["engine"] == "gemini" and meta["ref"] == "ai_001.png" and meta["plan"] == "L_fs_a"
    assert meta["sha256"] == hashlib.sha256((m / "fs_a/clip_01.mp4").read_bytes()).hexdigest()
    assert meta["ref_sha256"] == hashlib.sha256((m / "fs_a/ai_001.png").read_bytes()).hexdigest()
    assert ledger(env)["gemini_clip:fs"]["used"] == 1


@pytest.mark.parametrize("stub", ["limit75", "limitmissing"])
def test_flow_exit_75_hoac_limit_missing_la_het_luot(tmp_path, stub):
    """creator_v2 #639: webauto flow thoát 75 / in LIMIT_MISSING -> flow_one trả 7 (hết lượt), chuyển nguồn sớm."""
    env, m = setup(tmp_path)
    r = run(env, STUB_FLOW=stub, STUB_GROK="ok")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "các clip sau bỏ Flow" in r.stdout and calls(env) == 2
    assert (m / "k1/clip_01.mp4").exists() and (m / "k2/clip_01.mp4").exists()
    (tmp_path / "b").mkdir()
    env2, _ = setup(tmp_path / "b", ("k1",))   # ENGINE=flow, plan chưa cân lại: hết lượt -> DỪNG exit 4 như hết credit
    r = run(env2, ENGINE="flow", STUB_FLOW=stub)
    assert r.returncode == 4 and "hết credit" in r.stdout
