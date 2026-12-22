"""Khung vàng cho từng loại cảnh (#986): sửa engine mà cảnh cũ không đổi hình mà không ai biết.

LỆNH CHẠY TAY, không vào CI (chụp cảnh cần Chrome, Node và font của máy). Chạy từ gốc repo:

    python tools/scene_regress.py manifest --build            # sinh tests/golden/scenes/manifest.json (không chụp)
    python tools/scene_regress.py check [--engine E] [--only loại,loại] [--machine NHÃN]
    python tools/scene_regress.py accept --machine NHÃN [--only loại]   # đổi hình CÓ CHỦ Ý: ghi lại khung vàng
    python tools/scene_regress.py determinism                  # chụp hai lần phải ra cùng băm
    python tools/scene_regress.py seekorder                    # chụp theo thứ tự mốc ngược phải ra cùng băm
    thêm --list vào lệnh nào cũng được: chỉ in mẫu sẽ chạy, không chụp.

Hai engine: `casewide` (creator_v2, MIM/CK/CL) và `longform` (gốc repo, FS/BUD). Không gộp.

Mỗi mẫu (một loại cảnh, một biến thể) có ba mốc: start, mid, end. Khung vàng của mỗi mốc là băm cảm nhận dHash 256 bit
(16x16) kèm ảnh thu nhỏ cạnh dài 160 px (JPEG) để người review nhìn, ở tests/golden/scenes/<engine>/. Không lưu ảnh gốc,
không so từng điểm ảnh: font và trình duyệt khác máy sẽ gây báo nhầm. Mỗi bộ khung vàng ghi hệ điều hành và nhãn máy
do người chạy truyền (`--machine`, không tự đọc tên máy); `check` cảnh báo khi nhãn khác.

Ngưỡng Hamming mặc định (DEFAULT_THRESHOLD) là giá trị KHỞI ĐẦU, chưa hiệu chỉnh trên máy chuẩn: lần đầu chạy `check` hai lần
liên tiếp trên máy chuẩn rồi chỉnh `--threshold` cho hợp.

Bộ chụp là một đối tượng thay được (`Capturer`): bản thật nằm ở CasewideCapturer và LongformCapturer, test truyền bộ giả.
Bản thật dựa trên:
- casewide: creator_v2/tools/casewide_showreel.py (sample_catalog, build_pages; cách chụp puppeteer-core + Chrome như pagecheck).
- longform: hf_style_demo.py (build_reel, make_project) và cách seek playwright của `seekorder` trong đó.
Hai bản thật này CHƯA được chạy thật khi viết (máy đang dựng video); Lead kênh chạy lần đầu trên máy chuẩn.
"""
from __future__ import annotations

import argparse
import ast
import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CV2 = ROOT / "creator_v2"
GOLDEN = ROOT / "tests" / "golden" / "scenes"
MANIFEST_NAME = "manifest.json"
ENGINES = ("casewide", "longform")
MARKS = ("start", "mid", "end")
HASH_SIZE = 16                      # dHash (HASH_SIZE+1) x HASH_SIZE -> HASH_SIZE^2 bit
DEFAULT_THRESHOLD = 16              # bit lệch tối đa trên 256: GIÁ TRỊ KHỞI ĐẦU, cần hiệu chỉnh trên máy chuẩn
THUMB_LONG_SIDE = 160
# Mốc chụp, giây tương đối so với đầu cảnh. casewide: cảnh dài 7 s (casewide_showreel.SEC). longform: như style_times của hf_style_demo.
CASEWIDE_MARKS = {"start": 0.6, "mid": 3.5, "end": 6.45}
LONGFORM_MARKS = {"start": 1.0, "mid": 3.9, "end": 6.85}
DEFAULT_OUT = ROOT / "output" / "scene_regress"   # output/ nằm ngoài git


# ---------- băm cảm nhận ----------

def dhash(img, size: int = HASH_SIZE) -> int:
    """dHash (size x size bit): thu về xám (size+1) x size, bit = điểm trái sáng hơn điểm phải. Chỉ cần Pillow."""
    from PIL import Image
    g = img.convert("L").resize((size + 1, size), Image.LANCZOS)
    px = g.tobytes()   # ảnh L: một byte một điểm
    h = 0
    for y in range(size):
        row = px[y * (size + 1):(y + 1) * (size + 1)]
        for x in range(size):
            h = (h << 1) | (1 if row[x] > row[x + 1] else 0)
    return h


def hash_hex(h: int, size: int = HASH_SIZE) -> str:
    return f"{h:0{size * size // 4}x}"


def hamming(a: int | str, b: int | str) -> int:
    ia = int(a, 16) if isinstance(a, str) else a
    ib = int(b, 16) if isinstance(b, str) else b
    return bin(ia ^ ib).count("1")


def make_thumb(img, long_side: int = THUMB_LONG_SIDE):
    t = img.convert("RGB").copy()
    t.thumbnail((long_side, long_side))
    return t


