"""webauto.bing: phần thuần (đọc prompt, kế hoạch trong ngày, crop 16:9, chọn nút kết quả, dừng). Không mở trình duyệt."""
import json

import pytest

from webauto import bing as B, cli


def test_parse_prompt_file_txt_va_json(tmp_path):
    f = tmp_path / "p.txt"
    f.write_text("# c\ncomtam | a com tam stall\nmot canh nua\n", encoding="utf-8")
    jobs = B.parse_prompt_file(f)
    assert jobs[0] == {"stem": "comtam", "prompt": "a com tam stall"} and jobs[1]["stem"].startswith("002_")
    g = tmp_path / "p.json"
    g.write_text(json.dumps(["x y", {"prompt": "z", "name": "zz"}]), encoding="utf-8")
    assert [j["stem"] for j in B.parse_prompt_file(g)] == ["001_x-y", "zz"]
    g.write_text(json.dumps([{"prompt": ""}]), encoding="utf-8")
    with pytest.raises(ValueError):
        B.parse_prompt_file(g)


def test_plan_day_tru_viec_da_xong_va_cat_theo_ngan_sach():
    jobs = [{"stem": s, "prompt": "p"} for s in "abcde"]
    run_, left = B.plan_day(jobs, {"a"}, per_day=3)
    assert [j["stem"] for j in run_] == ["b", "c"] and [j["stem"] for j in left] == ["d", "e"]
    run_, left = B.plan_day(jobs, {"a", "b", "c"}, per_day=3)
    assert run_ == [] and len(left) == 2


def test_crop_box_16x9_tu_3_2():
    l, t, r, b = B.crop_box_16x9(1248, 832)
    assert (l, r) == (0, 1248) and b - t == 702 and t == (832 - 702) // 2
    assert B.crop_box_16x9(1920, 1080) == (0, 0, 1920, 1080)
    l, t, r, b = B.crop_box_16x9(2000, 800)  # rộng hơn 16:9: cắt bề ngang
    assert (t, b) == (0, 800) and r - l == 1422


def test_crop_that_bang_pillow(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    src = tmp_path / "a.png"
    Image.new("RGB", (300, 200), "red").save(src)
    dst = B.crop_to_16x9(src, tmp_path / "a_16x9.png")
    assert Image.open(dst).size[0] == 300
    assert abs(Image.open(dst).size[1] - 169) <= 1


def test_pick_result_controls():
    pre = "#aigc-main > aigc-results-view > aigc-media-viewer"
    btns = [{"selector": f"{pre} > div:nth-of-type(1) > div:nth-of-type(21) > button:nth-of-type({i})", "text": "prompt"} for i in range(1, 5)]
    btns += [{"selector": f"{pre} > aigc-action-bar > div:nth-of-type(1) > acf-button-standard:nth-of-type(2) > button", "text": "Download"},
             {"selector": "#x", "text": "Download"}]
    thumbs, dl = B.pick_result_controls(btns)
    assert len(thumbs) == 4 and thumbs[0].endswith("button:nth-of-type(1)") and "aigc-action-bar" in dl
    assert B.pick_result_controls([]) == ([], None)


def test_stop_reason_va_ten_file():
    assert B.stop_reason("We noticed UNUSUAL ACTIVITY") == "unusual activity"
    assert B.stop_reason("Content warning: this prompt has been blocked") == "content warning"
    assert B.stop_reason("We are generating the image for you...") is None
    assert B.file_name("a", 2, ".jpg") == "a_2.jpg" and B.file_name("a", 2, ".jpg", "_16x9") == "a_2_16x9.jpg"


def test_cli_bing(tmp_path, capsys):
    a = cli.build_parser().parse_args(["bing", "images", "--prompts-file", "f.txt"])
    assert (a.per_day, a.dry_run) == (15, False)
    f = tmp_path / "p.txt"
    f.write_text("a\nb\nc\n", encoding="utf-8")
    cli.main(["bing", "images", "--prompts-file", str(f), "--per-day", "2", "--out", str(tmp_path / "o"), "--dry-run"])
    assert "2 to run (per-day 2), 1 left" in capsys.readouterr().out
