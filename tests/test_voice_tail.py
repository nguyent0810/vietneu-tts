"""Tiếng thừa cuối câu (Long FS 23/12): hết lời, im nửa giây rồi lòi ra một hai tiếng vô nghĩa."""
import json

import numpy as np
import pytest
import soundfile as sf

import hf_voice as V

SR = V.SR


def noi(*khuc):
    """(giây, có tiếng) -> audio."""
    t = np.concatenate([np.full(int(s * SR), 1.0 if on else 0.0) for s, on in khuc])
    return (t * .3 * np.sin(2 * np.pi * 180 * np.arange(len(t)) / SR)).astype("float32")


def test_cat_dung_tieng_thua():
    a = noi((1.2, 1), (.7, 0), (.35, 1))
    b = V.cut_tail("Các nơi không thống nhất.", a, SR)
    assert 1.2 <= len(b) / SR <= 1.26


@pytest.mark.parametrize("cau,khuc", [
    ("Tránh Mão, vì xung.", ((.5, 1), (.5, 0), (.5, 1))),                      # nhịp nghỉ ở dấu phẩy
    ("Kim Lâu Thân; năm tuổi.", ((.9, 1), (.5, 0), (.5, 1))),
    ("Phật bảo: “Hãy đi.”", ((.5, 1), (.6, 0), (.5, 1))),
    ("Rồi đến lượt nhà tuổi Mùi.", ((.7, 1), (.45, 0), (1.1, 1))),              # khúc sau dài: là lời thật
    ("Người xưa gọi hai tuổi ấy là lục hợp.", ((.3, 1), (.5, 0), (.5, 1))),     # khúc trước quá ngắn so với lời
    ("Các nơi không thống nhất.", ((1.4, 1),)),
    ("Có.", ((.25, 1),)),
    ("Có.", ((.03, 1), (.5, 0), (.35, 1))),                                    # tiếng lạch cạch rồi mới tới lời
    ("Hôm nay trời đẹp lắm, ngày Tết.", ((1.2, 1), (.45, 0), (.03, 1), (.45, 0), (.45, 1))),
    ("Ông bà ta xưa có câu, phải biết giữ chữ tín.", ((1.3, 1), (.45, 0), (.35, 1), (.45, 0), (.55, 1))),
    ("“Hãy đi.” “Đừng sợ.”", ((.5, 1), (.5, 0), (.4, 1))),
    ("Tháng 12.", ((.2, 1), (.45, 0), (.4, 1))),
    ("Người xưa gọi hai tuổi ấy là lục hợp.", ((.7, 1), (.5, 0), (.5, 1))),
    ("Tháng Một năm nay trời lạnh, ngày Tết.", ((.6, 1), (.45, 0), (.8, 1), (.5, 0), (.45, 1))),
    ("Phật bảo: «Hãy đi.»", ((.5, 1), (.6, 0), (.5, 1))),
    ("Các nơi không thống nhất.", ((1.2, 1), (.39, 0), (.35, 1))),              # chưa đủ 0,40 s
    ("Năm Ất Tỵ mở màn vào ngày 29 tháng 1 năm 2025, ngày Tết.", ((1.6, 1), (.45, 0), (2.4, 1), (.5, 0), (.45, 1))),
])
def test_khong_cat_loi_that(cau, khuc):
    a = noi(*khuc)
    assert len(V.cut_tail(cau, a, SR)) == len(a)


def test_hai_dau_phay_van_bat_duoc_duoi_thua():
    a = noi((.6, 1), (.5, 0), (.6, 1), (.5, 0), (.6, 1), (.7, 0), (.3, 1))
    assert len(V.cut_tail("Sửu, Mùi, và Tuất.", a, SR)) / SR < 2.9


@pytest.mark.parametrize("cau", ["Giá 10.000 đồng.", "Tăng 1,5 lần.", "Lúc 8:30 sáng."])
def test_dau_trong_so_khong_phai_cho_nghi(cau):
    assert len(V.cut_tail(cau, noi((1.3, 1), (.7, 0), (.35, 1)), SR)) / SR < 1.4


def test_giong_cham_nguong_gian_theo():
    k = .86
    that = noi((.7 / k, 1), (.36 / k, 0), (.5 / k, 1))                           # nghỉ 0,36 s bị kéo giãn, không phải đuôi
    assert len(V.cut_tail("Các nơi không thống nhất.", that, SR, k)) == len(that)
    thua = noi((1.2 / k, 1), (.7 / k, 0), (.6 / k, 1))
    assert len(V.cut_tail("Các nơi không thống nhất.", thua, SR, k)) / SR < 1.5


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "c"
    c.mkdir()
    monkeypatch.setattr(V, "CACHE", c)
    return c


HONG = ((1.2, 1), (.7, 0), (.35, 1))
CAU = "Các nơi không thống nhất."


def test_synth_cat_ca_cau_lay_tu_cache(cache, tmp_path, monkeypatch):
    monkeypatch.setattr(V, "cache_key", lambda *a, **k: "x")
    sf.write(cache / "x.wav", noi(*HONG), SR)
    m = V.synth([CAU], {"voice": "Thục Đoan", "engine": "v3"}, tmp_path / "o.wav")
    assert m["tail_cut_lines"] == [1] and m["segments"][0]["end"] < 1.3
    assert json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))["tail_cut_lines"] == [1]
    assert sf.info(cache / "x.wav").duration > 2.2                              # cache giữ bản gốc


class _May:
    retries = 0

    def say(self, text, *a, **k):
        return noi(*(HONG if text == CAU else ((1.0, 1),))), None


def test_synth_doc_moi_nhieu_cau_moc_van_khop(cache, tmp_path, monkeypatch):
    """Cache miss, pause_ctx, thẻ chương, giọng thứ hai chậm: mốc từng câu trỏ đúng tiếng, chương rơi đúng khung 30 fps, căn từ nằm trong lời."""
    import hf_align
    monkeypatch.setattr(V, "Voices", _May)
    monkeypatch.setattr(V, "tempo", lambda a, sr, k: a[np.minimum((np.arange(int(len(a) / k)) * k).astype(int), len(a) - 1)])      # máy CI không có ffmpeg
    out = tmp_path / "o.wav"
    m = V.synth([CAU, "**Chương hai của bài**", CAU, "Câu cuối cùng ở đây."],
                {"voice": "Thục Đoan", "engine": "v3", "pause_ctx": True, "alt": {"lines": [3], "voice": "Binh", "tempo": .88}}, out)
    y, _ = sf.read(out, dtype="float32")
    assert m["tail_cut_lines"] == [1, 3]
    assert sum(sf.info(f).duration > 2.2 for f in cache.glob("*.wav")) == 2       # cả hai file cache mới ghi là bản chưa cắt
    for g in m["segments"]:
        khuc = y[g["s0"]:g["s1"]]
        assert abs(g["start"] - g["s0"] / SR) < .002 and abs(g["end"] - g["s1"] / SR) < .002 and np.abs(khuc).max() > .2
        im = np.flatnonzero(np.abs(khuc) > .05)
        assert np.diff(im).max() < .3 * SR                                        # không còn khoảng lặng trước đuôi
    assert m["segments"][1]["s0"] % V.CHAPTER_FRAME_SAMPLES == 0
    env, hop = hf_align.energy_envelope(out)
    g = m["segments"][0]
    tu = hf_align.word_times(env, hop, g["start"], g["end"], [1.0] * 5)
    assert g["start"] - .05 <= tu[0][0] and sum(tu[-1]) <= g["end"] + .05
