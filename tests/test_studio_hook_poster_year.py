"""Thiết bị hook_poster: năm 4 chữ số (num) không được trồi lên kicker / tràn mép phải; nhãn hp-kick không đè hp-big.

18/12 trên Oracle: 3 đề VSD (al_van_truyenky_nguyendu 1540, al_dia_namgiao_hue_1806, al_van_tunggia_hoankinh_1285) trượt
`check_layout` sau 2 lượt viết lại với cùng lỗi ('layout', 0, '<năm>', '#s0 > div:nth-of-type(1) > div:nth-of-type(1)').
rotation.alternatives đổi hook_slam -> hook_poster với num = năm của đề; năm 4 chữ số ở 380px nghiêng -6° quanh góc
dưới-trái có hình bao (vùng chữ thật, Playfair ~1,38em) trồi tới y ~150-210, đè kicker (#kicker y 200-231) -> content_overlap.
Vòng viết lại "rút ngắn chữ trên hình" không sửa được vì năm không rút được: lỗi khuôn, không phải lỗi lời.
Cờ data-layout-allow-overlap trên khung cảnh không có tác dụng (hyperframes 0.8.75 không kế thừa cờ từ cha).

Sửa: core.js `fitBand` co cỡ num theo vùng chữ thật SAU xoay cho gọn trong dải [kicker .. hp-kick], hp-kick nâng 760 -> 725
(vùng chữ Spectral của hp-big trồi ~0,17em trên hộp dòng); hp-big line-height 1,3 để 2 dòng không tự đè\n(Spectral ~1,52em; 1,18 cũ chồng ~22%).

E2E (cần nvm + node 22 + hyperframes@0.8.75 trong cache npx, mạng cho gsap CDN): dựng cảnh hook_poster năm 1806 ở theme
archive và 1540 ở son-mai. Bản mới phải sạch ở mọi môi trường; bản cũ (window.HFS_NOFIT) chồng năm lên kicker — phần này\nphụ thuộc font của máy nên không dựng lại được thì skip có lý do (CI ubuntu 18/12).
"""
import json
import os
import re
from pathlib import Path

import pytest

import studio

ROOT = Path(__file__).resolve().parents[1]
HOOK = (ROOT / "hyperframes_short" / "studio" / "devices" / "hook.js").read_text(encoding="utf-8")
CORE = (ROOT / "hyperframes_short" / "studio" / "core.js").read_text(encoding="utf-8")
POSTER = HOOK[HOOK.index('HFS.device("hook_poster"'):HOOK.index('HFS.device("hook_slam"')]


def _top(sel: str, css: str) -> int:
    return int(re.search(re.escape(sel) + r"\{[^}]*top:(\d+)px", css).group(1))


def test_hook_poster_num_co_theo_dai_giua_kicker_va_nhan():
    """num khổ dọc đi qua c.fitBand với dải nằm dưới kicker (y 200 + ~35) và trên hp-kick."""
    css = POSTER[POSTER.index("css: `"):POSTER.index("cssW: `")]
    m = re.search(r"c\.fitBand\(num, \{ rot: (-?\d+), l: (\d+), t: (\d+), r: [^,]+, b: (\d+)", POSTER)
    assert m, "hook_poster phải co num bằng c.fitBand"
    rot, t, b = int(m.group(1)), int(m.group(3)), int(m.group(4))
    assert rot == -6 and "rotate(-6deg)" in css                     # cùng góc với CSS
    assert t >= 200 + 40                                             # kicker base.css top 200, vùng chữ cao ≤ 36
    assert b <= _top(".hp-kick", css) - 10                           # đáy hình bao năm cách nhãn
    assert "fitBand" in CORE[CORE.index("const C = {"):]             # xuất ra ctx


def test_hook_poster_nhan_khong_de_chu_lon():
    css = POSTER[POSTER.index("css: `"):POSTER.index("cssW: `")]
    fs = int(re.search(r"\.hp-big\{[^}]*font-size:(\d+)px", css).group(1))
    kick, big = _top(".hp-kick", css), _top(".hp-big", css)
    # nhãn 32px mono cao ≤ 43 px; vùng chữ Spectral trồi ~0,17em trên hộp dòng, chừa thêm cho font ascent lớn hơn
    assert kick + 43 <= big - 0.2 * fs, (kick, big)
    assert re.search(r"\.hp-big\{[^}]*line-height:1\.3", css)           # 2 dòng chữ lớn không tự đè (như split)


# ---------------- E2E: dựng lại cảnh 0 hook_poster có năm 4 chữ số ----------------
NVM = Path.home() / ".nvm" / "nvm.sh"
E2E = NVM.exists() and os.environ.get("STUDIO_E2E", "1") != "0"


