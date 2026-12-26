"""Soát và vá phần hình của plan Long trước render — thay các script vá tay ngoài git (d25_fillbare/dedupe/fix4,
attach_clips, todo, clean_vun; PO 28/11: "nhiều bug trong render").

Nguyên tắc: câu chỉ nhận ẢNH VẼ RIÊNG CHO NÓ (prompt.md ghi `## ai_NN.png — câu N`). Thiếu ảnh thì báo để tạo,
không mượn ảnh "ít dùng nhất" của câu khác (nguồn ảnh lạc nghĩa + ảnh gần giống liền kề lô D25).

    .venv/bin/python tools/long/media_plan.py check L_fs_d25_c27thin          # 0 = sẵn sàng render
        # gồm cổng clip tối CLIP_TOI (tools/long/dark_clips.py; miễn bằng plan "dark_ok": [{"line": N, "why": "..."}])
    .venv/bin/python tools/long/media_plan.py relink L_fs_d25_p1988 [--write]   # media trỏ sai thư mục -> ai_media/<key>/
    .venv/bin/python tools/long/media_plan.py clean L_fs_d25_c27thin [--write]  # bỏ visual rác (visual_vun)
    .venv/bin/python tools/long/media_plan.py mix   L_fs_d25_c27thin [--write]  # cảnh dữ liệu, Pexels, chữ khoá
    .venv/bin/python tools/long/media_plan.py fill  L_fs_d25_c27thin [--write]  # câu trống -> ảnh riêng của câu
    .venv/bin/python tools/long/media_plan.py todo  L_fs_d25_c27thin            # ghi danh sách ảnh cần tạo
    .venv/bin/python tools/long/media_plan.py clips L_fs_d25_c27thin [--write]  # gắn clip_todo đã có file
    .venv/bin/python tools/long/media_plan.py reshoot L_fs_d25_c27thin [--write] # xử lý ảnh gần giống

    .venv/bin/python tools/long/media_plan.py rebalance L_bw_c1_axathe [--ai-images 60] [--clips 0] [--promote] [--write]
        # PO 18/12 (mặc định archival_first): câu thiếu media đi tư liệu thật đúng chủ thể (Commons, bảo tàng, NASA, LoC,
        #   Internet Archive) -> ảnh AI (lượt còn / kho) -> b-roll chung hợp cảm xúc câu -> tái dùng (crop chỉ cho mô-típ,
        #   trần 10 % giây; `check` in tỉ lệ tư liệu/AI/b-roll/tái dùng). `--priority community_first` = thứ tự PO 02/12:
        # nguồn cộng đồng TRƯỚC, AI chỉ lấp phần thiếu; `--priority ai_first` = thứ tự cũ
        # PO 04/12, CHỈ khi thiếu lượt AI: vai cụ thể (CHAR/REACT/INSERT/CALLBACK + câu nhắc cast/đạo cụ + SYMBOL có từ
        #   trong rebalance_config.CONCRETE_TERMS ở lời/prompt ảnh) thử REUSE ảnh AI của chính tập trước
        #   cộng đồng, khung cắt theo hộp chủ thể (tools/subject_box.py); beat liền sau ảnh AI có thể giữ ảnh đó + đổi
        #   tư thế máy (`reuse/hold_move`, ≤ 14 s). Cờ ở tools/long/rebalance_config.py (REUSE_FIRST_ROLES, HOLD_MOVE_MAX_S).
    .venv/bin/python tools/long/media_plan.py rebalance L_bw_a3_giadinh --cap pexels=.5 --cap public=.4 [--write]
        # trần RIÊNG một tập (không đổi CAPS_SET): lưu ở `caps_override` của shotlist, các lần rebalance sau tự dùng lại;
        #   `--cap reset` bỏ. Báo cáo in dòng "trần đang dùng" + nguồn của nó.
    .venv/bin/python tools/long/media_plan.py rebalance L_bw_a3_giadinh [--no-library]
        # nguồn KHO (PO 04/12, tools/long/asset_library.py): CHỈ khi thiếu lượt AI, vai INSERT/SYMBOL/PLACE/BREATH thử ảnh AI
        #   đã soát của tập/lô trước trong library/assets/manifest.jsonl (kênh trước rồi `chung`, khớp lời + prompt, chưa lên
        #   kênh trong 60 ngày, không gần trùng ảnh của tập) SAU reuse của chính tập, TRƯỚC cộng đồng; trần riêng `library`
        #   (`--cap library=.2`). fill chép ảnh vào research/ai_media/<key>/lib_<asset_id>.<ext>, media ghi `asset_id`.
    .venv/bin/python tools/long/media_plan.py ingest L_bw_a3_giadinh [--write] [--disk] [--backfill-phash]
        # nạp ảnh/clip AI mà plan đang dùng vào kho: pham_vi theo kênh, tag từ prompt, chống trùng sha + pHash.
        #   upload_long tự gọi SAU KHI ĐĂNG (chỉ ảnh đã qua QA + đã đăng) rồi ghi lần dùng (mark-used). `--disk`: thêm ảnh
        #   ai_bNNN trên đĩa mà plan không trỏ tới (chưa qua QA, chỉ chạy tay). `--backfill-phash`: ghi phash cho bản ghi kho
        #   cũ (một lần, ~5 phút); không chạy thì bản ghi chưa có phash không tham gia so gần trùng.
    .venv/bin/python tools/long/media_plan.py look L_fs_2027_kichhinh --on|--off [--tone fs.2] [--write]
        # thống nhất tông (thiết kế 04/12): bật theo tập, đóng dấu `tone` cho media; xem trước bằng tools/long/look_sheet.py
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
import unicodedata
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
    for k, v in (row.get("media") or {}).items():            # cảnh explainer phủ trọn dải câu: đừng gắn ảnh vào giữa
        if str(k).isdigit() and isinstance(v, dict) and v.get("kind") == "explainer":
            out.update(range(int(k), int(v.get("until") or k) + 1))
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


def cine_cam_problems(row: dict) -> list[str]:
    """#806: `cine.cam` ngoài danh sách của bridge (vd `pan_r` làm hỏng ch08 Cấp Cô Độc 15/12) báo ngay ở `check`,
    không đợi tới lúc `apply_visuals` ném lỗi khi dựng."""
    from hyperframes_bridge import CINE_CAMS
    out = []
    for k, spec in sorted((row.get("media") or {}).items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 0):
        if not isinstance(spec, dict) or not str(k).isdigit():
            continue
        for x in shots(spec):
            cine = x.get("cine")
            if isinstance(cine, dict) and "cam" in cine and cine["cam"] not in CINE_CAMS:
                out.append(f"câu {k}: cine.cam lạ {cine['cam']!r} (có: {', '.join(CINE_CAMS)})")
    return out


def problems(pid: str, row: dict) -> list[str]:
    """Mọi lỗi phần hình chặn render; rỗng = sẵn sàng."""
    out = cine_cam_problems(row)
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
        import hf_pace_profile as HPP  # noqa: PLC0415 -- listen: hero giữ tới 45 s từ phút 5 (không báo câu trần, fill không lấp)
        holds = HB.media_holds(lines, {int(k) for k in media}, media_specs=media, listen_from=HPP.listen_from_row(row))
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
    if rebal:   # `hold_move` cũ: beat đích không còn reuse/hold_move (có ảnh AI mới, --promote đổi nguồn) -> gỡ pan khỏi ảnh giữ
        by_b = {b.get("b"): b for b in sl.get("beats", [])}
        for spec in media.values():
            hm = spec.get("hold_move") if isinstance(spec, dict) else None
            if hm is None or spec.get("lock"):
                continue
            tb = by_b.get(hm) or {}
            if not (tb.get("source") == "reuse" and tb.get("via") == "hold_move"):
                spec.pop("hold_move", None); spec.pop("pan", None); plan_changed = True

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
    late: list[dict] = []   # beat `reuse/hold_move`: gắn SAU khi mọi beat khác đã có media (nhịp giữ của bridge mới đo đúng)

    def handle(b: dict) -> None:
        nonlocal ai_slack, changed, plan_changed
        first = b["lines"][0]
        given = False
        if rebal and is_demoted(b):
            cur = media.get(str(first))
            if protected(first) or (isinstance(cur, dict) and cur.get("rebalance")):
                return   # đã có Pexels/visual/media cân lại: giữ (không tự nâng lại)
            if b.get("community"):   # cộng đồng trước: chỉ nguồn cộng đồng; không có asset hợp -> về AI nếu còn lượt
                # khối ký ức (look PR 2, đạo diễn chọn theo lời): chỉ tư liệu công cộng (phim/ảnh), không stock
                # tư liệu trước (PO 18/12): chỉ tư liệu công cộng; hết thì về AI (còn lượt) rồi b-roll chung / tái dùng
                got = R.realise(b, only=("public",) if b.get("memory") or b.get("archival") else ("pexels", "public"))
                if not got and b.get("memory") and b.get("source_plan") not in ("ai", "flow"):
                    # beat Pexels (PLACE/BREATH) bị kéo vào khối ký ức mà không có tư liệu: về đúng nguồn kế hoạch, KHÔNG tiêu
                    # lượt AI; community_miss -> lần rebalance sau không kéo lại vào khối
                    R.moved(b, R.S._cat(b["source_plan"]))
                    for k in ("via", "demoted", "community", "reuse_of", "crop", "cam", "pano_of", "memory", "asset", "asset_why"):
                        b.pop(k, None)
                    b["source"], b["community_miss"] = b["source_plan"], True
                    b["fill_note"] = "khối ký ức không có tư liệu hợp -> về nguồn kế hoạch"
                    changed = True
                    back = R.realise(b, only=(b["source"],))
                    if back:
                        filled.append(f"{first}->{back[0]}/{back[1]}"); plan_changed = True
                    return
                if not got and ai_slack > 0:
                    ai_slack -= 1
                    sl["rebalance"]["ai_slack"] = ai_slack   # lượt AI dư đã tiêu: ghi lại, chạy lại fill không tiêu lần hai
                    R.moved(b, "ai")
                    for k in ("via", "demoted", "community", "reuse_of", "crop", "cam", "pano_of", "memory", "asset", "asset_why",
                              "archival"):
                        b.pop(k, None)
                    b["source"], b["community_miss"] = b["source_plan"], True
                    b["fill_note"] = "cộng đồng không có asset hợp -> AI"
                    changed = True
                    give(b)   # chưa có file -> vào danh sách thiếu (todo)
                    return
                if not got:
                    b["community_miss"] = True; changed = True
                    # tư liệu trước trượt (PO 18/12): không thử lại tư liệu; kho -> b-roll chung -> tái dùng (giữ ảnh / mô-típ)
                    got = R.realise(b, skip_current=bool(b.get("archival")))
            else:
                got = R.realise(b)
            if got:
                if got != (b["source"], b.get("via")):
                    b["fill_note"] = f"{b['source']}/{b.get('via')} không gắn được -> {got[0]}/{got[1]}"
                    b["source"], b["via"] = got; changed = True
                    if got[0] != "library":   # ảnh kho không gắn được (file mất, gần trùng): bỏ dấu asset khỏi beat
                        b.pop("asset", None); b.pop("asset_why", None)
                filled.append(f"{first}->{got[0]}/{got[1]}"); plan_changed = True
            else:   # không nguồn thay nào vừa trần/luật: beat ở lại AI (cần ảnh ngoài lượt), degraded — KHÔNG vượt trần
                unrealised.append(f"{first}(beat {b['b']} {b['source']}/{b.get('via')})")
                R.moved(b, "ai")
                for k in ("via", "demoted", "community", "reuse_of", "crop", "cam", "pano_of", "memory", "asset", "asset_why",
                          "archival"):
                    b.pop(k, None)
                b["source"] = b["source_plan"]
                b["fill_note"] = "không nguồn thay nào vừa trần/luật -> vẫn cần ảnh AI (degraded)"
                sl["rebalance"]["degraded"] = True
                changed = True
                give(b)
            return
        if (b["source"] in ("ai", "flow") or (first in opening and str(first) not in media)) and not protected(first):
            given = give(b)
            if given and b["source"] not in ("ai", "flow") and not rebal:
                b["source"] = "ai"; changed = True
            if given and rebal and b.get("motion") == "parallax" and R.parallax(b):
                filled.append(f"{first}:parallax")
        if not given:
            return   # ảnh beat chưa gán được thì giữ nguyên ảnh các câu sau (không tạo câu trần)
        for n in b["lines"][1:]:   # ảnh theo câu cũ bên trong beat: bỏ để ảnh beat giữ qua
            spec = media.get(str(n))
            if (isinstance(spec, dict) and spec.get("kind") == "local" and re.search(r"/ai_\d+\.png$", str(spec.get("path", "")))
                    and not spec.get("lock") and not spec.get("cuts") and not protected(n)):
                del media[str(n)]; plan_changed = True
    for b in beats:
        if rebal and is_demoted(b) and b.get("via") == "hold_move" and not b.get("community"):
            late.append(b)
        else:
            handle(b)
    if R is not None:
        R.late = True
    for b in late:
        handle(b)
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
    if look_of(sl):   # look (04/12): đóng dấu tone + tone_mode; không có `look` -> không chạy (plan cũ y nguyên từng byte)
        plan_changed = stamp_tone(row, sl) or plan_changed
        pc, sc = assign_tone_modes(row, sl, fetch=ONLINE)
        plan_changed, changed = plan_changed or pc, changed or sc
    return filled, missing, plan_changed, changed


# ---------------- cân lại nguồn khi AI cạn (thiết kế 02/12): hiện thực hoá beat bị hạ ----------------
# Các hàm có I/O nặng hoặc mạng đều thay được (test, chạy ngoại tuyến): None = dùng mặc định.
PUBLIC_RESOLVER = None   # callable(beat, text, profile, via, used_refs) -> media spec | None
DEPTH_READY = None       # callable(Path) -> bool: tách lớp chiều sâu thành công (Apple Vision; lùi im lặng)
SUBJECT_BOX = None       # callable(Path) -> [x, y, w, h] 0..1 | None: hộp chủ thể cho khung cắt reuse (mặc định subject_box.py)
PANO_MAKER = None        # callable(left: Path, right: Path, out: Path) -> bool
FRAMES = None            # callable(Path mp4) -> [3 khung xám numpy 96×54] | None (20/50/80 %)
ONLINE = False           # `fill --online` / `clips --online`: tìm ảnh/video công cộng qua mạng
PUBLIC_CATALOG = "public_catalog.json"   # DATA/<file>: ảnh/video công cộng đã duyệt tay (không mạng)
# Ảnh tĩnh cộng đồng nhiều nguồn (thiết kế 03/12 §2.6). Thay được trong test; None = mặc định.
PREFETCH = None          # callable(spec) -> Path | None: tải thử đúng fetch mà bridge sẽ gọi (ghi cache + evidence)
UPSCALE = None           # callable(Path) -> Path | None: phóng to 2× (test thay; mặc định hf_upscale.upscale)
VISUAL_LEDGER_REFS = None   # callable(channel, pid, day) -> set[str]: asset cộng đồng đã dùng ở các tập gần (sổ cái)
_DOWN: set[str] = set()  # nguồn đã SourceDown/hỏng trong lượt chạy này: không thử lại
# Look PR 2 (lọc vibe, thiết kế 04/12 §3.5): chỉ chạy khi shotlist có `look.vibe`. Thay được trong test; None = hf_vibe.
VIBE = None              # callable(path, beat, text, text_en, opening) -> {"v": pass|warn|reject|skip, "s", "why"}
BUDDHA = None            # callable(path) -> bool: CLIP nhận ảnh Phật (chỉ THÊM gentle)
# Nguồn kho (PO 04/12, tools/long/asset_library.py). Thay được trong test; None = mở kho theo ROOT/library/assets/manifest.jsonl.
LIBRARY = None           # callable(pid, profile) -> asset_library.Library | None
NO_LIBRARY = False       # `rebalance --no-library`: lượt này không tra kho (RC.LIBRARY_SOURCE = False tắt hẳn)
PLACE_LIBRARY = True     # fill chép ảnh kho vào ai_media/<key>/lib_<asset_id> (cmd_fill không --write -> False, chỉ in)


def ancient_ranges(row: dict, profile: str) -> list[tuple[int, int]]:
    """Đoạn truyện cổ của tập lai BUD (khoá plan `ancient_lines`) cho reuse/pano; profile khác hoặc khoá sai dạng -> []."""
    if not str(profile).startswith("bud") or profile == "bud_ancient":
        return []
    from tools.long import asset_library as AL
    try:
        return AL.parse_ancient_lines(row.get("ancient_lines"))
    except ValueError as e:
        print(f"  !! {e} -> reuse bỏ qua ranh truyện cổ/hiện đại")
        return []


def library_for(pid: str, profile: str, ancient_lines=None):
    """Bộ tìm ảnh kho của tập, hoặc None (tắt cờ, không manifest, kho không có ảnh hợp kênh). Lỗi đọc kho không chặn cân lại.
    `ancient_lines` (khoá plan, tập lai): đoạn câu kể truyện cổ lấy ảnh kho theo luật bud_ancient (RC, asset_library)."""
    if NO_LIBRARY or not RC.LIBRARY_SOURCE:
        return None
    try:
        if LIBRARY is not None:
            return LIBRARY(pid, profile, **({"ancient_lines": ancient_lines} if ancient_lines else {}))
        from tools.long import asset_library as AL
        return AL.open_library(pid, profile, root=ROOT, ancient_lines=ancient_lines)
    except Exception as e:  # noqa: BLE001
        print(f"  ! đọc kho ảnh lỗi ({e}) -> lượt này không dùng nguồn kho")
        return None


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
    if b.get("via") == "hold_move":   # ảnh beat trước đang giữ qua beat này bằng pan.stops do fill ghi
        return any(isinstance(m, dict) and m.get("hold_move") == b["b"] for m in (row.get("media") or {}).values())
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


def subject_box_of(path: Path) -> list | None:
    """Hộp chủ thể [x, y, w, h] (0..1) của ảnh AI cho khung cắt reuse: `tools/subject_box.py` (mặt nạ Vision -> saliency,
    cache theo sha ảnh ở chunks_cache/subject, tất định). Ảnh nhỏ / không đo được / không có Vision (Linux) -> None: rebalance
    lùi về bảng REUSE_CROPS."""
    if not RC.REUSE_SUBJECT_CROP:
        return None
    if SUBJECT_BOX is not None:
        return SUBJECT_BOX(path)
    try:
        from PIL import Image
        with Image.open(path) as im:
            if min(im.size) < RC.REUSE_SUBJECT_MIN_EDGE:
                return None
        from tools import subject_box as SB
        found = SB.subject_box(path)
        return list(found["focus"]) if found else None
    except Exception:  # noqa: BLE001  swiftc/Vision không có, ảnh hỏng: không chặn cân lại
        return None


def _box_lookup(pid: str):
    """callable(tên ảnh) -> hộp chủ thể, nhớ trong một lượt chạy (chỉ đo ảnh thật sự được xét làm reuse)."""
    rel, memo = media_rel(pid), {}

    def box(name: str):
        if name not in memo:
            path = ROOT / rel / f"{name}.png"
            memo[name] = subject_box_of(path) if path.is_file() else None
        return memo[name]
    return box


def beat_prompts(pid: str, grok: Path | None = None) -> dict[str, str]:
    """{ai_bNNN: phần RIÊNG của prompt ảnh} từ grokbot/<key>/prompt.md: bỏ đoạn mở chung của cả tập (tiền tố chung dài nhất
    — "Setting for this whole video: ...") và đuôi khuôn từ " Palette:" — chỉ còn mô tả shot + lời của beat. Không có file
    -> {}. Dùng làm tín hiệu "câu cụ thể" cho rebalance (RC.CONCRETE_TERMS)."""
    pm = (grok or GROK) / key_of(pid) / "prompt.md"
    if not pm.is_file():
        return {}
    _, prompts = parse_prompts(pm.read_text(encoding="utf-8"))
    vals = list(prompts.values())
    pre = 0
    if len(vals) > 1:
        lo, hi = min(vals), max(vals)
        while pre < min(len(lo), len(hi)) and lo[pre] == hi[pre]:
            pre += 1
        while 0 < pre and not lo[pre - 1].isspace():   # lùi về biên từ: không xén cụt "bedroom" thành "room"
            pre -= 1
    return {name: text[pre:].split(" Palette:")[0].strip() for name, text in prompts.items()}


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


_CATALOG_EXTRA = ("max_dur", "risk", "year", "title")   # khoá phụ của catalog trong repo: không ghi vào plan


def _catalog(profile: str, role: str, kind: str, used: set, hold: float = 0.0, archival: bool = False) -> dict | None:
    """Catalog tuyển tay: DATA/public_catalog.json (như cũ) rồi các file `RC.PUBLIC_CATALOGS` (tương đối gốc repo).
    Mục có `max_dur`: bỏ khi `hold > max_dur`, `dur` = min(dur, max_dur, hold + 1). Mục có `risk`: bỏ trừ khi cho phép.
    `archival` (beat của khối ký ức, look PR 2): lượt đầu chỉ mục có `year` < 1960, lượt sau như cũ."""
    for old_only in ((True, False) if archival else (False,)):
        got = _catalog_pass(profile, role, kind, used, hold, old_only)
        if got:
            return got
    return None


def _catalog_pass(profile: str, role: str, kind: str, used: set, hold: float, old_only: bool) -> dict | None:
    from tools.long import media_blocklist as MB
    channel = "bud" if profile.startswith("bud") else "fs"
    files = [(DATA / PUBLIC_CATALOG, False)] + [(ROOT / f, True) for f in RC.PUBLIC_CATALOGS]
    for p, in_repo in files:
        if not p.is_file():
            continue
        try:
            items = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        for it in items if isinstance(items, list) else []:
            ref = it.get("ref") or it.get("file")
            if (not ref or ref in used or _spec_id(it) in used or (it.get("profiles") and profile not in it["profiles"])
                    or (it.get("roles") and role not in it["roles"]) or ((it.get("kind") == "pdvideo") != (kind == "pdvideo"))):
                continue
            if old_only and not (str(it.get("year") or "").isdigit() and int(it["year"]) < 1960):
                continue
            mx = float(it.get("max_dur") or 0)
            if mx and hold > mx:
                continue
            if it.get("risk") and not RC.PDVIDEO_CURATED_ALLOW_RISK:
                continue
            # cùng phép thử của resolve_public, áp TRƯỚC khi trả: mục đã dùng/bị chặn nhường mục kế (không chặn cả --online)
            if MB.caption_blocked(" ".join(str(it.get(k) or "") for k in ("title", "label", "file", "note")), channel, profile):
                continue
            drop = ("profiles", "roles", "note") + (_CATALOG_EXTRA if in_repo else ("max_dur", "risk"))
            out = {k: v for k, v in it.items() if k not in drop}
            if mx:
                out["dur"] = round(min(float(it.get("dur") or mx), mx, hold + 1), 1)
            return out
    return None


# ---- ảnh tĩnh cộng đồng nhiều nguồn: adapter chuẩn hoá ứng viên ----
_MUSEUM_SRC = {"met": "met", "cma": "cma", "si": "smithsonian", "jps": "japansearch", "rijks": "rijksmuseum", "aic": "aic"}
_MUSEUM_CODE = {v: k for k, v in _MUSEUM_SRC.items()}


def _spec_id(spec: dict) -> str:
    """Id chuẩn cho used / sổ cái / thư viện chặn: "commons:File:X.jpg" cho commons, còn lại spec["ref"]."""
    from tools.long import visual_ledger as VL
    return VL._spec_id(spec)


def _source_of(spec: dict) -> str:
    kind, ref = spec.get("kind"), str(spec.get("ref") or "")
    if kind == "museum":
        return _MUSEUM_SRC.get(ref.split(":", 1)[0], ref.split(":", 1)[0])
    if kind == "ext":
        return ref.split(":", 1)[0]
    return str(kind or "")


def _museum_adapter(code: str):
    def run(q: str, limit: int = 6) -> list[dict]:
        import hf_museum
        return [{"ref": r["ref"], "spec": {"kind": "museum", "ref": r["ref"]}, "title": r.get("title", ""),
                 "caption": r.get("caption") or r.get("title", ""), "license": r.get("license", ""),
                 "w": r.get("w"), "h": r.get("h")}
                for r in hf_museum.search(q, limit, sources=(code,), strict=True) if r.get("ref")]
    return run


def _commons_adapter(q: str, limit: int = 30) -> list[dict]:
    import hf_commons
    out = []
    for r in hf_commons.search(q, limit, allow_by=True):
        spec = {"kind": "commons", "file": r["file"]}
        if not hf_commons.PD.search(r.get("license") or ""):
            spec["by"] = True
        out.append({"ref": "commons:" + r["file"], "spec": spec, "title": r["file"], "caption": r["file"],
                    "license": r.get("license", ""), "w": r.get("w"), "h": r.get("h")})
    return out


def _openverse_adapter(q: str, limit: int = 20) -> list[dict]:
    import hf_openverse
    return [{"ref": r["ref"], "spec": {"kind": "openverse", "ref": r["ref"]}, "title": r.get("title", ""),
             "caption": f"{r.get('title', '')} {r.get('creator', '')}", "license": r.get("license", ""),
             "w": r.get("w"), "h": r.get("h")} for r in hf_openverse.search(q, limit)]


def _ext_adapter(name: str):
    def run(q: str, limit: int = 15) -> list[dict]:
        import hf_extmedia
        return [{"ref": r["ref"], "spec": {"kind": "ext", "ref": r["ref"]}, "title": r.get("title", ""),
                 "caption": r.get("caption") or f"{r.get('title', '')} {r.get('artist', '')}", "license": r.get("license", ""),
                 "w": None, "h": None} for r in hf_extmedia.search(q, srcs=(name,), limit=limit, strict=True)]
    return run


STILL_ADAPTERS: dict = {   # tên nguồn (registry) -> fn(q, limit) -> [ứng viên chuẩn]; test thay từng mục
    **{name: _museum_adapter(code) for name, code in
       (("met", "met"), ("cma", "cma"), ("smithsonian", "si"), ("japansearch", "jps"), ("rijksmuseum", "rijks"), ("aic", "aic"))},
    "commons": _commons_adapter, "openverse": _openverse_adapter,
    "wellcome": _ext_adapter("wellcome"), "europeana": _ext_adapter("europeana"), "dpla": _ext_adapter("dpla"),
    # PO 18/12: tư liệu thật trước AI — NASA (chỉ chủ đề trời/sao), Library of Congress, Internet Archive (không khoá)
    "nasa": _ext_adapter("nasa"), "loc": _ext_adapter("loc"), "archive": _ext_adapter("archive"),
}


def _role_terms(table: dict, profile: str, role: str) -> tuple:
    row = table.get(profile) or {}
    return tuple(row.get(role) or row.get("*") or ())


def _themes(text: str, profile: str) -> list[tuple]:
    from tools.long.shotlist import fold
    low = fold(text)
    return [t for t in RC.PUBLIC_THEMES if profile in t[3] and re.search(rf"(?<!\w)(?:{t[0]})(?!\w)", low)]


def _words(v) -> list[str]:
    """Ô từ khoá của PUBLIC_THEMES: chuỗi | tuple nhiều từ | None."""
    return [v] if isinstance(v, str) and v else [w for w in v or () if w] if isinstance(v, (tuple, list)) else []


def _still_queries(src: str, beat: dict, text: str, profile: str) -> list[str]:
    """Truy vấn cho một nguồn: chủ đề tuyển tay (`PUBLIC_THEMES` khớp lời) trước, rồi mặc định theo vai. Không LLM.
    Japan Search: từ JA, trong phạm vi ColBase của profile (`JPS_SCOPE`); FS chỉ theo chủ đề."""
    from tools.long import media_blocklist as MB
    role = str(beat.get("role") or "")
    style = RC.PUBLIC_QUERY_STYLE.get(src, "phrase")
    themes = _themes(text, profile)
    if style == "ja":
        scope = RC.JPS_SCOPE.get(profile) or {}
        if scope.get("roles") and role not in scope["roles"]:
            return []
        qs = [w for t in themes for w in _words(t[1])]
        if not scope.get("themes_only"):
            qs += list(_role_terms(RC.PUBLIC_QUERIES_JA, profile, role))
        if scope.get("terms"):
            qs = [q for q in qs if q in scope["terms"]]
    elif style == "theme":   # NASA: chỉ từ của chủ đề chỉ định nguồn này (phần tử 5), không mặc định theo vai
        qs = [w for t in themes if len(t) > 4 and src in t[4] for w in _words(t[2])]
    else:
        qs = [w for t in themes for w in _words(t[2])]
        qs += list(_role_terms(RC.PUBLIC_CORE_TERMS if style == "core" else RC.PUBLIC_QUERIES, profile, role))
    channel = "bud" if profile.startswith("bud") else "fs"
    return [q for q in dict.fromkeys(qs) if q and not MB.query_blocked(q, channel, profile)]


def _search_dir() -> Path:
    return ROOT / "chunks_cache" / "public_search"


def _search_cached(src: str, q: str) -> list[dict]:
    """Kết quả tìm có cache (`chunks_cache/public_search/<src>/<sha1(q)[:16]>.json`, TTL `PUBLIC_SEARCH_TTL_H`; rỗng cũng
    cache). Mạng lỗi/nguồn cạn mà còn cache cũ (kể cả quá hạn) thì dùng cache cũ. Lệnh tìm đi qua `SC.guard`."""
    import time
    from tools.long import source_capacity as SC
    p = _search_dir() / src / f"{hashlib.sha1(q.encode('utf-8')).hexdigest()[:16]}.json"
    old = None
    if p.is_file():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            old = d.get("items")
            if isinstance(old, list) and time.time() - float(d.get("t") or 0) < RC.PUBLIC_SEARCH_TTL_H * 3600:
                return old
        except (OSError, ValueError):
            old = None
    try:
        items = SC.guard(f"{src}:shared", lambda: STILL_ADAPTERS[src](q))
    except Exception:  # noqa: BLE001  SourceDown / lỗi mạng: cache cũ còn thì dùng
        if isinstance(old, list):
            return old
        raise
    items = [c for c in items or [] if isinstance(c, dict) and c.get("ref") and c.get("spec")]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"t": time.time(), "src": src, "q": q, "items": items}, ensure_ascii=False), encoding="utf-8")
    return items


def _prefetch(spec: dict) -> Path | None:
    """Tải thử ứng viên bằng đúng fetch mà bridge sẽ gọi (ghi cache + evidence). Lỗi -> None (chỉ bỏ ứng viên)."""
    if PREFETCH is not None:
        return PREFETCH(spec)
    kind = spec.get("kind")
    try:
        if kind == "museum":
            import hf_museum
            path, _ = hf_museum.fetch(spec.get("ref") or "")
        elif kind == "commons":
            import hf_commons
            path, _ = hf_commons.fetch(spec.get("file") or "", allow_by=bool(spec.get("by")), page=spec.get("page"))
        elif kind == "openverse":
            import hf_openverse
            path, _ = hf_openverse.fetch(spec.get("ref") or "")
        elif kind == "ext":
            import hf_extmedia
            path, _ = hf_extmedia.fetch(spec.get("ref") or "")
        else:
            return None
        return Path(path)
    except Exception as e:  # noqa: BLE001
        import hf_evidence
        print(f"  ! tải thử {_spec_id(spec)} lỗi ({hf_evidence.scrub(str(e))[:80]}) -> ứng viên kế")
        return None


def _still_ok(path: Path | None, beat: dict, moving: bool, hashes: set) -> tuple[bool, bool]:
    """(đạt, ảnh_dọc). Cạnh dài ≥ PUBLIC_MIN_LONG_EDGE; ảnh dọc (h > 1.1 w) bị loại ở beat phải có chuyển động; dHash không
    gần (≤ DHASH_NEAR_BITS) ảnh công cộng nào đã nhận trong bài (kể cả khác nguồn)."""
    if path is None or not Path(path).is_file():
        return False, False
    try:
        from PIL import Image
        with Image.open(path) as im:
            w, h = im.size
    except Exception:  # noqa: BLE001
        return False, False
    tall = h > 1.1 * w
    if max(w, h) < RC.PUBLIC_MIN_LONG_EDGE or (tall and moving):
        return False, tall
    try:
        hv = _dhash(path)
    except Exception:  # noqa: BLE001
        return False, tall
    if any((hv ^ x).bit_count() <= RC.DHASH_NEAR_BITS for x in hashes):
        return False, tall
    hashes.add(hv)
    return True, tall


def _upscale_ok(role: str) -> bool:
    """Vai này được phóng to 2× (PUBLIC_UPSCALE bật, vai không có mặt người, bộ phóng sẵn sàng)."""
    if not RC.PUBLIC_UPSCALE or role not in RC.PUBLIC_UPSCALE_ROLES:
        return False
    if UPSCALE is not None:
        return True
    try:
        import hf_upscale
        return hf_upscale.available()
    except Exception:  # noqa: BLE001
        return False


def _upscaled(path: Path | None) -> Path | None:
    """Ảnh tải thử có cạnh dài trong [PUBLIC_UPSCALE_MIN, PUBLIC_MIN_LONG_EDGE) -> bản phóng 2× (đã qua chốt nhoè); khác -> None."""
    if path is None or not Path(path).is_file():
        return None
    try:
        from PIL import Image
        with Image.open(path) as im:
            edge = max(im.size)
    except Exception:  # noqa: BLE001
        return None
    if not RC.PUBLIC_UPSCALE_MIN <= edge < RC.PUBLIC_MIN_LONG_EDGE:
        return None
    if UPSCALE is not None:
        return UPSCALE(Path(path))
    import hf_upscale
    return hf_upscale.upscale(Path(path), min_sharpness=RC.PUBLIC_UPSCALE_MIN_SHARPNESS)


def _big_enough(path, floor: int | None = None) -> bool:
    """Ảnh tải thử đọc được và đủ cạnh dài (ảnh dọc ở beat động bị loại chỉ vì dọc, không phải hỏng/nhỏ). `floor`: sàn
    đang áp (PUBLIC_UPSCALE_MIN khi vai được phóng to)."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            return max(im.size) >= (RC.PUBLIC_MIN_LONG_EDGE if floor is None else floor)
    except Exception:  # noqa: BLE001
        return False


