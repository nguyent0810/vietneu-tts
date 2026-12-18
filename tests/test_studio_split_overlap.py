"""Thiết bị split: nhãn (sp-lab) không được chồng lên chữ giá trị (sp-val).

3 đề VSD 17/12 (su_trongdong_dongson, dia_vandon_1149, van_truyenky_nguyendu) hỏng `studio --strict` SAU render vì
`hyperframes check` báo content_overlap: nhãn "MẶT TRỐNG" cách hộp dòng "NGÔI SAO" 14 px, nhưng vùng chữ thật của Spectral
(~1,52em, chừa dấu tiếng Việt chồng) trồi ~27 px lên trên hộp dòng -> chồng 14/36 px (> 20% khối nhỏ).
Cờ data-layout-allow-overlap đặt trên .sp-a/.sp-b không có tác dụng (hyperframes 0.8.75 không kế thừa cờ từ cha).

E2E (cần nvm + node 22 + hyperframes@0.8.75 trong cache npx, mạng cho gsap CDN): dựng lại đúng cảnh của trongdong,
bản CSS cũ ĐỎ (content_overlap ở nhãn), bản mới XANH.
"""
import json
import os
import re
from pathlib import Path

import pytest

import studio

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "hyperframes_short" / "studio" / "devices" / "compare.js").read_text(encoding="utf-8")


def _px(sel: str, css: str) -> int:
    return int(re.search(re.escape(sel) + r"\{top:(\d+)px", css).group(1))


def test_split_khoang_cach_nhan_gia_tri_du_cho_vung_chu_that():
    css = JS[JS.index("css: `"):JS.index("cssW: `")]
    m = re.search(r"\.sp-val\{[^}]*font-size:(\d+)px", css)
    fs = int(m.group(1))
    for box, lab_h in (("sp-a", 36), ("sp-b", 36)):           # nhãn 30px mono cao 36 px
        lab, val = _px(f".{box} .sp-lab", css), _px(f".{box} .sp-val", css)
        assert re.search(re.escape(f".{box} .sp-val") + r"\{[^}]*line-height:1\.3", css)   # 2 dòng không tự đè
        # vùng chữ thật trồi ~0,17em trên hộp dòng; chừa thêm ~0,13em cho font có ascent lớn hơn Spectral
        assert lab + lab_h <= val - 0.3 * fs, (box, lab, val)
    assert 'setAttribute("data-layout-allow-overlap"' not in JS[JS.index('HFS.device("split"'):JS.index('HFS.device("myth_strike"')]


def test_split_khung_ngang_cung_chua_khoang():
    css = JS[JS.index("cssW: `"):JS.index("build(c, s, st)")]
    fs = int(re.search(r"\.sp-val\{[^}]*font-size:(\d+)px", css).group(1))
    for box in ("sp-a", "sp-b"):
        lab, val = _px(f".{box} .sp-lab", css), _px(f".{box} .sp-val", css)
        assert lab + 34 <= val - 0.3 * fs, (box, lab, val)


# ---------------- E2E: dựng lại cảnh split của su_trongdong_dongson ----------------
NVM = Path.home() / ".nvm" / "nvm.sh"
E2E = NVM.exists() and os.environ.get("STUDIO_E2E", "1") != "0"
OLD = {".sp-a .sp-lab{top:56px": ".sp-a .sp-lab{top:90px", ".sp-b .sp-lab{top:36px": ".sp-b .sp-lab{top:70px",
       ".sp-a .sp-val{top:140px;line-height:1.3}": ".sp-a .sp-val{top:140px}",
       ".sp-b .sp-val{top:120px;line-height:1.3}": ".sp-b .sp-val{top:120px}"}


def _line(text, t0, t1):
    ws = text.split()
    step = (t1 - t0) / len(ws)
    return {"text": text, "start": t0, "end": t1,
            "words": [{"w": w, "t": round(t0 + i * step, 3), "d": round(step, 3)} for i, w in enumerate(ws)]}


def _build(job: Path, old: bool) -> list[tuple[float, float]]:
    job.mkdir(parents=True, exist_ok=True)
    (job / "hyperframes.json").write_text(json.dumps({"paths": {"blocks": ".", "components": "components", "assets": "assets"}}))
    lines = [_line("Mặt trống là ngôi sao, cả trống chia ba phần.", 0.2, 3.6),
             _line("Tang trống, thân trống và chân trống.", 4.0, 7.4)]
    scenes = [{"device": "split", "line": 0, "a": {"lab": "MẶT TRỐNG", "val": "NGÔI SAO", "at": [0, 0.2]},
               "b": {"lab": "CẢ TRỐNG", "val": "BA PHẦN", "at": [0, 0.6]}, "ghost": ""},
              {"device": "split", "line": 1, "a": {"lab": "TANG TRỐNG", "val": "ẦM ẦM", "at": [1, 0.2]},
               "b": {"lab": "CHÂN TRỐNG", "val": "VỮNG CHÃI", "at": [1, 0.5]}, "ghost": ""}]
    windows = [(0.0, 3.88), (3.88, 8.0)]
    html = studio.compose({"kicker": "", "foot": ""}, studio.theme("archive"), lines, 8.0, windows, scenes, job)
    if old:
        for new, was in OLD.items():
            assert new in html
            html = html.replace(new, was)
    (job / "index.html").write_text(html, encoding="utf-8")
    return windows


def _overlaps(job: Path, windows) -> list[dict] | None:
    at = ",".join(f"{t:.2f}" for a, b in windows for t in (a + (b - a) * .55, a + (b - a) * .8))
    env = 'export PRODUCER_PAGE_NAVIGATION_TIMEOUT_MS=300000; '
    p = studio.subprocess.run(["/bin/bash", "-lc", f'{studio.NODE} {env} cd "{job}" && npx --yes {studio.HFV} check --json --at {at}'],
                              capture_output=True, text=True, timeout=900)
    try:
        d = json.loads(p.stdout[p.stdout.find("{"):])
    except ValueError:
        return None
    if not (d.get("layout") or {}).get("samples"):
        return None
    return [f for f in d["layout"]["findings"] if f.get("code") == "content_overlap" and f.get("severity") == "error"]


@pytest.mark.skipif(not E2E, reason="cần nvm + node 22 + hyperframes (STUDIO_E2E=0 để bỏ)")
def test_e2e_split_cu_do_moi_xanh(tmp_path):
    w = _build(tmp_path / "old", old=True)
    red = _overlaps(tmp_path / "old", w)
    if red is None:
        pytest.skip("không chạy được hyperframes check")
    assert {f.get("text") for f in red} >= {"MẶT TRỐNG", "CẢ TRỐNG", "VỮNG"}, red      # nhãn đè giá trị; giá trị 2 dòng tự đè
    w = _build(tmp_path / "new", old=False)
    green = _overlaps(tmp_path / "new", w)
    assert green == [], green
