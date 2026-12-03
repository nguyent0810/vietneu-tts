"""Sổ hạn mức nguồn hình (thiết kế 02/12 §2): ghi "nguồn X đã cạn" để bước cân lại biết còn bao nhiêu ảnh/clip AI.

File `output/cl_staging/long/source_capacity.json` (gitignored, cạnh visual_ledger.json); `SOURCE_CAPACITY=<file>` đổi chỗ.
Khoá `<nguồn>:<tài khoản>` (tài khoản `fs`, `bud` hoặc `shared`). Trạng thái + TTL:
  ok         dùng được, còn cap - used (used về 0 khi sang ngày lượt, tính theo RESET_HOUR)
  limited    hết lượt ngày, tới RESET_HOUR hôm sau
  exhausted  hết tiền/credit: Flow tới ngày 1 tháng sau, Grok 7 ngày rồi thử lại; `clear` để xoá tay
  error      3 lỗi liên tiếp: 30 phút, gấp đôi mỗi lần, tối đa 6 giờ
  blocked    Flow "unusual activity", Grok ZDR: không tự hết, chỉ `clear`
Hết TTL thì đọc ra là `ok`. Mọi số (cap, giờ đặt lại, TTL) ở `tools/long/rebalance_config.py`. Nguồn là REGISTRY
(`SOURCE_REGISTRY`: Gemini, Flow ảnh, ChatGPT, Muse, Cloudflare, Grok, AI cộng đồng...): thêm nguồn = thêm một dòng ở đó.
Khoá lạ chưa có trong registry vẫn ghi/đọc được (cap 0). Chỉ stdlib.

    python tools/long/source_capacity.py status [--channel fs]
    python tools/long/source_capacity.py mark gemini_clip:fs ok|limited|exhausted|error|blocked [--n 1] [--reason "exit 5"]
    python tools/long/source_capacity.py clear flow:shared
    python tools/long/source_capacity.py ok flow:shared        # exit 0 = ok, 3 = đang cạn/chặn (cho script shell)
    python tools/long/source_capacity.py run gemini_image:fs -- <lệnh ...>   # đếm dòng " OK"; exit 5 -> limited,
                                                                             # 402|balance -> exhausted, 502 -> error
"""
from __future__ import annotations

import argparse
import calendar
import contextlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

if __package__ in (None, ""):   # chạy như script: nạp cấu hình cùng thư mục
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import rebalance_config as C  # type: ignore
else:
    from tools.long import rebalance_config as C

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / "output/cl_staging/long/source_capacity.json"
STATES = ("ok", "limited", "exhausted", "error", "blocked")
FMT = "%Y-%m-%dT%H:%M:%S"


def ledger_path(path: Path | str | None = None) -> Path:
    return Path(path or os.environ.get("SOURCE_CAPACITY") or DEFAULT_PATH)


def _ts(dt: datetime) -> str:
    return dt.strftime(FMT)


def _parse(s) -> datetime | None:
    if not s:
        return None
    for fmt in (FMT, "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(str(s), fmt)
        except ValueError:
            continue
    return None


def quota_day(now: datetime) -> str:
    """Ngày lượt: trước RESET_HOUR vẫn tính là hôm trước."""
    return (now - timedelta(hours=C.RESET_HOUR)).date().isoformat()


def next_reset(now: datetime) -> datetime:
    t = now.replace(hour=C.RESET_HOUR, minute=0, second=0, microsecond=0)
    return t if now < t else t + timedelta(days=1)


def _first_of_next_month(now: datetime) -> datetime:
    y, m = (now.year + 1, 1) if now.month == 12 else (now.year, now.month + 1)
    return datetime(y, m, 1)


def default_cap(key: str) -> int | None:
    """Cap/ngày đọc TỪ CẤU HÌNH lúc đọc (không đóng băng vào sổ). None = chưa đo: không chặn, không tính capacity."""
    src, _, acct = key.partition(":")
    reg = C.SOURCE_REGISTRY.get(src)
    if key in C.DEFAULT_CAPS or f"{src}:*" in C.DEFAULT_CAPS:
        cap = C.DEFAULT_CAPS.get(key, C.DEFAULT_CAPS.get(f"{src}:*"))
    else:
        cap = reg.get("cap") if reg else 0
    return None if cap is None else int(cap)


def load(path: Path | str | None = None) -> dict:
    p = ledger_path(path)
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(data: dict, path: Path | str | None = None) -> None:
    p = ledger_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(tmp, p)


@contextlib.contextmanager
def _locked(path: Path | str | None = None):
    p = ledger_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p.with_name(p.name + ".lock"), "a+") as fh:
        try:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX)
        except (ImportError, OSError):   # nền tảng không có flock: vẫn ghi (ghi nguyên tử bằng os.replace)
            pass
        yield