def _still_order(profile: str, role: str, counts: dict[str, int], text: str = "") -> list[str]:
    """Thứ tự nguồn con: `PUBLIC_STILL_ORDER[profile][role]` (không có thì "*"); ba nguồn đầu xếp ổn định theo số lần đã
    dùng trong bài (ít trước), đuôi giữ nguyên. Openverse không cho CHAR/INSERT. Nguồn chỉ có ảnh nhỏ (AIC) chỉ giữ khi
    vai được phóng to 2× và bộ phóng sẵn sàng. Chủ đề khớp lời có nguồn ưu tiên (phần tử 5 của PUBLIC_THEMES) -> lên đầu."""
    table = RC.PUBLIC_STILL_ORDER.get(profile) or RC.PUBLIC_STILL_ORDER["fs"]
    order = [s for s in (table.get(role) or table.get("*") or ())
             if not (s == "openverse" and role in RC.OPENVERSE_ROLES_DENY)
             and not (s in RC.PEOPLE_ROLES_DENY_SOURCES and role in RC.DPLA_ROLES_DENY)]
    if any(s in RC.PUBLIC_UPSCALE_ONLY_SOURCES for s in order) and not _upscale_ok(role):
        order = [s for s in order if s not in RC.PUBLIC_UPSCALE_ONLY_SOURCES]
    head = sorted(order[:3], key=lambda s: int((counts or {}).get(s, 0)))
    order = head + order[3:]
    first = [s for t in (_themes(text, profile) if text else []) if len(t) > 4 for s in t[4]
             if s in order or (s in RC.THEME_ONLY_SOURCES and not (s in RC.PEOPLE_ROLES_DENY_SOURCES and role in RC.DPLA_ROLES_DENY))]
    return list(dict.fromkeys(first + order))


