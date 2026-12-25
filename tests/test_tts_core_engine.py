"""Engine mới theo engine_id: khoá cache tách hẳn, tiến trình đọc báo lỗi rõ, không bao giờ lặng lẽ lùi về bản cũ.

Không cần mô hình: tiến trình đọc chạy thật (tts_core/worker.py) với một máy đọc giả."""
import io
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import hf_voice as V  # noqa: E402
from tts_core import client as C, key as K, worker as W  # noqa: E402

E39, E39I = "vieneu-3.9.1-fp32", "vieneu-3.9.1-int8"
SPEC = {"voice": "Thục Đoan", "engine": "v3", "style": "doc_truyen", "temperature": .8, "text_mode": "speech"}

GIA = f"""
import json, os, sys, time
import numpy as np
sys.path.insert(0, {str(ROOT / "tts_core")!r})
import worker
class Gia:
    def __init__(self, engine):
        print("thư viện in lung tung")                      # không được phá giao thức
        if engine["init"]["precision"] == "int8": raise RuntimeError("mô hình lệch commit")
    def hello(self): return {{"versions": {{}}, "sample_rate": 48000, "voices": ["Thục Đoan", "Thanh Bình"]}}
    def normalize(self, texts, punc_norm=True): return {{"texts": ["N:" + t.lower() for t in texts]}}
    def infer(self, text, voice, donor=None, temperature=.8, seed=None):
        if "chết" in text: print("hết bộ nhớ", file=sys.stderr, flush=True); os._exit(9)
        if "treo" in text: time.sleep(60)
        if "lỗi" in text: raise ValueError("câu này hỏng")
        return np.asarray([len(text), temperature, seed or 0, len(donor or ""), os.getpid() % 1000] * 9600, dtype="<f4")
real = os.fdopen(os.dup(1), "wb"); os.dup2(2, 1)
worker.serve(sys.stdin.buffer, real, Gia)
"""


@pytest.fixture
def may():
    c = C.Client(E39, cmd=[sys.executable, "-c", GIA])
    yield c
    c.close()


# ---------------- khoá ----------------
def test_id_tach_khoa_va_vang_id_thi_khoa_cu():
    assert K.suffix(None) == K.suffix("") == K.suffix(K.LEGACY) == ""
    khoa = {V.line_key({**SPEC, "engine_id": e}, 1, "xin chào") for e in (None, K.LEGACY, E39, E39I)}
    assert len(khoa) == 3 and V.line_key(SPEC, 1, "xin chào") in khoa
    assert K.suffix("vieneu-3.9.1-fp32", legacy="vieneu-3.9.1-fp32") == ""             # creator_v2 truyền bản cũ của mình


def test_id_la_thi_dung_ngay(tmp_path):
    with pytest.raises(ValueError, match="engine_id lạ.*3.9.1-fp32"):
        V.synth(["Một câu."], {**SPEC, "engine_id": "vieneu-3.9"}, tmp_path / "a.wav")


def test_cau_standard_trong_bai_moi_van_la_may_cu():
    spec = {**SPEC, "engine_id": E39, "alt": {"voice": "Binh", "engine": "standard", "lines": [2]}}
    cu = {k: v for k, v in spec.items() if k != "engine_id"}
    assert V.line_key(spec, 2, "a") == V.line_key(cu, 2, "a") and V.line_key(spec, 1, "a") != V.line_key(cu, 1, "a")


def test_khoa_wav_ca_bai_va_khuc_short_doi_theo_id():
    import hf_batch_render as H
    import render_engine as R
    assert len({H.tts_digest(["a"], s, True) for s in (SPEC, {**SPEC, "engine_id": E39}, {**SPEC, "engine_id": E39I})}) == 3
    assert len({R.chunk_cache_fingerprint("a", "b", "v3turbo", 48000, e) for e in (None, E39, E39I)}) == 3
    assert K.identity({"mode": "m", "voice": "v", "device": "cpu"}, ["a"]) == {"mode": "m", "voice": "v"}
    assert K.identity({"mode": "m", "voice": "v", "engine_id": E39}, ["a"])["engine_id"] == E39


