"""Nhánh A/B 'không thẻ chữ' của Short VSD giai thoại: spec `"hook_card": false` cho mở thẳng bằng cảnh tư liệu (pan_tour)."""
import studio


def _scenes(first):
    return [{"device": first}, {"device": "stamp"}, {"device": "split"}, {"device": "close"}]


def test_pan_tour_first_warns_by_default():
    assert any("thiết bị móc" in w for w in studio.variety(_scenes("pan_tour"), "vsd", False))


def test_pan_tour_first_allowed_when_no_card():
    assert not any("thiết bị móc" in w for w in studio.variety(_scenes("pan_tour"), "vsd", False, True))


def test_no_card_does_not_allow_other_non_hook_openers():
    assert any("thiết bị móc" in w for w in studio.variety(_scenes("split"), "vsd", False, True))


def test_hook_first_unchanged():
    assert not any("thiết bị móc" in w for w in studio.variety(_scenes("hook_slam"), "vsd", False))
