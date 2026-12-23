"""Gọi agy CLI (Antigravity) ở chế độ headless: viết lời, soát sự thật, soát ảnh AI.

`agy -p <prompt> --output-format json --json-schema <schema>` trả một phong bì JSON (status, response,
structured_output, error). Chạy trong thư mục làm việc riêng của đề (không phải repo), `--sandbox --mode plan`
mặc định (agy từng tự sửa file khi review), stdin = /dev/null (không treo chờ nhập).

Lỗi được phân loại để vòng biết nên HOÃN (thử lại lượt sau) hay coi là lỗi nội dung:
    AgyQuota        hết hạn mức -> hoãn; nghỉ tới đúng giờ reset bên đó báo ("Resets in 153h45m", `retry_at`) + 5 phút,
                    không đọc được giờ reset thì VSD_AGY_QUOTA_COOLDOWN_MIN
    AgyUnavailable  không thấy binary, chưa đăng nhập, quá giờ -> hoãn + chờ VSD_AGY_ERROR_COOLDOWN_MIN
    AgyError        trả lời hỏng (không phải JSON đúng schema...) -> hoãn ngắn, đếm lần hoãn của đề
"""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import rules
from .config import ROOT, Config

QUOTA_SIG = re.compile(r"RESOURCE_EXHAUSTED|Individual quota reached|quota (?:exceeded|reached)|\b429\b|Too Many Requests",
                       re.I)
AUTH_SIG = re.compile(r"authentication required|not signed in|sign in again|login required", re.I)


class AgyError(RuntimeError):
    pass


class AgyQuota(AgyError):
    """retry_at: thời điểm bên đó báo hạn mức hồi lại (None = không rõ, dùng nghỉ mặc định)."""

    def __init__(self, *args, retry_at: datetime | None = None):
        super().__init__(*args)
        self.retry_at = retry_at


class AgyUnavailable(AgyError):
    pass


_UNIT = {"d": 86400, "h": 3600, "m": 60, "s": 1}
_RESETS_IN = re.compile(r"resets?\s+in\s+((?:\d+\s*[dhms](?![a-z])\s*,?\s*)+)", re.I)
_DUR_PART = re.compile(r"(\d+)\s*([dhms])", re.I)
_EPOCH = re.compile(r"limit reached\s*\|\s*(\d{10})\b", re.I)                     # Claude CLI cũ: "...reached|1734567890"
_RESETS_ISO = re.compile(r"resets?\s+(?:at\s+)?(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)",
                         re.I)
_RESETS_CLOCK = re.compile(r"resets?\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:\(([A-Za-z_]+(?:/[A-Za-z_+-]+)*)\))?",
                           re.I)
_RETRY_AFTER = re.compile(r"retry[- ]after\D{0,5}(\d+)", re.I)
_RETRY_DELAY = re.compile(r"retryDelay\W{0,5}(\d+(?:\.\d+)?)s", re.I)
MAX_RESET = timedelta(days=14)                                       # chặn giờ reset đọc nhầm thành vô hạn