# ---------------- plan ----------------
def test_ho_so_kenh_khong_doi_ban_doc_cua_plan_da_co(tmp_path, monkeypatch):
    """wire_plan_row trộn ruleset cả vào plan đã có khoá giọng D: engine_id lọt vào đó là bài đang dở lẫn hai bản."""
    import hf_batch_render as H
    f = tmp_path / "r.json"
    f.write_text(json.dumps({"bud": {"temperature": .8, "engine_id": E39}, "_long_narrator": {"bud": {"voice": "Thục Đoan", "engine_id": E39}}}))
    monkeypatch.setattr(V, "RULESET_PATH", f)
    row = {"id": "x", "series": "bud", "tts": dict(SPEC)}
    assert "engine_id" not in H.wire_plan_row(row, "bud", legacy=False)["tts"]
    p = tmp_path / "plan.json"
    p.write_text(json.dumps([{"id": "x", "series": "bud", "tts": dict(SPEC)}]))
    H.save_plan_rows(p, [{"id": "x", "series": "bud", "tts": V.apply_long_narrator("bud", SPEC)}], channel="bud", legacy=False)
    assert "engine_id" not in json.loads(p.read_text(encoding="utf-8"))[0]["tts"]
    # plan MỚI lấy bản đọc từ _long_narrator, không thừa hưởng của plan mẫu
    assert V.apply_long_narrator("bud", SPEC)["engine_id"] == E39
    assert "engine_id" not in V.apply_long_narrator("khac", {**SPEC, "engine_id": E39})


def test_spec_short_chi_lay_id_tu_spec(monkeypatch):
    import studio
    from library.tools import lib
    monkeypatch.setattr(lib, "load_profile", lambda ch: {"tts": {"mode": "v3turbo", "voice": "Thục Đoan", "device": "cpu", "engine_id": E39}})
    assert "engine_id" not in studio.short_tts_config({"channel": "vsd"})
    assert studio.short_tts_config({"channel": "vsd", "tts_engine": E39})["engine_id"] == E39
    with pytest.raises(ValueError, match="lạ"):
        studio.short_tts_config({"channel": "vsd", "tts_engine": "x"})


def test_lenh_short_mang_id(tmp_path, monkeypatch):
    import hf_batch_render as H
    goi = []

    def run(cmd, **kw):
        goi.append(cmd)
        (tmp_path / "a.json").write_text('{"segments": []}')
        return type("P", (), {"stderr": ""})
    monkeypatch.setattr(H.subprocess, "run", run)
    H.render_tts(tmp_path / "a.txt", tmp_path / "a.wav", [], voice="Thục Đoan", mode="v3turbo", device="cpu", engine_id=E39)
    assert goi[0][-2:] == ["--engine-id", E39]


def test_assets_tim_dung_file_cau_cua_bai_co_seed_va_id(tmp_path):
    """Gom phụ thuộc của một bài: đúng file câu của đúng bản đọc, câu bản cũ nằm cạnh không bị nhận nhầm."""
    from library.tools import assets as A
    spec, cau = {**SPEC, "seed": 3, "engine_id": E39}, ["Ngày 9 tháng 11.", "Giữ lòng yên."]
    out, voice = tmp_path / "output/cl_staging/long/out", tmp_path / "chunks_cache/voice_lines"
    out.mkdir(parents=True), voice.mkdir(parents=True)
    (out / "L_x.json").write_text(json.dumps({"id": "L_x", "series": "fs", "script": cau, "tts": spec}), encoding="utf-8")
    ten = lambda sp: {f"chunks_cache/voice_lines/{V.line_key(sp, i, V.spoken_text(c, sp))}.wav" for i, c in enumerate(cau, 1)}  # noqa: E731
    cu = {k: v for k, v in spec.items() if k != "engine_id"}
    for f in ten(spec) | ten(cu):
        (tmp_path / f).write_bytes(b"x")
    assert {x["path"] for x in A.manifest_for_plan("L_x", root=tmp_path) if "voice_lines" in x["path"]} == ten(spec)


# ---------------- ghi sai chỗ thì dừng ----------------
@pytest.mark.parametrize("them,loi", [
    ({"engine_id": E39}, "sai chỗ"), ({"tts_engine": E39}, "sai chỗ"), ({"tts_engine": E39, "tts": dict(SPEC)}, "sai chỗ"),
    ({"tts": {**SPEC, "tts_engine": E39}}, "sai chỗ"), ({"tts": {**SPEC, "alt": {"engine_id": E39, "lines": [1]}}}, "tts.alt"),
    ({"tts": {**SPEC, "engine_id": "vieneu-3.9"}}, "engine_id lạ"), ({"tts": {"voice": "Binh", "engine": "standard", "engine_id": E39}}, "mọi câu")])
