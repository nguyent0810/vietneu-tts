from pathlib import Path
import pytest
from tools.long_packaging.ab_ledger import (
    add_entry,
    get_entry,
    load_ledger,
    update_entry,
)


def test_ab_ledger_lifecycle(tmp_path: Path):
    ledger_file = tmp_path / "packaging_ab.jsonl"

    # 1. Thêm bản ghi mới
    entry = {
        "video_id": "vid123",
        "key": "L_fs_tv06",
        "variants": {"A": "Title A", "B": "Title B"},
        "start_date": "2026-11-12",
        "rule": "L1",
        "notes": "Test thử L1",
    }
    rec = add_entry(entry, ledger_path=ledger_file)
    assert rec["video_id"] == "vid123"
    assert rec["winner"] == "PENDING"

    # Đọc lại
    entries = load_ledger(ledger_path=ledger_file)
    assert len(entries) == 1
    assert entries[0]["key"] == "L_fs_tv06"

    # 2. Lấy chi tiết
    found = get_entry("L_fs_tv06", ledger_path=ledger_file)
    assert found is not None
    assert found["video_id"] == "vid123"

    # 3. Cập nhật kết quả thắng
    updates = {
        "winner": "B",
        "end_date": "2026-11-20",
        "impressions": {"A": 5000, "B": 5200},
        "ctr": {"A": 7.2, "B": 8.4},
        "notes": "B thắng rõ rệt",
    }
    updated = update_entry("vid123", updates, ledger_path=ledger_file)
    assert updated["winner"] == "B"
    assert updated["ctr"]["B"] == 8.4
    assert updated["impressions"]["A"] == 5000

    # Kiểm tra load_ledger sau khi đóng
    entries_after = load_ledger(ledger_path=ledger_file)
    assert len(entries_after) == 1
    assert entries_after[0]["winner"] == "B"


def test_ab_ledger_validation(tmp_path: Path):
    ledger_file = tmp_path / "packaging_ab.jsonl"
    with pytest.raises(ValueError):
        add_entry({"rule": "L1"}, ledger_path=ledger_file)

    with pytest.raises(KeyError):
        update_entry("non_existent", {"winner": "A"}, ledger_path=ledger_file)


def test_ab_ledger_cli_abc_both_mode(tmp_path: Path, capsys):
    from tools.long_packaging.ab_ledger import main

    f = str(tmp_path / "ab.jsonl")
    assert main(["add", "--video", "vidABC", "--key", "L_bud_x", "--mode", "both",
                 "--var-a", "t1 + tiêu đề số", "--var-b", "t2 + câu hỏi", "--var-c", "t3 + nghịch lý",
                 "--file", f]) == 0
    rec = get_entry("vidABC", ledger_path=f)
    assert rec["mode"] == "both"
    assert rec["variants"] == {"A": "t1 + tiêu đề số", "B": "t2 + câu hỏi", "C": "t3 + nghịch lý"}

    assert main(["close", "--video", "L_bud_x", "--winner", "C", "--imp-a", "100", "--imp-b", "110",
                 "--imp-c", "120", "--ctr-a", "4.0", "--ctr-b", "4.5", "--ctr-c", "5.1", "--file", f]) == 0
    rec = get_entry("vidABC", ledger_path=f)
    assert rec["winner"] == "C"
    assert rec["impressions"]["C"] == 120 and rec["ctr"]["C"] == 5.1

    capsys.readouterr()
    assert main(["list", "--file", f]) == 0
    out = capsys.readouterr().out
    assert "both" in out and "5.10%" in out


def test_ab_ledger_prefers_pending_and_never_overwrites_closed(tmp_path: Path):
    f = tmp_path / "ab.jsonl"
    add_entry({"video_id": "v9", "variants": {"A": "a", "B": "b"}}, ledger_path=f)
    update_entry("v9", {"winner": "A", "ctr": {"A": 5.0}}, ledger_path=f)
    # bản đã đóng: không cho ghi đè
    with pytest.raises(KeyError):
        update_entry("v9", {"winner": "B"}, ledger_path=f)
    assert get_entry("v9", ledger_path=f)["winner"] == "A"
    # mở thử nghiệm mới trên cùng video: get/update nhắm bản PENDING, bản cũ giữ nguyên
    add_entry({"video_id": "v9", "variants": {"A": "a2", "B": "b2", "C": "c2"}, "mode": "both"}, ledger_path=f)
    assert get_entry("v9", ledger_path=f)["variants"]["C"] == "c2"
    update_entry("v9", {"winner": "C"}, ledger_path=f)
    rows = load_ledger(ledger_path=f)
    assert [r["winner"] for r in rows] == ["A", "C"]
    assert rows[0]["ctr"] == {"A": 5.0}
    # hết PENDING: get trả bản cuối cùng khớp
    assert get_entry("v9", ledger_path=f)["winner"] == "C"


def test_ab_ledger_close_rejects_variant_not_in_record(tmp_path: Path, capsys):
    from tools.long_packaging.ab_ledger import main

    f = str(tmp_path / "ab.jsonl")
    assert main(["add", "--video", "v2", "--mode", "thumb", "--var-a", "a", "--var-b", "b", "--file", f]) == 0
    assert main(["close", "--video", "v2", "--winner", "C", "--file", f]) == 2
    assert "C" in capsys.readouterr().err
    assert main(["close", "--video", "v2", "--winner", "A", "--ctr-c", "3.0", "--file", f]) == 2
    assert get_entry("v2", ledger_path=f)["winner"] == "PENDING"
    assert main(["close", "--video", "v2", "--winner", "DRAW", "--file", f]) == 0


def test_ab_ledger_mode_needs_a_and_b(tmp_path: Path):
    f = tmp_path / "ab.jsonl"
    with pytest.raises(ValueError):
        add_entry({"video_id": "v3", "mode": "both", "variants": {"A": "a"}}, ledger_path=f)
    with pytest.raises(ValueError):
        add_entry({"video_id": "v3", "variants": {"A": "a", "C": "c"}}, ledger_path=f)
    with pytest.raises(ValueError):
        add_entry({"video_id": "v3", "variants": {"A": "a", "B": "b", "D": "d"}}, ledger_path=f)


def test_ab_ledger_two_variants_mode_optional_and_validated(tmp_path: Path):
    f = tmp_path / "ab.jsonl"
    rec = add_entry({"video_id": "v1", "variants": {"A": "a", "B": "b"}}, ledger_path=f)
    assert rec["mode"] == "" and "C" not in rec["variants"]
    with pytest.raises(ValueError):
        add_entry({"video_id": "v2", "mode": "cap"}, ledger_path=f)


def test_ab_ledger_list_reads_old_rows_without_video_id(tmp_path: Path, capsys):
    from tools.long_packaging.ab_ledger import main
    f = tmp_path / "ab.jsonl"
    f.write_text('{"video": "L_cu"}\n{"yt": "yt_cu", "start_date": null, "ctr": null, "notes": null}\n{"winner": "A"}\n', encoding="utf-8")
    assert main(["list", "--file", str(f)]) == 0
    rows = [[c.strip() for c in x.split("|")] for x in capsys.readouterr().out.splitlines() if "|" in x][1:]
    assert [(r[0], r[1], r[3]) for r in rows] == [("L_cu", "-", "-"), ("yt_cu", "-", "-"), ("-", "-", "A")]
