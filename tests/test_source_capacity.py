"""Sổ hạn mức nguồn (thiết kế 02/12 §2): TTL, lỗi liên tiếp, lệnh bọc `run`, ước lượng capacity theo kênh."""
import json
import sys
from datetime import datetime, timedelta

import pytest

from tools.long import rebalance_config as C
from tools.long import source_capacity as SC


@pytest.fixture
def led(tmp_path, monkeypatch):
    p = tmp_path / "source_capacity.json"
    monkeypatch.setenv("SOURCE_CAPACITY", str(p))
    return p


T0 = datetime(2026, 12, 2, 9, 14)


def test_limited_het_khi_toi_gio_dat_lai_va_used_ve_0(led):
    for _ in range(3):
        SC.mark("gemini_clip:fs", "ok", n=1, now=T0)
    e = SC.mark("gemini_clip:fs", "limited", reason="exit 5", now=T0)
    assert e["observed_cap"] == 3 and e["until"] == "2026-12-03T07:00:00" and "cap" not in e   # chỉ ghi số quan sát
    data = SC.load()
    assert SC.view("gemini_clip:fs", data, T0 + timedelta(hours=1))["state"] == "limited"
    v = SC.view("gemini_clip:fs", data, datetime(2026, 12, 3, 7, 1))
    assert v["state"] == "ok" and v["used"] == 0 and v["left"] == C.DEFAULT_CAPS["gemini_clip:*"]


def test_truoc_gio_dat_lai_van_la_ngay_luot_hom_truoc(led):
    SC.mark("gemini_image:bud", "ok", n=4, now=datetime(2026, 12, 3, 6, 0))
    data = SC.load()
    assert SC.view("gemini_image:bud", data, datetime(2026, 12, 3, 6, 59))["used"] == 4
    assert SC.view("gemini_image:bud", data, datetime(2026, 12, 3, 7, 0))["used"] == 0


def test_blocked_khong_tu_het_chi_clear(led):
    SC.mark("flow:shared", "blocked", reason="unusual activity", now=T0)
    assert SC.view("flow:shared", SC.load(), T0 + timedelta(days=400))["state"] == "blocked"
    assert SC.clear("flow:shared") and SC.view("flow:shared", SC.load(), T0)["state"] == "ok"


def test_ba_loi_lien_tiep_thanh_error_30_phut_roi_gap_doi(led):
    for i in range(2):
        assert SC.mark("muse:shared", "error", now=T0)["state"] == "ok"
    e = SC.mark("muse:shared", "error", now=T0)
    assert e["state"] == "error" and e["until"] == "2026-12-02T09:44:00"
    later = T0 + timedelta(minutes=31)
    assert SC.view("muse:shared", SC.load(), later)["state"] == "ok"
    e = SC.mark("muse:shared", "error", now=later)
    assert e["state"] == "error" and SC._parse(e["until"]) - later == timedelta(minutes=60)
    assert SC.mark("muse:shared", "ok", now=later)["fails"] == 0


def test_loi_toi_da_6_gio(led):
    t = T0
    for _ in range(20):
        e = SC.mark("muse:shared", "error", now=t)
        t = SC._parse(e.get("until")) or t
    assert SC._parse(e["until"]) - SC._parse(e["since"]) == timedelta(minutes=C.ERROR_MAX_MIN)


def test_exhausted_flow_toi_dau_thang_sau_grok_7_ngay(led):
    assert SC.mark("flow:shared", "exhausted", now=T0)["until"] == "2027-01-01T00:00:00"
    e = SC.mark("grok_clip:shared", "exhausted", now=T0)
    assert SC._parse(e["until"]) - T0 == timedelta(days=C.GROK_EXHAUSTED_DAYS)
    assert SC.view("grok_clip:shared", SC.load(), T0 + timedelta(days=8))["state"] == "ok"   # thử lại 1 lần


def test_capacity_theo_kenh_va_cap_mac_dinh(led):
    base = SC.capacity("fs", now=T0)
    assert base["images"] == sum(v for k, v in C.DEFAULT_CAPS.items() if v and k.split(":")[0] in C.IMAGE_SOURCES)
    assert base["clips"] == C.DEFAULT_CAPS["gemini_clip:*"]
    SC.mark("gemini_clip:fs", "limited", now=T0)
    assert SC.capacity("L_fs_2027_x", now=T0)["clips"] == 0
    assert SC.capacity("bw_c1_axathe", now=T0)["clips"] == C.DEFAULT_CAPS["gemini_clip:*"]   # tài khoản BUD riêng


def _fake(tmp_path, body: str):
    p = tmp_path / "fake.py"
    p.write_text(body, encoding="utf-8")
    return [sys.executable, str(p)]


