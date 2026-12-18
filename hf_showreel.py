"""Showreel kho hiệu ứng video dài (longform.js): mọi họ hiệu ứng chạy đủ số lần để bộ chọn
đi qua hết các biến thể. Không TTS: wav im lặng + manifest tự dựng, phụ đề là
tên hiệu ứng. Chạy từ gốc repo: python hf_showreel.py [draft|looks]"""
import json, os, subprocess, sys
from pathlib import Path

OUT = Path("output/cl_staging/reel"); OUT.mkdir(parents=True, exist_ok=True)
STEP = 4.0
L = [
 "**Kho hiệu ứng video dài**",
 "Vòng mười hai con giáp — lối vào một.", "Quan hệ vẽ ra đúng lúc được nhắc tới.",
 "Bố cục ảnh tự luân phiên.",
 "**Sơ đồ ngũ hành**",
 "Ngũ hành nạp âm — lối vào một.", "Thẻ năm sinh lật, mũi tên sinh khắc.",
 "Video nền tràn khung.",
 "Thẻ năm sinh — biến thể một.",
 "Danh sách — biến thể một.", "Mục sau hiện khi được nhắc tới.",
 "Bố cục ảnh thứ ba.",
 "**Dòng thời gian mười hai năm**",
 "Điểm sáng chạy qua từng mốc năm.", "Mốc hiện tại tô vàng.",
 "So sánh hai vế — thẻ mở như sách.", "Vế phải vào khi được nhắc tới.",
 "Con số lớn đếm lên cùng vòng.",
 "Bố cục ảnh thứ tư.",
 "Vòng mười hai con giáp — lối vào hai.", "Tam hợp và lục hợp.",
 "Thẻ năm sinh — biến thể hai.",
 "Danh sách — biến thể hai.", "Bật lên từ đáy như lò xo.",
 "Bố cục ảnh thứ năm.",
 "**Phần bốn của video**",
 "Vòng mười hai con giáp — lối vào ba.", "Xung và tam hình.",
 "Thẻ năm sinh — biến thể ba.",
 "Danh sách — biến thể ba.", "Mục đang nói sáng lên.",
 "Ngũ hành nạp âm — lối vào hai.", "Bước thứ hai.",
 "Bố cục ảnh thứ sáu.",
 "**Phần năm của video**",
 "Bố cục ảnh thứ bảy.",
 "Video nền thứ hai.",
 "**Phase A: nét vẽ tay và kính**",
 "Người xưa xem năm xung là **lời nhắc thận trọng**, không phải một bản án.",
 "Hình là **vướng mắc**, còn phá là **gián đoạn** giữa chừng.",
 "Tuổi Tuất giữ **chữ tín** làm điểm tựa trong năm này.",
 "Ảnh ghim bảng, dán băng keo.",
 "Thẻ kính trên ảnh tràn khung.",
 "Vòng tròn vẽ tay quanh năm sinh.",
 "Danh sách có bút dạ quang.", "Mục đang đọc được tô.",
 "Bố cục ảnh cuối.",
 "Hết showreel.",
]
n = len(L)
media = {
 "4": {"kind": "image", "query": "zodiac wheel chinese temple ceiling", "reveal": "iris"},
 "8": {"kind": "video", "query": "goat on mountain"},
 "12": {"kind": "image", "query": "red lanterns lunar new year", "reveal": "wipe"},
 "19": {"kind": "image", "query": "old temple courtyard morning", "reveal": "rise"},
 "25": {"kind": "image", "query": "vietnamese family gathering elderly", "reveal": "iris"},
 "34": {"kind": "image", "query": "asian water buffalo close up", "reveal": "wipe"},
 "36": {"kind": "image", "query": "calm lake morning mist", "reveal": "rise"},
 "37": {"kind": "video", "query": "clouds timelapse mountain"},
 "42": {"kind": "image", "query": "hand turning calendar page", "layout": "pinned"},
 "43": {"kind": "image", "query": "red lanterns night festival", "layout": "full"},
 "47": {"kind": "image", "query": "incense sticks burning smoke close up", "reveal": "wipe"},
}
yrs = [{"yr": "1970", "sub": "Canh Tuất"}, {"yr": "1982", "sub": "Nhâm Tuất"}, {"yr": "1994", "sub": "Giáp Tuất"}]
lst = lambda t: {"type": "list", "title": t, "items": [{"text": "Đọc kỹ giấy tờ"}, {"text": "Làm từng bước nhỏ"}, {"text": "Giữ chữ tín"}]}
visuals = {
 "2": {"type": "wheel", "title": "VÒNG 12 CON GIÁP", "steps": [{"at": 2, "rel": "focus", "chi": ["Tuất"], "label": "TUỔI TUẤT"},
       {"at": 3, "rel": "pha", "chi": ["Tuất", "Mùi"], "label": "LỤC PHÁ"}], "until": 3},
 "6": {"type": "elements", "year": {"element": "Thủy", "label": "2027 · THIÊN HÀ THỦY"}, "steps": [
       {"at": 6, "from": "Kim", "to": "Thủy", "kind": "sinh", "card": {"yr": "1970", "sub": "Canh Tuất", "note": "Thoa Xuyến Kim"}, "pill": "KIM SINH THỦY"},
       {"at": 7, "from": "Thủy", "to": "Hỏa", "kind": "khac", "card": {"yr": "1994", "sub": "Giáp Tuất", "note": "Sơn Đầu Hỏa"}, "pill": "THỦY KHẮC HỎA"}], "until": 7},
 "9": {"type": "years", "items": yrs},
 "10": dict(lst("LIST 1"), until=11),
 "14": {"type": "timeline", "title": "VÒNG MƯỜI HAI NĂM", "items": [{"yr": "1982"}, {"yr": "1994"}, {"yr": "2006"}, {"yr": "2018"},
       {"yr": "2027", "label": "Đinh Mùi", "now": True}], "until": 15},
 "16": {"type": "compare", "title": "HÌNH & PHÁ", "left": {"eyebrow": "TAM HÌNH", "title": "Vướng mắc", "body": "Giấy tờ, lời qua tiếng lại", "badge": "HÌNH"},
       "right": {"eyebrow": "LỤC PHÁ", "title": "Gián đoạn", "body": "Việc đang làm dễ dở dang", "badge": "PHÁ", "at": 17}, "until": 17},
 "18": {"type": "stat", "value": 12, "suffix": "", "label": "NĂM MỘT VÒNG CON GIÁP"},
 "20": {"type": "wheel", "steps": [{"at": 20, "rel": "tamhop", "chi": ["Dần", "Ngọ", "Tuất"]},
       {"at": 21, "rel": "luchop", "chi": ["Mão", "Tuất"]}], "until": 21},
 "22": {"type": "years", "items": yrs},
 "23": dict(lst("LIST 2"), until=24),
 "27": {"type": "wheel", "steps": [{"at": 27, "rel": "xung", "chi": ["Thìn", "Tuất"]},
       {"at": 28, "rel": "tamhinh", "chi": ["Sửu", "Tuất", "Mùi"]}], "until": 28},
 "29": {"type": "years", "items": yrs},
 "30": dict(lst("LIST 3"), until=31),
 "39": {"type": "quote", "variant": "page", "source": "Lời người xưa"},
 "40": {"type": "quote", "variant": "kinetic"},
 "41": {"type": "quote", "variant": "glass", "source": "Tóm ý"},
 "44": {"type": "years", "items": [{"yr": "1958", "sub": "Mậu Tuất"}, {"yr": "1982", "sub": "Nhâm Tuất", "mark": True}, {"yr": "2006", "sub": "Bính Tuất"}]},
 "45": dict(lst("DẠ QUANG"), until=46),
 "32": {"type": "elements", "year": {"element": "Thủy", "label": "2027"}, "steps": [
       {"at": 32, "from": "Thủy", "to": "Mộc", "kind": "sinh", "card": {"yr": "1958", "sub": "Mậu Tuất", "note": "Bình Địa Mộc"}, "pill": "THỦY SINH MỘC"},
       {"at": 33, "from": "Thủy", "to": "Thủy", "kind": "hoa", "card": {"yr": "1982", "sub": "Nhâm Tuất", "note": "Đại Hải Thủy"}, "pill": "BÌNH HÒA"}], "until": 33},
}
if len(sys.argv) > 2 and sys.argv[2] == "c":  # chỉ Phase C: chữ theo nghĩa, minh hoạ SVG, thẻ kết shader
    OUT = Path("output/cl_staging/reel_c"); OUT.mkdir(parents=True, exist_ok=True)
    L = ["**Phase C**", "Mọi thứ đều **vô thường**.", "Một khoảnh khắc **tỉnh thức**.", "Tuổi Sửu gặp **xung** Thái Tuế.",
         "Chữ **phá** làm việc dở dang.", "Nước chảy như **dòng sông**.", "Khi lòng **buồn** và nặng trĩu.",
         "Cơn **giận** như ngọn lửa.", "Mọi hành trình **bắt đầu** từ một bước.",
         "Con đường một điểm tụ.", "Mặt trời lên sau núi.", "Hoa sen nở trên mặt nước.", "Trăng khuyết và mây trôi.",
         "Ngôi nhà và la bàn.", "Hẹn gặp lại."]
    n = len(L)
    media = {}
    visuals = {str(i): {"type": "word"} for i in range(2, 10)}
    for i, sc in zip(range(10, 15), ["road", "sunrise", "lotus", "moon", "house"]):
        visuals[str(i)] = {"type": "illus", "scene": sc}
    visuals["15"] = {"type": "endcard", "text": "Đăng ký kênh", "sub": "MỖI NGÀY MỘT BÀI SUY NGẪM"}
