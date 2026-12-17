"""Cấu hình vòng tự động VSD. Mọi giá trị đọc từ môi trường lúc gọi (test đổi được), không đọc lúc import.

Khoá bí mật KHÔNG nằm trong repo: Cloudflare ở file env trên máy (mặc định ~/.config/vsd/cf_ai.env), token GitHub
chỉ quyền issue ở ~/.config/vsd/gh_issue.env, khoá Gemini API ở ~/.config/vsd/gemini.env. Hàm `read_env_file` trả dict, không bao giờ in/log giá trị.
"""
from __future__ import annotations

import os
import shlex
from dataclasses import dataclass, field
from pathlib import Path

PKG = Path(__file__).resolve().parent
VSD = PKG.parent
ROOT = VSD.parents[1]


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def read_env_file(path: Path) -> dict[str, str]:
    """KEY=VALUE (cho phép `export `, nháy đơn/kép, dòng # chú thích). File thiếu -> {}. Không in giá trị."""
    out: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8")
    except (FileNotFoundError, PermissionError, IsADirectoryError):
        return out
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        k, v = line.split("=", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
            v = v[1:-1]
        out[k.strip()] = v
    return out


@dataclass
class Config:
    base: Path                      # = VSD_PIPELINE_HOME của pipeline (queue/, logs/, uploaded.json)
    topics_dir: Path
    state_dir: Path
    specs_dir: Path                 # check_layout.sh đọc spec ở đây
    img_dir: Path
    agy_bin: str
    agy_model: str
    agy_args: list[str]
    agy_timeout: int
    agy_quota_cooldown_min: int
    agy_error_cooldown_min: int
    max_defers: int
    max_days_ahead: int
    slots_per_day: int
    low_topics: int
    notify_every_h: int
    gh_repo: str
    gh_env_file: Path
    cf_env_file: Path
    cf_model: str
    cf_daily_neurons: int
    cf_neurons_per_image: int
    review_require_other: bool      # soát sự thật BẮT BUỘC bởi bên khác bên viết (mặc định bật)
    image_review: str               # on (agy/claude theo thứ tự providers) | off
    providers: list[str]            # thứ tự nhà cung cấp lời: agy (chính) -> claude -> gemini_api -> cf_llm (chỉ soát)
    claude_bin: str
    claude_model: str
    claude_args: list[str]
    claude_timeout: int
    claude_env_file: Path
    claude_quota_cooldown_min: int
    gemini_env_file: Path           # GEMINI_API_KEY (AI Studio, free tier)
    gemini_model: str
    gemini_timeout: int
    claude_review_model: str        # model của bên soát claude_opus (khác bên viết claude)
    cf_llm_model: str               # Workers AI text model, dùng chung khoá + trần neuron/ngày với ảnh
    cf_llm_roles: set[str]          # mặc định {"review"}: KHÔNG viết (tiếng Việt kém hơn)
    cf_llm_vision: bool             # model nhìn được ảnh -> được soát ảnh
    cf_llm_neurons_per_call: int    # ước lượng trước khi gọi (chặn trần) và khi API không trả usage
    cf_llm_neurons_in_per_m: int    # neuron / 1 triệu token vào (llama-3.3-70b-fp8-fast)
    cf_llm_neurons_out_per_m: int
    api_quota_cooldown_min: int     # gemini_api / cf_llm hết hạn mức mà không báo giờ reset
    commons_search: bool            # tìm thêm trên Commons theo commons_query / what khi kho + file chỉ định không có
    hook_card: str                  # alternate | card | nocard
    check_layout_cmd: list[str]
    layout_timeout: int
    max_rewrites: int = 2            # lần viết lại tối đa sau bản đầu (VSD_MAX_REWRITES)
    extra: dict = field(default_factory=dict)

    @property
    def queue(self) -> Path:
        return self.base / "queue"

    @property
    def ledger(self) -> Path:
        return self.base / "uploaded.json"

    @property
    def log(self) -> Path:
        return self.base / "logs" / "vsd_autoloop.jsonl"

    @property
    def db(self) -> Path:
        return self.state_dir / "state.sqlite"

    @property
    def work(self) -> Path:
        return self.state_dir / "work"


def load() -> Config:
    base = Path(_env("VSD_PIPELINE_HOME", str(VSD)))
    state = Path(_env("VSD_AUTOLOOP_HOME", str(base / "autoloop")))
    slots = [s for s in _env("VSD_PUBLISH_SLOTS_UTC", "05:00,12:00").split(",") if s.strip()]
    home = Path.home()
    return Config(
        base=base,
        topics_dir=Path(_env("VSD_TOPICS_DIR", str(VSD / "topics"))),
        state_dir=state,
        # Cố định: check_layout.sh chỉ đọc spec ở đây (không cho đổi qua env để hai bên không lệch nhau).
        specs_dir=ROOT / "output/cl_staging/vsd/specs",
        img_dir=Path(_env("VSD_AUTOLOOP_IMG_DIR", str(ROOT / "output/cl_staging/vsd/autoloop/img"))),
        # Oracle: dịch vụ không có ~/.local/bin trong PATH -> đường dẫn tuyệt đối (AGY_BIN đặt trong file env của dịch vụ).
        agy_bin=_env("AGY_BIN", str(home / ".local" / "bin" / "agy")),
        agy_model=_env("VSD_AGY_MODEL", ""),
        agy_args=shlex.split(_env("VSD_AGY_ARGS", "--sandbox --mode plan")),
        agy_timeout=_int("VSD_AGY_TIMEOUT_S", 600),
        agy_quota_cooldown_min=_int("VSD_AGY_QUOTA_COOLDOWN_MIN", 120),
        agy_error_cooldown_min=_int("VSD_AGY_ERROR_COOLDOWN_MIN", 30),
        max_defers=_int("VSD_AUTOLOOP_MAX_DEFERS", 6),
        max_days_ahead=_int("VSD_AUTOLOOP_MAX_DAYS_AHEAD", 10),
        slots_per_day=max(1, len(slots)),
        low_topics=_int("VSD_AUTOLOOP_LOW_TOPICS", 14),
        notify_every_h=_int("VSD_AUTOLOOP_NOTIFY_EVERY_H", 6),
        gh_repo=_env("VSD_GH_REPO", "nguyent0810/vietneu-tts"),
        gh_env_file=Path(_env("VSD_GH_ENV_FILE", str(home / ".config" / "vsd" / "gh_issue.env"))),
        cf_env_file=Path(_env("VSD_CF_ENV_FILE", str(home / ".config" / "vsd" / "cf_ai.env"))),
        cf_model=_env("VSD_CF_MODEL", "@cf/black-forest-labs/flux-2-klein-4b"),
        cf_daily_neurons=_int("VSD_CF_DAILY_NEURONS", 8000),
        cf_neurons_per_image=_int("VSD_CF_NEURONS_PER_IMAGE", 200),
        review_require_other=_env("VSD_REVIEW_REQUIRE_OTHER", "1") == "1",
        image_review=_env("VSD_AUTOLOOP_IMAGE_REVIEW", "on"),
        providers=[p.strip() for p in _env("VSD_LLM_PROVIDERS", "agy,claude,claude_opus,gemini_api,cf_llm").split(",") if p.strip()],
        # Claude Code CLI chính thức (Oracle: /home/ubuntu/.local/bin/claude); token dài hạn ở file env riêng, quyền 600.
        claude_bin=_env("CLAUDE_BIN", str(home / ".local" / "bin" / "claude")),
        claude_model=_env("VSD_CLAUDE_MODEL", "sonnet"),
        claude_args=shlex.split(_env("VSD_CLAUDE_ARGS", "--no-session-persistence --tools Read --permission-mode dontAsk")),
        claude_timeout=_int("VSD_CLAUDE_TIMEOUT_S", 600),
        claude_env_file=Path(_env("VSD_CLAUDE_ENV_FILE", str(home / ".config" / "vsd" / "claude.env"))),
        claude_quota_cooldown_min=_int("VSD_CLAUDE_QUOTA_COOLDOWN_MIN", 120),
        gemini_env_file=Path(_env("VSD_GEMINI_ENV_FILE", str(home / ".config" / "vsd" / "gemini.env"))),
        gemini_model=_env("VSD_GEMINI_MODEL", "gemini-2.5-flash"),
        gemini_timeout=_int("VSD_GEMINI_TIMEOUT_S", 180),
        claude_review_model=_env("VSD_CLAUDE_REVIEW_MODEL", "opus"),
        cf_llm_model=_env("VSD_CF_LLM_MODEL", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"),
        cf_llm_roles={r.strip() for r in _env("VSD_CF_LLM_ROLE", "review").split(",") if r.strip()},
        cf_llm_vision=_env("VSD_CF_LLM_VISION", "0") == "1",
        cf_llm_neurons_per_call=_int("VSD_CF_LLM_NEURONS_PER_CALL", 600),
        cf_llm_neurons_in_per_m=_int("VSD_CF_LLM_NEURONS_IN_PER_M", 26668),
        cf_llm_neurons_out_per_m=_int("VSD_CF_LLM_NEURONS_OUT_PER_M", 204805),
        api_quota_cooldown_min=_int("VSD_API_QUOTA_COOLDOWN_MIN", 60),
        commons_search=_env("VSD_AUTOLOOP_COMMONS_SEARCH", "1") == "1",
        hook_card=_env("VSD_AUTOLOOP_HOOK_CARD", "alternate"),
        # Mặc định không qua shlex: đường dẫn repo có thể có dấu cách (Mac: ".../Local AI/...").
        check_layout_cmd=(shlex.split(_env("VSD_CHECK_LAYOUT_CMD")) if _env("VSD_CHECK_LAYOUT_CMD").strip()
                          else ["bash", str(VSD / "check_layout.sh")]),
        layout_timeout=_int("VSD_CHECK_LAYOUT_TIMEOUT_S", 1500),
        # Bản đầu + tối đa N lần viết lại (17/12: bên soát khắt khe bắt suy diễn; 1 lần viết lại đốt 13 đề/24 giờ).
        max_rewrites=min(max(0, _int("VSD_MAX_REWRITES", 2)), 4),       # trần 4: không đốt hạn mức vô hạn
    )
