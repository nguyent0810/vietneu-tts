"""webauto.leonardo: phần thuần (đọc prompt, ngân sách credit, manifest, đọc chữ trên trang). Không mở trình duyệt."""
import json
from datetime import datetime
from pathlib import Path

import pytest

from webauto import cli, leonardo as L


def test_credits_theo_bang_do_ngay_11_12():
    assert L.credits("auto", "small", 1) == 20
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


def test_ssh_host_bat_buoc_bien_moi_truong(monkeypatch):
    monkeypatch.delenv("LEONARDO_SSH_HOST", raising=False)
    with pytest.raises(SystemExit, match="LEONARDO_SSH_HOST"):
        L._ssh_host()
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


# ---- kiểm tra đầu vào ---------------------------------------------------------------------------------------

def test_credits_tu_choi_count_nho_hon_1():
    with pytest.raises(ValueError):
        L.credits("auto", "small", 0)
    with pytest.raises(ValueError):
        L.images_per_generation("auto", -1)


@pytest.mark.parametrize("item", [
    {"prompt": "x", "count": 0}, {"prompt": "x", "count": 5}, {"prompt": "x", "count": "2"},
    {"prompt": "x", "count": 1.5}, {"prompt": "x", "count": True},
    {"prompt": "x", "name": ""}, {"prompt": "x", "name": "  "}, {"prompt": "x", "name": "a/b"},
    {"prompt": "x", "name": "a\\b"}, {"prompt": "x", "name": "..x"}, {"prompt": "x", "name": 7},
])
def test_parse_jobs_tu_choi_count_va_ten_xau(tmp_path, item):
    f = tmp_path / "p.json"
    f.write_text(json.dumps([item]), encoding="utf-8")
    with pytest.raises(ValueError):
        L.parse_jobs(f)


def test_parse_jobs_ten_trung_trong_lo(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps([{"prompt": "x", "name": "a"}, {"prompt": "y", "name": "a"}]), encoding="utf-8")
    with pytest.raises(ValueError, match="twice"):
        L.parse_jobs(f)
    t = tmp_path / "p.txt"
    t.write_text("a | x\na | y\n", encoding="utf-8")
    with pytest.raises(ValueError, match="twice"):
        L.parse_jobs(t)


def test_parse_jobs_truong_null_lay_mac_dinh_va_dang_prompts(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps({"prompts": [
        {"prompt": "x", "name": None, "model": None, "size": None, "count": None},
        "y",
    ]}), encoding="utf-8")
    jobs = L.parse_jobs(f, model="flux-3.1", size="small", count=2)
    assert [(j["model"], j["size"], j["count"], j["credits"]) for j in jobs] == [("flux-3.1", "small", 2, 38)] * 2
    assert jobs[0]["stem"] == "001_x" and jobs[1]["stem"] == "002_y"


def test_count_action():
    opts = [{"text": "1", "on": False, "ref": "#q1"}, {"text": "4", "on": True, "ref": "#q4"},
            {"text": "Premium option", "on": False, "ref": "#lock"}]
    assert L.count_action(opts, 1) == ("click", "#q1")
    assert L.count_action(opts, 4) == ("selected", "#q4")
    assert L.count_action([], 1) == ("default", None)  # trang không có ô chọn số lượng: 1 ảnh
    with pytest.raises(SystemExit, match="cannot be selected"):
        L.count_action(opts, 2)  # bị khoá Premium, không được im lặng chạy tiếp
    with pytest.raises(SystemExit):
        L.count_action([], 3)


def test_model_label_is():
    assert L.model_label_is("ModelAuto Image", "Auto Image")
    assert L.model_label_is("Model\nAuto Image", "Auto Image")
    assert not L.model_label_is("ModelPhoenix 1.0", "Auto Image")


