#!/usr/bin/env python3
"""Hook PreToolUse của Claude Code: chốt máy cho sáu bẫy đã gặp (#978). CHƯA NỐI.

Đọc một JSON trên stdin (`tool_name`, `tool_input.command`, `cwd`, ...). Chỉ soát lệnh
Bash và PowerShell. Cho qua: thoát 0, không in gì ra stdout. Chặn: thoát 2, lý do ở stderr
(Claude Code gửi nội dung đó cho Claude). Mọi lỗi của chính hook (JSON hỏng, thiếu trường,
ngoại lệ) thì MỞ: thoát 0 kèm một dòng cảnh báo ở stderr, không bao giờ chặn nhầm công việc.
Chữ Việt: stdin đọc dạng byte rồi giải mã UTF-8, stderr đặt UTF-8, nên chạy `python hook.py`
trên Windows (bảng mã cp1252) vẫn ra đúng chữ, không cần `-X utf8`.

Sáu mẫu (mỗi mẫu ứng với một điều đã cấm sẵn trong docs/ops/lead-runbook.md mục 4 và 7):
  1. `git worktree remove --force` / `-f`                          (bẫy 11, 32)
  2. `-h` / `--help` đứng SAU một script đọc `sys.argv` thô mà đoạn lệnh CHẠY (bẫy 12)
  3. `git checkout <nhánh>` / `-b` / `git switch` trong checkout sản xuất  (bẫy 13)
  4. `gh pr merge` cùng một chuỗi lệnh với `pytest`                (bẫy 14)
  5. dừng tiến trình theo mẫu tên rộng                              (bẫy 16)
  6. đọc nội dung credential hoặc in biến môi trường bí mật         (runbook mục 4)

Khớp HẸP, ưu tiên không chặn nhầm việc hợp lệ hơn bắt thêm dạng lọt. Đây là dây báo cho các
dạng viết quen thuộc, KHÔNG phải lớp bảo vệ credential đủ (xem "Giới hạn" trong README):
  * thân heredoc (`<<EOF`) và here-string PowerShell (`@' '@`) là dữ liệu, chỉ soát khi được
    đưa cho shell (`bash <<EOF`, `... | bash`) hoặc python; phần sau `#` là chú thích; ký tự
    thoát (`\\` của sh, dấu huyền của ps) không mở/đóng chuỗi;
  * tìm đúng lệnh thật sau `sudo`/`env`/`timeout`/`if`/`then`/`(`...; soát cả lệnh trong
    `bash -lc`, `ssh <máy> "..."`, `eval`, `xargs`;
  * mẫu 2 chỉ khi đoạn lệnh CHẠY script (`python x.py -h`), không phải `ls -h x.py`;
  * mẫu 6 chỉ soát đối số là FILE: mẫu/bộ lọc của grep, sed, awk, jq... không bị coi là file;
    `truyền đường dẫn credential làm đối số cho một script` và `.env.example` vẫn đi qua;
    `kill <pid>` và `Stop-Process -Id <số>` đi qua.
Chỉ thư viện chuẩn, không import mã repo. Cách nối và cách thử tay: .claude/hooks/README.md.
"""
from __future__ import annotations

import json
import os
import posixpath
import re
import sys
from pathlib import Path

HOOK_DIR = Path(__file__).resolve().parent
RAW_LIST = HOOK_DIR / "raw_argv_scripts.json"
PROD_MARKER = ".prod-checkout"
PROD_ENV = "CLAUDE_GUARD_PROD_CHECKOUTS"  # đường dẫn cách nhau bởi os.pathsep
MAX_DEPTH = 4  # độ sâu lồng tối đa của bash -c / ssh / eval / xargs

# Biến môi trường bí mật: in giá trị ra là lộ. Khớp theo tên.
SECRET_VAR_RE = re.compile(
    r"^(?:YT_CREDS_DIR|CREATOR_MEDIA_ROOT|[A-Z0-9_]*(?:API_KEY|_TOKEN|_SECRET|PASSWORD|WEBHOOK)[A-Z0-9_]*)$",
    re.IGNORECASE,
)
# Lệnh đọc: mọi đối số vị trí là file (tuỳ chọn thì không).
READ_ALL = {"cat", "type", "get-content", "gc", "less", "more", "head", "tail", "bat", "tac", "nl", "od", "xxd",
            "hexdump", "strings", "base64", "cut", "sort", "uniq", "diff", "cmp", "import-csv", "format-hex"}
# Lệnh chép ra ngoài: nguồn là mọi đối số vị trí trừ cái cuối (đích).
COPY_CMDS = {"cp", "copy", "copy-item", "cpi", "scp", "rsync", "xcopy", "robocopy"}
ARCHIVE_CMDS = {"tar", "zip", "7z"}
GREP_CMDS = {"grep", "egrep", "fgrep", "zgrep", "rg"}
PATTERN_FIRST = GREP_CMDS | {"findstr", "select-string", "sls", "sed", "awk", "gawk", "jq", "yq"}
READ_CMDS = READ_ALL | PATTERN_FIRST | COPY_CMDS | ARCHIVE_CMDS
PRINT_CMDS = {"echo", "write-output", "write-host", "printf", "print", "out-host"}
SH_CONSUMERS = {"bash", "sh", "zsh", "ssh"}
KEYWORDS = {"then", "do", "else", "elif", "if", "while", "until", "!", "{", "}", "("}
CRED_EXAMPLE_SUFFIXES = (".example", ".sample", ".template", ".dist")
PRIVATE_KEY_NAMES = {"id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", ".netrc", "credentials.json"}

PY_RE = re.compile(r"^(?:py|pythonw?(?:\d+(?:\.\d+)*)?)$")
RUN_TOOLS = {"uv", "poetry", "pipenv", "pdm", "hatch", "rye"}
RUN_VAL_OPTS = {"--with", "-w", "--python", "-p", "--project", "--directory", "--env-file", "--package", "--extra",
                "--group", "--with-requirements", "--with-editable", "--index", "--index-url"}
SSH_VAL_OPTS = {"-b", "-c", "-D", "-E", "-e", "-F", "-I", "-i", "-J", "-L", "-l", "-m", "-O", "-o", "-p", "-Q", "-R",
                "-S", "-W", "-w"}
XARGS_VAL_OPTS = {"-I", "-n", "-P", "-L", "-d", "-s", "-E", "-a"}


class Block(Exception):
    """Một mẫu khớp: mang số bẫy, lý do và lệnh đúng."""

    def __init__(self, trap: str, why: str, fix: str):
        super().__init__(why)
        self.trap, self.why, self.fix = trap, why, fix


