"""Lớp nhà cung cấp lời cho vòng tự động: agy (chính) -> Claude Code CLI -> Gemini API -> Cloudflare Workers AI.

- Viết: bên đầu tiên đang dùng được VÀ được phép viết theo `VSD_LLM_PROVIDERS` (mặc định agy,claude,gemini_api,cf_llm;
  cf_llm chỉ soát, `VSD_CF_LLM_ROLE=review`). Bên đó báo hết hạn mức / chưa đăng nhập / quá giờ thì nghỉ riêng bên đó và
  thử bên kế trong CÙNG lượt. Khi soát bắt buộc bởi bên khác (VSD_REVIEW_REQUIRE_OTHER=1) thì không cho một bên viết nếu
  sau đó không còn bên KHÁC soát được (không đốt hạn mức vô ích).
- Hết hạn mức: nghỉ tới đúng giờ reset bên đó báo (agy "Resets in 153h45m", Claude "resets at …", HTTP retry-after,
  Gemini retryDelay) + 5 phút; không đọc được giờ reset thì nghỉ mặc định theo cấu hình.
- Soát sự thật: bên KHÁC bên viết, thứ tự claude/agy (bên còn lại) -> gemini_api -> cf_llm. Chỉ khi tắt bắt buộc mới
  soát bằng chính bên viết (ghi `same_provider`).
- Soát ảnh: chỉ bên nhìn được ảnh (agy, claude, gemini_api; cf_llm khi VSD_CF_LLM_VISION=1).
- Claude: `claude -p <prompt> --model sonnet --output-format json --json-schema <schema>` chạy trong thư mục tạm NGOÀI repo,
  stdin=/dev/null, có timeout; token dài hạn CLAUDE_CODE_OAUTH_TOKEN đọc từ file env (mặc định ~/.config/vsd/claude.env)
  và chỉ đưa vào môi trường của tiến trình con, không in.
- Gemini API (AI Studio, free tier): HTTPS generativelanguage.googleapis.com, khoá GEMINI_API_KEY ở ~/.config/vsd/gemini.env
  gửi bằng header (không nằm trong URL), lỗi chỉ ghi mã HTTP. Ảnh gửi inline base64, thu nhỏ ≤ 1024px.
- cf_llm: Workers AI text model, khoá Cloudflare sẵn có (~/.config/vsd/cf_ai.env), neuron tính vào cùng trần ngày với ảnh.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import agy, media
from .agy import AgyError, AgyQuota, AgyUnavailable
from .config import Config, read_env_file

CLAUDE_QUOTA = re.compile(r"usage limit|rate limit|\b429\b|overloaded|quota|credit balance|hit your limit|limit reached",
                          re.I)
CLAUDE_AUTH = re.compile(r"invalid api key|please run /login|oauth token|authenticat|not logged in|401", re.I)

QUOTA_MARGIN = timedelta(minutes=5)          # nghỉ tới giờ reset + 5 phút
WRITERS = {"agy", "claude", "gemini_api"}    # cf_llm chỉ viết khi VSD_CF_LLM_ROLE có "write"
VISION = {"agy", "claude", "gemini_api", "claude_opus"}  # cf_llm chỉ soát ảnh khi VSD_CF_LLM_VISION=1
# claude_opus: CHỈ SOÁT (lời + ảnh), model khác bên viết claude (sonnet), phiên mới, cùng token Claude. Đo Oracle 17/12 trên
# bài mẫu cài lỗi: opus bài sạch pass / bài lỗi bắt đúng; cf_llm (llama/mistral/llama4) báo lỗi cả bài sạch -> không đủ tin.
REVIEW_RANK = {"agy": 0, "claude": 0, "claude_opus": 1, "gemini_api": 1, "cf_llm": 2}
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")
JSON_ONLY = "Trả lời DUY NHẤT một đối tượng JSON đúng schema, không thêm chữ nào khác.\n\n"


class AllProvidersDown(AgyError):
    """Không bên nào dùng được (đều đang nghỉ hoặc lỗi): lượt hoãn."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------- Claude
def claude_token(cfg: Config) -> str:
    return os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") or read_env_file(cfg.claude_env_file).get("CLAUDE_CODE_OAUTH_TOKEN", "")


def claude_ok(cfg: Config) -> bool:
    return Path(cfg.claude_bin).is_file() and bool(claude_token(cfg))