def view(key: str, data: dict | None = None, now: datetime | None = None) -> dict:
    """Trạng thái HIỆU LỰC của một khoá (TTL hết -> ok; sang ngày lượt -> used 0)."""
    now = now or datetime.now()
    e = dict((data or {}).get(key) or {})
    cap = default_cap(key)
    used = int(e.get("used", 0)) if e.get("day") == quota_day(now) else 0
    state = e.get("state", "ok")
    until_s = e.get("until")
    reason = e.get("reason", "")
    until = _parse(until_s)
    if state in ("limited", "exhausted", "error") and (until is None or now >= until):
        state = "ok"
    if state not in STATES:
        state = "ok"
    if state == "ok" and cap is not None and used >= cap:   # dùng hết cap/ngày -> chặn tới giờ đặt lại
        state, until_s, reason = "limited", _ts(next_reset(now)), f"đã dùng {used}/{cap} lượt hôm nay"
    left = max(0, cap - used) if state == "ok" and cap is not None else 0
    return {"key": key, "state": state, "cap": cap, "used": used, "left": left, "until": until_s if state != "ok" else None,
            "reason": reason, "fails": int(e.get("fails", 0))}


def is_ok(key: str, data: dict | None = None, now: datetime | None = None) -> bool:
    return view(key, data if data is not None else load(), now)["state"] == "ok"


def _apply(e: dict, key: str, event: str, n: int, reason: str, now: datetime) -> dict:
    qd = quota_day(now)
    if e.get("day") != qd:
        e["day"], e["used"] = qd, 0
    e.pop("cap", None)   # sổ cũ: cap không đóng băng, luôn đọc cấu hình
    e["used"] = int(e.get("used", 0)) + max(0, int(n))
    src = key.split(":", 1)[0]
    if event == "ok":
        e.update(state="ok", fails=0, backoff=0)
        e.pop("until", None); e.pop("since", None)
        if reason:
            e["reason"] = reason
        return e
    e["since"], e["reason"] = _ts(now), reason or event
    if event == "limited":
        if int(e["used"]) > 0:   # chạm trần thật: ghi số quan sát để chủ kênh chỉnh SOURCE_REGISTRY (không tự đổi cap)
            e["observed_cap"] = int(e["used"])
        e.update(state="limited", until=_ts(next_reset(now)))
    elif event == "exhausted":
        if src == "flow":
            until = _first_of_next_month(now)
        elif src.startswith("grok"):
            until = now + timedelta(days=C.GROK_EXHAUSTED_DAYS)
        else:
            until = now + timedelta(days=C.OTHER_EXHAUSTED_DAYS)
        e.update(state="exhausted", until=_ts(until))
    elif event == "blocked":
        e["state"] = "blocked"
        e.pop("until", None)
    elif event == "error":
        e["fails"] = int(e.get("fails", 0)) + 1
        if e["fails"] >= C.ERROR_AFTER_FAILS:
            e["backoff"] = int(e.get("backoff", 0)) + 1
            mins = min(C.ERROR_BASE_MIN * 2 ** (e["backoff"] - 1), C.ERROR_MAX_MIN)
            e.update(state="error", until=_ts(now + timedelta(minutes=mins)))
        elif e.get("state") not in ("blocked", "exhausted", "limited"):
            e["state"] = "ok"
    else:
        raise ValueError(f"sự kiện lạ {event!r} (có: ok, limited, exhausted, error, blocked)")
    return e


def mark(key: str, event: str, *, n: int = 0, reason: str = "", now: datetime | None = None,
         path: Path | str | None = None) -> dict:
    """Ghi một sự kiện. `ok` + n: cộng n lượt đã dùng (n=1 mặc định ở CLI)."""
    if ":" not in key:
        raise ValueError(f"khoá phải dạng <nguồn>:<tài khoản>, nhận {key!r}")
    now = now or datetime.now()
    with _locked(path):
        data = load(path)
        data[key] = _apply(dict(data.get(key) or {}), key, event, n, reason, now)
        _save(data, path)
    return data[key]