def test_all_buttons_hoi_lai_khi_danh_sach_bi_cat():
    import asyncio

    class B:
        def __init__(self):
            self.asked = []

        async def call(self, tool, maxPerKind):
            self.asked.append(maxPerKind)
            return {"interactive": {"buttons": [{"text": "Download"}] * min(maxPerKind, 450)}}

    b = B()
    assert len(asyncio.run(L.all_buttons(b))) == 450 and b.asked == [200, 800]


# ---- vòng chạy với phiên giả (không trình duyệt) ------------------------------------------------------------

class FakeSession:
    """`charge`: what the site takes when it accepts Generate; accept=False imitates the upgrade dialog."""

    def __init__(self, balance=150, live=None, fail=False, charge=8, accept=True):
        self.balance, self.live, self.fail, self.charge, self.accept = balance, live, fail, charge, accept
        self.events, self.generated = [], None

    async def open(self): self.events.append("open")
    async def close(self): self.events.append("close")
    async def read_balance(self): return self.balance
    async def read_cost(self): return self.live
    async def read_model(self): return getattr(self, "chip", "ModelAuto Image")
    async def check_stop(self): pass
    async def prepare(self, job): self.events.append(("prepare", job["stem"]))
    async def click_generate(self):
        self.events.append("generate")
        self.generated = self.accept
        if self.accept:
            self.balance -= self.charge

    async def collect(self, job, folder, files, wait_s=240, say=print):
        if not self.accept:
            raise SystemExit("STOP: Leonardo shows 'upgrade for more features'.")
        if self.fail:
            raise SystemExit("STOP: download failed")
        dest = Path(folder) / f"{job['stem']}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"img")
        files.append(dest)


def _patch_session(monkeypatch, session):
    from contextlib import asynccontextmanager
    opened = []

    @asynccontextmanager
    async def fake(engine="pw", profile=None, headed=False):
        opened.append((engine, profile, headed))
        yield session

    monkeypatch.setattr(L, "open_session", fake)
    monkeypatch.setattr(L, "BALANCE_SETTLE_S", 0)
    return opened


def _run(coro):
    import asyncio
    return asyncio.run(coro)


def _jobs_auto(*stems):
    return [dict(stem=s, prompt="p " + s, model="auto", size="small", count=1, credits=8) for s in stems]



def test_chay_lai_trong_ngay_bo_qua_viec_da_xong(tmp_path, monkeypatch):
    folder = L.day_dir(tmp_path)
    m = L.load_manifest(folder)
    L.add_entry(m, _jobs_auto("a")[0], [folder / "a.png"], 8)
    L.save_manifest(folder, m)
    s = FakeSession()
    _patch_session(monkeypatch, s)
    out = _run(L.images(_jobs_auto("a", "b"), tmp_path, say=lambda *_: None))
    assert ("prepare", "a") not in s.events and ("prepare", "b") in s.events
    assert [e["stem"] for e in out["entries"]] == ["a", "b"] and L.spent_in(L.load_manifest(folder)) == 16


def test_ke_hoach_rong_khong_mo_trinh_duyet(tmp_path, monkeypatch, capsys):
    folder = L.day_dir(tmp_path)
    m = L.load_manifest(folder)
    L.add_entry(m, _jobs_auto("a")[0], [folder / "a.png"], 8)
    L.save_manifest(folder, m)
    opened = _patch_session(monkeypatch, FakeSession())
    _run(L.images(_jobs_auto("a"), tmp_path, say=lambda *_: None))
    assert opened == []
    # qua CLI: hết ngân sách thì cũng không mở trình duyệt
    monkeypatch.setattr(L, "run", lambda coro: pytest.fail("browser run started"))
    f = tmp_path / "p.txt"
    f.write_text("x\n", encoding="utf-8")
    cli.main(["leonardo", "images", "--prompts-file", str(f), "--model", "nb-pro", "--cap", "10", "--out", str(tmp_path)])
    assert "no browser opened" in capsys.readouterr().out


