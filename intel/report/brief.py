"""Bản tin sáng TƯ VẤN cho FS, BUD, VSD qua Cloudflare Workers AI (gói miễn phí). PO duyệt 14/12 (#778).

    python3 -m intel brief --date 2026-12-14      # ghi $INTEL_HOME/outbox/public/brief/2026-12-14.md
    python3 -m intel pr --brief --merge           # đường chạy hằng ngày: bản tin trước, rồi chép outbox lên PR

Đầu vào CHỈ là báo cáo công khai của ngày (`outbox/public/daily/YYYY/MM/<ngày>.json`): đề nóng (điểm, bằng chứng, tỉ số
r), "đã có trên kênh", lịch 21 ngày. Mô hình chỉ được CHỌN đề trong danh sách đánh số và viết hai dòng chữ (góc kể, tiêu đề
gợi ý). Đề, điểm, bằng chứng (link, r, view) và cờ "đã có trên kênh?" do code chép nguyên văn từ dữ liệu, không qua mô hình.
Soát sau: dòng chữ của mô hình có số, link hay tên miền trần không nằm trong dữ liệu CỦA CHÍNH ĐỀ ĐÓ (cộng lịch kênh), có
"quý vị", hay có chuỗi dạng bí mật (`redact.findings`) thì bị bỏ. Lẫn tiếng nước ngoài (`vi_lang.foreign`, #897): hỏi lại
một lần "chỉ tiếng Việt", vẫn lẫn thì bỏ góc kể + tiêu đề của đề đó. Gọi API không theo redirect (không lộ header khoá).

Mục "Đối thủ hot làm gì" mỗi kênh (`intel/report/hot.py`): đọc `summary.json` mới nhất (ngày <= ngày bản tin, cũ tối đa
3 ngày) trong hộp thư `$INTEL_HOME/inbox/hot/<ngày>/` (đổi bằng `INTEL_HOT_INBOX`) mà máy nhà đẩy lên. Bảng trung vị do
code tính và chép; mô hình chỉ được viết <= 3 dòng "điều có thể học", mỗi dòng soát `line_ok` với nguồn là CHÍNH bảng của
kênh đó, và chỉ khi đo >= `LEARN_MIN_N` video (ít hơn: "chưa đủ mẫu"). Thiếu/cũ/hỏng/`blocked_by_bot`: một dòng "Đêm qua không có phân tích video hot: <lý do>".

Khoá chỉ đọc từ biến môi trường `CF_ACCOUNT_ID` + `CF_AI_TOKEN`. Thiếu khoá hoặc API hỏng: ghi bản dự phòng tất định
(top 3 theo điểm, không lời bình) và ghi log; không bao giờ làm hỏng đường chạy hằng ngày (`run_safe`).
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

from .. import config
from ..redact import findings, scrub
from . import daily
from . import hot as hotmod
from .vi_lang import foreign

CHANNELS = ("fs", "bud", "vsd")
BANNER = "Bản tin TƯ VẤN — Lead đối chiếu plan đã duyệt của từng kênh rồi quyết thêm/đổi/bỏ; không thay plan."
DEFAULT_API = "https://api.cloudflare.com/client/v4"
DEFAULT_MODELS = ("@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-3.1-8b-instruct")
ENV_ACCOUNT, ENV_TOKEN, ENV_MODELS, ENV_API = "CF_ACCOUNT_ID", "CF_AI_TOKEN", "INTEL_BRIEF_MODELS", "CF_AI_API_BASE"
PROMPT_TOP = 8                    # số đề đưa vào prompt mỗi kênh
SUGGEST = 3                       # số gợi ý tối đa mỗi kênh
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

SYSTEM = (
    "Bạn là biên tập viên gợi ý đề cho một kênh YouTube tiếng Việt. Bạn chỉ được chọn đề trong danh sách đánh số mà người "
    "dùng đưa. Với mỗi đề chọn, viết một câu góc kể (cách triển khai) và một tiêu đề gợi ý tiếng Việt tự nhiên, gọi người "
    "xem là \"bạn\", không bao giờ dùng \"quý vị\". KHÔNG bịa số liệu: không viết con số, năm, ngày hay đường link nào không "
    "có nguyên văn trong dữ liệu. Không chọn đề đã có trên kênh. Chỉ trả về đúng một object JSON, không thêm chữ nào khác, "
    'dạng {"goi_y": [{"so": <số thứ tự đề>, "goc_ke": "...", "tieu_de": "..."}]}, tối đa 3 mục, đề mạnh nhất trước.'
)
LEARN_SYSTEM = (
    "Bạn là biên tập viên một kênh YouTube tiếng Việt. Người dùng đưa bảng số đo video đối thủ đang hot (máy đo). Viết tối "
    "đa 3 điều kênh có thể học, mỗi điều MỘT câu ngắn, CHỈ dựa vào số trong bảng, gọi người xem là \"bạn\", không bao giờ "
    "dùng \"quý vị\". KHÔNG bịa số: mọi con số trong câu phải có nguyên văn trong bảng (giữ dấu phẩy thập phân như bảng); "
    "không viết đường link. Tương quan không phải nhân quả: viết \"có thể thử\", không khẳng định. Chỉ trả về đúng một "
    'object JSON, không thêm chữ nào khác, dạng {"hoc": ["...", "..."]}.'
)
REWRITE_SYSTEM = (
    "Bạn là biên tập viên tiếng Việt. Người dùng đưa một góc kể và một tiêu đề gợi ý bị lẫn chữ nước ngoài (chữ Hán, chữ "
    "Pháp, chữ Anh). Viết lại CHỈ bằng tiếng Việt, giữ nguyên ý, không thêm con số hay đường link nào mới, gọi người xem là "
    "\"bạn\". Chỉ trả về đúng một object JSON, không thêm chữ nào khác, "
    'dạng {"goc_ke": "...", "tieu_de": "..."}.'
)


class BriefError(RuntimeError):
    """Không gọi được mô hình (thông điệp đã che bí mật, không chứa khoá)."""


# ---------------------------------------------------------------- dữ liệu vào

def report_path(home: Path, day: date) -> Path:
    return home / "outbox" / "public" / "daily" / f"{day:%Y}" / f"{day:%m}" / f"{day.isoformat()}.json"


def brief_path(home: Path, day: date) -> Path:
    return home / "outbox" / "public" / "brief" / f"{day.isoformat()}.md"


def _own_flag(cand: dict) -> str:
    links = [link for link in cand.get("own_links") or [] if isinstance(link, str)]
    if cand.get("novelty_status") == "nhan_khuon":
        return "có bài cùng đề đã trúng (nhân khuôn)" + (f": {', '.join(links)}" if links else "")
    if links:
        return "có: " + ", ".join(links)
    return "chưa"


def _evidence(cand: dict) -> str:
    parts = []
    for item in cand.get("evidence") or []:
        try:
            parts.append(daily._evidence(item))
        except (KeyError, TypeError, ValueError):
            continue
    return "; ".join(parts) or "—"


def channel_input(report: dict, kenh: str) -> dict | None:
    data = (report.get("channels") or {}).get(kenh)
    if not isinstance(data, dict):
        return None
    cands = [c for c in data.get("candidates") or [] if isinstance(c, dict) and c.get("label")]
    cands = sorted(cands, key=lambda c: (-float(c.get("score") or 0), str(c["label"])))[:PROMPT_TOP]
    return {"kenh": kenh, "name": daily.CHANNEL_NAME.get(kenh, kenh.upper()), "candidates": cands,
            "already": [c for c in data.get("already_on_channel") or [] if isinstance(c, dict) and c.get("label")],
            "calendar": [e for e in data.get("calendar") or [] if isinstance(e, dict) and e.get("name")]}


def prompt(data: dict) -> str:
    lines = [f"Kênh: {data['name']}", "", "Đề nóng hôm nay (máy chấm điểm, đánh số):"]
    for n, cand in enumerate(data["candidates"], start=1):
        flags = f" ({', '.join(cand.get('flags') or [])})" if cand.get("flags") else ""
        lines.append(f"#{n} | đề: {cand['label']}{flags} | điểm {cand.get('score')} | tin cậy {cand.get('confidence')} | "
                     f"định dạng máy gợi ý: {cand.get('format_hint')} | đã có trên kênh: {_own_flag(cand)} | "
                     f"bằng chứng: {_evidence(cand)}")
    lines += ["", "Đã có trên kênh (không đề xuất lại):"]
    lines += [f"- {c['label']}" for c in data["already"][:10]] or ["- không có"]
    lines += ["", "Lịch 21 ngày tới:"]
    lines += [f"- {e.get('event_date')}: {e['name']}" for e in data["calendar"][:8]] or ["- không có"]
    lines += ["", f"Chọn tối đa {SUGGEST} đề hợp kênh nhất trong danh sách trên, trả JSON như đã dặn."]
    return "\n".join(lines)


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


def call_model(cfg: dict, model: str, user: str, opener=None, system: str = SYSTEM) -> str:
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


def parse_suggestions(text: str, count: int) -> list[dict]:
    """Lấy object JSON đầu tiên trong chữ mô hình -> [{"so", "goc_ke", "tieu_de"}] hợp lệ (số nguyên trong 1..count, không
    trùng; bool và số thực không nguyên bị bỏ)."""
    data = _first_object(text)
    items = data.get("goi_y")
    if not isinstance(items, list):
        raise BriefError("JSON thiếu goi_y")
    out, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            continue
        raw = item.get("so")
        if isinstance(raw, bool) or (isinstance(raw, float) and not raw.is_integer()):
            continue
        try:
            number = int(raw)
        except (TypeError, ValueError, OverflowError):
            continue
        if not 1 <= number <= count or number in seen:
            continue
        seen.add(number)
        out.append({"so": number, "goc_ke": " ".join(str(item.get("goc_ke") or "").split()),
                    "tieu_de": " ".join(str(item.get("tieu_de") or "").split())})
        if len(out) == SUGGEST:
            break
    if not out:
        raise BriefError("mô hình không chọn được đề nào hợp lệ")
    return out


def rewrite_prompt(pick: dict) -> str:
    return "\n".join(["Viết lại chỉ bằng tiếng Việt (bỏ mọi chữ Hán, chữ Pháp, chữ Anh):",
                      json.dumps({"goc_ke": pick["goc_ke"], "tieu_de": pick["tieu_de"]}, ensure_ascii=False)])


def fix_language(cfg: dict, model: str, picks: list[dict], opener=None, log: Callable[[str], None] = print) -> int:
    """Đề nào có góc kể/tiêu đề lẫn tiếng nước ngoài (`vi_lang.foreign`): hỏi lại CÙNG mô hình MỘT lần "chỉ tiếng Việt";
    bản viết lại vẫn lẫn tiếng (hoặc gọi hỏng) thì xoá cả góc kể lẫn tiêu đề của đề đó (đề + bằng chứng vẫn giữ, do code
    chép). Bản viết lại vẫn phải qua `line_ok` ở `model_section`. Sửa `picks` tại chỗ, trả số đề bị xoá lời."""
    dropped = 0
    for pick in picks:
        if not (foreign(pick["goc_ke"]) or foreign(pick["tieu_de"])):
            continue
        fixed = None
        try:
            data = _first_object(call_model(cfg, model, rewrite_prompt(pick), opener, system=REWRITE_SYSTEM))
            goc, tieu = (" ".join(str(data.get(key) or "").split()) for key in ("goc_ke", "tieu_de"))
            if goc and tieu and not foreign(goc) and not foreign(tieu):
                fixed = {"goc_ke": goc, "tieu_de": tieu}
        except BriefError as exc:
            log(f"brief viết lại đề #{pick['so']}: {exc}")
        if fixed:
            pick.update(fixed)
        else:
            pick.update(goc_ke="", tieu_de="", lang_dropped=True)
            dropped += 1
    return dropped


def facts(data: dict, cand: dict) -> str:
    """Chữ DỮ LIỆU của MỘT đề (tên, điểm, định dạng, cờ, bằng chứng, đã có trên kênh) cộng lịch của kênh; không gồm đề
    khác, mục "đã có trên kênh" hay khung prompt (#1..#8, "21 ngày", "tối đa 3"). Chỉ số và link có ở đây mới được nằm
    trong dòng mô hình viết cho đề này: đề #3 không mượn được số view/link của đề #1."""
    parts = [str(cand["label"]), str(cand.get("score")), str(cand.get("format_hint")), _own_flag(cand), _evidence(cand),
             " ".join(str(f) for f in cand.get("flags") or [])]
    parts += [f"{e.get('event_date')} {e['name']}" for e in data["calendar"]]
    return "\n".join(parts)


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

def _cand_line(rank: int, cand: dict) -> list[str]:
    flags = f" ({', '.join(cand.get('flags') or [])})" if cand.get("flags") else ""
    return [f"{rank}. **Đề:** {cand['label']}{flags} (đề #{rank} trong báo cáo, điểm {cand.get('score')}, "
            f"tin cậy {cand.get('confidence')}, định dạng máy gợi ý: {cand.get('format_hint')})"]


def _common(cand: dict) -> list[str]:
    return [f"   - Bằng chứng: {_evidence(cand)}", f"   - Đã có trên kênh? {_own_flag(cand)}"]


def fallback_section(data: dict) -> list[str]:
    lines = [f"## {data['name']}", "_Bản dự phòng: top 3 theo điểm, không lời bình._"]
    if not data["candidates"]:
        return lines + ["- Chưa có đề nào đủ tín hiệu hôm nay."]
    for rank, cand in enumerate(data["candidates"][:SUGGEST], start=1):
        lines += _cand_line(rank, cand) + _common(cand)
    return lines


def model_section(data: dict, picks: list[dict], model: str) -> list[str]:
    lines = [f"## {data['name']}", f"_Góc kể và tiêu đề gợi ý do mô hình {model} viết; đề, điểm, bằng chứng chép từ báo cáo._"]
    dropped, lang = 0, sum(1 for pick in picks if pick.get("lang_dropped"))
    for pick in picks:
        rank = pick["so"]
        cand = data["candidates"][rank - 1]
        source = facts(data, cand)
        lines += _cand_line(rank, cand)
        for name, value in (("Góc kể", pick["goc_ke"]), ("Tiêu đề gợi ý", pick["tieu_de"])):
            if line_ok(value, source) and not foreign(value):
                lines.append(f"   - {name}: {value}")
            elif value:
                dropped += 1
        lines += _common(cand)
    if dropped:
        lines.append(f"_Máy bỏ {dropped} dòng của mô hình vì có số/link không có trong dữ liệu hoặc từ cấm._")
    if lang:
        lines.append(f"_Máy bỏ góc kể và tiêu đề của {lang} đề vì mô hình viết lẫn tiếng nước ngoài (đã hỏi lại một lần)._")
    return lines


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
    title = (f"đo trên {count} video, ngày {hot_data['date']}" if count else
             f"đêm {hot_data['date']} không đo video nào của kênh này; chỉ có bảng so 14 ngày")
    lines = ["", f"### Đối thủ hot làm gì ({title})",
             "_Số do máy đo và chép nguyên (heuristic, n nhỏ: đọc như tín hiệu, không phải kết luận)._", "", *table]
    if not (ready and count):
        return lines
    if count < LEARN_MIN_N:
        return lines + ["", f"Điều có thể học: chưa đủ mẫu (đo {count} video, cần ít nhất {LEARN_MIN_N})."]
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


_RISING_KEYS = {"phrase": str, "sources": list, "since": str, "new28": bool, "own": str}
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


def _rising_ok(item: object) -> bool:
    """Một cụm "đang lên" từ JSON: khoá bắt buộc đúng kiểu, sources là list[str], tracked_days None|int (không bool),
    trend None|str, new7 bool nếu có."""
    if not _typed(item, _RISING_KEYS) or not all(isinstance(s, str) for s in item["sources"]):
        return False
    tracked, trend = item.get("tracked_days"), item.get("trend")
    if tracked is not None and (isinstance(tracked, bool) or not isinstance(tracked, int)):
        return False
    if trend is not None and not isinstance(trend, str):
        return False
    return "new7" not in item or isinstance(item["new7"], bool)


def rising_section(report: dict, kenh: str) -> list[str]:
    """Mục "Từ khoá đang lên" (#856): code chép nguyên từ báo cáo ngày, không qua mô hình."""
    channels = report.get("channels")
    data = channels.get(kenh) if isinstance(channels, dict) else None
    if not isinstance(data, dict) or not isinstance(data.get("rising"), list):
        return []
    items = [item for item in data["rising"] if _rising_ok(item)]
    raw_hidden = data.get("rising_hidden")
    hidden = raw_hidden if isinstance(raw_hidden, int) and not isinstance(raw_hidden, bool) and raw_hidden > 0 else 0
    return [""] + daily.rising_lines({"items": items, "hidden": hidden})


def niche_section(report: dict) -> list[str]:
    """Mục "Kênh/ngách mới" (tuần) chỉ cho FS/BUD/VSD, chép nguyên từ báo cáo ngày (đề xuất, Lead duyệt)."""
    scan = report.get("niche_scan")
    if not isinstance(scan, dict) or "scan_date" not in scan:
        return []
    channels = scan.get("channels") if isinstance(scan.get("channels"), dict) else {}
    clean = {kenh: [e for e in channels[kenh] if _typed(e, _NICHE_KEYS)] for kenh in CHANNELS
             if isinstance(channels.get(kenh), list)}
    date_text = scan["scan_date"] if isinstance(scan["scan_date"], str) else None
    return [""] + daily.niche_lines({"scan_date": date_text, "channels": {k: v for k, v in clean.items() if v}})


def build(report: dict, day: date, cfg: dict, opener=None, log: Callable[[str], None] = print,
          hot: dict | None = None) -> str:
    """`hot` = kết quả `hot.load` (None: không thêm mục video hot, giữ hành vi cũ cho người gọi trực tiếp)."""
    sections: list[str] = []
    used: set[str] = set()
    problems: list[str] = []
    ready = bool(cfg["account"] and cfg["token"])
    if not ready:
        problems.append(f"thiếu {ENV_ACCOUNT}/{ENV_TOKEN}")
    for kenh in CHANNELS:
        data = channel_input(report, kenh)
        name = daily.CHANNEL_NAME.get(kenh, kenh.upper())
        if data is None:
            sections += ["", f"## {name}", "- Báo cáo hôm nay không có kênh này."]
            if hot is not None:
                sections += hot_section(kenh, name, hot, cfg, ready, opener, log, problems, used)
            continue
        lines = None
        if ready and data["candidates"]:
            user = prompt(data)
            for model in cfg["models"]:
                try:
                    picks = parse_suggestions(call_model(cfg, model, user, opener), len(data["candidates"]))
                except BriefError as exc:
                    problems.append(f"{kenh}: {exc}")
                    log(f"brief {kenh}: {exc}")
                    continue
                fix_language(cfg, model, picks, opener, log)
                lines = model_section(data, picks, model)
                used.add(model)
                break
        sections += [""] + (lines or fallback_section(data))
        sections += rising_section(report, kenh)
        if hot is not None:
            sections += hot_section(kenh, name, hot, cfg, ready, opener, log, problems, used)
    sections += niche_section(report)
    head = [BANNER, "", f"# Bản tin sáng {day:%d/%m/%Y} (FS, BUD, VSD)",
            f"Nguồn: `docs/intel/daily/{day:%Y}/{day:%m}/{day.isoformat()}.json`"
            + (f" + phân tích video hot đêm {hot['date']}" if hot and hot.get("ok") else "") + ". "
            + (f"Mô hình: {', '.join(sorted(used))}." if used else "Bản dự phòng tất định (không có lời của mô hình).")]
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
    text = build(report, day, settings_from_env(env), opener=opener, log=log, hot=hot)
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