def clear(key: str, path: Path | str | None = None) -> bool:
    with _locked(path):
        data = load(path)
        hit = data.pop(key, None) is not None
        if hit:
            _save(data, path)
    return hit


def channel_of(text: str) -> str:
    """fs_* / L_fs_* -> fs; bud_* / bw_* -> bud; còn lại = chính chuỗi (đã là kênh)."""
    k = str(text or "").removeprefix("L_").lower()
    if k.startswith("fs"):
        return "fs"
    if k.startswith(("bud", "bw")):
        return "bud"
    return k


def keys_for(channel: str, sources) -> list[str]:
    ch = channel_of(channel)
    return [f"{s}:{ch}" if s in C.PER_CHANNEL else f"{s}:shared" for s in sources]


def capacity(channel: str, now: datetime | None = None, path: Path | str | None = None) -> dict:
    """{"images": n, "clips": n}: tổng cap - used của các nguồn đang `ok` thuộc kênh."""
    data, now = load(path), now or datetime.now()
    return {"images": sum(view(k, data, now)["left"] for k in keys_for(channel, C.IMAGE_SOURCES)),
            "clips": sum(view(k, data, now)["left"] for k in keys_for(channel, C.CLIP_SOURCES))}


# ---------------- nguồn cộng đồng (thiết kế 03/12 §2.5): bọc lệnh TÌM của từng nguồn ----------------
class SourceDown(RuntimeError):
    """Nguồn đang cạn/chặn/lỗi: caller nhường nguồn kế (không dừng `fill`)."""

    def __init__(self, key: str, state: str, until: str | None = None):
        super().__init__(f"{key} {state}" + (f" tới {until}" if until else ""))
        self.key, self.state, self.until = key, state, until


def _scrub(text) -> str:
    try:
        from hf_evidence import scrub   # gốc repo (sys.path khi chạy từ media_plan/test)
    except ImportError:
        sys.path.insert(0, str(ROOT))
        from hf_evidence import scrub
    return scrub(text)


def classify_exc(exc: BaseException) -> str | None:
    """HTTPError 429 -> "limited"; 403 có header cf-mitigated hoặc thân chứa "Just a moment" -> "limited";
    401/403 khác -> "blocked"; 5xx -> "error"; URLError/timeout/ConnectionError -> "error"; còn lại (400, 404, ValueError) -> None."""
    import socket
    import urllib.error
    if isinstance(exc, urllib.error.HTTPError):
        code = int(exc.code or 0)
        if code == 429:
            return "limited"
        if code in (401, 403):
            cf = bool(exc.headers and exc.headers.get("cf-mitigated"))
            if not cf:
                try:
                    body = exc.read() or b""
                except Exception:  # noqa: BLE001
                    body = b""
                cf = b"Just a moment" in (body if isinstance(body, bytes) else str(body).encode())
            return "limited" if cf else "blocked"
        if code >= 500:
            return "error"
        return None
    if isinstance(exc, (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError)):
        return "error"
    return None


def guard(key: str, fn, *, path=None, now=None):
    """Nguồn không ok -> SourceDown ngay, không gọi mạng. fn() ném lỗi phân loại được -> mark + SourceDown.
    Lỗi không phân loại được ném nguyên. Thành công mà sổ đang có fails/trạng thái xấu -> mark ok (n=0)."""
    data = load(path)
    v = view(key, data, now)
    if v["state"] != "ok":
        raise SourceDown(key, v["state"], v["until"])
    try:
        out = fn()
    except SourceDown:
        raise
    except Exception as exc:  # noqa: BLE001
        state = classify_exc(exc)
        if state is None:
            raise
        e = mark(key, state, reason=_scrub(f"{type(exc).__name__}: {exc}")[:160], now=now, path=path)
        after = view(key, load(path), now)
        raise SourceDown(key, after["state"] if after["state"] != "ok" else state, e.get("until")) from None
    raw = data.get(key) or {}
    if int(raw.get("fails", 0)) or raw.get("state", "ok") != "ok":
        mark(key, "ok", n=0, now=now, path=path)
    return out