if len(sys.argv) > 2 and sys.argv[2] == "g":  # bản đồ vùng + mặt cắt (hf_geo_region; cần dữ liệu ở VIENEU_GEO_DATA)
    OUT = Path("output/cl_staging/reel_g"); OUT.mkdir(parents=True, exist_ok=True)
    L = ["**Bản đồ vùng**", "Toàn vùng Quảng Bình, nền địa hình.", "Ghim rơi đúng lúc được nhắc.",
         "Camera phóng vào Đồng Hới.", "Đường thử vẽ dần, mũi tên thử.", "Vùng ước định nét đứt.",
         "Camera lùi ra.", "Mặt cắt độ cao, tây sang đông.", "Mốc hiện khi được nhắc.", "Hết."]
    n = len(L)
    media = {}
    visuals = {
     "2": {"type": "region", "title": "QUẢNG BÌNH", "bbox": [106.05, 17.20, 107.05, 17.80], "source": "showreel", "certainty": "thử",
           "camera": [{"center": [106.55, 17.50], "zoom": 1}, {"at": 4, "center": [106.62, 17.45], "zoom": 2.4},
                      {"at": 7, "center": [106.55, 17.50], "zoom": 1.1}],
           "pins": [{"name": "Quảng Bình Quan", "lon": 106.62405, "lat": 17.46334, "at": 3},
                    {"name": "Cửa Gianh", "lon": 106.49105, "lat": 17.70121, "at": 3, "side": "left"}],
           "lines": [{"name": "Đường thử", "sub": "không phải vị trí lũy", "kind": "wall", "at": 5, "certainty": "C", "label": [106.585, 17.475],
                      "coords": [[106.6260, 17.4834], [106.6235, 17.4700], [106.6170, 17.4560], [106.6050, 17.4420]]},
                     {"kind": "arrow", "at": 5, "coords": [[106.50, 17.66], [106.55, 17.58], [106.60, 17.50]]}],
           "areas": [{"name": "Vùng thử", "center": [106.58, 17.43], "r_km": 1.5, "at": 6}], "until": 7},
     "8": {"type": "profile", "title": "MẶT CẮT ĐỒNG HỚI", "from": [106.45, 17.463], "to": [106.70, 17.463], "source": "showreel",
           "marks": [{"label": "Quảng Bình Quan", "lon": 106.62405, "lat": 17.463, "at": 9}], "until": 9},
    }
