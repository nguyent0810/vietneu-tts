"""Khoá nội dung Short (PR8, sự cố bud001c 29/11): plan đã duyệt là NGUỒN SỰ THẬT, builder không được sinh lại.

Sự cố: thợ chạy builder ngoài git để sửa 8 ảnh nền -> builder sinh lại kịch bản/tiêu đề cả 62 bài, chỉ render 8 ->
plan + packaging lệch 54 video. Lớp này cho mọi builder/uploader Short (BUD ai_cards/statue_cards, FS kể…):

- `content_sha1(row, packaging)`: băm (script, title, insight, hashtags, cta, tags, tags_vi, source) — ảnh/lịch KHÔNG thuộc.
- `freeze(plan, packaging_dir, ids=None, approve=False)`: ghi `content_sha1` (+ `approved: true`) vào row.
- `guard_write_plan(rows, plan, channel, packaging_dir)`: thay `shortbuild.plan.write_plan` trong builder — row trên đĩa đã
  duyệt/khoá mà nội dung mới KHÁC thì ném `FrozenContentError`, KHÔNG ghi gì; giữ dấu duyệt/sha cho row không đổi.
- `row_for_render(plan, rid, packaging_dir)`: đọc đúng MỘT row (+ packaging) để render lại, không sinh lại.
- `stamp_render(out_dir, rid, row)`: ghi `content_sha1` vào `out/<rid>.render.json` lúc render.
- `upload_block_reason(out_dir, row)`: uploader gọi — sidecar có sha mà plan/packaging hiện tại khác -> chặn đăng.
- `mismatch_report(plan, packaging_dir, out_dir)`: báo bao nhiêu row lệch (chỉ đọc).

    .venv/bin/python -m tools.short.frozen_plan freeze  output/cl_staging/bud/plan_001c_bud_dot5_1216.json --approve [--ids a,b]
    .venv/bin/python -m tools.short.frozen_plan report  output/cl_staging/bud/plan_001c_bud_dot5_1216.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTENT_KEYS = ("script", "title", "insight", "hashtags", "cta", "tags", "tags_vi", "source")


class FrozenContentError(RuntimeError):
    """Builder định ghi đè nội dung của row đã duyệt/khoá."""


def _norm(v):
    if isinstance(v, str):
        return " ".join(v.split())
    if isinstance(v, list):
        return [_norm(x) for x in v]
    return v


def content_sha1(row: dict, packaging: dict | None = None) -> str:
    """Băm nội dung xuất bản của một row: plan + packaging (sidecar thắng khi trùng khoá). Ảnh, ngày giờ, style không tính."""
    merged = {**(row or {}), **(packaging or {})}
    payload = {k: _norm(merged.get(k)) for k in CONTENT_KEYS if merged.get(k) not in (None, "", [])}
    return hashlib.sha1(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def load_rows(plan: Path) -> list[dict]:
    data = json.loads(Path(plan).read_text(encoding="utf-8"))
    return [r for r in (data if isinstance(data, list) else []) if isinstance(r, dict) and r.get("id")]


def load_packaging(packaging_dir: Path | None, rid: str) -> dict:
    if not packaging_dir:
        return {}
    p = Path(packaging_dir) / f"{rid}.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except (OSError, json.JSONDecodeError):
        return {}


def write_plan(rows, plan_path, *, channel: str, packaging_dir=None, media_credits=None):
    """Ghi plan như `shortbuild.plan.write_plan` (cùng khuôn sidecar packaging), không kiểm khoá. Dùng `guard_write_plan`."""
    from shortbuild.plan import write_plan as _write
    return _write(rows, plan_path, channel=channel, packaging_dir=packaging_dir, media_credits=media_credits)


def frozen_rows(rows: list[dict]) -> dict[str, dict]:
    return {r["id"]: r for r in rows if r.get("approved") or r.get("content_sha1")}


def changed_frozen(old_rows: list[dict], new_rows: list[dict], packaging_dir: Path | None = None) -> list[str]:
    """Id các row đã khoá trên đĩa mà nội dung mới khác (so bằng content_sha1, packaging hiện có tính vào cả hai bên)."""
    old = frozen_rows(old_rows)
    out = []
    for r in new_rows:
        o = old.get(r.get("id"))
        if not o:
            continue
        pk = load_packaging(packaging_dir, r["id"])
        if content_sha1(r, pk) != (o.get("content_sha1") or content_sha1(o, pk)):
            out.append(r["id"])
    return out


def guard_write_plan(rows, plan_path, *, channel: str, packaging_dir=None, media_credits=None, force: bool = False):
    """Builder gọi thay `write_plan`: row đã duyệt/khoá mà nội dung đổi -> dừng, không ghi; row giữ nguyên thì chép lại
    `approved`/`content_sha1`; row mới ghi bình thường. `force=True` chỉ khi Lead cố ý bỏ khoá (ghi lý do ở ticket)."""
    plan_path = Path(plan_path)
    old = load_rows(plan_path) if plan_path.exists() else []
    bad = changed_frozen(old, list(rows), packaging_dir)
    if bad and not force:
        raise FrozenContentError(f"{len(bad)} row đã duyệt bị builder đổi nội dung (script/title/packaging): {bad[:12]} — "
                                 f"không ghi plan. Sửa ảnh/lịch thì giữ nguyên lời; muốn đổi lời phải bỏ duyệt (force) và duyệt lại.")
    keep = frozen_rows(old)
    out = []
    for r in rows:
        r = dict(r)
        o = keep.get(r.get("id"))
        if o and r["id"] not in bad:   # row không đổi: dấu duyệt + sha TRÊN ĐĨA thắng (builder sinh lại khung có thể bỏ/False)
            r["approved"] = bool(o.get("approved", False))
            r["content_sha1"] = o.get("content_sha1") or content_sha1(r, load_packaging(packaging_dir, r["id"]))
        out.append(r)
    # `shortbuild.write_plan` ghi lại sidecar packaging bằng khung trống -> mất title/insight/cta Lead điền (ghi chú 03/11).
    # Giữ packaging cũ: trường Lead thắng, chỉ nhận `slot_utc`/`media_credits` mới.
    before = {r["id"]: load_packaging(packaging_dir, r["id"]) for r in out} if packaging_dir else {}
    result = write_plan(out, plan_path, channel=channel, packaging_dir=packaging_dir, media_credits=media_credits)
    for rid, old_side in before.items():
        if not old_side:
            continue
        side_path = Path(packaging_dir) / f"{rid}.json"
        fresh = load_packaging(packaging_dir, rid)
        merged = {**fresh, **old_side}
        for k in ("slot_utc", "media_credits"):
            if fresh.get(k):
                merged[k] = fresh[k]
        side_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def freeze(plan_path, packaging_dir=None, ids: set[str] | None = None, approve: bool = False) -> list[str]:
    """Ghi `content_sha1` (và `approved: true` nếu `approve`) cho các row (mặc định mọi row). Trả về id đã khoá."""
    plan_path = Path(plan_path)
    rows = load_rows(plan_path)
    done = []
    for r in rows:
        if ids and r["id"] not in ids:
            continue
        r["content_sha1"] = content_sha1(r, load_packaging(packaging_dir, r["id"]))
        if approve:
            r["approved"] = True
        done.append(r["id"])
    plan_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return done


def row_for_render(plan_path, rid: str, packaging_dir=None) -> dict:
    """Row để render/re-render: đúng nội dung trên đĩa (+ packaging), không sinh lại; thiếu -> KeyError."""
    for r in load_rows(Path(plan_path)):
        if r.get("id") == rid:
            return {**r, **load_packaging(packaging_dir, rid)}
    raise KeyError(f"không có row {rid} trong {plan_path}")


def stamp_render(out_dir, rid: str, row: dict, packaging: dict | None = None) -> Path:
    """Ghi `content_sha1` (+ title) vào `out/<rid>.render.json`, giữ các khoá sẵn có (bgm, lufs…)."""
    p = Path(out_dir) / f"{rid}.render.json"
    meta = {}
    if p.is_file():
        try:
            meta = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            meta = {}
    meta.update(content_sha1=content_sha1(row, packaging), title=str((packaging or {}).get("title") or row.get("title") or ""))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def render_sha(out_dir, rid: str) -> str | None:
    p = Path(out_dir) / f"{rid}.render.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("content_sha1") if p.is_file() else None
    except (OSError, json.JSONDecodeError):
        return None


def upload_block_reason(out_dir, row: dict, *, packaging_dir=None, strict: bool = False) -> str | None:
    """None = được đăng. Chuỗi = lý do chặn: sidecar render có `content_sha1` khác nội dung plan/packaging hiện tại
    (tiêu đề/lời sẽ lệch video). `packaging_dir`: tự gộp sidecar packaging (không phụ thuộc uploader đã `r.update` hay chưa).
    Không sidecar sha -> None (hành vi cũ) trừ `strict`."""
    rid = str(row.get("id"))
    rendered = render_sha(out_dir, rid)
    now = content_sha1(row, load_packaging(packaging_dir, rid) if packaging_dir else None)
    if rendered is None:
        return f"{rid}: render.json chưa có content_sha1 (render bằng builder chưa khoá)" if strict else None
    if rendered != now:
        return f"{rid}: content_sha1 plan/packaging {now[:10]} ≠ video đã render {rendered[:10]} — tiêu đề/lời lệch video, render lại hoặc khôi phục plan"
    return None


def mismatch_report(plan_path, packaging_dir=None, out_dir=None) -> dict:
    rows = load_rows(Path(plan_path))
    rep = {"ok": [], "mismatch": [], "no_sidecar": []}
    for r in rows:
        merged = {**r, **load_packaging(packaging_dir, r["id"])}
        rs = render_sha(out_dir, r["id"]) if out_dir else None
        if rs is None:
            rep["no_sidecar"].append(r["id"])
        elif rs != content_sha1(merged):
            rep["mismatch"].append(r["id"])
        else:
            rep["ok"].append(r["id"])
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["freeze", "report"])
    ap.add_argument("plan")
    ap.add_argument("--packaging", default=None, help="thư mục packaging (mặc định <thư mục plan>/packaging)")
    ap.add_argument("--out", default=None, help="thư mục out có <id>.render.json (mặc định <thư mục plan>/out)")
    ap.add_argument("--ids", default="")
    ap.add_argument("--approve", action="store_true")
    a = ap.parse_args(argv)
    plan = Path(a.plan)
    pack = Path(a.packaging) if a.packaging else plan.parent / "packaging"
    out = Path(a.out) if a.out else plan.parent / "out"
    if a.cmd == "freeze":
        done = freeze(plan, pack, set(x for x in a.ids.split(",") if x) or None, a.approve)
        print(f"{plan.name}: khoá {len(done)} row" + (" (approved)" if a.approve else ""))
        return 0
    rep = mismatch_report(plan, pack, out)
    print(f"{plan.name}: khớp {len(rep['ok'])} | LỆCH {len(rep['mismatch'])} {rep['mismatch'][:12]} | chưa có sidecar sha {len(rep['no_sidecar'])}")
    return 1 if rep["mismatch"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