def ready(src: str, channel: str = "shared", *, path=None, now=None) -> bool:
    """Dòng registry có, enabled không False, khoá env (nếu có) tồn tại, sổ đang ok."""
    reg = C.SOURCE_REGISTRY.get(src)
    if not reg or reg.get("enabled") is False:
        return False
    if reg.get("env"):
        try:
            import stock_image
        except ImportError:
            sys.path.insert(0, str(ROOT))
            import stock_image
        if not stock_image.env_key(reg["env"]):
            return False
    key = f"{src}:{channel_of(channel)}" if src in C.PER_CHANNEL else f"{src}:shared"
    return view(key, load(path), now)["state"] == "ok"


_OK_LINE = re.compile(r" OK\b")


def classify(rc: int, log: str) -> str:
    if rc == 0:
        return "ok"
    if rc == 5:
        return "limited"
    if re.search(r"\b402\b|balance", log, re.I):
        return "exhausted"
    return "error"   # 502 / lỗi tạm khác: đếm lỗi liên tiếp


def run(key: str, cmd: list[str], path: Path | str | None = None) -> int:
    """Chạy lệnh tạo ảnh, in lại output, đếm dòng ` OK` cộng vào used, ghi trạng thái theo mã thoát/log."""
    if not cmd:
        raise SystemExit("run cần lệnh sau `--`")
    view_now = view(key, load(path))
    if view_now["state"] != "ok":
        print(f"!! {key} đang {view_now['state']} tới {view_now['until'] or 'khi clear tay'} ({view_now['reason']}) -- bỏ qua lệnh")
        return 75
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL)
    lines: list[str] = []
    assert proc.stdout is not None
    for line in proc.stdout:
        sys.stdout.write(line); sys.stdout.flush()
        lines.append(line)
    rc = proc.wait()
    log = "".join(lines)
    n = sum(1 for ln in lines if _OK_LINE.search(ln))
    event = classify(rc, log)
    e = mark(key, event, n=n, reason=f"exit {rc}" if rc else "", path=path)
    print(f"[source_capacity] {key}: +{n} OK, exit {rc} -> {e.get('state')}")
    return rc


def _status(channel: str | None, path) -> list[str]:
    data, now = load(path), datetime.now()
    keys = sorted(set(data) | set(keys_for(channel, C.IMAGE_SOURCES + C.CLIP_SOURCES + C.COMMUNITY_SOURCES) if channel else set(data)))
    out = []
    for k in keys:
        v = view(k, data, now)
        out.append(f"{k:28s} {v['state']:9s} {v['used']:>3}/{str(v['cap'] if v['cap'] is not None else '-'):<3} còn {v['left']:<3}"
                   + (f" tới {v['until']}" if v["until"] else "") + (f" ({v['reason']})" if v["reason"] and v["state"] != "ok" else ""))
    if channel:
        cap = capacity(channel, now, path)
        out.append(f"capacity {channel_of(channel)}: ảnh {cap['images']}, clip {cap['clips']}")
    return out


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["run"]:
        if "--" not in argv or len(argv) < 4:
            print("dùng: source_capacity.py run <khoá> -- <lệnh ...>", file=sys.stderr)
            return 2
        cut = argv.index("--")
        return run(argv[1], argv[cut + 1:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status"); s.add_argument("--channel")
    m = sub.add_parser("mark"); m.add_argument("key"); m.add_argument("event", choices=STATES)
    m.add_argument("--n", type=int, default=None); m.add_argument("--reason", default="")
    c = sub.add_parser("clear"); c.add_argument("key")
    o = sub.add_parser("ok"); o.add_argument("key")
    a = ap.parse_args(argv)
    if a.cmd == "ok":
        v = view(a.key, load())
        print(f"{a.key}: {v['state']}" + (f" tới {v['until']}" if v["until"] else ""))
        return 0 if v["state"] == "ok" else 3
    if a.cmd == "status":
        print("\n".join(_status(a.channel, None)) or "(sổ trống: mọi nguồn ok theo cap mặc định)")
        return 0
    if a.cmd == "mark":
        n = a.n if a.n is not None else (1 if a.event == "ok" else 0)
        e = mark(a.key, a.event, n=n, reason=a.reason)
        v = view(a.key, load())
        print(f"{a.key}: {v['state']} used {v['used']}/{v['cap']}" + (f" tới {v['until']}" if v["until"] else ""))
        return 0
    print(f"{a.key}: {'đã xoá' if clear(a.key) else 'không có trong sổ'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
