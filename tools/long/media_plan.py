"""Soát và vá phần hình của plan Long trước render — thay các script vá tay ngoài git (d25_fillbare/dedupe/fix4,
attach_clips, todo, clean_vun; PO 28/11: "nhiều bug trong render").

Nguyên tắc: câu chỉ nhận ẢNH VẼ RIÊNG CHO NÓ (prompt.md ghi `## ai_NN.png — câu N`). Thiếu ảnh thì báo để tạo,
không mượn ảnh "ít dùng nhất" của câu khác (nguồn ảnh lạc nghĩa + ảnh gần giống liền kề lô D25).

    .venv/bin/python tools/long/media_plan.py check L_fs_d25_c27thin          # 0 = sẵn sàng render
    .venv/bin/python tools/long/media_plan.py relink L_fs_d25_p1988 [--write]   # media trỏ sai thư mục -> ai_media/<key>/
    .venv/bin/python tools/long/media_plan.py clean L_fs_d25_c27thin [--write]  # bỏ visual rác (visual_vun)
    .venv/bin/python tools/long/media_plan.py mix   L_fs_d25_c27thin [--write]  # cảnh dữ liệu, Pexels, chữ khoá
    .venv/bin/python tools/long/media_plan.py fill  L_fs_d25_c27thin [--write]  # câu trống -> ảnh riêng của câu
    .venv/bin/python tools/long/media_plan.py todo  L_fs_d25_c27thin            # ghi danh sách ảnh cần tạo
    .venv/bin/python tools/long/media_plan.py clips L_fs_d25_c27thin [--write]  # gắn clip_todo đã có file
    .venv/bin/python tools/long/media_plan.py reshoot L_fs_d25_c27thin [--write] # xử lý ảnh gần giống

    .venv/bin/python tools/long/media_plan.py rebalance L_bw_c1_axathe [--ai-images 60] [--clips 0] [--promote] [--write]
        # nguồn cộng đồng TRƯỚC (PO 02/12), AI chỉ lấp phần thiếu; `--priority ai_first` = thứ tự cũ
    .venv/bin/python tools/long/media_plan.py blocklist add <all|fs|bud|bud_ancient> "<query|pexels:id>" --why "..."

Thứ tự: relink -> clean -> rebalance -> mix -> fill -> todo -> clips -> check (rebalance chỉ khi sổ báo AI cạn;
không chạy thì mọi bước như cũ).

Không `--write` thì chỉ in. Có `--write` thì giữ bản cũ `plan_<id>.json.bak<giờ>`.
Thư mục: id `L_<key>` -> ảnh `research/ai_media/<key>/`, prompt `grokbot/<key>/prompt.md`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:  # chạy CLI từ bất kỳ đâu: cần `library`, `long_script_lint` của repo
    sys.path.insert(0, str(ROOT))
DATA = ROOT / "output/cl_staging/long"
GROK = ROOT / "output/cl_staging/grokbot"
CAMS = ["push_in", "pan_left", "pull_out", "pan_right"]
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")
TRASH_ROOT = Path.home() / ".Trash"
DATA_VISUAL_TYPES = {"elements", "years", "timeline", "wheel", "list"}

from tools.long import rebalance_config as RC  # noqa: E402  (trần/hạn mức cân lại: một chỗ)


def key_of(pid: str) -> str:
    return pid[2:] if pid.startswith("L_") else pid


def media_rel(pid: str) -> str:
    return f"output/cl_staging/long/research/ai_media/{key_of(pid)}/"


def is_heading(line: str) -> bool:
    s = str(line).strip()
    return s.startswith("**") and s.endswith("**") and s.count("**") == 2


def parse_prompts(text: str) -> tuple[dict[int, list[str]], dict[str, str]]:
    """prompt.md -> ({câu: [ai_NN, ...]}, {ai_NN: prompt EN})."""
    by_line: dict[int, list[str]] = {}
    prompts: dict[str, str] = {}
    for sec in re.split(r"\n(?=## ai_)", text):
        m = re.match(r"## (ai_\w+)\.png(?:\s*[—–-]\s*câu\s+(\d+))?", sec)
        if not m:
            continue
        name = m.group(1)
        if m.group(2):
            by_line.setdefault(int(m.group(2)), []).append(name)
        p = re.search(r"- Prompt \(EN\): (.+?)\n", sec + "\n")
        if p:
            prompts[name] = p.group(1).strip()
        else:  # khuôn cũ: đoạn tiếng Anh dài nhất trong mục
            paras = [x.strip() for x in sec.split("\n\n")[1:] if len(x.strip()) > 200]
            if paras:
                prompts[name] = max(paras, key=len).replace("\n", " ")
    return by_line, prompts


def load(pid: str) -> tuple[list, dict]:
    data = json.loads((DATA / f"plan_{pid}.json").read_text(encoding="utf-8"))
    rows = data if isinstance(data, list) else [data]
    row = next((r for r in rows if isinstance(r, dict) and r.get("id") == pid), None)
    if row is None:
        raise SystemExit(f"plan_{pid}.json không có id {pid}")
    return data, row


def save(pid: str, data) -> None:
    p = DATA / f"plan_{pid}.json"
    shutil.copy(p, p.with_name(p.name + ".bak" + datetime.now().strftime("%Y%m%d%H%M%S")))
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def shots(spec: dict) -> list[dict]:
    return [spec] + [c for c in spec.get("cuts") or [] if isinstance(c, dict)]


def junk_lines(row: dict) -> set[int]:
    import long_script_lint as L
    return {int(m.group(1)) for _, msg in L.visual_junk_warnings(row) if (m := re.match(r"câu (\d+)", msg))}


def media_ok(spec) -> bool:
    """Media dùng được: dict, và nếu là ảnh/clip local thì phải có path."""
    if not isinstance(spec, dict) or not spec:
        return False
    if spec.get("kind") == "local":
        return bool(spec.get("path"))
    return any(spec.get(k) for k in ("path", "query", "file", "url", "museum", "scene", "kind"))


def visual_span(line: int, spec: dict) -> range:
    """Câu do một visual chiếm: từ câu neo tới `at` cuối của items/steps (bridge chặn ảnh trong khoảng này)."""
    ats = [int(x["at"]) for f in ("items", "steps", "pins", "rows", "notes", "dirs", "parts", "cards")
           for x in (spec.get(f) or []) if isinstance(x, dict) and str(x.get("at", "")).isdigit()]
    until = spec.get("until")
    if str(until).isdigit():
        ats.append(int(until))
    return range(int(line), max([int(line), *ats]) + 1)


def visual_covered(row: dict) -> set[int]:
    out: set[int] = set()
    for k, v in (row.get("visuals") or {}).items():
        if str(k).isdigit() and isinstance(v, dict) and v.get("type"):
            out.update(visual_span(int(k), v))
    return out


def bare_lines(row: dict, hold: bool = True) -> list[int]:
    """Câu không tiêu đề, không media, không visual dùng được -> render ra nền trơn (runner chặn `câu trần`).
    PR3: `hold=True` coi câu đang giữ ảnh câu trước là có hình (khớp `hf_batch_render.bare_lines`); đường `fill`/`todo`
    không shotlist gọi `hold=False` để giữ nguyên hành vi mỗi câu một ảnh."""
    from library.tools.visual_schema import visual_empty
    junk = junk_lines(row)
    visuals = row.get("visuals") or {}
    media = row.get("media") or {}
    covered = visual_covered(row) - junk
    held = held_lines(row) if hold else set()
    out = []
    for i, line in enumerate(row.get("script") or [], 1):
        if is_heading(line) or media_ok(media.get(str(i))) or i in covered or i in held:
            continue
        spec = visuals.get(str(i))
        if isinstance(spec, dict) and i not in junk and not visual_empty(spec)[0]:
            continue
        out.append(i)
    return out


def _digest(path: Path, cache: dict) -> str:
    if path not in cache:
        cache[path] = hashlib.md5(path.read_bytes()).hexdigest() if path.is_file() else f"missing:{path}"
    return cache[path]


def chapter_of(row: dict) -> dict[int, int]:
    heads, cur, out = [], 0, {}
    for i, line in enumerate(row.get("script") or [], 1):
        if is_heading(line):
            cur = i
        out[i] = cur
    return out


def problems(pid: str, row: dict) -> list[str]:
    """Mọi lỗi phần hình chặn render; rỗng = sẵn sàng."""
    out = []
    for a, b in similar_pairs(row):
        out.append(f"ANH_GAN_GIONG: câu {a} và {b} (ảnh AI dHash ≤10 bit)")
    junk = junk_lines(row)
    if junk:
        out.append(f"visual rác (visual_vun) ở {len(junk)} câu: {sorted(junk)[:12]} -> `media_plan.py clean`")
    bare = bare_lines(row)
    if bare:
        out.append(f"câu trống {len(bare)}: {bare[:12]} -> `media_plan.py fill` (thiếu ảnh thì `todo`)")
    cache: dict = {}
    missing: list[int] = []
    seen: dict[tuple[int, str, str], int] = {}
    chap = chapter_of(row)
    for k, spec in sorted((row.get("media") or {}).items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 0):
        if not isinstance(spec, dict) or not str(k).isdigit():
            continue
        for x in shots(spec):
            path = x.get("path")
            if x.get("kind") != "local" or not path:
                continue
            f = ROOT / path
            if not f.is_file():
                if int(k) not in missing:
                    missing.append(int(k))
                continue
            if f.suffix.lower() == ".mp4":
                continue
            key = (chap.get(int(k), 0), _digest(f, cache), json.dumps(x.get("crop")))
            if key in seen and seen[key] != int(k):
                out.append(f"câu {k}: ảnh trùng hệt câu {seen[key]} cùng chương ({f.name})")
            elif key not in seen:
                seen[key] = int(k)
    if missing:
        out.insert(0, f"thiếu file media ở {len(missing)} câu: {missing[:12]} -> `media_plan.py relink` "
                      f"(file nằm thư mục khác) hoặc `todo` (chưa tạo)")
    try:
        rebal = bool((load_shotlist(pid) or {}).get("rebalance"))
    except (OSError, ValueError):
        rebal = False
    if rebal:   # cân lại (02/12): cấm lách cổng cảnh động bằng mp4 dựng từ ảnh tĩnh
        out.extend(clip_provenance_problems(row))
    return out


FRAME_W, FRAME_H = 96, 54


def _frames(mp4: Path):
    """3 khung xám 96×54 (float) ở 20/50/80 % thời lượng (ffprobe + ffmpeg cục bộ). Không đo được -> None."""
    if FRAMES is not None:
        return FRAMES(mp4)
    import io
    import subprocess
    import numpy as np
    from PIL import Image
    try:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)],
                                   capture_output=True, text=True, timeout=60).stdout.strip() or 0)
        if dur <= 0:
            return None
        out = []
        for frac in (.2, .5, .8):
            png = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{dur * frac:.3f}", "-i", str(mp4), "-frames:v", "1",
                                  "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, timeout=60).stdout
            out.append(np.asarray(Image.open(io.BytesIO(png)).convert("L").resize((FRAME_W, FRAME_H)), dtype=np.float32))
        return out
    except Exception:  # noqa: BLE001  không có ffmpeg / file hỏng
        return None


def _dhash_arr(a) -> int:
    from PIL import Image
    import numpy as np
    im = Image.fromarray(np.clip(a, 0, 255).astype("uint8")).resize((9, 8))
    px = list(im.getdata())
    return sum((px[y * 9 + x] > px[y * 9 + x + 1]) << (y * 8 + x) for y in range(8) for x in range(8))


def rigid_fit(a, b) -> tuple[float, float, float]:
    """Khớp khung b bằng phép phóng/lia CỨNG khung a (mô hình zoompan/Ken Burns từ ảnh tĩnh): tìm thô tỉ lệ 0,8–1,25 ×
    dịch ±8 px rồi tinh chỉnh. -> (sai khác gốc, sai khác còn lại sau khớp, độ tương phản) trên vùng giữa 70 %."""
    import numpy as np
    from PIL import Image
    W, H = a.shape[1], a.shape[0]
    A, cx, cy = Image.fromarray(a.astype(np.float32)), W / 2, H / 2
    m = (slice(int(H * .15), int(H * .85)), slice(int(W * .15), int(W * .85)))
    def err(s, dx, dy):
        T = A.transform((W, H), Image.AFFINE, (1 / s, 0, cx - (cx + dx) / s, 0, 1 / s, cy - (cy + dy) / s), resample=Image.BILINEAR)
        return float(np.abs(b - np.asarray(T))[m].mean())
    best = min((err(s, dx, dy), s, dx, dy) for s in np.geomspace(.8, 1.25, 31) for dx in range(-8, 9, 2) for dy in range(-6, 7, 2))
    _, s0, x0, y0 = best
    best = min([best] + [(err(s0 * ds, x0 + ex, y0 + ey), 0, 0, 0) for ds in np.geomspace(.985, 1.015, 7)
                         for ex in np.arange(-1.5, 1.6, .5) for ey in np.arange(-1.5, 1.6, .5)])
    return float(np.abs(b - a)[m].mean()), best[0], float(b[m].std())


def motion_verdict(frames) -> str | None:
    """'frozen' (3 khung gần như y hệt), 'rigid' (mọi cặp khung là phóng/lia cứng của nhau = mp4 dựng từ ảnh tĩnh) hoặc None."""
    if not frames or len(frames) < 3:
        return None
    hs = [_dhash_arr(f) for f in frames]
    if all((x ^ y).bit_count() <= RC.FROZEN_MAX_BITS for x in hs for y in hs):
        return "frozen"
    fits = [rigid_fit(frames[i], frames[i + 1]) for i in range(len(frames) - 1)]
    if all(base > 0 and rest <= RC.RIGID_MAX_RATIO * base and rest <= RC.RIGID_MAX_REL_STD * max(std, 1.0)
           for base, rest, std in fits):
        return "rigid"
    return None


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clip_provenance_problems(row: dict) -> list[str]:
    """Mỗi mp4 trong ai_media mà plan dùng (plan đã cân lại) phải có `<clip>.src.json` do flow_clips.sh ghi: engine thuộc
    RC.CLIP_ENGINES, `sha256` khớp chính file mp4, khung đầu `ref` có trong cùng thư mục và `ref_sha256` khớp. Và không
    đứng hình / không phải phóng-lia cứng của một ảnh (mô hình zoompan). Thiết kế 02/12 §4 "cấm lách cổng"."""
    out, seen = [], set()
    for k, spec in sorted((row.get("media") or {}).items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 0):
        if not isinstance(spec, dict):
            continue
        for x in shots(spec):
            path = str(x.get("path", ""))
            if x.get("kind") != "local" or not path.lower().endswith(".mp4") or "/ai_media/" not in "/" + path:
                continue
            f = ROOT / path
            if f in seen or not f.is_file():
                continue
            seen.add(f)
            side = f.with_suffix(".src.json")
            try:
                meta = json.loads(side.read_text(encoding="utf-8")) if side.is_file() else None
            except ValueError:
                meta = None
            why = None
            if not isinstance(meta, dict):
                why = f"thiếu {side.name}"
            elif meta.get("engine") not in RC.CLIP_ENGINES:
                why = f"engine {meta.get('engine')!r} không phải nguồn tạo clip thật {sorted(RC.CLIP_ENGINES)}"
            elif meta.get("sha256") != _sha256(f):
                why = f"{side.name}: sha256 không khớp file mp4 (file bị thay sau khi tạo)"
            else:
                ref = f.parent / str(meta.get("ref") or "")
                if not meta.get("ref") or not ref.is_file():
                    why = f"{side.name}: không thấy khung đầu {meta.get('ref')!r}"
                elif meta.get("ref_sha256") != _sha256(ref):
                    why = f"{side.name}: ref_sha256 không khớp {ref.name}"
            if why:
                out.append(f"câu {k}: {f.name} {why} -> clip phải do flow_clips.sh (Gemini/Flow/Grok) tạo; cấm mp4 dựng từ ảnh tĩnh")
            verdict = motion_verdict(_frames(f))
            if verdict == "frozen":
                out.append(f"câu {k}: {f.name} đứng hình (3 khung 20/50/80 % lệch dHash ≤ {RC.FROZEN_MAX_BITS} bit) -> không tính là cảnh động")
            elif verdict == "rigid":
                out.append(f"câu {k}: {f.name} chỉ phóng/lia cứng một ảnh (khớp mô hình zoompan/Ken Burns) -> không tính là cảnh động")
    return out


def cmd_relink(pid: str, write: bool) -> int:
    """Media local trỏ tới file không có mà file cùng tên nằm ở thư mục ảnh chuẩn -> trỏ lại (lỗi plan 162)."""
    data, row = load(pid)
    rel = media_rel(pid)
    moved, lost = 0, []
    for k, spec in (row.get("media") or {}).items():
        if not isinstance(spec, dict):
            continue
        for x in shots(spec):
            path = x.get("path")
            if x.get("kind") != "local" or not path or (ROOT / path).is_file():
                continue
            cand = ROOT / rel / Path(path).name
            if cand.is_file():
                x["path"] = f"{rel}{cand.name}"
                moved += 1
            else:
                lost.append(int(k) if str(k).isdigit() else k)
    print(f"{pid}: trỏ lại {moved} file về {rel}" + (f" | vẫn thiếu ở câu {sorted(lost)[:12]}" if lost else ""))
    if write and moved:
        save(pid, data)
    return 1 if lost else 0


def cmd_clean(pid: str, write: bool) -> int:
    data, row = load(pid)
    junk = sorted(junk_lines(row))
    removed = []
    for s in junk:
        visual = (row.get("visuals") or {}).get(str(s))
        media_spec = (row.get("media") or {}).get(str(s))
        # Cảnh lint coi là vụn (timeline 1 mốc, tiêu đề là câu cụt, đè thẻ chương) bị bỏ dù là loại "dữ liệu":
        # miễn trừ theo loại (#568) làm check kẹt mãi và thổi phồng tỉ lệ cảnh HF (C27: 18–30% là rác).
        # Ảnh Pexels đi kèm vẫn giữ: chỉ xoá visual, không đụng media.
        for field in ("visuals", "scene_decision", "text_effects"):
            (row.get(field) or {}).pop(str(s), None)
        removed.append(s)
    print(f"{pid}: bỏ {len(removed)} visual rác {removed[:20]}")
    if write and removed:
        save(pid, data)
    return 0


def held_lines(row: dict) -> set[int]:
    return set(hold_owner(row))


def hold_owner(row: dict) -> dict[int, int]:
    """{câu đang GIỮ ảnh: câu có media giữ nó} (PR3/PR4): cùng cơ chế `hyperframes_bridge.media_holds`
    (ngắt ở media kế, thẻ chương, visual, `hold: false`, 22 s; 40 s đầu giữ bất kể), timing ước 185 tiếng/phút."""
    import hyperframes_bridge as HB
    from tools.long.shotlist import est_duration
    script = [str(x) for x in row.get("script") or []]
    media = {k: v for k, v in (row.get("media") or {}).items() if str(k).isdigit() and media_ok(v)}
    lines, t = [], 0.0
    for i, text in enumerate(script, 1):
        d = est_duration(text)
        lines.append({"sentence_id": i, "start": t, "end": t + max(0.1, d - 0.5), "words": [], "heading": is_heading(text)})
        t += d
    try:
        HB.apply_visuals(lines, {k: v for k, v in (row.get("visuals") or {}).items() if int(k) not in junk_lines(row)}, media)
        holds = HB.media_holds(lines, {int(k) for k in media}, media_specs=media)
    except Exception:  # noqa: BLE001  visual lỗi -> không tính hold (giữ hành vi cũ, thiên về báo trần)
        return {}
    return {k: i + 1 for i, j in holds.items() for k in range(i + 2, j + 2)}   # holds 0-based -> số câu 1-based


def fill_from_shotlist(pid: str, row: dict, sl: dict) -> tuple[list[str], list[str], bool]:
    """PR3: mỗi beat nguồn ai/flow nhận ảnh `ai_bNNN` ở CÂU ĐẦU beat, giữ qua các câu còn lại (hold của bridge);
    ghi role/beat/transition_in, KHÔNG ghi cine (để assign_layouts_v2 xoay đủ cam). Clip/Pexels/visual có sẵn giữ nguyên.
    Beat nguồn khác mà câu đầu vẫn trần (không hold tới) thì nhận ảnh riêng và đổi source -> ai (ghi lại shotlist).
    -> (filled, missing, plan_changed, shotlist_changed)."""
    from tools.long import prompt_builder as PB
    script = [str(x) for x in row.get("script") or []]
    rel = media_rel(pid)
    media = row.setdefault("media", {})
    beats = [b for b in sl.get("beats", []) if b.get("lines") and b.get("role") != "CHAPTER"
             and 0 < b["lines"][0] <= len(script) and not is_heading(script[b["lines"][0] - 1])]
    filled, missing, changed = [], [], False
    plan_changed = False
    rebal = bool(sl.get("rebalance"))   # cân lại (02/12): beat bị hạ đi FALLBACK, không đổi ngược source -> ai
    R = Realiser(pid, row, sl) if rebal else None

    def protected(i: int) -> bool:
        spec = media.get(str(i))
        return bool(isinstance(spec, dict) and (str(spec.get("path", "")).lower().endswith((".mp4", ".mov", ".webm"))
                    or spec.get("provider") == "pexels" or spec.get("mix_auto") or spec.get("lock"))) or _protected_line(row, i)

    def give(b: dict, at: int | None = None) -> bool:
        first = at or b["lines"][0]
        name = PB.image_name(b)
        if not (ROOT / rel / f"{name}.png").is_file():
            missing.append(f"{first}({name})")
            return False
        # không ghi layout/cine: để assign_layouts_v2 xoay layout + 7 cam theo mục tiêu vai (hyperframes_bridge PR3)
        media[str(first)] = {"kind": "local", "path": f"{rel}{name}.png", "role": b["role"],
                             "beat": b["b"], "transition_in": b.get("transition_in", "cut")}
        filled.append(f"{first}->{name}")
        nonlocal plan_changed
        plan_changed = True
        return True

    from tools.long.shotlist import est_duration, OPENING_SOLO_S
    starts, t = {}, 0.0
    for i, text in enumerate(script, 1):
        starts[i] = t; t += est_duration(text)
    opening = {i for i, t0 in starts.items() if t0 < OPENING_SOLO_S}   # O3: 40 s đầu mỗi câu một hình, không tỉa
    unrealised: list[str] = []
    ai_slack = int((sl.get("rebalance") or {}).get("ai_slack") or 0)
    for b in beats:
        first = b["lines"][0]
        given = False
        if rebal and is_demoted(b):
            cur = media.get(str(first))
            if protected(first) or (isinstance(cur, dict) and cur.get("rebalance")):
                continue   # đã có Pexels/visual/media cân lại: giữ (không tự nâng lại)
            if b.get("community"):   # cộng đồng trước: chỉ nguồn cộng đồng; không có asset hợp -> về AI nếu còn lượt
                got = R.realise(b, only=("pexels", "public"))
                if not got and ai_slack > 0:
                    ai_slack -= 1
                    sl["rebalance"]["ai_slack"] = ai_slack   # lượt AI dư đã tiêu: ghi lại, chạy lại fill không tiêu lần hai
                    R.moved(b, "ai")
                    for k in ("via", "demoted", "community", "reuse_of", "crop", "cam", "pano_of"):
                        b.pop(k, None)
                    b["source"], b["community_miss"] = b["source_plan"], True
                    b["fill_note"] = "cộng đồng không có asset hợp -> AI"
                    changed = True
                    give(b)   # chưa có file -> vào danh sách thiếu (todo)
                    continue
                if not got:
                    b["community_miss"] = True; changed = True
                    got = R.realise(b)
            else:
                got = R.realise(b)
            if got:
                if got != (b["source"], b.get("via")):
                    b["fill_note"] = f"{b['source']}/{b.get('via')} không gắn được -> {got[0]}/{got[1]}"
                    b["source"], b["via"] = got; changed = True
                filled.append(f"{first}->{got[0]}/{got[1]}"); plan_changed = True
            else:   # không nguồn thay nào vừa trần/luật: beat ở lại AI (cần ảnh ngoài lượt), degraded — KHÔNG vượt trần
                unrealised.append(f"{first}(beat {b['b']} {b['source']}/{b.get('via')})")
                R.moved(b, "ai")
                for k in ("via", "demoted", "community", "reuse_of", "crop", "cam", "pano_of"):
                    b.pop(k, None)
                b["source"] = b["source_plan"]
                b["fill_note"] = "không nguồn thay nào vừa trần/luật -> vẫn cần ảnh AI (degraded)"
                sl["rebalance"]["degraded"] = True
                changed = True
                give(b)
            continue
        if (b["source"] in ("ai", "flow") or (first in opening and str(first) not in media)) and not protected(first):
            given = give(b)
            if given and b["source"] not in ("ai", "flow") and not rebal:
                b["source"] = "ai"; changed = True
            if given and rebal and b.get("motion") == "parallax" and R.parallax(b):
                filled.append(f"{first}:parallax")
        if not given:
            continue   # ảnh beat chưa gán được thì giữ nguyên ảnh các câu sau (không tạo câu trần)
        for n in b["lines"][1:]:   # ảnh theo câu cũ bên trong beat: bỏ để ảnh beat giữ qua
            spec = media.get(str(n))
            if (isinstance(spec, dict) and spec.get("kind") == "local" and re.search(r"/ai_\d+\.png$", str(spec.get("path", "")))
                    and not spec.get("lock") and not spec.get("cuts") and not protected(n)):
                del media[str(n)]; plan_changed = True
    beat_of = {n: b for b in beats for n in b["lines"]}
    used = {Path(str(m.get("path", ""))).stem for m in media.values() if isinstance(m, dict)}
    for i in bare_lines(row):   # lượt 2: câu trần còn lại (beat pexels/text/hf không có hình, hoặc hold bị `hold: false` chặn)
        b = beat_of.get(i)
        if not b or protected(i) or str(i) in media:
            continue
        name = PB.image_name(b)
        if rebal and (is_demoted(b) or b["source"] not in ("ai", "flow")) and i not in opening:
            got = R.realise(b, line=i)   # câu trần của beat không phải AI: theo FALLBACK, không đổi source -> ai
            if got:
                filled.append(f"{i}->{got[0]}/{got[1]}"); plan_changed = True
            else:
                unrealised.append(f"{i}(beat {b['b']})")
            continue
        if name not in used and give(b, at=i):
            used.add(name)
            if b["source"] not in ("ai", "flow") and not rebal:
                b["source"] = "ai"; changed = True
        else:   # ảnh beat đã đặt ở câu trước nhưng bị media cũ `hold: false` cùng beat chặn -> cho giữ (cùng beat = cùng cảnh)
            prev = media.get(str(i - 1))
            if isinstance(prev, dict) and (i - 1) in b["lines"] and prev.get("hold") is False:
                prev.pop("hold"); filled.append(f"{i}<-giữ {i - 1}"); plan_changed = True
    bare_now = set(bare_lines(row))
    for n in sorted((int(k) for k in media if str(k).isdigit()), reverse=True):   # lượt 3: ảnh theo câu cũ mà hold đã che -> bỏ
        spec = media.get(str(n))
        if n in opening or not (isinstance(spec, dict) and spec.get("kind") == "local"
                                and re.search(r"/ai_\d+\.png$", str(spec.get("path", ""))) and not spec.get("lock") and not spec.get("cuts")):
            continue
        media.pop(str(n))
        bare_try = set(bare_lines(row))          # một lần tính mỗi lần thử; so tập trước/sau, không cửa sổ cố định
        own = hold_owner(row).get(n, 0)
        spill = media.get(str(own), {}).get("provider") == "pexels" and beat_of.get(own) != beat_of.get(n)
        if bare_try - bare_now or spill:   # PR4: Pexels giữ hết beat của nó nhưng không lan sang beat kế (trần 15%)
            media[str(n)] = spec
        else:
            bare_now = bare_try; plan_changed = True
            filled.append(f"{n}:bỏ {Path(spec['path']).stem}")
    # PR5: thẻ chương lấy nền ESTAB gần nhất trước nó (không chữ trần); visual beat DATA mang transition_in (iris/cut).
    visuals = row.setdefault("visuals", {})
    IMG = (".png", ".jpg", ".jpeg", ".webp")
    def img_at(i, estab_only):
        spec = media.get(str(i))
        return (spec.get("path") if isinstance(spec, dict) and spec.get("kind") == "local" and str(spec.get("path", "")).lower().endswith(IMG)
                and (spec.get("role") == "ESTAB" or not estab_only) else None)
    heads = [i for i, t in enumerate(script, 1) if is_heading(t)]
    bg = {}
    for h in heads:
        nxt = next((x for x in heads if x > h), len(script) + 1)
        prev = [img_at(i, True) for i in range(h - 1, 0, -1)] + [img_at(i, False) for i in range(h - 1, 0, -1)]
        after = [img_at(i, True) for i in range(h + 1, nxt)] + [img_at(i, False) for i in range(h + 1, nxt)]
        pick = next((x for x in prev if x), None) or next((x for x in after if x), None) or img_at(1, False)   # thẻ mở đầu: ESTAB/ảnh đầu SAU nó, hoặc câu 1
        if pick:
            bg[str(h)] = pick
    if bg and row.get("chapter_bg") != bg:
        row["chapter_bg"] = bg; plan_changed = True
    for b in beats:
        if b["role"] != "DATA" or not b.get("transition_in"):
            continue
        for n in b["lines"]:   # visual DATA ở bất kỳ câu nào trong beat
            k = str(n)
            if isinstance(visuals.get(k), dict) and visuals[k].get("transition_in") != b["transition_in"]:
                visuals[k]["transition_in"] = b["transition_in"]; plan_changed = True
    for spec in media.values():   # cine máy (CAMS của fill cũ) trên ảnh ai_NN còn lại: bỏ để bridge xoay đủ cam
        if (isinstance(spec, dict) and spec.get("kind") == "local" and re.search(r"/ai_\d+\.png$", str(spec.get("path", "")))
                and isinstance(spec.get("cine"), dict) and set(spec["cine"]) == {"cam"} and spec["cine"]["cam"] in CAMS):
            spec.pop("cine"); plan_changed = True
    if rebal:
        for note in R.notes:
            print(f"  ! {note}")
        if unrealised:
            print(f"  !! {len(unrealised)} beat hạ chưa gắn được nguồn thay: {unrealised[:12]}")
            missing.extend(f"{u} chưa có nguồn" for u in unrealised if u not in missing)   # cmd_fill trả 1
        # Nguồn thay hỏng lúc gắn (công cộng không có catalog/mạng...) thì lùi về reuse: có thể vượt trần -> báo + degraded
        secs: dict[str, float] = {}
        for b in sl.get("beats", []):
            secs[b["source"]] = secs.get(b["source"], 0.0) + float(b.get("hold_s") or 0)
        total = sum(secs.values()) or 1.0
        over = {k: round(v / total, 4) for k, v in secs.items() if k in R.caps and v / total > R.caps[k] + .005}   # .5 điểm: làm tròn hold
        rb = sl["rebalance"]
        if over != rb.get("over_cap_after_fill", {}):
            rb["over_cap_after_fill"] = over
            rb["degraded"] = bool(rb.get("degraded") or over)
            changed = True
        for k, v in over.items():
            print(f"  !! sau khi gắn: {k} {v:.0%} > trần {R.caps[k]:.0%} (nguồn thay hỏng lùi về reuse) -> degraded")
    return filled, missing, plan_changed, changed


# ---------------- cân lại nguồn khi AI cạn (thiết kế 02/12): hiện thực hoá beat bị hạ ----------------
# Các hàm có I/O nặng hoặc mạng đều thay được (test, chạy ngoại tuyến): None = dùng mặc định.
PUBLIC_RESOLVER = None   # callable(beat, text, profile, via, used_refs) -> media spec | None
DEPTH_READY = None       # callable(Path) -> bool: tách lớp chiều sâu thành công (Apple Vision; lùi im lặng)
PANO_MAKER = None        # callable(left: Path, right: Path, out: Path) -> bool
FRAMES = None            # callable(Path mp4) -> [3 khung xám numpy 96×54] | None (20/50/80 %)
ONLINE = False           # `fill --online` / `clips --online`: tìm ảnh/video công cộng qua mạng
PUBLIC_CATALOG = "public_catalog.json"   # DATA/<file>: ảnh/video công cộng đã duyệt tay (không mạng)


def is_demoted(b: dict) -> bool:
    return bool(b.get("source_plan")) and b.get("source") != b.get("source_plan")


def have_names(pid: str) -> set[str]:
    d = ROOT / media_rel(pid)
    return {f.stem for f in d.iterdir() if f.is_file() and f.suffix.lower() in (*IMG_EXT, ".mp4")} if d.is_dir() else set()


def clip_lines(row: dict) -> dict[str, str]:
    out = {}
    for ref, clip in (row.get("clip_todo") or {}).items():
        i = _line_of(row, ref)
        if i is not None:
            out[str(i)] = str(clip)
    return out


def _profile(row: dict, sl: dict) -> str:
    from tools.long import shotlist as S
    return (sl.get("rebalance") or {}).get("profile") or S.rebalance_profile(row.get("series") or "fs", (sl.get("bible") or {}).get("world_en", ""))


def _realised(row: dict, b: dict) -> bool:
    first = str(b["lines"][0])
    spec, vis = (row.get("media") or {}).get(first), (row.get("visuals") or {}).get(first)
    if b.get("source") == "hf":
        return isinstance(vis, dict) and bool(vis.get("type"))
    if b.get("source") == "pexels":
        return isinstance(spec, dict) and spec.get("provider") == "pexels"
    if b.get("via") == "hold":
        return True
    return isinstance(spec, dict) and str(spec.get("rebalance", "")).startswith(str(b.get("source")))


def _dhash_file(path: Path, cache: dict) -> int | None:
    if path not in cache:
        try:
            cache[path] = _dhash(path)
        except Exception:  # noqa: BLE001  ảnh đọc không được: không chặn ở đây (check báo thiếu file)
            cache[path] = None
    return cache[path]


def dhash_clear(row: dict, line: int, path: Path, cache: dict) -> bool:
    """Ảnh sắp gắn ở `line` không gần giống (dHash ≤ 10 bit) ảnh local nào trong ±3 câu (cổng ANH_GAN_GIONG)."""
    h = _dhash_file(path, cache)
    if h is None:
        return True
    media = row.get("media") or {}
    for n in range(line - RC.DHASH_NEAR_LINES, line + RC.DHASH_NEAR_LINES + 1):
        spec = media.get(str(n))
        if n == line or not isinstance(spec, dict) or spec.get("kind") != "local" or spec.get("provider"):
            continue
        other = ROOT / str(spec.get("path", ""))
        if other.suffix.lower() not in IMG_EXT or not other.is_file():
            continue
        if other.resolve() == path.resolve():
            return False   # cùng một file trong ±3 câu
        h2 = _dhash_file(other, cache)
        if h2 is not None and (h ^ h2).bit_count() <= RC.DHASH_NEAR_BITS:
            return False
    return True


def plan_uses(row: dict) -> dict[str, list[tuple[int, object]]]:
    """{ai_bNNN: [(câu, crop)]} theo media thật của plan (lần gốc crop None)."""
    out: dict[str, list] = {}
    for k, spec in (row.get("media") or {}).items():
        if not str(k).isdigit() or not isinstance(spec, dict):
            continue
        for x in shots(spec):
            m = re.search(r"(ai_b\d+)\.png$", str(x.get("path", "")))
            if x.get("kind") == "local" and m:
                out.setdefault(m.group(1), []).append((int(k), x.get("crop")))
            for name in x.get("pano_of") or []:
                out.setdefault(str(name), []).append((int(k), "pano"))
    return out


def _depth_ready(path: Path) -> bool:
    if DEPTH_READY is not None:
        return bool(DEPTH_READY(path))
    try:
        import hf_depth
        return hf_depth.split_depth(path) is not None
    except Exception:  # noqa: BLE001  không tách được lớp (Linux, Vision lỗi) -> không tính parallax
        return False


def _make_pano(left: Path, right: Path, out: Path) -> bool:
    if PANO_MAKER is not None:
        return bool(PANO_MAKER(left, right, out))
    try:
        from tools.long import pano_stitch
        pano_stitch.stitch_panorama(left, right, out)
        return out.is_file()
    except Exception as e:  # noqa: BLE001
        print(f"  ! pano {out.name}: {e}")
        return False


def _catalog(profile: str, role: str, kind: str, used: set) -> dict | None:
    p = DATA / PUBLIC_CATALOG
    if not p.is_file():
        return None
    try:
        items = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return None
    for it in items if isinstance(items, list) else []:
        ref = it.get("ref") or it.get("file")
        if (not ref or ref in used or (it.get("profiles") and profile not in it["profiles"])
                or (it.get("roles") and role not in it["roles"]) or ((it.get("kind") == "pdvideo") != (kind == "pdvideo"))):
            continue
        return {k: v for k, v in it.items() if k not in ("profiles", "roles", "note")}
    return None


def _public_online(beat: dict, profile: str, via: str, used: set) -> dict | None:
    from tools.long import media_blocklist as MB
    role, hold = beat.get("role"), float(beat.get("hold_s") or 0)
    channel = "bud" if profile.startswith("bud") else "fs"
    try:
        if via == "pdvideo":
            import hf_pdvideo
            for q in RC.PDVIDEO_QUERIES.get(profile, ()):
                for r in hf_pdvideo.search(q, "commons", 20):
                    if MB.caption_blocked(f"{r.get('title', '')} {r.get('desc', '')}", channel, profile):
                        continue
                    if (r.get("ok") and not r.get("risk") and r["ref"] not in used and float(r.get("dur") or 0) >= hold
                            and int(r.get("w") or 0) >= RC.CLIP_MIN_W and int(r.get("h") or 0) >= RC.CLIP_MIN_H):
                        return {"kind": "pdvideo", "ref": r["ref"], "start": 0, "dur": round(min(RC.PDVIDEO_MAX_S, hold + 1), 1), "fit": "cover"}
            return None
        import hf_museum
        for q in (RC.PUBLIC_QUERIES.get(profile) or {}).get(role, ()):
            for r in hf_museum.search(q, 6):
                if r.get("ref") and r["ref"] not in used and not MB.caption_blocked(r.get("title", ""), channel, profile):
                    return {"kind": "museum", "ref": r["ref"]}
    except Exception as e:  # noqa: BLE001  mạng lỗi -> nguồn kế
        print(f"  ! tìm ảnh công cộng lỗi ({e}) -> nguồn kế")
    return None


def resolve_public(beat: dict, text: str, profile: str, via: str, used: set) -> dict | None:
    """Ảnh/video công cộng cho beat; id trong thư viện chặn (library/media_blocklist.json) coi như đã dùng."""
    from tools.long import media_blocklist as MB
    channel = "bud" if profile.startswith("bud") else "fs"
    avoid = set(used) | MB.ids(channel, profile)
    if PUBLIC_RESOLVER is not None:
        spec = PUBLIC_RESOLVER(beat, text, profile, via, avoid)
    else:
        spec = _catalog(profile, beat.get("role", ""), via, avoid) or (_public_online(beat, profile, via, avoid) if ONLINE else None)
    if spec and (str(spec.get("ref") or spec.get("file")) in avoid
                 or MB.caption_blocked(" ".join(str(spec.get(k) or "") for k in ("title", "label", "file", "note")), channel, profile)):
        return None
    return spec


def _hf_scene(text: str, profile: str) -> str:
    low = text.lower()
    return next((scene for scene, pat in RC.HF_SCENES if re.search(pat, low)), RC.HF_SCENE_DEFAULT.get(profile, "road"))


def _line_starts(script: list[str]) -> dict[int, float]:
    from tools.long.shotlist import est_duration
    out, t = {}, 0.0
    for i, text in enumerate(script, 1):
        out[i] = t; t += est_duration(text)
    return out


class Realiser:
    """Gắn media/visual thật cho beat bị hạ theo `source/via` của shotlist; không được thì đi tiếp FALLBACK của vai,
    chốt cuối reuse ảnh ESTAB gần nhất. Mọi lần gắn đều qua: file tồn tại, ≤ REUSE_MAX_USES lần/ảnh, cách ≥ 8 câu,
    crop khác, dHash ±3 câu, 0–40 s cấm reuse/HF, nhịp 120 s (beat dài phải có máy quay)."""

    def __init__(self, pid: str, row: dict, sl: dict):
        from tools.long import shotlist as S
        self.S, self.pid, self.row, self.sl = S, pid, row, sl
        self.rel = media_rel(pid)
        self.script = [str(x) for x in row.get("script") or []]
        self.profile = _profile(row, sl)
        self.channel = "bud" if self.profile.startswith("bud") else "fs"
        self.beats = [b for b in sl.get("beats", []) if b.get("lines")]
        self.have = have_names(pid)
        self.starts = _line_starts(self.script)
        self.total = sum(float(b.get("hold_s") or 0) for b in self.beats) or 1.0
        self.caps = (sl.get("rebalance") or {}).get("caps") or S.REBALANCE_CAPS.get(self.profile, S.REBALANCE_CAPS["fs"])
        self.cache: dict = {}
        self.public_used = {str(v.get("ref") or v.get("file")) for v in (row.get("media") or {}).values()
                            if isinstance(v, dict) and v.get("kind") in ("museum", "commons", "pdvideo")}
        self.secs: dict[str, float] = {}   # giây theo loại nguồn của shotlist: mọi lần đổi nguồn lúc gắn vẫn trong trần
        for b in self.beats:
            c = self.S._cat(b["source"])
            self.secs[c] = self.secs.get(c, 0.0) + float(b.get("hold_s") or 0)
        self.notes: list[str] = []

    def fits(self, b: dict, src: str) -> bool:
        cur = self.S._cat(b.get("source", ""))
        cap = self.caps.get(src)
        return src == cur or cap is None or self.secs.get(src, 0.0) + float(b.get("hold_s") or 0) <= cap * self.total + 1e-6

    def moved(self, b: dict, src: str) -> None:
        cur, hold = self.S._cat(b.get("source", "")), float(b.get("hold_s") or 0)
        if src != cur:
            self.secs[cur] = self.secs.get(cur, 0.0) - hold
            self.secs[src] = self.secs.get(src, 0.0) + hold

    def _ctx(self):
        """Lượt dùng ảnh = ảnh gốc của MỌI beat AI đã có file (kể cả beat phía sau chưa gắn) + mọi lần dùng thật trong plan."""
        ctx = self.S._Ctx(self.beats, self.have, self.profile, self.caps, self.script)
        for name, uses in plan_uses(self.row).items():
            have = ctx.uses.setdefault(name, [])
            for u in uses:
                if u not in have and not (u[1] is None and any(ln == u[0] for ln, _ in have)):
                    have.append(u)
        return ctx

    def _base(self, b: dict, src: str, via: str) -> dict:
        return {"role": b["role"], "beat": b["b"], "transition_in": b.get("transition_in", "cut"), "rebalance": f"{src}/{via}"}

    def _moving(self, line: int, b: dict) -> bool:
        return self.starts.get(line, 1e9) < RC.PACE_WINDOW_S and float(b.get("hold_s") or 0) > RC.PACE_STATIC_MAX_S

    def _reuse(self, b: dict, line: int, via: str, preset: dict | None) -> dict | None:
        if self.starts.get(line, 0) < RC.OPENING_S:
            return None
        ctx = self._ctx()
        tries = []
        if preset and preset.get("reuse_of"):
            tries.append(preset)
        r = self.S.pick_reuse(ctx, {**b, "lines": [line, *b["lines"][1:]]}, via)
        if r:
            tries.append(r)
        for t in tries:
            path = ROOT / self.rel / f"{t['reuse_of']}.png"
            if not path.is_file() or not ctx.reuse_ok(t["reuse_of"], line, t["crop"]) or not dhash_clear(self.row, line, path, self.cache):
                continue
            return {"kind": "local", "path": f"{self.rel}{t['reuse_of']}.png", "crop": list(t["crop"]), "layout": "full",
                    "cine": {"cam": t.get("cam") or RC.REUSE_CAMS[int(b["b"]) % len(RC.REUSE_CAMS)]}}
        return None

    def _pano(self, b: dict, line: int, pair: list[str] | None) -> dict | None:
        if not pair or len(pair) < 2:
            return None
        left, right = (ROOT / self.rel / f"{n}.png" for n in pair[:2])
        if not (left.is_file() and right.is_file()):
            return None
        out = ROOT / self.rel / f"pano_b{int(b['b']):03d}.jpg"
        if not out.is_file() and not _make_pano(left, right, out):
            return None
        try:
            from PIL import Image
            with Image.open(out) as im:
                if im.width < RC.PANO_MIN_RATIO * im.height:
                    return None
        except Exception:  # noqa: BLE001
            return None
        if not dhash_clear(self.row, line, out, self.cache):
            return None
        lines = [n for n in b["lines"] if n >= line] or [line]
        xs = [round(k / (len(lines) - 1), 3) for k in range(len(lines))] if len(lines) > 1 else [0.0]
        return {"kind": "local", "path": f"{self.rel}{out.name}", "layout": "full", "pano_of": list(pair[:2]),
                "pan": {"dir": "ltr", "stops": [{"line": n, "x": x} for n, x in zip(lines, xs)], "ease": "inOut"}}

    def _pexels(self, b: dict, line: int, via: str) -> dict | None:
        from tools.long_media_mix import beat_query
        if self.profile == "bud_ancient" and b["role"] in ("CHAR", "INSERT"):
            return None
        q = beat_query(" ".join(self.script[n - 1] for n in b["lines"] if 0 < n <= len(self.script)), b,
                       self.sl.get("bible") or {}, self.channel)
        if not q:
            return None
        kind = "video" if via == "video" else "image"
        spec = {"kind": kind, "provider": "pexels", "query": q, "mix_auto": True, "layout": "full", "hold": True}
        if kind == "image" and self._moving(line, b):
            spec["cine"] = {"cam": RC.REUSE_CAMS[int(b["b"]) % len(RC.REUSE_CAMS)]}
        return spec

    def _public(self, b: dict, line: int, via: str) -> dict | None:
        text = " ".join(self.script[n - 1] for n in b["lines"] if 0 < n <= len(self.script))
        spec = resolve_public(b, text, self.profile, via, self.public_used)
        if not spec:
            return None
        if via == "pdvideo" and spec.get("kind") != "pdvideo":
            return None
        self.public_used.add(str(spec.get("ref") or spec.get("file")))
        spec = {**spec, "layout": "full"}
        if spec.get("kind") != "pdvideo":
            spec["cine"] = {"cam": RC.REUSE_CAMS[int(b["b"]) % len(RC.REUSE_CAMS)]}
        return spec

    def _hf(self, b: dict, line: int) -> bool:
        visuals = self.row.setdefault("visuals", {})
        if self.starts.get(line, 0) < RC.OPENING_S or self._moving(line, b):
            return False
        text = " ".join(self.script[n - 1] for n in b["lines"] if 0 < n <= len(self.script))
        if not (b.get("fact_terms") or self.S._DATA.search(text)):
            return False
        last = max(b["lines"])
        span = range(line, last + 1)
        taken = visual_covered(self.row)
        if any(abs(k - t) <= 2 for k in span for t in taken):
            return False
        spec = {"type": "illus", "scene": _hf_scene(" ".join([text, *(b.get("fact_terms") or [])]), self.profile)}
        if last > line:
            spec["until"] = last
        visuals[str(line)] = spec
        for n in span:
            (self.row.get("media") or {}).pop(str(n), None)
        return True

    def options(self, b: dict, start_after: tuple | None = None) -> list[tuple[str, str]]:
        chain = list(self.S.FALLBACK.get(b["role"], [])) + list(RC.FINAL_CHAIN)
        cur = (b.get("source"), b.get("via"))
        if cur in chain:
            chain = chain[chain.index(cur):]
        elif cur[0] in ("reuse", "public", "hf", "pexels"):
            chain = [cur] + chain
        if start_after in chain:
            chain = chain[chain.index(start_after) + 1:]
        return list(dict.fromkeys(chain))

    def realise(self, b: dict, line: int | None = None, start_after: tuple | None = None,
                only: tuple | None = None) -> tuple[str, str] | None:
        """Gắn beat ở câu `line` (mặc định câu đầu). `only`: chỉ thử các nguồn này (cộng đồng trước). -> (source, via) | None."""
        line = line or b["lines"][0]
        media = self.row.setdefault("media", {})
        opts = self.options(b, start_after)
        if only is not None:
            opts = [(b.get("source"), b.get("via"))] + [o for o in RC.COMMUNITY_FIRST.get(b["role"], []) if o[0] in only]
            opts = [o for o in dict.fromkeys(opts) if o[0] in only]
            if self.starts.get(line, 0) < RC.OPENING_S:   # 0–40 s: chỉ nguồn cộng đồng có chuyển động thật
                opts = [o for o in opts if o in RC.COMMUNITY_OPENING]
        for src, via in opts:
            if not self.fits(b, src):   # đổi nguồn lúc gắn cũng không được vượt trần loại
                continue
            preset = b if (src, via) == (b.get("source"), b.get("via")) else None
            spec = None
            if src == "reuse" and via == "hold":
                if line == b["lines"][0] and line not in set(bare_lines(self.row)):
                    self.moved(b, src)
                    return src, via
                continue
            if src == "reuse" and via == "pano":
                spec = self._pano(b, line, (preset or {}).get("pano_of") or self._pano_pair(b, line))
            elif src == "reuse":
                spec = self._reuse(b, line, via, preset)
            elif src == "pexels":
                spec = self._pexels(b, line, via)
            elif src == "public":
                spec = self._public(b, line, via)
            elif src == "hf":
                if self._hf(b, line):
                    self.moved(b, src)
                    return src, via
                continue
            if spec:
                media[str(line)] = {**spec, **self._base(b, src, via)}
                self.moved(b, src)
                return src, via
        return None

    def _pano_pair(self, b: dict, line: int) -> list[str] | None:
        ctx = self._ctx()
        return self.S._pick_pano(ctx, b)

    def parallax(self, b: dict) -> bool:
        """Beat `motion: parallax`: ảnh riêng của beat ở câu đầu + tách lớp được -> layout depth + dolly_parallax."""
        spec = (self.row.get("media") or {}).get(str(b["lines"][0]))
        name = self.S.beat_image(b)
        if not (isinstance(spec, dict) and spec.get("kind") == "local" and Path(str(spec.get("path", ""))).stem == name):
            return False
        path = ROOT / str(spec["path"])
        if not path.is_file() or not _depth_ready(path):
            self.notes.append(f"beat {b['b']}: không tách lớp được {name} -> không tính parallax")
            return False
        if spec.get("layout") == "depth":
            return False
        spec.update(layout="depth", cine={"cam": "dolly_parallax", "depth": True}, rebalance="motion/parallax")
        return True


def keep_realised(row: dict, sl: dict) -> dict[int, dict]:
    """Beat đã hạ mà đã có media/visual tương ứng trong plan -> rebalance giữ nguyên (không tự nâng lại)."""
    return {b["b"]: {} for b in sl.get("beats", []) if b.get("lines") and is_demoted(b) and _realised(row, b)}


def cmd_rebalance(pid: str, write: bool, ai_images: int | None = None, clips: int | None = None, promote: bool = False,
                  priority: str | None = None) -> int:
    """Đọc sổ hạn mức + ảnh đã có, gọi `shotlist.rebalance`, in báo cáo trước/sau; `--write` ghi shotlist v2."""
    from tools.long import shotlist as S, source_capacity as SC
    _, row = load(pid)
    sl = load_shotlist(pid)
    if not sl:
        print(f"{pid}: chưa có shotlist -> `media_plan.py shotlist {pid} --write` trước")
        return 1
    cap = SC.capacity(SC.channel_of(key_of(pid)))
    if ai_images is not None:
        cap["images"] = ai_images
    if clips is not None:
        cap["clips"] = clips
    profile = S.rebalance_profile(row.get("series") or "fs", (sl.get("bible") or {}).get("world_en", ""))
    out = S.rebalance(sl, have=have_names(pid), capacity=cap, profile=profile, script=[str(x) for x in row.get("script") or []],
                      clips=clip_lines(row), keep=keep_realised(row, sl), promote=promote, priority=priority)
    if out == sl:
        print(f"{pid}: không thiếu ảnh/clip hoặc đủ lượt (ảnh {cap['images']}, clip {cap['clips']}) -> không cần cân lại, shotlist giữ nguyên")
        return 0
    for x in S.report(out):
        print(x)
    errs = S.validate(out)
    for e in errs:
        print(f"  !! schema: {e}")
    if write and not errs:
        print(f"-> {S.write(out, DATA)}")
    return 1 if errs else 0


def cmd_fill(pid: str, write: bool) -> int:
    data, row = load(pid)
    sl = load_shotlist(pid)
    if sl:
        from tools.long import shotlist as S
        filled, missing, plan_changed, sl_changed = fill_from_shotlist(pid, row, sl)
        left = bare_lines(row)
        print(f"{pid}: gắn ảnh theo beat {len(filled)} {filled[:12]}; câu trần còn {len(left)} {left[:12]}")
        if missing:
            print(f"  !! còn {len(missing)} beat thiếu ảnh: {missing[:12]} -> `media_plan.py todo {pid}` rồi tạo ảnh")
        if write and plan_changed:   # mọi thay đổi (gắn, tỉa ảnh cũ, gỡ cine, gỡ hold) đều ghi
            save(pid, data)
        if write and sl_changed:
            S.write(sl, DATA)
        return 1 if missing or left else 0
    pm = GROK / key_of(pid) / "prompt.md"
    by_line, _ = parse_prompts(pm.read_text(encoding="utf-8")) if pm.exists() else ({}, {})
    rel = media_rel(pid)
    used = {Path(x.get("path", "")).stem for s in (row.get("media") or {}).values() if isinstance(s, dict)
            for x in shots(s)}
    media = row.setdefault("media", {})
    filled, missing = [], []
    for i in bare_lines(row, hold=False):
        if _protected_line(row, i):
            continue
        own = [n for n in by_line.get(i, []) if n not in used and (ROOT / rel / f"{n}.png").is_file()]
        if not own:
            missing.append(f"{i}({','.join(by_line.get(i, [])) or 'không có prompt'})")
            continue
        media[str(i)] = {"kind": "local", "path": f"{rel}{own[0]}.png", "layout": "full",
                         "cine": {"cam": CAMS[i % len(CAMS)]}}
        used.add(own[0])
        filled.append(f"{i}->{own[0]}")
    print(f"{pid}: gắn ảnh riêng {len(filled)} câu {filled[:12]}")
    if missing:
        print(f"  !! còn {len(missing)} câu thiếu ảnh riêng: {missing[:12]} -> `media_plan.py todo {pid}` rồi tạo ảnh")
    if write and filled:
        save(pid, data)
    return 1 if missing else 0


def _protected_line(row, i):
    spec = (row.get("media") or {}).get(str(i))
    visual = (row.get("visuals") or {}).get(str(i))
    return bool(isinstance(spec, dict) and (spec.get("provider") == "pexels" or spec.get("mix_auto")) or
                isinstance(visual, dict) and visual.get("type") or i in visual_covered(row))


# Quan hệ địa chi với Mùi (bảng chuẩn): tam hợp Hợi–Mão–Mùi, lục hợp Ngọ–Mùi, xung Sửu–Mùi, hại Tý–Mùi.
MUI_REL = {"Hợi": "tamhop", "Mão": "tamhop", "Ngọ": "luchop", "Sửu": "xung", "Tý": "hai"}


REGEN = False   # `--regen`: sinh lại clips.md dù đã có (PR4)
STOCK_MAX_SHARE = .15   # trần Pexels theo giây (`_mix_shares`) khi có shotlist
KEYWORD_SHARE = .09     # trần chữ khoá (tỉ lệ câu) của mix


def _cap_stock_share(row: dict, cap: float) -> list[int]:
    """Pexels máy vượt trần -> hoàn ảnh gốc (`replaced_media`) hoặc bỏ, từ câu muộn nhất, tới khi ≤ cap. Trả về câu đã hoàn."""
    undone = []
    while _mix_shares(row)["Pexels"] > cap:
        cands = sorted((int(k) for k, v in (row.get("media") or {}).items()
                        if str(k).isdigit() and isinstance(v, dict) and v.get("mix_auto") and v.get("provider") == "pexels"),
                       key=lambda n: (("role" not in row["media"][str(n)]), -n))   # mới (có role) trước, muộn trước
        if not cands:
            break
        n = cands[0]; spec = row["media"][str(n)]
        if spec.get("replaced_media"):
            row["media"][str(n)] = spec["replaced_media"]
        else:
            del row["media"][str(n)]
        undone.append(n)
    return undone
STOCK_ROLES = {"PLACE", "SYMBOL", "BREATH"}   # Pexels chỉ ở các vai này khi có shotlist (PR4)


def visual_sig(spec: dict) -> str:
    """Chữ ký nội dung visual: bỏ mốc `at`/`until`/`word` ở mọi tầng -> hai cảnh cùng dữ liệu có cùng chữ ký (wheel 9 ≡ 23)."""
    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k, v in sorted(x.items()) if k not in ("at", "until", "word")}
        if isinstance(x, list):
            return [strip(v) for v in x]
        return x
    return json.dumps(strip(spec), ensure_ascii=False, sort_keys=True)


def _factpack(pid):
    key = key_of(pid).removeprefix("fs_d25_")
    path = DATA / "research/d25" / key / "factpack.md"
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _mix_data_visuals(row, fact, beats=None):
    """Only attach data cards when every displayed value occurs literally in factpack.
    PR4 (có shotlist): chỉ neo ở câu thuộc beat DATA; không hai visual cùng nội dung (`visual_sig`); timeline/list < 3 mục bỏ."""
    import re
    script = row.get("script") or []
    visuals = row.setdefault("visuals", {})
    media = row.setdefault("media", {})
    data_lines = {n for b in (beats or []) if b.get("role") == "DATA" for n in b["lines"]} if beats is not None else None
    def in_opening(i):
        spoken = " ".join(str(x).replace("**", "") for x in script[:i-1])
        return len(re.findall(r"\b[\wÀ-ỹ]+\b", spoken)) / 185 * 60 < 40
    def install_visual(line, spec, clear_lines):
        # A visual occupies the whole interval from its anchor through its last
        # item/step, including ordinary lines between the listed `at` values.
        covered = visual_span(int(line), spec)
        if any(in_opening(k) or is_heading(script[k - 1]) for k in covered):
            return False
        if data_lines is not None:
            if int(line) not in data_lines:
                return False
            if spec.get("type") in ("timeline", "list") and len(spec.get("items") or []) < 3:
                return False
            if visual_sig(spec) in {visual_sig(v) for v in visuals.values() if isinstance(v, dict)}:
                return False
        if any(str((media.get(str(k)) or {}).get("path", "")).lower().endswith(".mp4") for k in covered):
            return False
        taken = visual_covered(row)
        if any(abs(k - t) <= 2 for k in covered for t in taken):   # >= 2 câu thường giữa hai cảnh
            return False
        candidate_visuals = {**visuals, str(line): spec}
        candidate_media = {k: v for k, v in media.items() if int(k) not in covered}
        # Validate exactly as the render bridge will, before mutating this plan.
        try:
            import copy
            from hyperframes_bridge import apply_visuals
            lines = [{"figure": {"type": "none"}} for _ in script]
            apply_visuals(lines, copy.deepcopy(candidate_visuals), candidate_media)
        except Exception:
            return False
        previous_visuals, previous_media = dict(visuals), dict(media)
        visuals.clear(); visuals.update(candidate_visuals)
        media.clear(); media.update(candidate_media)
        if _mix_shares(row)["cảnh HF"] > .15:
            visuals.clear(); visuals.update(previous_visuals)
            media.clear(); media.update(previous_media)
            return False
        return True
    count = 0
    # Ranh Tết: require explicit factpack date and year in a script line.
    dates = {y: d for y, d in re.findall(r"-\s*(\d{4}):\s*Tết\s*(\d{4}-\d{2}-\d{2})", fact)}
    # Compact single-year factpacks record the birth and target Tết in prose.
    birth_tet = re.search(r"\|\s*Tết năm sinh dương\s*\|\s*(\d{4}-\d{2}-\d{2})", fact)
    if birth_tet:
        dates[birth_tet.group(1)[:4]] = birth_tet.group(1)
    target_tet = re.search(r"Năm xét:.*?Tết\s*(\d{2})/(\d{2})/(\d{4})", fact)
    if target_tet:
        dates[target_tet.group(3)] = f"{target_tet.group(3)}-{target_tet.group(2)}-{target_tet.group(1)}"
    matches = []
    matched_years = set()
    for i, line in enumerate(script, 1):
        y = re.search(r"\b(19\d{2}|20\d{2})\b", line)
        year = y.group(1) if y else None
        if not year and re.search(r"tết|ngày bắt đầu cụ thể|mốc ngày", line, re.I):
            for prior in reversed(script[max(0, i-4):i-1]):
                y = re.search(r"\b(19\d{2}|20\d{2})\b", prior)
                if y and y.group(1) in dates:
                    year = y.group(1); break
        if year and year in dates and year not in matched_years and re.search(r"tết|ngày bắt đầu cụ thể|mốc ngày", line, re.I):
            matches.append((i, year, dates[year]))
            matched_years.add(year)
    if len(matches) >= 3 and all(str(i) not in visuals for i, *_ in matches):
        visual = {"type":"timeline", "title":"Ranh Tết", "items":[
            {"yr": y, "label": "Tết " + date[8:10] + "/" + date[5:7], "at": i}
            for i,y,date in matches]}
        if install_visual(matches[0][0], visual, [i for i, *_ in matches]): count += 1
    # Explicit zodiac relationship sentence, tied to factpack rows / named branch.
    branches = "Tý Sửu Dần Mão Thìn Tỵ Ngọ Mùi Thân Dậu Tuất Hợi".split()
    for i, line in enumerate(script, 1):
        if in_opening(i) or is_heading(line) or str(i) in visuals or re.search(r"\.mp4$", str((media.get(str(i)) or {}).get("path", "")), re.I):
            continue
        if not re.search(r"tam tai|tam hợp|lục hợp|xung với mùi|hợp với mùi", line, re.I):
            continue
        chi = next((c for c in branches if c != "Mùi" and re.search(rf"\b{c}\b", line, re.I) and re.search(rf"{c}[^\n|]*", fact, re.I)), None)
        if not chi and re.search(r"tam tai", line, re.I):
            group = re.search(r"Tam Tai của nhóm tuổi\s+([^:|.]+)", fact, re.I)
            if group:
                chi = next((c for c in branches if re.search(rf"\b{c}\b", group.group(1), re.I)), None)
        if not chi: continue
        rel = "tamhop" if re.search(r"tam hợp", line, re.I) else "luchop" if re.search(r"lục hợp", line, re.I) else "xung" if re.search(r"xung", line, re.I) else "focus" if re.search(r"tam tai", line, re.I) else "hai"
        if rel in ("tamhop", "luchop", "xung") and MUI_REL.get(chi) != rel:
            continue   # câu nói quan hệ sai với bảng chuẩn -> không đưa lên màn hình
        if rel == "hai" and MUI_REL.get(chi) != "hai":
            continue
        if rel == "focus":
            group = re.search(r"Tam Tai của nhóm tuổi\s+([^:|.]+):\s*([^\n.]+)", fact, re.I)
            tris = [c for c in branches if group and re.search(rf"\b{c}\b", group.group(2), re.I)]
            if len(tris) != 3: continue
            wheel_chi, label = tris, "Tam Tai: " + " · ".join(tris)
        else:
            wheel_chi = [chi]
            label = (f"{chi} tam hợp Mùi" if rel == "tamhop" else
                     f"{chi} lục hợp Mùi" if rel == "luchop" else
                     f"{chi} xung Mùi" if rel == "xung" else f"{chi} với Mùi")
        visual = {"type":"wheel", "title":"Quan hệ với Mùi", "steps":[{"at":i,"rel":rel,"chi":wheel_chi,"label":label}]}
        if install_visual(i, visual, [i]): count += 1
    # Year table visual from explicit birth year + factpack table row, conservatively.
    table_rows = {}
    for line in fact.splitlines():
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(cells) >= 12 and cells[0].isdigit(): table_rows[cells[0]] = cells
    # Single-year factpacks use labeled facts instead of the multi-year table.
    single = {}
    for label, value in re.findall(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|", fact, re.M):
        single[label.strip().casefold()] = value.strip()
    birth = re.search(r"\b(19\d{2}|20\d{2})\b", single.get("can chi sinh", ""))
    if birth:
        table_rows[birth.group(1)] = [
            birth.group(1), single.get("can chi sinh", "").replace(birth.group(1), "").strip(),
            single.get("tuổi mụ 2027", ""), single.get("nạp âm sinh", ""),
            re.sub(r"^.*?→\s*[^;]+;\s*", "", next((x for x in fact.splitlines() if x.startswith("- Nạp âm:")), "")),
            single.get("sao/hạn nam", ""), single.get("sao/hạn nữ", ""),
            single.get("kim lâu", ""), single.get("hoang ốc", ""), single.get("tam tai", ""), "", "",
        ]
    for i, line in enumerate(script, 1):
        if in_opening(i) or is_heading(line) or str(i) in visuals or re.search(r"\.mp4$", str((media.get(str(i)) or {}).get("path", "")), re.I): continue
        m = re.search(r"\b(19\d{2}|20\d{2})\b", line)
        if not m or m.group(1) not in table_rows: continue
        related = [(j, script[j-1]) for j in range(i+1, min(len(script), i+5)+1)
                   if re.search(r"nạp âm|kim lâu|hoang ốc|sao|hạn", script[j-1], re.I)]
        if not related: continue
        cells = table_rows[m.group(1)]; canchi = cells[1]; age = cells[2]
        if re.search(r"nạp âm", " ".join(s for _,s in related), re.I) and cells[3] and cells[4]:
            rel_text = cells[4].lower()
            kind = "sinh" if "sinh" in rel_text else "khac" if "khắc" in rel_text or "khac" in rel_text else "hoa" if "hòa" in rel_text or "hoa" in rel_text else None
            if not kind: continue
            item = {"at":related[0][0], "from":cells[3], "to":"Thiên Hà Thủy", "kind":kind, "card":{"yr":canchi,"sub":f"{age} tuổi mụ","note":cells[4]}}
            visual = {"type":"elements","title":"Nạp âm năm 2027","year":{"element":"Thủy","label":"Thiên Hà Thủy"},"steps":[item]}
            if install_visual(related[0][0], visual, [related[0][0]]): count += 1
        elif re.search(r"kim lâu|hoang ốc|sao|hạn", " ".join(s for _,s in related), re.I):
            j, _ = related[0]
            gender_text = " ".join(s for _, s in related)
            genders = []
            if re.search(r"nam", gender_text, re.I): genders.append(("Nam", cells[5]))
            if re.search(r"nữ", gender_text, re.I): genders.append(("Nữ", cells[6]))
            if not genders and not re.search(r"sao|hạn", gender_text, re.I):
                note = " · ".join(x for x in (cells[7], cells[8]) if x and x != "—")
                items = [{"yr":m.group(1),"sub":f"{canchi} · {age} tuổi mụ","note":note,"at":j}]
            else:
                # If the script says both or leaves gender implicit, show both
                # factpack columns; every visible value remains source backed.
                if not genders:
                    genders = [("Nam", cells[5]), ("Nữ", cells[6])]
                items = [{"yr":m.group(1),"sub":f"{canchi} · {age} tuổi mụ",
                          "note":f"{gender}: {star.replace(' / ', ' · ')}","at":j}
                         for gender, star in genders if star and star != "—"]
                if not items: continue
            visual = {"type":"years","items":items}
            if install_visual(j, visual, [j]): count += 1
    # Câu tổng kết Kim Lâu / Hoang Ốc nêu từ 2 năm sinh trở lên -> một thẻ years, mỗi năm một mục.
    for i, line in enumerate(script, 1):
        if in_opening(i) or is_heading(line) or str(i) in visuals: continue
        if not re.search(r"kim lâu|hoang ốc", line, re.I): continue
        yrs = [y for y in dict.fromkeys(re.findall(r"\b(19\d{2}|20\d{2})\b", line)) if y in table_rows]
        if len(yrs) < 2: continue
        key = "kim lâu" if re.search(r"kim lâu", line, re.I) else "hoang ốc"
        col = 7 if key == "kim lâu" else 8
        items = [{"yr": y, "sub": f"{table_rows[y][1]} · {table_rows[y][2]} tuổi mụ",
                  "note": ("Kim Lâu: " if col == 7 else "Hoang Ốc: ") + table_rows[y][col], "at": i}
                 for y in yrs if table_rows[y][col]]
        if len(items) >= 2 and install_visual(i, {"type": "years", "title": key.title(), "items": items}, [i]):
            count += 1
    # Compact factpacks often include a spoken recap table rather than rows.
    # Turn that recap into one years card whose entries land on its real claims.
    if birth:
        year = birth.group(1)
        for i, line in enumerate(script, 1):
            if not re.search(rf"\b{year}\b", line) or not re.search(r"sinh năm|sinh trong năm", line, re.I):
                continue
            if in_opening(i) or is_heading(line) or str(i) in visuals: continue
            end = min(len(script), i + 10)
            claims = [(j, script[j-1]) for j in range(i, end + 1)
                      if re.search(r"sao|hạn|kim lâu|hoang ốc|tuổi mụ|nạp âm|tam tai", script[j-1], re.I)]
            if len(claims) < 3: continue
            items = [{"yr":year,"sub":f"{single.get('can chi sinh','').replace(year,'').strip()} · {single.get('tuổi mụ 2027','')} tuổi mụ",
                      "note":f"Tuổi mụ 2027: {single.get('tuổi mụ 2027','')}","at":i}]
            for j, text in claims:
                if re.search(r"sao|hạn", text, re.I):
                    items.extend([
                        {"yr":year,"sub":single.get("can chi sinh", "").replace(year, "").strip(),
                         "note":"Nam: " + single.get("sao/hạn nam", "").replace(" / ", " · "),"at":j},
                        {"yr":year,"sub":single.get("can chi sinh", "").replace(year, "").strip(),
                         "note":"Nữ: " + single.get("sao/hạn nữ", "").replace(" / ", " · "),"at":j},
                    ])
                elif re.search(r"kim lâu|hoang ốc", text, re.I):
                    items.append({"yr":year,"sub":single.get("can chi sinh", "").replace(year, "").strip(),
                                  "note":f"Kim Lâu: {single.get('kim lâu','')} · Hoang Ốc: {single.get('hoang ốc','')}","at":j})
                elif re.search(r"nạp âm", text, re.I):
                    items.append({"yr":year,"sub":single.get("can chi sinh", "").replace(year, "").strip(),
                                  "note":single.get("nạp âm sinh", ""),"at":j})
            visual = {"type":"years","title":"Tóm tắt năm sinh","items":items}
            if install_visual(i, visual, [i]):
                count += 1
                break
    return count


_DYNAMIC = re.compile(r"mưa|lửa|khói|nước|gió|sóng|suối|sông|mây|tuyết|sương", re.I)


def clips_md_from_shotlist(sl: dict, row: dict) -> tuple[str, dict[str, str]]:
    """clips.md (khuôn `## clip_NN.mp4` / `- Khung đầu ai_bNNN.png.` / `- Prompt…:`) + clip_todo {câu: clip_NN}.
    Chọn: beat ESTAB nguồn flow (shotlist đã đánh dấu mở + 25/50/75 %), thêm ≤ 2 beat SYMBOL có chuyển động tự nhiên."""
    from tools.long import prompt_builder as PB
    script = [str(x) for x in row.get("script") or []]
    bts = [b for b in sl.get("beats", []) if b.get("lines")]
    picks = [b for b in bts if b.get("role") == "ESTAB" and b.get("source") == "flow"]
    sym = [b for b in bts if b.get("role") == "SYMBOL" and _DYNAMIC.search(" ".join(script[n - 1] for n in b["lines"] if 0 < n <= len(script)))]
    picks += sym[:2]
    picks.sort(key=lambda b: b["b"])
    out, todo = [f"# Clip Flow {sl.get('id', '')}", ""], {}
    for n, b in enumerate(picks, 1):
        clip = f"clip_{n:02d}"
        out += [f"## {clip}.mp4", "", f"- Khung đầu `{PB.image_name(b)}.png`.", f"- Prompt…: {PB.build_prompt(sl, b, script)}", ""]
        todo[str(b["lines"][0])] = clip
    return "\n".join(out), todo


def cmd_mix(pid: str, write: bool) -> int:
    from library.tools.plan_enrich import line_spans
    from tools.long_media_mix import enrich_stock
    from hf_batch_render import visual_mix_scenes
    data, row = load(pid)
    sl = load_shotlist(pid)
    beats = [b for b in sl["beats"]] if sl else None
    before = _mix_shares(row)
    if sl:   # PR4: visual có sẵn trùng nội dung (wheel 9 ≡ 23 c27dan) -> giữ bản đầu, bỏ bản sau (fill phủ lại bằng ảnh beat)
        seen = {}
        for k in sorted((k for k in (row.get("visuals") or {}) if str(k).isdigit()), key=int):
            v = row["visuals"][k]
            if isinstance(v, dict) and v.get("type") in ("timeline", "list") and len(v.get("items") or []) < 3:
                print(f"  bỏ visual câu {k}: {v.get('type')} < 3 mục"); del row["visuals"][k]; continue
            sig = visual_sig(v)
            if sig in seen:
                print(f"  bỏ visual câu {k}: trùng nội dung visual câu {seen[sig]}"); del row["visuals"][k]
            else:
                seen[sig] = k
    made = _mix_data_visuals(row, _factpack(pid), beats)
    # Existing helper owns stock query policy, Pexels metadata, exclusions and share cap.
    spans, timing = line_spans(row)
    defaults = {"enabled":True,"stock_video_share":.08,"stock_image_share":.07,"concept_broll":True,"max_stock_run":2}
    row["media_mix"] = {**defaults, **(row.get("media_mix") or {})}
    # Cân lại có hạ beat: Pexels đi theo beat nguồn pexels (kể cả beat bị hạ) + beat vai STOCK_ROLES không bị hạ (như cũ).
    # Cân lại chỉ vì thiếu clip (không hạ beat nào) -> mix giữ nguyên đường cũ.
    rebal = bool(sl and sl.get("rebalance") and any(is_demoted(b) for b in beats))
    stock_beats = ([b for b in beats if b.get("lines") and (b.get("source") == "pexels"
                                                             or (b.get("role") in STOCK_ROLES and not is_demoted(b)))]
                   if rebal else None)
    if sl:   # PR4: Pexels chỉ ở beat PLACE/SYMBOL/BREATH; Pexels máy cũ ngoài vai -> hoàn ảnh gốc (hoặc bỏ, fill lo)
        allowed = ({b["lines"][0] for b in stock_beats} if rebal   # cân lại: beat nguồn pexels (kể cả beat bị hạ)
                   else {b["lines"][0] for b in beats if b.get("role") in STOCK_ROLES and b.get("lines")})
        for k in list(row.get("media") or {}):
            spec = row["media"][k]
            if not str(k).isdigit():
                continue
            if isinstance(spec, dict) and spec.get("mix_auto") and spec.get("provider") == "pexels" and int(k) not in allowed:
                if spec.get("replaced_media"):
                    row["media"][k] = spec["replaced_media"]
                else:
                    del row["media"][k]
        if rebal:   # trần lấy từ quota.effective (≤ trần loại của profile), video ≤ trần con
            eff = (sl.get("quota") or {}).get("effective") or {}
            caps = (sl.get("rebalance") or {}).get("caps") or {}
            share = min(max(STOCK_MAX_SHARE, float(eff.get("pexels", 0))), float(caps.get("pexels", STOCK_MAX_SHARE)))
            video = min(float(caps.get("pexels_video", .15)), max(float(eff.get("pexels_video", 0)), share / 2))
            enrich_stock(row, row.get("series", "fs"), spans, beats=beats, bible=sl.get("bible") or {},
                         stock_beats=stock_beats, targets={"video": video, "image": max(0.0, share - video)})
            _cap_stock_share(row, share)
            for b in stock_beats:   # nhịp 120 s: Pexels ảnh của beat bị hạ dài > 8 s phải có máy quay
                spec = row["media"].get(str(b["lines"][0]))
                t0 = spans[b["lines"][0] - 1][0] if b["lines"][0] <= len(spans) else 1e9
                if (isinstance(spec, dict) and spec.get("provider") == "pexels" and spec.get("kind") == "image" and is_demoted(b)
                        and t0 < RC.PACE_WINDOW_S and float(b.get("hold_s") or 0) > RC.PACE_STATIC_MAX_S and not spec.get("cine")):
                    spec["cine"] = {"cam": RC.REUSE_CAMS[int(b["b"]) % len(RC.REUSE_CAMS)]}
        else:
            enrich_stock(row, row.get("series", "fs"), spans, beats=beats, bible=sl.get("bible") or {})
            _cap_stock_share(row, STOCK_MAX_SHARE)
        warn_q = set((sl.get("ledger") or {}).get("warn_pexels_queries") or [])   # PR6: query trùng sổ chỉ CẢNH BÁO; né theo id lúc render
        dup = sorted({str(v.get("query")) for v in row["media"].values() if isinstance(v, dict) and v.get("provider") == "pexels" and str(v.get("query")) in warn_q})
        if dup:
            print(f"! {pid}: {len(dup)} query Pexels trùng 8 bài gần cùng kênh (id ảnh sẽ được né lúc render): {dup[:6]}")
    else:
        enrich_stock(row, row.get("series", "fs"), spans)
    # Highlight one existing factpack term per eligible line, without altering spoken text.
    fact = _factpack(pid)
    terms = {"Thiên Hà Thủy", "Tam Tai", "Thái Tuế"}
    for ln in fact.splitlines():
        cells = [x.strip() for x in ln.strip().strip("|").split("|")]
        if len(cells) >= 9 and cells[0].isdigit():
            terms.add(cells[3])                                   # nạp âm sinh
            for c in (cells[5], cells[6]):                        # sao / hạn nam, nữ
                terms.update(x.strip() for x in c.split("/") if x.strip())
            terms.update(x for x in (cells[7], cells[8].split("(")[0].strip()) if x and x != "không")
    terms = {t for t in terms if len(t) > 3 and t not in ("không", "—")}
    alt = "|".join(sorted((re.escape(t) for t in terms), key=len, reverse=True))
    kws = re.compile(rf"(?:{alt})|Kim Lâu(?: [\wÀ-ỹ]+)?|Hoang Ốc(?: [\wÀ-ỹ]+)?", re.I)
    last = 0
    keyword_cap = max(1, round(KEYWORD_SHARE * len(row.get("script") or [])))
    keyword_count = sum("**" in str(x) and not is_heading(str(x)) for x in row.get("script") or [])
    marked_count = 0
    script_stamp = DATA / "out" / f"{pid}.script.sha1"
    can_mark_script = not script_stamp.exists()
    # PR4: ưu tiên beat KEY rồi DATA khi chạm trần (KEY ⇔ câu đã có ** nên thực tế DATA là lớp quyết định), rồi theo thứ tự câu.
    rank = {"KEY": 0, "DATA": 1}
    prio = {n: rank.get(b.get("role"), 2) for b in (beats or []) if b.get("lines") for n in b["lines"]}
    marked_lines = {i for i, x in enumerate(row.get("script") or [], 1) if "**" in str(x) and not is_heading(str(x))}
    order = sorted(range(1, len(row.get("script") or []) + 1), key=lambda i: (prio.get(i, 2), i))
    for i in order:
        line = row["script"][i-1]
        spoken_before = " ".join(str(x).replace("**", "") for x in row["script"][:i-1])
        if is_heading(line) or "**" in line or len(re.findall(r"\b[\wÀ-ỹ]+\b", spoken_before))/185*60 < 40 or str(i) in (row.get("visuals") or {}): continue
        m = kws.search(line)
        if (can_mark_script and m
                and m.group(0).casefold() in fact.casefold() and (i - 1) not in marked_lines and (i + 1) not in marked_lines
                and keyword_count < keyword_cap):
            row["script"][i-1] = _mark_keyword(line, m.start(), m.end()); marked_lines.add(i); keyword_count += 1; marked_count += 1
    if not can_mark_script and keyword_cap:
        print(f"!! {pid}: mix bỏ qua chữ khoá vì đã có cache TTS")
    elif marked_count:
        print(f"!! {pid}: mix đã đổi script bằng **chữ khoá**; hf_voice.clean() bỏ dấu khi đọc, nhưng hf_batch_render băm script thô nên cache TTS sẽ bị làm mới")
    after = _mix_shares(row)
    if after["cảnh HF"] < .10: print(f"!! media_mix visual: cảnh dữ liệu {after['cảnh HF']:.1%}; thiếu câu có factpack phù hợp")
    if after["chữ khoá"] < .08: print(f"!! media_mix text: chữ khoá {after['chữ khoá']:.1%}; thiếu thuật ngữ factpack phù hợp")
    row["media_mix_report"] = {**(row.get("media_mix_report") or {}), "before":before,"after":after,"data_visuals_added":made,"timing":timing}
    if sl:   # PR4: clips.md từ beat ESTAB (mở + 25/50/75 %) + SYMBOL động; không đè file có sẵn trừ --regen
        cm = GROK / key_of(pid) / "clips.md"
        if REGEN or not cm.exists():
            text, todo = clips_md_from_shotlist(sl, row)
            row["clip_todo"] = {**{k: v for k, v in (row.get("clip_todo") or {}).items() if v not in todo.values()}, **todo}
            print(f"{pid}: clips.md {len(todo)} clip từ shotlist {list(todo.values())}" + ("" if write else " (chưa ghi)"))
            if write and todo:
                cm.parent.mkdir(parents=True, exist_ok=True); cm.write_text(text, encoding="utf-8")
    print(f"{pid}: mix visuals +{made}; before {before}; after {after}")
    if write: save(pid, data)
    return 0


def _mark_keyword(line: str, start: int, end: int) -> str:
    """Mark an inline keyword, leaving a whole-line match as prose, not a chapter heading."""
    if not line[:start].strip() and not line[end:].strip():
        return line
    return line[:start] + "**" + line[start:end] + "**" + line[end:]


def _mix_shares(row):
    from hf_batch_render import visual_mix_scenes
    scenes = visual_mix_scenes(row)
    totals = {"AI tĩnh":0.,"clip":0.,"Pexels":0.,"cảnh HF":0.,"chữ khoá":0.}
    duration = sum(s.get("t1",0)-s.get("t0",0) for s in scenes) or 1
    for s in scenes:
        sec = s.get("t1",0)-s.get("t0",0)
        source = s.get("source")
        if str(source).startswith("stock_"): totals["Pexels"] += sec
        elif source == "ai_video": totals["clip"] += sec
        elif source == "data_graphic": totals["cảnh HF"] += sec
        elif source == "ai_image": totals["AI tĩnh"] += sec
    marked = sum("**" in str(line) and not is_heading(str(line)) for line in row.get("script") or [])
    totals["chữ khoá"] = marked / max(1, len(row.get("script") or []))
    return {k:round(v/duration,4) if k != "chữ khoá" else round(v,4) for k,v in totals.items()}


def _dhash(path):
    from PIL import Image
    im = Image.open(path).convert("L").resize((9,8))
    px = list(im.getdata())
    return sum((px[y*9+x] > px[y*9+x+1]) << (y*8+x) for y in range(8) for x in range(8))


def similar_pairs(row):
    shots_by_line=[]
    for i, line in enumerate(row.get("script") or [],1):
        spec=(row.get("media") or {}).get(str(i),{})
        path=ROOT / str(spec.get("path",""))
        shots_by_line.append((i,path) if spec.get("kind")=="local" and path.suffix.lower() in IMG_EXT and path.is_file() and not spec.get("provider") else (i,None))
    hashes={i:_dhash(p) for i,p in shots_by_line if p}
    return [(a,b) for a,pa in shots_by_line for b,pb in shots_by_line if b>a and b-a<=3 and pa and pb and (hashes[a]^hashes[b]).bit_count()<=10]


def cmd_reshoot(pid: str, write: bool) -> int:
    data,row=load(pid); pairs=similar_pairs(row); pm=GROK/key_of(pid)/"prompt.md"; text=pm.read_text(encoding="utf-8") if pm.exists() else ""
    styles=["Wide establishing shot of the place, no person in focus","Extreme close-up of a single object from the scene, shallow depth of field","Close-up of hands doing the action, face not visible","Exterior view from outside the building","Symbolic still life related to the sentence, no people"]
    sl=load_shotlist(pid)
    if sl:   # PR2: ảnh theo beat `ai_bNNN` không nằm trong prompt.md -> tăng `reshoot_n` của beat (prompts_for đổi góc theo vai)
        from tools.long import prompt_builder as PB, shotlist as S
        beat_of={n:b for b in sl["beats"] for n in b["lines"]}; moved=[]; seen=set(); stamp=datetime.now().strftime('%Y%m%d%H%M%S')
        for _,line in pairs:
            b=beat_of.get(line)
            if not b or b["b"] in seen: continue
            seen.add(b["b"]); b["reshoot_n"]=int(b.get("reshoot_n") or 0)+1
            img=ROOT/media_rel(pid)/f"{PB.image_name(b)}.png"
            if img.exists(): moved.append((img,TRASH_ROOT/f"reshoot_{pid}_{stamp}"/img.name,line))
        print(f"{pid}: ANH_GAN_GIONG {pairs} -> reshoot_n beat {sorted(seen)}")
        if write and seen:
            S.write(sl,DATA)
            for src,dst,_ in moved:
                dst.parent.mkdir(parents=True,exist_ok=True); shutil.move(str(src),str(dst))
        return 0
    moved=[]; seen=set()
    for n,line in enumerate(dict.fromkeys(l for _,l in pairs)):   # một ảnh có thể là "ảnh thứ hai" của nhiều cặp
        spec=row["media"][str(line)]; img=ROOT/spec["path"]; name=img.stem
        if not img.exists() or name in seen: continue
        seen.add(name)
        prefix=styles[n%len(styles)]
        text=re.sub(rf"(## {re.escape(name)}\.png[^\n]*\n(?:(?!## ).)*?- Prompt \(EN\): )([^\n]+)",lambda m:m.group(1)+prefix+". "+m.group(2),text, count=1, flags=re.S)
        target=TRASH_ROOT/f"reshoot_{pid}_{datetime.now().strftime('%Y%m%d%H%M%S')}"/img.name
        moved.append((img,target,line))
    print(f"{pid}: ANH_GAN_GIONG {pairs}")
    if write:
        pm.write_text(text,encoding="utf-8")
        for src,dst,_ in moved:
            if src.exists():
                dst.parent.mkdir(parents=True,exist_ok=True); shutil.move(str(src),str(dst))
    return 0


def _line_of(row: dict, ref) -> int | None:
    if str(ref).isdigit():
        return int(ref)
    norm = lambda s: " ".join(str(s).replace("**", "").split())
    target = norm(ref)
    return next((i for i, s in enumerate(row.get("script") or [], 1) if norm(s) == target), None)


def clip_fallback(pid: str, row: dict, sl: dict, line: int, options) -> tuple[str, dict] | None:
    """Mục 4: clip AI hết lượt -> Pexels video (FS đời sống, BUD thiên nhiên; beat ≤ 7,5 s) -> pdvideo -> pano ghép
    2 ảnh AI cùng cảnh -> parallax (chỉ khi tách lớp được). Câu 1 chỉ pano/parallax của ảnh mở bài. Không tạo mp4 từ ảnh tĩnh."""
    from tools.long import shotlist as S
    from tools.long_media_mix import beat_query, NATURE_QUERY
    R = Realiser(pid, row, sl)
    b = next((x for x in R.beats if line in x["lines"]), None)
    if b is None:
        return None
    hold = float(b.get("hold_s") or 0)
    base = {"role": b["role"], "beat": b["b"], "transition_in": b.get("transition_in", "cut"), "layout": "full", "hold": True}
    for via in (RC.CLIP_FALLBACK_LINE1 if line == 1 else options or RC.CLIP_FALLBACK_ORDER):
        if via == "pexels_video" and line != 1 and hold <= RC.PEXELS_CLIP_MAX_S:
            q = beat_query(" ".join(R.script[n - 1] for n in b["lines"]), {**b, "source_plan": "ai", "source": "pexels"},
                           sl.get("bible") or {}, R.channel)
            if q and (R.channel != "bud" or NATURE_QUERY.search(q)):
                return via, {**base, "kind": "video", "provider": "pexels", "query": q, "mix_auto": True, "rebalance": "clip/pexels_video"}
        elif via == "pdvideo" and line != 1 and hold <= RC.PDVIDEO_MAX_S:
            spec = R._public({**b, "hold_s": hold}, line, "pdvideo")
            if spec:
                return via, {**base, **spec, "rebalance": "clip/pdvideo"}
        elif via == "pano":
            pair = None
            if line == 1:   # pano của chính ảnh AI mở bài (ai_b001 + ảnh beat kế cùng chương)
                nxt = [S.beat_image(x) for x in R.beats if x["role"] != "CHAPTER" and S.beat_image(x) in R.have and x is not b]
                own = S.beat_image(b)
                if own in R.have and nxt:
                    for other in nxt[:4]:
                        spec = R._pano(b, line, [own, other])
                        if spec:
                            return via, {**base, **spec, "rebalance": "clip/pano"}
                continue
            spec = R._pano(b, line, pair or R._pano_pair(b, line))
            if spec:
                return via, {**base, **spec, "rebalance": "clip/pano"}
        elif via == "parallax":
            name = S.beat_image(b)
            path = ROOT / R.rel / f"{name}.png"
            if path.is_file() and _depth_ready(path):
                return via, {**base, "kind": "local", "path": f"{R.rel}{name}.png", "layout": "depth",
                             "cine": {"cam": "dolly_parallax", "depth": True}, "rebalance": "clip/parallax"}
    return None


def cmd_clips(pid: str, write: bool) -> int:
    data, row = load(pid)
    rel = media_rel(pid)
    done, wait = [], []
    covered = visual_covered(row)
    sl = load_shotlist(pid) or {}
    beats = sl.get("beats", [])
    fb_plan = (sl.get("rebalance") or {}).get("clip_fallback") or {}
    for ref, clip in (row.get("clip_todo") or {}).items():
        i = _line_of(row, ref)
        f = ROOT / rel / f"{clip}.mp4"
        if i is None:
            wait.append(f"{clip}(không thấy câu)")
            continue
        if not f.is_file():
            marker = GROK / key_of(pid) / "flow" / f"{clip}.fallback"   # flow_clips.sh: ba nguồn AI đều hỏng
            if sl.get("rebalance") and (clip in fb_plan or marker.is_file()):
                if i in covered:   # cổng PR4 như clip thật: không gắn dự phòng vào span sơ đồ; lấy câu ngoài span cùng beat
                    beat = next((b for b in beats if i in (b.get("lines") or [])), None)
                    alt = [n for n in (beat.get("lines") or [] if beat else []) if n not in covered and not is_heading(row["script"][n - 1])]
                    if not alt:
                        wait.append(f"{clip}(câu {i} nằm trong sơ đồ, không có câu ngoài span cùng beat)")
                        continue
                    i = min(alt, key=lambda n, i0=i: abs(n - i0))
                cur = (row.get("media") or {}).get(str(i)) or {}
                if str(cur.get("rebalance", "")).startswith("clip/"):
                    continue   # đã gắn dự phòng (chạy lại idempotent)
                got = clip_fallback(pid, row, sl, i, fb_plan.get(clip))
                if got:
                    row.setdefault("media", {})[str(i)] = got[1]
                    row.setdefault("clip_fallback", {})[clip] = got[0]
                    done.append(f"{clip}->câu {i} dự phòng {got[0]}")
                    continue
                wait.append(f"{clip}(câu {i}, hết lượt clip và không nguồn dự phòng nào đạt)")
                continue
            wait.append(f"{clip}(câu {i}, chưa có file)")
            continue
        if i in covered:   # PR4: clip không được nằm trong span visual (2003: clip_02 câu 74 trong `years` câu 69)
            beat = next((b for b in beats if i in (b.get("lines") or [])), None)
            alt = [n for n in (beat.get("lines") or [] if beat else []) if n not in covered and not is_heading(row["script"][n - 1])]
            if not alt:
                wait.append(f"{clip}(câu {i} nằm trong sơ đồ, không có câu ngoài span cùng beat)")
                continue
            i = min(alt, key=lambda n, i0=i: abs(n - i0))
        cur = (row.get("media") or {}).get(str(i)) or {}
        if cur.get("path") == f"{rel}{clip}.mp4":   # kiểm "đã gắn" SAU khi giải câu đích -> chạy lại idempotent
            continue
        # PO 28/11: không cắt vụn -> clip giữ trọn câu, không mang `cuts` của ảnh cũ.
        row.setdefault("media", {})[str(i)] = {"kind": "local", "path": f"{rel}{clip}.mp4", "layout": "full"}
        done.append(f"{clip}->câu {i}")
    print(f"{pid}: gắn clip {done}" + (f" | chờ {wait}" if wait else ""))
    if write and done:
        save(pid, data)
    return 1 if wait else 0


def load_shotlist(pid: str) -> dict | None:
    """PR2: shotlist đã ghi (`media_plan.py shotlist --write`); không có thì None -> các lệnh giữ đường prompt.md cũ."""
    p = DATA / "shotlist" / f"{pid}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def todo_lines_from_shotlist(pid: str, row: dict, sl: dict) -> list[str]:
    """Beat nguồn ai/flow chưa có ảnh `ai_bNNN.png` -> prompt EN ghép từ bible + template vai (tools/long/prompt_builder)."""
    from tools.long import prompt_builder as PB
    prompts = PB.prompts_for(sl, [str(x) for x in row.get("script") or []])
    for e in PB.lint(sl, prompts):
        print(f"  !! prompt: {e}")
    rel = ROOT / media_rel(pid)
    key = key_of(pid)
    names = [n for n in prompts if not (rel / f"{n}.png").is_file()]
    kept = (sl.get("rebalance") or {}).get("kept")
    if kept:   # cân lại: tạo theo thứ tự giữ AI (mở bài, ESTAB đầu chương, REACT...) để lượt cạn giữa chừng vẫn đúng ưu tiên
        pos = {f"ai_b{int(b):03d}": k for k, b in enumerate(kept)}
        names.sort(key=lambda n: (pos.get(n, len(pos)), n))
    return [f"{key}/{n} | {prompts[n]}" for n in names]


def todo_lines(pid: str, row: dict) -> list[str]:
    sl = load_shotlist(pid)
    if sl:
        return todo_lines_from_shotlist(pid, row, sl)
    pm = GROK / key_of(pid) / "prompt.md"
    if not pm.exists():
        return []
    by_line, prompts = parse_prompts(pm.read_text(encoding="utf-8"))
    rel = ROOT / media_rel(pid)
    need: list[str] = []
    for i in bare_lines(row, hold=False):
        names = by_line.get(i, [])
        if names and not any((rel / f"{n}.png").is_file() for n in names):
            need.append(names[0])
    # Flow clips.md declares its mandatory opening frame independently of media occupancy.
    clips_md = GROK / key_of(pid) / "clips.md"
    if clips_md.exists():
        text = clips_md.read_text(encoding="utf-8")
        for name in re.findall(r"Khung đầu\s+`?(ai_\w+\.png)`?", text):
            stem = Path(name).stem
            if not (rel / name).is_file():
                need.append(stem)
    for spec in (row.get("media") or {}).values():
        if isinstance(spec, dict):
            for x in shots(spec):
                m = re.search(r"(ai_\w+)\.png$", str(x.get("path", "")))
                if (x.get("kind") == "local" and m and not (ROOT / x["path"]).is_file()
                        and not (rel / f"{m.group(1)}.png").is_file()):
                    need.append(m.group(1))
    key = key_of(pid)
    return [f"{key}/{n} | {prompts[n]}" for n in dict.fromkeys(need) if n in prompts]


def cmd_todo(pid: str, write: bool) -> int:
    _, row = load(pid)
    lines = todo_lines(pid, row)
    out = GROK / "grok_fill" / f"todo_{key_of(pid)}.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    print(f"{pid}: {len(lines)} ảnh cần tạo -> {out.relative_to(ROOT)}")
    return 0


def _shotlist(pid: str, row: dict) -> dict:
    from tools.long import shotlist as S
    av = None
    try:   # PR6: sổ cái 8 bài gần cùng kênh (không có sổ -> None)
        from tools.long import visual_ledger as VL
        av = VL.avoid(str(row.get("series") or "fs"), exclude=pid, day=row.get("day"))
        if not av.get("ids"):
            av = None
    except Exception:  # noqa: BLE001
        av = None
    return S.build(row, S.factpack_for(pid, DATA), ledger=av)


def cmd_shotlist(pid: str, write: bool) -> int:
    """Sinh shot list (bible + beat + vai + nguồn) từ script + factpack; `--write` ghi DATA/shotlist/<id>.json (PR1)."""
    from tools.long import shotlist as S
    _, row = load(pid)
    sl = _shotlist(pid, row)
    for x in S.report(sl):
        print(x)
    errs = S.validate(sl)
    for e in errs:
        print(f"  !! schema: {e}")
    if write and not errs:
        print(f"-> {S.write(sl, DATA)}")
    return 1 if errs else 0


def cmd_check(pid: str, write: bool) -> int:
    _, row = load(pid)
    bad = problems(pid, row)
    for x in bad:
        print(f"  !! {x}")
    try:   # PR1: chỉ IN bảng vai (cảnh báo), không chặn; lỗi shotlist không làm hỏng check.
        from tools.long import shotlist as S
        sl = load_shotlist(pid) or _shotlist(pid, row)
        for x in S.report(sl):
            print(f"  {x}")
        if load_shotlist(pid):   # PR6: cổng bảng 2.8 — ở check chỉ IN; mức chặn áp ở qa_gate
            from tools.long import visual_gates as G
            for x in G.report(row, sl):
                print(f"  {x}")
    except Exception as e:  # noqa: BLE001
        print(f"  (shotlist bỏ qua: {e})")
    print(f"{pid}: {'CHƯA sẵn sàng render' if bad else 'phần hình sẵn sàng render'}")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["blocklist"]:   # PO 02/12: thư viện chặn nguồn cộng đồng (học từ lỗi QA)
        from tools.long import media_blocklist as MB
        return MB.cli(args[1:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "relink", "clean", "rebalance", "mix", "fill", "clips", "todo", "reshoot", "shotlist"])
    ap.add_argument("plan_id")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--regen", action="store_true", help="mix: sinh lại clips.md dù đã có (PR4)")
    ap.add_argument("--ai-images", type=int, default=None, help="rebalance: ép số ảnh AI còn tạo được (bỏ qua sổ hạn mức)")
    ap.add_argument("--clips", type=int, default=None, help="rebalance: ép số clip AI còn tạo được")
    ap.add_argument("--promote", action="store_true", help="rebalance: nâng lại beat đã hạ dù đã có media thay")
    ap.add_argument("--priority", choices=["community_first", "ai_first"], default=None,
                    help="rebalance: thứ tự nguồn (mặc định rebalance_config.PRIORITY = community_first)")
    ap.add_argument("--online", action="store_true", help="fill/clips: tìm ảnh/video công cộng qua mạng (bảo tàng CC0, Commons)")
    a = ap.parse_args(args)
    global REGEN, ONLINE
    REGEN = bool(a.regen)
    ONLINE = bool(a.online)
    if a.cmd == "rebalance":
        return cmd_rebalance(a.plan_id, a.write, ai_images=a.ai_images, clips=a.clips, promote=a.promote, priority=a.priority)
    return {"check": cmd_check, "relink": cmd_relink, "clean": cmd_clean, "mix": cmd_mix, "fill": cmd_fill, "clips": cmd_clips,
            "todo": cmd_todo, "reshoot": cmd_reshoot, "shotlist": cmd_shotlist}[a.cmd](a.plan_id, a.write)


if __name__ == "__main__":
    raise SystemExit(main())
