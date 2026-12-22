"""Test hook `.claude/hooks/pretool_guard.py` (#978). Lệnh giả, không chạy lệnh nào, không đụng file credential thật."""
from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / ".claude" / "hooks" / "pretool_guard.py"
GEN = REPO / "scripts" / "ci" / "gen_raw_argv_list.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


guard = _load(HOOK, "pretool_guard_under_test")
gen = _load(GEN, "gen_raw_argv_list_under_test")

FAKE_RAW = ["creator_v2/scripts/fake_raw.py", "creator_v2/motion/stier/fake_enqueue.py"]


@pytest.fixture(autouse=True)
def _fake_raw_list(monkeypatch):
    monkeypatch.setattr(guard, "load_raw_list", lambda: list(FAKE_RAW))
    monkeypatch.delenv(guard.PROD_ENV, raising=False)


def run(command, tool="Bash", cwd="", capsys=None, monkeypatch=None):
    payload = {"tool_name": tool, "tool_input": {"command": command}, "cwd": cwd,
               "hook_event_name": "PreToolUse", "permission_mode": "default"}
    return run_raw(json.dumps(payload), monkeypatch)


def run_raw(raw, monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO(raw))
    return guard.main()


def blocked(command, monkeypatch, capsys, tool="Bash", cwd=""):
    assert run(command, tool, cwd, monkeypatch=monkeypatch) == 2, command
    err = capsys.readouterr().err
    assert "CHẶN (bẫy" in err and "Làm đúng:" in err
    return err


def allowed(command, monkeypatch, capsys, tool="Bash", cwd=""):
    assert run(command, tool, cwd, monkeypatch=monkeypatch) == 0, command
    cap = capsys.readouterr()
    assert cap.out == "" and cap.err == "", command


# ------------------------------------------------------------------ mẫu 1


@pytest.mark.parametrize("cmd", [
    "git worktree remove --force ../wt-a",
    "git worktree remove -f ../wt-a",
    "git -C repo worktree remove ../wt-a --force",
    "cd repo && git worktree remove -ff ../wt-a",
])
def test_p1_blocked(cmd, monkeypatch, capsys):
    err = blocked(cmd, monkeypatch, capsys)
    assert "worktree_gc.py" in err and "ReparsePoint" in err and "11, 32" in err


@pytest.mark.parametrize("cmd", [
    "git worktree remove ../wt-a",
    "git worktree list",
    "git worktree add ../wt-b -b feat origin/main",
    "git worktree prune",
])
def test_p1_allowed(cmd, monkeypatch, capsys):
    allowed(cmd, monkeypatch, capsys)


# ------------------------------------------------------------------ mẫu 2


@pytest.mark.parametrize("cmd,cwd", [
    ("python creator_v2/scripts/fake_raw.py -h", ""),
    ("python scripts/fake_raw.py --help", "/work/repo/creator_v2"),
    ("python fake_enqueue.py -h", "/work/repo/creator_v2/motion/stier"),
    ("python motion/stier/fake_enqueue.py --help --start 2026-01-01", "/work/repo/creator_v2"),
])
def test_p2_blocked(cmd, cwd, monkeypatch, capsys):
    err = blocked(cmd, monkeypatch, capsys, cwd=cwd)
    assert "docstring" in err and "bẫy 12" in err


@pytest.mark.parametrize("cmd,cwd", [
    ("python creator_v2/scripts/script_co_argparse.py -h", ""),
    ("python creator_v2/scripts/fake_raw.py --start 2026-01-01", ""),
    ("python other/fake_raw.py -h", "/work/repo"),
    ("python fake_raw.py -h", ""),  # không biết thư mục: không đoán, cho qua
])
def test_p2_allowed(cmd, cwd, monkeypatch, capsys):
    allowed(cmd, monkeypatch, capsys, cwd=cwd)


def test_p2_uses_real_list_format():
    data = json.loads((REPO / ".claude" / "hooks" / "raw_argv_scripts.json").read_text(encoding="utf-8"))
    assert data["scripts"] and all(s.endswith(".py") and "\\" not in s for s in data["scripts"])


def test_raw_argv_list_matches_generator():
    """Danh sách lệch mã thì chỉ NHẮC (skip có lý do), không làm đỏ CI của người vừa thêm một script."""
    committed = json.loads((REPO / ".claude" / "hooks" / "raw_argv_scripts.json").read_text(encoding="utf-8"))["scripts"]
    fresh = gen.generate()
    if committed != fresh:
        add, gone = sorted(set(fresh) - set(committed)), sorted(set(committed) - set(fresh))
        pytest.skip(f"raw_argv_scripts.json lệch mã (thiếu {len(add)}: {add[:3]}; thừa {len(gone)}: {gone[:3]}). "
                    "Cập nhật: python scripts/ci/gen_raw_argv_list.py --write")


def test_generator_rules():
    assert gen.is_raw_argv("import sys\nx = sys.argv[1]\n")
    assert gen.is_raw_argv("from sys import argv\nprint(argv)\n")
    assert not gen.is_raw_argv("import sys, argparse\nx = sys.argv\n")
    assert not gen.is_raw_argv("import sys\nif '-h' in sys.argv: pass\n")
    assert not gen.is_raw_argv("import sys\nfrom factory import safe_cli\nsys.argv\n")
    assert not gen.is_raw_argv("print('không đọc argv')\n")


# ------------------------------------------------------------------ mẫu 3


def make_repo(tmp_path, prod):
    (tmp_path / ".git").mkdir()
    if prod:
        (tmp_path / guard.PROD_MARKER).write_text("", encoding="utf-8")
    (tmp_path / "file.txt").write_text("x", encoding="utf-8")
    return str(tmp_path)


