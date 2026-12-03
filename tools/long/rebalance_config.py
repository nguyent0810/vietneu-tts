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
# Nguồn cộng đồng (thiết kế 03/12 §3): kind KHÁC "image"/"clip" để KHÔNG cộng vào capacity AI; cap None = không chặn theo
# lượt, chỉ sổ trạng thái (`source_capacity.guard`: 429/Cloudflare -> limited, 401 -> blocked, 5xx -> error). `env` = tên
# khoá trong video_tool_clone/.env (thiếu khoá -> nguồn chưa sẵn sàng). `enabled: False` = tắt (ready() trả False).
SOURCE_REGISTRY |= {
    "met":          {"kind": "community_image", "per_channel": False, "cap": None},
    "cma":          {"kind": "community_image", "per_channel": False, "cap": None},
    "commons":      {"kind": "community_image", "per_channel": False, "cap": None},
    "openverse":    {"kind": "community_image", "per_channel": False, "cap": None},
    "wellcome":     {"kind": "community_image", "per_channel": False, "cap": None},
    "europeana":    {"kind": "community_image", "per_channel": False, "cap": None, "env": "EUROPEANA_KEY"},
    "smithsonian":  {"kind": "community_image", "per_channel": False, "cap": None, "env": "SMITHSONIAN_API_KEY"},   # 1.000 lệnh/giờ
    "japansearch":  {"kind": "community_image", "per_channel": False, "cap": None},
    "rijksmuseum":  {"kind": "community_image", "per_channel": False, "cap": None},
    # clip stock (PR 2): `pexels_long.prepare` xoay nhà theo `rebalance.stock_order` của shotlist
    "pexels":       {"kind": "community_clip",  "per_channel": False, "cap": None, "env": "PEXELS_API_KEY"},
    "pixabay":      {"kind": "community_clip",  "per_channel": False, "cap": None, "env": "PIXABAY_API_KEY"},       # 100 lệnh/60 s
    # Coverr: CHỜ PO (thiết kế 03/12 câu hỏi 2) — trang API ghi "free as long as you don't… use the videos for commercial
    # use", trái trang licence. Có thư Coverr xác nhận dùng cho kênh bật kiếm tiền thì đổi thành True.
    "coverr":       {"kind": "community_clip",  "per_channel": False, "cap": None, "env": "COVERR_API_KEY", "enabled": False},
}
COMMUNITY_SOURCES = tuple(k for k, v in SOURCE_REGISTRY.items() if v["kind"].startswith("community_"))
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
# Ghi đè COMMUNITY_FIRST theo profile (03/12): BUD Ấn Độ cổ SYMBOL thử tranh/phù điêu bảo tàng TRƯỚC Pexels (Pexels ở thế
# giới cổ chỉ được truy vấn thiên nhiên). Tra qua `community_first(profile, role)` (shotlist + media_plan dùng chung).
COMMUNITY_FIRST_BY_PROFILE = {
    "bud_ancient": {"SYMBOL": [("public", "image"), ("pexels", "image"), ("pexels", "video")]},
}


def community_first(profile: str, role: str) -> list[tuple[str, str]]:
    over = (COMMUNITY_FIRST_BY_PROFILE.get(profile) or {}).get(role)
    return list(over if over is not None else COMMUNITY_FIRST.get(role, []))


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

