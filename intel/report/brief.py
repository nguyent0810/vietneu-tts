"""Bản tin sáng TƯ VẤN cho FS, BUD, VSD qua Cloudflare Workers AI (gói miễn phí). PO duyệt 14/12 (#778).

    python3 -m intel brief --date 2026-12-14      # ghi $INTEL_HOME/outbox/public/brief/2026-12-14.md
    python3 -m intel pr --brief --merge           # đường chạy hằng ngày: bản tin trước, rồi chép outbox lên PR

Đề do code chọn, không qua mô hình (`intel/report/picks.py`, PO duyệt 31/12/2026): lấy từ báo cáo công khai của ngày
(`outbox/public/daily/YYYY/MM/<ngày>.json`), so với báo cáo 7 ngày trước, luật `intel.brief` của kênh và sổ quyết định
`docs/intel/decisions.jsonl`. Tiêu đề, view, r, link chép nguyên từ dữ liệu.

Mục "Đối thủ hot làm gì" mỗi kênh (`intel/report/hot.py`): đọc `summary.json` mới nhất (ngày <= ngày bản tin, cũ tối đa
3 ngày) trong hộp thư `$INTEL_HOME/inbox/hot/<ngày>/` (đổi bằng `INTEL_HOT_INBOX`) mà máy nhà đẩy lên. Bảng trung vị do
code tính và chép; mô hình chỉ được viết <= 3 dòng "điều có thể học", mỗi dòng soát `line_ok` với nguồn là CHÍNH bảng của
kênh đó, và chỉ khi đo >= `LEARN_MIN_N` video (ít hơn: chỉ một dòng, không in bảng). Thiếu/cũ/hỏng/`blocked_by_bot`: một dòng "Đêm qua không có phân tích video hot: <lý do>".

Mô hình chỉ còn viết "điều có thể học"; khoá chỉ đọc từ `CF_ACCOUNT_ID` + `CF_AI_TOKEN`, thiếu khoá hoặc API hỏng thì bỏ
các dòng ấy. Gọi API không theo redirect (không lộ header khoá). Bản tin không bao giờ làm hỏng đường chạy hằng ngày (`run_safe`).
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

from .. import config, decisions
from ..redact import findings, scrub
from . import daily, own, picks
from . import hot as hotmod
from .vi_lang import foreign

CHANNELS = ("fs", "bud", "vsd")
BANNER = "Bản tin TƯ VẤN — Lead đối chiếu plan đã duyệt của từng kênh rồi quyết thêm/đổi/bỏ; không thay plan."
DEFAULT_API = "https://api.cloudflare.com/client/v4"
DEFAULT_MODELS = ("@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-3.1-8b-instruct")
ENV_ACCOUNT, ENV_TOKEN, ENV_MODELS, ENV_API = "CF_ACCOUNT_ID", "CF_AI_TOKEN", "INTEL_BRIEF_MODELS", "CF_AI_API_BASE"
SUGGEST = 3                       # số "điều có thể học" tối đa mỗi kênh
MAX_TOKENS = 900
LEARN_MIN_N = 5                   # "Điều có thể học" chỉ viết khi đo >= 5 video của kênh (#897: n=1 không thành khuyến nghị)
TIMEOUT = 90.0
_MODEL = re.compile(r"@cf/[A-Za-z0-9._/-]+")              # dùng fullmatch (không lọt "\n" cuối như `$`)
_ACCOUNT = re.compile(r"[A-Za-z0-9]{8,64}")
_NUMBER = re.compile(r"\d+(?:[.,:/]\d+)*")
_URL = re.compile(r"https?://[^\s)\]>\"']+")
# Tên miền / link KHÔNG có scheme ("youtu.be/X", "www.a.com", "bit.ly/x", "example.com"): chỉ tính là link khi có
# "www.", có đường dẫn "/…" hoặc đuôi miền phổ biến, để chữ thường như "TP.HCM", "v.v." không bị coi là link.
_BARE = re.compile(r"(?i)(?<![\w@.-])(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}(?:/[^\s)\]>\"']*)?")
_TLD = frozenset({"com", "net", "org", "vn", "be", "ly", "io", "co", "me", "info", "tv", "gl", "app", "xyz", "link",
                  "to", "cc", "us", "uk", "site", "online", "page", "dev", "ai", "gg", "edu", "gov", "biz", "asia"})
_BANNED = re.compile(r"(?i)quý\s+vị")
LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})

LEARN_SYSTEM = (
    "Bạn là biên tập viên một kênh YouTube tiếng Việt. Người dùng đưa bảng số đo video đối thủ đang hot (máy đo). Viết tối "
    "đa 3 điều kênh có thể học, mỗi điều MỘT câu ngắn, CHỈ dựa vào số trong bảng, gọi người xem là \"bạn\", không bao giờ "
    "dùng \"quý vị\". KHÔNG bịa số: mọi con số trong câu phải có nguyên văn trong bảng (giữ dấu phẩy thập phân như bảng); "
    "không viết đường link. Tương quan không phải nhân quả: viết \"có thể thử\", không khẳng định. Chỉ trả về đúng một "
    'object JSON, không thêm chữ nào khác, dạng {"hoc": ["...", "..."]}.'
)


class BriefError(RuntimeError):
    """Không gọi được mô hình (thông điệp đã che bí mật, không chứa khoá)."""


# ---------------------------------------------------------------- dữ liệu vào

def report_path(home: Path, day: date) -> Path:
    return home / "outbox" / "public" / "daily" / f"{day:%Y}" / f"{day:%m}" / f"{day.isoformat()}.json"


def brief_path(home: Path, day: date) -> Path:
    return home / "outbox" / "public" / "brief" / f"{day.isoformat()}.md"


# ---------------------------------------------------------------- gọi Workers AI

def settings_from_env(env: dict) -> dict:
    account, token = (env.get(ENV_ACCOUNT) or "").strip(), (env.get(ENV_TOKEN) or "").strip()
    models = tuple(m.strip() for m in (env.get(ENV_MODELS) or "").split(",") if m.strip()) or DEFAULT_MODELS
    api = (env.get(ENV_API) or DEFAULT_API).rstrip("/")
    return {"account": account, "token": token, "models": models, "api": api}


def _check_target(api: str, account: str, model: str) -> None:
    parts = urlsplit(api)
    if parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in LOOPBACK):
        raise BriefError("CF_AI_API_BASE phải là https (http chỉ cho máy cục bộ)")
    if parts.username or parts.password:
        raise BriefError("CF_AI_API_BASE không được chứa thông tin đăng nhập")
    if not _ACCOUNT.fullmatch(account):
        raise BriefError(f"{ENV_ACCOUNT} sai dạng")
    if not _MODEL.fullmatch(model) or ".." in model or "//" in model:
        raise BriefError(f"tên mô hình sai dạng: {model!r}")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Không theo redirect: urllib chép header Authorization sang URL mới, tức lộ `Bearer CF_AI_TOKEN` cho máy khác."""

    def redirect_request(self, *args, **kwargs):
        return None


