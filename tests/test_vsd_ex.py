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


def channel(rows, at=None):
    """Bản lưu danh sách bài thật trên kênh."""
    E.P._atomic_json(E.P.channel_book_path(), {"at": (at or E.now()).isoformat(), "rows": rows})


@pytest.fixture
def box(tmp_path, monkeypatch):
    """Bài hợp lệ dựng từ cảnh mẫu Cổ Loa, hàng đợi và jobs giả."""
    monkeypatch.setattr(E, "WORK", tmp_path / "work")
    monkeypatch.setenv("VSD_LEAD_WORK", str(tmp_path / "work"))                            # kenh đọc biến này; không quét nháp thật của máy
    monkeypatch.setattr(E, "PATIENCE", 0)
    monkeypatch.setattr(E.P, "JOBS", tmp_path / "jobs")
    monkeypatch.setattr(E.B, "JOBS", tmp_path / "jobs")
    monkeypatch.setattr(E.B, "OUT", tmp_path / "out")
    monkeypatch.setattr(E.B, "HOME", None)
    monkeypatch.setattr(E.P, "BASE", tmp_path / "vsd")
    monkeypatch.setattr(E.P, "QUEUED", tmp_path / "vsd" / "queue")
    monkeypatch.setattr(E.P, "LEDGER", tmp_path / "vsd" / "uploaded.json")
    monkeypatch.setattr(E.P, "LOG", tmp_path / "vsd" / "log.jsonl")
    monkeypatch.setattr(E.kenh, "TOPICS", tmp_path / "topics_repo")                        # không đụng đề thật trong repo
    channel([])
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
    # cảnh FS, BUD nằm trong repo, dùng thêm lib/kenh2d.js: không đi qua lint của cảnh ngoài repo
    ten = [json.loads(p.read_text(encoding="utf-8"))["scene"] for p in (SRC / "specs").glob("vsd_*.json")]
    assert len(ten) >= 3
    for p in (SRC / "scenes" / f"{t}.js" for t in ten):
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
    (lambda d: [_put(f"ex_khac{i}", state="da_nop", nop_luc=E.now().isoformat()) for i in range(E.MAX_DAY)], "trong ngày"),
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


def test_tran_nam_bai_mot_ngay(done):
    """Đã nộp 4 bài vẫn nộp được bài thứ 5; trần cũ là 3."""
    for i in range(4):
        _put(f"ex_khac{i}", state="da_nop", nop_luc=E.now().isoformat())
    assert E.submit(RID) == 0 and E.submitted_today() == E.MAX_DAY == 5


def test_tran_ngay_va_so_kieu_nam_ngoai_cho_agent_ghi(done):
    for i in range(E.MAX_DAY):
        _put(f"ex_khac{i}", state="da_nop", nop_luc=E.now().isoformat())
    (E.WORK / "ex_so_kieu.json").write_text("[]")            # agent "xoá sổ" cũng không đổi được gì
    assert E.submitted_today() == E.MAX_DAY and E.WORK not in E.book().parents
    with pytest.raises(SystemExit, match="trong ngày"):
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
    with pytest.raises(SystemExit, match="trong ngày"):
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


# ---------------- chống trùng với bài thật trên kênh ----------------
MAC = {"id": "vidMAC00001", "title": "Loa Thành thử nghiệm: chuyện nỏ thần", "tags": ["shorts", "vsd-gt_loa"], "description": "", "privacy": "private",
       "publish_at": "2027-01-08T04:30:00Z", "published_at": "2026-12-14T01:00:00Z"}


def test_bai_hen_gio_tu_may_khac_cung_chan_trung(box):
    channel([MAC])
    assert any("trùng đề với gt_loa" in e for e in E.check(RID)[1])
    channel([{**MAC, "title": "Chuyện khác", "tags": ["vsd-gt_thu"]}])
    assert E.check(RID)[1] == []
    for tag in ("vsd-al_thu", "vsd-ex_thu"):                                               # cùng id sau khi bỏ tiền tố, và chính id này đăng từ máy khác
        channel([{**MAC, "title": "Chuyện khác", "tags": [tag]}])
        assert any("id trùng" in e and tag[4:] in e for e in E.check(RID)[1]), tag
    channel([{**MAC, "title": "Chuyện khác", "tags": [], "description": "x\n#vsd:ex_khac"}, {**MAC, "id": "rock", "tags": [], "publish_at": None, "published_at": "2026-05-01T00:00:00Z"}])
    assert [r["id"] for r in E.kenh.book()[0]] == ["ex_khac"]                              # nhận cả dấu trong mô tả; bỏ video có trước khi kênh đổi nội dung


