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
    # DPLA (PO 04/12): kho gộp thư viện Mỹ; chỉ rightsCategory "Unlimited Re-Use" + danh sách trắng URL quyền (DPLA_RIGHTS)
    "dpla":         {"kind": "community_image", "per_channel": False, "cap": None, "env": "DPLA_KEY"},
    # PO 18/12 (tư liệu thật trước AI): không cần khoá. NASA chỉ khi lời khớp chủ đề trời/sao (THEME_ONLY_SOURCES);
    # LoC + Internet Archive theo PUBLIC_STILL_ORDER, chỉ PD/CC0/CC BY/CC BY-SA (hf_extmedia).
    "nasa":         {"kind": "community_image", "per_channel": False, "cap": None},
    "loc":          {"kind": "community_image", "per_channel": False, "cap": None},
    "archive":      {"kind": "community_image", "per_channel": False, "cap": None},
    # clip stock (PR 2): `pexels_long.prepare` xoay nhà theo `rebalance.stock_order` của shotlist
    "pexels":       {"kind": "community_clip",  "per_channel": False, "cap": None, "env": "PEXELS_API_KEY"},
    "pixabay":      {"kind": "community_clip",  "per_channel": False, "cap": None, "env": "PIXABAY_API_KEY"},       # 100 lệnh/60 s
    # Open Beelden (PO 04/12): phim tư liệu Hà Lan qua OAI-PMH (không có API tìm -> chỉ mục cục bộ), làn pdvideo
    "openbeelden":  {"kind": "community_clip",  "per_channel": False, "cap": None},
    # Coverr: CHỜ PO (thiết kế 03/12 câu hỏi 2) — trang API ghi "free as long as you don't… use the videos for commercial
    # use", trái trang licence. Có thư Coverr xác nhận dùng cho kênh bật kiếm tiền thì đổi thành True.
    "coverr":       {"kind": "community_clip",  "per_channel": False, "cap": None, "env": "COVERR_API_KEY", "enabled": False},
}
# AIC (PO 04/12): IIIF công khai tối đa 843 px -> chỉ vào đường tự động khi phóng to 2× sẵn sàng (PUBLIC_UPSCALE + mô hình
# nạp được) và vai được phóng (PUBLIC_UPSCALE_ROLES); không thì bị bỏ khỏi PUBLIC_STILL_ORDER y như trước.
SOURCE_REGISTRY["aic"] = {"kind": "community_image", "per_channel": False, "cap": None}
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
# PO 02/12: NGUỒN CỘNG ĐỒNG TRƯỚC, AI chỉ lấp phần còn thiếu. "ai_first" = thứ tự cũ (giữ AI tới hết lượt).
# PO 18/12 (mặc định mới, "archival_first"): lấp hình KHÔNG phụ thuộc ảnh AI, câu thiếu media đi lần lượt
#   1. tư liệu thật đúng chủ thể (Commons, bảo tàng, NASA, LoC, Internet Archive...: nguồn `public`, ARCHIVAL_FIRST);
#   2. ảnh AI (còn lượt, hoặc ảnh AI đã soát trong kho `library`);
#   3. b-roll cộng đồng CHUNG hợp cảm xúc câu (Pexels/Pixabay/Coverr, video Commons: BROLL_FALLBACK; truy vấn theo
#      long_media_mix.BROLL_MOOD: trời/mây/sao, thiên nhiên, sinh vật, làng/phố);
#   4. tái dùng ảnh đã có trong tập: crop CHỈ khi cố ý gọi lại mô-típ (CALLBACK / beat có `motif`), còn lại chỉ giữ ảnh
#      beat trước (hold/hold_move); trần REUSE_FILL_CAP giây, `media_plan.py check` cảnh báo khi vượt.
# "community_first" vẫn chọn được bằng `rebalance --priority community_first`.
PRIORITY = "archival_first"
PRIORITIES = ("archival_first", "community_first", "ai_first")
ARCHIVAL_FIRST = {   # bước 1 theo vai (vẫn qua trần `public`, cổng mở bài, CHAR chỉ BUD — COMMUNITY_CHAR_PROFILES)
    "ESTAB":  [("public", "pdvideo"), ("public", "image")],
    "CHAR":   [("public", "image")],
    "INSERT": [("public", "image")],
    "SYMBOL": [("public", "image")],
    "PLACE":  [("public", "image")],
    "BREATH": [("public", "image")],
}
BROLL_FALLBACK = {   # bước 3 theo vai (sau AI + kho); cảnh HF chỉ cho câu có dữ liệu
    "ESTAB":  [("pexels", "video"), ("public", "pdvideo"), ("pexels", "image")],
    "CHAR":   [("pexels", "video"), ("pexels", "image"), ("hf", "scene")],
    "REACT":  [("pexels", "video"), ("pexels", "image")],
    "INSERT": [("pexels", "image"), ("pexels", "video")],
    "SYMBOL": [("pexels", "image"), ("pexels", "video"), ("hf", "scene")],
    "PLACE":  [("pexels", "image"), ("pexels", "video"), ("public", "pdvideo")],
    "BREATH": [("pexels", "image"), ("pexels", "video"), ("public", "pdvideo")],
    "CALLBACK": [],   # gọi lại mô-típ: b-roll chung không thay được -> thẳng bước 4 (reuse/motif)
}
REUSE_FILL_CAP = .10            # bước 4: trần giây tái dùng (archival_first); `--cap reuse=...` của một tập vẫn thắng
REUSE_FILL_GATE = "warn"        # `media_plan.py check` khi tái dùng > REUSE_FILL_CAP: "warn" (in cảnh báo) | "block" (chặn render)
FILL_REUSE_VIAS = ("hold_move", "hold")   # tái dùng KHÔNG crop được phép mọi vai (giữ ảnh beat trước, ≤ 9/14 s)
FILL_MOTIF_VIAS = ("motif",)              # crop lại ảnh của tập: CHỈ beat CALLBACK hoặc có `motif`
FILL_FINAL_CHAIN = (("reuse", "hold"),)   # chốt cuối của archival_first (không còn reuse/estab = crop ảnh ESTAB)


def fill_chain(role: str, motif: bool = False) -> list[tuple[str, str]]:
    """Bước 3 + 4 của thứ tự lấp PO 18/12 cho beat đã hết lượt AI (kho `library` do shotlist chèn đầu)."""
    tail = [("reuse", v) for v in FILL_MOTIF_VIAS] if (motif or role == "CALLBACK") else []
    return list(dict.fromkeys(list(BROLL_FALLBACK.get(role, [])) + tail + [("reuse", v) for v in FILL_REUSE_VIAS]))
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
    "CHAR":     [("reuse", "crop"), ("reuse", "hold_move"), ("public", "image"), ("hf", "scene")],
    "REACT":    [("reuse", "face"), ("reuse", "hold_move"), ("reuse", "hold")],
    "INSERT":   [("reuse", "detail"), ("reuse", "hold_move"), ("pexels", "image"), ("public", "image")],
    "SYMBOL":   [("pexels", "image"), ("public", "image"), ("hf", "scene"), ("reuse", "hold_move"), ("reuse", "crop")],
    "CALLBACK": [("reuse", "motif"), ("reuse", "hold_move")],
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

