"""Test bộ kiểm lệch luật scripts/ci/rule_drift.py (#980): cây thử trong tmp_path, không cần mạng."""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "ci" / "rule_drift.py"

_spec = importlib.util.spec_from_file_location("ci_rule_drift", SCRIPT)
rule_drift = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = rule_drift
_spec.loader.exec_module(rule_drift)

RULES = {
    "muc": [
        {
            "id": "cu-chung", "ngay": "01/02/2026", "muc_so": "1", "pham_vi": "chung",
            "tom_tat": "luật chung cũ", "mau": ["LUẬT CHUNG CŨ"],
        },
        {
            "id": "cu-rieng", "ngay": "03/04/2026", "muc_so": "6", "pham_vi": "mim_ck_cl",
            "tom_tat": "luật riêng cũ", "mau": ["luật riêng cũ\\s+số\\s+\\d+"],
        },
    ]
}


def make_tree(tmp_path: Path, rules=RULES, raw: str | None = None) -> Path:
    (tmp_path / "docs" / "ops").mkdir(parents=True)
    text = raw if raw is not None else json.dumps(rules, ensure_ascii=False)
    (tmp_path / "docs" / "ops" / "luat-da-thay.json").write_text(text, encoding="utf-8")
    return tmp_path


def write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def run(root: Path, *args: str):
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(SCRIPT), "--root", str(root), *args],
        capture_output=True, text=True, encoding="utf-8",
    )


def test_reports_file_line_id(tmp_path):
    root = make_tree(tmp_path)
    write(root, "creator_v2/CLAUDE.md", "# tiêu đề\n\nmột dòng sạch\nCó Luật Riêng Cũ  số 7 ở đây\n")
    found = rule_drift.run(root)
    assert len(found) == 1
    f = found[0]
    assert (f["file"], f["dong"], f["id"], f["ngay"], f["muc_so"]) == ("creator_v2/CLAUDE.md", 4, "cu-rieng", "03/04/2026", "6")


def test_default_exit_zero_strict_exit_one(tmp_path):
    root = make_tree(tmp_path)
    write(root, "AGENTS.md", "luật chung cũ\n")
    r = run(root)
    assert r.returncode == 0
    assert "AGENTS.md:1" in r.stdout and "cu-chung" in r.stdout and "01/02/2026" in r.stdout
    assert run(root, "--strict").returncode == 1


def test_clean_tree_strict_zero(tmp_path):
    root = make_tree(tmp_path)
    write(root, "AGENTS.md", "không có gì cũ\n")
    r = run(root, "--strict")
    assert r.returncode == 0
    assert "sạch" in r.stdout


def test_json_output(tmp_path):
    root = make_tree(tmp_path)
    write(root, "creator_v2/README.md", "LUẬT CHUNG CŨ\n")
    r = run(root, "--json")
    data = json.loads(r.stdout)
    assert data["loi"] is None
    assert [(x["file"], x["dong"], x["id"]) for x in data["khop"]] == [("creator_v2/README.md", 1, "cu-chung")]


def test_ok_marker_is_skipped(tmp_path):
    root = make_tree(tmp_path)
    write(root, "creator_v2/CLAUDE.md", "luật chung cũ <!-- rule-drift: ok -->\nluật chung cũ\n")
    found = rule_drift.run(root)
    assert [f["dong"] for f in found] == [2]


def test_section_9_is_skipped_until_next_same_level_heading(tmp_path):
    root = make_tree(tmp_path)
    write(root, "creator_v2/CLAUDE.md", "## 8. Khác\nluật chung cũ\n## 9. Đã thay thế\nluật chung cũ\n### con\nluật chung cũ\n## 10. Tiếp\nluật chung cũ\n")
    assert [f["dong"] for f in rule_drift.run(root)] == [2, 8]


def test_archive_dir_is_skipped(tmp_path):
    root = make_tree(tmp_path)
    write(root, ".claude/skills/archive/cu/SKILL.md", "luật chung cũ\n")
    write(root, ".claude/skills/moi/SKILL.md", "luật chung cũ\n")
    found = rule_drift.run(root)
    assert [f["file"] for f in found] == [".claude/skills/moi/SKILL.md"]


