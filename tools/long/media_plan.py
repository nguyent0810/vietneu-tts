"""Soát và vá phần hình của plan Long trước render — thay các script vá tay ngoài git (d25_fillbare/dedupe/fix4,
attach_clips, todo, clean_vun; PO 28/11: "nhiều bug trong render").

Nguyên tắc: câu chỉ nhận ẢNH VẼ RIÊNG CHO NÓ (prompt.md ghi `## ai_NN.png — câu N`). Thiếu ảnh thì báo để tạo,
không mượn ảnh "ít dùng nhất" của câu khác (nguồn ảnh lạc nghĩa + ảnh gần giống liền kề lô D25).

    .venv/bin/python tools/long/media_plan.py check L_fs_d25_c27thin          # 0 = sẵn sàng render
    .venv/bin/python tools/long/media_plan.py relink L_fs_d25_p1988 [--write]   # media trỏ sai thư mục -> ai_media/<key>/
    .venv/bin/python tools/long/media_plan.py clean L_fs_d25_c27thin [--write]  # bỏ visual rác (visual_vun)
    .venv/bin/python tools/long/media_plan.py fill  L_fs_d25_c27thin [--write]  # câu trống -> ảnh riêng của câu
    .venv/bin/python tools/long/media_plan.py clips L_fs_d25_c27thin [--write]  # gắn clip_todo đã có file
    .venv/bin/python tools/long/media_plan.py todo  L_fs_d25_c27thin            # ghi danh sách ảnh cần tạo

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


def bare_lines(row: dict) -> list[int]:
    """Câu không tiêu đề, không media, không visual dùng được -> render ra nền trơn (runner chặn `câu trần`)."""
    from library.tools.visual_schema import visual_empty
    junk = junk_lines(row)
    visuals = row.get("visuals") or {}
    media = row.get("media") or {}
    out = []
    for i, line in enumerate(row.get("script") or [], 1):
        if is_heading(line) or media_ok(media.get(str(i))):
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
    for s in junk:
        for field in ("visuals", "scene_decision", "text_effects"):
            (row.get(field) or {}).pop(str(s), None)
    print(f"{pid}: bỏ {len(junk)} visual rác {junk[:20]}")
    if write and junk:
        save(pid, data)
    return 0


def cmd_fill(pid: str, write: bool) -> int:
    data, row = load(pid)
    pm = GROK / key_of(pid) / "prompt.md"
    by_line, _ = parse_prompts(pm.read_text(encoding="utf-8")) if pm.exists() else ({}, {})
    rel = media_rel(pid)
    used = {Path(x.get("path", "")).stem for s in (row.get("media") or {}).values() if isinstance(s, dict)
            for x in shots(s)}
    media = row.setdefault("media", {})
    filled, missing = [], []
    for i in bare_lines(row):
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


def _line_of(row: dict, ref) -> int | None:
    if str(ref).isdigit():
        return int(ref)
    return next((i for i, s in enumerate(row.get("script") or [], 1) if s.strip() == str(ref).strip()), None)


def cmd_clips(pid: str, write: bool) -> int:
    data, row = load(pid)
    rel = media_rel(pid)
    done, wait = [], []
    for ref, clip in (row.get("clip_todo") or {}).items():
        i = _line_of(row, ref)
        f = ROOT / rel / f"{clip}.mp4"
        if i is None:
            wait.append(f"{clip}(không thấy câu)")
            continue
        if not f.is_file():
            wait.append(f"{clip}(câu {i}, chưa có file)")
            continue
        cur = (row.get("media") or {}).get(str(i)) or {}
        if cur.get("path") == f"{rel}{clip}.mp4":
            continue
        # PO 28/11: không cắt vụn -> clip giữ trọn câu, không mang `cuts` của ảnh cũ.
        row.setdefault("media", {})[str(i)] = {"kind": "local", "path": f"{rel}{clip}.mp4", "layout": "full"}
        done.append(f"{clip}->câu {i}")
    print(f"{pid}: gắn clip {done}" + (f" | chờ {wait}" if wait else ""))
    if write and done:
        save(pid, data)
    return 0


def todo_lines(pid: str, row: dict) -> list[str]:
    pm = GROK / key_of(pid) / "prompt.md"
    if not pm.exists():
        return []
    by_line, prompts = parse_prompts(pm.read_text(encoding="utf-8"))
    rel = ROOT / media_rel(pid)
    need: list[str] = []
    for i in bare_lines(row):
        names = by_line.get(i, [])
        if names and not any((rel / f"{n}.png").is_file() for n in names):
            need.append(names[0])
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


def cmd_check(pid: str, write: bool) -> int:
    _, row = load(pid)
    bad = problems(pid, row)
    for x in bad:
        print(f"  !! {x}")
    print(f"{pid}: {'CHƯA sẵn sàng render' if bad else 'phần hình sẵn sàng render'}")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "relink", "clean", "fill", "clips", "todo"])
    ap.add_argument("plan_id")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    return {"check": cmd_check, "relink": cmd_relink, "clean": cmd_clean, "fill": cmd_fill, "clips": cmd_clips,
            "todo": cmd_todo}[a.cmd](a.plan_id, a.write)


if __name__ == "__main__":
    raise SystemExit(main())
