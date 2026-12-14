"""intel/report/pr.py bước 6 (`--merge`, PO duyệt 14/12, #778): tự merge PR intel/daily sau kiểm thuật toán, trượt thì
gắn nhãn intel-hold + bình luận chỉ ghi tên cổng. Không mạng: origin là repo trần cục bộ, GitHub là máy chủ giả
(`FakeGitHub` của test_intel_pr)."""
from __future__ import annotations

import shutil
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, Path(__file__).resolve().parent):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from intel.redact import findings  # noqa: E402
from intel.report import pr  # noqa: E402
from test_intel_pr import REPO, TOKEN, branch_sha, env, git, run, run_opts, write_day  # noqa: E402,F401


def run_merge(env, today: str, logs: list | None = None, sleeps: list | None = None, **extra) -> int:
    sleeps = [] if sleeps is None else sleeps
    return run_opts(env, today, logs, merge=True, sleep=sleeps.append, **extra)


def main_files(env) -> set[str]:
    return set(git("ls-tree", "-r", "--name-only", "main", cwd=env["origin"]).split())


def test_merge_happy_path_merges_after_checks(env):
    write_day(env["home"], "2026-12-01")
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_OK, logs
    gh = env["gh"]
    assert gh.pulls[0]["merged"] and "Máy tự merge sau kiểm thuật toán" in gh.pulls[0]["body"]
    assert ("PUT", f"/repos/{REPO}/pulls/1/merge") in gh.writes()
    assert not gh.pulls[0].get("labels") and not gh.pulls[0].get("comments")
    assert "docs/intel/daily/2026/12/2026-12-01.md" in main_files(env)
    put = next(r for r in gh.requests if r[0] == "PUT")
    assert put[3]["merge_method"] == "merge" and put[3]["sha"] == branch_sha(env["origin"])
    assert any("đã merge PR #1" in line for line in logs)
    write_day(env["home"], "2026-12-02")                        # ngày sau: PR mới, merge tiếp
    assert run_merge(env, "2026-12-03") == pr.EXIT_OK
    assert len(gh.pulls) == 2 and gh.pulls[1]["merged"]


def _assert_held(env, check: str, logs: list, leaked: str | None = None):
    gh = env["gh"]
    assert gh.pulls[0]["state"] == "open" and not gh.pulls[0].get("merged")
    assert gh.pulls[0]["labels"] == [{"name": pr.HOLD_LABEL}]
    comment = gh.pulls[0]["comments"][0]
    assert f"`{check}`" in comment and "Lead" in comment
    if leaked:
        assert leaked not in comment and not any(leaked in line for line in logs)
    assert not any(r[0] == "PUT" for r in gh.requests)
    assert "docs/intel/daily/2026/12/2026-12-01.md" not in main_files(env)


SECRET_CASES = [
    ("liên hệ bot.lead@example.org", "secret:email", "bot.lead@example.org"),
    ("máy chủ ở 10.20.30.40 cổng 22", "secret:ipv4", "10.20.30.40"),
    ("mạng 192.168.100.200 nội bộ", "secret:ipv4", "192.168.100.200"),
    ("-----BEGIN CERTIFICATE-----", "secret:pem_block", None),
    ("phiên ya29." + "c.b0AXv0zTN1234567890abcdefghij", "secret:google_oauth", "b0AXv0zTN1234567890abcdefghij"),
]


@pytest.fixture
def no_prepush(monkeypatch):
    """Giả lập cổng trước push bị lọt (lỗi/thiếu luật) để kiểm riêng lớp phòng thủ thứ hai ở bước merge."""
    monkeypatch.setattr(pr, "_check_secret", lambda *args, **kwargs: None)


@pytest.mark.parametrize("text, check, leaked", SECRET_CASES)
def test_prepush_guard_stops_secret_like_content_before_push(env, text, check, leaked):
    write_day(env["home"], "2026-12-01", text=text)
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_GUARD
    assert branch_sha(env["origin"]) == "" and env["gh"].writes() == []          # không push, không mở PR
    assert any(check.split(":", 1)[1] in line for line in logs)
    if leaked:
        assert not any(leaked in line for line in logs)


def test_prepush_guard_stops_env_secret_values(env):
    write_day(env["home"], "2026-12-01", text="lộ CFRAWVALUE0123456789")
    logs = []
    assert run_merge(env, "2026-12-02", logs, secrets=("CFRAWVALUE0123456789",)) == pr.EXIT_GUARD
    assert branch_sha(env["origin"]) == "" and env["gh"].writes() == []
    assert not any("CFRAWVALUE0123456789" in line for line in logs)


