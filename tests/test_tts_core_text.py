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


# câu: (chữ sau khi vá, chữ 3.9.1 đọc ra)
DEM = {
    "Ngày 8-12 âm lịch Phật thành đạo": ("Ngày 8-12 âm lịch Phật thành đạo", "ngày tám tháng mười hai âm lịch phật thành đạo."),
    "Ngày 1-7 âm lịch": ("Ngày 1-7 âm lịch", "ngày một tháng bảy âm lịch."),
    "Ngày 2-9 tháng ấy": ("Ngày 2-9 tháng ấy", "ngày hai tháng chín tháng ấy."),
    "Chia 3-4 khoản": ("Chia 3 đến 4 khoản", "chia ba đến bốn khoản."),
    "Quý 1-2 năm sau": ("Quý 1 đến quý 2 năm sau", "quý một đến quý hai năm sau."),
    "Rằm tháng 7-8 âm lịch": ("Rằm tháng 7 đến tháng 8 âm lịch", "rằm tháng bảy đến tháng tám âm lịch."),
    "Mùng 3-4 tháng giêng": ("Mùng 3 đến mùng 4 tháng giêng", "mùng ba đến mùng bốn tháng giêng."),
    "Mùng 1-3 Tết đi chùa": ("Mùng 1 đến mùng 3 Tết đi chùa", "mùng một đến mùng ba tết đi chùa."),
    "Ngày 10-15 tháng 3 âm lịch": ("Ngày 10 đến ngày 15 tháng 3 âm lịch", "ngày mười đến ngày mười lăm tháng ba âm lịch."),
    "Mỗi ngày 2-3 lần niệm Phật": ("Mỗi ngày 2 đến 3 lần niệm Phật", "mỗi ngày hai đến ba lần niệm phật."),
    "Một ngày 2-3 giờ ngồi thiền": ("Một ngày 2 đến 3 giờ ngồi thiền", "một ngày hai đến ba giờ ngồi thiền."),
    "Mỗi tháng 1-3 lần đi chùa": ("Mỗi tháng 1 đến 3 lần đi chùa", "mỗi tháng một đến ba lần đi chùa."),
    "Mỗi ngày đọc 2-3 bài kinh": ("Mỗi ngày đọc 2 đến 3 bài kinh", "mỗi ngày đọc hai đến ba bài kinh."),
    "Chọn 3-5 món đồ lễ": ("Chọn 3 đến 5 món đồ lễ", "chọn ba đến năm món đồ lễ."),
    "Nghỉ 1-2 hôm": ("Nghỉ 1 đến 2 hôm", "nghỉ một đến hai hôm."),
    "Tháng 3-5 nên cẩn thận": ("Tháng 3 đến tháng 5 nên cẩn thận", "tháng ba đến tháng năm nên cẩn thận."),
    "Trong ngày 2-3 người ghé thăm": ("Trong ngày 2 đến 3 người ghé thăm", "trong ngày hai đến ba người ghé thăm."),
    "Ngày 2-3 lần thắp hương": ("Ngày 2 đến 3 lần thắp hương", "ngày hai đến ba lần thắp hương."),
    "Mỗi ngày 10-15 phút": ("Mỗi ngày 10 đến 15 phút", "mỗi ngày mười đến mười lăm phút."),
    "Ngày 2-9 người dân được nghỉ": ("Ngày 2-9 người dân được nghỉ", "ngày hai tháng chín người dân được nghỉ."),
    "Lễ 30-4 và 2-9 năm nay": ("Lễ 30-4 và 2-9 năm nay", "lễ ngày ba mươi tháng tư và ngày hai tháng chín năm nay."),
}


@pytest.mark.parametrize("cau", DEM)
def test_khoang_dem(cau):
    assert T.before_tts(cau) == DEM[cau][0] == T.before_tts(DEM[cau][0])


@pytest.mark.parametrize("vao,ra", [
    ("năm 1-3 lần", "năm 1 đến 3 lần"), ("01-05 năm", "1 đến 5 năm"), ("tập 3–4 năm", "tập 3 đến 4 năm"),
    *((x, x) for x in ("Ngày 30-4 và 2-9 được nghỉ", "Mùng 8-3 tặng hoa", "dịp 2-9 năm nay", "3-4 năm 2027", "ngày 5 tháng 3-5", "tháng 3-2027", "Sinh 1986 - 40 tuổi",
                       "gọi 1900-1234", "Thắng 2-1", "thua 1-2 người", "từ 1–3.", "(1385–1433)",                    # 3.9.1 tự đọc đúng
                       "chạy 60 km/h", "10 triệu/tháng", "10 m/s", "70 kg/m2", "5 lần/ngày", "8 giờ/ngày", "đồng/kg", "24/7/1990")),
    ("A/B/C", "A và B và C"), ("cha/mẹ/con", "cha và mẹ và con"), ("ngày/tháng/năm", "ngày và tháng và năm"), ("(nam/nữ)", "(nam và nữ)"),
    ("ngày 12-7-2025", "ngày 12-7-2025"), ("số 090-123-4567", "số 090-123-4567"),
    ("giá 500k", "giá 500 nghìn"), ("10K mỗi tháng", "10 nghìn mỗi tháng"), ("vàng 24k", "vàng 24k"), ("màn 4K", "màn 4K"), ("1.500k", "1.500k"),
    ("P/E của HPG / FPT", "P/E của HPG và FPT"), ("trực 24/7.", "trực 24/7."), ("nhà P/Etc", "nhà P và Etc")])
