"""Cinematic v3 opt-in cho Short dọc (studio.py + studio_cine_v3.py + studio/cine_v3.js), port từ Long #680.

- Cờ tắt (không khoá, "off", hoặc chỉ có khoá cảnh `cine_v3`) -> index.html + plan.json giống hệt từng byte.
- Cờ bật -> HTML có cine_v3.js + cfg (2.5D, rack, letterbox, hero, HUD) và plan.json có thống kê.
- Không có depth / depth lỗi -> tách giả bằng CSS, build vẫn xong.
- Tất định: dựng hai lần cùng HTML; chạy cine_v3.js hai lần trên DOM giả -> cùng danh sách tween.
"""
import copy
import hashlib
import json
import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path

import pytest
from PIL import Image

import studio
import studio_cine_v3 as CINE

LINES = ["Truyền thuyết kể thành có chín vòng xoáy ốc.",
         "Đây là kinh đô nước Âu Lạc thời xưa.",
         "Còn bạn tin thành có mấy vòng?"]


def _wav(path: Path, segs):
    sr = 24000
    total = int(segs[-1]["end"] * sr) + sr // 2
    frames = bytearray()
    for n in range(total):
        t = n / sr
        on = any(s["start"] <= t < s["end"] for s in segs)
        v = int(9000 * math.sin(2 * math.pi * 220 * t) * (0.6 + 0.4 * math.sin(2 * math.pi * 3 * t))) if on else 0
        frames += struct.pack("<h", v)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(bytes(frames))


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(studio, "JOBS", tmp_path / "jobs")
    segs = [{"start": 0.0, "end": 3.0, "text": LINES[0]}, {"start": 3.2, "end": 6.0, "text": LINES[1]},
            {"start": 6.2, "end": 8.5, "text": LINES[2]}]
    wav = tmp_path / "vo.wav"
    _wav(wav, segs)
    man = tmp_path / "vo.json"
    man.write_text(json.dumps({"segments": segs}), encoding="utf-8")
    imgs = []
    for k, col in enumerate([(170, 150, 120), (140, 160, 180)]):
        p = tmp_path / f"img{k}.jpg"
        Image.new("RGB", (800, 600), col).save(p)
        imgs.append(p)
    base = {"id": "cv3_test", "channel": "test_cine", "theme": "archive", "kicker": "SỬ · THỬ", "tail": 1.0, "loop": True,
            "voice": {"wav": str(wav), "manifest": str(man)}, "lines": LINES,
            "scenes": [
                {"device": "hook_slam", "line": 0, "kick": "THỬ", "groups": [{"text": "Chín vòng?"}], "markAt": [0, "vòng"],
                 "allAtStart": True, "img": str(imgs[0])},
                {"device": "pan_tour", "line": 1, "img": str(imgs[1]), "w": 800, "h": 600, "label": "",
                 "stops": [{"x": .4, "y": .3, "z": 1.4, "at": [1, "kinh"], "note": "Di tích"}]},
                {"device": "close", "line": 2, "q": "Bạn tin thành có **mấy vòng**?", "markSpan": 2},
            ]}

    def fake_depth(path):
        d = tmp_path / "depth"; d.mkdir(exist_ok=True)
        bg, fg = d / f"{path.stem}_bg.jpg", d / f"{path.stem}_fg.png"
        Image.new("RGB", (800, 600), (90, 90, 90)).save(bg)
        Image.new("RGBA", (800, 600), (200, 10, 10, 128)).save(fg)
        return bg, fg, 0.2
    monkeypatch.setattr(CINE, "_default_depth", fake_depth)

    def build(spec, name=None):
        spec = copy.deepcopy(spec)
        spec["id"] = name or spec["id"]
        sp = tmp_path / f"{spec['id']}.json"
        sp.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        assert studio.build(sp, False, False, False, False) is True
        job = studio.JOBS / spec["id"]
        return job, (job / "index.html").read_text(encoding="utf-8"), json.loads((job / "plan.json").read_text(encoding="utf-8"))
    return base, build


def _sha(job):
    return {f: hashlib.sha256((job / f).read_bytes()).hexdigest() for f in ("index.html", "plan.json")}


def _cfg(html):
    k = html.rindex("HFS_CINE.run(") + len("HFS_CINE.run(")
    return json.JSONDecoder().raw_decode(html[k:])[0]


