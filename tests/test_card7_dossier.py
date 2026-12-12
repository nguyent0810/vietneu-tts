"""Thẻ con giáp FS (con_giap_card, lô fs_card7_0106) + theme dossier (VSD).

Không render, không gọi mạng; builder chạy được trên checkout sạch (không phụ thuộc output/).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

import studio
from fs_calendar import batrach as BT
from fs_calendar import canchi as K
from fs_calendar import mau as M

ROOT = Path(__file__).resolve().parents[1]
CARD_JS = ROOT / "hyperframes_short" / "studio" / "devices" / "card.js"


@pytest.fixture(scope="module")
def card7():
    spec = importlib.util.spec_from_file_location("build_fs_card7_0106", ROOT / "builders" / "short" / "build_fs_card7_0106.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------- (a) thiết bị trong studio ----------------
def test_device_registered():
    assert studio.DEVICES["con_giap_card"] == dict(purpose="hook", framing="card-on-field", axis="static", circle=0)
    assert "con_giap_card" in studio.HOOK_VISUAL_TYPES
    assert 'HFS.device("con_giap_card"' in CARD_JS.read_text(encoding="utf-8")


def test_hook_gate_single_card_scene():
    spec = {"id": "t_card", "channel": "fs", "theme": "son-mai", "kicker": "THÁNG CHẠP",
            "lines": ["Tháng Chạp, ba con giáp gặp hợp."],
            "scenes": [{"device": "con_giap_card", "line": 0, "num": "3", "head": "CON GIÁP",
                        "rows": [{"han": "巳", "name": "TỴ", "why": "tam hợp tháng Sửu"}]}]}
    assert studio.hook_errors(spec) == []


def test_card_js_token_and_seek_rules():
    js = CARD_JS.read_text(encoding="utf-8")
    assert "rgba(14,11,12" not in js                      # màu nền qua token theme
    assert '"cgBlur-" + (i || 0)' in js and "url(#${fid})" in js and 'id: "cgBlur"' not in js
    assert "s.spin != null" in js                          # spin: 0 được tôn trọng
    assert "if (s.static)" in js and "Math.max(t0, (c.dur || 8) - 3.3)" in js
    assert "Math.random" not in js and "repeat: -1" not in js
    assert "c.reveal(r.sep, t" in js                       # vạch ngăn hiện cùng hàng


# ---------------- (b) theme dossier ----------------
def test_theme_dossier_complete():
    d, ref = studio.theme("dossier"), studio.theme("son-mai")
    assert d["bgm"] == "vsd"
    assert set(ref["vars"]) <= set(d["vars"])
    assert set(ref["sfx"]) <= set(d["sfx"]) and set(ref["motion"]) <= set(d["motion"])


# ---------------- (c) quan hệ chi + dữ liệu thẻ ----------------
def test_rels_all_pairs_match_batrach(card7):
    for a in K.CHI:
        for b in K.CHI:
            out = card7.rels(a, b)                          # assert bên trong đối chiếu chi_rel
            rel = BT.chi_rel(a, b)
            if a == b:
                assert out == []
            elif out:
                assert rel in out
            else:
                assert rel == "bình thường"
            assert sorted(out) == sorted(card7.rels(b, a))


def test_months_lucky_caution(card7):
    chap, gieng = card7.month(2026, 12), card7.month(2027, 1)
    assert (chap["can"], chap["chi"], str(chap["start"]), str(chap["end"])) == ("Tân", "Sửu", "2027-01-08", "2027-02-05")
    assert (gieng["can"], gieng["chi"], str(gieng["start"]), str(gieng["end"])) == ("Nhâm", "Dần", "2027-02-06", "2027-03-07")
    assert [r["chi"] for r in card7.lucky(chap)] == ["Tỵ", "Dậu", "Dần"]
    assert [r["chi"] for r in card7.lucky(gieng)] == ["Ngọ", "Hợi", "Mão"]
    assert [r["chi"] for r in card7.caution(chap)] == ["Mùi", "Ngọ", "Tuất"]
    assert [r["chi"] for r in card7.caution(gieng)] == ["Thân", "Tỵ"]
    # "may" không bao giờ phạm Thái Tuế (xung/hình/hại năm)
    for m in (chap, gieng):
        for r in card7.lucky(m):
            assert not (card7.NEG & set(r["rel_nam"]))
    assert card7.hop_text(card7.lucky(chap), chap) == "Tỵ, Dậu hợp tháng Sửu, Dần hợp năm Ngọ"


def test_mau_table():
    assert M.mau("Kim")["hop"] == ["trắng", "xám", "bạc", "vàng", "nâu đất"]
    assert M.mau("Hỏa")["hop"] == ["đỏ", "hồng", "tím", "xanh lá"]
    for h, (_ban, sinh, _sm, khac, _km) in M.HANH_MAU.items():
        assert K.SINH[sinh] == h and K.KHAC[khac] == h


def test_build_all_offline(card7, tmp_path, monkeypatch):
    monkeypatch.setattr(card7, "SPECS", tmp_path / "specs")
    items, pkgs, facts = card7.build_all()
    assert [r["id"] for r in items] == [f"fs_c7_01{d:02d}" for d in range(6, 12)]
    assert all(r["slot"] == "02:00" and len(r["title"]) <= 40 for r in items)
    assert pkgs["fs_c7_0106"]["insight"].startswith(
        "Tháng Chạp Bính Ngọ (8/1–5/2/2027, tháng Tân Sửu): Tỵ, Dậu hợp tháng Sửu, Dần hợp năm Ngọ.")
    assert set(facts["xong_dat_2027"]["hop"]) == {"Mão", "Hợi", "Ngọ"}
    assert set(facts["xong_dat_2027"]["tranh"]) == {"Tý", "Sửu", "Tuất"}
    for r in items:                                        # TTS: <= 3 tên chi mỗi câu
        for line in r["script"]:
            words = [w.strip(".,") for w in line.split()]
            assert sum(w in K.CHI for w in words) <= 3, line
        spec = json.loads((tmp_path / "specs" / f"{r['id']}.json").read_text(encoding="utf-8"))
        assert spec["loop"] is False and spec["tail"] >= 3.5 and spec["scenes"][0]["device"] == "con_giap_card"
