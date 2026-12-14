"""intel/report/pr.py (T4): PR cuốn chiếu `intel/daily`. Không mạng: "origin" là repo git trần cục bộ, GitHub là máy chủ
giả trên 127.0.0.1."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel.report import pr  # noqa: E402

TOKEN = "github" + "_pat_11TESTTOKENabcdefghijklmnopqrstuvwxyz0123456789"   # ghép để secret_scan không bắt dòng này
REPO = "owner/proj"
GIT_ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
           "GIT_AUTHOR_NAME": "Lead", "GIT_AUTHOR_EMAIL": "lead@example.invalid",
           "GIT_COMMITTER_NAME": "Lead", "GIT_COMMITTER_EMAIL": "lead@example.invalid",
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(*args, cwd=None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV, capture_output=True, text=True, check=True).stdout


class FakeGitHub:
    """Đủ cho pr.py: liệt kê/tạo/sửa PR, commit của PR (đọc từ repo trần). Ghi mọi request."""

    def __init__(self, origin: Path):
        self.origin, self.pulls, self.requests, self.now = origin, [], [], "2026-12-01T23:00:00Z"
        self.fail_with: tuple[int, bytes] | None = None
        self.commit_pages: list[str] = []
        self.commit_multiplier = 1                   # nhân bản danh sách commit để thử phân trang
        self.mergeable, self.mergeable_seq = True, []   # bước --merge: GitHub báo merge được không (None = đang tính)
        self.files_override: list | None = None
        self.merge_fail: tuple[int, dict] | None = None
        self.head_seq: list[str] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _handle(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length)) if length else None
                headers = {k.lower(): v for k, v in self.headers.items()}
                outer.requests.append((self.command, self.path, headers, body))
                if outer.fail_with:
                    status, payload = outer.fail_with
                else:
                    status, payload = outer.route(self.command, self.path, body)
                data = json.dumps(payload).encode() if not isinstance(payload, bytes) else payload
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self._server.server_address[1]}"
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()

    def close(self):
        self._server.shutdown()
        self._server.server_close()

    def route(self, method, path, body):
        prefix = f"/repos/{REPO}"
        assert path.startswith(prefix), path
        path = path[len(prefix):]
        if method == "GET" and path.startswith("/pulls?"):
            return 200, [p for p in self.pulls if p["state"] == "open"]
        if method == "POST" and path == "/pulls":
            assert body["head"] == pr.BRANCH and body["base"] == "main"
            item = {"number": len(self.pulls) + 1, "state": "open", "title": body["title"], "body": body["body"],
                    "head": {"ref": body["head"]}, "created_at": self.now}
            self.pulls.append(item)
            return 201, item
        # --- đường của bước tự merge (--merge) ---
        match = re.match(r"^/issues/(\d+)/(labels|comments)$", path)
        if match and method == "POST":
            item = self.pulls[int(match.group(1)) - 1]
            if match.group(2) == "labels":
                item.setdefault("labels", []).extend({"name": name} for name in body["labels"])
                return 200, item["labels"]
            item.setdefault("comments", []).append(body["body"])
            return 201, {"id": len(item["comments"])}
        match = re.match(r"^/pulls/(\d+)(/files\?.*|/merge)?$", path)
        if match and (method == "GET" and match.group(2) != "/merge" or method == "PUT" and match.group(2) == "/merge"):
            item = self.pulls[int(match.group(1)) - 1]
            head = git("rev-parse", pr.BRANCH, cwd=self.origin).strip()
            if match.group(2) is None:
                mergeable = self.mergeable_seq.pop(0) if self.mergeable_seq else self.mergeable
                shown = self.head_seq.pop(0) if self.head_seq else head      # GitHub chậm cập nhật đỉnh sau push
                return 200, {**item, "head": {"ref": pr.BRANCH, "sha": shown}, "mergeable": mergeable,
                             "mergeable_state": "clean" if mergeable else ("unknown" if mergeable is None else "dirty"),
                             "labels": item.get("labels", []), "merged": item.get("merged", False)}
            if match.group(2).startswith("/files"):
                page = int(re.search(r"[?&]page=(\d+)", path).group(1))
                if self.files_override is not None:
                    rows = self.files_override
                else:
                    raw = git("diff", "--raw", "-z", "--no-renames", "--no-abbrev", f"main...{pr.BRANCH}", cwd=self.origin)
                    parts = [p for p in raw.split("\0") if p]
                    status = {"A": "added", "M": "modified", "D": "removed"}
                    rows = [{"filename": name, "status": status[meta.split()[4][0]], "sha": meta.split()[3]}
                            for meta, name in zip(parts[::2], parts[1::2])]
                return 200, rows[(page - 1) * 100:page * 100]
            if self.merge_fail:
                return self.merge_fail
            assert body["sha"] == head and body["merge_method"] == "merge"
            work = self.origin.parent / f"merge_{item['number']}_{len(self.requests)}"
            git("clone", "-q", str(self.origin), str(work))
            git("merge", "-q", "--no-ff", "-m", body["commit_title"], f"origin/{pr.BRANCH}", cwd=work)
            git("push", "-q", "origin", "HEAD:main", cwd=work)
            item.update({"state": "closed", "merged": True})
            return 200, {"merged": True, "sha": git("rev-parse", "HEAD", cwd=work).strip()}
        match = re.match(r"^/pulls/(\d+)(/commits)?", path)
        if match:
            item = self.pulls[int(match.group(1)) - 1]
            if match.group(2):
                self.commit_pages.append(path)
                page = int(re.search(r"[?&]page=(\d+)", path).group(1))
                log = git("log", "--format=%H%x00%ae%x00%ce%x00%s", f"main..{pr.BRANCH}", cwd=self.origin)
                rows = [{"sha": sha, "commit": {"author": {"email": ae}, "committer": {"email": ce}, "message": subject}}
                        for sha, ae, ce, subject in (line.split("\0") for line in log.splitlines())]
                rows = rows * self.commit_multiplier
                return 200, rows[(page - 1) * 100:page * 100]
            if method == "PATCH":
                item.update(body)
                return 200, item
        return 404, {"message": "not found"}

    def writes(self):
        return [(m, p) for m, p, _, _ in self.requests if m != "GET"]


@pytest.fixture
def env(tmp_path):
    origin = tmp_path / "origin.git"
    git("init", "-q", "--bare", "-b", "main", str(origin))
    git("config", "uploadpack.allowFilter", "true", cwd=origin)
    seed = tmp_path / "seed"
    git("clone", "-q", str(origin), str(seed))
    (seed / "README.md").write_text("repo\n")
    (seed / "docs").mkdir()
    (seed / "docs" / "khac.md").write_text("khác\n")
    git("add", "-A", cwd=seed)
    git("commit", "-q", "-m", "init", cwd=seed)
    git("push", "-q", "origin", "HEAD:main", cwd=seed)
    home = tmp_path / "home"
    gh = FakeGitHub(origin)
    yield {"origin": origin, "home": home, "gh": gh, "tmp": tmp_path}
    gh.close()


def write_day(home: Path, day: str, text: str = "", kenh=("fs", "bud")):
    daily = home / "outbox" / "public" / "daily" / day[:4] / day[5:7]
    daily.mkdir(parents=True, exist_ok=True)
    (daily / f"{day}.md").write_text(f"# Intel {day}\n{text}\n", encoding="utf-8")
    (daily / f"{day}.json").write_text(json.dumps({"date": day, "schema_version": 1}) + "\n", encoding="utf-8")
    latest = home / "outbox" / "public" / "latest"
    latest.mkdir(parents=True, exist_ok=True)
    for name in kenh:
        (latest / f"{name}.md").write_text(f"<!-- intel {day} -->\n{name}\n", encoding="utf-8")
    private = home / "outbox" / "private"
    private.mkdir(parents=True, exist_ok=True)
    (private / f"{day}.json").write_text('{"secret_ctr": "RIENGTU-%s"}\n' % day, encoding="utf-8")


def run(env, today: str, logs: list | None = None) -> int:
    logs = [] if logs is None else logs
    # file:// để git dùng giao thức thật (lọc blob:none + nông có hiệu lực như với GitHub), không phải chép cục bộ.
    settings = pr.Settings(home=env["home"], token=TOKEN, repo=REPO, api=env["gh"].base, remote=env["origin"].as_uri(),
                           today=date.fromisoformat(today), log=logs.append)
    return pr.run(settings)


def branch_log(origin: Path) -> list[str]:
    try:
        return git("log", "--format=%s", f"main..{pr.BRANCH}", cwd=origin).splitlines()
    except subprocess.CalledProcessError:
        return []


def branch_sha(origin: Path) -> str:
    return git("ls-remote", str(origin), f"refs/heads/{pr.BRANCH}").split("\t")[0]


def simulate_merge(env):
    work = env["tmp"] / "merge_work"
    git("clone", "-q", str(env["origin"]), str(work))
    git("merge", "-q", "--no-ff", "-m", "Merge intel", f"origin/{pr.BRANCH}", cwd=work)
    git("push", "-q", "origin", "HEAD:main", cwd=work)
    for item in env["gh"].pulls:
        item["state"] = "closed"


def test_day1_opens_pr_then_day2_adds_commit(env):
    write_day(env["home"], "2026-12-01")
    assert run(env, "2026-12-02") == 0
    gh = env["gh"]
    assert gh.writes() == [("POST", f"/repos/{REPO}/pulls")]
    assert gh.pulls[0]["title"] == "intel: báo cáo ngày 2026-12-01"
    assert "Lead merge bằng tay; lượt này máy không merge" in gh.pulls[0]["body"]
    assert branch_log(env["origin"]) == ["intel: báo cáo 2026-12-01"]
    files = git("ls-tree", "-r", "--name-only", pr.BRANCH, cwd=env["origin"]).split()
    assert {"docs/intel/daily/2026/12/2026-12-01.md", "docs/intel/daily/2026/12/2026-12-01.json",
            "docs/intel/latest/fs.md", "docs/intel/latest/bud.md", "README.md", "docs/khac.md"} == set(files)
    author = git("log", "-1", "--format=%an <%ae>", pr.BRANCH, cwd=env["origin"]).strip()
    assert author == "intel-bot <intel-bot@users.noreply.github.com>"

    write_day(env["home"], "2026-12-02")
    assert run(env, "2026-12-03") == 0
    assert len(gh.pulls) == 1
    assert gh.writes()[-1] == ("PATCH", f"/repos/{REPO}/pulls/1")
    assert gh.pulls[0]["title"] == "intel: báo cáo ngày 2026-12-01…2026-12-02"
    assert branch_log(env["origin"]) == ["intel: báo cáo 2026-12-02", "intel: báo cáo 2026-12-01"]

    before = len(gh.writes())                     # chạy lại không có gì mới: không push lại, không sửa PR
    sha = branch_sha(env["origin"])
    assert run(env, "2026-12-03") == 0
    assert branch_sha(env["origin"]) == sha and len(gh.writes()) == before


def test_after_merge_new_pr_has_only_new_day(env):
    write_day(env["home"], "2026-12-01")
    assert run(env, "2026-12-02") == 0
    simulate_merge(env)
    logs = []
    assert run(env, "2026-12-02", logs) == 0      # đã merge, không ngày mới: im lặng, không mở PR
    assert len(env["gh"].pulls) == 1 and logs == []
    write_day(env["home"], "2026-12-02")
    assert run(env, "2026-12-03") == 0
    assert len(env["gh"].pulls) == 2 and env["gh"].pulls[1]["state"] == "open"
    assert env["gh"].pulls[1]["title"] == "intel: báo cáo ngày 2026-12-02"
    assert branch_log(env["origin"]) == ["intel: báo cáo 2026-12-02"]


def test_pauses_when_open_pr_older_than_7_days(env):
    write_day(env["home"], "2026-12-01")
    env["gh"].now = "2026-12-01T23:30:00Z"
    assert run(env, "2026-12-02") == 0
    sha = branch_sha(env["origin"])
    write_day(env["home"], "2026-12-09")
    assert run(env, "2026-12-10") == 0
    assert branch_sha(env["origin"]) == sha                       # không thêm commit
    assert env["gh"].writes()[-1] == ("PATCH", f"/repos/{REPO}/pulls/1")
    body = env["gh"].pulls[0]["body"]
    assert "Tạm dừng, chờ Lead" in body and "2026-12-01" in body
    assert set(env["gh"].requests[-1][3]) == {"body"}               # chỉ sửa thân, không đổi trạng thái


def test_path_outside_docs_intel_aborts_without_push(env, monkeypatch):
    write_day(env["home"], "2026-12-01")
    monkeypatch.setattr(pr, "target_path", lambda path: "README.md" if path.endswith("fs.md") else path)
    logs = []
    assert run(env, "2026-12-02", logs) == pr.EXIT_GUARD
    assert branch_sha(env["origin"]) == ""
    assert env["gh"].writes() == []
    assert any("ngoài docs/intel/" in line for line in logs)


def test_human_commit_on_branch_is_not_overwritten(env):
    write_day(env["home"], "2026-12-01")
    assert run(env, "2026-12-02") == 0
    work = env["tmp"] / "lead"
    git("clone", "-q", "-b", pr.BRANCH, str(env["origin"]), str(work))
    (work / "docs" / "intel" / "decisions.jsonl").write_text('{"quyet":"lay"}\n')
    git("add", "-A", cwd=work)
    git("commit", "-q", "-m", "Lead: quyết định", cwd=work)
    git("push", "-q", "origin", f"HEAD:{pr.BRANCH}", cwd=work)
    sha = branch_sha(env["origin"])
    write_day(env["home"], "2026-12-02")
    assert run(env, "2026-12-03") == pr.EXIT_GUARD
    assert branch_sha(env["origin"]) == sha


def test_private_and_symlinked_files_never_copied(env):
    write_day(env["home"], "2026-12-01")
    daily = env["home"] / "outbox" / "public" / "daily" / "2026" / "12"
    (daily / "2026-12-05.json").symlink_to(env["home"] / "outbox" / "private" / "2026-12-01.json")
    (env["home"] / "outbox" / "public" / "latest" / "lo.md").symlink_to(env["home"] / "outbox" / "private" / "2026-12-01.json")
    (env["home"] / "outbox" / "public" / "latest" / "Xau-ten.md").write_text("tên kênh sai dạng\n")
    assert run(env, "2026-12-02") == 0
    files = git("ls-tree", "-r", "--name-only", pr.BRANCH, cwd=env["origin"]).split()
    assert not any("private" in f or "2026-12-05" in f or "lo.md" in f or "Xau" in f for f in files)
    dump = git("log", "-p", pr.BRANCH, cwd=env["origin"])
    assert "RIENGTU" not in dump
    assert "có bản riêng tư: có" in env["gh"].pulls[0]["body"]


def test_secret_in_report_aborts(env):
    write_day(env["home"], "2026-12-01", text=f"lỡ dán {TOKEN}")
    assert run(env, "2026-12-02") == pr.EXIT_GUARD
    assert branch_sha(env["origin"]) == "" and env["gh"].writes() == []


def test_token_never_in_output_or_config(env, capfd):
    write_day(env["home"], "2026-12-01")
    logs = []
    assert run(env, "2026-12-02", logs) == 0
    assert env["gh"].requests[0][2]["authorization"] == f"Bearer {TOKEN}"
    env["gh"].fail_with = (500, f"echo Authorization: Bearer {TOKEN} raw={TOKEN}".encode())
    write_day(env["home"], "2026-12-02")
    assert run(env, "2026-12-03", logs) == pr.EXIT_ERROR
    out = capfd.readouterr()
    text = "\n".join(logs) + out.out + out.err
    assert "HTTP 500" in text and TOKEN not in text
    work = env["home"] / "prwork" / "repo.git"
    for path in work.rglob("*"):
        if path.is_file() and path.stat().st_size < 1_000_000:
            assert TOKEN.encode() not in path.read_bytes(), path
    assert env["origin"].as_uri() == git("--git-dir", str(work), "config", "remote.origin.url").strip()
    assert git("--git-dir", str(work), "rev-parse", "--is-shallow-repository").strip() == "true"
    missing = git("--git-dir", str(work), "rev-list", "--objects", "--missing=print", "refs/remotes/origin/main")
    assert any(line.startswith("?") for line in missing.splitlines())    # blob:none: blob của main không tải về


def test_cli_redacts_and_missing_token(env, monkeypatch, capsys):
    from intel import cli
    monkeypatch.delenv("INTEL_GH_TOKEN", raising=False)
    monkeypatch.setenv("INTEL_HOME", str(env["home"]))
    assert cli.main(["pr", "--today", "2026-12-02"]) == pr.EXIT_CONFIG
    assert "INTEL_GH_TOKEN" in capsys.readouterr().out


def test_askpass_reads_token_from_env_only(env):
    git_obj = pr.Git(pr.Settings(home=env["home"], token=TOKEN, repo=REPO, remote=str(env["origin"])), str)
    try:
        script = Path(git_obj.env["GIT_ASKPASS"])
        assert TOKEN not in script.read_text()
        run_env = {"PATH": os.environ["PATH"], "INTEL_GH_TOKEN": TOKEN}
        assert subprocess.run([str(script), "Password for 'https://github.com': "], env=run_env,
                              capture_output=True, text=True).stdout.strip() == TOKEN
        assert subprocess.run([str(script), "Username for 'https://github.com': "], env=run_env,
                              capture_output=True, text=True).stdout.strip() == "x-access-token"
    finally:
        git_obj.close()


def test_remote_with_credentials_rejected(env):
    with pytest.raises(pr.PrError):
        pr.Settings(home=env["home"], token=TOKEN, remote=f"https://x:{TOKEN}@github.com/{REPO}.git")


def test_module_has_no_approve_close_or_delete_call():
    source = (ROOT / "intel" / "report" / "pr.py").read_text(encoding="utf-8")
    code = re.sub(r'"""[\s\S]*?"""', "", source)                 # bỏ docstring, chỉ xét code
    for pattern in (r"merges", r"/reviews", r"APPROVE", r"\bDELETE\b", r"closed", r"squash", r"\brebase\b",
                    r"[\"']state[\"']\s*:"):              # không bao giờ gửi {"state": ...} (đóng PR)
        assert not re.search(pattern, code, re.I), pattern
    assert {m for m, _, _ in pr._ALLOWED} == {"GET", "POST", "PATCH", "PUT"}
    puts = [pattern.pattern for m, pattern, _ in pr._ALLOWED if m == "PUT"]
    assert puts == [r"/pulls/[0-9]+/merge\Z"]                    # PUT duy nhất là merge PR


def test_github_client_blocks_unlisted_calls(env):
    client = pr.GitHub(pr.Settings(home=env["home"], token=TOKEN, repo=REPO, api=env["gh"].base), str)
    sha = "a" * 40
    for method, path, payload in (
            ("PUT", "/pulls/1/merge", {}),                                         # thiếu sha, thiếu merge_method
            ("PUT", "/pulls/1/merge", {"merge_method": "squash", "sha": sha}),       # chỉ kiểu "merge"
            ("PUT", "/pulls/1/merge", {"merge_method": "merge", "sha": sha, "delete_branch": True}),
            ("PUT", "/pulls/1/update-branch", {}),
            ("POST", "/pulls/1/reviews", {"event": "APPROVE"}),
            ("PATCH", "/pulls/1", {"state": "closed"}),
            ("POST", "/issues/1/labels", {"labels": ["khac"]}),                     # chỉ nhãn intel-hold
            ("POST", "/issues/1/comments", {"body": "x", "state": "closed"}),
            ("PATCH", "/issues/1", {"state": "closed"}),
            ("GET", "/pulls/1", {"x": 1}),                                          # GET không có payload
            ("DELETE", "/git/refs/heads/main", None)):
        with pytest.raises(pr.GuardError):
            client._call(method, path, payload)
    assert env["gh"].requests == []


# ---------------------------------------------------------------- vòng sửa sau review (agy)

def run_opts(env, today: str, logs: list | None = None, **extra) -> int:
    logs = [] if logs is None else logs
    settings = pr.Settings(home=env["home"], token=TOKEN, repo=REPO, api=env["gh"].base, remote=env["origin"].as_uri(),
                           today=date.fromisoformat(today), log=logs.append, **extra)
    return pr.run(settings)


def test_pause_boundary_exactly_7_days_still_commits(env):
    write_day(env["home"], "2026-12-01")
    env["gh"].now = "2026-12-01T00:00:00Z"                     # 07:00 VN ngày 01
    assert run(env, "2026-12-01") == 0
    write_day(env["home"], "2026-12-07")
    assert run(env, "2026-12-08") == 0                          # đúng 7 ngày: chưa dừng
    assert branch_log(env["origin"]) == ["intel: báo cáo 2026-12-07", "intel: báo cáo 2026-12-01"]
    assert "Tạm dừng" not in env["gh"].pulls[0]["body"]


def test_old_day_but_young_pr_does_not_pause(env):
    write_day(env["home"], "2026-11-01")                        # tồn từ lúc máy tắt
    env["gh"].now = "2026-12-05T00:00:00Z"
    assert run(env, "2026-12-05") == 0
    write_day(env["home"], "2026-12-06")
    assert run(env, "2026-12-07") == 0
    assert branch_log(env["origin"])[0] == "intel: báo cáo 2026-12-06"
    assert "Tạm dừng" not in env["gh"].pulls[0]["body"]


def test_rerun_while_paused_does_not_patch_again(env):
    write_day(env["home"], "2026-12-01")
    assert run(env, "2026-12-02") == 0
    write_day(env["home"], "2026-12-09")
    assert run(env, "2026-12-10") == 0
    patches = len(env["gh"].writes())
    sha = branch_sha(env["origin"])
    assert run(env, "2026-12-11") == 0
    assert len(env["gh"].writes()) == patches and branch_sha(env["origin"]) == sha


def test_dry_run_normal_and_paused_writes_nothing(env):
    write_day(env["home"], "2026-12-01")
    assert run_opts(env, "2026-12-02", dry_run=True) == 0
    assert branch_sha(env["origin"]) == "" and env["gh"].writes() == []
    assert run(env, "2026-12-02") == 0                          # mở PR thật
    write_day(env["home"], "2026-12-09")
    before, sha = len(env["gh"].writes()), branch_sha(env["origin"])
    logs = []
    assert run_opts(env, "2026-12-10", logs, dry_run=True) == 0   # trường hợp tạm dừng
    assert any("[thử] tạm dừng" in line for line in logs)
    assert len(env["gh"].writes()) == before and branch_sha(env["origin"]) == sha


def test_cli_error_path_redacts_token(env, monkeypatch, capsys):
    from intel import cli

    def boom(args):
        raise pr.PrError(f"hỏng với {TOKEN} và Bearer {TOKEN}")

    monkeypatch.setenv("INTEL_GH_TOKEN", TOKEN)
    monkeypatch.setenv("INTEL_HOME", str(env["home"]))
    monkeypatch.setattr(pr, "main_from_args", boom)
    assert cli.main(["pr", "--today", "2026-12-02"]) == 2
    captured = capsys.readouterr()
    assert "hỏng với" in captured.err and TOKEN not in captured.err + captured.out


def test_committer_not_bot_blocks(env):
    write_day(env["home"], "2026-12-01")
    assert run(env, "2026-12-02") == 0
    work = env["tmp"] / "rebase"
    git("clone", "-q", "-b", pr.BRANCH, str(env["origin"]), str(work))
    # Tác giả vẫn là máy, người khác commit lại (vd rebase/sửa tay): committer khác máy.
    git("commit", "-q", "--amend", "--no-edit", "--author", f"{pr.BOT_NAME} <{pr.BOT_EMAIL}>", cwd=work)
    git("push", "-q", "-f", "origin", f"HEAD:{pr.BRANCH}", cwd=work)
    sha = branch_sha(env["origin"])
    write_day(env["home"], "2026-12-02")
    assert run(env, "2026-12-03") == pr.EXIT_GUARD
    assert branch_sha(env["origin"]) == sha


def test_human_commit_on_branch_without_pr_blocks(env):
    write_day(env["home"], "2026-12-01")
    work = env["tmp"] / "human"
    git("clone", "-q", str(env["origin"]), str(work))
    (work / "docs" / "intel").mkdir(parents=True)
    (work / "docs" / "intel" / "decisions.jsonl").write_text('{"quyet":"lay"}\n')
    git("add", "-A", cwd=work)
    git("commit", "-q", "-m", "Lead: nháp", cwd=work)
    git("push", "-q", "origin", f"HEAD:{pr.BRANCH}", cwd=work)
    sha = branch_sha(env["origin"])
    assert run(env, "2026-12-02") == pr.EXIT_GUARD
    assert branch_sha(env["origin"]) == sha and env["gh"].writes() == []


def test_pr_commits_paginates_and_fails_closed(env):
    write_day(env["home"], "2026-12-01")
    assert run(env, "2026-12-02") == 0
    env["gh"].commit_multiplier = 150                            # 150 commit: 2 trang
    env["gh"].commit_pages.clear()
    write_day(env["home"], "2026-12-02")
    assert run(env, "2026-12-03") == 0
    assert [p.rsplit("page=", 1)[1] for p in env["gh"].commit_pages] == ["1", "2"]
    env["gh"].commit_multiplier = 400                            # vượt trần: không kiểm hết thì dừng
    write_day(env["home"], "2026-12-03")
    sha = branch_sha(env["origin"])
    assert run(env, "2026-12-04") == pr.EXIT_GUARD
    assert branch_sha(env["origin"]) == sha


def test_vietnamese_paths_round_trip(env, monkeypatch):
    work = env["tmp"] / "lead_vi"
    git("clone", "-q", str(env["origin"]), str(work))
    (work / "docs" / "intel").mkdir(parents=True)
    (work / "docs" / "intel" / "ghi chú của Lead.md").write_text("ghi chú\n", encoding="utf-8")
    git("add", "-A", cwd=work)
    git("commit", "-q", "-m", "Lead: ghi chú", cwd=work)
    git("push", "-q", "origin", "HEAD:main", cwd=work)
    write_day(env["home"], "2026-12-01", kenh=("fs",))
    vi = "docs/intel/latest/phong_thủy.md"
    monkeypatch.setattr(pr, "target_path", lambda path: vi if path.endswith("/fs.md") else path)
    assert run(env, "2026-12-02") == 0
    files = git("-c", "core.quotePath=false", "ls-tree", "-r", "--name-only", pr.BRANCH, cwd=env["origin"]).splitlines()
    assert vi in files and "docs/intel/ghi chú của Lead.md" in files
    simulate_merge(env)
    logs = []
    assert run(env, "2026-12-02", logs) == 0                    # đã merge: tên có dấu khớp, không còn gì chờ
    assert logs == [] and len(env["gh"].pulls) == 1


def test_safe_path_rules():
    assert pr.safe_path("docs/intel/latest/fs.md")
    for bad in ("README.md", "docs/intel/../x", "/docs/intel/x", "docs/intelx/a", "docs/intel//a", "docs/intel/a\nb"):
        assert not pr.safe_path(bad), bad


def test_agent_pack_lands_in_docs_intel_agent(env):
    write_day(env["home"], "2026-12-01")
    agent_dir = env["home"] / "outbox" / "public" / "agent"
    agent_dir.mkdir(parents=True)
    (agent_dir / "fs.json").write_text('{"kenh": "fs"}\n', encoding="utf-8")
    (agent_dir / "fs.md").write_text("# Gói agent FS\n", encoding="utf-8")
    private = env["home"] / "outbox" / "private" / "agent"
    private.mkdir(parents=True)
    (private / "fs.json").write_text('{"riengtu": "RIENGTU-agent"}\n', encoding="utf-8")
    assert run(env, "2026-12-02") == 0
    files = git("ls-tree", "-r", "--name-only", pr.BRANCH, cwd=env["origin"]).split()
    assert {"docs/intel/agent/fs.json", "docs/intel/agent/fs.md"} <= set(files)
    assert "RIENGTU-agent" not in git("log", "-p", pr.BRANCH, cwd=env["origin"])


def _raise_shallow_info(monkeypatch):
    """git 2.43 (Oracle 08–09/12): fetch --shallow-exclude của nhánh đã merge báo "error processing shallow info"."""
    orig = pr.Git.__call__

    def fake(self, *args, **kw):
        if args and args[0] == "fetch" and any(str(a).startswith("--shallow-exclude") for a in args):
            raise pr.PrError("git fetch lỗi (128): fatal: error processing shallow info: 4")
        return orig(self, *args, **kw)
    monkeypatch.setattr(pr.Git, "__call__", fake)


def test_shallow_info_error_on_merged_branch_is_treated_as_merged(env, monkeypatch):
    write_day(env["home"], "2026-12-01")
    assert run(env, "2026-12-02") == 0
    simulate_merge(env)                     # nhánh intel/daily còn trên remote nhưng đã nằm trong main
    _raise_shallow_info(monkeypatch)
    write_day(env["home"], "2026-12-02")
    logs = []
    assert run(env, "2026-12-03", logs) == 0, logs   # không dừng 2 ngày như 08–09/12
    assert env["gh"].pulls[-1]["title"] == "intel: báo cáo ngày 2026-12-02"
    assert branch_log(env["origin"]) == ["intel: báo cáo 2026-12-02"]


def test_shallow_info_error_on_unmerged_branch_still_fails(env, monkeypatch):
    write_day(env["home"], "2026-12-01")
    assert run(env, "2026-12-02") == 0      # nhánh có commit chưa merge
    _raise_shallow_info(monkeypatch)
    write_day(env["home"], "2026-12-02")
    assert run(env, "2026-12-03") != 0      # không đoán là đã merge -> dừng, không ghi đè