def test_skill_scope_fs_bud_only_applies_common_rules(tmp_path):
    root = make_tree(tmp_path)
    body = "luật chung cũ\nluật riêng cũ số 1\n"
    write(root, ".claude/skills/a/SKILL.md", "---\nname: a\n---\n\n> Phạm vi: kênh FS, BUD (và VSD khi skill ghi rõ).\n" + body)
    write(root, ".claude/skills/b/SKILL.md", "---\nname: b\n---\n\n> Phạm vi: kênh MIM, CK, CL (code ở creator_v2/).\n" + body)
    write(root, ".claude/skills/c/SKILL.md", "---\nname: c\n---\n\n> Phạm vi: mọi kênh.\n" + body)
    write(root, ".claude/skills/d/SKILL.md", "---\nname: d\n---\n" + body)
    got = sorted((f["file"].split("/")[2], f["id"]) for f in rule_drift.run(root))
    assert got == [("a", "cu-chung"), ("b", "cu-chung"), ("b", "cu-rieng"), ("c", "cu-chung"), ("c", "cu-rieng"),
                   ("d", "cu-chung"), ("d", "cu-rieng")]


def test_scope_only_for_skills_not_for_other_files(tmp_path):
    root = make_tree(tmp_path)
    write(root, "creator_v2/CLAUDE.md", "> Phạm vi: kênh FS, BUD.\nluật riêng cũ số 2\n")
    assert [f["id"] for f in rule_drift.run(root)] == ["cu-rieng"]


@pytest.mark.parametrize("raw", ["{không phải json", "[]", '{"muc": []}'])
def test_broken_pattern_file_reports_clearly(tmp_path, raw):
    root = make_tree(tmp_path, raw=raw)
    write(root, "AGENTS.md", "luật chung cũ\n")
    r = run(root)
    assert r.returncode == 0
    assert "lỗi file mẫu" in r.stderr and "luat-da-thay.json" in r.stderr
    assert run(root, "--strict").returncode == 2


def test_missing_pattern_file(tmp_path):
    r = run(tmp_path, "--strict")
    assert r.returncode == 2
    assert "không đọc được" in r.stderr


def test_bad_regex_and_missing_field_are_reported(tmp_path):
    bad = {"muc": [{**RULES["muc"][0], "mau": ["(chưa đóng"]}]}
    with pytest.raises(rule_drift.PatternError, match="không biên dịch"):
        rule_drift.load_rules(make_tree(tmp_path / "x", bad))
    thieu = {"muc": [{k: v for k, v in RULES["muc"][0].items() if k != "ngay"}]}
    with pytest.raises(rule_drift.PatternError, match="thiếu trường 'ngay'"):
        rule_drift.load_rules(make_tree(tmp_path / "y", thieu))
    la = {"muc": [{**RULES["muc"][0], "pham_vi": "khac"}]}
    with pytest.raises(rule_drift.PatternError, match="pham_vi"):
        rule_drift.load_rules(make_tree(tmp_path / "z", la))


def test_real_pattern_file_is_well_formed():
    """File mẫu đi kèm repo nạp được và đủ trường. Không ghim số mục hay năm: Lead thêm bớt mẫu thì CI không đỏ."""
    rules = rule_drift.load_rules(REPO_ROOT)          # thiếu trường, sai phạm vi, regex hỏng: load_rules ném PatternError
    assert len({r["id"] for r in rules}) == len(rules)
    for r in rules:
        for key in rule_drift.REQUIRED:
            assert r[key], (r["id"], key)
        assert re.fullmatch(r"\d{2}/\d{2}/\d{4}", r["ngay"]), r["id"]
        assert r["pham_vi"] in rule_drift.SCOPES
        assert r["_re"], r["id"]


