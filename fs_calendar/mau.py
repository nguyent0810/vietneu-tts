"""Nguồn sự thật dùng chung cho Short FS: màu hợp theo ngũ hành, số đọc, ô lịch ngày tốt.

Bảng chép nguyên từ HANH_MAU của kênh (output/cl_staging/build_shorts_bu_1006.py, đọc bởi
output/cl_staging/grok/fs_mau_ngay.py cũ): mỗi hành = (màu bản mệnh, hành sinh ra mệnh, màu hành đó,
hành khắc mệnh, màu hành khắc). Màu hợp = màu bản mệnh + màu của hành sinh ra mệnh.
Chip trên hình, lời đọc, phụ đề và mô tả đều sinh từ `mau()`.

Ngày: day_data (hoangdao_daily) + ngaytot.VIEC theo trực. "Kỵ" = day_data["dan"] (Tam Nương, Nguyệt kỵ, Dương Công).
Mọi số đếm / danh sách ngày trong lời, tiêu đề, chip đều lấy từ cùng một danh sách ô.
"""
from __future__ import annotations

import datetime as dt

from . import hoangdao_daily as H
from . import ngaytot as N

HANH_MAU = {"Hỏa": ("đỏ, hồng, tím", "Mộc", "xanh lá", "Thủy", "đen, xanh nước biển"),
            "Thủy": ("đen, xanh nước biển", "Kim", "trắng, xám, bạc", "Thổ", "vàng, nâu đất"),
            "Mộc": ("xanh lá", "Thủy", "đen, xanh nước biển", "Kim", "trắng, xám"),
            "Thổ": ("vàng, nâu đất", "Hỏa", "đỏ, hồng, tím", "Mộc", "xanh lá"),
            "Kim": ("trắng, xám, bạc", "Thổ", "vàng, nâu đất", "Hỏa", "đỏ, hồng")}


def _split(s: str) -> list[str]:
    return [x.strip() for x in s.split(",") if x.strip()]


def cap(s: str) -> str:
    return s[0].upper() + s[1:]


def join_vi(items) -> str:
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " và " + items[-1]


def mau(h: str) -> dict:
    """Danh sách màu của hành h, đúng chữ trong HANH_MAU."""
    ban, sinh, smau, khac, kmau = HANH_MAU[h]
    d = {"hanh": h, "ban": _split(ban), "sinh": sinh, "sinh_mau": _split(smau), "khac": khac, "han": _split(kmau)}
    d["hop"] = d["ban"] + d["sinh_mau"]
    return d


def mau_chips(h: str) -> tuple[list[str], list[str]]:
    """(chip MÀU HỢP, chip HẠN CHẾ) cho hình, viết hoa chữ đầu, giữ nguyên tên màu của bảng."""
    m = mau(h)
    return [cap(c) for c in m["hop"]], [cap(c) for c in m["han"]]


def mau_script_lines(h: str, chi_ten: str) -> list[str]:
    """3 câu cuối (quan hệ sinh, màu hợp, hạn chế) sinh từ cùng danh sách với chip. chi_ten: vd 'Sửu'."""
    m = mau(h)
    cung = "cùng màu" if len(m["sinh_mau"]) == 1 else "cùng các màu"
    return [
        f"Theo ngũ hành truyền thống, {m['sinh']} sinh {h} và {h} hợp {h}.",
        f"Bản mệnh hợp nhất với các màu {join_vi(m['ban'])}, {cung} {join_vi(m['sinh_mau'])}.",
        f"Người tuổi {chi_ten} nên hạn chế màu {join_vi(m['han'])} vì {m['khac']} khắc {h}. Dừng hình lưu lại nhé.",
    ]


def menh_rows(h: str, year: int, nap_am_upper: str) -> list[tuple]:
    hop, han = mau_chips(h)
    m = mau(h)
    return [
        ("BẢN MỆNH", nap_am_upper, [year]),
        ("MÀU HỢP", "TƯƠNG SINH VÀ HỢP", hop),
        ("HẠN CHẾ", f"{m['khac'].upper()} KHẮC {h.upper()}", han),
    ]


def mau_mo_ta(h: str) -> str:
    """Câu mô tả (packaging) sinh từ cùng danh sách màu."""
    m = mau(h)
    return f"Mệnh {h} hợp màu {join_vi(m['hop'])}; nên hạn chế màu {join_vi(m['han'])}."


# ---------------------------------------------------------------- SỐ ĐỌC
_U = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def so_doc(n: int) -> str:
    assert 0 <= n < 100, n
    if n < 10:
        return _U[n]
    if n == 10:
        return "mười"
    if n < 20:
        u = n - 10
        return "mười " + ("lăm" if u == 5 else _U[u])
    t, u = divmod(n, 10)
    s = _U[t] + " mươi"
    if u == 0:
        return s
    return s + " " + ("mốt" if u == 1 else "lăm" if u == 5 else _U[u])