def parse_reset(text: str, now: datetime | None = None) -> datetime | None:
    """Giờ hạn mức hồi lại đọc từ thông báo lỗi (UTC, chưa cộng biên). Hiểu: agy "Resets in 153h45m[12s]"; Claude
    "resets at <ISO>" / "resets 3pm (Asia/Ho_Chi_Minh)" / "...limit reached|<epoch>"; HTTP "retry-after: N" và Gemini
    "retryDelay": "Ns". Không đọc được -> None."""
    now = now or datetime.now(timezone.utc)
    text = text or ""
    at = None
    if m := _RESETS_IN.search(text):
        at = now + timedelta(seconds=sum(int(n) * _UNIT[u.lower()] for n, u in _DUR_PART.findall(m.group(1))))
    elif m := _EPOCH.search(text):
        at = datetime.fromtimestamp(int(m.group(1)), timezone.utc)
    elif m := _RESETS_ISO.search(text):
        try:
            at = datetime.fromisoformat(m.group(1).replace("Z", "+00:00").replace(" ", "T"))
            at = at if at.tzinfo else at.replace(tzinfo=timezone.utc)
        except ValueError:
            at = None
    elif (m := _RESETS_CLOCK.search(text)) and (m.group(2) or m.group(3)):
        hour, minute, ampm, tzname = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower(), m.group(4)
        if ampm:
            hour = hour % 12 + (12 if ampm == "pm" else 0)
        tz = None
        if tzname:
            try:
                from zoneinfo import ZoneInfo
                tz = ZoneInfo(tzname)
            except Exception:  # noqa: BLE001  tên múi giờ lạ -> giờ máy
                tz = None
        tz = tz or datetime.now().astimezone().tzinfo
        if hour < 24 and minute < 60:
            local = now.astimezone(tz)
            at = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if at <= local:
                at += timedelta(days=1)
    elif m := _RETRY_DELAY.search(text) or _RETRY_AFTER.search(text):
        at = now + timedelta(seconds=float(m.group(1)))
    if at is None or at <= now:
        return None
    return min(at.astimezone(timezone.utc), now + MAX_RESET)


def _classify(text: str) -> type[AgyError]:
    if QUOTA_SIG.search(text or ""):
        return AgyQuota
    if AUTH_SIG.search(text or ""):
        return AgyUnavailable
    return AgyError