def test_plan_ghi_sai_thi_dung_truoc_khi_ghi_file(them, loi, tmp_path, monkeypatch):
    import hf_batch_render as H
    monkeypatch.setattr(H.subprocess, "run", lambda *a, **k: pytest.fail("không được đọc giọng"))
    row = {"id": "t", "series": "bud", "lane": "niem", "day": "2026-11-20", "insight": "x", "novelty_ok": "test", "style": "ink",
           "script": ["Tâm ở đâu thì đời ở đó nhé bạn.", "Bạn giữ tâm mình ở đâu mỗi sáng?"], **them}
    ok, why = H.render_one(row, tmp_path, "draft")
    assert not ok and loi in why and not list(tmp_path.iterdir())


def test_tts_true_trong_plan_short_khong_van_loi(tmp_path, monkeypatch):
    """Row Short có "tts": true (như spec studio): bước soát engine bỏ qua, đi tiếp tới các cổng sau."""
    import hf_batch_render as H
    from tools.ops import plan_fields
    monkeypatch.setattr(plan_fields, "block_reason", lambda *a, **k: "tới cổng sau")
    assert H.render_one({"id": "t", "series": "bud", "script": ["a"], "tts": True}, tmp_path, "draft") == (False, "tới cổng sau")
    assert "sai chỗ" in H.render_one({"id": "t", "series": "bud", "script": ["a"], "tts": True, "tts_engine": E39}, tmp_path, "draft")[1]


def test_spec_ghi_sai_thi_dung(tmp_path):
    import studio
    for s in ({"engine_id": E39}, {"tts": {"engine_id": E39}}):
        with pytest.raises(ValueError, match="sai chỗ.*tts_engine"):
            studio.short_tts_config({"channel": "fs", **s})
    studio.short_tts_config({"channel": "fs", "tts": True})
    for s, loi in (({**SPEC, "tts_engine": E39}, "sai chỗ"), ({**SPEC, "engine": "standard", "engine_id": E39}, "mọi câu")):
        with pytest.raises(ValueError, match=loi):
            V.synth(["Một câu."], s, tmp_path / "a.wav")


# ---------------- đổi bảng đọc thì wav đã ghép phải đọc lại ----------------
def test_doi_bang_doc_thi_dau_ca_bai_doi(monkeypatch):
    import hf_batch_render as H
    from tts_core import text as T
    new, cau = {**SPEC, "engine_id": E39}, ["Cổ phiếu HPG.", "Giữ lòng yên."]
    dau = lambda e, ls: (H.tts_digest(ls, {**SPEC, **({"engine_id": e} if e else {})}, True), K.identity({"mode": "v3turbo", "voice": "a", "engine_id": e}, ls))  # noqa: E731
    truoc = [dau(E39, cau), dau(E39, cau[1:]), dau(None, cau)]
    assert H.tts_digest(cau, new, True) == truoc[0][0] and truoc[2][1] == {"mode": "v3turbo", "voice": "a"}
    monkeypatch.setattr(T, "readings", lambda: {"text_overrides": {"HPG": "khác"}, "phoneme_dict": {}})
    sau = [dau(E39, cau), dau(E39, cau[1:]), dau(None, cau)]
    assert truoc[0][0] != sau[0][0] and truoc[0][1] != sau[0][1] and truoc[1:] == sau[1:]


def test_long_may_moi_khong_pha_ngay_thang():
    """Luật khoảng số cũ của từ điển đổi "30-4" thành "30 đến 4"; kiểu speech còn bỏ gạch thành "30 4"."""
    c = "Ngày 30-4 và 2-9, sinh 12-7-1990, năm 1-3 lần."
    for mode in ("speech", "production"):
        moi = V.spoken_text(c, {**SPEC, "text_mode": mode, "engine_id": E39})
        assert "30-4 và 2-9" in moi and "12-7-1990" in moi and "1-3" not in moi and " đến " in moi
        assert "30-4" not in V.spoken_text(c, {**SPEC, "text_mode": mode})                  # bản cũ giữ nguyên cách đọc cũ
    for c in ("Vay 2,5 tỷ đồng.", "Lúc 8h30 xuất hành.", "Lộc về 500k mỗi ngày.", "Vua, 1385–1433."):       # kiểu speech cũ xẻ đôi các số này
        assert V.spoken_text(c, {**SPEC, "engine_id": E39}) == c != V.spoken_text(c, SPEC)
    assert V.spoken_text("Nam 49, nữ 53.", {**SPEC, "engine_id": E39}) == V.spoken_text("Nam 49, nữ 53.", SPEC) == "Nam bốn mươi chín, nữ 53."


