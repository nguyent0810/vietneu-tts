"""Làn explainer (hyperframes_short/explainer): soát spec, cảnh, mốc giây, cách ly mạng, dọn tiến trình. Không cần trình duyệt, TTS hay GPU."""
import copy
import importlib.util
import http.client
import http.server
import functools
import json
import os
import queue
import re
import sys
import time
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "hyperframes_short" / "explainer"


def _load(name):
    if f"explainer_{name}" in sys.modules:                  # test_vsd_ex.py có thể đã nạp: dùng chung một bản
        return sys.modules[f"explainer_{name}"]
    spec = importlib.util.spec_from_file_location(f"explainer_{name}", EX / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


B, CDP = _load("build"), _load("cdp")
CAP = _load("capture")
SPECS = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((EX / "specs").glob("*.json"))}
VSD = {k: s for k, s in SPECS.items() if s["channel"] == "vsd"}      # ba bài mẫu gốc: luật và số liệu của chúng không được đổi
SPEC = next(iter(VSD.values()))


def _timing(spec, dur=36.0):
    """Giờ giả: chia đều các từ, chừa đuôi 1,5 s."""
    lines = [x.split() for x in spec["lines"]]
    step, k, out = (dur - 1.5) / sum(map(len, lines)), 0, []
    for text, ws in zip(spec["lines"], lines):
        out.append({"text": text, "start": k * step, "end": (k + len(ws)) * step, "words": [{"w": w, "t": (k + i) * step, "d": step} for i, w in enumerate(ws)]})
        k += len(ws)
    return {"duration": dur, "lines": out}


@pytest.mark.parametrize("rid", SPECS)
def test_spec_hop_le(rid):
    assert SPECS[rid]["id"] == rid
    assert B.spec_errors(SPECS[rid]) == []


def test_moi_canh_deu_co_spec():
    assert {p.stem for p in (EX / "scenes").glob("*.js")} == {s["scene"] for s in SPECS.values()}


@pytest.mark.parametrize("rid", SPECS)
def test_font_canh_dung_co_trong_repo(rid):
    js = B.scene_file(SPECS[rid]).read_text(encoding="utf-8")
    want = re.findall(r'"([^"]+)"', re.search(r"export const fonts = \[(.*?)\]", js)[1]) + ["Be Vietnam Pro"]
    faces = json.loads((EX.parent / "studio" / "fonts" / "faces.json").read_text(encoding="utf-8"))
    for fam in want:
        mine = [f for f in faces if f["family"] == fam]
        assert any(f["subset"] == "vietnamese" for f in mine), fam
        assert all((EX.parent / "studio" / f["file"]).is_file() for f in mine), fam


@pytest.mark.parametrize("sua, loi", [
    (lambda s: s["audio"]["cues"].append({"at": [0, "khôngcótừnày"], "sfx": "bell"}), "mốc tiếng động"),
    (lambda s: s["audio"]["cues"].append({"at": [99, 0.0], "sfx": "bell"}), "mốc tiếng động"),
    (lambda s: s["audio"]["cues"].append({"at": [0, 0.0], "sfx": "kèn"}), "sfx lạ"),
    (lambda s: s.update(scene="chua_co"), "chưa có cảnh"),
    (lambda s: s.update(webgl=not s["webgl"]), "webgl"),
    (lambda s: s["audio"]["cues"].append({"at": [0], "sfx": "bell"}), "mốc tiếng động"),
    (lambda s: s.update(chu_hien={"Ca-tê.": "Katê"}), "chu_hien có dạng"),
    (lambda s: s.update(chu_hien=["x"]), "chu_hien có dạng"),
    (lambda s: s.update(lines=[]), "lines rỗng"),
    (lambda s: s["lines"].__setitem__(-1, "Hết chuyện."), "câu hỏi"),
    (lambda s: s["lines"].__setitem__(1, "Ngắn."), "cảnh gắn vào từ"),
])
def test_bat_spec_sai(sua, loi):
    s = copy.deepcopy(SPEC)
    sua(s)
    assert any(loi in e for e in B.spec_errors(s)), B.spec_errors(s)


