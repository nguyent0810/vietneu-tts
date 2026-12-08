"""niche_regex CK/CL (08/12): đủ rộng để giữ đối thủ thật, không khớp tiêu đề bẫy lạc ngách (regex dùng chung cho radar)."""
import pytest

from intel import config


def _hit(kenh, title):
    return any(pattern.search(title) for pattern in config.load_all()[kenh].niche)


@pytest.mark.parametrize("title", [
    "5 kênh đầu tư an toàn cho người mới", "Kinh tế Việt Nam 2027 sẽ ra sao", "Có nên mua vàng SJC lúc này",
    "Bất động sản tỉnh lẻ: cơ hội hay bẫy", "Tài chính cho người lương 10 triệu", "Giá vàng hôm nay tăng mạnh"])
def test_ck_khop_tieu_de_tai_chinh(title):
    assert _hit("ck", title)


@pytest.mark.parametrize("title", [
    "Huy chương vàng SEA Games của tuyển nữ", "Nhạc vàng bolero hay nhất", "Giờ vàng khuyến mãi 12.12", "Nút vàng YouTube đầu tiên"])
def test_ck_khong_khop_vang_lac_ngach(title):
    assert not _hit("ck", title)


@pytest.mark.parametrize("title", [
    "Kỳ án ở Sài Gòn 1990", "Kì án ngôi nhà số 7", "Hung thủ để lại dấu vết gì", "Án mạng đêm mưa",
    "Truy nã đặc biệt 20 năm", "Bí ẩn vụ mất tích ở Đà Lạt"])
def test_cl_khop_tieu_de_toi_pham(title):
    assert _hit("cl", title)


@pytest.mark.parametrize("title", [
    "Nạn nhân bão lũ miền Trung cần giúp đỡ", "Thủ phạm gây ung thư và mất ngủ", "Du khách mất tích khi leo núi"])
def test_cl_khong_khop_tieu_de_bay(title):
    assert not _hit("cl", title)
