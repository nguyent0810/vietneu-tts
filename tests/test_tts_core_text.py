"""tts_core.text: vá chữ và ghép khúc cho engine mới, cùng kết quả với bản vá nằm trong engine cũ."""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

from tts_core import text as T  # noqa: E402

SR = 48000


@pytest.mark.parametrize("vao,ra", [
    ("Kinh Dịch / Đạo giáo", "Kinh Dịch và Đạo giáo"), ("nam/nữ", "nam và nữ"), ("và/hoặc", "và hoặc"), ("Và / Hoặc", "Và hoặc"),
    ("đọc 1/2 trang", "đọc 1/2 trang"), ("ngày 21/02/2025", "ngày 21/02/2025"), ("30/1 âm lịch", "30/1 âm lịch"),
    ("án 03 năm", "án 3 năm"), ("từ 01 đến 05 năm", "từ 1 đến 5 năm"),
    ("mã 012", "mã 012"), ("gọi 090 123 4567", "gọi 090 123 4567"), ("Điều 007", "Điều 007"),
    ("Bảng năm năm sinh.", "Bảng năm năm sinh.")])
def test_va_chu(vao, ra):
    pytest.importorskip("sea_g2p")
    from vieneu_utils import phonemize_text as P
    assert T.before_tts(vao) == ra == T.before_tts(ra)
    assert P._fix_zero_padded_numbers(P._sanitize_word_slash(vao)) == ra      # bản cũ cũng ra vậy


@pytest.mark.parametrize("vao,ra", [
    ("năm 1-3 lần", "năm 1 đến 3 lần"), ("từ 1–3.", "từ 1 đến 3."), ("01-05 năm", "1 đến 5 năm"), ("(1385–1433)", "(1385 đến 1433)"),
    ("ngày 12-7-2025", "ngày 12-7-2025"), ("số 090-123-4567", "số 090-123-4567"),
    ("giá 500k", "giá 500 nghìn"), ("10K mỗi tháng", "10 nghìn mỗi tháng"), ("vàng 24k", "vàng 24k"), ("màn 4K", "màn 4K"), ("1.500k", "1.500k"),
    ("P/E của HPG / FPT", "P/E của HPG và FPT"), ("trực 24/7.", "trực 24/7."), ("nhà P/Etc", "nhà P và Etc")])
def test_va_chu_chi_cho_may_moi(vao, ra):
    assert T.before_tts(vao) == ra == T.before_tts(ra)


def test_bang_doc_vao_khoa_chi_o_cau_co_chu_do(monkeypatch):
    t = T.readings()
    assert {"24/7", "P/E", "HPG", "FPT", "VPBank", "DNA", "SEC", "HIV"} <= set(t["text_overrides"])
    a, b = T.sound_key("P/E của HPG"), T.sound_key("Giữ lòng yên.")
    assert b == "Giữ lòng yên." and "pê e" in a
    monkeypatch.setattr(T, "readings", lambda: {"text_overrides": {**t["text_overrides"], "HPG": "Hoà Phát"}, "phoneme_dict": {"chánh": "x"}})
    assert T.sound_key("P/E của HPG") != a and T.sound_key("Giữ lòng yên.") == b and T.sound_key("Chánh niệm.") != "Chánh niệm."


def test_khong_pha_the_en():
    """Lời đã chuẩn hoá mang thẻ <en>…</en>; bản cũ coi "/" trong thẻ là dấu gạch, đọc ra "nhỏ hơn và en lớn hơn"."""
    assert T.before_tts("<en>g p u</en> của <en>n v d a</en>.") == "<en>g p u</en> của <en>n v d a</en>."
    assert T.strip_en_tag_for_display("<en>g p u</en> mới") == "g p u mới"


