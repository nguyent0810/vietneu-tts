"""webauto.bing: phần thuần (đọc prompt, kế hoạch trong ngày, crop 16:9, chọn nút kết quả, dừng). Không mở trình duyệt."""
import json

import pytest

from webauto import bing as B, cli


def test_parse_prompt_file_txt_va_json(tmp_path):
    f = tmp_path / "p.txt"
    f.write_text("# c\ncomtam | a com tam stall\nmot canh nua\n", encoding="utf-8")
    jobs = B.parse_prompt_file(f)
    assert jobs[0] == {"stem": "comtam", "prompt": "a com tam stall", "tags": []} and jobs[1]["stem"].startswith("002_")
    g = tmp_path / "p.json"
    g.write_text(json.dumps(["x y", {"prompt": "z", "name": "zz"}]), encoding="utf-8")
    assert [j["stem"] for j in B.parse_prompt_file(g)] == ["001_x-y", "zz"]
    g.write_text(json.dumps([{"prompt": ""}]), encoding="utf-8")
    with pytest.raises(ValueError):
        B.parse_prompt_file(g)


def _E(stem, hours_ago, now, **kw):
    from datetime import timedelta
    return dict(stem=stem, time=(now - timedelta(hours=hours_ago)).isoformat(timespec="seconds"), **kw)


def test_plan_day_ky_24h_bo_viec_xong_va_dem_ca_prompt_bi_chan():
    from datetime import datetime
    now = datetime(2026, 12, 11, 12, 0, 0)
    old = _E("old", 30, now, files=["old_1.jpg"])  # ngoai cua so 24 gio
    man = [{"entries": [old, _E("a", 5, now, files=["a_1.jpg"]), _E("b", 2, now, files=[], blocked="content warning")]}]
    recent = B.recent_entries(man, now)
    assert [e["stem"] for e in recent] == ["a", "b"]
    assert B.done_stems(recent) == {"a", "b"}  # b bi chan: da ghi, khong chay lai
    jobs = [{"stem": s, "prompt": "p"} for s in "abcde"]
    run_, left = B.plan_day(jobs, recent, per_day=4)
    assert [j["stem"] for j in run_] == ["c", "d"] and [j["stem"] for j in left] == ["e"]  # 2 luot da dung trong 24 gio
    assert B.plan_day(jobs, recent, per_day=2)[0] == []
    assert B.DEFAULT_PER_DAY == 200 and B.DEFAULT_WAIT_S == 600 and B.MAX_TIMEOUTS == 3


def test_toc_do_chuan_khong_phai_dieu_kien_dung():
    assert B.stop_reason("You're now in standard speed; images take longer") is None
    assert B.stop_reason("Please come back later") == "come back later"
    assert B.block_reason("This prompt has been blocked") == "prompt has been blocked"
    assert B.block_reason("We are generating the image for you...") is None


def test_library_tags_va_lenh_assets_add():
    job = {"prompt": "com tam stall", "tags": ["ck", "bing", "an_uong"]}
    assert B.library_tags(job, extra=["mim"]) == ["minh_hoa_chung", "bing", "mim", "ck", "an_uong"]
    cmd = B.library_add_cmd("library/tools/assets.py", "o/comtam_1.jpg", job, extra_tags=["mim"], python="py")
    assert cmd[:4] == ["py", "library/tools/assets.py", "add", "o/comtam_1.jpg"]
    assert cmd[cmd.index("--pham-vi") + 1] == "chung" and "--ai" in cmd and "--allow-near" in cmd
    assert cmd[cmd.index("--prompt") + 1] == "com tam stall"
    assert cmd[cmd.index("--tags") + 1] == "minh_hoa_chung,bing,mim,ck,an_uong"
    assert B.is_original("a_1.jpg") and not B.is_original("a_1_16x9.jpg")


def test_import_library_dry_run_chi_lay_ban_goc(tmp_path):
    from webauto.leonardo import add_entry, save_manifest, load_manifest, day_dir
    folder = day_dir(tmp_path, "2026-12-11")
    m = load_manifest(folder)
    add_entry(m, {"stem": "a", "prompt": "p", "model": B.MODEL, "size": "3:2", "count": 4}, [folder / "a_1.jpg", folder / "a_1_16x9.jpg"], 0)
    save_manifest(folder, m)
    lines = []
    assert B.import_library(tmp_path, "2026-12-11", dry_run=True, say=lines.append) == (0, 0)
    assert len([ln for ln in lines if "add" in ln]) == 1 and "a_1_16x9" not in "".join(lines)


def test_parse_prompt_file_giu_tags_json(tmp_path):
    g = tmp_path / "p.json"
    g.write_text(json.dumps([{"prompt": "z", "name": "zz", "tags": ["ck"]}]), encoding="utf-8")
    assert B.parse_prompt_file(g)[0]["tags"] == ["ck"]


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
    assert B.block_reason("Content warning: this prompt has been blocked") == "content warning"
    assert B.stop_reason("We are generating the image for you...") is None
    assert B.file_name("a", 2, ".jpg") == "a_2.jpg" and B.file_name("a", 2, ".jpg", "_16x9") == "a_2_16x9.jpg"


def test_cli_bing(tmp_path, capsys):
    a = cli.build_parser().parse_args(["bing", "images", "--prompts-file", "f.txt"])
    assert (a.per_day, a.dry_run, a.max_images, a.wait) == (200, False, 4, 600)
    f = tmp_path / "p.txt"
    f.write_text("a\nb\nc\n", encoding="utf-8")
    cli.main(["bing", "images", "--prompts-file", str(f), "--per-day", "2", "--out", str(tmp_path / "o"), "--dry-run"])
    assert "2 to run (per-day 2), 1 left" in capsys.readouterr().out
