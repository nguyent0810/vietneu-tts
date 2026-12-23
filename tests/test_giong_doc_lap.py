"""Câu bị mô hình đọc lặp (23/12/2026: "Dư một là Kim Lâu Thân." đọc đôi, nằm trong cache nên dính ba Long)."""
import json

import numpy as np
import pytest
import soundfile as sf

import hf_voice as V
from tools.long import slow_lines as SL

NHIP = .25                                   # giây mỗi tiếng
CAU = ["Tuổi Tý năm nay đứng ở đâu.", "Ta xem lần lượt từng nhà một.", "Dư một là Kim Lâu Thân.", "Sinh năm 1984 là Giáp Tý.", "Sửu và Ngọ nên giữ lời ăn tiếng nói.",
       "Mùi đứng ở chỗ khó nhất.", "Không ai phải vội vàng cả.", "Mời bạn nghe tiếp phần sau.", "Tuổi Dần mở cửa đón khách sớm.", "Thân gửi tới mọi nhà."]


def _tieng(giay):
    return (np.random.RandomState(0).randn(int(giay * V.SR)) * .1).astype("float32")


class May:
    """Mô hình giả: `lap` = {câu: số lần đầu đọc đôi}."""

    def __init__(self, lap=None, cut=None):
        self.cut = dict(cut or {})                              # câu -> giây của bản cụt
        self.lap, self.goi, self.retries = dict(lap or {}), [], 0

    def __call__(self):
        return self

    def say(self, text, voice, style, engine, temperature=None, donor=None, seed=None):
        self.goi.append((text, temperature, seed))
        if text in self.cut:
            return _tieng(self.cut[text]), None
        n = V.pace_syllables(text) * NHIP + .3
        if self.lap.get(text, 0) > 0:
            self.lap[text] -= 1
            n = n * 2 + .2
        return _tieng(n), None