def test_gia_that_tren_nut_vuot_ngan_sach_thi_dung_truoc_khi_bam(tmp_path, monkeypatch):
    folder = L.day_dir(tmp_path)
    m = L.load_manifest(folder)
    L.add_entry(m, _jobs_auto("old")[0], [folder / "old.png"], 140)
    L.save_manifest(folder, m)
    s = FakeSession(live=20)  # bảng nói 8 (vừa 10 còn lại), nút Generate nói 20
    _patch_session(monkeypatch, s)
    said = []
    _run(L.images(_jobs_auto("a", "b"), tmp_path, say=said.append))
    assert "generate" not in s.events and ("prepare", "b") not in s.events
    assert any("Generate shows 20" in x for x in said)
    assert L.spent_in(L.load_manifest(folder)) == 140


def test_so_du_that_thap_hon_cap_thi_dung(tmp_path, monkeypatch):
    s = FakeSession(balance=5)
    _patch_session(monkeypatch, s)
    _run(L.images(_jobs_auto("a"), tmp_path, say=lambda *_: None))
    assert s.events == ["open", "close"]
    s = FakeSession(balance=100, live=12)  # min(cap - spent = 10, balance = 100) = 10
    _patch_session(monkeypatch, s)
    _run(L.images(_jobs_auto("a"), tmp_path, cap=10, say=lambda *_: None))
    assert "generate" not in s.events


def test_tai_hong_sau_khi_bam_van_ghi_manifest(tmp_path, monkeypatch):
    s = FakeSession(live=8, fail=True, charge=8)
    _patch_session(monkeypatch, s)
    with pytest.raises(SystemExit, match="download failed"):
        _run(L.images(_jobs_auto("a", "b"), tmp_path, say=lambda *_: None))
    m = L.load_manifest(L.day_dir(tmp_path))
    assert [(e["stem"], e["files"], e["credits"]) for e in m["entries"]] == [("a", [], 8)]
    assert L.done_stems(m) == set() and "close" in s.events


# ---- chọn engine + cờ CLI -----------------------------------------------------------------------------------

def test_chon_engine(monkeypatch):
    from contextlib import asynccontextmanager
    from webauto import pw_browser
    calls = []

    @asynccontextmanager
    async def fake_pw(profile, headless=True):
        calls.append(("pw", profile, headless))
        yield object()

    @asynccontextmanager
    async def fake_browsentic():
        calls.append(("browsentic",))
        yield object()

    monkeypatch.setattr(pw_browser, "pw_browser", fake_pw)
    monkeypatch.setattr(L, "browser", fake_browsentic)

    async def go(*a):
        async with L.open_session(*a) as s:
            return s

    s = _run(go("pw", "leonardo", True))
    assert isinstance(s, L.PwSession) and calls[-1] == ("pw", "leonardo", False) and s.headless is False
    s = _run(go("pw", None, False))
    assert calls[-1] == ("pw", "leonardo", True) and s.headless is True
    monkeypatch.delenv("LEONARDO_SSH_HOST", raising=False)
    n = len(calls)
    with pytest.raises(SystemExit, match="LEONARDO_SSH_HOST"):
        _run(go("browsentic", None, False))
    assert len(calls) == n  # chưa mở gì
    monkeypatch.setenv("LEONARDO_SSH_HOST", "box")
    assert isinstance(_run(go("browsentic", None, False)), L.BrowsenticSession) and calls[-1] == ("browsentic",)
    with pytest.raises(ValueError):
        _run(go("selenium", None, False))