def ngay_doc(d: int, am: bool = False) -> str:
    """'mùng bốn' (âm lịch ≤ 10) hoặc 'ngày mười hai'. Dương lịch luôn 'ngày X'."""
    return f"mùng {so_doc(d)}" if (am and d <= 10) else f"ngày {so_doc(d)}"


def list_ngay_doc(days: list[int], am: bool = False) -> str:
    """'mùng bốn, 16 và 29' dạng chữ: giữ chữ 'ngày' ở phần tử đầu / cuối, bỏ ở giữa."""
    parts = [ngay_doc(d, am) for d in days]
    out = [w[5:] if (w.startswith("ngày ") and 0 < i < len(parts) - 1) else w for i, w in enumerate(parts)]
    return join_vi(out)


# ---------------------------------------------------------------- NGÀY
def viec_lon(f: dict) -> bool:
    """Việc lớn: hoàng đạo, không kỵ, VIEC[trực] có cưới hỏi / khai trương / làm nhà."""
    v = N.VIEC.get(f["truc"], [])
    return bool(f["is_hoang"] and not f["dan"] and any(x in v for x in ("cưới hỏi", "khai trương", "làm nhà")))


def khai_truong(f: dict) -> bool:
    """Khai trương: hoàng đạo, không kỵ, VIEC[trực] có 'khai trương'."""
    return bool(f["is_hoang"] and not f["dan"] and "khai trương" in N.VIEC.get(f["truc"], []))


def thuan_loi(f: dict) -> bool:
    """Hoàng đạo và không vướng kỵ (không Tam Nương, Nguyệt kỵ, Dương Công)."""
    return bool(f["is_hoang"] and not f["dan"])


def _range(a: dt.date, b: dt.date):
    d = a
    while d <= b:
        yield d
        d += dt.timedelta(days=1)


def month_cells(a: dt.date, b: dt.date, lunar_axis: bool = False, special=None) -> list[dict]:
    """Ô lịch. special=None -> bảng hoàng đạo (vàng / vàng góc đỏ / đỏ / trung tính);
    special=hàm(f)->bool -> chỉ tô vàng ngày thoả hàm, đỏ cho ngày có kỵ."""
    cells = []
    for d in _range(a, b):
        f = H.day_data(d)
        bad = bool(f["dan"])
        hd = f["is_hoang"]
        if special is None:
            ct = "gold-good" if hd and not bad else "gold-tn" if hd else "red-bad" if bad else "neutral-cell"
            sp = False
        else:
            sp = bool(special(f))
            ct = "gold-good" if sp else "red-bad" if bad else "neutral-cell"
        cells.append({
            "solar_day": f["ld"] if lunar_axis else d.day,
            "lunar_str": f"{d.day}/{d.month}" if lunar_axis else f"{f['ld']}/{f['lm']}",
            "dow_vi": f["dow_vi"],
            "cell_type": ct,
            "is_hoang": hd,
            "is_bad": bad,
            "is_special": sp,
            "truc": f["truc"],
            "dan": list(f["dan"]),
            "date": d.isoformat(),
        })
    if lunar_axis:
        assert [c["solar_day"] for c in cells] == list(range(1, len(cells) + 1)), "ngày âm không liên tục"
        for c in cells:
            f = H.day_data(dt.date.fromisoformat(c["date"]))
            assert f["lm"] == H.day_data(a)["lm"] and not f["leap"], f"{c['date']} lệch tháng âm"
    return cells


def counts(cells: list[dict]) -> dict:
    return {
        "hoang": sum(1 for c in cells if c["is_hoang"]),
        "thuan_loi": sum(1 for c in cells if c["is_hoang"] and not c["is_bad"]),
        "special": [c["solar_day"] for c in cells if c["is_special"]],
        "truc_special": sorted({c["truc"] for c in cells if c["is_special"]}),
    }


def truc_cau(trucs: list[str]) -> str:
    if len(trucs) == 1:
        return f"đều trực {trucs[0]}"
    return "thuộc trực " + " hoặc trực ".join(trucs)


LEGEND_HD = "Vàng: hoàng đạo thuận lợi · Góc đỏ: hoàng đạo vướng kỵ · Đỏ: ngày kỵ"


def menh_fields(h: str, year: int, can_chi: str, chi_ten: str, year_words: str, nap_am: str, nap_mo_ta: str) -> dict:
    """rows + script + display_script của một short 'sinh năm X mệnh gì, hợp màu gì?'. Màu sinh từ HANH_MAU."""
    l1 = f"Tuổi {can_chi},"
    l2_noi = f"sinh năm {year_words} thuộc mệnh {nap_am}, {nap_mo_ta}."
    l2_hien = f"sinh năm {year} thuộc mệnh {nap_am}, {nap_mo_ta}."
    rest = mau_script_lines(h, chi_ten)
    return {
        "rows": menh_rows(h, year, nap_am.upper()),
        "script": [l1, l2_noi] + rest,
        "display_script": [l1, l2_hien] + rest,
        "hanh": h,
    }