def _public_still(beat: dict, text: str, profile: str, used: set, ctx: dict) -> dict | None:
    """Nhánh ảnh tĩnh nhiều nguồn (`fill --online`): theo thứ tự nguồn, tìm (cache + guard), lọc, tải thử, nhận ứng viên
    đầu tiên đạt. Nguồn cạn -> nguồn kế; hết -> None (beat về FALLBACK/AI như #617). Không bao giờ ném."""
    import hf_evidence
    from tools.long import media_blocklist as MB, source_capacity as SC
    role = str(beat.get("role") or "")
    channel = "bud" if profile.startswith("bud") else "fs"
    moving, hashes, counts = bool(ctx.get("moving")), ctx.setdefault("hashes", set()), ctx.get("counts") or {}
    rejected = ctx.setdefault("rejected", set())   # ứng viên tải hỏng/nhỏ/trùng: không thử lại ở beat sau (Realiser giữ)
    fetched = 0
    up_ok = _upscale_ok(role)
    floor = RC.PUBLIC_UPSCALE_MIN if up_ok else RC.PUBLIC_MIN_LONG_EDGE
    vibe_on = bool(ctx.get("vibe"))   # look PR 2: chấm vibe ứng viên sau khi tải thử, TRƯỚC dHash
    max_fetch = (RC.LOOK_MAX_FETCH_PER_BEAT if vibe_on and ctx["vibe"].get("mode") == "enforce"
                 else RC.PUBLIC_MAX_FETCH_PER_BEAT)
    for src in _still_order(profile, role, counts, text):
        if src in _DOWN or src not in STILL_ADAPTERS:
            continue
        if not SC.ready(src):
            _DOWN.add(src)
            print(f"  ! nguồn {src} chưa sẵn sàng (thiếu khoá / tắt / sổ báo cạn) -> nguồn kế")
            continue
        queries = _still_queries(src, beat, text, profile)
        if ctx.get("archival") and RC.PUBLIC_QUERY_STYLE.get(src, "phrase") == "phrase":   # khối ký ức: truy vấn tư liệu trước
            queries = list(dict.fromkeys([*_role_terms(RC.PUBLIC_QUERIES, profile, "ESTAB"), *queries]))
        for q in queries[:RC.PUBLIC_MAX_QUERIES_PER_BEAT]:
            try:
                cands = _search_cached(src, q)
            except SC.SourceDown as e:
                _DOWN.add(src)
                print(f"  ! {src}: {e} -> nguồn kế")
                break
            except Exception as e:  # noqa: BLE001  lỗi lạ của nguồn: bỏ nguồn trong lượt này
                _DOWN.add(src)
                print(f"  ! {src} lỗi ({hf_evidence.scrub(str(e))[:80]}) -> nguồn kế")
                break
            for c in cands:
                ref, cap = str(c.get("ref")), str(c.get("caption") or c.get("title") or "")
                spec = dict(c.get("spec") or {})
                if ref in used or ref in rejected or _spec_id(spec) in used or MB.caption_blocked(cap, channel, profile):
                    continue
                w, h = c.get("w"), c.get("h")
                if w and h and max(int(w), int(h)) < floor:
                    continue
                if w and h and moving and int(h) > 1.1 * int(w):   # đã biết là ảnh dọc: beat cần chuyển động không tải thử
                    continue
                if src == "openverse" and re.search(RC.OPENVERSE_PERSON, cap, re.I):
                    continue
                fetched += 1
                path = _prefetch(spec)
                vd = (_vibe_gate(path, beat, text, q, ctx)
                      if vibe_on and path is not None and Path(path).is_file() else None)   # bản phóng 2× chấm trên gốc
                if vd and vd.get("v") == "reject":   # chỉ khi enforce (shadow đã hạ thành warn); dHash chưa vào `hashes`
                    rejected.add(ref)
                    print(f"  · vibe loại {_spec_id(spec)} ({vd.get('why')}) -> ứng viên kế")
                    if fetched >= max_fetch:
                        return None
                    continue
                extra = {"_vibe": vd} if vd and vd.get("v") == "warn" else {}
                ok, tall = _still_ok(path, beat, moving, hashes)
                if ok:
                    return {**spec, "_tall": tall, **({"_hint": f"{cap} | {q}"} if ctx.get("look") else {}), **extra}
                # nhỏ nhưng ≥ PUBLIC_UPSCALE_MIN: phóng 2× rồi kiểm lại. Ảnh dọc ở beat động: phóng xong vẫn dọc -> không phóng
                # (để dành cho beat tĩnh sau).
                if up_ok and not (tall and moving) and (up := _upscaled(path)) is not None:
                    ok, tall = _still_ok(up, beat, moving, hashes)
                    if ok:
                        return {**spec, "upscale": "2x", "_tall": tall, **({"_hint": f"{cap} | {q}"} if ctx.get("look") else {}),
                                **extra}
                if not (tall and moving and _big_enough(path, floor)):
                    rejected.add(ref)   # hỏng/nhỏ/trùng; ảnh dọc chỉ bị loại ở beat động nên vẫn dùng được ở beat tĩnh
                if fetched >= max_fetch:
                    return None   # hết lượt tải thử của beat: không tìm thêm nguồn/truy vấn
    return None


def _public_online(beat: dict, profile: str, via: str, used: set, text: str = "", ctx: dict | None = None) -> dict | None:
    from tools.long import media_blocklist as MB
    hold = float(beat.get("hold_s") or 0)
    channel = "bud" if profile.startswith("bud") else "fs"
    if via != "pdvideo":
        return _public_still(beat, text, profile, used, ctx if ctx is not None else {})
    for src in RC.PDVIDEO_SOURCES.get(profile, ("commons",)):
        try:
            got = (_pdvideo_commons(profile, hold, used, channel) if src == "commons"
                   else _pdvideo_openbeelden(profile, hold, used, channel, ctx) if src == "openbeelden" else None)
        except Exception as e:  # noqa: BLE001  mạng lỗi / nguồn cạn -> nguồn kế
            import hf_evidence
            print(f"  ! tìm video công cộng {src} lỗi ({hf_evidence.scrub(str(e))[:80]}) -> nguồn kế")
            got = None
        if got:
            return got
    return None


def _pdvideo_commons(profile: str, hold: float, used: set, channel: str) -> dict | None:
    import hf_pdvideo
    from tools.long import media_blocklist as MB
    for q in RC.PDVIDEO_QUERIES.get(profile, ()):
        for r in hf_pdvideo.search(q, "commons", 20):
            if MB.caption_blocked(f"{r.get('title', '')} {r.get('desc', '')}", channel, profile):
                continue
            if (r.get("ok") and not r.get("risk") and r["ref"] not in used and float(r.get("dur") or 0) >= hold
                    and int(r.get("w") or 0) >= RC.CLIP_MIN_W and int(r.get("h") or 0) >= RC.CLIP_MIN_H):
                return {"kind": "pdvideo", "ref": r["ref"], "start": 0, "dur": round(min(RC.PDVIDEO_MAX_S, hold + 1), 1), "fit": "cover"}
    return None


OB_PROBE = None          # callable(ref) -> {"w","h","dur"}: test thay (mặc định hf_pdvideo.info + ffprobe url)
OB_MAX_PROBES = 3        # mỗi beat tối đa 3 lần ffprobe qua mạng


def _ob_probe(ref: str) -> dict:
    if OB_PROBE is not None:
        return OB_PROBE(ref)
    import hf_pdvideo
    return hf_pdvideo.info(ref)   # hf_openbeelden.info đã ffprobe chọn file lớn nhất mở được -> w, h, dur


def _ob_index_ready() -> bool:
    """Chỉ mục Open Beelden: thiếu/cũ -> thu tiếp tối đa OPENBEELDEN_PAGES_PER_RUN trang (một lần mỗi tiến trình, làm tiếp
    được). Vẫn trống -> báo to và trả False (làn Open Beelden rỗng)."""
    import hf_openbeelden as OB
    if "openbeelden" not in _OB_STEP:
        _OB_STEP.add("openbeelden")
        if not OB.fresh():
            try:
                st = OB.harvest(max_pages=RC.OPENBEELDEN_PAGES_PER_RUN)
                if not st.get("skipped"):
                    print(f"  · Open Beelden: thu thêm chỉ mục ({st.get('pages')} trang/{st.get('size') or '?'} bản ghi"
                          f"{', xong' if st.get('finished') else ', còn tiếp lần sau'})")
            except Exception as e:  # noqa: BLE001  mạng lỗi: dùng chỉ mục đang có
                import hf_evidence
                print(f"  ! Open Beelden: thu chỉ mục lỗi ({hf_evidence.scrub(str(e))[:80]})")
    if not OB.load_index():
        print("  !! Open Beelden: CHƯA có chỉ mục -> làn Open Beelden trống (chạy `hf_openbeelden.py harvest`)")
        return False
    return True


_OB_STEP: set = set()


