"""webauto studio abresult: phân tích chữ và rào nút bấm. Không trình duyệt.

CHỮ MẪU LÀ GIẢ ĐỊNH về báo cáo Test & Compare của Studio (chưa đo trên báo cáo thật); chỉ dùng để khoá hành vi hàm thuần.
"""
import pytest

from webauto import studio_abresult as ar
from webauto.cli import build_parser

WIN_EN = "Test complete\nWinner: Thumbnail 2\nThumbnail 1\nWatch time share 38.5%\nThumbnail 2\nWatch time share 61,5%"
WIN_VI = "Thử nghiệm đã hoàn tất\nNgười chiến thắng: Hình thu nhỏ 3\nHình thu nhỏ 2  30%\nHình thu nhỏ 3  55.5%"
TIE_EN = "Test complete\nYour options performed about the same\nThumbnail 1 50%\nThumbnail 2 50%"
TIE_VI = "Thử nghiệm đã hoàn tất\nCác phương án có hiệu quả tương đương"
INCON = "Test complete\nInconclusive: not enough data"


def test_winner_en_and_shares():
    r = ar.parse_report(WIN_EN)
    assert r["status"] == "winner" and r["winner"] == "t2"
    assert r["shares"] == {"t1": 38.5, "t2": 61.5}


def test_winner_vi():
    r = ar.parse_report(WIN_VI)
    assert (r["status"], r["winner"]) == ("winner", "t3") and r["shares"]["t3"] == 55.5


def test_original_wins():
    assert ar.parse_report("Test complete\nOriginal won")["winner"] == "t1"


@pytest.mark.parametrize("text,status", [(TIE_EN, "tie"), (TIE_VI, "tie"), (INCON, "inconclusive"),
                                         ("Test running...", "running"), ("Thử nghiệm đang chạy", "running"),
                                         ("Test hasn't started", "not_started"), ("Test complete", "ended"),
                                         ("", "unknown"), ("chữ lạ không liên quan", "unknown"),
                                         ("Please verify you are human (captcha)", "unknown")])
def test_status(text, status):
    assert ar.parse_report(text)["status"] == status


def test_blocked():
    assert ar.is_blocked("https://accounts.google.com/signin/v2", "")
    assert ar.is_blocked("https://studio.youtube.com/", "unusual traffic from your network")
    assert not ar.is_blocked("https://studio.youtube.com/video/x/edit", "Test running")


def test_suggest_only_for_clear_results():
    s = ar.suggest_record("Io70QtQ1yP8", ar.parse_report(WIN_EN))
    assert s == "python scripts/ab_log.py record --video=Io70QtQ1yP8 --result win --winner t2 --share 61.5"
    assert "--result tie" in ar.suggest_record("v", ar.parse_report(TIE_EN))
    assert "--result none" in ar.suggest_record("v", ar.parse_report(INCON))
    assert ar.suggest_record("v", ar.parse_report("Test running")) is None
    assert ar.suggest_record("v", ar.parse_report("???")) is None


def test_allowed_clicks_exact_and_safe():
    assert set(ar.ALLOWED_CLICKS) == {"old_ab_button", "experiments", "select_ab", "view_report", "cancel", "close"}
    for bad in ("save", "done", "set_test", "continue", "stop_test", "delete", "set_thumbnail", "apply"):
        assert bad not in ar.ALLOWED_CLICKS


class _Loc:
    def __init__(self):
        self.n = 0

    @property
    def first(self):
        return self

    def click(self):
        self.n += 1


def test_press_refuses_unlisted_buttons():
    loc, clicks = _Loc(), []
    for bad in ("save", "done", "continue", "stop_test", "delete", "set_thumbnail"):
        with pytest.raises(RuntimeError):
            ar._press(None, bad, loc, clicks)
    assert loc.n == 0 and clicks == []
    ar._press(None, "cancel", loc, clicks)
    assert loc.n == 1 and clicks == ["cancel"]


def test_code_clicks_only_through_press():
    import inspect
    src = inspect.getsource(ar)
    assert src.count(".click(") == 1   # chỉ trong _press


def test_cli_wired():
    a = build_parser().parse_args(["studio", "abresult", "studio_cl", "Io70QtQ1yP8", "5_DNjpFfO38", "--out", "k.json"])
    assert a.videos == ["Io70QtQ1yP8", "5_DNjpFfO38"] and a.out == "k.json" and a.headed is False


def test_rejects_bad_ids():
    with pytest.raises(ValueError):
        ar.run_abresult("studio_cl", ["short"], "k.json")
    with pytest.raises(ValueError):
        ar.run_abresult("../x", ["Io70QtQ1yP8"], "k.json")


# --- Chữ thật đo trên Studio 25/12/2026 (tiêu đề đã rút gọn) ---
def _bao_cao(dau, khoi, cuoi, nhan="Tỷ lệ thời gian xem"):
    than = "".join(f"21:32\nTiêu đề bài 2 tới 40%\nTên kênh\n{so}\n{nhan}\n{duoi}" for so, duoi in khoi)
    return f"Chỉ hình thu nhỏ\nBáo cáo Thử nghiệm A/B\n{dau}\n{than}{cuoi}\n"


def test_do_that_co_nhanh_thang():
    t = _bao_cao("Đã có hình tốt nhất!", [("27,6%", "Chọn hình này\n"), ("52%", "Hình tốt nhất\n"), ("20,4%", "Chọn hình này\n")],
                 "Thử nghiệm đã kết thúc. Thời gian thử nghiệm: từ lúc 20:00")
    assert ar.parse_report(t) == {"status": "winner", "winner": "t2", "shares": {"t1": 27.6, "t2": 52.0, "t3": 20.4}}


def test_do_that_khong_du_luot_hien_thi():
    vi = _bao_cao("Không đủ số lượt hiển thị để xác định lựa chọn tốt nhất", [("—", ""), ("—", "Chọn hình này\n"), ("—", "Chọn hình này\n")],
                  "Thử nghiệm đã kết thúc.")
    en = _bao_cao("Not enough impressions to declare a winner", [("—", ""), ("—", "Set this option\n")], "Test finished. Ran from",
                  "Watch time share")
    for t in (vi, en):
        assert ar.parse_report(t) == {"status": "inconclusive", "winner": None, "shares": {}}


def test_do_that_hop_thiet_lap_la_khong_co_thu_nghiem():
    t = "Experiments\nA/B test\nTitle only\n2nd title and thumbnail are required\nBack\nSet test"
    assert ar.parse_report(t)["status"] == "no_test"
    assert ar.suggest_record("abcdefghijk", ar.parse_report(t)) is None


def test_mau_mo_hop_dung_duoc():
    assert ar.OPENED.search("Test running") and ar.OPENED.search("Start a new experiment?")