# Trần theo loại (tỉ lệ giây) khi cân lại; `pexels_video`, `pdvideo` là trần con. `pexels` = mọi stock (ảnh + video, mọi
# nhà); `pexels_video` = video stock chung MỌI nhà (tên khoá giữ vì đã nằm trong shotlist v2 trên đĩa, báo cáo, test);
# `stock_video_per_source` = trần giây của MỖI nhà stock video (None/thiếu = không chặn; pexels_long.prepare đọc).
# PO 04/12: trần là MỨC TỐI ĐA, không phải chỉ tiêu; nguồn thật hay thì dùng nhiều, bớt AI -> "community_1204":
# nâng trần stock + bảo tàng, BỎ trần riêng từng nhà (tìm được nhà nào nhiều thì dùng nhà đó). Giữ chống rập khuôn bằng
# luật khác: ≤ 3 beat liền cùng nguồn (SOURCE_RUN_MAX), không dùng lại tư liệu trong 40 tập (COMMUNITY_REUSE_WINDOW),
# 0–40 s chỉ chuyển động thật. bud_ancient: stock hiện đại ít hợp Ấn Độ cổ -> trần stock thấp hơn, bảo tàng cao hơn.
CAPS_SET = "community_1204"     # "current" | "proposed_1203" | "community_1204"
_CAPS = {
    "current": {    # đúng ba dòng trước PR 2 (không thêm khoá: shotlist mới ghi `caps` y như cũ)
        "fs":          {"pexels": .28, "pexels_video": .15, "public": .15, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
        "bud":         {"pexels": .25, "pexels_video": .15, "public": .20, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
        "bud_ancient": {"pexels": .22, "pexels_video": .15, "public": .20, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
    },
    "proposed_1203": {
        "fs":          {"pexels": .28, "pexels_video": .22, "stock_video_per_source": .12, "public": .15, "pdvideo": .08, "hf": .25, "text": .09, "reuse": .20},
        "bud":         {"pexels": .25, "pexels_video": .22, "stock_video_per_source": .12, "public": .20, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
        "bud_ancient": {"pexels": .22, "pexels_video": .22, "stock_video_per_source": .12, "public": .20, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
    },
    "community_1204": {
        "fs":          {"pexels": .45, "pexels_video": .35, "public": .25, "pdvideo": .08, "hf": .25, "text": .09, "reuse": .20},
        "bud":         {"pexels": .40, "pexels_video": .30, "public": .30, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
        "bud_ancient": {"pexels": .30, "pexels_video": .20, "public": .35, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
    },
}
REBALANCE_CAPS = _CAPS[CAPS_SET]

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

# ---------------- ảnh tĩnh cộng đồng nhiều nguồn (`media_plan.py fill --online`, thiết kế 03/12 §2.6, §3, §5) ----------------
# Thứ tự nguồn con theo profile/vai; vai không có dòng dùng "*". Trong một bài, ba nguồn đầu xoay theo số lần đã dùng (ít
# trước). AIC không có trong thứ tự (ảnh tối đa 843 px < PUBLIC_MIN_LONG_EDGE). Openverse cuối, không cho CHAR/INSERT.
PUBLIC_STILL_ORDER = {
    "bud_ancient": {"CHAR":   ("met", "smithsonian", "japansearch", "cma", "rijksmuseum", "commons"),
                    "INSERT": ("met", "smithsonian", "cma", "japansearch", "commons", "wellcome"),
                    "SYMBOL": ("smithsonian", "met", "rijksmuseum", "japansearch", "cma", "commons"),
                    "*":      ("met", "cma", "smithsonian", "rijksmuseum", "commons", "wellcome")},
    "bud":         {"CHAR":   ("smithsonian", "japansearch", "met", "cma", "commons"),
                    "INSERT": ("smithsonian", "japansearch", "met", "cma", "commons", "wellcome"),
                    "SYMBOL": ("japansearch", "smithsonian", "met", "cma", "commons", "openverse"),
                    "*":      ("smithsonian", "met", "cma", "japansearch", "commons", "openverse")},
    "fs":          {"INSERT": ("japansearch", "met", "cma", "smithsonian", "commons", "wellcome"),
                    "SYMBOL": ("japansearch", "commons", "met", "cma", "wellcome", "smithsonian"),
                    "ESTAB":  ("commons", "europeana", "rijksmuseum", "openverse"),
                    "PLACE":  ("commons", "europeana", "rijksmuseum", "openverse"),
                    "*":      ("commons", "europeana", "met", "cma")},
}
OPENVERSE_ROLES_DENY = ("CHAR", "INSERT")
PUBLIC_QUERY_STYLE = {"smithsonian": "core", "rijksmuseum": "core", "japansearch": "ja"}    # còn lại: cụm PUBLIC_QUERIES
PUBLIC_CORE_TERMS = {
    "bud_ancient": {"CHAR": ("Gandhara", "Buddha", "bodhisattva"), "INSERT": ("reliquary", "Gandhara", "stupa"),
                    "SYMBOL": ("stupa", "lotus", "Borobudur"), "*": ("Buddha", "Borobudur")},
    "bud": {"CHAR": ("Buddha", "bodhisattva", "arhat"), "INSERT": ("sutra", "Buddhist"), "SYMBOL": ("lotus", "mandala"), "*": ("Buddha",)},
    "fs": {"INSERT": ("incense", "Vietnam", "zodiac"), "SYMBOL": ("zodiac", "almanac"), "ESTAB": ("Annam", "Tonkin", "Hanoi"),
           "PLACE": ("Annam", "Tonkin", "Hanoi"), "*": ("Vietnam",)},
}
PUBLIC_QUERIES_JA = {       # mặc định theo vai cho Japan Search; FS không có (FS chỉ đi theo PUBLIC_THEMES)
    "bud_ancient": {"CHAR": ("ガンダーラ", "仏塔"), "INSERT": ("ガンダーラ", "仏塔"), "SYMBOL": ("仏塔", "ガンダーラ")},
    "bud": {"CHAR": ("釈迦", "羅漢", "観音"), "SYMBOL": ("蓮", "曼荼羅")},
}
# Phạm vi ColBase (Lead 03/12 duyệt đề xuất câu hỏi 3 của thiết kế): FS chỉ vật thể theo chủ đề ở INSERT/SYMBOL; BUD tranh,
# tượng Phật cho CHAR/SYMBOL; BUD Ấn Độ cổ chỉ hiện vật Gandhara và tháp. Japan Search ngoài phạm vi -> không truy vấn.
JPS_SCOPE = {
    "fs":          {"roles": ("INSERT", "SYMBOL"), "terms": None, "themes_only": True},
    "bud":         {"roles": ("CHAR", "SYMBOL"), "terms": None, "themes_only": False},
    "bud_ancient": {"roles": None, "terms": ("ガンダーラ", "仏塔"), "themes_only": False},
}
PUBLIC_THEMES = (           # (regex trên lời đã fold, từ JA | None, từ lõi EN, profile áp dụng)
    (r"gandhara|kien da la", "ガンダーラ", "Gandhara", ("bud", "bud_ancient")),
    (r"cuoc doi duc phat|dan sinh|xuat gia|thanh dao", "仏伝", "Buddha life", ("bud", "bud_ancient")),
    (r"thap|bao thap|xa loi", "仏塔", "stupa", ("bud", "bud_ancient")),
    (r"tien than|ban sinh", "本生", "jataka", ("bud", "bud_ancient")),
    (r"thich ca|duc phat|the ton", "釈迦", "Buddha", ("bud",)),
    (r"niet ban", "涅槃", "parinirvana", ("bud",)),
    (r"quan am|quan the am", "観音", "Guanyin", ("bud",)),
    (r"a di da|tinh do", "阿弥陀", "Amitabha", ("bud",)),
    (r"dia tang", "地蔵", "Ksitigarbha", ("bud",)),
    (r"la han", "羅漢", "arhat", ("bud",)),
    (r"man da la", "曼荼羅", "mandala", ("bud",)),
    (r"hoa sen|dai sen", "蓮", "lotus", ("bud",)),
    (r"khat thuc|binh bat", "托鉢", "alms bowl", ("bud",)),
    (r"bo de", "菩提樹", "bodhi tree", ("bud",)),
    (r"chep kinh|kinh dien|cuon kinh", "経典", "sutra", ("bud",)),
    (r"bat quai|que dich|kinh dich", "八卦", "bagua", ("fs",)),
    (r"con giap|muoi hai con giap|can chi", "十二支", "zodiac", ("fs",)),
    (r"lich van nien|hoang lich|xem lich", "暦", "almanac", ("fs",)),
    (r"lu huong|bat huong|nen huong|thap huong", "香炉", "incense burner", ("fs", "bud")),
    (r"am duong", "陰陽", "yin yang", ("fs",)),
    (r"ngu hanh", "五行", "five elements", ("fs",)),
    (r"phuong hoang|chim phuong", "鳳凰", "phoenix", ("fs",)),
    (r"trong dong|dong son", "銅鼓", "bronze drum", ("fs",)),
    (r"gom co|gom chu dau|an nam", "安南", "Annam ceramics", ("fs",)),
    (r"la ban|la kinh", None, "compass", ("fs",)),          # 羅盤 chỉ có ở NDL (sách), ColBase 0 -> không JA tự động
)
JPS_AUTO_DBS = ("cobas",)       # Japan Search tự động: chỉ ColBase; NDL (dignl) chỉ qua catalog tuyển tay kèm số trang
JPS_TITLE_REJECT = ("春画", "裸婦", "遊女", "武士", "合戦", "甲冑", "刀", "神社", "鳥居")
SI_TITLE_REJECT = r"skull|cranium|human remains|skeleton|scalp|mummy"
OPENVERSE_PERSON = r"\b(?:portrait|selfie|face|man|woman|girl|boy|child|children|people|monk|nun)\b"
PUBLIC_MIN_LONG_EDGE = 1600     # cạnh dài tối thiểu ảnh công cộng nhận tự động (AIC 843 px bị loại; dùng tay vẫn được)
PUBLIC_MAX_QUERIES_PER_BEAT = 6
PUBLIC_MAX_FETCH_PER_BEAT = 3
PUBLIC_SEARCH_TTL_H = 168       # cache kết quả tìm (chunks_cache/public_search/), quá hạn vẫn dùng khi mạng lỗi
PUBLIC_CATALOGS: tuple[str, ...] = ("library/public_catalog/pd_films_indochine.json", "library/public_catalog/pd_films_prelinger_asia.json",
                                   "library/public_catalog/pd_films_kahn_openbeelden.json", "library/public_catalog/pd_films_usgov_asia.json",
                                   "library/public_catalog/commons_videos_temples.json")   # catalog tuyển tay trong repo (tương đối gốc)
PDVIDEO_CURATED_MAX_S = 10.0
PDVIDEO_CURATED_ALLOW_RISK = False
COMMUNITY_REUSE_WINDOW = 40     # số tập gần nhất cùng kênh không được lặp asset cộng đồng (visual_ledger.community_refs)

# ---------------- video stock nhiều nhà (`pexels_long.prepare` + `hf_stockvideo`, thiết kế 03/12 §2.7, §2.8, §5) ----------------
# Xoay nhà chỉ bật khi shotlist có `rebalance.stock_order` (ghi lúc `rebalance --write`): plan/shotlist đã render không có
# khoá này -> chạy y như cũ (chỉ Pexels). Nhà nào chết (Pixabay bị Cloudflare chặn từ máy Lead 03/12) thì nhà kế.
STOCK_PROVIDERS = ("pexels", "pixabay", "coverr")
STOCK_VIDEO_ORDER = {"fs": ("pixabay", "pexels", "coverr"), "bud": ("pixabay", "pexels", "coverr"),
                     "bud_ancient": ("pixabay", "coverr", "pexels")}
STOCK_MIN_SRC_S = 6.0           # clip nguồn ngắn hơn không cắt được 6 s giữa clip
STOCK_MIN_W, STOCK_MIN_H = 1920, 1080
# Từ trong tags/tiêu đề/mô tả/đường dẫn của clip stock -> loại (so nguyên từ, không phân hoa thường). "all" cho mọi kênh,
# rồi theo kênh (`fs`, `bud`), rồi theo thế giới (`bud_ancient`). Thư viện chặn (media_blocklist) vẫn áp trước.
STOCK_TAG_REJECT = {
    "all": ("hindu", "hinduism", "shiva", "krishna", "vishnu", "ganesha", "ganesh", "iskcon", "iskon", "jain", "jainism",
            "church", "cathedral", "chapel", "mosque", "masjid", "islam", "islamic", "muslim", "christian", "christ", "jesus",
            "crucifix", "bible", "sikh", "gurdwara", "synagogue", "shinto", "torii",
            "ai generated", "portrait", "selfie", "model", "logo", "brand"),
    "fs": ("china", "chinese", "japan", "japanese", "kyoto", "tokyo", "korea", "korean", "thailand", "thai", "india",
           "indian", "bali", "indonesia", "nepal", "tibet", "myanmar", "cambodia"),
    "bud": (),
    "bud_ancient": ("city", "street", "car", "traffic", "skyscraper", "building", "neon", "phone", "tourist", "road"),
}
STOCK_SEARCH_TTL_H = {"pixabay": 24}   # điều khoản API Pixabay buộc cache phản hồi 24 h; Coverr: tới 0 h UTC (URL tải có token)
