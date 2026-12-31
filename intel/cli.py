"""`python -m intel <lệnh>`: selftest | migrate | status | radar | agent-pack | corpus-import | corpus-sync | brief | pr |
feeds | competitor."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from datetime import date, datetime, timezone

from . import __version__, config, decisions, quota, selftest, store


def _status(db: Path) -> dict:
    info: dict = {"version": __version__, "db": str(db), "db_exists": db.is_file(),
                  "schema_latest": store.migrations()[-1][0]}
    from . import budget
    try:
        configs = config.load_all()          # parse trọn khối intel trước: YAML hỏng thì báo lỗi, không in danh sách kênh
        info["channels"] = sorted(configs)
        info["free_tier"] = budget.estimate(configs)                 # #856: ước lượng free tier theo cấu hình kênh
    except ValueError as exc:
        info["channels_error"] = str(exc)
    if not db.is_file():
        if "free_tier" in info:
            info["free_tier_warnings"] = budget.warnings(info["free_tier"])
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
            info["free_tier_used"] = budget.usage(conn, datetime.now(timezone.utc), ledger.daily_cap)
            info["circuit_open"] = [row[0] for row in conn.execute(
                "SELECT host FROM http_host WHERE open_until > strftime('%s', 'now') ORDER BY host")]
        if "free_tier" in info:
            info["free_tier_warnings"] = budget.warnings(info["free_tier"], info.get("free_tier_used"))
    finally:
        conn.close()
    return info


def _radar(args) -> int:
    from . import radar
    from .http import ContactMissing
    now = None
    if args.now:
        now = datetime.fromisoformat(args.now.replace("Z", "+00:00"))
        if now.tzinfo is None:
            print("--now phải có múi giờ (vd 2026-12-04T16:00:00Z)", file=sys.stderr)
            return 2
    only = {name.strip() for name in args.only.split(",") if name.strip()} if args.only else None
    known = {name for name, _ in radar.SOURCES}
    if only and only - known:
        print(f"nguồn lạ: {sorted(only - known)}; có: {sorted(known)}", file=sys.stderr)
        return 2
    if args.fixtures:
        out = args.out or Path(tempfile.mkdtemp(prefix="intel_radar_"))
        if only:
            print("--only không dùng chung với --fixtures", file=sys.stderr)
            return 2
        report = radar.run_fixtures(args.fixtures, out, args.db, now)
    else:
        out = args.out or config.home() / "outbox"
        conn = store.open_db(args.db or config.db_path())
        try:
            ctx = radar.live_context(conn, now)
            try:                                # sổ quyết định của Lead hỏng thì báo cáo ngày vẫn phải ra
                decisions.refresh()
                book = decisions.read(decisions.path())
                print(f"sổ quyết định: {decisions.sync(conn, book, ctx.now)} mã" + (f", bỏ {book.bad} dòng hỏng" if book.bad else ""))
            except Exception as exc:  # noqa: BLE001
                print(f"cảnh báo: không nạp được sổ quyết định ({type(exc).__name__})", file=sys.stderr)
            report = radar.run(ctx, out, only=only)
        except ContactMissing as exc:
            print(f"không chạy: {exc}", file=sys.stderr)
            return 2
        finally:
            conn.close()
    for result in report["results"]:
        print(f"  {result.status:<8}{result.name}: {result.items} mục{' · ' + result.note if result.note else ''}")
    for kenh, data in report["public"]["channels"].items():
        print(f"  {kenh}: {len(data['candidates'])} đề ứng viên, {data['blocked']['count']} mục bị chặn, "
              f"{len(data['already_on_channel'])} đề đã có trên kênh")
    print(f"báo cáo {report['date']}: {report['paths']['md']}")
    if report.get("agent"):
        print(f"gói agent: {len(report['agent'])} kênh -> {out / 'public' / 'agent'}")
    if report.get("agent_error"):
        print(f"cảnh báo: gói agent hỏng ({report['agent_error']})", file=sys.stderr)
    if args.show:
        print(report["markdown"])
    return 0


def _now(text: str | None) -> datetime:
    if not text:
        return datetime.now(timezone.utc)
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("--now phải có múi giờ (vd 2026-12-04T16:00:00Z)")
    return moment


def _competitor(args) -> int:
    """Lệnh Lead: list | mute | unmute | add | cleanup. Chỉ ghi DB của intel, không gọi YouTube (trừ cleanup --fetch)."""
    from .sources import competitors as comp
    try:
        now = _now(args.now)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    kenhs = config.channel_ids()
    kenh = getattr(args, "kenh", None)
    if kenh is not None and kenh not in kenhs:
        print(f"kênh lạ: {kenh}; có: {', '.join(kenhs)}", file=sys.stderr)
        return 2
    conn = store.open_db(args.db or config.db_path())
    try:
        stamp = store.iso(now)
        if args.action == "list":
            print(comp.render(comp.table(conn, now, kenh), comp.LIST_COLUMNS))
            return 0
        if args.action in ("mute", "unmute"):
            try:
                count = comp.set_status(conn, kenh, args.ident, "muted" if args.action == "mute" else "active", stamp)
            except comp.NotFound as exc:
                print(exc, file=sys.stderr)
                return 1
            print(f"{kenh}: {args.action} {args.ident} ({count} dòng)")
            return 0
        if args.action == "add":
            try:
                state = comp.add(conn, kenh, args.ident, args.name, stamp)
            except ValueError as exc:
                print(exc, file=sys.stderr)
                return 2
            print(f"{kenh}: thêm {args.ident} -> {state}"
                  + (" (vòng radar sau đổi handle ra channel_id)" if state == "pending" else ""))
            return 0
        # cleanup: dọn lần đầu, mặc định chỉ in kế hoạch
        configs = config.load_all()
        fetch = None
        if args.fetch:
            from . import radar
            from .http import ContactMissing
            from .sources import yt_api
            try:
                ctx = radar.live_context(conn, now)
            except ContactMissing as exc:
                print(f"không chạy --fetch: {exc}", file=sys.stderr)
                return 2
            key = yt_api.api_key(ctx.env)
            if not key:
                print(f"--fetch cần {yt_api.ENV_KEY}", file=sys.stderr)
                return 2
            api = yt_api.Api(ctx, key, job="competitor_cleanup")

            stop = {"quota": False}

            def fetch(channel_id: str) -> list[str]:
                if stop["quota"]:
                    return []
                try:
                    return yt_api.fetch_titles(api, channel_id)
                except yt_api.SourceError:
                    return []
                except quota.QuotaExceeded as exc:
                    stop["quota"] = True
                    print(f"cảnh báo: hết quota, ngừng lấy thêm tiêu đề ({exc})", file=sys.stderr)
                    return []
        plan = comp.cleanup_plan(conn, configs, kenh, fetch=fetch)
        print(comp.render(plan, comp.CLEANUP_COLUMNS))
        counts = {action: sum(1 for item in plan if item["action"] == action) for action in ("mute", "keep", "skip")}
        print(f"{len(plan)} đối thủ auto đang active: mute {counts['mute']}, giữ {counts['keep']}, thiếu dữ liệu {counts['skip']}")
        if args.apply:
            print(f"đã mute {comp.apply_cleanup(conn, plan, stamp)} kênh")
        else:
            print("chạy thử: chưa ghi gì; thêm --apply để mute")
        return 0
    finally:
        conn.close()


def _agent_pack(args) -> int:
    """Gói thống kê gọn cho agent (đọc DB, ghi <home>/outbox/{public,private}/agent/). radar cũng gọi sẵn ở cuối."""
    from .report import agent
    env = dict(os.environ)
    if args.home:
        env["INTEL_HOME"] = str(args.home)
    try:
        now = _now(args.now)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    db = args.db or config.db_path(env)
    if not db.is_file():
        print(f"chưa có DB: {db}", file=sys.stderr)
        return 2
    out = args.out or config.home(env) / "outbox"
    conn = store.connect_readonly(db)
    try:
        written = agent.run(conn, config.load_all(), now, out, env=env)
    finally:
        conn.close()
    for kenh, paths in written.items():
        print(f"  {kenh}: {paths['json']} ({paths['json'].stat().st_size} byte), {paths['md']}")
    return 0


def _feeds(args) -> int:
    from .report import feeds
    env = dict(os.environ)
    if args.home:
        env["INTEL_HOME"] = str(args.home)
    now = datetime.now(timezone.utc)
    if args.now:
        now = datetime.fromisoformat(args.now.replace("Z", "+00:00"))
        if now.tzinfo is None:
            print("--now phải có múi giờ (vd 2026-12-04T16:00:00Z)", file=sys.stderr)
            return 2
    db = args.db or config.db_path(env)
    if not db.is_file():
        print(f"chưa có DB: {db}", file=sys.stderr)
        return 2
    out = args.out or feeds.out_dir(env)
    conn = store.connect_readonly(db)
    try:
        counts = feeds.run(conn, config.load_all(), now, out)
    finally:
        conn.close()
    for kenh, count in counts.items():
        print(f"  {kenh}: {count} video -> {out / (kenh + '.xml')}")
    return 0


def _corpus_sync(args) -> int:
    from . import radar
    from .http import ContactMissing
    from .sources import own_channel
    try:
        now = _now(args.now)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    if args.search_pages < 0:
        print("--search-pages phải >= 0", file=sys.stderr)
        return 2
    conn = store.open_db(args.db or config.db_path())
    try:
        try:
            ctx = radar.live_context(conn, now)
        except ContactMissing as exc:
            print(f"không chạy: {exc}", file=sys.stderr)
            return 2
        if args.kenh == "all":
            kenhs = own_channel.default_kenhs(ctx.configs, ctx.env)
            if not kenhs:
                print("không kênh nào có file token chỉ-đọc", file=sys.stderr)
                return 2
        elif args.kenh in ctx.configs:
            kenhs = [args.kenh]
        else:
            print(f"kênh lạ: {args.kenh}; có: {', '.join(sorted(ctx.configs))}, all", file=sys.stderr)
            return 2
        results = own_channel.run(ctx, kenhs, full=args.full, search_pages=args.search_pages)
    finally:
        conn.close()
    for kenh, info in results.items():
        if "error" in info:
            print(f"  {kenh}: LỖI {info['error']}")
        else:
            print(f"  {kenh}: playlist {info['listed']} video, search {info['searched']} ({info['search']}), "
                  f"nạp {info['imported']} tiêu đề vào corpus chống trùng")
    return 0 if all("error" not in info for info in results.values()) else 1


def _brief(args) -> int:
    from datetime import date as _date
    from .report import brief
    from .sources.base import VN
    env = dict(os.environ)
    if args.home:
        env["INTEL_HOME"] = str(args.home)
    try:
        day = _date.fromisoformat(args.date) if args.date else datetime.now(VN).date()
    except ValueError:
        print("--date phải là YYYY-MM-DD", file=sys.stderr)
        return 2
    path = brief.run_safe(day, env=env, force=args.force, log=lambda text: print(text, flush=True))
    return 0 if path else 1


def _decide(args) -> int:
    """Lead ghi "đã lấy / đã loại / để sau" vào `docs/intel/decisions.jsonl` của bản clone này (rồi commit qua PR)."""
    from .sources.base import VN
    if args.kenh not in config.channel_ids() or not decisions.code_ok(args.ma):
        print("kênh lạ, hoặc mã không phải mã video YouTube (11 ký tự) hay mã đề (12 ký tự)", file=sys.stderr)
        return 2
    day = args.date or datetime.now(VN).date()
    target = decisions.append(args.kenh, args.ma, args.quyet, args.ly_do, day)
    print(f"đã ghi {decisions.REL_PATH}: {args.kenh} {args.ma} {args.quyet} "
          f"({len(decisions.read(target).hidden(args.kenh, day))} mã đang ẩn khỏi bản tin {args.kenh})")
    return 0


def _dashed(argv: list[str]) -> list[str]:
    """`decide`: mã video và lý do đều có thể bắt đầu bằng "-", mà argparse coi chữ như vậy là cờ. Gắn giá trị vào cờ của nó
    ("--ly-do=…") và đưa mã ra sau "--"."""
    if "--" in argv:
        return argv
    flags, words, code, rest = [], [], [], iter(argv)
    for word in rest:
        if word in ("--ly-do", "--date"):
            value = next(rest, None)
            flags.append(word if value is None else f"{word}={value}")
        elif not code and word.startswith("-") and decisions.code_ok(word):
            code = ["--", word]
        else:
            words.append(word)
    return words + flags + code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m intel", description="Máy research + analytics (T1 nền, T2 radar đề nóng).")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest", help="tự kiểm ngoại tuyến (thư mục tạm, máy chủ giả cục bộ)")
    for name, text in (("migrate", "tạo/nâng cấp DB"), ("status", "trạng thái kho, không ghi gì")):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("--db", type=Path, default=None, help="mặc định $INTEL_HOME/db/intel.sqlite")
        if name == "status":
            cmd.add_argument("--json", action="store_true")
    radar_cmd = sub.add_parser("radar", help="radar đề nóng: thu nguồn, chấm điểm, dựng báo cáo ngày")
    radar_cmd.add_argument("--db", type=Path, default=None, help="mặc định $INTEL_HOME/db/intel.sqlite (với --fixtures: DB tạm)")
    radar_cmd.add_argument("--fixtures", type=Path, default=None, help="chạy ngoại tuyến trên thư mục fixture (không gọi mạng)")
    radar_cmd.add_argument("--out", type=Path, default=None, help="thư mục ghi báo cáo; mặc định $INTEL_HOME/outbox")
    radar_cmd.add_argument("--now", default=None, help="thời điểm ISO-8601 có múi giờ (mặc định: bây giờ, hoặc mốc của fixture)")
    radar_cmd.add_argument("--only", default=None, help="chỉ chạy các nguồn này, cách nhau dấu phẩy")
    radar_cmd.add_argument("--print", action="store_true", dest="show", help="in báo cáo markdown ra màn hình")
    agent_cmd = sub.add_parser("agent-pack", help="gói thống kê gọn cho agent (≤ 3 KB/kênh); radar đã tự chạy ở cuối")
    agent_cmd.add_argument("--home", type=Path, default=None, help="mặc định $INTEL_HOME")
    agent_cmd.add_argument("--db", type=Path, default=None, help="mặc định <home>/db/intel.sqlite")
    agent_cmd.add_argument("--out", type=Path, default=None, help="mặc định <home>/outbox")
    agent_cmd.add_argument("--now", default=None, help="thời điểm ISO-8601 có múi giờ (mặc định: bây giờ)")
    corpus_cmd = sub.add_parser("corpus-import", help="nạp tiêu đề video của kênh mình (file kiểu hf_novelty) để chống trùng")
    corpus_cmd.add_argument("--db", type=Path, default=None)
    corpus_cmd.add_argument("--kenh", required=True)
    corpus_cmd.add_argument("--json", type=Path, required=True, dest="source", help='file {"videos": [{"id", "title"}]}')
    corpus_cmd.add_argument("--channel-id", default=None)
    sync_cmd = sub.add_parser("corpus-sync", help="nạp video kênh mình (kể cả riêng tư/hẹn giờ) qua token OAuth chỉ-đọc",
                              description="Token chỉ-đọc: $INTEL_YT_RO_DIR/<kênh>.json (mặc định ~/.config/intel/yt_ro). "
                                          "Cùng đường ghi với corpus-import; trừ sổ quota như radar.")
    sync_cmd.add_argument("--db", type=Path, default=None, help="mặc định $INTEL_HOME/db/intel.sqlite")
    sync_cmd.add_argument("--kenh", default="all",
                          help="fs | bud | vsd | … | all (mặc định: mọi kênh có file token; để chạy qua intel-job@corpus-sync)")
    sync_cmd.add_argument("--full", action="store_true", help="đi hết playlist uploads và bỏ giãn cách 7 ngày của search")
    sync_cmd.add_argument("--search-pages", type=int, default=1, help="số trang search.list forMine (100 đơn vị/trang); 0 = tắt")
    sync_cmd.add_argument("--now", default=None, help=argparse.SUPPRESS)
    brief_cmd = sub.add_parser("brief", help="bản tin sáng TƯ VẤN FS/BUD/VSD qua Cloudflare Workers AI (dự phòng tất định)",
                               description="Đọc outbox/public/daily/<ngày>.json, ghi outbox/public/brief/<ngày>.md. Khoá: "
                                           "$CF_ACCOUNT_ID, $CF_AI_TOKEN; mô hình: $INTEL_BRIEF_MODELS (phẩy). Không bao giờ hỏng.")
    brief_cmd.add_argument("--date", default=None, help="YYYY-MM-DD (mặc định: hôm nay giờ VN)")
    brief_cmd.add_argument("--home", type=Path, default=None, help="mặc định $INTEL_HOME")
    brief_cmd.add_argument("--force", action="store_true", help="viết lại dù đã có bản tin của ngày")
    pr_cmd = sub.add_parser("pr", help="PR cuốn chiếu intel/daily: chép outbox/public vào docs/intel/ (--merge: tự merge sau kiểm)",
                            description="Dựng lại nhánh intel/daily từ origin/main, mỗi ngày chờ một commit, push "
                                        "--force-with-lease, mở/sửa PR; --merge thì kiểm thuật toán rồi merge, trượt thì "
                                        "gắn nhãn intel-hold (mã 4). Token: $INTEL_GH_TOKEN. Đổi đích (test): "
                                        "$INTEL_GH_REPO, $INTEL_GH_API, $INTEL_GH_REMOTE.")
    pr_cmd.add_argument("--home", type=Path, default=None, help="mặc định $INTEL_HOME")
    pr_cmd.add_argument("--today", default=None, help="ngày hôm nay YYYY-MM-DD (mặc định: giờ Việt Nam)")
    pr_cmd.add_argument("--dry-run", action="store_true", help="dựng commit, kiểm cổng, không push, không sửa PR")
    pr_cmd.add_argument("--merge", action="store_true", help="sau khi mở/sửa PR: kiểm thuật toán rồi tự merge (không LLM)")
    pr_cmd.add_argument("--brief", action="store_true", help="viết bản tin sáng của hôm nay trước khi chép outbox")
    decide_cmd = sub.add_parser("decide", help="Lead ghi quyết định cho một đề trong bản tin: lay | loai | de_sau")
    decide_cmd.add_argument("quyet", choices=("lay", "loai", "de_sau"))
    decide_cmd.add_argument("kenh")
    decide_cmd.add_argument("ma", help="mã video in dưới mỗi đề trong bản tin, hoặc mã đề 12 ký tự trong báo cáo ngày")
    decide_cmd.add_argument("--ly-do", default="", help="ngắn; sổ nằm trong git công khai nên đừng ghi tên bài chưa đăng")
    decide_cmd.add_argument("--date", type=date.fromisoformat)
    comp_cmd = sub.add_parser("competitor", help="Lead quản lý đối thủ: list | mute | unmute | add | cleanup",
                              description="Đối thủ của từng kênh. mute = status 'muted' (giữ dữ liệu, feeds/radar bỏ qua); "
                                          "add = đối thủ cố định origin 'fixed' (@handle chờ vòng radar sau đổi ra channel_id); "
                                          "cleanup = chạy bộ lọc liên quan trên đối thủ auto đang active, mặc định chỉ in.")
    comp_sub = comp_cmd.add_subparsers(dest="action", required=True)
    for name, text in (("list", "bảng gọn: tên, origin, status, số video 28 ngày, trung vị view"),
                       ("mute", "tắt một đối thủ (không xoá dữ liệu)"), ("unmute", "bật lại đối thủ đã tắt"),
                       ("add", "thêm đối thủ cố định"), ("cleanup", "dọn lần đầu: mute kênh trượt bộ lọc liên quan")):
        action = comp_sub.add_parser(name, help=text)
        action.add_argument("--db", type=Path, default=None, help="mặc định $INTEL_HOME/db/intel.sqlite")
        action.add_argument("--now", default=None, help=argparse.SUPPRESS)
        if name in ("list", "cleanup"):
            action.add_argument("kenh", nargs="?", default=None, help="bỏ trống = mọi kênh")
        else:
            action.add_argument("kenh")
            action.add_argument("ident", metavar="channel_id|@handle")
        if name == "add":
            action.add_argument("--name", default=None, help="tên hiển thị")
        if name == "cleanup":
            action.add_argument("--apply", action="store_true", help="ghi thật (mặc định chỉ in kế hoạch)")
            action.add_argument("--fetch", action="store_true",
                                help="kênh có < 5 tiêu đề trong DB thì lấy thêm qua playlistItems (1 đơn vị/kênh, cần khoá API)")
    feeds_cmd = sub.add_parser("feeds", help="xuất Atom video đối thủ 7 ngày theo kênh cho FreshRSS (chỉ dữ liệu công khai)")
    feeds_cmd.add_argument("--home", type=Path, default=None, help="mặc định $INTEL_HOME")
    feeds_cmd.add_argument("--db", type=Path, default=None, help="mặc định <home>/db/intel.sqlite")
    feeds_cmd.add_argument("--out", type=Path, default=None, help="mặc định $INTEL_FEEDS_DIR, không có thì <home>/feeds")
    feeds_cmd.add_argument("--now", default=None, help="thời điểm ISO-8601 có múi giờ (mặc định: bây giờ)")
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["decide"]:
        argv = _dashed(argv)
    args = parser.parse_args(argv)

    if args.cmd == "decide":
        return _decide(args)
    if args.cmd == "competitor":
        return _competitor(args)

    if args.cmd == "selftest":
        return selftest.run()
    if args.cmd == "radar":
        return _radar(args)
    if args.cmd == "feeds":
        return _feeds(args)
    if args.cmd == "agent-pack":
        return _agent_pack(args)
    if args.cmd == "pr":
        from .report import pr
        try:
            return pr.main_from_args(args)
        except (pr.PrError, ValueError) as exc:
            print(f"lỗi: {pr._cleaner(os.environ.get('INTEL_GH_TOKEN', ''))(exc)}", file=sys.stderr)
            return 2
    if args.cmd == "corpus-sync":
        return _corpus_sync(args)
    if args.cmd == "brief":
        return _brief(args)
    if args.cmd == "corpus-import":
        from .score import novelty
        conn = store.open_db(args.db or config.db_path())
        try:
            videos = json.loads(args.source.read_text(encoding="utf-8")).get("videos", [])
            count = novelty.import_titles(conn, args.kenh, videos, datetime.now(timezone.utc), args.channel_id)
        finally:
            conn.close()
        print(f"{args.kenh}: đã nạp {count} tiêu đề vào corpus chống trùng")
        return 0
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
        print(f"kênh có khối intel: {info['channels_error'] if 'channels_error' in info else ', '.join(info.get('channels', [])) or 'không'}")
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
        if "free_tier" in info:
            from . import budget
            print("free tier (ước lượng/ngày theo cấu hình kênh):")
            for line in budget.render(info["free_tier"], info.get("free_tier_used")):
                print("  " + line)
        for warning in info.get("free_tier_warnings") or []:
            print(f"CẢNH BÁO free tier: {warning}", file=sys.stderr)
    return 0 if "channels_error" not in info and not info.get("free_tier_warnings") else 1


if __name__ == "__main__":
    sys.exit(main())