def claude_run(cfg: Config, prompt: str, schema: dict, cwd: Path | None = None, runner=subprocess.run) -> tuple[dict, dict]:
    """Như agy.run. cwd bỏ qua: luôn chạy trong thư mục tạm ngoài repo (ảnh cần soát được chép vào đó trước)."""
    tok = claude_token(cfg)
    if not tok:
        raise AgyUnavailable(f"thiếu CLAUDE_CODE_OAUTH_TOKEN ({cfg.claude_env_file})")
    env = {**os.environ, "CLAUDE_CODE_OAUTH_TOKEN": tok}
    env.pop("ANTHROPIC_API_KEY", None)
    cmd = [cfg.claude_bin, "-p", prompt, "--model", cfg.claude_model, "--output-format", "json",
           "--json-schema", json.dumps(schema, ensure_ascii=False), *cfg.claude_args]
    try:
        p = runner(cmd, cwd=str(cwd) if cwd else None, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                   timeout=cfg.claude_timeout)
    except FileNotFoundError as exc:
        raise AgyUnavailable(f"không thấy claude tại {cfg.claude_bin} (đặt CLAUDE_BIN)") from exc
    except subprocess.TimeoutExpired as exc:
        raise AgyUnavailable(f"claude quá {cfg.claude_timeout}s") from exc
    except OSError as exc:
        raise AgyUnavailable(f"claude không chạy được: {type(exc).__name__}") from exc
    out, err = p.stdout or "", p.stderr or ""
    try:
        res = json.loads(out[out.find("{"):]) if "{" in out else None
    except ValueError:
        res = None
    if p.returncode != 0 or not isinstance(res, dict) or res.get("is_error"):
        text = f"{(res or {}).get('result', '') if isinstance(res, dict) else ''}\n{err[-2000:]}\n{out[-500:]}"
        kind = AgyQuota if CLAUDE_QUOTA.search(text) else AgyUnavailable if CLAUDE_AUTH.search(text) else AgyError
        exc = kind(f"claude exit {p.returncode}: {text.strip()[-300:]}")
        if isinstance(exc, AgyQuota):
            exc.retry_at = agy.parse_reset(text)
        raise exc
    data = res.get("structured_output")
    if not isinstance(data, dict):
        body = str(res.get("result") or "")
        try:
            data = json.loads(body[body.find("{"): body.rfind("}") + 1])
        except ValueError as exc:
            raise AgyError("claude trả lời không phải JSON theo schema") from exc
    return data, res.get("usage") or {}