def login_ok(cfg: Config, runner=subprocess.run) -> bool:
    """`agy login --status` exit 0 = đã đăng nhập. Kiểm trước mỗi lượt (rẻ, không gọi mô hình)."""
    try:
        p = runner([cfg.agy_bin, "login", "--status"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                   timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return p.returncode == 0


NO_TOOLS = ("KHÔNG chạy lệnh terminal, không ghi hay sửa file. Chỉ mở file khi lời giao bảo xem ảnh trong thư mục hiện "
            "tại; mọi dữ kiện khác đã nằm trong lời này. Trả lời thẳng bằng JSON đúng schema.\n\n")


def run(cfg: Config, prompt: str, schema: dict, cwd: Path, runner=subprocess.run) -> tuple[dict, dict]:
    """(structured_output, usage). Ném AgyQuota / AgyUnavailable / AgyError.

    Chế độ headless tự từ chối công cụ cần quyền: nếu agy định chạy lệnh thì trả `response` rỗng kèm
    `denied_actions` (đo trên Oracle 16/12). Vì vậy lời giao luôn mở bằng NO_TOOLS. Câu này vẫn cho đọc file ảnh
    (soát ảnh cần `read_file`; cấm cả đọc file thì mọi ảnh bị loại, đo 16/12)."""
    cwd.mkdir(parents=True, exist_ok=True)
    prompt = NO_TOOLS + prompt
    cmd = [cfg.agy_bin, "-p", prompt, "--output-format", "json", "--json-schema", json.dumps(schema, ensure_ascii=False),
           "--print-timeout", f"{cfg.agy_timeout}s", *cfg.agy_args]
    if cfg.agy_model:
        cmd += ["--model", cfg.agy_model]
    try:
        p = runner(cmd, cwd=str(cwd), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                   timeout=cfg.agy_timeout + 60)
    except FileNotFoundError as exc:
        raise AgyUnavailable(f"không thấy agy tại {cfg.agy_bin} (đặt AGY_BIN)") from exc
    except subprocess.TimeoutExpired as exc:
        raise AgyUnavailable(f"agy quá {cfg.agy_timeout + 60}s") from exc
    except OSError as exc:
        raise AgyUnavailable(f"agy không chạy được: {type(exc).__name__}") from exc
    out, err = p.stdout or "", p.stderr or ""
    env = None
    try:
        env = json.loads(out[out.find("{"):]) if "{" in out else None
    except ValueError:
        env = None
    if p.returncode != 0 or not isinstance(env, dict) or env.get("status") not in (None, "SUCCESS"):
        msg = (env or {}).get("error") if isinstance(env, dict) else None
        text = f"{msg or ''}\n{err[-2000:]}\n{out[-500:] if env is None else ''}"
        kind = _classify(text)
        exc = kind(f"agy exit {p.returncode}: {(msg or err or out).strip()[-300:]}")
        if isinstance(exc, AgyQuota):
            exc.retry_at = parse_reset(text)
        raise exc
    data = env.get("structured_output")
    if not isinstance(data, dict):
        resp = env.get("response") or ""
        try:
            data = json.loads(resp[resp.find("{"): resp.rfind("}") + 1])
        except ValueError as exc:
            denied = env.get("denied_actions")
            why = f" (agy định dùng công cụ bị chặn: {[d.get('display_name') for d in denied if isinstance(d, dict)]})" if denied else ""
            raise AgyError("agy trả lời không phải JSON theo schema" + why) from exc
    return data, env.get("usage") or {}


# ---------------------------------------------------------------- prompt
def _after_rule(path: Path) -> str:
    """Khối sau đường kẻ `---` đầu tiên (quy ước của gói cảm hứng #852/#854)."""
    text = path.read_text(encoding="utf-8")
    parts = re.split(r"^---\s*$", text, maxsplit=1, flags=re.M)
    return (parts[1] if len(parts) == 2 else text).strip()


def inspiration() -> dict[str, str]:
    return {
        "short": _after_rule(ROOT / "docs/prompts/short/doc_truoc_khi_viet.md"),
        "pack": _after_rule(ROOT / "docs/prompts/dong_goi/cam_hung.md"),
        "profile": (ROOT / "docs/script/profiles/vsd.md").read_text(encoding="utf-8").strip(),
    }


CHANNEL_RULES = """LUẬT KÊNH VĂN SỬ ĐỊA (bắt buộc, vi phạm là bài bị loại):
1. CHỈ dùng dữ kiện trong mục DỮ KIỆN ĐỀ bên dưới. Không thêm tên người, tên đất, năm, con số, nguyên nhân, lời nói hay chi tiết nào không có ở đó, kể cả điều bạn "biết chắc". Diễn đạt lại thì được; suy diễn thì không.
2. Chỉ kể chuyện trước năm 1858. Không nhắc gì về thời Pháp thuộc trở về sau, không so sánh với thời nay ngoài góc người xem ("con đường bạn đi hôm nay…") mà dữ kiện cho phép.
3. Không chạm tranh chấp lãnh thổ hiện nay (biển đảo, biên giới đang tranh chấp), không nhắc Hoàng Sa, Trường Sa.
4. Không hạ thấp, giễu cợt hay khái quát xấu về bất kỳ vùng miền, dân tộc nào.
5. Dữ kiện loại so_lieu (số quân, số thuyền, số thành…): câu nói số ấy phải có "sử chép" hoặc "<tên sách> chép".
6. Dữ kiện loại tuong_truyen: câu kể nó phải có chữ "tương truyền". Không kể giai thoại như sử liệu.
7. Không dựng nhân vật giả định, không bịa lời thoại hay nội tâm của người trong sử. Người xem là "bạn".
8. Câu đầu chỉ vào đúng thứ đang ở khung 0 (mô tả HÌNH KHUNG 0 bên dưới)."""

def line_visuals() -> str:
    """Kiểu cảnh + trần chữ trên hình cho lời giao viết. MỌI con số đọc từ rules.py (cùng chỗ lint đọc) để người viết
    biết trước đúng vạch máy chặn (17/12: đề trượt vì "visual.source dài 57 ký tự (> 40)", "nhãn mốc năm quá 18 ký tự",
    "cần ít nhất 3 câu dùng visual image" mà lời giao không nói hoặc nói lệch số)."""
    L = rules.VISUAL_LIMITS
    lo, hi = rules.YEAR_ITEMS
    return (
        'CẢNH CHO TỪNG CÂU (trường "visual" của mỗi câu, trừ câu cuối là cảnh kết tự động). Trần ký tự là trần CỨNG: '
        "vượt một ký tự là bài bị loại.\n"
        f'- {{"kind":"image","key":"<key trong HÌNH CÓ SẴN>","note":"chú thích ≤ {L["note"]} ký tự, IN HOA, '
        'là TÊN của đúng thứ trong hình ấy (đọc mô tả của key), và tên ấy phải có trong DỮ KIỆN; không dán tên thứ câu đang '
        'nói lên hình của thứ khác, không thêm tính từ hay chi tiết; hình là bản đồ/sơ đồ hoặc không có tên hợp thì để trống"}  '
        "-> ảnh/bản đồ có máy quay lướt\n"
        f'- {{"kind":"stamp","big":"1–2 từ IN HOA ≤ {L["big"]} ký tự","text":"≤ {L["text"]} ký tự IN HOA"}}  '
        "-> dấu triện nhấn một chữ lật\n"
        f'- {{"kind":"year","items":[{{"yr":"1288","label":"≤ {L["label"]} ký tự"}}]}}  ({lo}–{hi} mốc, năm có trong '
        "dữ kiện) -> trục thời gian\n"
        f'- {{"kind":"quote","text":"trích ≤ {L["quote"]} ký tự, CHÉP NGUYÊN VĂN một đoạn của dữ kiện",'
        f'"source":"TÊN SÁCH IN HOA ≤ {L["source"]} ký tự (đúng tên một nguồn của đề, tên dài thì lấy phần đầu)"}}\n'
        f'- {{"kind":"number","value":65,"suffix":"≤ {L["suffix"]} ký tự","label":"≤ {L["label"]} ký tự"}}  '
        f"(tối đa {rules.MAX_NUMBER} lần/bài, số có trong dữ kiện)\n"
        f'- {{"kind":"split","a_lab":"≤ {L["a_lab"]}","a_val":"≤ {L["a_val"]}","b_lab":"≤ {L["b_lab"]}",'
        f'"b_val":"≤ {L["b_val"]}"}}  -> hai vế đặt cạnh nhau\n'
        f'- {{"kind":"source","source":"TÊN SÁCH IN HOA ≤ {L["source"]} ký tự (đúng tên một nguồn của đề, tên dài thì '
        f'lấy phần đầu)","snippet":"≤ {L["snippet"]} ký tự, CHÉP NGUYÊN VĂN một đoạn liền của dữ kiện, có thể bọc [[cụm nhấn]]"}}  -> thẻ nguồn\n'
        f'Bắt buộc: ít nhất {rules.MIN_IMAGE_LINES} câu dùng "image" (đếm cả bài, không tính câu 1 và câu cuối); không hai '
        'câu liền nhau cùng một kind (kể cả hai "image" liền nhau: hai ảnh lướt liền là trùng chuyển động máy quay, '
        "xen một thẻ chữ ở giữa); không dùng một key hai lần liền.")


WRITE_SCHEMA = {
    "type": "object",
    "required": ["lines", "title", "description_first_line", "hook_words", "foot", "close_text"],
    "properties": {
        "lines": {"type": "array", "minItems": 8, "maxItems": 16, "items": {
            "type": "object", "required": ["text", "facts", "visual"],
            "properties": {
                "text": {"type": "string"},
                "facts": {"type": "array", "items": {"type": "string"}},
                "visual": {"type": "object", "required": ["kind"], "properties": {
                    "kind": {"type": "string", "enum": ["image", "stamp", "year", "quote", "number", "split", "source",
                                                        "close"]},
                    "key": {"type": "string"}, "note": {"type": "string"}, "big": {"type": "string"},
                    "text": {"type": "string"}, "items": {"type": "array", "items": {
                        "type": "object", "properties": {"yr": {"type": "string"}, "label": {"type": "string"}}}},
                    "source": {"type": "string"}, "value": {"type": "integer"}, "suffix": {"type": "string"},
                    "label": {"type": "string"}, "snippet": {"type": "string"}, "a_lab": {"type": "string"},
                    "a_val": {"type": "string"}, "b_lab": {"type": "string"}, "b_val": {"type": "string"}}}}}},
        "title": {"type": "string"},
        "description_first_line": {"type": "string"},
        "hook_words": {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "string"}},
        "foot": {"type": "string"},
        "close_text": {"type": "string"},
    },
}

REVIEW_SCHEMA = {
    "type": "object", "required": ["verdict", "issues"],
    "properties": {
        "verdict": {"type": "string", "enum": ["pass", "fail"]},
        "issues": {"type": "array", "items": {"type": "object", "required": ["where", "quote", "problem"], "properties": {
            "where": {"type": "string"}, "quote": {"type": "string"}, "problem": {"type": "string"}}}},
    },
}

IMAGE_SCHEMA = {
    "type": "object", "required": ["images"],
    "properties": {"images": {"type": "array", "items": {"type": "object", "required": ["file", "ok", "problem"],
                   "properties": {"file": {"type": "string"}, "ok": {"type": "boolean"}, "problem": {"type": "string"}}}}},
}


def _facts_block(topic: dict) -> str:
    facts = "\n".join(f"- [{f['id']}] ({f.get('kind', 'su_lieu')}; nguồn {f['source']}) {f['text']}" for f in topic["facts"])
    srcs = "\n".join(f"- [{s['id']}] {s['name']} — {s['where']}" for s in topic["sources"])
    return (f"ĐỀ: {topic['id']} (mảng {topic['lane']}, năm {topic['era_year']})\n\n"
            f"DỮ KIỆN ĐỀ (chỉ được dùng những điều này):\n{facts}\n\nNGUỒN:\n{srcs}\n\n"
            f"HÌNH KHUNG 0 (câu đầu phải chỉ vào hình này): {topic['visuals']['hook']['what']}")


def _topic_block(topic: dict) -> str:
    items = "\n".join(f"- key={v['key']}: {v['what']}" for v in topic["visuals"]["items"])
    return (_facts_block(topic) + f"\n\nTiêu đề gợi ý: {topic['title_hint']}\nGóc kể: {topic['angle']}\n"
            "(gợi ý và góc kể chỉ để định hướng, KHÔNG phải dữ kiện)\n\n"
            f"HÌNH CÓ SẴN (key dùng cho visual image):\n{items}\n\n"
            f"TỪ KHOÁ NGƯỜI XEM HAY GÕ: {', '.join(topic['seo_keywords'])}")


def _visual_text(v, whats: dict) -> str:
    """Chữ hiện trên hình của một cảnh, kèm mô tả ảnh dưới chú thích (whats: key -> what) để bên soát đối chiếu chú thích với ảnh."""
    if not isinstance(v, dict):
        return ""
    keep = {k: x for k, x in v.items() if k not in ("kind", "key") and x not in ("", None, [])}
    pic = whats.get(v.get("key")) if v.get("kind") == "image" and keep.get("note") else None
    return ((f" | ẢNH ĐANG CHIẾU: {pic}" if pic else "")
            + (f" | chữ trên hình ({v.get('kind')}): {json.dumps(keep, ensure_ascii=False)}" if keep else ""))


def write_prompt(topic: dict, insp: dict, previous: dict | None = None, issues: list[str] | None = None,
                 hint: str | None = None) -> str:
    """hint: gợi ý cách kể của bài (rotation.write_hint) -- gợi ý, không phải luật. Trần/số tối thiểu đọc từ rules.py."""
    tl, (h1, h2) = rules.TARGET_LINES, rules.HOOK_WORDS_MAX
    head = ("Bạn viết lời đọc cho một Short dọc 45–80 giây của kênh Văn Sử Địa (lịch sử, địa lý, văn học Việt Nam), "
            "đọc bằng giọng máy TTS tiếng Việt. Người xem lướt điện thoại; mỗi câu phải đẩy chuyện thêm một bước.")
    parts = [head, insp["short"], "HỒ SƠ KÊNH:\n" + insp["profile"], CHANNEL_RULES, _topic_block(topic),
             "ĐÓNG GÓI (tiêu đề, mô tả):\n" + insp["pack"],
             ("YÊU CẦU ĐẦU RA (trần cứng, máy đếm và loại bài):\n"
              f"- lines: {tl[0]}–{tl[1]} câu trọn (máy chặn ngoài {rules.LINES_MIN}–{rules.LINES_MAX}), mỗi câu ≤ "
              f"{rules.TARGET_WORDS} từ (máy chặn > {rules.WORDS_MAX}), câu đầu ≤ {rules.TARGET_FIRST_WORDS} từ (máy chặn > "
              f"{rules.FIRST_WORDS_MAX}); in đậm 1–2 cụm khoá mỗi câu bằng **…**; không dùng dấu phẩy cuối câu, không URL, "
              "không ngoặc nhọn.\n"
              "- facts của mỗi câu: danh sách id dữ kiện mà câu ấy dựa vào. MỌI câu trừ câu cuối, kể cả câu 1 (câu mở chỉ vào "
              "khung 0), phải có ít nhất 1 id; câu không dẫn được dữ kiện nào là câu thừa, bỏ đi.\n"
              "- MỌI chữ hiện trên hình (thẻ mở, thẻ cảnh, dòng chân, câu kết) cũng chỉ được dùng dữ kiện đề; con số sử chép "
              "chỉ hiện trên hình ở đúng câu đang đọc có “sử chép”; không đặt số liệu sử ở tiêu đề và dòng chân.\n"
              f"- title ≤ {rules.TITLE_MAX} ký tự, chứa NGUYÊN VĂN một cụm trong TỪ KHOÁ NGƯỜI XEM HAY GÕ, chỉ hứa điều lời "
              "đọc trả.\n"
              "- description_first_line: 1–2 câu, NGUYÊN VĂN một cụm từ khoá nằm trong 150 ký tự đầu, chỉ dùng dữ kiện đề.\n"
              f"- hook_words: 2 cụm IN HOA cho thẻ mở (cụm 1 ≤ {h1} ký tự, cụm 2 ≤ {h2} ký tự), khớp câu đầu.\n"
              f"- foot: dòng chân ≤ {rules.FOOT_MAX} ký tự (tên nhân vật/địa danh · nơi chốn).\n"
              f"- close_text: câu kết ngắn ≤ {rules.CLOSE_MAX} ký tự hiện trên màn hình, in đậm đúng 1 cụm bằng **…**.\n"),
             line_visuals()]
    if hint:
        parts.insert(5, hint)
    if previous is not None:
        parts.append("BẢN TRƯỚC BỊ LOẠI VÌ:\n" + "\n".join(f"- {x}" for x in (issues or [])) +
                     "\nSửa tối thiểu đúng các chỗ lỗi, giữ phần còn lại. Bản trước:\n" + json.dumps(previous, ensure_ascii=False))
    return "\n\n".join(parts)


def review_prompt(topic: dict, draft: dict) -> str:
    """Người soát chỉ nhận dữ kiện + nguồn + năm + mô tả khung 0 (không nhận title_hint/angle làm nguồn sự thật),
    và TOÀN BỘ chữ người xem thấy: lời, tiêu đề, mô tả, thẻ mở, chữ trên từng cảnh, dòng chân, câu kết."""
    n = len(draft["lines"])
    whats = {v["key"]: v["what"] for v in topic["visuals"]["items"]}
    lines = "\n".join(f"{i + 1}. {ln['text']}{_visual_text(ln.get('visual'), whats) if 0 < i < n - 1 else ''}"
                      for i, ln in enumerate(draft["lines"]))
    return "\n\n".join([
        "Bạn là người soát sự thật ĐỘC LẬP và khắt khe cho kênh Văn Sử Địa. Bạn không viết bài này và không bênh nó. "
        "Video sẽ lên YouTube mà không có người duyệt; một câu sai sử là lỗi nặng.",
        CHANNEL_RULES, _facts_block(topic),
        f"BẢN CẦN SOÁT:\nTiêu đề: {draft['title']}\nMô tả: {draft['description_first_line']}\n"
        f"Chữ thẻ mở: {' / '.join(draft.get('hook_words', []))}\nDòng chân: {draft.get('foot', '')}\n"
        f"Câu kết trên hình: {draft.get('close_text', '')}\nLời đọc (kèm chữ trên hình của từng cảnh):\n{lines}",
        "CÁCH SOÁT: đối chiếu TỪNG câu, TỪNG chữ trên hình (thẻ mở, thẻ cảnh: trích dẫn, tên sách, mốc năm, con số, hai vế "
        "so sánh, chú thích ảnh), dòng chân, câu kết, tiêu đề, mô tả với DỮ KIỆN ĐỀ. Một chỗ đạt khi mọi tên, năm, số, địa danh, "
        "quan hệ nhân quả và lời trích đều có trong dữ kiện (diễn đạt lại được, suy diễn thêm thì không). Lời trích (quote) phải "
        "là nguyên văn có trong dữ kiện; tên sách trên thẻ nguồn phải có trong NGUỒN. Kiểm thêm: luật 2–8 ở trên; câu đầu có "
        "khớp HÌNH KHUNG 0 không; tiêu đề/mô tả có hứa điều lời đọc không trả không.\n"
        "ẢNH ĐANG CHIẾU là mô tả ảnh của cảnh: không hiện lên màn hình, không cần có trong dữ kiện. Chú thích (note) phải là tên "
        "của đúng thứ trong ảnh ấy; tên của thứ khác là lỗi dù tên có trong dữ kiện.\n"
        "Trả verdict=pass chỉ khi không có lỗi nào. issues chỉ ghi vi phạm (where = 'câu N' | 'chữ hình câu N' | 'tiêu đề' | "
        "'mô tả' | 'thẻ mở' | 'dòng chân' | 'câu kết'; quote = đoạn chữ lỗi nguyên văn; problem = vi phạm gì, đối chiếu dữ kiện "
        "nào), không ghi góp ý văn phong."])


def image_prompt(files: list[str], mode: str = "ai", what: dict | None = None) -> str:
    """mode ai: ảnh vẽ (không được có chữ). mode found: ảnh tìm tự động trên Commons (tư liệu cổ được có chữ gốc)."""
    head = ("Bạn soát ảnh minh hoạ cho video lịch sử Việt Nam trước 1858. Mở và nhìn từng file trong thư mục hiện tại: "
            + ", ".join(files) + ". ")
    want = "; ".join(f"{k}: {v}" for k, v in (what or {}).items())
    if mode == "found":
        return head + ("Đây là ảnh tìm tự động trên Wikimedia Commons. Ảnh ĐẠT khi: đúng thứ cần minh hoạ (" + want + "); là "
                       "tư liệu cổ, bản đồ, tranh, di tích hoặc cảnh vật phù hợp Việt Nam/Đông Á; KHÔNG có biểu tượng tôn giáo "
                       "ngoài truyền thống Việt (thánh giá, tượng thần Ấn Độ giáo...) trừ khi đúng thứ cần minh hoạ; không ảnh "
                       "chụp hiện đại có người/xe/biển hiệu; không có chữ hiện đại chèn thêm hay hình mờ (chữ gốc của tư liệu cổ "
                       "được); không dải đen. Mỗi file một mục: ok true/false, problem ghi lỗi (rỗng nếu đạt). Không sửa, không "
                       "tạo file.")
    right = (f"Ảnh phải đúng thứ cần vẽ ({want}); thứ ấy là di tích, công trình hay hiện vật có thật, có tên riêng mà hình vẽ "
             "sai dáng thì KHÔNG đạt. ") if want else ""
    return head + right + ("Ảnh ĐẠT khi: không có chữ, chữ cái, ký hiệu giống chữ, logo hay hình mờ; không có đồ hiện "
                   "đại (điện, nhà kính, xe, quần áo hiện đại, khung tranh); người trong ảnh (nếu có) là người Việt/Đông Á thời "
                   "cổ; không có biểu tượng tôn giáo khác (thánh giá, thần Ấn Độ giáo...); không ghép nhiều khung; không biến "
                   "dạng tay mặt rõ. Mỗi file một mục: ok true/false, problem ghi lỗi thấy được (rỗng nếu đạt). Không sửa, "
                   "không tạo file.")
