"""Cổng QA sau render cho Long: quét khung trống cả video + lint plan + tràn chữ (bắt buộc) + tờ khung 15 s. upload_long đòi
kết quả này. Tràn chữ: bridge đo giữa mỗi cảnh có chữ trước khi render, kết quả trong <id>.render.json (in mốc giây + câu).

PO 28/11: Dần/Thìn C27 lên YouTube có khung trống giây 60 và thẻ rác vì không cổng nào chặn sau render.

    .venv/bin/python tools/long/qa_gate.py L_fs_d25_c27thin            # quét + tờ khung -> out/<id>.qa_gate.json
    .venv/bin/python tools/long/qa_gate.py L_fs_d25_c27thin --approve  # SAU KHI Lead đã nhìn tờ khung

`qa_gate.json` ghi băm mp4 (tên khác `<id>.qa.json` của HF_QA): render lại thì phải chạy lại cổng và duyệt lại.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "output/cl_staging/long"

SAMPLE_FPS = 2            # 1 khung / 0,5 s
BLANK_STD = 6.0           # độ lệch chuẩn xám < 6 = khung đặc (đen/trắng/một màu)
BLANK_MIN_RUN = 2         # >= 2 mẫu liền (~1 s) mới tính là khung trống
EDGE_S = 1.0              # bỏ fade 1 s đầu/cuối
SHEET_EVERY_S = 15.0
W, H = 160, 90
BLANK_OK_MAX_S = 3.0      # trần cứng cho khoảnh tối cố ý (plan khai qa_blank_ok); dài hơn vẫn chặn


def mp4_digest(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def duration_s(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=False).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def blank_runs(stds: list[float], fps: int = SAMPLE_FPS, total: float | None = None,
               thresh: float = BLANK_STD, min_run: int = BLANK_MIN_RUN, edge: float = EDGE_S) -> list[dict]:
    """[{start, end}] các đoạn khung đặc dài >= min_run mẫu, bỏ phần fade ở mép."""
    total = total if total is not None else len(stds) / fps
    runs, start = [], None
    for i, s in enumerate(list(stds) + [thresh + 1]):
        t = i / fps
        solid = s < thresh and edge <= t < total - edge
        if solid and start is None:
            start = i
        elif not solid and start is not None:
            if i - start >= min_run:
                runs.append({"start": round(start / fps, 1), "end": round(i / fps, 1)})
            start = None
    return runs


def scan_stds(path: Path) -> list[float]:
    import numpy as np
    proc = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf",
                           f"fps={SAMPLE_FPS},scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
                          capture_output=True, check=False)
    raw = np.frombuffer(proc.stdout, dtype=np.uint8)
    n = len(raw) // (W * H)
    return [float(x) for x in raw[: n * W * H].reshape(n, H, W).std(axis=(1, 2))]


def contact_sheet(path: Path, out: Path, total: float, every: float = SHEET_EVERY_S) -> int:
    from PIL import Image, ImageDraw
    import tempfile
    tiles = []
    with tempfile.TemporaryDirectory() as tmp:
        t = 0.5
        while t < total:
            f = Path(tmp) / f"{int(t)}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1",
                            "-vf", "scale=320:-1", str(f)], check=False)
            if f.exists():
                im = Image.open(f).convert("RGB").copy()
                ImageDraw.Draw(im).text((6, 6), f"{int(t // 60)}:{int(t % 60):02d}", fill="yellow")
                tiles.append(im)
            t += every
    cols = 6
    rows = max(1, (len(tiles) + cols - 1) // cols)
    sheet = Image.new("RGB", (cols * 324, rows * 184), "black")
    for k, im in enumerate(tiles):
        sheet.paste(im, ((k % cols) * 324, (k // cols) * 184))
    sheet.save(out, quality=80)
    return len(tiles)


def find_row(pid: str) -> dict | None:
    """plan_<id>.json trước; không có thì quét mọi plan_*.json (plan cũ gom nhiều bài, như upload_long)."""
    direct = DATA / f"plan_{pid}.json"
    files = ([direct] if direct.exists() else []) + [f for f in sorted(DATA.glob("plan_*.json")) if f != direct]
    for f in files:
        try:
            rows = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for r in rows if isinstance(rows, list) else [rows]:
            if isinstance(r, dict) and r.get("id") == pid:
                return r
    return None


def plan_digest(pid: str) -> str:
    row = find_row(pid)
    if row is None:
        return "missing"
    keys = ("script", "media", "visuals", "title", "thumbnail", "seo", "description", "chapters")
    payload = {k: row.get(k) for k in keys}
    if "qa_blank_ok" in row:   # có điều kiện: plan không khai thì digest giữ nguyên như trước
        payload["qa_blank_ok"] = row["qa_blank_ok"]
    if "overflow_allow" in row:
        payload["overflow_allow"] = row["overflow_allow"]
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def shotlist_path(pid: str) -> Path:
    return DATA / "shotlist" / f"{pid}.json"


def shotlist_digest(pid: str) -> str | None:
    """PR6: băm file shotlist (None khi plan không có shotlist -> cổng như cũ)."""
    p = shotlist_path(pid)
    return hashlib.sha1(p.read_bytes()).hexdigest() if p.is_file() else None


def load_shotlist(pid: str) -> dict | None:
    p = shotlist_path(pid)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def plan_issues(pid: str) -> list[str]:
    sys.path.insert(0, str(ROOT))
    import long_script_lint as L
    from library.tools.visual_schema import visual_empty
    row = find_row(pid)
    if row is None:
        return [f"plan_khong_thay: không tìm thấy plan có id {pid}"]
    out = [f"{code}: {msg}" for code, msg in L.visual_junk_warnings(row)]
    for sid, spec in (row.get("visuals") or {}).items():
        empty, missing = visual_empty(spec)
        if empty:
            out.append(f"visual_rong: câu {sid} thiếu {', '.join(missing)}")
    sl = load_shotlist(pid)
    if sl:   # PR6: mức CHẶN của bảng 2.8 chỉ khi plan có shotlist
        from tools.long import visual_gates as G
        out += G.block_issues(row, sl)
    return out


def blank_allowance(row: dict | None) -> float:
    """Plan khai `qa_blank_ok: {"max_s": 2.5, "why": "..."}` (vd Đêm nghe có khoảnh nghỉ tối giữa chương) thì khung
    trống ngắn hơn max_s không chặn. Thiếu lý do (chuỗi) hoặc max_s không phải số dương -> 0 (chặn như cũ);
    max_s bị kẹp ở BLANK_OK_MAX_S."""
    cfg = (row or {}).get("qa_blank_ok")
    if not isinstance(cfg, dict):
        return 0.0
    why, max_s = cfg.get("why"), cfg.get("max_s")
    if not isinstance(why, str) or not why.strip():
        return 0.0
    if isinstance(max_s, bool) or not isinstance(max_s, (int, float)) or max_s != max_s:   # bool, chuỗi, NaN
        return 0.0
    return max(0.0, min(float(max_s), BLANK_OK_MAX_S))


def render_meta(pid: str) -> dict:
    p = DATA / "out" / f"{pid}.render.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except (OSError, json.JSONDecodeError):
        return {}


def overflow_allow_reason(err: dict, allow: dict) -> str | None:
    """Lý do plan cho phép một chỗ tràn: khoá "87" = câu 87 (số câu cả video), "754.2s" = mốc giây (±1 s). Lý do rỗng
    hoặc không phải chuỗi -> không cho phép."""
    for k, why in (allow or {}).items():
        if not isinstance(why, str) or not why.strip():
            continue
        k = str(k).strip()
        if k.endswith("s"):
            try:
                if abs(float(k[:-1]) - float(err.get("t") or 0)) <= 1.0:
                    return why.strip()
            except ValueError:
                continue
        elif k.isdigit() and err.get("sid") == int(k):
            return why.strip()
    return None


OVERFLOW_ALLOW_WARN = 5   # plan miễn tràn chữ quá số chỗ này -> cảnh báo (không chặn): miễn nhiều thường là sửa plan dễ hơn


def overflow_allow_warnings(row: dict | None) -> list[str]:
    """Cảnh báo (không chặn) khi plan miễn quá OVERFLOW_ALLOW_WARN chỗ tràn qua `overflow_allow` (chỉ đếm khoá có lý do)."""
    allow = (row or {}).get("overflow_allow")
    if not isinstance(allow, dict):
        return []
    n = sum(1 for why in allow.values() if isinstance(why, str) and why.strip())
    if n <= OVERFLOW_ALLOW_WARN:
        return []
    return [f"plan miễn {n} chỗ tràn chữ qua overflow_allow (> {OVERFLOW_ALLOW_WARN}) -- nên sửa cảnh thay vì miễn"]


def overflow_issues(pid: str, row: dict | None = None) -> tuple[list[str], list[str]]:
    """Cổng tràn chữ BẮT BUỘC (17/12): bridge đo trước render (giữa mỗi cảnh có chữ, bộ đo chung với Short #887), kết quả
    nằm trong <id>.render.json. Có tràn, không đo được, hoặc render cũ chưa đo -> lỗi (không cho --approve).
    Lối thoát mức plan: `"overflow_allow": {"<câu>" | "<giây>s": "lý do"}` -> chỗ tràn đó thành dòng "cho phép" (in rõ).
    Trả (lỗi, chỗ được cho phép)."""
    sys.path.insert(0, str(ROOT))
    import hf_qa
    ov = render_meta(pid).get("overflow")
    if not isinstance(ov, dict):
        return ["tràn chữ: chưa kiểm tràn (render.json không có kết quả đo) -- render lại bằng bản bridge mới"], []
    if ov.get("ok") is None:
        return [f"tràn chữ: không đo được -- {str(ov.get('error') or '')[:200]} -- render lại"], []
    if ov.get("ok") is not False:
        return [], []
    allow = (row or {}).get("overflow_allow") or {}
    bad, ok = [], []
    for e in ov.get("errors") or []:
        line = hf_qa.overflow_issue_lines({"errors": [e]})[0]
        why = overflow_allow_reason(e, allow if isinstance(allow, dict) else {})
        (ok.append(f"{line} -- cho phép (overflow_allow): {why}") if why else bad.append(line))
    return bad, ok


def qa_path(pid: str) -> Path:
    return DATA / "out" / f"{pid}.qa_gate.json"


def run(pid: str) -> dict:
    mp4 = DATA / "out" / f"{pid}.mp4"
    if not mp4.exists():
        raise SystemExit(f"thiếu {mp4}")
    total = duration_s(mp4)
    blanks = blank_runs(scan_stds(mp4), total=total)
    row = find_row(pid)
    allow = blank_allowance(row)
    blank_ok, blank_bad = [], []
    for b in blanks:
        (blank_ok if b["end"] - b["start"] <= allow else blank_bad).append(b)
    ovf_bad, ovf_allowed = overflow_issues(pid, row)
    issues = [f"khung trống {b['start']}-{b['end']}s" for b in blank_bad] + plan_issues(pid) + ovf_bad
    sheet = DATA / "out" / f"{pid}.qa_sheet.jpg"
    n = contact_sheet(mp4, sheet, total)
    rep = {"id": pid, "mp4_sha256": mp4_digest(mp4), "plan_sha256": plan_digest(pid), "shotlist_sha1": shotlist_digest(pid),
           "duration_s": round(total, 1), "blank": blanks, "blank_ok": blank_ok,
           "blank_allow": {"max_s": allow, "why": (row or {}).get("qa_blank_ok", {}).get("why")} if allow else None,
           "issues": issues, "overflow_allowed": ovf_allowed, "warnings": overflow_allow_warnings(row), "sheet": str(sheet.relative_to(ROOT)), "sheet_tiles": n,
           "status": "fail" if issues else "pending_review", "approved": False,
           "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    qa_path(pid).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    return rep


def approve(pid: str) -> dict:
    p = qa_path(pid)
    if not p.exists():
        raise SystemExit("chưa chạy cổng QA — chạy không --approve trước")
    rep = json.loads(p.read_text(encoding="utf-8"))
    if rep.get("status") != "pending_review":
        raise SystemExit(f"không duyệt được: trạng thái {rep.get('status')} ({'; '.join(rep.get('issues') or [])})")
    if rep.get("mp4_sha256") != mp4_digest(DATA / "out" / f"{pid}.mp4"):
        raise SystemExit("mp4 đã đổi sau lần quét — chạy lại cổng QA")
    if rep.get("plan_sha256") != plan_digest(pid):
        raise SystemExit("plan đã đổi sau QA — chạy lại cổng QA")
    if rep.get("shotlist_sha1") != shotlist_digest(pid):
        raise SystemExit("shotlist đã đổi sau QA — chạy lại cổng QA")
    rep.update(status="approved", approved=True, approved_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    p.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.path.insert(0, str(ROOT))
    from tools.long import visual_ledger as VL
    row = find_row(pid) or {}
    sl = load_shotlist(pid)
    if sl:   # PR6: ghi sổ cái hình (chỉ plan có shotlist)
        VL.record(pid, row, sl, channel=row.get("series"), day=row.get("day"))
    variants = render_meta(pid).get("variants")
    if variants:   # 17/12: biến thể kho hiệu ứng thực dùng -> Long sau cùng kênh xoay sang biến thể ít dùng (mọi plan)
        VL.record_variants(pid, variants, channel=row.get("series"), day=row.get("day"))
    return rep


def upload_block_reason(pid: str, mp4: Path) -> str | None:
    """upload_long gọi: None = được đăng; chuỗi = lý do dừng."""
    p = qa_path(pid)
    if not p.exists():
        return f"chưa có cổng QA — chạy tools/long/qa_gate.py {pid}, xem tờ khung, rồi --approve"
    rep = json.loads(p.read_text(encoding="utf-8"))
    if not rep.get("approved"):
        return f"cổng QA chưa duyệt (trạng thái {rep.get('status')}: {'; '.join(rep.get('issues') or [])[:300]})"
    if not mp4.exists():
        return f"không thấy file mp4 {mp4.name}"
    if rep.get("mp4_sha256") != mp4_digest(mp4):
        return "mp4 khác bản đã duyệt QA — chạy lại tools/long/qa_gate.py và duyệt lại"
    if rep.get("plan_sha256") != plan_digest(pid):
        return "plan đã đổi sau QA — chạy lại tools/long/qa_gate.py và duyệt lại"
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan_id")
    ap.add_argument("--approve", action="store_true", help="Đánh dấu đã xem tờ khung (chỉ khi không có lỗi)")
    args = ap.parse_args(argv)
    rep = approve(args.plan_id) if args.approve else run(args.plan_id)
    print(f"{rep['id']}: {rep['status']} | {rep['duration_s']}s | tờ khung {rep['sheet']} ({rep['sheet_tiles']} ô)")
    for x in rep["issues"]:
        print(f"  !! {x}")
    for x in rep.get("overflow_allowed") or []:
        print(f"  (bỏ qua có lý do) {x}")
    for x in rep.get("warnings") or []:
        print(f"  (cảnh báo) {x}")
    return 0 if rep["status"] in ("pending_review", "approved") else 1


if __name__ == "__main__":
    raise SystemExit(main())