def test_chua_biet_kenh_co_gi_thi_khong_duoc_coi_la_trong(box):
    E.P.channel_book_path().unlink()
    assert any("chưa thể kết luận" in e for e in E.check(RID)[1])
    channel([], at=E.now() - E.timedelta(days=3))                                          # bản cũ: vẫn làm được, nhưng nói rõ
    spec, errs = E.check(RID)
    assert errs == [] and any("bản lưu lúc" in n for n in E.notes(spec))


def test_nop_va_render_tu_choi_khi_chinh_id_da_o_tren_kenh(done):
    assert E.check(RID)[1] == []                                                           # đang "xong" trên máy này, chưa đăng: không tự chặn mình
    channel([{**MAC, "title": "Chuyện khác", "tags": [f"vsd-{RID}"]}])
    with pytest.raises(SystemExit, match="id trùng"):
        E.submit(RID)
    assert E.in_line(RID) and E.render(RID) == 1 and E.state(RID)["state"] == "xong"


def test_quet_rong_khong_xoa_ban_luu(box, monkeypatch):
    channel([MAC], at=E.now() - E.timedelta(hours=8))
    monkeypatch.setattr(E.P, "list_channel_uploads", lambda c: [])
    with pytest.raises(RuntimeError, match="rỗng"):
        E.P.remote_snapshot("x")
    assert [r["id"] for r in E.kenh.book()[0]] == ["gt_loa"] and not E.P._remote_cache_path().exists()
    E.P.channel_book_path().unlink()
    E.P._atomic_json(E.P.LEDGER, [{"id": "al_a", "video_id": "v"}])                        # mất bản lưu nhưng sổ đăng có bài: vẫn là lỗi quét
    with pytest.raises(RuntimeError):
        E.P.remote_snapshot("x")
    E.P._atomic_json(E.P.LEDGER, [])
    assert E.P.remote_snapshot("x") == [] and E.kenh.book()[0] == []                       # kênh mới thật: rỗng là đúng


def test_ban_cu_khong_de_ban_moi_va_cache_dong_bo_sang_so(box, monkeypatch):
    monkeypatch.setattr(E.P, "list_channel_uploads", lambda c: pytest.fail("cache còn mới, không quét"))
    channel([MAC], at=E.now())
    cu = {"at": (E.now() - E.timedelta(hours=1)).isoformat(), "rows": [{**MAC, "tags": ["vsd-cu"]}]}
    E.P._atomic_json(E.P._remote_cache_path(), cu)
    E.P.remote_snapshot("x")
    assert E.kenh.book()[0][0]["id"] == "gt_loa"
    channel([MAC], at=E.now() - E.timedelta(hours=9))
    E.P.remote_snapshot("x")
    assert E.kenh.book()[0][0]["id"] == "cu" and E.kenh.book()[1].isoformat() == cu["at"]


def test_hai_tien_trinh_cung_hoi_thi_chi_quet_mot_lan(box, monkeypatch):
    import threading
    calls, gate = [], threading.Event()

    def scan(c):
        calls.append(1)
        gate.wait(2)
        return [MAC]
    monkeypatch.setattr(E.P, "list_channel_uploads", scan)
    ts = [threading.Thread(target=E.P.remote_snapshot, args=("x",)) for _ in range(2)]
    [t.start() for t in ts]
    gate.set()
    [t.join(10) for t in ts]
    assert len(calls) == 1 and E.kenh.book()[0][0]["id"] == "gt_loa"


@pytest.mark.parametrize("goi", ["force", "reconcile"])
def test_dua_voi_luot_quet_dang_do_van_quet_moi_quet_sau(box, monkeypatch, goi):
    """Lượt A (agent hỏi `used`) quét từ TRƯỚC khi video kẹt lên kênh, và chỉ ghi cache SAU khi lượt B đã xin quét.
    B phải tự quét lại, không có cache trong tay, và thấy video; nếu lấy kết quả của A thì bài bị đăng lần hai."""
    import threading
    intent = E.P._state_dir("uploading") / "ex_ket.json"
    E.P._atomic_json(intent, {"id": "ex_ket", "started_at": "2026-01-01T00:00:00+00:00", "attempt": 1})
    dang_quet, tha, scans = threading.Event(), threading.Event(), []

    def scan(c):
        scans.append(E.P._remote_cache_path().exists())
        if len(scans) == 1:
            dang_quet.set()
            assert tha.wait(10)
            return [{"id": "cu", "title": "cũ", "tags": ["vsd-cu"]}]
        return [{"id": "vidKET", "title": "bài kẹt", "tags": ["vsd-ex_ket"], "published_at": E.now().isoformat()}]
    monkeypatch.setattr(E.P, "list_channel_uploads", scan)
    a = threading.Thread(target=E.P.remote_snapshot, args=("x",))
    a.start()
    assert dang_quet.wait(10)
    out = []
    b = threading.Thread(target=lambda: out.append(E.P.remote_snapshot("x", force=True) if goi == "force" else E.P._reconcile_intents("x")))
    b.start()
    b.join(.3)
    assert b.is_alive() and len(scans) == 1                  # B đang chờ khoá, A còn quét dở
    tha.set()
    a.join(10), b.join(10)
    assert scans == [False, False]                           # B quét thật, sau khi đã xoá cache A vừa ghi
    if goi == "force":
        assert [r["id"] for r in out[0]] == ["vidKET"]
    else:
        assert out == [True] and not intent.exists() and (E.P.QUEUED / "uploaded" / "ex_ket.json").is_file()
        assert [e["video_id"] for e in E.P.upload_ledger()] == ["vidKET"]
    assert E.kenh.book()[0][0]["id"] == "ex_ket"