def test_flag_off_is_byte_identical(env):
    base, build = env
    job0, html0, plan0 = build(base, "same")
    h0 = _sha(job0)
    keyed = copy.deepcopy(base)
    keyed["scenes"][1]["cine_v3"] = {"layers": True, "letterbox": True}
    keyed["scenes"][0]["cine_v3"] = False
    for variant in (keyed, dict(copy.deepcopy(base), cine="off"), dict(copy.deepcopy(base), cine=None),
                    dict(copy.deepcopy(base), cine=False), dict(copy.deepcopy(base), cine="")):
        job, html, plan = build(variant, "same")
        assert _sha(job) == h0
    assert "HFS_CINE" not in html0 and "hfs-cine" not in html0 and "cine_v3" not in html0
    assert "cine" not in plan0
    # cine_v3.js nằm ngoài devices/: engine_version (đóng dấu trong HTML) không đổi theo nó
    assert CINE.JS.parent == studio.ST and CINE.JS.exists()
    assert CINE.JS not in list((studio.ST / "devices").glob("*.js"))


def test_flag_on_injects_effects(env):
    base, build = env
    on = dict(copy.deepcopy(base), cine="v3")
    on["scenes"][1]["cine_v3"] = {"letterbox": True, "hero": True}
    job, html, plan = build(on)
    assert '<meta name="hfs-cine" content="v3-' in html
    assert html.count("window.HFS_CINE") == 1 and html.index("HFS.run(") < html.index("HFS_CINE.run(")
    cfg = _cfg(html)
    sc = cfg["scenes"]
    assert len(sc) == 4                                   # 3 cảnh + cảnh lặp
    assert sc[0]["layers"]["mode"] == "depth" and "rack" not in sc[0]
    assert sc[1]["layers"]["mode"] == "depth" and sc[1]["rack"] and sc[1]["letterbox"] and sc[1]["hero"]
    assert sc[1]["layers"]["fx"] == .4 and sc[1]["layers"]["fy"] == .3
    assert sc[2] is None                                  # close: không phải cảnh ảnh
    assert sc[3]["layers"]["mode"] == "depth"            # cảnh lặp = cảnh 0
    for s in (sc[0], sc[1]):
        assert (job / s["layers"]["bg"]).is_file() and (job / s["layers"]["fg"]).is_file()
    assert cfg["hud"]["hide"] == sc[1]["t0"] and cfg["hud"]["show"] == plan["windows"][2][0]
    assert plan["cine"]["layers"] == 3 and plan["cine"]["depth"] == 3 and plan["cine"]["rack"] == 1
    assert plan["cine"]["letterbox"] == 1 and plan["cine"]["hero"] == 1 and plan["cine"]["hud"] is True


def test_missing_or_broken_depth_falls_back_to_css(env, monkeypatch):
    base, build = env
    on = dict(copy.deepcopy(base), cine="v3")
    monkeypatch.setattr(CINE, "_default_depth", lambda p: None)
    _, html, plan = build(on, "nodepth")
    assert all(s["layers"]["mode"] == "css" for s in _cfg(html)["scenes"] if s and "layers" in s)
    assert plan["cine"]["css"] == 3 and plan["cine"]["depth"] == 0

    def boom(p):
        raise RuntimeError("fgmask Swift binary chỉ chạy trên macOS")
    monkeypatch.setattr(CINE, "_default_depth", boom)
    _, html, plan = build(on, "brokendepth")
    assert plan["cine"]["css"] == 3
    _, html, plan = build(dict(on, cine_depth=False, cine_hud=False), "nodepthflag")
    assert plan["cine"]["css"] == 3 and _cfg(html)["hud"] is None


def test_scene_overrides_and_validation(env):
    base, build = env
    on = dict(copy.deepcopy(base), cine="v3")
    on["scenes"][0]["cine_v3"] = False
    on["scenes"][1]["cine_v3"] = {"rack": False}
    on["scenes"][1]["stops"][0]["note"] = "Phỏng dựng"       # nhãn PHỎNG DỰNG -> letterbox tự bật
    _, html, _ = build(on, "ovr")
    sc = _cfg(html)["scenes"]
    assert sc[0] is None and sc[3] is None
    assert "rack" not in sc[1] and sc[1]["letterbox"] is True and sc[1]["layers"]
    bad = copy.deepcopy(on)
    bad["scenes"][1]["cine_v3"] = {"blur": True}
    with pytest.raises(SystemExit):
        build(bad, "bad")
    with pytest.raises(SystemExit):
        build(dict(copy.deepcopy(base), cine="v2"), "bad2")