if len(sys.argv) > 2 and sys.argv[2] == "m":  # ticket #52: mỗi preset một cảnh + một cảnh chia 3 shot
    OUT = Path("output/cl_staging/reel_m"); OUT.mkdir(parents=True, exist_ok=True)
    STEP = 5.0  # câu ~4.85s: đủ min_s của slow_zoom/parallax (4s); 3 câu cuối giữ ~14.8s
    L = [
        "Zoom chậm vào bờ cọc.",
        "Lia tới người cầm la bàn.",
        "Đẩy gần mặt la bàn.",
        "Hai lớp trôi lệch nhau.",
        "Vòng sáng quanh người trên thuyền.",
        "Kéo ra, viền tối tan dần.",
        "Nhịp một, zoom chậm.",
        "Nhịp hai, đẩy gần.",
        "Nhịp ba, vòng sáng.",
    ]
    n = len(L)
    # focus: đúng số tools/subject_box.py in ra (Vision), không gõ ước lượng.
    citadel = [0.6059, 0.0393, 0.3917, 0.8332]
    compass = [0.0, 0.1222, 0.7165, 0.8778]
    bow = [0.1722, 0.0436, 0.3032, 0.9564]
    wall = [0.6334, 0.203, 0.3666, 0.7853]
    def still(path, preset, focus=None, layout="full"):
        spec = {"kind": "local", "path": path, "layout": layout, "preset": preset}
        if focus:
            spec["focus"] = focus
        return spec
    media = {
        "1": still("output/cl_staging/long/research/ai_media/gpt/stakes.png", "slow_zoom"),
        "2": still("output/cl_staging/long/research/ai_media/gpt/citadel.png", "pan_focus", citadel),
        "3": still("output/cl_staging/long/research/ai_media/gpt/compass.png", "push_detail", compass),
        "4": still("output/cl_staging/long/research/ai_media/gpt_long/historian.png", "parallax", layout="depth"),
        "5": still("output/cl_staging/long/research/ai_media/gpt/bow.png", "highlight", bow),
        "6": still("output/cl_staging/long/research/ai_media/gpt/fleet.png", "reveal"),
        "7": {"kind": "local", "path": "output/cl_staging/long/research/ai_media/gpt_long/wall.png",
              "layout": "full", "focus": wall,
              "shots": [{"at": 7, "preset": "slow_zoom"},
                        {"at": 8, "preset": "push_detail"},
                        {"at": 9, "preset": "highlight", "focus": wall}]},
    }
    visuals = {}
