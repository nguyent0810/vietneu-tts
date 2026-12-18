"""Review chạy thật #916: Internet Archive "lotus" cho BUD ra đền Horus, Karnak, Persepolis; ảnh hiện đại/sự kiện; ảnh kho chọn
lúc fill phải trong trần LIBRARY_CAP. Không mạng: thư viện chặn thật của repo, bản ghi giả."""
import pytest

import hf_extmedia
from tools.long import media_blocklist as MB
from tools.long import media_plan as M
from tools.long import rebalance_config as RC
from tools.long import shotlist as S


@pytest.fixture(autouse=True)
def _blocklist_repo(monkeypatch):
    monkeypatch.delenv("MEDIA_BLOCKLIST", raising=False)
    MB._CACHE.clear()


@pytest.mark.parametrize("cap", [
    "Great Temple of Horus at Edfu lotus column",
    "Karnak, lotus capitals",
    "Persepolis relief with lotus flowers",
    "Egyptian lotus papyrus",
    "Pharaoh offering lotus",
    "Zoroastrian fire temple",
    "Statue of Zeus",
    "Ganesh with lotus",
    "Goddess Kali",
    "Temple of Amun",
    "Cathedral window lotus",
    "Saint George and the dragon",
    "Madonna and Child",
])
def test_bud_chan_ton_giao_van_minh_khac(cap):
    assert MB.caption_blocked(cap, "bud", "bud")
    assert MB.caption_blocked(cap, "bud", "bud_ancient")


@pytest.mark.parametrize("cap", [
    "Gandhara Buddha seated on lotus",
    "Standing Buddha, Gandhara, schist",
    "Bodhisattva Maitreya",
    "Lotus pond at dawn",
    "Stupa relief, Amaravati",
    "Kalinga region stupa",   # "Kali" không khớp giữa từ
    "Arhat (Buddhist saint)",   # "Saint" trơn không bị chặn
])
def test_bud_khong_chan_nham_anh_phat_giao(cap):
    assert MB.caption_blocked(cap, "bud", "bud") is None
    assert MB.caption_blocked(cap, "bud", "bud_ancient") is None


def test_fs_khong_bi_luat_bud():
    assert MB.caption_blocked("Egyptian lotus", "fs") is None


CC0 = "http://creativecommons.org/publicdomain/zero/1.0/"


@pytest.mark.parametrize("title,date", [
    ("Lotus 27.02.2022", ""),
    ("Lotusblüte 2019-06-14", ""),
    ("Lotus pond", "2016-07-01"),
    ("Lotus in bloom 1987", ""),
    ("Lotusfest im Stadtpark", ""),
    ("Ausstellung Lotus und Seerosen", ""),
    ("Lotus Festival opening", ""),
])
def test_archive_loai_anh_hien_dai_va_su_kien(title, date):
    doc = {"identifier": "x", "title": title, "subject": ["lotus"], "date": date, "licenseurl": CC0, "mediatype": "image"}
    assert hf_extmedia._archive(doc) is None


def test_archive_nhan_anh_cu_va_collection_bao_tang():
    old = {"identifier": "o", "title": "Lotus pond, Hue", "subject": ["lotus"], "date": "1905", "licenseurl": CC0,
           "mediatype": "image"}
    assert hf_extmedia._archive(old)["ref"] == "archive:o"
    cma = {"identifier": "c", "title": "Lotus scroll", "collection": ["clevelandart"], "date": "2017-01-01",
           "licenseurl": CC0, "mediatype": "image"}   # ngày số hoá của bảo tàng không loại
    assert hf_extmedia._archive(cma)["ref"] == "archive:c"


def test_fill_caps_them_tran_library_va_fits_chan():
    caps = M.fill_caps({"rebalance": {"caps": {"pexels": .4}}}, "bud")
    assert caps["library"] == RC.LIBRARY_CAP["bud"] and caps["pexels"] == .4
    assert M.fill_caps({"rebalance": {"caps": {"library": .3}}}, "bud")["library"] == .3   # trần đã ghi thắng
    R = M.Realiser.__new__(M.Realiser)
    R.S = S
    R.caps, R.total = caps, 100.0
    b = {"source": "public", "hold_s": 5.0}
    R.secs = {"library": RC.LIBRARY_CAP["bud"] * 100 - 5.0}
    assert R.fits(b, "library")
    R.secs["library"] += 1.0
    assert not R.fits(b, "library")


# ---------------- review #920 ----------------
@pytest.mark.parametrize("cap", [
    "Winged Atlas-Hercules",
    "Bird with Human Head, possibly Hermes",
    "Herakles wrestling the lion, Gandhara",
    "Atlas figure supporting a stupa base",
    "Bacchanalian scene with Dionysus",
    "Head of Apollo",
    "Athena, Gandhara",
    "Aphrodite relief",
])
def test_bud_chan_than_hy_lap_la_ma(cap):
    assert MB.caption_blocked(cap, "bud", "bud")
    assert MB.caption_blocked(cap, "bud", "bud_ancient")


@pytest.mark.parametrize("cap", [
    "Atlas of the Indian Empire",          # bản đồ: "Atlas" trơn không chặn
    "Historical atlas of South Asia, map of Magadha",
    "Seated Buddha, Gandhara",
])
def test_bud_khong_chan_atlas_ban_do(cap):
    assert MB.caption_blocked(cap, "bud", "bud") is None


def test_archive_xet_nam_trong_mo_ta_ngoai_collection_tuyen():
    rath = {"identifier": "rath4", "title": "Sacred chariot being assembled", "subject": ["Rath Yatra", "chariot"],
            "description": "Photograph, circa 1990s.", "licenseurl": CC0, "mediatype": "image"}
    assert hf_extmedia._archive(rath) is None
    old = {**rath, "identifier": "r1", "description": "Albumen print, circa 1890s."}
    assert hf_extmedia._archive(old)["ref"] == "archive:r1"
    cma = {**rath, "identifier": "c2", "collection": ["clevelandart"], "description": "Digitized 2014."}
    assert hf_extmedia._archive(cma)["ref"] == "archive:c2"   # mô tả của collection bảo tàng không xét