def call_model(cfg: dict, model: str, user: str, opener=None, *, system: str) -> str:
    """Một lượt POST /accounts/{id}/ai/run/{model}. Trả chữ mô hình sinh ra; lỗi -> BriefError (đã che khoá)."""
    _check_target(cfg["api"], cfg["account"], model)
    url = f"{cfg['api']}/accounts/{cfg['account']}/ai/run/{model}"
    payload = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
               "max_tokens": MAX_TOKENS, "temperature": 0.4}
    request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST", headers={
        "Authorization": f"Bearer {cfg['token']}", "Content-Type": "application/json", "User-Agent": "vietneu-intel-brief"})
    opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)
    clean = lambda text: scrub(text).replace(cfg["token"], "***") if cfg["token"] else scrub(text)  # noqa: E731
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            body = response.read(2_000_000)
    except urllib.error.HTTPError as exc:
        raise BriefError(clean(f"{model}: HTTP {exc.code}")) from None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise BriefError(clean(f"{model}: {type(exc).__name__}")) from None
    try:
        data = json.loads(body)
    except ValueError:
        raise BriefError(f"{model}: phản hồi không phải JSON") from None
    if not isinstance(data, dict) or data.get("success") is False:
        raise BriefError(f"{model}: API báo lỗi")
    result = data.get("result") or {}
    text = result.get("response") if isinstance(result, dict) else None
    if isinstance(text, (dict, list)):
        return json.dumps(text, ensure_ascii=False)
    if not isinstance(text, str) or not text.strip():
        raise BriefError(f"{model}: phản hồi rỗng")
    return text