# ---- reuse TRƯỚC cộng đồng cho vai cụ thể (PO 04/12; tập A3: stock/bảo tàng lệch nghĩa ở câu tả cảnh cụ thể) ----
# CHỈ khi thiếu lượt AI (capacity ảnh < số beat thiếu ảnh; còn lượt thì beat xin ảnh AI mới như cũ, kết quả y như tắt cờ).
# Beat thiếu ảnh có vai trong REUSE_FIRST_ROLES thử ảnh AI của CHÍNH tập (các mục reuse của FALLBACK, trừ hold/pano/estab)
# TRƯỚC bảng COMMUNITY_FIRST. Chỉ đổi thứ tự so với cộng đồng: vai không có nguồn cộng đồng (REACT, CALLBACK, CHAR của FS)
# vẫn xin AI trước rồi mới reuse như cũ. Mọi cổng cũ giữ nguyên (trần reuse, ≤ REUSE_MAX_USES, cách ≥ REUSE_MIN_GAP_LINES
# câu, dHash lúc fill, cấm 0–40 s, SOURCE_RUN_MAX). `()` = tắt (thứ tự cũ: cộng đồng trước mọi vai).
REUSE_FIRST_ROLES = ("CHAR", "REACT", "INSERT", "CALLBACK")
# Vai trừu tượng (cộng đồng trước) nhưng câu TẢ VẬT/NGƯỜI CỤ THỂ — beat có cast, mô-típ, hoặc lời nhắc đạo cụ của bible —
# cũng thử reuse trước. `()` = tắt.
REUSE_FIRST_CONCRETE_ROLES = ("SYMBOL", "PLACE", "BREATH")
REUSE_FIRST_CONCRETE_VIAS = (("reuse", "crop"), ("reuse", "hold_move"))
# Từ điển "câu cụ thể" theo profile (Lead 04/12): beat vai CONCRETE_LEXICON_ROLES mà LỜI hoặc phần riêng của PROMPT ảnh
# (grokbot/<key>/prompt.md) có một từ dưới đây thì coi là câu tả vật/nơi/người cụ thể -> reuse trước cộng đồng như INSERT.
# "vi": khớp trên chữ còn dấu, biên từ; "en": từ tiếng Anh trong prompt (nhận cả số nhiều -s). Gắn tay `concrete: true|false`
# trên beat thắng từ điển. Profile không có dòng = không dùng từ điển.
CONCRETE_LEXICON_ROLES = ("SYMBOL",)
CONCRETE_TERMS = {
    "bud": {
        "vi": ("chén", "bát", "mâm", "chạn", "bếp", "màn", "giường", "chăn", "gối", "đèn", "cửa", "cửa sổ", "phòng", "nhà",
               "sân", "hiên", "bàn", "ghế", "chìa khoá", "chìa khóa", "áo", "tay", "con", "mẹ", "cha", "vợ", "chồng"),
        "en": ("bowl", "kitchen", "mosquito net", "bed", "lamp", "door", "window", "room", "house", "key", "mother", "child"),
    },
}
# Khung cắt theo HỘP CHỦ THỂ (tools/subject_box.py: mặt nạ Vision -> saliency, cache theo sha ảnh) thử trước REUSE_CROPS;
# ảnh không có hộp (hoặc tắt cờ) dùng bảng REUSE_CROPS cũ. Zoom không nhỏ hơn REUSE_SUBJECT_MIN_ZOOM (cắt sâu hơn thì mềm).
REUSE_SUBJECT_CROP = True
REUSE_SUBJECT_MIN_ZOOM = .55
REUSE_SUBJECT_MAX_ZOOM = .8
REUSE_SUBJECT_MIN_EDGE = 720    # ảnh có cạnh ngắn < 720 px: không đo hộp (cắt cận sẽ vỡ) -> bảng cũ

# ---- "giữ + đổi tư thế máy" (`reuse/hold_move`, PO 04/12) ----
# Beat thiếu ảnh NGAY SAU một beat có ảnh AI gốc (cùng chương) giữ ảnh đó; máy đẩy qua các nấc zoom có dừng theo câu
# (`pan.stops` của bridge — không tạo kiểu chuyển động mới). Tổng giây hai beat ≤ HOLD_MOVE_MAX_S, không nối hai lần giữ,
# không trong 0–40 s, không trên clip/parallax. Không tính là một lượt dùng ảnh mới. 0 = tắt.
HOLD_MOVE_MAX_S = 14.0          # ≤ visual_gates.HOLD_MOVING_MAX_S (15) và hyperframes_bridge.PAN_HOLD_MAX_S (20)
HOLD_MOVE_ZOOMS = (1.0, 1.08, 1.16)   # nấc zoom: beat gốc, câu đầu beat giữ, cuối beat giữ (pan.stops nhận 1.0..1.6)
HOLD_VIAS = ("hold", "hold_move")     # các kiểu giữ ảnh beat trước (không phải lượt dùng mới, không nối nhau)
# Khoá trần được phép ghi đè cho MỘT tập (`media_plan.py rebalance <id> --cap pexels=.5`, hoặc `caps_override` trong shotlist)
CAP_KEYS = ("pexels", "pexels_video", "stock_video_per_source", "public", "pdvideo", "hf", "text", "reuse", "library")