def test_cli_engine_headed_profile(tmp_path, monkeypatch):
    p = cli.build_parser()
    a = p.parse_args(["leonardo", "images", "--prompts-file", "f.txt"])
    assert (a.engine, a.headed, a.profile) == ("pw", False, "leonardo")
    a = p.parse_args(["leonardo", "images", "--prompts-file", "f.txt", "--engine", "browsentic", "--headed", "--profile", "leo2"])
    assert (a.engine, a.headed, a.profile) == ("browsentic", True, "leo2")
    with pytest.raises(SystemExit):
        p.parse_args(["leonardo", "images", "--prompts-file", "f.txt", "--engine", "x"])
    assert p.parse_args(["leonardo", "login"]).profile == "leonardo"
    seen = {}

    async def fake_images(plan, out, cap, **kw):
        seen.update(kw, n=len(plan))

    monkeypatch.setattr(L, "images", fake_images)
    monkeypatch.setattr(L, "run", lambda coro: L.asyncio.run(coro))
    f = tmp_path / "p.txt"
    f.write_text("x\n", encoding="utf-8")
    cli.main(["leonardo", "images", "--prompts-file", str(f), "--out", str(tmp_path), "--headed", "--profile", "leo2"])
    assert seen == {"engine": "pw", "profile": "leo2", "headed": True, "n": 1}


# ---- đường ssh của engine browsentic ------------------------------------------------------------------------

def test_ssh_dat_ngoac_ten_file_co_dau_cach_va_ngoac(tmp_path, monkeypatch):
    import subprocess as sp
    seen = []

    def fake_run(argv, **kw):
        seen.append(argv)
        if "stdout" in kw and hasattr(kw["stdout"], "write"):
            kw["stdout"].write(b"PNGDATA")
            return sp.CompletedProcess(argv, 0, None, b"")
        return sp.CompletedProcess(argv, 0, "1000\nLeonardo img (1).png\t1001\n", "")

    monkeypatch.setattr(L.subprocess, "run", fake_run)
    monkeypatch.delenv("LEONARDO_SSH_HOST", raising=False)
    with pytest.raises(SystemExit, match="LEONARDO_SSH_HOST"):
        L.remote_list()
    with pytest.raises(SystemExit, match="LEONARDO_SSH_HOST"):
        L.remote_copy("a.png", tmp_path / "a.png")
    assert seen == []
    monkeypatch.setenv("LEONARDO_SSH_HOST", "box")
    monkeypatch.setenv("LEONARDO_REMOTE_DOWNLOADS", "My Downloads")
    now, files = L.remote_list()
    assert files == {"Leonardo img (1).png": 1001.0}
    assert seen[-1][:-1][:3] == ["ssh", "-o", "BatchMode=yes"] and seen[-1][-2] == "box"
    assert seen[-1][-1].startswith("date +%s; find -- 'My Downloads' -maxdepth 1")
    dest = tmp_path / "o" / "a.png"
    L.remote_copy("Leonardo img (1).png", dest)
    assert seen[-1][-1] == "cat -- 'My Downloads/Leonardo img (1).png'"
    assert dest.read_bytes() == b"PNGDATA" and not (tmp_path / "o" / "a.png.part").exists()
    assert "scp" not in {a[0] for a in seen}
    with pytest.raises(SystemExit):
        L.remote_copy("../etc/passwd", dest)


def test_ssh_loi_khong_de_file_do_dang(tmp_path, monkeypatch):
    import subprocess as sp
    monkeypatch.setenv("LEONARDO_SSH_HOST", "box")

    def fake_run(argv, **kw):
        kw["stdout"].write(b"half")
        return sp.CompletedProcess(argv, 1, None, b"No such file")

    monkeypatch.setattr(L.subprocess, "run", fake_run)
    with pytest.raises(SystemExit, match="No such file"):
        L.remote_copy("x.png", tmp_path / "x.png")
    assert list(tmp_path.iterdir()) == []


def test_download_ext():
    assert L.download_ext("Leonardo_x.JPG") == ".jpg"
    assert L.download_ext("") == ".png"
    with pytest.raises(SystemExit):
        L.download_ext("page.html")


def test_credits_used_theo_so_du_that():
    assert L.credits_used(150, 142, 6, True) == 8  # giá thật thắng giá trên nút
    assert L.credits_used(150, 150, 6, False) is None  # Generate không được nhận: không ghi
    assert L.credits_used(150, 150, 6, None) is None
    assert L.credits_used(150, 150, 6, True) == 6  # có ảnh mà số dư chưa cập nhật: giá báo
    assert L.credits_used(None, 140, 6, True) == 6 and L.credits_used(150, None, 6, False) == 6


