"""Long ngang của VSD (pipelines/vsd/long_ex.py): dựng từng chương, làm tiếp khi đứt, nhường Short, chỉ nộp phiếu. Không TTS, không trình duyệt."""
import json
import re
import shutil
import subprocess
import wave
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pytest

from pipelines.vsd import long_ex as L

ROOT = Path(__file__).resolve().parents[1]
E, P, B = L.E, L.P, L.B
RID = "long_thu"
CANH = '''import { W, H } from "../lib/stage.js";
export const fonts = ["Playfair Display"];
export async function init(st) { const a = st.cue(0, "chuyện"); return t => { st.type("Chữ", W / 2, H / 2); st.captions(t); }; }
'''
can_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="máy không có ffmpeg")


def spec(cau):
    return {"webgl": False, "lines": [f"Câu {cau} kể một chuyện cũ ở kinh thành ngày trước.", "Người ta còn nhắc tới bây giờ, dù ít ai nhớ gốc."], "tail": 1.2,
            "sfx_open": [["drum", .6]], "audio": {"cues": [{"at": [1, "nhắc"], "sfx": "bell"}]}}


@pytest.fixture
def box(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "WORK", tmp_path / "work")
    monkeypatch.setattr(E, "PATIENCE", 0)
    monkeypatch.setattr(P, "JOBS", tmp_path / "jobs")
    monkeypatch.setattr(B, "JOBS", tmp_path / "jobs")
    monkeypatch.setattr(B, "OUT", tmp_path / "out" / "explainer")
    monkeypatch.setattr(B, "HOME", None)
    monkeypatch.setattr(P, "BASE", tmp_path / "vsd")
    monkeypatch.setattr(P, "QUEUED", tmp_path / "vsd" / "queue")
    monkeypatch.setattr(P, "LOG", tmp_path / "vsd" / "log.jsonl")
    d = tmp_path / "work" / "long" / RID
    ds = [{"id": f"ch{i:02d}", "ten": f"Chuyện {i}"} for i in (1, 2, 3)]
    for i, c in enumerate(ds, 1):
        (d / c["id"]).mkdir(parents=True)
        (d / c["id"] / "spec.json").write_text(json.dumps(spec(i), ensure_ascii=False), encoding="utf-8")
        (d / c["id"] / "scene.js").write_text(CANH, encoding="utf-8")
    (d / "facts.md").write_text("## ch01\n## ch02\n## ch03\nhttps://zh.wikisource.org/x\n", encoding="utf-8")
    book = {"id": RID, "lane": "vsd_su", "tieu_de": "Câu cửa miệng có gốc từ sử", "mo_ta": "Mô tả.", "tu_khoa": ["câu cửa miệng"], "hashtags": ["#vansudia"],
            "nguon": ["Đại Việt sử ký toàn thư"], "nhac": ["ishikari_lore.mp3", "darkling.mp3"], "chuong": ds}
    (d / "long.json").write_text(json.dumps(book, ensure_ascii=False), encoding="utf-8")
    return d


def sua(p, f):
    s = json.loads(p.read_text(encoding="utf-8"))
    f(s)
    p.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")


def test_doi_bang_doc_thi_chuong_co_chu_do_dung_lai(box, monkeypatch):
    """Có bản đọc mới: đổi cách đọc "HPG" chỉ làm hỏng khoá chương nói tới HPG. Không có: khoá y như trước, không dính bảng đọc."""
    import hashlib
    from tts_core import text as T
    sua(box / "ch02" / "spec.json", lambda s: s["lines"].__setitem__(0, "Câu này kể chuyện HPG ở kinh thành ngày trước."))
    khoa = lambda: [p["khoa"] for p in L.load(RID)[1]]  # noqa: E731
    cu = khoa()
    s1 = json.loads((box / "ch01" / "spec.json").read_text(encoding="utf-8"))
    assert cu[0] == hashlib.sha256((json.dumps([s1["lines"], s1["tail"], s1["webgl"]], ensure_ascii=False) + CANH).encode()).hexdigest()
    sua(box / "long.json", lambda b: b.__setitem__("tts_engine", "vieneu-3.9.1-fp32"))
    book, parts, errs = L.load(RID)
    moi = khoa()
    assert not errs and all(a != b for a, b in zip(cu, moi)) and all(p["spec"]["tts_engine"] == "vieneu-3.9.1-fp32" for p in parts)
    monkeypatch.setattr(T, "readings", lambda: {"text_overrides": {"HPG": "khác"}, "phoneme_dict": {}})
    assert [a == b for a, b in zip(moi, khoa())] == [True, False, True]
    sua(box / "long.json", lambda b: b.pop("tts_engine"))
    assert khoa() == cu


def test_chu_hien_chi_lam_chuong_co_ten_do_dung_lai(box):
    sua(box / "ch02" / "spec.json", lambda s: s["lines"].__setitem__(0, "Hôm ấy là lễ “**Ca-tê**”, kể chuyện cũ ở kinh thành ngày trước."))
    khoa = lambda: [p["khoa"] for p in L.load(RID)[1]]  # noqa: E731
    cu = khoa()
    sua(box / "long.json", lambda b: b.__setitem__("chu_hien", {"Ca-tê": "Katê", "Ra-glai": "Raglai"}))
    _, parts, errs = L.load(RID)
    assert not errs and [p["spec"].get("chu_hien") for p in parts] == [None, {"Ca-tê": "Katê"}, None]
    assert [a == b for a, b in zip(cu, khoa())] == [True, False, True]
    assert B.marks(parts[1]["spec"])["chu_hien"] == {"Ca-tê": "Katê"}


@pytest.mark.parametrize("bang", [[], {"Ca-tê.": "Katê"}, {"Mi la nô": "Milano"}, {"Ca-tê": ""}, {"Ca-tê": 3}, {"Ca-tê": "x" * 25}])
def test_chu_hien_sai_dang_thi_bao(box, bang):
    sua(box / "long.json", lambda b: b.__setitem__("chu_hien", bang))
    assert any("chu_hien có dạng" in e for e in L.load(RID)[2])


def test_chu_hien_khai_trong_chuong_thi_bao(box):
    sua(box / "ch01" / "spec.json", lambda s: s.__setitem__("chu_hien", {"Ca-tê": "Katê"}))
    assert any("chu_hien khai ở long.json" in e for e in L.load(RID)[2])


