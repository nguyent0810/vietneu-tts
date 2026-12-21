"""score_predictions.actual_views đọc được video_x_day dạng dict (mới) và dạng list + columnHeaders (cũ). Dữ liệu giả."""
import importlib.util
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_predictions", ROOT / "scripts" / "score_predictions.py")
sp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sp)

VIDEOS = [{"id": "v1", "published_at": "2030-01-01T10:00:00Z"}]
END = date(2030, 2, 28)


def test_rows_dang_dict_khong_keyerror():
    rows = [{"day": f"2030-01-{d:02d}", "views": 10} for d in range(1, 8)]
    got, why = sp.actual_views(VIDEOS, {"v1": {"ok": True, "rows": rows}}, "v1", 7, END)
    assert (got, why) == (70, "")


def test_rows_dang_list_cu_van_doc_duoc():
    block = {"columnHeaders": [{"name": "day"}, {"name": "views"}],
             "rows": [[f"2030-01-{d:02d}", 5] for d in range(1, 8)]}
    got, _ = sp.actual_views(VIDEOS, {"v1": block}, "v1", 7, END)
    assert got == 35


def test_dong_thieu_day_bi_bo_qua():
    rows = [{"views": 99}, {"day": "2030-01-01", "views": 3}]
    got, _ = sp.actual_views(VIDEOS, {"v1": {"rows": rows}}, "v1", 7, END)
    assert got == 3
