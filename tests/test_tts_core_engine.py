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
    assert K.identity({"mode": "m", "voice": "v", "device": "cpu"}) == {"mode": "m", "voice": "v"}
    assert K.identity({"mode": "m", "voice": "v", "engine_id": E39}) == {"mode": "m", "voice": "v", "engine_id": E39}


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


def test_assets_tim_dung_file_cau_cua_bai_co_seed_va_id():
    src = (ROOT / "library/tools/assets.py").read_text(encoding="utf-8")
    assert "hf_voice.line_key(" in src and "hf_voice.cache_key(" not in src
    assert V.line_key({**SPEC, "seed": 3}, 2, "a") == V.cache_key("v3", "Thục Đoan", "doc_truyen", 1.0, "a", temperature=.8, text_mode="speech", seed=23)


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
    assert m["engine"]["id"] == E39 and m["engine"]["packages"]["vieneu"] == "3.9.1" and m["n_failed_qa"] == 0
    assert {p.stem for p in (tmp_path / "cache").glob("*.wav")} == {
        V.line_key({**SPEC, "seed": 1, "engine_id": E39}, i, V.spoken_text(t, SPEC)) for i, t in ((1, "Án 03 năm."), (2, "Hết."))}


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
