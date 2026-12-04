"""`python -m intel <lệnh>`: selftest | migrate | status."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, config, quota, selftest, store


def _status(db: Path) -> dict:
    info: dict = {"version": __version__, "db": str(db), "db_exists": db.is_file(),
                  "schema_latest": store.migrations()[-1][0]}
    try:
        info["channels"] = config.channel_ids()
    except ValueError as exc:
        info["channels_error"] = str(exc)
    if not db.is_file():
        return info
    conn = store.connect_readonly(db)
    try:
        info["schema_version"] = store.schema_version(conn)
        if info["schema_version"] == info["schema_latest"]:
            tables = [row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
            info["rows"] = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}
            ledger = quota.QuotaLedger(conn, daily_cap=quota.daily_cap_from_env())
            info["quota"] = {"api": ledger.api, "used_today_pt": ledger.used(), "daily_cap": ledger.daily_cap}
            info["circuit_open"] = [row[0] for row in conn.execute(
                "SELECT host FROM http_host WHERE open_until > strftime('%s', 'now') ORDER BY host")]
    finally:
        conn.close()
    return info


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m intel", description="Máy research + analytics (nền, T1).")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest", help="tự kiểm ngoại tuyến (thư mục tạm, máy chủ giả cục bộ)")
    for name, text in (("migrate", "tạo/nâng cấp DB"), ("status", "trạng thái kho, không ghi gì")):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("--db", type=Path, default=None, help="mặc định $INTEL_HOME/db/intel.sqlite")
        if name == "status":
            cmd.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.cmd == "selftest":
        return selftest.run()
    db = args.db or config.db_path()
    if args.cmd == "migrate":
        conn = store.connect(db)
        try:
            applied = store.migrate(conn)
            print(f"{db}: schema v{store.schema_version(conn)}; vừa áp dụng {applied or 'không có gì'}")
        finally:
            conn.close()
        return 0
    info = _status(db)
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"intel {info['version']} · DB {info['db']}")
        print(f"kênh có khối intel: {', '.join(info.get('channels', [])) or info.get('channels_error', 'không')}")
        if not info["db_exists"]:
            print("chưa có DB: chạy `python -m intel migrate`")
        else:
            print(f"schema v{info['schema_version']} (mới nhất v{info['schema_latest']})")
            if "rows" not in info:
                print("schema cũ: chạy `python -m intel migrate`")
            else:
                filled = {table: count for table, count in info["rows"].items() if count}
                print(f"bảng: {len(info['rows'])}; có dữ liệu: {filled or 'chưa'}")
                print(f"quota {info['quota']['api']}: {info['quota']['used_today_pt']}/{info['quota']['daily_cap']} (ngày PT)")
                print(f"host đang ngắt mạch: {', '.join(info['circuit_open']) or 'không'}")
    return 0 if "channels_error" not in info else 1


if __name__ == "__main__":
    sys.exit(main())
