"""Cụm chặn của VSD: "biển động" (sóng to) qua, "biển Đông" vẫn bị chặn."""
import unicodedata

import pytest

from pipelines.vsd.auto import rules


@pytest.mark.parametrize("text", ["sẽ có hôm biển động", "Biển động, thuyền nằm bờ", "BIỂN ĐỘNG",
                                  unicodedata.normalize("NFD", "để dành cho ngày biển động")])
def test_bien_dong_song_to_duoc_qua(text):
    assert rules.blocked_terms(text) == []


@pytest.mark.parametrize("text", ["biển Đông", "BIỂN ĐÔNG", "bien dong", "Biển Đông hôm nay biển động",
                                  unicodedata.normalize("NFD", "ra Biển Đông")])
def test_bien_dong_lanh_tho_van_chan(text):
    assert rules.blocked_terms(text) == ["bien dong"]


def test_nha_que_van_chan():
    assert rules.blocked_terms("món nhà quê") == ["nha que"]
