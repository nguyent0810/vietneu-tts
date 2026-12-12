from pathlib import Path

import pytest

from tools.long import sonnet_v3 as S

PROMPT = """VAI TRÒ
x
QUY TẮC
1. Nhịp điệu và Hơi thở:
◦ Ưu tiên câu ngắn và câu đơn (trung bình 12–18 từ/câu).
2. Xử lý thông tin cho thính giác:
◦ một con số
MỞ BÀI KHÁC CÁC BÀI GẦN ĐÂY
y
=== DỮ KIỆN ===
Tết là 6/2/2027.

Hãy bắt đầu viết kịch bản ngay bây giờ."""


def test_adapt_replaces_short_sentence_rule_and_inserts_sample():
    out = S.adapt_prompt(PROMPT, "Đoạn giọng mẫu.")
    assert "Ưu tiên câu ngắn" not in out
    assert "dòng chảy liền" in out and "tối đa ba mục" in out
    assert "2. Xử lý thông tin cho thính giác:" in out
    assert out.index("GIỌNG MẪU") < out.index("MỞ BÀI KHÁC CÁC BÀI GẦN ĐÂY")
    assert '"Đoạn giọng mẫu."' in out
    assert out.endswith("Hãy bắt đầu viết kịch bản ngay bây giờ.")


def test_adapt_without_sample_keeps_anchor_once():
    out = S.adapt_prompt(PROMPT, None)
    assert "GIỌNG MẪU" not in out and out.count("MỞ BÀI KHÁC CÁC BÀI GẦN ĐÂY") == 1


def test_adapt_rejects_non_v3_prompt():
    with pytest.raises(ValueError):
        S.adapt_prompt("viết đi", None)


def test_revise_prompt_carries_facts_and_draft_only():
    r = S.revise_prompt(PROMPT, "  Bản nháp.  ")
    assert "Tết là 6/2/2027." in r
    assert "Hãy bắt đầu viết" not in r
    assert r.rstrip().endswith("=== BẢN NHÁP ===\nBản nháp.")
    assert "VAI TRÒ" not in r                     # lượt hai không mang luật của lượt một


def test_run_sonnet_runs_outside_repo(monkeypatch, tmp_path):
    seen = {}

    class R:
        returncode = 0
        stdout = "lời"
        stderr = ""

    def fake_run(cmd, **kw):
        seen.update(cmd=cmd, cwd=kw["cwd"], input=kw["input"], encoding=kw.get("encoding"))
        return R()
    monkeypatch.setattr(S.subprocess, "run", fake_run)
    assert S.run_sonnet("p") == "lời"
    assert seen["cmd"][1:] == ["-p", "--model", "sonnet"] and seen["cmd"][0].endswith(("claude", "claude.cmd", "claude.exe"))
    repo = Path(S.__file__).resolve().parents[2]
    assert not Path(seen["cwd"]).resolve().is_relative_to(repo) and "sonnet_v3_" in seen["cwd"]
    assert seen["encoding"] == "utf-8"


def test_run_sonnet_empty_output_raises(monkeypatch):
    class R:
        returncode = 0
        stdout = "  "
        stderr = ""
    monkeypatch.setattr(S.subprocess, "run", lambda *a, **k: R())
    with pytest.raises(RuntimeError):
        S.run_sonnet("p")


def test_run_sonnet_nonzero_exit_raises(monkeypatch):
    class R:
        returncode = 1
        stdout = "có chữ"
        stderr = "lỗi"
    monkeypatch.setattr(S.subprocess, "run", lambda *a, **k: R())
    with pytest.raises(RuntimeError):
        S.run_sonnet("p")


def test_adapt_rejects_end_before_start():
    bad = PROMPT.replace("1. Nhịp điệu và Hơi thở:", "TMP").replace("2. Xử lý thông tin cho thính giác:", "1. Nhịp điệu và Hơi thở:", 1)
    bad = bad.replace("QUY TẮC", "QUY TẮC\n2. Xử lý thông tin cho thính giác:")
    bad = bad.replace("TMP", "")
    with pytest.raises(ValueError):
        S.adapt_prompt(bad, None)


def test_adapt_rejects_missing_anchor_when_sample_given():
    with pytest.raises(ValueError):
        S.adapt_prompt(PROMPT.replace("MỞ BÀI KHÁC CÁC BÀI GẦN ĐÂY", "MỞ BÀI"), "mẫu")


def test_missing_facts_and_long_dai_rejected_before_any_call():
    with pytest.raises(ValueError):
        S.adapt_prompt(PROMPT.replace("=== DỮ KIỆN ===", "DỮ KIỆN"), None)
    with pytest.raises(ValueError):
        S.adapt_prompt(PROMPT.replace("y\n", "Lượt này viết từ đầu tới hết hồi thứ hai rồi dừng.\n"), None)
    with pytest.raises(ValueError):
        S.revise_prompt("không có dữ kiện", "nháp")


def test_revise_drops_everything_after_start_line():
    r = S.revise_prompt(PROMPT + "\n\n---\nLƯỢT HAI (chỉ gửi khi...)", "nháp")
    assert "LƯỢT HAI" not in r


def _real_template_prompt():
    repo = Path(S.__file__).resolve().parents[2]
    t = (repo / "docs/prompts/long-v3/khuon_long_vua.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
    import re
    return re.sub(r"\{[A-Z_]+\}", "x", t)


def test_real_v3_template_adapts():
    p = _real_template_prompt()
    out = S.adapt_prompt(p, "mẫu giọng")
    assert "Ưu tiên câu ngắn" not in out and "dòng chảy liền" in out and "GIỌNG MẪU" in out
    assert "2. Xử lý thông tin cho thính giác:" in out
    assert "=== BẢN NHÁP ===" in S.revise_prompt(p, "nháp")


def test_main_end_to_end(monkeypatch, tmp_path):
    calls = []

    def fake(text, model="sonnet", timeout=1800):
        calls.append(text)
        return "NHÁP MỘT" if len(calls) == 1 else "BẢN CUỐI"
    monkeypatch.setattr(S, "run_sonnet", fake)
    (tmp_path / "p.txt").write_text(PROMPT, encoding="utf-8")
    (tmp_path / "s.txt").write_text("mẫu", encoding="utf-8")
    out = tmp_path / "o"
    assert S.main(["--prompt", str(tmp_path / "p.txt"), "--sample", str(tmp_path / "s.txt"), "--out", str(out)]) == 0
    assert (out / "draft.txt").read_text(encoding="utf-8") == "NHÁP MỘT"
    assert (out / "prose.txt").read_text(encoding="utf-8") == "BẢN CUỐI"
    assert "GIỌNG MẪU" in (out / "prompt_sonnet.txt").read_text(encoding="utf-8")
    assert "NHÁP MỘT" in calls[1] and "Tết là 6/2/2027." in calls[1]


def test_main_bad_prompt_makes_no_call(monkeypatch, tmp_path):
    monkeypatch.setattr(S, "run_sonnet", lambda *a, **k: pytest.fail("không được gọi model"))
    (tmp_path / "p.txt").write_text("viết đi", encoding="utf-8")
    with pytest.raises(ValueError):
        S.main(["--prompt", str(tmp_path / "p.txt"), "--out", str(tmp_path / "o")])
