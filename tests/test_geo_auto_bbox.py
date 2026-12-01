import pytest

import hf_geo


def test_bbox_tu_tinh_theo_nuoc_va_ghim():
    # 02/12: plan BUD tự sinh map India không có bbox -> render chương lỗi KeyError('bbox')
    out = hf_geo.bake({"type": "map", "countries": ["India"],
                       "pins": [{"name": "Ấn Độ", "lon": 82.75, "lat": 21.12}]})
    x0, y0, x1, y1 = out["bbox"]
    assert x0 < 70 and x1 > 95 and y0 < 9 and y1 > 34      # phủ trọn Ấn Độ
    assert x0 < 82.75 < x1 and y0 < 21.12 < y1
    assert out["_geo"]["countries"][0]["d"]


def test_viet_nam_van_dung_khung_quoc_gia():
    assert hf_geo.bake({"type": "map", "countries": ["Vietnam"]})["bbox"] == list(hf_geo.VN_NATIONAL_BBOX)


def test_khong_co_gi_de_tinh_van_bao_loi():
    with pytest.raises(KeyError, match="không có nước chính hay ghim"):
        hf_geo.bake({"type": "map", "context": ["India"]})


def test_chi_co_ghim_va_ghim_ngoai_nuoc():
    one = hf_geo.bake({"type": "map", "pins": [{"name": "Xá Vệ", "lon": 82.04, "lat": 27.51}]})["bbox"]
    assert one == [81.04, 26.51, 83.04, 28.51]          # ghim đơn: nới tối thiểu 1 độ, không chia 0
    wide = hf_geo.bake({"type": "map", "countries": ["Nepal"], "pins": [{"name": "Bồ Đề Đạo Tràng", "lon": 84.99, "lat": 24.69}]})["bbox"]
    assert wide[1] < 24.69                                # khung kéo xuống phủ ghim nằm ngoài Nepal


def test_viet_nam_lam_nen_thi_tu_tinh():
    bb = hf_geo.bake({"type": "map", "countries": ["India"], "context": ["Vietnam"]})["bbox"]
    assert bb != list(hf_geo.VN_NATIONAL_BBOX) and bb[0] < 70


def test_vi_do_cuc_khong_vuot_85():
    bb = hf_geo.bake({"type": "map", "pins": [{"name": "a", "lon": 0, "lat": 84.5}, {"name": "b", "lon": 1, "lat": -84.9}]})["bbox"]
    assert -85 <= bb[1] and bb[3] <= 85