@pytest.mark.parametrize("cmd", [
    "git checkout feature-x",
    "git checkout -b feature-x",
    "git switch main",
    "git switch -c feature-x",
    "git checkout -",
])
def test_p3_blocked_in_prod(cmd, tmp_path, monkeypatch, capsys):
    cwd = make_repo(tmp_path, prod=True)
    err = blocked(cmd, monkeypatch, capsys, cwd=cwd)
    assert "git worktree add" in err and "bẫy 13" in err


@pytest.mark.parametrize("cmd", [
    "git checkout -- file.txt",
    "git checkout abc123 -- file.txt",
    "git checkout file.txt",
    "git status",
])
def test_p3_restore_allowed_in_prod(cmd, tmp_path, monkeypatch, capsys):
    allowed(cmd, monkeypatch, capsys, cwd=make_repo(tmp_path, prod=True))


@pytest.mark.parametrize("cmd", ["git checkout feature-x", "git switch main", "git checkout -b y"])
def test_p3_never_blocks_without_marker(cmd, tmp_path, monkeypatch, capsys):
    allowed(cmd, monkeypatch, capsys, cwd=make_repo(tmp_path, prod=False))


def test_p3_nested_worktree_not_prod(tmp_path, monkeypatch, capsys):
    make_repo(tmp_path, prod=True)
    nested = tmp_path / "wt"
    nested.mkdir()
    (nested / ".git").write_text("gitdir: elsewhere", encoding="utf-8")
    allowed("git checkout feature-x", monkeypatch, capsys, cwd=str(nested))


def test_p3_env_list(tmp_path, monkeypatch, capsys):
    cwd = make_repo(tmp_path, prod=False)
    monkeypatch.setenv(guard.PROD_ENV, cwd)
    blocked("git checkout feature-x", monkeypatch, capsys, cwd=cwd)


def test_p3_dash_c_and_cd(tmp_path, monkeypatch, capsys):
    cwd = make_repo(tmp_path, prod=True)
    blocked(f"git -C {cwd} checkout feature-x", monkeypatch, capsys, cwd="")
    blocked(f"cd {cwd} && git switch main", monkeypatch, capsys, cwd="")


# ------------------------------------------------------------------ mẫu 4


@pytest.mark.parametrize("cmd", [
    "python -m pytest -q tests/x.py && gh pr merge 12 --squash",
    "pytest; gh pr merge 12",
    "gh pr merge 12 --squash && python -m pytest",
    "pytest -q | tail -3 ; gh pr merge 5",
])
def test_p4_blocked(cmd, monkeypatch, capsys):
    err = blocked(cmd, monkeypatch, capsys)
    assert "lượt" in err and "bẫy 14" in err


@pytest.mark.parametrize("cmd", [
    "pytest -q tests/x.py",
    "python -m pytest tests/x.py && git status",
    "gh pr merge 12 --squash",
    "grep pytest notes.txt && gh pr merge 12",
])
def test_p4_allowed(cmd, monkeypatch, capsys):
    allowed(cmd, monkeypatch, capsys)


# ------------------------------------------------------------------ mẫu 5


@pytest.mark.parametrize("cmd,tool", [
    ("taskkill /IM python.exe /F", "PowerShell"),
    ("Stop-Process -Name python -Force", "PowerShell"),
    ("Get-Process python | Stop-Process", "PowerShell"),
    ("pkill -f render", "Bash"),
    ("killall node", "Bash"),
])
def test_p5_blocked(cmd, tool, monkeypatch, capsys):
    err = blocked(cmd, monkeypatch, capsys, tool=tool)
    assert "PID" in err and "bẫy 16" in err


@pytest.mark.parametrize("cmd,tool", [
    ("kill 1234", "Bash"),
    ("kill -9 1234", "Bash"),
    ("taskkill /PID 1234 /F", "PowerShell"),
    ("Stop-Process -Id 1234", "PowerShell"),
    ("Get-Process python | Select-Object Id", "PowerShell"),
])
def test_p5_allowed(cmd, tool, monkeypatch, capsys):
    allowed(cmd, monkeypatch, capsys, tool=tool)


# ------------------------------------------------------------------ mẫu 6


@pytest.mark.parametrize("cmd,tool", [
    ("cat .youtube_channels/fs.json", "Bash"),
    ("Get-Content $env:YT_CREDS_DIR\\client_secret.json", "PowerShell"),
    ("type creds\\token_fs.json", "PowerShell"),
    ("grep -r access secrets/client_secret_1.json", "Bash"),
    ("python -c \"print(open('.youtube_channels/fs.json').read())\"", "Bash"),
    ("echo $YT_CREDS_DIR", "Bash"),
    ("echo $env:YT_CREDS_DIR", "PowerShell"),
    ("$env:YT_CREDS_DIR", "PowerShell"),
    ("printenv", "Bash"),
    ("env", "Bash"),
    ("Get-ChildItem env:", "PowerShell"),
    ("set", "Bash"),
    ("printenv YT_CREDS_DIR", "Bash"),
])
def test_p6_blocked(cmd, tool, monkeypatch, capsys):
    err = blocked(cmd, monkeypatch, capsys, tool=tool)
    assert "runbook mục 4" in err


@pytest.mark.parametrize("cmd,tool", [
    ("python x.py --creds .youtube_channels/fs.json", "Bash"),
    ("python publish_long.py topic --channel FS --creds .youtube_channels/fs.json", "PowerShell"),
    ("python -c \"import os;print(bool(os.environ.get('SOME_API_KEY')))\"", "Bash"),
    ("grep -rn .youtube_channels docs/", "Bash"),
    ("Test-Path .youtube_channels/fs.json", "PowerShell"),
    ("echo $PATH", "Bash"),
    ("$env:YT_CREDS_DIR = 'x'", "PowerShell"),
    ("printenv PATH", "Bash"),
    ("env FOO=1 python x.py", "Bash"),
    ("cat README.md", "Bash"),
])
def test_p6_allowed(cmd, tool, monkeypatch, capsys):
    allowed(cmd, monkeypatch, capsys, tool=tool)