@pytest.fixture
def doc(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(V, "MODEL_TAG", "")

    def run(may, cau=CAU, **spec):
        monkeypatch.setattr(V, "Voices", may)
        return V.synth(cau, {"voice": "Thục Đoan", "engine": "v3", **spec}, tmp_path / "a.wav")
    return run


def _dai(m, i):
    s = m["segments"][i - 1]
    return s["end"] - s["start"]


def test_cau_doc_doi_duoc_doc_lai_voi_hat_giong_khac(doc, capsys):
    may = May({CAU[2]: 2})
    m = doc(may)
    lan = [(t, s) for x, t, s in may.goi if x == CAU[2]]
    assert len(lan) == 3 and len({s for _, s in lan}) == 3 and lan[1][0] != lan[0][0]
    assert _dai(m, 3) < 2.2 and m["slow_fixed_lines"] == [3] and m["n_failed_qa"] == 0
    assert "chậm gấp" in capsys.readouterr().out and len(may.goi) == len(CAU) + 2                  # câu khác không đọc lại
    im = May()
    assert _dai(doc(im), 3) < 2.2 and im.goi == []                                                 # cache đã là bản tốt


def test_ban_hong_san_trong_cache_cung_bi_bat(doc):
    doc(May())
    cache = next(p for p in V.CACHE.glob("*.wav") if p.stem == V.cache_key("v3", "Thục Đoan", "doc_truyen", 1.0, V.spoken_text(CAU[2], {})))
    sf.write(cache, _tieng(3.41), V.SR)
    may = May()
    m = doc(may)
    assert [x for x, *_ in may.goi] == [CAU[2]] and _dai(m, 3) < 2.2 and len(sf.read(cache)[0]) < 2.2 * V.SR


def test_doc_mai_van_lap_thi_bao_so_cau_va_lan_sau_khong_ton_mo_hinh(doc):
    may = May({CAU[2]: 99})
    m = doc(may)
    assert len(may.goi) == len(CAU) + V.PACE_RETRIES
    assert [(q["line"], "nghi đọc lặp" in q["reason"]) for q in m["qa_failed_lines"]] == [(3, True)] and m["n_failed_qa"] == 1
    im = May()
    assert [q["line"] for q in doc(im)["qa_failed_lines"]] == [3] and im.goi == []
    lai = May()
    m = doc(lai, qa_strict=True)                                                                   # bảo đọc lại thì đọc lại, sạch thì gỡ dấu
    assert m["qa_failed_lines"] == [] and not list(V.CACHE.glob("*.suspect"))


def test_khong_nap_duoc_mo_hinh_thi_van_ghep_duoc_bai(doc, monkeypatch):
    doc(May())
    cache = V.CACHE / f"{V.cache_key('v3', 'Thục Đoan', 'doc_truyen', 1.0, V.spoken_text(CAU[2], {}))}.wav"
    sf.write(cache, _tieng(3.41), V.SR)

    def hong():
        raise RuntimeError("không có mô hình")
    assert [q["line"] for q in doc(hong)["qa_failed_lines"]] == [3]
    assert not list(V.CACHE.glob("*.suspect"))                            # chưa thử được lượt nào: không khoá việc đọc lại
    may = May()
    m = doc(may)
    assert m["qa_failed_lines"] == [] and m["slow_fixed_lines"] == [3] and [x for x, *_ in may.goi] == [CAU[2]]


def _cache(text):
    return V.CACHE / f"{V.cache_key('v3', 'Thục Đoan', 'doc_truyen', 1.0, V.spoken_text(text, {}))}.wav"


def test_diep_khuc_chung_cache_chi_doc_lai_mot_lan(doc):
    cau = [*CAU, CAU[2], "Chuyện khép lại ở đây thôi.", CAU[2]]
    may = May({CAU[2]: 2})
    m = doc(may, cau)
    assert sum(x == CAU[2] for x, *_ in may.goi) == 3 and m["slow_fixed_lines"] == [3, 11, 13] and m["qa_failed_lines"] == []
    assert _dai(m, 3) == pytest.approx(_dai(m, 11), abs=.01) and _dai(m, 13) < 2.2 and len(sf.read(_cache(CAU[2]))[0]) < 2.2 * V.SR
    im = May()
    lai = doc(im, cau)
    assert im.goi == [] and [_dai(lai, i) for i in (3, 11, 13)] == [_dai(m, i) for i in (3, 11, 13)]


def test_diep_khuc_hong_ca_hai_thi_bao_ca_hai_ma_khong_doc_gap_doi(doc):
    may = May({CAU[2]: 99})
    m = doc(may, [*CAU, CAU[2]])
    assert sum(x == CAU[2] for x, *_ in may.goi) == 1 + V.PACE_RETRIES and [q["line"] for q in m["qa_failed_lines"]] == [3, 11]


@pytest.mark.parametrize("text,cham,cut", [(CAU[2], 3.41, .5), ("Cùng nhịp.", 1.65, .1), ("Cùng nhịp.", 1.65, 0.0)])
def test_ban_doc_lai_bi_cut_khong_duoc_nhan(doc, text, cham, cut):
    cau = [*CAU[:2], text, *CAU[3:], "Chuyện khép lại ở đây thôi."]
    doc(May(), cau)
    sf.write(_cache(text), _tieng(cham), V.SR)
    m = doc(May(cut={text: cut}), cau)
    assert [q["line"] for q in m["qa_failed_lines"]] == [3] and m["slow_fixed_lines"] == []
    assert len(sf.read(_cache(text))[0]) == int(cham * V.SR)                 # bản đủ lời (dù đọc đôi) còn nguyên trong cache


def test_ban_cut_cua_cau_dau_khong_the_cho_dien_khuc_sau(doc):
    """qa_strict: câu đầu bị cụt (trượt `suspect`, không chậm); câu lặp phía sau đọc lại thì thành đọc đôi. Từng lấy bản cụt làm bản tốt."""
    may = May()
    goc, lan = may.say, []

    def say(text, *a, **k):
        if text != CAU[2]:
            return goc(text, *a, **k)
        lan.append(text)
        return {1: (_tieng(.6), "ngắn bất thường 0.6s"), 2: (_tieng(3.41), None)}.get(len(lan)) or goc(text, *a, **k)
    may.say = say
    m = doc(may, [*CAU, CAU[2]], qa_strict=True)
    assert [q["line"] for q in m["qa_failed_lines"]] == [3] and m["slow_fixed_lines"] == [11]
    assert 1.5 < _dai(m, 11) < 2.2 and 1.5 * V.SR < len(sf.read(_cache(CAU[2]))[0]) < 2.2 * V.SR      # cache là bản đủ lời


def test_cau_ngan_doc_du_khong_bi_coi_la_cut():
    for text, giay in (("Chưa hết.", .4), ("Có.", .25), ("Đức Phật dạy.", .55), ("Cậu vẫn bất động.", .7)):        # bản đọc thật nhanh nhất
        assert not V.pace_too_short(text, giay, .245), text
    assert V.pace_too_short("Dư một là Kim Lâu Thân.", .8, .245)


def test_so_tieng():
    for text, n in (("Dư một là Kim Lâu Thân.", 6), ("Năm 1984", 8), ("Ngọ · Mão · Hợi", 3), ("23", 3), ("10.000 đồng", 3), ("dài 5,1 mét", 5),
                    ("ngày 30/1", 5), ("Nàng Paṭācārā", 5), ("quyền giêng khuya thuở", 4), ("**Tý**", 1), ("…", 0)):
        assert V.pace_syllables(text) == n, text


@pytest.mark.parametrize("text,giay,bat", [
    ("Dư một là Kim Lâu Thân.", 3.41, True), ("Mùi đứng ở chỗ khó nhất.", 3.25, True), ("Anh khựng lại.", 2.29, True),      # ca thật
    ("Chán ngán.", 1.17, False), ("Tý.", .9, False), ("Nay nó đã tan.", 1.91, False),                                          # câu ngắn ngân dài
    ("Kinh thì giữ lại một khoảnh khắc gọn hơn: nàng ngoái nhìn, và nói.", 5.45, False),
    ("Hai người cùng tuổi Ngọ, một người mệnh Mộc, một người mệnh Hỏa, vào năm nước này sẽ nhận hai phần thưởng hoàn toàn khác nhau.", 8.07, False)])  # chen cụm: biết là không bắt được
def test_nguong_theo_so_do_that(text, giay, bat):
    assert V.pace_ratio(text, giay, .245)[1] is bat


def test_trung_vi_theo_giong_va_toc_do():
    cham = [(c, V.pace_syllables(c) * .4 + .35, ("v3", "B", "x")) for c in CAU]
    nhanh = [(c, V.pace_syllables(c) * .2 + .35, ("v3", "A", "x")) for c in CAU]
    med = V.pace_medians(nhanh + cham)
    assert med[("v3", "A", "x")] == pytest.approx(.2) and med[("v3", "B", "x")] == pytest.approx(.4)
    assert V.pace_medians(nhanh[:5]) == {} and V.pace_ratio("một hai ba bốn", 99, None) == (0.0, False)
    assert ("v3", "C", "x") in V.pace_medians([*nhanh, ("Một câu trích kinh.", 2.0, ("v3", "C", "x"))])                         # giọng ít câu: mượn trung vị bài


def test_giong_doc_cham_co_y_khong_bi_bat(doc, monkeypatch):
    monkeypatch.setattr(V, "tempo", lambda a, sr, k: np.resize(a, int(len(a) / k)))
    may = May()
    m = doc(may, tempo=.5, tempos={"3": .3})
    assert m["slow_fixed_lines"] == [] and m["n_failed_qa"] == 0 and len(may.goi) == len(CAU)


def test_lenh_in_cau_cham(tmp_path, capsys):
    segs, t = [], 0.0
    for i, c in enumerate(CAU):
        d = 3.41 if i == 2 else V.pace_syllables(c) * NHIP + .35
        segs.append({"start": t, "end": t + d, "text": c, "voice": "Thục Đoan"})
        t += d + .4
    f = tmp_path / "L_x.json"
    f.write_text(json.dumps({"tts": {"voice": "Thục Đoan", "engine": "v3"}, "segments": segs}))
    assert SL.main([str(f)]) == 1
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 2 and "câu    3" in out[0] and "3.41 giây" in out[0] and out[1] == "1/10 câu nghi đọc lặp"
    assert SL.main([str(f), "--top", "2"]) == 1 and len(capsys.readouterr().out.splitlines()) == 3
    assert all(r["line"] for r in SL.slow_lines(json.loads(f.read_text())))
    day = json.loads(f.read_text())
    for s in day["segments"][2:]:
        s["start"], s["end"] = s["start"] + 59.96 - segs[2]["start"], s["end"] + 59.96 - segs[2]["start"]
    f.write_text(json.dumps(day))
    SL.main([str(f)])
    assert "phút 1:00.0" in capsys.readouterr().out
    f.write_text(json.dumps({"tts": {}, "segments": [s for i, s in enumerate(segs) if i != 2]}))
    assert SL.main([str(f)]) == 0
    f.write_text(json.dumps({"segments": segs[:3]}))
    assert SL.main([str(f)]) == 2 and SL.main([str(tmp_path / "khong.json")]) == 2