def test_real_patterns_point_at_ledger_lines():
    """Mỗi mục dẫn được tới một dòng có ngày (dd/mm) và một mục `## N.` trong sổ quyết định.

    Sổ là tài liệu Lead sửa hằng ngày, còn bước rule_drift trong guard.yml chỉ cảnh báo. Vì vậy dẫn hỏng chỉ NHẮC
    (skip có lý do, hiện trong bảng skip của CI), không làm đỏ CI của người vừa sửa sổ."""
    rules = rule_drift.load_rules(REPO_ROOT)
    ledger = (REPO_ROOT / "docs" / "ops" / "quyet-dinh-chu-kenh.md").read_text(encoding="utf-8")
    lines = ledger.splitlines()
    hong = [r["id"] for r in rules
            if not any(line.startswith("- ") and r["ngay"][:5] in line[:40] for line in lines)
            or not re.search(rf"^## {re.escape(str(r['muc_so']))}\. ", ledger, re.M)]
    if hong:
        pytest.skip(f"docs/ops/luat-da-thay.json dẫn tới dòng sổ không còn ({len(hong)} mục: {hong[:5]}). "
                    "Sửa `ngay` và `muc_so` của các mục đó cho khớp docs/ops/quyet-dinh-chu-kenh.md.")


def test_real_patterns_catch_known_old_lines(tmp_path):
    rules = rule_drift.load_rules(REPO_ROOT)
    old = {
        "cho-duyet-tung-long": "- **Mỗi lần chỉ làm một Long**, và chỉ sau khi chủ kênh duyệt kế hoạch.",
        "thieu-50-anh-doi-de": "Không đủ khoảng 50 ảnh tự do thì đổi đề tài.",
        "render-nhap-draft": "6. **`html`**, rồi `render chNN --draft` vài chương để soi",
        "bao-chu-kenh-approved": '8. **Báo chủ kênh**, đề xuất lịch. Họ đồng ý thì ghi `"approved": "<ngày>"`',
        "codex-lam-code": "--agents codex,agy,grok",
        "codex-tam-dung-cho-bat-lai": "Codex tạm dừng cho việc code và PR, chờ chủ kênh bật lại.",
        "moi-lan-mot-long": "- **Mỗi lần chỉ làm một Long**, không dựng hàng loạt.",
        "khong-dang-khi-chua-noi-ro": "- **Không đăng, không đặt lịch, không gỡ lịch, không xóa video khi chủ kênh chưa nói rõ.**",
        "uu-tien-agent-ngoai-claude": "giao agent ngoài họ Claude trước (Codex)",
        "may-c-khong-dung": "- **Máy C: không dùng** (chủ kênh 12/11/2026)",
        "lead-dispatch-chu-kenh-tu-merge": "Lead (Claude) chia việc. Chủ kênh duyệt và tự merge.",
        "san-so-chuong-cl": "Từ chối khi kịch bản dưới 5.000 âm tiết, dưới 10 chương, dưới 40 ảnh.",
    }
    by_id = {r["id"]: r for r in rules}
    for rid, line in old.items():
        if rid in by_id:                               # mẫu đã gỡ khỏi file thì câu thử của nó không còn nghĩa
            assert any(p.search(line) for p in by_id[rid]["_re"]), rid
    # Câu đúng không bị bắt nhầm: nhắc máy C trong ngữ cảnh khác, "một Long" trong câu khác.
    ok = ["Máy C là máy dựng thứ hai khi chủ kênh báo rảnh.", "Bỏ agy trên máy C khỏi danh sách agent.",
          "Mỗi Long có một plan.", "Không dựng bản nháp, QA trên bản final."]
    for line in ok:
        assert not any(p.search(line) for r in rules for p in r["_re"]), line
    thieu = sorted(set(by_id) - set(old))
    if thieu:                                          # mẫu mới thêm vào file: nhắc bổ sung câu thử, không làm đỏ CI
        pytest.skip(f"mẫu chưa có câu thử trong test này: {thieu}. Thêm một câu cũ cho mỗi mục vào `old`.")
