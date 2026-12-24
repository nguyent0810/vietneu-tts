"""#806: `media_plan check` bắt tên cine.cam sai (15/12 `pan_r` làm hỏng ch08 Cấp Cô Độc)."""
from hyperframes_bridge import CINE_CAMS
from tools.long import media_plan as M


def test_cine_cam_valid_names_pass():
    row = {"media": {str(i + 1): {"path": "a.png", "cine": {"cam": cam}} for i, cam in enumerate(CINE_CAMS)}}
    assert M.cine_cam_problems(row) == []


def test_cine_cam_wrong_name_reported_with_line_number_including_cuts():
    row = {"media": {"3": {"path": "a.png", "cine": {"cam": "pan_r"}},
                     "5": {"path": "b.png", "cuts": [{"path": "c.png", "cine": {"cam": "zoom"}}]},
                     "7": {"path": "d.png", "cine": {"depth": True}}}}
    msgs = M.cine_cam_problems(row)
    assert len(msgs) == 2
    assert "câu 3" in msgs[0] and "'pan_r'" in msgs[0]
    assert "câu 5" in msgs[1] and "'zoom'" in msgs[1]