def test_bien_goc_engine_toi_duoc_buoc_nen(monkeypatch):
    monkeypatch.setenv("VSD_LEAD_WORK", "/tmp/x")
    from pipelines.vsd.lead import tool
    monkeypatch.setenv("VIENEU_ENGINES_DIR", "/kho")
    assert tool.ex_env()["VIENEU_ENGINES_DIR"] == tool.run_env()["VIENEU_ENGINES_DIR"] == "/kho"
    monkeypatch.delenv("VIENEU_ENGINES_DIR")
    assert "VIENEU_ENGINES_DIR" not in {**tool.ex_env(), **tool.run_env()}


# ---------------- tiến trình đọc ----------------
def test_nap_mot_lan_doc_nhieu_cau(may):
    ref = may.get_preset_voice("Thục Đoan")
    a = may.infer("Kinh Dịch / Đạo giáo", ref, .7, seed=5, style="doc_truyen")
    b = may.infer("một câu", V.mix_donor(ref, may.get_preset_voice("Thanh Bình")), .8)
    assert a.dtype == np.float32 and a[0] == len("Kinh Dịch và Đạo giáo") and a[1] == np.float32(.7) and a[2] == 5 and a[3] == 0
    assert b[3] == len("Thanh Bình") and a[4] == b[4]                                    # cùng một tiến trình
    assert may.normalize_batch(["Án 03 năm"]) == ["N:án 3 năm"]


def test_loi_mot_cau_bao_ro_va_doc_tiep_duoc(may):
    ref = may.get_preset_voice("Thục Đoan")
    with pytest.raises(C.EngineError, match="câu này hỏng"):
        may.infer("lỗi", ref, .8)
    assert len(may.infer("câu sau", ref, .8))
    with pytest.raises(C.EngineError, match="không có giọng 'Binh'"):
        may.get_preset_voice("Binh")
    with pytest.raises(TypeError):
        may.infer("a", ref, .8, top_kk=3)                                              # tham số lạ không bị nuốt


def test_chet_giua_chung_bao_ma_va_loi_cuoi(may):
    ref = may.get_preset_voice("Thục Đoan")
    for _ in range(2):                                                                 # gọi tiếp vẫn là lỗi, không tự bật lại
        with pytest.raises(C.EngineError, match="mã 9.*hết bộ nhớ"):
            may.infer("chết", ref, .8)


def test_treo_thi_giet(may, monkeypatch):
    with pytest.raises(C.EngineError, match="quá 1 giây"):
        may._call("infer", 1, text="treo", voice="Thục Đoan")
    assert may._p.poll() is not None


def test_khong_nap_duoc_thi_bao():
    with pytest.raises(C.EngineError, match="mô hình lệch commit"):
        C.Client(E39I, cmd=[sys.executable, "-c", GIA])


def test_chua_cai_thi_chi_lenh_cai_khong_doc_bang_ban_cu(tmp_path, monkeypatch):
    monkeypatch.setenv("VIENEU_ENGINES_DIR", str(tmp_path))
    monkeypatch.setattr(C, "_open", {})
    monkeypatch.setattr(V, "CACHE", tmp_path / "cache")
    monkeypatch.setitem(sys.modules, "vieneu", None)                                   # đụng tới bản cũ là ImportError
    with pytest.raises(C.EngineError, match=f"tts_engine.py cai {E39}"):
        V.synth(["Một câu."], {**SPEC, "engine_id": E39}, tmp_path / "a.wav")
    assert not list((tmp_path / "cache").glob("*")) and not (tmp_path / "a.wav").exists()
    import render_engine as R
    with pytest.raises(C.EngineError, match="cai"):
        R.RenderSession("Thục Đoan", mode="v3turbo", engine_id=E39)
    with pytest.raises(ValueError, match="không đọc 'standard'"):
        R.RenderSession("Sơn", mode="standard", engine_id=E39)