def test_enabled_is_strict():
    for v in (None, False, "", "off"):
        assert CINE.enabled({"cine": v}) is False
    assert CINE.enabled({}) is False and CINE.enabled({"cine": "v3"}) is True
    for v in (0, 0.0, 1, True, "v1", "v2", "V3", [], {}):
        with pytest.raises(SystemExit):
            CINE.enabled({"cine": v})


def test_cine_zero_is_rejected_by_build(env):
    base, build = env
    with pytest.raises(SystemExit):
        build(dict(copy.deepcopy(base), cine=0), "zero")


@pytest.mark.parametrize("loop", [True, False])
def test_hud_two_scene_spec_has_no_hud(env, loop):
    """hook + close: không có cảnh thân -> không ẩn HUD (trước đây ẩn ở cảnh kết và không hiện lại)."""
    base, build = env
    two = dict(copy.deepcopy(base), cine="v3", loop=loop)
    two["scenes"] = [two["scenes"][0], dict(two["scenes"][2], line=1)]
    _, html, plan = build(two, f"two_{loop}")
    cfg = _cfg(html)
    assert cfg["hud"] is None and plan["cine"]["hud"] is False
    assert cfg["dur"] == plan["windows"][-1][1]


def test_hud_no_loop_three_scenes(env):
    base, build = env
    _, html, plan = build(dict(copy.deepcopy(base), cine="v3", loop=False), "noloop")
    cfg = _cfg(html)
    assert len(cfg["scenes"]) == 3 and cfg["hud"] == {"hide": plan["windows"][1][0], "show": plan["windows"][2][0]}


def test_layers_off_disables_rack(env):
    base, build = env
    on = dict(copy.deepcopy(base), cine="v3")
    on["scenes"][1]["cine_v3"] = {"layers": False}
    _, html, plan = build(on, "nolayers")
    sc = _cfg(html)["scenes"][1]
    assert sc is None and plan["cine"]["rack"] == 0
    on["scenes"][1]["cine_v3"] = {"layers": False, "rack": True}     # rack khai rõ vẫn không chạy một mình
    _, html, plan = build(on, "nolayers2")
    assert _cfg(html)["scenes"][1] is None and plan["cine"]["rack"] == 0


def test_letterbox_only_on_photo_scenes(env):
    base, build = env
    on = dict(copy.deepcopy(base), cine="v3")
    on["scenes"][2]["label"] = "PHỎNG DỰNG"                          # cảnh không ảnh có nhãn -> không matte
    on["scenes"][2]["cine_v3"] = {"letterbox": True}
    _, html, plan = build(on, "lbnophoto")
    assert _cfg(html)["scenes"][2] is None and plan["cine"]["letterbox"] == 0


def test_build_twice_same_html(env):
    base, build = env
    on = dict(copy.deepcopy(base), cine="v3")
    a, _, _ = build(on, "det")
    h1 = _sha(a)
    b, _, _ = build(on, "det")
    assert _sha(b) == h1