# ---- nguồn "kho" (`library/image`, PO 04/12: "vừa dựng AI vừa nối vào kho") ----
# Ảnh AI đã soát của các tập/lô TRƯỚC (library/assets/manifest.jsonl, `library/tools/assets.py`) dùng lại cho beat thiếu ảnh.
# CHỈ khi thiếu lượt AI (như reuse-trước): xếp SAU reuse ảnh của chính tập và TRƯỚC nguồn cộng đồng (lượt cộng đồng-trước
# và bảng FALLBACK của vai). Lượt AI còn trống thì beat kho được trả về AI như beat reuse-trước. Không manifest / tắt cờ /
# `rebalance --no-library` -> shotlist y như trước (không có khoá `library` trong trần, không có `rebalance.library`).
LIBRARY_SOURCE = True
LIBRARY_ROLES = ("INSERT", "SYMBOL", "PLACE", "BREATH")   # CHAR/REACT: mặt người khác tập; CALLBACK: mô-típ của chính bài;
#                                                          ESTAB: ưu tiên chuyển động thật (pexels video / pano) như cũ
LIBRARY_CAP = {"fs": .15, "bud": .15, "bud_ancient": .12}   # trần giây RIÊNG của nguồn kho (không nằm trong CAPS_SET);
#                                                            ghi đè một tập: `--cap library=.2`
LIBRARY_EXCLUDE_USED_DAYS = 60    # = `assets.py find --exclude-used-days`: ảnh đã lên kênh trong N ngày không lấy lại
LIBRARY_MAX_PER_EPISODE = 1       # một ảnh kho chỉ gắn một lần trong một tập
LIBRARY_PHASH_NEAR = 8            # pHash (assets.image_phash) ≤ 8 bit so với ảnh đã có của tập / ảnh kho đã chọn -> bỏ
LIBRARY_MIN_W = 1600              # ảnh kho nhỏ hơn phóng lên 1920 bị mềm
LIBRARY_MIN_ASPECT = 1.3          # chỉ ảnh ngang (ảnh 9:16 của short không vào Long)
LIBRARY_AI_ONLY = False           # True: chỉ ảnh `ai_generated`. False (PO 07/12): thêm ảnh trong kho có giấy phép không bắt
#                                   ghi công (LIBRARY_FREE_LICENSES: PD, CC0, giấy phép Pexels). Ảnh cần ghi công (CC BY, CC BY-SA,
#                                   không rõ giấy phép) vẫn KHÔNG đi đường này (đường cộng đồng lo bằng chứng + credit)
LIBRARY_FREE_LICENSES = ("PD", "CC0", "PEXELS LICENSE")   # so không phân biệt hoa thường với assets.license_family
# Tập lai (PO 07/12): plan ghi `"ancient_lines": [[từ, tới], ...]` (số câu 1-based, gồm cả hai đầu) = các đoạn kể truyện kinh
# ở thế giới Ấn Độ cổ trong một tập bối cảnh hiện đại (vd Đêm nghe: phòng ngủ của bạn + rừng thời Đức Phật). Beat nằm trong
# đoạn ấy lấy ảnh kho theo luật bud_ancient (nhận ảnh thế giới cổ, loại đồ/phố hiện đại); beat ngoài đoạn giữ luật của tập.
LIBRARY_COMMON_SHARE = .15        # từ khoá có ở > 15 % ảnh kho (và > LIBRARY_COMMON_MIN ảnh) = chữ khuôn prompt, không tính
LIBRARY_COMMON_MIN = 6
LIBRARY_IDF_MIN = 1.5             # trọng số tối thiểu của một từ nội dung khớp (×2 cho từ khoá chủ thể = vừa đủ ngưỡng)
LIBRARY_PATH_REJECT = ("thumb", "/samples/", "packaging", "flow_mark", "__c")   # nền thumbnail, ảnh thử, bản cắt `__cN`
LIBRARY_MIN_SCORE = 3.0           # điểm khớp tối thiểu (asset_library.Library.rank); dưới ngưỡng -> beat đi nguồn kế
LIBRARY_AUTO_INGEST = True        # upload_long: ĐĂNG xong (đã qua QA) thì nạp ảnh/clip AI plan đang dùng vào kho (lỗi không chặn)
LIBRARY_MARK_USED = True          # upload_long: đăng xong ghi lần dùng (mark-used) cho ảnh kho + ảnh AI của tập
# Từ trong prompt/tag/tên file của ảnh kho -> loại. "all": tôn giáo khác (BUD: luật kênh; FS cũng không cần); theo profile:
# bud_ancient loại đồ/phố hiện đại. Thư viện chặn (media_blocklist: caption theo scope, id `library:<asset_id>`) vẫn áp.
LIBRARY_TAG_REJECT = {
    "all": ("hindu", "hinduism", "shiva", "krishna", "vishnu", "ganesha", "ganesh", "iskcon", "jain", "jainism", "church",
            "cathedral", "chapel", "mosque", "masjid", "islam", "islamic", "muslim", "christian", "christ", "jesus", "crucifix",
            "bible", "sikh", "gurdwara", "synagogue", "shinto", "torii", "thumbnail", "thumb"),
    "fs": (), "bud": (),
    "bud_ancient": ("city", "street", "car", "traffic", "skyscraper", "neon", "phone", "tourist", "apartment", "modern"),
}
# Ảnh vẽ cho thế giới Ấn Độ cổ (prompt/tag) không vào tập bối cảnh hiện đại, và ngược lại bud_ancient loại từ hiện đại ở trên.
# So trên chữ đã bỏ dấu VÀ đổi "_" thành dấu cách (asset_library._record_text): tag `the_gioi_co` thành "the gioi co".
LIBRARY_ANCIENT_RE = (r"\bancient\b|2500 years|buddha.s time|\bthe[_ ]gioi[_ ]co\b|\bindian? (?:prince|king|queen|palace|village|monk|ascetic)|"
                      r"\b(?:prince|king|queen|palace|chariot|hermitage|ascetic|brahmin|loincloth|jataka\w*)\b")
