"""webauto studio abtest: kiểm đầu vào và nhận trạng thái; không trình duyệt, không mạng."""
import pytest

from webauto import studio_abtest as ab
from webauto.cli import build_parser


def _img(tmp_path, name, data=b"\xff\xd8jpeg"):
    p = tmp_path / name
    p.write_bytes(data)
    return p


def test_check_args_ok(tmp_path):
    a, b = _img(tmp_path, "b.jpg"), _img(tmp_path, "c.jpg", b"\xff\xd8other")
    assert [p.name for p in ab.check_args("studio_bud", "5_DNjpFfO38", [a, b])] == ["b.jpg", "c.jpg"]


@pytest.mark.parametrize("profile,video,n", [("../x", "Io70QtQ1yP8", 1), ("studio", "short", 1), ("studio", "Io70QtQ1yP8", 3)])
def test_check_args_rejects(tmp_path, profile, video, n):
    files = [_img(tmp_path, f"{i}.jpg", bytes([i]) * 10) for i in range(n)]
    with pytest.raises(ValueError):
        ab.check_args(profile, video, files)


def test_check_args_rejects_missing_dup_and_big(tmp_path):
    with pytest.raises(ValueError):
        ab.check_args("studio", "Io70QtQ1yP8", [tmp_path / "none.jpg"])
    a, b = _img(tmp_path, "a.jpg"), _img(tmp_path, "b.jpg")
    with pytest.raises(ValueError):
        ab.check_args("studio", "Io70QtQ1yP8", [a, b])
    big = _img(tmp_path, "big.jpg", b"x" * (2 * 1024 * 1024 + 1))
    with pytest.raises(ValueError):
        ab.check_args("studio", "Io70QtQ1yP8", [big])


def test_running_text_both_languages():
    assert ab.is_running("A/B Test report\nTest running...")
    assert ab.is_running("Báo cáo Thử nghiệm A/B\nThử nghiệm đang chạy...")
    assert not ab.is_running("Test and compare your thumbnails and titles")


def test_ui_labels_both_languages():
    assert ab.THUMB_ONLY.fullmatch("Thumbnail only") and ab.THUMB_ONLY.fullmatch("Chỉ hình thu nhỏ")
    assert ab.ADD.fullmatch("Add thumbnail") and ab.ADD.fullmatch("Thêm hình thu nhỏ")
    assert ab.NEW_TEST.fullmatch("New test") and ab.NEW_TEST.fullmatch("Thử nghiệm mới")
    assert ab.CONFIRM_NEW.fullmatch("Tiếp tục") and ab.CANCEL.fullmatch("Hủy") and ab.CANCEL.fullmatch("Cancel")


def test_cli_wired_default_is_dry_and_headless():
    args = build_parser().parse_args(["studio", "abtest", "studio", "Io70QtQ1yP8", "b.jpg"])
    assert args.go is False and args.headed is False and args.thumbs == ["b.jpg"]
    assert build_parser().parse_args(["studio", "abtest-login", "studio_bud"]).profile == "studio_bud"


def test_check_args_rejects_empty_file(tmp_path):
    with pytest.raises(ValueError):
        ab.check_args("studio", "Io70QtQ1yP8", [_img(tmp_path, "z.jpg", b"")])


def test_check_profile_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(ab, "PROFILES", tmp_path)
    with pytest.raises(ValueError, match="abtest-login"):
        ab.check_profile("studio")
    (tmp_path / "studio").mkdir()
    assert ab.check_profile("studio") == tmp_path / "studio"


def test_run_abtest_validates_before_browser(tmp_path, monkeypatch):
    monkeypatch.setattr(ab, "PROFILES", tmp_path)
    img = _img(tmp_path, "b.jpg")
    with pytest.raises(ValueError, match="abtest-login"):
        ab.run_abtest("studio", "Io70QtQ1yP8", [img])


def test_wait_polls_until_true():
    calls = iter([False, False, True])
    assert ab._wait(lambda: next(calls), timeout=2, step=0.01)
    assert not ab._wait(lambda: False, timeout=0.05, step=0.01)