def test_chu_hien_dung_dang_thi_vao_timing():
    s = {**copy.deepcopy(SPEC), "chu_hien": {"Ca-tê": "Katê"}}
    assert B.spec_errors(s) == B.spec_errors(SPEC) and B.marks(s)["chu_hien"] == {"Ca-tê": "Katê"} and "chu_hien" not in B.marks(SPEC)


def test_chu_tren_hinh_co_tran(tmp_path, monkeypatch):
    # bộ dò phải thật sự thấy chữ trong cảnh, không phải đạt vì rỗng
    for s in VSD.values():
        assert len(B.screen_texts(B.scene_file(s).read_text(encoding="utf-8"))) >= 12
    src = B.scene_file(SPEC).read_text(encoding="utf-8")
    p = tmp_path / "x.js"
    p.write_text(src + '\n st.type("Một dòng chữ lớn dài quá mức cho phép trên hình", 540, 300, { size: 100 });\n', encoding="utf-8")
    monkeypatch.setattr(B, "scene_file", lambda spec: p)
    assert any("quá 24 ký tự" in e for e in B.spec_errors(SPEC))


@pytest.mark.parametrize("rid", VSD)
def test_moc_giay_nam_trong_do_dai(rid):
    s = SPECS[rid]
    assert B.timing_errors(_timing(s), s) == []
    t = _timing(s)
    t["lines"][-1]["words"][-1]["t"] = 99
    assert any("ngoài thứ tự" in e for e in B.timing_errors(t, s))
    assert any("dài 60" in e for e in B.timing_errors(_timing(s, 60.0), s))


L2 = ["Vì sao kinh thành này lại cuộn tròn?", "Đây là thành, là kinh đô."]


@pytest.mark.parametrize("at", [[0, "sao"], [1, "là", 2], [0, 0], [0, 1], [1, .5], [0, 0.0]])
def test_moc_dung(at):
    assert B.valid_at(at, L2)


@pytest.mark.parametrize("at", [None, 3, "0", [], [0], [0, None], [0, {}], [0, []], [0, "là"], [0, "sao", 0], [0, "sao", -1], [0, "sao", "2"], [0, "sao", 1.0],
                                [0, "sao", True], [1, "là", 3], [0, .5, 2], [0, True], [True, "sao"], [0.0, "sao"], [2, "sao"], [-1, "là"], [0, 1.01], [0, -.1], [0, ""], [0, "?"],
                                [0, "sao", 1, 1]])
def test_moc_sai_khong_lot_khong_crash(at):
    assert not B.valid_at(at, L2)
    s = copy.deepcopy(SPEC)
    s["audio"]["cues"] = [{"at": at, "sfx": "bell"}]
    s["audio"]["hush"] = [[at, [0, 1]]]
    assert sum("mốc tiếng động" in e for e in B.spec_errors(s)) >= 1


def test_im_toi_het_chi_o_ve_cuoi_va_chi_cho_chuong_long():
    loi = lambda hush, **k: [e for e in B.spec_errors({**copy.deepcopy(SPEC), "audio": {"hush": hush}, **k}) if "khoảng lặng" in e]  # noqa: E731
    assert not loi([[[0, 0], "het"]], loai="chuong")
    assert loi([[[0, 0], "het"]]) and loi([["het", [0, 1]]], loai="chuong") and loi([[[0, 0], "hết"]], loai="chuong")