def test_force_hong_thi_khong_de_lai_cache_cu(box, monkeypatch):
    E.P._atomic_json(E.P._remote_cache_path(), {"at": E.now().isoformat(), "rows": [MAC]})
    monkeypatch.setattr(E.P, "list_channel_uploads", lambda c: (_ for _ in ()).throw(OSError("mất mạng")))
    with pytest.raises(OSError):
        E.P.remote_snapshot("x", force=True)
    with pytest.raises(OSError):                             # lượt sau cũng phải quét, không được yên tâm với bản cũ
        E.P.remote_snapshot("x")


def test_quet_kenh_giu_ban_luu_ke_ca_khi_cache_bi_xoa(box, monkeypatch):
    monkeypatch.setattr(E.P, "list_channel_uploads", lambda c: [MAC])
    E.P.remote_snapshot("x", force=True)
    E.P._remote_cache_path().unlink()
    monkeypatch.setattr(E.P, "list_channel_uploads", lambda c: (_ for _ in ()).throw(OSError("mất mạng")))
    with pytest.raises(OSError):
        E.P.remote_snapshot("x")
    assert [r["id"] for r in E.kenh.book()[0]] == ["gt_loa"]


def test_de_nhap_trung_bai_tren_kenh_thi_nhac(box, tmp_path):
    channel([MAC])
    f = tmp_path / "lead_x.json"
    f.write_text(json.dumps({"topics": [{"id": "su_a", "seo_keywords": ["Loa Thành thử nghiệm"]}, {"id": "su_b", "seo_keywords": ["Văn Miếu"]}]}), encoding="utf-8")
    assert [x.split(":")[0] for x in E.kenh.clashes(f)] == ["su_a"]


# ---------------- số liệu ----------------
def _yt(creds, url, params):
    return {"items": [{"id": i, "snippet": {"title": i, "publishedAt": "2026-12-01T00:00:00Z"}, "status": {"privacyStatus": "private" if i == "hen" else "public"},
                       "statistics": {"viewCount": "10"}, "contentDetails": {"duration": "PT1M2S"}} for i in params["id"].split(",")]}


def _rep(names, row):
    return {"columnHeaders": [{"name": n} for n in ["video", *names]], "rows": [row]}


@pytest.fixture
def scanned(box, monkeypatch):
    channel([{**MAC, "id": "a", "tags": ["vsd-gt_a"]}, {**MAC, "id": "b", "tags": ["vsd-ex_b"]}, {**MAC, "id": "hen"}])
    monkeypatch.setattr(E.P, "remote_snapshot", lambda c: [])
    E.P._atomic_json(E.P.QUEUED / "uploaded" / "ex_b.json", {"id": "ex_b", "engine": "explainer", "loai": "lap_vong"})
    return box


def test_stats_gom_bai_may_khac_va_so_analytics(scanned):
    def q(c, p):
        assert p["sort"].lstrip("-") in p["metrics"].split(",") and p["filters"] == "video==a,b" and p["ids"] == "channel==MINE"
        return _rep(p["metrics"].split(","), ["b", 7, 131.5, 23])
    d = E.kenh.stats("x", _yt, q)
    a, b = (next(r for r in d["bai"] if r["video_id"] == v) for v in "ab")
    assert len(d["bai"]) == 2 and a["id"] == "gt_a" and a["loai"] is None and a["engagedViews"] is None
    assert (b["loai"], b["engagedViews"], b["avp"], b["giay_xem_tb"], b["giay"]) == ("lap_vong", 7, 131.5, 23, 62)


