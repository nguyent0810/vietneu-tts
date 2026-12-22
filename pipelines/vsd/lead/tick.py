#!/usr/bin/env python3
"""Nhịp 30 phút của agent điều phối VSD: đo bằng code, chỉ gọi Claude khi có việc.

Có việc = có báo động khác lần trước, có đề mới trượt, sắp hết đề, hoặc quá 8 giờ chưa có lượt nào.
Giãn cách tối thiểu 2 giờ, tối đa 8 lượt/24 giờ. Báo động luôn được ghi ra `~/vsd-lead/BAO_DONG.md`, kể cả khi không gọi Claude.
"""
from __future__ import annotations

import fcntl
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tool  # noqa: E402

HOME = Path(__file__).resolve().parent
MODEL = os.environ.get("VSD_LEAD_MODEL", "claude-opus-5-6")
MIN_GAP, MAX_DAY, HEARTBEAT = timedelta(hours=2), 8, timedelta(hours=8)


def decide(st: dict, failed_ids: list[str], state: dict, now: datetime) -> str | None:
    """Lý do gọi Claude, hoặc None."""
    runs = [d for d in (tool._dt(r) for r in state.get("runs", [])) if d and now - d < timedelta(hours=24)]
    if len(runs) >= MAX_DAY or (runs and now - max(runs) < MIN_GAP):
        return None
    if any(a.startswith("SẮP HẾT ĐỀ") for a in st["alarms"]):
        return "sắp hết đề"
    kinds = sorted({a.split(":")[0] for a in st["alarms"]})
    if set(kinds) - set(state.get("alarm_kinds", [])):
        return "báo động mới: " + ", ".join(kinds)
    if set(failed_ids) - set(state.get("failed", [])):
        return "có đề mới trượt"
    return "lượt định kỳ 8 giờ" if not runs or now - max(runs) >= HEARTBEAT else None


def save(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def write_alarm(st: dict) -> None:
    body = "\n".join(f"- {a}" for a in st["alarms"]) or "- Không có báo động."
    save(tool.WORK.parent / "BAO_DONG.md", f"# Báo động VSD\n\nĐo lúc {st['now']}\n\n{body}\n")


def call_claude(reason: str, st: dict) -> int:
    prompt = (f"Lượt điều phối VSD. Lý do gọi: {reason}.\nSố liệu lúc gọi:\n{json.dumps(st, ensure_ascii=False, indent=1)}\n"
              f"Làm theo bản giao việc trong system prompt, rồi ghi {tool.WORK}/BAO_CAO.md.")
    cmd = [os.environ.get("CLAUDE_BIN", str(Path.home() / ".local/bin/claude")), "-p", prompt, "--model", MODEL,
           "--append-system-prompt-file", str(HOME / "BRIEF.md"), "--settings", str(HOME / "settings.json"),
           "--permission-mode", "dontAsk", "--output-format", "json", "--no-session-persistence",
           "--tools", "Read,Edit,Write,Bash,WebSearch,WebFetch", "--strict-mcp-config", "--setting-sources", ""]
    env = {k: v for k, v in os.environ.items() if k not in (
        "ANTHROPIC_API_KEY", "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB")}    # chỉ dùng gói đã có, không trả phí API
    # Không bật CLAUDE_CODE_SUBPROCESS_ENV_SCRUB: nó ép chạy trong sandbox, `tool.py run` không gọi được systemd.
    # Token được giữ bằng settings.json: Bash chỉ nhận tool.py, cấm `$` và backtick nên không mở rộng được biến.
    log = tool.WORK.parent / "logs"
    log.mkdir(exist_ok=True)
    out = log / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json"
    with out.open("w", encoding="utf-8") as f, out.with_suffix(".err").open("w", encoding="utf-8") as err:
        try:
            rc = subprocess.run(cmd, cwd=tool.WORK, env=env, stdin=subprocess.DEVNULL, stdout=f, stderr=err,
                                timeout=5400).returncode
        except (subprocess.TimeoutExpired, OSError):
            return 124
    return rc or int(is_error(out.read_text(encoding="utf-8")))


def is_error(text: str) -> bool:
    """Claude hết lượt có thể vẫn thoát 0 kèm is_error=true. Không có dòng kết quả cũng là lỗi."""
    for line in (text, *reversed(text.splitlines())):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        d = d[-1] if isinstance(d, list) and d else d
        if isinstance(d, dict) and "is_error" in d:
            return bool(d["is_error"])
    return True


def main() -> int:
    (tool.WORK / "drafts").mkdir(parents=True, exist_ok=True)
    with (tool.WORK.parent / ".tick.lock").open("a+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("lượt trước còn chạy")
            return 0
        now, path = datetime.now(timezone.utc), tool.WORK.parent / "state.json"
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
        st, failed = tool.status(now), [f["id"] for f in tool.failed()]
        write_alarm(st)
        reason, rc = decide(st, failed, state, now), 0
        if reason:
            # Ghi lượt TRƯỚC khi gọi: máy tắt giữa chừng cũng không gọi dồn.
            state["runs"] = [*state.get("runs", []), now.isoformat()][-20:]
            save(path, json.dumps(state, ensure_ascii=False))
            told = {a.split(":")[0] for a in st["alarms"]} | set(state.get("alarm_kinds", []))
            told_failed = set(failed) | set(state.get("failed", []))
            rc = call_claude(reason, st)
            st, failed = tool.status(), [f["id"] for f in tool.failed()]
            write_alarm(st)
        kinds = {a.split(":")[0] for a in st["alarms"]}
        if not reason or rc:        # Claude chưa xem gì thêm
            told, told_failed = set(state.get("alarm_kinds", [])), set(state.get("failed", []))
        # Thứ đã hết thì quên để tái phát lại được gọi; thứ mới sinh TRONG lúc Claude chạy thì chưa tính là đã xem.
        state["alarm_kinds"], state["failed"] = sorted(kinds & told), sorted(set(failed) & told_failed)
        save(path, json.dumps(state, ensure_ascii=False))
        print(json.dumps({"reason": reason, "rc": rc, "alarms": st["alarms"]}, ensure_ascii=False))
        return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
