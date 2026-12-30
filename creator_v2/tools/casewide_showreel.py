"""Showreel casewide (#876 đợt B/C): xem thử MỌI loại cảnh x MỌI biến thể của kho dựng Long, cho đạo diễn và người viết cảnh.

Mỗi mẫu (loại cảnh + biến thể, dữ liệu nhỏ, giây tương đối trong cảnh) dựng thành một composition một cảnh, nạp đúng engine
casewide (build_long.html_for), chụp khung CUỐI bằng puppeteer-core + Chrome như pagecheck.py rồi ghép thành:
  output/showreel/showreel.jpg          tờ tổng, xếp theo nhóm (+ showreel_<nhóm>.jpg từng nhóm cho dễ xem)
  output/showreel/showreel.md           bảng: loại, biến thể, tham số chính, dùng khi
  output/showreel/frames/<id>.jpg       khung gốc 1920x1080 (thu nhỏ khi ghép)
Danh sách biến thể lấy thẳng từ build_long.SCENE_VARIANTS: thêm biến thể mới thì thêm một dòng mô tả vào WHEN, chạy lại là ra.

  python tools/casewide_showreel.py                    # dựng + chụp + ghép tất cả (cần Node, puppeteer-core, Chrome, mạng cho gsap/font)
  python tools/casewide_showreel.py --only myth,timeline --look steel
  python tools/casewide_showreel.py --list             # chỉ in danh mục loại/biến thể (không cần trình duyệt)
  python tools/casewide_showreel.py --recent CK        # in type/biến thể kênh ÍT dùng trong ~10 Long gần nhất (chỉ in, không chặn)
Chạy từ creator_v2/ hoặc bất cứ đâu.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT)]

OUT = ROOT / "output" / "showreel"
SEC = 7.0          # mỗi mẫu một cảnh dài 7 s; chụp ở SEC - SHOT_BEFORE_END
SHOT_BEFORE_END = 0.55
RECENT_N = 10

# Khoá mốc thời gian: giá trị số (hoặc danh sách số) là giây TƯƠNG ĐỐI so với đầu cảnh, tool cộng t0 khi dựng.
AT_KEYS = {"at", "showAt", "hlAt", "sealAt", "strikeAt", "truthAt", "titleAt", "dayAt", "groupAt", "countAt", "until", "drawAt", "litAt",
           "signAt", "endAt", "hitAt", "startAt", "statAt", "fwdAt", "backAt", "chipAt", "readAt", "sumAt", "zeroAt", "typeAt", "labelAt",
           "panelAt", "textAt", "answerAt", "meetAt", "pushAt", "headAt", "burnAt", "modulesAt", "modulesUntil", "rowAt", "flips", "voiceAt", "voiceEnd", "crashAt"}

# Nhóm hiển thị trên tờ tổng và theme dựng (chart.js chỉ bật khi theme "chart"; lab.js cho MIM).
GROUPS = [("nen", "Nền: chương, ảnh, chữ lớn, thẻ nguồn"), ("du-lieu", "Số liệu và so sánh"), ("tu-lieu", "Tư liệu, hiện vật, bản đồ"),
          ("nghe-thuat", "Cảnh nghệ thuật (escape / glass / zoom / pano / desk)"), ("style", "Style #258"),
          ("chart", "Theme chart (Biểu Đồ Biết Nói)"), ("lab", "Theme lab (MIM)")]

# type -> (nhóm, "dùng khi")
TYPE_INFO = {
    "chapter": ("nen", "mở chương: số chương, tựa, dòng phụ"),
    "photo": ("nen", "ảnh nền chính của kể chuyện; đổi cam/layout/fx để khỏi lặp"),
    "kinetic": ("nen", "một cụm 3-4 dòng chữ lớn nhịp theo lời; 6 bố cục lay"),
    "slam": ("nen", "một câu đập vào mắt (cú chốt, con số, sự thật gây sốc)"),
    "question": ("nen", "câu hỏi trực tiếp cho người xem, trước đoạn trả lời"),
    "quote": ("nen", "trích nguyên văn một người (tài liệu, lời khai)"),
    "source": ("nen", "dẫn nguồn pháp lý / báo cáo, đoạn trích được tô"),
    "myth": ("du-lieu", "chỗ hiểu sai phổ biến đối chiếu sự thật"),
    "counter": ("du-lieu", "một con số đếm lên (tiền, năm, số nạn nhân)"),
    "date": ("du-lieu", "chốt một ngày giờ cụ thể"),
    "ledger": ("du-lieu", "bảng khoản mục / phí / bút toán nhiều dòng"),
    "bars": ("du-lieu", "so sánh vài đại lượng bằng thanh/cột"),
    "timeline": ("du-lieu", "chuỗi mốc thời gian 3-6 điểm"),
    "units": ("du-lieu", "tỉ lệ k trên n bằng lưới ô sáng lên"),
    "split": ("du-lieu", "hai ảnh/hai vế đối nhau với dấu giữa"),
    "dots": ("du-lieu", "đếm người/vật bằng chấm, chia nhóm"),
    "org": ("du-lieu", "sơ đồ tổ chức, ai cầm đầu ai"),
    "cards": ("du-lieu", "lật thẻ bài tính điểm"),
    "calendar": ("du-lieu", "bóc lịch ngày tháng chạy tới một ngày"),
    "ruler": ("du-lieu", "con số không ai hình dung nổi: lao vào / lùi ra qua các bậc, bậc trước làm thước"),
    "flow": ("du-lieu", "một khoản tiền tách nhánh, ai giữ bao nhiêu (độ rộng = số tiền)"),
    "canvas": ("du-lieu", "cảnh canvas nhận dữ liệu: tờ tiền cắt phần (CK), hồ sơ dưới đèn (CL, cần ảnh), bản vẽ tự sáng (MIM)"),
    "lanes": ("du-lieu", "cùng lúc đó: hai tuyến trên một đồng hồ, chụm vào nhau hoặc chênh nhiều năm"),
    "file": ("tu-lieu", "hồ sơ vụ án / thẻ nhân vật có ảnh và dòng thông tin"),
    "print": ("tu-lieu", "ảnh in lệch kèm cột chữ bên cạnh"),
    "evidence": ("tu-lieu", "ảnh tang vật có chú thích chỉ vào"),
    "paper": ("tu-lieu", "trang nhất báo / áp phích thời đó"),
    "pizzini": ("tu-lieu", "mảnh giấy / thư tay gõ chữ"),
    "board": ("tu-lieu", "bảng ghim ảnh nối dây (quan hệ nhân vật)"),
    "memorial": ("tu-lieu", "danh sách tên nạn nhân, trang trọng"),
    "sticker": ("tu-lieu", "áp phích dán tường, khẩu hiệu"),
    "sketch": ("tu-lieu", "nét vẽ tay tái hiện (lời khai, cảnh không có ảnh)"),
    "saint": ("tu-lieu", "ảnh thánh/nghi lễ có lửa cháy"),
    "seismo": ("tu-lieu", "đường địa chấn / tín hiệu rồi cú nổ"),
    "map": ("tu-lieu", "bản đồ có ghim và tuyến"),
    "explode": ("tu-lieu", "khối tách lớp 2.5D: cấu tạo nhiều tầng"),
    "brand": ("nen", "thẻ nhận diện kênh đầu/cuối"),
    "endcard": ("nen", "thẻ kết video"),
    "broll": ("nen", "clip nền (cần video; không có mẫu tĩnh)"),
    "pano": ("nghe-thuat", "ảnh rộng lia máy qua nhiều điểm dừng theo lời"),
    "escape": ("nghe-thuat", "nhân vật/vật thể thoát ra khỏi khung ảnh"),
    "glass": ("nghe-thuat", "tấm kính mờ phủ trên ảnh, một câu chữ"),
    "zoom": ("nghe-thuat", "lao xuyên vào ảnh rồi sang cảnh sau"),
    "desk": ("nghe-thuat", "bàn hiện vật 2.5D có đánh dấu (chỉ cinematic v3)"),
    "woodcut": ("style", "style #258 khắc gỗ: cảnh điểm nhấn xưa cũ"),
    "papercut": ("style", "style #258 cắt giấy nhiều lớp"),
    "oneline": ("style", "style #258 một nét vẽ liền"),
    "film16": ("style", "style #258 phim 16 mm, tựa/ghi chú tư liệu"),
    "blueprint": ("style", "style #258 bản vẽ kỹ thuật"),
    "pencil": ("style", "style #258 phác thảo bút chì"),
    "candles": ("chart", "nến giá + chỉ báo, chuỗi giá lịch sử"),
    "race": ("chart", "đua tăng trưởng nhiều tài sản từ cùng một mốc"),
    "breadth": ("chart", "độ rộng thị trường (bao nhiêu mã tăng/giảm)"),
    "basket": ("chart", "treemap vốn hoá, ô to nhỏ theo tỉ trọng"),
    "waterfall": ("chart", "thác nước: số đầu trừ dần ra số cuối"),
    "heat": ("chart", "ô nhiệt theo mốc thời gian"),
    "stack": ("chart", "cột chồng các khoản cấu thành"),
    "book": ("chart", "sổ lệnh mua/bán"),
    "punch": ("lab", "thẻ đục lỗ đếm thử nghiệm (lab)"),
    "guess": ("lab", "trò đoán chữ, tỉ lệ đúng/sai"),
    "chat": ("lab", "khung chat người - máy, máy gõ từng ký tự"),
    "nn": ("lab", "mạng nơ-ron tín hiệu chạy xuôi/ngược"),
    "go": ("lab", "bàn cờ vây 19x19"),
    "chess": ("lab", "bàn cờ vua theo FEN"),
    "qr": ("lab", "mã QR minh hoạ, vùng hỏng"),
    "barcode": ("lab", "mã vạch dán chồng"),
    "flap": ("lab", "trò bay qua ống (Flappy) minh hoạ"),
    "captcha": ("lab", "ô captcha chữ/hình"),
    "keyboard": ("lab", "bàn phím, tô hàng phím"),
}

# "dùng khi" riêng từng biến thể (type, variant) -> câu. Thiếu -> in "chưa mô tả" để nhớ bổ sung khi thêm biến thể.
WHEN = {
    ("timeline", "rail"): "mặc định cũ: thanh ngang 3-6 mốc", ("timeline", "circle"): "chuỗi lặp theo vòng (năm, mùa, chu kỳ)",
    ("timeline", "wave"): "diễn biến lên xuống, có cao trào giữa", ("timeline", "vertical"): "nhiều mốc dài chữ, đọc từ trên xuống",
    ("timeline", "film"): "tư liệu phim, các mốc như khung phim", ("timeline", "zoom"): "một mốc là trọng tâm, các mốc kia lùi xa",
    ("timeline", "calendar"): "mốc theo ngày/tháng cụ thể, kiểu lịch",
    ("myth", "strike"): "mặc định cũ: gạch ngang vế sai", ("myth", "split"): "hai nửa trái phải đối nhau",
    ("myth", "stamp"): "đóng dấu SAI rồi lật giấy ra sự thật", ("myth", "tear"): "xé tờ giấy lộ sự thật dưới",
    ("myth", "shatter"): "vế sai vỡ tan, sự thật ghép lại",
    ("ledger", "book"): "mặc định cũ: sổ kẻ dòng", ("ledger", "receipt"): "hoá đơn cuộn, hợp phí/khoản chi lặt vặt",
    ("ledger", "register"): "máy tính tiền, hợp tổng tiền cộng dồn", ("ledger", "notebook"): "sổ tay chép tay, hợp danh sách mộc mạc",
    ("bars", "columns"): "mặc định cũ: cột dọc", ("bars", "race"): "thanh ngang đua nhau, chênh lệch lớn",
    ("bars", "pictograph"): "biểu tượng lặp (người, đồng) cho số đếm được", ("bars", "versus"): "đúng 2 mục đối đầu",
    ("counter", "classic"): "mặc định cũ: số đếm giữa khung", ("counter", "flap"): "bảng lật số kiểu nhà ga",
    ("counter", "gauge"): "đồng hồ kim, mức đạt/chạm ngưỡng", ("counter", "receipt"): "số in trên phiếu thu",
    ("date", "reel"): "mặc định cũ: cuộn chữ số", ("date", "tearcal"): "lịch xé từng tờ tới đúng ngày",
    ("date", "postmark"): "dấu bưu điện, thư từ/hồ sơ", ("date", "typed"): "gõ chữ máy đánh chữ, biên bản",
    ("question", "plain"): "mặc định cũ: chữ trắng + dấu ?", ("question", "search"): "gõ vào ô tìm kiếm (câu người xem hay hỏi)",
    ("question", "dossier"): "phiếu thẩm vấn, dấu CHƯA CÓ LỜI ĐÁP", ("question", "ghost"): "chữ đè nền ảnh mờ, dấu ? lớn",
    ("slam", "punch"): "mặc định cũ: cú đập", ("slam", "ink"): "con dấu đóng xuống giấy",
    ("slam", "news"): "tít báo cắt từng chữ", ("slam", "banner"): "băng đỏ nghiêng, chữ đập lên",
    ("photo", "draw"): "đóng băng rồi vẽ đè: khoanh, mũi tên, làm tối, nhãn, thước, số (ghi tay)",
    ("question", "guess"): "đoán trước lật sau: 2-4 lựa chọn + đếm nhịp, đáp án lật ở answerAt (ghi tay)",
    ("bars", "gap"): "2 đường cùng mốc rồi tách nhau (chỉ số), ghi tay; CK lạm phát/lãi kép",
    ("map", "flow"): "tuyến có đầu mũi tên + chấm chạy dọc + bộ đếm mốc (arrows, packets, clock), ghi tay",
    ("org", "packets"): "sơ đồ có gói tin sáng chạy dọc các đường nối (packets), ghi tay",
    ("slam", "punch=1.0"): "camera punch: đẩy nhanh vào đúng nhịp + hạ cánh mềm (s.punch), ghi tay",
    ("source", "card"): "mặc định cũ: thẻ nguồn", ("source", "scan"): "trang quét, thanh sáng lia tới dòng trích",
    ("source", "circle"): "bút đỏ khoanh đoạn trích", ("source", "redact"): "bôi đen quanh, đoạn trích lộ ra",
}


def _t0(x, t0):
    return round(x + t0, 3) if isinstance(x, (int, float)) and not isinstance(x, bool) else x


def shift(obj, t0, key=None):
    """Cộng t0 vào mọi mốc giây tương đối (khoá trong AT_KEYS), đệ quy."""
    if isinstance(obj, dict):
        return {k: shift(v, t0, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [shift(v, t0, key) for v in obj]
    return _t0(obj, t0) if key in AT_KEYS else obj


def sample_catalog():
    """[(type, variant|None, scene dict giây tương đối)]. Thứ tự cố định. Biến thể của SCENE_VARIANTS tự sinh theo bảng."""
    import build_long as BL
    L = "Một câu ngắn đủ dài để thấy bố cục thật của cảnh"
    base = {
        "chapter": {"no": "03", "k": "THANH THỨ BA", "title": "KHI ĐỜI THẬT\nKHÔNG PHẢI TRÒ CHƠI", "sub": "MỘT DÒNG PHỤ NGẮN", "titleAt": 0.3},
        "timeline": {"title": "MỘT NGÂN HÀNG Ở CALIFORNIA · 03/2023", "items": [
            {"year": "8/3", "text": "vài thông báo về tài chính", "at": 1.2}, {"year": "9/3", "text": "> 40 tỷ USD rút trong một ngày", "at": 2.4},
            {"year": "10/3", "text": "đóng cửa", "at": 3.6}, {"year": "12/3", "text": "bảo đảm toàn bộ tiền gửi", "at": 4.8}]},
        "myth": {"mythLab": "TỜ GIẤY GHI", "myth": "HỢP ĐỒNG BẢO HIỂM · TRÁI PHIẾU", "truthLab": "TIỀN GỬI LÀ",
                 "truth": "SỔ TIẾT KIỆM · CÓ TÊN BẠN", "strikeAt": 2.4, "truthAt": 3.6},
        "ledger": {"title": "PHÍ CÓ THỂ ĐI KÈM TRẢ GÓP", "rows": [{"k": "QUA THẺ TÍN DỤNG", "v": "PHÍ CHUYỂN ĐỔI", "at": 1.0},
                   {"k": "QUA CÔNG TY TÀI CHÍNH", "v": "PHÍ HỒ SƠ · BẢO HIỂM", "at": 2.0}, {"k": "CÓ NƠI", "v": "PHÍ THU HỘ MỖI THÁNG", "at": 3.0}]},
        "bars": {"title": "100 ĐỒNG GỬI 8 NĂM", "unit": "ĐỒNG", "max": 160, "items": [
            {"k": "GỐC 2018", "v": 100, "lbl": "100", "at": 1.0}, {"k": "DANH NGHĨA", "v": 156, "lbl": "≈ 156", "at": 2.0},
            {"k": "SAU LẠM PHÁT", "v": 121, "lbl": "≈ 121", "at": 3.0, "acc": True}]},
        "counter": {"from": 0, "to": 13540000, "suffix": " Đ", "until": 3.2, "label": "PHẦN CHÊNH THÁNG ĐẦU",
                    "sub": {"text": "THÁNG 25: ≈ 15,3 TR", "at": 3.6}, "countAt": 0.8},
        "date": {"day": "3–4 GIỜ SÁNG · PHỐ TRẦN NHÂN TÔNG", "date": "29.01.2026", "sub": {"text": "NGÀY CỤ THỂ CỦA SỰ KIỆN", "at": 1.5},
                 "dayAt": 0.3, "groupAt": [0.7, 1.0, 1.3]},
        "question": {"text": "Bạn đã đọc dòng phí nào trong biểu phí\ncủa mình, và dòng nào khiến bạn bất ngờ nhất?", "showAt": 0.6},
        "slam": {"text": "BA KHÔNG QUẢN", "hitAt": 0.8, "sub": "CUỐI CÙNG · ĐÃ CÓ NGƯỜI QUẢN"},
        "source": {"source": "LUẬT CHỨNG KHOÁN 2019 · KHOẢN 42 ĐIỀU 4", "ref": "QUỸ HOÁN ĐỔI DANH MỤC (ETF)",
                   "snippet": "quỹ mở hình thành từ việc tiếp nhận, [[hoán đổi danh mục chứng khoán cơ cấu]] lấy chứng chỉ quỹ",
                   "hlAt": 2.0, "seal": "NGUỒN THỨ CẤP TRÍCH LUẬT", "sealAt": 3.0},
    }
    out = []
    for stype, (variants, legacy, _key) in BL.SCENE_VARIANTS.items():
        for v in (legacy,) + tuple(variants):
            sc = copy.deepcopy(base.get(stype, {}))
            if v != legacy:
                sc["variant"] = v
            if stype == "bars" and v == "versus":
                sc["items"] = sc["items"][:2]
            out.append((stype, v, sc))
    seen_types = {t for t, _, _ in out}
    pic = "land"
    extra = [
        ("chapter", None, {**base["chapter"], "classic": True}), ("kinetic", "lay=stack", {"lay": "stack", "items": [
            {"text": "CƠ CHẾ BÙ TRỪ MỚI", "at": 0.5}, {"text": "DỰ KIẾN QUÝ I/2027", "at": 1.3, "acc": True}, {"text": "khi nào có: do cơ quan quyết định", "at": 2.1, "sm": True}]}),
        ("kinetic", "lay=hero", {"lay": "hero", "items": [{"text": "KHÔNG PHẢI", "at": 0.5}, {"text": "CÓ NGAY", "at": 1.3, "acc": True}]}),
        ("kinetic", "lay=split", {"lay": "split", "items": [{"text": "TRƯỚC", "at": 0.5}, {"text": "SAU", "at": 1.3, "acc": True}]}),
        ("kinetic", "lay=ladder", {"lay": "ladder", "items": [{"text": "MỘT", "at": 0.5}, {"text": "HAI", "at": 1.3}, {"text": "BA", "at": 2.1, "acc": True}]}),
        ("photo", "cam=push_in", {"img": pic, "cam": "push_in", "tone": "color", "label": {"k": "HỒ SƠ", "v": "ẢNH MINH HOẠ", "at": 0.8}}),
        ("photo", "cam=pan", {"img": "wide", "cam": "pan", "tone": "color"}), ("photo", "cam=tilt_up", {"img": "port", "cam": "tilt_up", "tone": "color"}),
        ("photo", "cam=dolly", {"img": pic, "cam": "dolly", "tone": "color"}),
        ("photo", "layout=framed", {"img": pic, "layout": "framed", "tone": "color"}),
        ("photo", "layout=tilt", {"img": "port", "layout": "tilt", "tilt": [0.1, 0.9], "tone": "color"}),
        ("photo", "layout=triptych", {"layout": "triptych", "imgs": [pic, "port", "wide"], "tone": "color"}),
        ("photo", "fx=rain+frame", {"img": pic, "cam": "pull_out", "fx": "rain", "frame": True, "tone": "sepia"}),
        ("photo", "reveal=circle", {"img": pic, "reveal": "circle", "focus": [0.5, 0.45], "tone": "color"}),
        ("photo", "draw", {"img": pic, "tone": "color", "draw": [
            {"k": "dim", "others": 0.55, "at": 0.8}, {"k": "circle", "x": 0.5, "y": 0.42, "r": 0.1, "at": 0.8, "label": "Người cầm đầu"},
            {"k": "arrow", "from": [0.12, 0.7], "to": [0.38, 0.5], "at": 2.0, "label": "Hướng này"},
            {"k": "number", "n": 1, "x": 0.72, "y": 0.3, "at": 3.0, "label": "Tiền hàng"},
            {"k": "ruler", "from": [0.62, 0.66], "to": [0.9, 0.66], "text": "300 mm", "at": 4.0}]}),
        ("question", "guess", {"variant": "guess", "text": "Bán 100 đồng thuốc, lãi ròng mấy đồng?", "options": ["23 đồng", "10 đồng", "Chưa tới 3"],
                               "answer": 2, "count": 3, "answerAt": 5.0}),
        ("bars", "gap", {"variant": "gap", "title": "TIỀN LƯƠNG VÀ GIÁ NHÀ", "unit": "CHỈ SỐ · 2015 = 100", "base": 100, "yearA": "2015", "yearB": "2025", "max": 320,
                         "items": [{"k": "GIÁ NHÀ", "v": 310, "at": 2.6, "acc": True}, {"k": "LƯƠNG", "v": 150, "at": 2.4}]}),
        ("map", "flow", {"geo": "main", "arrows": True, "packets": True, "t1": 5.0, "pins": [{"name": "HÀ NỘI", "at": 0.6}, {"name": "ĐÀ NẴNG", "at": 1.6}, {"name": "SÀI GÒN", "at": 2.6}],
                         "routes": [{"from": "HÀ NỘI", "to": "ĐÀ NẴNG", "at": 0.8, "until": 2.0, "bend": 0.12}, {"from": "ĐÀ NẴNG", "to": "SÀI GÒN", "at": 2.0, "until": 3.2, "bend": 0.12}],
                         "clock": [{"at": 0.4, "text": "NGÀY 1"}, {"at": 2.0, "text": "NGÀY 7"}, {"at": 3.4, "text": "NGÀY 14"}]}),
        ("explode", None, {"title": "MỘT KHOẢN PHÍ CÓ BỐN TẦNG", "explodeAt": 1.0, "layers": [
            {"t": "PHÍ QUẢN LÝ QUỸ", "s": "TÍNH MỖI NĂM, TRỪ NGẦM", "at": 0.5}, {"t": "PHÍ GIAO DỊCH", "s": "MỖI LẦN MUA BÁN", "at": 0.7, "acc": True},
            {"t": "THUẾ", "s": "KHI CHỐT LỜI", "at": 0.9}, {"t": "TIỀN GỐC", "s": "PHẦN CÒN LẠI", "at": 1.1}]}),
        ("org", "packets", {"packets": True, "t1": 5.0, "nodes": [{"id": "m", "t": "ÔNG TRÙM", "s": "NGƯỜI ĐỨNG ĐẦU", "cls": "top", "at": 0.8}, {"id": "a", "t": "GIA ĐÌNH 1", "p": "m", "at": 1.6},
                                 {"id": "b", "t": "GIA ĐÌNH 2", "p": "m", "at": 2.0}, {"id": "c", "t": "GIA ĐÌNH 3", "p": "m", "at": 2.4}]}),
        ("slam", "punch=1.0", {"text": "BA KHÔNG QUẢN", "hitAt": 0.8, "sub": "CUỐI CÙNG · ĐÃ CÓ NGƯỜI QUẢN", "punch": 0.8}),
        ("quote", None, {"text": "Trong hai, ba phút ấy không ai phân tích nổi. Chỉ còn lại trực giác.", "by": "NGƯỜI TRONG CUỘC · 2004", "lbl": "TRÍCH LỜI", "typeAt": 0.4}),
        ("quote", "radio", {"text": "Trong hai, ba phút ấy không ai phân tích nổi.", "by": "BĂNG GHI ÂM", "lbl": "TRÍCH LỜI", "radio": True, "typeAt": 0.4}),
        ("brand", None, {"name": "TÊN KÊNH", "sub": "DÒNG PHỤ NHẬN DIỆN"}), ("endcard", None, {"sub": "HẸN GẶP LẠI Ở VIDEO SAU"}),
        ("units", None, {"title": "MỖI Ô LÀ MỘT TỜ PHIẾU", "total": 8, "lit": 3, "litAt": 1.6, "unitLabel": "Ô CÓ THUẾ", "cols": 4}),
        ("ruler", None, {"title": "2 NANOMET NHỎ CỠ NÀO", "unit": "nm", "note": "số minh hoạ · đúng tỉ lệ giữa hai bậc liền nhau", "steps": [
            {"t": "Sợi tóc", "v": 80000, "at": 0.3, "shape": "rod"}, {"t": "Hồng cầu", "v": 7000, "at": 1.4, "shape": "cell"},
            {"t": "Virus", "v": 100, "at": 2.8, "shape": "virus"}, {"t": "Nguyên tử silicon", "v": 0.2, "at": 4.4, "shape": "atom"}]}),
        ("flow", None, {"title": "100 ĐỒNG BẠN TRẢ", "unit": "đồng", "note": "ví dụ giả định", "source": {"t": "Bạn trả", "v": 100, "at": 0.3}, "out": [
            {"t": "Tiền nhập hàng", "v": 76.6, "at": 1.2}, {"t": "Chi phí và thuế", "v": 20.8, "at": 2.4}, {"t": "Lãi sau thuế", "v": 2.6, "at": 3.6, "acc": True}]}),
        ("canvas", None, {"canh": "ck-to-tien-cat-phan-v1", "data": {"dai": SEC, "gia_dinh": "VÍ DỤ GIẢ ĐỊNH", "tong": {"so": 100, "nhan": "100 đồng", "ten": "Công ty bỏ ra", "don_vi": " đồng"},
                          "phan": [{"ten": "không tới tay bạn", "nhan": "29,5", "so": 29.5, "at": 2.0}], "con_lai": {"so": 70.5, "nhan": "70,5 đồng", "ten": "bạn cầm được", "at": 4.0}}}),
        ("lanes", None, {"title": "HAI CON ĐƯỜNG", "clock": {"from": "2011", "to": "2027"}, "meetAt": 5.0, "meet": {"x": "9/2026", "text": "Gặp nhau"},
                         "a": {"t": "Siri", "ev": [{"x": "2011", "text": "Ra mắt", "at": 0.5}, {"x": "2018", "text": "Cột mốc giả định", "at": 1.6}]},
                         "b": {"t": "Tiếng Việt", "ev": [{"x": "2015", "text": "Ví dụ", "at": 1.0}, {"x": "9/2026", "text": "Có tiếng Việt", "at": 3.6}]}}),
        ("split", None, {"title": "HAI DÒNG KHÁC NHAU", "a": {"img": pic, "label": "VẾ THỨ NHẤT", "at": 0.8}, "b": {"img": "port", "label": "VẾ THỨ HAI", "at": 1.6}, "sign": "≠", "signAt": 2.0}),
        ("dots", None, {"total": 7, "cols": 7, "title": "SÁNG 14.02 · BẢY NGƯỜI CÓ MẶT", "groups": [
            {"from": 0, "n": 5, "cls": "red", "label": "5 NGƯỜI THUỘC BĂNG A", "at": 1.0}, {"from": 5, "n": 1, "cls": "hollow", "label": "MỘT THỢ MÁY", "at": 2.0},
            {"from": 6, "n": 1, "cls": "gold", "label": "MỘT NHÂN CHỨNG", "at": 3.0}]}),
        ("org", None, {"nodes": [{"id": "m", "t": "ÔNG TRÙM", "s": "NGƯỜI ĐỨNG ĐẦU", "cls": "top", "at": 0.8}, {"id": "a", "t": "GIA ĐÌNH 1", "p": "m", "at": 1.6},
                                 {"id": "b", "t": "GIA ĐÌNH 2", "p": "m", "at": 2.0}, {"id": "c", "t": "GIA ĐÌNH 3", "p": "m", "at": 2.4}]}),
        ("cards", None, {"cards": ["8", "9", "3"], "reads": ["YA", "KU", "ZA"], "flips": [1.0, 1.8, 2.6], "readAt": [1.2, 2.0, 2.8], "sum": "20", "sumAt": 3.4, "zero": "0 ĐIỂM", "zeroAt": 4.2}),
        ("calendar", None, {"from": [6, 12, 1989], "days": 9, "endAt": 3.6, "label": "NGÀY", "months": ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]}),
        ("file", None, {"img": "port", "k": "ĐƠN KIỆN · 10.07.2023", "name": "CỰU CƯ DÂN\n74 TUỔI", "desc": "Xin nhà ở công cộng bị từ chối", "rows": [
            {"k": "NĂM XƯA", "v": "Đã nhận tiền bồi thường", "at": 1.2}, {"k": "30 NĂM SAU", "v": "*Thất nghiệp · bệnh tật*", "at": 2.2}]}),
        ("print", None, {"img": "port", "right": True, "tone": "color", "maxW": 600, "maxH": 780, "caption": "THƯỢNG HẢI · 1937",
                         "side": {"k": "BẢN ĐỒ · 1937", "h": "XE ĐIỆN\nTRÊN ĐẠI LỘ", "lines": [{"text": "TIẾNG CHUÔNG LENG KENG", "at": 1.0}, {"text": "TÔ GIỚI MỞ RỘNG", "at": 2.0}]}}),
        ("evidence", None, {"img": pic, "tone": "bw", "callouts": [{"x": 0.5, "y": 0.2, "text": "SƠ ĐỒ KHOẢNG NĂM 1975", "at": 1.0, "side": "r"}, {"x": 0.3, "y": 0.6, "text": "BĂNG GỐC MẠNH NHẤT", "at": 2.0, "side": "l"}]}),
        ("paper", None, {"mast": "TEATRO · PALERMO", "date": "1863", "ed": "VỞ KỊCH GÂY SỐT", "head": "I MAFIUSI\nDELLA VICARIA", "vi": "“NHỮNG MAFIUSI CỦA NHÀ TÙ”"}),
        ("pizzini", None, {"notes": [{"text": "Caro estortore…\n\nGửi ngài tống tiền thân mến:\ntôi sẽ không trả.", "at": 0.8, "x": 640, "y": 220, "rot": -2, "typeDur": 3.0}]}),
        ("board", None, {"pins": [{"id": "d", "img": pic, "label": "NHÂN VẬT A", "x": 960, "y": 470, "at": 0.8}, {"id": "h", "img": "port", "label": "NHÂN VẬT B", "x": 470, "y": 470, "at": 1.2},
                                  {"id": "z", "img": pic, "label": "NHÂN VẬT C", "x": 1450, "y": 470, "at": 1.6}],
                         "links": [{"a": "d", "b": "h", "at": 2.2}, {"a": "d", "b": "z", "at": 2.6}], "stamp": {"text": "BỊ BẮN CHẾT", "at": 3.4, "x": 1250, "y": 700, "rot": -8}}),
        ("memorial", None, {"title": "GIA ĐÌNH · 1982 — 1984", "names": [{"n": "BENEDETTO", "s": "CON TRAI · MẤT TÍCH", "at": 0.8}, {"n": "ANTONIO", "s": "CON TRAI · MẤT TÍCH", "at": 1.4},
                                                                          {"n": "ANH TRAI", "at": 2.0}, {"n": "9 NGƯỜI THÂN", "s": "BỊ XÓA SỔ", "at": 2.6}], "fs": 44}),
        ("sticker", None, {"bg": pic, "veil": 0.65, "items": [{"it": "UN INTERO POPOLO\nCHE PAGA IL PIZZO", "sm": True, "at": 0.8, "x": 420, "y": 200, "rot": -5},
                                                              {"it": "UN POPOLO SENZA DIGNITÀ", "vi": "Một dân tộc không có phẩm giá.", "at": 1.8, "x": 960, "y": 520, "rot": -2}]}),
        ("sketch", None, {"art": "liquor", "title": "Theo lời khai · một người đàn ông bước vào tiệm rượu"}),
        ("saint", None, {"img": pic, "burnAt": 1.0, "label": {"k": "NGHI LỄ", "v": "MÁU · LỬA · LỜI THỀ", "at": 1.0}}),
        ("seismo", None, {"bg": pic, "label": "PHÍA TRÊN THỊ TRẤN · 4.000 MÉT", "read": "NĂM PHÚT SAU KHI CẤT CÁNH", "hitAt": 3.0}),
        ("pano", None, {"img": "wide", "stops": [{"x": 0.2, "at": 0.5}, {"x": 0.8, "at": 4.0}]}),
        ("glass", None, {"bg": pic, "text": "MỘT CÂU CHỮ TRÊN TẤM KÍNH MỜ,\nĐỌC CHẬM THEO LỜI", "k": "GHI CHÚ", "by": "NGUỒN: HỒ SƠ", "panelAt": 0.4, "textAt": 1.0}),
        ("zoom", None, {"img": pic, "focus": [0.5, 0.45], "dive": 0.8, "to": 9}),
        ("desk", None, {"title": "BÀN HIỆN VẬT", "items": [{"img": pic, "cap": "TẤM ẢNH", "at": 0.8}, {"img": "port", "cap": "BỨC THƯ", "at": 1.6}], "marks": [{"kind": "circle", "item": 0, "at": 2.4}]}),
        ("woodcut", None, {"text": "KHẮC GỖ", "motif": "tree", "value": "1895", "tone": "sepia"}),
        ("papercut", None, {"scene": "town", "time": "DÊM", "text": "CẮT GIẤY", "sub": "NHIỀU LỚP"}),
        ("oneline", None, {"title": "MỘT NÉT LIỀN", "items": [{"t": "MỘT"}, {"t": "HAI"}, {"t": "BA"}]}),
        ("film16", None, {"kicker": "TƯ LIỆU", "title": "PHIM 16 MM", "sub": "ĐÚNG THỜI ĐÓ", "year": "1962", "leader": True, "caption": "KHUNG HÌNH CŨ"}),
        ("blueprint", None, {"scene": "bars", "title": "BẢN VẼ KỸ THUẬT", "sub": "TỈ LỆ 1:50", "bars": [{"k": "A", "v": 40}, {"k": "B", "v": 70}], "unit": "M", "sheet": "A3"}),
        ("pencil", None, {"scene": "house", "title": "PHÁC BÚT CHÌ", "sub": "NÉT NHÁP", "notes": ["ghi chú tay 1", "ghi chú tay 2"]}),
        ("candles", None, {"series": "vnindex", "from": "2022-01-01", "to": "2023-07-31", "drawAt": 0.4, "until": 4.0, "title": "VN-INDEX + MA20 · MA50",
                           "range": "01/2022 → 07/2023", "ind": [{"k": "sma", "n": 20, "color": "#38bdf8"}, {"k": "sma", "n": 50, "color": "#a78bfa"}], "source": "DỮ LIỆU MINH HOẠ QUÁ KHỨ"}),
        ("race", None, {"from": "2026-01-01", "to": "2026-09-30", "money": 20, "title": "100 TRIỆU, CHIA ĐỀU", "range": "01/01 → 30/09/2026", "drawAt": 0.4, "until": 4.5,
                        "series": [{"key": "vnindex", "label": "CHỨNG KHOÁN", "color": "#38bdf8"}, {"key": "sjc", "label": "VÀNG SJC", "color": "#fbbf24"}, {"key": "deposit", "rate": 0.052, "label": "TIẾT KIỆM 5,2%", "color": "#4ade80"}]}),
        ("breadth", None, {"date": "2026-05-18", "title": "CAO NHẤT TỪ ĐẦU NĂM · 400 MÃ", "range": "31/12/2025 → 18/05/2026", "drawAt": 0.4, "until": 3.0, "countAt": 3.0, "countSub": "DƯỚI GIÁ ĐẦU NĂM"}),
        ("basket", None, {"date": "2026-09-30", "groupSmall": 200, "labels": ["VIC"], "title": "VỐN HOÁ HOSE · MỖI Ô MỘT CỔ PHIẾU", "range": "30/09/2026", "drawAt": 0.4, "until": 3.0,
                          "captions": [{"k": "VIC", "v": "≈ 21%", "at": 1.0, "mark": ["VIC"]}, {"k": "10 MÃ LỚN NHẤT", "v": "≈ 52%", "at": 2.0, "mark": "top10", "tone": "blue"}]}),
        ("waterfall", None, {"title": "QUỸ GIẢ ĐỊNH · 10 TRIỆU ĐỒNG", "range": "NGHÌN ĐỒNG", "unit": "NGHÌN Đ", "start": {"k": "TIỀN CÓ", "v": 10000, "at": 0.8},
                             "steps": [{"k": "5 LÔ", "v": -9000, "at": 1.8}], "end": {"k": "CÒN LẠI", "at": 3.0, "tone": "gold"}, "calls": []}),
        ("heat", None, {"title": "LỊCH CỦA 100 CỔ PHIẾU", "range": "VÍ DỤ GIẢ ĐỊNH", "unit": "CỔ PHIẾU", "cols": 3, "cells": [
            {"k": "T · THỨ HAI", "v": 0, "note": "KHỚP 2 TRIỆU", "at": 0.8}, {"k": "T+1", "v": 0, "note": "VẪN KHỚP", "at": 1.8}, {"k": "T+2", "v": 0, "note": "CHỜ MỐC GIỜ", "at": 2.8}],
                 "calls": [{"i": 0, "text": "Ô BÁN: 0", "at": 1.0}], "total": {"label": "CÓ THỂ BÁN", "at": 1.5}}),
        ("stack", None, {"title": "GIÁ ĐỨNG YÊN VẪN MẤT", "range": "NGHÌN ĐỒNG", "unit": "NGHÌN Đ", "keys": [{"k": "PHÍ MUA"}, {"k": "PHÍ BÁN"}, {"k": "THUẾ"}],
                         "groups": [{"k": "GIÁ ĐỨNG YÊN", "vals": [75, 75, 50], "at": 0.8}], "calls": [{"i": 0, "text": "TỔNG 200 NGHÌN Đ", "at": 1.8}]}),
        ("book", None, {"title": "SỔ LỆNH GIẢ ĐỊNH", "ref": 20000, "ceil": 21400, "floor": 18600, "rows": [
            {"side": "buy", "price": 20100, "qty": 300, "at": 0.8}, {"side": "buy", "price": 20000, "qty": 500, "at": 1.0}, {"side": "sell", "price": 19900, "qty": 400, "at": 1.8}, {"side": "sell", "price": 20000, "qty": 600, "at": 2.0}]}),
        ("punch", None, {"trials": 50, "startAt": 0.5, "until": 4.0, "label": {"k": "THÍ NGHIỆM 1958", "v": "KHÔNG AI DẠY LUẬT", "at": 2.0}}),
        ("guess", None, {"text": "THE ROOM WAS NOT VERY LIGHT", "startAt": 0.5, "until": 3.0, "statAt": 3.6, "right": 89, "total": 129, "label": {"k": "TRÒ ĐOÁN CHỮ · 1951", "at": 0.5}}),
        ("chat", None, {"head": "MÔ PHỎNG · ĐOÁN MẨU TIẾP THEO", "stream": True, "msgs": [{"who": "u", "text": "Mùa hè 1956 ở Dartmouth có gì đặc biệt?", "at": 0.5},
                                                                                       {"who": "m", "text": "Một nhóm nhà khoa học gặp nhau để bàn về cách làm máy biết suy nghĩ…", "at": 1.8, "dur": 3.5}]}),
        ("nn", None, {"fwdAt": 1.5, "backAt": 3.5, "label": {"k": "NÓI ĐƠN GIẢN", "v": "ĐỌC CHỮ → ĐOÁN MẨU TIẾP THEO", "at": 0.5}}),
        ("go", None, {"pos": [[16, 3, "B"], [3, 3, "W"], [15, 16, "B"], [3, 15, "W"]], "hitAt": 1.5, "hit": [16, 11, "B"], "move": "7", "label": {"k": "VÁN 1 · MỘT NƯỚC ÍT GẶP", "v": "THẾ CỜ DỰNG LẠI", "at": 0.8}}),
        ("chess", None, {"fen": "r1bqkb1r/pp1n1pp1/2p1Nn1p/8/3P4/3B1N2/PPP2PPP/R1BQK2R b KQkq - 0 8", "hit": "e6", "hitAt": 1.5, "move": "8", "prob": "mã trắng ăn tốt e6", "label": {"k": "VÁN 6 · NƯỚC 8", "v": "THẾ CỜ THẬT", "at": 0.8}}),
        ("qr", None, {"modulesAt": 0.8, "modulesUntil": 2.5, "hlAt": 2.0, "damage": {"at": 3.0, "okAt": 3.6, "text": "DÍNH BẨN · NHÀU NÁT"}, "side": {"k": "3 CHI TIẾT", "v": "ít ai hỏi vì sao", "at": 1.5}, "label": {"k": "", "v": "HÌNH MINH HOẠ", "at": 0.5}}),
        ("barcode", None, {"n": 10, "until": 3.0, "label": {"k": "DÁN THÊM · RỒI DÁN THÊM NỮA", "v": "HÌNH MINH HOẠ", "at": 0.5}}),
        ("flap", None, {"crashAt": 3.0, "speed": 300, "label": {"k": "“SUÝT LÀM ĐƯỢC”", "v": "HÌNH MINH HOẠ", "at": 3.0}}),
        ("captcha", None, {"mode": "text", "words": ["morning", "upon"], "labels": ["MÁY ĐÃ BIẾT ĐÁP ÁN", "MÁY ĐỌC KHÔNG RA"], "labelAt": 1.0, "labelGap": 3.0, "typeAt": 2.0, "until": 4.0,
                           "label": {"k": "PHIÊN BẢN 2007", "v": "HÌNH MINH HOẠ", "at": 0.5}}),
        ("keyboard", None, {"layout": "dvorak", "row": 1, "rowAt": 0.8, "hl": "AOEUI", "hlAt": 1.8, "hlGap": 0.2, "label": {"k": "DVORAK", "v": "BÀN PHÍM TỰ VẼ", "at": 0.8}}),
    ]
    # Chỉ giữ mẫu thủ công cho loại không nằm trong SCENE_VARIANTS, hoặc biến thể phụ của loại đã có (kinetic/photo/quote...)
    for stype, tag, sc in extra:
        if stype in seen_types and tag is None and stype in base:
            continue
        out.append((stype, tag, sc))
    return out


def group_of(stype):
    return TYPE_INFO.get(stype, ("nen", ""))[0]


def md_params(stype, variant, sc):
    keys = [k for k in sc if k not in ("type", "t0", "t1", "variant") and not isinstance(sc[k], (dict, list))]
    ks = ", ".join(keys[:5]) or ", ".join(list(sc)[:5])
    if variant and stype in __import__("build_long").SCENE_VARIANTS:
        return f"variant={variant}; spec.{__import__('build_long').SCENE_VARIANTS[stype][2]}; {ks}"
    return ks


# ---------- dựng trang + chụp ----------

def _images(img_dir: Path):
    from PIL import Image, ImageDraw
    img_dir.mkdir(parents=True, exist_ok=True)
    spec = {"land": (1920, 1080, (92, 70, 54)), "port": (800, 1200, (60, 70, 110)), "wide": (4200, 1080, (58, 74, 96))}
    imgs = {}
    for k, (w, h, c) in spec.items():
        im = Image.new("RGB", (w, h))
        d = ImageDraw.Draw(im)
        for y in range(0, h, 6):
            t = y / h
            d.rectangle((0, y, w, y + 6), fill=tuple(int(x * (0.55 + 0.7 * t)) for x in c))
        for gx in range(0, w, max(120, w // 20)):
            d.line((gx, 0, gx, h), fill=tuple(min(255, x + 28) for x in c), width=3)
        cx, cy, fh = w * 0.5, h * 0.42, h * 0.22
        d.ellipse((cx - fh * .39, cy - fh / 2, cx + fh * .39, cy + fh / 2), fill=(222, 190, 160))
        d.ellipse((cx - fh * .9, cy + fh * .6, cx + fh * .9, cy + fh * 2.8), fill=(222, 190, 160))
        im.save(img_dir / f"{k}.jpg", quality=86)
        imgs[k] = {"src": f"assets/long/_showreel/img/{k}.jpg", "w": w, "h": h, "face_box": [0.4, 0.31, 0.6, 0.53]}
    return imgs


def build_pages(items, look_name, hf: Path):
    """Ghi data.js + html cho từng mẫu; trả [{id, html, t, ...}]."""
    import build_long as BL
    import variety
    imgs = _images(hf / "assets" / "long" / "_showreel" / "img")
    look = None
    if look_name:
        look = next((lk for lk in getattr(variety, "LOOKS", []) if lk.get("name") == look_name), None) or getattr(variety, "look_by_name", lambda n: None)(look_name)
    pages = []
    for i, (stype, tag, sc0) in enumerate(items):
        pid = f"{i:03d}_{stype}" + (f"_{tag.replace('=', '-')}" if tag else "")
        sc = {**{k: v for k, v in shift(sc0, 0.0).items()}, "type": stype, "t0": 0.0, "t1": SEC}
        theme = {"chart": "chart", "lab": "lab"}.get(group_of(stype))
        styled = group_of(stype) == "style"
        try:
            import chartdata
            if stype == "candles":
                chartdata.attach(sc)
            elif stype == "race":
                chartdata.attach_race(sc)
            elif stype in ("breadth", "basket"):
                (chartdata.attach_breadth if stype == "breadth" else chartdata.attach_basket)(sc)
        except Exception as e:   # thiếu dữ liệu giá cục bộ: vẫn thử dựng, lỗi hiện ở bước chụp
            print(f"  ! {pid}: chartdata: {e}")
        geo = {}
        if stype == "map":
            import hf_geo
            hf_geo.BOX = (180, 130, 1740, 850)
            geo = {"main": hf_geo.bake({"countries": ["Vietnam"], "context": ["Laos", "Cambodia", "China", "Thailand"], "labels": {"Vietnam": "VIỆT NAM"}, "bbox": [101.5, 7.5, 112.5, 24.0],
                                        "pins": [{"name": "HÀ NỘI", "lon": 105.85, "lat": 21.03}, {"name": "ĐÀ NẴNG", "lon": 108.2, "lat": 16.05}, {"name": "SÀI GÒN", "lon": 106.7, "lat": 10.78}]})["_geo"]}
        case = {"topic": "_showreel", "ch": pid, "dur": SEC, "seed": 7, "accent": "#e2402d", "look": look, "theme": theme, "autoTr": False, "hud": {},
                "acc": [], "lines": [], "imgs": imgs, "geo": geo, "scenes": [sc], "prog0": 0, "prog1": 1,
                "cv3": {"hud": {"hold": 4.5}, "bar": BL.cinematic_v3.LETTERBOX_BAR}}
        dj = hf / "assets" / "long" / "_showreel" / f"{pid}.js"
        dj.write_text("window.CASE = " + json.dumps(case, ensure_ascii=False) + ";\n", encoding="utf-8")
        html = BL.html_for(styled, False, stype == "desk", BL.canvas_scene.used([sc])).replace("{fonts}", BL.variety.fonts_url(None)).replace("{data}", f"assets/long/_showreel/{pid}.js") \
            .replace("{dur}", f"{SEC:.3f}").replace("{title}", "Showreel casewide #876").replace("{videos}", "")
        hp = hf / f"_showreel_{pid}.html"
        hp.write_text(html, encoding="utf-8")
        pages.append({"id": pid, "html": str(hp.resolve()), "t": SEC - SHOT_BEFORE_END})
    return pages


def capture(pages, frames: Path):
    from pagecheck import find_tools
    node, puppeteer, chrome = find_tools()
    if chrome is None:   # Windows: pagecheck chỉ tìm Chrome của puppeteer; thử bản hyperframes tải sẵn rồi Chrome hệ thống
        cands = sorted((Path.home() / ".cache" / "hyperframes" / "chrome").glob("**/chrome-headless-shell.exe"))
        cands += [Path(p) for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe") if Path(p).is_file()]
        chrome = cands[-1] if cands else None
    if not all((node, puppeteer, chrome)):
        raise SystemExit("Thiếu Node, puppeteer-core hoặc Chrome (xem motion/long/pagecheck.py:find_tools)")
    frames.mkdir(parents=True, exist_ok=True)
    manifest = [{**p, "out": str((frames / f"{p['id']}.jpg").resolve())} for p in pages]
    mf = frames / "_manifest.json"
    mf.write_text(json.dumps(manifest), encoding="utf-8")
    r = subprocess.run([node, str(Path(__file__).with_suffix(".cjs")), str(puppeteer), str(chrome), str(mf)], cwd=str(ROOT / "motion" / "hf"),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
    mf.unlink(missing_ok=True)
    errs = {}
    for line in (r.stdout or "").splitlines():
        if line.startswith("{"):
            try:
                d = json.loads(line)
                errs[d["id"]] = d.get("errors") or []
            except ValueError:
                pass
    if r.returncode:
        print((r.stderr or "")[-800:])
    return errs


def sheet(entries, frames: Path, out: Path):
    """entries: [(group, label, id)] -> showreel.jpg + showreel_<nhóm>.jpg."""
    from PIL import Image, ImageDraw, ImageFont
    TW, TH, COLS, PAD, HEAD = 480, 270, 4, 10, 54
    try:
        font = ImageFont.truetype("arial.ttf", 20)
        big = ImageFont.truetype("arial.ttf", 30)
    except OSError:
        font = big = ImageFont.load_default()
    names = dict(GROUPS)

    def render(ents, title):
        rows = (len(ents) + COLS - 1) // COLS
        im = Image.new("RGB", (COLS * (TW + PAD) + PAD, HEAD + rows * (TH + 30 + PAD) + PAD), (20, 20, 22))
        d = ImageDraw.Draw(im)
        d.text((PAD, 10), title, fill=(255, 255, 255), font=big)
        for n, (_g, label, pid) in enumerate(ents):
            x, y = PAD + (n % COLS) * (TW + PAD), HEAD + (n // COLS) * (TH + 30 + PAD)
            f = frames / f"{pid}.jpg"
            if f.is_file():
                im.paste(Image.open(f).convert("RGB").resize((TW, TH), Image.LANCZOS), (x, y + 28))
            else:
                d.rectangle((x, y + 28, x + TW, y + 28 + TH), outline=(160, 60, 60))
                d.text((x + 10, y + 40), "LỖI / không chụp được", fill=(255, 120, 120), font=font)
            d.text((x, y + 2), label, fill=(240, 220, 150), font=font)
        return im

    allents = []
    for gid, gname in GROUPS:
        ents = [e for e in entries if e[0] == gid]
        if not ents:
            continue
        allents += [(None, f"[{gid}]", "__none__")] if False else []
        render(ents, gname).save(out / f"showreel_{gid}.jpg", quality=85)
        allents += ents
    # tờ tổng: nối dọc các tờ nhóm
    parts = [Image.open(out / f"showreel_{g}.jpg") for g, _ in GROUPS if (out / f"showreel_{g}.jpg").is_file()]
    if parts:
        W = max(p.width for p in parts)
        tall = Image.new("RGB", (W, sum(p.height for p in parts)), (20, 20, 22))
        y = 0
        for p in parts:
            tall.paste(p, (0, y))
            y += p.height
        tall.save(out / "showreel.jpg", quality=80)


def write_md(items, pages, errs, out: Path):
    L = ["# Showreel casewide (tự sinh bởi tools/casewide_showreel.py)", "",
         "Chụp khung cuối từng mẫu; ảnh ở `showreel.jpg` (tờ tổng) và `showreel_<nhóm>.jpg`. Ép biến thể: `variant` trong cảnh, hoặc `spec.<type>_variant` cả video.", ""]
    import build_long as BL
    for gid, gname in GROUPS:
        rows = [(i, it) for i, it in enumerate(items) if group_of(it[0]) == gid]
        if not rows:
            continue
        L += [f"## {gname}", "", "| type | biến thể | tham số chính | dùng khi | khung |", "|---|---|---|---|---|"]
        for i, (stype, tag, sc) in rows:
            pid = pages[i]["id"]
            when = WHEN.get((stype, tag)) or (TYPE_INFO.get(stype, ("", "chưa mô tả"))[1] if not tag or "=" in str(tag) else "chưa mô tả (thêm vào WHEN)")
            status = "LỖI: " + errs[pid][0][:60] if errs.get(pid) else f"`frames/{pid}.jpg`"
            L.append(f"| {stype} | {tag or '-'} | {md_params(stype, tag, sc)} | {when} | {status} |")
        L.append("")
    L += ["## Không có mẫu tĩnh", "", "- `escape`: cần ảnh tách nền `img/<key>_cut.png` (motion/long/cutout.py).", "- `map`: cần dữ liệu `geo` của spec (hf_geo.py).", "- `broll`: cần clip video nền.", "- `table` (8 look bảng tra): chỉ có ở Short/case (casefile.js, bang-tra-looks.js), Long không gọi.",
          "- Chuyển cảnh (`transition_in`: dip_black, flash_white, whip, light_leak, match_dissolve) và `tr` (push, pushup, zoom, wipe, iris, blurfade): chạy theo cặp cảnh, xem `casewide.js` (TR, cineTrans).", ""]
    (out / "showreel.md").write_text("\n".join(L), encoding="utf-8")


# ---------- --recent ----------

def recent_usage(channel: str, root: Path = ROOT, n: int = RECENT_N, apply=None):
    """Đếm type/biến thể ở n Long gần nhất của kênh (theo mtime spec.json). Trả (topics, Counter type, Counter (type, variant)).
    Biến thể = ghi tay trong chNN.json hoặc phỏng theo apply_scene_variants (ước tính: thứ tự cảnh trong ch json)."""
    base = root / "data" / "long"
    tops = []
    for sp in base.glob("*/spec.json"):
        try:
            spec = json.loads(sp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if str(spec.get("channel", "")).upper() == channel.upper() and not sp.parent.name.startswith("_"):
            tops.append((sp.stat().st_mtime, sp.parent.name, spec))
    tops = [t for t in sorted(tops, reverse=True)][:n]
    types, variants = Counter(), Counter()
    for _m, topic, spec in tops:
        chs = sorted(p for p in (base / topic).glob("ch[0-9]*.json"))
        for ci, p in enumerate(chs):
            try:
                scenes = copy.deepcopy(json.loads(p.read_text(encoding="utf-8")).get("scenes") or [])
            except (OSError, ValueError):
                continue
            if apply:
                try:
                    apply(topic, spec, ci, scenes)
                except Exception:
                    pass
            for sc in scenes:
                t = sc.get("type")
                if not t:
                    continue
                types[t] += 1
                if sc.get("variant"):
                    variants[(t, sc["variant"])] += 1
    return [t[1] for t in tops], types, variants


def underused(types, variants, all_types, scene_variants, cutoff=0):
    """Type chưa/ít dùng (số cảnh <= cutoff) và biến thể chưa dùng của loại có biến thể. Chỉ để in."""
    miss_t = sorted(t for t in all_types if types.get(t, 0) <= cutoff and t not in ("broll", "photo"))
    miss_v = []
    for stype, (vs, legacy, _k) in scene_variants.items():
        for v in vs:
            if variants.get((stype, v), 0) <= cutoff:
                miss_v.append(f"{stype}/{v}")
    return miss_t, miss_v


def cmd_recent(channel):
    import build_long as BL
    topics, types, variants = recent_usage(channel, apply=BL.apply_scene_variants)
    if not topics:
        print(f"Không thấy Long nào của kênh {channel} (spec.json có channel={channel}).")
        return
    miss_t, miss_v = underused(types, variants, TYPE_INFO.keys(), BL.SCENE_VARIANTS)
    print(f"Kênh {channel}: {len(topics)} Long gần nhất ({', '.join(topics)}). Chỉ để tham khảo, không chặn.")
    print("Type dùng nhiều nhất: " + ", ".join(f"{t} {n}" for t, n in types.most_common(8)))
    print("Type CHƯA dùng: " + (", ".join(miss_t) or "(không)"))
    print("Biến thể CHƯA dùng (loại có biến thể): " + (", ".join(miss_v) or "(không)"))
    print("Xem mẫu: python tools/casewide_showreel.py (output/showreel/showreel.jpg)")


def cmd_list():
    import build_long as BL
    for stype, (vs, legacy, key) in BL.SCENE_VARIANTS.items():
        print(f"{stype}: {legacy} (cũ, mặc định Long legacy) + {', '.join(vs)}  [spec.{key}]")
    plain = sorted(t for t in TYPE_INFO if t not in BL.SCENE_VARIANTS)
    print("Không biến thể: " + ", ".join(plain))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", help="chỉ các type, cách nhau dấu phẩy")
    ap.add_argument("--look", help="tên look (variety.py), mặc định look mặc định của engine")
    ap.add_argument("--out", help="thư mục ra (mặc định output/showreel)")
    ap.add_argument("--keep", action="store_true", help="giữ html/data tạm trong motion/hf để soi")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--recent", metavar="KÊNH")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if a.list:
        return cmd_list()
    if a.recent:
        return cmd_recent(a.recent)
    import build_long as BL
    out = Path(a.out) if a.out else OUT
    out.mkdir(parents=True, exist_ok=True)
    items = sample_catalog()
    if a.only:
        want = set(a.only.split(","))
        items = [it for it in items if it[0] in want]
    hf = BL.HF
    tmp = hf / "assets" / "long" / "_showreel"
    pages = []
    try:
        pages = build_pages(items, a.look, hf)
        errs = capture(pages, out / "frames")
        entries = [(group_of(it[0]), it[0] + (f" · {it[1]}" if it[1] else ""), pg["id"]) for it, pg in zip(items, pages)]
        sheet(entries, out / "frames", out)
        write_md(items, pages, errs, out)
    finally:
        if not a.keep:
            for pg in pages:
                Path(pg["html"]).unlink(missing_ok=True)
            shutil.rmtree(tmp, ignore_errors=True)
    bad = {k: v for k, v in errs.items() if v} if pages else {}
    print(f"{len(pages)} mẫu -> {out} ; lỗi {len(bad)}")
    for k, v in bad.items():
        print(f"  ! {k}: {v[0][:140]}")


if __name__ == "__main__":
    main()