# Từ điển cầu nối lời Việt (CÒN dấu, biên từ) -> từ khoá tiếng Anh tìm trong prompt/tag/tên file của ảnh kho. Chỉ vật/nơi
# nhìn thấy được, tránh âm tiết đa nghĩa ("con", "tay", "bàn", "cầu", "hương", "lịch" trần). Thêm chủ đề PUBLIC_THEMES (EN).
LIBRARY_GLOSS = {
    "chén": ("bowl", "cup"), "bát cơm": ("bowl",), "chiếc bát": ("bowl",), "cái bát": ("bowl",), "bình bát": ("alms bowl", "bowl"),
    "mâm cơm": ("dinner tray", "meal", "family dinner"), "bữa cơm": ("meal", "dinner"), "đôi đũa": ("chopstick",), "ấm trà": ("teapot", "tea"),
    "chén trà": ("tea", "cup"), "tách trà": ("tea", "cup"), "bếp": ("kitchen", "stove", "hearth"), "chạn": ("cupboard", "kitchen"),
    "giường": ("bed", "bedroom"), "phòng ngủ": ("bedroom", "bed"), "gối": ("pillow",), "tấm chăn": ("blanket",), "chiếc chăn": ("blanket",),
    "màn tuyn": ("mosquito net",), "chiếc màn": ("mosquito net",), "ngọn đèn": ("lamp", "lantern"), "cây đèn": ("lamp",), "đèn dầu": ("oil lamp", "lamp"),
    "đèn ngủ": ("bedside lamp", "lamp"), "đèn lồng": ("lantern",), "ngọn nến": ("candle",), "ánh nến": ("candle", "candlelight"),
    "cửa sổ": ("window",), "khe cửa": ("door",), "cánh cửa": ("door",), "then cửa": ("door",), "cửa gỗ": ("door",), "cổng": ("gate",),
    "chìa khoá": ("key",), "chìa khóa": ("key",), "hiên": ("porch", "veranda"), "bậc thềm": ("step", "doorstep", "porch"),
    "mái ngói": ("roof", "tile"), "sân nhà": ("courtyard", "yard"), "sân chùa": ("courtyard", "pagoda"), "khoảng sân": ("courtyard", "yard"), "ngõ": ("alley", "lane"), "con đường": ("road", "path"),
    "đôi dép": ("sandal", "slipper"), "tấm áo": ("robe", "shirt"), "chiếc áo": ("robe", "shirt"), "cà sa": ("robe",), "y vàng": ("robe",),
    "bàn thờ": ("altar",), "lư hương": ("incense burner", "incense"),
    "nén hương": ("incense",), "khói hương": ("incense", "smoke"), "thắp hương": ("incense",), "nén nhang": ("incense",),
    "chuông": ("bell",), "mõ": ("wooden fish",), "tràng hạt": ("prayer bead", "mala"), "kinh sách": ("sutra", "scripture", "book"),
    "cuốn sách": ("book",), "trang sách": ("book", "page"), "cuốn sổ": ("notebook",), "bức thư": ("letter",), "tờ lịch": ("calendar", "almanac"),
    "cuốn lịch": ("calendar", "almanac"), "đồng hồ": ("clock",), "tấm gương": ("mirror",), "chiếc gương": ("mirror",),
    "hoa sen": ("lotus",), "đài sen": ("lotus",), "sen": ("lotus",), "bồ đề": ("bodhi",), "hoa đào": ("peach blossom",), "hoa mai": ("apricot blossom",),
    "cây tre": ("bamboo",), "luỹ tre": ("bamboo",), "lũy tre": ("bamboo",), "ruộng lúa": ("rice field", "paddy"), "cánh đồng": ("field", "paddy"),
    "chùa": ("pagoda", "temple"), "tượng phật": ("buddha statue", "buddha"), "đức phật": ("buddha",), "nhà sư": ("monk",), "vị sư": ("monk",),
    "tăng đoàn": ("monk",), "bảo tháp": ("stupa",), "trăng": ("moon",), "vầng trăng": ("moon",), "sao trời": ("star",), "mưa": ("rain",),
    "sương": ("mist", "fog"), "núi": ("mountain",), "sông": ("river",), "suối": ("stream",), "rừng": ("forest",), "biển": ("sea", "ocean"),
    "hồ nước": ("lake", "pond"), "ao sen": ("pond", "lotus"), "thuyền": ("boat",), "bình minh": ("dawn", "sunrise"), "hoàng hôn": ("sunset", "dusk"),
    "la bàn": ("compass", "luopan"), "la kinh": ("compass", "luopan"), "bát quái": ("bagua",), "đồng xu": ("coin",), "tiền xu": ("coin",),
    "phong bao": ("red envelope",), "lì xì": ("red envelope",), "bánh chưng": ("banh chung", "rice cake"), "mâm ngũ quả": ("fruit tray", "fruit"),
    "câu đối": ("couplet",), "con rồng": ("dragon",), "con hổ": ("tiger",), "con ngựa": ("horse",), "con trâu": ("buffalo",),
    "con mèo": ("cat",), "con chó": ("dog",), "con gà": ("rooster", "chicken"), "con rắn": ("snake",), "con khỉ": ("monkey",),
    "con dê": ("goat",), "con lợn": ("pig",), "con chuột": ("rat", "mouse"), "con nai": ("deer",), "con voi": ("elephant",), "đàn chim": ("bird",),
    "cánh chim": ("bird",), "máy may": ("sewing machine",), "bản vẽ": ("blueprint", "drawing"), "công trường": ("construction",),
    "ngôi nhà": ("house",), "mái nhà": ("house",), "nền nhà": ("floor",), "bức tường": ("wall",), "cầu thang": ("stair",),
}
# Âm tiết hư từ: bigram lời Việt có một âm tiết ở đây không tính là khớp nội dung.
LIBRARY_VI_STOP = ("của", "một", "những", "các", "là", "và", "đã", "đang", "sẽ", "rất", "cũng", "vừa", "để", "lại", "trong", "ngoài",
                   "trên", "dưới", "này", "ấy", "đó", "kia", "khi", "thì", "mà", "có", "không", "cho", "với", "như", "ra", "vào", "lên",
                   "xuống", "cái", "chiếc", "người", "ta", "tôi", "mình", "họ", "nó", "bạn", "anh", "chị", "ông", "bà", "con", "được",
                   "bị", "phải", "nên", "hay", "hoặc", "nhưng", "vì", "nếu", "rồi", "vẫn", "còn", "chỉ", "mới", "từ", "đến", "tới", "ở",
                   "về", "theo", "bằng", "gì", "nào", "sao", "đâu", "ai", "bao", "nhiêu", "thế", "vậy", "đây", "lúc", "sau", "trước",
                   "nhiều", "ít", "mỗi", "mọi", "cả", "chưa", "chẳng", "đừng", "hãy", "thật", "quá", "lắm", "hơn", "nhất", "điều", "việc",
                   "năm", "ngày", "tháng", "tuổi", "hai", "ba", "bốn", "mười", "thứ", "lần", "đi", "làm", "nói", "biết", "thấy", "muốn")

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
    "bud_ancient": {"CHAR": ("gandhara relief buddha", "ajanta painting", "buddhist relief figures"),
                    "INSERT": ("gandhara relief", "buddhist bronze", "buddhist reliquary"),
                    "SYMBOL": ("buddhist lotus relief", "buddhist relief stupa", "ajanta painting"),
                    "ESTAB": ("stupa relief", "buddhist cave temple"),
                    "PLACE": ("buddhist cave temple",), "BREATH": ("buddhist lotus relief",)},
    "bud": {"CHAR": ("buddhist painting monk", "buddhist relief"), "INSERT": ("buddhist bronze", "buddhist manuscript"),
            "SYMBOL": ("buddhist lotus painting", "buddhist painting"), "ESTAB": ("buddhist temple painting",),
            "PLACE": ("buddhist temple landscape painting",), "BREATH": ("buddhist lotus painting",)},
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
    "bud_ancient": {"CHAR":   ("met", "smithsonian", "japansearch", "cma", "rijksmuseum", "commons"),   # CHAR: không DPLA (ảnh người hiện đại)
                    "INSERT": ("met", "smithsonian", "cma", "japansearch", "aic", "dpla", "commons", "wellcome"),
                    "SYMBOL": ("smithsonian", "met", "rijksmuseum", "japansearch", "cma", "aic", "dpla", "commons"),
                    "*":      ("met", "cma", "smithsonian", "rijksmuseum", "dpla", "commons", "wellcome")},
    "bud":         {"CHAR":   ("smithsonian", "japansearch", "met", "cma", "commons"),
                    "INSERT": ("smithsonian", "japansearch", "met", "cma", "aic", "dpla", "commons", "wellcome", "loc", "archive"),
                    "SYMBOL": ("japansearch", "smithsonian", "met", "cma", "aic", "dpla", "commons", "openverse", "loc", "archive"),
                    "*":      ("smithsonian", "met", "cma", "japansearch", "dpla", "commons", "openverse", "loc", "archive")},
    "fs":          {"INSERT": ("japansearch", "met", "cma", "smithsonian", "aic", "dpla", "commons", "wellcome", "loc", "archive"),
                    "SYMBOL": ("japansearch", "commons", "met", "cma", "wellcome", "smithsonian", "aic", "dpla", "loc", "archive"),
                    "ESTAB":  ("commons", "europeana", "rijksmuseum", "dpla", "openverse", "loc", "archive"),
                    "PLACE":  ("commons", "europeana", "rijksmuseum", "dpla", "openverse", "loc", "archive"),
                    "*":      ("commons", "europeana", "met", "cma")},          # FS "*" = REACT/BREATH: không DPLA
}
OPENVERSE_ROLES_DENY = ("CHAR", "INSERT")
DPLA_ROLES_DENY = ("CHAR", "REACT")     # DPLA: ảnh người hiện đại/tư liệu Mỹ -> không cho vai có mặt người (cả khi rơi về "*")
PEOPLE_ROLES_DENY_SOURCES = ("dpla", "loc", "archive", "nasa")   # kho ảnh tư liệu hiện đại: không cho DPLA_ROLES_DENY
# "theme": chỉ truy vấn bằng từ của PUBLIC_THEMES khớp lời (không có mặc định theo vai)
PUBLIC_QUERY_STYLE = {"smithsonian": "core", "rijksmuseum": "core", "dpla": "core", "japansearch": "ja",
                      "loc": "core", "archive": "core", "nasa": "theme"}    # còn lại: cụm PUBLIC_QUERIES