if len(sys.argv) > 2 and sys.argv[2] in ("k", "kinetic"):  # 8 preset chữ theo nhịp (#59 / #86b)
    OUT = Path("output/cl_staging/reel_k"); OUT.mkdir(parents=True, exist_ok=True)
    STEP = 5.0
    L = [
        "Ngược lại, số bốn là **tứ**, nghe gần với chữ tử là chết.",
        "Hãy để ý: đây là **chơi chữ** dựa vào âm đọc của từ.",
        "Trận lớn trên sông Bạch Đằng năm một nghìn hai trăm tám mươi tám.",
        "Theo truyện kể: khi ấy Đức Phật đang ở tinh xá **Kỳ Viên**.",
        "Không phải vì vua sợ, mà vì ở bên ngoài thì dễ **hiệu triệu**.",
        "Thử thách đầu tiên năm một nghìn hai trăm tám mươi tám.",
        "Một chiều nhìn ngắm **mặt trăng** sáng trên mặt nước hồ.",
        "Vì sao một con thỏ lại tự nhảy vào ngọn lửa đang cháy?",
    ]
    n = len(L)
    media = {}
    visuals = {
        "1": {"type": "word", "preset": "kinetic_punch", "text": "Số bốn · là tứ",
              "font": "Be Vietnam Pro", "entrance": 0.36, "emphasis": 0.26, "hold": 0.12},
        "2": {"type": "word", "preset": "keyword_spotlight", "font": "Be Vietnam Pro",
              "text": "chơi chữ", "entrance": 0.46, "emphasis": 0.32},
        "3": {"type": "stat", "preset": "number_impact", "value": 1288, "from": 1276,
              "plain": True, "label": "Bạch Đằng", "entrance": 0.46, "emphasis": 0.32},
        "4": {"type": "quote", "preset": "quote_reveal", "font": "Lora", "source": "Truyện kể",
              "entrance": 0.62, "emphasis": 0.4, "hold": 0.05},
        "5": {"type": "compare", "preset": "contrast_split",
              "left": {"eyebrow": "KHÔNG PHẢI", "title": "Không phải vì sợ", "body": "Không phải vì vua sợ."},
              "right": {"eyebrow": "Ở BÊN NGOÀI", "title": "Ở bên ngoài", "body": "Dễ hiệu triệu thiên hạ."},
              "entrance": 0.46, "emphasis": 0.32, "hold": 0.15},
        "6": {"type": "word", "preset": "decode_reveal", "text": "1288",
              "font": "Be Vietnam Pro", "entrance": 0.46, "emphasis": 0.32},
        "7": {"type": "word", "preset": "image_text_fusion", "text": "MẶT TRĂNG",
              "src": "assets/kinetic86_compass.png", "font": "Be Vietnam Pro", "entrance": 0.46, "emphasis": 0.32},
        "8": {"type": "ask", "preset": "question_answer", "font": "Be Vietnam Pro",
              "text": "Vì sao thỏ nhảy vào lửa?", "answer": "Không ai đẩy chú.",
              "entrance": 0.62, "emphasis": 0.4},
    }