def _pdvideo_openbeelden(profile: str, hold: float, used: set, channel: str, ctx: dict | None = None) -> dict | None:
    """Open Beelden (PO 04/12): tìm trên chỉ mục cục bộ (không mạng), đoạn ≤ PDVIDEO_CURATED_MAX_S như catalog tuyển tay.
    Cỡ thật lấy bằng ffprobe qua mạng trong `SC.guard("openbeelden:shared")` (lỗi mạng -> nguồn cạn; bản ghi hỏng -> ứng
    viên kế), tối đa OB_MAX_PROBES lần/beat. Ứng viên hỏng/nhỏ nhớ trong `ctx["rejected"]` để beat sau không thử lại."""
    import hf_pdvideo
    from tools.long import media_blocklist as MB, source_capacity as SC
    want = round(min(RC.PDVIDEO_CURATED_MAX_S, hold + 1), 1)
    if hold > RC.PDVIDEO_CURATED_MAX_S or not SC.ready("openbeelden") or not _ob_index_ready():
        return None
    rejected = (ctx if ctx is not None else {}).setdefault("rejected", set())
    probes = 0
    for q in RC.OPENBEELDEN_QUERIES.get(profile, ()):
        for r in hf_pdvideo.search(q, "ob", 20):
            if (not r.get("ok") or r["ref"] in used or r["ref"] in rejected or float(r.get("dur") or 0) < want
                    or MB.caption_blocked(f"{r.get('title', '')} {r.get('desc', '')}", channel, profile)):
                continue
            if probes >= OB_MAX_PROBES:
                return None
            probes += 1
            try:
                pr = SC.guard("openbeelden:shared", lambda ref=r["ref"]: _ob_probe(ref))
            except SC.SourceDown:
                raise
            except Exception:  # noqa: BLE001  bản ghi hỏng (ValueError: giấy phép/không file mở được): ứng viên kế
                rejected.add(r["ref"])
                continue
            if (int(pr.get("w") or 0) >= RC.CLIP_MIN_W and int(pr.get("h") or 0) >= RC.CLIP_MIN_H
                    and float(pr.get("dur") or r.get("dur") or 0) >= want):
                return {"kind": "pdvideo", "ref": r["ref"], "start": 0, "dur": want, "fit": "cover"}
            rejected.add(r["ref"])
    return None


def resolve_public(beat: dict, text: str, profile: str, via: str, used: set, ctx: dict | None = None) -> dict | None:
    """Ảnh/video công cộng cho beat; id trong thư viện chặn (library/media_blocklist.json) coi như đã dùng.
    `ctx` (Realiser): moving, hashes (dHash ảnh công cộng đã nhận), counts (số ảnh mỗi nguồn) cho nhánh online."""
    from tools.long import media_blocklist as MB
    channel = "bud" if profile.startswith("bud") else "fs"
    avoid = set(used) | MB.ids(channel, profile)
    curated = False
    if PUBLIC_RESOLVER is not None:
        spec = PUBLIC_RESOLVER(beat, text, profile, via, avoid)
    else:
        spec = _catalog(profile, beat.get("role", ""), via, avoid, float(beat.get("hold_s") or 0),
                        archival=bool((ctx or {}).get("archival")))
        curated = spec is not None
        if spec is None and ONLINE:
            spec = _public_online(beat, profile, via, avoid, text, ctx)
    if spec and (str(spec.get("ref") or spec.get("file")) in avoid or _spec_id(spec) in avoid
                 or MB.caption_blocked(" ".join(str(spec.get(k) or "") for k in ("title", "label", "file", "note")), channel, profile)):
        return None
    if spec and (ctx or {}).get("vibe") and "_vibe" not in spec and (curated or spec.get("kind") == "pdvideo"):
        # catalog tuyển tay và phim tư liệu online (PR 2): chấm, KHÔNG BAO GIỜ loại -> chỉ cảnh báo ghi vào spec. Phim chưa có
        # trong cache chỉ tải để chấm khi beat là khối ký ức / mở bài / enforce (shadow thường: không tải thêm)
        vc = ctx["vibe"]
        pull = bool(ctx.get("archival") or vc.get("opening") or vc.get("mode") == "enforce")
        vd = _vibe_gate(_vibe_file(spec, fetch_video=pull), beat, text, str(spec.get("query") or ""), ctx, curated=True)
        if vd and vd.get("v") == "warn":
            spec = {**spec, "_vibe": vd}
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


def fill_caps(sl: dict, profile: str) -> dict:
    """Trần lúc fill: trần đã ghi khi cân lại (hoặc trần profile). Thiếu trần `library` (cân lại không có nguồn kho) thì thêm
    RC.LIBRARY_CAP: ảnh kho chọn lúc fill (review #916) vẫn trong trần riêng của kho."""
    from tools.long import shotlist as S
    caps = dict((sl.get("rebalance") or {}).get("caps") or S.REBALANCE_CAPS.get(profile, S.REBALANCE_CAPS["fs"]))
    caps.setdefault("library", RC.LIBRARY_CAP.get(profile, RC.LIBRARY_CAP["fs"]))
    return caps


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
        self.ancient = ancient_ranges(row, self.profile)   # tập lai: reuse/hold/pano không vượt ranh truyện cổ/hiện đại
        self.beats = [b for b in sl.get("beats", []) if b.get("lines")]
        self.have = have_names(pid)
        self.starts = _line_starts(self.script)
        self.total = sum(float(b.get("hold_s") or 0) for b in self.beats) or 1.0
        self.caps = fill_caps(sl, self.profile)
        # thứ tự nguồn lúc cân lại (shotlist cũ không có khoá -> community_first như trước PO 18/12)
        self.priority = str((sl.get("rebalance") or {}).get("priority") or "community_first")
        self.cache: dict = {}
        self.box_of = _box_lookup(pid)
        self.prompts = beat_prompts(pid)
        self.late = False   # True ở lượt cuối của fill (mọi beat khác đã gắn): chỉ khi đó mới ghi `hold_move`
        self._lib = False   # bộ tìm ảnh kho: mở lười khi có beat nguồn library
        community = [v for v in (row.get("media") or {}).values()
                     if isinstance(v, dict) and v.get("kind") in ("museum", "commons", "pdvideo", "ext", "openverse")]
        self.public_used = {str(v.get("ref") or v.get("file")) for v in community} | {_spec_id(v) for v in community}
        self.public_used |= self._ledger_refs()   # asset cộng đồng đã dùng ở 40 tập gần cùng kênh (03/12)
        self.public_counts: dict[str, int] = {}
        for v in community:
            self.public_counts[_source_of(v)] = self.public_counts.get(_source_of(v), 0) + 1
        self.public_hashes: set | None = None   # dHash ảnh công cộng đã nhận; seed lười khi online
        self.public_rejected: set[str] = set()
        _DOWN.clear()
        self.secs: dict[str, float] = {}   # giây theo loại nguồn của shotlist: mọi lần đổi nguồn lúc gắn vẫn trong trần
        for b in self.beats:
            c = self.S._cat(b["source"])
            self.secs[c] = self.secs.get(c, 0.0) + float(b.get("hold_s") or 0)
        self.notes: list[str] = []

    def _ledger_refs(self) -> set[str]:
        try:
            if VISUAL_LEDGER_REFS is not None:
                return set(VISUAL_LEDGER_REFS(self.channel, self.pid, self.row.get("day")))
            from tools.long import visual_ledger as VL
            return VL.community_refs(self.channel, exclude=self.pid, day=self.row.get("day"))
        except Exception as e:  # noqa: BLE001  sổ cái hỏng không chặn fill
            print(f"  ! đọc sổ cái hình lỗi ({e}) -> không né asset cộng đồng giữa các tập")
            return set()

    def _seed_hashes(self) -> set:
        """dHash các ảnh công cộng đã có trong plan (chỉ khi online, qua cache của fetcher)."""
        if self.public_hashes is None:
            self.public_hashes = set()
            for v in (self.row.get("media") or {}).values():
                if isinstance(v, dict) and v.get("kind") in ("museum", "commons", "ext", "openverse"):
                    path = _prefetch(v)
                    if path is not None and Path(path).is_file():
                        try:
                            self.public_hashes.add(_dhash(path))
                        except Exception:  # noqa: BLE001
                            pass
        return self.public_hashes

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
        ctx.box_of = self.box_of
        ctx.prompts = self.prompts
        ctx.ancient = self.ancient
        ctx.bible_props = [str(p) for p in (self.sl.get("bible") or {}).get("props") or []]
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

    def _library(self, b: dict, line: int, preset: dict | None) -> dict | None:
        """`library/image`: gắn ĐÚNG ảnh kho rebalance đã chọn (`asset`), nếu nó còn hợp lệ (còn trong kho + trên máy, chưa
        lên kênh trong hạn, không bị chặn), chưa gắn ở câu khác của tập, pHash không gần ảnh đã có của tập, dHash ±3 câu.
        Ảnh chỉ còn trên kho xa: tải về cache lúc gắn (`Library.fetch`); kho xa lỗi -> bỏ ảnh, đi tiếp bảng thay thế. Chép vào ai_media/<key>/lib_<asset_id>.<ext> (luật bridge: media local phải nằm trong ai_media/ hoặc grokbot/)."""
        aid = str((preset or {}).get("asset") or "")
        if not aid or self.starts.get(line, 0) < RC.OPENING_S:
            return None
        from tools.long import asset_library as AL
        if self._lib is False:
            self._lib = library_for(self.pid, self.profile, self.row.get("ancient_lines"))
        lib = self._lib
        c = lib.get(aid) if lib is not None else None
        if c is None:
            self.notes.append(f"beat {b['b']}: ảnh kho {aid} không còn hợp lệ -> đi tiếp bảng thay thế")
            return None
        placed = [str(x.get("asset_id")) for m in (self.row.get("media") or {}).values() if isinstance(m, dict)
                  for x in shots(m) if x.get("asset_id")]
        if placed.count(aid) >= RC.LIBRARY_MAX_PER_EPISODE:
            return None
        # ảnh kho khác đã gắn trong tập (kể cả gắn ở beat trước trong CHÍNH lượt fill này, cách xa hơn ±3 câu của dHash)
        others = [lib.asset_hash(a) for a in sorted(set(placed) - {aid})]
        h = lib.record_hash(c)
        if AL._near(h, lib.episode_hashes(), RC.LIBRARY_PHASH_NEAR) or AL._near(h, others, RC.LIBRARY_PHASH_NEAR):
            self.notes.append(f"beat {b['b']}: ảnh kho {aid} gần giống ảnh đã có của tập -> đi tiếp bảng thay thế")
            return None
        src = lib.fetch(c)   # ảnh chỉ còn trên kho xa: tải về cache (so sha256) lúc gắn
        if src is None:
            self.notes.append(f"beat {b['b']}: ảnh kho {aid} không tải được từ kho xa -> đi tiếp bảng thay thế")
            return None
        if not dhash_clear(self.row, line, src, self.cache):
            self.notes.append(f"beat {b['b']}: ảnh kho {aid} gần giống ảnh đã có của tập -> đi tiếp bảng thay thế")
            return None
        try:
            rel = AL.place(ROOT, self.pid, aid, src) if PLACE_LIBRARY else AL.placed_rel(self.pid, aid, src)
        except (ValueError, OSError) as e:   # id/đích không an toàn (symlink, ngoài repo) hoặc chép hỏng: không gắn
            self.notes.append(f"beat {b['b']}: không chép được ảnh kho {aid} ({e}) -> đi tiếp bảng thay thế")
            return None
        # không ghi layout/cine: ảnh kho là ảnh trọn khung mới với tập này -> bridge xoay layout + cam như ảnh AI của beat
        return {"kind": "local", "path": rel, "asset_id": aid}

    def _library_pick(self, b: dict, line: int) -> dict | None:
        """Ảnh kho cho beat chưa được rebalance chọn ảnh (beat tư liệu trước trượt tư liệu, PO 18/12): `Library.pick` như
        rebalance, bỏ ảnh đã gắn trong tập. -> {"asset": id} | None."""
        if self.starts.get(line, 0) < RC.OPENING_S or b["role"] not in RC.LIBRARY_ROLES:
            return None
        if self._lib is False:
            self._lib = library_for(self.pid, self.profile, self.row.get("ancient_lines"))
        if self._lib is None:
            return None
        taken = frozenset(str(x.get("asset_id")) for m in (self.row.get("media") or {}).values() if isinstance(m, dict)
                          for x in shots(m) if x.get("asset_id"))
        text = " ".join(self.script[n - 1] for n in b["lines"] if 0 < n <= len(self.script))
        try:
            hit = self._lib.pick(b, text, self.prompts.get(self.S.beat_image(b), ""), taken)
        except Exception as e:  # noqa: BLE001  kho lỗi không chặn fill
            self.notes.append(f"beat {b['b']}: tra kho lỗi ({e}) -> b-roll")
            return None
        return {"asset": str(hit["asset"])} if hit and hit.get("asset") else None

    def _same_world(self, a, line: int) -> bool:
        """Câu `a` (chủ ảnh đang giữ) và câu `line` cùng phía ranh `ancient_lines`; tập thường / không có chủ -> True."""
        if not self.ancient or a is None:
            return True
        inside = lambda n: any(x <= int(n) <= z for x, z in self.ancient)  # noqa: E731
        return inside(a) == inside(line)

    def _hold_move(self, b: dict, line: int) -> bool:
        """`reuse/hold_move`: ảnh AI gốc của beat liền trước giữ qua beat này, máy đẩy qua các nấc zoom có dừng theo câu
        (`pan.stops` — bridge giữ ảnh tới câu của nấc cuối). Ghi `pan` + `hold_move` lên media của beat trước; không được
        (beat trước không phải ảnh AI gốc đã gắn, có lock/cuts/pan/cine tay, layout depth, quá HOLD_MOVE_MAX_S, câu không
        được ảnh đó giữ tới) -> False, fill đi tiếp bảng thay thế."""
        media = self.row.setdefault("media", {})
        i = next((k for k, x in enumerate(self.beats) if x["b"] == b["b"]), 0)
        prev = self.beats[i - 1] if i > 0 else None
        if (not self.late or RC.HOLD_MOVE_MAX_S <= 0 or not prev or prev.get("role") == "CHAPTER" or prev.get("source") != "ai"
                or prev.get("motion") or prev.get("via") in RC.HOLD_VIAS
                or float(prev.get("hold_s") or 0) + float(b.get("hold_s") or 0) > RC.HOLD_MOVE_MAX_S
                or not self._same_world(prev["lines"][0], line)):
            return False
        own = prev["lines"][0]
        spec = media.get(str(own))
        if self.starts.get(own, 0) < RC.OPENING_S or not (
                isinstance(spec, dict) and spec.get("kind") == "local" and Path(str(spec.get("path", ""))).stem == self.S.beat_image(prev)
                and (ROOT / str(spec["path"])).is_file() and not spec.get("lock") and not spec.get("cuts") and not spec.get("shots")
                and spec.get("layout") in (None, "", "full")):
            return False
        mine = spec.get("hold_move") == b["b"]
        if not mine and (spec.get("pan") or spec.get("cine") or spec.get("hold") is False or spec.get("hold_move")):
            return False
        stale = media.pop(str(line), None)   # ảnh theo câu cũ ở câu đầu beat (fill đã loại câu được bảo vệ trước khi gọi)
        owner = hold_owner(self.row)
        if owner.get(line) != own:
            if stale is not None:
                media[str(line)] = stale
            return False
        last = max((n for n in b["lines"] if owner.get(n) == own), default=line)
        z0, z1, z2 = RC.HOLD_MOVE_ZOOMS
        stops = [{"line": own, "x": .5, "zoom": z0}, {"line": line, "x": .5, "zoom": z1}]
        if last > line:
            stops.append({"line": last, "x": .5, "zoom": z2, "at": "end"})
        before = {k: spec.get(k) for k in ("layout", "hold_move", "pan")}
        tr = spec.get("transition_in")
        spec.update(layout="full", hold_move=b["b"],
                    pan={"axis": "h", "dir": "ltr", "stops": stops, "end_x": .5, "end_zoom": z2, "ease": "inOut",
                         "transition_in": tr if tr in ("cut", "flash_white", "dip_black", "whip", "match_dissolve") else "cut"})
        if hold_owner(self.row).get(line) != own:   # pan làm hỏng nhịp giữ (quá PAN_HOLD_MAX_S...): trả lại như cũ
            for k, v in before.items():
                spec.pop(k, None) if v is None else spec.__setitem__(k, v)
            if stale is not None:
                media[str(line)] = stale
            return False
        return True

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
        from tools.long_media_mix import beat_query, broll_query
        if self.profile == "bud_ancient" and b["role"] in ("CHAR", "INSERT"):
            return None
        text = " ".join(self.script[n - 1] for n in b["lines"] if 0 < n <= len(self.script))
        bible = self.sl.get("bible") or {}
        # PO 18/12 bước 3: b-roll CHUNG hợp cảm xúc câu (trời/mây/sao, thiên nhiên, sinh vật, làng/phố) trước truy vấn theo vai
        q = (broll_query(text, b, bible, self.channel) if self.priority == "archival_first" else None) \
            or beat_query(text, b, bible, self.channel)
        if not q:
            return None
        kind = "video" if via == "video" else "image"
        spec = {"kind": kind, "provider": "pexels", "query": q, "mix_auto": True, "layout": "full", "hold": True}
        if kind == "image" and self._moving(line, b):
            spec["cine"] = {"cam": RC.REUSE_CAMS[int(b["b"]) % len(RC.REUSE_CAMS)]}
        return spec

    def _public(self, b: dict, line: int, via: str) -> dict | None:
        text = " ".join(self.script[n - 1] for n in b["lines"] if 0 < n <= len(self.script))
        ctx = None
        if ONLINE and PUBLIC_RESOLVER is None and via != "pdvideo":
            ctx = {"moving": self._moving(line, b), "hashes": self._seed_hashes(), "counts": self.public_counts,
                   "rejected": self.public_rejected}
            if look_of(self.sl):
                ctx["look"] = True
        elif ONLINE and PUBLIC_RESOLVER is None:   # pdvideo: chỉ cần nhớ ứng viên hỏng/nhỏ giữa các beat (Open Beelden)
            ctx = {"rejected": self.public_rejected}
        vc = _vibe_ctx(self.sl, self.starts.get(line, 0) < RC.OPENING_S, self.pid)
        if vc or b.get("memory"):   # look PR 2: lọc vibe; beat khối ký ức xếp ứng viên tư liệu (năm < 1960) lên trước
            ctx = ctx if ctx is not None else {}
            if vc:
                ctx["vibe"] = {**vc, "line": line}
            if b.get("memory"):
                ctx["archival"] = True
        spec = resolve_public(b, text, self.profile, via, self.public_used, ctx)
        if spec and look_of(self.sl) and self.starts.get(line, 0) < RC.OPENING_S:
            spec = self._look_opening(b, line, via, text, spec, ctx)
        if not spec:
            return None
        if via == "pdvideo" and spec.get("kind") != "pdvideo":
            return None
        spec = dict(spec)
        tall = bool(spec.pop("_tall", False))
        hint = spec.pop("_hint", None)
        vd = spec.pop("_vibe", None)
        if vd:   # §2.2: chỉ ghi khi warn (cổng look_vibe đọc)
            spec["vibe"] = _vibe_mark(vd)
        if hint and look_of(self.sl) and not spec.get("look_hint"):   # look: chú thích + truy vấn để nhận ảnh Phật (gentle)
            spec["look_hint"] = str(hint)[:200]
        self.public_used |= {str(spec.get("ref") or spec.get("file")), _spec_id(spec)}
        src = _source_of(spec)
        self.public_counts[src] = self.public_counts.get(src, 0) + 1
        if tall:   # ảnh dọc: không ghi layout/cine -> bridge tự chọn `pinned` (motion_layout(tall=True))
            return spec
        spec = {**spec, "layout": "full"}
        if spec.get("kind") != "pdvideo":
            spec["cine"] = {"cam": RC.REUSE_CAMS[int(b["b"]) % len(RC.REUSE_CAMS)]}
        return spec

    def _look_opening(self, b: dict, line: int, via: str, text: str, spec: dict, ctx: dict | None) -> dict | None:
        """0–40 s khi tập bật look: ứng viên đen trắng / phim < 720 dòng bị loại, thử ứng viên kế (tối đa LOOK_OPENING_RETRIES)."""
        avoid = set(self.public_used)
        for _ in range(RC.LOOK_OPENING_RETRIES):
            why = _opening_reject(spec)
            if not why:
                return spec
            ref = str(spec.get("ref") or spec.get("file"))
            self.notes.append(f"câu {line}: {_spec_id(spec)} {why} -> không mở bài (look)")
            avoid |= {ref, _spec_id(spec)}
            self.public_rejected.add(ref)
            spec = resolve_public(b, text, self.profile, via, avoid, ctx)
            if not spec:
                return None
        return None if _opening_reject(spec) else spec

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

    def options(self, b: dict, start_after: tuple | None = None, skip_current: bool = False) -> list[tuple[str, str]]:
        """`skip_current`: nguồn hiện tại vừa trượt (beat tư liệu trước không có tư liệu hợp) -> không thử lại; archival_first
        thì kho `library` (ảnh AI đã soát) đứng trước b-roll cho vai RC.LIBRARY_ROLES."""
        motif = bool(b.get("motif"))
        chain = self.S.fill_options(b["role"], self.priority, motif) + list(self.S.final_chain(self.priority))
        cur = (b.get("source"), b.get("via"))
        if skip_current:
            lib = ([self.S.LIBRARY_OPTION] if self.priority == "archival_first" and b["role"] in RC.LIBRARY_ROLES else [])
            return list(dict.fromkeys(o for o in lib + chain if o != cur))
        if cur in chain:
            chain = chain[chain.index(cur):]
        elif cur[0] in ("reuse", "public", "hf", "pexels", "library"):
            if not (self.priority == "archival_first" and cur[0] == "reuse" and not reuse_allowed(b["role"], cur[1], motif)):
                chain = [cur] + chain   # archival_first: reuse crop cũ (không phải mô-típ) không được gắn lại
        if start_after in chain:
            chain = chain[chain.index(start_after) + 1:]
        return list(dict.fromkeys(chain))

    def realise(self, b: dict, line: int | None = None, start_after: tuple | None = None,
                only: tuple | None = None, skip_current: bool = False) -> tuple[str, str] | None:
        """Gắn beat ở câu `line` (mặc định câu đầu). `only`: chỉ thử các nguồn này (cộng đồng trước). `skip_current`: bỏ nguồn
        hiện tại vừa trượt (xem `options`). -> (source, via) | None."""
        line = line or b["lines"][0]
        media = self.row.setdefault("media", {})
        opts = self.options(b, start_after, skip_current=skip_current)
        if only is not None:
            pool = RC.community_first(self.profile, b["role"]) + list(RC.ARCHIVAL_FIRST.get(b["role"], []))
            opts = [(b.get("source"), b.get("via"))] + [o for o in pool if o[0] in only]
            opts = [o for o in dict.fromkeys(opts) if o[0] in only]
            if self.starts.get(line, 0) < RC.OPENING_S:   # 0–40 s: chỉ nguồn cộng đồng có chuyển động thật
                opts = [o for o in opts if o in RC.COMMUNITY_OPENING]
        for src, via in opts:
            if not self.fits(b, src):   # đổi nguồn lúc gắn cũng không được vượt trần loại
                continue
            preset = b if (src, via) == (b.get("source"), b.get("via")) else None
            spec = None
            if src == "reuse" and via == "hold":
                if (line == b["lines"][0] and line not in set(bare_lines(self.row))
                        and self._same_world(hold_owner(self.row).get(line), line)):
                    self.moved(b, src)
                    return src, via
                continue
            if src == "reuse" and via == "hold_move":
                if line == b["lines"][0] and self._hold_move(b, line):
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
            elif src == "library":
                spec = self._library(b, line, preset if (preset or {}).get("asset") else self._library_pick(b, line))
                if spec and spec.get("asset_id") and not b.get("asset"):
                    b["asset"] = str(spec["asset_id"])   # beat nhận ảnh kho lúc fill: rebalance sau giữ đúng ảnh này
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