# ---------------------------------------------------------------- HTTP chung (Gemini, Cloudflare)
def _post(url: str, headers: dict, body: bytes, timeout: int) -> tuple[int, bytes, dict]:
    """(mã HTTP, thân, header). Không theo chuyển hướng (không chép khoá sang máy khác), không qua proxy."""
    req = urllib.request.Request(url, data=body, method="POST", headers={**headers, "User-Agent": "vietneu-vsd-autoloop"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), media._NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, resp.read(), dict(resp.headers or {})
    except urllib.error.HTTPError as exc:
        try:
            data = exc.read()
        except Exception:  # noqa: BLE001
            data = b""
        return exc.code, data, dict(exc.headers or {})
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise AgyUnavailable(f"lỗi mạng: {type(exc).__name__}") from None


def _images_in(cwd: Path | None) -> list[Path]:
    if not cwd or not Path(cwd).is_dir():
        return []
    return sorted(p for p in Path(cwd).iterdir() if p.suffix.lower() in IMAGE_EXT)


def _jpeg_b64(path: Path, max_side: int = 1024) -> str:
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _json_of(text) -> dict:
    if isinstance(text, dict):
        return text
    body = str(text or "")
    try:
        data = json.loads(body[body.find("{"): body.rfind("}") + 1])
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise AgyError("trả lời không phải JSON theo schema")
    return data


def _next_midnight(tzname: str) -> datetime:
    from zoneinfo import ZoneInfo
    local = datetime.now(ZoneInfo(tzname))
    return (local.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).astimezone(timezone.utc)


# ---------------------------------------------------------------- Gemini API
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
_MODEL_OK = re.compile(r"[A-Za-z0-9.\-]+")


def gemini_key(cfg: Config) -> str:
    return read_env_file(cfg.gemini_env_file).get("GEMINI_API_KEY", "")


def gemini_ok(cfg: Config) -> bool:
    return bool(gemini_key(cfg)) and bool(_MODEL_OK.fullmatch(cfg.gemini_model))


def gemini_schema(schema: dict) -> dict:
    """JSON Schema của vòng -> Schema (OpenAPI con) của responseSchema: type viết hoa, chỉ giữ khoá Gemini hiểu."""
    out: dict = {}
    for k, v in schema.items():
        if k == "type":
            out[k] = str(v).upper()
        elif k == "properties":
            out[k] = {name: gemini_schema(sub) for name, sub in v.items()}
        elif k == "items":
            out[k] = gemini_schema(v)
        elif k in ("required", "enum", "minItems", "maxItems", "description", "nullable"):
            out[k] = v
    return out


def gemini_run(cfg: Config, prompt: str, schema: dict, cwd: Path | None = None, post=None) -> tuple[dict, dict]:
    """Như agy.run. Ảnh trong cwd (soát ảnh) gửi inline kèm tên file. Ném AgyQuota (429; retry_at theo retryDelay,
    hết lượt ngày -> 00:00 giờ Thái Bình Dương) / AgyUnavailable (401/403, mạng) / AgyError (khác). Lỗi chỉ ghi mã HTTP."""
    key = gemini_key(cfg)
    if not key:
        raise AgyUnavailable(f"thiếu GEMINI_API_KEY ({cfg.gemini_env_file})")
    if not _MODEL_OK.fullmatch(cfg.gemini_model):
        raise AgyUnavailable("VSD_GEMINI_MODEL sai dạng")
    parts: list[dict] = [{"text": JSON_ONLY + prompt}]
    for img in _images_in(cwd):
        parts += [{"text": f"File: {img.name}"},
                  {"inline_data": {"mime_type": "image/jpeg", "data": _jpeg_b64(img)}}]
    body = json.dumps({"contents": [{"role": "user", "parts": parts}],
                       "generationConfig": {"responseMimeType": "application/json",
                                            "responseSchema": gemini_schema(schema), "temperature": 0.4}},
                      ensure_ascii=False).encode("utf-8")
    code, raw, headers = (post or _post)(GEMINI_URL.format(model=cfg.gemini_model),
                                         {"x-goog-api-key": key, "Content-Type": "application/json"}, body,
                                         cfg.gemini_timeout)
    if code == 429:
        text = raw.decode("utf-8", "replace")
        at = agy.parse_reset(text) or agy.parse_reset(f"retry-after: {(headers or {}).get('Retry-After', '')}")
        if "PerDay" in text and (at is None or at - _now() < timedelta(hours=1)):
            at = _next_midnight("America/Los_Angeles")          # hết lượt ngày của free tier
        raise AgyQuota("gemini HTTP 429", retry_at=at)
    if code in (401, 403):
        raise AgyUnavailable(f"gemini HTTP {code} (khoá sai/hết quyền)")
    if code != 200:
        raise AgyError(f"gemini HTTP {code}")
    try:
        res = json.loads(raw.decode("utf-8"))
        cand = (res.get("candidates") or [{}])[0]
        text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts") or [])
    except (ValueError, AttributeError, TypeError):
        raise AgyError("gemini trả phong bì hỏng") from None
    if not text:
        raise AgyError(f"gemini không trả nội dung ({cand.get('finishReason') or 'không rõ'})")
    try:
        return _json_of(text), res.get("usageMetadata") or {}
    except AgyError:
        raise AgyError("gemini trả lời không phải JSON theo schema") from None


# ---------------------------------------------------------------- Cloudflare Workers AI (mặc định chỉ soát)
CF_LLM_URL = "https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/{model}"
_CF_DAILY = re.compile(r"neuron|daily|allocation", re.I)


def _cf_keys(cfg: Config) -> tuple[str, str]:
    env = read_env_file(cfg.cf_env_file)
    return env.get("CF_ACCOUNT_ID", ""), env.get("CF_AI_TOKEN", "")


def cf_llm_ok(cfg: Config) -> bool:
    acct, tok = _cf_keys(cfg)
    return (bool(tok) and bool(re.fullmatch(r"[0-9a-f]{32}", acct)) and cfg.cf_llm_model.startswith("@cf/")
            and media.cf_has_budget(cfg, cfg.cf_llm_neurons_per_call))


def cf_llm_run(cfg: Config, prompt: str, schema: dict, cwd: Path | None = None, post=None) -> tuple[dict, dict]:
    """Như agy.run. Neuron (theo usage, không có thì ước lượng) ghi vào cf_usage.json cùng trần ngày với ảnh."""
    if not media.cf_has_budget(cfg, cfg.cf_llm_neurons_per_call):
        raise AgyQuota("cf_llm: chạm trần neuron hôm nay", retry_at=_next_midnight("UTC"))
    acct, tok = _cf_keys(cfg)
    if not (tok and re.fullmatch(r"[0-9a-f]{32}", acct)) or not cfg.cf_llm_model.startswith("@cf/"):
        raise AgyUnavailable(f"thiếu/sai CF_ACCOUNT_ID, CF_AI_TOKEN ({cfg.cf_env_file}) hoặc VSD_CF_LLM_MODEL")
    imgs = _images_in(cwd) if cfg.cf_llm_vision else []
    content: object = JSON_ONLY + prompt
    if imgs:
        content = [{"type": "text", "text": JSON_ONLY + prompt}]
        for img in imgs:
            content += [{"type": "text", "text": f"File: {img.name}"},
                        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + _jpeg_b64(img)}}]
    body = json.dumps({"messages": [{"role": "user", "content": content}], "max_tokens": 2048, "temperature": 0.2,
                       "response_format": {"type": "json_schema", "json_schema": schema}},
                      ensure_ascii=False).encode("utf-8")
    code, raw, headers = (post or _post)(CF_LLM_URL.format(acct=acct, model=cfg.cf_llm_model),
                                         {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}, body,
                                         cfg.gemini_timeout)
    text = raw.decode("utf-8", "replace")
    if code in (429, 402) or (code != 200 and _CF_DAILY.search(text)):
        daily = code == 402 or bool(_CF_DAILY.search(text))
        media._cf_record(cfg, 0, False, "quota" if daily else "", kind="llm")
        at = (_next_midnight("UTC") if daily else
              agy.parse_reset(f"retry-after: {(headers or {}).get('Retry-After', '')}"))
        raise AgyQuota(f"cf_llm HTTP {code}", retry_at=at)
    if code != 200:
        media._cf_record(cfg, 0, False, kind="llm")
        if code in (401, 403):
            raise AgyUnavailable(f"cf_llm HTTP {code} (khoá sai/hết quyền)")
        raise AgyError(f"cf_llm HTTP {code}")
    try:
        result = json.loads(text).get("result") or {}
    except (ValueError, AttributeError):
        result = {}
    usage = (result.get("usage") or {}) if isinstance(result, dict) else {}
    try:
        neurons = round(int(usage.get("prompt_tokens", 0)) * cfg.cf_llm_neurons_in_per_m / 1e6
                        + int(usage.get("completion_tokens", 0)) * cfg.cf_llm_neurons_out_per_m / 1e6)
    except (TypeError, ValueError, AttributeError):
        neurons = 0
    media._cf_record(cfg, neurons or cfg.cf_llm_neurons_per_call, True, kind="llm")
    resp = result.get("response") if isinstance(result, dict) else None
    try:
        return _json_of(resp), usage
    except AgyError:
        raise AgyError("cf_llm trả lời không phải JSON theo schema") from None