@pytest.mark.parametrize("loi, noi", [("YouTube Analytics API lỗi (403): bí mật", "không có quyền"), ("mạng: bí mật", "chưa lấy được (RuntimeError)")])
def test_stats_thieu_quyen_van_tra_view(scanned, loi, noi):
    d = E.kenh.stats("x", _yt, lambda c, p: (_ for _ in ()).throw(RuntimeError(loi)))
    assert d["analytics"] == noi and [r["views"] for r in d["bai"]] == [10, 10] and "bí mật" not in json.dumps(d, ensure_ascii=False)


def test_stats_engaged_bi_tu_choi_thi_de_trong_khong_lay_views_the(scanned):
    def q(c, p):
        if "engagedViews" in p["metrics"]:
            raise RuntimeError("lỗi (400)")
        assert p["sort"].lstrip("-") in p["metrics"].split(",")
        return _rep(p["metrics"].split(","), ["b", 90.0, 15])
    b = next(r for r in E.kenh.stats("x", _yt, q)["bai"] if r["video_id"] == "b")
    assert b["engagedViews"] is None and b["avp"] == 90.0


# ---------------- bài lặp vòng ----------------
LOOP = ["Đêm ấy, một viên gạch bay trúng đầu vua Trần Anh Tông.", "Toàn thư chép: đêm nào vua cũng ngồi kiệu ra khỏi cung, gà gáy mới về.",
        "Tới phường lính, có kẻ ném gạch, nghe hô kiệu vua mới bỏ chạy.", "Thượng hoàng thấy vết thương, vua đành khai thật.",
        "Chuyện vỡ lở, cũng chỉ vì một viên gạch."]
SCENE = '''import { smooth } from "../lib/stage.js";
export const fonts = [];
export async function init(st) { return t => { st.type("VIÊN GẠCH", 540, 300, { size: 100 }); st.captions(t); }; }
'''


@pytest.fixture
def vong(box):
    (box / "scene.js").write_text(SCENE, encoding="utf-8")
    edit(box, lambda s: s.update(loai="lap_vong", lines=LOOP, tail=.3, sfx_open=[], audio={"bgm": "ishikari_lore.mp3"}))
    return box


def test_bai_lap_vong_dat_va_loi_mau_trong_brief_cung_dat(vong):
    spec, errs = E.check(RID)
    assert errs == [] and E.notes(spec) == []
    brief = (ROOT / "pipelines/vsd/lead/BRIEF.md").read_text(encoding="utf-8")
    assert re.findall(r"^> (.+)$", brief, re.M) == LOOP
    edit(vong, lambda s: s["lines"].__setitem__(-1, "Từ đó, vua bỏ thói đi chơi đêm."))
    spec, errs = E.check(RID)
    assert errs == [] and any("chưa nhắc lại" in n for n in E.notes(spec))                 # chỉ nhắc, không chặn


@pytest.mark.parametrize("sua, loi", [
    (lambda s: s.update(loai="khac"), "loai là"), (lambda s: s.update(tail=.1), "tail từ 0.2"),
    (lambda s: s["lines"].append("Thêm một câu dài nữa cho quá số tiếng đã định, dài thêm mãi."), "cần 45–62"),
    (lambda s: (s.pop("loai"), s.update(tail=1)), "cần 90–130"), (lambda s: s.pop("loai"), "tail từ 0.8"), (lambda s: s.update(loai="explainer", tail=1), "phải là câu hỏi"),
])
def test_khong_co_khoa_thi_luat_cu_con_nguyen(vong, sua, loi):
    edit(vong, sua)
    assert loi in " ".join(E.check(RID)[1])


@pytest.mark.parametrize("lines", [[], ["  "], [3], None])
def test_loi_rong_bao_loi_khong_crash(vong, capsys, lines):
    edit(vong, lambda s: s.update(lines=lines))
    assert E.main(["check", RID]) == 1
    assert "lines phải là danh sách câu" in capsys.readouterr().out


def test_do_dai_lap_vong_tron_khung(vong):
    spec = {**json.loads((vong / "spec.json").read_text(encoding="utf-8"))}
    d = E.B.length(spec, 17.123)
    assert abs(d * 30 - round(d * 30)) < 1e-2 and 17.423 <= d < 17.423 + 1 / 30
    assert E.B.length({"tail": 1.6}, 17.123) == 18.72 and E.B.length({}, 17.123) == 18.52
    assert E.B.timing_errors({"duration": 22, "lines": []}, spec)[0].endswith("cần 15–21 s")