# ---------------- look: thống nhất tông (thiết kế 04/12 §2, §4, PR 1) ----------------
# Chỉ chạy khi shotlist có `look.tone` (bật bằng `media_plan.py look <id> --on`); không có thì mọi đường code như cũ.
MEASURE = None       # test: callable(Path) -> dict | None (thay hf_tone.measure)
TONE_ENSURE = None   # test: callable(Path, tone_id, mode, source) -> Path | None (thay hf_tone.ensure)
_TONE_KINDS = ("local", "museum", "commons", "ext", "openverse", "pdvideo")


def look_of(sl: dict | None) -> dict | None:
    lk = (sl or {}).get("look")
    return lk if isinstance(lk, dict) and lk.get("tone") else None


def tone_eligible(spec) -> bool:
    """Media được thống nhất tông (bảng §4.2): AI local, bảo tàng/Commons/ext/Openverse, pdvideo, stock `provider: pexels`.
    Không: `kind: asset` (màu là thông tin), `treatment` viết tay, `tone: false` (lối thoát của Lead)."""
    if not isinstance(spec, dict) or spec.get("tone") is False or str(spec.get("treatment") or "").strip():
        return False
    kind = str(spec.get("kind") or "video").lower()
    if kind in RC.LOOK_TONE_SKIP_KINDS:
        return False
    if kind == "local":
        return bool(spec.get("path"))
    return kind in _TONE_KINDS or (spec.get("provider") == "pexels" and kind in ("image", "video"))


def tone_source(spec: dict) -> str:
    """Nguồn cho hf_tone (làm mềm chỉ stock; tư liệu được nhuộm): pexels/pixabay/coverr, museum, commons, pdvideo, local..."""
    import hf_tone
    return hf_tone.spec_source(spec)


def _cache_file(spec: dict) -> Path | None:
    """File gốc trong cache của fetcher (không mạng); chưa tải -> None."""
    kind = spec.get("kind")
    try:
        if kind == "museum":
            import hf_museum
            safe = re.sub(r"[^\w]+", "_", str(spec.get("ref") or ""))
            p = hf_museum.CACHE / f"{safe}.jpg"
        elif kind == "commons":
            import hf_commons
            safe = re.sub(r"[^\w.-]+", "_", str(spec.get("file") or "").replace("File:", ""))[:120]
            p = hf_commons.CACHE / (Path(safe).stem + (f"_p{int(spec['page'])}" if spec.get("page") else "") + ".jpg")
        elif kind == "openverse":
            import hf_openverse
            p = hf_openverse.CACHE / f"{str(spec.get('ref') or '').split(':', 1)[-1].strip()}.jpg"
        elif kind == "ext":
            import hf_extmedia
            safe = re.sub(r"[^\w-]+", "_", str(spec.get("ref") or ""))
            p = hf_extmedia.CACHE / f"{safe}.jpg"
        elif kind == "pdvideo":
            import hf_pdvideo
            s, d = hf_pdvideo.clip_window(spec.get("start", 0), spec.get("dur", 15))
            p = hf_pdvideo.cache_paths(str(spec.get("ref") or ""), s, d, (spec.get("fit") or "cover").lower())[0]
        else:
            return None
    except Exception:  # noqa: BLE001
        return None
    return p if p.is_file() else None


def media_file(spec: dict, fetch: bool = False, upscaled: bool = True, fetch_video: bool = False) -> Path | None:
    """File mà bridge sẽ chỉnh tông cho spec này (bản phóng 2× nếu spec có `upscale`); chưa có trên đĩa -> None.
    `fetch=True` (fill --online): ảnh cộng đồng chưa có thì tải thử bằng đúng fetch của bridge. `fetch_video` (look PR 2,
    tập bật vibe): phim tư liệu pdvideo cũng tải + cắt ngay lúc fill (cache của hf_pdvideo) để đo đen trắng / chấm vibe."""
    if not isinstance(spec, dict):
        return None
    kind = spec.get("kind")
    if kind == "local":
        p = Path(str(spec.get("path") or ""))
        p = p if p.is_absolute() else ROOT / p
        return p if p.is_file() else None
    if spec.get("provider") == "pexels":
        p = Path(str(spec.get("stock_path") or ""))
        return p if spec.get("stock_path") and p.is_file() else None
    p = _cache_file(spec)
    if p is None and fetch and kind in ("museum", "commons", "ext", "openverse"):
        p = _prefetch(spec)
    if p is None and fetch and fetch_video and kind == "pdvideo":
        p = _pdvideo_fetch(spec)
    if p is not None and upscaled and spec.get("upscale"):
        try:
            import hf_upscale
            p = hf_upscale.ready_upscaled(p) or p
        except Exception:  # noqa: BLE001
            pass
    return p


def _measure(path: Path | None, tone_id: str | None = None) -> dict | None:
    if path is None:
        return None
    if MEASURE is not None:
        return MEASURE(Path(path))
    import hf_tone
    try:
        prof = hf_tone.profile(tone_id) if tone_id else None
    except ValueError:
        prof = None
    return hf_tone.measure(Path(path), prof)


def _tone_shots(row: dict) -> list[tuple[int, dict]]:
    """[(câu, shot)] theo thứ tự câu: spec + từng cut."""
    out = []
    for k, spec in sorted(((int(k), v) for k, v in (row.get("media") or {}).items() if str(k).isdigit()), key=lambda kv: kv[0]):
        if isinstance(spec, dict):
            out += [(k, s) for s in shots(spec)]
    return out


def stamp_tone(row: dict, sl: dict) -> bool:
    """Đóng dấu `tone: <id>` cho mọi media đủ điều kiện (§4.2). Idempotent; chỉ ghi khi khác; không đè `tone: false`."""
    lk = look_of(sl)
    if not lk:
        return False
    changed = False
    for _, s in _tone_shots(row):
        if tone_eligible(s) and s.get("tone") != lk["tone"]:
            s["tone"] = lk["tone"]
            changed = True
    return changed


def _beat_index(sl: dict) -> dict[int, dict]:
    return {n: b for b in sl.get("beats", []) if b.get("lines") for n in b["lines"]}


def buddha_match(text: str) -> bool:
    """Tên/tiêu đề/prompt/lời có nói tới Phật, Bồ Tát, La Hán... (RC.LOOK_BUDDHA_RE trên chuỗi bỏ dấu, ranh giới từ; "phật"
    trên chuỗi còn dấu để không nhầm "phát triển", "hình phạt")."""
    import unicodedata
    from tools.long.shotlist import fold
    raw = unicodedata.normalize("NFC", str(text or "")).lower()
    words = re.sub(r"[\W_]+", " ", fold(raw))
    return bool(re.search(RC.LOOK_BUDDHA_RE, words) or re.search(RC.LOOK_BUDDHA_RAW_RE, re.sub(r"[_\-.]+", " ", raw)))