def test_lang_giua_chuong(tmp_path, monkeypatch):
    """Khoảng lặng chèn vào chỗ nghỉ sẵn có: lời giữ nguyên từng mẫu, các câu sau lùi đúng số giây; đổi số giây không gọi lại máy đọc."""
    import types
    import numpy as np
    import soundfile as sf
    sr, doc = 8000, []
    ls = ["Một câu.", "Hai câu.", "Ba câu."]
    spec = {**copy.deepcopy(SPEC), "id": "t", "lines": ls, "loai": "chuong", "tail": 1.0, "audio": {}}
    monkeypatch.setattr(B, "JOBS", tmp_path)
    monkeypatch.setattr(B, "load", lambda rid: (spec, tmp_path))
    monkeypatch.setattr(B, "timing_errors", lambda *a: [])
    monkeypatch.setitem(sys.modules, "studio", types.SimpleNamespace(
        short_tts_config=lambda s: {"mode": "a", "voice": "b"}, audio_opts=lambda *a: {}, line_words=lambda wav, segs, lines: [{"text": x, "start": g["start"], "end": g["end"], "words": []} for x, g in zip(lines, segs)]))

    def doc_that(txt, wav, lines, **k):
        doc.append(wav.name)
        a = np.concatenate([np.r_[np.full(sr, .1 * (i + 1)), np.zeros(sr // 5)] for i in range(3)]).astype("float32")
        sf.write(wav, a, sr, subtype="FLOAT")
        wav.with_suffix(".json").write_text(json.dumps({"segments": [{"start": 1.2 * i, "end": 1.2 * i + 1} for i in range(3)]}))
        return True
    monkeypatch.setitem(sys.modules, "hf_batch_render", types.SimpleNamespace(render_tts=doc_that))
    moc = lambda tm: [(x["start"], x["end"]) for x in tm["lines"]]  # noqa: E731
    goc = moc(B.tts("t"))
    assert goc == [(0, 1), (1.2, 2.2), (2.4, 3.4)] and doc == ["vo.wav"]
    spec["lang"] = [[0, 2], [1, .5]]
    assert not B.voiced("t") and moc(B.tts("t")) == [(0, 1), (3.2, 4.2), (4.9, 5.9)] and doc == ["vo.wav", "vo_doc.wav"] and B.voiced("t")
    y, _ = sf.read(tmp_path / "vo.wav")
    assert len(y) == int(6.1 * sr) and not y[int(1.02 * sr):int(3.18 * sr)].any()
    assert np.allclose(y[int(3.2 * sr):int(4.2 * sr)], .2, atol=1e-3) and np.allclose(y[int(4.9 * sr):int(5.9 * sr)], .3, atol=1e-3)
    (tmp_path / "vo_doc.wav").unlink()
    assert moc(B.tts("t"))[1] == (3.2, 4.2) and len(doc) == 2                               # chụp thử: chỉ có vo.wav, vo.json
    (tmp_path / "vo.json").unlink()
    B.tts("t")
    spec["lang"] = [[0, 1]]
    n = len(doc)
    assert moc(B.tts("t"))[1] == (2.2, 3.2) and len(doc) == n                               # đổi số giây: dùng lại bản đọc
    goc_replace, B_os = B.os.replace, B.os                                                   # ngắt ngay sau khi thay vo.wav, chưa kịp ghi sổ
    monkeypatch.setattr(B_os, "replace", lambda x, y: (goc_replace(x, y), (_ for _ in ()).throw(KeyboardInterrupt()))[0] if str(y).endswith("vo.wav") else goc_replace(x, y))
    spec["lang"] = [[0, 3]]
    with pytest.raises(KeyboardInterrupt):
        B.tts("t")
    monkeypatch.setattr(B_os, "replace", goc_replace)
    spec["lang"] = [[0, 1]]
    assert not B.voiced("t") and moc(B.tts("t"))[1] == (2.2, 3.2) and len(sf.read(tmp_path / "vo.wav")[0]) == int(4.6 * sr)
    assert B.estimate("t")["lines"][1]["start"] - B.estimate("t")["lines"][0]["end"] > 1


@pytest.mark.parametrize("lang", [[[0, 9]], [[99, 1]], [["0", 1]], [[0, 1], [0, 2]], [[0]], [[True, 1]], [3]])
def test_lang_sai_thi_bao(lang):
    loi = lambda **k: [e for e in B.spec_errors({**copy.deepcopy(SPEC), "loai": "chuong", **k}) if e.startswith("lang")]  # noqa: E731
    assert loi(lang=lang) and not loi(lang=[[0, 2]]) and not loi()
    assert loi(lang=[[0, 2]], loai="explainer")                                             # Short không có chỗ lặng dài


def test_giong_khac_cau_hinh_thi_chua_tinh_la_da_doc(tmp_path, monkeypatch):
    import types
    monkeypatch.setattr(B, "JOBS", tmp_path)
    monkeypatch.setitem(sys.modules, "studio", types.SimpleNamespace(short_tts_config=lambda s: {"mode": "a", "voice": "Đoan", "device": "cpu"}))
    rid = SPEC["id"]
    (tmp_path / rid).mkdir()
    (tmp_path / rid / "vo.wav").write_bytes(b"x")
    for v, ok in (("Đoan", True), ("Binh", False)):
        (tmp_path / rid / "vo.json").write_text(json.dumps({"_text": SPEC["lines"], "_tts": {"mode": "a", "voice": v}}))
        assert B.voiced(rid) is ok


def test_sfx_khop_studio():
    m = re.search(r"^SFX_NAMES = \((.*?)\)", (ROOT / "studio.py").read_text(encoding="utf-8"), re.M)
    assert tuple(re.findall(r'"(\w+)"', m[1])) == B.SFX


# ---------------- cách ly mạng ----------------
def test_chan_mang_ngoai():
    base = "http://127.0.0.1:5000/"
    assert all(CDP.allowed(u, base) for u in (base + "index.html", "data:text/html,x", "blob:http://127.0.0.1/1", "about:blank"))
    assert not any(CDP.allowed(u, base) for u in ("https://fonts.googleapis.com/x", "http://127.0.0.1:50001/", "http://127.0.0.1.evil.com/", "file:///etc/passwd", "ws://x/"))
    assert "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1" in CDP.BASE_ARGS


def test_yeu_cau_la_bi_tu_choi():
    pg, sent = object.__new__(CDP.Page), []
    pg.base, pg.errs, pg._send = "http://127.0.0.1:5000/", [], lambda m, p=None: sent.append(m)
    for u in ("http://127.0.0.1:5000/lib/stage.js", "https://example.com/a.js"):
        pg._event({"method": "Fetch.requestPaused", "params": {"requestId": "1", "request": {"url": u}}})
    assert sent == ["Fetch.continueRequest", "Fetch.failRequest"]
    assert pg.errs == ["chặn: https://example.com/a.js"]


def _ours():
    return [p for p in EX.rglob("*") if p.suffix in (".js", ".py", ".html", ".json") and "vendor" not in p.parts and "__pycache__" not in p.parts]


def test_ma_khong_goi_ra_ngoai():
    for p in _ours():
        urls = re.findall(r"(?:https?|wss?)://[^\s\"'`)]+", p.read_text(encoding="utf-8"))
        assert all(u.startswith("http://127.0.0.1") for u in urls), (p.name, urls)


def test_khong_duong_dan_may():
    assert _ours()
    for p in _ours():
        assert not re.search(r"/Users/|/home/|/private/|/var/folders|C:\\", p.read_text(encoding="utf-8")), p.name


def test_canh_tat_dinh():
    for p in (*(EX / "scenes").glob("*.js"), *(EX / "lib").glob("*.js")):
        assert not re.search(r"Math\.random|Date\.now|new Date|performance\.now|requestAnimationFrame", p.read_text(encoding="utf-8")), p.name


# ---------------- chọn trình duyệt, số tiến trình ----------------
def test_bien_moi_truong_thang_chrome_mac():
    assert CDP.browser_path({"HYPERFRAMES_BROWSER_PATH": "/opt/chromium"}, "darwin") == "/opt/chromium"
    assert CDP.browser_path({"HYPERFRAMES_BROWSER_PATH": "/opt/chromium"}, "linux") == "/opt/chromium"


def test_khong_gpu():
    assert not CDP.no_gpu("darwin", {})
    assert CDP.no_gpu("linux", {})
    assert not CDP.no_gpu("linux", {"VSX_GPU": "1"})


@pytest.mark.parametrize("cpu, webgl, n, want", [(True, True, 2, 1), (True, False, 2, 2), (True, True, 8, 2), (False, True, 8, 4), (False, False, 1, 1), (True, False, 16, 4)])
def test_so_tien_trinh_theo_cpu(cpu, webgl, n, want):
    assert CDP.pick_workers(cpu, webgl, n) == want


# ---------------- capture.py: máy chủ cục bộ ----------------
@pytest.fixture
def job(tmp_path):
    j = tmp_path / "job"
    (j / "snap").mkdir(parents=True)
    (j / "timing.json").write_text("{}")
    (tmp_path / "mat.txt").write_text("ngoài gốc")
    (j / "lien_ket").symlink_to(tmp_path / "mat.txt")
    return j


BAD = ["/job/../mat.txt", "/job/%2e%2e/mat.txt", "/job//etc/passwd", "/job/../../../../etc/passwd", "/../../../etc/passwd", "/etc/passwd",
       "/fonts/../../../studio.py", "/../../studio.py", "/job/lien_ket", "/lib/../build.py", "/lib/../specs/vsd_ex_coloa.json", "/lib/%2e%2e/ngoai.py", "/scenes/../../../studio.py", "/index.html/..", "/", "/job/", "/job", "/job/snap", "/scenes", "/lib/", "/khong_co.js", "/job/\0"]


def test_may_chu_chi_doc_file_trong_ba_goc(job):
    assert CAP.local_file("/job/timing.json?x=1", job) == (job / "timing.json").resolve()
    assert CAP.local_file("/index.html", job) == EX / "index.html"
    (job / "bando").mkdir()
    for f in ("cua.jpg", "bando.json", "khac.html"):
        (job / "bando" / f).write_text("x")
    assert CAP.local_file("/job/bando/cua.jpg", job) and CAP.local_file("/job/bando/bando.json", job)
    assert not any(CAP.local_file(f"/job/bando/{f}", job) for f in ("khac.html", "x/cua.jpg", "%2e%2e/scene.js", ""))
    assert CAP.local_file("/fonts/faces.json", job) == EX.parent / "studio" / "fonts" / "faces.json"
    for p in BAD:
        assert CAP.local_file(p, job) is None, p


def test_may_chu_tra_404_va_khong_liet_ke(job):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(CAP.Handler, job=job))
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def get(path):
        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
        c.putrequest("GET", path, skip_host=False)          # gửi nguyên đường dẫn, không chuẩn hoá ../
        c.endheaders()
        r = c.getresponse()
        return r.status, r.getheader("Content-Type"), r.read()
    try:
        assert get("/job/timing.json")[::2] == (200, b"{}")
        assert get("/lib/stage.js")[1] == "text/javascript"
        for p in BAD[:-1]:
            assert get(p)[0] == 404, p
    finally:
        srv.shutdown()
        srv.server_close()


# ---------------- capture.py: chia khung, thu kết quả ----------------
@pytest.mark.parametrize("a, z, n", [(0, 10, 3), (5, 9, 6), (0, 1, 4), (0, 1090, 4), (7, 20, 0)])
def test_chia_khung_du_va_khong_rong(a, z, n):
    parts = CAP.split(a, z, n)
    assert [i for x, y in parts for i in range(x, y)] == list(range(a, z))
    assert all(y > x for x, y in parts) and len(parts) == max(1, min(n, z - a))


def test_chia_khung_rong_thi_bao():
    with pytest.raises(SystemExit, match="không có khung"):
        CAP.split(4, 4, 2)


class _P:
    def __init__(self, alive):
        self.alive = alive

    def is_alive(self):
        return self.alive


OK = {"frames": 1, "wall": 1, "cpu": 1, "errs": [], "rc": 0}


def test_thu_ket_qua():
    q = queue.Queue()
    q.put(OK), q.put(OK)
    assert CAP.collect([_P(False), _P(False)], q, .01) == [OK, OK]


def test_worker_chet_im_lang_thi_dung():
    q = queue.Queue()
    q.put(OK)
    with pytest.raises(SystemExit, match="chết giữa chừng"):
        CAP.collect([_P(False), _P(False), _P(True)], q, .01)


def test_worker_bao_loi_thi_dung_ngay_khong_cho_ban_con_lai():
    q = queue.Queue()
    q.put({**OK, "rc": 1, "errs": ["trình duyệt đã tắt"]})
    with pytest.raises(SystemExit, match="trình duyệt đã tắt"):
        CAP.collect([_P(True), _P(True)], q, .01)


def test_chup_hong_thi_bao_ro_loi_cua_canh(tmp_path, monkeypatch, capfd):
    """ex_quydien_1080: sổ chỉ ghi "chụp khung hỏng (mã 1)"; lỗi JS thật chỉ có trong journal nên agent không sửa được cảnh."""
    (tmp_path / "capture.py").write_text("import sys\nprint('khung 450/569')\nsys.exit('lỗi khi chụp: giây 31.20: IndexSizeError: ellipse')")
    monkeypatch.setattr(B, "HERE", tmp_path)
    monkeypatch.setattr(B, "load", lambda rid: ({"webgl": False}, tmp_path))
    with pytest.raises(SystemExit, match="mã 1.*giây 31.20: IndexSizeError"):
        B.capture("ex_x", "render")
    assert "IndexSizeError" in capfd.readouterr().err                    # journal vẫn có đủ


def test_chup_bi_ngat_van_day_loi_ra_va_dong_file_tam(tmp_path, monkeypatch, capfd):
    """Quá RENDER_MAX (SIGALRM) hay SIGTERM: thứ capture.py đã kêu trước lúc treo không được mất."""
    (tmp_path / "capture.py").write_text("import sys, time\nprint('ffmpeg: hết chỗ', file=sys.stderr, flush=True)\nopen('san', 'w').close()\ntime.sleep(60)")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(B, "HERE", tmp_path)
    monkeypatch.setattr(B, "load", lambda rid: ({"webgl": False}, tmp_path))
    logs, that, wait = [], B.tempfile.TemporaryFile, B.subprocess.Popen.wait
    monkeypatch.setattr(B.tempfile, "TemporaryFile", lambda *a, **k: logs.append(that(*a, **k)) or logs[-1])

    def ngat(self, timeout=None):
        if timeout is not None:
            return wait(self, timeout)
        while not (tmp_path / "san").exists():
            time.sleep(.02)
        raise TimeoutError("render quá lâu")
    monkeypatch.setattr(B.subprocess.Popen, "wait", ngat)
    with pytest.raises(TimeoutError):
        B.capture("ex_x", "render")
    assert "ffmpeg: hết chỗ" in capfd.readouterr().err and logs[0].closed


def test_worker_loi_thi_ghi_giay_cua_khung(monkeypatch):
    class Pg:
        errs = []
        close = staticmethod(lambda: None)

    class Ff:
        stdin = type("I", (), {"write": staticmethod(lambda b: None)})
        poll = staticmethod(lambda: 0)

    def grab(pg, t):
        if t > 10.4:
            raise RuntimeError("bán kính âm")
        return b""
    for k, v in {"open_page": lambda *a: Pg, "grab": grab, "cpu_used": lambda: 0, "quiet": lambda *a: None}.items():
        monkeypatch.setattr(CAP, k, v)
    monkeypatch.setattr(CAP.subprocess, "Popen", lambda *a, **k: Ff)
    monkeypatch.setattr(CAP.signal, "signal", lambda *a: None)
    Pg.eval = staticmethod(lambda x: [])
    q = queue.Queue()
    CAP.work("j", 300, 330, 30, "s.mp4", True, False, q)
    assert q.get_nowait()["errs"] == ["RuntimeError: giây 10.43: RuntimeError: bán kính âm"]
    monkeypatch.setattr(CAP, "open_page", lambda *a: (_ for _ in ()).throw(RuntimeError("cảnh không khởi động")))
    CAP.work("j", 300, 330, 30, "s.mp4", True, False, q)
    assert q.get_nowait()["errs"] == ["RuntimeError: cảnh không khởi động"]      # chưa chụp khung nào: không gán giây


def test_gio_cpu_cua_ps():
    assert CAP.ps_seconds("01:02.50") == 62.5
    assert CAP.ps_seconds("1-02:03:04") == 86400 + 2 * 3600 + 3 * 60 + 4


# ---------------- cdp.py: vòng đời trình duyệt (dùng trình duyệt giả) ----------------
def _fds():
    return len(os.listdir("/dev/fd"))


def _exe(tmp_path, body):
    p = tmp_path / "chrome_gia"
    p.write_text("#!/bin/sh\n" + body)
    p.chmod(0o755)
    return str(p)


@pytest.mark.parametrize("body", ["exit 3\n", None])
def test_trinh_duyet_chet_som_bao_ngay_va_khong_ro(tmp_path, monkeypatch, body):
    monkeypatch.setenv("VSX_NO_SANDBOX", "1")               # Linux: khỏi thử sandbox bằng trình duyệt giả, và tự dọn sau test
    monkeypatch.setattr(CDP.tempfile, "tempdir", str(tmp_path))
    exe, before, t0 = _exe(tmp_path, body) if body else str(tmp_path / "khong_co"), _fds(), CDP.time.monotonic()
    with pytest.raises(RuntimeError, match="không mở được trình duyệt"):
        CDP.Page(exe, "http://127.0.0.1:1/", True)
    assert CDP.time.monotonic() - t0 < 10                   # thấy hết ống ngay, không chờ hạn 120 giây
    assert _fds() == before
    assert not list(tmp_path.glob("vsx-*"))


def _page(replies):
    """Page không có trình duyệt: eval trả lần lượt từng phần tử, ngoại lệ thì ném."""
    pg, it = object.__new__(CDP.Page), iter(replies)
    pg.errs, pg.call = [], lambda *a, **k: {}

    def ev(js, timeout=0):
        pg.timeouts = [*getattr(pg, "timeouts", []), timeout]
        r = next(it)
        if isinstance(r, Exception):
            raise r
        return r
    pg.eval = ev
    return pg


def test_doi_trang_thi_hoi_lai():
    pg = _page([RuntimeError("Runtime.evaluate: Execution context was destroyed."), RuntimeError("Cannot find context with specified id"), False, True])
    pg.open("http://127.0.0.1:1/", "x", timeout=30)
    assert len(pg.timeouts) == 4 and pg.timeouts[-1] < 30


def test_trinh_duyet_tat_khi_mo_trang_thi_khong_hoi_lai():
    with pytest.raises(RuntimeError, match="đã tắt"):
        _page([RuntimeError("trình duyệt đã tắt"), True]).open("http://127.0.0.1:1/", "x")


# ---------------- mã cảnh không tin cậy: các lớp chắn ----------------
def test_csp_va_bang_ma_bam_cua_trang():
    import base64
    import hashlib
    c = CAP.csp()
    src = re.search(r"script-src ([^;]+)", c)[1].split()
    assert "'unsafe-inline'" not in src and "'unsafe-eval'" not in c and "wasm" not in c
    assert "default-src 'none'" in c and "worker-src 'none'" in c and "connect-src 'self'" in c
    for s in re.findall(r"<script[^>]*>(.*?)</script>", (EX / "index.html").read_text(encoding="utf-8"), re.S):
        assert "'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'" in src


def test_job_chi_dua_ra_hai_file(job):
    (job / "scene.js").write_text("x")
    for f in ("vo.wav", "ex_state.json", "spec.json"):
        (job / f).write_text("x")
        assert CAP.local_file(f"/job/{f}", job) is None
    assert CAP.local_file("/job/scene.js", job) and CAP.local_file("/build.py", job) is None and CAP.local_file("/specs/vsd_ex_coloa.json", job) is None


def test_moi_truong_trinh_duyet_khong_co_token():
    env = {"PATH": "/bin", "HOME": "/h", "CLAUDE_CODE_OAUTH_TOKEN": "x", "VSD_CREDS": "y", "GEMINI_API_KEY": "z"}
    assert CDP.clean_env(env) == {"PATH": "/bin", "HOME": "/h"}


def test_sandbox_bat_khi_may_cho(monkeypatch):
    R = lambda rc, out: lambda *a, **k: type("R", (), {"returncode": rc, "stdout": out})()  # noqa: E731
    for run, off in ((R(0, "<p>vsx-ok</p>"), False), (R(-6, ""), True)):
        monkeypatch.setenv("VSX_NO_SANDBOX", "")
        assert CDP.sandbox_off("/x", "linux", run) is off
        assert CDP.sandbox_off("/x", "linux", R(0, "không gọi lại")) is off      # nhớ kết quả cho tiến trình con
    assert CDP.sandbox_off("/x", "darwin") is False