THEME_ONLY_SOURCES = ("nasa",)   # không nằm trong PUBLIC_STILL_ORDER: chỉ vào thứ tự khi chủ đề khớp lời chỉ định (phần tử 5)
# Tư liệu NASA/LoC/Internet Archive (PO 18/12): tiêu đề + thẻ/chủ đề có người hoặc biển chữ/logo -> bỏ ứng viên.
ARCHIVE_PEOPLE_SIGN_TERMS = (
    r"people", r"persons?", r"portraits?", r"astronauts?", r"cosmonauts?", r"crew", r"men", r"women", r"man", r"woman",
    r"girls?", r"boys?", r"child", r"children", r"families", r"family", r"crowds?", r"faces?", r"selfie", r"group photo",
    r"signs?", r"signage", r"billboards?", r"posters?", r"logos?", r"insignia", r"advertis\w*", r"newspapers?", r"lettering",
    r"text", r"banners?", r"flags?",
)
# NASA (review 18/12): ảnh thiên văn THUẦN. Tiêu đề + thẻ + mô tả có đồ/hoạt động hiện đại -> loại; tiêu đề + thẻ phải có ít
# nhất một từ thiên văn (NASA_ASTRO_TERMS).
NASA_REJECT_TERMS = (
    r"illustrations?", r"artist'?s? concepts?", r"concepts?", r"renderings?", r"animations?", r"maps?", r"mapping",
    r"diagrams?", r"charts?", r"graphs?", r"infographics?", r"spacecraft", r"satellites?", r"iss", r"space station",
    r"rovers?", r"rockets?", r"launch\w*", r"mars", r"dragon", r"spacex", r"boeing", r"starliner", r"orion", r"artemis",
    r"shuttle", r"events?", r"evening", r"ceremony", r"gala", r"awards?", r"conference", r"visit\w*", r"tours?",
    r"exhibits?", r"astronauts?", r"kennedy", r"infrastructure", r"mission", r"hardware", r"test(?:ing)?", r"engineers?",
    r"facility", r"buildings?", r"aircraft", r"planes?", r"balloons?", r"instruments?", r"telescope", r"antennas?",
)
NASA_ASTRO_TERMS = (r"moon", r"lunar", r"full moon", r"supermoon", r"stars?", r"starry", r"milky way", r"galax\w*",
                    r"nebula\w*", r"night sky", r"sky", r"aurora\w*", r"comet", r"meteors?", r"eclipse", r"constellations?")
