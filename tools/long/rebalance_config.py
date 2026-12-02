"""Một chỗ duy nhất cho mọi trần / hạn mức của bước cân lại nguồn hình (thiết kế 02/12, `docs/research/2026-12-02-director-rebalance-design.md`).

Chủ kênh chỉnh số ở ĐÂY (không rải trong code): lượt ảnh/clip mỗi ngày, giờ đặt lại lượt, sàn mềm AI, trần reuse,
BUD CHAR có được dùng tranh/phù điêu bảo tàng không. `source_capacity.py`, `shotlist.rebalance`, `media_plan.py` đọc từ đây.
Chỉ stdlib, không I/O.
"""
from __future__ import annotations

# ---------------- sổ hạn mức nguồn (source_capacity.py) ----------------
RESET_HOUR = 7                  # giờ đặt lại lượt ngày (PO 02/12: chưa đo, giữ cấu hình)
# Sổ nguồn là REGISTRY (PO 02/12: thêm nguồn = thêm một dòng, không sửa nhánh code). kind image|clip; per_channel = mỗi kênh
# một hồ sơ (khoá `<nguồn>:fs|bud`), còn lại `<nguồn>:shared`; cap/ngày CHƯA ĐO (PO: giữ là cấu hình, đo sau). 0 = không tính.
SOURCE_REGISTRY = {
    # cap: số lượt/ngày ĐƯỢC CHẶN (used ≥ cap -> limited tới RESET_HOUR, flow_clips/`run` không gọi nữa);
    #      None = chưa đo: không chặn và không tính vào ước lượng capacity (PO 02/12: đo sau, chỉnh ở đây).
    "gemini_image":    {"kind": "image", "per_channel": True,  "cap": 20},
    "flow_image":      {"kind": "image", "per_channel": False, "cap": None},
    "chatgpt_image":   {"kind": "image", "per_channel": False, "cap": 10},
    "muse":            {"kind": "image", "per_channel": False, "cap": None},
    "cloudflare_flux": {"kind": "image", "per_channel": False, "cap": 50},
    "grok_image":      {"kind": "image", "per_channel": False, "cap": None},
    "community_ai":    {"kind": "image", "per_channel": False, "cap": None},   # nguồn AI ảnh miễn phí/cộng đồng
    "gemini_clip":     {"kind": "clip",  "per_channel": True,  "cap": 5},   # ~5 clip/ngày/tài khoản (quan sát)
    "flow":            {"kind": "clip",  "per_channel": False, "cap": None},
    "grok_clip":       {"kind": "clip",  "per_channel": False, "cap": None},
}
DEFAULT_CAPS = {(f"{k}:*" if v["per_channel"] else f"{k}:shared"): v["cap"] for k, v in SOURCE_REGISTRY.items()}
IMAGE_SOURCES = tuple(k for k, v in SOURCE_REGISTRY.items() if v["kind"] == "image")
CLIP_SOURCES = tuple(k for k, v in SOURCE_REGISTRY.items() if v["kind"] == "clip")
PER_CHANNEL = {k for k, v in SOURCE_REGISTRY.items() if v["per_channel"]}
ERROR_AFTER_FAILS = 3           # 3 lỗi liên tiếp -> `error`
ERROR_BASE_MIN = 30             # rồi 30 phút, gấp đôi mỗi lần
ERROR_MAX_MIN = 6 * 60          # tối đa 6 giờ
GROK_EXHAUSTED_DAYS = 7         # Grok 402/balance: 7 ngày rồi thử lại 1 lần
OTHER_EXHAUSTED_DAYS = 7        # nguồn khác hết tiền/credit (Flow: tới ngày 1 tháng sau, xem source_capacity)