def test_moc_noi_chi_canh_bao(vong, monkeypatch):
    monkeypatch.setattr(E, "frames", lambda m: None)
    monkeypatch.setattr(E, "picture_checks", lambda f: {"khung_0": {"ok": True}})
    monkeypatch.setattr(E, "text_check", lambda t: {"ok": True})
    monkeypatch.setattr(E, "loudness", lambda m: {"ok": True})
    monkeypatch.setattr(E, "seam_check", lambda m, j: {"chenh": 40, "canh_bao": "nhảy"})
    monkeypatch.setattr(E.P, "_duration_probe", lambda p: (18.0, True))
    mp4 = E.job(RID) / "a.mp4"
    mp4.parent.mkdir(parents=True)
    mp4.write_bytes(b"x")
    assert E.qa(RID, {"loai": "lap_vong"}, mp4)["moi_noi"]["canh_bao"] == "nhảy"
    assert "moi_noi" not in E.qa(RID, {}, mp4)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="máy không có ffmpeg")
@pytest.mark.parametrize("n, nhay", [(60, False), (45, True)])
def test_do_moi_noi_that(tmp_path, n, nhay):
    """Khối trắng chạy vòng 60 khung: cắt đúng một vòng thì liền, cắt ở 3/4 vòng thì nhảy."""
    f = np.zeros((n, 480, 270), np.uint8)
    for i in range(n):
        x = int(90 + 80 * np.sin(2 * np.pi * i / 60))
        f[i, 60:260, x:x + 60] = 255
    mp4 = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "270x480", "-r", "30", "-i", "-", "-pix_fmt", "yuv420p", "-c:v", "libx264", str(mp4)],
                   input=f.tobytes(), check=True)
    rep = E.seam_check(mp4, tmp_path / "loop.jpg")
    assert ("canh_bao" in rep) is nhay and "ok" not in rep, rep
    from PIL import Image
    assert Image.open(tmp_path / "loop.jpg").size == (1620, 960)


@pytest.mark.skipif(not shutil.which("node"), reason="máy không có node")
def test_ham_ve_dau_cua_stage(tmp_path):
    shutil.copy(SRC / "lib" / "stage.js", tmp_path / "stage.mjs")
    (tmp_path / "t.mjs").write_text('''import { Stage } from "./stage.mjs";
const st = Object.create(Stage.prototype); st.dur = 18; const near = (a, b) => { if (Math.abs(a - b) > 1e-9) throw new Error(a + " khác " + b); };
near(st.p(0), 0); near(st.p(18), 1); near(Math.sin(st.vong(0, 3, .2)), Math.sin(st.vong(18, 3, .2))); near(Math.cos(st.vong(18, 2.4)), 1);
near(st.ve(17.5), 0); near(st.ve(18), 1); near(st.khep(7, 2, 5), 7); near(st.khep(7, 2, 18), 2);
const a = st.khep([1, 2], [5, 6], 17.8); st.khep([9, 9], [0, 0], 3); const b = st.khep([1, 2], [5, 6], 17.8); near(a[0], b[0]); near(a[1], b[1]); near(a[0], 3);
const L = { text: "a b.", words: [{ w: "a", t: 17, d: .3 }, { w: "b.", t: 17.4, d: .3 }] };
for (const [loai, end] of [["lap_vong", 17.9], [undefined, 18.3]]) { const s = Object.create(Stage.prototype); s.dur = 18; s.tm = { lines: [L], loai }; near(s._caps().at(-1).b, end); }
const ten = { text: "“Ca-tê”, Ca-tê.", start: 0, end: 2, words: [{ w: "“Ca-tê”,", t: .1, d: .3 }, { w: "constructor", t: .5, d: .3 }, { w: "Ca-tê.", t: 1, d: .3 }] };
const v = Object.create(Stage.prototype); v.dur = 18; v.tm = { lines: [ten], chu_hien: { "Ca-tê": "Katê" } };
const ve = []; v.g = { save() {}, restore() {}, measureText: s => ({ width: s.length * 10 }) }; v.type = s => ve.push(s); v.captions(1);
if (ve.join(" ") !== "“Katê”, constructor Katê.") throw new Error(ve.join(" ")); near(v.cue(0, "Ca-tê", 2), 1);
if (v.hien("“**Ca-tê**”,") !== "“**Katê**”," || v.hien("—") !== "—") throw new Error("bóc dấu hai đầu sai");
v.tm = { lines: [ten] }; ve.length = 0; v.captions(1); if (ve.join(" ") !== "“Ca-tê”, constructor Ca-tê.") throw new Error(ve.join(" "));
console.log("ok");
''', encoding="utf-8")
    r = subprocess.run(["node", str(tmp_path / "t.mjs")], capture_output=True, text=True)
    assert r.stdout.strip() == "ok", r.stderr