NASA_PROFILES = ("fs", "bud")   # bud_ancient: không NASA (bỏ khỏi chủ đề trời/sao bên dưới)
# Internet Archive (review 18/12): chỉ collection tuyển (bảo tàng) HOẶC bản ghi có subject; tiêu đề kiểu tên file -> loại.
ARCHIVE_COLLECTIONS = ("clevelandart", "metropolitanmuseum", "smithsonian", "brooklynmuseum")
ARCHIVE_FILENAME_TITLE = r"^\s*(?:img|image|photo|pic|dsc|dscn|dcim|p|pxl|screenshot)[\s_-]*\d[\d\s_-]*(?:\.\w{3,4})?\s*$"
# Internet Archive (review #916 chạy thật): ảnh chụp hiện đại (năm >= ARCHIVE_MODERN_YEAR trong tiêu đề/ngày, hoặc ngày đủ
# dd.mm.yyyy / yyyy-mm-dd) và tiêu đề dạng sự kiện (Anh/Đức) -> loại.
ARCHIVE_MODERN_YEAR = 1950
ARCHIVE_EVENT_TERMS = (
    r"events?", r"festivals?", r"exhibitions?", r"opening", r"ceremony", r"concerts?", r"conferences?", r"meetings?",
    r"weddings?", r"party", r"parade", r"visit", r"tour", r"workshop", r"seminar", r"celebration", r"anniversary",
    r"veranstaltung\w*", r"(?!mani)\w*fest", r"feier\w*", r"ausstellung\w*", r"eröffnung\w*", r"konzert\w*", r"tagung\w*",
    r"messe", r"besuch\w*", r"jubiläum\w*", r"hochzeit\w*", r"gottesdienst\w*", r"umzug", r"empfang",
)
LOC_NKR_BEFORE_YEAR = 1929   # LoC "No known restrictions": chỉ nhận khi tác phẩm trước năm này (PD tại Mỹ theo năm)
PUBLIC_CORE_TERMS = {
    "bud_ancient": {"CHAR": ("Gandhara", "Buddha", "bodhisattva"), "INSERT": ("Buddhist reliquary", "Gandhara", "stupa"),
                    "SYMBOL": ("stupa", "Buddhist lotus", "Borobudur"), "*": ("Buddha", "Borobudur")},
    "bud": {"CHAR": ("Buddha", "bodhisattva", "arhat"), "INSERT": ("sutra", "Buddhist"), "SYMBOL": ("Buddhist lotus", "Buddhist mandala"), "*": ("Buddha",)},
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
# (regex trên lời đã fold, từ JA | (nhiều từ) | None, từ lõi EN | (nhiều từ), profile áp dụng[, nguồn thử TRƯỚC])
# Nhiều từ (PO 04/12, đa ngôn ngữ): mỗi từ là một truy vấn. Phần tử thứ 5 (tuỳ chọn) = nguồn được đưa lên đầu thứ tự khi
# chủ đề khớp (vd la bàn phong thuỷ -> Wellcome "Feng shui geometric compass", CC BY 4.0).
PUBLIC_THEMES = (
    (r"gandhara|kien da la", "ガンダーラ", "Gandhara", ("bud", "bud_ancient")),
    (r"cuoc doi duc phat|dan sinh|xuat gia|thanh dao", "仏伝", "Buddha life", ("bud", "bud_ancient")),
    (r"thap|bao thap|xa loi", "仏塔", "stupa", ("bud", "bud_ancient")),
    (r"tien than|ban sinh", "本生", "jataka", ("bud", "bud_ancient")),
    (r"thich ca|duc phat|the ton", ("釈迦", "佛"), "Buddha", ("bud",)),
    (r"tuong phat|pho tuong", "仏像", ("Buddha statue", "Buddha"), ("bud",)),
    (r"bo tat", "菩薩", "bodhisattva", ("bud",)),
    (r"ngoi chua|chua chien|danh lam|tu vien", None, "Buddhist temple", ("bud",)),
    (r"niet ban", "涅槃", "parinirvana", ("bud",)),
    (r"quan am|quan the am", ("観音", "觀音"), ("Guanyin", "Avalokiteshvara"), ("bud",)),
    (r"a di da|tinh do", "阿弥陀", "Amitabha", ("bud",)),
    (r"dia tang", "地蔵", "Ksitigarbha", ("bud",)),
    (r"la han", "羅漢", "arhat", ("bud",)),
    (r"man da la", "曼荼羅", "mandala", ("bud",)),
    (r"hoa sen|dai sen", "蓮", "lotus", ("bud",)),
    (r"khat thuc|binh bat", "托鉢", "alms bowl", ("bud",)),
    (r"bo de", "菩提樹", "bodhi tree", ("bud",)),
    (r"chep kinh|kinh dien|cuon kinh|kinh sach", ("経典", "佛經"), "sutra", ("bud",)),
    (r"bat quai|que dich|kinh dich", "八卦", "bagua", ("fs",)),
    (r"con giap|muoi hai con giap|can chi", "十二支", "zodiac", ("fs",)),
    (r"lich van nien|hoang lich|xem lich", "暦", "almanac", ("fs",)),
    (r"lu huong|bat huong|nen huong|thap huong", "香炉", "incense burner", ("fs", "bud")),
    (r"am duong", "陰陽", "yin yang", ("fs",)),
    (r"ngu hanh", "五行", "five elements", ("fs",)),
    (r"phuong hoang|chim phuong", "鳳凰", "phoenix", ("fs",)),
    (r"trong dong|dong son", "銅鼓", "bronze drum", ("fs",)),
    (r"gom co|gom chu dau|an nam", "安南", "Annam ceramics", ("fs",)),
    (r"la ban|la kinh", None, ("feng shui compass", "luopan", "geomantic compass"), ("fs",), ("wellcome",)),   # 羅盤: ColBase 0 (chỉ NDL) -> không JA tự động
    (r"phong thuy", "風水", ("feng shui", "geomancy"), ("fs",)),     # khớp rất nhiều câu FS: không đẩy nguồn lên đầu
    (r"kham du|dia ly phong thuy|thay dia ly", "堪輿", ("geomancy", "feng shui"), ("fs",), ("wellcome",)),
    # PO 18/12: trời/sao/vũ trụ -> ảnh thật NASA (PD) trước; NASA chỉ vào thứ tự qua dòng này (THEME_ONLY_SOURCES)
    (r"bau troi|vom troi|tinh tu|vi sao|ngoi sao|sao bang|sao choi|thien ha|ngan ha|dai ngan ha|vu tru|mat trang|"
     r"mat troi|nhat thuc|nguyet thuc|trang tron|trang khuyet", None, ("night sky", "Milky Way", "Moon", "stars"),
     ("fs", "bud"), ("nasa",)),
)
JPS_AUTO_DBS = ("cobas",)       # Japan Search tự động: chỉ ColBase; NDL (dignl) chỉ qua catalog tuyển tay kèm số trang
JPS_TITLE_REJECT = ("春画", "裸婦", "遊女", "武士", "合戦", "甲冑", "刀", "神社", "鳥居")
SI_TITLE_REJECT = r"skull|cranium|human remains|skeleton|scalp|mummy"
OPENVERSE_PERSON = r"\b(?:portrait|selfie|face|man|woman|girl|boy|child|children|people|monk|nun)\b"
PUBLIC_MIN_LONG_EDGE = 1600     # cạnh dài tối thiểu ảnh công cộng nhận tự động (AIC 843 px bị loại; dùng tay vẫn được)
# Phóng to 2× bằng AI (PO 04/12): ảnh công cộng có cạnh dài trong [PUBLIC_UPSCALE_MIN, PUBLIC_MIN_LONG_EDGE) được phóng
# đúng 2× (Real-ESRGAN x2plus cục bộ, hf_upscale.py) rồi kiểm lại như ảnh thường (cỡ, dHash). KHÔNG cho vai có mặt người
# (CHAR/REACT: AI bịa nét mặt). Thiếu spandrel/torch/trọng số -> bỏ qua phóng to, sàn 1600 như cũ.
PUBLIC_UPSCALE = True
PUBLIC_UPSCALE_MIN = 800
PUBLIC_UPSCALE_ROLES = ("ESTAB", "PLACE", "INSERT", "SYMBOL", "BREATH")
# Chặn bản phóng to bị nhoè: phương sai Laplace (xám 0–255, đo trên ảnh thu về cạnh dài 1024) dưới ngưỡng -> bỏ ứng viên.
# Ảnh rõ nét đo 04/12 thường > 100; ảnh mờ/nền trơn < 20.
PUBLIC_UPSCALE_MIN_SHARPNESS = 20.0
PUBLIC_UPSCALE_ONLY_SOURCES = ("aic",)   # nguồn chỉ có ảnh nhỏ: không phóng được thì bỏ khỏi thứ tự nguồn
# Nhà cung cấp bị chặn MỌI nơi (PO 04/12): Science Museum Group (UK) -- hiện vật bộ Wellcome của họ (17 la bàn phong thuỷ)
# là CC BY-NC-SA; cùng hiện vật do Wellcome Collection chụp là CC BY 4.0 (nguồn wellcome, dùng được). So regex không phân
# hoa thường trên provider / dataProvider / source / credit (Openverse, Europeana, DPLA, Commons).
PROVIDER_DENY = (r"science[\s_-]*museum",)   # "Science Museum Group", "sciencemuseum", "science_museum", "Science-Museum"


def provider_denied(*texts) -> bool:
    import re   # noqa: PLC0415  (chỉ stdlib)
    return any(re.search(p, str(t or ""), re.I) for p in PROVIDER_DENY for t in texts)
PUBLIC_MAX_QUERIES_PER_BEAT = 6
PUBLIC_MAX_FETCH_PER_BEAT = 3
PUBLIC_SEARCH_TTL_H = 168       # cache kết quả tìm (chunks_cache/public_search/), quá hạn vẫn dùng khi mạng lỗi
PUBLIC_CATALOGS: tuple[str, ...] = ("library/public_catalog/pd_films_indochine.json", "library/public_catalog/pd_films_prelinger_asia.json",
                                   "library/public_catalog/pd_films_kahn_openbeelden.json", "library/public_catalog/pd_films_usgov_asia.json",
                                   "library/public_catalog/commons_videos_temples.json",
                                   "library/public_catalog/pd_films_openbeelden.json")   # catalog tuyển tay trong repo (tương đối gốc)
PDVIDEO_CURATED_MAX_S = 10.0
PDVIDEO_CURATED_ALLOW_RISK = False
# DPLA (PO 04/12): luôn gửi rightsCategory="Unlimited Re-Use" VÀ chỉ nhận URL quyền trong danh sách trắng dưới (so tiền tố,
# bỏ http/https). NKC, InC, UND, NC/ND, chữ tự do -> loại.
DPLA_RIGHTS = {
    "creativecommons.org/publicdomain/mark/": "Public Domain Mark 1.0",
    "creativecommons.org/publicdomain/zero/": "CC0",
    "creativecommons.org/licenses/by/": "CC BY",
    "creativecommons.org/licenses/by-sa/": "CC BY-SA",
    "rightsstatements.org/vocab/noc-us/": "No Copyright - United States",
}
# Tư liệu lưu trữ (DPLA, Open Beelden): loại nội dung chiến tranh / quân sự / bạo lực thuộc địa (so regex nguyên từ, không
# phân hoa thường, trên tiêu đề + chủ đề + mô tả + nhà cung cấp). Thêm mục ở đây; thư viện chặn (media_blocklist) vẫn áp.
ARCHIVE_REJECT_TERMS = (
    r"wars?", r"wartime", r"warships?", r"military", r"militar\w*", r"army", r"armies", r"navy", r"naval", r"marines?",
    r"soldiers?", r"troops?", r"combat", r"battles?", r"battlefield", r"bomb\w*", r"weapons?", r"guns?", r"rifles?",
    r"artillery", r"refugees?", r"viet ?cong", r"napalm", r"helicopters?", r"training bn", r"infantry", r"regiment",
    r"airborne", r"veterans?", r"prisoners? of war", r"pow", r"casualt\w*", r"execution", r"massacre",
    # tiếng Hà Lan (Open Beelden): oorlog, leger, soldaten, politionele acties, KNIL, bombardement, vluchtelingen...
    r"\w*oorlog\w*", r"leger\w*", r"soldaten", r"militair\w*", r"politionele", r"knil", r"mariniers?", r"bombardement\w*",
    r"wapens?", r"gevecht\w*", r"strijdkrachten", r"vluchteling\w*", r"bezetting", r"interneringskamp\w*", r"jappenkamp\w*",
    r"troepen", r"vliegdekschip", r"oorlogsschip\w*", r"executie\w*",
)
# Open Beelden (PO 04/12, phim tư liệu, làn pdvideo): chỉ mục cục bộ từ OAI-PMH, làm mới tối đa mỗi tuần. Bộ EUscreen loại
# (điều khoản phi thương mại). Chỉ PDM/CC0/CC BY/CC BY-SA. Profile bud_ancient không dùng (phim thế kỷ 20).
OPENBEELDEN_REFRESH_DAYS = 7
OPENBEELDEN_PAGES_PER_RUN = 5   # `fill --online`: chỉ mục thiếu/cũ -> thu tiếp tối đa 5 trang (~500 bản ghi, ~15 s) mỗi lần chạy
OPENBEELDEN_DENY_SETS = ("euscreen",)
PDVIDEO_SOURCES = {"fs": ("commons", "openbeelden"), "bud": ("commons", "openbeelden"), "bud_ancient": ("commons",)}
OPENBEELDEN_QUERIES = {"fs": ("Indochina", "Java", "rijst", "Batavia", "China"),
                       "bud": ("boeddha", "tempel", "Borobudur", "pagode", "Bali")}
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
    "bud_ancient": ("city", "street", "car", "traffic", "skyscraper", "building", "neon", "phone", "tourist", "road",
                    "man", "woman", "person", "people", "fence", "bridge"),   # chỉ stock: ảnh bảo tàng hay có "City of ...", "Man and Woman"
}
STOCK_SEARCH_TTL_H = {"pixabay": 24}   # điều khoản API Pixabay buộc cache phản hồi 24 h; Coverr: tới 0 h UTC (URL tải có token)