def test_ranh_gioi_va_bang_nghi_giong_ban_cu():
    from vieneu_utils import core_utils as C
    for s in ("\n", "\r\n", "\n\n", "\r\n\r\n", "\r", "\n\n\n"):
        assert T.classify_newline_run(s) == C._classify_newline_run(s)
    for s in ("a\n   \nb", "a\nb", "a \n\t\n b"):
        assert T.collapse_blank_lines(s) == C._collapse_blank_lines(s)
    assert T.GAP_SILENCE == C.V3_GAP_SILENCE
    gaps = ["para", "sentence", "minor", "lạ"]
    for m in (None, C.FS_BUD_SENTENCE_SAFE_DEFAULT, {"minor": 0.1}):
        assert T.gaps_to_silence(gaps, m) == C.gaps_to_silence(gaps, m)


def _khuc(i):
    """1,5 giây có tiếng, đuôi lặng 0,3 giây như preset v3 tự phát."""
    rng = np.random.default_rng(i)
    return np.concatenate([np.zeros(int(.08 * SR)), .1 * rng.standard_normal(int(1.5 * SR)), np.zeros(int(.3 * SR))]).astype("float32")


def test_ghep_giong_ban_cu():
    from vieneu_utils import core_utils as C
    for n in (0, 1, 2, 10):
        ks, im = [_khuc(i) for i in range(n)], [0.35, 0.18, 0.04] * 4
        got, marks = T.join_chunks(ks, SR, im[:max(0, n - 1)])
        assert np.array_equal(got, C.join_audio_chunks(ks, SR, silence_ps=im[:max(0, n - 1)])) and len(marks) == n


def test_moc_tro_dung_tieng_du_khuc_co_duoi_lang():
    """Bẫy 3,4 giây: hàm ghép của 3.9.1 trừ đuôi lặng khỏi khoảng nghỉ, mốc cộng tay theo bảng nghỉ 0,5 giây lệch dần."""
    ks = [_khuc(i) for i in range(10)]
    tieng, marks = T.join_chunks(ks, SR, [0.5] * 9)
    assert abs(marks[-1][1] - len(tieng) / SR) < 1e-3
    for a, (s, e) in zip(ks, marks):
        assert np.array_equal(tieng[round(s * SR):round(s * SR) + len(a)], a)

    def ghep_391(chunks, pause):                              # rút gọn join_audio_chunks(silence_ps=) của vieneu 3.9.1
        out = [chunks[0]]
        for a, b in zip(chunks, chunks[1:]):
            tail, lead = len(a) - np.flatnonzero(a)[-1] - 1, np.flatnonzero(b)[0]
            out += [np.zeros(max(0, int(pause * SR) - tail - lead), "float32"), b]
        return np.concatenate(out)
    assert 3.3 < marks[-1][1] - len(ghep_391(ks, 0.5)) / SR < 3.5


def test_render_engine_moc_khop_tieng(tmp_path):
    """Cả đường thật của Short: manifest nói câu cuối ở đâu thì tiếng câu cuối ở đó."""
    pytest.importorskip("sea_g2p")
    import soundfile as sf
    import render_engine as R

    class May:
        def infer(self, chunk, **kw):
            return _khuc(len(chunk))

    ses = object.__new__(R.RenderSession)
    ses.v, ses.mode, ses.voice_name, ses.voice, ses.sample_rate = May(), "v3turbo", "x", None, SR
    ses.render_text("\n".join(f"Câu số {i} nói về một tuổi khác hẳn." for i in range(10)), tmp_path / "a.wav",
                    silence_map={"para": .5, "sentence": .5, "minor": .5})
    y, _ = sf.read(tmp_path / "a.wav", dtype="float32")
    segs = json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))["segments"]
    assert len(segs) == 10 and abs(segs[-1]["end"] - len(y) / SR) < 2e-3
    on = np.abs(y) > 1e-3
    for g in segs:
        s = int(g["start"] * SR)
        assert not on[max(0, s - int(.15 * SR)):s].any() and on[s + int(.08 * SR):s + int(.12 * SR)].any()


def test_khong_dung_ham_ghep_cua_goi():
    src = (ROOT / "render_engine.py").read_text(encoding="utf-8")
    assert not re.search(r"import[^\n]*join_audio_chunks|\bjoin_audio_chunks\(", src)
