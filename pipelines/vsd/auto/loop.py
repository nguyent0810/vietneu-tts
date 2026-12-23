"""Một bước của vòng tự động VSD: `python -m pipelines.vsd autoloop-step` (systemd timer / n8n gọi định kỳ).

Mỗi bước xử lý TỐI ĐA một đề:
  0. khoá bước (một tiến trình), nạp đề mới từ topics/, đồng bộ trạng thái với hàng đợi pipeline (done/failed),
     báo hết đề (issue `vsd-topics-low`), kiểm hàng đợi đã đủ xa chưa, còn nhà cung cấp lời nào dùng được không.
  1. viết lời (agy chính, Claude rồi Gemini API dự phòng; CHỈ dữ kiện đề) -> lint tất định + luật kênh (lời VÀ mọi chữ
     trên hình) -> soát sự thật độc lập bằng bên KHÁC bên viết (bắt buộc khi VSD_REVIEW_REQUIRE_OTHER=1, mặc định;
     thứ tự soát agy/Claude -> gemini_api -> cf_llm). Bên hết hạn mức nghỉ tới giờ reset nó báo + 5 phút.
     Trước lint: tự sửa tất định chỗ đo được mà không đổi nghĩa (spec.autofix: tên sách quá trần bỏ đuôi từ dấu ngắt cụm,
     nhãn mốc/chú thích quá trần bỏ trống; không đụng lời đọc, không nới luật sự thật).
     Trượt bất kỳ cổng nào: viết lại với danh sách lỗi gộp (không lặp) của MỌI bản trước, tối đa VSD_MAX_REWRITES lần
     (mặc định 2, tức 3 bản; trần 4), thêm đúng một lần khi bản cuối chỉ còn 1–2 lỗi; vẫn trượt -> failed + lý do.
  2. ảnh: kho -> Commons (file chỉ định, tìm theo commons_query) -> Cloudflare khi còn neuron -> cảnh HyperFrames không
     ảnh. Ảnh vẽ và ảnh tìm tự động qua lượt soát ảnh. Hết neuron mà đề chưa đủ ảnh thì đề chờ sang ngày UTC sau, không
     tính lần (22/12); lịch đã hẹn còn dưới 2 ngày thì vẫn ra bài bằng cảnh không ảnh.
  3. dựng spec -> kiểm đa dạng cảnh của studio -> check_layout.sh -> queue/ready (pipeline render + QA + đăng).
Lỗi tạm (mọi nhà cung cấp lời đều hết lượt/mất đăng nhập, check_layout hỏng hạ tầng) -> đề về todo, không spam.
Không bao giờ đưa vào hàng đợi một bài trượt cổng.

stdout: một dòng JSON {"code": ok|no_work|deferred|item_failed|throttled|busy|system_error, "result": ...} như pipeline.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from . import agy, llm, media, notify, rotation, rules, spec
from . import config as config_mod
from . import notify as notify_mod
from .config import ROOT, Config
from .. import browser as browser_mod
from .topics import NO_RETRY, Refused, Store, load_file

QUEUE_LIVE = ("ready", "rendering", "rendered", "uploading")
QUEUE_HOLD = ("hold_lead/ready", "hold_lead/rendered")       # agent điều phối giữ lại (lead/tool.py hold): vẫn là mục sống
REVIEW_SOURCES = {"ai": "ai", "commons_search": "found"}     # nguồn ảnh phải qua lượt soát ảnh -> kiểu soát


def now() -> datetime:
    return datetime.now(timezone.utc)


def _atomic_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def log(cfg: Config, step: str, tid: str | None, result: str, reason: str | None = None, **extra) -> None:
    cfg.log.parent.mkdir(parents=True, exist_ok=True)
    row = {"ts": now().isoformat(timespec="seconds"), "step": step, "topic": tid, "result": result, "reason": reason,
           **extra}
    with cfg.log.open("a", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
        fcntl.flock(f, fcntl.LOCK_UN)


# ---------------------------------------------------------------- phụ thuộc tiêm được (test giả lập)
def layout_check(cfg: Config, qid: str) -> tuple[str, str]:
    """('ok'|'err'|'infra'|'browser', chi tiết). err = lỗi bố cục/lint của bài; infra = công cụ hỏng (hoãn);
    browser = trình duyệt của check không chạy (hoãn không tính lần, đếm vào cảnh báo hạ tầng)."""
    try:
        p = subprocess.run([*cfg.check_layout_cmd, qid], cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, timeout=cfg.layout_timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "infra", f"check_layout không chạy được: {type(exc).__name__}"
    out = p.stdout or ""
    if "CHECK_DONE" not in out:
        return "infra", f"check_layout dừng giữa chừng (exit {p.returncode}): {(p.stderr or out)[-300:]}"
    mine = [ln for ln in out.splitlines() if ln.startswith(qid + " ") or ln.startswith("    ")]
    head = next((ln for ln in mine if ln.startswith(qid + " ")), "")
    if head.split()[1:2] == ["OK"]:
        return "ok", ""
    if " RUNTIME_FAIL" in head:                       # trình duyệt không mở / chưa đo mốc nào: không được coi là OK
        return "browser", head[len(qid) + 1:][:300]
    # LINT_FAIL (lint chặn trình duyệt) và ERR: lỗi nội dung của bài -> "err" ở dưới, cho viết lại.
    if " BUILD_FAIL" in head:
        return "err", head[len(qid) + 1:][:400]
    if not head:
        return "infra", "check_layout không in kết quả cho mục này"
    return "err", " | ".join(x.strip() for x in mine)[:600]


@dataclass
class Deps:
    llm_run: dict = field(default_factory=lambda: dict(llm.RUN))     # agy, claude, gemini_api, cf_llm
    llm_ok: dict = field(default_factory=lambda: dict(llm.OK))
    resolver: Callable = media.Resolver
    layout: Callable = layout_check
    notify: Callable = notify.open_low_issue
    browser_probe: Callable = lambda: browser_mod.probe(browser_mod.resolve())   # noqa: E731
    alert: Callable = notify_mod.browser_issue    # `notify` ở trên đã che tên module trong thân lớp
    insp: Callable = agy.inspiration


class Defer(Exception):
    def __init__(self, reason: str, cooldown_key: str | None = None, minutes: int = 0, count: bool = True):
        super().__init__(reason)
        self.reason, self.key, self.minutes, self.count = reason, cooldown_key, minutes, count


class WaitImages(Defer):
    """Hết hạn mức vẽ ảnh hôm nay, đề chưa đủ ảnh."""


class Fail(Exception):
    pass


def need_other_msg(writer: str) -> str:
    other = "Claude" if writer == "agy" else "agy" if writer == "claude" else "agy/Claude"
    return (f"cần nhà cung cấp thứ hai ({other}) để soát (hoặc gemini_api/cf_llm): {writer} viết, "
            "VSD_REVIEW_REQUIRE_OTHER=1 cấm tự soát; không đăng, hoãn không tính lần")


# ---------------------------------------------------------------- tiện ích trạng thái
def _cooldown_left(store: Store, key: str) -> str | None:
    until = store.get(f"cooldown:{key}")
    if until and datetime.fromisoformat(until) > now():
        return until
    return None


def _set_cooldown(store: Store, key: str, minutes: int) -> None:
    store.put(f"cooldown:{key}", (now() + timedelta(minutes=minutes)).isoformat(timespec="seconds"))


def _ledger(cfg: Config) -> list[dict]:
    try:
        return json.loads(cfg.ledger.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return []


def _queue_items(cfg: Config, state: str) -> list[Path]:
    return [p for p in (cfg.queue / state).glob("*.json") if not p.name.endswith((".log.json", ".studio.json"))]


def capacity(cfg: Config) -> dict:
    pending = sum(len(_queue_items(cfg, s)) for s in QUEUE_LIVE)
    future = 0
    for e in _ledger(cfg):
        try:
            if datetime.fromisoformat(str(e.get("publish_at")).replace("Z", "+00:00")) > now():
                future += 1
        except ValueError:
            pass
    cap = cfg.max_days_ahead * cfg.slots_per_day
    return {"pending_queue": pending, "scheduled_future": future, "cap": cap, "full": pending + future >= cap}


def _live(cfg: Config, qid: str) -> bool:
    return any((cfg.queue / s / f"{qid}.json").exists() for s in (*QUEUE_LIVE, *QUEUE_HOLD))


_KEY_MARKS = ("LỖI", "!!", "Traceback", "Error:")


def pipeline_reason(text: str, limit: int = 600) -> str:
    """Lý do pipeline gọn mà vẫn thấy nguyên nhân: "studio exited 1: <5000 ký tự stdout>" mở đầu bằng dòng cine/job/
    đường ra mp4, cắt 300 ký tự đầu thì mất dòng "LỖI (--strict)" và kết quả check (3 đề 17/12 trông như lỗi hạ tầng).
    Đưa các dòng then chốt (LỖI/!!, và tóm tắt check của dòng QA) lên trước, phần đầu nguyên văn theo sau."""
    lines = text.splitlines()
    key = [ln.strip() for ln in lines[1:] if any(m in ln for m in _KEY_MARKS)]   # dòng 0 đã đi kèm ở cuối
    key.sort(key=lambda ln: "LỖI" not in ln)                                        # dòng LỖI lên đầu (sort ổn định)
    qa = next((ln for ln in lines if ln.strip().startswith("QA:")), "")
    i = qa.find('"check"')
    if i >= 0:
        key.append("QA " + qa[i:i + 160].strip())
    if not key:
        return text[:limit]
    return (" | ".join(dict.fromkeys(key)) + " || " + lines[0].strip())[:limit]


def sync_pipeline(cfg: Config, store: Store) -> None:
    """Đề đã vào hàng đợi: đăng xong -> done (video_id); pipeline đánh failed -> failed (lý do của pipeline).
    Chống đua với pipeline: còn trong hàng đợi sống thì chờ; không thấy thì đọc LẠI sổ, uploaded/, failed/ (mục có thể
    vừa chuyển giữa hai lần đọc) và chỉ kết luận "biến mất" khi lần đọc lại vẫn không thấy ở đâu."""
    for r in store.rows("doing"):
        if r["stage"] != "queued" or not r["queue_id"]:
            continue
        qid = r["queue_id"]
        for attempt in (1, 2):
            ledger = {e.get("id"): e for e in _ledger(cfg)}
            if qid in ledger:
                store.finish(r["id"], "done", None, ledger[qid].get("video_id"))
                log(cfg, "sync", r["id"], "done", video_id=ledger[qid].get("video_id"))
                break
            if _live(cfg, qid):
                break
            if (cfg.queue / "uploaded" / f"{qid}.json").exists():
                if attempt == 1:
                    continue                                   # sổ có thể đang được ghi: đọc lại một lần
                store.finish(r["id"], "done", None)
                log(cfg, "sync", r["id"], "done", "uploaded/ có mục nhưng sổ thiếu video_id")
                break
            if (cfg.queue / "failed" / f"{qid}.json").exists():
                why = {}
                try:
                    why = json.loads((cfg.queue / "failed" / f"{qid}.log.json").read_text(encoding="utf-8"))
                except (FileNotFoundError, ValueError):
                    pass
                reason = f"pipeline {why.get('step', '?')}: {pipeline_reason(str(why.get('reason', 'không rõ')))}"
                store.finish(r["id"], "failed", reason)
                log(cfg, "sync", r["id"], "failed", reason)
                break
            if attempt == 2:
                store.finish(r["id"], "failed", "mục hàng đợi biến mất khỏi queue/")
                log(cfg, "sync", r["id"], "failed", "mục hàng đợi biến mất")


def recover_stale(cfg: Config, store: Store) -> None:
    """Đang giữ khoá bước -> mọi đề doing chưa vào hàng đợi là của lượt trước bị ngắt (máy tắt, systemd giết vì quá
    giờ). Lượt đó có thể đã ghi xong queue/ready rồi mới chết trước khi ghi sổ: mục còn sống trong hàng đợi -> queued;
    đã có trong sổ upload / queue/uploaded -> done. Còn lại trả về todo, KHÔNG tính lần hoãn (bị giết không phải lỗi đề)."""
    for r in store.rows("doing"):
        if r["stage"] == "queued":
            continue
        qid = r["queue_id"] or f"al_{r['id']}"
        ledger = {e.get("id"): e for e in _ledger(cfg)}
        if qid in ledger or (cfg.queue / "uploaded" / f"{qid}.json").exists():
            store.stage(r["id"], "queued", queue_id=qid)
            store.finish(r["id"], "done", None, (ledger.get(qid) or {}).get("video_id"))
            log(cfg, "recover", r["id"], "done", f"stage {r['stage']}: đã đăng", queue_id=qid)
        elif _live(cfg, qid):
            store.stage(r["id"], "queued", queue_id=qid)
            log(cfg, "recover", r["id"], "queued", f"stage {r['stage']}: mục đã nằm trong hàng đợi", queue_id=qid)
        else:
            st = store.defer(r["id"], f"lượt trước bị ngắt ở bước {r['stage']}", cfg.max_defers, count=False)
            log(cfg, "recover", r["id"], st, f"stage {r['stage']}")


def retry_topic(cfg: Config, store: Store, tid: str, force: bool = False) -> bool:
    """failed -> todo. Mục cũ pipeline để ở queue/failed/ được CHUYỂN (không xoá) sang queue/failed_retried/ để lượt sau
    không bị chặn trùng và sync không đánh failed lại. Pipeline hỏng ở bước upload (video có thể đã lên YouTube) thì
    từ chối, trừ khi force=True (Lead đã kiểm Studio). Đề đã rút thì luôn từ chối."""
    row = next((r for r in store.rows("failed") if r["id"] == tid), None)
    if row is None:
        return False
    if (row["reason"] or "").startswith(NO_RETRY):
        why = "đề đã rút, không retry được: muốn làm lại thì nạp đề mới với id khác, hoặc nhờ Lead"
        print(f"{tid}: {why}", file=sys.stderr)              # stdout là JSON cho tool.py
        log(cfg, "retry", tid, "refused", why)
        return False
    qid = row["queue_id"] or f"al_{tid}"
    try:
        why = json.loads((cfg.queue / "failed" / f"{qid}.log.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        why = {}
    if isinstance(why, dict) and why.get("step") == "upload" and not force:
        log(cfg, "retry", tid, "refused", "pipeline hỏng ở bước upload: kiểm Studio rồi chạy lại với --force",
            queue_id=qid)
        return False
    stamp = now().strftime("%Y%m%dT%H%M%S")
    for suffix in (".json", ".log.json"):
        src = cfg.queue / "failed" / f"{qid}{suffix}"
        if src.exists():
            dst = cfg.queue / "failed_retried" / f"{qid}.{stamp}{suffix}"
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.replace(src, dst)
    ok = store.retry(tid)
    log(cfg, "retry", tid, "todo" if ok else "noop", None, queue_id=qid)
    return ok


def withdraw_topic(cfg: Config, store: Store, tid: str, reason: str) -> dict:
    """Agent rút đề chính nó nạp. Bản file trước khi gỡ nằm ở <state_dir>/topics_withdrawn/."""
    res = store.withdraw(tid, reason, cfg.topics_dir, cfg.state_dir / "topics_withdrawn")
    log(cfg, "withdraw", tid, "failed", reason, file=res["file"], backup=res["sao_luu"])
    return res


def maybe_notify(cfg: Config, store: Store, deps: Deps) -> dict | None:
    counts = store.counts()
    if counts["todo"] >= cfg.low_topics:
        return None
    last = store.get("notify:last_check")
    if last and now() - datetime.fromisoformat(last) < timedelta(hours=cfg.notify_every_h):
        return None
    res = deps.notify(cfg, counts["todo"], counts)
    store.put("notify:last_check", now().isoformat(timespec="seconds"))
    log(cfg, "notify", None, res.get("action", "?"), res.get("reason"), todo=counts["todo"], number=res.get("number"))
    return res


# ---------------------------------------------------------------- sản xuất một đề
def _call(prov: llm.Providers, prompt: str, schema: dict, prefer_not: str | None = None) -> tuple[dict, str, bool]:
    try:
        return prov.call(prompt, schema, prefer_not=prefer_not)
    except llm.AllProvidersDown as exc:
        raise Defer(str(exc), count=False) from exc     # lỗi của nhà cung cấp, không phải của đề: không đếm lần hoãn


def _check_draft(cfg: Config, prov: llm.Providers, topic: dict, draft: dict, work: Path, n: int, hook_card: bool,
                 writer: str) -> tuple[list[str], str | None]:
    issues = spec.draft_lint(draft, topic, hook_card)
    if not any(i.startswith("lines:") for i in issues):     # hình dạng đúng mới chạy luật kênh
        issues += rules.draft_issues(draft, topic)
    if issues:                          # lỗi tất định: không tốn lượt soát
        _atomic_json(work / f"check{n}.json", {"stage": "lint", "issues": issues})
        return issues, None
    if cfg.review_require_other and not prov.others_usable(writer, "review"):
        raise Defer(need_other_msg(writer), count=False)
    try:
        # thứ tự soát: agy/claude (bên còn lại) -> gemini_api -> cf_llm (llm.REVIEW_RANK)
        rv, reviewer, same = prov.call(agy.review_prompt(topic, draft), agy.REVIEW_SCHEMA, prefer_not=writer,
                                       only_other=cfg.review_require_other, role="review")
    except llm.AllProvidersDown as exc:
        reason = need_other_msg(writer) + f" ({exc})" if cfg.review_require_other else str(exc)
        raise Defer(reason, count=False) from exc
    _atomic_json(work / f"review{n}.json", {**rv, "_writer": writer, "_reviewer": reviewer, "_same_provider": same})
    if same:
        log(cfg, "check", topic["id"], "same_provider", f"soát bằng chính bên viết ({writer}): bên kia không dùng được")
    found = [f"{i.get('where', '?')}: “{i.get('quote', '')}” — {i.get('problem', '')}" for i in rv.get("issues") or []]
    if rv.get("verdict") != "pass" and not found:
        # Bên soát trả fail mà không chỉ ra lỗi = bên soát hỏng (đo 16/12: cf_llm), không phải lỗi của bài: không đốt
        # đề, cho bên soát đó nghỉ 6 giờ rồi hoãn không đếm lần.
        prov._rest(reviewer, 360)
        log(cfg, "check", topic["id"], "reviewer_invalid", f"{reviewer} trả fail không ghi lỗi -> nghỉ 6 giờ")
        raise Defer(f"bên soát {reviewer} trả fail không ghi lỗi", count=False)
    return found, reviewer


NEAR_MISS = 2                                                 # bản cuối còn tối đa chừng này lỗi: thêm một lần viết lại
ENOUGH_IMAGES = 2                                             # đủ ảnh = khung 0 có ảnh riêng + chừng này hình trong thân
WAIT_MIN_DAYS = 2                                             # lịch đã hẹn còn từ chừng này ngày mới được chờ vẽ ảnh
AI_REDRAWS = 2                                                # ảnh AI bị soát loại: vẽ lại tối đa 2 lần nữa / key
NEGATIVE = {   # vế phủ định nối vào prompt vẽ lại, cố định theo loại lỗi lần trước (FLUX hay vẽ chữ giả, tay thừa)
    "text": "no text, no letters, no calligraphy, no signboards, no couplets, plain unmarked surfaces",
    "anatomy": "hands hidden or out of frame, no close-up faces",
    "modern": "no modern objects, no religious symbols",
}
_FAULTS = (
    ("text", re.compile(r"chữ|ký hiệu|kí hiệu|ký tự|kí tự|câu đối|hoành phi|biển|bảng hiệu|thư pháp|\bhán\b|\bnôm\b|text|letter"
                        r"|writing|calligraph|sign|glyph|character|inscription", re.I)),
    ("anatomy", re.compile(r"tay|ngón|mặt|chân|biến dạng|dị dạng|méo|cơ thể|hand|finger|face|limb|anatom|deform", re.I)),
    ("modern", re.compile(r"hiện đại|tôn giáo|thánh giá|nhà thờ|chữ thập|modern|religio|cross|church|anachron", re.I)),
)


def redraw_fault(problem: str) -> str:
    """Loại lỗi của lượt soát ảnh: text | anatomy | modern | other (other -> nối cả ba vế phủ định)."""
    return next((name for name, rx in _FAULTS if rx.search(problem or "")), "other")


def redraw_prompt(draw: str, faults: list[str]) -> str:
    clauses = []
    for f in faults:
        for c in (NEGATIVE.values() if f == "other" else [NEGATIVE[f]]):
            if c not in clauses:
                clauses.append(c)
    return f"{draw.strip().rstrip('.')}. {'; '.join(clauses)}" if clauses else draw


def _can_wait(cfg: Config) -> bool:
    return capacity(cfg)["scheduled_future"] >= WAIT_MIN_DAYS * cfg.slots_per_day


def _waiting(cfg: Config, store: Store) -> set[str]:
    """Đề chưa nên lấy khi đã hết neuron hôm nay: đã chờ hôm nay, hoặc nguồn không cần vẽ chắc chắn không đủ ảnh."""
    if media.cf_has_budget(cfg):
        return set()
    out, keys = set(), ("library_tag", "commons", *(("commons_query",) if cfg.commons_search else ()))
    for r in store.rows("todo"):
        vis = json.loads(r["data"])["visuals"]
        free = [any(v.get(k) for k in keys) for v in (vis["hook"], *vis["items"])]
        if store.get(f"wait_images:{r['id']}") == [media._today(), r["data"]] or not free[0] or sum(free[1:]) < ENOUGH_IMAGES:
            out.add(r["id"])
    return out


# Câu mở chỉ vào hình. Bỏ qua cách nói thời gian ("trước đây", "sau này", "ngày này", "xưa kia") và "bên kia"; "đó", "ấy", "nọ"
# không tính vì thường trỏ ngược trong câu ("năm ấy", "từ đó", "một hôm nọ").
_POINTS = re.compile(
    r"(?<!trước )(?<!từ )(?<!sau )(?<!gần )(?<!lâu )\bđây\b"
    r"|(?<!sau )(?<!lúc )(?<!khi )(?<!năm )(?<!ngày )(?<!tháng )(?<!đời )(?<!thời )(?<!lần )\bnày\b"
    r"|(?<!xưa )(?<!trước )(?<!bên )(?<!ngày )(?<!hôm )(?<!năm )\bkia\b"
    r"|\b(?:bức|tấm) (?:ảnh|hình|tranh)\b|\b(?:trong|trên) ảnh\b(?! hưởng)"
    r"|\b(?:trong|trên) hình\b(?! (?:dáng|dung|thức|thể|tượng|chữ|vuông|tròn))"
    r"|\b(?:trong|trên) tranh\b(?! (?:chấp|luận|giành|cãi|đấu|biện))", re.I)


def _refit_hook(topic: dict, draft: dict, src: str) -> tuple[dict, str | None]:
    """Khung 0 không có ảnh riêng: (đề mang mô tả khung 0 đúng thứ sẽ hiện, lỗi giao bên viết sửa câu 1 hoặc None).
    al_su_ngoquyen_coloa_939: câu 1 "Vòng thành đất này là Cổ Loa" trên ảnh cọc Bạch Đằng. Nền giấy mà câu 1 không chỉ trỏ thì
    khỏi viết lại, nhưng mô tả vẫn đổi để mọi vòng viết/soát sau biết khung 0 không có hình."""
    hook, items = topic["visuals"]["hook"], {v["key"]: v for v in topic["visuals"]["items"]}
    if src.startswith("reuse:"):
        what = items[src.removeprefix("reuse:")]["what"]
        ask = f"khung 0 nay là hình khác: {what}. Câu 1 và hook_words phải khớp hình này, vẫn chỉ dùng dữ kiện đề"
    elif src == "texture":
        what = "nền giấy trơn, KHÔNG có hình; câu đầu gọi thẳng tên sự vật, không chỉ trỏ “này”, “đây là”, “bức ảnh”"
        first = " . ".join([draft["lines"][0]["text"], *map(str, draft["hook_words"])]).replace("**", "")
        ask = ("khung 0 nay không có hình: câu 1 và hook_words gọi thẳng tên sự vật, không chỉ trỏ “này”, “kia”, “đây là”, “bức ảnh”"
               if _POINTS.search(first) else None)
    else:
        return topic, None
    return {**topic, "visuals": {**topic["visuals"], "hook": {**hook, "what": what}}}, ask


def _images(cfg: Config, prov: llm.Providers, topic: dict, draft: dict, got: dict, resolver) -> list[str]:
    """Điền `got` (key -> ảnh đạt). Key không có ảnh đạt thì để trống, spec.build dựng cảnh HyperFrames không ảnh; chỉ hoãn
    (không tính lần) khi hết neuron mà chưa đủ ảnh và lịch còn dài. Ảnh vẽ (ai) và ảnh tìm tự động (commons_search) phải qua
    lượt soát ảnh; không nhà cung cấp nào soát được thì KHÔNG dùng ảnh đó. Trả danh sách key rơi xuống cảnh không ảnh."""
    want = ["__hook__"] + list(dict.fromkeys(ln["visual"]["key"] for ln in draft["lines"][1:-1]
                                             if (ln.get("visual") or {}).get("kind") == "image"))
    items = {v["key"]: v for v in topic["visuals"]["items"]}
    skip: dict[str, set] = {}
    faults: dict[str, list] = {}                              # key -> loại lỗi các lần ảnh AI bị loại (để vẽ lại)
    exhausted: set[str] = set()
    ai_maxed: set[str] = set()                                # ảnh AI bị loại cả ở lần vẽ cuối: có thêm neuron cũng không vẽ nữa
    # lấy ảnh -> soát -> thay nguồn bị loại / vẽ lại AI; 4 vòng = một nguồn tìm bị loại + 3 lần vẽ AI
    for _ in range(2 + AI_REDRAWS):
        for key in want:
            if key in got or key in exhausted:
                continue
            vs = topic["visuals"]["hook"] if key == "__hook__" else items[key]
            if faults.get(key) and vs.get("draw"):
                vs = {**vs, "draw": redraw_prompt(vs["draw"], faults[key])}
            try:
                got[key] = resolver.get(key, vs, hook=key == "__hook__", skip=tuple(skip.get(key, ())))
            except media.MediaError as exc:
                exhausted.add(key)
                log(cfg, "media", topic["id"], "no_image", str(exc)[:300], key=key)
        pending = {k: v for k, v in got.items() if v.get("source") in REVIEW_SOURCES and not v.get("reviewed")}
        if not pending or cfg.image_review == "off":
            break
        for mode in ("ai", "found"):
            batch = {k: v for k, v in pending.items() if REVIEW_SOURCES[v["source"]] == mode}
            if not batch:
                continue
            what = {Path(v["abs"]).name: (topic["visuals"]["hook"] if k == "__hook__" else items[k])["what"]
                    for k, v in batch.items()}
            try:
                # chỉ bên nhìn được ảnh (agy, claude, gemini_api; cf_llm khi VSD_CF_LLM_VISION=1)
                rv, who, _ = prov.call(agy.image_prompt(list(what), mode, what), agy.IMAGE_SCHEMA,
                                       files=[Path(v["abs"]) for v in batch.values()], role="image")
                verdict = {Path(str(x.get("file", ""))).name: x for x in rv.get("images") or []}
            except llm.AllProvidersDown as exc:
                verdict, who = {}, None
                log(cfg, "media", topic["id"], "review_unavailable", str(exc)[:300])
            for k, v in batch.items():
                x = verdict.get(Path(v["abs"]).name)
                if x and x.get("ok") is True:
                    v["reviewed"] = who
                    continue
                got.pop(k)
                problem = (x or {}).get("problem") or "không soát được"
                log(cfg, "media", topic["id"], "image_rejected", f"{k} ({v['source']}): {problem}"[:300])
                if v["source"] != "ai":
                    skip.setdefault(k, set()).add(f"commons:{v.get('file')}")
                    continue
                # Ảnh AI bị loại: vẽ lại (tối đa AI_REDRAWS lần nữa) với vế phủ định theo loại lỗi. Không soát được
                # (x rỗng) thì không vẽ lại; hết neuron thì thôi, rơi xuống nguồn khác / cảnh không ảnh như cũ.
                fs = faults.setdefault(k, [])
                if x and len(fs) < AI_REDRAWS and media.cf_has_budget(cfg):
                    fs.append(redraw_fault(problem))
                    log(cfg, "media", topic["id"], "image_redraw", f"{k}: lần {len(fs) + 1}, lỗi {fs[-1]}",
                        key=k, attempt=len(fs) + 1, fault=fs[-1])
                else:
                    skip.setdefault(k, set()).add("ai")
                    if x and len(fs) >= AI_REDRAWS:
                        ai_maxed.add(k)
    fell = [k for k in want if k not in got]
    if not media.cf_has_budget(cfg):
        unpaid = [k for k in fell                             # còn vẽ được nếu có neuron
                  if (topic["visuals"]["hook"] if k == "__hook__" else items[k]).get("draw") and k not in ai_maxed]
        short = "__hook__" in unpaid or sum(k in got for k in want[1:]) < ENOUGH_IMAGES
        if unpaid and short and _can_wait(cfg):
            raise WaitImages("chờ neuron ngày UTC sau để vẽ: " + ", ".join(unpaid), count=False)
    if "__hook__" not in got:
        # Cổng 3 giây đầu chặn cảnh mở chữ trần -> khung 0 phải có nền ảnh: mượn ảnh đạt đầu tiên của đề, không có thì
        # nền giấy dựng tất định. Chữ khung 0 vẫn là hook_words đã qua cổng sự thật.
        reuse = next((k for k in want[1:] if k in got), None)
        got["__hook__"] = ({**got[reuse], "source": f"reuse:{reuse}"} if reuse else
                           media.paper_texture(cfg.img_dir / topic["id"] / "__hook__.jpg", topic["id"]))
        log(cfg, "media", topic["id"], "hook_fallback", got["__hook__"]["source"])
    return fell


def produce(cfg: Config, store: Store, prov: llm.Providers, deps: Deps, row: dict) -> dict:
    topic = row["data"]
    tid = topic["id"]
    qid = f"al_{tid}"
    work = cfg.work / tid
    work.mkdir(parents=True, exist_ok=True)
    # Chặn trùng với mục còn sống / đã đăng. queue/failed/ không chặn: autoloop-retry đã chuyển mục cũ đi.
    if qid in {e.get("id") for e in _ledger(cfg)} or any(
            (cfg.queue / s / f"{qid}.json").exists() for s in (*QUEUE_LIVE, *QUEUE_HOLD, "uploaded")):
        raise Fail(f"mã hàng đợi {qid} đã tồn tại (trùng đề đã chạy)")
    insp = deps.insp()
    resolver = deps.resolver(cfg, tid)
    resolver.log = lambda step, topic, res, why=None, **k: log(cfg, step, topic or tid, res, why, **k)
    hook_card = spec.hook_card_for(tid, cfg.hook_card)
    got: dict = {}
    draft, issues, writer, reviewer = None, [], None, None
    seen: list[str] = []                 # lỗi gộp của MỌI bản trước (không lặp) -> lượt viết lại không tái phạm lỗi cũ
    # Cách kể xoay (ít dùng nhất trong 6 bài gần nhất): gợi ý vào lời giao viết + bộ ưu tiên thiết bị khi dựng spec.
    ck = rotation.pick_cach_ke(qid, spec.recent_specs(cfg.queue, exclude=qid))
    refitted = False                     # đã giao viết lại câu 1 theo khung 0 thật (một lần mỗi đề)
    n, last, bonus = 0, cfg.max_rewrites + 1, True    # bản đầu + tối đa cfg.max_rewrites lần viết lại
    while n < last or (bonus and 1 <= len(issues) <= NEAR_MISS):
        if n >= last:                                 # suýt đạt: thêm đúng một lần, vẫn qua trọn các cổng
            bonus, last = False, last + 1
        n += 1
        store.stage(tid, "write")
        seen = list(dict.fromkeys(seen + issues))
        draft, writer, _ = _call(prov, agy.write_prompt(topic, insp, draft if n > 1 else None, seen,
                                                        hint=rotation.write_hint(ck)), agy.WRITE_SCHEMA)
        fixes = spec.autofix(draft)
        if fixes:
            log(cfg, "autofix", tid, "fixed", "; ".join(fixes)[:600], draft=n, writer=writer)
        _atomic_json(work / f"draft{n}.json", {**draft, "_writer": writer, **({"_autofix": fixes} if fixes else {})})
        store.stage(tid, "check", writer=writer)
        issues, reviewer = _check_draft(cfg, prov, topic, draft, work, n, hook_card, writer)
        store.stage(tid, "check", reviewer=reviewer)
        log(cfg, "check", tid, "pass" if not issues else "fail", "; ".join(issues)[:600], draft=n, writer=writer,
            reviewer=reviewer)
        if issues:
            continue
        store.stage(tid, "media")
        fell = _images(cfg, prov, topic, draft, got, resolver)
        if fell:
            log(cfg, "media", tid, "fallback_scenes", ", ".join(fell))
        src0 = str(got["__hook__"].get("source", ""))
        hook_card = hook_card or src0.startswith(("texture", "reuse:"))     # như spec.build: lint vòng sau đúng thiết bị cảnh 0
        topic, ask = _refit_hook(topic, draft, src0)
        if ask and not refitted:                      # không trừ vào số lần viết lại vì lỗi lời
            refitted, issues, last = True, [ask], last + 1
            continue
        if ask and src0 == "texture":                 # viết lại rồi mà vẫn chỉ vào hình không có: tính là lỗi lời, hết lượt thì trượt
            issues = [ask]
            continue
        store.stage(tid, "spec")
        sp = spec.build(qid, topic, draft, got, hook_card, f"output/cl_staging/vsd/out/{qid}.mp4",
                        recent=spec.recent_specs(cfg.queue, exclude=qid), cach_ke=ck, commons_search=cfg.commons_search)
        lk = sp["look_rotation"]
        dv = lk["devices"]
        log(cfg, "rotate", tid, "ok" if dv["ok"] else "similar",
            f"cách kể {lk['cach_ke']['id']}; dãy cảnh giống tối đa {dv['sim_max']:.2f} (trước xoay {dv['sim_before']:.2f}) "
            f"với {dv['sim_with']}; xếp lại {dv['reshuffled']} lần", cach_ke=lk["cach_ke"]["id"], seq=dv["seq"], draft=n)
        log(cfg, "look", tid, "swapped" if lk["opening"]["swapped"] else "ok",
            f"theme {lk['theme']}: {lk['theme_why']}; nhạc {lk['bgm']}: {lk['bgm_why']}; mở bài: {lk['opening']['why']}",
            theme=lk["theme"], bgm=lk["bgm"], opening=lk["opening"]["sig"], draft=n)
        sp["packaging"]["writer"], sp["packaging"]["reviewer"] = writer, reviewer
        _atomic_json(work / f"spec{n}.json", sp)
        warn = spec.spec_variety(sp)
        if warn:
            issues = [f"đa dạng cảnh sau khi thay cảnh không ảnh (studio): {w}" for w in warn]
            continue
        _atomic_json(cfg.specs_dir / f"{qid}.json", sp)
        store.stage(tid, "layout")
        status, detail = deps.layout(cfg, qid)
        log(cfg, "layout", tid, status, detail[:600] or None)
        if status == "browser":
            browser_health(cfg, store, deps, False, f"check_layout: {detail}")
            raise Defer(f"check_layout: {detail}", "layout", cfg.agy_error_cooldown_min, count=False)
        if status == "infra":
            raise Defer(f"check_layout: {detail}", "layout", cfg.agy_error_cooldown_min)
        browser_health(cfg, store, deps, True, "")
        if status != "ok":
            issues = [f"bố cục (check_layout) lỗi, rút ngắn chữ trên hình: {detail}"]
            continue
        _atomic_json(cfg.queue / "ready" / f"{qid}.json", sp)
        store.stage(tid, "queued", queue_id=qid)
        return {"topic": tid, "queue_id": qid, "draft": n, "title": sp["packaging"]["title"], "writer": writer,
                "reviewer": reviewer, "fallback": fell}
    raise Fail(f"trượt cổng sau {n - 1} lần viết lại: " + "; ".join(issues)[:900])


# ---------------------------------------------------------------- một bước
BROWSER_ALERT_AFTER = 3        # số lần hạ tầng trình duyệt hỏng LIÊN TIẾP thì mở/cập nhật issue (một lần tới khi hồi)
BROWSER_PREFLIGHT_TTL_MIN = 10  # cache kết quả thử trình duyệt


def browser_health(cfg: Config, store: Store, deps: Deps, ok: bool, detail: str) -> None:
    """Đếm lần trình duyệt hỏng liên tiếp; đủ BROWSER_ALERT_AFTER thì báo qua notify (một lần cho tới khi hồi)."""
    if ok:
        if store.get("browser:fails"):
            log(cfg, "browser", None, "recovered", None, after=int(store.get("browser:fails") or 0))
        store.put("browser:fails", 0)
        store.put("browser:alerted", "")
        return
    n = int(store.get("browser:fails") or 0) + 1
    store.put("browser:fails", n)
    log(cfg, "browser", None, "fail", detail[:600], consecutive=n)
    if n >= BROWSER_ALERT_AFTER and not store.get("browser:alerted"):
        try:
            res = deps.alert(cfg, n, detail)
        except Exception as exc:  # noqa: BLE001  báo hỏng không được làm hỏng bước
            res = {"action": "error", "reason": f"{type(exc).__name__}"}
        if res.get("action") in ("opened", "commented"):
            store.put("browser:alerted", now().isoformat(timespec="seconds"))
        log(cfg, "notify", None, res.get("action", "?"), res.get("reason"), kind="browser", number=res.get("number"))


def browser_preflight(cfg: Config, store: Store, deps: Deps) -> tuple[bool, str]:
    """Thử khởi Chromium của check trước khi lấy đề; kết quả cache BROWSER_PREFLIGHT_TTL_MIN phút."""
    c = store.get("browser:preflight")
    if c:
        try:
            if now() - datetime.fromisoformat(c["at"]) < timedelta(minutes=BROWSER_PREFLIGHT_TTL_MIN):
                return bool(c["ok"]), str(c["detail"])
        except (ValueError, KeyError, TypeError):
            pass
    try:
        ok, detail = deps.browser_probe()
    except Exception as exc:  # noqa: BLE001
        ok, detail = False, f"{type(exc).__name__}: {exc}"[:300]
    store.put("browser:preflight", {"at": now().isoformat(timespec="seconds"), "ok": ok, "detail": detail})
    if not ok:     # thử được KHÔNG coi là hồi: chỉ check_layout đo xong (ok/err) mới xoá bộ đếm (check có thể hỏng kiểu khác)
        browser_health(cfg, store, deps, False, f"preflight: {detail}")
    return ok, detail


def step(cfg: Config | None = None, deps: Deps | None = None) -> tuple[str, object]:
    cfg = cfg or config_mod.load()
    deps = deps or Deps()
    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    with (cfg.state_dir / ".step.lock").open("a+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "busy", "một autoloop-step khác đang chạy"
        try:
            return _step_locked(cfg, deps)
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def _step_locked(cfg: Config, deps: Deps) -> tuple[str, object]:
    store = Store(cfg.db)
    loaded = store.sync_dir(cfg.topics_dir)
    if loaded["added"] or loaded["updated"]:
        log(cfg, "topics", None, "loaded", None, added=loaded["added"], updated=loaded["updated"])
    if loaded["errors"]:
        sig = json.dumps(loaded["errors"], ensure_ascii=False)
        if store.get("topics:last_errors") != sig:          # chỉ ghi khi danh sách lỗi đổi, không spam log
            store.put("topics:last_errors", sig)
            log(cfg, "topics", None, "invalid", "; ".join(loaded["errors"])[:2000])
    sync_pipeline(cfg, store)
    recover_stale(cfg, store)
    maybe_notify(cfg, store, deps)
    until = _cooldown_left(store, "layout")          # Cloudflare KHÔNG có nghỉ toàn cục (PO 16/12)
    if until:
        return "deferred", f"check_layout đang nghỉ tới {until}"
    cap = capacity(cfg)
    if cap["full"]:
        return "throttled", cap
    if not store.counts()["todo"]:
        return "no_work", "hết đề todo"
    ok_b, why_b = browser_preflight(cfg, store, deps)
    if not ok_b:                                     # không lấy đề, không gọi LLM khi cổng bố cục chắc chắn hỏng
        return "deferred", f"trình duyệt của check_layout hỏng: {why_b}"
    prov = llm.Providers(cfg, store, run=deps.llm_run, ok=deps.llm_ok, log=lambda *a, **k: log(cfg, *a, **k))
    # Bên đang nghỉ (tới giờ reset hạn mức + 5 phút) coi như không dùng được. Kiểm TRƯỚC khi lấy đề, không gọi LLM nào.
    ok, writer = prov.ready()
    if writer is None:
        cools = {n: prov.cooling(n) for n in cfg.providers if prov.cooling(n)}
        log(cfg, "llm", None, "deferred", "không nhà cung cấp lời nào viết được (đang nghỉ, chưa đăng nhập, thiếu "
            "binary/khoá)", cooldowns=cools)
        return "deferred", "không nhà cung cấp lời nào dùng được"
    if not ok:
        # Chỉ còn một bên: viết xong cũng không soát được -> không lấy đề, không đốt hạn mức của bên còn lại.
        msg = need_other_msg(writer)
        log(cfg, "llm", None, "deferred", msg)
        return "deferred", msg
    wait = _waiting(cfg, store)
    row = store.claim(skip=wait)
    if row is None and wait:
        if _can_wait(cfg):
            return "throttled", {**cap, "why": f"hết neuron vẽ ảnh hôm nay, {len(wait)} đề chờ 00:00 UTC"}
        row = store.claim()                          # lịch sắp trống: ra bài bằng cảnh không ảnh
    if row is None:
        return "no_work", "hết đề todo"
    tid = row["id"]
    log(cfg, "claim", tid, "doing", attempt=row["attempts"])
    try:
        res = produce(cfg, store, prov, deps, row)
    except Defer as d:
        st = store.defer(tid, d.reason, cfg.max_defers, count=d.count)
        if isinstance(d, WaitImages):                # nhớ cả dữ liệu đề: Lead thêm file ảnh thì được lấy lại ngay
            store.put(f"wait_images:{tid}", [media._today(), json.dumps(row["data"], ensure_ascii=False, sort_keys=True)])
        if d.key:
            _set_cooldown(store, d.key, d.minutes)
        log(cfg, "defer", tid, st, d.reason[:600], cooldown=d.key, minutes=d.minutes)
        return ("item_failed" if st == "failed" else "deferred"), {"topic": tid, "reason": d.reason[:300]}
    except Fail as f:
        store.finish(tid, "failed", str(f)[:1500])
        log(cfg, "fail", tid, "failed", str(f)[:1500])
        return "item_failed", {"topic": tid, "reason": str(f)[:300]}
    except Exception as exc:  # noqa: BLE001  lỗi code/hạ tầng: hoãn, không đốt đề
        st = store.defer(tid, f"{type(exc).__name__}: {exc}"[:300], cfg.max_defers)
        log(cfg, "error", tid, st, f"{type(exc).__name__}: {exc}"[:600])
        return "system_error", {"topic": tid, "reason": f"{type(exc).__name__}: {exc}"[:300]}
    log(cfg, "queued", tid, "ok", None, queue_id=res["queue_id"], draft=res["draft"], writer=res["writer"],
        reviewer=res["reviewer"], fallback=res["fallback"])
    return "ok", res


def status(cfg: Config | None = None) -> dict:
    cfg = cfg or config_mod.load()
    store = Store(cfg.db)
    fails = [{"id": r["id"], "reason": r["reason"], "at": r["updated_at"]} for r in store.rows("failed")][-10:]
    return {"counts": store.counts(), "low_threshold": cfg.low_topics, "capacity": capacity(cfg),
            "cooldowns": {k: _cooldown_left(store, k) for k in (*(f"llm:{n}" for n in cfg.providers), "layout")},
            "waiting_images": len(_waiting(cfg, store)) if _can_wait(cfg) else 0,     # đề todo đang chờ neuron 00:00 UTC
            "providers": cfg.providers,
            "cloudflare_today": {"neurons": media.cf_used_today(cfg), "cap": cfg.cf_daily_neurons},
            "queued": [{"id": r["id"], "queue_id": r["queue_id"], "writer": r.get("writer"), "reviewer": r.get("reviewer")}
                       for r in store.rows("doing") if r["stage"] == "queued"],
            "recent_failed": fails, "topics_dir": str(cfg.topics_dir), "db": str(cfg.db)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipelines.vsd")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("autoloop-step", help="xử lý tối đa một đề")
    sub.add_parser("autoloop-status", help="trạng thái đề, hàng đợi, hạn chờ, neuron Cloudflare")
    sub.add_parser("autoloop-sync", help="chỉ nạp đề mới từ topics/ vào sổ")
    v = sub.add_parser("autoloop-validate", help="kiểm file chủ đề (không ghi sổ)")
    v.add_argument("files", nargs="+", type=Path)
    r = sub.add_parser("autoloop-retry", help="đưa đề failed về todo (chuyển mục cũ ở queue/failed sang failed_retried)")
    r.add_argument("ids", nargs="+")
    r.add_argument("--force", action="store_true", help="cho chạy lại cả đề pipeline hỏng ở bước upload")
    w = sub.add_parser("autoloop-withdraw", help="rút một đề todo trong file lead_*.json (chuyển failed, gỡ khỏi file)")
    w.add_argument("id")
    w.add_argument("reason")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "autoloop-step":
            code, res = step()
        elif a.cmd == "autoloop-status":
            code, res = "ok", status()
        elif a.cmd == "autoloop-sync":
            cfg = config_mod.load()
            code, res = "ok", Store(cfg.db).sync_dir(cfg.topics_dir)
        elif a.cmd == "autoloop-validate":
            res = {}
            for f in a.files:
                batch, good, errs = load_file(f)
                res[str(f)] = {"batch": batch, "ok": [t["id"] for t in good], "errors": errs}
            code = "ok" if all(not x["errors"] for x in res.values()) else "invalid"
        elif a.cmd == "autoloop-withdraw":
            cfg = config_mod.load()
            code, res = "ok", withdraw_topic(cfg, Store(cfg.db), a.id, a.reason)
        else:
            cfg = config_mod.load()
            store = Store(cfg.db)
            res = {i: retry_topic(cfg, store, i, force=a.force) for i in a.ids}
            code = "ok"
    except Refused as exc:
        code, res = "refused", str(exc)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"code": "system_error", "result": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1
    print(json.dumps({"code": code, "result": res}, ensure_ascii=False, default=str))
    if a.cmd == "autoloop-validate":
        return 0 if code == "ok" else 2
    return 1 if code in ("system_error", "refused") else 0


if __name__ == "__main__":
    sys.exit(main())