def _first_object(text: str) -> dict:
    """Object JSON đầu tiên trong chữ mô hình (raw_decode: chữ/`{}` phía sau không làm hỏng)."""
    if "{" not in text:
        raise BriefError("mô hình không trả JSON")
    decoder, data, start = json.JSONDecoder(), None, text.find("{")
    while start >= 0:
        try:
            data, _ = decoder.raw_decode(text, start)
        except ValueError:
            start = text.find("{", start + 1)
            continue
        if isinstance(data, dict):
            break
        data, start = None, text.find("{", start + 1)
    if data is None:
        raise BriefError("JSON của mô hình hỏng")
    return data


def _is_bare_link(token: str) -> bool:
    host = token.split("/", 1)[0].lower()
    return host.startswith("www.") or "/" in token or host.rsplit(".", 1)[-1] in _TLD


def _bare_links(text: str) -> set[str]:
    return {t for t in (m.group(0).rstrip(".,;:") for m in _BARE.finditer(text)) if _is_bare_link(t)}


def _tokens(source: str) -> tuple[set[str], set[str], set[str]]:
    urls = {url.rstrip(".,;:") for url in _URL.findall(source)}
    bare = _bare_links(_URL.sub(" ", source)) | {url.split("://", 1)[1] for url in urls}
    return urls, bare, set(_NUMBER.findall(_URL.sub(" ", source)))


def line_ok(text: str, source: str) -> bool:
    """Dòng chữ của mô hình dùng được: không rỗng, mọi số và link là TOKEN NGUYÊN VẸN có trong dữ liệu (so tập, không so
    chuỗi con: "7" không lọt nhờ "2027", link cắt cụt không lọt nhờ link thật), không "quý vị", không chuỗi dạng bí mật."""
    if not text or len(text) > 300 or _BANNED.search(text) or findings(text):
        return False
    urls, bare, numbers = _tokens(source)
    if any(url.rstrip(".,;:") not in urls for url in _URL.findall(text)):
        return False
    rest = _URL.sub(" ", text)
    if "://" in rest or any(link not in bare for link in _bare_links(rest)):   # scheme lạ, tên miền/link trần bịa
        return False
    # chỉ che chuỗi THẬT là link trần; "1.000.000.view" không phải link nên số trong đó vẫn bị soát
    cleaned = _BARE.sub(lambda m: " " if _is_bare_link(m.group(0).rstrip(".,;:")) else m.group(0), rest)
    return all(number in numbers for number in _NUMBER.findall(cleaned))


# ---------------------------------------------------------------- dựng bản tin

def _views(count: int) -> str:
    return f"{count:,}".replace(",", ".")


def _title(text: str, limit: int = 110) -> str:
    """Tiêu đề của người khác in trong markdown: gọn một dòng, không để ký tự định dạng làm gãy link hay thành thẻ."""
    text = re.sub(r"(?i)\bwww\.", "www ", text.replace("://", " "))             # GitHub tự biến URL trần thành link bấm được
    text = text if len(text) <= limit else text[: limit - 1].rstrip() + "…"
    return re.sub(r"([\\\[\]*_`<>|])", r"\\\1", text)


def _stats(entry: picks.Entry) -> str:
    times = f"{entry.r:.1f}".replace(".", ",")
    return f"[{_views(entry.views)} view sau {entry.age_h} giờ](https://youtu.be/{entry.video_id}), gấp {times} lần mức kênh họ"