def test_generate_khong_duoc_nhan_thi_khong_ghi_credit(tmp_path, monkeypatch):
    s = FakeSession(accept=False)
    _patch_session(monkeypatch, s)
    with pytest.raises(SystemExit, match="upgrade"):
        _run(L.images(_jobs_auto("a"), tmp_path, say=lambda *_: None))
    assert L.load_manifest(L.day_dir(tmp_path))["entries"] == []


def test_manifest_ghi_so_credit_that(tmp_path, monkeypatch):
    s = FakeSession(live=None, charge=8)
    _patch_session(monkeypatch, s)
    jobs = [dict(_jobs_auto("a")[0], credits=6)]  # bảng nói 6, trang trừ 8
    m = _run(L.images(jobs, tmp_path, say=lambda *_: None))
    assert m["entries"][0]["credits"] == 8 and m["entries"][0]["files"] == ["a.png"]


def test_images_goi_thang_het_ngan_sach_khong_mo_trinh_duyet(tmp_path, monkeypatch):
    opened = _patch_session(monkeypatch, FakeSession())
    _run(L.images(_jobs_auto("a"), tmp_path, cap=4, say=lambda *_: None))   # auto ~8 credit > cap 4
    assert opened == []


def test_remote_copy_khong_de_part_khi_thieu_host_hoac_ssh_treo(tmp_path, monkeypatch):
    import subprocess as sp
    monkeypatch.delenv("LEONARDO_SSH_HOST", raising=False)
    with pytest.raises(SystemExit):
        L.remote_copy("a.png", tmp_path / "a.png")
    assert list(tmp_path.iterdir()) == []
    monkeypatch.setenv("LEONARDO_SSH_HOST", "box")

    def boom(*a, **k):
        raise sp.TimeoutExpired("ssh", 180)
    monkeypatch.setattr(L.subprocess, "run", boom)
    with pytest.raises(sp.TimeoutExpired):
        L.remote_copy("b.png", tmp_path / "b.png")
    assert list(tmp_path.iterdir()) == []


class LateBalance(FakeSession):
    """Header số dư chỉ hiện sau prepare() (SPA dựng chậm)."""
    def __init__(self, **kw):
        super().__init__(**kw)
        self.ready = False

    async def prepare(self, job):
        self.ready = True
        await super().prepare(job)

    async def read_balance(self):
        return self.balance if self.ready else None


def test_so_du_hien_muon_van_tinh_credit_that_va_khong_ghi_khong(tmp_path, monkeypatch):
    s = LateBalance(charge=8)
    _patch_session(monkeypatch, s)
    jobs = [dict(_jobs_auto("a")[0], credits=6)]
    m = _run(L.images(jobs, tmp_path, say=lambda *_: None))
    assert m["entries"][0]["credits"] == 8          # số dư tụt thật, không phải giá bảng
    s2 = LateBalance(accept=False)
    _patch_session(monkeypatch, s2)
    with pytest.raises(SystemExit):
        _run(L.images(_jobs_auto("b"), tmp_path / "x", say=lambda *_: None))
    assert L.load_manifest(L.day_dir(tmp_path / "x"))["entries"] == []   # Generate bị từ chối: không ghi khống


# ---- chọn mô hình theo tên đúng + soát chip/giá + tải file --------------------------------------------------

def _card_buttons():
    base = "#radix-x-content-image > div > div:nth-of-type(2) > div:nth-of-type({i}) > button:nth-of-type({j})"
    names = ["Seedream 5.5", "Seedream 5.0 Flash", "Seedream 5.0 Pro"]
    out = []
    for i, n in enumerate(names, 1):
        out.append(dict(selector=base.format(i=i, j=1), text=f"{n}Edit one image over many rounds"))
        out.append(dict(selector=base.format(i=i, j=2), text=f"Add {n} to favorites"))
    out.append(dict(selector="#radix-x-trigger-all", text="All"))
    return out