def asset_text(spec: dict, fetch: bool = False) -> str:
    """Chữ nhận diện của asset: khoá trong spec (title, label, file, ref, query, look_hint) + sidecar của fetcher (tiêu đề,
    mô tả, ghi công, evidence) + sidecar stock (`.source.json`)."""
    parts = [str(spec.get(k) or "") for k in ("title", "label", "file", "ref", "query", "look_hint", "path")]
    src = spec.get("stock_source") or {}
    parts += [str(src.get(k) or "") for k in ("alt", "title", "query", "tags")]
    f = media_file(spec, fetch=fetch, upscaled=False) if spec.get("kind") != "local" else None   # sidecar nằm cạnh file gốc
    for side in ([f.with_suffix(".json"), f.with_name(f.stem + ".source.json")] if f is not None else []):
        try:
            d = json.loads(side.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        ev = d.get("evidence") if isinstance(d.get("evidence"), dict) else {}
        parts += [str(x or "") for x in (d.get("title"), d.get("desc"), d.get("caption"), d.get("credit"), d.get("query"),
                                         d.get("alt"), ev.get("title"), ev.get("description"))]
    return " ".join(p for p in parts if p)


def _gentle(spec: dict, role: str, profile: str, text: str, fetch: bool = False, clip: bool = False) -> bool:
    """gentle (PO 04/12): (a) BUD: hiện vật bảo tàng vai CHAR/INSERT/SYMBOL; (b) MỌI kênh: ảnh Phật/Bồ Tát -- nhận theo chữ
    của asset, hoặc (ảnh AI vai CHAR/INSERT/SYMBOL/ESTAB) lời beat nói tới Phật. Không dùng prompt AI: prompt mang câu
    thế giới của bible ("in the Buddha's time") nên ảnh nào cũng khớp (pilot 04/12: 11/11 ảnh AI BUD)."""
    from tools.long.shotlist import fold
    if spec.get("buddha_clip"):   # PR 2: CLIP đã nhận là ảnh Phật -> gentle VĨNH VIỄN (không cần mô hình); chỉ người sửa tay gỡ
        return True
    if spec.get("kind") in RC.LOOK_GENTLE_KINDS and role in RC.LOOK_GENTLE.get(profile, ()):
        return True
    if buddha_match(asset_text(spec, fetch)):
        return True
    if spec.get("kind") == "local":
        if role in RC.LOOK_BUDDHA_TEXT_ROLES and (re.search(RC.LOOK_BUDDHA_TEXT_RE, re.sub(r"[\W_]+", " ", fold(text)))
                                                   or re.search(RC.LOOK_BUDDHA_RAW_RE, unicodedata.normalize("NFC", str(text or "")).lower())):
            return True
    # look PR 2: CLIP nhận ảnh Phật -> THÊM gentle (không bao giờ bỏ gentle mà luật chữ ở trên đã cho)
    return bool(clip and _buddha_clip(spec, fetch))


def gentle_flags(row: dict, sl: dict, fetch: bool = False, clip: bool = False) -> dict[int, bool]:
    """{id(shot): gentle} cho mọi shot media (dùng chung cho assign_tone_modes và cổng look_gentle). `clip` (assign_tone_modes
    khi tập bật vibe): thêm phép thử CLIP ảnh Phật; cổng không dùng mô hình (clip=False)."""
    lk = look_of(sl) or {}
    profile = lk.get("profile") or _profile(row, sl)
    script = [str(x) for x in row.get("script") or []]
    beat_of = _beat_index(sl)
    out = {}
    for line, s in _tone_shots(row):
        b = beat_of.get(line) or {}
        role = str(s.get("role") or b.get("role") or "")
        text = " ".join(script[n - 1] for n in (b.get("lines") or [line]) if 0 < n <= len(script))
        out[id(s)] = _gentle(s, role, profile, text, fetch, clip=clip and isinstance(s.get("tone"), str))
    return out


def assign_tone_modes(row: dict, sl: dict, fetch: bool = False) -> tuple[bool, bool]:
    """`tone_mode` cho media đã đóng dấu (§4.3, §4.5 bước B): gentle (BUD tượng/hiện vật), memory (khối 2–3 shot tư liệu
    đen trắng liền nhau, cùng chương, sau 0–40 s, ≤ 1 khối / 10 phút, cách nhau ≥ 180 s), sepia (tư liệu đen trắng lẻ),
    còn lại std (không ghi khoá). Khối do đạo diễn chọn (`sl.look.memory`, PR 2) xét trước; không đủ 2 shot -> `failed`.
    -> (plan đổi, shotlist đổi)."""
    lk = look_of(sl)
    if not lk:
        return False, False
    from tools.long.shotlist import est_duration
    tone_id = lk["tone"]
    script = [str(x) for x in row.get("script") or []]
    starts = _line_starts(script)
    total = sum(est_duration(t) for t in script)
    chap = chapter_of(row)
    vis_lines = {int(k) for k in (row.get("visuals") or {}) if str(k).isdigit()} | visual_covered(row)
    vib = bool(vibe_of(sl))   # look PR 2: CLIP ảnh Phật -> gentle; phim tư liệu của khối ký ức tải lúc fill để đo đen trắng
    mem_lines = {n for g in lk.get("memory") or [] for b in sl.get("beats", []) if b.get("b") in set(g.get("beats") or [])
                 for n in b.get("lines") or []} if vib else set()
    sticky = sum(1 for _, s in _tone_shots(row) if s.get("buddha_clip"))
    flags = gentle_flags(row, sl, fetch, clip=vib)
    sticky_changed = sum(1 for _, s in _tone_shots(row) if s.get("buddha_clip")) != sticky
    entries = []   # [(câu, shot, mono, gentle)] mọi shot media theo thứ tự (shot không tone vẫn cắt dãy liền nhau)
    for line, s in _tone_shots(row):
        toned = isinstance(s.get("tone"), str)
        gentle = toned and flags.get(id(s), False)
        mono = False
        if toned and s.get("kind") in RC.LOOK_ARCHIVAL_KINDS:
            st = _measure(media_file(s, fetch=fetch, fetch_video=line in mem_lines), tone_id)
            mono = bool(st and st.get("mono"))
        entries.append((line, s, mono, gentle))
    opening = lambda line: starts.get(line, 0.0) < RC.OPENING_S  # noqa: E731

    def adjacent(i: int, j: int) -> bool:
        (a, *_), (c, *_) = entries[i], entries[j]
        return chap.get(a) == chap.get(c) and not any(a < v < c for v in vis_lines)

    def ok(i: int) -> bool:
        _, s, mono, gentle = entries[i]
        return mono and not gentle and isinstance(s.get("tone"), str) and not opening(entries[i][0])

    def runs(idx: list[int]) -> list[list[int]]:
        out, cur = [], []
        for i in idx:
            if ok(i) and cur and cur[-1] == i - 1 and adjacent(cur[-1], i):
                cur.append(i)
            elif ok(i):
                if len(cur) >= RC.MEMORY_BLOCK_MIN:
                    out.append(cur)
                cur = [i]
            else:
                if len(cur) >= RC.MEMORY_BLOCK_MIN:
                    out.append(cur)
                cur = []
        if len(cur) >= RC.MEMORY_BLOCK_MIN:
            out.append(cur)
        return out

    limit = max(1, int(total // RC.MEMORY_SECONDS_PER_BLOCK))
    blocks: list[tuple[int, list[int]]] = []   # (id, chỉ số entries)

    def t0(i: int) -> float:
        return starts.get(entries[i][0], 0.0)

    def fits(cand: list[int]) -> bool:
        if len(blocks) >= limit:
            return False
        for _, blk in blocks:
            if blk[0] <= cand[-1] and cand[0] <= blk[-1]:
                return False
            if min(abs(t0(cand[0]) - t0(blk[-1])), abs(t0(blk[0]) - t0(cand[-1]))) < RC.MEMORY_MIN_GAP_S:
                return False
        return True

    sl_changed = False
    for grp in lk.get("memory") or []:   # khối do đạo diễn chọn (PR 2 ghi): dãy mono dài nhất trong nhóm
        lines = {n for b in sl.get("beats", []) if b.get("b") in set(grp.get("beats") or []) for n in b.get("lines") or []}
        idx = [i for i, e in enumerate(entries) if e[0] in lines]
        best = max(runs(idx), key=len, default=[])[:RC.MEMORY_BLOCK_MAX]
        failed = not (len(best) >= RC.MEMORY_BLOCK_MIN and fits(best))
        if failed:
            best = []
        else:
            blocks.append((int(grp["id"]) if grp.get("id") is not None else len(blocks) + 1, best))
        if failed and not grp.get("failed"):
            grp["failed"] = True; sl_changed = True
        elif not failed and "failed" in grp:
            grp.pop("failed"); sl_changed = True
    next_id = max([bid for bid, _ in blocks] + [int(g.get("id") or 0) for g in lk.get("memory") or []] + [0]) + 1
    taken = {i for _, blk in blocks for i in blk}
    for run in runs([i for i in range(len(entries)) if i not in taken]):   # khối "tình cờ" (đạo diễn không chọn)
        while len(run) >= RC.MEMORY_BLOCK_MIN:
            cand = run[:RC.MEMORY_BLOCK_MAX]   # dãy dài hơn 3: 3 shot đầu là khối, phần dư xét lại (dư 1 -> sepia)
            if fits(cand):
                blocks.append((next_id, cand)); next_id += 1
            run = run[len(cand):]
    in_block = {i: (bid, pos, len(blk)) for bid, blk in blocks for pos, i in enumerate(blk)}
    changed = sticky_changed
    for i, (line, s, mono, gentle) in enumerate(entries):
        if not isinstance(s.get("tone"), str):
            continue
        mem = None
        if i in in_block:
            mode = "memory"
            bid, pos, n = in_block[i]
            mem = {"id": bid, "pos": pos, "n": n}
        elif gentle:
            mode = "gentle"
        elif mono and not opening(line):
            mode = "sepia"
        else:
            mode = "std"
            if mono:
                print(f"  ! look: câu {line} tư liệu đen trắng trong 0–40 s -> để std (nên thay media có màu)")
        if (s.get("tone_mode") or "std") != mode:
            if mode == "std":
                s.pop("tone_mode", None)
            else:
                s["tone_mode"] = mode
            changed = True
        if s.get("memory") != mem:
            if mem is None:
                s.pop("memory", None)
            else:
                s["memory"] = mem
            changed = True
        if mem and mem["pos"] == 0 and s.get("kind") == "pdvideo" and not s.get("tag"):
            s["tag"] = "TƯ LIỆU"   # nhãn nhận diện sẵn có của bridge (`media.tag`), không phải credit
            changed = True
    return changed, sl_changed


def ensure_tone(row: dict, sl: dict, fetch: bool = False) -> dict[str, int]:
    """Tính sẵn bản dẫn xuất cho mọi media đã đóng dấu mà file đã có trên đĩa (lúc render chỉ còn tra cache)."""
    lk = look_of(sl)
    n = {"ok": 0, "fail": 0, "chua_co_file": 0}
    if not lk:
        return n
    todo = [(line, s) for line, s in _tone_shots(row) if isinstance(s.get("tone"), str)]
    for k, (line, s) in enumerate(todo, 1):
        f = media_file(s, fetch=fetch)
        if f is None:
            n["chua_co_file"] += 1
            continue
        mode = s.get("tone_mode") or "std"
        if TONE_ENSURE is not None:
            out = TONE_ENSURE(f, s["tone"], mode, tone_source(s))
        else:
            import hf_tone
            out = hf_tone.ensure(f, s["tone"], mode=mode, source=tone_source(s))
        n["ok" if out else "fail"] += 1
        if k % 25 == 0 or k == len(todo):
            print(f"  · tone {k}/{len(todo)} (đạt {n['ok']}, lỗi {n['fail']}, chưa có file {n['chua_co_file']})")
    return n


def _opening_reject(spec: dict) -> str | None:
    """0–40 s khi có look (§4.5): tư liệu đen trắng không mở bài; phim tư liệu < OPENING_ARCHIVAL_MIN_H dòng gốc không mở bài."""
    if spec.get("kind") == "pdvideo":
        h = spec.get("source_h")
        if h is None:
            f = _cache_file(spec)
            if f is not None:
                try:
                    h = json.loads(f.with_suffix(".json").read_text(encoding="utf-8")).get("source_h")
                except (OSError, ValueError):
                    h = None
        if h and int(h) < RC.OPENING_ARCHIVAL_MIN_H:
            return f"phim gốc {h} dòng < {RC.OPENING_ARCHIVAL_MIN_H}"
    if spec.get("kind") in RC.LOOK_ARCHIVAL_KINDS:
        st = _measure(media_file(spec, fetch=ONLINE))
        if st and st.get("mono"):
            return "đen trắng"
    return None


# ---------------- look PR 2: lọc vibe (CLIP, thiết kế 04/12 §3) ----------------
def vibe_of(sl: dict | None) -> dict | None:
    """look có lớp vibe (`look.vibe` là id) -> look; không -> None (mọi đường PR 2 không chạy: như PR 1)."""
    lk = look_of(sl)
    return lk if lk and isinstance(lk.get("vibe"), str) and lk["vibe"] else None


def _vibe_ctx(sl: dict | None, opening: bool = False, pid: str = "") -> dict | None:
    lk = vibe_of(sl)
    if not lk:
        return None
    return {"id": lk["vibe"], "mode": lk.get("vibe_mode") or "shadow", "opening": bool(opening), "pid": pid,
            "world_en": str(((sl or {}).get("bible") or {}).get("world_en") or "")}


def _pdvideo_fetch(spec: dict) -> Path | None:
    try:
        import hf_pdvideo
        path, _ = hf_pdvideo.fetch(str(spec.get("ref") or ""), spec.get("start", 0), spec.get("dur", 15),
                                   (spec.get("fit") or "cover").lower())
        return Path(path)
    except Exception as e:  # noqa: BLE001
        import hf_evidence
        print(f"  ! tải phim {_spec_id(spec)} lỗi ({hf_evidence.scrub(str(e))[:80]})")
        return None


def _vibe_file(spec: dict, fetch_video: bool = False) -> Path | None:
    """File gốc để chấm vibe (ảnh: không lấy bản phóng; pdvideo: cache, hoặc cắt đoạn khi online + `fetch_video`)."""
    try:
        return media_file(spec, fetch=ONLINE, upscaled=False, fetch_video=fetch_video)
    except Exception:  # noqa: BLE001
        return None


def _vibe_gate(path, beat: dict, text: str, q: str, ctx: dict | None, curated: bool = False) -> dict | None:
    """Phán quyết vibe cho một ứng viên (§3.3–3.5). `ctx["vibe"]` = {id, mode, opening, pid, world_en}; không có / vai không
    chấm / không file -> None. Shadow (PO 04/12) hoặc `curated` -> reject hạ thành warn (giữ `would: reject`). Không ném."""
    vc = (ctx or {}).get("vibe")
    if not vc or path is None or str(beat.get("role") or "") in RC.LOOK_VIBE_SKIP_ROLES:
        return None
    path = Path(path)
    if not path.is_file():
        return None
    text_en = str(beat.get("shot_en") or q or vc.get("world_en") or "")
    try:
        if VIBE is not None:
            vd = dict(VIBE(path, beat, text, text_en, bool(vc.get("opening"))) or {"v": "skip"})
        else:
            import hf_vibe
            vd = hf_vibe.verdict(path, profile_id=vc["id"], text_vi=text, text_en=text_en, opening=bool(vc.get("opening")),
                                 mode=vc.get("mode"), curated=curated)
    except Exception as e:  # noqa: BLE001
        print(f"  ! vibe lỗi ({type(e).__name__}: {str(e)[:80]}) -> bỏ qua")
        return None
    if vd.get("v") == "reject" and (vc.get("mode") != "enforce" or curated):
        vd["v"], vd["would"] = "warn", "reject"
    if vd.get("v") != "skip":
        import hf_vibe
        hf_vibe.log({"pid": vc.get("pid"), "line": vc.get("line"), "vibe": vc["id"], "mode": vc.get("mode"),
                     "role": beat.get("role"), "path": str(path), "q": q, "curated": curated, "text_vi": str(text or "")[:300],
                     **{k: vd.get(k) for k in ("v", "s", "would", "why", "beat", "culture") if vd.get(k) is not None}})
        if vd.get("v") == "warn":
            print(f"  · vibe {'cảnh báo' if not vd.get('would') else 'SẼ LOẠI (shadow)'} {path.name}: {vd.get('why')}")
    return vd


def _vibe_mark(vd: dict) -> dict:
    """Khoá `vibe` ghi vào spec (§2.2, chỉ khi warn): điểm, phán quyết, lý do (+ would: reject của shadow)."""
    out = {"s": vd.get("s"), "v": "warn"}
    for k in ("why", "would"):
        if vd.get(k):
            out[k] = str(vd[k])[:200]
    if (vd.get("culture") or {}).get("v") in ("warn", "reject"):
        out["culture"] = {k: vd["culture"][k] for k in ("set", "o", "p_o", "p_e") if k in vd["culture"]}
    return out


def _buddha_clip(spec: dict, fetch: bool = False) -> bool:
    """CLIP nhận ảnh Phật (PO 04/12: luôn gentle). Chỉ THÊM gentle; lớp vibe tắt / không file -> False."""
    if not RC.LOOK_BUDDHA_CLIP or spec.get("kind") in RC.LOOK_TONE_SKIP_KINDS:
        return False
    f = media_file(spec, fetch=fetch, upscaled=False)   # phim tư liệu: chỉ khi đã có trong cache (không tải chỉ để chấm)
    if f is None:
        return False
    try:
        if BUDDHA is not None:
            hit = bool(BUDDHA(Path(f)))
        else:
            import hf_vibe
            hit = hf_vibe.is_buddha(Path(f))
    except Exception:  # noqa: BLE001
        return False
    if hit:
        spec["buddha_clip"] = True   # dính: lần chạy sau (kể cả không torch/trọng số, vibe tắt) vẫn gentle
    return hit


def look_new(profile: str, tone: str | None = None, vibe: str | None = None, old: dict | None = None) -> dict:
    """sl["look"] mới: tone (id cũ của shotlist > tham số > LOOK_DEFAULT), vibe chỉ khi id có trong profiles (vibe_mode chép
    từ profile lúc bật: đổi cấu hình sau không đổi hành vi tập đã bật)."""
    import hf_tone
    old = old if isinstance(old, dict) else {}
    tone = tone or old.get("tone") or RC.LOOK_DEFAULT.get(profile, RC.LOOK_DEFAULT["fs"])["tone"]
    hf_tone.profile(tone)   # id lạ -> ValueError (dừng to)
    vibes = {k: v for k, v in (json.loads(hf_tone.PROFILES.read_text(encoding="utf-8")).get("vibe") or {}).items()
             if isinstance(v, dict)}
    if vibe is not None and str(vibe).lower() in ("off", "none", "null"):
        vibe, old = None, {**old, "vibe": None}
    elif vibe is not None and vibe not in vibes:   # gõ nhầm --vibe: dừng to như --tone (không lặng lẽ tắt lớp vibe)
        raise ValueError(f"vibe id lạ {vibe!r} (có: {', '.join(vibes)}; tắt: --vibe off)")
    else:
        vibe = vibe or old.get("vibe") or RC.LOOK_DEFAULT.get(profile, {}).get("vibe")
        vibe = vibe if vibe in vibes else None
    mode = (old.get("vibe_mode") if old.get("vibe") == vibe and old.get("vibe_mode") else
            (vibes.get(vibe) or {}).get("mode", "shadow")) if vibe else None
    return {"v": 1, "profile": profile, "tone": tone, "vibe": vibe, "vibe_mode": mode, "memory": old.get("memory") or []}


def cmd_look(pid: str, write: bool, on: bool = False, off: bool = False, tone: str | None = None,
             vibe: str | None = None) -> int:
    """Bật/tắt look cho một tập: `--on` ghi sl["look"], đóng dấu tone + tone_mode cho media đã có (và `--write` tính sẵn
    bản dẫn xuất); `--off` gỡ look và mọi khoá tone/tone_mode/memory."""
    from tools.long import shotlist as S
    data, row = load(pid)
    sl = load_shotlist(pid)
    if not sl:
        print(f"{pid}: chưa có shotlist (chạy `media_plan.py shotlist {pid} --write` trước)")
        return 1
    if on == off:
        print("chọn đúng một trong --on / --off")
        return 2
    plan_changed = sl_changed = False
    if off:
        sl_changed = sl.pop("look", None) is not None
        for _, s in _tone_shots(row):
            if s.get("tone_mode") == "memory" and s.get("kind") == "pdvideo" and s.get("tag") == "TƯ LIỆU":
                s.pop("tag")
            for k in ("tone", "tone_mode", "memory"):
                if k in s:
                    s.pop(k); plan_changed = True
        print(f"{pid}: tắt look ({'có' if sl_changed else 'không có'} look; media {'đã' if plan_changed else 'không'} gỡ khoá tone)")
    else:
        profile = _profile(row, sl)
        old = sl.get("look") if isinstance(sl.get("look"), dict) else {}
        # shotlist đã có look.tone (vd. fs.1) giữ id đó; tập mới -> LOOK_DEFAULT (fs.2/bud.2); vibe mặc định theo kênh (PR 2)
        new = look_new(profile, tone, vibe, old)
        tone = new["tone"]
        if sl.get("look") != new:
            sl["look"] = new; sl_changed = True
        plan_changed = stamp_tone(row, sl)
        pc, sc = assign_tone_modes(row, sl, fetch=ONLINE)   # online: tải ảnh cộng đồng TRƯỚC khi quyết mode (đen trắng?)
        plan_changed, sl_changed = plan_changed or pc, sl_changed or sc
        modes: dict[str, int] = {}
        for _, s in _tone_shots(row):
            if isinstance(s.get("tone"), str):
                m = s.get("tone_mode") or "std"
                modes[m] = modes.get(m, 0) + 1
        print(f"{pid}: look tone {tone}, vibe {new['vibe'] or 'tắt'}{' (' + new['vibe_mode'] + ')' if new['vibe'] else ''} "
              f"(profile {profile}); media đóng dấu theo mode {modes}")
    if write:
        if plan_changed:
            save(pid, data)
        if sl_changed:
            S.write(sl, DATA)
        if on:
            ensure_tone(row, sl, fetch=ONLINE)
            print(f"  -> xem trước: .venv/bin/python tools/long/look_sheet.py {pid}")
    elif plan_changed or sl_changed:
        print("  (chưa ghi: thêm --write)")
    return 0


def _frozen_lines(row: dict) -> set[int]:
    """Câu có media được fill bảo vệ (clip, Pexels đã gắn/đóng băng, mix_auto, lock): rebalance không kéo vào khối ký ức."""
    out = set()
    for k, spec in (row.get("media") or {}).items():
        if str(k).isdigit() and isinstance(spec, dict) and any(
                str(x.get("path", "")).lower().endswith((".mp4", ".mov", ".webm")) or x.get("provider") == "pexels"
                or x.get("mix_auto") or x.get("lock") for x in shots(spec)):
            out.add(int(k))
    return out


def parse_caps(items) -> dict | None:
    """`--cap pexels=.5 --cap public=.4` -> {"pexels": .5, "public": .4}; `--cap reset` -> {} (bỏ ghi đè đã lưu).
    Không có cờ -> None (giữ `caps_override` của shotlist). Sai cú pháp -> ValueError."""
    if not items:
        return None
    out: dict = {}
    for raw in items:
        raw = str(raw).strip()
        if raw == "reset":
            out = {"__reset__": True}
            continue
        k, sep, v = raw.partition("=")
        try:
            out[k.strip()] = float(v)
        except ValueError:
            sep = ""
        if not sep:
            raise ValueError(f"--cap {raw!r}: cần dạng nguồn=tỉ lệ (vd pexels=.5) hoặc `reset`")
    return out


def kept_priority(sl: dict) -> str:
    """Thứ tự nguồn khi `rebalance` không có `--priority`: shotlist đã cân lại giữ thứ tự của nó (`rebalance.priority`;
    shotlist cân lại không ghi khoá = community_first như Realiser), shotlist chưa cân lại lấy RC.PRIORITY."""
    rb = sl.get("rebalance")
    if not rb:
        return RC.PRIORITY
    p = str(rb.get("priority") or "community_first")
    return p if p in RC.PRIORITIES else RC.PRIORITY


def cmd_rebalance(pid: str, write: bool, ai_images: int | None = None, clips: int | None = None, promote: bool = False,
                  priority: str | None = None, cap_items=None, samples: int = 0) -> int:
    """Đọc sổ hạn mức + ảnh đã có, gọi `shotlist.rebalance`, in báo cáo trước/sau; `--write` ghi shotlist v2.
    `cap_items` (danh sách `nguồn=tỉ lệ` của `--cap`): trần riêng tập này, CỘNG vào `caps_override` đã lưu trong shotlist
    (`reset` xoá phần đã lưu trước khi cộng); ghi lại cùng shotlist khi `--write`."""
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
    priority = priority or kept_priority(sl)
    try:
        cli = parse_caps(cap_items)
        caps = None
        if cli is not None:   # CLI cộng vào phần đã lưu (reset: bỏ phần đã lưu)
            caps = S.caps_override({**({} if cli.pop("__reset__", False) else sl.get("caps_override") or {}), **cli})
        else:
            S.caps_override(sl.get("caps_override"))
    except ValueError as e:
        print(f"{pid}: {e}")
        return 2
    lib = library_for(pid, profile, row.get("ancient_lines"))   # nguồn kho (PO 04/12): None -> cân lại y như trước
    out = S.rebalance(sl, have=have_names(pid), capacity=cap, profile=profile, script=[str(x) for x in row.get("script") or []],
                      clips=clip_lines(row), keep=keep_realised(row, sl), promote=promote, priority=priority,
                      look=vibe_of(sl), frozen_lines=_frozen_lines(row) if vibe_of(sl) else None,
                      caps=caps, box_of=_box_lookup(pid), prompts=beat_prompts(pid),
                      library=lib.pick if lib is not None else None, ancient=ancient_ranges(row, profile))
    # look PR 2: khối ký ức theo lời (chỉ tập bật vibe; không -> như cũ); câu có Pexels/clip/lock không vào khối
    if {k: v for k, v in out.items() if k != "caps_override"} == {k: v for k, v in sl.items() if k != "caps_override"}:
        print(f"{pid}: không thiếu ảnh/clip hoặc đủ lượt (ảnh {cap['images']}, clip {cap['clips']}) -> không cần cân lại, shotlist giữ nguyên")
        if out.get("caps_override") != sl.get("caps_override"):
            print(f"  trần riêng tập (caps_override): {out.get('caps_override') or 'đã bỏ'}" + ("" if write else " (chưa ghi: thêm --write)"))
            if write:
                print(f"-> {S.write(out, DATA)}")
        return 0
    for x in S.report(out):
        print(x)
    if lib is not None:
        print(f"  kho: {lib.n} ảnh hợp lệ cho kênh {lib.channel} (loại: {dict(sorted(lib.rejected.items()))})")
        script = [str(x) for x in row.get("script") or []]
        picked = [b for b in out.get("beats", []) if b.get("source") == "library"]
        for b in picked[:max(0, samples)]:   # `--samples N`: câu + ảnh kho được chọn, để Lead soát nghĩa
            c = lib.get(str(b.get("asset"))) or {}
            text = " ".join(S.plain(script[n - 1]) for n in b["lines"] if 0 < n <= len(script))
            print(f"    beat {b['b']} câu {b['lines'][0]} {b['role']}: {text[:110]}\n"
                  f"      -> {b.get('asset')} {(c.get('rec') or {}).get('path', '?')} | {b.get('asset_why', '')}")
    errs = S.validate(out)
    for e in errs:
        print(f"  !! schema: {e}")
    if write and not errs:
        print(f"-> {S.write(out, DATA)}")
    return 1 if errs else 0


def cmd_ingest(pid: str, write: bool, disk: bool = False, backfill: bool = False, *, root: Path | None = None,
               row: dict | None = None) -> int:
    """Nạp ảnh/clip AI mà plan của tập đang dùng vào kho tài sản (asset_library.ingest). Không `--write`: chạy thử trên bản
    sao manifest, chỉ in. Chạy lại không nạp trùng (sha đã có -> bỏ qua). `upload_long` gọi sau khi đăng xong (chỉ ảnh của
    bản đã qua QA + đã đăng). `disk=True` (`--disk`, chỉ lệnh tay): thêm ảnh `ai_bNNN` trên đĩa mà plan không trỏ tới.
    `backfill=True` (`--backfill-phash`): trước khi nạp, ghi `phash` cho bản ghi kho cũ chưa có (một lần, ~5 phút với kho
    hiện tại); không có cờ thì bản ghi chưa có `phash` chỉ bị bỏ qua khi so gần trùng.
    `root` / `row` (upload_long): đọc shotlist + prompt.md và ghi manifest theo `root` của NGƯỜI GỌI, dùng đúng `row` vừa đăng
    — không đọc lại plan / không dùng ROOT của module này (gọi từ chỗ khác không được ghi nhầm manifest thật)."""
    from tools.long import asset_library as AL
    if root is None:
        root, data, grok = ROOT, DATA, GROK
    else:
        root = Path(root)
        data, grok = root / DATA.relative_to(ROOT), root / GROK.relative_to(ROOT)
    if row is None:
        rows = json.loads((data / f"plan_{pid}.json").read_text(encoding="utf-8"))
        row = next((r for r in (rows if isinstance(rows, list) else [rows]) if isinstance(r, dict) and r.get("id") == pid), None)
        if row is None:
            raise SystemExit(f"plan_{pid}.json không có id {pid}")
    slp = data / "shotlist" / f"{pid}.json"
    sl = json.loads(slp.read_text(encoding="utf-8")) if slp.is_file() else {}
    pm = grok / key_of(pid) / "prompt.md"
    full = parse_prompts(pm.read_text(encoding="utf-8"))[1] if pm.is_file() else {}
    res = AL.ingest(pid, row, sl, prompts=beat_prompts(pid, grok=grok), full_prompts=full, root=root,
                    manifest=AL.manifest_path(root), write=write, disk=disk, backfill=backfill)
    if "phash_backfilled" in res:
        print(f"{pid}: ghi phash cho {res['phash_backfilled']} bản ghi kho cũ" + ("" if write else " (chạy thử, không ghi)"))
    print(f"{pid}: {res['files']} file AI {'của tập (plan + đĩa)' if disk else 'plan đang dùng'} -> nạp kho ({res['pham_vi']}) "
          f"{len(res['added'])}, đã có {res['existing']}, gần trùng {len(res['near_duplicates'])}, lỗi {len(res['errors'])}"
          + ("" if write else " (chạy thử: thêm --write để ghi)"))
    for e in res["errors"][:8]:
        print(f"  !! {e['path']}: {e['error']}")
    return 1 if res["errors"] else 0


def listen_pass(row: dict) -> bool:
    """`pace_profile: "listen"` (hf_pace_profile): từ phút 5 bỏ b-roll chung để hero giữ 20-45 s; thiếu hero -> CẢNH BÁO,
    không lấp. Plan không có khoá -> không làm gì, trả False. Trả True khi đã bỏ media (plan cần ghi)."""
    import hf_pace_profile as HPP  # noqa: PLC0415
    if HPP.profile(row) != "listen":
        return False
    from tools.long.shotlist import est_duration
    starts, t = {}, 0.0
    for i, text in enumerate(row.get("script") or [], 1):
        starts[i] = t; t += est_duration(str(text))
    dropped, warns = HPP.listen_prune(row, starts)
    if dropped:
        print(f"  pace listen: bỏ {len(dropped)} b-roll chung sau phút 5 (hero giữ qua): câu {dropped[:12]}")
    for w in warns[:20]:
        print(f"  !! pace listen: {w}")
    return bool(dropped)


def cmd_fill(pid: str, write: bool) -> int:
    global PLACE_LIBRARY
    data, row = load(pid)
    sl = load_shotlist(pid)
    if sl:
        from tools.long import shotlist as S
        PLACE_LIBRARY = bool(write)   # không --write: không chép ảnh kho vào thư mục tập
        try:
            filled, missing, plan_changed, sl_changed = fill_from_shotlist(pid, row, sl)
        finally:
            PLACE_LIBRARY = True
        plan_changed = listen_pass(row) or plan_changed   # pace listen (opt-in): bỏ b-roll lấp chỗ sau phút 5
        left = bare_lines(row)
        print(f"{pid}: gắn ảnh theo beat {len(filled)} {filled[:12]}; câu trần còn {len(left)} {left[:12]}")
        if missing:
            print(f"  !! còn {len(missing)} beat thiếu ảnh: {missing[:12]} -> `media_plan.py todo {pid}` rồi tạo ảnh")
        if write and plan_changed:   # mọi thay đổi (gắn, tỉa ảnh cũ, gỡ cine, gỡ hold) đều ghi
            save(pid, data)
        if write and sl_changed:
            S.write(sl, DATA)
        if write and look_of(sl):   # look: tính sẵn bản chỉnh tông cho file đã có (render chỉ còn tra cache)
            ensure_tone(row, sl, fetch=ONLINE)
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
    if listen_pass(row):   # pace listen (opt-in): bỏ b-roll lấp chỗ sau phút 5
        filled.append("listen")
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
        if RC.LOOK_NEW_SHOTLISTS and not (DATA / "shotlist" / f"{pid}.json").is_file() and "look" not in sl:
            prof = _profile(row, sl)   # look mặc định cho shotlist MỚI (tắt tới khi PO duyệt tập mẫu)
            sl["look"] = look_new(prof)
        print(f"-> {S.write(sl, DATA)}")
    return 1 if errs else 0


def opening_repeat_problems(pid: str, row: dict) -> list[str]:
    """PO 07/12: Long MỚI mở trùng chữ ký cảnh mở với bài gần cùng kênh (sổ cái hình) -> chặn ở `check`.
    Tập cũ (`library/long_legacy_ids.json` hoặc `day` < 2026-12-08) bỏ qua; plan ghi `opening_repeat_ok` thì cho qua."""
    try:
        from tools.long import anti_repeat as AR, shotlist as S, visual_ledger as VL
        script = [str(x) for x in (row.get("script") or [])]
        av = VL.avoid(str(row.get("series") or "fs"), exclude=pid, day=row.get("day"))
        msg = AR.opening_repeat(row, S.opening_signature(script), av) if av.get("ids") else None
    except Exception:  # noqa: BLE001  (không có sổ cái / sổ hỏng: không chặn)
        return []
    return [msg] if msg else []


def _clip_file(spec: dict) -> Path | None:
    """File clip trên đĩa cho cổng clip tối (không mạng, không tải): local / Pexels đã đóng băng / pdvideo đã cache."""
    p = media_file(spec, upscaled=False)
    if p is None and spec.get("path") and spec.get("provider") != "pexels":
        f = Path(str(spec["path"]))
        f = f if f.is_absolute() else ROOT / f
        p = f if f.is_file() else None
    return p


def dark_clip_problems(row: dict) -> tuple[list[str], list[str]]:
    """Cổng clip tối (học creator_v2 #685): (lỗi CLIP_TOI chặn render, ghi chú). Lỗi đo ffmpeg đã được bỏ qua bên trong;
    lỗi bất ngờ khác (plan sai kiểu) thì CHẶN (fail-closed), không lặng lẽ tắt cổng."""
    from tools.long import dark_clips as DC
    try:
        return DC.check(row, _clip_file, ROOT / "chunks_cache" / "dark_clips.json")
    except Exception as e:  # noqa: BLE001
        return [f"CLIP_TOI_LOI: cổng clip tối không chạy được ({type(e).__name__}: {e}) -> sửa plan rồi check lại"], []


def reuse_allowed(role: str, via: str | None, motif: bool) -> bool:
    """Thứ tự lấp PO 18/12: tái dùng KHÔNG crop (giữ ảnh beat trước) mọi vai; crop lại ảnh của tập chỉ để gọi lại mô-típ."""
    if via in RC.FILL_REUSE_VIAS:
        return True
    return via in RC.FILL_MOTIF_VIAS and (motif or role == "CALLBACK")


_ARCHIVE_SPEC_KINDS = ("museum", "commons", "ext", "openverse", "pdvideo")
FILL_MIX_KEYS = ("tu_lieu", "ai", "broll", "tai_dung", "khac")
FILL_MIX_LABEL = {"tu_lieu": "tư liệu", "ai": "AI", "broll": "b-roll chung", "tai_dung": "tái dùng",
                  "khac": "khác (sơ đồ/chữ/chương)"}


def media_category(spec: dict, seen_paths: set | None = None) -> str:
    """Loại nguồn của một media theo thứ tự lấp PO 18/12: tu_lieu | ai | broll | tai_dung | khac.
    `seen_paths`: đường ảnh local đã gặp ở câu trước (lần thứ hai trở đi của cùng một ảnh = tái dùng)."""
    if not isinstance(spec, dict):
        return "khac"
    kind = str(spec.get("kind") or "")
    reb = str(spec.get("rebalance") or "")
    if kind in _ARCHIVE_SPEC_KINDS:
        return "tu_lieu"
    if spec.get("provider") in RC.STOCK_PROVIDERS or spec.get("mix_auto") or (kind in ("video", "image") and spec.get("query")):
        return "broll"
    if kind == "local" and spec.get("path"):
        path = str(spec["path"])
        if reb.startswith("reuse/") or spec.get("pano_of") or spec.get("reuse_of"):
            return "tai_dung"
        if seen_paths is not None:
            if path in seen_paths and not path.lower().endswith((".mp4", ".mov", ".webm")):
                return "tai_dung"
            seen_paths.add(path)
        return "ai"
    return "khac"


def fill_mix(row: dict, sl: dict | None = None) -> dict:
    """Tỉ lệ giây (ước 185 tiếng/phút) theo loại nguồn hình của plan: câu có media lấy loại media; câu đang giữ ảnh câu
    trước lấy loại của ảnh giữ; còn lại (sơ đồ, chữ, thẻ chương, câu trần) là `khac`. -> {loại: tỉ lệ, "_total_s": giây}.
    Có shotlist `sl`: câu giữ ảnh của beat KHÁC (giữ sang beat sau, beat `reuse/hold|hold_move`) tính là tái dùng; giữ
    trong cùng beat vẫn là một cảnh."""
    from tools.long.shotlist import est_duration
    script = [str(x) for x in row.get("script") or []]
    media = {int(k): v for k, v in (row.get("media") or {}).items() if str(k).isdigit() and media_ok(v)}
    owner = hold_owner(row)
    seen: set = set()
    cat_of: dict[int, str] = {}
    for n in sorted(media):
        cat_of[n] = media_category(media[n], seen)
    beat_of = {n: b for b in (sl or {}).get("beats", []) if b.get("lines") for n in b["lines"]}
    secs = {k: 0.0 for k in FILL_MIX_KEYS}
    for i, text in enumerate(script, 1):
        d = est_duration(text)
        bt = beat_of.get(i) or {}
        if i in cat_of:
            c = cat_of[i]
        elif i in owner and owner[i] in cat_of:
            other = beat_of.get(owner[i])
            c = ("tai_dung" if sl and (bt.get("source") == "reuse" or (other is not None and bt and other is not bt))
                 else cat_of[owner[i]])
        else:
            c = "khac"
        secs[c] += d
    total = sum(secs.values()) or 1.0
    out = {k: round(v / total, 4) for k, v in secs.items()}
    out["_total_s"] = round(total, 1)
    return out


def fill_mix_report(row: dict, sl: dict | None = None) -> tuple[list[str], list[str]]:
    """(dòng in, lỗi chặn). Tái dùng > RC.REUSE_FILL_CAP: cảnh báo (RC.REUSE_FILL_GATE = "warn") hoặc chặn ("block")."""
    mix = fill_mix(row, sl)
    line = "lấp hình (PO 18/12): " + " · ".join(f"{FILL_MIX_LABEL[k]} {mix[k]:.0%}" for k in FILL_MIX_KEYS)
    lines, bad = [line], []
    if mix["tai_dung"] > RC.REUSE_FILL_CAP + 1e-9:
        msg = (f"TAI_DUNG_VUOT_TRAN: tái dùng {mix['tai_dung']:.0%} > trần {RC.REUSE_FILL_CAP:.0%} thời lượng -> thay bằng "
               "tư liệu / AI / b-roll chung (`media_plan.py rebalance` rồi `fill --online`)")
        if RC.REUSE_FILL_GATE == "block":
            bad.append(msg)
        else:
            lines.append("!! " + msg)
    return lines, bad


def cmd_check(pid: str, write: bool) -> int:
    _, row = load(pid)
    dark, dark_notes = dark_clip_problems(row)
    try:
        mix_lines, mix_bad = fill_mix_report(row, load_shotlist(pid))
    except Exception as e:  # noqa: BLE001  báo cáo tỉ lệ lỗi không chặn check
        mix_lines, mix_bad = [f"(tỉ lệ lấp hình bỏ qua: {e})"], []
    bad = problems(pid, row) + opening_repeat_problems(pid, row) + dark + mix_bad
    for x in bad:
        print(f"  !! {x}")
    for x in dark_notes:
        print(f"  {x}")
    for x in mix_lines:
        print(f"  {x}")
    try:   # nền trống đầu cảnh, chữ cụt, quá nhiều mục: chỉ cảnh báo
        from tools.long.scene_warnings import warnings as scene_warnings
        for x in scene_warnings(row):
            print(f"  ?? {x}")
    except Exception as e:  # noqa: BLE001
        print(f"  (cảnh báo cảnh bỏ qua: {e})")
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
    ap.add_argument("cmd", choices=["check", "relink", "clean", "rebalance", "mix", "fill", "clips", "todo", "reshoot", "shotlist",
                                    "look", "ingest"])
    ap.add_argument("plan_id")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--regen", action="store_true", help="mix: sinh lại clips.md dù đã có (PR4)")
    ap.add_argument("--ai-images", type=int, default=None, help="rebalance: ép số ảnh AI còn tạo được (bỏ qua sổ hạn mức)")
    ap.add_argument("--clips", type=int, default=None, help="rebalance: ép số clip AI còn tạo được")
    ap.add_argument("--promote", action="store_true", help="rebalance: nâng lại beat đã hạ dù đã có media thay")
    ap.add_argument("--cap", action="append", default=None, metavar="NGUỒN=TỈ_LỆ",
                    help="rebalance: trần riêng tập này (lặp được), vd --cap pexels=.5 --cap public=.4; `--cap reset` bỏ ghi đè "
                         "đã lưu. Lưu ở `caps_override` của shotlist khi --write")
    ap.add_argument("--priority", choices=list(RC.PRIORITIES), default=None,
                    help="rebalance: thứ tự nguồn (mặc định rebalance_config.PRIORITY = archival_first, PO 18/12: tư liệu -> "
                         "AI -> b-roll chung -> tái dùng ≤ 10%%)")
    ap.add_argument("--no-library", action="store_true", help="rebalance/fill: lượt này không dùng nguồn kho ảnh (library)")
    ap.add_argument("--disk", action="store_true", help="ingest: nạp cả ảnh ai_bNNN trên đĩa mà plan không trỏ tới (chưa qua QA)")
    ap.add_argument("--backfill-phash", action="store_true", help="ingest: ghi phash cho bản ghi kho cũ chưa có (một lần, ~5 phút)")
    ap.add_argument("--samples", type=int, default=0, help="rebalance: in N beat nhận ảnh kho (câu + asset + tín hiệu khớp)")
    ap.add_argument("--online", action="store_true", help="fill/clips: tìm ảnh/video công cộng qua mạng (bảo tàng CC0, Commons)")
    ap.add_argument("--on", action="store_true", help="look: bật thống nhất tông cho tập (đóng dấu media đã có)")
    ap.add_argument("--off", action="store_true", help="look: tắt, gỡ mọi khoá tone")
    ap.add_argument("--tone", default=None, help="look: id tone trong library/look/profiles.json (mặc định theo kênh)")
    ap.add_argument("--vibe", default=None, help="look: id vibe (PR 2; id chưa có thì bỏ qua)")
    a = ap.parse_args(args)
    global REGEN, ONLINE, NO_LIBRARY
    REGEN = bool(a.regen)
    ONLINE = bool(a.online)
    NO_LIBRARY = bool(a.no_library)
    if a.cmd == "look":
        return cmd_look(a.plan_id, a.write, on=a.on, off=a.off, tone=a.tone, vibe=a.vibe)
    if a.cmd == "rebalance":
        return cmd_rebalance(a.plan_id, a.write, ai_images=a.ai_images, clips=a.clips, promote=a.promote, priority=a.priority,
                             cap_items=a.cap, samples=a.samples)
    if a.cmd == "ingest":
        return cmd_ingest(a.plan_id, a.write, disk=a.disk, backfill=a.backfill_phash)
    return {"check": cmd_check, "relink": cmd_relink, "clean": cmd_clean, "mix": cmd_mix, "fill": cmd_fill, "clips": cmd_clips,
            "todo": cmd_todo, "reshoot": cmd_reshoot, "shotlist": cmd_shotlist}[a.cmd](a.plan_id, a.write)


if __name__ == "__main__":
    raise SystemExit(main())
