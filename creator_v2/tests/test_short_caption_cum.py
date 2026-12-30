"""Phụ đề Short chia theo nghĩa (spec "caps": "cum"): motion/stier/build.py + casefile.js + chu/chia.js."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motion" / "stier"))
import build  # noqa: E402

ENGINE = ROOT / "motion" / "hf" / "assets" / "engine"
CASEFILE = '<script src="assets/engine/casefile.js"></script>'

# chạy casefile.js trong node vm với DOM giả, in ra từng cụm phụ đề (các dòng, mốc hiện/ẩn, tween từng từ)
HARNESS = r"""
const fs = require("fs"), path = require("path"), vm = require("vm");
const [dir, file] = process.argv.slice(2), C = JSON.parse(fs.readFileSync(file, "utf8"));
class Node {
  constructor(tag) { this.tag = tag; this.className = ""; this.children = []; this.gsap = {}; this.text = "";
    this.style = {setProperty() {}}; this.classList = {add: (c) => { this.className += " " + c; }, remove() {}}; }
  set innerHTML(v) { this.text = String(v); this.children = []; } get innerHTML() { return this.text; }
  set textContent(v) { this.text = String(v); } get textContent() { return this.text; }
  appendChild(c) { this.children.push(c); return c; }
  setAttribute() {} querySelector() { return new Node("stub"); } querySelectorAll() { return []; }
}
const byId = {}, get = (k) => (byId[k] ||= new Node(k)), calls = [];
const document = {documentElement: new Node("html"), head: new Node("head"), createElement: (t) => new Node(t),
  createElementNS: (_, t) => new Node(t), querySelector: get, getElementById: get};
const timeline = () => { const t = {}; for (const m of ["set", "to", "fromTo"]) t[m] = (target, a, b, c) => {
  calls.push({target, vars: m === "fromTo" ? b : a, at: m === "fromTo" ? c : b}); return t; }; return t; };
const window = {CASE: C};
const ctx = vm.createContext({window, document, console, gsap: {timeline, set() {}},
  getComputedStyle: () => ({color: "rgb(0,0,0)", getPropertyValue: () => "#e2402d"}), makeBeat: () => ({SLAM: {}, beat: () => {}})});
const load = (f) => vm.runInContext(fs.readFileSync(path.join(dir, f), "utf8"), ctx, {timeout: 20000});
if (C.caps === "cum") { load("chu/tu_ghep.js"); load("chu/chia.js"); }
load("casefile.js");
const at = (node, pred) => calls.filter((c) => c.target === node && pred(c.vars)).map((c) => c.at);
const word = (s) => ({w: s.text, cls: s.className, at: at(s, (v) => v.opacity === 1)[0]});
const caps = get("#caps");
process.stdout.write(JSON.stringify({caps: caps.className, boxes: caps.children.map((b) => ({cls: b.className, size: b.style.fontSize || null,
  lines: b.children.some((c) => c.className === "cl") ? b.children.map((l) => l.children.map(word)) : [b.children.map(word)],
  on: at(b, (v) => v.opacity === 1)[0], off: at(b, (v) => v.opacity === 0)[0]}))}));