def test_pick_model_card_chon_dung_ten_khong_lay_the_dau_tien():
    sel = L.pick_model_card(_card_buttons(), "Seedream 5.0 Flash")
    assert sel.endswith("div:nth-of-type(2) > button:nth-of-type(1)")  # the Flash card, not 5.5 (nth-of-type(1) row)
    assert "nth-of-type(2) > button:nth-of-type(1)" in sel and "div:nth-of-type(1) >" not in sel.split("div:nth-of-type(2) >")[-1]
    assert L.pick_model_card(_card_buttons(), "Seedream 5.5").count("div:nth-of-type(1) > button:nth-of-type(1)") == 1
    assert L.pick_model_card(_card_buttons(), "Seedream 9") is None
    assert L.pick_model_card(_card_buttons(), "Seedream 5") is None  # no prefix matching


def test_check_live_price():
    L.check_live_price(None, 8, "Auto Image")
    L.check_live_price(6, 8, "x")
    L.check_live_price(8, 8, "x")
    with pytest.raises(SystemExit, match="Generate shows 20"):
        L.check_live_price(20, 8, "Auto Image")


def test_chip_sai_thi_khong_bam_generate(tmp_path, monkeypatch):
    s = FakeSession()
    s.chip = "ModelLucid Origin"
    _patch_session(monkeypatch, s)
    with pytest.raises(SystemExit, match="Model chip reads"):
        _run(L.images(_jobs_auto("a"), tmp_path, say=lambda *_: None))
    assert "generate" not in s.events


def test_gia_nut_dat_hon_bang_thi_khong_bam(tmp_path, monkeypatch):
    s = FakeSession(live=20)
    _patch_session(monkeypatch, s)
    with pytest.raises(SystemExit, match="Generate shows 20"):
        _run(L.images(_jobs_auto("a"), tmp_path, say=lambda *_: None))
    assert "generate" not in s.events


def test_pick_new_image_ten_trung_nhung_ghi_lai_sau_va_bo_file_da_nhan():
    before = {"a.jpg": 100.0, "b.jpg": 100.0}
    files = {"a.jpg": 200.0, "b.jpg": 100.0, "x.crdownload": 205.0}
    assert L.pick_new_image(set(before), files, 150) is None  # old rule: same name = not new
    assert L.pick_new_image(set(before), files, 150, before) == "a.jpg"
    assert L.pick_new_image(set(before), files, 150, before, skip={"a.jpg"}) is None
    assert L.has_partial(files, 150) and not L.has_partial(files, 300)


def test_download_one_tim_file_ten_la_theo_mtime_va_bam_lai(monkeypatch):
    import asyncio
    seq = iter([  # click 1: nothing; click 2: file with an unexpected name
        (100.0, {"old.jpg": 50.0}), (100.0, {"old.jpg": 50.0}),
        (200.0, {"old.jpg": 50.0}), (200.0, {"old.jpg": 50.0}),
        (200.0, {"old.jpg": 50.0, "weird name (2).webp": 205.0}),
    ])
    last = [None]

    def fake_list():
        try:
            last[0] = next(seq)
        except StopIteration:
            pass
        return last[0]

    clicks = []

    class B:
        async def call(self, tool, **kw):
            clicks.append(tool)
            return {}

    async def nosleep(_): pass
    monkeypatch.setattr(L, "remote_list", fake_list)
    monkeypatch.setattr(L.asyncio, "sleep", nosleep)
    t = iter([0, 0, 1000, 1000, 1000, 1001, 1001, 1001, 1001])  # first wait window expires at once
    monkeypatch.setattr(L.time, "time", lambda: next(t, 2000))
    s = L.BrowsenticSession(B())
    got = asyncio.run(s._download_one("sel", set(), say=lambda *_: None, wait_s=45))
    assert got == "weird name (2).webp" and clicks == ["page_clickElement", "page_clickElement"]
