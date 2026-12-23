"""Đường explainer của agent điều phối VSD (pipelines/vsd/ex.py, explainer/ngoai.py). Không trình duyệt, TTS, mạng hay hàng đợi thật."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from pipelines.vsd import ex as E

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "hyperframes_short" / "explainer"
RID = "ex_thu"


@pytest.fixture
def box(tmp_path, monkeypatch):
    """Bài hợp lệ dựng từ cảnh mẫu Cổ Loa, hàng đợi và jobs giả."""
    monkeypatch.setattr(E, "WORK", tmp_path / "work")
    monkeypatch.setattr(E, "PATIENCE", 0)
    monkeypatch.setattr(E.P, "JOBS", tmp_path / "jobs")
    monkeypatch.setattr(E.B, "JOBS", tmp_path / "jobs")
    monkeypatch.setattr(E.B, "OUT", tmp_path / "out")
    monkeypatch.setattr(E.B, "HOME", None)
    monkeypatch.setattr(E.P, "BASE", tmp_path / "vsd")
    monkeypatch.setattr(E.P, "QUEUED", tmp_path / "vsd" / "queue")
    monkeypatch.setattr(E.P, "LEDGER", tmp_path / "vsd" / "uploaded.json")
    monkeypatch.setattr(E.P, "LOG", tmp_path / "vsd" / "log.jsonl")
    d = tmp_path / "work" / "ex" / RID
    d.mkdir(parents=True)
    old = json.loads((SRC / "specs" / "vsd_ex_coloa.json").read_text(encoding="utf-8"))
    spec = {"id": RID, "lane": "vsd_su", "style": "siege-fortress-diagram", "webgl": False, "lines": old["lines"], "tail": 1.6,
            "sfx_open": old["sfx_open"], "audio": {"bgm": "ishikari_lore.mp3", "cues": old["audio"]["cues"]},
            "packaging": {"title": "Loa Thành thử nghiệm: vì sao xoắn ốc?", "description_first_line": "Loa Thành thử nghiệm nhìn từ trên cao.",
                          "seo_keywords": ["Loa Thành thử nghiệm"], "hashtags": ["#coloa", "#lichsuvietnam"], "sources": ["Đại Việt sử ký toàn thư, Ngoại kỷ quyển 1"]}}
    (d / "spec.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    shutil.copy(SRC / "scenes" / "coloa.js", d / "scene.js")
    (d / "facts.md").write_text("| câu | nguồn |\n|---|---|\n| 0–7 | Toàn thư https://zh.wikisource.org/x |\n| 8 câu hỏi | ý kiến |\n", encoding="utf-8")
    return d


def edit(d, f):
    s = json.loads((d / "spec.json").read_text(encoding="utf-8"))
    f(s)
    (d / "spec.json").write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")


def test_bai_mau_dat(box):
    assert E.check(RID)[1] == []


@pytest.mark.parametrize("sua, loi", [
    (lambda s: s.update(voice="/etc/passwd"), "khoá lạ: voice"),
    (lambda s: s.update(audio_theme="../../x"), "khoá lạ: audio_theme"),
    (lambda s: s.update(lane="bud"), "lane"),
    (lambda s: s["audio"].update(bgm="../../secret.mp3"), "audio.bgm"),
    (lambda s: s.update(sfx_open=None), "sfx_open"), (lambda s: s.update(sfx_open=3), "sfx_open"),
    (lambda s: s["audio"].update(hush=[1, 2]), "audio.hush"), (lambda s: s["audio"].update(hush=[[[0, "vì"], [0, "khôngcó"]]]), "khoảng lặng"),
    (lambda s: s["audio"].update(cues=[{"at": [0, None], "sfx": "bell"}]), "mốc tiếng động"),
    (lambda s: s["audio"].update(hush=[[[0, "vì"], [0, "vì", "2"]]]), "khoảng lặng"),
    (lambda s: s.update(style="tu_che"), "style"),
    (lambda s: s["packaging"].update(title="Tên khác"), "từ khoá chính"),
    (lambda s: s["packaging"].update(title="Loa Thành thử nghiệm " + "x" * 60), "tiêu đề 1–60"),
    (lambda s: s["packaging"].update(sources=[]), "sources"),
    (lambda s: s["packaging"].update(description_first_line="Loa Thành thử nghiệm năm 1945."), "nhắc năm 1945"),
    (lambda s: s["packaging"].update(description_first_line="Loa Thành thử nghiệm và Hoàng Sa."), "cụm cấm"),
    (lambda s: s["packaging"].update(hashtags=["coloa", "#Loa"]), "hashtags"),
    (lambda s: s["lines"].__setitem__(1, "Đây là Cổ Loa, kinh đô của An Dương Vương, hơn hai nghìn năm trước,"), "dấu phẩy"),
])
def test_chan_spec_sai(box, sua, loi):
    edit(box, sua)
    errs = E.check(RID)[1]
    assert any(loi in e for e in errs), errs


def test_id_phai_trung_thu_muc_va_khong_theo_lien_ket(box, tmp_path):
    edit(box, lambda s: s.update(id="ex_khac"))
    assert "id trong spec" in " ".join(E.check(RID)[1])
    (box / "spec.json").unlink()
    (tmp_path / "that.json").write_text("{}")
    (box / "spec.json").symlink_to(tmp_path / "that.json")
    assert "không thấy file" in " ".join(E.check(RID)[1])


@pytest.mark.parametrize("ma, loi", [
    ('fetch("/x")', "fetch"), ('new Function("x")()', "Function"), ('({}).constructor.constructor("x")()', "constructor"),
    ('window["fe" + "tch"]("/x")', "window"), ('top["x"]', "top["), ('import("https://x/y.js")', "import()"),
    ('Math.random()', "Math.random"), ('Date.now()', "Date"), ('"\\u0066"', "mã thoát"), ('g.fillText("a", 1, 2)', "fillText"),
    ('import x from "https://e.com/a.js";', "chỉ được import"), ('export * from "../../secret.js";', "export ... from"), ('const a = 1; import "https://e.com/a.js";', "mỗi import"),
    ('import {\n clamp } from "three";', "chỉ được import"), ("new Worker('x')", "Worker"), ("WebAssembly.compile(b)", "WebAssembly"),
])
def test_lint_ma_canh(box, ma, loi):
    p = box / "scene.js"
    p.write_text(ma + "\n" + p.read_text(encoding="utf-8"), encoding="utf-8")
    assert loi in " ".join(E.check(RID)[1])


def test_ba_canh_mau_qua_lint():
    for p in (SRC / "scenes").glob("*.js"):
        assert E.ngoai.scene_errors(p.read_text(encoding="utf-8")) == [], p.name


def test_facts_phai_du_moi_cau_va_co_duong_dan(box):
    (box / "facts.md").write_text("| 0–5 | Toàn thư |\n", encoding="utf-8")
    e = " ".join(E.check(RID)[1])
    assert "câu [6, 7, 8]" in e and "chưa có đường dẫn" in e
    assert E.fact_rows("| 0 Dưới | x |\n| 2–4 | y |\n|7-8| z |\nabc 9") == {0, 2, 3, 4, 7, 8}


def test_trung_de_voi_hang_doi_va_so_de(box):
    q = E.P.QUEUED / "uploaded" / "al_su_x.json"
    q.parent.mkdir(parents=True)
    q.write_text(json.dumps({"packaging": {"title": "LOA THÀNH THỬ NGHIỆM có thật không?"}}))
    assert any("trùng đề với al_su_x" in e for e in E.check(RID)[1])
    q.unlink()
    t = E.P.BASE / "topics" / "lead_1.json"
    t.parent.mkdir(parents=True)
    t.write_text(json.dumps({"topics": [{"id": "su_loa", "title_hint": "Loa thành thử nghiệm và nỏ thần"}]}))
    assert any("trùng đề với su_loa" in e for e in E.check(RID)[1])


def test_canh_chay_la_ban_dong_bang(box):
    sha = E.bench(RID)
    (box / "scene.js").write_text("fetch('x')", encoding="utf-8")
    assert "fetch(" not in (E.job(RID) / "src" / RID / "scene.js").read_text(encoding="utf-8")
    assert E.B.load(RID)[0]["channel"] == "vsd"              # bản đóng băng, vẫn qua soát của bộ dựng
    assert E.ngoai.sha(E.home(), RID) != sha


# ---------------- QA ----------------
def _clip(n=60, seed=1):
    r = np.random.default_rng(seed)
    return r.integers(0, 255, (n, 192, 108)).astype("float32")


def test_cong_hinh():
    f = _clip()
    rep = E.picture_checks(f)
    assert all(v["ok"] for v in rep.values())
    trong = f.copy()
    trong[0] = 30
    rep = E.picture_checks(trong)
    assert not rep["khung_0"]["ok"] and not rep["khung_trong"]["ok"]
    dung = f.copy()
    dung[10:40] = dung[10]
    dung[10:40, 128:160] = _clip(30, 2)[:, 128:160]          # chỉ phụ đề nhảy, hình đứng yên
    rep = E.picture_checks(dung)
    assert not rep["dung_hinh"]["ok"] and rep["dung_hinh"]["tu_giay"] == 2.0


def _texts(*boxes):
    return {f"{i / 2:.2f}": [["CỔ LOA", 200, 200, 880, 320, 120, 1], *boxes] for i in range(40)}


@pytest.mark.parametrize("hop, loi", [
    (["TRÀN", -20, 300, 500, 380, 80, 1], "tràn mép"), (["TRÀN", 700, 300, 1079, 380, 80, 1], "tràn mép"),
    (["ĐÁY", 200, 1500, 800, 1640, 80, 1], "18% đáy"), (["NÚT", 700, 1100, 1040, 1180, 60, 1], "cột nút"), (["CAO", 200, 10, 800, 90, 80, 1], "mép trên"),
])
def test_vung_an_toan(hop, loi):
    rep = E.text_check(_texts(hop))
    assert not rep["ok"] and loi in rep["loi"][0]


def test_vung_an_toan_bo_qua_chu_mo_va_chu_thich_nho():
    assert E.text_check(_texts(["mờ", -20, 300, 500, 380, 80, .1], ["minh hoạ", 48, 1868, 400, 1896, 26, 1]))["ok"]
    assert not E.text_check({"0.00": [["nhỏ", 100, 300, 300, 330, 30, 1]]})["ok"]


# ---------------- nộp ----------------
@pytest.fixture
def done(box, monkeypatch):
    """Bài đã render, QA đạt, đã soát."""
    sha = E.bench(RID)
    mp4 = E.mp4_path(RID)
    mp4.parent.mkdir(parents=True)
    mp4.write_bytes(b"x")
    mp4.with_suffix(".render.json").write_text(json.dumps({"bgm": "output/bed/ishikari_lore.mp3"}))
    ma = [hashlib.sha256(f"{RID}:{c}".encode()).hexdigest() for c in ("AB2CD", "EF3GH")]
    E.put(RID, state="xong", sha=sha, ma=ma, mp4_sha=E.file_sha(mp4))
    (E.job(RID) / "qa.json").write_text(json.dumps({"khung_0": {"ok": True}}))
    monkeypatch.setattr(E.P, "_duration_probe", lambda p: (36.0, True))
    (box / "soat.md").write_text("mã AB2CD EF3GH\n" + "cảnh rõ, khớp lời và nguồn " * 15, encoding="utf-8")
    return box


def test_nop_dung_dinh_dang_pipeline(done):
    assert E.submit(RID) == 0
    p = E.P.QUEUED / "rendered" / f"{RID}.json"
    it = json.loads(p.read_text(encoding="utf-8"))
    pk = it["packaging"]
    assert it["id"] == p.stem and it["channel"] == "vsd" and it["ai_realistic"] is False and it["ai_faces"] is False
    assert E.P.ai_disclosure(it, RID) == (False, False)
    assert (E.P.ROOT / it["out"]).resolve() == E.mp4_path(RID).resolve()
    assert pk["title"] and pk["hashtags"][-2:] == ["#vansudia", "#shorts"] and "publish_slot_utc" not in pk
    assert E.DRAWN_NOTE in pk["sources"] and pk["sources"][0].startswith("Nguồn: ") and "Ishikari Lore" in pk["sources"][-1]
    assert E.P.next_upload(dry_run=True) == E.P.EXIT_OK and p.is_file()          # pipeline nhận mục này
    assert E.used_styles()[-1]["style"] == "siege-fortress-diagram" and E.state(RID)["state"] == "da_nop"
    assert "siege-fortress-diagram" not in [s["id"] for s in E.styles("thanh_luy", 3)["goi_y"]]
    with pytest.raises(SystemExit):
        E.submit(RID)


def _put(rid, **kw):
    E.P._atomic_json(E.P.JOBS / rid / "ex_state.json", {"id": rid, **kw})


@pytest.mark.parametrize("hong, loi", [
    (lambda d: E.put(RID, state="hong", reason="QA"), "chưa nộp được"),
    (lambda d: (d / "scene.js").write_text((d / "scene.js").read_text(encoding="utf-8") + "\n// sửa", encoding="utf-8"), "đã sửa sau khi render"),
    (lambda d: (d / "soat.md").unlink(), "thiếu soat.md"),
    (lambda d: (d / "soat.md").write_text("AB2CD " + "đẹp " * 80, encoding="utf-8"), "thiếu mã của 1 tờ"),
    (lambda d: (d / "soat.md").write_text("AB2CD EF3GH", encoding="utf-8"), "quá ngắn"),
    (lambda d: [_put(f"ex_khac{i}", state="da_nop", nop_luc=E.now().isoformat()) for i in range(E.MAX_DAY)], "24 giờ"),
    (lambda d: E.P._atomic_json(E.P.LEDGER, [{"id": RID}]), "id trùng"),
    (lambda d: E.mp4_path(RID).write_bytes(b"ban khac"), "không còn là bản đã render"),
    (lambda d: E.P._atomic_json(E.P.QUEUED / "hold_lead" / "rendered" / f"{RID}.json", {"id": RID}), "id trùng|hàng đợi"),
])
def test_khong_nop_khi_chua_du(done, hong, loi):
    hong(done)
    with pytest.raises(SystemExit, match=loi):
        E.submit(RID)
    assert not list(E.P.QUEUED.glob("rendered/*.json"))


def test_qa_hong_thi_khong_nop(done):
    (E.job(RID) / "qa.json").write_text(json.dumps({"am_luong": {"ok": False}}))
    with pytest.raises(RuntimeError):
        E.submit(RID)


# ---------------- render: chung khoá, ghi trạng thái ----------------
def _fake_mp4(out):
    out.write_bytes(b"mp4")
    out.with_suffix(".render.json").write_text("{}")


def test_render_cho_khoa_chung_roi_moi_chay(box, monkeypatch):
    log = []
    E.P.QUEUED.mkdir(parents=True)
    hold = E.P.render_slot()
    assert hold.__enter__() is True                          # n8n đang render
    monkeypatch.setattr(E.time, "sleep", lambda s: (log.append(E.state(RID)["state"]), hold.__exit__(None, None, None)))
    monkeypatch.setattr(E, "voice", lambda r, src=None: log.append("tts"))

    def fake(rid, flags, out):
        with E.P.render_slot() as free:
            log.append(("render", free))                     # đang giữ khoá: next-render của n8n sẽ bỏ lượt
        with pytest.raises(SystemExit, match="đang có lệnh khác"):
            E.submit(rid)
        _fake_mp4(out)
        return {"sandbox": True}
    monkeypatch.setattr(E.B, "render", fake)
    monkeypatch.setattr(E, "qa", lambda *a: {"khung_0": {"ok": True}})
    monkeypatch.setattr(E, "review_sheets", lambda *a: ["h"])
    assert E.render(RID) == 0
    assert log == ["cho_khoa", "tts", ("render", False)] and E.state(RID)["state"] == "xong"
    assert E.status()[0]["sua_sau_render"] is False
    assert E.mp4_path(RID).is_file() and E.state(RID)["mp4_sha"] == E.file_sha(E.mp4_path(RID))


def test_render_hong_va_qa_truot_deu_ghi_so(box, monkeypatch):
    monkeypatch.setattr(E, "voice", lambda r, src=None: None)
    E.mp4_path(RID).parent.mkdir(parents=True)
    E.mp4_path(RID).write_bytes(b"ban cu")
    monkeypatch.setattr(E.B, "render", lambda *a: (_ for _ in ()).throw(SystemExit("chụp khung hỏng")))
    assert E.render(RID) == 1 and "chụp khung hỏng" in E.state(RID)["reason"]
    monkeypatch.setattr(E.B, "render", lambda rid, f, out: _fake_mp4(out) or {})

    def bad(rid, spec, mp4):
        E.P._atomic_json(E.job(rid) / "qa.json", {"dung_hinh": {"ok": False, "dai_nhat_s": 9}, "chu": {"ok": True}})
        raise RuntimeError("studio QA failed")
    monkeypatch.setattr(E, "qa", bad)
    assert E.render(RID) == 1
    st = E.state(RID)
    assert st["state"] == "hong" and "dung_hinh" in st["reason"] and '"chu"' not in st["reason"]
    assert E.mp4_path(RID).read_bytes() == b"ban cu"         # QA trượt thì bản chính không bị đè


def test_tien_trinh_render_chet_thi_bao_hong(box):
    at = E.put(RID, state="dang_render")["at"]
    with E.owning(RID):
        assert E.status()[0]["state"] == "dang_render"       # còn giữ khoá là còn sống
    assert E.status()[0]["state"] == "hong"
    st = json.loads((E.job(RID) / "ex_state.json").read_text(encoding="utf-8"))
    assert st["state"] == "hong" and st["at"] == at and "đã chết" in st["reason"]


def test_chup_thu_va_doc_loi_khong_dung_toi_cho_render(box, monkeypatch):
    """Đang chờ lượt render mà agent sửa cảnh rồi chụp thử, đọc lời: bản đóng băng, timing và cảnh của lượt render còn nguyên."""
    E.bench(RID)
    E.B.write(E.job(RID) / "timing.json", "của render")
    main = {p: p.read_bytes() for p in [E.job(RID) / "timing.json", *(E.job(RID) / "src").rglob("*.*")]}
    s = (box / "scene.js").read_text(encoding="utf-8")
    (box / "scene.js").write_text(s + "\n// sửa thêm", encoding="utf-8")

    def cap(rid, *a):
        from PIL import Image
        d = E.B.JOBS / rid / "snap"
        d.mkdir()
        assert "sửa thêm" in (E.B.JOBS / rid / "scene.js").read_text(encoding="utf-8")
        Image.new("RGB", (1080, 1920)).save(d / "000.00.jpg")
        (d / "texts.json").write_text("{}")
    monkeypatch.setattr(E.B, "capture", cap)
    seen = []
    monkeypatch.setattr(E.B, "tts", lambda rid: seen.append(E.B.JOBS / rid))
    with E.owning(RID):
        assert E.snap(RID, "0") == 0 and E.tts(RID) == 0
        with pytest.raises(SystemExit, match="đang có lệnh khác"):
            E.submit(RID)
        with pytest.raises(SystemExit, match="đang có lệnh khác"):
            E.render(RID)
    assert seen == [E.job(RID) / "giong" / RID] and {p: p.read_bytes() for p in main} == main


def test_render_dung_loi_cua_ban_dong_bang(box, monkeypatch):
    E.bench(RID)
    frozen = E.B.HOME
    (box / "spec.json").write_text("hỏng dở dang", encoding="utf-8")                  # agent đang viết lại

    def tts(rid):
        assert E.B.load(rid)[0]["id"] == rid
        for f in ("vo.wav", "vo.json"):
            (E.B.JOBS / rid / f).write_text("x")
    monkeypatch.setattr(E.B, "tts", tts)
    E.voice(RID, frozen)
    assert (E.job(RID) / "vo.wav").read_text() == "x" and E.B.JOBS == E.P.JOBS and E.B.HOME == frozen


def test_khong_render_lai_bai_dang_xep_hang(done):
    assert E.submit(RID) == 0
    before = E.mp4_path(RID).read_bytes()
    assert E.render(RID) == 1 and E.state(RID)["state"] == "da_nop" and E.mp4_path(RID).read_bytes() == before
    with pytest.raises(SystemExit, match="đã nộp"):
        E.tts(RID)


def test_tran_ba_bai_mot_ngay(done):
    """Đã nộp 2 bài vẫn nộp được bài thứ 3; trần cũ là 2."""
    for i in range(2):
        _put(f"ex_khac{i}", state="da_nop", nop_luc=E.now().isoformat())
    assert E.submit(RID) == 0 and E.submitted_24h() == E.MAX_DAY == 3


def test_tran_ngay_va_so_kieu_nam_ngoai_cho_agent_ghi(done):
    for i in range(E.MAX_DAY):
        _put(f"ex_khac{i}", state="da_nop", nop_luc=E.now().isoformat())
    (E.WORK / "ex_so_kieu.json").write_text("[]")            # agent "xoá sổ" cũng không đổi được gì
    assert E.submitted_24h() == E.MAX_DAY and E.WORK not in E.book().parents
    with pytest.raises(SystemExit, match="24 giờ"):
        E.submit(RID)


def test_ba_bai_mau_da_vao_so_va_chan_trung_de(box):
    assert [r["style"] for r in E.used_styles()] == ["battle-map-tactics", "siege-fortress-diagram", "exploded-3d"]
    assert not {"battle-map-tactics", "siege-fortress-diagram", "exploded-3d"} & {s["id"] for s in E.styles(None, 129)["goi_y"]}
    for ten, bai in (("Trận Bạch Đằng năm 1288", "bachdang"), ("Trần Hưng Đạo đóng cọc", "bachdang"), ("Kinh thành Cổ Loa xưa", "coloa"), ("Chùa Một Cột ở Hà Nội", "motcot")):
        edit(box, lambda s: s["packaging"].update(title=ten + "?", description_first_line=ten, seo_keywords=[ten]))
        assert any(f"trùng đề với vsd_ex_{bai}" in e for e in E.check(RID)[1]), ten
    for ten in ("Bạch Đằng 938", "Ngô Quyền về Cổ Loa", "Hịch của Trần Hưng Đạo"):      # chuyện khác cùng nơi, cùng người: làm được
        edit(box, lambda s: s["packaging"].update(title=ten + "?", description_first_line=ten, seo_keywords=[ten]))
        assert not any("vsd_ex_" in e for e in E.check(RID)[1]), ten
    assert E.bare("vsd_ex_coloa") == E.bare("ex_coloa") == E.bare("al_coloa") == "coloa"
    d = box.with_name("ex_coloa")
    shutil.copytree(box, d)
    edit(d, lambda s: s.update(id="ex_coloa"))
    assert any("id trùng với ['vsd_ex_coloa']" in e for e in E.check("ex_coloa")[1])


# ---------------- kiểu hình, bản giao việc ----------------
def test_bang_kieu():
    d = json.loads(E.STYLES.read_text(encoding="utf-8"))
    ids = [s["id"] for s in d["styles"]]
    assert len(ids) == len(set(ids)) == 132
    for s in d["styles"]:
        assert s["hop"] in ("cao", "vua", "doi_nhieu") and s["ve"] in ("2d", "3d") and s["de"] and s["viet_hoa"] and set(s["loai"]) <= set(d["loai"])


def test_goi_y_kieu_2d_hop_cao_truoc(box):
    top = E.styles("tran_danh")["goi_y"]
    assert top[0]["hop"] == "cao" and top[0]["ve"] == "2d" and all("tran_danh" in s["loai"] or "trận" in (s["de"] + s["viet_hoa"]).lower() for s in top)


def test_ban_giao_viec_khop_bo_ve():
    brief = (ROOT / "pipelines/vsd/lead/BRIEF.md").read_text(encoding="utf-8")
    for f in ("viet2d.js", "viet3d.js", "stage.js", "three3d.js"):
        js = (SRC / "lib" / f).read_text(encoding="utf-8")
        names = {n for a in re.findall(r"^export (?:async )?(?:const|function|class) ([\w, =]+)", js, re.M) for n in re.findall(r"^\w+", a)} - {"Stage", "boot"}
        row = next(x for x in brief.splitlines() if x.startswith(f"| `{f}`"))
        assert not {n for n in names if not re.search(rf"\b{n}\b", row)}, f
    for f in ("scenes/bachdang.js", "scenes/coloa.js", "scenes/motcot.js"):
        assert Path(f).name in brief
    assert len(list((ROOT / "pipelines/vsd/lead/mau").glob("*.jpg"))) == 3


def test_xong_dung_luc_dang_hoi_trang_thai_thi_khong_bi_ghi_thanh_hong(box, monkeypatch):
    """Render ghi "xong" rồi nhả khoá đúng giữa lần đọc sổ đầu và lúc lấy được khoá."""
    E.put(RID, state="dang_render")
    real, n = E.state, []

    def late(rid):
        st = real(rid)
        n.append(1)
        if len(n) == 1:
            E.P._atomic_json(E.job(rid) / "ex_state.json", {"id": rid, "state": "xong", "ma": ["h"], "mp4_sha": "x"})
        return st
    monkeypatch.setattr(E, "state", late)
    assert E.settle(RID)["state"] == "xong"
    assert real(RID) == {"id": RID, "state": "xong", "ma": ["h"], "mp4_sha": "x"}


def test_hai_lenh_nop_song_song_khong_vuot_tran(done, monkeypatch):
    """Bài khác nộp xong trong lúc lệnh này còn soát: trần đếm lại trong khoá hàng đợi."""
    real = E.P.qa_render

    def slow(spec, mp4):
        real(spec, mp4)
        for i in range(E.MAX_DAY):
            _put(f"ex_khac{i}", state="da_nop", nop_luc=E.now().isoformat())
    monkeypatch.setattr(E.P, "qa_render", slow)
    with pytest.raises(SystemExit, match="24 giờ"):
        E.submit(RID)
    assert not list(E.P.QUEUED.glob("rendered/*.json")) and E.state(RID)["state"] == "xong"


def test_so_chu_thieu_mau_thi_noi_ly_do():
    rep = E.text_check({"0.00": [["CỔ LOA", 200, 200, 880, 320, 120, 1]]})
    assert not rep["ok"] and "chỉ có 1 mốc" in rep["loi"][0]
    assert len(E.fact_rows("| 0–2026 | gõ nhầm |")) == 100


# ---------------- pipeline: tiến trình đăng chết giữa chừng ----------------
@pytest.mark.parametrize("khoa", [{"engine": "explainer"}, {"renderer": "explainer"}])
def test_dang_chet_giua_chung_thi_ve_rendered_khong_ve_ready(box, khoa):
    q = E.P.QUEUED
    f = q / "rendering" / "vsd_ex_thu.json"
    dead = {"claimed_at": E.now().isoformat(), "pid": 999_999_9}
    E.P._atomic_json(f, {"id": "vsd_ex_thu", **khoa, "lease": dead})
    E.P.recover_stale_leases()
    back = json.loads((q / "rendered" / f.name).read_text(encoding="utf-8"))
    assert back["attempts"] == 1 and "lease" not in back and not list(q.glob("ready/*.json"))
    (q / "rendered" / f.name).rename(f)
    E.P._atomic_json(f, {**back, "lease": dead})
    E.P.recover_stale_leases()
    log = json.loads((q / "failed" / "vsd_ex_thu.log.json").read_text(encoding="utf-8"))
    assert log["step"] == "upload" and (q / "failed" / f.name).is_file()


def test_bai_studio_chet_van_ve_ready(box):
    q = E.P.QUEUED
    E.P._atomic_json(q / "rendering" / "al_a.json", {"id": "al_a", "theme": "archive", "lease": {"claimed_at": E.now().isoformat(), "pid": 999_999_9}})
    E.P.recover_stale_leases()
    assert (q / "ready" / "al_a.json").is_file()


def test_vong_tu_dong_doc_duoc_muc_explainer(done):
    """recent_specs, xoay cách kể/nhạc và sức chứa của autoloop khi hàng đợi có bài explainer."""
    from types import SimpleNamespace

    from pipelines.vsd.auto import loop, rotation, spec
    assert E.submit(RID) == 0
    q = E.P.QUEUED
    shutil.copy(q / "rendered" / f"{RID}.json", q / "uploaded" / "ex_truoc.json")
    recent = spec.recent_specs(q)
    assert {r["id"] for r in recent} == {RID}
    assert rotation.pick_cach_ke("al_moi", recent)["id"] and rotation.pick_look("al_moi", recent)
    assert spec.pick_look("al_moi", True, recent)["bgm"] != "ishikari_lore.mp3"          # nhạc của bài explainer cũng tính vào vòng xoay
    cfg = SimpleNamespace(queue=q, ledger=E.P.LEDGER, uploaded=E.P.LEDGER, max_days_ahead=7, slots_per_day=5)
    if hasattr(loop, "_ledger"):
        import unittest.mock as m
        with m.patch.object(loop, "_ledger", lambda c: []):
            assert loop.capacity(cfg)["pending_queue"] == 1


def _child(code):
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-800:]


def test_import_khong_che_module_trung_ten():
    """creator_v2 cũng có `build.py`: nạp ex.py, kể cả nhánh nạp muộn, không được lộ tên trần hay đổi sys.path (CI PR #999 đỏ vì vậy)."""
    _child("import sys; from pipelines.vsd import ex; ex.B.near('cdp'); ex.B.near('capture'); ex.B.near('ngoai')\n"
           "assert not [p for p in sys.path if p.rstrip('/').endswith('hyperframes_short/explainer')], sys.path\n"
           "assert not {'build', 'cdp', 'capture', 'ngoai'} & set(sys.modules)\n"
           "sys.path.insert(0, 'creator_v2/motion/stier')\n"
           "import importlib.util as u; assert u.find_spec('build').origin.endswith('creator_v2/motion/stier/build.py')")


def test_khong_nap_hai_ban_explainer():
    """Hai bản thì JOBS/OUT/HOME lệch nhau. Có sẵn module `build` của nơi khác thì ex vẫn lấy đúng file của mình."""
    _child("import sys, types, importlib.util as u; sys.modules['build'] = types.ModuleType('build')\n"
           "s = u.spec_from_file_location('explainer_build', 'hyperframes_short/explainer/build.py')\n"
           "m = sys.modules['explainer_build'] = u.module_from_spec(s); s.loader.exec_module(m)\n"
           "from pipelines.vsd import ex; assert ex.B is m and m.near('build') is m\n"
           "assert m.near('capture')._cdp is m.near('cdp')")


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg thật trong PATH")
def test_nhan_giay_to_khung_dung_khung_hinh(box, tmp_path, monkeypatch):
    """Nhãn "37.2s" từng cho hình ở giây 37,8. mp4 thử in số khung bằng 9 ô đen trắng; mỗi nhãn phải đúng khung ấy."""
    from PIL import Image
    fps, n, mp4 = 30, 30 * 13, tmp_path / "dem.mp4"
    bits = ((np.arange(n)[:, None] >> np.arange(9)) & 1).astype("uint8") * 255
    raw = np.repeat(np.repeat(bits[:, None, :], 64, 1), 16, 2)                    # khung 144x64
    subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "144x64", "-r", str(fps), "-i", "-",
                    "-pix_fmt", "yuv420p", "-crf", "8", str(mp4)], input=raw.tobytes(), check=True)
    got = []

    def doc(pics, out, **kw):
        for lab, p in pics if kw.get("cols") == 10 else ():
            a = np.asarray(Image.open(p).convert("L").resize((144, 64)))
            got.append((lab, sum(1 << b for b in range(9) if a[20:44, b * 16 + 5:b * 16 + 11].mean() > 127)))
    monkeypatch.setattr(E, "sheet", doc)
    E.job(RID).mkdir(parents=True, exist_ok=True)
    E.review_sheets(RID, mp4, tmp_path / "qa")
    assert [lab for lab, _ in got][:3] == ["0.0s", "1.2s", "2.4s"] and len(got) == 11
    assert [k for _, k in got] == [round(float(lab[:-1]) * fps) for lab, _ in got]