@pytest.mark.parametrize("text, check, leaked", SECRET_CASES)
def test_merge_holds_on_secret_like_content(env, no_prepush, text, check, leaked):
    write_day(env["home"], "2026-12-01", text=text)
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_HOLD
    _assert_held(env, check, logs, leaked)


def test_view_counts_and_versions_are_not_ipv4(env):
    write_day(env["home"], "2026-12-01", text="1.234.567.890 view · 1.123.145.200 lượt xem · bản v1.2.3.4 · "
                                              "phiên bản 10.0.0.1")
    assert run_merge(env, "2026-12-02") == pr.EXIT_OK
    assert env["gh"].pulls[0]["merged"]


def test_merge_holds_on_env_secret_value(env, no_prepush):
    write_day(env["home"], "2026-12-01", text="lộ CFRAWVALUE0123456789")
    logs = []
    assert run_merge(env, "2026-12-02", logs, secrets=("CFRAWVALUE0123456789",)) == pr.EXIT_HOLD
    _assert_held(env, "secret:env_secret", logs, "CFRAWVALUE0123456789")


def test_merge_waits_until_github_shows_pushed_head(env):
    write_day(env["home"], "2026-12-01")
    env["gh"].head_seq = ["0" * 40]                             # lượt đầu: đỉnh cũ + mergeable=True
    sleeps = []
    assert run_merge(env, "2026-12-02", sleeps=sleeps) == pr.EXIT_OK
    assert env["gh"].pulls[0]["merged"] and sleeps == [pr.MERGEABLE_WAIT]


def test_merge_holds_on_broken_json(env):
    write_day(env["home"], "2026-12-01")
    path = env["home"] / "outbox" / "public" / "daily" / "2026" / "12" / "2026-12-01.json"
    path.write_text('{"date": "2026-12-01", hỏng\n', encoding="utf-8")
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_HOLD
    _assert_held(env, "json", logs)
    assert "2026-12-01.json" in env["gh"].pulls[0]["comments"][0]


def test_merge_holds_on_file_size(env, monkeypatch):
    write_day(env["home"], "2026-12-01")
    monkeypatch.setattr(pr, "MAX_FILE_BYTES", 20)
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_HOLD
    _assert_held(env, "size", logs)


def test_merge_holds_on_total_size(env, monkeypatch):
    write_day(env["home"], "2026-12-01")
    monkeypatch.setattr(pr, "MAX_TOTAL_BYTES", 50)
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_HOLD
    _assert_held(env, "total_size", logs)


def test_merge_holds_when_github_lists_path_outside_docs_intel(env):
    write_day(env["home"], "2026-12-01")
    env["gh"].files_override = [{"filename": "docs/intel/latest/fs.md", "status": "removed", "sha": "b" * 40},
                                {"filename": ".github/workflows/x.yml", "status": "added", "sha": "b" * 40}]
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_HOLD
    _assert_held(env, "path", logs)


def test_merge_holds_when_not_mergeable(env):
    write_day(env["home"], "2026-12-01")
    env["gh"].mergeable = False
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_HOLD
    _assert_held(env, "mergeable", logs)


def test_merge_holds_when_merge_api_refuses(env):
    write_day(env["home"], "2026-12-01")
    env["gh"].merge_fail = (405, {"message": "Pull Request is not mergeable"})
    assert run_merge(env, "2026-12-02") == pr.EXIT_HOLD
    assert env["gh"].pulls[0]["labels"] == [{"name": pr.HOLD_LABEL}]
    assert "`merge_api`" in env["gh"].pulls[0]["comments"][0]


def test_merge_waits_for_github_mergeable(env):
    write_day(env["home"], "2026-12-01")
    env["gh"].mergeable_seq = [None, None]                      # hai lượt đầu GitHub chưa tính xong
    sleeps = []
    assert run_merge(env, "2026-12-02", sleeps=sleeps) == pr.EXIT_OK
    assert env["gh"].pulls[0]["merged"] and sleeps == [pr.MERGEABLE_WAIT] * 2


def test_merge_unknown_mergeable_leaves_pr_open_without_label(env):
    write_day(env["home"], "2026-12-01")
    env["gh"].mergeable = None
    sleeps, logs = [], []
    assert run_merge(env, "2026-12-02", logs, sleeps) == pr.EXIT_OK
    assert len(sleeps) == pr.MERGEABLE_POLLS - 1
    assert not env["gh"].pulls[0].get("merged") and not env["gh"].pulls[0].get("labels")
    assert any("thử lại lượt sau" in line for line in logs)