def test_y_tuong_ghi_ro_la_goi_y_va_agent_doc_duoc():
    y = (ROOT / "pipelines/vsd/lead/Y_TUONG.md").read_text(encoding="utf-8")
    assert "chưa phải dữ kiện" in y and "tra từng câu" in y and len(re.findall(r"^\| [^|-][^|]*\|", y, re.M)) == 6
    assert "Y_TUONG.md" in (ROOT / "pipelines/vsd/lead/BRIEF.md").read_text(encoding="utf-8")
    assert "Read(//home/ubuntu/vietneu-tts/pipelines/vsd/**)" in (ROOT / "pipelines/vsd/lead/settings.json").read_text(encoding="utf-8")


# ---------------- tra trạng thái một đề ----------------
def _so_de(*rows):
    import sqlite3
    db = E.P.BASE / "autoloop" / "state.sqlite"
    db.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db) as c:
        c.execute("CREATE TABLE topics (id TEXT, status TEXT)")
        c.executemany("INSERT INTO topics VALUES (?,?)", rows)
    c.close()


def test_ex_check_bao_trung_kem_trang_thai_cua_de_kia(box):
    E.P._atomic_json(E.P.BASE / "topics" / "lead_x.json", {"topics": [{"id": "su_loa", "title_hint": "Loa Thành thử nghiệm có thật không"}]})
    _so_de(("su_loa", "failed"))
    assert any(e.startswith("trùng đề với su_loa") and e.endswith("[sổ đề: failed]") for e in E.check(RID)[1])
    channel([{**MAC, "publish_at": "2099-01-08T04:30:00Z"}])
    assert any("trùng đề với gt_loa" in e and "[hẹn đăng 08/01/2099 04:30 UTC]" in e for e in E.check(RID)[1])
    channel([{**MAC, "tags": ["vsd-ex_thu"]}])
    assert any("id trùng" in e and "[hẹn đăng 08/01/2027" in e or "id trùng" in e and "[đã đăng 08/01/2027" in e for e in E.check(RID)[1])


def test_tra_theo_tu_khoa(box):
    E.P._atomic_json(E.P.BASE / "topics" / "lead_x.json", {"topics": [
        {"id": "su_quydien", "title_hint": "Chuông Quy Điền vì sao không kêu", "seo_keywords": ["chuông Quy Điền"]},
        {"id": "van_trangquynh", "title_hint": "Chuyện ông Cống"}, {"id": "su_khac", "title_hint": "Điền Quy khác hẳn"}]})
    _so_de(("su_quydien", "todo"), ("van_trangquynh", "done"))
    E.P._atomic_json(E.P.QUEUED / "ready" / "ex_quydien_1080.json", {"id": "ex_quydien_1080", "packaging": {"title": "Chuông Quy Điền 1080"}})
    E.P._atomic_json(E.P.LEDGER, [{"id": "al_van_trangquynh", "publish_at": "2020-01-02T04:30:00+00:00"}])
    channel([])
    got = {r["id"]: r["trang_thai"] for r in E.kenh.find("QUY ĐIỀN")}
    assert got == {"su_quydien": "sổ đề: todo", "ex_quydien_1080": "hàng đợi: ready"} and E.kenh.find("quy dien") == E.kenh.find("QUY ĐIỀN")
    assert [r["trang_thai"] for r in E.kenh.find("trang quynh")] == ["đã đăng 02/01/2020 04:30 UTC, sổ đề: done"]       # id viết liền
    assert E.kenh.find("không có đâu") == [] == E.kenh.find("  ")
    assert E.kenh.find("al_van_trangquynh") == E.kenh.find("trang quynh")                      # gõ nguyên id cũng được


def test_tra_khong_ra_ban_luu_va_khong_khop_tien_to(box):
    E.P._atomic_json(E.P.QUEUED / "failed_retried" / "al_su_x.20261223T010203.json", {"packaging": {"title": "Chuông Quy Điền"}})
    E.P._atomic_json(E.P.QUEUED / "ready" / "ex_Loa1.json", {"packaging": {"title": "Khác"}})
    E.P._atomic_json(E.P.LEDGER, [{"id": "al_su_y", "publish_at": None, "uploaded_at": "2020-01-02T04:30:00+00:00"}])
    channel([{**MAC, "tags": [], "title": "Chuyện khác"}])
    assert E.kenh.find("quy điền") == []
    assert [E.kenh.find(x) for x in ("ex", "al", "vsd", "video", "vid")] == [[]] * 5
    assert [r["id"] for r in E.kenh.find("loa1")] == ["ex_Loa1"]
    assert E.kenh.fate("su_y") == "đã đăng 02/01/2020 04:30 UTC"
    E.P._atomic_json(E.P.LEDGER, [{"id": "al_su_y", "publish_at": "2020-01-02T11:30:00+07:00"}])
    assert E.kenh.fate("su_y") == "đã đăng 02/01/2020 04:30 UTC"                 # giờ Việt Nam đổi sang UTC