# ---------- chạy cine_v3.js thật trong Node trên DOM giả + timeline ghi tween ----------
HARNESS = r"""
const fs = require("fs");
let ids = 0;
function N(tag, cls) {
  const n = { tag, className: cls || "", children: [], style: {}, attrs: {}, parent: null, uid: tag + (ids++),
    setAttribute(k, v) { this.attrs[k] = v; },
    appendChild(c) { c.parent = this; this.children.push(c); return c; },
    insertBefore(c, ref) { c.parent = this; const i = ref ? this.children.indexOf(ref) : -1; if (i < 0) this.children.push(c); else this.children.splice(i, 0, c); return c; },
    get nextSibling() { const p = this.parent; if (!p) return null; return p.children[p.children.indexOf(this) + 1] || null; },
    querySelector(sel) { const c = sel.slice(1); const st = [...this.children];
      while (st.length) { const x = st.shift(); if ((" " + x.className + " ").includes(" " + c + " ")) return x; st.push(...x.children); } return null; } };
  return n;
}
const byId = {};
const mk = (id, n) => { byId[id] = n; n.uid = id; return n; };
global.document = { head: N("head"), createElement: (t) => N(t), getElementById: (id) => byId[id] || null };
// s0: hook_slam (.hk-ph > img); s1: pan_tour (.pt-vp > [bd, cam > img, svg, note]); s2: close
const s0 = mk("s0", N("section")), st0 = s0.appendChild(N("div", "stage")), hk = st0.appendChild(N("div", "hk-ph")); hk.appendChild(N("img")).src = "a.jpg";
const s1 = mk("s1", N("section")), st1 = s1.appendChild(N("div", "stage")), vp = st1.appendChild(N("div", "pt-vp"));
vp.appendChild(N("img")); const cam = vp.appendChild(N("div")); const im = cam.appendChild(N("img")); im.src = "b.jpg"; im.style.width = "1080px"; im.style.height = "810px";
vp.appendChild(N("svg")); vp.appendChild(N("div", "pt-note"));
mk("s2", N("section")).appendChild(N("div", "stage"));
const s3 = mk("s3", N("section")), st3 = s3.appendChild(N("div", "stage")), hk3 = st3.appendChild(N("div", "hk-ph")); hk3.appendChild(N("img")).src = "a.jpg";
["kicker", "foot", "cap"].forEach((k) => mk(k, N("div")));
const log = [];
const name = (t) => (Array.isArray(t) ? t.map(name).join("+") : (t.attrs && t.attrs["data-cv3"]) || t.uid);
const rec = (m) => (t, a, b, at) => log.push([m, name(t), JSON.stringify(a), m === "fromTo" ? JSON.stringify(b) : null, m === "fromTo" ? at : b]);
global.window = { __timelines: { main: { set: rec("set"), to: rec("to"), fromTo: rec("fromTo"), seek: (t) => log.push(["seek", t]) } } };
global.Math.random = () => { throw new Error("Math.random"); };
global.Date = function () { throw new Error("Date"); };
eval(fs.readFileSync(process.argv[1], "utf8"));
const diag = window.HFS_CINE.run(JSON.parse(process.argv[2]));
const fg = cam.children[1] || { style: {} };
console.log(JSON.stringify({ log, diag, camOrder: cam.children.map((c) => c.attrs["data-cv3"] || c.tag), imgSrc: im.src,
  fgSrc: fg.src, fgMask: fg.style.maskImage || null, vpOrder: vp.children.map((c) => c.attrs["data-cv3"] || c.className || c.tag) }));
"""

CFG = {"v": 3, "dur": 8.45, "hud": {"hide": 3.1, "show": 6.1}, "scenes": [
    {"t0": 0, "t1": 3.1, "device": "hook_slam", "layers": {"mode": "css", "fx": .5, "fy": .45}},
    {"t0": 3.1, "t1": 6.1, "device": "pan_tour", "layers": {"mode": "depth", "bg": "assets/b_bg.jpg", "fg": "assets/b_fg.png", "fx": .4, "fy": .3},
     "rack": True, "letterbox": True, "hero": True},
    None,
    # cảnh lặp cuối ~0,45 s: mọi tween phải nằm trong [8.0, 8.45], không kéo timeline quá dur
    {"t0": 8.0, "t1": 8.45, "device": "hook_slam", "layers": {"mode": "depth", "bg": "assets/a_bg.jpg", "fg": "assets/a_fg.png", "fx": .5, "fy": .45},
     "letterbox": True, "hero": True}]}


