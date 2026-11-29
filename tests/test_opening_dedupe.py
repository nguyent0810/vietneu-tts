import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "long"))
import opening_dedupe as D  # noqa: E402


def _plan(d, pid, lines, series="fs"):
    (d / f"plan_{pid}.json").write_text(json.dumps([{"id": pid, "series": series, "script": lines}], ensure_ascii=False))


def test_flags_same_opening_and_name(tmp_path):
    base = ["Giữa trưa nắng gắt, Minh rút cuộn thước dây thép lại.", "Hôm ấy Minh nhìn mảnh đất trống.", "Vợ hỏi Minh có ký không."]
    _plan(tmp_path, "L_a", base)
    _plan(tmp_path, "L_b", ["Bến xe lúc năm giờ sáng lạnh ngắt.", "Chị Hoa kéo vali.", "Xe chưa tới."])
    _plan(tmp_path, "L_c", ["Đêm giao thừa, tiếng pháo xa.", "Bà Cúc thắp nén nhang.", "Gió lạnh."])
    mine = ["Giữa trưa nắng hanh, Minh kéo cuộn thước dây thép dọc tường.", "Rồi Minh đo lại.", "Vợ gọi Minh vào."]
    errs = D.check("L_new", mine, "fs", d=tmp_path)
    assert any(e.startswith("MO_DAU_TRUNG L_a") for e in errs)
    assert any(e.startswith("TEN_TRUNG L_a") and "Minh" in e for e in errs)


def test_terms_and_other_series_ignored(tmp_path):
    _plan(tmp_path, "L_a", ["Tuổi Dần gặp Thiên Đức.", "Người tuổi Dần đi chợ.", "Tuổi Dần vui."])
    _plan(tmp_path, "L_bud", ["Giữa trưa nắng gắt, Minh rút cuộn thước dây.", "Minh.", "Minh."], series="bud")
    mine = ["Giữa trưa nắng gắt, Minh rút cuộn thước dây.", "Tuổi Dần gặp Thiên Đức.", "Tuổi Dần, tuổi Dần."]
    assert D.check("L_new", mine, "fs", d=tmp_path) == []