def _line(text, t0, t1):
    ws = text.split()
    step = (t1 - t0) / len(ws)
    return {"text": text, "start": t0, "end": t1,
            "words": [{"w": w, "t": round(t0 + i * step, 3), "d": round(step, 3)} for i, w in enumerate(ws)]}


def _build(job: Path, theme: str, year: str, old: bool) -> list[tuple[float, float]]:
    job.mkdir(parents=True, exist_ok=True)
    (job / "hyperframes.json").write_text(json.dumps({"paths": {"blocks": ".", "components": "components", "assets": "assets"}}))
    lines = [_line(f"Năm {year}, có một cuốn sách viết bằng chữ Hán mà ai cũng tưởng là truyện dân gian.", 0.2, 4.6)]
    scenes = [{"device": "hook_poster", "line": 0, "num": year, "kick": "TRUYỀN KỲ MẠN LỤC", "big": "AI VIẾT TRƯỚC?",
               "markAt": [0, 0.35], "ghost": ""}]
    windows = [(0.0, 5.0)]
    html = studio.compose({"kicker": f"VĂN · NĂM {year}", "foot": ""}, studio.theme(theme), lines, 5.0, windows, scenes, job)
    if old:
        html = html.replace("<body>\n", "<body>\n<script>window.HFS_NOFIT = true;</script>\n", 1)
        assert "HFS_NOFIT = true" in html
    (job / "index.html").write_text(html, encoding="utf-8")
    return windows


def _findings(job: Path, windows) -> list[dict] | None:
    """Mọi phát hiện layout/contrast (mọi mức). Một mốc --at: hyperframes 0.8.75 xếp chồng chữ chỉ thấy ở 1 mẫu là
    "warning", vòng chạy thật (nhiều mốc, chữ đứng suốt cảnh) nâng thành "error" -> test so ở MỌI mức cho chắc."""
    at = ",".join(f"{(a + b) / 2:.2f}" for a, b in windows)          # đúng mốc check_layout.sh dùng
    env = 'export PRODUCER_PAGE_NAVIGATION_TIMEOUT_MS=300000; '
    p = studio.subprocess.run(["/bin/bash", "-lc", f'{studio.NODE} {env} cd "{job}" && npx --yes {studio.HFV} check --json --at {at}'],
                              capture_output=True, text=True, timeout=900)
    try:
        d = json.loads(p.stdout[p.stdout.find("{"):])
    except ValueError:
        return None
    if not (d.get("layout") or {}).get("samples"):
        return None
    return [f for k in ("layout", "contrast") for f in (d.get(k) or {}).get("findings", [])]


def _bad(fs: list[dict]) -> list[tuple]:
    return [(f.get("code"), f.get("severity"), f.get("text"), f.get("containerSelector")) for f in fs
            if f.get("severity") == "error" or f.get("code") == "content_overlap"]


@pytest.mark.skipif(not E2E, reason="cần nvm + node 22 + hyperframes (STUDIO_E2E=0 để bỏ)")
@pytest.mark.parametrize("theme,year", [("archive", "1806"), ("son-mai", "1540")])
def test_e2e_hook_poster_nam_4_chu_so_moi_xanh(tmp_path, theme, year):
    """Bản MỚI: không lỗi, không chồng chữ ở mức nào — khẳng định ở mọi môi trường (Mac, CI ubuntu)."""
    w = _build(tmp_path / "new", theme, year, old=False)
    green = _findings(tmp_path / "new", w)
    if green is None:
        pytest.skip("không chạy được hyperframes check")
    assert _bad(green) == [], _bad(green)


@pytest.mark.skipif(not E2E, reason="cần nvm + node 22 + hyperframes (STUDIO_E2E=0 để bỏ)")
@pytest.mark.parametrize("theme,year", [("archive", "1806"), ("son-mai", "1540")])
def test_e2e_hook_poster_ban_cu_tai_hien_loi(tmp_path, theme, year):
    """Bản CŨ (tắt co chữ) chồng năm lên kicker. Chỉ để chứng minh test trên bắt đúng lỗi: số đo phụ thuộc font của máy
    (Mac: có; CI ubuntu 18/12: check không báo) nên môi trường không dựng lại được thì SKIP có lý do, không đỏ."""
    w = _build(tmp_path / "old", theme, year, old=True)
    red = _findings(tmp_path / "old", w)
    if red is None:
        pytest.skip("không chạy được hyperframes check")
    hit = [f for f in red if f.get("code") == "content_overlap" and f.get("text") == year]
    if not hit:
        pytest.skip(f"môi trường này không dựng lại được lỗi cũ (font/số đo khác): {_bad(red)}")
    assert hit
