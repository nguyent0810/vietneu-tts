#!/usr/bin/env python3
"""Nhịp 30 phút của agent điều phối VSD: đo bằng code, chỉ gọi Claude khi có việc.

Có việc = có báo động khác lần trước, có đề mới trượt, sắp hết đề, Lead giao chương Long, hoặc quá 8 giờ chưa có lượt nào.
Giãn cách tối thiểu 2 giờ, tối đa 8 lượt/24 giờ, để không gọi suông. Còn chương Long chờ vẽ thì chạy tiếp ngay, tối đa 16 lượt/24 giờ;
lượt hỏng hay lượt không vẽ được chương nào thì về lại giãn cách thường. Báo động luôn được ghi ra `~/vsd-lead/BAO_DONG.md`, kể cả khi không gọi Claude.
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
EX_DAY, EX_GAP = 3, timedelta(hours=5)       # mục tiêu 3 bài explainer mỗi ngày; giãn cách khi gọi chỉ để bắt đầu bài mới
LONG_GAP, LONG_MAX = timedelta(minutes=5), 16     # vẽ Long: nghỉ đủ để ghi file, trần riêng để không ăn hết hạn mức Claude
RUN_MAX = 9000                               # giây một lượt: viết + soát một cảnh 60–90 phút, cộng phần việc thường


LONG_REASON = "Lead đã giao chương Long chưa vẽ: "


def decide(st: dict, failed_ids: list[str], state: dict, now: datetime) -> str | None:
    """Lý do gọi Claude, hoặc None."""
    runs = [d for d in (tool._dt(r) for r in state.get("runs", [])) if d and now - d < timedelta(hours=24)]
    end = tool._dt(state.get("last_end"))                    # một lượt dài tới 150 phút: nghỉ tính từ lúc nó KẾT THÚC
    ex, todo = st.get("explainer") or {}, (st.get("explainer") or {}).get("long_cho_ve") or []
    ve = [d for d in (tool._dt(r) for r in state.get("long_runs", [])) if d and now - d < timedelta(hours=24)]
    if todo and len(ve) < LONG_MAX and not state.get("long_ket") and not ex.get("dang_render") \
            and not any(now - d < LONG_GAP for d in [*runs, *([end] if end else [])]):
        thieu = EX_DAY - ex.get("nop_24h", 0)
        return LONG_REASON + ", ".join(todo[:4]) + (f". 24 giờ qua còn thiếu {thieu} bài explainer: xen vào sau mỗi 3 chương" if thieu > 0 else "")
    runs = [d for d in runs if d not in ve]                  # lượt vẽ Long có trần riêng, không chiếm chỗ của lượt trông kênh
    if len(runs) >= MAX_DAY or any(now - d < MIN_GAP for d in [*runs, *([end] if end else [])]):
        return None
    if any(a.startswith("SẮP HẾT ĐỀ") for a in st["alarms"]):
        return "sắp hết đề"
    kinds = sorted({a.split(":")[0] for a in st["alarms"]})
    if set(kinds) - set(state.get("alarm_kinds", [])):
        return "báo động mới: " + ", ".join(kinds)
    if set(failed_ids) - set(state.get("failed", [])):
        return "có đề mới trượt"
    news = set(ex.get("moc", [])) - set(state.get("ex_seen", []))
    if any(m.startswith("xong:") for m in news):
        return "bài explainer đã render xong, chờ soát và nộp"
    if news:
        return "bài explainer render hỏng hoặc QA trượt"
    if ex and not ex.get("dang_render") and ex.get("nop_24h", 0) < EX_DAY \
            and (not runs or now - max(runs) >= EX_GAP):
        return f"chưa đủ {EX_DAY} bài explainer trong 24 giờ"
    if todo and not ex.get("dang_render") and ex.get("nop_24h", 0) >= EX_DAY and len(ve) < LONG_MAX:      # lượt trước kẹt: thử lại theo giãn cách thường
        return LONG_REASON + ", ".join(todo[:4])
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
    env.setdefault("BASH_DEFAULT_TIMEOUT_MS", "600000")     # ex-snap trên 2 nhân ARM có thể mất vài phút
    # Không bật CLAUDE_CODE_SUBPROCESS_ENV_SCRUB: nó ép chạy trong sandbox, `tool.py run` không gọi được systemd.
    # Token được giữ bằng settings.json: Bash chỉ nhận tool.py, cấm `$` và backtick nên không mở rộng được biến.
    log = tool.WORK.parent / "logs"
    log.mkdir(exist_ok=True)
    out = log / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json"
    with out.open("w", encoding="utf-8") as f, out.with_suffix(".err").open("w", encoding="utf-8") as err:
        try:
            rc = subprocess.run(cmd, cwd=tool.WORK, env=env, stdin=subprocess.DEVNULL, stdout=f, stderr=err,
                                timeout=RUN_MAX).returncode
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
        ex_before = set(st.get("explainer", {}).get("moc", []))
        if reason:
            # Ghi lượt TRƯỚC khi gọi: máy tắt giữa chừng cũng không gọi dồn.
            state["runs"] = [*state.get("runs", []), now.isoformat()][-40:]
            truoc = (st.get("explainer") or {}).get("long_cho_ve") or []
            if reason.startswith(LONG_REASON):
                state["long_runs"] = [*state.get("long_runs", []), now.isoformat()][-40:]
            save(path, json.dumps(state, ensure_ascii=False))
            told = {a.split(":")[0] for a in st["alarms"]} | set(state.get("alarm_kinds", []))
            told_failed = set(failed) | set(state.get("failed", []))
            rc = call_claude(reason, st)
            state["last_end"] = datetime.now(timezone.utc).isoformat()
            st, failed = tool.status(), [f["id"] for f in tool.failed()]
            write_alarm(st)
            sau = (st.get("explainer") or {}).get("long_cho_ve") or []
            if reason.startswith(LONG_REASON):               # hỏng, hoặc vẽ cả lượt mà danh sách y nguyên: đừng gọi dồn
                state["long_ket"] = bool(rc) or (bool(sau) and not set(truoc) - set(sau))
        kinds = {a.split(":")[0] for a in st["alarms"]}
        if not reason or rc:        # Claude chưa xem gì thêm
            told, told_failed = set(state.get("alarm_kinds", [])), set(state.get("failed", []))
        # Bài explainer: mỗi lần render xong/hỏng chỉ gọi một lượt; việc mới sinh trong lúc Claude chạy thì lượt sau gọi.
        ex_told = set(state.get("ex_seen", [])) | (ex_before if reason and not rc else set())
        state["ex_seen"] = sorted(ex_told & set(st.get("explainer", {}).get("moc", [])))
        # Thứ đã hết thì quên để tái phát lại được gọi; thứ mới sinh TRONG lúc Claude chạy thì chưa tính là đã xem.
        state["alarm_kinds"], state["failed"] = sorted(kinds & told), sorted(set(failed) & told_failed)
        save(path, json.dumps(state, ensure_ascii=False))
        print(json.dumps({"reason": reason, "rc": rc, "alarms": st["alarms"]}, ensure_ascii=False))
        return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
