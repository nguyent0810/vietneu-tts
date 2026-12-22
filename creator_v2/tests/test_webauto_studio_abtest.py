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
    assert ab.is_running("Báo cáo Thử nghiệm A/B\nThử nghiệm chưa bắt đầu")
    assert ab.is_running("A/B Test report\nTest hasn't started")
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


def test_title_modes_and_checks(tmp_path):
    img = _img(tmp_path, "b.jpg")
    assert ab.mode_for(1, 0) == "thumb" and ab.mode_for(0, 1) == "title" and ab.mode_for(1, 1) == "both"
    with pytest.raises(ValueError):
        ab.mode_for(2, 1)
    with pytest.raises(ValueError):
        ab.mode_for(0, 0)
    assert ab.check_args("studio", "Io70QtQ1yP8", [], ["Tiêu đề mới"]) == []
    assert [p.name for p in ab.check_args("studio", "Io70QtQ1yP8", [img], ["T2"])] == ["b.jpg"]
    for bad in (["x" * 101], ["a", "a"], ["<b>"], ["a", "b", "c"]):
        with pytest.raises(ValueError):
            ab.check_titles(bad)


def test_title_box_both_languages():
    sel = ab.title_box(2)
    assert 'aria-label="Add title 2"' in sel and 'aria-label="Thêm tiêu đề 2"' in sel
    assert ab.TITLE_ONLY.fullmatch("Chỉ tiêu đề") and ab.BOTH.fullmatch("Title and thumbnail")


def test_cli_titles_only():
    args = build_parser().parse_args(["studio", "abtest", "studio", "Io70QtQ1yP8", "--title2", "Tiêu đề B"])
    assert args.thumbs == [] and args.title2 == "Tiêu đề B" and args.title3 is None


def test_cli_titles_rules():
    assert ab.cli_titles("A", None) == ["A"] and ab.cli_titles("A", "B") == ["A", "B"]
    assert ab.cli_titles(None, None) == []
    with pytest.raises(ValueError):
        ab.cli_titles(None, "B")
    with pytest.raises(ValueError):
        ab.cli_titles("", None)


def test_titles_reject_newline_and_boundaries():
    assert ab.check_titles(["x" * 100]) == ["x" * 100]
    for bad in (["a\nb"], ["a\rb"], [None], ["   "]):
        with pytest.raises(ValueError):
            ab.check_titles(bad)
    assert ab.TITLE_ONLY.fullmatch("Title only") and ab.BOTH.fullmatch("Tiêu đề và hình thu nhỏ")


def test_pending_dialog_text():
    assert ab.is_pending("Start a new experiment?\nThis deletes your current experiment.")
    assert ab.is_pending("Bắt đầu thử nghiệm mới?")
    assert not ab.is_pending("Test and compare your thumbnails and titles")


@pytest.mark.parametrize("text", ["Test hasn't started yet", "Test hasn\u2019t started yet"])
def test_running_matches_straight_and_curly_apostrophe(text):
    assert ab.RUNNING.search(text)


def test_new_experiments_entry_labels():
    assert ab.EXPERIMENTS.fullmatch("Experiments") and ab.EXPERIMENTS.fullmatch("Thử nghiệm")
    assert not ab.EXPERIMENTS.fullmatch("Get suggestions")
    assert ab.SELECT_AB == "#select-ab-test-button button"


def test_view_test_report_button_both_languages():
    assert ab.REPORT_BTN.fullmatch("View test report") and ab.REPORT_BTN.fullmatch("Xem báo cáo thử nghiệm")
    assert not ab.REPORT_BTN.fullmatch("Experiments")


def test_not_started_only_matches_pending_tests():
    from webauto import studio_abtest as sa
    assert sa.is_not_started("Thử nghiệm chưa bắt đầu")
    assert sa.is_not_started("Test hasn’t started")
    # bài đang chạy hoặc đã xong thì không được coi là thay được
    for t in ("Thử nghiệm đang chạy", "Test running", "Thử nghiệm đã hoàn tất", "", None):
        assert not sa.is_not_started(t)


def test_replace_pending_is_off_by_default():
    import argparse
    import inspect
    from webauto import studio_abtest as sa
    assert inspect.signature(sa.run_abtest).parameters["replace_pending"].default is False
    ap = argparse.ArgumentParser()
    sa.add_parser(ap.add_subparsers())
    base = ["abtest", "studio_cl", "abcdefghijk", "b.jpg"]
    assert ap.parse_args(base).replace_pending is False
    assert ap.parse_args(base + ["--replace-pending"]).replace_pending is True