def test_run_dem_dong_ok_va_exit_5_thanh_limited(led, tmp_path):
    cmd = _fake(tmp_path, "print('a_b001 OK'); print('a_b002 OK'); print('x'); raise SystemExit(5)")
    assert SC.run("gemini_image:fs", cmd) == 5
    v = SC.view("gemini_image:fs", SC.load())
    assert v["state"] == "limited" and v["used"] == 2


def test_run_log_402_thanh_exhausted_502_thanh_loi(led, tmp_path):
    assert SC.run("grok_image:shared", _fake(tmp_path, "print('HTTP 402 insufficient balance'); raise SystemExit(1)")) == 1
    assert SC.view("grok_image:shared", SC.load())["state"] == "exhausted"
    SC.run("muse:shared", _fake(tmp_path, "print('502 Bad Gateway'); raise SystemExit(1)"))
    assert SC.load()["muse:shared"]["fails"] == 1


def test_run_bo_qua_khi_nguon_dang_can(led, tmp_path):
    SC.mark("chatgpt_image:shared", "blocked")
    marker = tmp_path / "ran"
    assert SC.run("chatgpt_image:shared", _fake(tmp_path, f"open({str(marker)!r}, 'w')")) == 75
    assert not marker.exists()


def test_cli_ok_mark_status(led, capsys):
    assert SC.main(["ok", "flow:shared"]) == 0
    assert SC.main(["mark", "flow:shared", "exhausted", "--reason", "hết credit"]) == 0
    assert SC.main(["ok", "flow:shared"]) == 3
    assert SC.main(["status", "--channel", "fs"]) == 0
    assert "capacity fs" in capsys.readouterr().out
    assert json.loads(led.read_text())["flow:shared"]["state"] == "exhausted"


def test_registry_mo_rong_duoc(led, monkeypatch):
    assert {"gemini_image", "flow_image", "chatgpt_image", "muse", "cloudflare_flux", "grok_image", "community_ai"} <= set(C.IMAGE_SOURCES)
    reg = {**C.SOURCE_REGISTRY, "new_free_ai": {"kind": "image", "per_channel": False, "cap": 7}}
    monkeypatch.setattr(C, "SOURCE_REGISTRY", reg)
    monkeypatch.setattr(C, "DEFAULT_CAPS", {**C.DEFAULT_CAPS, "new_free_ai:shared": 7})
    monkeypatch.setattr(C, "IMAGE_SOURCES", (*C.IMAGE_SOURCES, "new_free_ai"))
    before = SC.capacity("fs", now=T0)["images"]
    SC.mark("new_free_ai:shared", "ok", n=2, now=T0)
    assert SC.view("new_free_ai:shared", SC.load(), T0)["left"] == 5 and before >= 7
    assert SC.mark("chua_dang_ky:shared", "limited", now=T0)["state"] == "limited"   # khoá lạ vẫn ghi được


def test_dung_het_cap_thi_chan_view_va_run(led, tmp_path, monkeypatch):
    cap = C.DEFAULT_CAPS["gemini_clip:*"]
    SC.mark("gemini_clip:bud", "ok", n=cap, now=T0)
    v = SC.view("gemini_clip:bud", SC.load(), T0)
    assert v["state"] == "limited" and v["left"] == 0 and v["until"] == "2026-12-03T07:00:00"
    assert SC.view("gemini_clip:bud", SC.load(), datetime(2026, 12, 3, 7, 0))["state"] == "ok"
    monkeypatch.setattr(SC, "datetime", type("D", (datetime,), {"now": staticmethod(lambda: T0)}))
    marker = tmp_path / "ran"
    assert SC.run("gemini_clip:bud", _fake(tmp_path, f"open({str(marker)!r}, 'w')")) == 75 and not marker.exists()
    assert SC.main(["ok", "gemini_clip:bud"]) == 3


def test_cap_doc_tu_cau_hinh_luc_doc_khong_dong_bang(led, monkeypatch):
    for ev in ("ok", "error", "exhausted"):
        SC.mark("chatgpt_image:shared", ev, n=1 if ev == "ok" else 0, now=T0)
    SC.clear("chatgpt_image:shared"); SC.mark("chatgpt_image:shared", "ok", n=1, now=T0)
    assert "cap" not in SC.load()["chatgpt_image:shared"]
    monkeypatch.setitem(C.DEFAULT_CAPS, "chatgpt_image:shared", 40)
    assert SC.view("chatgpt_image:shared", SC.load(), T0)["left"] == 39
    monkeypatch.setitem(C.DEFAULT_CAPS, "chatgpt_image:shared", 1)
    assert SC.view("chatgpt_image:shared", SC.load(), T0)["state"] == "limited"


def test_nguon_chua_do_cap_khong_chan_va_khong_tinh(led):
    assert SC.default_cap("flow:shared") is None
    SC.mark("flow:shared", "ok", n=50, now=T0)
    v = SC.view("flow:shared", SC.load(), T0)
    assert v["state"] == "ok" and v["left"] == 0