# ---------------- look: thống nhất tông (thiết kế 04/12, PR 1; vibe/CLIP vào PR 2) ----------------
# Tắt mặc định (PO 04/12): bật theo tập bằng `media_plan.py look <id> --on --write`; PO duyệt tờ look_sheet của tập mẫu rồi
# mới đổi LOOK_NEW_SHOTLISTS = True. Plan/shotlist không có `look` chạy y như trước.
LOOK_NEW_SHOTLISTS = False        # True: `shotlist --write` thêm sl["look"] cho shotlist MỚI
LOOK_PROFILES_FILE = "library/look/profiles.json"
# Tone mặc định cho tập MỚI bật look (04/12 docs/research/2026-12-04-look-strength-research.md "Chốt"): fs.2/bud.2. Shotlist đã
# ghi `look.tone` (fs.1/bud.1) giữ id đó khi chạy lại `look --on` (id đã phát hành không đổi số).
LOOK_DEFAULT = {"fs": {"tone": "fs.2", "vibe": "fs.1"}, "bud": {"tone": "bud.2", "vibe": "bud.1"},
                "bud_ancient": {"tone": "bud.2", "vibe": "bud_ancient.1"}}   # vibe chỉ ghi khi id có trong profiles (PR 2)
LOOK_TONE_SKIP_KINDS = ("asset",)                 # sơ đồ ngũ hành: màu là thông tin
LOOK_GENTLE = {"bud": ("CHAR", "INSERT", "SYMBOL"), "bud_ancient": ("CHAR", "INSERT", "SYMBOL")}   # vai -> gentle (nguồn bảo tàng)
LOOK_GENTLE_KINDS = ("museum", "commons", "ext", "openverse")
# Ảnh Phật/Bồ Tát (PO 04/12: luôn gentle, không bao giờ đơn sắc/ký ức; MỌI kênh, mọi nguồn trừ asset). PR 1 nhận theo tên /
# tiêu đề / chú thích asset (sidecar của fetcher), prompt EN của ảnh AI và lời beat; PR 2 thêm phép thử CLIP. So trên chuỗi
# đã bỏ dấu (shotlist.fold), có ranh giới từ; KHÔNG có "phat" trần (phát triển, hình phạt...) -> "phật" xét trên chuỗi CÒN dấu.
LOOK_BUDDHA_RE = (r"\b(?:buddha\w*|buddhis\w*|boeddha\w*|bouddha\w*|bodhisattva\w*|arhats?|luohans?|lohans?|tathagata|guanyin|"
                  r"kwan ?yin|kannon|avalokite\w*|amitabha|amida|daibutsu|jizo|tara|vairocana|bhaisajyaguru|s?h?akyamuni|"
                  r"maitreya|duc phat|tuong phat|phat thich ca|phat a di da|phat di lac|phat giao|bo tat|quan the am|"
                  r"quan am|a la han|nhu lai|the ton(?! tai)|thich ca|a di da)\b|佛|仏|菩薩|菩萨|観音|观音|如来|羅漢|罗汉")
