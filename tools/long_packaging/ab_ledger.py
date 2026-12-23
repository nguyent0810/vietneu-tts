#!/usr/bin/env python3
"""Sổ ghi chép thử nghiệm A/B tiêu đề và thumbnail (Test & Compare).

Đọc và ghi sổ packaging_ab.jsonl:
- Video ID / Key
- Các phương án A/B/C (tiêu đề, thumbnail) và chế độ thử (mode: thumb | title | both,
  đúng ba chip của Test & Compare; both = mỗi ô một cặp tiêu đề + thumbnail)
- Ngày bắt đầu, ngày kết thúc
- Impressions, CTR từng phương án
- Bên thắng (winner)
Sổ dữ liệu nằm ngoài git (output/cl_staging/long/packaging_ab.jsonl), mã nằm trong git.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_LEDGER_FILE = "output/cl_staging/long/packaging_ab.jsonl"
MODES = ("thumb", "title", "both")
VARIANT_KEYS = ("A", "B", "C")


def get_default_ledger_path() -> Path:
    env_path = os.environ.get("PACKAGING_AB_LEDGER_PATH")
    if env_path:
        return Path(env_path)
    return Path(DEFAULT_LEDGER_FILE)


def load_ledger(ledger_path: Optional[Path | str] = None) -> list[dict[str, Any]]:
    """Đọc toàn bộ bản ghi từ file jsonl."""
    p = Path(ledger_path) if ledger_path else get_default_ledger_path()
    if not p.exists():
        return []
    entries = []
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return entries


def save_ledger(entries: list[dict[str, Any]], ledger_path: Optional[Path | str] = None) -> None:
    """Lưu toàn bộ bản ghi vào file jsonl."""
    p = Path(ledger_path) if ledger_path else get_default_ledger_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        for entry in entries:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def check_variants(variants: dict[str, Any], mode: str = "") -> None:
    """Phương án chỉ là A, B, C; có C thì phải có A và B. Có mode (một thử nghiệm Test & Compare thật)
    thì cần ít nhất A và B (2–3 ô, ô 1 là bản đang chạy)."""
    keys = set(variants or {})
    bad = keys - set(VARIANT_KEYS)
    if bad:
        raise ValueError(f"phương án lạ {sorted(bad)}; chỉ nhận {VARIANT_KEYS}")
    if "C" in keys and not {"A", "B"} <= keys:
        raise ValueError("có phương án C thì phải có A và B")
    if mode and not {"A", "B"} <= keys:
        raise ValueError(f"mode {mode} cần ít nhất phương án A và B")


def check_result(rec: dict[str, Any], updates: dict[str, Any]) -> None:
    """Bên thắng và số liệu chỉ cho phương án có trong bản ghi (vd không --winner C khi không có variants.C)."""
    have = set(rec.get("variants") or {})
    winner = updates.get("winner")
    if winner and winner not in ("PENDING", "DRAW") and have and winner not in have:
        raise ValueError(f"bên thắng {winner} không có trong phương án {sorted(have)}")
    for field in ("impressions", "ctr"):
        extra = set(updates.get(field) or {}) - have
        if have and extra:
            raise ValueError(f"{field} cho phương án không có trong bản ghi: {sorted(extra)}")


def _matches(e: dict[str, Any], video_or_key: str) -> bool:
    return bool(video_or_key) and (e.get("video_id") == video_or_key or e.get("key") == video_or_key)


def _find_index(entries: list[dict[str, Any]], video_or_key: str, pending_only: bool = False) -> int:
    """Ưu tiên bản ghi PENDING khớp video/key; không có thì (trừ khi pending_only) bản ghi CUỐI CÙNG khớp. -1 nếu không thấy."""
    hits = [i for i, e in enumerate(entries) if _matches(e, video_or_key)]
    pending = [i for i in hits if entries[i].get("winner") == "PENDING"]
    if pending:
        return pending[-1]
    if pending_only or not hits:
        return -1
    return hits[-1]


def add_entry(entry: dict[str, Any], ledger_path: Optional[Path | str] = None) -> dict[str, Any]:
    """Thêm một cuộc thử nghiệm A/B mới vào sổ."""
    if not entry.get("video_id") and not entry.get("key"):
        raise ValueError("Bản ghi A/B phải có video_id hoặc key.")
    mode = entry.get("mode") or ""
    if mode and mode not in MODES:
        raise ValueError(f"mode phải thuộc {MODES}")
    check_variants(entry.get("variants", {}), mode)

    now_iso = datetime.datetime.now().isoformat()
    record = {
        "video_id": entry.get("video_id", ""),
        "key": entry.get("key", ""),
        "mode": mode,
        "variants": entry.get("variants", {}),
        "start_date": entry.get("start_date") or datetime.date.today().isoformat(),
        "end_date": entry.get("end_date"),
        "impressions": entry.get("impressions", {}),
        "ctr": entry.get("ctr", {}),
        "winner": entry.get("winner", "PENDING"),
        "rule": entry.get("rule", ""),
        "notes": entry.get("notes", ""),
        "created_at": now_iso,
        "updated_at": now_iso,
    }

    entries = load_ledger(ledger_path)
    # Nếu đã có bản ghi cùng video_id và đang PENDING, cập nhật thay vì nhân đôi
    updated = False
    for i, e in enumerate(entries):
        if (record["video_id"] and e.get("video_id") == record["video_id"]) or (
            record["key"] and e.get("key") == record["key"]
        ):
            if e.get("winner") == "PENDING":
                record["created_at"] = e.get("created_at", now_iso)
                entries[i] = record
                updated = True
                break

    if not updated:
        entries.append(record)

    save_ledger(entries, ledger_path)
    return record


def update_entry(
    video_or_key: str, updates: dict[str, Any], ledger_path: Optional[Path | str] = None
) -> dict[str, Any]:
    """Cập nhật kết quả thử nghiệm A/B (impressions, ctr, winner, end_date...) của bản ghi PENDING.
    Chỉ còn bản đã đóng thì báo lỗi, không ghi đè kết quả cũ."""
    entries = load_ledger(ledger_path)
    target_idx = _find_index(entries, video_or_key, pending_only=True)

    if target_idx == -1:
        if _find_index(entries, video_or_key) != -1:
            raise KeyError(f"{video_or_key} không có thử nghiệm PENDING; bản đã đóng không ghi đè (mở bằng `add` trước).")
        raise KeyError(f"Không tìm thấy bản ghi cho {video_or_key} trong sổ A/B.")

    rec = entries[target_idx]
    check_result(rec, updates)
    for k, v in updates.items():
        if k in ("impressions", "ctr", "variants") and isinstance(v, dict):
            rec.setdefault(k, {}).update(v)
        else:
            rec[k] = v

    rec["updated_at"] = datetime.datetime.now().isoformat()
    entries[target_idx] = rec
    save_ledger(entries, ledger_path)
    return rec


def get_entry(video_or_key: str, ledger_path: Optional[Path | str] = None) -> Optional[dict[str, Any]]:
    """Lấy bản ghi A/B theo video_id hoặc key: bản PENDING nếu có, không thì bản cuối cùng khớp."""
    entries = load_ledger(ledger_path)
    i = _find_index(entries, video_or_key)
    return entries[i] if i != -1 else None


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Quản lý sổ A/B testing packaging_ab.jsonl")
    subparsers = parser.add_subparsers(dest="command")

    # list
    p_list = subparsers.add_parser("list", help="Liệt kê các cuộc thử nghiệm A/B")
    p_list.add_argument("--file", help="Đường dẫn file jsonl")
    p_list.add_argument("--active", action="store_true", help="Chỉ liệt kê bản ghi đang PENDING")

    # add
    p_add = subparsers.add_parser("add", help="Thêm cuộc thử nghiệm A/B mới")
    p_add.add_argument("--video", required=True, help="Video ID")
    p_add.add_argument("--key", default="", help="Video key (vd: L_fs_tv06)")
    p_add.add_argument("--var-a", required=True, help="Mô tả phương án A (title/thumb)")
    p_add.add_argument("--var-b", required=True, help="Mô tả phương án B (title/thumb)")
    p_add.add_argument("--var-c", help="Mô tả phương án C (ô 3 của Test & Compare, tuỳ chọn)")
    p_add.add_argument("--mode", choices=MODES, help="Chip Test & Compare: thumb | title | both (cặp tiêu đề + thumbnail)")
    p_add.add_argument("--start", help="Ngày bắt đầu (YYYY-MM-DD)")
    p_add.add_argument("--rule", default="", help="Mã luật thử nghiệm (vd: L1, L2)")
    p_add.add_argument("--notes", default="", help="Ghi chú thêm")
    p_add.add_argument("--file", help="Đường dẫn file jsonl")

    # close
    p_close = subparsers.add_parser("close", help="Đóng cuộc thử nghiệm và ghi nhận kết quả")
    p_close.add_argument("--video", required=True, help="Video ID hoặc key")
    p_close.add_argument("--winner", required=True, choices=["A", "B", "C", "DRAW"], help="Bên thắng")
    p_close.add_argument("--imp-a", type=int, help="Impressions của A")
    p_close.add_argument("--imp-b", type=int, help="Impressions của B")
    p_close.add_argument("--ctr-a", type=float, help="CTR % của A")
    p_close.add_argument("--ctr-b", type=float, help="CTR % của B")
    p_close.add_argument("--imp-c", type=int, help="Impressions của C")
    p_close.add_argument("--ctr-c", type=float, help="CTR % của C")
    p_close.add_argument("--end", help="Ngày kết thúc (YYYY-MM-DD)")
    p_close.add_argument("--notes", default="", help="Ghi chú kết quả")
    p_close.add_argument("--file", help="Đường dẫn file jsonl")

    args = parser.parse_args(argv)

    if args.command == "list" or not args.command:
        file_path = getattr(args, "file", None)
        active_only = getattr(args, "active", False)
        entries = load_ledger(file_path)
        if active_only:
            entries = [e for e in entries if e.get("winner") == "PENDING"]

        print(f"\n=== SỔ A/B PACKAGING ({len(entries)} bản ghi) ===")
        print(f"{'VIDEO/KEY':<18} | {'NGÀY BẮT ĐẦU':<12} | {'MODE':<5} | {'THẮNG':<7} | {'CTR A / B / C':<22} | {'GHI CHÚ'}")
        print("-" * 90)
        for e in entries:
            v_id = str(e.get("key") or e.get("video_id") or e.get("video") or e.get("yt") or "-")      # dòng cũ ghi "video"/"yt"
            s_date = str(e.get("start_date") or "-")[:10]
            winner = str(e.get("winner") or "-")
            ctr = e.get("ctr") or {}
            ctr_str = " / ".join(f"{ctr[k]:.2f}%" for k in VARIANT_KEYS if k in ctr) if "A" in ctr and "B" in ctr else "Chưa có"
            notes = str(e.get("notes") or "")[:25]
            mode = e.get("mode") or "-"
            print(f"{v_id:<18} | {s_date:<12} | {mode:<5} | {winner:<7} | {ctr_str:<22} | {notes}")
        print()
        return 0

    elif args.command == "add":
        variants = {"A": args.var_a, "B": args.var_b}
        if args.var_c:
            variants["C"] = args.var_c
        entry = {
            "video_id": args.video,
            "key": args.key,
            "mode": args.mode or "",
            "variants": variants,
            "start_date": args.start,
            "rule": args.rule,
            "notes": args.notes,
        }
        try:
            res = add_entry(entry, args.file)
        except ValueError as e:
            print(f"[LỖI] {e}", file=sys.stderr)
            return 2
        print(f"[OK] Đã ghi nhận thử nghiệm A/B cho {res.get('key') or res.get('video_id')}")
        return 0

    elif args.command == "close":
        updates: dict[str, Any] = {
            "winner": args.winner,
            "end_date": args.end or datetime.date.today().isoformat(),
        }
        imp = {k: v for k, v in (("A", args.imp_a), ("B", args.imp_b), ("C", args.imp_c)) if v is not None}
        if imp:
            updates["impressions"] = imp
        ctr = {k: v for k, v in (("A", args.ctr_a), ("B", args.ctr_b), ("C", args.ctr_c)) if v is not None}
        if ctr:
            updates["ctr"] = ctr

        if args.notes:
            updates["notes"] = args.notes

        try:
            res = update_entry(args.video, updates, args.file)
        except (KeyError, ValueError) as e:
            print(f"[LỖI] {e.args[0] if e.args else e}", file=sys.stderr)
            return 2
        print(f"[OK] Đã đóng thử nghiệm A/B cho {res.get('key') or res.get('video_id')}: bên thắng = {args.winner}")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