def digest_section(name: str, found: picks.Digest, calendar: list[dict], mine: object, rules: config.IntelConfig) -> list[str]:
    lines = [f"## {name}"]
    if not found.fresh:
        lines.append("**Hôm nay không có đề mới đáng đổi plan.**")
    else:
        more = f" (còn {found.more_fresh} đề nữa, bản tin sau in tiếp)" if found.more_fresh else ""
        lines.append(f"**{len(found.fresh)} đề mới**{more}")
    for rank, entry in enumerate(found.fresh, start=1):
        lines.append(f"{rank}. **{_title(entry.title)}**" + (" (đã nêu, view vừa tăng gấp đôi)" if entry.grew else ""))
        lines.append(f"   - {_stats(entry)}" + (f" ({_title(entry.channel, 40)})" if entry.channel else ""))
        if entry.phrase:
            lines.append(f"   - Người xem gõ: “{_title(entry.phrase, 60)}”")
        if entry.own_links and not own.same_topic(mine, entry.video_id):
            lines.append(f"   - Kênh mình đã có: {', '.join(entry.own_links)}")
        home = own.entry_line(mine, entry.video_id, entry.title, rules)
        if home:
            lines.append(f"   - Kênh mình, {home}")
        lines.append(f"   - Mã: `{entry.video_id}`")
    for lane in found.lanes:
        new = sum(1 for entry in lane.entries if entry.new)
        lines += ["", f"**Nhóm {lane.ten}** ({f'{new} video mới' + (f', còn {lane.more} nữa' if lane.more else '') if new else 'không có video mới'}): {lane.cach_dung}"]
        lines += [f"- {_title(entry.title, 70)}: {_stats(entry)}{'' if entry.new else ' · đã nêu'}" for entry in lane.entries]
    if found.still:
        lines += ["", "**Vẫn còn từ hôm trước:** " + "; ".join(
            f"[{_title(e.title, 50)}](https://youtu.be/{e.video_id}) {_views(e.views)} view, {e.seen_days} ngày" for e in found.still)]
    lines += own.section(mine, _title)
    if found.phrases:
        lines += ["", "**Người xem mới gõ:** " + "; ".join(f"“{_title(p, 60)}”" for p in found.phrases)]
    if calendar:
        lines += ["", "**Lịch 21 ngày:** " + "; ".join(
            f"{e['event_date'][8:10]}/{e['event_date'][5:7]} {_title(e['name'], 50)}" for e in calendar[:6])]
    notes = [f"{count} {what}" for count, what in ((found.weak, f"video chưa gấp {picks.R_MIN:g} lần mức kênh họ"), (found.stale, "mục ngày đã qua"), (found.skipped, "mục không phải đề của kênh"),
                                                   (found.decided, "đề Lead đã quyết")) if count]
    if notes:
        lines += ["", f"_Máy đã bỏ {', '.join(notes)}._"]
    return lines


def _calendar(report: dict, kenh: str) -> list[dict]:
    channels = report.get("channels")
    data = channels.get(kenh) if isinstance(channels, dict) else None
    items = data.get("calendar") if isinstance(data, dict) else None
    return [e for e in items if isinstance(e, dict) and isinstance(e.get("name"), str) and re.fullmatch(r"\d{4}-\d\d-\d\d", str(e.get("event_date")))] \
        if isinstance(items, list) else []


def learn_prompt(name: str, table: list[str]) -> str:
    return "\n".join([f"Kênh: {name}", "", "Số đo video đối thủ đang hot (máy đo, không phải ý kiến):", *table, "",
                      f"Viết tối đa {SUGGEST} điều kênh có thể học, trả JSON như đã dặn."])


def parse_learn(text: str) -> list[str]:
    items = _first_object(text).get("hoc")
    if not isinstance(items, list):
        raise BriefError("JSON thiếu hoc")
    out = [" ".join(item.split()) for item in items if isinstance(item, str) and item.strip()]
    if not out:
        raise BriefError("mô hình không viết được điều nào")
    return out[:SUGGEST]