def test_worker_tu_choi_tham_so_la_tieng_hong_va_lenh_truoc_init():
    class May:
        def __init__(self, engine): pass
        def hello(self): return {}
        def infer(self, text): return np.zeros(3, "<f4")
    out = io.BytesIO()
    W.serve(io.BytesIO(b'{"op":"infer","text":"a"}\n{"op":"init","engine":{}}\n{"op":"infer","text":"a","la":1}\n{"op":"__init__"}\nhong\n{"op":"infer","text":"a"}\n'), out, May)
    ds = out.getvalue().split(b"\n", 5)
    assert [json.loads(x)["ok"] for x in ds[:5]] == [False, True, False, False, False] and b'"bytes": 12' in ds[5]

    class Tts:
        def get_preset_voice(self, n): return {"codes": n}
        def infer(self, *a, **k): return self.ra
    r = object.__new__(W.Reader)
    r.tts, r.readings = Tts(), {}
    for hong in ([], [[1.0, 2.0]], [float("nan")]):
        r.tts.ra = np.array(hong)
        with pytest.raises(ValueError, match="tiếng hỏng"):
            r.infer("câu", "v")


def test_phong_cach_dat_that_thieu_cho_nao_la_dung():
    class May:
        style_labels, default_style_id = {"tu_nhien": 16, "doc_truyen": 18}, 16
        def _resolve_style_id(self): return self.default_style_id

    def dat(may, ten="doc_truyen"):
        r = object.__new__(W.Reader)
        r.tts = type("T", (), {"engine": may})
        r.set_style(ten)
    m = May()
    dat(m)
    assert m._resolve_style_id() == 18
    with pytest.raises(RuntimeError, match="không có phong cách 'ke'.*doc_truyen, tu_nhien"):
        dat(May(), "ke")
    with pytest.raises(RuntimeError, match="không còn `style_labels`"):
        dat(object())

    class Lo(May):
        def _resolve_style_id(self): return 16
    with pytest.raises(RuntimeError, match="không theo"):
        dat(Lo())


def test_doi_bang_doc_chi_doc_lai_cau_dinh_toi(monkeypatch):
    import render_engine as R
    from tts_core import text as T
    new, cau = {**SPEC, "engine_id": E39}, ("P/E của HPG.", "Giữ lòng yên.")
    khoa = lambda s: [V.line_key(s, 1, c) for c in cau] + [R.chunk_cache_fingerprint(c, "a", "v3turbo", 48000, s.get("engine_id")) for c in cau]  # noqa: E731
    truoc, cu = khoa(new), khoa(SPEC)
    monkeypatch.setattr(T, "readings", lambda: {"text_overrides": {"HPG": "khác"}, "phoneme_dict": {}})
    sau = khoa(new)
    assert [a == b for a, b in zip(truoc, sau)] == [False, True, False, True] and khoa(SPEC) == cu


def test_vsd_long_ca_phim_mot_ban_doc(tmp_path):
    from pipelines.vsd import long_ex as L
    ok = {"id": "x_ch01", "lane": "vsd_su", "webgl": False, "lines": ["a"], "audio": {}, "loai": "chuong"}
    assert L.ngoai.spec_shape({**ok, "tts_engine": E39}, "x_ch01") == [] and "tts_engine" in L.KEYS
    assert "engine_id lạ" in L.ngoai.spec_shape({**ok, "tts_engine": "x"}, "x_ch01")[0]


def test_worker_khong_import_gi_cua_repo():
    src = (ROOT / "tts_core/worker.py").read_text(encoding="utf-8")
    mods = set(re.findall(r"^\s*(?:from|import) (\w+)", src, re.M))
    assert mods == {"json", "os", "random", "sys", "pathlib", "numpy", "importlib", "vieneu", "vieneu_utils"}