# --------------------------------------------------------------------------- tách lệnh


class _Seg:
    """Một đoạn lệnh: dấu phân cách đứng trước, chữ, và các thân heredoc của đoạn này."""

    __slots__ = ("sep", "text", "heredocs")

    def __init__(self, sep: str, text: str, heredocs: list[str]):
        self.sep, self.text, self.heredocs = sep, text, heredocs


def _esc_char(shell: str) -> str:
    return {"sh": "\\", "ps": "`", "cmd": ""}.get(shell, "\\")


def _read_heredoc_bodies(cmd: str, i: int, pending: list) -> int:
    """Đọc thân các heredoc đang chờ, bắt đầu ở đầu dòng i. Trả về vị trí sau dòng mốc đóng."""
    n = len(cmd)
    for delim, strip_tabs, sink in pending:
        body: list[str] = []
        while i < n:
            eol = cmd.find("\n", i)
            line, nxt = (cmd[i:], n) if eol == -1 else (cmd[i:eol], eol + 1)
            line = line.rstrip("\r")
            probe = line.lstrip("\t") if strip_tabs else line
            i = nxt
            if probe == delim:
                break
            body.append(line)
        sink.append("\n".join(body))
    return i


def _lex(cmd: str, shell: str = "sh") -> list[_Seg]:
    """Tách chuỗi lệnh theo `&&`, `||`, `;`, `|`, `&`, xuống dòng (ngoài dấu nháy) và, với ps/cmd,
    theo `{` `}`. Bỏ chú thích, thân heredoc (sh) và here-string (ps). Giữ nguyên dấu nháy và
    ký tự thoát trong chữ của đoạn để `tokenize` xử lý tiếp."""
    ps = shell != "sh"
    esc = _esc_char(shell)
    out: list[_Seg] = []
    buf: list[str] = []
    cur_hd: list[str] = []
    pending: list[tuple[str, bool, list[str]]] = []
    sep_before = ""
    quote = ""
    i, n = 0, len(cmd)

    def flush(next_sep: str) -> None:
        nonlocal buf, cur_hd, sep_before
        out.append(_Seg(sep_before, "".join(buf), cur_hd))
        buf, cur_hd = [], []
        sep_before = next_sep

    while i < n:
        c = cmd[i]
        nxt = cmd[i + 1] if i + 1 < n else ""
        if quote:
            if quote == '"' and esc and c == esc and nxt:
                if esc == "`" or nxt in '"\\$`':
                    buf.append(c + nxt)
                    i += 2
                    continue
            buf.append(c)
            if c == quote:
                quote = ""
            i += 1
            continue
        if esc and c == esc and nxt:
            if nxt in "\r\n":  # nối dòng
                buf.append(" ")
                i += 3 if (nxt == "\r" and cmd[i + 2:i + 3] == "\n") else 2
            else:
                buf.append(c + nxt)
                i += 2
            continue
        if c in "'\"":
            quote = c
            buf.append(c)
            i += 1
            continue
        if ps and c == "@" and nxt in ("'", '"'):
            m = re.match(r"@(['\"])[ \t]*\r?\n", cmd[i:])
            if m:  # here-string: dữ liệu, thay bằng một chuỗi rỗng
                end = cmd.find("\n" + m.group(1) + "@", i + m.end() - 1)
                buf.append("''")
                i = n if end == -1 else end + 3
                continue
        if ps and c == "$" and nxt == "{":  # ${...} là biến, không tách
            j = cmd.find("}", i)
            if j != -1:
                buf.append(cmd[i:j + 1])
                i = j + 1
                continue
        if not ps and c == "<" and cmd[i:i + 2] == "<<":
            if cmd[i:i + 3] == "<<<":
                buf.append("<<<")
                i += 3
                continue
            j = i + 2
            strip_tabs = j < n and cmd[j] == "-"
            if strip_tabs:
                j += 1
            while j < n and cmd[j] in " \t":
                j += 1
            delim: list[str] = []
            while j < n and cmd[j] not in " \t\r\n;|&<>()":
                ch = cmd[j]
                if ch in "'\"":
                    k = cmd.find(ch, j + 1)
                    k = n if k == -1 else k
                    delim.append(cmd[j + 1:k])
                    j = k + 1
                elif ch == "\\" and j + 1 < n:
                    delim.append(cmd[j + 1])
                    j += 2
                else:
                    delim.append(ch)
                    j += 1
            if delim:
                pending.append(("".join(delim), strip_tabs, cur_hd))
                i = j
                continue
        if c == "#":
            last = buf[-1][-1] if buf else ""
            if not buf or last.isspace() or last in ";&|(":
                while i < n and cmd[i] not in "\r\n":
                    i += 1
                continue
        sep = ""
        if c in "\r\n":
            sep = "\n"
        elif c == ";":
            sep = ";"
        elif c == "|":
            sep = "||" if cmd[i:i + 2] == "||" else "|"
        elif c == "&":
            prev = cmd[i - 1] if i else ""
            if prev in "<>" or nxt == ">":  # 2>&1, &>
                buf.append(c)
                i += 1
                continue
            sep = "&&" if nxt == "&" else "&"
        elif ps and c in "{}":
            sep = c
        if sep:
            flush(sep)
            if sep == "\n":
                i += 2 if (c == "\r" and nxt == "\n") else 1
                if pending:
                    i = _read_heredoc_bodies(cmd, i, pending)
                    pending = []
            else:
                i += len(sep) if sep in ("&&", "||") else 1
            continue
        buf.append(c)
        i += 1
    flush("")
    return [s for s in out if s.text.strip()]


def split_segments(cmd: str, shell: str = "sh") -> list[tuple[str, str]]:
    """Trả về [(dấu phân cách đứng trước, đoạn lệnh)]."""
    return [(s.sep, s.text) for s in _lex(cmd, shell)]


_SH_DROP_ESC = set(" \t\"'\\$`;|&<>()#*?[]{}!~")


