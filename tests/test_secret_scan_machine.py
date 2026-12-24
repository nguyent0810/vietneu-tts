"""Test nhóm luật "dữ liệu máy" của scripts/secret_scan.py (#977).

Dữ liệu giả, cố ý nối chuỗi để chính file test không bị bộ quét bắt.
Quy ước: bộ quét chỉ in `file:dòng` + tên luật, không in giá trị khớp.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCANNER = REPO_ROOT / "scripts" / "secret_scan.py"


def _load():
    spec = importlib.util.spec_from_file_location("secret_scan_machine_under_test", SCANNER)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


scanner = _load()

NAME = "ali" + "ce"  # tên người dùng giả
DRIVE = "C" + ":"
SSH = "ss" + "h"
SCP = "sc" + "p"


def machine_hits(line: str) -> list[str]:
    hits = []
    for name, pattern in scanner.MACHINE_RULES:
        for m in pattern.finditer(line):
            if not scanner.machine_exempt(name, m):
                hits.append(name)
    return hits


POSITIVES = [
    ("machine_windows_user_path", DRIVE + "\\Users\\" + NAME + "\\Documents\\x.txt"),
    ("machine_windows_user_path", DRIVE + "/Users/" + NAME + "/Documents"),
    ("machine_windows_user_path", '"' + DRIVE + "\\\\Users\\\\" + NAME + '\\\\x"'),
    ("machine_windows_user_path", "/mnt/c/Users/" + NAME + "/x"),
    ("machine_mac_user_path", "cd /Users/" + NAME + "/Documents/repo"),
    ("machine_linux_home_path", "cd /home/" + NAME + "/repo"),
    ("machine_private_ip", "host = " + "10." + "20.30.40"),
    ("machine_private_ip", "ip " + "172." + "16.0.5 cổng 22"),
    ("machine_private_ip", "ip " + "172." + "31.255.1"),
    ("machine_private_ip", "lan " + "192." + "168.1.20"),
    ("machine_private_ip", "tailnet " + "100." + "64.1.2"),
    ("machine_private_ip", "tailnet " + "100." + "127.9.9"),
    ("machine_ssh_login_flag", SSH + " -l " + NAME + " box"),
    ("machine_ssh_login_flag", '["' + SSH + '", "-l", "' + NAME + '", "box"]'),
    ("machine_ssh_user_at_host", SSH + " " + NAME + "@" + "box.lan hostname"),
    ("machine_ssh_user_at_host", SCP + " file " + NAME + "@" + "box.lan:/tmp/"),
    ("machine_ssh_user_at_host", "rsyn" + "c -a src/ " + NAME + "@" + "box.lan:dst/"),
]


@pytest.mark.parametrize("rule,line", POSITIVES)
def test_machine_rule_detects(rule: str, line: str) -> None:
    assert rule in machine_hits(line), f"luật {rule} không bắt được dòng mẫu"


NEGATIVES = [
    DRIVE + "\\Users\\<user>\\Documents",
    DRIVE + "\\Users\\%USERNAME%\\AppData",
    DRIVE + "\\Users\\you\\x",
    DRIVE + "\\Users\\Public\\x",
    "/Users/<tên>/repo",
    "/Users/USER/repo",
    "/home/user/repo",
    "/home/runner/work/x",
    "cd ~/repo và $HOME/repo",
    "/home/$USER/x",
    "ip tài liệu " + "192." + "0.2.10 và " + "198." + "51.100.7 và " + "203." + "0.113.9",
    "loopback " + "127." + "0.0.1 và " + "0." + "0.0.0",
    "172." + "15.0.1 và 172." + "32.0.1 không phải mạng riêng",
    "100." + "63.1.1 và 100." + "128.1.1 không thuộc 100.64/10",
    "số " + "999." + "1.2.3 không phải IP",
    "tiền " + "10." + "000.000.000 đồng",
    "phiên bản " + "10." + "3.9.90",
    'version = "' + "10." + '3.10.19"',
    SSH + " <user>@<host> hostname",
    SSH + " user@" + "host.example hostname",
    SSH + " git@" + "github.com",
    SSH + " C hostname",
    SSH + " -l <user> host",
    "email " + NAME + "@" + "example.com không phải ssh",
]


@pytest.mark.parametrize("line", NEGATIVES)
def test_machine_rule_exempts_placeholders_and_docs(line: str) -> None:
    assert machine_hits(line) == [], f"báo nhầm: {line!r}"


def test_machine_finding_never_prints_the_value() -> None:
    lines = [ln for _, ln in POSITIVES]
    blob = ("\n".join(lines) + "\n").encode("utf-8")
    findings, binary = scanner.scan_blob("docs/x.md", blob)
    assert not binary and findings
    joined = "\n".join(findings)
    assert NAME not in joined
    assert "168.1.20" not in joined and "20.30.40" not in joined
    assert all(f.startswith("MACHINE[machine_") and ":" in f for f in findings)


def test_machine_path_allowlist_skips_only_listed_paths(monkeypatch) -> None:
    blob = (DRIVE + "\\Users\\" + NAME + "\\x\n").encode("utf-8")
    monkeypatch.setitem(scanner.MACHINE_PATH_ALLOW, "docs/giu-cho/", "fixture thử nghiệm")
    assert scanner.scan_blob("docs/giu-cho/a.md", blob)[0] == []
    assert scanner.scan_blob("docs/khac/a.md", blob)[0] != []


def test_intel_bulletin_gate_is_unchanged_by_machine_rules() -> None:
    """intel/report/pr.py dùng chung scan_blob cho cổng trước push và cổng tự merge của bản tin (docs/intel/).

    Nhóm "dữ liệu máy" KHÔNG được thành cổng mới trên đường đó: một đường dẫn máy trong chữ lấy từ nguồn ngoài không
    dừng lượt đẩy sáng (hành vi như trước #977). Bí mật thật thì vẫn bị bắt như cũ."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from intel.report import pr

    scan = pr._secret_scanner()
    assert scan is not None
    path = pr.PREFIX + "2026-12-22/hot.md"
    assert pr.safe_path(path)
    machine = "\n".join(ln for _, ln in POSITIVES).encode("utf-8")
    assert scan(path, machine) == []
    assert scan("docs/khac/hot.md", machine) != []                 # ngoài docs/intel/ thì nhóm luật vẫn chạy
    token = ("khoá: " + "AI" + "za" + "B" * 35 + "\n").encode("utf-8")
    assert any("google_api_key" in f for f in scan(path, token))   # bí mật thật trong bản tin vẫn dừng đẩy


def test_intel_bulletin_machine_data_only_warns(tmp_path, monkeypatch, capsys) -> None:
    """Chủ kênh 24/12/2026: bản tin được quét dữ liệu máy nhưng chỉ cảnh báo, mã thoát vẫn 0 và không in giá trị khớp."""
    rel = "docs/intel/daily/a.md"
    machine = "\n".join(ln for _, ln in POSITIVES).encode("utf-8")
    assert scanner.machine_warnings("docs/khac/a.md", machine) == []
    f = tmp_path / rel
    f.parent.mkdir(parents=True)
    f.write_bytes(machine)
    monkeypatch.setattr(scanner, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(scanner, "git_files", lambda staged: [rel])
    monkeypatch.setattr(scanner.sys, "argv", ["secret_scan.py"])
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert scanner.main() == 0
    out = capsys.readouterr().out
    assert "CẢNH BÁO MACHINE[" in out and f"{rel}:1" in out and "::warning" in out and "CLEAN" in out
    assert NAME not in out


def test_machine_rules_do_not_run_on_binary_blob() -> None:
    blob = b"\x00\x01" + (DRIVE + "\\Users\\" + NAME + "\\x").encode("utf-8")
    findings, binary = scanner.scan_blob("a.bin", blob)
    assert binary and findings == []


def test_every_allowlist_entry_has_a_reason() -> None:
    assert all(isinstance(r, str) and len(r.strip()) > 10 for r in scanner.MACHINE_PATH_ALLOW.values())


def test_cli_flags_machine_data_without_leaking_value(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True)
    ip = "192." + "168.7.8"
    (repo / "a.md").write_text(f"máy {ip}\n{DRIVE}\\Users\\{NAME}\\x\n{SSH} {NAME}@box.lan\n", encoding="utf-8")
    env = {**os.environ, "SECRET_SCAN_ROOT": str(repo), "PYTHONIOENCODING": "utf-8"}
    res = subprocess.run([sys.executable, str(SCANNER)], cwd=repo, capture_output=True, text=True, env=env, encoding="utf-8")
    assert res.returncode == 1
    for rule in ("machine_private_ip", "machine_windows_user_path", "machine_ssh_user_at_host"):
        assert rule in res.stdout
    assert ip not in res.stdout and NAME not in res.stdout


# --- Lead bổ sung: giảm báo nhầm ở dòng tài liệu thường gặp. Chuỗi ghép từ mảnh để chính file này qua được bộ quét. ---
IP4 = ".".join(["10", "1", "2", "3"])
BIG = ".".join(["10", "234", "167", "190"])


@pytest.mark.parametrize("line", [
    f"{SSH} mint 'ls -l output/long'",
    f"chạy {SSH} mac rồi wc -l file.txt",
    f"{SSH} mint \"/usr/bin/grep -l foo bar\"",
    f"xem mục {IP4} của tài liệu",
    f"tổng {BIG} đ",
    f"tổng {BIG}₫",
])
def test_khong_bao_nham_dong_tai_lieu(line):
    assert machine_hits(line) == []


@pytest.mark.parametrize("line, rule", [
    (f'subprocess.run(["{SSH}", "-o", "BatchMode=yes", "-l", "{NAME}", host])', "machine_ssh_login_flag"),
    (f"{SSH} buildbox -l {NAME}", "machine_ssh_login_flag"),
    (f"{SSH} -p 22 -l {NAME} buildbox 'ls -l'", "machine_ssh_login_flag"),
    (f"máy ở {IP4} đã cấu hình", "machine_private_ip"),
])
def test_van_bao_truong_hop_that(line, rule):
    assert rule in machine_hits(line)