# ---------------- hf_voice + render_engine qua tiến trình ----------------
def test_long_doc_qua_tien_trinh(may, tmp_path, monkeypatch):
    monkeypatch.setattr(C, "_open", {E39: may})
    monkeypatch.setattr(V, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(V, "suspect", lambda *a: None)
    monkeypatch.setitem(sys.modules, "vieneu", None)
    monkeypatch.setitem(sys.modules, "scipy.signal", type(sys)("scipy.signal"))
    sys.modules["scipy.signal"].resample_poly = None                                   # 48 kHz sẵn: không được đổi tần số
    m = V.synth(["Án 03 năm.", "Hết."], {**SPEC, "seed": 1, "engine_id": E39}, tmp_path / "a.wav")
    assert "cau_ban_cu" not in m["engine"]
    assert m["engine"]["id"] == E39 and m["engine"]["packages"]["vieneu"] == "3.9.1" and m["n_failed_qa"] == 0
    assert {p.stem for p in (tmp_path / "cache").glob("*.wav")} == {
        V.line_key({**SPEC, "seed": 1, "engine_id": E39}, i, V.spoken_text(t, SPEC)) for i, t in ((1, "Án 03 năm."), (2, "Hết."))}


def test_manifest_ghi_cau_nao_van_la_ban_cu(tmp_path, monkeypatch):
    class Gia:
        retries = 0
        def __init__(self, *a): pass
        def say(self, text, *a, **k): return np.full(48000, .2, "float32"), None
    monkeypatch.setattr(V, "Voices", Gia)
    monkeypatch.setattr(V, "CACHE", tmp_path / "cache")
    spec = {**SPEC, "engine_id": E39, "alt": {"voice": "Binh", "engine": "standard", "lines": [2]}}
    assert V.synth(["Một.", "Hai.", "Ba."], spec, tmp_path / "a.wav")["engine"]["cau_ban_cu"] == [2]


def test_short_chuan_hoa_bang_bo_cua_engine(may, tmp_path, monkeypatch):
    """Chuẩn hoá bằng bộ cũ rồi mới gửi sang thì lỗi mất chữ "năm" đi theo sang bản mới."""
    import _short_tts_render as S
    import render_engine as R
    monkeypatch.setattr(C, "_open", {E39: may})
    monkeypatch.setattr(R, "chunk_is_suspect", lambda *a: None)
    monkeypatch.setattr(R, "_get_normalizer", lambda: pytest.fail("đang dùng bộ chuẩn hoá cũ"))
    ses = R.RenderSession("Thục Đoan", mode="v3turbo", engine_id=E39)
    text, _ = S.strip_importance_markers("Bảng năm năm sinh.\nÁn 03 năm.", ses.v)
    assert text == "N:bảng năm năm sinh.\nN:án 3 năm."
    ses.render_text(text, tmp_path / "a.wav", already_normalized=True)
    ses.render_text("Một câu.", tmp_path / "b.wav")
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))["engine_id"] == E39


# ---------------- bảng engine và bộ cài ----------------
def test_bang_engine_khop_file_khoa():
    for eid, e in K.engines().items():
        lock = (ROOT / "tts_core/locks" / f"{e['env']}.txt").read_text(encoding="utf-8")
        assert all(re.search(rf"^{re.escape(p)}=={re.escape(v)}\b", lock, re.M) for p, v in e["packages"].items()), eid
        assert all(re.fullmatch(r"[0-9a-f]{40}", m["commit"]) for m in e["models"])
        assert any(f.startswith({"fp32": "onnx_update/", "int8": "onnx_int8/"}[e["init"]["precision"]]) for f in e["models"][0]["files"])
        assert eid.startswith(f"{e['env']}-{e['init']['precision']}") and e["style"] in ("tu_nhien", "doc_truyen", "tin_tuc")
    assert K.engines()[E39]["style"] == "tu_nhien" and K.engines()[E39 + "-doctruyen"]["style"] == "doc_truyen"
    assert {m["commit"][:8] for e in K.engines().values() for m in e["models"]} == {"b5daee79", "ceff0d07"}


def test_moi_truong_rieng_va_offline(tmp_path, monkeypatch):
    monkeypatch.setenv("VIENEU_ENGINES_DIR", str(tmp_path))
    monkeypatch.setenv("HF_HUB_CACHE", "/cache/chung")
    monkeypatch.setenv("PYTHONPATH", "/src/cu")
    env = C.run_env(E39)
    assert env["HF_HOME"] == str(tmp_path / "vieneu-3.9.1" / "hf") and env["HF_HUB_OFFLINE"] == "1"
    assert "HF_HUB_CACHE" not in env and "PYTHONPATH" not in env
    from tools import tts_engine as T
    cmds = T.install_commands(E39)
    assert cmds[0][:2] == ["uv", "venv"] and "--require-hashes" in cmds[1] and ".venv" not in " ".join(map(str, cmds[1]))
    C.python_of(E39).parent.mkdir(parents=True)
    C.python_of(E39).touch()
    assert T.install_commands(E39)[0][:3] == ["uv", "pip", "install"]                  # cài lại: không dựng lại venv