def tokenize(segment: str, shell: str = "sh") -> list[str]:
    """Tách theo khoảng trắng ngoài dấu nháy; bỏ dấu nháy bao quanh; xử lý ký tự thoát."""
    esc = _esc_char(shell)
    tokens: list[str] = []
    cur: list[str] = []
    quote = ""
    started = False
    i, n = 0, len(segment)
    while i < n:
        c = segment[i]
        nxt = segment[i + 1] if i + 1 < n else ""
        if quote:
            if c == quote:
                quote = ""
            elif quote == '"' and esc and c == esc and nxt and (esc == "`" or nxt in '"\\$`'):
                cur.append(nxt)
                i += 2
                continue
            else:
                cur.append(c)
            i += 1
            continue
        if esc and c == esc and nxt:
            if esc == "\\" and nxt not in _SH_DROP_ESC:
                cur.append(c)  # `C:\x`: giữ dấu `\` của đường dẫn Windows
            cur.append(nxt)
            started = True
            i += 2
            continue
        if c in "'\"":
            quote = c
            started = True
            i += 1
            continue
        if c.isspace():
            if cur or started:
                tokens.append("".join(cur))
            cur, started = [], False
            i += 1
            continue
        cur.append(c)
        i += 1
    if cur or started:
        tokens.append("".join(cur))
    return tokens


def base(tok: str) -> str:
    """Tên lệnh viết thường, không đường dẫn, không `.exe`."""
    name = tok.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


def strip_assignments(tokens: list[str]) -> list[str]:
    i = 0
    while i < len(tokens) and re.match(r"^[A-Za-z_]\w*=", tokens[i]):
        i += 1
    return tokens[i:]


def norm(p: str) -> str:
    return p.replace("\\", "/")


def _skip_opts(toks: list[str], i: int, val_opts: set[str]) -> int:
    """Bỏ các tuỳ chọn bắt đầu bằng `-` (tuỳ chọn trong val_opts nuốt thêm một giá trị)."""
    while i < len(toks) and toks[i].startswith("-") and toks[i] != "-":
        t = toks[i]
        if t == "--":
            return i + 1
        i += 2 if t in val_opts else 1
    return i


def unwrap(tokens: list[str]) -> list[str]:
    """Bỏ từ khoá, dấu nhóm, phép gán và lệnh tiền tố (sudo, env, timeout...) để ra lệnh thật.

    `env` không còn lệnh nào phía sau trả về ["env"] (in toàn bộ môi trường)."""
    toks = list(tokens)
    for _ in range(24):
        toks = strip_assignments(toks)
        if not toks:
            return toks
        t0 = toks[0]
        if t0.lower() in KEYWORDS:
            toks = toks[1:]
            continue
        m = re.match(r"^(?:\$\(|\(|`)+", t0)
        if m:
            rest = t0[m.end():]
            toks = ([rest] if rest else []) + toks[1:]
            continue
        name = base(t0)
        if name in ("nohup", "time", "exec", "setsid", "winpty", "builtin"):
            toks = toks[1:]
        elif name == "command":
            if len(toks) > 1 and toks[1] in ("-v", "-V"):
                return toks
            toks = toks[_skip_opts(toks, 1, set()):]
        elif name == "sudo":
            toks = toks[_skip_opts(toks, 1, {"-u", "-g", "-U", "-p", "-C"}):]
        elif name == "nice":
            i = 1
            if len(toks) > 1 and toks[1] == "-n":
                i = 3
            elif len(toks) > 1 and (re.fullmatch(r"-\d+", toks[1]) or toks[1].startswith("--adjustment")):
                i = 2
            toks = toks[i:]
        elif name == "stdbuf":
            toks = toks[_skip_opts(toks, 1, {"-i", "-o", "-e"}):]
        elif name == "timeout":
            i = _skip_opts(toks, 1, {"-k", "-s", "--kill-after", "--signal"})
            toks = toks[i + 1:]  # bỏ cả từ thời lượng
        elif name == "env":
            i = _skip_opts(toks, 1, {"-u", "-C", "-S"})
            while i < len(toks) and re.match(r"^[A-Za-z_]\w*=", toks[i]):
                i += 1
            if i >= len(toks):
                return ["env"]
            toks = toks[i:]
        elif name in RUN_TOOLS and len(toks) > 2 and toks[1] == "run":
            rest = toks[_skip_opts(toks, 2, RUN_VAL_OPTS):]   # `uv run [tuỳ chọn] python -c ...`: soát lệnh được chạy
            if not rest:
                return toks
            toks = rest
        else:
            return toks
    return toks


# --------------------------------------------------------------------------- mẫu 1, 3: git


def git_parts(tokens: list[str]) -> tuple[str, list[str], str | None] | None:
    """(lệnh con, đối số còn lại, đường dẫn -C) nếu đây là lệnh git."""
    if not tokens or base(tokens[0]) != "git":
        return None
    i, chdir = 1, None
    while i < len(tokens) and tokens[i].startswith("-"):
        if tokens[i] == "-C" and i + 1 < len(tokens):
            chdir = tokens[i + 1]
            i += 2
        elif tokens[i] == "-c":
            i += 2
        else:
            i += 1
    if i >= len(tokens):
        return None
    return tokens[i].lower(), tokens[i + 1:], chdir


