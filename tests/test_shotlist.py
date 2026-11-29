"""PR1 shotlist: tách beat, gán vai, quota, luật factpack, run ≤2, schema, ghi file (test đỏ trước khi viết code)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.long import shotlist as S  # noqa: E402

SCRIPT = [
    "Còn đúng hai mươi lăm ngày nữa là tới hạn đặt cọc thợ, tờ lịch trên tường tiệm may nhỏ của Thảo đã bị gạch chéo kín nửa trang.",
    "Tối nay chú Hòa ghé qua, ngồi xuống chiếc ghế đẩu cạnh bàn máy may, nheo mắt nhìn mảng tường loang ẩm sau lưng cháu gái.",
    "Thảo ôm chặt cuộn bản vẽ cải tạo tầng dưới, mảnh phấn may vẫn còn kẹp hờ giữa hai ngón tay.",
    "Chú Hòa lắc đầu, bảo điều đó mới đúng có một nửa.",
    "Chú Hòa rót hai cốc nước lọc, cười hiền rồi nói.",
    "Chú Hòa cầm cuốn sổ nhỏ Thảo ghi vội tuổi mấy người trong nhà, lật nhanh một lượt.",
    "Ánh mắt chú bỗng khựng lại chừng nửa nhịp ở dòng gần cuối.",
    "Cả sáu năm sinh tuổi Dần bước vào năm 2027 đều không phạm Tam Tai, không phạm Thái Tuế.",
    "Nhưng cả sáu năm sinh đều chạm cung kiêng của **Hoang Ốc**, và phần lớn còn vướng thêm Kim Lâu.",
    "**Tuổi Dần năm 2027 có gì đáng lưu ý?**",
    "Chú Hòa nhìn Thảo rồi nói tiếp về chuyện nhà.",
    "Năm 2027 là năm Đinh Mùi, nạp âm Thiên Hà Thủy, nghe tên đã gợi ra làn nước mưa từ trời cao đổ xuống.",
    "Bản mệnh của Thảo là Lư Trung Hỏa, giống như ngọn lửa ủ sâu trong lò.",
    "Tờ lịch trên tường vẫn còn đó, gạch chéo thêm một ngày.",
]
FACT = (
    "# Factpack tuổi Dần năm 2027 Đinh Mùi\n\n"
    "Năm xét: Đinh Mùi 2027, nạp âm Thiên Hà Thủy, Tết 06/02/2027.\n\n"
    "| Năm sinh | Can chi | Tuổi mụ | Nạp âm sinh | Quan hệ | Sao nam / hạn | Sao nữ / hạn | Kim Lâu | Hoang Ốc | Tam Tai | Chi | Thái Tuế |\n"
    "|---|---|---|---|---|---|---|---|---|---|---|---|\n"
    "| 1986 | Bính Dần | 42 | Lư Trung Hỏa | Thủy khắc Hỏa | Vân Hớn / Thiên La | La Hầu / Diêm Vương | Kim Lâu Tử | Lục Hoang Ốc (kiêng) | không | bình thường | không phạm |\n"
    "| 1974 | Giáp Dần | 54 | Đại Khê Thủy | Thủy cùng hành | Mộc Đức / Huỳnh Tuyền | Thủy Diệu / Toán Tận | không | Tam Địa Sát (kiêng) | không | bình thường | không phạm |\n"
    "\nTam Tai của nhóm tuổi Dần: các năm Thân, Dậu, Tuất.\n"
)


def row():
    return {"id": "L_fs_test", "series": "fs", "script": list(SCRIPT), "media": {}, "visuals": {}}


def test_factpack_terms_and_fact_lines_never_char():
    terms = S.factpack_terms(FACT)
    assert "thien ha thuy" in terms and "kim lau" in terms and "hoang oc" in terms
    sl = S.build(row(), FACT)
    for b in sl["beats"]:
        for n in b["lines"]:
            if S.has_fact_term(SCRIPT[n - 1], terms):
                assert b["role"] not in ("CHAR", "REACT"), (n, b["role"])


def test_roles_basic():
    sl = S.build(row(), FACT)
    by_line = {n: b for b in sl["beats"] for n in b["lines"]}
    assert by_line[1]["role"] == "ESTAB"          # câu 1 luôn mở bằng hình thiết lập cảnh
    assert by_line[3]["role"] == "INSERT"         # tay + vật
    assert by_line[7]["role"] == "REACT"          # ánh mắt
    assert by_line[8]["role"] == "DATA"           # thuật ngữ factpack
    assert by_line[9]["role"] in ("DATA", "KEY")  # ** + factpack
    assert by_line[10]["role"] == "CHAPTER"
    assert by_line[11]["role"] == "ESTAB"         # sau thẻ chương tái lập cảnh
    assert by_line[13]["role"] == "SYMBOL"        # ẩn dụ "giống như"
    assert by_line[14]["role"] == "CALLBACK"      # mô-típ tờ lịch gọi lại


def test_beats_group_max_three_lines_and_cover_all():
    sl = S.build(row(), FACT)
    covered = [n for b in sl["beats"] for n in b["lines"]]
    assert covered == list(range(1, len(SCRIPT) + 1))
    assert all(1 <= len(b["lines"]) <= 3 for b in sl["beats"])
    assert all(len(b["lines"]) == 1 for b in sl["beats"] if b["role"] in ("CHAPTER", "ESTAB"))


def test_run_and_char_share():
    sl = S.build(row(), FACT)
    roles = [b["role"] for b in sl["beats"]]
    for i in range(2, len(roles)):
        assert not (roles[i] == roles[i - 1] == roles[i - 2]), roles
    share = sum(r == "CHAR" for r in roles) / len(roles)
    assert share <= S.CHAR_MAX_SHARE


def test_sources_quota_and_bible():
    sl = S.build(row(), FACT)
    assert abs(sum(sl["quota"]["target"].values()) - 1.0) < 1e-6
    for b in sl["beats"]:
        assert b["source"] in S.SOURCES
        assert b["hold_s"] > 0
    assert sl["beats"][0]["source"] == "flow"
    assert all(b["source"] == "hf" for b in sl["beats"] if b["role"] == "DATA")
    assert "Thảo" in sl["bible"]["cast"] and "chú Hòa" in sl["bible"]["cast"]
    # Chữ trong thuật ngữ factpack (Thiên Hà Thủy, Lư Trung Hỏa, Vân Hớn) và tên chi không thành nhân vật.
    assert not {"Thủy", "Hỏa", "Hớn", "Dần", "Hòa"} & set(sl["bible"]["cast"])
    assert any("lịch" in p for p in sl["bible"]["props"])
    assert sl["bible"]["llm_todo"]        # chỗ cần LLM được đánh dấu, không bịa
    assert sl["script_sha1"] == S.sha1_lines(SCRIPT)


def test_schema_validate_and_determinism():
    a, b = S.build(row(), FACT), S.build(row(), FACT)
    assert a == b
    assert S.validate(a) == []
    bad = json.loads(json.dumps(a)); bad["beats"][0]["role"] = "HERO"
    assert S.validate(bad)


def test_report_and_write(tmp_path):
    sl = S.build(row(), FACT)
    lines = S.report(sl)
    assert any("CHAR" in x for x in lines) and any("vai" in x.lower() for x in lines)
    out = S.write(sl, tmp_path)
    assert out == tmp_path / "shotlist" / "L_fs_test.json"
    assert json.loads(out.read_text(encoding="utf-8"))["id"] == "L_fs_test"


def test_media_plan_cli_shotlist(tmp_path, capsys):
    from tools.long import media_plan as M
    (tmp_path / "plan_L_fs_test.json").write_text(json.dumps([row()], ensure_ascii=False), encoding="utf-8")
    old = M.DATA
    M.DATA = tmp_path
    try:
        assert M.main(["shotlist", "L_fs_test"]) == 0
        assert not (tmp_path / "shotlist" / "L_fs_test.json").exists()
        assert M.main(["shotlist", "L_fs_test", "--write"]) == 0
        assert (tmp_path / "shotlist" / "L_fs_test.json").exists()
    finally:
        M.DATA = old
    assert "vai" in capsys.readouterr().out.lower()


def test_cast_matches_next_to_punctuation():
    """Review 29/11: tên sát dấu câu ("Thảo." / "Thảo,") vẫn là nhân vật."""
    assert S._cast_in("Bản mệnh của Thảo.", ["Thảo"]) == ["Thảo"]
    assert S._cast_in("Nghe Thảo nói, chú gật đầu", ["Thảo"]) == ["Thảo"]


def test_estab_run_is_never_rewritten():
    """Review 29/11: ba beat ESTAB liền nhau không bị đổi sang PLACE."""
    beats = [{"b": i + 1, "lines": [i + 1], "role": "ESTAB", "role_reason": "", "cast": [], "fact_terms": [], "hold_s": 3.0}
             for i in range(3)]
    S.enforce_rules(beats, [])
    assert [b["role"] for b in beats] == ["ESTAB"] * 3


def test_factpack_for_reads_staging_research_dir(tmp_path):
    """factpack thật nằm ở output/cl_staging/long/research/d25/<key>/factpack.md (DATA = output/cl_staging/long)."""
    fp = tmp_path / "research/d25/c27dan/factpack.md"; fp.parent.mkdir(parents=True); fp.write_text("Kim Lâu", encoding="utf-8")
    assert S.factpack_for("L_fs_d25_c27dan", tmp_path) == "Kim Lâu"