# ---------------- tiếng cảm xúc ----------------
def _dem(giay, cao):
    return np.full(int(giay * V.SR), cao, "float32")


class MayGia:
    """Câu mồi có tiếng thở: lượt đầu dính liền lời, lượt sau tách sạch. Câu thường: 1 s lời."""
    retries = 0
    noi: list = []

    def __init__(self, *a):
        pass

    def say(self, text, *a, **k):
        self.noi.append(text)
        if not text.startswith("["):
            return _dem(.3 if len(text) < 6 else 1.0, .3), None
        dinh = sum(x.startswith("[") for x in self.noi) == 1
        return np.concatenate([_dem(.3, .09), _dem(.05 if dinh else .45, 0), _dem(1.0, .3)]), None


@pytest.fixture
def may_gia(tmp_path, monkeypatch):
    MayGia.noi = []
    monkeypatch.setattr(V, "Voices", MayGia)
    monkeypatch.setattr(V, "CACHE", tmp_path / "c")
    monkeypatch.setattr(V, "trim", lambda a, sr: a)
    return MayGia


@pytest.mark.parametrize("cau", ["Ba đêm rồi, bà không ngủ.", "Thôi.", "**Mái nhà dột**"])
def test_tieng_tho_chen_truoc_cau_loi_giu_nguyen(cau, may_gia, tmp_path):
    ls, spec = ["Bà ngồi bên bếp.", cau, "Trời sáng dần."], {**SPEC, "engine_id": E39, "pause_ctx": True}
    khong = V.synth(ls, spec, tmp_path / "a.wav")["segments"]
    may_gia.noi.clear()
    m = V.synth(ls, {**spec, "cues": {"2": "thở dài"}}, tmp_path / "b.wav")
    co = m["segments"]
    assert may_gia.noi == [f"[thở dài] {V.CUE_CARRIER}"] * 2              # lời lấy từ cache, chỉ đọc tiếng thở; lượt dính liền bị bỏ
    them = co[1]["s0"] - khong[1]["s0"]
    assert .55 < them / V.SR < .8 and them % V.CHAPTER_FRAME_SAMPLES == 0
    assert [s["s1"] - s["s0"] for s in co] == [s["s1"] - s["s0"] for s in khong] and co[2]["s0"] - khong[2]["s0"] == them
    assert co[1]["cue"] == "thở dài" and co[1]["text"] == khong[1]["text"] and not m["tail_cut_lines"]
    y = V.sf.read(tmp_path / "b.wav", dtype="float32")[0]
    assert 0 < np.abs(y[co[1]["s0"] - them: co[1]["s0"]]).max() < .12     # đúng tiếng thở, không lẫn lời của câu mồi
    may_gia.noi.clear()
    V.synth(ls, {**spec, "cues": {"2": "thở dài"}}, tmp_path / "c.wav")
    assert not may_gia.noi


def test_tieng_tho_qua_nho_thi_doc_lai():
    a = lambda cao: np.concatenate([_dem(.3, cao), _dem(.4, 0), _dem(1.0, .3)])  # noqa: E731
    assert V.cut_cue(a(.02), V.SR) is None and .25 < len(V.cut_cue(a(.09), V.SR)) / V.SR < .45


def test_khong_tach_duoc_tieng_tho_thi_bao(may_gia, tmp_path, monkeypatch):
    monkeypatch.setattr(V, "cut_cue", lambda a, sr: None)
    with pytest.raises(RuntimeError, match="câu 1.*thở dài"):
        V.synth(["Thôi."], {**SPEC, "engine_id": E39, "cues": {"1": "thở dài"}}, tmp_path / "a.wav")


