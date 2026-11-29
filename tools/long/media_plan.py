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

Thứ tự: relink -> clean -> mix -> fill -> todo -> clips -> check.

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
    for b in beats:
        first = b["lines"][0]
        given = False
        if (b["source"] in ("ai", "flow") or (first in opening and str(first) not in media)) and not protected(first):
            given = give(b)
            if given and b["source"] not in ("ai", "flow"):
                b["source"] = "ai"; changed = True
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
        if name not in used and give(b, at=i):
            used.add(name)
            if b["source"] not in ("ai", "flow"):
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
    return filled, missing, plan_changed, changed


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
    if sl:   # PR4: Pexels chỉ ở beat PLACE/SYMBOL/BREATH; Pexels máy cũ ngoài vai -> hoàn ảnh gốc (hoặc bỏ, fill lo)
        allowed = {b["lines"][0] for b in beats if b.get("role") in STOCK_ROLES and b.get("lines")}
        for k in list(row.get("media") or {}):
            spec = row["media"][k]
            if not str(k).isdigit():
                continue
            if isinstance(spec, dict) and spec.get("mix_auto") and spec.get("provider") == "pexels" and int(k) not in allowed:
                if spec.get("replaced_media"):
                    row["media"][k] = spec["replaced_media"]
                else:
                    del row["media"][k]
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


def cmd_clips(pid: str, write: bool) -> int:
    data, row = load(pid)
    rel = media_rel(pid)
    done, wait = [], []
    covered = visual_covered(row)
    beats = (load_shotlist(pid) or {}).get("beats", [])
    for ref, clip in (row.get("clip_todo") or {}).items():
        i = _line_of(row, ref)
        f = ROOT / rel / f"{clip}.mp4"
        if i is None:
            wait.append(f"{clip}(không thấy câu)")
            continue
        if not f.is_file():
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
    return [f"{key}/{n} | {p}" for n, p in prompts.items() if not (rel / f"{n}.png").is_file()]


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
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "relink", "clean", "mix", "fill", "clips", "todo", "reshoot", "shotlist"])
    ap.add_argument("plan_id")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--regen", action="store_true", help="mix: sinh lại clips.md dù đã có (PR4)")
    a = ap.parse_args(argv)
    global REGEN
    REGEN = bool(a.regen)
    return {"check": cmd_check, "relink": cmd_relink, "clean": cmd_clean, "mix": cmd_mix, "fill": cmd_fill, "clips": cmd_clips,
            "todo": cmd_todo, "reshoot": cmd_reshoot, "shotlist": cmd_shotlist}[a.cmd](a.plan_id, a.write)


if __name__ == "__main__":
    raise SystemExit(main())