def test_held_pr_is_not_merged_or_commented_again(env, no_prepush):
    write_day(env["home"], "2026-12-01", text="liên hệ bot.lead@example.org")
    assert run_merge(env, "2026-12-02") == pr.EXIT_HOLD
    write_day(env["home"], "2026-12-01")                        # outbox đã sạch, nhãn vẫn còn: chờ Lead
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_HOLD
    assert len(env["gh"].pulls[0]["comments"]) == 1 and not env["gh"].pulls[0].get("merged")
    assert any("đang mang nhãn intel-hold" in line for line in logs)
    env["gh"].pulls[0]["labels"] = []                           # Lead gỡ nhãn: lượt sau máy kiểm + merge lại
    assert run_merge(env, "2026-12-02") == pr.EXIT_OK
    assert env["gh"].pulls[0]["merged"]


def test_merge_when_branch_already_has_same_tree_uses_remote_tip(env):
    write_day(env["home"], "2026-12-01")
    assert run(env, "2026-12-02") == 0                          # PR mở từ lượt không --merge
    sha = branch_sha(env["origin"])
    shutil.rmtree(env["home"] / "prwork")                       # kho nháp mới: dựng lại ra commit khác sha, cùng cây
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_OK, logs
    assert any("đã đúng nội dung, không push" in line for line in logs)
    assert env["gh"].pulls[0]["merged"]
    put = next(r for r in env["gh"].requests if r[0] == "PUT")
    assert put[3]["sha"] == sha


def test_merge_dry_run_writes_nothing(env):
    write_day(env["home"], "2026-12-01")
    logs = []
    assert run_merge(env, "2026-12-02", logs, dry_run=True) == pr.EXIT_OK
    assert env["gh"].writes() == [] and any("kiểm + merge" in line for line in logs)


def test_cli_passes_merge_flag_and_env_secrets(env, monkeypatch):
    from intel import cli
    seen = {}
    monkeypatch.setenv("INTEL_GH_TOKEN", TOKEN)
    monkeypatch.setenv("CF_AI_TOKEN", "cf-raw-token-value-123")
    monkeypatch.setenv("INTEL_HOME", str(env["home"]))
    monkeypatch.setattr(pr, "run", lambda settings: seen.setdefault("s", settings) and 0)
    assert cli.main(["pr", "--today", "2026-12-02", "--merge"]) == 0
    assert seen["s"].merge is True and "cf-raw-token-value-123" in seen["s"].secrets


def test_brief_file_lands_in_docs_intel_brief(env):
    write_day(env["home"], "2026-12-01")
    brief = env["home"] / "outbox" / "public" / "brief"
    brief.mkdir(parents=True)
    (brief / "2026-12-01.md").write_text("Bản tin TƯ VẤN\n", encoding="utf-8")
    (brief / "khong-phai-ngay.md").write_text("x\n", encoding="utf-8")
    assert run(env, "2026-12-02") == 0
    files = git("ls-tree", "-r", "--name-only", pr.BRANCH, cwd=env["origin"]).split()
    assert "docs/intel/brief/2026-12-01.md" in files and not any("khong-phai" in f for f in files)


def test_findings_reports_rule_names_only():
    assert findings("sạch, 1.234.567 view, https://youtu.be/abc, @kenh_doi_thu") == []
    assert findings("ghp_" + "a" * 36) == ["github_token"]
    assert "email" in findings("x a@b.vn y") and "ipv4" in findings("ip 8.8.4.4")
    assert findings("Bearer abc.def") == ["key_param"]


@pytest.mark.parametrize("text", ["192.168.100.200", "10.100.200.150", "ip 1.123.145.200 cổng", "1.123.145.200"])
def test_ipv4_with_three_digit_octets_is_caught(text):
    assert "ipv4" in findings(text)


@pytest.mark.parametrize("text", ["1.123.145.200 view", "1.123.145.200 lượt xem", "2.100.200.250 người", "v1.2.3.4",
                                  "1.234.567.890 view"])
def test_ipv4_exemptions_are_narrow(text):
    assert "ipv4" not in findings(text)


def test_published_reports_pass_merge_content_checks():
    """Báo cáo đã có trên main không bị cổng mới chặn oan (không email/IP/token)."""
    for path in (ROOT / "docs" / "intel").rglob("*"):
        if path.is_file():
            assert findings(path.read_text(encoding="utf-8")) == [], path


# ---------------------------------------------------------------- vòng sửa 2 (#778)

def test_merge_holds_when_renamed_from_outside_docs_intel(env):
    write_day(env["home"], "2026-12-01")
    env["gh"].files_override = [{"filename": "docs/intel/latest/fs.md", "status": "renamed",
                                 "previous_filename": ".github/workflows/x.yml", "sha": "b" * 40}]
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_HOLD
    _assert_held(env, "path", logs)


def test_merge_holds_on_non_utf8_blob(env, no_prepush):
    write_day(env["home"], "2026-12-01")
    (env["home"] / "outbox" / "public" / "daily" / "2026" / "12" / "2026-12-01.md").write_bytes(b"# Intel \xff\xfe\n")
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_HOLD
    _assert_held(env, "utf8", logs)