# ---------- manifest ----------

def slug(s: str) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "-", str(s)).strip("-").lower()


def sample_id(engine: str, stype: str, variant, taken: set) -> str:
    base = f"{engine}-{slug(stype)}" + (f"-{slug(variant)}" if variant else "")
    sid, n = base, 2
    while sid in taken:
        sid, n = f"{base}-{n}", n + 1
    taken.add(sid)
    return sid


def _add_creator_paths():
    for p in (CV2 / "tools", CV2 / "motion" / "long", CV2 / "motion", CV2):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))


def casewide_types() -> list[str]:
    """Loại cảnh engine casewide khai (scene_params.SCENE_KEYS), đọc bằng ast để khỏi nạp cả creator_v2."""
    tree = ast.parse((CV2 / "motion" / "long" / "scene_params.py").read_text(encoding="utf-8"))
    for n in tree.body:
        t = n.targets[0] if isinstance(n, ast.Assign) else getattr(n, "target", None)
        if isinstance(t, ast.Name) and t.id == "SCENE_KEYS" and isinstance(n.value, ast.Dict):
            return [k.value for k in n.value.keys if isinstance(k, ast.Constant)]
    raise RuntimeError("không thấy SCENE_KEYS trong scene_params.py")


def longform_types() -> list[str]:
    """Loại cảnh engine longform khai (hyperframes_bridge.VISUAL_TYPES), đọc bằng ast."""
    tree = ast.parse((ROOT / "hyperframes_bridge.py").read_text(encoding="utf-8"))
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "VISUAL_TYPES" for t in n.targets):
            return list(ast.literal_eval(n.value))
    raise RuntimeError("không thấy VISUAL_TYPES trong hyperframes_bridge.py")


def casewide_samples() -> list[dict]:
    """Mẫu lấy từ sample_catalog() của casewide_showreel.py (đúng danh mục showreel đang dùng)."""
    _add_creator_paths()
    import casewide_showreel as C
    seen: dict = {}
    taken: set = set()
    out = []
    for stype, tag, _sc in C.sample_catalog():
        n = seen.get((stype, tag), 0)
        seen[(stype, tag)] = n + 1
        out.append({"id": sample_id("casewide", stype, tag, taken), "engine": "casewide", "type": stype, "variant": tag,
                    "gen": {"kind": "casewide_catalog", "type": stype, "tag": tag, "n": n}, "marks": dict(CASEWIDE_MARKS)})
    return out


def _showreel_lines(node) -> list | None:
    try:
        v = ast.literal_eval(node)
    except Exception:
        return None
    return v if isinstance(v, list) and all(isinstance(x, str) for x in v) else None