# ---------------- cân lại (shotlist.rebalance) ----------------
# PO 02/12 (quan trọng nhất): NGUỒN CỘNG ĐỒNG TRƯỚC, AI chỉ lấp phần còn thiếu. "ai_first" = thứ tự cũ (giữ AI tới hết lượt).
PRIORITY = "community_first"
# Nguồn cộng đồng thử TRƯỚC AI cho beat chưa có ảnh, theo vai (trần loại + luật thế giới + blocklist vẫn áp).
# REACT (mặt người) và CALLBACK (mô-típ của chính bài) không có nguồn cộng đồng hợp.
COMMUNITY_FIRST = {
    "ESTAB":  [("pexels", "video"), ("public", "pdvideo"), ("public", "image"), ("pexels", "image")],
    "CHAR":   [("public", "image")],                      # tranh/phù điêu bảo tàng (BUD cổ: Ajanta, Gandhara — PO 02/12)
    "INSERT": [("public", "image"), ("pexels", "image")],
    "SYMBOL": [("pexels", "image"), ("public", "image"), ("pexels", "video")],
    "PLACE":  [("pexels", "image"), ("pexels", "video"), ("public", "image")],
    "BREATH": [("pexels", "image"), ("pexels", "video")],
}
COMMUNITY_CHAR_PROFILES = {"bud", "bud_ancient"}   # FS: CHAR là người Việt hiện đại -> không lấy tranh bảo tàng
COMMUNITY_OPENING = {("pexels", "video"), ("public", "pdvideo")}   # 0–40 s: chỉ nguồn cộng đồng CÓ chuyển động thật
AI_SOFT_FLOOR = .25             # ai + flow dưới sàn: vẫn render + đăng (PO 02/12), chỉ ghi `rebalance.degraded`
OPENING_S = 40.0                # O1/O3: 0–40 s cấm reuse, cấm cảnh HF thay ảnh
PACE_WINDOW_S = 120.0           # cổng nhịp 120 s đầu (hf_batch_render.PACE_GATE_S)
PACE_STATIC_MAX_S = 8.0         # = hf_batch_render.PACE_MAX_STATIC: beat hạ dài hơn phải có chuyển động (cine/pan/clip)
REUSE_MAX_USES = 3              # mỗi ảnh AI ≤ 3 lần dùng trong bài (tính cả lần gốc; visual_mix cảnh báo > 4)
REUSE_MIN_GAP_LINES = 8         # reuse cách mọi lần dùng khác của ảnh ≥ 8 câu (dHash ±3 câu + ảnh trùng cùng chương)
REACT_HOLD_MAX_S = 9.0          # REACT giữ ảnh beat trước nếu tổng ≤ 9 s (visual_gates.HOLD_STATIC_MAX_S)
SOURCE_RUN_MAX = 3              # không tạo chuỗi > 3 beat liên tiếp cùng nguồn (visual_gates.SOURCE_RUN_WARN)
BUD_CHAR_MAY_USE_MUSEUM = True  # PO 02/12: CHAR BUD cổ ĐƯỢC dùng tranh/phù điêu bảo tàng (Ajanta, Gandhara, giấy phép mở)
REUSE_CAP_NO_MUSEUM = .30       # nếu False: CHAR chỉ còn reuse -> trần reuse BUD lên .30
MIN_SECONDS_FOR_MOTION_FLOOR = 600   # = visual_mix.VIDEO_FLOOR_MIN_SECONDS
SECONDS_PER_MOTION_SCENE = 180       # = visual_mix.SECONDS_PER_VIDEO_SCENE (1 cảnh động / 3 phút)