def hot_section(kenh: str, name: str, hot_data: dict | None, cfg: dict, ready: bool, opener, log,
                problems: list[str], used: set[str]) -> list[str]:
    """Mục "Đối thủ hot làm gì": bảng số do code chép; mô hình (nếu có khoá) chỉ viết <= 3 dòng "điều có thể học", mỗi
    dòng phải qua `line_ok` với nguồn là CHÍNH bảng của kênh này (mọi số phải có trong bảng)."""
    if not hot_data or not hot_data.get("ok"):
        reason = (hot_data or {}).get("reason") or "chưa đọc hộp thư"
        return ["", f"Đêm qua không có phân tích video hot: {reason}."]
    count, table = hotmod.channel_table(hot_data, kenh)
    if not table:
        return ["", f"Đêm qua không có phân tích video hot: không đo video nào của kênh này (ngày {hot_data['date']})."]
    if 0 < count < LEARN_MIN_N:
        return ["", f"_Đo video đối thủ hot: mới {count} video ngày {hot_data['date']}, chưa đủ {LEARN_MIN_N} để rút điều gì._"]
    title = (f"đo trên {count} video, ngày {hot_data['date']}" if count else
             f"đêm {hot_data['date']} không đo video nào của kênh này; chỉ có bảng so 14 ngày")
    lines = ["", f"### Đối thủ hot làm gì ({title})",
             "_Số do máy đo và chép nguyên (heuristic, n nhỏ: đọc như tín hiệu, không phải kết luận)._", "", *table]
    if not (ready and count):
        return lines
    source = "\n".join(table)
    for model in cfg["models"]:
        try:
            ideas = parse_learn(call_model(cfg, model, learn_prompt(name, table), opener, system=LEARN_SYSTEM))
        except BriefError as exc:
            problems.append(f"{kenh} hot: {exc}")
            log(f"brief {kenh} hot: {exc}")
            continue
        used.add(model)
        kept = [idea for idea in ideas if line_ok(idea, source) and not foreign(idea)]
        if kept:
            lines += ["", f"Điều có thể học (mô hình {model} viết từ bảng trên):", *[f"- {idea}" for idea in kept]]
        if len(kept) < len(ideas):
            if not kept:
                lines.append("")          # dòng trống ngăn bảng markdown phía trên với dòng ghi chú
            lines.append(f"_Máy bỏ {len(ideas) - len(kept)} dòng của mô hình vì có số/link không có trong bảng hoặc từ cấm._")
        break
    return lines


_NICHE_KEYS = {"channel_id": str, "channel": str, "video_id": str, "title": str, "views": int, "r": (int, float), "query": str}


def _typed(item: object, keys: dict) -> bool:
    """Mục từ JSON báo cáo đúng kiểu từng khoá (bool không được giả làm số)."""
    if not isinstance(item, dict):
        return False
    for key, kind in keys.items():
        value = item.get(key)
        ok = isinstance(value, bool) if kind is bool else isinstance(value, kind) and not isinstance(value, bool)
        if not ok:
            return False
    if "ext_subs" in item and item["ext_subs"] is not None and (isinstance(item["ext_subs"], bool) or not isinstance(item["ext_subs"], int)):
        return False
    return True


def niche_section(report: dict, day: date, shown: dict[str, str] | None = None) -> list[str]:
    """Mục "Kênh/ngách mới" (dò mỗi tuần) chỉ cho FS/BUD/VSD, chép nguyên từ báo cáo ngày. Lượt dò chạy SAU giờ bản tin nên
    in ở bản tin đầu tiên sau lượt dò; bản tin trước (`shown`) đã in lượt đó thì thôi."""
    scan = report.get("niche_scan")
    if not isinstance(scan, dict) or "scan_date" not in scan:
        return []
    channels = scan.get("channels") if isinstance(scan.get("channels"), dict) else {}
    clean = {kenh: [e for e in channels[kenh] if _typed(e, _NICHE_KEYS)] for kenh in CHANNELS
             if isinstance(channels.get(kenh), list)}
    date_text = scan["scan_date"] if isinstance(scan["scan_date"], str) else None
    try:
        if date_text and (day - date.fromisoformat(date_text)).days >= picks.MEMORY_DAYS:
            return []
    except ValueError:
        return []
    lines = daily.niche_lines({"scan_date": date_text, "channels": {k: v for k, v in clean.items() if v}})
    if any(lines[0] in text for text in (shown or {}).values()):
        return []
    return [""] + lines