def test_tra_theo_thu_tu_co_dinh(box):
    for d, t in ((E.kenh.TOPICS, "Bản trong repo"), (E.P.BASE / "topics", "Bản agent nạp")):
        E.P._atomic_json(d / "a.json", {"topics": [{"id": "su_chuong", "title_hint": t}]})
    assert [r["tieu_de"] for r in E.kenh.find("su chuong")] == ["Bản trong repo"]


# ---------------- đề nháp so với đề đã có ----------------
def _de(i, *kw, **more):
    return {"id": i, "title_hint": f"Tiêu đề {i}", "seo_keywords": list(kw), **more}


def _nap(name, *topics):
    """Ghi file đề rồi đồng bộ vào sổ thật (bỏ qua kiểm hình dạng: ở đây chỉ so từ khoá)."""
    from pipelines.vsd.auto import topics as T
    E.P._atomic_json(E.P.BASE / "topics" / name, {"topics": [{"lane": "su", **t} for t in topics]})
    st = T.Store(E.P.BASE / "autoloop" / "state.sqlite")
    with pytest.MonkeyPatch.context() as m:
        m.setattr(T, "validate_topic", lambda t: [])
        st.sync_dir(E.P.BASE / "topics")
    return st


def _nhap(tmp_path, *topics):
    f = tmp_path / "lead_20261223.json"
    f.write_text(json.dumps({"topics": list(topics)}), encoding="utf-8")
    return f


def test_de_nhap_chung_tu_khoa_voi_de_da_co_thi_nhac(box, tmp_path):
    st = _nap("lead_20261222.json", _de("dia_saigon", "vì sao gọi là Sài Gòn", "Sài Gòn xưa"), _de("dia_deongang", "Đèo Ngang"),
              _de("van_quadeo", "Bà  Huyện Thanh Quan"), _de("su_hong", "cầu Hiền Lương"))
    st.finish("su_hong", "failed", "x")
    st.finish("van_quadeo", "done", None, "v")
    E.P._atomic_json(E.kenh.TOPICS / "dot.json", {"topics": [_de("su_moi", "ải Chi Lăng")]})      # chưa đồng bộ vào sổ
    out = E.kenh.overlaps(_nhap(tmp_path, _de("a1", "Vì sao gọi là  SÀI GÒN?"), _de("a2", "đèo ngang", "bà huyện thanh quan"), _de("a3", "cầu Hiền Lương"),
                                _de("a4", "Ải Chi Lăng"), _de("a5", "deo ngang"), _de("a6", "Đèo Ngang Quảng Bình")))
    assert out == ["a1: chung từ khoá “vì sao gọi là sài gòn” với dia_saigon “Tiêu đề dia_saigon” [todo]",
                   "a2: chung từ khoá “đèo ngang” với dia_deongang “Tiêu đề dia_deongang” [todo]",
                   "a2: chung từ khoá “bà huyện thanh quan” với van_quadeo “Tiêu đề van_quadeo” [done]",
                   "a4: chung từ khoá “ải chi lăng” với su_moi “Tiêu đề su_moi” [chưa vào sổ]"]


def test_de_chi_con_trong_so_van_duoc_so(box, tmp_path):
    _nap("lead_20261222.json", _de("dia_deongang", "Đèo Ngang"))
    E.P._atomic_json(E.P.BASE / "topics" / "lead_20261222.json", {"topics": []})
    assert E.kenh.overlaps(_nhap(tmp_path, _de("a1", "đèo ngang"))) == ["a1: chung từ khoá “đèo ngang” với dia_deongang “Tiêu đề dia_deongang” [todo]"]


def test_de_nhap_trung_nhau_trong_cung_file_va_unicode_to_hop(box, tmp_path):
    import unicodedata
    out = E.kenh.overlaps(_nhap(tmp_path, _de("a1", "Đèo Ngang", "lịch sử Việt Nam"), _de("a2", unicodedata.normalize("NFD", "đèo ngang")), _de("a3", "Lịch sử Việt Nam")))
    assert out == ["a2: chung từ khoá “đèo ngang” với a1 “Tiêu đề a1” [cùng file nháp]"]