if len(sys.argv) > 2 and sys.argv[2] in ("s1", "s2", "s3"):  # #258: bộ style bổ sung, 3 cảnh style xen câu thường mỗi cuộn
    import hf_style_demo
    OUT = Path(f"output/cl_staging/reel_{sys.argv[2]}"); OUT.mkdir(parents=True, exist_ok=True)
    STEP = hf_style_demo.STEP
    L = list(hf_style_demo.REELS[sys.argv[2]]["lines"])
    n = len(L)
    media = {}
    visuals = json.loads(json.dumps(hf_style_demo.REELS[sys.argv[2]]["visuals"]))
MOTION_V2 = len(sys.argv) > 2 and sys.argv[2] == "v2"
if MOTION_V2:  # chuyển động Long v2 (hf_motion_v2): HUD tự ẩn, letterbox PHỎNG DỰNG, light_leak/flash có lý do, cắt thẳng
    OUT = Path("output/cl_staging/reel_v2"); OUT.mkdir(parents=True, exist_ok=True)
    STEP = 4.0
    L = [
        "**Phần một: chuyển động mới**",
        "Năm 1995 ngôi chùa còn nguyên vẹn.",
        "Một bảng kê ba dòng.",
        "Con số chạm đích đúng lúc đọc.",
        "Mọi thứ đổi thay theo năm tháng.",
        "Đến năm 2003 mọi thứ đã khác.",
        "Cảnh phỏng dựng thứ nhất.",
        "Cảnh phỏng dựng thứ hai, chung thanh đen.",
        "Vì sao lại như thế?",
        "Ảnh sau câu hỏi được loé trắng.",
        "**Phần hai: thanh tiêu đề trở lại**",
        "Hết bản thử chuyển động.",
    ]
    n = len(L)
    from hyperframes_bridge import REPO_ROOT as REPO   # ảnh AI nằm ở kho của checkout chính (output/ ngoài git)
    img = lambda k, **kw: {"kind": "local", "path": str(REPO / f"output/cl_staging/long/research/ai_media/bw_c1_axathe/ai_b00{k}.png"),
                           "layout": "full", "cine": {"cam": "push_in"}, "credit": " ", **kw}
    media = {"2": img(1), "6": img(2), "7": img(3, label="PHỎNG DỰNG"), "8": img(4, label="PHỎNG DỰNG"),
             "10": img(5), "12": img(6)}
    visuals = {
        "3": {"type": "ledger", "title": "BẢNG KÊ", "cols": ["MỤC", "GHI CHÚ"],
              "rows": [{"cells": ["Một", "dòng thường"], "at": 3, "word": "bảng"},
                       {"cells": ["Hai", "dòng thường"], "at": 3, "word": "ba"},
                       {"cells": ["Chốt", "dòng nổi bật"], "hot": True, "at": 3, "word": "dòng"}]},
        "4": {"type": "stat", "value": 108, "label": "HẠT CHUỖI", "at": 4, "word": "đích"},
        "9": {"type": "ask", "text": "Vì sao lại như thế?"},
    }
