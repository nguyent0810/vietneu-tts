#!/usr/bin/env python3
"""Quét secret trên đúng tập file mà git SẼ commit (tracked + untracked, đã
trừ .gitignore). Chạy ở mọi phase gate của Content Hub và trước mỗi commit.

    python3 scripts/secret_scan.py            # quét toàn bộ tập committable
    python3 scripts/secret_scan.py --staged   # chỉ file đang staged (pre-commit hook)

Exit 0 = sạch, 1 = có phát hiện, 2 = lỗi chạy / không đọc được file.

Bốn thuộc tính an toàn, mỗi cái từng là một lỗ thật đã bị Codex review bắt:

1. **Không in giá trị khớp.** Chỉ `file:dòng` + tên rule. Nếu không thì chính
   báo cáo quét lại làm rò secret ra log phase gate/CI.
2. **`--staged` đọc blob trong INDEX, không đọc working tree.** Stage một file
   có secret rồi sửa working tree cho sạch thì thứ được commit vẫn là bản có
   secret -- đọc working tree sẽ cho qua.
3. **Placeholder xét trên ĐOẠN KHỚP, không xét cả dòng.** Nếu xét cả dòng thì
   một credential thật nằm cạnh chữ "example"/"sample"/"fake" sẽ bị nuốt.
4. **Nhị phân nhận diện bằng nội dung, không bằng đuôi file.** SVG là text và
   chứa được secret; loại theo đuôi file là bỏ sót. File nhị phân vẫn được quét
   bằng nhóm rule "hình dạng token" và được ĐẾM RA trong báo cáo.

Fail closed: đọc lỗi một file committable nào đó thì exit 2, không báo CLEAN.

Viết bằng Python chứ không phải bash: macOS chỉ có bash 3.2 (không có
`mapfile`), bản bash đầu tiên đã sai âm thầm khi chạy thật.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

# SECRET_SCAN_ROOT chỉ để test trỏ scanner vào repo git tạm -- nhờ đó test
# dựng được tình huống index khác working tree thật sự, thay vì giả lập.
REPO_ROOT = Path(os.environ.get("SECRET_SCAN_ROOT") or Path(__file__).resolve().parent.parent).resolve()

# Rule "hình dạng token": khớp dựa trên tiền tố/cấu trúc đặc thù của nhà cung
# cấp, gần như không phụ thuộc ngữ cảnh -> chạy được cả trên file nhị phân.
TOKEN_SHAPE_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("google_oauth_client_secret", re.compile(r"GOCSPX-[A-Za-z0-9_-]{10,}")),
    ("google_api_key", re.compile(r"AIza[A-Za-z0-9_-]{30,}")),
    ("google_refresh_token", re.compile(r"1//[A-Za-z0-9_-]{30,}")),
    ("github_pat", re.compile(r"\b(?:ghp|gho|ghu|ghs)_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{30,}")),
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private_key_block", re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")),
    ("hf_token", re.compile(r"\bhf_[A-Za-z0-9]{34,}")),
    ("postgres_url_with_password", re.compile(r"postgres(?:ql)?://[^:/@\s]+:[^@\s]{8,}@[^\s\"']+")),
]

# Rule phụ thuộc ngữ cảnh: chỉ chạy trên file text, vì trên nhị phân sẽ nhiễu.
CONTEXT_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "hardcoded_credential_assignment",
        re.compile(
            r"(?i)\b(?:client_secret|refresh_token|access_token|api_key|apikey|secret_key|"
            r"auth_token|password|passwd)\b\s*[:=]\s*[\"'][^\"'\s]{12,}[\"']"
        ),
    ),
]

TEXT_RULES = TOKEN_SHAPE_RULES + CONTEXT_RULES

# Nhóm "dữ liệu máy" (#977): quy ước của repo public là không ghi tên người dùng
# của máy, IP mạng riêng, tài khoản ssh. Chỉ chạy trên file text. Giống các rule
# trên: báo `file:dòng` + tên rule, KHÔNG in giá trị khớp.
_SEP = r"(?:\\\\|\\|/)"  # hai dấu "\" (JSON), một dấu "\" hoặc "/"
_USERNAME = r"[^\\/\s\"'`<>:*?|$%{}()\[\],;]+"
MACHINE_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "machine_windows_user_path",
        re.compile(rf"(?:\b[A-Za-z]:|(?<![\w/])/mnt/[a-z]){_SEP}Users{_SEP}(?P<user>{_USERNAME})"),
    ),
    (
        "machine_mac_user_path",
        re.compile(rf"(?<![\w:.~/\\-])/Users/(?P<user>{_USERNAME})/"),
    ),
    (
        "machine_linux_home_path",
        re.compile(rf"(?<![\w:.~/\\-])/home/(?P<user>{_USERNAME})/"),
    ),
    (
        "machine_private_ip",
        re.compile(
            r"(?<![\d.])(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
            r"172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|"
            r"192\.168\.\d{1,3}\.\d{1,3}|"
            r"100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3})(?!\d|\.\d)"
        ),
    ),
    (
        "machine_ssh_login_flag",
        re.compile(r"\b(?:ssh|sftp)\b[^\n]{0,120}?[\s\"']-l[\"']?[,\s]+[\"']?(?P<user>[A-Za-z_][\w.-]*)"),
    ),
    (
        "machine_ssh_user_at_host",
        re.compile(
            r"\b(?:ssh|scp|sftp|rsync)\b[^\n]{0,120}?[\s\"'=:/](?P<user>[A-Za-z_][\w.-]*)@(?P<host>[A-Za-z0-9][\w.-]*)"
        ),
    ),
]

# Tên người dùng/tài khoản giữ chỗ trong tài liệu: không tính là dữ liệu máy.
_PLACEHOLDER_USERS = {
    "user", "users", "you", "username", "name", "yourname", "your-name", "me",
    "tên", "tên-bạn", "bạn", "public", "default", "all", "runner", "git",
    "someone", "account", "login", "xxx", "xxxx", "foo", "bar", "myuser",
}
# Máy chủ giữ chỗ / dùng chung cho tài liệu.
_PLACEHOLDER_HOSTS = {"host", "hostname", "server", "machine", "example", "example.com", "example.org", "github.com"}
# Lệnh có cờ `-l` của riêng nó: `ssh mint 'ls -l output'`, `... wc -l file` không phải `ssh -l <tài khoản>`.
_L_FLAG_OWNERS = {
    "ls", "wc", "grep", "egrep", "fgrep", "zgrep", "rg", "pip", "pip3", "list", "diff", "file", "crontab",
    "pgrep", "ps", "free", "fdisk", "lsblk", "iptables", "docker", "tmux", "screen", "ln", "sort", "du", "df", "less",
}
_TOKEN = re.compile(r"[^\s\"',\[\]()]+")
# Số 4 thành phần đứng sau các chữ này là số mục của tài liệu, không phải IP.
_SECTION_HEAD = re.compile(r"(?:mục|§|section|sec\.|bước|phần|chương|điều|khoản|hình|bảng|figure|fig\.|table)\s*$")
_MONEY_TAIL = re.compile(r"(?:đồng|vnd|usd|triệu|tỷ|view|lượt|₫|đ\b)")


def machine_exempt(rule: str, match: re.Match[str]) -> bool:
    """True nếu đoạn khớp của rule "dữ liệu máy" là placeholder/địa chỉ tài liệu."""
    matched = match.group(0)
    if PLACEHOLDER.search(matched):
        return True
    if rule == "machine_private_ip":
        octets = matched.split(".")
        # Octet > 255 hoặc có số 0 đứng đầu ("10.000.000.000 đồng") thì là số, không phải IP.
        if any(int(o) > 255 or (len(o) > 1 and o.startswith("0")) for o in octets):
            return True
        head = match.string[max(0, match.start() - 20):match.start()].lower()
        if re.search(r"(?:(?:version|phiên bản)\s*=?\s*[\"']?|==|\bv)$", head):
            return True  # số phiên bản 4 thành phần (uv.lock, patch), không phải IP
        if _SECTION_HEAD.search(head):
            return True  # "mục 10.1.2.3" của tài liệu
        tail = match.string[match.end():match.end() + 12].lower().lstrip()
        if re.search(r"[a-z0-9]-$", head) and tail.startswith(("-", ".tar", ".whl", ".zip")):
            return True  # tên file gói "ten-10.3.9.90-py3-none-..."
        return bool(_MONEY_TAIL.match(tail))
    if rule == "machine_ssh_login_flag":
        # Chữ đứng ngay trước `-l` (bỏ qua các cờ khác) là một lệnh có `-l` riêng thì đây không phải cờ đăng nhập của ssh.
        before = match.string[match.start():match.start("user")]
        words = [w for w in _TOKEN.findall(before[:before.rfind("-l")]) if not w.startswith("-")]
        if words and words[-1].rsplit("/", 1)[-1].lower() in _L_FLAG_OWNERS:
            return True
    user = (match.groupdict().get("user") or "").lower()
    if user in _PLACEHOLDER_USERS or user.startswith("your") or set(user) <= {"x", "_", "-"}:
        return True
    host = (match.groupdict().get("host") or "").lower()
    if host and (host in _PLACEHOLDER_HOSTS or host.endswith((".example", ".invalid", ".test", ".localhost"))):
        return True
    return False


# Danh sách chừa theo đường dẫn cho nhóm "dữ liệu máy" (khớp tiền tố; thư mục
# kết thúc bằng "/"). Mỗi dòng PHẢI có lý do. Chỉ chừa khi không sửa được nội dung.
MACHINE_PATH_ALLOW: dict[str, str] = {
    # intel/report/pr.py gọi scan_blob làm cổng TRƯỚC push và cổng tự merge của bản tin: có phát hiện là dừng đẩy
    # hoặc giữ PR. Chừa docs/intel/ để nhóm luật này không thành một cổng mới trên đường đó (hành vi như trước #977).
    # Chủ kênh 24/12/2026: quét nhưng chỉ cảnh báo -> MACHINE_WARN_ONLY bên dưới; giữ dòng chừa này để scan_blob không chặn.
    "docs/intel/": "bản tin intel máy Oracle đẩy mỗi sáng: chữ lấy từ nguồn ngoài (tiêu đề, mô tả video), đã có cổng riêng ở intel/report/pr.py và intel/redact.py",
    "pipelines/vsd/": "nhóm VSD: đường dẫn của tài khoản dịch vụ trên máy chủ, Lead VSD sở hữu",
    "deploy/oracle/": "mẫu systemd/env cho máy chủ Oracle: tài khoản dịch vụ chung, không phải tên người",
    ".claude/skills/lead-dispatch/SKILL.md": "skill của nhóm FS/BUD/VSD: chỉ nêu tài khoản dịch vụ trên máy chủ",
    ".claude/skills/shorts-studio/references/research/G_visual_composition.md": "skill của nhóm FS/BUD: Lead FS/BUD cần che dòng đường dẫn máy (báo riêng)",
    "scripts/agents/com.vieneu.loophealth.plist": "launchd chạy thật trên máy Mac, cần đường dẫn tuyệt đối; Lead Mac đổi thành mẫu khi cài",
    "intel/redact.py": "bộ che dữ liệu nhạy cảm của intel: chú thích dẫn IP ví dụ",
    "tests/test_intel_pr_merge.py": "fixture của bộ che intel: IP mạng riêng là đầu vào test",
    "tests/test_intel_tiers.py": "fixture của intel: đường dẫn tài khoản dịch vụ",
    "tests/test_hot_analyze_fetch.py": "fixture của intel: đường dẫn tài khoản dịch vụ",
    "tests/test_hot_analyze_text.py": "fixture của intel: IP mạng riêng là đầu vào test",
}


def machine_path_allowed(rel: str) -> bool:
    return rel.startswith(tuple(MACHINE_PATH_ALLOW))


# Đường dẫn được chừa ở trên nhưng vẫn quét nhóm "dữ liệu máy" ở mức CẢNH BÁO: in ra file:dòng, không đổi mã thoát.
MACHINE_WARN_ONLY = ("docs/intel/",)


def machine_findings(rel: str, line: str, lineno: int) -> list[str]:
    return [f"MACHINE[{name}] {rel}:{lineno}" for name, pattern in MACHINE_RULES
            for match in pattern.finditer(line) if not machine_exempt(name, match)]


def machine_warnings(rel: str, blob: bytes) -> list[str]:
    """Phát hiện chỉ để báo, cho MACHINE_WARN_ONLY. Tách khỏi scan_blob vì intel/report/pr.py coi mọi kết quả của scan_blob là lý do dừng."""
    if not rel.startswith(MACHINE_WARN_ONLY) or is_binary(blob):
        return []
    text = blob.decode("utf-8", errors="replace")
    return [w for n, line in enumerate(text.splitlines(), start=1)
            for w in machine_findings(rel, DATA_URI.sub("data:media;base64,<bỏ>", line), n)]

# Áp lên ĐOẠN KHỚP (không phải cả dòng). Đoạn khớp mà chứa dấu hiệu này thì là
# placeholder/đọc-từ-env, không phải secret thật.
PLACEHOLDER = re.compile(
    r"<[^>]*>|YOUR_|CỦA_BẠN|EXAMPLE|example\.com|placeholder|REDACTED|"
    r"\bfake\b|\bdummy\b|\bsample\b|\bchangeme\b|\btest_?only\b|"
    r"[=:_\-/]x{3,}\b|\.\.\.|\$\{|\$[A-Z_]{2,}|"
    r"os\.environ|os\.getenv|process\.env|getenv\(",
    re.IGNORECASE,
)

# Miễn trừ HẸP cho CSDL phù du chỉ dùng trong test/CI (vd service container Postgres
# của GitHub Actions trong .github/workflows/hub-ci.yml): CHỈ khi máy chủ là máy cục bộ
# hoặc tên service container một từ (không dấu chấm) VÀ tên database là test /
# test_* / *_test. Xét trên ĐOẠN KHỚP (giống placeholder). URL có máy chủ thật
# (vd *.neon.tech) hoặc database không phải test vẫn bị bắt.
_LOCAL_DB_HOSTS = {"localhost", "127.0.0.1", "::1", "[::1]"}
_EPHEMERAL_DB_URL = re.compile(r"postgres(?:ql)?://[^:/@\s]+:[^@\s]+@(?P<host>\[[^\]]+\]|[^:/\s]+)(?::\d+)?/(?P<db>[A-Za-z0-9_]+)")


def is_exempt(rule: str, matched: str) -> bool:
    if rule != "postgres_url_with_password":
        return False
    m = _EPHEMERAL_DB_URL.match(matched)
    if not m:
        return False
    host, db = m.group("host").lower(), m.group("db").lower()
    local = host in _LOCAL_DB_HOSTS or re.fullmatch(r"[a-z][a-z0-9_-]*", host) is not None
    test_db = db == "test" or db.startswith("test_") or db.endswith("_test")
    return local and test_db


SKIP_PREFIXES = ("content_repo_clone/", "video_tool_clone/", "youtube_manager_clone/", "node_modules/")

# File credential thật -- tuyệt đối không được nằm trong tập git theo dõi.
FORBIDDEN_PATHS = re.compile(
    r"^(?:\.youtube_channels/|\.youtube_oauth_clients\.env$|\.github_integration\.env$|"
    r"\.vercel_token\.env$|\.vercel/|\.youtube_hub\.env$|"
    r"\.tiktok_channels/|\.tiktok_oauth_clients\.env$|"
    r"\.env$|\.env\.local$|.*/\.env$|.*/\.env\.local$)"
)

BINARY_SNIFF_BYTES = 8192


def git_files(staged: bool) -> list[str]:
    cmd = (
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"]
        if staged
        else ["git", "ls-files", "-co", "--exclude-standard"]
    )
    out = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    return [line for line in out.stdout.splitlines() if line.strip()]


def read_candidate(rel: str, staged: bool) -> bytes:
    """Đọc nội dung SẼ được commit.

    Ở chế độ --staged phải đọc blob trong index (`git show :path`) chứ không
    phải file trên đĩa: nếu stage bản có secret rồi sửa working tree cho sạch,
    đọc working tree sẽ cho qua trong khi bản được commit vẫn dính secret.
    """
    if staged:
        result = subprocess.run(
            ["git", "show", f":{rel}"], cwd=REPO_ROOT, capture_output=True, check=True
        )
        return result.stdout
    return (REPO_ROOT / rel).read_bytes()


def is_binary(blob: bytes) -> bool:
    return b"\x00" in blob[:BINARY_SNIFF_BYTES]


# Phần dữ liệu chạy tới dấu đóng thuộc tính (base64 URL-safe có cả "_" "-").
DATA_URI = re.compile(r"data:(?:image|font)/[\w.+-]+;base64,[^\"'>\s)]+")


def scan_blob(rel: str, blob: bytes) -> tuple[list[str], bool]:
    """Trả về (findings, đã_coi_là_nhị_phân)."""
    findings: list[str] = []
    binary = is_binary(blob)

    if binary:
        # Chỉ chạy nhóm rule hình dạng token; giải mã latin-1 để không mất byte.
        text = blob.decode("latin-1")
        for name, pattern in TOKEN_SHAPE_RULES:
            for match in pattern.finditer(text):
                if PLACEHOLDER.search(match.group(0)) or is_exempt(name, match.group(0)):
                    continue
                findings.append(f"SECRET[{name}] {rel}:<nội dung nhị phân>")
        return findings, True

    text = blob.decode("utf-8", errors="replace")
    machine = not machine_path_allowed(rel)
    for lineno, line in enumerate(text.splitlines(), start=1):
        # Ảnh/phông nhúng base64 (`data:image/webp;base64,...`) là dữ liệu nhị phân, chuỗi ngẫu nhiên dài
        # trong đó khớp nhầm hình dạng token (28/11: _game_bud_loiday*.html). Chỉ bỏ media ảnh/phông.
        line = DATA_URI.sub("data:media;base64,<bỏ>", line)
        for name, pattern in TEXT_RULES:
            for match in pattern.finditer(line):
                # Xét placeholder trên ĐOẠN KHỚP, không trên cả dòng: nếu xét cả
                # dòng thì secret thật nằm cạnh chữ "example" sẽ bị bỏ sót.
                if PLACEHOLDER.search(match.group(0)) or is_exempt(name, match.group(0)):
                    continue
                findings.append(f"SECRET[{name}] {rel}:{lineno}")
        if machine:
            findings.extend(machine_findings(rel, line, lineno))
    return findings, False


def main() -> int:
    staged = "--staged" in sys.argv
    try:
        candidates = git_files(staged)
    except subprocess.CalledProcessError as exc:
        print(f"SECRET SCAN: lỗi gọi git: {exc}", file=sys.stderr)
        return 2

    findings: list[str] = []
    warnings: list[str] = []
    unreadable: list[str] = []
    scanned = 0
    binary_scanned = 0

    for rel in candidates:
        if rel.startswith(SKIP_PREFIXES):
            continue
        if FORBIDDEN_PATHS.match(rel):
            findings.append(f"SECRET[credential_file_tracked] {rel}  <-- file credential bị git theo dõi")
            continue
        if not staged and not (REPO_ROOT / rel).is_file():
            continue  # symlink hỏng / thư mục submodule

        try:
            blob = read_candidate(rel, staged)
        except (OSError, subprocess.CalledProcessError) as exc:
            # Fail closed: một file committable không đọc được thì KHÔNG được
            # phép báo CLEAN -- đó đúng là chỗ secret có thể nấp.
            unreadable.append(f"{rel} ({type(exc).__name__})")
            continue

        file_findings, was_binary = scan_blob(rel, blob)
        findings.extend(file_findings)
        warnings.extend(machine_warnings(rel, blob))
        scanned += 1
        if was_binary:
            binary_scanned += 1

    for f in findings:
        print(f)
    for w in warnings:
        print(f"CẢNH BÁO {w}")
    if warnings:
        print(f"CẢNH BÁO: {len(warnings)} chỗ giống dữ liệu máy trong bản tin intel; không chặn, Lead mở đúng file:dòng để xem.")
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning title=Bản tin intel::{len(warnings)} chỗ giống dữ liệu máy, xem log bước quét (không chặn)")

    if unreadable:
        print("---")
        print(f"SECRET SCAN: ERROR — {len(unreadable)} file committable không đọc được:")
        for u in unreadable:
            print(f"  {u}")
        print("Không kết luận CLEAN khi còn file chưa kiểm tra được.")
        return 2

    print("---")
    text_scanned = scanned - binary_scanned
    if findings:
        print(f"SECRET SCAN: FAIL — {len(findings)} phát hiện trên {scanned} file.")
        print("Không in giá trị khớp. Mở đúng file:dòng ở trên để xử lý.")
        return 1
    print(
        f"SECRET SCAN: CLEAN — 0 phát hiện trên {scanned} file "
        f"({text_scanned} text, {binary_scanned} nhị phân quét bằng rule hình dạng token)."
    )
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows cp1252 không in được tiếng Việt
        try:
            _s.reconfigure(encoding="utf-8")
        except (AttributeError, OSError):
            pass
    sys.exit(main())
