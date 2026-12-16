"""Lớp nhà cung cấp lời cho vòng tự động: agy (chính) -> Claude Code CLI (dự phòng).

- Viết: nhà cung cấp đầu tiên đang dùng được theo `VSD_LLM_PROVIDERS` (mặc định agy,claude). Bên đó báo hết hạn mức /
  chưa đăng nhập / quá giờ thì nghỉ riêng bên đó và thử bên kế trong CÙNG lượt, nên vòng không dừng khi agy hết lượt.
- Soát sự thật: ưu tiên bên KHÁC bên viết (độc lập hơn); chỉ khi bên kia không dùng được mới soát bằng chính bên viết
  (ghi `same_provider` vào log + sổ).
- Claude: `claude -p <prompt> --model sonnet --output-format json --json-schema <schema>` chạy trong thư mục tạm NGOÀI repo,
  stdin=/dev/null, có timeout; token dài hạn CLAUDE_CODE_OAUTH_TOKEN đọc từ file env (mặc định ~/.config/vsd/claude.env)
  và chỉ đưa vào môi trường của tiến trình con, không in.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import agy
from .agy import AgyError, AgyQuota, AgyUnavailable
from .config import Config, read_env_file

CLAUDE_QUOTA = re.compile(r"usage limit|rate limit|\b429\b|overloaded|quota|credit balance", re.I)
CLAUDE_AUTH = re.compile(r"invalid api key|please run /login|oauth token|authenticat|not logged in|401", re.I)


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
        raise kind(f"claude exit {p.returncode}: {text.strip()[-300:]}")
    data = res.get("structured_output")
    if not isinstance(data, dict):
        body = str(res.get("result") or "")
        try:
            data = json.loads(body[body.find("{"): body.rfind("}") + 1])
        except ValueError as exc:
            raise AgyError("claude trả lời không phải JSON theo schema") from exc
    return data, res.get("usage") or {}


# ---------------------------------------------------------------- bộ điều phối
class Providers:
    """Giữ trạng thái nghỉ của từng bên trong sổ kv (`cooldown:llm:<bên>`)."""

    def __init__(self, cfg: Config, store, run=None, ok=None, log=None):
        self.cfg, self.store = cfg, store
        self.run = run or {"agy": agy.run, "claude": claude_run}
        self.ok = ok or {"agy": agy.login_ok, "claude": claude_ok}
        self.log = log or (lambda *a, **k: None)
        self._checked: dict[str, bool] = {}

    def cooling(self, name: str) -> str | None:
        until = self.store.get(f"cooldown:llm:{name}")
        return until if until and datetime.fromisoformat(until) > _now() else None

    def _rest(self, name: str, minutes: int) -> None:
        self.store.put(f"cooldown:llm:{name}", (_now() + timedelta(minutes=minutes)).isoformat(timespec="seconds"))

    def usable(self, name: str) -> bool:
        if name not in self.run or self.cooling(name):
            return False
        if name not in self._checked:
            self._checked[name] = bool(self.ok[name](self.cfg))
            if not self._checked[name]:
                self.log("llm", None, "unavailable", f"{name}: chưa đăng nhập / thiếu binary hoặc token")
        return self._checked[name]

    def any_usable(self) -> bool:
        return any(self.usable(n) for n in self.cfg.providers)

    def others_usable(self, name: str) -> list[str]:
        return [n for n in self.cfg.providers if n != name and self.usable(n)]

    def call(self, prompt: str, schema: dict, prefer_not: str | None = None, files: list[Path] | None = None,
             only_other: bool = False) -> tuple[dict, str, bool]:
        """(data, bên đã chạy, same_as_prefer_not). Hết hạn mức/không đăng nhập/quá giờ: nghỉ bên đó, thử bên kế.
        only_other: không bao giờ chạy `prefer_not` (soát bắt buộc bởi bên khác bên viết)."""
        order = list(self.cfg.providers)
        if prefer_not in order:
            order = [n for n in order if n != prefer_not] + ([] if only_other else [prefer_not])
        errors = []
        for name in order:
            if not self.usable(name):
                continue
            with tempfile.TemporaryDirectory(prefix="vsd_al_") as tmp:      # ngoài repo
                for f in files or []:
                    shutil.copyfile(f, Path(tmp) / f.name)
                try:
                    data, _ = self.run[name](self.cfg, prompt, schema, Path(tmp))
                    return data, name, name == prefer_not
                except AgyQuota as exc:
                    mins = self.cfg.agy_quota_cooldown_min if name == "agy" else self.cfg.claude_quota_cooldown_min
                    self._rest(name, mins)
                    errors.append(f"{name}: hết hạn mức ({exc})")
                except AgyError as exc:
                    self._rest(name, self.cfg.agy_error_cooldown_min)
                    errors.append(f"{name}: {exc}")
                self._checked[name] = False
                self.log("llm", None, "switch", errors[-1][:300])
        raise AllProvidersDown("không nhà cung cấp lời nào dùng được: " + "; ".join(errors or ["đều đang nghỉ/không sẵn sàng"]))
