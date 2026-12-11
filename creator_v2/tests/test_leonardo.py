"""webauto.leonardo: phần thuần (đọc prompt, ngân sách credit, manifest, đọc chữ trên trang). Không mở trình duyệt."""
import json
from datetime import datetime

import pytest

from webauto import cli, leonardo as L


def test_credits_theo_bang_do_ngay_11_12():
    assert L.credits("auto", "small", 1) == 8
    assert L.credits("nb3", "small") == 43 and L.credits("nb3", "medium") == 64
    assert L.credits("nb-pro", "small") == 140
    assert L.credits("seedream-flash", "medium") == 20
    # mô hình đòi 4 ảnh một lần (gói free): giá là của cả lô, không nhân theo count
    assert L.credits("flux-schnell", "small", 1) == 6
    assert L.images_per_generation("flux-schnell", 1) == 4
    # mô hình 1 ảnh: giá tuyến tính theo count
    assert L.credits("flux-3.1", "small", 3) == 57


def test_credits_size_khong_co():
    with pytest.raises(ValueError):
        L.credits("auto", "medium")


def test_cost_table_du_dong():
    rows = L.cost_table()
    assert ("flux-schnell", "FLUX Schnell", "small", "1184x672", 6, 4, 1.5) in rows
    assert {r[0] for r in rows} == set(L.CATALOG)


def test_parse_jobs_txt(tmp_path):
    f = tmp_path / "p.txt"
    f.write_text("# ghi chú\nbo | a Saigon street at night\n\nmột cảnh khác\n", encoding="utf-8")
    jobs = L.parse_jobs(f, model="seedream-flash", size="medium")
    assert [j["stem"] for j in jobs][0] == "bo"
    assert jobs[1]["stem"].startswith("002_")
    assert all(j["model"] == "seedream-flash" and j["credits"] == 20 for j in jobs)


def test_parse_jobs_json_ghi_de_tung_muc(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps([
        "plain prompt",
        {"prompt": "hero shot", "name": "hero", "model": "nb3", "size": "small"},
        {"prompt": "filler", "model": "flux-schnell"},
    ]), encoding="utf-8")
    jobs = L.parse_jobs(f)
    assert [j["model"] for j in jobs] == ["auto", "nb3", "flux-schnell"]
    assert jobs[1]["stem"] == "hero" and jobs[1]["credits"] == 43
    assert jobs[2]["count"] == 4 and jobs[2]["credits"] == 6


def test_parse_jobs_loi(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps([{"prompt": "x", "model": "khong-co"}]), encoding="utf-8")
    with pytest.raises(ValueError):
        L.parse_jobs(f)
    f.write_text(json.dumps([{"prompt": "  "}]), encoding="utf-8")
    with pytest.raises(ValueError):
        L.parse_jobs(f)


def _jobs(*prices):
    return [dict(stem=f"j{i}", prompt="p", model="auto", size="small", count=1, credits=c) for i, c in enumerate(prices)]


def test_plan_budget_dung_o_viec_dau_tien_khong_vua():
    run_, left, rem = L.plan_budget(_jobs(80, 80, 20, 20), cap=150)
    assert [j["stem"] for j in run_] == ["j0"] and rem == 70
    assert [j["stem"] for j in left] == ["j1", "j2", "j3"]  # không nhảy cóc sang việc rẻ hơn


def test_plan_budget_tru_da_tieu_va_so_du_that():
    run_, left, rem = L.plan_budget(_jobs(8, 8, 8), cap=150, spent=140)
    assert len(run_) == 1 and rem == 2 and len(left) == 2
    run_, left, rem = L.plan_budget(_jobs(8, 8), cap=150, spent=0, balance=10)
    assert len(run_) == 1 and rem == 2


def test_plan_budget_vua_khit():
    run_, left, rem = L.plan_budget(_jobs(75, 75), cap=150)
    assert len(run_) == 2 and left == [] and rem == 0