LOOK_BUDDHA_RAW_RE = r"\bphật\b"   # trên chuỗi còn dấu (NFC, chữ thường)
LOOK_BUDDHA_TEXT_ROLES = ("CHAR", "INSERT", "SYMBOL", "ESTAB")   # ảnh AI vẽ cho câu: lời beat nói tới Phật -> gentle
LOOK_BUDDHA_TEXT_RE = r"\b(?:duc phat|the ton(?! tai)|nhu lai|bo tat|quan am|quan the am|tat dat da|thich ca|a di da|phat di lac)\b"
LOOK_ARCHIVAL_KINDS = ("pdvideo", "museum", "commons", "ext", "openverse")   # chỉ nhóm này được coi là "tư liệu đen trắng"
MEMORY_BLOCK_MIN, MEMORY_BLOCK_MAX = 2, 3
MEMORY_SECONDS_PER_BLOCK = 600    # tối đa 1 khối / 10 phút
MEMORY_MIN_GAP_S = 180
OPENING_ARCHIVAL_MIN_H = 720      # 0–40 s: phim tư liệu phải ≥ 720 dòng gốc và có màu
LOOK_OPENING_RETRIES = 3          # 0–40 s: số ứng viên công cộng thử lại khi ứng viên bị loại (đen trắng / < 720 dòng)
LOOK_TONE_DRIFT = {"L": 22.0, "ab": 14.0}   # cổng look_lech_tong: |ΔL| hoặc hypot(Δa, Δb) sau tone so tham chiếu

# ---------------- look PR 2: lọc vibe (CLIP) + đạo diễn khối ký ức (thiết kế 04/12 §2.4, §3, §4.5) ----------------
# Chỉ chạy khi shotlist có `look.vibe` (id trong library/look/profiles.json "vibe"); look không vibe / không look -> như cũ.
# PO 04/12: vibe chạy SHADOW (chấm + cảnh báo, không loại) 3 tập đầu mỗi kênh; enforce chỉ bằng sửa cấu hình (id vibe mới
# `mode: enforce`) khi ≤ 2 % ảnh tốt bị loại oan trên ~200 ảnh có nhãn/kênh (`look_calibrate.py dist`).
LOOK_MAX_FETCH_PER_BEAT = 5       # thay PUBLIC_MAX_FETCH_PER_BEAT (3) khi vibe ở chế độ enforce (ứng viên bị loại tốn lượt)
LOOK_VIBE_SKIP_ROLES = ("DATA", "KEY", "QUOTE", "CHAPTER")   # không chấm
# Lead 04/12 (nghiên cứu "look-strength": stock trời xanh ban ngày / quá sáng loại ở khâu chọn, không cố grade): lọc tất
# định cho ứng viên stock (Pexels/Pixabay/Coverr, ảnh + clip) khi tập bật vibe. None = theo `look.vibe_mode` (enforce ->
# loại, shadow -> chỉ cảnh báo để PO xem trước); True/False = ép bất kể vibe_mode.
LOOK_STOCK_BRIGHT_REJECT = None
LOOK_STOCK_BRIGHT = {"L": 55.0,          # L* trung bình (thu 256 px; clip: trung vị khung 20/50/80 %) > 55 -> quá sáng
                     "sky_frac": 0.30,   # ≥ 30 % điểm 1/3 trên là "trời xanh ban ngày" -> loại
                     "sky_b": -12.0, "sky_L": 45.0}   # điểm trời xanh: b* ≤ −12, L* ≥ 45, |a*| ≤ 20
# Ảnh Phật theo CLIP (PO 04/12: luôn gentle): chỉ THÊM gentle, regex PR 1 vẫn là chốt chính. Mọi kênh; mọi nguồn trừ asset.
LOOK_BUDDHA_CLIP = True
# Khối ký ức do đạo diễn chọn theo LỜI (shotlist.rebalance(look=...), §4.5 bước A). Khớp trên lời NFC chữ thường CÒN DẤU
# (review 04/12, 12.669 câu thật: bản bỏ dấu khớp nhầm "có nhận/có nhãn" -> cổ nhân, "câu hỏi ấy/sám hối ấy" -> hồi ấy,
# "chào đời trước" -> đời trước, và ~450 năm sinh FS "sinh năm 1991"). Năm chỉ tính trong khung lịch sử ("những năm 1930",
# "thập niên 1940"), 1800–1979, và KHÔNG khi ngay trước là sinh/tuổi/mệnh/mạng/nam/nữ (MEMORY_YEAR_BLOCK).
MEMORY_CUES = (r"(?<!\w)(?:ngày xưa|thuở xưa|thuở ấy|thuở trước|xưa kia|hồi ấy|hồi đó|thời pháp thuộc|ông bà ta|cổ nhân|"
               r"tương truyền|(?<!chào )(?<!ra )đời trước|thế kỷ trước)(?!\w)")
MEMORY_YEAR_CUE = r"(?<!\w)(?:những năm|thập niên|thập kỷ)\s+(?:18\d\d|19[0-7]\d)(?!\w)"
MEMORY_YEAR_BLOCK = r"(?:sinh|tuổi|mệnh|mạng|nam|nữ)\W*(?:\w+\W+){0,2}$"   # 3 từ ngay trước cụm năm
MEMORY_PROFILES = ("fs", "bud")   # bud_ancient: không khối ký ức (phim tư liệu thế kỷ 20 lệch thời Ấn Độ cổ)
MEMORY_ROLES = ("ESTAB", "PLACE", "BREATH", "SYMBOL", "INSERT")
MEMORY_STOP_ROLES = ("DATA", "KEY", "QUOTE", "CHAPTER", "REACT", "CALLBACK", "CHAR")   # mở rộng nhóm dừng ở các vai này