def _node(cfg):
    if not shutil.which("node"):
        pytest.skip("không có node")
    res = subprocess.run(["node", "-e", HARNESS, str(CINE.JS), json.dumps(cfg)], capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def _tweens(log):
    """[(method, target, from, to, at)] bỏ seek."""
    out = []
    for m, t, a, b, at in (e for e in log if e[0] != "seek"):
        out.append((m, t, json.loads(a), json.loads(b) if b else None, at))
    return out


def test_js_timeline_entries_and_determinism():
    a, b = _node(CFG), _node(CFG)
    assert a == b                                          # tất định: cùng cfg -> cùng tween, cùng thứ tự
    assert a["diag"] == {"v": 3, "layers": 3, "depth": 2, "rack": 1, "letterbox": 2, "hero": 2}
    tw = _tweens(a["log"])
    tgt = {e[1] for e in tw}
    assert {"fg0", "fg1", "fg3", "mat1+mat1", "mat3+mat3", "cap", "kicker+foot"} <= tgt
    assert a["camOrder"] == ["img", "fg1"] and a["imgSrc"] == "assets/b_bg.jpg" and a["fgSrc"] == "assets/b_fg.png"
    assert a["fgMask"] is None                             # depth thật: không mặt nạ CSS
    assert a["vpOrder"][:4] == ["img", "div", "mat1", "mat1"]  # matte nằm dưới vòng khoanh + nhãn
    css = CINE.JS.read_text(encoding="utf-8")
    assert ".cv3-mat{position:absolute;left:0;right:0;pointer-events:none}" in css and "z-index" not in css.split("function el")[0]
    # mọi fromTo: đủ thuộc tính hai đầu, immediateRender:false, nằm trọn trong cảnh và trong dur
    sc = CFG["scenes"]
    for m, t, f, to, at in tw:
        if m != "fromTo":
            continue
        assert set(f) <= set(to) and to["immediateRender"] is False and at >= 0
        end = at + to["duration"]
        assert end <= CFG["dur"] + 1e-9, (t, at, end)
        for i, s in enumerate(sc):
            if s and t in (f"fg{i}", f"mat{i}+mat{i}"):
                assert s["t0"] - 1e-9 <= at and end <= s["t1"] + 1e-9, (t, at, end, s)
        if t.startswith("img"):                            # rack trên ảnh nền cảnh 1
            assert sc[1]["t0"] <= at and end <= sc[1]["t1"] + 1e-9
            assert f["filter"] == "blur(2.5px)"            # mờ tối đa 2,5px
    for i in (1, 3):                                       # phụ đề (hero) tắt/bật trong đúng cảnh
        caps = [(at, at + to["duration"]) for m, t, f, to, at in tw if t == "cap" and m == "fromTo" and sc[i]["t0"] - 1e-9 <= at <= sc[i]["t1"]]
        assert len(caps) == 2 and caps[-1][1] <= sc[i]["t1"] + 1e-9
    assert a["log"][-1] == ["seek", 0]
    hud = [e for e in tw if e[1] == "kicker+foot" and e[0] == "fromTo"]
    assert [e[4] for e in hud] == [3.1, 6.1]
    # mốc 0: trạng thái đặt sẵn == trạng thái "from" của tween đầu tiên (tua tới 0 theo thứ tự nào cũng ra cùng khung)
    for target in ("fg0", "fg1", "fg3", "mat1+mat1"):
        first_set = next(f for m, t, f, to, at in tw if t == target and m == "set" and at == 0)
        first_tw = next(f for m, t, f, to, at in tw if t == target and m == "fromTo")
        assert {k: first_set[k] for k in first_set} == {k: first_tw[k] for k in first_set}, target
    # không có depth -> mặt nạ CSS quanh tâm chú ý
    c = copy.deepcopy(CFG); c["scenes"][1]["layers"] = {"mode": "css", "fx": .4, "fy": .3}
    r = _node(c)
    assert r["imgSrc"] == "b.jpg" and r["fgSrc"] == "b.jpg" and "40% 30%" in r["fgMask"]


def test_js_pan_tour_at_zero_and_rack_needs_layers():
    # pan_tour bắt đầu ở 0: set ở mốc 0 trùng "from" (x = -dx, ảnh nền mờ sẵn) -> không lệch khi tua về 0
    c = {"v": 3, "dur": 3.0, "hud": None, "scenes": [None, {"t0": 0, "t1": 3.0, "device": "pan_tour", "rack": True,
         "layers": {"mode": "depth", "bg": "b_bg.jpg", "fg": "b_fg.png", "fx": .5, "fy": .5}}]}
    tw = _tweens(_node(c)["log"])
    sets = [f for m, t, f, to, at in tw if t == "fg1" and m == "set"]
    frm = [f for m, t, f, to, at in tw if t == "fg1" and m == "fromTo"]
    assert sets[0]["x"] == frm[0]["x"] == -12
    img_sets = [(f, at) for m, t, f, to, at in tw if t.startswith("img") and m == "set"]
    assert img_sets[0] == ({"filter": "blur(2.5px)"}, 0) and all(at > 0 for _f, at in img_sets[1:])
    # rack mà không có layers: không tween nào (không làm mờ cả ảnh)
    c["scenes"][1].pop("layers")
    r = _node(c)
    assert r["diag"]["rack"] == 0 and not [e for e in r["log"] if e[0] != "seek"]


def test_js_letterbox_without_photo_is_skipped():
    c = {"v": 3, "dur": 9.0, "hud": None, "scenes": [None, None, {"t0": 6.1, "t1": 9.0, "device": "close", "letterbox": True}]}
    r = _node(c)
    assert r["diag"]["letterbox"] == 0 and not [e for e in r["log"] if e[0] != "seek"]


def test_js_has_no_nondeterminism():
    src = CINE.JS.read_text(encoding="utf-8")
    code = "\n".join(ln for ln in src.splitlines() if not ln.strip().startswith(("/*", "*")))
    for bad in ("Math.random", "Date", "repeat: -1", "requestAnimationFrame", "setTimeout"):
        assert bad not in code