REALM = len(sys.argv) > 2 and sys.argv[2] == "realm"
extra_opts = {}
if REALM:  # trục cõi (hf_realm + realm/realm_axis.js): đi LÊN cõi người -> Tứ Thiên Vương, đi XUỐNG -> khổ cảnh; pace listen
    OUT = Path("output/cl_staging/reel_realm"); OUT.mkdir(parents=True, exist_ok=True)
    STEP = 4.0
    L = [
        "Ở làng quê, người ta sống một đời rất bình thường.",
        "Ai cũng mang theo một câu hỏi về nơi mình sẽ tới.",
        "**Tứ Thiên Vương và trời Ba Mươi Ba**",
        "Bốn vị vua trời giữ bốn phương của cõi này.",
        "Một ngày ở đây bằng năm mươi năm của người.",
        "**Địa ngục và các sứ giả của trời**",
        "Đáy bản đồ không phải chỗ để doạ ai cả.",
        "Chỉ là ba sứ giả mà ai cũng đã từng gặp.",
    ]
    n = len(L)
    from hyperframes_bridge import REPO_ROOT as REPO   # ảnh AI ở kho của checkout chính (output/ ngoài git)
    AI = REPO / "output/cl_staging/long/research/ai_media"
    img = lambda rel, **kw: {"kind": "local", "path": str(AI / rel), "layout": "full", "cine": {"cam": "push_in"},
                             "credit": " ", **kw}
    media = {"1": img("bud_ngaquy/ai_b001.png"), "4": img("bud_adida/ai_b047.png"), "7": img("bud_ngaquy/ai_b205.png")}
    visuals = {}
    extra_opts = {"motion_policy": "v2", "pace_profile": "listen", "realm_axis": {
        "levels": 31, "open": {"level": 5}, "chapter_variant": "axis",
        "chapters": {"3": {"level": 6, "sub": "tầng trời thấp nhất"},
                     "6": {"level": [1, 4], "dir": "down", "via": "ember", "sub": "bốn đường khổ"}}}}
(OUT / "reel.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
durs = [(6.5 if REALM and l.startswith("**") else STEP) for l in L]   # realm: thẻ chương dài như mốc nghỉ chương 2,5 s
t0s = [sum(durs[:k]) for k in range(len(L))]
segs = [{"start": round(t0s[k], 3), "end": round(t0s[k] + durs[k] - .15, 3), "text": l.replace("**", "")} for k, l in enumerate(L)]
TOTAL = sum(durs)
wav = OUT / "reel.wav"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(TOTAL), str(wav)], check=True)
wav.with_suffix(".json").write_text(json.dumps({"duration_s": TOTAL, "segments": segs}, ensure_ascii=False), encoding="utf-8")
(OUT / "reel.media.json").write_text(json.dumps(media, ensure_ascii=False), encoding="utf-8")
(OUT / "reel.visuals.json").write_text(json.dumps(visuals, ensure_ascii=False), encoding="utf-8")
opts_path = OUT / "reel.opts.json"
opts_path.write_text(json.dumps({"wordts": True, **({"motion_policy": "v2"} if MOTION_V2 else {}), **extra_opts},
                                ensure_ascii=False), encoding="utf-8")
cmd = [sys.executable, "hyperframes_bridge.py", "--script", str(OUT / "reel.txt"), "--wav", str(wav), "--series", "bud" if REALM else "fs",
       "--style", "ember_long" if REALM else "laban_long", "--lane", "long", "--footer", "Kho hiệu ứng — bản xem thử",
       "--bgm", os.environ.get("HF_BGM") or "bgm/comfortable_mystery_4.mp3", "--bgm-gain", "0.5",   # HF_BGM: worktree không có bgm/ (ngoài git)
       "--opts", str(opts_path),
       "--media", str(OUT / "reel.media.json"), "--visuals", str(OUT / "reel.visuals.json"),
       "--output", str(OUT / "showreel.mp4"), "--quality", sys.argv[1] if len(sys.argv) > 1 else "looks"]
if not media:
    i = cmd.index("--media"); del cmd[i:i + 2]
print(" ".join(cmd[:4]), "...", flush=True)
sys.exit(subprocess.run(cmd).returncode)