def extract_showreel_specs(path: Path, known_types) -> list[dict]:
    """Rút các cảnh sơ đồ từ hf_showreel.py MÀ KHÔNG CHẠY nó (script chạy ffmpeg và render khi nạp).
    Đi qua cây ast, theo từng khối `if` (mỗi cuộn một khối), gom `L` (lời), `visuals` (dict, hoặc visuals["k"] = ...).
    Trả [{section, key, line, spec}]. Giá trị tính từ tên phụ (yrs, lst) thì tính bằng eval giới hạn; không tính được thì
    dựng mẫu khuyết chỉ có `type` (và `variant`, `scene` nếu là hằng) để vẫn tính là phủ loại."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    env: dict = {}
    safe = {"dict": dict, "str": str, "range": range, "list": list, "zip": zip}

    def ev(node):
        return eval(compile(ast.Expression(node), "<showreel>", "eval"), {"__builtins__": safe}, dict(env))  # noqa: S307 (mã của chính repo)

    for n in tree.body:   # tên phụ ở cấp module: yrs (literal) và lst (lambda)
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ("yrs", "lst"):
            try:
                env[n.targets[0].id] = ev(n.value)
            except Exception:
                pass

    def stubs(node) -> list[dict]:
        out = []
        for d in ast.walk(node):
            if isinstance(d, ast.Dict):
                kv = {}
                for k, v in zip(d.keys, d.values):
                    if isinstance(k, ast.Constant) and isinstance(k.value, str) and isinstance(v, ast.Constant):
                        kv[k.value] = v.value
                if kv.get("type") in known_types:
                    out.append(kv)
        return out

    found: list[dict] = []
    lines_by_section: dict = {}

    def label(test) -> str:
        strs = [c.value for c in ast.walk(test) if isinstance(c, ast.Constant) and isinstance(c.value, str)]
        names = [c.id for c in ast.walk(test) if isinstance(c, ast.Name) and c.id.isupper()]
        return strs[0] if strs else (names[0].lower() if names else "if")

    def add(section, key, node):
        try:
            val = ev(node)
        except Exception:
            val = None
        if isinstance(val, dict) and key is None:   # cả dict visuals (hoặc comprehension)
            for k, spec in val.items():
                if isinstance(spec, dict) and spec.get("type") in known_types:
                    found.append({"section": section, "key": str(k), "spec": spec})
            return
        if isinstance(val, dict) and val.get("type") in known_types:
            found.append({"section": section, "key": key, "spec": val})
            return
        for st in stubs(node):
            found.append({"section": section, "key": key, "spec": st})

    def visit(stmts, section):
        for st in stmts:
            if isinstance(st, ast.If):
                visit(st.body, label(st.test))
                visit(st.orelse, section)
            elif isinstance(st, (ast.For, ast.With, ast.Try)):
                visit(st.body, section)
            elif isinstance(st, ast.Assign) and len(st.targets) == 1:
                t = st.targets[0]
                if isinstance(t, ast.Name) and t.id == "L":
                    ls = _showreel_lines(st.value)
                    if ls is not None:
                        lines_by_section[section] = ls
                elif isinstance(t, ast.Name) and t.id == "visuals":
                    if isinstance(st.value, ast.Dict):   # từng phần tử một để phần tử hỏng không kéo cả dict
                        for k, v in zip(st.value.keys, st.value.values):
                            kk = k.value if isinstance(k, ast.Constant) else None
                            add(section, str(kk) if kk is not None else None, v)
                    else:
                        add(section, None, st.value)
                elif isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id == "visuals":
                    sl = t.slice
                    add(section, str(sl.value) if isinstance(sl, ast.Constant) else None, st.value)

    visit(tree.body, "base")
    for f in found:
        ls = lines_by_section.get(f["section"]) or lines_by_section.get("base") or []
        k = f["key"]
        f["line"] = ls[int(k) - 1].replace("**", "") if k and k.isdigit() and 0 < int(k) <= len(ls) else ""
    return found


def longform_samples() -> list[dict]:
    """Mẫu lấy từ bộ style của hf_style_demo.REELS (đúng cuộn đó) và từ hf_showreel.py (đọc bằng ast, không chạy)."""
    known = set(longform_types())
    taken: set = set()
    seen: set = set()
    out = []

    def push(stype, variant, gen):
        if (stype, variant) in seen:
            return
        seen.add((stype, variant))
        out.append({"id": sample_id("longform", stype, variant, taken), "engine": "longform", "type": stype, "variant": variant,
                    "gen": gen, "marks": dict(LONGFORM_MARKS)})

    try:
        sys.path.insert(0, str(ROOT))
        import hf_style_demo
        for reel, R in hf_style_demo.REELS.items():
            for k, spec in R["visuals"].items():
                if spec.get("type") in known:
                    push(spec["type"], spec.get("variant") or spec.get("preset"), {"kind": "style_reel", "reel": reel, "key": str(k)})
    except Exception as e:   # noqa: BLE001  (thiếu thì bỏ phần này, báo ở stderr)
        print(f"! không nạp được hf_style_demo.REELS: {e}", file=sys.stderr)
    for f in extract_showreel_specs(ROOT / "hf_showreel.py", known):
        spec = f["spec"]
        push(spec["type"], spec.get("variant") or spec.get("preset"),
             {"kind": "showreel_scene", "section": f["section"], "key": f["key"], "line": f["line"], "spec": spec})
    return out


def build_manifest() -> dict:
    eng = {}
    for name, types_fn, samples_fn in (("casewide", casewide_types, casewide_samples), ("longform", longform_types, longform_samples)):
        types = types_fn()
        samples = samples_fn()
        have = {s["type"] for s in samples}
        eng[name] = {"types": len(types), "types_with_sample": len([t for t in types if t in have]),
                     "missing": sorted(t for t in types if t not in have), "samples": samples}
    return {"version": 1, "hash": {"algo": "dhash", "size": HASH_SIZE}, "marks": list(MARKS), "engines": eng}


def load_manifest(golden_dir: Path) -> dict:
    p = golden_dir / MANIFEST_NAME
    if not p.is_file():
        raise SystemExit(f"chưa có {p.name}: chạy `scene_regress.py manifest --build` trước")
    return json.loads(p.read_text(encoding="utf-8"))


def select_samples(manifest: dict, engines, only: set) -> list[dict]:
    out = []
    for e in engines:
        for s in (manifest.get("engines", {}).get(e, {}).get("samples") or []):
            if not only or s["type"] in only:
                out.append(s)
    return out


# ---------- bộ chụp ----------

class Capturer:
    """Bộ chụp một engine. capture(mẫu, thứ tự mốc) -> {mốc: ảnh PIL}. Chụp lần lượt đúng thứ tự `order`
    (seekorder dựa vào đó). Test truyền bộ giả kế thừa lớp này."""

    def capture(self, sample: dict, order: list[str]) -> dict:
        raise NotImplementedError

    def capture_many(self, samples: list[dict], order: list[str]) -> dict:
        """{id: {mốc: ảnh} hoặc Exception}. Bản thật có thể chụp cả lô trong một lần mở trình duyệt."""
        out = {}
        for s in samples:
            try:
                out[s["id"]] = self.capture(s, list(order))
            except Exception as e:   # noqa: BLE001  một mẫu lỗi không kéo cả lô
                out[s["id"]] = e
        return out


def _find_chrome():
    """Như casewide_showreel.capture: pagecheck.find_tools, rồi Chrome của hyperframes, rồi Chrome hệ thống (Windows)."""
    _add_creator_paths()
    from pagecheck import find_tools
    node, puppeteer, chrome = find_tools()
    if chrome is None:
        cands = sorted((Path.home() / ".cache" / "hyperframes" / "chrome").glob("**/chrome-headless-shell.exe"))
        cands += [Path(p) for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe") if Path(p).is_file()]
        chrome = cands[-1] if cands else None
    if not all((node, puppeteer, chrome)):
        raise RuntimeError("thiếu Node, puppeteer-core hoặc Chrome (xem creator_v2/motion/long/pagecheck.py:find_tools)")
    return node, puppeteer, chrome


# Node (puppeteer-core): mỗi mẫu một trang; seek lần lượt các mốc trong một trang, đúng thứ tự đưa vào, chụp PNG mỗi mốc.
_CASEWIDE_JS = r"""
const { pathToFileURL } = require('url');
const fs = require('fs');
(async () => {
  const puppeteer = require(process.argv[2]);
  const jobs = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
  const browser = await puppeteer.launch({ executablePath: process.argv[3], headless: true,
    args: ['--allow-file-access-from-files', '--no-sandbox'], defaultViewport: { width: 1920, height: 1080 } });
  for (const j of jobs) {
    const errors = [];
    const page = await browser.newPage();
    page.on('pageerror', e => errors.push(String(e.message || e)));
    try {
      await page.goto(pathToFileURL(j.html).href, { waitUntil: 'load', timeout: 60000 });
      await new Promise(r => setTimeout(r, 1500));
      await page.evaluate(() => document.fonts && document.fonts.ready);
      for (const s of j.shots) {
        const ok = await page.evaluate((t) => {
          const tl = window.__timelines && window.__timelines.main;
          if (!tl) return false;
          tl.pause(); tl.seek(t, false); return true;
        }, s.t);
        if (!ok) errors.push('không có timeline main');
        await new Promise(r => setTimeout(r, 250));
        await page.screenshot({ path: s.out, type: 'png' });
      }
    } catch (e) { errors.push(String(e.message || e)); }
    await page.close().catch(() => {});
    process.stdout.write(JSON.stringify({ id: j.id, errors }) + '\n');
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
"""


class CasewideCapturer(Capturer):
    """Bản thật cho casewide: dựng trang bằng casewide_showreel.build_pages (đúng engine casewide.js), chụp bằng puppeteer-core + Chrome.
    CHƯA chạy thật khi viết."""

    def capture(self, sample, order):
        res = self.capture_many([sample], order)[sample["id"]]
        if isinstance(res, Exception):
            raise res
        return res

    def capture_many(self, samples, order):
        from PIL import Image
        _add_creator_paths()
        import build_long as BL
        import casewide_showreel as C
        node, puppeteer, chrome = _find_chrome()
        catalog: dict = {}
        for stype, tag, sc in C.sample_catalog():
            catalog.setdefault((stype, tag), []).append((stype, tag, sc))
        items, ok_samples, results = [], [], {}
        for s in samples:
            g = s["gen"]
            lst = catalog.get((g["type"], g["tag"]), [])
            if g["n"] < len(lst):
                items.append(lst[g["n"]])
                ok_samples.append(s)
            else:
                results[s["id"]] = RuntimeError(f"mẫu {g['type']}/{g['tag']} không còn trong sample_catalog")
        hf = BL.HF
        pages: list = []
        tmp = Path(tempfile.mkdtemp(prefix="scene_regress_"))
        try:
            pages = C.build_pages(items, None, hf)
            jobs = []
            for s, pg in zip(ok_samples, pages):
                jobs.append({"id": s["id"], "html": pg["html"],
                             "shots": [{"t": s["marks"][m], "out": str(tmp / f"{s['id']}__{m}.png")} for m in order]})
            mf = tmp / "jobs.json"
            mf.write_text(json.dumps(jobs), encoding="utf-8")
            js = tmp / "shoot.cjs"
            js.write_text(_CASEWIDE_JS, encoding="utf-8")
            r = subprocess.run([node, str(js), str(puppeteer), str(chrome), str(mf)], cwd=str(CV2 / "motion" / "hf"),
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
            errs = {}
            for line in (r.stdout or "").splitlines():
                if line.startswith("{"):
                    try:
                        d = json.loads(line)
                        errs[d["id"]] = d.get("errors") or []
                    except ValueError:
                        pass
            if r.returncode:
                print((r.stderr or "")[-600:], file=sys.stderr)
            for s in ok_samples:
                try:
                    results[s["id"]] = {m: Image.open(tmp / f"{s['id']}__{m}.png").convert("RGB") for m in order}
                    for im in results[s["id"]].values():
                        im.load()
                except OSError:
                    results[s["id"]] = RuntimeError("không chụp được: " + "; ".join(errs.get(s["id"]) or ["không có ảnh"])[:200])
        finally:
            for pg in pages:
                Path(pg["html"]).unlink(missing_ok=True)
            shutil.rmtree(hf / "assets" / "long" / "_showreel", ignore_errors=True)
            shutil.rmtree(tmp, ignore_errors=True)
        return results


# Node (playwright-core, như SEEK_JS của hf_style_demo): mở trang một lần, seek lần lượt các mốc, chụp PNG mỗi mốc.
_LONGFORM_JS = r"""
const [,, PW, URL, PLAN] = process.argv;
const { chromium } = require(PW);
const fs = require("fs");
(async () => {
  const browser = await chromium.launch({ channel: "chrome", headless: true, args: ["--disable-gpu", "--force-device-scale-factor=1"] });
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  page.on("pageerror", (e) => console.error("[page]", e.message));
  await page.addInitScript(() => {
    window.__hyperframes = { getVariables() {
      const el = document.querySelector("[data-composition-variables]"), out = {};
      if (el) JSON.parse(el.getAttribute("data-composition-variables")).forEach((d) => { out[d.id] = d.default; });
      return out;
    } };
  });
  await page.goto(URL);
  await page.waitForFunction(() => window.__timelines && window.__timelines.main && window.__timelines.main.duration() > 0, null, { timeout: 60000 });
  await page.evaluate(() => Promise.all(Array.from(document.fonts).map((f) => f.load().catch(() => null))));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(1500);
  for (const sh of JSON.parse(PLAN)) {
    await page.evaluate((t) => { const tl = window.__timelines.main; tl.pause(); tl.seek(t, false); }, sh.t);
    await page.evaluate(() => document.fonts.ready);
    await page.waitForFunction(() => document.fonts.status === "loaded", null, { timeout: 30000 });
    await page.waitForTimeout(120);
    fs.writeFileSync(sh.out, await page.screenshot({ type: "png" }));
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def _remap_at(obj, shift: int):
    """hf_showreel đánh `at`/`until` theo SỐ CÂU của cuộn gốc; mẫu đơn lẻ đặt cảnh ở câu 2 nên dời cho khớp."""
    if isinstance(obj, dict):
        return {k: (v + shift if k in ("at", "until") and isinstance(v, int) and not isinstance(v, bool) else _remap_at(v, shift)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_remap_at(v, shift) for v in obj]
    return obj


class LongformCapturer(Capturer):
    """Bản thật cho longform: dựng reel qua hf_style_demo.build_reel (bridge, chặn lệnh render), project tạm như hf_qa,
    mở trang một lần và seek theo thứ tự mốc bằng playwright-core. CHƯA chạy thật khi viết."""

    def __init__(self):
        self._projects: dict = {}

    def _project(self, sample, work: Path):
        sys.path.insert(0, str(ROOT))
        import hf_style_demo as H
        g = sample["gen"]
        if g["kind"] == "style_reel":
            reel, key = g["reel"], g["key"]
            created = None
        else:
            key = "2"
            reel = "sr_" + slug(sample["id"]).replace("-", "_")
            spec = json.loads(json.dumps(g["spec"]))
            if g.get("key") and str(g["key"]).isdigit():
                spec = _remap_at(spec, 2 - int(g["key"]))
            H.REELS[reel] = {"lines": ["**Mẫu kiểm khung vàng**", g.get("line") or "Một câu mẫu để thấy cảnh.", "Một câu thường kế tiếp.", "Hết."],
                             "visuals": {"2": spec}}
            created = reel
        try:
            if reel in self._projects:
                return self._projects[reel], key
            comp, vars_path, lines = H.build_reel(reel, work)
            proj = H.make_project(comp, vars_path, "sr_" + reel)
            self._projects[reel] = (proj, lines)
            return self._projects[reel], key
        finally:
            if created:
                H.REELS.pop(created, None)

    def capture(self, sample, order):
        from PIL import Image
        pw = sorted(Path.home().glob(".npm/_npx/*/node_modules/playwright-core"))
        if not pw:
            raise RuntimeError("không thấy playwright-core trong ~/.npm/_npx (chạy hyperframes một lần để npx tải)")
        with tempfile.TemporaryDirectory(prefix="scene_regress_") as td:
            td = Path(td)
            (proj, lines), key = self._project(sample, td)
            ln = lines[int(key) - 1]
            start = float(ln["start"])
            plan = [{"t": round(start + sample["marks"][m], 2), "out": str(td / f"{m}.png")} for m in order]
            js = td / "seek.cjs"
            js.write_text(_LONGFORM_JS, encoding="utf-8")
            r = subprocess.run(["node", str(js), str(pw[-1]), (proj / "index.html").resolve().as_uri(), json.dumps(plan)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
            if r.returncode:
                raise RuntimeError("chụp longform lỗi: " + (r.stdout + r.stderr)[-300:])
            out = {m: Image.open(td / f"{m}.png").convert("RGB") for m in order}
            for im in out.values():
                im.load()
            return out


def make_capturer(engine: str, factory: str | None = None) -> Capturer:
    """factory dạng `module:callable` (tuỳ chọn, để thay bộ chụp); mặc định bản thật."""
    if factory:
        mod, _, fn = factory.partition(":")
        import importlib
        return getattr(importlib.import_module(mod), fn)(engine)
    return CasewideCapturer() if engine == "casewide" else LongformCapturer()


# ---------- khung vàng ----------

def golden_path(golden_dir: Path, engine: str) -> Path:
    return golden_dir / engine / "golden.json"


def load_golden(golden_dir: Path, engine: str) -> dict | None:
    p = golden_path(golden_dir, engine)
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print(f"! {p.name} của {engine} hỏng, coi như chưa có khung vàng", file=sys.stderr)
        return None


def save_golden(golden_dir: Path, engine: str, data: dict) -> None:
    p = golden_path(golden_dir, engine)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def label(s: dict) -> str:
    return s["type"] + (f" · {s['variant']}" if s.get("variant") else "")


def _capture_all(capturer: Capturer, samples: list, order: list) -> tuple[dict, list]:
    res = capturer.capture_many(samples, order)
    ok, errs = {}, []
    for s in samples:
        r = res.get(s["id"])
        if isinstance(r, dict) and all(m in r for m in order):
            ok[s["id"]] = r
        else:
            errs.append((s, r if isinstance(r, Exception) else RuntimeError("bộ chụp không trả đủ mốc")))
    return ok, errs


def drift_sheet(rows: list, golden_dir: Path, out: Path) -> Path | None:
    """Tờ ảnh trước (khung vàng thu nhỏ) và sau (ảnh chụp lại) chỉ cho cảnh lệch. rows: [(engine, mẫu, mốc, dist, ảnh mới)]."""
    if not rows:
        return None
    from PIL import Image, ImageDraw
    W = 320
    pad = 8
    head = 18
    sheet = Image.new("RGB", (2 * W + 3 * pad, len(rows) * (W * 9 // 16 + head + pad) + pad), (24, 24, 26))
    d = ImageDraw.Draw(sheet)
    y = pad
    for engine, s, mark, dist, new, thumb in rows:
        d.text((pad, y), f"{engine} {label(s)} [{mark}] lệch {dist} bit   (trái: khung vàng, phải: bây giờ)", fill=(240, 220, 150))
        y += head
        h = W * 9 // 16
        if thumb and (golden_dir / engine / thumb).is_file():
            old = Image.open(golden_dir / engine / thumb).convert("RGB").resize((W, h))
            sheet.paste(old, (pad, y))
        sheet.paste(new.convert("RGB").resize((W, h)), (2 * pad + W, y))
        y += h + pad
    out.mkdir(parents=True, exist_ok=True)
    p = out / "drift_sheet.jpg"
    sheet.save(p, quality=85)
    return p


def cmd_check(a, capturers) -> int:
    man = load_manifest(a.golden_dir)
    only = {x for x in a.only.split(",") if x}
    drift, errors, nogold, clean = [], [], 0, 0
    rows = []
    for engine in a.engines:
        samples = select_samples(man, [engine], only)
        gold = load_golden(a.golden_dir, engine)
        if a.list:
            for s in samples:
                have = bool(gold and s["id"] in gold.get("samples", {}))
                print(f"{engine}\t{label(s)}\t{'có khung vàng' if have else 'chưa có khung vàng'}")
            continue
        if gold is None:
            print(f"[{engine}] chưa có khung vàng cho {len(samples)} mẫu (chạy `accept --machine NHÃN` trên máy chuẩn trước).")
            nogold += len(samples)
            continue
        if a.machine and gold.get("machine") and a.machine != gold["machine"]:
            print(f"! [{engine}] máy hiện tại '{a.machine}' khác máy của khung vàng '{gold['machine']}': font/trình duyệt khác có thể gây lệch nhầm.")
        elif not a.machine and gold.get("machine"):
            print(f"! [{engine}] không có --machine: khung vàng chụp trên máy '{gold['machine']}', hãy chắc đây là cùng máy.")
        todo = [s for s in samples if s["id"] in gold.get("samples", {})]
        nogold += len(samples) - len(todo)
        for s in samples:
            if s["id"] not in gold.get("samples", {}):
                print(f"  - {engine} {label(s)}: chưa có khung vàng")
        if not todo:
            continue
        shots, errs = _capture_all(capturers[engine], todo, list(MARKS))
        for s, e in errs:
            errors.append((engine, s, e))
            print(f"  ! {engine} {label(s)}: lỗi chụp: {e}")
        for s in todo:
            if s["id"] not in shots:
                continue
            bad_marks = []
            for m in MARKS:
                g = gold["samples"][s["id"]].get(m)
                if not g:
                    nogold += 1
                    print(f"  - {engine} {label(s)} [{m}]: chưa có khung vàng")
                    continue
                dist = hamming(dhash(shots[s["id"]][m]), g["hash"])
                if dist > a.threshold:
                    bad_marks.append((m, dist))
                    rows.append((engine, s, m, dist, shots[s["id"]][m], g.get("thumb")))
            if bad_marks:
                drift.append((engine, s, bad_marks))
                print(f"  LỆCH {engine} {label(s)}: " + ", ".join(f"{m} {d} bit" for m, d in bad_marks))
            else:
                clean += 1
    if a.list:
        return 0
    sheet = drift_sheet(rows, a.golden_dir, a.out)
    print(f"\n{clean} mẫu khớp, {len(drift)} mẫu lệch (ngưỡng {a.threshold} bit), {nogold} mốc/mẫu chưa có khung vàng, {len(errors)} lỗi chụp.")
    if sheet:
        print(f"Tờ ảnh trước/sau: {sheet}")
    if drift:
        kinds = sorted({f"{e}:{label(s)}" for e, s, _ in drift})
        print("Loại cảnh lệch: " + "; ".join(kinds))
        return 1
    return 2 if errors else 0


def cmd_accept(a, capturers) -> int:
    man = load_manifest(a.golden_dir)
    only = {x for x in a.only.split(",") if x}
    changed_md: list[str] = []
    n_err = 0
    for engine in a.engines:
        samples = select_samples(man, [engine], only)
        if a.list:
            for s in samples:
                print(f"{engine}\t{label(s)}")
            continue
        gold = load_golden(a.golden_dir, engine) or {"version": 1, "samples": {}}
        shots, errs = _capture_all(capturers[engine], samples, list(MARKS))
        for s, e in errs:
            n_err += 1
            print(f"  ! {engine} {label(s)}: lỗi chụp, giữ khung vàng cũ: {e}")
        tdir = a.golden_dir / engine / "thumbs"
        for s in samples:
            if s["id"] not in shots:
                continue
            ent = gold["samples"].setdefault(s["id"], {})
            moved = []
            for m in MARKS:
                img = shots[s["id"]][m]
                h = hash_hex(dhash(img))
                old = ent.get(m)
                if old and old["hash"] == h:
                    continue
                tdir.mkdir(parents=True, exist_ok=True)
                rel = f"thumbs/{s['id']}__{m}.jpg"
                make_thumb(img).save(a.golden_dir / engine / rel, quality=80)
                ent[m] = {"hash": h, "thumb": rel}
                moved.append(f"{m} (mới)" if not old else f"{m} (lệch {hamming(old['hash'], h)} bit)")
            if moved:
                changed_md.append(f"- `{engine}` {label(s)}: " + ", ".join(moved))
        gold.update({"engine": engine, "machine": a.machine, "os": platform.system() + " " + platform.release(),
                     "hash": {"algo": "dhash", "size": HASH_SIZE}})
        save_golden(a.golden_dir, engine, gold)
    if a.list:
        return 0
    print("\n### Cảnh đã đổi khung vàng (dán vào mô tả PR)\n")
    print("\n".join(changed_md) if changed_md else "(không cảnh nào đổi)")
    return 2 if n_err else 0


def cmd_stable(a, capturers, mode: str) -> int:
    """determinism: chụp hai lần cùng thứ tự. seekorder: chụp thứ tự thuận rồi ngược. Phải ra cùng băm (dung sai --tolerance bit, mặc định 0)."""
    man = load_manifest(a.golden_dir)
    only = {x for x in a.only.split(",") if x}
    first_order = list(MARKS)
    second_order = list(MARKS) if mode == "determinism" else list(reversed(MARKS))
    bad, ok_n, errs_n = [], 0, 0
    for engine in a.engines:
        samples = select_samples(man, [engine], only)
        if a.list:
            for s in samples:
                print(f"{engine}\t{label(s)}")
            continue
        r1, e1 = _capture_all(capturers[engine], samples, first_order)
        r2, e2 = _capture_all(capturers[engine], samples, second_order)
        for s, e in e1 + e2:
            errs_n += 1
            print(f"  ! {engine} {label(s)}: lỗi chụp: {e}")
        for s in samples:
            if s["id"] not in r1 or s["id"] not in r2:
                continue
            diffs = [(m, hamming(dhash(r1[s["id"]][m]), dhash(r2[s["id"]][m]))) for m in MARKS]
            diffs = [(m, d) for m, d in diffs if d > a.tolerance]
            if diffs:
                bad.append((engine, s))
                print(f"  KHÔNG TẤT ĐỊNH {engine} {label(s)}: " + ", ".join(f"{m} {d} bit" for m, d in diffs))
            else:
                ok_n += 1
    if a.list:
        return 0
    name = "TẤT ĐỊNH" if mode == "determinism" else "SEEK KHÔNG THỨ TỰ"
    print(f"{name}: {ok_n} mẫu ổn, {len(bad)} mẫu lệch, {errs_n} lỗi chụp.")
    if bad:
        return 1
    return 2 if errs_n else 0


def cmd_manifest(a, capturers) -> int:
    if not a.build:
        man = load_manifest(a.golden_dir)
        for e, d in man["engines"].items():
            print(f"{e}: {d['types_with_sample']}/{d['types']} loại có mẫu, {len(d['samples'])} mẫu, thiếu: {', '.join(d['missing']) or '(không)'}")
        return 0
    man = build_manifest()
    for e, d in man["engines"].items():
        print(f"{e}: {d['types_with_sample']}/{d['types']} loại cảnh có mẫu, {len(d['missing'])} còn thiếu"
              f" ({', '.join(d['missing']) or 'không'}); {len(d['samples'])} mẫu")
    if a.list:
        return 0
    a.golden_dir.mkdir(parents=True, exist_ok=True)
    (a.golden_dir / MANIFEST_NAME).write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Đã ghi {a.golden_dir / MANIFEST_NAME}")
    return 0


# ---------- dòng lệnh ----------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Khung vàng cho từng loại cảnh (#986). Lệnh chạy tay, xem docstring đầu file.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, machine=False, thr=False):
        p.add_argument("--engine", choices=ENGINES, help="chỉ một engine (mặc định cả hai)")
        p.add_argument("--only", default="", help="chỉ các loại cảnh này, cách nhau dấu phẩy")
        p.add_argument("--list", action="store_true", help="chỉ in mẫu sẽ chạy, không chụp")
        p.add_argument("--golden-dir", type=Path, default=GOLDEN, help=argparse.SUPPRESS)
        p.add_argument("--out", type=Path, default=DEFAULT_OUT, help="thư mục ra tờ ảnh (mặc định output/scene_regress, ngoài git)")
        p.add_argument("--capturer", help="module:callable(engine) thay bộ chụp thật (dành cho thử nghiệm)")
        if machine:
            p.add_argument("--machine", default=None, help="nhãn máy chụp (do người chạy tự đặt, ví dụ mint)")
        if thr:
            p.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD,
                           help=f"ngưỡng Hamming trên {HASH_SIZE * HASH_SIZE} bit; mặc định {DEFAULT_THRESHOLD} là giá trị khởi đầu chưa hiệu chỉnh")

    pm = sub.add_parser("manifest", help="sinh hoặc xem bộ mẫu")
    pm.add_argument("--build", action="store_true", help="sinh manifest.json từ showreel hai engine (không chụp)")
    pm.add_argument("--list", action="store_true", help="với --build: chỉ in thống kê, không ghi file")
    pm.add_argument("--golden-dir", type=Path, default=GOLDEN, help=argparse.SUPPRESS)
    pm.set_defaults(engine=None, only="", machine=None, out=DEFAULT_OUT, capturer=None)
    common_check = sub.add_parser("check", help="chụp lại, so khung vàng, báo cảnh lệch")
    common(common_check, machine=True, thr=True)
    pa = sub.add_parser("accept", help="cập nhật khung vàng (đổi hình có chủ ý) và in danh sách cảnh đổi")
    common(pa, machine=True)
    pd = sub.add_parser("determinism", help="chụp hai lần phải ra cùng băm")
    common(pd)
    pd.add_argument("--tolerance", type=int, default=0, help="số bit lệch cho phép (mặc định 0)")
    ps = sub.add_parser("seekorder", help="chụp thứ tự mốc ngược phải ra cùng băm")
    common(ps)
    ps.add_argument("--tolerance", type=int, default=0, help="số bit lệch cho phép (mặc định 0)")
    return ap


def main(argv=None, capturers: dict | None = None) -> int:
    """capturers: {engine: Capturer} để test truyền bộ giả; không truyền thì tạo bản thật (chỉ khi cần chụp)."""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    a = build_parser().parse_args(argv)
    a.engines = [a.engine] if a.engine else list(ENGINES)
    if a.cmd == "accept" and not a.list and not a.machine:
        print("accept cần --machine NHÃN (nhãn máy chụp, ghi vào khung vàng).", file=sys.stderr)
        return 2
    if a.cmd == "manifest":
        return cmd_manifest(a, None)
    caps = capturers if capturers is not None else {}
    if not a.list:
        caps = {e: caps[e] if e in caps else make_capturer(e, a.capturer) for e in a.engines}
    if a.cmd == "check":
        return cmd_check(a, caps)
    if a.cmd == "accept":
        return cmd_accept(a, caps)
    return cmd_stable(a, caps, a.cmd)


if __name__ == "__main__":
    sys.exit(main())