"""

SENTENCES = [
    "Lương bốn mươi nghìn một ký, mà tính ra hai triệu ba trăm bốn mươi nghìn đồng.",
    "Ngày mười bảy tháng Một năm một nghìn chín trăm năm mươi, nhóm cướp ra tay.",
    "Điều một trăm bảy mươi bốn — lừa đảo chiếm đoạt tài sản.",
    "— Anh ta lãnh năm năm tù — rồi biến mất",
    "Không ai biết vì sao.",
    "Pneumonoultramicroscopicsilicovolcanoconiosis là một từ rất dài.",
    "—",
]


def make_lines(sentences, step=0.3):
    lines, t = [], 0.0
    for text in sentences:
        words = []
        for tok in text.split():
            words.append({"w": tok, "t": round(t, 3), "d": step})
            t += step
        lines.append({"text": text, "start": words[0]["t"], "end": round(t, 3), "words": words})
    return lines, round(t + 0.6, 3)


def run_engine(tmp_path, lines, dur, **extra):
    node = shutil.which("node")
    if not node:
        pytest.skip("cần node")
    case = {"slug": "t", "dur": dur, "seed": 1, "accent": "#e2402d", "kicker": "K", "sub": "", "acc": ["đồng"], "lines": lines,
            "imgs": {}, "geo": None, "scenes": [], "theme": {}, **extra}
    (tmp_path / "h.js").write_text(HARNESS, encoding="utf-8")
    (tmp_path / "case.json").write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([node, str(tmp_path / "h.js"), str(ENGINE), str(tmp_path / "case.json")],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def words_of(out):
    return [w for b in out["boxes"] for line in b["lines"] for w in line]


def test_cum_keeps_every_word_verbatim_in_order_with_same_time(tmp_path):
    lines, dur = make_lines(SENTENCES)
    out = run_engine(tmp_path, lines, dur, caps="cum")
    src = [w for ln in lines for w in ln["words"]]
    shown = words_of(out)
    assert [w["w"] for w in shown] == [w["w"].strip('"“”') for w in src]     # không đổi số đọc thành chữ số
    assert [w["at"] for w in shown] == [w["t"] for w in src]                  # từng chữ vẫn sáng đúng mốc giọng
    assert "cum" in out["caps"] and all(len(b["lines"]) <= 2 for b in out["boxes"])


def test_cum_keeps_numbers_together_and_no_lone_dash(tmp_path):
    lines, dur = make_lines(SENTENCES[:4])
    out = run_engine(tmp_path, lines, dur, caps="cum")
    texts = [" ".join(w["w"] for line in b["lines"] for w in line) for b in out["boxes"]]
    for phrase in ("bốn mươi nghìn", "hai triệu ba trăm bốn mươi nghìn đồng", "một nghìn chín trăm năm mươi", "một trăm bảy mươi bốn"):
        assert any(phrase in t for t in texts), (phrase, texts)
    for line in (line for b in out["boxes"] for line in b["lines"]):
        shown = [w["w"] for w in line]
        assert shown != ["—"] and (shown[0] != "—" or shown[:3] == ["—", "Anh", "ta"])   # dấu gạch chỉ đứng đầu khi câu mở bằng nó


def test_cum_windows_are_contiguous_even_when_times_step_back(tmp_path):
    lines, dur = make_lines(SENTENCES[:3])
    lines[1]["words"][0]["t"] = round(lines[0]["words"][-1]["t"] - 1.5, 3)    # mốc câu sau lùi hẳn về trước cụm trước
    lines[0]["words"][5]["t"] = round(lines[0]["words"][4]["t"] - 0.05, 3)
    boxes = run_engine(tmp_path, lines, dur, caps="cum")["boxes"]
    for a, b in zip(boxes, boxes[1:]):
        assert a["on"] < a["off"] == b["on"]
    assert boxes[-1]["off"] == dur


def test_without_caps_the_old_four_word_grouping_stays(tmp_path):
    lines, dur = make_lines(SENTENCES[:2])
    out = run_engine(tmp_path, lines, dur)
    assert out["caps"] == "" and all(b["cls"] == "cap" and b["size"] is None and len(b["lines"]) == 1 for b in out["boxes"])
    expected = []
    for ln in lines:
        cur = []
        for k, w in enumerate(ln["words"]):
            cur.append(w)
            if w["w"][-1] in ".,…?!:;" or len(cur) >= 4 or k == len(ln["words"]) - 1:
                expected.append(cur)
                cur = []
    assert [[w["w"] for w in b["lines"][0]] for b in out["boxes"]] == [[w["w"] for w in c] for c in expected]
    assert [b["on"] for b in out["boxes"]] == pytest.approx([c[0]["t"] - 0.06 for c in expected])
    assert [b["off"] for b in out["boxes"]] == pytest.approx([c[0]["t"] - 0.06 for c in expected[1:]] + [dur])


def test_html_byte_identical_without_caps_and_loads_splitter_with_it():
    assert build.caption_html(build.HTML, {}) is build.HTML
    on = build.caption_html(build.HTML, {"caps": "cum"})
    assert on.index("chu/tu_ghep.js") < on.index("chu/chia.js") < on.index(CASEFILE)
    added = '<script src="assets/engine/chu/tu_ghep.js"></script>\n<script src="assets/engine/chu/chia.js"></script>\n'
    assert on.replace(added, "") == build.HTML
    assert all((ENGINE / "chu" / n).is_file() for n in ("chia.js", "tu_ghep.js"))


@pytest.mark.parametrize("bad", ["Cum", "so", "", True, None, ["cum"]])
def test_preflight_rejects_unknown_caps(bad):
    spec = {"lines": ["Một câu đọc mẫu."], "scenes": [{"type": "hero", "img": "a"}], "caps": bad}
    assert any("caps" in e for e in build.spec_preflight_errors("x", spec))


def test_preflight_accepts_cum_and_missing_caps():
    base = {"lines": ["Một câu đọc mẫu."], "scenes": [{"type": "hero", "img": "a"}]}
    for spec in (base, {**base, "caps": "cum"}):
        assert not any("caps" in e for e in build.spec_preflight_errors("x", spec))
