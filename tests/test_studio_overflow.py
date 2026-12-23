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


@pytest.mark.skipif(not E2E, reason="cần nvm + node 22 + hyperframes (STUDIO_E2E=0 để bỏ)")
def test_e2e_ledger_nhan_14_ky_tu(tmp_path):
    """al_su_nhatduat_giotieng_1280: "TRẦN NHẬT DUẬT" ở ledger tràn mép phải 24,6 px, chỉ hỏng ở bước render."""
    (tmp_path / "hyperframes.json").write_text(json.dumps({"paths": {"blocks": ".", "components": "components", "assets": "assets"}}))
    rows = [{"y": "1255", "at": 0.4, "cells": [{"k": "", "v": v, "at": 0.4}]} for v in ("TRẦN NHẬT DUẬT", "MƯỜNG MƯƠNG MƯ")]
    html = studio.compose({"kicker": "", "foot": ""}, studio.theme("archive"), [_line("Trần Nhật Duật sinh năm 1255.", 0.2, 3.6)], 4.0,
                          [(0.0, 4.0)], [{"device": "ledger", "line": 0, "title": "", "head": [], "ghost": "", "rows": rows}], tmp_path)
    (tmp_path / "index.html").write_text(html, encoding="utf-8")
    rep = studio.overflow_check(tmp_path, 4.0)
    if rep.get("ok") is None:
        pytest.skip(f"không chạy được hyperframes check: {rep.get('raw', '')[:200]}")
    assert rep["ok"] is True, rep


def test_chu_the_mo_dung_tren_mep_anh():
    """al_dia_ducthuy_nonnuoc_1337, al_dia_kinhthanhhue_1805: hai cụm cùng xuống dòng, dải ảnh che nửa dòng cuối. `check` không
    bắt được ảnh đè chữ nên giữ bằng số: đỉnh khối chữ + chiều cao cho phép phải ở trên mép ảnh."""
    import re
    js = (Path(studio.__file__).parent / "hyperframes_short/studio/devices/hook.js").read_text(encoding="utf-8")
    for dev, box in (("hook_poster", ".hp-big"), ("hook_slam", ".hs-wrap")):
        s = js[js.index(f'HFS.device("{dev}"'):]
        top = int(re.search(re.escape(box) + r"\{[^}]*top:(\d+)px", s).group(1))
        img = int(re.search(r"hookPhoto\(c, s, st, (\d+),", s).group(1))
        cap = re.search(r"if \(im\) c\.fitStack\([^;]*, (\d+)\);", s[:s.index("enter(c")])
        assert cap and top + int(cap.group(1)) < img, dev


@pytest.mark.skipif(not E2E, reason="cần nvm + node 22 + hyperframes (STUDIO_E2E=0 để bỏ)")
def test_e2e_hook_slam_hai_cum_xuong_dong_khong_cham_anh(tmp_path):
    """Hai cụm cùng xuống dòng, đo trong trình duyệt thật: trang tự đo đáy khối chữ và mép ảnh sau khi font nạp, in kết quả
    thành lỗi console để `check` mang ra. Tắt co chữ thì chữ chạm ảnh."""
    from PIL import Image
    do = """<script>document.fonts.ready.then(() => new Promise((r) => setTimeout(r, 400))).then(() => {
      const w = document.querySelector("#s0 .hs-wrap"), p = document.querySelector("#s0 .hk-ph"), g = [...w.children];
      const rows = g.map((x) => Math.round(x.offsetHeight / parseFloat(getComputedStyle(x).fontSize) / 1.14));
      console.error("DO_CHU " + (w.offsetTop + w.offsetHeight) + " " + p.offsetTop + " " + rows.join(",") + " fit=" + ((window.__hfsDiag || {}).fit || []).length);
    });</script>"""
    out = {}
    for name in ("cu", "moi"):
        job = tmp_path / name
        job.mkdir()
        (job / "hyperframes.json").write_text(json.dumps({"paths": {"blocks": ".", "components": "components", "assets": "assets"}}))
        Image.new("RGB", (1088, 1920), (120, 150, 110)).save(job / "a.jpg")
        sc = {"device": "hook_slam", "line": 0, "kick": "", "groups": [{"text": "BỨC TƯỜNG RÊU"}, {"text": "KINH THÀNH", "big": True, "at": 0.5}],
              "markAt": 0.5, "allAtStart": True, "ghost": "", "img": "a.jpg"}
        html = studio.compose({"kicker": "", "foot": ""}, studio.theme("son-mai"), [_line("Bức tường rêu ấy là kinh thành Huế.", 0.2, 3.6)], 4.0,
                              [(0.0, 4.0)], [sc], job)
        if name == "cu":
            html = html.replace("<body>\n", "<body>\n<script>window.HFS_NOFIT = true;</script>\n", 1)
        (job / "index.html").write_text(html.replace("</body>", do + "</body>"), encoding="utf-8")
        p = studio.hf(job, "check --json --at 2.0", 600)
        m = __import__("re").search(r"DO_CHU (\d+) (\d+) ([\d,]+) fit=(\d+)", p.stdout + p.stderr)
        if not m:
            pytest.skip(f"không chạy được hyperframes check: {(p.stdout + p.stderr)[-200:]}")
        out[name] = (int(m[1]), int(m[2]), m[3], int(m[4]))
    assert out["moi"][0] < out["moi"][1] and out["moi"][2:] == ("2,2", 0), out
    if out["cu"][2] == "2,2":                                            # font máy này cũng xuống dòng như Oracle
        assert out["cu"][0] > out["cu"][1], out


def test_ly_do_qa_khong_bi_cat_cut(tmp_path, monkeypatch, capsys):
    """al_su_hoithe_dongco_1028: dòng QA in 600 ký tự đầu bị cảnh báo lint chiếm hết, cụt ở `"check": {`."""
    from pipelines.vsd.auto.loop import pipeline_reason
    monkeypatch.setattr(studio, "qa", lambda *a, **k: {"lint": {"ok": True, "warnings": ["gsap_studio_edit_blocked"] * 40},
                                                       "check": {"ok": False, "layout_errors": 2, "contrast_errors": 0}})
    assert studio.qa_gate(tmp_path, 5.0, [(0, 5)], None, True) is False
    why = pipeline_reason("studio exited 1:\n" + capsys.readouterr().out)
    assert '"layout_errors": 2' in why
