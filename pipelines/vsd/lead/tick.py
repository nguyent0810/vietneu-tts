#!/usr/bin/env python3
"""Nhịp 30 phút của agent điều phối VSD: đo bằng code, chỉ gọi Claude khi có việc.

Có việc = có báo động khác lần trước, có đề mới trượt, sắp hết đề, Lead ghi góp ý vào SO_TAY.md, Lead giao chương Long, hoặc quá 8 giờ chưa có lượt nào.
Nhịp mỗi ngày (chủ kênh 26/12/2026): đủ 5 Short trước, rồi tới Long. Còn thiếu Short thì gọi liền nhau, lượt nào không ra thêm bài thì nghỉ 2 giờ.
Đủ Short rồi thì giãn cách tối thiểu 2 giờ; tổng tối đa 12 lượt/24 giờ, để không gọi suông. Còn chương Long chờ vẽ thì chạy tiếp ngay, tối đa 16 lượt/24 giờ;
lượt không xong được chương nào thì nghỉ 2 giờ. Việc của kênh và Short luôn được xét trước. Báo động luôn được ghi ra `~/vsd-lead/BAO_DONG.md`, kể cả khi không gọi Claude.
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
MIN_GAP, MAX_DAY, HEARTBEAT = timedelta(hours=2), 12, timedelta(hours=8)
CHUA = 3                                     # số lượt chừa lại cho báo động, góp ý của Lead và bài chờ soát
EX_DAY = 5                                   # mục tiêu Short explainer mỗi ngày, bằng trần nộp MAX_DAY ở ex.py
LONG_GAP, LONG_MAX = timedelta(minutes=5), 16     # vẽ Long: nghỉ đủ để ghi file, trần riêng để không ăn hết hạn mức Claude
RUN_MAX = 9000                               # giây một lượt: viết + soát một cảnh 60–90 phút, cộng phần việc thường


LONG_REASON = "Lead đã giao chương Long chưa vẽ: "


def thieu_short(ex: dict) -> bool:
    """Chưa nộp đủ Short của ngày. Đang render thì chờ, chưa gọi."""
    return bool(ex) and not ex.get("dang_render") and ex.get("nop_hom_nay", 0) < EX_DAY


def goi_lien(ex: dict, state: dict, now: datetime) -> bool:
    """Short được gọi liền, không đợi 2 giờ: có bài vừa dựng xong chưa ai soát, hoặc còn thiếu bài. Lượt trước hỏng (hết lượt Claude, bị cắt) thì không."""
    nghi = lambda k: bool((d := tool._dt(state.get(k))) and now < d)  # noqa: E731
    moi = any(m.startswith("xong:") for m in set(ex.get("moc", [])) - set(state.get("ex_seen", [])))
    return not nghi("loi_nghi_toi") and (moi or (thieu_short(ex) and not nghi("short_nghi_toi")))


def decide(st: dict, failed_ids: list[str], state: dict, now: datetime) -> str | None:
    """Lý do gọi Claude, hoặc None. Việc trông kênh và Short xét trước; đủ Short (hoặc Short đang nghỉ) thì phần trống dành cho vẽ Long,
    liền mạch và có trần riêng, nên hai bên không chiếm chỗ của nhau."""
    day = lambda key: [d for d in (tool._dt(r) for r in state.get(key, [])) if d and now - d < timedelta(hours=24)]  # noqa: E731
    runs, ve = day("runs"), day("long_runs")
    thuong = [d for d in runs if d not in ve]
    end = tool._dt(state.get("last_end"))                    # một lượt dài tới 150 phút: nghỉ tính từ lúc nó KẾT THÚC
    if any(now - d < LONG_GAP for d in [*runs, *([end] if end else [])]):
        return None
    het = tool._dt(state.get("thuong_end")) or (None if state.get("long_runs") else end)
    ex = st.get("explainer") or {}
    gap = LONG_GAP if goi_lien(ex, state, now) else MIN_GAP
    if len(thuong) < MAX_DAY and not any(now - d < gap for d in [*thuong, *([het] if het else [])]) \
            and (why := channel_work(st, failed_ids, state, thuong, now)):
        return why
    nghi = tool._dt(state.get("long_nghi_toi"))
    if ex.get("long_cho_ve") and not ex.get("dang_render") and len(ve) < LONG_MAX and not (nghi and now < nghi):
        return LONG_REASON + ", ".join(ex["long_cho_ve"][:4])
    return "lượt định kỳ 8 giờ" if len(thuong) < MAX_DAY and (not runs or now - max(runs) >= HEARTBEAT) else None


def channel_work(st: dict, failed_ids: list[str], state: dict, runs: list[datetime], now: datetime) -> str | None:
    if any(a.startswith("SẮP HẾT ĐỀ") for a in st["alarms"]):
        return "sắp hết đề"
    kinds = sorted({a.split(":")[0] for a in st["alarms"]})
    if set(kinds) - set(state.get("alarm_kinds", [])):
        return "báo động mới: " + ", ".join(kinds)
    if set(failed_ids) - set(state.get("failed", [])):
        return "có đề mới trượt"
    if st.get("lead_ghi") and st["lead_ghi"] != state.get("lead_ghi_xem"):      # 25/12: góp ý phim Tết nằm chờ hơn 4 giờ vì hôm đó đã nộp đủ bài
        return "Lead vừa ghi góp ý mới ở cuối SO_TAY.md"
    ex = st.get("explainer") or {}
    news = set(ex.get("moc", [])) - set(state.get("ex_seen", []))
    if any(m.startswith("xong:") for m in news):
        return "bài explainer đã render xong, chờ soát và nộp"
    if news:
        return "bài explainer render hỏng hoặc QA trượt"
    nghi = tool._dt(state.get("short_nghi_toi"))
    if thieu_short(ex) and not (nghi and now < nghi) and len(runs) < MAX_DAY - CHUA:
        return f"chưa đủ {EX_DAY} bài explainer hôm nay"
    return None


def save(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def lead_ghi() -> str | None:
    """Tiêu đề `## Lead ghi, …` hoặc `## Lead giao, …` cuối cùng trong SO_TAY.md. Không dùng giờ sửa file: agent cũng ghi sổ này, nên sẽ tự gọi lặp."""
    try:
        dong = (tool.WORK / "SO_TAY.md").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    return next((d.strip() for d in reversed(dong) if d.startswith(("## Lead ghi", "## Lead giao"))), None)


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
        ghi = st["lead_ghi"] = lead_ghi()                    # đo TRƯỚC khi gọi: Lead ghi thêm giữa lượt thì lượt sau vẫn được gọi
        write_alarm(st)
        reason, rc = decide(st, failed, state, now), 0
        ex_before = set(st.get("explainer", {}).get("moc", []))
        if reason:
            # Ghi lượt TRƯỚC khi gọi: máy tắt giữa chừng cũng không gọi dồn.
            state["runs"] = [*state.get("runs", []), now.isoformat()][-40:]
            ve, truoc = reason.startswith(LONG_REASON), set((st.get("explainer") or {}).get("long_cho_ve") or [])
            if ve:
                state["long_runs"] = [*state.get("long_runs", []), now.isoformat()][-40:]
                state["long_nghi_toi"] = (now + timedelta(seconds=RUN_MAX)).isoformat()      # chết giữa lượt: không gọi lại ngay
            else:
                state["short_nghi_toi"] = state["loi_nghi_toi"] = (now + timedelta(seconds=RUN_MAX)).isoformat()
            save(path, json.dumps(state, ensure_ascii=False))
            told = {a.split(":")[0] for a in st["alarms"]} | set(state.get("alarm_kinds", []))
            told_failed = set(failed) | set(state.get("failed", []))
            rc = call_claude(reason, st)
            xong = datetime.now(timezone.utc)
            state["last_end"] = xong.isoformat()
            if not ve:
                state["thuong_end"] = state["last_end"]
            nop = (st.get("explainer") or {}).get("nop_hom_nay", 0)
            st, failed = tool.status(), [f["id"] for f in tool.failed()]
            write_alarm(st)
            if ve:                                           # có chương mới xong thì đi tiếp, kể cả khi lượt bị cắt vì hết giờ; không thì nghỉ 2 giờ
                tien = truoc - set((st.get("explainer") or {}).get("long_cho_ve") or [])
                state["long_nghi_toi"] = None if tien else (xong + MIN_GAP).isoformat()
            else:                                            # lượt không ra thêm Short nào thì nghỉ 2 giờ, nhường chỗ cho Long. Đang render hay QA hỏng chưa phải là ra bài;
                ex = st.get("explainer") or {}               # render xong đẹp thì `goi_lien` vẫn gọi ngay
                them = any(m.startswith("xong:") for m in set(ex.get("moc", [])) - ex_before) or ex.get("nop_hom_nay", 0) > nop
                state["short_nghi_toi"] = None if them else (xong + MIN_GAP).isoformat()
                state["loi_nghi_toi"] = (xong + MIN_GAP).isoformat() if rc else None
        kinds = {a.split(":")[0] for a in st["alarms"]}
        xem = reason and not rc and not reason.startswith(LONG_REASON)      # lượt vẽ Long không tính là đã xử lý báo động hay bài mới
        if xem:
            state["lead_ghi_xem"] = ghi                          # lượt hỏng thì không ghi: góp ý vẫn còn chờ, lượt sau gọi lại
        if not xem:                 # Claude chưa xem gì thêm
            told, told_failed = set(state.get("alarm_kinds", [])), set(state.get("failed", []))
        # Bài explainer: mỗi lần render xong/hỏng chỉ gọi một lượt; việc mới sinh trong lúc Claude chạy thì lượt sau gọi.
        ex_told = set(state.get("ex_seen", [])) | (ex_before if xem else set())
        state["ex_seen"] = sorted(ex_told & set(st.get("explainer", {}).get("moc", [])))
        # Thứ đã hết thì quên để tái phát lại được gọi; thứ mới sinh TRONG lúc Claude chạy thì chưa tính là đã xem.
        state["alarm_kinds"], state["failed"] = sorted(kinds & told), sorted(set(failed) & told_failed)
        save(path, json.dumps(state, ensure_ascii=False))
        print(json.dumps({"reason": reason, "rc": rc, "alarms": st["alarms"]}, ensure_ascii=False))
        return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
