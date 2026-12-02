import hf_batch_render as H


def test_xoay_theo_ma_video_va_on_dinh():
    a = H.footer_for({"series": "bud", "id": "L_bw_a1_khongu"})
    assert a == H.footer_for({"series": "bud", "id": "L_bw_a1_khongu"})      # render lại vẫn câu cũ
    seen = {H.footer_for({"series": "bud", "id": f"L_bud_{i}"}) for i in range(60)}
    assert len(seen) >= 5 and seen <= set(H.FOOTER_VARIANTS["bud"])


def test_plan_ghi_footer_thi_giu():
    assert H.footer_for({"series": "fs", "id": "x", "footer": "Câu riêng"}) == "Câu riêng"


def test_kenh_khong_xoay_dung_footer_cu():
    assert H.footer_for({"series": "law", "id": "x"}) == H.FOOTER["law"]


def test_cau_ngan_va_fs_chi_mot_cau_tham_khao():
    for series, vs in H.FOOTER_VARIANTS.items():
        assert vs[0] == H.FOOTER[series]                 # câu cũ vẫn trong bộ
        assert all(len(v) <= 72 for v in vs)
    assert sum("tham khảo" in v for v in H.FOOTER_VARIANTS["fs"]) == 1


def _key(row):
    segs = [{"start": 0.0, "end": 2.0, "words": []}, {"start": 2.0, "end": 4.0, "words": []}]
    return H.chapter_key(row, 0, 2, 0.0, 4.0, "looks", segments=segs)


def _row(**kw):
    return {"script": ["Câu một.", "Câu hai."], "style": "dongho_long", "series": "bud", "id": "x", **kw}


def test_khoa_chuong_doi_khi_chan_trang_doi():
    a = _key(_row(footer="Đọc kinh nơi sách, hiểu kinh nơi tâm"))
    b = _key(_row(footer="Ngón tay chỉ trăng, đâu phải là trăng"))
    assert a != b                                        # chương cũ không bị dùng lại với câu cũ


def test_chan_trang_mac_dinh_giu_khoa_cu():
    # câu mặc định không thêm gì vào khoá -> cache chương đã có vẫn dùng được
    plain = {k: v for k, v in _row().items()}
    plain["id"] = "khong_quan_trong"
    # id khác nhưng cùng chân trang mặc định (ghi rõ) -> khoá giống nhau
    assert _key({**plain, "footer": H.FOOTER["bud"]}) == _key({**_row(), "footer": H.FOOTER["bud"]})
    assert _key(_row(footer=H.FOOTER["bud"])) == _key({**_row(), "footer": H.FOOTER["bud"]})


def test_variant_chon_dung_bo_cua_kenh():
    assert H.footer_for({"series": "fs", "id": "L_fs_2027_thantythin"}) in H.FOOTER_VARIANTS["fs"]
    assert H.footer_for({"series": "bud", "id": "L_bw_c2_patacara"}) in H.FOOTER_VARIANTS["bud"]