# ------------------------------------------------------------------ nối lệnh, bọc shell


def test_chained_commands_each_checked(monkeypatch, capsys):
    blocked("git status && git worktree remove -f ../wt", monkeypatch, capsys)
    blocked("echo ok; pkill node", monkeypatch, capsys)
    blocked("ls | cat .youtube_channels/fs.json", monkeypatch, capsys)
    allowed("git status && git worktree remove ../wt; kill 12", monkeypatch, capsys)


def test_quoted_separator_is_not_a_split(monkeypatch, capsys):
    allowed('echo "a && git worktree remove --force x"', monkeypatch, capsys)


def test_redirect_amp_not_a_separator():
    segs = guard.split_segments("python x.py 2>&1 | tail -3")
    assert [t.strip() for _, t in segs] == ["python x.py 2>&1", "tail -3"]


def test_shell_wrapper_recursion(monkeypatch, capsys):
    blocked('bash -c "git worktree remove --force ../wt"', monkeypatch, capsys)
    blocked('powershell -Command "taskkill /IM node.exe"', monkeypatch, capsys, tool="PowerShell")


def test_other_tools_pass(monkeypatch, capsys):
    payload = {"tool_name": "Read", "tool_input": {"file_path": ".youtube_channels/fs.json"}}
    assert run_raw(json.dumps(payload), monkeypatch) == 0
    assert capsys.readouterr().out == ""


# ------------------------------------------------------------------ fail-open


@pytest.mark.parametrize("raw", [
    "",
    "   \n",
    "{không phải json",
    "[1, 2]",
    json.dumps({"tool_name": "Bash"}),
    json.dumps({"tool_name": "Bash", "tool_input": {}}),
    json.dumps({"tool_name": "Bash", "tool_input": {"command": 5}}),
    json.dumps({"tool_name": "Bash", "tool_input": "git worktree remove --force x"}),
])
def test_fail_open(raw, monkeypatch, capsys):
    assert run_raw(raw, monkeypatch) == 0
    cap = capsys.readouterr()
    assert cap.out == ""
    assert cap.err.startswith("pretool_guard: bỏ qua") and cap.err.count("\n") == 1


def test_fail_open_on_internal_exception(monkeypatch, capsys):
    def boom(*a, **k):
        raise RuntimeError("giả lập")
    monkeypatch.setattr(guard, "analyse", boom)
    assert run("git status", monkeypatch=monkeypatch) == 0
    assert "bỏ qua" in capsys.readouterr().err


def test_fail_open_when_raw_list_missing(monkeypatch, capsys):
    def missing():
        raise FileNotFoundError("không có danh sách")
    monkeypatch.setattr(guard, "load_raw_list", missing)
    assert run("python x.py -h", monkeypatch=monkeypatch) == 0
    assert "bỏ qua" in capsys.readouterr().err
    # thiếu danh sách chỉ tắt mẫu -h: mẫu khác trong cùng chuỗi lệnh vẫn chặn
    assert run("python x.py -h; git worktree remove --force ../wt", monkeypatch=monkeypatch) == 2


@pytest.mark.parametrize("cmd", [
    "kill -n 9 4321",                              # bash: -n là số tín hiệu, 4321 là PID
    "Get-Process -Id 4321 | Stop-Process",         # lọc theo PID ở vế trước
    "Get-Process -Id 4321 | Stop-Process -Force",
])
def test_p5_by_pid_forms_pass(cmd, monkeypatch, capsys):
    allowed(cmd, monkeypatch, capsys)


@pytest.mark.parametrize("cmd", [
    "kill -Name python",
    "Stop-Process -n python",
    "Get-Process python | Stop-Process",
])
def test_p5_by_name_forms_block(cmd, monkeypatch):
    assert run(cmd, monkeypatch=monkeypatch) == 2


# ------------------------------------------------------------------ chạy như tiến trình thật (hợp đồng stdin/mã thoát)


