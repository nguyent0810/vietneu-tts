"""FS Short mùa Tết Đinh Mùi: 18 bài tra cứu 10–16 s + 1 bài thử `_donglo` 30–40 s, đăng 17/01 → 04/02/2027 (02:00 UTC = 09:00 VN).

Giữ NGUYÊN khuôn thắng (câu 1 = năm + chìa khoá + vấn đề, câu 2 = "Dừng hình, tìm ... rồi lưu lại nhé", bảng tự dò, khung cuối đứng),
chỉ đổi CHÌA KHOÁ sang Tết: màu mặc Tết theo năm sinh (nạp âm -> hành), ngày/giờ hoàng đạo cuối Chạp, giờ cúng ông Táo,
nhập trạch + khai trương đầu năm, tuổi hợp ngày, Chạp thiếu (giao thừa đêm 5/2). KHÔNG làm Tam Tai / Kim Lâu / Thái Tuế /
Hoang Ốc / "tuổi nào nên tránh".

Mọi ngày, can chi, nạp âm, giờ hoàng đạo, ngày hoàng đạo sinh bằng code `fs_calendar` (amlich, canchi, hoangdao_daily); không vnlunar.

    .venv/bin/python builders/short/build_fs_tet_0117.py --plan-only        # kiểm code + lint + ghi plan/packaging
    .venv/bin/python builders/short/build_fs_tet_0117.py --render [--only id,id]   # + render tuần tự, chép ra output/cl_staging/fs/out/
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GROK = ROOT / "output" / "cl_staging" / "grok"
sys.path[:0] = [str(GROK), str(ROOT), str(ROOT / "output" / "cl_staging" / "long"), str(ROOT / "tools")]

from PIL import Image, ImageChops, ImageStat  # noqa: E402

from fs_calendar import amlich as A  # noqa: E402
from fs_calendar import canchi as K  # noqa: E402
from fs_calendar import hoangdao_daily as H  # noqa: E402
import build_fs_dot3_1123 as B  # noqa: E402  (khuôn HTML + render_one đã chạy ở dot3..dot6)
import fs_mau_ngay as FMN  # noqa: E402

FS = ROOT / "output" / "cl_staging" / "fs"
OUT = FS / "out"
PKG = FS / "packaging"
PLAN_FILE = FS / "plan_fs_tet_0117.json"
BATCH = "fs_tet_0117"
SLOT = "02:00"  # UTC = 09:00 VN (PO 12/12/2026)
RENDER_DIR = GROK / "render_fs_tet"
RENDER_DIR.mkdir(parents=True, exist_ok=True)
B.RENDER_DIR = RENDER_DIR
B.ROOT_RENDER_DIR = RENDER_DIR
B.PLAN_FILE = PLAN_FILE
B.BATCH = BATCH

WIN0, WIN1 = dt.date(2027, 1, 17), dt.date(2027, 2, 5)
TET = dt.date(2027, 2, 6)
TAO = dt.date(2027, 1, 30)
D = dt.date
CTA2 = "Dừng hình, tìm {x} rồi lưu lại nhé."
SUB_NAM = "DỪNG HÌNH TÌM NĂM SINH CỦA BẠN"
SUB_NGAY = "DỪNG HÌNH TÌM NGÀY CỦA BẠN"
SUB_GIO = "DỪNG HÌNH TÌM GIỜ CỦA BẠN"
SUB_TUOI = "DỪNG HÌNH TÌM TUỔI CỦA BẠN"
TETFOOT = "Kiến thức truyền thống để tham khảo"


# ------------------------------------------------------------------ số liệu bằng code
def fact(d: dt.date) -> dict:
    return H.day_data(d)


def so(n: int) -> str:
    return FMN.so_doc(n)


def say_date(d: dt.date) -> str:
    return f"ngày {so(d.day)} tháng {so(d.month)}"


def dd(d: dt.date) -> str:
    return f"{d.day}/{d.month}"


def hoang_clean(a: dt.date, b: dt.date) -> list[dt.date]:
    out, d = [], a
    while d <= b:
        f = fact(d)
        if f["is_hoang"] and not f["dan"]:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def gio_rows(d: dt.date) -> list[dict]:
    """Giờ hoàng đạo của ngày d: chi + khung giờ (Tý 23–1, Sửu 1–3 ...), theo bảng `gio_indices` của hoangdao_daily."""
    f = fact(d)
    rows = []
    for i in f["gio_indices"]:
        rows.append({"chi": K.CHI[i], "a": (2 * i - 1) % 24, "b": (2 * i + 1) % 24})
    assert [r["chi"] for r in rows] == f["gio_hoang_dao"], (d, rows, f["gio_hoang_dao"])
    return rows


def hop_chi(d: dt.date) -> dict:
    f = fact(d)
    tam, luc = list(f["tam_hop"]), f["luc_hop"]
    grid = {g["chi"] for g in f["zodiac_grid"] if g["cls"] == "hop"}
    assert grid == set(tam) | {luc}, (d, grid, tam, luc)
    order = {c: i for i, c in enumerate(K.CHI)}
    return {"chi": sorted(grid, key=order.get), "tam": tam, "luc": luc, "ngay": f["chi_ngay"]}


def years_of(chis: list[str], lo=1962, hi=2009) -> list[int]:
    return [y for y in range(lo, hi + 1) if K.can_chi(y)[1] in chis]


def hanh_years(h: str, lo=1950, hi=2010) -> list[int]:
    """Năm sinh có nạp âm hành h. Nạp âm đi theo cặp (năm chẵn từ 1950 + năm kế): cặp có năm ĐẦU trong [lo, hi] thì lấy đủ cả hai năm."""
    out = []
    for y in range(lo, hi + 1, 2):
        assert (y - 1950) % 2 == 0 and K.nap_am(y) == K.nap_am(y + 1), y
        if K.hanh(K.nap_am(y)) == h:
            out += [y, y + 1]
    return out


def code_proof() -> list[str]:
    """Đối chiếu mốc ngày bằng code; in thành các dòng báo cáo. Sai là dừng."""
    L = []
    t = A.solar2lunar(6, 2, 2027)
    assert t[:3] == (1, 1, 2027) and t[3] == 0, t
    L.append(f"amlich.solar2lunar(6,2,2027) = {t}  -> mùng 1 tháng Giêng Đinh Mùi")
    t = A.solar2lunar(30, 1, 2027)
    assert t[:3] == (23, 12, 2026), t
    L.append(f"amlich.solar2lunar(30,1,2027) = {t}  -> 23 tháng Chạp Bính Ngọ (ông Công ông Táo)")
    t = A.solar2lunar(5, 2, 2027)
    assert t[:3] == (29, 12, 2026), t
    L.append(f"amlich.solar2lunar(5,2,2027) = {t}  -> 29 tháng Chạp = ngày cuối năm (Chạp thiếu, KHÔNG có 30)")
    assert A.lunar2solar(1, 1, 2027, 0)[:3] == (6, 2, 2027) or tuple(A.lunar2solar(1, 1, 2027, 0))[:3] == (6, 2, 2027)
    L.append(f"amlich.lunar2solar(1,1,2027,0) = {tuple(A.lunar2solar(1, 1, 2027, 0))}")
    for d in (TAO, D(2027, 2, 5), TET):
        f = fact(d)
        L.append(f"hoangdao_daily {d}: {f['am_str']} âm, {f['can_chi_ngay']}, trực {f['truc']}, {f['hoang_hac_str']}, "
                 f"kỵ={f['dan']}, giờ={f['gio_display']}")
    assert (K.can_chi(2027), K.nap_am(2027), K.hanh(K.nap_am(2027))) == (("Đinh", "Mùi"), "Thiên Hà Thủy", "Thủy")
    L.append(f"canchi: 2027 = {K.can_chi(2027)} {K.nap_am(2027)} hành {K.hanh(K.nap_am(2027))}")
    return L


# ------------------------------------------------------------------ dựng bài
_ITEMS: list[dict] = []


def _themes():
    return ["navy", "red", "amber", "jade", "ivory"]


def base(rid, day, style, theme, lane, **kw):
    i = len(_ITEMS)
    item = B._base(rid, day.isoformat(), SLOT, style, theme, lane, i, **kw)
    item["format_test"] = kw.get("format_test", "khuon1")
    item.setdefault("subfoot_text", SUB_NGAY)
    item["batch_id"] = BATCH
    item["hold"] = True  # Lead nhả sau khi duyệt
    item["hypothesis"] = kw.get("hypothesis", "tet_key_swap_16s_lookup")
    item["tet_key"] = kw.get("tet_key", "")
    _ITEMS.append(item)
    return item


def gio_item(rid, day, d0, title, q, theme, key, kicker, foot_day):
    rows = gio_rows(d0)
    items = [{"text": f"{r['chi']} · {r['a']}–{r['b']}h", "sub": f"giờ hoàng đạo ngày {dd(d0)}"} for r in rows]
    return base(rid, day, "list_build", theme, "lich", tet_key=key,
                kicker=kicker, title=title, title_main="GIỜ HOÀNG ĐẠO", title_gold=foot_day,
                items=items, subfoot_text=SUB_GIO,
                script=[q, CTA2.format(x="giờ")], display_script=[q, CTA2.format(x="giờ")])


def wheel_item(rid, day, d0, title, q, theme, key, kicker, gold):
    h = hop_chi(d0)
    ys = years_of(h["chi"])
    assert 8 <= len(ys) <= 13, (rid, len(ys))
    ch = ", ".join(h["chi"])
    return base(rid, day, "wheel", theme, "tuoi", tet_key=key, format_test="khuon3",
                kicker=kicker, title=title, title_main=f"NGÀY {dd(d0)} · NGÀY {h['ngay'].upper()}", title_gold=gold,
                target=h["ngay"], also=h["chi"], years=ys, subfoot_text=SUB_TUOI,
                script=[q, CTA2.format(x="tuổi")], display_script=[q, CTA2.format(x="tuổi")],
                hop_chi=h["chi"], hop_ghi=f"tam hợp {', '.join(h['tam'])}; lục hợp {h['luc']}", _ch=ch)


def mau_item(rid, day, h, theme, i_title):
    ys = hanh_years(h)
    hop, _han = FMN.mau_chips(h)
    q = f"Tết Đinh Mùi, mệnh {h} mặc màu gì?"
    rows = [(f"MỆNH {h.upper()}", "NĂM SINH · NẠP ÂM", [str(y) for y in ys]), ("MÀU HỢP", "MẶC ĐÓN TẾT", hop)]
    html = f'<span class="l s">TẾT ĐINH MÙI 2027</span><span class="l gold">MỆNH {h.upper()} MẶC MÀU GÌ</span>'
    return base(rid, day, "ledger", theme, "nam_sinh_menh", tet_key="mau_tet", hanh=h,
                chip="MÀU ĐÓN TẾT · THAM KHẢO", title=i_title, title_html=html, rows=rows,
                subfoot_text=SUB_NAM, nam_sinh=ys,
                script=[q, CTA2.format(x="năm sinh của bạn")], display_script=[q, CTA2.format(x="năm sinh của bạn")])


def card(d: dt.date, head: str) -> dict:
    f = fact(d)
    return {"head": head, "day": str(d.day), "wd": f["dow_vi"].upper(), "lun": f"{f['ld']}/{f['lm']} ÂM",
            "tag": f"TRỰC {f['truc'].upper()} · {f['hoang_hac_str']}"}


def build_all() -> list[dict]:
    _ITEMS.clear()
    T = _themes()
    # 17/01  màu mệnh Kim
    mau_item("fs_tet_0117", D(2027, 1, 17), "Kim", "navy", "Tết Đinh Mùi, mệnh Kim mặc màu gì?")
    # 18/01  hoàng đạo không kỵ cuối Chạp (từ 20/1 đến 5/2)
    days = hoang_clean(D(2027, 1, 20), D(2027, 2, 5))
    assert len(days) == 6, days
    items = [{"text": dd(d), "sub": f"{fact(d)['ld']}/{fact(d)['lm']} âm · trực {fact(d)['truc']}"} for d in days]
    q = "Cuối năm Bính Ngọ, ngày nào hoàng đạo không kỵ?"
    base("fs_tet_0118", D(2027, 1, 18), "list_build", "jade", "lich", tet_key="hoang_dao_chap",
         kicker="CUỐI THÁNG CHẠP · THAM KHẢO", title=f"Cuối Chạp: {len(days)} ngày hoàng đạo không kỵ",
         title_main="NGÀY HOÀNG ĐẠO", title_gold="KHÔNG KỴ · CUỐI CHẠP", items=items, subfoot_text=SUB_NGAY,
         script=[q, CTA2.format(x="ngày")], display_script=[q, CTA2.format(x="ngày")])
    # 19/01  màu Mộc
    mau_item("fs_tet_0119", D(2027, 1, 19), "Mộc", "amber", "Tết Đinh Mùi, mệnh Mộc mặc màu gì?")
    # 20/01  giờ nhập trạch 1/2
    d0 = D(2027, 2, 1)
    assert "nhập trạch" in fact(d0)["viec_hop"] and fact(d0)["is_hoang"] and not fact(d0)["dan"]
    gio_item("fs_tet_0120", D(2027, 1, 20), d0, "Nhập trạch ngày 1/2: giờ nào hoàng đạo?",
             f"Dọn về nhà mới {say_date(d0)}, giờ nào hoàng đạo?", "red", "nhap_trach_gio",
             "NHẬP TRẠCH CUỐI NĂM · THAM KHẢO", "NGÀY 1/2 · 25 CHẠP")
    # 21/01  màu Thủy
    mau_item("fs_tet_0121", D(2027, 1, 21), "Thủy", "ivory", "Tết Đinh Mùi, mệnh Thủy mặc màu gì?")
    # 22/01  ngày hoàng đạo mùng 1–10
    days = hoang_clean(D(2027, 2, 6), D(2027, 2, 15))
    assert len(days) == 5, days
    items = [{"text": dd(d), "sub": f"mùng {fact(d)['ld']} · trực {fact(d)['truc']}"} for d in days]
    q = "Mùng một đến mùng mười, ngày nào hoàng đạo không kỵ?"
    base("fs_tet_0122", D(2027, 1, 22), "list_build", "navy", "lich", tet_key="hoang_dao_mung1_10",
         kicker="MÙNG 1–10 TẾT · THAM KHẢO", title=f"Mùng 1–10 Tết 2027: {len(days)} ngày hoàng đạo",
         title_main="NGÀY HOÀNG ĐẠO", title_gold="MÙNG 1 → MÙNG 10", items=items, subfoot_text=SUB_NGAY,
         script=[q, CTA2.format(x="ngày")], display_script=[q, CTA2.format(x="ngày")])
    # 23/01  màu Hỏa
    mau_item("fs_tet_0123", D(2027, 1, 23), "Hỏa", "red", "Tết Đinh Mùi, mệnh Hỏa mặc màu gì?")
    # 24/01  khai trương gần Tết
    kt = [d for d in (D(2027, 1, 17) + dt.timedelta(n) for n in range(0, 30)) if FMN.khai_truong(fact(d))]
    assert kt == [D(2027, 2, 1), D(2027, 2, 14)], kt
    cards = [card(kt[0], "TRƯỚC TẾT · 25 CHẠP"), card(kt[1], "SAU TẾT · MÙNG 9")]
    q = "Khai trương gần Tết Đinh Mùi, ngày nào hợp?"
    base("fs_tet_0124", D(2027, 1, 24), "calendar", "amber", "lich", tet_key="khai_truong",
         kicker="KHAI TRƯƠNG · THAM KHẢO", title="Khai trương gần Tết 2027: ngày 1/2 và 14/2",
         title_main=cards[0]["head"], title_gold=cards[1]["head"], pages=cards, subfoot_text=SUB_NGAY,
         script=[q, CTA2.format(x="ngày")], display_script=[q, CTA2.format(x="ngày")])
    # 25/01  màu Thổ
    mau_item("fs_tet_0125", D(2027, 1, 25), "Thổ", "jade", "Tết Đinh Mùi, mệnh Thổ mặc màu gì?")
    # 26/01  tuổi hợp ngày 1/2
    wheel_item("fs_tet_0126", D(2027, 1, 26), D(2027, 2, 1), "Dọn nhà ngày 1/2, hợp những tuổi nào?",
               f"Nhập trạch {say_date(D(2027, 2, 1))}, tuổi nào hợp ngày?", "navy", "tuoi_hop_nhap_trach",
               "TUỔI HỢP NGÀY · THAM KHẢO", "TAM HỢP · LỤC HỢP")
    # 27/01  tuổi hợp ngày ông Táo
    wheel_item("fs_tet_0127", D(2027, 1, 27), TAO, "Ngày ông Táo 30/1 hợp với tuổi nào?",
               f"Cúng ông Công ông Táo {say_date(TAO)}, tuổi nào hợp ngày?", "ivory", "tuoi_hop_tao",
               "TUỔI HỢP NGÀY · THAM KHẢO", "TAM HỢP · LỤC HỢP")
    # 28/01  giờ cúng Táo
    gio_item("fs_tet_0128", D(2027, 1, 28), TAO, "Cúng ông Táo 30/1 giờ nào hoàng đạo?",
             f"Cúng ông Công ông Táo {say_date(TAO)}, giờ nào hoàng đạo?", "amber", "gio_cung_tao",
             "23 THÁNG CHẠP · THAM KHẢO", "ÔNG CÔNG ÔNG TÁO 30/1")
    # 29/01  tuổi hợp mùng 1
    wheel_item("fs_tet_0129", D(2027, 1, 29), TET, "Mùng 1 Tết 6/2 hợp những tuổi nào?",
               f"Mùng một Tết Đinh Mùi, tuổi nào hợp ngày?", "red", "tuoi_hop_mung1",
               "MÙNG 1 TẾT · THAM KHẢO", "TAM HỢP · LỤC HỢP")
    # 30/01  sáu ngày cuối năm
    days = [D(2027, 1, 31) + dt.timedelta(n) for n in range(6)]
    assert days[-1] == D(2027, 2, 5)
    items = [{"text": dd(d), "sub": f"{fact(d)['ld']}/{fact(d)['lm']} âm · trực {fact(d)['truc']} · {fact(d)['hoang_hac_str'].lower()}"}
             for d in days]
    q = "Sáu ngày cuối năm Bính Ngọ, ngày nào hoàng đạo?"
    base("fs_tet_0130", D(2027, 1, 30), "list_build", "jade", "lich", tet_key="sau_ngay_cuoi_nam",
         kicker="SÁU NGÀY CUỐI NĂM · THAM KHẢO", title="31/1 đến 5/2: ngày nào hoàng đạo?",
         title_main="31/1 → 5/2", title_gold="HOÀNG ĐẠO HAY HẮC ĐẠO", items=items, subfoot_text=SUB_NGAY,
         script=[q, CTA2.format(x="ngày")], display_script=[q, CTA2.format(x="ngày")])
    # 31/01  giờ khai trương mùng 9
    d0 = D(2027, 2, 14)
    assert FMN.khai_truong(fact(d0))
    gio_item("fs_tet_0131", D(2027, 1, 31), d0, "Giờ khai trương mùng 9 Tết 14/2",
             f"Khai trương mùng chín Tết Đinh Mùi, giờ nào hoàng đạo?", "navy", "gio_khai_truong",
             "KHAI TRƯƠNG MÙNG 9 · THAM KHẢO", "MÙNG 9 · 14/2")
    # 01/02  tuổi hợp mùng 9
    wheel_item("fs_tet_0201", D(2027, 2, 1), D(2027, 2, 14), "Mở hàng mùng 9 Tết, tuổi nào hợp?",
               "Khai trương mùng chín Tết Đinh Mùi, tuổi nào hợp ngày?", "amber", "tuoi_hop_khai_truong",
               "TUỔI HỢP NGÀY · THAM KHẢO", "TAM HỢP · LỤC HỢP")
    # 02/02  tuổi hợp ngày cuối năm 5/2
    wheel_item("fs_tet_0202", D(2027, 2, 2), D(2027, 2, 5), "Đêm giao thừa 5/2 hợp những tuổi nào?",
               f"Giao thừa {say_date(D(2027, 2, 5))}, tuổi nào hợp ngày?", "jade", "tuoi_hop_giao_thua",
               "NGÀY CUỐI NĂM · THAM KHẢO", "TAM HỢP · LỤC HỢP")
    # 03/02  Chạp thiếu
    assert A.solar2lunar(5, 2, 2027)[:2] == (29, 12) and A.solar2lunar(6, 2, 2027)[:2] == (1, 1)
    cards = [card(D(2027, 2, 5), "29 CHẠP · CUỐI NĂM"), card(TET, "MÙNG 1 TẾT")]
    q = "Tết Đinh Mùi, tháng Chạp có ngày ba mươi không?"
    base("fs_tet_0203", D(2027, 2, 3), "calendar", "red", "lich", tet_key="chap_thieu",
         kicker="HAI NGÀY GIÁP TẾT · THAM KHẢO", title="Tết 2027 không có ngày 30, giao thừa 5/2",
         title_main=cards[0]["head"], title_gold=cards[1]["head"], pages=cards, subfoot_text=SUB_NGAY,
         script=[q, "Dừng hình, tìm hai ngày giáp Tết rồi lưu lại nhé."],
         display_script=[q, "Dừng hình, tìm hai ngày giáp Tết rồi lưu lại nhé."])
    # 04/02  bài thử 30–40 s
    trial()
    return list(_ITEMS)


TRIAL_LINES = [
    "Đêm giao thừa Tết Đinh Mùi rơi vào ngày năm tháng hai, bạn có đang băn khoăn chuyện canh giờ không?",
    "Nhưng đừng lo, chỉ cần nhớ ba mốc giờ người xưa coi trọng.",
    "Nhịp nửa đêm là giờ Tý, từ hai mươi ba giờ đến một giờ, lúc đón giao thừa.",
    "Nhịp sương sớm là giờ Dần, từ ba đến năm giờ sáng mùng một.",
    "Nhịp nắng mai là giờ Thìn, từ bảy đến chín giờ sáng mùng một, lúc mở cửa xuất hành.",
    "Dù thức đêm hay dậy sớm, bạn cứ giữ lòng nhẹ nhàng, ấm cúng bên gia đình.",
    "Kiến thức truyền thống, để tham khảo.",
]
TRIAL_SHOWN = [x for x in TRIAL_LINES]
TRIAL_SHOWN[0] = "Đêm giao thừa Tết Đinh Mùi rơi vào ngày 5 tháng 2, bạn có đang băn khoăn chuyện canh giờ không?"
TRIAL_SHOWN[2] = "Nhịp nửa đêm là giờ Tý, từ 23 giờ đến 1 giờ, lúc đón giao thừa."
TRIAL_SHOWN[3] = "Nhịp sương sớm là giờ Dần, từ 3 đến 5 giờ sáng mùng một."
TRIAL_SHOWN[4] = "Nhịp nắng mai là giờ Thìn, từ 7 đến 9 giờ sáng mùng một, lúc mở cửa xuất hành."


def trial():
    g1, g2 = gio_rows(D(2027, 2, 5)), gio_rows(TET)
    ty = next(r for r in g1 if r["chi"] == "Tý")
    dan = next(r for r in g2 if r["chi"] == "Dần")
    thin = next(r for r in g2 if r["chi"] == "Thìn")
    assert not fact(TET)["gio_hoang_dao"].count("Tý"), "06/02 có Tý hoàng đạo? đổi lời"
    assert (ty["a"], ty["b"], dan["a"], dan["b"], thin["a"], thin["b"]) == (23, 1, 3, 5, 7, 9)
    miles = [
        {"n": "NHỊP NỬA ĐÊM", "t": "23h – 1h", "c": "giờ Tý · khoảnh khắc giao thừa", "i": 2},
        {"n": "NHỊP SƯƠNG SỚM", "t": "3h – 5h", "c": "giờ Dần · hoàng đạo ngày 6/2", "i": 3},
        {"n": "NHỊP NẮNG MAI", "t": "7h – 9h", "c": "giờ Thìn · hoàng đạo ngày 6/2", "i": 4},
    ]
    base("fs_tet_0204_donglo", D(2027, 2, 4), "trial_miles", "navy", "lich", tet_key="giao_thua_3_moc",
         format_test="donglo_30_40", kicker="ĐÊM GIAO THỪA 5/2 · THAM KHẢO",
         title="Đêm giao thừa 2027: 3 mốc giờ người xưa coi trọng",
         title_main="ĐÊM GIAO THỪA ĐINH MÙI", title_gold="3 MỐC GIỜ NGƯỜI XƯA COI TRỌNG", miles=miles,
         subfoot_text="LƯU LẠI ĐỂ XEM LẠI",
         script=TRIAL_LINES, display_script=TRIAL_SHOWN,
         audio_profile="short_v2", duration_band=[30, 40], hook_type="reassure_turn",
         narrative_structure="key_situation_dung_lo_3_moc_calm_close", hypothesis="donglo_3_moc_30_40s")


def build_trial_html(t: dict, dur: float, segs: list[dict]) -> str:
    cards = []
    for k, m in enumerate(t["miles"]):
        cards.append(
            f'<div class="ms" id="ms{k}"><div class="mn">{m["n"]}</div><div class="mt">{m["t"]}</div>'
            f'<div class="mc">{m["c"]}</div></div>')
    css = """
    #miles { position: absolute; left: 50px; top: 400px; width: 980px; display: flex; flex-direction: column; gap: 30px; z-index: 5; }
    .ms { background: rgba(8,12,24,.78); border: 3px solid #e7c56a; border-radius: 26px; padding: 26px 30px; text-align: center; opacity: .32; }
    .mn { font-size: 34px; font-weight: 800; color: #fde68a; letter-spacing: .08em; }
    .mt { font-size: 112px; font-weight: 900; color: #fff7cc; line-height: 1.05; margin: 8px 0; }
    .mc { font-size: 34px; font-weight: 700; color: #e2e8f0; }
    """
    html = B._shell(t, dur, segs, css, f'<div id="miles">{"".join(cards)}</div>')
    # sáng từng thẻ đúng lúc lời đọc tới mốc đó (tween cùng timeline, tua được, khung cuối sáng cả ba)
    js = ["<script>(function(){ const tl = window.__timelines.main;"]
    for k, m in enumerate(t["miles"]):
        start = max(0.0, segs[m["i"]]["start"] - 0.1)
        js.append(f'tl.to("#ms{k}", {{ opacity: 1, duration: 0.45, ease: "power2.out" }}, {start:.2f});')
    js.append("})();</script>")
    return html.replace("</body>", "".join(js) + "</body>")


B.HTML_BUILDERS["trial_miles"] = build_trial_html


def _ledger(t, dur, segs):
    html = B.build_yeartable_custom(t, dur, segs)
    # 19/12: nhãn chi 4–5 chữ (THÂN, TUẤT) làm cột năm sinh hẹp lại, 3 ô năm 84px tràn 27px -> hạ cỡ chữ ô năm.
    rows = t.get("rows") or []
    if rows and isinstance(rows[0], (list, tuple)) and len(str(rows[0][0])) >= 4:   # nhãn hàng năm sinh
        assert "</style>" in html
        html = html.replace("</style>", ".years:not(.txt):not(.col4) .y { font-size: 70px !important; }\n</style>", 1)
    return html.replace("DỪNG HÌNH TÌM NĂM SINH CỦA BẠN", t.get("subfoot_text") or SUB_NAM)


B.HTML_BUILDERS["ledger"] = _ledger
B.HTML_BUILDERS["yeartable"] = _ledger


def _wheel(t, dur, segs):
    """Bảng năm sinh dưới vòng chi lên sớm hơn + chip nhỏ hơn để 12 năm sinh (3 hàng) không đè dòng 'dừng hình'."""
    html = B.build_wheel(t, dur, segs)
    a1 = "#yearrow { position: absolute; left: 50px; top: 1160px;"
    a2 = ".chip { font-size: 52px; font-weight: 900; padding: 6px 16px;"
    assert a1 in html and a2 in html
    return html.replace(a1, "#yearrow { position: absolute; left: 50px; top: 1132px;").replace(
        a2, ".chip { font-size: 46px; font-weight: 900; padding: 4px 12px;")


B.HTML_BUILDERS["wheel"] = _wheel


# ------------------------------------------------------------------ cổng / lint
def lint(plan: list[dict]) -> list[str]:
    import hf_novelty as nv
    from audio_script_rules import comma_ending, markup_leaks
    from library.tools.lib import enforce_lane

    msgs, errs = [], []
    nv.corpus.cache_clear()
    _items, generic = nv.corpus("fs")
    uploaded = json.loads((FS / "uploaded.json").read_text(encoding="utf-8"))
    taken = {}
    import glob
    for f in sorted(glob.glob(str(FS / "plan_*.json"))):
        if Path(f) == PLAN_FILE:
            continue
        try:
            data = json.loads(Path(f).read_text(encoding="utf-8"))
        except Exception:
            continue
        for r in data if isinstance(data, list) else []:
            if isinstance(r, dict) and r.get("id"):
                taken[(r.get("day"), r.get("slot"))] = r["id"]
    BAN = ("tam tai", "kim lâu", "thái tuế", "hoang ốc", "tuổi nào nên tránh", "nên tránh", "tuổi lợn", "tuổi dê",
           "tuổi mèo", "phát tài", "giàu", "tai ương", "hậu họa")
    seen, titles = set(), []
    for it in plan:
        rid = it["id"]
        key = (it["day"], it["slot"])
        if key in seen:
            errs.append(f"{rid}: trùng khung trong lô {key}")
        seen.add(key)
        if key in taken:
            errs.append(f"{rid}: khung {key} đã có {taken[key]}")
        if rid in uploaded:
            errs.append(f"{rid}: id đã đăng")
        if not (WIN0.isoformat() <= it["day"] <= WIN1.isoformat()):
            errs.append(f"{rid}: ngoài cửa sổ {it['day']}")
        enforce_lane("fs", it["lane"])
        if len(it["title"]) > 56:
            errs.append(f"{rid}: tiêu đề dài {len(it['title'])}")
        dups = [(k, t) for k, t in nv.duplicates("fs", it["title"]) if f"plan:{rid}" != k]
        dups = [(k, t) for k, t in dups if BATCH not in k and "fs_tet_" not in k]
        if dups:
            msgs.append(f"CB trùng chủ đề {rid} '{it['title']}' ~ {dups[0][0]} '{dups[0][1]}'")
        for p in titles:
            if nv.similar(it["title"], p, generic) and not (it.get("hanh") or "mau_tet" == it.get("tet_key")):
                msgs.append(f"CB tiêu đề gần nhau trong lô: '{it['title']}' ~ '{p}'")
        titles.append(it["title"])
        blob = " ".join(it["script"] + [it["title"]]).lower()
        for b in BAN:
            if b in blob:
                errs.append(f"{rid}: cụm cấm '{b}'")
        for n, line in enumerate(it["script"]):
            chis = [c for c in K.CHI if c in line.replace(",", " ").replace(".", " ").split()]
            if len(chis) > 3:
                errs.append(f"{rid} câu {n + 1}: {len(chis)} tên chi")
            if comma_ending(line):
                errs.append(f"{rid} câu {n + 1}: kết bằng phẩy")
        if markup_leaks(it["script"]):
            errs.append(f"{rid}: markup lọt vào lời")
        if len(it["script"]) != len(it["display_script"]):
            errs.append(f"{rid}: script/display_script lệch số câu")
        if it["format_test"] != "donglo_30_40":
            assert it["audio_profile"] == "short_win_9_18" and it["duration_band"] == [10, 16], rid
            if not it["script"][1].startswith("Dừng hình, tìm"):
                errs.append(f"{rid}: câu 2 không theo khuôn 'Dừng hình, tìm ... rồi lưu lại nhé'")
        else:
            if "Nhưng đừng lo" not in it["script"][1]:
                errs.append(f"{rid}: thiếu 'Nhưng đừng lo' ở câu 2")
    # mẫu cùng style+theme 3 bài liền
    for i in range(len(plan) - 2):
        a, b, c = plan[i:i + 3]
        if a["style"] == b["style"] == c["style"] and a["theme"] == b["theme"] == c["theme"]:
            errs.append(f"3 bài liền cùng style+theme {a['id']} {b['id']} {c['id']}")
    if len([1 for p in plan if p["format_test"] == "donglo_30_40"]) != 1:
        errs.append("phải có đúng 1 bài _donglo")
    if errs:
        raise SystemExit("LINT LỖI:\n" + "\n".join(errs))
    msgs.append(f"LINT: PASS {len(plan)} bài, {len({p['style'] for p in plan})} khuôn hình, "
                f"{len({p['theme'] for p in plan})} nền, cửa sổ {plan[0]['day']} → {plan[-1]['day']}")
    return msgs


def write_packaging(plan: list[dict]) -> None:
    PKG.mkdir(parents=True, exist_ok=True)
    for it in plan:
        insight = f"{it['title']}. Bảng tra cứu phong thủy theo truyền thống, để tham khảo."
        if it.get("hanh"):
            insight += " " + FMN.mau_mo_ta(it["hanh"])
        if it.get("hop_ghi"):
            insight += f" Ngày {it['target']}: {it['hop_ghi']}."
        trial_ = it["format_test"] == "donglo_30_40"
        pkg = {
            "insight": insight,
            "hashtags": ["#Shorts", "#phongthuy", "#tuvi", "#tet2027", "#dinhmui2027"],
            "tags": ["phong thuy", "tu vi", "tet 2027", "dinh mui 2027", "gio hoang dao", "ngay tot"],
            "tags_vi": ["phong thủy", "tử vi", "Tết 2027", "Đinh Mùi 2027", "giờ hoàng đạo", "ngày tốt"],
            "cta": ("Bạn định đón giao thừa lúc nào? Để lại một dòng bình luận nhé." if trial_
                    else "Bạn sinh năm nào? Dừng hình tra cứu và để lại bình luận nhé."),
            "format_test": it["format_test"],
            "audio_profile": it["audio_profile"],
            "duration_band": it["duration_band"],
            "device": it["style"],
            "theme": it["theme"],
            "tet_key": it["tet_key"],
        }
        f = PKG / f"{it['id']}.json"
        if f.exists():  # giữ cờ hold Lead đặt tay ở sidecar (upload_fs đọc cả sidecar)
            old = json.loads(f.read_text(encoding="utf-8"))
            if "hold" in old:
                pkg["hold"] = old["hold"]
        f.write_text(json.dumps(pkg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ render
def render_trial(item: dict) -> None:
    """Bản 30–40 s của B.render_one (cùng TTS, QA tràn chữ + tương phản, hyperframes, trộn nhạc -20 dB, khung cuối tĩnh)."""
    rid = item["id"]
    meta_file, mp4 = RENDER_DIR / f"{rid}.render.json", RENDER_DIR / f"{rid}.mp4"
    if mp4.exists() and meta_file.exists():
        print(f"[{rid}] đã có mp4 + meta, bỏ qua", flush=True)
        return
    txt, wav = RENDER_DIR / f"{rid}.txt", RENDER_DIR / f"{rid}.wav"
    txt.write_text("\n".join(item["script"]) + "\n", encoding="utf-8")
    if not wav.exists():
        assert B.R.render_tts(txt, wav, item["script"], voice="Sơn"), f"TTS lỗi {rid}"
    raw = json.loads(wav.with_suffix(".json").read_text(encoding="utf-8"))["segments"]
    last_end = raw[-1]["end"]
    final_dur = round(last_end + 3.2, 2)
    assert 30.0 <= final_dur <= 40.0, f"{rid} dài {final_dur}s ngoài 30–40 s (lời {last_end:.2f}s)"
    item["dur"] = final_dur
    print(f"[{rid}] lời {last_end:.2f}s, tổng {final_dur:.2f}s, câu 1 {raw[0]['end'] - raw[0]['start']:.2f}s", flush=True)
    disp = item["display_script"]
    segs = [{"start": s["start"], "end": s["end"], "text": disp[i] if i < len(disp) else s["text"]} for i, s in enumerate(raw)]
    html = B.HTML_BUILDERS[item["style"]](item, final_dur, segs)
    comp = f"_tb_{rid}.html"
    (B.COMP / comp).write_text(html, encoding="utf-8")
    for flag in ("--overflow", "--contrast"):
        r = subprocess.run([sys.executable, str(ROOT / "hf_qa.py"), flag, str(B.COMP / comp)], capture_output=True, text=True)
        assert "ĐẠT" in r.stdout, f"QA {flag} thất bại {rid}:\n{r.stdout}\n{r.stderr}"
        print(f"[{rid}] QA {flag}: " + next((ln for ln in r.stdout.splitlines() if "ĐẠT" in ln), "ĐẠT"), flush=True)
    silent = RENDER_DIR / f"{rid}_silent.mp4"
    silent.unlink(missing_ok=True)
    cmd = (f'export NVM_DIR="$HOME/.nvm"; . "$NVM_DIR/nvm.sh" >/dev/null 2>&1; nvm use 22 >/dev/null 2>&1; '
           f'cd "{B.HF}" && npx --yes hyperframes@0.8.75 render . -c compositions/{comp} --output "{silent}" '
           f"--quality looks --fps 30 --quiet")
    pr = subprocess.run(["/bin/bash", "-lc", cmd], capture_output=True, text=True, timeout=1800)
    assert pr.returncode == 0 and silent.exists(), f"render lỗi {rid}: " + (pr.stdout + pr.stderr)[-800:]
    bgm = ROOT / "bgm" / item["bgm_file"]
    vl, bl = B.P.measure_lufs(wav), B.P.measure_lufs(bgm)
    gain = 10 ** ((vl - 20.0 - bl) / 20.0)
    flt = (f"[1:a]apad[v];[2:a]volume={gain:.4f},afade=t=out:st={final_dur - 2.5:.2f}:d=2.5[m];"
           f"[v][m]amix=inputs=2:duration=first:normalize=0[a]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(wav), "-stream_loop", "-1", "-i", str(bgm),
                    "-filter_complex", flt, "-map", "0:v", "-map", "[a]", "-t", str(final_dur), "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "192k", str(mp4)], check=True)
    silent.unlink(missing_ok=True)
    real = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)],
                                capture_output=True, text=True).stdout.strip())
    ims = []
    for tt in (max(0.1, real - 3.0), real - 0.25):
        f = RENDER_DIR / f"_st_{rid}.png"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-ss", str(tt), "-vframes", "1", str(f)], check=True)
        ims.append(Image.open(f).convert("L").copy())
        f.unlink(missing_ok=True)
    diff = ImageStat.Stat(ImageChops.difference(*ims)).mean[0]
    assert diff < 1.0, f"{rid} khung cuối không tĩnh {diff}"
    for name, tt in (("last", real - 0.25), ("mid", min(last_end * 0.8, last_end - 0.3)), ("0", 0.05)):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-ss", f"{tt:.2f}", "-vframes", "1",
                        str(RENDER_DIR / f"frame_{name}_1080_{rid}.png")], check=True)
    meta = {"id": rid, "style": item["style"], "day": item["day"], "slot": item["slot"], "duration_s": real, "audio_s": last_end,
            "hold_diff": round(diff, 4), "lufs_mix": round(B.P.measure_lufs(mp4), 1), "ok": True,
            "rendered_at": dt.datetime.now().isoformat()}
    meta_file.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[{rid}] xong {real:.1f}s hold_diff={diff:.4f}", flush=True)


def keep_hold(plan: list[dict], plan_file: Path) -> None:
    """Chạy lại builder không được khoá lại bài Lead đã nhả: bài đã có trong plan cũ giữ nguyên hold (kể cả vắng mặt);
    chỉ bài mới mới mang hold: true."""
    if not plan_file.exists():
        return
    try:
        old = {r["id"]: r for r in json.loads(plan_file.read_text(encoding="utf-8")) if isinstance(r, dict) and "id" in r}
    except (ValueError, OSError):
        return
    for r in plan:
        if r["id"] in old:
            if "hold" in old[r["id"]]:
                r["hold"] = old[r["id"]]["hold"]
            else:
                r.pop("hold", None)


def normalize_loudness(it: dict) -> float:
    """13/12: mọi bài render ra -18 đến -23 LUFS (lời tra cứu có đuôi lặng dài đo thấp) và cổng đăng chặn.
    Chuẩn hoá tiếng về -14 LUFS bằng tools/publish/short_loudness.fix (giữ nguyên hình), ghi đè mp4 trong RENDER_DIR
    và cập nhật lufs_mix trong render.json. Trả LUFS sau chuẩn hoá."""
    sys.path.insert(0, str(ROOT / "tools" / "publish"))
    import short_loudness as SL  # noqa: PLC0415
    rid = it["id"]
    mp4 = RENDER_DIR / f"{rid}.mp4"
    meta_file = RENDER_DIR / f"{rid}.render.json"
    meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
    if meta.get("loudness_normalized"):  # chạy lại không xử lý hai lần
        return float(meta.get("lufs_mix", -14.0))
    got = SL.fix(mp4, mp4)
    if meta_file.exists():
        meta["lufs_mix"] = round(got, 1)
        meta["loudness_normalized"] = True
        meta_file.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[{rid}] chuẩn hoá độ to -> {got:.1f} LUFS", flush=True)
    return got


def publish_to_out(it: dict) -> None:
    """Chép (không di chuyển) mp4 + render.json sang out/ để uploader thấy; render.json ghi bgm để ghi nguồn nhạc đúng."""
    rid = it["id"]
    src = RENDER_DIR / f"{rid}.mp4"
    meta = json.loads((RENDER_DIR / f"{rid}.render.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, OUT / f"{rid}.mp4")
    meta.update({"bgm": it["bgm_file"], "batch_id": BATCH, "script": it["script"]})
    (OUT / f"{rid}.render.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ledger_bgm(plan: list[dict]) -> None:
    p = FS / "bgm_shorts.json"
    led = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    for r in plan:
        led[r["id"]] = {"day": r["day"], "slot": r["slot"], "file": r["bgm_file"]}
    p.write_text(json.dumps(led, ensure_ascii=False, indent=0), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    for ln in code_proof():
        print("CODE:", ln)
    plan = build_all()
    keep_hold(plan, PLAN_FILE)
    for ln in lint(plan):
        print(ln)
    PLAN_FILE.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    write_packaging(plan)
    ledger_bgm(plan)
    print(f"plan -> {PLAN_FILE} ({len(plan)} bài); packaging -> {PKG}")
    for it in plan:
        print(f"  {it['id']:20s} {it['day']} {it['slot']} {it['style']:10s} {it['theme']:6s} {it['tet_key']:22s} | {it['title']}")
    if a.plan_only or not (a.render or a.only):
        return 0
    want = set(filter(None, a.only.split(",")))
    for it in plan:
        if want and it["id"] not in want:
            continue
        if a.render or want:
            free = shutil.disk_usage("/").free / 1e9
            if free < 3:
                raise SystemExit(f"DỪNG: đĩa còn {free:.1f} GB < 3 GB")
            if it["style"] == "trial_miles":
                render_trial(it)
            else:
                B.render_one(it)
            normalize_loudness(it)
            publish_to_out(it)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