def test_tu_khoa_qua_chung_thi_khong_bao_tung_de_nhung_noi_ra(box, tmp_path):
    _nap("dot.json", *(_de(f"su_{i}", "khởi nghĩa Lam Sơn", "nhà Trần") for i in range(E.kenh.COMMON)))
    out = E.kenh.overlaps(_nhap(tmp_path, _de("a1", "khởi nghĩa Lam Sơn", "Nhà Trần")))
    assert len(out) == 1 and "không so theo từ khoá" in out[0] and "khởi nghĩa lam sơn" in out[0]


def test_khong_doc_duoc_so_thi_khong_im_lang(box, tmp_path):
    import sqlite3
    db = E.P.BASE / "autoloop" / "state.sqlite"
    db.parent.mkdir(parents=True)
    db.write_text("không phải sqlite " * 50)
    with pytest.raises(sqlite3.Error):
        E.kenh.overlaps(_nhap(tmp_path, _de("a1", "Đèo Ngang")))


def test_tra_ca_bai_dang_soan(box):
    ex = E.WORK / "ex"
    E.P._atomic_json(ex / "ex_deongang" / "spec.json", {"packaging": {"title": "Đường qua núi", "seo_keywords": ["Đèo Ngang"]}})
    E.P._atomic_json(ex / "ex_deongang2" / "spec.json", {"packaging": ["sai dạng"]})
    (ex / "ex_deongang3").mkdir()
    (ex / "ex_deongang3" / "spec.json").write_text("{dở")
    E.P._atomic_json(ex / "ex_deongang4" / "spec.json", {"packaging": {"title": "Đèo Ngang"}})
    E.P._atomic_json(E.P.LEDGER, [{"id": "vsd_ex_deongang4", "publish_at": "2020-01-02T04:30:00+00:00"}])
    _so_de(("deongang2", "failed"))
    assert {r["id"]: r["trang_thai"] for r in E.kenh.find("đèo ngang")} | {r["id"]: r["trang_thai"] for r in E.kenh.find("deongang")} == {
        "ex_deongang": "đang soạn", "ex_deongang2": "đang soạn, sổ đề: failed", "ex_deongang3": "đang soạn",
        "vsd_ex_deongang4": "đã đăng 02/01/2020 04:30 UTC"}


def test_status_gon_bai_dang_lam_truoc_va_giu_loi():
    rows = [{"id": "ex_nop", "state": "da_nop", "at": "2026-12-30T09", "qa": {"chu": {"ok": True}}, "to_soat": ["/a/qa/to_1.jpg"]},
            {"id": "ex_cu", "state": "hong", "at": "2026-12-28T01", "reason": "QA trượt", "to_soat": ["/a/qa/to_1.jpg", "/a/qa/to_2.jpg"],
             "qa": {"chu": {"ok": True}, "moi_noi": {"ok": True, "lech": 1}, "am": {"ok": False}, "la": 3}},
            {"id": "long_moi", "state": "xong", "at": "2026-12-29T01", "chuong": {"ch01": {"dai": 9}, "ch02": "chưa dựng"},
             "canh_bao": ["ch02: khung trống"], "to_soat": []},
            {"id": "ex_dat", "state": "xong", "at": None, "reason": None, "sua_sau_render": False, "qa": {"chu": {"ok": True}}},
            {"id": "long_nop", "state": "cho_lead", "at": "2026-12-30T08", "canh_bao": ["cũ"]}]
    got = [json.loads(s) for s in E.brief(rows).splitlines()]
    assert [r["id"] for r in got] == ["long_moi", "ex_cu", "ex_dat", "ex_nop", "long_nop"]
    assert list(got[0])[3] == "canh_bao" and got[0]["chua_dung"] == "ch02" and "chuong" not in got[0]
    assert set(got[1]["qa"]) == {"moi_noi", "am", "la"} and got[1]["to_soat"] == "to_1.jpg to_2.jpg" and got[1]["reason"] == "QA trượt"
    assert got[2] == {"id": "ex_dat", "state": "xong", "sua_sau_render": False}
    assert all(set(r) == {"id", "state", "at"} for r in got[3:]) and "qa" in rows[1] and "chuong" in rows[2]
    assert E.brief([]) == ""


def test_lenh_status_gon_khi_khong_ten_day_du_khi_co_ten(box, capsys):
    E.put(RID, state="da_nop")
    capsys.readouterr()
    assert E.main(["status"]) == 0 and set(json.loads(capsys.readouterr().out)) == {"id", "state", "at"}
    assert E.main(["status", RID]) == 0 and "to_soat" in json.loads(capsys.readouterr().out)[0]
    assert E.main(["status", RID, "thua"]) == 2