@pytest.fixture
def may(box, monkeypatch):
    """Máy giả: ghi lại việc đọc lời, chụp đoạn và lúc nào khoá render đang bị giữ."""
    viec, giu = [], [0]
    that = P.render_slot

    @contextmanager
    def slot():
        with that() as free:
            giu[0] += free
            viec.append("giữ")
            yield free
            giu[0] -= free

    def tts(cid):
        assert giu[0]
        viec.append(("lời", cid))
        tm = B.estimate(cid)
        (P.JOBS / cid / "vo.wav").write_bytes(b"x")
        return tm

    def chup(cid, *a):
        assert giu[0] and a[0] in ("render", "snap")
        if a[0] == "snap":
            viec.append(("thử", cid, a[a.index("--at") + 1]))
            return
        viec.append(("chụp", cid, a[a.index("--frames") + 1]))
        Path(a[a.index("--out") + 1]).write_text("x")
        (P.JOBS / cid / "texts.json").write_text(json.dumps({a[2].split(":")[0]: []}))
    monkeypatch.setattr(P, "render_slot", slot)
    monkeypatch.setattr(B, "tts", tts)
    monkeypatch.setattr(B, "capture", chup)
    monkeypatch.setattr(L, "PIECE", 3)
    monkeypatch.setattr(L, "join_video", lambda files, out: out.write_text("".join(f.read_text() for f in files)))
    monkeypatch.setattr(L, "part_qa", lambda *a: (["nhắc"], []))
    monkeypatch.setattr(L, "part_sheets", lambda *a: None)
    monkeypatch.setattr(L, "mix", lambda book, parts, raw: raw.write_text("phim") and {"dai": 33 * 60.0, "moc": [(0, "a")], "giong": raw})
    monkeypatch.setattr(L, "film_qa", lambda *a: ({"lufs": -16}, [], []))
    monkeypatch.setattr(L.time, "sleep", lambda s: viec.append("chờ"))
    return viec


def chup(viec):
    return [v[1][-4:] for v in viec if v[0] == "chụp"]


# ---------------- gói bản đồ ----------------
JPG = b"\xff\xd8\xff" + b"anh"
NUOC = {"dat": [], "dao": []}


@pytest.fixture
def bando(box):
    """ch02 dùng bản đồ, hai chương kia thì không."""
    d = box / "bando"
    d.mkdir()
    (d / "cua.jpg").write_bytes(JPG)
    (d / "bando.json").write_text(json.dumps({"anh": {"cua": {"tep": "cua.jpg"}}, "nuoc": NUOC}), encoding="utf-8")
    f = box / "ch02" / "scene.js"
    f.write_text('import { napBanDo } from "../lib/bando.js";\n' + CANH, encoding="utf-8")
    return d


def test_doi_anh_ban_do_thi_chi_chuong_dung_ban_do_dung_lai(box, bando, may):
    assert L.render(RID) == 0
    assert (P.JOBS / f"{RID}_ch02" / "bando" / "cua.jpg").read_bytes() == JPG and not (P.JOBS / f"{RID}_ch01" / "bando").exists()
    dau = L.digest(*L.load(RID)[:2])
    may.clear()
    (bando / "cua.jpg").write_bytes(JPG + b"moi")
    assert L.digest(*L.load(RID)[:2]) != dau                 # phiếu cũ không còn khớp
    assert L.render(RID) == 0
    assert set(chup(may)) == {"ch02"} and (P.JOBS / f"{RID}_ch02" / "bando" / "cua.jpg").read_bytes() == JPG + b"moi"


@pytest.mark.parametrize("hong, loi", [
    (lambda d: (d / "cua.jpg").unlink(), "không đọc được"),
    (lambda d: (d / "cua.jpg").write_bytes(b"GIF89a"), "JPEG"),
    (lambda d: (d / "cua.jpg").write_bytes(JPG + b"0" * 2_000_001), "quá 2000 KB"),
    *[(lambda d, x=x: (d / "bando.json").write_text(json.dumps({"anh": {"a": {"tep": x}}, "nuoc": NUOC})), "tên ảnh") for x in ("../../long.json", "./cua.jpg", "cua.jpg/", ["cua.jpg"], None)],
    (lambda d: (d / "bando.json").write_text('{"anh": {"a": {"tep": "cua.jpg"}}}'), "sai dạng"),
    (lambda d: (d / "bando.json").write_text('{"anh": '), "bando:"),
    (lambda d: (d / "bando.json").write_text('{"anh": ["cua.jpg"]}'), "sai dạng"),
    (lambda d: (d / "bando.json").write_text('[]'), "sai dạng"),
    (lambda d: ((d / "that.bin").write_bytes(JPG), (d / "cua.jpg").unlink(), (d / "cua.jpg").symlink_to(d / "that.bin")), "không đọc được"),
    (lambda d: (d.rename(d.parent / "that"), d.symlink_to(d.parent / "that")), "liên kết"),
])
def test_goi_ban_do_hong_thi_bao_dung_chuong(box, bando, hong, loi):
    hong(bando)
    errs = L.load(RID)[2]
    assert len(errs) == 1 and errs[0].startswith("ch02: bando:") and loi in errs[0]


def test_goi_ban_do_qua_nang_ca_goi(box, bando, monkeypatch):
    monkeypatch.setattr(L.ngoai, "MAX_BANDO_ALL", 50)
    assert "gói bản đồ quá" in L.load(RID)[2][0]


def test_goi_ban_do_doi_sau_khi_soat_thi_dung_va_khong_de_sot(bando, box, tmp_path):
    job, key = tmp_path / "job", L.ngoai.bando_key(L.ngoai.bando_doc(box))
    L.ngoai.bando_copy(box, job, key)
    assert (job / "bando" / "cua.jpg").read_bytes() == JPG
    (bando / "cua.jpg").write_bytes(JPG + b"khac")
    with pytest.raises(ValueError, match="vừa bị đổi"):
        L.ngoai.bando_copy(box, job, key)
    assert not (job / "bando").exists()


def test_chuong_thoi_dung_ban_do_thi_don_goi_cu(box, bando, may):
    assert L.render(RID) == 0
    (box / "ch02" / "scene.js").write_text(CANH, encoding="utf-8")
    assert L.render(RID) == 0 and not (P.JOBS / f"{RID}_ch02" / "bando").exists()