@pytest.mark.parametrize("them", [{"cues": {"1": "khóc"}}, {"cues": {"1": "hắng giọng"}}, {"cues": {"9": "cười"}}, {"cues": {"x": "cười"}}, {"cues": {"01": "cười"}}, {"cues": {1: "cười"}},
                                  {"cues": ["cười"]}, {"alt": {"cues": {"1": "cười"}}}, {"cues": {"1": "cười"}, "engine_id": None},
                                  {"cues": {"1": "cười"}, "alt": {"voice": "Binh", "engine": "standard", "lines": [1]}}])
def test_tieng_cam_xuc_ghi_sai_thi_dung(them):
    with pytest.raises(ValueError, match="tts.cues"):
        V.check_engine({**SPEC, "engine_id": E39, **them}, 2)


def test_chen_cau_thi_tieng_tho_khong_nhay_sang_cau_khac(tmp_path):
    import hf_batch_render as H
    from tools.tts_sample import chapter_tts
    p, row = tmp_path / "p.json", {"id": "x", "series": "bud", "script": ["Câu một.", "Bà khóc."], "tts": {**SPEC, "engine_id": E39, "cues": {"2": "thở dài"}}}
    H.save_plan_rows(p, [row], channel="bud", legacy=False)
    H.save_plan_rows(p, [{**row, "script": ["Câu mới.", *row["script"]]}], channel="bud", legacy=False)
    assert not json.loads(p.read_text(encoding="utf-8"))[0]["tts"]["cues"]
    # cue thêm tay vào plan đã có, không có vân tay nào
    H.save_plan_rows(p, [{**row, "id": "z", "script": ["Câu một.", "Bà khóc.", "Trời sáng."], "tts": {**SPEC, "engine_id": E39}}], channel="bud", legacy=False)
    d = json.loads(p.read_text(encoding="utf-8")); z = next(x for x in d if x["id"] == "z"); z["tts"]["cues"] = {"1": "cười", "2": "thở dài"}  # noqa: E702
    p.write_text(json.dumps(d), encoding="utf-8")
    H.save_plan_rows(p, [{**z, "script": ["Câu một.", "Câu chèn.", "Bà khóc.", "Trời sáng."]}], channel="bud", legacy=False)
    assert next(x for x in json.loads(p.read_text(encoding="utf-8")) if x["id"] == "z")["tts"]["cues"] == {"1": "cười"}
    cu = {"id": "y", "script": ["Câu một."], "tts": {**SPEC, "tempos": {"1": .9}, "_line_fingerprints": {"pauses": {}, "tempos": {}}}}
    H._refresh_tts_line_fingerprints(cu)
    assert "cues" not in cu["tts"]["_line_fingerprints"]                 # plan cũ không đổi dấu
    assert chapter_tts({"cues": {"12": "thở dài", "5": "cười"}}, 10, 20)["cues"] == {"2": "thở dài"}
    assert "cues" not in V.apply_long_narrator("bud", {**SPEC, "cues": {"2": "cười"}})


def test_chu_i_trong_viet_tat_doc_la_ai():
    """Chủ kênh nghe 25/12: 3.9.1 đọc FBI thành "ép bi i". Viết bằng chữ Việt thì mô hình đọc đúng."""
    from tts_core.text import readings
    bang = readings()["text_overrides"]
    assert all("ai" in bang[k].split() and "<en>" not in bang[k] for k in ("FBI", "CIA", "API", "IBM", "IMF", "MRI"))


def test_moi_luot_doc_bat_dau_bang_khung_im():
    class May:
        n_vq = 16

        def _acoustic_frame(self, h, T, k, p, r, hist):
            return np.full(16, h), h == 3
    m = May()
    W.prime_silence(m)
    for _ in range(2):                                  # lượt đọc lại của thư viện cũng tạo sổ chống lặp mới
        hist = object()
        ra = [m._acoustic_frame(h, .8, 25, .95, 1.2, hist) for h in (1, 2, 3)]
        assert ra[0][0].tolist() == W.SILENT_FRAME and ra[0][1] is False and [int(x[0][0]) for x in ra[1:]] == [2, 3] and ra[2][1]
    with pytest.raises(RuntimeError, match="sổ chống lặp"):
        m._acoustic_frame(1, .8, 25, .95, 1.0, None)
    m2 = May()
    m2.n_vq = 8
    with pytest.raises(RuntimeError, match="khung im lặng"):
        W.prime_silence(m2)