def check_worktree_force(sub: str, rest: list[str]) -> None:
    if sub != "worktree" or not rest or rest[0].lower() != "remove":
        return
    flags = [t for t in rest[1:] if t.startswith("-")]
    if any(t == "--force" or re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", t) for t in flags):
        target = next((t for t in rest[1:] if not t.startswith("-")), "<worktree>")
        raise Block(
            "11, 32",
            "`git worktree remove --force` đi qua junction và xoá dữ liệu thật (bộ nhớ đệm Short, output/long/*).",
            "Liệt junction trước: `Get-ChildItem -LiteralPath " + target + " -Recurse -Force -Attributes ReparsePoint`; "
            "rồi dùng `python tools/ops/worktree_gc.py` (chạy từ creator_v2/, mặc định chỉ liệt kê; "
            "`--apply --only <worktree>` tháo từng junction rồi gỡ không ép).",
        )


def find_toplevel(start: str) -> Path | None:
    """Thư mục gần nhất (đi lên từ start) có `.git` (thư mục hoặc file của worktree)."""
    try:
        p = Path(start).resolve()
    except Exception:
        return None
    for d in [p, *p.parents]:
        if (d / ".git").exists():
            return d
    return None


def is_prod_checkout(cwd: str) -> bool:
    """Có dấu `.prod-checkout` ở gốc repo của cwd, hoặc gốc đó nằm trong biến môi trường.

    Worktree lồng bên trong checkout sản xuất có `.git` riêng nên dừng ở nó, không bị tính nhầm."""
    if not cwd:
        return False
    top = find_toplevel(cwd)
    if top is not None and (top / PROD_MARKER).exists():
        return True
    listed = [x for x in os.environ.get(PROD_ENV, "").split(os.pathsep) if x.strip()]
    if not listed:
        return False
    here = top if top is not None else Path(cwd)
    for entry in listed:
        try:
            if here.resolve() == Path(entry).resolve():
                return True
        except Exception:
            continue
    return False


def check_branch_switch(sub: str, rest: list[str], cwd: str) -> None:
    if sub not in ("checkout", "switch"):
        return
    if not is_prod_checkout(cwd):
        return
    if sub == "checkout":
        if "--" in rest:  # khôi phục file: `checkout -- f`, `checkout <commit> -- f`
            return
        creates = any(t in ("-b", "-B") for t in rest)
        positional = [t for t in rest if not t.startswith("-") or t == "-"]
        if not creates:
            if not positional:
                return
            # `git checkout <đường dẫn có thật>` là khôi phục file, không phải đổi nhánh
            if all(os.path.exists(os.path.join(cwd, t)) for t in positional):
                return
    raise Block(
        "13",
        "đổi nhánh trong checkout sản xuất làm biến mất file của topic đang dựng và agent đang đọc.",
        "Tạo worktree riêng: `git worktree add ../wt-<tên> -b <nhánh> origin/main`, rồi làm việc ở đó. "
        "Khôi phục một file thì dùng `git checkout -- <file>`.",
    )


# --------------------------------------------------------------------------- mẫu 2: -h trên script thô


def load_raw_list() -> list[str]:
    data = json.loads(RAW_LIST.read_text(encoding="utf-8"))
    return [norm(x) for x in data.get("scripts", [])]


def script_matches(entry: str, token: str, cwd: str) -> bool:
    t = norm(token)
    if t.startswith("./"):
        t = t[2:]
    absolute = t.startswith("/") or re.match(r"^[A-Za-z]:/", t) is not None
    if absolute:
        full = posixpath.normpath(t)
    elif cwd:
        full = posixpath.normpath(norm(cwd) + "/" + t)
    else:
        full = ""
    if full and (full == entry or full.endswith("/" + entry)):
        return True
    return "/" in t and not absolute and (entry == t or entry.endswith("/" + posixpath.normpath(t)))


def is_py_runner(name: str) -> bool:
    return bool(PY_RE.match(name))


def _py_run(tokens: list[str], i: int) -> tuple[str, list[str]] | None:
    """Sau trình chạy python: bỏ tuỳ chọn của trình thông dịch, gặp -c/-m/- thì không phải chạy script."""
    while i < len(tokens):
        t = tokens[i]
        if t in ("-c", "-m", "-"):
            return None
        if t.startswith("-"):
            i += 2 if t in ("-X", "-W") else 1
            continue
        return (t, tokens[i + 1:]) if t.lower().endswith(".py") else None
    return None


def script_target(tokens: list[str]) -> tuple[str, list[str]] | None:
    """(script, đối số đứng sau script) nếu đoạn lệnh CHẠY một file .py; không thì None."""
    if not tokens:
        return None
    if tokens[0].lower().endswith(".py"):
        return tokens[0], tokens[1:]
    name = base(tokens[0])
    if is_py_runner(name):
        return _py_run(tokens, 1)
    if name in RUN_TOOLS and "run" in tokens:
        j = _skip_opts(tokens, tokens.index("run") + 1, RUN_VAL_OPTS)
        if j >= len(tokens):
            return None
        t = tokens[j]
        if is_py_runner(base(t)):
            return _py_run(tokens, j + 1)
        if t.lower().endswith(".py"):
            return t, tokens[j + 1:]
    return None


def check_raw_help(tokens: list[str], cwd: str) -> None:
    target = script_target(tokens)
    if target is None:
        return
    script, after = target
    if not any(t in ("-h", "--help") for t in after):
        return
    try:
        entries = load_raw_list()
    except Exception as exc:  # thiếu hoặc hỏng danh sách: bỏ riêng mẫu này, các mẫu khác vẫn soát
        print(f"pretool_guard: bỏ qua mẫu -h (không đọc được {RAW_LIST.name}: {type(exc).__name__}).", file=sys.stderr)
        return
    for entry in entries:
        if script_matches(entry, script, cwd):
            raise Block(
                "12",
                "script này đọc `sys.argv` thô, `-h`/`--help` KHÔNG in hướng dẫn mà chạy thật (đã từng ghi 7 mục vào hàng đợi thật).",
                "Đọc docstring ở đầu file " + entry + " (ví dụ `sed -n 1,40p " + entry + "`), không gọi `-h`.",
            )


# --------------------------------------------------------------------------- mẫu 4: merge cùng pytest


def has_pytest(tokens: list[str]) -> bool:
    for i, t in enumerate(tokens):
        if base(t) in ("pytest", "py.test") and (i == 0 or tokens[i - 1] in ("-m", "run", "exec")):
            return True
    return False


def is_gh_merge(tokens: list[str]) -> bool:
    if not tokens or base(tokens[0]) != "gh":
        return False
    words = [t.lower() for t in tokens[1:] if not t.startswith("-")]
    return words[:2] == ["pr", "merge"]


# --------------------------------------------------------------------------- mẫu 5: dừng theo tên

KILL_FIX = ("Job runner: `python tools/runners/jobs.py stop <tên job>` (khớp đúng tên, dừng runner trước rồi tới tiến trình con). "
            "Tiến trình khác: liệt trước (`Get-CimInstance Win32_Process | Select ProcessId,CommandLine`), "
            "rồi dừng theo PID bằng `Stop-Process -Id <PID>` hoặc `kill <pid>`.")
KILL_WHY = "dừng theo mẫu tên rộng đã giết nhầm cả chuỗi giọng của job khác."


def _is_id(t: str) -> bool:
    return t.startswith("-i") and ("-id".startswith(t) or "-inputobject".startswith(t))


def check_kill_by_name(tokens: list[str], sep_before: str, chain: list[list[str]]) -> None:
    """chain: các đoạn đứng trước trong cùng ống `|` (kể cả đoạn giữa, như Where-Object)."""
    if not tokens:
        return
    name = base(tokens[0])
    low = [t.lower() for t in tokens[1:]]
    if name == "taskkill":
        low = [re.sub(r"^/{2,}", "/", t) for t in low]   # Git Bash: `taskkill //IM x //F` (hai dấu `/` để MSYS không đổi thành đường dẫn)
        has_pid = any(t in ("/pid", "-pid") for t in low)
        if any(t in ("/im", "-im") for t in low) and not has_pid:
            raise Block("16", KILL_WHY, KILL_FIX)
        filters = [low[i + 1] for i, t in enumerate(low[:-1]) if t in ("/fi", "-fi")]
        if filters and not has_pid and not any(f.strip().startswith("pid") for f in filters):
            raise Block("16", KILL_WHY, KILL_FIX)
    elif name in ("pkill", "killall"):
        raise Block("16", KILL_WHY, KILL_FIX)
    elif name in ("stop-process", "spps", "kill"):
        if name == "kill" and re.search(r"(?:\$\(|`)\s*(?:pgrep|pidof)\b", " ".join(tokens[1:])):
            raise Block("16", KILL_WHY, KILL_FIX)
        # `kill -n <số tín hiệu> <pid>` của bash là theo PID: với `kill`, chỉ tính `-na`, `-nam`, `-name`
        shortest = 3 if name == "kill" else 2
        by_name = any(len(t) >= shortest and t.startswith("-n") and "-name".startswith(t) for t in low)
        has_id = any(_is_id(t) for t in low)
        gets = [m for m in chain if m and base(m[0]) in ("get-process", "gps", "ps")]
        piped_from_get = sep_before == "|" and bool(gets)
        prev_by_id = any(_is_id(t.lower()) for m in gets for t in m[1:])  # `Get-Process -Id 123 | Stop-Process` là theo PID
        if by_name or (piped_from_get and not has_id and not prev_by_id):
            raise Block("16", KILL_WHY, KILL_FIX)


# --------------------------------------------------------------------------- mẫu 6: credential


def mentions_credentials(tok: str) -> bool:
    t = norm(tok).lower().rstrip(")}],;'\"")              # `(Get-Content .env)`: dấu đóng dính sau tên file
    name = re.split(r"[/=@:]", t)[-1]
    if name.endswith(CRED_EXAMPLE_SUFFIXES):
        return False  # `.env.example` và bản mẫu công khai không bao giờ tính
    if name in ("process.env", "import.meta.env"):
        return False  # biến của node trong mã, không phải tên file
    if ".youtube_channels" in t or ".tiktok_channels" in t or "client_secret" in t or "yt_creds_dir" in t:
        return True
    if name == ".env" or name.startswith(".env.") or name.endswith(".env") or name in PRIVATE_KEY_NAMES:
        return True
    return bool(re.search(r"(?:^|/)token[^/]*\.json$", t) and ("cred" in t or "secret" in t))


def code_mentions_credentials(code: str) -> bool:
    """Mã (python, node, ps) có nhắc đường dẫn credential: soát từng mảnh giống đường dẫn."""
    return any(mentions_credentials(p) for p in re.findall(r"[^\s'\"()\[\],;]+", code))


def _stmt_reads_credentials(code: str, calls: tuple[str, ...]) -> bool:
    """Một CÂU LỆNH (một dòng, hoặc đoạn giữa hai dấu `;`) vừa có lời gọi đọc file vừa nhắc đường dẫn credential.

    Xét từng câu chứ không xét cả đoạn mã: script sửa file bằng heredoc thường đọc file A ở dòng này và chỉ NHẮC chữ
    `.env` trong một chuỗi ở dòng khác; xét cả đoạn sẽ chặn nhầm việc đó."""
    for stmt in re.split(r"[;\r\n]+", code):
        low = stmt.lower()
        if any(c in low for c in calls) and code_mentions_credentials(stmt):
            return True
    return False


def code_reads_credentials(code: str) -> bool:
    return _stmt_reads_credentials(code, ("open(", "read_text", "read_bytes"))


_NAMES_RE = re.compile(r"\$\{?env:([A-Za-z_]\w*)|\$\{[#!]?([A-Za-z_]\w*)|\$([A-Za-z_]\w*)|%([A-Za-z_]\w*)%")
_SAFE_FORMS = [
    (re.compile(r"\$\{\s*[A-Za-z_]\w*\s*:?\+([^}]*)\}"), r"\1"),                  # ${TÊN:+chữ}, ${TÊN+chữ}
    (re.compile(r"\[bool\]\s*\$\{?env:\w+\}?", re.IGNORECASE), ""),                # [bool]$env:TÊN
    (re.compile(r"\[string\]::IsNullOr(?:Empty|WhiteSpace)\(\s*\$\{?env:\w+\}?\s*\)", re.IGNORECASE), ""),
]


def secret_vars_in(text: str) -> list[str]:
    for rx, rep in _SAFE_FORMS:
        text = rx.sub(rep, text)
    flat = [a or b or c or d for a, b, c, d in _NAMES_RE.findall(text)]
    return [n for n in flat if SECRET_VAR_RE.match(n)]


def _scan_operands(args: list[str], *, val: set[str] = frozenset(), val_short: str = "", pat: set[str] = frozenset(),
                   pat_short: str = "", two: set[str] = frozenset(), two_file: set[str] = frozenset(),
                   path_opts: set[str] = frozenset(), ci: bool = False) -> tuple[list[str], bool, list[str]]:
    """Tách đối số của lệnh kiểu `lệnh [tuỳ chọn] <mẫu> [file...]`.

    Trả về (đối số vị trí, đã có mẫu qua tuỳ chọn, file lấy từ tuỳ chọn). Giá trị của tuỳ chọn không bao giờ
    vào danh sách vị trí (đó là lỗi cũ: `grep -A 3 x f` coi `3` là mẫu)."""
    pos: list[str] = []
    extra: list[str] = []
    has_pat = False
    end = False
    i = 0
    while i < len(args):
        t = args[i]
        key = t.lower() if ci else t
        if end or not t.startswith("-") or t == "-":
            pos.append(t)
            i += 1
            continue
        if t == "--":
            end = True
            i += 1
            continue
        name = key.split("=", 1)[0] if key.startswith("--") else key
        if name in path_opts:
            if "=" in key and key.startswith("--"):
                extra.append(t.split("=", 1)[1])
                i += 1
            else:
                if i + 1 < len(args):
                    extra.append(args[i + 1])
                i += 2
            continue
        if name in pat:
            has_pat = True
            i += 1 if ("=" in key and key.startswith("--")) else 2
            continue
        if name in two or name in two_file:
            if name in two_file and i + 2 < len(args):
                extra.append(args[i + 2])
            i += 3
            continue
        if name in val:
            i += 1 if ("=" in key and key.startswith("--")) else 2
            continue
        if not ci and re.fullmatch(r"-[A-Za-z]+", t):  # cụm tuỳ chọn ngắn: giá trị theo sau chữ cuối
            if t[-1] in pat_short:
                has_pat = True
                i += 2
                continue
            if t[-1] in val_short:
                i += 2
                continue
        i += 1
    return pos, has_pat, extra


_GREP_VAL = {"-A", "-B", "-C", "-m", "-d", "-D", "--max-count", "--context", "--after-context", "--before-context",
             "--include", "--exclude", "--exclude-dir", "--exclude-from", "--label", "--color", "--colour",
             "--binary-files"}
_RG_VAL = _GREP_VAL | {"-g", "--glob", "--iglob", "-t", "--type", "-T", "--type-not", "-j", "--threads", "-M",
                       "--max-columns", "--max-depth", "--max-filesize", "-E", "--encoding", "--sort", "--sortr",
                       "-r", "--replace", "--pre", "--pre-glob", "--engine", "--colors", "--ignore-file",
                       "--type-add"}
_JQ_ARGS = dict(pat={"-f", "--from-file"}, pat_short="f", val={"--indent", "-L"},
                two={"--arg", "--argjson"}, two_file={"--slurpfile", "--rawfile"})
_SCP_VAL = {"-c", "-F", "-i", "-J", "-l", "-o", "-P", "-S", "-D", "-X"}
_RSYNC_VAL = {"-e", "--rsh", "--rsync-path", "-f", "--filter", "--exclude", "--include", "--exclude-from", "--include-from",
              "--files-from", "--log-file", "--log-file-format", "--password-file", "--bwlimit", "--timeout", "--contimeout",
              "--port", "--address", "--partial-dir", "--temp-dir", "-T", "--compare-dest", "--copy-dest", "--link-dest",
              "--chmod", "--chown", "--usermap", "--groupmap", "--out-format", "--backup-dir", "--suffix", "-B",
              "--block-size", "--max-size", "--min-size", "--max-delete", "--modify-window", "--iconv", "--info",
              "--debug", "-M", "--remote-option", "--skip-compress", "--compress-level"}
_CP_VAL = {"-S", "--suffix", "-t", "--target-directory"}
_TAR_VAL = {"--exclude", "-X", "--exclude-from", "-C", "--directory", "-T", "--files-from", "--transform", "--xform"}
_DIFF_VAL = {"-x", "--exclude", "-X", "--exclude-from", "-I", "--ignore-matching-lines", "-L", "--label", "-U", "--unified",
             "-C", "--context", "-W", "--width", "-F", "--show-function-line"}


def _pattern_cmd_operands(name: str, args: list[str]) -> list[str]:
    """File thật trong đối số của lệnh có đối số đầu là mẫu/script/bộ lọc."""
    # Chế độ im lặng không in nội dung, chỉ trả có/không: đúng kiểu kiểm "có hay không" mà hook khuyên dùng.
    if name in GREP_CMDS and any(t in ("--quiet", "--silent") or re.fullmatch(r"-[A-Za-z]*q[A-Za-z]*", t) for t in args):
        return []
    if name in ("select-string", "sls") and any(len(t) >= 2 and "-quiet".startswith(t.lower()) for t in args):
        return []
    if name in ("grep", "egrep", "fgrep", "zgrep"):
        pos, has_pat, extra = _scan_operands(args, val=_GREP_VAL, val_short="ABCmdD",
                                             pat={"-e", "--regexp", "-f", "--file"}, pat_short="ef")
    elif name == "rg":
        pos, has_pat, extra = _scan_operands(args, val=_RG_VAL, val_short="ABCmdDgtTjMEr",
                                             pat={"-e", "--regexp", "-f", "--file"}, pat_short="ef")
    elif name == "findstr":
        pos, has_pat, extra = [], False, []
        for t in args:
            if re.fullmatch(r"/{1,2}[A-Za-z]+(?::.*)?", t):      # `/s`, `/spin`, `/c:"chuỗi"`; `//i` khi gõ trong Git Bash
                has_pat = has_pat or t.lower().lstrip("/").startswith(("c:", "g:"))
            else:
                pos.append(t)
    elif name in ("select-string", "sls"):
        pos, has_pat, extra = _scan_operands(
            args, val={"-context", "-encoding", "-include", "-exclude", "-culture"}, pat={"-pattern"},
            path_opts={"-path", "-literalpath"}, ci=True)
    elif name == "sed":
        pos, has_pat, extra = _scan_operands(args, val={"-l", "--line-length"}, val_short="l",
                                             pat={"-e", "--expression", "-f", "--file"}, pat_short="ef")
    elif name in ("awk", "gawk"):
        pos, has_pat, extra = _scan_operands(args, val={"-F", "-v", "--field-separator", "--assign"}, val_short="Fv",
                                             pat={"-f", "--file"}, pat_short="f")
    else:  # jq, yq
        pos, has_pat, extra = _scan_operands(args, **_JQ_ARGS)
        if name == "yq" and pos and pos[0] in ("e", "eval", "eval-all", "ea"):
            pos = pos[1:]
    return extra + (pos if has_pat else pos[1:])


def _copy_operands(name: str, args: list[str], shell: str) -> list[str]:
    """Nguồn của lệnh chép: mọi đối số vị trí trừ cái cuối (đích)."""
    if name in ("copy-item", "cpi") or (name in ("copy", "cp") and shell != "sh"):   # trong PowerShell `cp` là Copy-Item
        pos, dest_given, srcs = [], False, []
        i = 0
        while i < len(args):
            t, low = args[i], args[i].lower()
            if low in ("-destination", "-dest"):
                dest_given = True
                i += 2
            elif low in ("-path", "-literalpath"):
                if i + 1 < len(args):
                    srcs.append(args[i + 1])
                i += 2
            elif t.startswith("-"):
                i += 1
            else:
                pos.append(t)
                i += 1
        return srcs + (pos if dest_given else pos[:-1])
    if name in ("xcopy", "robocopy", "copy"):   # công tắc kiểu Windows (`/E`, `/MIR`, `/R:3`; Git Bash: `//E`) không phải đường dẫn
        pos = [t for t in args if not t.startswith("-") and not re.fullmatch(r"/{1,2}[A-Za-z?]{1,8}(?::.*)?", t)]
        if name == "robocopy":
            return pos[:1] + pos[2:]   # robocopy <nguồn> <đích> [file...]: sau đích là tên file lấy trong nguồn
        if name == "xcopy":
            return pos[:1]             # xcopy <nguồn> [đích]
        return pos[:-1]
    # cp/scp/rsync: giá trị của tuỳ chọn không phải nguồn (`rsync --exclude .env`, `scp -i ~/.ssh/id_rsa` đi qua)
    val, short = {"scp": (_SCP_VAL, "cFiJloPSDX"), "rsync": (_RSYNC_VAL, "eTfBM")}.get(name, (_CP_VAL, "St"))
    pos = _scan_operands(args, val=val, val_short=short)[0]
    if name == "cp" and any(t == "--target-directory" or t.startswith("--target-directory=")
                            or re.fullmatch(r"-[A-Za-z]*t", t) for t in args):
        return pos   # `cp -t ĐÍCH nguồn...`: đích nằm trong tuỳ chọn, mọi đối số vị trí đều là nguồn
    return pos[:-1]


def _archive_operands(name: str, args: list[str]) -> list[str]:
    """File đưa vào gói: bỏ tuỳ chọn và mẫu LOẠI TRỪ (`tar --exclude=.env`, `zip -x .env` là cách làm đúng)."""
    out: list[str] = []
    listing = False
    i = 0
    while i < len(args):
        t = args[i]
        if t.startswith("-") and t != "-":
            listing = name == "zip" and t in ("-x", "--exclude")   # sau `-i` là file ĐƯA VÀO gói: vẫn soát
            i += 2 if (name == "tar" and t in _TAR_VAL) else 1
            continue
        if not listing:
            out.append(t)
        i += 1
    return out


def file_operands(name: str, args: list[str], shell: str = "sh") -> list[str]:
    if name in ("diff", "cmp"):
        return _scan_operands(args, val=_DIFF_VAL, val_short="xXILUCWF")[0]
    if name in READ_ALL:
        return [t for t in args if not t.startswith("-") or t == "-"]   # file là đối số vị trí; tuỳ chọn không phải file
    if name in ARCHIVE_CMDS:
        return _archive_operands(name, args)
    if name in COPY_CMDS:
        return _copy_operands(name, args, shell)
    if name in PATTERN_FIRST:
        return _pattern_cmd_operands(name, args)
    return []


CRED_FIX = ("Chỉ kiểm có hay không, không in nội dung: ví dụ `Test-Path <đường dẫn>` hoặc "
            "`python -c \"import os;print(bool(os.environ.get('TÊN_BIẾN')))\"`. "
            "Truyền đường dẫn credential làm đối số cho script thì vẫn chạy bình thường.")


def _deny_read(why: str = "đọc nội dung file credential bị cấm (Lead và thợ không đọc thư mục credentials).") -> Block:
    return Block("runbook mục 4", why, CRED_FIX)


def check_code_exec(name: str, args: list[str], tokens: list[str], shell: str) -> None:
    """Mã chạy tại chỗ: python -c, node -e, và [IO.File]:: của PowerShell."""
    if is_py_runner(name) and "-c" in args:
        j = args.index("-c")
        if code_reads_credentials(args[j + 1] if j + 1 < len(args) else ""):
            raise _deny_read("đọc nội dung file credential bị cấm.")
    if name in ("node", "nodejs", "bun", "deno"):
        for flag in ("-e", "-p", "--eval", "--print"):
            if flag in args and args.index(flag) + 1 < len(args):
                if _stmt_reads_credentials(args[args.index(flag) + 1], ("readfile",)):
                    raise _deny_read("đọc nội dung file credential bị cấm.")
    if shell != "sh":
        joined = " ".join(tokens)
        if re.search(r"(?i)\[(?:system\.)?io\.file\]::\s*(?:readall|readlines|openread)", joined) \
                and code_mentions_credentials(joined):
            raise _deny_read("đọc nội dung file credential bị cấm.")


def check_credentials(tokens: list[str], shell: str = "sh", bare: bool = False) -> None:
    """bare: cả đoạn lệnh GỐC (trước khi bỏ từ khoá, dấu nhóm) chỉ có một từ."""
    if not tokens:
        return
    name = base(tokens[0])
    args = tokens[1:]
    if any(mentions_credentials(t) for t in file_operands(name, args, shell)):
        raise _deny_read()
    check_code_exec(name, args, tokens, shell)
    # in biến bí mật
    if name in PRINT_CMDS and secret_vars_in(" ".join(args)):
        raise Block("runbook mục 4", "in giá trị biến môi trường bí mật bị cấm.", CRED_FIX)
    if name in ("printenv", "env") and not args:
        raise Block("runbook mục 4", "in toàn bộ biến môi trường sẽ lộ biến bí mật.", CRED_FIX)
    if name == "printenv" and any(SECRET_VAR_RE.match(t) for t in args):
        raise Block("runbook mục 4", "in giá trị biến môi trường bí mật bị cấm.", CRED_FIX)
    if name == "set" and not args:
        raise Block("runbook mục 4", "`set` đứng một mình in toàn bộ biến môi trường.", CRED_FIX)
    if name in ("get-childitem", "gci", "ls", "dir", "get-item", "gi"):
        for t in args:
            m = re.fullmatch(r"(?i)env:(?:[\\/]?\*?|([A-Za-z_]\w*))", t)
            if m and (not m.group(1) or SECRET_VAR_RE.match(m.group(1))):
                raise Block("runbook mục 4", "liệt biến môi trường (`env:`) sẽ in biến bí mật.", CRED_FIX)
    # `$env:TÊN` đứng một mình là in giá trị. Chỉ tính khi cả đoạn GỐC là một từ: điều kiện `if ($env:TÊN) {...}` sau khi
    # bỏ `if` và `(` cũng còn đúng một từ, nhưng đó là phép kiểm có hay không, không in gì.
    if bare and len(tokens) == 1 and tokens[0].lower().startswith("$env:") and secret_vars_in(tokens[0]):
        raise Block("runbook mục 4", "in giá trị biến môi trường bí mật bị cấm.", CRED_FIX)


# --------------------------------------------------------------------------- lệnh gián tiếp


def indirect_command(name: str, tokens: list[str]) -> tuple[str, str, bool] | None:
    """Lệnh bọc một chuỗi lệnh khác: (chuỗi lệnh, loại shell, cwd còn biết không)."""
    args = tokens[1:]
    low = [t.lower() for t in args]
    if name in ("bash", "sh", "zsh", "dash", "ksh"):
        i = 0
        while i < len(args) and args[i].startswith("-"):
            if re.fullmatch(r"-[A-Za-z]*c", args[i]) and i + 1 < len(args):
                return args[i + 1], "sh", True
            i += 2 if args[i] in ("-o", "-O") else 1
        return None
    if name in ("powershell", "pwsh"):
        for j, t in enumerate(low):   # `-Command` nhận mọi dạng viết tắt: -c, -co, -com...
            if (t == "/c" or t == "-commandwithargs" or (len(t) >= 2 and "-command".startswith(t))) and j + 1 < len(args):
                return " ".join(args[j + 1:]), "ps", True
        return None
    if name == "cmd":
        for flag in ("/c", "/k"):
            if flag in low and low.index(flag) + 1 < len(args):
                return " ".join(args[low.index(flag) + 1:]), "cmd", True
        return None
    if name == "ssh":
        i = 0
        while i < len(args) and args[i].startswith("-"):
            if args[i] == "--":
                i += 1
                break
            i += 2 if args[i] in SSH_VAL_OPTS else 1
        rest = args[i + 1:]  # args[i] là máy
        return (" ".join(rest), "sh", False) if rest else None
    if name == "eval" and args:
        return " ".join(args), "sh", True
    if name in ("invoke-expression", "iex") and args:
        return " ".join(args), "ps", True
    return None


def xargs_inner(tokens: list[str]) -> list[str]:
    i = _skip_opts(tokens, 1, XARGS_VAL_OPTS)
    return unwrap(tokens[i:])


# --------------------------------------------------------------------------- điều phối


def pipe_chain(parsed: list[tuple[str, list[str]]], idx: int) -> list[list[str]]:
    """Các đoạn đứng trước idx trong cùng một ống `|`, bước qua thân khối `{ ... }` của PowerShell."""
    out: list[list[str]] = []
    i = idx
    while i > 0 and parsed[i][0] == "|":
        j = i - 1
        while j > 0 and parsed[j][0] in ("{", "}"):
            j -= 1
        out.insert(0, parsed[j][1])
        i = j
    return out


def check_command(tokens: list[str], sep: str, chain: list[list[str]], cwd: str, depth: int, shell: str,
                  bare: bool = False) -> None:
    """Soát một lệnh đã bỏ tiền tố (mọi mẫu, và lệnh nó bọc)."""
    name = base(tokens[0])
    if depth < MAX_DEPTH:
        ind = indirect_command(name, tokens)
        if ind:
            analyse(ind[0], cwd if ind[2] else "", depth + 1, ind[1])
        if name == "xargs":
            inner = xargs_inner(tokens)
            if inner:
                iname = base(inner[0])
                if iname in ("pkill", "killall"):
                    raise Block("16", KILL_WHY, KILL_FIX)
                if iname in ("kill", "stop-process", "spps") and any(
                        m and base(m[0]) in ("pgrep", "pidof") for m in chain):
                    raise Block("16", KILL_WHY, KILL_FIX)
                check_command(inner, "", [], cwd, depth + 1, shell)
    g = git_parts(tokens)
    if g:
        sub, rest, chdir = g
        check_worktree_force(sub, rest)
        where = cwd
        if chdir:
            where = chdir if os.path.isabs(chdir) or re.match(r"^[A-Za-z]:", chdir) else os.path.join(cwd, chdir)
        check_branch_switch(sub, rest, where)
    check_raw_help(tokens, cwd)
    check_kill_by_name(tokens, sep, chain)
    check_credentials(tokens, shell, bare)


def _heredoc_kind(parsed: list[tuple[str, list[str]]], idx: int) -> tuple[str | None, bool]:
    """Thân heredoc đi vào đâu: ("sh" | "py" | None là dữ liệu, có chạy trên máy khác qua ssh không)."""
    def kind(tk: list[str]) -> tuple[str | None, bool]:
        if not tk:
            return None, False
        n = base(tk[0])
        if n in SH_CONSUMERS:
            return "sh", n == "ssh"
        return ("py", False) if is_py_runner(n) else (None, False)

    k = kind(parsed[idx][1])
    if k[0] is None and idx + 1 < len(parsed) and parsed[idx + 1][0] == "|":
        k = kind(parsed[idx + 1][1])
    return k


def analyse(cmd: str, cwd: str, depth: int = 0, shell: str = "sh") -> None:
    segs = _lex(cmd, shell)
    raws = [tokenize(s.text, shell) for s in segs]
    parsed: list[tuple[str, list[str]]] = [(s.sep, unwrap(r)) for s, r in zip(segs, raws)]
    cur = cwd
    merge = any(is_gh_merge(t) for _, t in parsed)
    if merge and any(has_pytest(t) for _, t in parsed):
        raise Block(
            "14",
            "`gh pr merge` cùng một chuỗi lệnh với `pytest` sẽ merge cả khi test đỏ.",
            "Chạy test một lượt gọi riêng, đọc kết quả, rồi `gh pr merge` ở lượt sau.",
        )
    for idx, (sep, tokens) in enumerate(parsed):
        if not tokens:
            continue
        name = base(tokens[0])
        if name in ("cd", "set-location", "sl", "pushd") and len(tokens) > 1:
            target = tokens[-1]
            cur = target if os.path.isabs(target) or re.match(r"^[A-Za-z]:", target) else os.path.join(cur, target)
            continue
        check_command(tokens, sep, pipe_chain(parsed, idx), cur, depth, shell, bare=len(raws[idx]) == 1)
        for body in segs[idx].heredocs:
            kind, remote = _heredoc_kind(parsed, idx)
            if kind == "sh" and depth < MAX_DEPTH:
                analyse(body, "" if remote else cur, depth + 1, "sh")   # máy khác: thư mục hiện tại ở đây không còn nghĩa
            elif kind == "py" and code_reads_credentials(body):
                raise _deny_read("đọc nội dung file credential bị cấm.")


def decide(payload: dict) -> Block | None:
    tool = payload.get("tool_name")
    if tool not in ("Bash", "PowerShell"):
        return None
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
        raise ValueError("thiếu tool_input.command")
    try:
        analyse(tool_input["command"], str(payload.get("cwd") or ""), 0, "sh" if tool == "Bash" else "ps")
    except Block as b:
        return b
    return None


def _read_stdin() -> str:
    """Đọc stdin dạng byte rồi giải mã UTF-8 (cp1252 mặc định của Windows làm hỏng chữ Việt)."""
    raw = getattr(sys.stdin, "buffer", None)
    text = raw.read().decode("utf-8", errors="replace") if raw is not None else sys.stdin.read()
    return text.lstrip("\ufeff")


def main() -> int:
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    try:
        raw = _read_stdin()
        if not raw.strip():
            raise ValueError("stdin rỗng")
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("JSON không phải đối tượng")
        blocked = decide(payload)
    except Exception as exc:  # fail-open: lỗi của hook không bao giờ chặn việc
        print(f"pretool_guard: bỏ qua, hook lỗi ({type(exc).__name__}: {exc}). Lệnh vẫn chạy.", file=sys.stderr)
        return 0
    if blocked is None:
        return 0
    print(f"CHẶN (bẫy {blocked.trap}): {blocked.why}\nLàm đúng: {blocked.fix}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