@pytest.mark.parametrize("kind", ["missing", "tree"])
def test_merge_holds_on_bad_or_non_blob_sha(env, kind):
    write_day(env["home"], "2026-12-01")
    sha = "c" * 40 if kind == "missing" else git("rev-parse", "main^{tree}", cwd=env["origin"]).strip()
    env["gh"].files_override = [{"filename": "docs/intel/daily/2026/12/2026-12-01.md", "status": "added", "sha": sha}]
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_HOLD, logs           # không nổ PrError (mã 1)
    _assert_held(env, "blob", logs)


def test_pr_files_reads_every_page(env):
    write_day(env["home"], "2026-12-01")
    extra = [{"filename": f"docs/intel/latest/cu{i}.md", "status": "removed", "sha": "0" * 40} for i in range(150)]
    env["gh"].files_override = extra + [{"filename": ".github/workflows/x.yml", "status": "added", "sha": "b" * 40}]
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_HOLD                 # file trượt nằm ở trang 2
    _assert_held(env, "path", logs)
    pages = [r[1] for r in env["gh"].requests if "/files?" in r[1]]
    assert any("page=2" in path for path in pages)


def test_pr_files_over_cap_is_a_guard_stop(env, monkeypatch):
    write_day(env["home"], "2026-12-01")
    monkeypatch.setattr(pr, "MAX_FILE_PAGES", 1)
    env["gh"].files_override = [{"filename": f"docs/intel/latest/cu{i}.md", "status": "removed", "sha": "0" * 40}
                                for i in range(100)]
    logs = []
    assert run_merge(env, "2026-12-02", logs) == pr.EXIT_GUARD
    assert not env["gh"].pulls[0].get("merged") and not any(r[0] == "PUT" for r in env["gh"].requests)
    assert any("không kiểm hết được" in line for line in logs)


def test_paused_pr_with_merge_is_merged_without_paused_body(env):
    write_day(env["home"], "2026-12-01")
    env["gh"].now = "2026-12-01T23:30:00Z"
    assert run(env, "2026-12-02") == 0                                        # PR mở, không --merge
    write_day(env["home"], "2026-12-09")
    logs = []
    assert run_merge(env, "2026-12-10", logs) == pr.EXIT_OK, logs             # quá PAUSE_DAYS, không nhãn: merge
    gh = env["gh"]
    assert gh.pulls[0]["merged"] and "Tạm dừng" not in gh.pulls[0]["body"]
    assert not any(r[0] == "PATCH" for r in gh.requests)
    assert "docs/intel/daily/2026/12/2026-12-01.md" in main_files(env)


def test_paused_pr_with_hold_label_gets_paused_body_and_no_merge(env):
    write_day(env["home"], "2026-12-01")
    env["gh"].now = "2026-12-01T23:30:00Z"
    assert run(env, "2026-12-02") == 0
    env["gh"].pulls[0]["labels"] = [{"name": pr.HOLD_LABEL}]
    write_day(env["home"], "2026-12-09")
    assert run_merge(env, "2026-12-10") == pr.EXIT_HOLD
    assert not env["gh"].pulls[0].get("merged") and "Tạm dừng, chờ Lead" in env["gh"].pulls[0]["body"]
    assert not any(r[0] == "PUT" for r in env["gh"].requests)


@pytest.mark.parametrize("text", ["Nhật Bản 10.20.30.40", "văn bản 192.168.1.1", "kịch bản 8.8.8.8",
                                  "bản 8.8.4.4", "conversion 8.8.8.8", "dev 1.2.3.4"])
def test_ipv4_after_words_ending_in_ban_is_caught(text):
    assert "ipv4" in findings(text)


@pytest.mark.parametrize("text", ["phiên bản 10.0.0.1", "version 1.2.3.4", "Version  1.2.3.4", "bản v1.2.3.4"])
def test_ipv4_version_exemption_still_works(text):
    assert "ipv4" not in findings(text)


@pytest.mark.parametrize("method, path, payload", [
    ("POST", "/issues/1/labels\n", {"labels": ["khac"]}),
    ("PUT", "/pulls/1/merge\n", {"merge_method": "squash", "sha": "x"}),
    ("GET", "/pulls/1\n", None),
])
def test_github_call_allowlist_is_full_match(method, path, payload):
    settings = types.SimpleNamespace(api="http://127.0.0.1:9", repo=REPO, token=TOKEN)
    gh = pr.GitHub(settings, str)
    with pytest.raises(pr.GuardError, match="ngoài danh sách"):
        gh._call(method, path, payload)