def test_phim_khong_ban_do_giu_nguyen_ma_phieu_cu(box):
    import hashlib
    book, parts, _ = L.load(RID)
    cu = hashlib.sha256(json.dumps([book, [[p["spec"], p["js"]] for p in parts]], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    assert L.digest(book, parts) == cu


# ---------------- soát ----------------
def test_bai_hop_le_va_uoc_thoi_luong(box):
    book, parts, errs = L.check(RID)
    assert errs == [] and [p["cid"] for p in parts] == [f"{RID}_ch0{i}" for i in (1, 2, 3)]
    assert any("phút" in n for n in L.notes(RID, book, parts)) and not any("facts" in n for n in L.notes(RID, book, parts))


@pytest.mark.parametrize("sua_book, loi", [
    (lambda b: b.update(publish_at="2027-01-01"), "khoá lạ: publish_at"), (lambda b: b.update(nhac=["../x.mp3"]), "nhạc phải thuộc"),
    (lambda b: b.update(chuong=[{"id": "../x", "ten": "a"}]), "chuong có dạng"), (lambda b: b["chuong"].append(b["chuong"][0]), "id lặp"),
    (lambda b: b.update(tieu_de="x" * 101), "100 ký tự"), (lambda b: b.update(mo_ta="Kể chuyện Hoàng Sa."), "cụm cấm"), (lambda b: b.update(id="long_khac"), "trùng tên"),
])
def test_chan_long_json_sai(box, sua_book, loi):
    sua(box / "long.json", sua_book)
    assert loi in " ".join(L.check(RID)[2])


def test_loi_cua_chuong_ghi_ro_chuong_nao(box):
    sua(box / "ch02" / "spec.json", lambda s: s["audio"].update(bgm="darkling.mp3"))
    (box / "ch03" / "scene.js").write_text(CANH.replace('"chuyện"', '"không có"') + 'fetch("/x")', encoding="utf-8")
    errs = L.check(RID)[2]
    assert any(e.startswith("ch02: nhạc khai ở long.json") for e in errs) and any(e.startswith("ch03: cảnh dùng tên bị cấm: fetch") for e in errs)
    (box / "ch03" / "scene.js").write_text(CANH.replace('"chuyện"', '"không có"'), encoding="utf-8")
    assert any(e.startswith("ch03: cảnh gắn vào từ không có") for e in L.check(RID)[2])


def test_spec_tren_20_kb_qua_ca_check_lan_buoc_dung(box):
    sua(box / "ch01" / "spec.json", lambda s: s.update(lines=["Một câu kể chuyện cũ ở kinh thành ngày trước, còn nhắc mãi."] + [f"Câu thứ {i} kể tiếp chuyện ấy." for i in range(180)],
        audio={"cues": [{"at": [1 + i % 180, "kể"], "sfx": "tick", "gain": .3} for i in range(400)]}))
    assert 20_000 < (box / "ch01" / "spec.json").stat().st_size < 40_000
    _, parts, errs = L.check(RID)
    assert errs == []
    L.freeze(parts[0]["cid"], parts[0]["spec"], parts[0]["js"], P.JOBS / "src")
    assert B.estimate(parts[0]["cid"])["duration"] > 60


@pytest.mark.parametrize("doi", [{"lines": [123]}, {"lines": "abc"}, {"tail": "abc"}, {"tail": None}, {"audio": None}, {"webgl": None}])
def test_check_bao_loi_chu_khong_no_khi_spec_sai_kieu(box, doi, capsys):
    sua(box / "ch02" / "spec.json", lambda s: s.update(doi))
    assert L.main(["check", RID]) == 1
    out = capsys.readouterr().out
    assert "ch02: " in out and "ĐẠT" not in out


def test_chuong_long_khong_lot_vao_duong_short(tmp_path, monkeypatch, box):
    monkeypatch.setattr(E, "WORK", tmp_path / "work")
    d = tmp_path / "work" / "ex" / "ex_long"
    d.mkdir(parents=True)
    (d / "spec.json").write_text(json.dumps({**spec(1), "id": "ex_long", "lane": "vsd_su", "loai": "chuong"}), encoding="utf-8")
    (d / "scene.js").write_text(CANH, encoding="utf-8")
    assert "work/long/" in E.check("ex_long")[1][0]


# ---------------- khổ hình ----------------
def test_chi_chuong_long_dung_kho_ngang(box):
    book, parts, _ = L.load(RID)
    s = {**parts[0]["spec"], "channel": "vsd"}
    assert B.marks(s)["kho"] == "ngang" and abs(B.length(s, 10.01) * 30 - 337) < .01     # 11,21 s làm tròn lên đủ khung
    assert "kho" not in B.marks({}) and "kho" not in B.marks({"loai": "lap_vong"})


def test_vung_an_toan_theo_kho():
    o = lambda x0, y0, x1, y1, z=60: {"1.00": [["chữ", x0, y0, x1, y1, z, 1]]}  # noqa: E731
    assert E.safe_errors(o(1200, 400, 1800, 460), wide=True) == [] and "tràn mép ngang" in E.safe_errors(o(1200, 400, 1800, 460))[0]
    assert "sát mép dưới" in E.safe_errors(o(800, 980, 1000, 1040), wide=True)[0] and E.safe_errors(o(500, 980, 900, 1040)) == []
    assert "cột nút" in E.safe_errors(o(800, 1100, 1000, 1160))[0]


@pytest.mark.parametrize("n", [1, 299, 1350, 1351, 1649, 1650, 5000])
def test_cat_doan_phu_du_khung(n):
    cut = L.pieces(n)
    assert cut[0][0] == 0 and cut[-1][1] == n and all(a[1] == b[0] for a, b in zip(cut, cut[1:])) and all(z > a for a, z in cut)
    assert all(z - a >= 300 for a, z in cut) or len(cut) == 1


# ---------------- dựng, làm tiếp, nhường máy ----------------
def test_dung_het_roi_lan_sau_chi_dung_chuong_doi_hinh(box, may):
    assert L.render(RID) == 0 and set(chup(may)) == {"ch01", "ch02", "ch03"}
    st = E.state(RID)
    assert st["state"] == "xong" and st["mp4_sha"] and "Mô tả." in (box / "mo_ta.txt").read_text(encoding="utf-8")
    may.clear()
    sua(box / "long.json", lambda b: b.update(tieu_de="Tên khác", nhac=["darkling.mp3"]))
    sua(box / "ch03" / "spec.json", lambda s: s["audio"].update(cues=[]))
    assert L.status(RID)[0]["sua_sau_render"]
    assert L.render(RID) == 0 and chup(may) == []                       # đổi nhạc, tiếng động, tên: chỉ trộn lại
    sua(box / "ch02" / "spec.json", lambda s: s["lines"].__setitem__(0, "Câu mới kể chuyện khác hẳn về làng ven sông ngày ấy."))
    assert L.render(RID) == 0 and set(chup(may)) == {"ch02"}
    assert L.status(RID)[0]["chuong_xong"] == "3/3" and not L.status(RID)[0]["sua_sau_render"]


def test_chung_js_chen_vao_chuong_co_goi_va_chi_chuong_do_dung_lai(box, may):
    goi = CANH.replace("const a", "\n  // @chung\n  const a")
    (box / "ch02" / "scene.js").write_text(goi, encoding="utf-8")
    assert any(e.startswith("ch02: không thấy file chung.js") for e in L.check(RID)[2])
    (box / "chung.js").write_text(r"const mam = s => s.replace(/(a)/g, '\1');", encoding="utf-8")
    book, parts, errs = L.load(RID)
    assert not errs and "@chung" not in parts[1]["js"] and r"'\1');" in parts[1]["js"]
    assert L.render(RID) == 0 and set(chup(may)) == {"ch01", "ch02", "ch03"}
    may.clear()
    (box / "chung.js").write_text("const mam = 2;", encoding="utf-8")
    assert L.render(RID) == 0 and set(chup(may)) == {"ch02"}
    (box / "chung.js").write_text('fetch("/x")', encoding="utf-8")
    assert any(e.startswith("ch02: cảnh dùng tên bị cấm: fetch") for e in L.check(RID)[2])
    (box / "chung.js").write_text("/*" + "x" * 119_900 + "*/", encoding="utf-8")
    assert any(e.startswith("ch02: scene.js cộng chung.js quá") for e in L.check(RID)[2])


def test_dut_giua_chuong_thi_lam_tiep_tu_doan_do(box, may, monkeypatch):
    that, dem = B.capture, []

    def gay(*a):
        if len(dem) == 1:
            dem.append(0)
            raise SystemExit("Chromium chết")
        dem.append(1)
        that(*a)
    monkeypatch.setattr(L, "pieces", lambda n: [(0, 60), (60, 120), (120, n)])
    monkeypatch.setattr(B, "capture", gay)
    assert L.render(RID) == 1 and E.state(RID)["state"] == "hong" and "Chromium chết" in E.state(RID)["reason"]
    assert L.render(RID) == 0
    assert [v[2] for v in may if v[0] == "chụp" and v[1].endswith("ch01")][:2] == ["0:60", "60:120"]
    assert sum(v[0] == "chụp" and v[1].endswith("ch01") for v in may) == 3                      # đoạn đầu không chụp lại


def test_loi_o_cho_doi_canh_lo_ra_truoc_khi_dung(box, may, monkeypatch):
    """Cảnh vào sớm hơn đầu câu: chụp thử sát trước mỗi câu, hỏng thì dừng ngay, chưa tốn đoạn nào."""
    that = B.capture
    assert L.ranh_gioi({"lines": [{"start": 0}, {"start": 42.82}]}) == [42.74, 42.79] and L.ranh_gioi({"lines": []}) == []

    def gay(cid, *a):
        if a[0] == "snap":
            raise SystemExit("B[j] is not a function")
        that(cid, *a)
    monkeypatch.setattr(B, "capture", gay)
    assert L.render(RID, "ch01") == 1 and "B[j]" in E.state(RID)["reason"] and not chup(may)
    monkeypatch.setattr(B, "capture", that)
    assert L.render(RID, "ch01") == 0
    ten = [v[0] for v in may if v[0] in ("thử", "chụp")]
    assert ten[0] == "thử" and ten.count("thử") == 1 and ten.count("chụp") >= 1


def test_bo_ve_doi_giua_chuong_thi_chup_lai_chuong_do(box, may, monkeypatch):
    khoa = ["a"]
    monkeypatch.setattr(L, "lib_key", lambda: khoa[0])
    monkeypatch.setattr(L, "pieces", lambda n: [(0, 60), (60, n)])
    that = B.capture
    monkeypatch.setattr(B, "capture", lambda *a: that(*a) if "0:60" in a or "snap" in a else (_ for _ in ()).throw(SystemExit("đứt")))
    assert L.render(RID, "ch01") == 1
    khoa[0] = "b"
    monkeypatch.setattr(B, "capture", that)
    assert L.render(RID, "ch01") == 0 and [v[2] for v in may if v[0] == "chụp"].count("0:60") == 2


def test_sua_roi_hoan_tac_sau_khi_dut_thi_dung_lai(box, may, monkeypatch):
    """xong.json của bản A không được sống sót khi file của chương đã bị bản B ghi đè."""
    p = box / "ch01" / "spec.json"
    cu, that = p.read_text(encoding="utf-8"), B.capture
    assert L.render(RID, "ch01") == 0
    sua(p, lambda s: s["lines"].__setitem__(0, "Bản khác kể một chuyện khác hẳn về làng ven sông."))
    monkeypatch.setattr(B, "capture", lambda *a: (_ for _ in ()).throw(SystemExit("đứt")))
    assert L.render(RID, "ch01") == 1
    p.write_text(cu, encoding="utf-8")
    monkeypatch.setattr(B, "capture", that)
    may.clear()
    assert L.render(RID, "ch01") == 0 and set(chup(may)) == {"ch01"} and ("lời", f"{RID}_ch01") in may
    assert json.loads((P.JOBS / f"{RID}_ch01" / "timing.json").read_text(encoding="utf-8"))["lines"][0]["text"] == json.loads(cu)["lines"][0]


def test_dung_rieng_mot_chuong_khi_chuong_khac_chua_viet(box, may):
    shutil.rmtree(box / "ch03")
    assert L.render(RID, "ch01") == 0 and set(chup(may)) == {"ch01"} and E.state(RID)["state"] == "xong_chuong"
    assert L.render(RID) == 1 and "ch03" in E.state(RID)["reason"]


def test_co_short_cho_thi_nhuong_roi_moi_dung(box, may, monkeypatch):
    ready = P.QUEUED / "ready"
    ready.mkdir(parents=True)
    (ready / "su_a.json").write_text("{}")
    assert L.shorts_waiting()

    def ngu(s):
        may.append("chờ")
        assert E.state(RID)["state"] == "cho_khoa"
        with P.render_slot() as free:                        # Short lấy được khoá trong lúc Long nhường
            assert free
        (ready / "su_a.json").unlink()
    monkeypatch.setattr(L.time, "sleep", ngu)
    assert L.render(RID, "ch01") == 0 and may[0] == "chờ" and may.count("chờ") == 1


def test_hang_short_dai_mai_thi_long_van_tien(box, may, monkeypatch):
    ready = P.QUEUED / "ready"
    ready.mkdir(parents=True)
    (ready / "su_a.json").write_text("{}")
    gio = [0.0]
    monkeypatch.setattr(L.time, "monotonic", lambda: gio[0])
    monkeypatch.setattr(L.time, "sleep", lambda s: gio.__setitem__(0, gio[0] + s))
    with L.turn(RID, "thử"):
        assert L.YIELD <= gio[0] <= L.YIELD + 15 and E.state(RID)["state"] == "dang_render"


def test_bai_ex_dang_cho_khoa_cung_duoc_nhuong_con_bai_chet_thi_khong(box):
    E.put("ex_a", state="cho_khoa")
    with E.owning("ex_a"):
        assert L.shorts_waiting()
    assert not L.shorts_waiting() and E.state("ex_a")["state"] == "hong"


# ---------------- QA ----------------
def test_qa_canh_bao_la_chinh_chi_chan_khi_hong(monkeypatch):
    rng = np.random.default_rng(1)
    f = rng.integers(0, 255, (200, 108, 192)).astype("float32")      # 40 giây
    monkeypatch.setattr(E, "frames", lambda *a: f)
    assert L.part_qa(None, {}, 40) == ([], [])
    f[50:90] = f[50]                                                 # đứng yên 8 giây
    f[100:105] = 0                                                   # trống 1 giây
    f[10:60, 84:101] = 7                                             # phụ đề không tính
    warn, bad = L.part_qa(None, {"1.00": [["bé", 100, 100, 200, 120, 18, 1]]}, 40)
    assert bad == [] and any("đứng yên từ giây 10.0" in w for w in warn) and any("trống ở giây 20.0, dài 1.0" in w for w in warn) and any("“bé”" in w for w in warn)
    f[100:120] = 0
    assert "khung trống ở giây 20.0" in L.part_qa(None, {}, 40)[1][0]
    assert "hình dài 40.0 s, tiếng dài 60.0 s" in " ".join(L.part_qa(None, {}, 60)[1])


def test_qa_nhac_canh_chi_con_nen_co_van(monkeypatch):
    rng = np.random.default_rng(1)
    goc = 90 - np.abs(np.arange(192) - 96) * .4                       # nền sẫm dần ra hai bên, có vân
    f = goc + rng.normal(0, 6, (100, 108, 192)).astype("float32")     # 20 giây
    f[:, 88:96, 60:130] = 250                                         # phụ đề
    nen = f[50:60, 20:60, 40:90].copy()
    f[:, 20:60, 40:90] = 200                                          # hình
    monkeypatch.setattr(E, "frames", lambda *a: f)
    assert L.part_qa(None, {}, 20) == ([], [])
    f[50:60, 20:60, 40:90] = nen                                      # mất hình 2 giây
    assert (f[50:60].std(axis=(1, 2)) > 8).all()
    warn, bad = L.part_qa(None, {}, 20)
    assert bad == [] and warn == ["gần như chỉ còn nền từ giây 10.0, dài 2.0 s"]
    f[54] = 40                                                        # một khung phẳng 0,2 giây xen giữa không cắt đôi đoạn
    assert L.part_qa(None, {}, 20) == (["gần như chỉ còn nền từ giây 10.0, dài 2.0 s"], [])
    f[54:60] = 40                                                     # khung phẳng dài: chỉ phép khung trống báo
    assert L.part_qa(None, {}, 20) == (["khung trống ở giây 10.8, dài 1.2 s"], [])
    f[50:70] = 40
    assert L.part_qa(None, {}, 20) == ([], ["khung trống ở giây 10.0, dài 4.0 s"])
    f[50:70] = goc + rng.normal(0, 6, (20, 108, 192))                 # chỉ còn nền 4 giây: vẫn chỉ nhắc, không chặn
    f[50:70, 88:96, 60:130] = 250
    assert L.part_qa(None, {}, 20) == (["gần như chỉ còn nền từ giây 10.0, dài 4.0 s"], [])
    f[54:70, 20:60, 40:90] = 200                                      # còn 0,8 giây: bỏ qua
    assert L.part_qa(None, {}, 20) == ([], [])


@pytest.mark.parametrize("dur", [100, 240, 2100])
def test_nhac_chay_lien_du_dai_va_chong_mo(dur):
    lens = [236.0, 120.0]
    order, flt = L.bed_filter(lens, dur)
    assert sum(lens[k] for k in order) - L.FADE * (len(order) - 1) >= dur and flt.count("acrossfade") == len(order) - 1 and flt.endswith("[m0];")
    assert order == [i % 2 for i in range(len(order))]


def test_moc_chuong_cho_mo_ta(box):
    book, _, _ = L.load(RID)
    text = L.description(book, [(0, "Mở đầu"), (75.9, "Hai"), (3725, "Ba")])
    assert "0:00 Mở đầu\n1:15 Hai\n1:02:05 Ba" in text and "Kevin MacLeod" in text and "Nguồn: Đại Việt" in text


def wav(p, giay, bien, hz=24000):
    x = (np.sin(np.arange(int(giay * hz)) * .06) * bien * 32767).astype("<i2")
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(hz)
        w.writeframes(x.tobytes())


@can_ffmpeg
def test_ghep_that_tieng_khop_tung_khung(box, tmp_path, monkeypatch):
    import hf_music
    book, parts, errs = L.load(RID)
    assert not errs
    khung = []
    for p in parts:
        d = P.JOBS / p["cid"]
        B.JOBS = P.JOBS
        L.freeze(p["cid"], p["spec"], p["js"], d / "src")
        tm = B.estimate(p["cid"])
        khung.append(round(tm["duration"] * 30))
        wav(d / "vo.wav", tm["duration"] - 1, .3)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30", "-frames:v", str(khung[-1]), "-pix_fmt", "yuv420p", "-preset", "ultrafast", str(d / "silent.mp4")], check=True)
        out, _, n = L.voice_track(p)
        with wave.open(str(out)) as w:
            assert (w.getframerate(), w.getnframes()) == (48000, n * 1600)
    wav(tmp_path / "nhac.wav", 9, .2)
    monkeypatch.setattr(hf_music, "short_bed", lambda *a: tmp_path / "nhac.wav")
    raw = P.JOBS / RID / "moi.mp4"
    raw.parent.mkdir(parents=True)
    out = L.mix(book, parts, raw)
    assert [round(s * 30) for s, _ in out["moc"]] == [0, khung[0], khung[0] + khung[1]]
    num, warn, bad = L.film_qa(raw, out["giong"], out["dai"])
    assert bad == [] and abs(num["lufs"] + 16) < 1.2 and not any("lặng" in w for w in warn)
    assert "lệch độ dài" in " ".join(L.film_qa(raw, out["giong"], out["dai"] + 5)[2])


@can_ffmpeg
def test_giong_lang_lau_thi_nhac(tmp_path):
    x = np.concatenate([np.sin(np.arange(24000) * .06) * 9000, np.zeros(24000 * 6), np.sin(np.arange(24000) * .06) * 9000]).astype("<i2")
    with wave.open(str(tmp_path / "a.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(24000)
        w.writeframes(x.tobytes())
    [(a, n)] = L.silences(tmp_path / "a.wav")
    assert abs(a - 1) < .2 and abs(n - 6) < .2


def test_chup_thu_mot_chuong(box, monkeypatch, capsys):
    from PIL import Image
    goi = []

    def chup_anh(cid, *a):
        goi.append((cid, *a))
        d = B.JOBS / cid / "snap"
        d.mkdir(parents=True)
        for t in (0, 2.5):
            Image.new("RGB", (1920, 1080), "#a33").save(d / f"{t:06.2f}.jpg")
        (d / "texts.json").write_text(json.dumps({"0.00": [["tràn", 1700, 500, 1910, 560, 60, 1]]}), encoding="utf-8")
    monkeypatch.setattr(B, "capture", chup_anh)
    (box / "ch03" / "spec.json").unlink()                    # chương khác dở dang không cản chương đang chụp
    assert L.snap(RID, "ch01", "2.5,0") == 0
    out = json.loads(capsys.readouterr().out)
    assert goi[0][:4] == (f"{RID}_ch01", "snap", "--at", "0.0,2.5") and "ƯỚC LƯỢNG" in out["gio"] and out["con_phai_sua"] == []
    assert "tràn mép ngang" in out["chu_ngoai_vung"][0]
    assert Image.open(box / "ch01" / "snap" / "002.50.jpg").size == (1280, 720) and Image.open(out["to_ghep"]).size == (1280, 360)
    with pytest.raises(SystemExit, match="mốc giây từ 0"):
        L.snap(RID, "ch01", "999")
    with pytest.raises(SystemExit, match="không có ch09"):
        L.snap(RID, "ch09", "0")


@can_ffmpeg
def test_to_soat_ngang_nhan_dung_giay(tmp_path, monkeypatch):
    from PIL import Image
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=1920x1080:r=5:d=86", "-preset", "ultrafast", str(tmp_path / "v.mp4")], check=True)
    nhan, that, dst = [], E.sheet, tmp_path / "qa"
    dst.mkdir()
    (dst / "ch01_9.jpg").write_bytes(b"cu")
    monkeypatch.setattr(E, "sheet", lambda pics, *a, **k: nhan.append([x for x, _ in pics]) or that(pics, *a, **k))
    L.part_sheets(tmp_path / "v.mp4", dst, "ch01")
    assert [x for to in nhan for x in to] == [f"{i * 4}s" for i in range(22)] and [len(to) for to in nhan] == [20, 2]
    assert sorted(p.name for p in dst.iterdir()) == ["ch01_1.jpg", "ch01_2.jpg"]                 # tờ cũ đã dọn
    assert Image.open(dst / "ch01_1.jpg").size == (1920, 5 * 270) and Image.open(dst / "ch01_2.jpg").size == (1920, 270)


# canvas giả ghi lại mọi lệnh vẽ: đủ để biết hàm có chạy, có vẽ, và hai lần vẽ có y như nhau
NODE = """globalThis.location = { search: process.argv[2] };
globalThis.Path2D = class { constructor(d = "") { this.d = [String(d)]; } };
for (const k of ["moveTo", "lineTo", "closePath", "ellipse"]) Path2D.prototype[k] = function (...a) { this.d.push([k, ...a]); };
const log = [], ctx = c => new Proxy({ canvas: c, globalAlpha: 1, font: "10px x" }, {
  get: (o, k) => k in o ? o[k] : k === "measureText" ? s => ({ width: s.length * 40 }) : k === "getTransform" ? () => ({ a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 })
    : /Gradient$/.test(k) ? () => ({ addColorStop() {} }) : (...a) => { log.push([k, ...a.map(x => x instanceof Path2D ? x.d : typeof x === "object" && x && !Array.isArray(x) ? "vat" : x)]); },
  set: (o, k, v) => { o[k] = v; return true; } });
globalThis.document = { createElement: () => { const c = {}; let g; c.getContext = () => g ??= ctx(c); return c; }, body: { append() {} } };
const S = await import("./stage.mjs"), V = await import("./viet2d.mjs"), doi = (a, b, m) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${m}: ${JSON.stringify(a)} khác ${JSON.stringify(b)}`); };
const st = new S.Stage({ duration: 10, lines: [{ text: "", words: Array.from({ length: 12 }, (_, i) => ({ w: "tiếng", t: i, d: .5 })) }] }, []), g = st.g;
const rong = Number(process.argv[3]);
doi([S.W, S.H], rong === 1720 ? [1920, 1080] : [1080, 1920], "khổ");
st.type("x".repeat(100), S.W / 2, 500, { size: 60 }); doi(st.boxes.length, 1, "sổ chữ"); doi(Number((60 * rong / 4000).toFixed(1)), Number((st.boxes[0][5]).toFixed(1)), "co chữ theo khổ");
doi(st._caps()[0].c.length, rong === 1720 ? 9 : 6, "số tiếng một cụm phụ đề");
st.boxes = []; const anh = S.mk(10, 10).getContext("2d"); st.type("chữ", 0, 0, { g: anh }); const mat = V.matTien(st, "太平興寶"), to = V.tamChu(st, "VIỆT", { phu: "越" }); doi(st.boxes, [], "chữ trong ảnh vẽ sẵn không vào sổ");
const P = V.deu(V.cong([[0, 0], [200, 80], [420, 10], [700, 90]]), 60); doi([P.length, P[0], P[60]], [61, [0, 0], [700, 90]], "deu");
const ve = { rong: t => V.rong(g, P, 80, t), tien: t => V.tien(g, 300, 300, 90, t, mat), soi: () => V.soi(g, P, 14), thung: () => V.thung(g, P, 20), the: t => V.the(g, 0, 0, t),
  roiBong: t => V.roiBong(g, 0, 0, 1, { k: "vua", ao: 1, a: t, n: 3, tay: [[[50, -90], [90, -120]], [[-30, -60]]] }), vienSang: () => V.vienSang({ width: 9, height: 9 }),
  ngua: t => V.ngua(g, 0, 0, 1, t * 6, 1, t, { roi: 1 }), song: t => V.song(g, 0, 0, 1, t), tam: t => V.tam(g, to, 0, 0, 1, t) };
for (const [ten, f] of Object.entries(ve)) { const chay = t => { log.length = 0; f(t); return JSON.stringify(log); }, a = chay(1.3); if (a.length < 40 || /NaN|undefined/.test(a)) throw new Error(ten + " vẽ hỏng: " + a.slice(0, 200)); chay(7); doi(chay(1.3), a, ten + " tất định");
  if (log.filter(x => x[0] === "save").length !== log.filter(x => x[0] === "restore").length) throw new Error(ten + ": save/restore lệch"); }
console.log("ok", Object.keys(ve).length);
"""


@pytest.mark.skipif(not shutil.which("node"), reason="máy không có node")
@pytest.mark.parametrize("hoi, rong", [("", 940), ("?nhe=1", 940), ("?ngang=1", 1720), ("?nhe=1&ngang=1", 1720)])
def test_stage_hai_kho_va_ham_ve_moi_chay_that(tmp_path, hoi, rong):
    lib = E.EXPLAINER / "lib"
    shutil.copy(lib / "stage.js", tmp_path / "stage.mjs")
    (tmp_path / "viet2d.mjs").write_text((lib / "viet2d.js").read_text(encoding="utf-8").replace('"./stage.js"', '"./stage.mjs"'), encoding="utf-8")
    (tmp_path / "t.mjs").write_text(NODE, encoding="utf-8")
    r = subprocess.run(["node", str(tmp_path / "t.mjs"), hoi, str(rong)], capture_output=True, text=True, encoding="utf-8")
    assert r.stdout.strip() == "ok 10", r.stderr


NODE_BANDO = NODE.split("const S = await import")[0].replace("/Gradient$/.test(k) ? () => ({ addColorStop() {} })", "/Gradient$/.test(k) ? () => ({ addColorStop(x) { if (!(x >= 0 && x <= 1)) throw new Error(`mốc màu ${x}`); } })") + """
globalThis.Image = class { naturalWidth = 4000; naturalHeight = 600; async decode() {} };
const so = { nhom: { a: [108, 16], b: [112, 15] }, anh: { xa: { tep: "xa.jpg", nhom: "a", hop: [-200, -90, 200, 90], mem: 30 }, gan: { tep: "gan.jpg", nhom: "a", hop: [-10, -10, 10, 10] }, moi: { tep: "moi.jpg", nhom: "a", hop: [-50, -50, 50, 50], mem: 2 }, rong: { tep: "rong.jpg", nhom: "b", hop: [-3000, -2000, 3000, 2000], mem: 9 } },
  vien: { song: { kin: false, ds: [[[107.9, 15.9], [108, 16], [108.1, 16.05]]] }, ho: { kin: true, ds: [[[107.99, 15.99], [108.01, 15.99], [108, 16.01]]] } }, nhan: { pho: [108, 16], bien: [108.05, 16.02] },
  nuoc: { dat: [[[105, 10], [107, 16], [105, 22]]], dao: [{ ten: "Hoàng Sa", nhan: [112, 16.5], diem: [[112.3, 16.8]] }, { ten: "Trường Sa", nhan: [113.5, 10], diem: [[114, 10.2]] }] } };
globalThis.fetch = async () => ({ json: async () => so });
const S = await import("./stage.mjs"), { napBanDo } = await import("./bando.mjs");
const moi = async () => { const st = new S.Stage({ duration: 10, lines: [{ text: "", words: [{ w: "một", t: 0, d: .5 }] }] }, []); return [st, await napBanDo(st, ["xa", "gan", "moi", "rong"])]; };
const canh = bd => ({ phang: t => bd.nen(bd.may(t, [{ t: 0, tam: "pho", rong: 60 }, { t: 5, tam: "bien", rong: 8 }]), { anh: ["xa", "gan"] }),
  nghieng: t => bd.nen(bd.may(t, [{ t: 0, tam: "pho", rong: 60, nghieng: 5, huong: 80 }, { t: 5, tam: "bien", rong: 8, nghieng: 35 }]), { anh: ["xa", "gan"], toi: .2, xam: .3 }),
  keo: t => bd.nen({ tam: [108, 16], rong: 30, nghieng: 35, huong: 20 }, { anh: ["xa"], man: { anh: "moi", k: t / 5, huong: [0, 2] } }), doi: t => { bd.nen({ tam: [112, 15], rong: 1500, nghieng: 0, huong: 0 }, { anh: ["rong"], khung: [0, 0, 954, 1080] }); bd.thuocKm(1); },
  net: t => { bd.nen({ tam: [108, 16], rong: 30, nghieng: 0, huong: 0 }, { anh: ["xa"] }); bd.vien("song", t / 5, { dut: true, t }); bd.vien("ho", 1, { to: "#fff" }); bd.vong("pho", 2, 1); bd.dong("song", t - 3, 1); bd.chay("song", t / 5); bd.ghim("pho", 1, t - 3);
    bd.nhan("Phố", "pho", 1, { phu: "một dòng phụ dài hơn hẳn chữ chính ở trên" }); bd.thuoc("pho", "bien", 1); bd.nam("năm 1973", 1); bd.nuoc(1, t - 3, { o: "pho", chu: "Hội An" }); bd.vien(bd.noi("song", "song", .5), 1); } });
const log2 = (f, t) => { log.length = 0; f(t); for (const x of log) if (x[0] === "arc" && !(x[3] >= 0)) throw new Error("bán kính âm " + x); return JSON.stringify(log); };
for (const ten of Object.keys(canh({}))) { const [, a] = await moi(), [, b] = await moi(), x = canh(a), y = canh(b); y.nghieng(4.9); y.keo(2);                    // b đã vẽ khung khác trước đó, như một tiến trình chụp đoạn khác
  const m = log2(x[ten], 1.3); if (m.length < 40 || /NaN|undefined|null/.test(m)) throw new Error(ten + " vẽ hỏng: " + m.slice(0, 300)); if (log2(y[ten], 1.3) !== m) throw new Error(ten + ": khung phụ thuộc thứ tự vẽ");
  if (log.filter(q => q[0] === "save").length !== log.filter(q => q[0] === "restore").length) throw new Error(ten + ": save/restore lệch"); }
const [st, bd] = await moi(); let loi = ""; try { bd.nen({ tam: [108, 16], rong: 9 }, { anh: ["xa"], man: { anh: "khong", k: .5 } }); } catch (e) { loi = e.message; } if (!loi.includes('chưa nạp ảnh "khong"')) throw new Error("báo lỗi: " + loi);
const dem = c => { log.length = 0; bd.nen(c, { anh: ["xa", "gan"] }); return log.filter(x => x[0] === "drawImage").length; }; if (dem({ tam: [108, 16], rong: 15, huong: 0 }) !== 1 || dem({ tam: [108, 16], rong: 19, huong: 45 }) !== 2) throw new Error("bỏ lớp xa sai lúc");
bd.nen({ tam: "pho", rong: 30, nghieng: 35 }, { anh: ["xa"] }); for (const la of [15.7, 15.55, 15.5, 14, 10]) { const y = bd.px([108.02, la])[1]; if (!(y > S.H)) throw new Error("điểm sau máy bay bị lật lên khung: " + la + " " + y); }
for (const m of [99.99999999999999, 999.9999999999999, 10, 7]) { st.boxes = []; bd.v.s = 250 / m; bd.thuocKm(1); if (/NaN/.test(JSON.stringify(st.boxes)) || !st.boxes.length) throw new Error("thước km hỏng ở " + m); }
st.boxes = []; bd.nen({ tam: [112, 13], rong: 1500 }, { anh: ["rong"] }); if (!["Hoàng Sa", "Trường Sa"].every(x => JSON.stringify(st.boxes).includes(x))) throw new Error("khung rộng thiếu quần đảo");
console.log("ok");
"""


@pytest.mark.skipif(not shutil.which("node"), reason="máy không có node")
def test_ban_do_ve_tat_dinh_va_khong_loi_o_ria(tmp_path):
    lib = E.EXPLAINER / "lib"
    shutil.copy(lib / "stage.js", tmp_path / "stage.mjs")
    (tmp_path / "bando.mjs").write_text((lib / "bando.js").read_text(encoding="utf-8").replace('"./stage.js"', '"./stage.mjs"'), encoding="utf-8")
    (tmp_path / "t.mjs").write_text(NODE_BANDO, encoding="utf-8")
    r = subprocess.run(["node", str(tmp_path / "t.mjs"), "?ngang=1"], capture_output=True, text=True, encoding="utf-8")
    assert r.stdout.strip() == "ok", r.stderr[-1500:]


# ---------------- nộp ----------------
def test_nop_chi_lam_phieu_rieng_tu_khong_gio_hen(box, may):
    with pytest.raises(SystemExit, match="chưa nộp được"):
        L.submit(RID)
    assert L.render(RID) == 0
    with pytest.raises(SystemExit, match="soat.md"):
        L.submit(RID)
    (box / "soat.md").write_text("## ch01 tốt\n## ch02 tốt\n", encoding="utf-8")
    assert L.submit(RID) == 0
    [j] = json.loads((P.BASE / "long_cho" / f"{RID}.json").read_text(encoding="utf-8"))
    assert j["privacy_status"] == "private" and "publish_at" not in j and not Path(j["video_path"]).is_absolute()
    assert "soat.md chưa soát ['ch03']" in j["canh_bao"] and "ch01: nhắc" in j["canh_bao"]
    assert E.state(RID)["state"] == "cho_lead" and not list(P.QUEUED.glob("rendered/*.json"))   # n8n không thấy để tự hẹn
    sua(box / "long.json", lambda b: b.update(tieu_de="Tên khác"))
    with pytest.raises(SystemExit, match="đã sửa sau khi dựng"):
        L.submit(RID)


def test_phieu_dung_dang_youtube_upload(box, may, monkeypatch):
    """Đọc phiếu bằng chính youtube_upload.main: riêng tư, không hẹn giờ."""
    import youtube_upload as Y
    assert L.render(RID) == 0
    (box / "soat.md").write_text("ch01 ch02 ch03", encoding="utf-8")
    L.submit(RID)
    got = []
    monkeypatch.setattr(Y, "bulk_upload", lambda jobs, cred: got.extend(jobs) or [{"ok": True}])
    monkeypatch.setattr("sys.argv", ["x", "--credentials", "k", "--jobs-json", str(P.BASE / "long_cho" / f"{RID}.json")])
    assert Y.main() == 0
    st = got[0].metadata.to_api_body()["status"]
    assert st["privacyStatus"] == "private" and "publishAt" not in st


def test_lenh_sai_cu_phap(capsys):
    for bad in ([], ["render"], ["render", "../x"], ["render", RID, "ch1"], ["snap", RID, "ch01", "0;ls"], ["upload", RID], ["submit", RID, "2027-01-01"]):
        assert L.main(bad) == 2


def test_file_khong_co_duong_dan_may():
    for f in ("pipelines/vsd/long_ex.py", "tests/test_vsd_long.py"):
        assert not re.search("/" + "Users/|/" + "home/", (ROOT / f).read_text(encoding="utf-8"))


def test_im_toi_het_la_vo_cuc_va_khong_co_khoang_im_thi_khong_them_filter():
    import studio as ST
    aud = ST.audio_opts({"channel": "vsd", "audio": {"hush": [[[0, 0.0], "het"]]}}, [{"start": 2.0, "end": 3.0, "words": []}])
    assert aud["hush"] == [(2.0, float("inf"))] and L.hush_filter([]) == ""


@can_ffmpeg
def test_im_nhac_lui_em_va_tro_lai_em(tmp_path):
    """Nhạc giả là sóng đều: đo độ to trước, trong và quanh khoảng im."""
    import soundfile as sf
    sf.write(tmp_path / "n.wav", np.sin(np.arange(48000 * 8) * .05).astype("float32") * .5, 48000)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_path / "n.wav"), "-af", "anull" + L.hush_filter([(2.0, 3.0), (5.0, 6.0)]), "-c:a", "pcm_f32le",
                    str(tmp_path / "r.wav")], check=True)
    y, sr = sf.read(tmp_path / "r.wav")
    to = lambda a, b: float(np.sqrt((y[int(a * sr):int(b * sr)] ** 2).mean()))  # noqa: E731
    assert to(0, 1.4) > .34 and to(2.02, 2.98) < 1e-3 and to(5.02, 5.98) < 1e-3 and to(3.6, 4.4) > .34 and to(6.6, 8) > .34
    assert .1 < to(1.7, 1.8) < .25 and .1 < to(3.2, 3.3) < .25                # nhạc lui và trở lại dần



@pytest.mark.parametrize("lang", [[3], [[0]], [["a", "x"]], 5, [[0, 99]]])
def test_lang_sai_thi_check_bao_ro_khong_vang(box, capsys, lang):
    p = box / "ch01" / "spec.json"
    s = json.loads(p.read_text(encoding="utf-8"))
    p.write_text(json.dumps({**s, "lang": lang}, ensure_ascii=False), encoding="utf-8")
    assert L.main(["check", RID]) == 1 and "ch01: lang" in capsys.readouterr().out
    khoa = [x["khoa"] for x in (p.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8"), L.load(RID))[1][1]]
    p.write_text(json.dumps({**s, "lang": [[0, 2]]}, ensure_ascii=False), encoding="utf-8")
    moi = [x["khoa"] for x in L.load(RID)[1]]
    assert moi[0] != khoa[0] and moi[1:] == khoa[1:]


def test_lenh_status_gon(box, may, capsys):
    assert L.render(RID) == 0
    capsys.readouterr()
    assert L.main(["status"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["chuong_xong"] == "3/3" and "chuong" not in d and "chua_dung" not in d
    assert L.main(["status", RID]) == 0 and set(json.loads(capsys.readouterr().out)[0]["chuong"]) == {"ch01", "ch02", "ch03"}
    assert L.main(["status", RID, "thua"]) == 2