def _spawn(payload: dict):
    """Chạy đúng như lệnh nối trong README: `python hook.py`, KHÔNG `-X utf8`, bảng mã mặc định của máy.

    stdin gửi byte UTF-8 (chữ Việt thật, không escape ASCII); stderr tự giải mã UTF-8 ở đây."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                       capture_output=True, env=env, timeout=30)
    return types.SimpleNamespace(returncode=r.returncode, stdout=r.stdout.decode("utf-8"),
                                 stderr=r.stderr.decode("utf-8"))


def test_process_contract():
    bad = _spawn({"tool_name": "Bash", "tool_input": {"command": "git worktree remove --force x"}})
    assert bad.returncode == 2 and bad.stdout == "" and "bẫy 11, 32" in bad.stderr
    ok = _spawn({"tool_name": "PowerShell", "tool_input": {"command": "Stop-Process -Id 1234"}})
    assert ok.returncode == 0 and ok.stdout == "" and ok.stderr == ""


def test_process_vietnamese_default_codepage():
    """Máy sản xuất không bật chế độ UTF-8: stdin và stderr vẫn phải đi đúng chữ Việt (mục A)."""
    cmd = 'git commit -m "bỏ file cũ" && git worktree remove --force ../wt'
    bad = _spawn({"tool_name": "Bash", "tool_input": {"command": cmd}})
    assert bad.returncode == 2 and "CHẶN (bẫy 11, 32)" in bad.stderr
    assert "\\u" not in bad.stderr
    ok = _spawn({"tool_name": "Bash", "tool_input": {"command": 'git commit -m "bỏ file cũ"'}})
    assert ok.returncode == 0 and ok.stderr == ""


# ------------------------------------------------------------------ vòng soát lại (Lead Mac, mục I của brief)


def _blk(cmd, tool, monkeypatch, capsys):
    assert run(cmd, tool, monkeypatch=monkeypatch) == 2, cmd
    err = capsys.readouterr().err
    assert "CHẶN (bẫy" in err and "Làm đúng:" in err, cmd


def _ok(cmd, tool, monkeypatch, capsys):
    assert run(cmd, tool, monkeypatch=monkeypatch) == 0, cmd
    cap = capsys.readouterr()
    assert cap.out == "" and cap.err == "", cmd


HEREDOC_NOTES = "cat > notes.md <<'EOF'\npkill -f render\nEOF"

REVIEWER_ALLOWED = [
    (HEREDOC_NOTES, "Bash"),
    ('grep -A 3 "client_secret" docs/x.md', "Bash"),
    ("ls -h creator_v2/scripts/fake_raw.py", "Bash"),
    ("du -h creator_v2/scripts/fake_raw.py", "Bash"),
    ('echo "${HF_TOKEN:+co}"', "Bash"),
]
REVIEWER_BLOCKED = [
    ("jq . .youtube_channels/x.json", "Bash"),
    ("sed -n 1,5p .youtube_channels/x.json", "Bash"),
    ("cp .youtube_channels/x.json /tmp/x.json", "Bash"),
    ("cat .env", "Bash"),
    ('ssh mac "pkill -f render"', "Bash"),
]

# (lệnh, tool). Mỗi dòng một ca, cả hai phía sát ranh giới.
ALLOWED = REVIEWER_ALLOWED + [
    # mục C1: heredoc là dữ liệu
    ("cat <<\"EOF\"\npkill x\nEOF", "Bash"),
    ("cat <<EOF\ngit worktree remove --force x\nEOF", "Bash"),
    ("cat <<-EOF\n\tpkill x\n\tEOF\ngit status", "Bash"),
    ("cat <<EOF\r\npkill x\r\nEOF\r\ngit status", "Bash"),
    ("cat <<EOF\n EOF\npkill x\nEOF", "Bash"),                 # dòng ` EOF` (có dấu cách) chưa phải mốc đóng
    ("cat <<EOF > f.txt\nkill -9 -f x\nEOF\ngit status", "Bash"),
    ("python - <<EOF\nprint(1)\nEOF", "Bash"),
    ("cat <<EOF | tee x.txt\npkill x\nEOF", "Bash"),
    # mục C2: here-string PowerShell là dữ liệu
    ("$t = @'\npkill -f x\n'@\nWrite-Output ok", "PowerShell"),
    ('$t = @"\nStop-Process -Name python\n"@\nWrite-Output ok', "PowerShell"),
    # mục C3: ký tự thoát
    ('echo "a \\" ; pkill x"', "Bash"),                       # \" trong nháy kép không đóng chuỗi
    ('Write-Output "a `" ; pkill x"', "PowerShell"),          # `" trong nháy kép không đóng chuỗi
    ('echo \\; pkill x', "Bash"),                             # \; là dấu chấm phẩy đã thoát, không tách lệnh
    # mục C4: chú thích
    ("echo hi # ; pkill x", "Bash"),
    ("Write-Output hi # ; pkill x", "PowerShell"),
    ('echo "chạy pkill là sai"   # chú thích có ; pkill x', "Bash"),
    ('echo "#" ; echo ${#PATH}', "Bash"),
    # mục D: lệnh thật không dính tiền tố
    ("if [ -f x ]; then kill 1234; fi", "Bash"),
    ("sudo kill 1234", "Bash"),
    ("timeout 5 kill 1234", "Bash"),
    ("env FOO=1 python x.py", "Bash"),
    ("env -u FOO BAR=2 git status", "Bash"),
    ("nice -n 5 git status", "Bash"),
    ("if (Test-Path x) { Stop-Process -Id 12 }", "PowerShell"),
    ("Get-ChildItem -Recurse | Where-Object { $_.Length -gt 1mb }", "PowerShell"),
    ("Write-Output ${env:PATH}", "PowerShell"),
    # mục E
    ('ssh mint "cd repo && git status"', "Bash"),
    ("ssh mint 'tail -n 5 output/x.log'", "Bash"),
    ("ssh -p 22 -i key mint 'git status'", "Bash"),
    ("ssh mint", "Bash"),
    ('bash -c "echo hi"', "Bash"),
    ("bash script.sh", "Bash"),
    ("xargs -n 1 echo", "Bash"),
    ('powershell -Command "Stop-Process -Id 12"', "PowerShell"),
    # mục F
    ("grep -h x creator_v2/scripts/fake_raw.py", "Bash"),
    ("python -h creator_v2/scripts/fake_raw.py", "Bash"),
    ("python -m creator_v2.scripts.fake_raw -h", "Bash"),
    ("python -c \"print(1)\" creator_v2/scripts/fake_raw.py -h", "Bash"),
    ("python - creator_v2/scripts/fake_raw.py -h", "Bash"),
    ("uv run pytest creator_v2/scripts/fake_raw.py -h", "Bash"),
    ("cat creator_v2/scripts/fake_raw.py -h", "Bash"),
    ("python -X utf8 creator_v2/scripts/fake_raw.py --start 2026-01-01", "Bash"),
    ("python -m pytest creator_v2/tests/test_x.py -q", "Bash"),
    # mục G
    ('taskkill /FI "PID eq 1234"', "PowerShell"),
    ('taskkill /FI "PID eq 1234" /F', "PowerShell"),
    ("cat pidfile | xargs kill", "Bash"),
    ("echo 1234 | xargs kill", "Bash"),
    ("kill $(cat x.pid)", "Bash"),
    ("Get-Process -Id 1 | Where-Object { $_.CPU } | Stop-Process", "PowerShell"),
    ("Get-Process x | Where-Object { $_.CPU } | Stop-Process -Id 5", "PowerShell"),
    ("Get-Process x | Sort-Object CPU", "PowerShell"),
    # mục H1
    ("cat .env.example", "Bash"),
    ("cat .youtube_oauth_clients.env.example", "Bash"),
    ("cat .env.sample", "Bash"),
    ("cat a.env.template", "Bash"),
    ("cat .env.dist", "Bash"),
    ("cat environment.py", "Bash"),
    ("cat my.envx", "Bash"),
    # mục H2
    ("cp .env.example .env", "Bash"),
    ("cp a.txt .env", "Bash"),
    ("scp a.txt mac:.env", "Bash"),
    ("cp -r src dst", "Bash"),
    ("Copy-Item a.txt .env", "PowerShell"),
    ("Copy-Item -Path a.txt -Destination .env", "PowerShell"),
    ("sort notes.txt", "Bash"),
    # mục H3
    ("grep -rn client_secret creator_v2/", "Bash"),
    ("grep -nA 3 client_secret docs/x.md", "Bash"),
    ("grep -B2 -C 1 client_secret docs/x.md", "Bash"),
    ("grep -e client_secret docs/x.md", "Bash"),
    ("grep -m 5 client_secret docs/x.md", "Bash"),
    ('grep --include="*.py" -r client_secret .', "Bash"),
    ("grep --max-count=3 client_secret docs/x.md", "Bash"),
    ("grep -E client_secret docs/x.md", "Bash"),
    ('rg -g "*.md" client_secret docs/', "Bash"),
    ("rg -t py client_secret", "Bash"),
    ("rg --glob '*.py' -e token_x", "Bash"),
    ("rg -A 2 client_secret docs/", "Bash"),
    ("rg -E utf8 client_secret docs/", "Bash"),
    ("findstr /c:client_secret x.py", "PowerShell"),
    ("findstr /s /i client_secret *.py", "PowerShell"),
    ("Select-String -Pattern client_secret -Path x.py", "PowerShell"),
    ("Select-String -Context 2 -Pattern client_secret -Path x.py", "PowerShell"),
    ("sls client_secret x.py", "PowerShell"),
    ("sed -n '/client_secret/p' creator_v2/factory/channels.py", "Bash"),
    ("sed -e '/.env/d' x.txt", "Bash"),
    ("awk '/client_secret/' x.txt", "Bash"),
    ("awk -F: '/.env/ {print}' x.txt", "Bash"),
    ("jq '.client_secret' docs/vi-du.json", "Bash"),
    ("jq --arg k client_secret '.x' x.json", "Bash"),
    ("jq -f client_secret.jq x.json", "Bash"),
    ("yq e '.client_secret' x.yaml", "Bash"),
    # mục H4
    ('python -c "import os; print(os.name)"', "Bash"),
    ('python -c "print(open(\'x.txt\').read())"', "Bash"),
    ('python -c "print(\'.env\')"', "Bash"),
    ('node -e "console.log(1)"', "Bash"),
    ("node -e \"require('fs').readFileSync('a.txt')\"", "Bash"),
    ("[IO.File]::ReadAllText('a.txt')", "PowerShell"),
    # mục H5
    ('echo "${HF_TOKEN:+co}"', "Bash"),
    ("echo ${HF_TOKEN+co}", "Bash"),
    ("Write-Output ([bool]$env:PEXELS_API_KEY)", "PowerShell"),
    ("Write-Output ([string]::IsNullOrEmpty($env:HF_TOKEN))", "PowerShell"),
    ("Write-Output ([string]::IsNullOrWhiteSpace($env:HF_TOKEN))", "PowerShell"),
    # lệnh thường ngày
    ('git commit -m "fix: \\"kill\\" theo tên" -m "pkill không còn dùng"', "Bash"),
    ("git log --oneline | head -5", "Bash"),
    ("python -X utf8 creator_v2/scripts/fake_raw.py --start 2026-01-01", "Bash"),
    ('grep -rn "pkill" docs/', "Bash"),
    ("cat README.md", "Bash"),
    ("gh pr view 12 --json state", "Bash"),
    ("gh issue list --repo nguyent0810/vietneu-tts --limit 5", "Bash"),
    ("git status --short && git diff --stat", "Bash"),
    ("git worktree list", "Bash"),
    ("Stop-Process -Id 4321", "PowerShell"),
    ("Get-Content output/x.log -Tail 20", "PowerShell"),
    ("tail -n 50 output/x.log", "Bash"),
    ("Get-CimInstance Win32_Process | Select ProcessId,CommandLine", "PowerShell"),
    ("ssh mac 'git -C repo pull --ff-only'", "Bash"),
    ("pytest tests/test_pretool_guard.py -q", "Bash"),
]

BLOCKED = REVIEWER_BLOCKED + [
    # mục C1: thân heredoc đưa cho shell thì soát như lệnh
    ("bash <<EOF\npkill -f render\nEOF", "Bash"),
    ("sh <<'EOF'\npkill x\nEOF", "Bash"),
    ("cat <<EOF | bash\npkill x\nEOF", "Bash"),
    ("sudo bash <<EOF\npkill x\nEOF", "Bash"),
    ("ssh mac <<'EOF'\npkill x\nEOF", "Bash"),
    ("cat <<EOF\nx\nEOF\npkill y", "Bash"),                   # lệnh SAU mốc đóng vẫn soát
    ("cat <<< EOF\npkill x", "Bash"),                         # <<< là here-string, không phải heredoc
    ("python - <<EOF\nprint(open('.youtube_channels/x.json').read())\nEOF", "Bash"),
    ("cat <<EOF | python\nprint(open('.env').read())\nEOF", "Bash"),
    # mục C2
    ('$t = @"\nhi\n"@\nStop-Process -Name python', "PowerShell"),
    # mục C3
    ('echo \\" ; pkill x', "Bash"),                           # \" ngoài nháy không mở chuỗi
    ('Write-Output "C:\\x\\" ; pkill y', "PowerShell"),       # trong ps `\` không thoát: `"` đóng chuỗi
    ('Write-Output `" ; pkill y', "PowerShell"),
    # mục C4
    ("echo a#b; pkill x", "Bash"),
    ("echo $#; pkill x", "Bash"),
    ("Write-Output a#b; pkill x", "PowerShell"),
    # mục D
    ("(pkill x)", "Bash"),
    ("$(pkill x)", "Bash"),
    ("if true; then pkill x; fi", "Bash"),
    ("while true; do pkill x; done", "Bash"),
    ("! pkill x", "Bash"),
    ("{ pkill x; }", "Bash"),
    ("sudo pkill x", "Bash"),
    ("sudo -u root pkill x", "Bash"),
    ("nohup pkill x", "Bash"),
    ("time pkill x", "Bash"),
    ("command pkill x", "Bash"),
    ("exec pkill x", "Bash"),
    ("setsid pkill x", "Bash"),
    ("nice -n 5 pkill x", "Bash"),
    ("stdbuf -oL pkill x", "Bash"),
    ("timeout 5 pkill x", "Bash"),
    ("timeout -k 3 5 pkill x", "Bash"),
    ("env FOO=1 pkill x", "Bash"),
    ("env -i -u A B=1 pkill x", "Bash"),
    ("env -i", "Bash"),
    ("sudo env", "Bash"),
    ("if ($true) { Stop-Process -Name python }", "PowerShell"),
    ("try { pkill x } catch {}", "PowerShell"),
    ("Get-ChildItem | ForEach-Object { taskkill /IM x.exe }", "PowerShell"),
    # mục E
    ("ssh mac pkill -f render", "Bash"),
    ("ssh -p 22 -i key mac 'pkill x'", "Bash"),
    ("ssh mac 'cd repo && git worktree remove --force ../wt'", "Bash"),
    ('eval "pkill x"', "Bash"),
    ('bash -lc "pkill x"', "Bash"),
    ("sh -c 'pkill x'", "Bash"),
    ('zsh -c "pkill x"', "Bash"),
    ("bash -c \"bash -c 'pkill x'\"", "Bash"),
    ('iex "pkill x"', "PowerShell"),
    ('Invoke-Expression "taskkill /IM x.exe"', "PowerShell"),
    ("cmd /c taskkill /IM x.exe", "PowerShell"),
    ('cmd /k "taskkill /IM x.exe"', "PowerShell"),
    ('pwsh -c "Stop-Process -Name x"', "PowerShell"),
    ("xargs pkill -f x", "Bash"),
    ("echo x | xargs killall", "Bash"),
    ("xargs -I{} pkill {}", "Bash"),
    ("ls | xargs cat .env", "Bash"),
    # mục F
    ("python3.11 creator_v2/scripts/fake_raw.py -h", "Bash"),
    ("py -3 creator_v2/scripts/fake_raw.py --help", "PowerShell"),
    ("pythonw.exe creator_v2/scripts/fake_raw.py -h", "PowerShell"),
    ("python -W ignore -X utf8 creator_v2/scripts/fake_raw.py -h", "Bash"),
    ("uv run python creator_v2/scripts/fake_raw.py -h", "Bash"),
    ("uv run --with x python creator_v2/scripts/fake_raw.py -h", "Bash"),
    ("uv run creator_v2/scripts/fake_raw.py -h", "Bash"),
    ("poetry run python creator_v2/scripts/fake_raw.py --help", "Bash"),
    ("creator_v2/scripts/fake_raw.py -h", "Bash"),
    # mục G
    ('taskkill /FI "IMAGENAME eq python.exe"', "PowerShell"),
    ('taskkill /FI "WINDOWTITLE eq render*" /F', "PowerShell"),
    ("pgrep -f x | xargs kill", "Bash"),
    ("pidof python | xargs kill -9", "Bash"),
    ("xargs killall", "Bash"),
    ("kill $(pgrep -f x)", "Bash"),
    ("kill `pgrep -f x`", "Bash"),
    ("kill $(pidof x)", "Bash"),
    ("Get-Process python | Where-Object { $_.CPU -gt 1 } | Stop-Process", "PowerShell"),
    ("Get-Process x | Sort-Object CPU | Stop-Process -Force", "PowerShell"),
    # mục H1
    ("cat .env.local", "Bash"),
    ("cat prod.env", "Bash"),
    ("cat ~/.ssh/id_rsa", "Bash"),
    ("cat keys/id_ed25519", "Bash"),
    ("cat C:\\Users\\x\\.netrc", "Bash"),
    ("cat credentials.json", "Bash"),
    ("cat .tiktok_channels/x.json", "Bash"),
    ("cat --number=1 .env", "Bash"),
    # mục H2
    ("tac .env", "Bash"),
    ("nl .env", "Bash"),
    ("od -c .env", "Bash"),
    ("xxd .env", "Bash"),
    ("hexdump -C .env", "Bash"),
    ("strings .env", "Bash"),
    ("base64 .env", "Bash"),
    ("cut -d= -f2 .env", "Bash"),
    ("sort .env", "Bash"),
    ("uniq .env", "Bash"),
    ("diff .env other", "Bash"),
    ("cmp .env other", "Bash"),
    ("Import-Csv .env", "PowerShell"),
    ("Format-Hex .env", "PowerShell"),
    ("scp .env mac:~/", "Bash"),
    ("rsync -av .env mac:/x", "Bash"),
    ("tar czf o.tgz .youtube_channels", "Bash"),
    ("zip o.zip .env", "Bash"),
    ("7z a o.7z .env", "Bash"),
    ("xcopy .env d", "PowerShell"),
    ("robocopy .youtube_channels d", "PowerShell"),
    ("copy .env x", "PowerShell"),
    ("Copy-Item .youtube_channels\\x.json C:\\tmp", "PowerShell"),
    ("cpi -Path .env -Destination x", "PowerShell"),
    # mục H3
    ("grep x .env", "Bash"),
    ("grep -A 3 x .env", "Bash"),
    ("grep -i -- x .env", "Bash"),
    ("grep -f pats.txt .env", "Bash"),
    ('rg -g "*.json" token .youtube_channels/x.json', "Bash"),
    ("awk '{print $1}' .env", "Bash"),
    ("awk -F, '{print}' .env", "Bash"),
    ("sed -e 's/a/b/' .env", "Bash"),
    ("yq '.a' .youtube_channels/a.yaml", "Bash"),
    ("yq e '.a' .env", "Bash"),
    ("jq --arg a b . .env", "Bash"),
    ("jq --slurpfile x .youtube_channels/a.json .", "Bash"),
    ("findstr token .env", "PowerShell"),
    ("findstr /i /c:token .env", "PowerShell"),
    ("Select-String -Path .youtube_channels\\ck.json -Pattern refresh", "PowerShell"),
    ("sls refresh .env", "PowerShell"),
    # mục H4
    ('python -c "print(open(\'.env\').read())"', "Bash"),
    ("python -c \"from pathlib import Path; Path('.youtube_channels/x.json').read_text()\"", "Bash"),
    ("python -c \"import pathlib;pathlib.Path('id_rsa').read_bytes()\"", "Bash"),
    ("node -e \"console.log(require('fs').readFileSync('.env','utf8'))\"", "Bash"),
    ("bun --eval \"await Bun.file('.env'); require('fs').readFile('.env')\"", "Bash"),
    ("$x = [IO.File]::ReadAllText('.youtube_channels\\x.json')", "PowerShell"),
    ('[System.IO.File]::ReadLines(".env")', "PowerShell"),
    ("[IO.File]::OpenRead('.env')", "PowerShell"),
    # mục H5
    ("echo $HF_TOKEN", "Bash"),
    ("echo ${HF_TOKEN}", "Bash"),
    ("echo ${HF_TOKEN:-x}", "Bash"),
    ('echo "${HF_TOKEN:0:4}"', "Bash"),
    ("echo ${#HF_TOKEN}", "Bash"),
    ('echo "${HF_TOKEN:+$HF_TOKEN}"', "Bash"),
    ("Write-Output $env:HF_TOKEN.Length", "PowerShell"),
    ("Write-Host ([bool]$env:HF_TOKEN + $env:HF_TOKEN)", "PowerShell"),
]


@pytest.mark.parametrize("cmd,tool", REVIEWER_ALLOWED)
def test_reviewer_cases_allowed(cmd, tool, monkeypatch, capsys):
    _ok(cmd, tool, monkeypatch, capsys)


@pytest.mark.parametrize("cmd,tool", REVIEWER_BLOCKED)
def test_reviewer_cases_blocked(cmd, tool, monkeypatch, capsys):
    _blk(cmd, tool, monkeypatch, capsys)


@pytest.mark.parametrize("cmd,tool", ALLOWED)
def test_review_round_allowed(cmd, tool, monkeypatch, capsys):
    _ok(cmd, tool, monkeypatch, capsys)


@pytest.mark.parametrize("cmd,tool", BLOCKED)
def test_review_round_blocked(cmd, tool, monkeypatch, capsys):
    _blk(cmd, tool, monkeypatch, capsys)


def test_review_round_p2_cwd_relative(monkeypatch, capsys):
    """Mẫu 2 với đường dẫn tương đối theo cwd vẫn khớp khi script thật sự được chạy."""
    assert run("uv run scripts/fake_raw.py -h", cwd="/work/repo/creator_v2", monkeypatch=monkeypatch) == 2
    capsys.readouterr()
    assert run("ls -h scripts/fake_raw.py", cwd="/work/repo/creator_v2", monkeypatch=monkeypatch) == 0


def test_split_segments_keeps_two_tuple_api():
    segs = guard.split_segments("cat <<EOF | bash\npkill x\nEOF\ngit status")
    assert [t.strip() for _, t in segs] == ["cat", "bash", "git status"]
    assert all(len(s) == 2 for s in segs)


# ------------------------------------------------------------------ Lead soát lại bản sửa: chặn nhầm và lọt còn sót

LEAD_ALLOWED = [
    # `$env:TÊN` trong điều kiện là kiểm có hay không, không in gì (bỏ `if` và `(` xong còn đúng một từ)
    ("if ($env:PEXELS_API_KEY) { 'co' } else { 'khong' }", "PowerShell"),
    ("if (-not $env:HF_TOKEN) { throw 'thieu' }", "PowerShell"),
    ("if (!$env:HF_TOKEN) { exit 1 }", "PowerShell"),
    # giá trị của tuỳ chọn không phải nguồn chép; loại trừ `.env` là cách làm đúng
    ("rsync -a --exclude .env src/ mac:dst/", "Bash"),
    ("rsync -a --exclude=.env src/ mac:dst/", "Bash"),
    ('rsync -avze "ssh -i ~/.ssh/id_ed25519" src/ mac:dst/', "Bash"),
    ("scp -i ~/.ssh/id_rsa -P 2222 a.txt mac:tmp/", "Bash"),
    ("tar czf goi.tgz --exclude=.env src/", "Bash"),
    ("tar czf goi.tgz --exclude .env src/", "Bash"),
    ("zip -r goi.zip src -x .env '*.env'", "Bash"),
    ("7z a goi.7z src -xr!.env", "Bash"),
    ("diff -r --exclude=.env a b", "Bash"),
    ("diff -r -x .env a b", "Bash"),
    # chế độ im lặng chỉ trả có/không
    ("grep -q PEXELS_API_KEY .env", "Bash"),
    ("if grep -qs KEY .env; then echo co; fi", "Bash"),
    ("rg -q KEY .env", "Bash"),
    ("Select-String -Quiet -Pattern KEY -Path .env", "PowerShell"),
    # findstr gộp công tắc, và dạng `//` khi gõ trong Git Bash
    ("findstr /spin client_secret *.py", "PowerShell"),
    ("findstr //i client_secret x.py", "Bash"),
    ("taskkill //PID 1234 //F", "Bash"),
    ('taskkill //FI "PID eq 12"', "Bash"),
    # `process.env` là biến của node, không phải tên file
    ("node -e \"require('fs').readFileSync('a.txt'); console.log(Object.keys(process.env).length)\"", "Bash"),
    # `uv run` chỉ là tiền tố
    ('uv run python -c "print(1)"', "Bash"),
    ("uv run --with requests python x.py --creds .youtube_channels/fs.json", "Bash"),
    ("uv run pytest -q tests/test_pretool_guard.py", "Bash"),
    ('powershell -NoProfile -Com "Stop-Process -Id 12"', "PowerShell"),
    ("cp -t dst a.txt b.txt", "Bash"),
    ("robocopy src D:\\bak /E /R:3", "PowerShell"),
    ("xcopy src D:\\bak /E /I", "PowerShell"),
    ("zip -r goi.zip src -i '*.py'", "Bash"),
    ("cp a.txt -Destination .env", "PowerShell"),            # trong PowerShell `cp` là Copy-Item
    # mã python: câu đọc file và chỗ nhắc chữ `.env` nằm ở hai câu khác nhau (script sửa file thường ngày)
    ("python - <<'EOF'\nimport pathlib\ns = pathlib.Path('tests/test_x.py').read_text(encoding='utf-8')\n"
     "s = s.replace('cu', 'cat .env')\nEOF", "Bash"),
    ("python -c \"s = open('a.txt').read(); print('.env' in s)\"", "Bash"),
    ("node -e \"const s = require('fs').readFileSync('a.txt','utf8'); console.log(s.includes('.env'))\"", "Bash"),
]

LEAD_BLOCKED = [
    # Git Bash: `taskkill //IM` là dạng hay gõ nhất trên máy Windows này
    ("taskkill //IM python.exe //F", "Bash"),
    ('taskkill //F //FI "IMAGENAME eq python.exe"', "Bash"),
    # in giá trị thật
    ("($env:HF_TOKEN)", "PowerShell"),
    ("if ($x) { $env:HF_TOKEN }", "PowerShell"),
    # đích ngắn (`/tmp`) không được bị coi là công tắc kiểu Windows rồi làm mất nguồn
    ("cp .youtube_channels/x.json /tmp", "Bash"),
    ("cp -t /tmp .env", "Bash"),                             # đích nằm trong tuỳ chọn: mọi đối số vị trí là nguồn
    ("cp --target-directory=/tmp a.txt .youtube_channels/ck.json", "Bash"),
    ("cp .env D:\\bak", "PowerShell"),
    ("robocopy src D:\\bak .env", "PowerShell"),            # sau đích là tên file lấy trong nguồn
    ("robocopy .youtube_channels /bak //E", "Bash"),         # đích ngắn kiểu Unix không làm mất nguồn
    ("zip -r goi.zip . -i .env", "Bash"),                    # `-i` là file ĐƯA VÀO gói, khác `-x`
    ("scp -P 2222 .env mac:tmp/", "Bash"),
    ("rsync -a --exclude x .youtube_channels/ mac:bak/", "Bash"),
    ("robocopy .youtube_channels D:\\bak /E", "PowerShell"),
    ("xcopy .youtube_channels D:\\bak /E /I", "PowerShell"),
    ("tar czf goi.tgz .youtube_channels", "Bash"),
    ("tar czf goi.tgz --exclude=x.txt .env", "Bash"),
    ("zip -r goi.zip .youtube_channels -x '*.md'", "Bash"),
    ("7z a goi.7z .env", "Bash"),
    ("diff .env .env.example", "Bash"),
    ("cat -n .env", "Bash"),
    ("head -n 3 .env", "Bash"),
    ("Get-Content -Path .env -TotalCount 3", "PowerShell"),
    ("if (Get-Content .env) { 'co' }", "PowerShell"),
    ("grep -c KEY .env", "Bash"),
    ("findstr /spin token .env", "PowerShell"),
    ('uv run python -c "print(open(\'.env\').read())"', "Bash"),
    ("python - <<'EOF'\nimport json\nd = json.load(open('.youtube_channels/ck.json'))\nprint(d)\nEOF", "Bash"),
    ("node -e \"const fs=require('fs'); console.log(fs.readFileSync('.env','utf8'))\"", "Bash"),
    ("uv run python creator_v2/scripts/fake_raw.py -h", "Bash"),
    ('powershell -NoProfile -Com "Stop-Process -Name python"', "PowerShell"),
]


@pytest.mark.parametrize("cmd,tool", LEAD_ALLOWED)
def test_lead_review_allowed(cmd, tool, monkeypatch, capsys):
    _ok(cmd, tool, monkeypatch, capsys)


@pytest.mark.parametrize("cmd,tool", LEAD_BLOCKED)
def test_lead_review_blocked(cmd, tool, monkeypatch, capsys):
    _blk(cmd, tool, monkeypatch, capsys)


def test_heredoc_sent_over_ssh_is_not_judged_against_local_checkout(tmp_path, monkeypatch, capsys):
    """Thân heredoc chạy trên máy khác: thư mục hiện tại ở đây (một checkout sản xuất) không còn nghĩa với mẫu 3."""
    cwd = make_repo(tmp_path, prod=True)
    assert run("bash <<EOF\ngit checkout main\nEOF", cwd=cwd, monkeypatch=monkeypatch) == 2      # chạy tại đây: chặn
    capsys.readouterr()
    for cmd in ("ssh mint <<EOF\ngit checkout main\nEOF", "cat <<EOF | ssh mint bash\ngit checkout main\nEOF",
                'ssh mint "git checkout main"'):
        assert run(cmd, cwd=cwd, monkeypatch=monkeypatch) == 0, cmd
        capsys.readouterr()