def build(report: dict, day: date, cfg: dict, opener=None, log: Callable[[str], None] = print, hot: dict | None = None,
          history: list[dict] = (), book: decisions.Book = decisions.Book(), shown: dict[str, str] | None = None) -> str:
    """`hot` = kết quả `hot.load` (None: không thêm mục video hot). `history` = báo cáo các ngày trước (`picks.load_history`),
    `shown` = các bản tin đã gửi (`picks.load_shown`)."""
    sections: list[str] = []
    used: set[str] = set()
    problems: list[str] = []
    ready = bool(cfg["account"] and cfg["token"])
    channels = report.get("channels") if isinstance(report.get("channels"), dict) else {}
    for kenh in CHANNELS:
        name = daily.CHANNEL_NAME.get(kenh, kenh.upper())
        if not isinstance(channels.get(kenh), dict):
            sections += ["", f"## {name}", "- Báo cáo hôm nay không có kênh này."]
        else:
            rules = config.load(kenh)
            found = picks.digest(report, rules, day, list(history), book.hidden(kenh, day), shown)
            sections += [""] + digest_section(name, found, _calendar(report, kenh), channels[kenh].get("own"), rules)
        if hot is not None:
            sections += hot_section(kenh, name, hot, cfg, ready, opener, log, problems, used)
    sections += niche_section(report, day, shown)
    head = [BANNER, "", f"# Bản tin sáng {day:%d/%m/%Y} (FS, BUD, VSD)",
            f"Nguồn: `docs/intel/daily/{day:%Y}/{day:%m}/{day.isoformat()}.json`"
            + (f" + phân tích video hot đêm {hot['date']}" if hot and hot.get("ok") else "")
            + f". Đề chọn bằng code, nhớ {picks.MEMORY_DAYS} ngày."
            + (f" Mô hình viết mục điều có thể học: {', '.join(sorted(used))}." if used else ""),
            "Lấy hoặc loại một đề: `python3 -m intel decide lay|loai <kênh> <mã>` rồi commit `docs/intel/decisions.jsonl`"
            + (f" (sổ đang dùng: dòng mới nhất {book.newest})." if book.newest else ".")]
    if problems:
        head.append("Ghi chú máy: " + "; ".join(sorted(set(problems)))[:400])
    return "\n".join(head + sections) + "\n"


def run(day: date, env: dict | None = None, *, force: bool = False, opener=None,
        log: Callable[[str], None] = print) -> Path | None:
    """Ghi bản tin của ngày `day`. Không có báo cáo ngày -> None. Đã có bản tin (và không `force`) -> giữ nguyên."""
    env = dict(os.environ) if env is None else env
    home = config.home(env)
    source, target = report_path(home, day), brief_path(home, day)
    if not source.is_file():
        log(f"brief: chưa có báo cáo {day.isoformat()}, bỏ qua")
        return None
    if target.is_file() and not force:
        log(f"brief: đã có {target.name}, giữ nguyên (thêm --force để viết lại)")
        return target
    report = json.loads(source.read_text(encoding="utf-8"))
    try:                                  # hộp thư video hot là đầu vào không tin cậy: hỏng thì chỉ ghi một dòng
        hot = hotmod.load(hotmod.inbox_dir(home, env), day)
    except Exception as exc:  # noqa: BLE001
        hot = {"ok": False, "reason": f"không đọc được hộp thư ({type(exc).__name__})"}
    if not hot.get("ok"):
        log(f"brief: video hot: {hot.get('reason')}")
    decisions.refresh(env, log)
    history = picks.load_history(day, [home / "outbox" / "public" / "daily", config.REPO / "docs" / "intel" / "daily"])
    shown = picks.load_shown(day, [home / "outbox" / "public" / "brief", config.REPO / "docs" / "intel" / "brief"])
    text = build(report, day, settings_from_env(env), opener=opener, log=log, hot=hot, history=history,
                 book=decisions.read(decisions.path(env)), shown=shown)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".md.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(target)
    log(f"brief: đã ghi {target}")
    return target


def run_safe(day: date, env: dict | None = None, **kwargs) -> Path | None:
    """Như `run` nhưng không bao giờ ném lỗi (đường chạy hằng ngày không được hỏng vì bản tin)."""
    log = kwargs.get("log", print)
    token = ((env if env is not None else os.environ).get(ENV_TOKEN) or "").strip()
    try:
        return run(day, env, **kwargs)
    except Exception as exc:  # noqa: BLE001
        message = scrub(f"{type(exc).__name__}: {exc}")
        log("brief hỏng, bỏ qua: " + (message.replace(token, "***") if token else message))
        return None
