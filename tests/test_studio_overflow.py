"""Cổng tràn chữ Studio (16/12, lô 6 VSD): "TỪ CHỐI" thành "TỪ CH", dấu son "NGUYỄN HOÀNG" mất mép phải.

- `check` của HyperFrames xếp canvas_overflow vào mức info -> qa cũ báo ok; qa cũ chỉ đo giữa cảnh.
- overflow_errors: chỉ bắt chữ tràn khi ĐÃ đứng yên (tràn như nhau ở t và t+pair), bỏ lúc bay vào/seam.
- E2E (cần nvm + node 22 + hyperframes@0.8.75 trong cache npx, mạng cho gsap CDN): dựng lại đúng 2 ca lô 6;
  tắt co chữ (window.HFS_NOFIT) thì cổng ĐỎ với đúng 2 chữ, bật (mặc định) thì XANH.
"""
import json
import os
from pathlib import Path

import pytest

import studio


def _f(t, text, **ov):
    return {"code": "canvas_overflow", "severity": "info", "time": t, "text": text, "overflow": ov}


def test_samples_dense_and_paired():
    s = studio.overflow_samples(10.0)
    assert len(s) >= 38                      # mỗi 0,5 s một cặp, không chỉ giữa cảnh
    assert 0.25 in s and 0.37 in s
    assert max(s) < 10.0


def test_static_overflow_is_error():
    fs = [_f(15.25, "TỪ CHỐI", right=378.1), _f(15.37, "TỪ CHỐI", right=378.1)]
    errs = studio.overflow_errors(fs)
    assert errs == [{"text": "TỪ CHỐI", "t": 15.25, "overflow": {"right": 378.1}}]


def test_moving_overflow_is_ignored():
    # dấu son đang thu từ scale 1.7 / cảnh đang trượt: độ tràn đổi giữa hai mốc cặp -> không tính
    fs = [_f(36.25, "NGUYỄN HOÀNG", right=120.0), _f(36.37, "NGUYỄN HOÀNG", right=30.0)]
    assert studio.overflow_errors(fs) == []


def test_small_overflow_within_tolerance_ignored_but_4px_caught():
    assert studio.overflow_errors([_f(1.0, "A", right=1.5), _f(1.12, "A", right=1.5)]) == []
    assert studio.overflow_errors([_f(1.0, "B", right=4.16), _f(1.12, "B", right=4.16)])


def test_other_codes_and_empty_text_ignored():
    fs = [{"code": "container_overflow", "time": 1.0, "text": "X", "overflow": {"right": 50}},
          {"code": "container_overflow", "time": 1.12, "text": "X", "overflow": {"right": 50}},
          _f(2.0, "", right=50), _f(2.12, "", right=50)]
    assert studio.overflow_errors(fs) == []


@pytest.mark.parametrize("ov,expected", [({"ok": False}, False), ({"ok": True}, True), ({"ok": None}, True)])
def test_qa_ok_includes_overflow(ov, expected):
    assert studio.qa_ok({"lint": {"ok": True}, "check": {"ok": True}, "overflow": ov}) is expected


# ---------------- E2E: dựng lại 2 ca lô 6 ----------------
NVM = Path.home() / ".nvm" / "nvm.sh"
E2E = NVM.exists() and os.environ.get("STUDIO_E2E", "1") != "0"


def _line(text, t0, t1):
    ws = text.split()
    step = (t1 - t0) / len(ws)
    return {"text": text, "start": t0, "end": t1,
            "words": [{"w": w, "t": round(t0 + i * step, 3), "d": round(step, 3)} for i, w in enumerate(ws)]}


def _build_job(job: Path, nofit: bool) -> float:
    """Hai cảnh stamp như spec lo6_thienmu (CHÚA + NGUYỄN HOÀNG x=520 xoay -6) và lo6_quochieu (TỪ CHỐI + NHÀ THANH KHÔNG CHỊU)."""
    job.mkdir(parents=True, exist_ok=True)
    (job / "hyperframes.json").write_text(json.dumps({"paths": {"blocks": ".", "components": "components", "assets": "assets"}}))
    lines = [_line("Ông là chúa Nguyễn Hoàng trấn thủ Thuận Hóa.", 0.2, 3.6),
             _line("Nhưng lời xin ấy bị nhà Thanh từ chối.", 4.0, 7.4)]
    scenes = [{"device": "stamp", "line": 0, "kick": "", "big": "CHÚA", "han": "阮潢", "ghost": "",
               "stamps": [{"text": "NGUYỄN HOÀNG", "at": 0.6, "x": 520, "y": 1080, "rot": -6}]},
              {"device": "stamp", "line": 1, "kick": "", "big": "TỪ CHỐI", "han": "否", "ghost": "",
               "stamps": [{"text": "NHÀ THANH KHÔNG CHỊU", "at": 4.4, "x": 520, "y": 1080, "rot": -6}]}]
    dur, windows = 8.0, [(0.0, 3.88), (3.88, 8.0)]
    html = studio.compose({"kicker": "", "foot": ""}, studio.theme("son-mai"), lines, dur, windows, scenes, job)
    if nofit:
        html = html.replace("<body>\n", "<body>\n<script>window.HFS_NOFIT = true;</script>\n", 1)
        assert "HFS_NOFIT = true" in html
    (job / "index.html").write_text(html, encoding="utf-8")
    return dur


@pytest.mark.skipif(not E2E, reason="cần nvm + node 22 + hyperframes (STUDIO_E2E=0 để bỏ)")
def test_e2e_lo6_cases_red_without_fit_green_with_fit(tmp_path):
    dur = _build_job(tmp_path / "nofit", nofit=True)
    red = studio.overflow_check(tmp_path / "nofit", dur)
    if red.get("ok") is None:
        pytest.skip(f"không chạy được hyperframes check: {red.get('raw', '')[:200]}")
    texts = {e["text"] for e in red["at"]}
    assert red["ok"] is False and {"TỪ CHỐI", "NGUYỄN HOÀNG", "NHÀ THANH KHÔNG CHỊU"} <= texts, red
    assert "阮潢" not in texts and "否" not in texts            # chữ Hán nền cố ý tràn: data-layout-allow-overflow

    dur = _build_job(tmp_path / "fit", nofit=False)
    green = studio.overflow_check(tmp_path / "fit", dur)
    assert green["ok"] is True, green