def test_manifest_ghi_doc_lai_va_cong_credit(tmp_path):
    folder = L.day_dir(tmp_path, "2026-12-11")
    m = L.load_manifest(folder)
    assert m["entries"] == [] and L.spent_in(m) == 0
    job = dict(stem="a", prompt="đèn lồng", model="auto", size="small", count=1)
    L.add_entry(m, job, [folder / "a.jpg"], 8, now=datetime(2026, 12, 11, 9, 0, 0))
    L.add_entry(m, dict(job, stem="b"), [], 8)  # chưa có file: không tính là xong
    L.save_manifest(folder, m)
    m2 = L.load_manifest(folder)
    assert L.spent_in(m2) == 16 and L.done_stems(m2) == {"a"}
    assert m2["entries"][0]["files"] == ["a.jpg"] and m2["entries"][0]["time"] == "2026-12-11T09:00:00"
    assert "đèn lồng" in (folder / "manifest.json").read_text(encoding="utf-8")  # không escape tiếng Việt


def test_file_name():
    assert L.file_name("a", 1, 1, ".png") == "a.png"
    assert L.file_name("a", 2, 4, ".jpg") == "a_2.jpg"


def test_parse_balance_va_gia_nut_generate():
    assert L.parse_balance("AI Creation\n\n150\n\nUpgrade\nGet Started\n0/6") == 150
    assert L.parse_balance("AI Creation 1,250 Upgrade") == 1250
    assert L.parse_balance("khong co so du") is None
    assert L.parse_generate_cost("Generate\n34") == 34
    assert L.parse_generate_cost("Generate") is None


def test_stop_reason():
    assert L.stop_reason("We noticed some UNUSUAL ACTIVITY on your account") == "unusual activity"
    assert L.stop_reason("UNLOCK THE POWER OF LEONARDO.AI") == "unlock the power of leonardo"
    assert L.stop_reason("Generate\n34\nImage Video Audio") is None


def test_cli_leonardo(tmp_path, capsys):
    p = cli.build_parser()
    a = p.parse_args(["leonardo", "images", "--prompts-file", "f.txt"])
    assert (a.model, a.size, a.count, a.cap, a.dry_run) == ("auto", "small", 1, 150, False)
    with pytest.raises(SystemExit):
        p.parse_args(["leonardo", "images"])  # thiếu --prompts-file
    f = tmp_path / "p.txt"
    f.write_text("a\nb\nc\n", encoding="utf-8")
    cli.main(["leonardo", "images", "--prompts-file", str(f), "--model", "nb-pro", "--cap", "300",
              "--out", str(tmp_path / "o"), "--dry-run"])
    out = capsys.readouterr().out
    assert "2 fit the budget (280 credits, 20 left of cap 300), 1 left" in out
    cli.main(["leonardo", "costs"])
    assert "Gemini Nano Banana 3" in capsys.readouterr().out


def test_parse_remote_listing_va_chon_file_moi():
    txt = "1000\nold.png\t900.5\nLeonardo_Auto_Image_x.jpg\t1001.2\nLeonardo y.png.crdownload\t1002.0\nnote.txt\t1003.0\n"
    now, files = L.parse_remote_listing(txt)
    assert now == 1000.0 and files["Leonardo_Auto_Image_x.jpg"] == 1001.2
    assert L.pick_new_image({"old.png"}, files, now) == "Leonardo_Auto_Image_x.jpg"  # bo .crdownload va .txt
    assert L.pick_new_image({"old.png", "Leonardo_Auto_Image_x.jpg"}, files, now) is None
    assert L.pick_new_image(set(), {"a.png": 5.0}, 1000.0) is None  # cu hon moc thoi gian


def test_pick_new_image_lay_cai_moi_nhat_va_chan_duong_dan():
    files = {"a.png": 11.0, "b.webp": 12.0, "../x.png": 13.0}
    assert L.pick_new_image(set(), files, 10.0) == "b.webp"
    assert L.parse_remote_listing("") == (0.0, {})


def test_ssh_host_theo_bien_moi_truong(monkeypatch):
    monkeypatch.delenv("LEONARDO_SSH_HOST", raising=False)
    assert L._ssh_host() == "mint"
    monkeypatch.setenv("LEONARDO_SSH_HOST", "box")
    assert L._ssh_host() == "box"


def test_find_dismiss_chi_dong_modal_khong_dung_nut_mua():
    btns = [
        {"selector": "a", "text": "Upgrade Plan", "region": "banner"},
        {"selector": "#upg", "text": "Upgrade", "region": "dialog “What's New”"},
        {"selector": "#chk", "text": "Close checklist", "region": "dialog “Discover key features”"},
        {"selector": "#ok", "text": "Let's Go!", "region": "dialog “What's New”"},
    ]
    assert L.find_dismiss(btns) == "#ok"
    assert L.find_dismiss(btns[:3]) is None