def test_va_chu_chi_cho_may_moi(vao, ra):
    assert T.before_tts(vao) == ra == T.before_tts(ra)


def test_bang_doc_vao_khoa_chi_o_cau_co_chu_do(monkeypatch):
    t = T.readings()
    assert {"P/E", "HPG", "FPT", "VPBank", "DNA", "SEC", "HIV"} <= set(t["text_overrides"])
    assert not any(re.fullmatch(r"[\d/.-]+", k) for k in t["text_overrides"])                  # "24/7" cũng là ngày 24 tháng 7
    a, b = T.sound_key("P/E của HPG"), T.sound_key("Giữ lòng yên.")
    assert b == "Giữ lòng yên.|" + T.SOUND_REV and "pê e" in a
    monkeypatch.setattr(T, "readings", lambda: {"text_overrides": {**t["text_overrides"], "HPG": "Hoà Phát"}, "phoneme_dict": {"chánh": "x"}})
    assert T.sound_key("P/E của HPG") != a and T.sound_key("Giữ lòng yên.") == b and T.sound_key("Chánh niệm.") != "Chánh niệm.|" + T.SOUND_REV


def test_khong_pha_the_en():
    """Lời đã chuẩn hoá mang thẻ <en>…</en>; bản cũ coi "/" trong thẻ là dấu gạch, đọc ra "nhỏ hơn và en lớn hơn"."""
    assert T.before_tts("<en>g p u</en> của <en>n v d a</en>.") == "<en>g p u</en> của <en>n v d a</en>."
    assert T.strip_en_tag_for_display("<en>g p u</en> mới") == "g p u mới"


# ---------------- qua bộ chuẩn hoá 3.9.1 thật ----------------
@pytest.fixture(scope="module")
def doc391():
    """{câu: chữ đọc ra}: vá chữ của mình rồi qua đúng gói đã ghim. Máy chưa cài môi trường (CI) thì bỏ qua."""
    import subprocess
    from tts_core import client as C
    eid = "vieneu-3.9.1-fp32"
    if not C.python_of(eid).is_file():
        pytest.skip(f"chưa cài {eid} (tools/tts_engine.py cai)")
    code = ("import json,sys\nfrom vieneu_utils.phonemize_text import PuncNormalizer\nd=json.load(sys.stdin)\n"
            "json.dump(PuncNormalizer(overrides=d['o']).normalize_batch(d['s']),sys.stdout)")

    def run(*cau):
        p = subprocess.run([str(C.python_of(eid)), "-I", "-c", code], text=True, capture_output=True, check=True, env=C.run_env(eid),
                           input=json.dumps({"o": T.readings()["text_overrides"], "s": [T.before_tts(x) for x in cau]}))
        return dict(zip(cau, json.loads(p.stdout)))
    return run


def test_chu_doc_ra_that(doc391):
    mong = {
        "Ngày 24/7 âm lịch là gì?": "ngày hai mươi bốn tháng bảy âm lịch là gì?", "sinh 24/7/1990": "sinh ngày hai mươi bốn tháng bảy năm một nghìn chín trăm chín mươi.",
        "trực 24/7": "trực hai mươi bốn trên bảy.", "Ngày 30-4 và 2-9 được nghỉ": "ngày ba mươi tháng tư và ngày hai tháng chín được nghỉ.",
        "Mùng 8-3 tặng hoa": "mùng tám tháng ba tặng hoa.", "Thắng 2-1 chung cuộc": "thắng hai một chung cuộc.",
        "gọi 1900-1234": "gọi một chín không không một hai ba bốn.", "dịp 2-9 năm nay": "dịp ngày hai tháng chín năm nay.",
        "năm 1-3 lần": "năm một đến ba lần.", "vua (1385–1433)": "vua, một nghìn ba trăm tám mươi lăm đến một nghìn bốn trăm ba mươi ba.",
        "10-15 phút mỗi ngày": "mười đến mười lăm phút mỗi ngày.", "án 03 năm": "án ba năm.", "mã 012": "mã không một hai.",
        "chạy 60 km/h": "chạy sáu mươi ki lô mét trên giờ.", "lương 10 triệu/tháng": "lương mười triệu trên tháng.", "gió 10 m/s nhé": "gió mười mét trên giây nhé.",
        "nặng 70 kg/m2": "nặng bảy mươi ki lô gam trên mét vuông.", "Kinh Dịch / Đạo giáo": "kinh dịch và đạo giáo.", "nhóm A/B/C thôi nhé": "nhóm a và bê và xê thôi nhé.",
        "P/E của HPG là 12": "pê e của hát pê gờ là mười hai.", "giá 500k thôi": "giá năm trăm nghìn thôi.", "Bảng năm năm sinh": "bảng năm năm sinh."}
    assert doc391(*mong) == mong


def test_khoang_dem_doc_ra_that(doc391):
    """Cả đường Short (lời thô) lẫn Long (qua từ điển, hai kiểu chữ)."""
    import hf_voice as V
    for mode in (None, "speech", "production"):
        loi = {c: V.spoken_text(c, {"text_mode": mode, "engine_id": "vieneu-3.9.1-fp32"}) if mode else c for c in DEM}
        ra = doc391(*loi.values())
        assert {c: ra[x] for c, x in loi.items()} == {c: b for c, (_, b) in DEM.items()}, mode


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