def claude_opus_run(cfg: Config, prompt: str, schema: dict, cwd: Path | None = None, runner=subprocess.run):
    """Bên soát độc lập với bên viết claude (sonnet): model khác, phiên mới."""
    import dataclasses  # noqa: PLC0415
    return claude_run(dataclasses.replace(cfg, claude_model=cfg.claude_review_model), prompt, schema, cwd, runner)


RUN = {"agy": agy.run, "claude": claude_run, "gemini_api": gemini_run, "cf_llm": cf_llm_run, "claude_opus": claude_opus_run}
OK = {"agy": agy.login_ok, "claude": claude_ok, "gemini_api": gemini_ok, "cf_llm": cf_llm_ok, "claude_opus": claude_ok}


# ---------------------------------------------------------------- bộ điều phối
class Providers:
    """Giữ trạng thái nghỉ của từng bên trong sổ kv (`cooldown:llm:<bên>`). Vai: write | review | image."""

    def __init__(self, cfg: Config, store, run=None, ok=None, log=None):
        self.cfg, self.store = cfg, store
        self.run = run or dict(RUN)
        self.ok = ok or dict(OK)
        self.log = log or (lambda *a, **k: None)
        self._checked: dict[str, bool] = {}

    def can(self, name: str, role: str) -> bool:
        if name == "cf_llm":
            if role == "image":
                return "review" in self.cfg.cf_llm_roles and self.cfg.cf_llm_vision
            return role in self.cfg.cf_llm_roles
        if role == "write":
            return name in WRITERS
        if role == "image":
            return name in VISION
        return True

    def cooling(self, name: str) -> str | None:
        until = self.store.get(f"cooldown:llm:{name}")
        return until if until and datetime.fromisoformat(until) > _now() else None

    def _rest(self, name: str, minutes: int) -> str:
        return self._rest_until(name, _now() + timedelta(minutes=minutes))

    def _rest_until(self, name: str, until: datetime) -> str:
        val = until.astimezone(timezone.utc).isoformat(timespec="seconds")
        self.store.put(f"cooldown:llm:{name}", val)
        return val

    def _quota_minutes(self, name: str) -> int:
        return {"agy": self.cfg.agy_quota_cooldown_min, "claude": self.cfg.claude_quota_cooldown_min}.get(
            name, self.cfg.api_quota_cooldown_min)

    def usable(self, name: str, role: str | None = None) -> bool:
        if name not in self.run or name not in self.ok or self.cooling(name) or (role and not self.can(name, role)):
            return False
        if name not in self._checked:
            self._checked[name] = bool(self.ok[name](self.cfg))
            if not self._checked[name]:
                self.log("llm", None, "unavailable", f"{name}: chưa đăng nhập / thiếu binary, khoá hoặc token")
        return self._checked[name]

    def _order(self, role: str) -> list[str]:
        names = list(dict.fromkeys(self.cfg.providers))
        if role == "review":
            names.sort(key=lambda n: REVIEW_RANK.get(n, 9))           # sort ổn định: cùng hạng giữ thứ tự cấu hình
        return names

    def any_usable(self, role: str | None = "write") -> bool:
        return any(self.usable(n, role) for n in self.cfg.providers)

    def others_usable(self, name: str, role: str = "review") -> list[str]:
        return [n for n in self._order(role) if n != name and self.usable(n, role)]

    def ready(self) -> tuple[bool, str | None]:
        """Trước khi lấy đề: (đủ bên làm?, bên viết sẽ dùng). Soát bắt buộc bởi bên khác -> cần một bên viết được và một
        bên KHÁC soát được; không bắt buộc thì chỉ cần một bên viết được."""
        writers = [n for n in self._order("write") if self.usable(n, "write")]
        if not writers:
            return False, None
        if not self.cfg.review_require_other:
            return True, writers[0]
        for w in writers:
            if self.others_usable(w):
                return True, w
        return False, writers[0]

    def call(self, prompt: str, schema: dict, prefer_not: str | None = None, files: list[Path] | None = None,
             only_other: bool = False, role: str = "write") -> tuple[dict, str, bool]:
        """(data, bên đã chạy, same_as_prefer_not). Hết hạn mức/không đăng nhập/quá giờ: nghỉ bên đó, thử bên kế.
        only_other: không bao giờ chạy `prefer_not` (soát bắt buộc bởi bên khác bên viết).
        role=write + soát bắt buộc: bỏ qua bên viết nào mà sau đó không còn bên KHÁC soát được."""
        order = self._order(role)
        if prefer_not in order:
            order = [n for n in order if n != prefer_not] + ([] if only_other else [prefer_not])
        errors = []
        for name in order:
            if not self.usable(name, role):
                continue
            if role == "write" and self.cfg.review_require_other and not self.others_usable(name):
                errors.append(f"{name}: không còn bên khác soát bài nó viết, không viết")
                continue
            with tempfile.TemporaryDirectory(prefix="vsd_al_") as tmp:      # ngoài repo
                for f in files or []:
                    shutil.copyfile(f, Path(tmp) / f.name)
                try:
                    data, _ = self.run[name](self.cfg, prompt, schema, Path(tmp))
                    return data, name, name == prefer_not
                except AgyQuota as exc:
                    at = getattr(exc, "retry_at", None) or agy.parse_reset(str(exc))
                    until = (self._rest_until(name, at + QUOTA_MARGIN) if at else
                             self._rest(name, self._quota_minutes(name)))
                    errors.append(f"{name}: hết hạn mức, nghỉ tới {until} ({exc})")
                except AgyError as exc:
                    self._rest(name, self.cfg.agy_error_cooldown_min)
                    errors.append(f"{name}: {exc}")
                self._checked[name] = False
                self.log("llm", None, "switch", errors[-1][:300])
        raise AllProvidersDown("không nhà cung cấp lời nào dùng được: " + "; ".join(errors or ["đều đang nghỉ/không sẵn sàng"]))