# Trần theo loại (tỉ lệ giây) khi cân lại; `pexels_video`, `pdvideo` là trần con.
REBALANCE_CAPS = {
    "fs":          {"pexels": .28, "pexels_video": .15, "public": .15, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
    "bud":         {"pexels": .25, "pexels_video": .15, "public": .20, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
    "bud_ancient": {"pexels": .22, "pexels_video": .15, "public": .20, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
}

# Thứ tự GIỮ AI khi cầu > capacity (hạng nhỏ giữ trước). Tên hạng chỉ để báo cáo.
KEEP_ORDER = ("opening_or_clip_frame", "estab_chapter_first", "react", "char_first_in_chapter", "char_other",
              "insert", "estab_other", "other", "symbol_callback")

# Bảng thay thế theo vai: (nguồn, via). Đi lần lượt, nhận loại đầu tiên còn trần và hợp điều kiện mỹ thuật.
# Chốt cuối cho mọi vai: reuse ảnh ESTAB gần nhất của chương (`("reuse", "estab")`) -> không có nhánh dừng.
FALLBACK = {
    "ESTAB":    [("reuse", "pano"), ("pexels", "video"), ("public", "pdvideo"), ("public", "image")],
    "CHAR":     [("reuse", "crop"), ("public", "image"), ("hf", "scene")],
    "REACT":    [("reuse", "face"), ("reuse", "hold")],
    "INSERT":   [("reuse", "detail"), ("pexels", "image"), ("public", "image")],
    "SYMBOL":   [("pexels", "image"), ("public", "image"), ("hf", "scene"), ("reuse", "crop")],
    "CALLBACK": [("reuse", "motif")],
    "PLACE":    [("pexels", "image"), ("public", "image"), ("reuse", "estab")],
    "BREATH":   [("pexels", "image"), ("public", "image"), ("reuse", "estab")],
}
FINAL_FALLBACK = ("reuse", "estab")
# Chốt cuối cho mọi vai, VẪN trong trần loại + luật chuỗi nguồn + luật lượt dùng/cách câu: không vừa -> beat ở lại AI, degraded.
FINAL_CHAIN = (("reuse", "estab"), ("reuse", "hold"))
NEVER_DEMOTE_ROLES = {"DATA", "KEY", "QUOTE", "CHAPTER"}

# Khung cắt reuse [fx, fy, zoom] (hyperframes_bridge._frame_local_image): mỗi lần dùng một khung khác.
REUSE_CROPS = {
    "face":   [[.5, .12, .5], [.35, .15, .55], [.65, .15, .55]],
    "detail": [[.5, .8, .5], [.2, .7, .55], [.8, .7, .55]],
    "crop":   [[.5, .35, .62], [.15, .4, .6], [.85, .4, .6], [.5, .75, .65]],
    "estab":  [[.5, .5, .7], [.1, .5, .66], [.9, .5, .66]],
    "motif":  [[.5, .7, .55], [.3, .6, .6], [.7, .6, .6]],
}
REUSE_CAMS = ("pan_left", "push_in", "pan_right", "pull_out")

# Clip dự phòng (mục 4) cho beat động khi AI cạn; câu 1 không lấy video ngoài (dùng pano của ảnh mở bài).
CLIP_FALLBACK_ORDER = ("pexels_video", "pdvideo", "pano", "parallax")
CLIP_FALLBACK_LINE1 = ("pano", "parallax")
PEXELS_CLIP_MAX_S = 7.5        # pexels_long cắt 6 s giữa clip, chậm 0.8x -> 7,5 s; beat dài hơn thì không lấy (không lặp vòng)
PDVIDEO_MAX_S = 20.0            # hf_pdvideo.MAX_DUR
PARALLAX_MIN_HOLD_S = 5.0       # parallax thêm cho sàn cảnh động chỉ ở beat giữ ≥ 5 s (ngắn hơn không đọc ra chiều sâu)
PANO_MIN_RATIO = 2.0            # pano nhận khi ảnh ghép ≥ 2:1
CLIP_MIN_W, CLIP_MIN_H = 1280, 720
FROZEN_MAX_BITS = 2             # 3 khung 20/50/80 % lệch dHash ≤ 2 bit = đứng hình -> chặn
CLIP_ENGINES = {"gemini", "flow", "grok"}   # engine hợp lệ trong <clip>.src.json (do flow_clips.sh ghi kèm sha256)
# Mô hình zoompan: khung sau khớp bằng phóng/lia CỨNG khung trước mà sai khác còn lại ≤ 35 % sai khác gốc và ≤ 8 % độ
# tương phản -> chặn (mọi cặp). Đo trên mẫu tổng hợp: zoompan còn ~20 % / 5 %, chuyển động thật ~90 % / 45 %.
RIGID_MAX_RATIO = .35
RIGID_MAX_REL_STD = .08
DHASH_NEAR_BITS = 10            # = media_plan.similar_pairs: ảnh gắn mới không được gần giống ảnh ±3 câu
DHASH_NEAR_LINES = 3

# Truy vấn ảnh/video công cộng (bảo tàng CC0, Commons PD/CC) theo kênh/thế giới và vai. Chỉ dùng khi có catalog cục bộ
# (`output/cl_staging/long/public_catalog.json`) hoặc `media_plan.py fill --online`.
PUBLIC_QUERIES = {
    "bud_ancient": {"CHAR": ("gandhara relief buddha", "ajanta painting", "ancient indian relief figures"),
                    "INSERT": ("gandhara relief", "ancient indian bronze vessel", "buddhist reliquary"),
                    "SYMBOL": ("lotus painting india", "buddhist relief stupa", "indian miniature painting landscape"),
                    "ESTAB": ("stupa relief", "indian miniature painting landscape"),
                    "PLACE": ("indian miniature painting landscape",), "BREATH": ("lotus painting india",)},
    "bud": {"CHAR": ("buddhist painting monk", "buddhist relief"), "INSERT": ("buddhist bronze", "buddhist manuscript"),
            "SYMBOL": ("lotus painting", "buddhist painting"), "ESTAB": ("buddhist temple painting",),
            "PLACE": ("landscape ink painting",), "BREATH": ("lotus painting",)},
    "fs": {"CHAR": ("vietnamese woodblock print", "vietnamese painting people"),
           "INSERT": ("vietnamese ceramics", "dong son bronze"), "SYMBOL": ("vietnamese woodblock print", "vietnamese lacquer painting"),
           "ESTAB": ("vietnam photograph 1900",), "PLACE": ("vietnam photograph 1900",), "BREATH": ("vietnamese lacquer painting",)},
}
PDVIDEO_QUERIES = {"bud_ancient": ("river timelapse", "clouds timelapse"), "bud": ("river timelapse", "clouds timelapse"),
                   "fs": ("Gabriel Veyre", "Indochina 1900")}
# Cảnh HF thay ảnh (chỉ câu có dữ liệu): illus.scene theo từ khoá câu; không khớp thì mặc định theo kênh.
HF_SCENES = (("house", r"kim lâu|hoang ốc|nhà|động thổ"), ("moon", r"\bsao\b|\bhạn\b|tháng|đêm|trăng"),
             ("sunrise", r"năm mới|tết|sáng|bình minh"), ("lotus", r"sen|phật|chùa|thiền"), ("road", r"đường|đi|hành trình"))
HF_SCENE_DEFAULT = {"fs": "road", "bud": "lotus", "bud_ancient": "lotus"}
BLOCKLIST_FILE = "library/media_blocklist.json"   # từ khoá/id nguồn cộng đồng bị cấm (học từ lỗi QA), xem media_blocklist.py
