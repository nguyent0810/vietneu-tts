"""Báo sắp hết đề: mở GitHub issue nhãn `vsd-topics-low` (không mở trùng khi đã có issue mở cùng nhãn).

Token: fine-grained PAT CHỈ repo vietneu-tts, quyền Issues: Read and write (Metadata: Read). Đặt ở file env trên máy
(mặc định ~/.config/vsd/gh_issue.env, dòng VSD_GH_TOKEN=...), hoặc biến môi trường VSD_GH_TOKEN. Không in token.
REST qua header Authorization, không theo redirect (không lộ token sang máy khác).
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

from .config import Config, read_env_file

LABEL = "vsd-topics-low"
API = "https://api.github.com"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def token(cfg: Config) -> str:
    return os.environ.get("VSD_GH_TOKEN") or read_env_file(cfg.gh_env_file).get("VSD_GH_TOKEN", "")


def _call(tok: str, method: str, path: str, body: dict | None = None, opener=None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode("utf-8") if body is not None else None,
                                 headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "vietneu-vsd-autoloop",
                                          **({"Content-Type": "application/json"} if body is not None else {})})
    opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)
    with opener.open(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw) if raw else None


def open_low_issue(cfg: Config, todo: int, counts: dict, call=_call) -> dict:
    """{'action': 'exists'|'opened'|'no_token'|'error', ...}. `call` tiêm được cho test."""
    tok = token(cfg)
    if not tok:
        return {"action": "no_token"}
    repo = cfg.gh_repo
    try:
        found = call(tok, "GET", f"/repos/{repo}/issues?" + urllib.parse.urlencode(
            {"state": "open", "labels": LABEL, "per_page": 5}))
        found = [i for i in (found or []) if "pull_request" not in i]
        if found:
            return {"action": "exists", "number": found[0].get("number")}
        try:
            call(tok, "POST", f"/repos/{repo}/labels",
                 {"name": LABEL, "color": "d93f0b", "description": "VSD autoloop: còn ít đề todo, cần nạp đợt mới"})
        except urllib.error.HTTPError as exc:
            if exc.code != 422:          # 422 = nhãn đã có
                raise
        body = (f"Vòng tự động VSD (#858) còn **{todo}** đề `todo` (ngưỡng {cfg.low_topics}).\n\n"
                f"Trạng thái: todo {counts.get('todo', 0)} · doing {counts.get('doing', 0)} · done {counts.get('done', 0)}"
                f" · failed {counts.get('failed', 0)}.\n\n"
                "Việc cần làm: soạn đợt đề mới theo `pipelines/vsd/topics/schema.json` (ví dụ ở `pipelines/vsd/topics/examples/`),"
                " kiểm bằng `python -m pipelines.vsd autoloop-validate <file>`, mở PR thêm file vào `pipelines/vsd/topics/`."
                " Đóng issue này khi PR đã merge.\n\n_Issue do máy Oracle tự mở; sẽ không mở issue mới khi issue này còn mở._")
        made = call(tok, "POST", f"/repos/{repo}/issues",
                    {"title": f"[VSD] Sắp hết đề tự động: còn {todo} đề todo", "body": body, "labels": [LABEL]})
        return {"action": "opened", "number": (made or {}).get("number")}
    except urllib.error.HTTPError as exc:
        return {"action": "error", "reason": f"GitHub HTTP {exc.code}"}
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return {"action": "error", "reason": f"{type(exc).__name__}"}


BROWSER_LABEL = "vsd-browser-check"
BROWSER_TITLE = "VSD: trình duyệt check hỏng"


def browser_issue(cfg: Config, fails: int, detail: str, call=_call) -> dict:
    """Trình duyệt của check_layout hỏng `fails` lần liên tiếp: issue nhãn `vsd-browser-check` đang mở thì thêm bình
    luận, chưa có thì mở. {'action': 'commented'|'opened'|'no_token'|'error', ...}. Không ghi token/đường máy vào issue."""
    tok = token(cfg)
    if not tok:
        return {"action": "no_token"}
    repo = cfg.gh_repo
    body = (f"Vòng tự động VSD: trình duyệt của `check_layout` hỏng **{fails}** lần liên tiếp, vòng đang KHÔNG lấy đề mới"
            f" (đề không bị tính lần hoãn).\n\nLỗi cuối: `{' '.join(detail.split())[:400]}`\n\n"
            "Kiểm trên Oracle: `.venv/bin/python pipelines/vsd/browser.py probe` (chạy dưới "
            "`systemd-run --user -p NoNewPrivileges=yes` để giống service). Chromium Playwright: "
            "`.venv/bin/python -m playwright install chromium`. Vòng tự hồi khi check đo được; đóng issue sau khi hồi.")
    try:
        found = call(tok, "GET", f"/repos/{repo}/issues?" + urllib.parse.urlencode(
            {"state": "open", "labels": BROWSER_LABEL, "per_page": 5}))
        found = [i for i in (found or []) if "pull_request" not in i]
        if found:
            num = found[0].get("number")
            call(tok, "POST", f"/repos/{repo}/issues/{num}/comments", {"body": body})
            return {"action": "commented", "number": num}
        try:
            call(tok, "POST", f"/repos/{repo}/labels",
                 {"name": BROWSER_LABEL, "color": "b60205", "description": "VSD autoloop: trình duyệt của check_layout hỏng"})
        except urllib.error.HTTPError as exc:
            if exc.code != 422:
                raise
        made = call(tok, "POST", f"/repos/{repo}/issues", {"title": BROWSER_TITLE, "body": body, "labels": [BROWSER_LABEL]})
        return {"action": "opened", "number": (made or {}).get("number")}
    except urllib.error.HTTPError as exc:
        return {"action": "error", "reason": f"GitHub HTTP {exc.code}"}
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return {"action": "error", "reason": f"{type(exc).__name__}"}
