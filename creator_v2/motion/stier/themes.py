"""Giao diện theo kênh cho bộ dựng S-tier (build.py) -- MỘT bộ dựng, nhiều kênh.

"case" = kênh Hình Sự (CL): hồ sơ lưu trữ cắt dán, giữ NGUYÊN mọi mặc định cũ.
"mim"  = Mind in the Machine: phòng thí nghiệm tối, lưới mảnh, nhấn xanh cyan,
         giọng riêng, nhạc nền CC BY dưới giọng đọc, Beat Text kiểu công nghệ.
"ck"   = Biểu Đồ Biết Nói (tài chính cá nhân): nền xanh than #0a1426 như logo, vàng #fbbf24
         = giá tham chiếu, xanh lá tăng / đỏ giảm, cảnh "chart" (cột / đường), giọng Xuân Vĩnh.

Spec chọn bằng "theme": "mim" (không ghi = "case"). Thiết kế + lý do (2 vòng
Grok): docs/channels/mind-in-the-machine/2026-10-06-stier-design.md.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MUSIC_DIR = ROOT / "output" / "music"
MUSIC_LEDGER = ROOT / "data" / "variety" / "mim_music.json"

# Nhạc Kevin MacLeod (incompetech.com), CC BY 4.0 -- ghi công trong mô tả.
# Tải 06/10/2026 vào output/music/ (gitignore). Content ID có thể báo claim:
# tác giả cho phép, gỡ bằng dòng ghi công; Studio chặn thì bỏ bài đó khỏi pool.
MIM_TRACKS = {
    "bit_shift.mp3": "Bit Shift",
    "digital_lemonade.mp3": "Digital Lemonade",
    "inspired.mp3": "Inspired",
    "chill_wave.mp3": "Chill Wave",
    "hyperfun.mp3": "Hyperfun",
    "ouroboros.mp3": "Ouroboros",
    "hackbeat.mp3": "Hackbeat",
    "equatorial_complex.mp3": "Equatorial Complex",
    "late_night_radio.mp3": "Late Night Radio",
    "wallpaper.mp3": "Wallpaper",
    "ice_flow.mp3": "Ice Flow",
    "investigations.mp3": "Investigations",
    "deliberate_thought.mp3": "Deliberate Thought",
    "voxel_revolution.mp3": "Voxel Revolution",
    "space_jazz.mp3": "Space Jazz",
    "ultralounge.mp3": "Ultralounge",
    "blip_stream.mp3": "Blip Stream",
    "pixelland.mp3": "Pixelland",
    "electrodoodle.mp3": "Electrodoodle",
    "getting_it_done.mp3": "Getting it Done",
    "newer_wave.mp3": "Newer Wave",
    "cool_vibes.mp3": "Cool Vibes",
    "funkorama.mp3": "Funkorama",
    "montauk_point.mp3": "Montauk Point",
}

# Kênh CK (06/10/2026): KHÔNG tải bài mới -- dùng lại các bài MacLeod đã có trong output/music/,
# chỉ những bài êm / tò mò / ấm (bỏ Digital Lemonade, Hyperfun: quá nhí nhảnh cho chuyện tiền bạc).
# Sổ chọn nhạc riêng của kênh (data/variety/ck_music.json) -> không xoay vòng chung với MIM.
CK_TRACKS = {   # thư viện RIÊNG kênh CK (06/10/2026) -- không dùng chung nhạc MIM (tránh lặp nhạc giữa các kênh)
    "local_forecast_elevator.mp3": "Local Forecast - Elevator",
    "lobby_time.mp3": "Lobby Time",
    "easy_lemon.mp3": "Easy Lemon",
    "daily_beetle.mp3": "Daily Beetle",
    "carefree.mp3": "Carefree",
    "backbay_lounge.mp3": "Backbay Lounge",
    "wholesome.mp3": "Wholesome",
    "dreamer.mp3": "Dreamer",
    "airport_lounge.mp3": "Airport Lounge",
    "bossa_antigua.mp3": "Bossa Antigua",
    "george_street_shuffle.mp3": "George Street Shuffle",
    "sidewalk_shade.mp3": "Sidewalk Shade",
    "somewhere_sunny.mp3": "Somewhere Sunny",
    "marty_gots_a_plan.mp3": "Marty Gots a Plan",
    "carpe_diem.mp3": "Carpe Diem",
    "life_of_riley.mp3": "Life of Riley",
    "pamgaea.mp3": "Pamgaea",
    "sincerely.mp3": "Sincerely",
    "thinking_music.mp3": "Thinking Music",
    "hep_cats.mp3": "Hep Cats",
    "faster_does_it.mp3": "Faster Does It",
    "bass_walker.mp3": "Bass Walker",
    "apero_hour.mp3": "Apero Hour",
    "opportunity_walks.mp3": "Opportunity Walks",
    "no_frills_salsa.mp3": "No Frills Salsa",
    "onion_capers.mp3": "Onion Capers",
}
CK_MUSIC_LEDGER = ROOT / "data" / "variety" / "ck_music.json"

# GH-463: nhãn biên tập theo tên + feel Incompetech; Lead đo mật độ nhịp/độ sáng phổ 17/11 khớp (upbeat = nhịp dày nhất).
MIM_MOODS = {
    "bit_shift.mp3": "tense",
    "digital_lemonade.mp3": "upbeat",
    "inspired.mp3": "wonder",
    "chill_wave.mp3": "calm",
    "hyperfun.mp3": "upbeat",
    "ouroboros.mp3": "tense",
    "hackbeat.mp3": "upbeat",
    "equatorial_complex.mp3": "tense",
    "late_night_radio.mp3": "light",
    "wallpaper.mp3": "upbeat",
    "ice_flow.mp3": "calm",
    "investigations.mp3": "tense",
    "deliberate_thought.mp3": "calm",
    "voxel_revolution.mp3": "upbeat",
    "space_jazz.mp3": "jazz",
    "ultralounge.mp3": "jazz",
    "blip_stream.mp3": "wonder",
    "pixelland.mp3": "upbeat",
    "electrodoodle.mp3": "upbeat",
    "getting_it_done.mp3": "upbeat",
    "newer_wave.mp3": "upbeat",
    "cool_vibes.mp3": "jazz",
    "funkorama.mp3": "upbeat",
    "montauk_point.mp3": "calm",
}
CK_MOODS = {
    "local_forecast_elevator.mp3": "jazz",
    "lobby_time.mp3": "jazz",
    "easy_lemon.mp3": "light",
    "daily_beetle.mp3": "upbeat",
    "carefree.mp3": "upbeat",
    "backbay_lounge.mp3": "jazz",
    "wholesome.mp3": "light",
    "dreamer.mp3": "calm",
    "airport_lounge.mp3": "jazz",
    "bossa_antigua.mp3": "jazz",
    "george_street_shuffle.mp3": "jazz",
    "sidewalk_shade.mp3": "light",
    "somewhere_sunny.mp3": "light",
    "marty_gots_a_plan.mp3": "light",
    "carpe_diem.mp3": "light",
    "life_of_riley.mp3": "upbeat",
    "pamgaea.mp3": "wonder",
    "sincerely.mp3": "calm",
    "thinking_music.mp3": "tense",
    "hep_cats.mp3": "jazz",
    "faster_does_it.mp3": "upbeat",
    "bass_walker.mp3": "jazz",
    "apero_hour.mp3": "jazz",
    "opportunity_walks.mp3": "light",
    "no_frills_salsa.mp3": "upbeat",
    "onion_capers.mp3": "upbeat",
}

# Kênh Phật Giáo (BUD, 09/10/2026): Short TikTok/YT "chữa lành" -- nhạc MacLeod chậm, ấm, đã có sẵn trong output/music/.
# Sổ chọn nhạc riêng (data/variety/bud_music.json) -> không xoay vòng chung với MIM/CK.
# 09/10/2026: mở rộng thành 9 bài chậm/êm cho hệ thống đa dạng (motion/stier/bud_variety.py chọn bài theo format).
BUD_TRACKS = {
    "healing.mp3": "Healing",
    "at_rest.mp3": "At Rest",
    "clean_soul.mp3": "Clean Soul",
    "floating_cities.mp3": "Floating Cities",
    "fluidscape.mp3": "Fluidscape",
    "perspectives.mp3": "Perspectives",
    "frost_waltz.mp3": "Frost Waltz",
    "ether_vox.mp3": "Ether Vox",
    "arcadia.mp3": "Arcadia",
}
BUD_MUSIC_LEDGER = ROOT / "data" / "variety" / "bud_music.json"

# 23/10/2026: mastering giọng RIÊNG kênh CL (Anh Khôi có xung buzz > 5 kHz theo từng chu kỳ cao độ -> khán giả chê "sẹt sẹt",
# docs/pm/2026-10-22-cl-am-thanh-set-set.md). Chủ kênh nghe và chọn bản 'fx_proposed': bỏ +2,5 dB @3,2 kHz, shelf −5 dB từ 5 kHz,
# low-pass 9 kHz, attack 5 -> 15 ms. Dùng chung cho Short (theme "case") và Long CL (build_long._channels). MIM/CK/BUD giữ nguyên.
VOICE_FX_CL = ("highpass=f=70,equalizer=f=200:t=q:w=1:g=-2,highshelf=f=5000:g=-5,lowpass=f=9000:poles=2,"
               "deesser=i=0.4,acompressor=threshold=-20dB:ratio=3:attack=15:release=150:makeup=2")

THEMES = {
    "case": {"voice": "Anh Khôi", "accent": "#e2402d", "sound": "drone", "pools": None, "js": {}, "voice_fx": VOICE_FX_CL},
    "mim": {
        "voice": "Thanh Bình",          # chủ kênh chọn 12/10/2026 (nam, Bắc, kể chuyện; trước đó: Hải Đăng)
        "img_license": "by",            # Commons: PD/CC0 + CC BY có ghi công (không BY-SA); thêm NASA:<id>
        "accent": "#22d3ee",
        "sound": "music",
        "music_gain": 0.16,
        "music_moods": MIM_MOODS,
        "allowed_music_moods": frozenset({"calm", "tense", "wonder"}),
        # Beat Text kiểu công nghệ (docs/channels/mind-in-the-machine/2026-10-06-stier-design.md):
        # - dòng lớn được đọc trọn -> "sync" (từng chữ hiện đúng lúc đọc, beatfx.apply_sync);
        #   còn lại MỖI DÒNG MỘT KIỂU: rise/blur/slice/flicker.
        # - "type" = dòng lệnh terminal (dấu nhắc "> ", canh trái) -> CHỈ khi spec ghi "fx":"type".
        # - "glitch" ở đây là glitch trên chữ (BEAT.glitch), không phải SLAM.glitch rung #stage.
        # - không redact/stamp/tape (chất hồ sơ hình sự).
        "pools": {"N": ["rise", "blur", "slice", "flicker"], "A": ["marker", "outline", "flicker", "glitch"],
                  "S": ["rise", "blur", "flicker"], "D": ["scramble", "rise"],
                  "X": ["punch", "zoom", "slice", "outline"], "per_line": True, "sync": True},
        # Gửi sang casefile.js (window.CASE.theme)
        "js": {"cls": "theme-mim", "frame": "print", "tone": "color", "pop": True, "karaoke": True,
               "prompt": True, "drift": True,
               "labels": {"unit": "NGÀY", "file": "GIẢI MÃ"}},
    },
    # Biểu Đồ Biết Nói (docs/channels/chung-khoan/2026-10-06-positioning.md mục 4): Short 9:16 "1 con số".
    # Như "mim" (nhạc CC BY, karaoke, Beat Text theo dòng) nhưng tiết chế hơn: không flicker/glitch
    # (chuyện tiền bạc -- không giật gân), CSS riêng theme-ck.css, nhạc + sổ nhạc riêng.
    "ck": {
        "voice": "Ngọc Huyền",          # chủ kênh chọn 12/10/2026: cùng giọng dẫn video dài CK (trước đó: Xuân Vĩnh)
        "gap": 0.5,                     # Xuân Vĩnh đọc nhanh (~4,1–4,6 từ/s): 0,5 s lặng giữa các câu cho số kịp "ngấm"
        "img_license": "by",
        "accent": "#fbbf24",            # vàng = giá tham chiếu trên bảng giá VN (logo_a)
        "sound": "music",
        "music_gain": 0.14,             # nhạc thấp hơn MIM một chút: lời + số là chính
        "tracks": CK_TRACKS,
        "music_moods": CK_MOODS,
        # CK (Lead 17/11, đo mật độ nhịp): jazz lounge nhẹ hợp tài chính; chỉ bỏ upbeat.
        "allowed_music_moods": frozenset({"calm", "tense", "wonder", "light", "jazz"}),
        "ledger": CK_MUSIC_LEDGER,
        "pools": {"N": ["rise", "blur", "slice"], "A": ["marker", "outline"],
                  "S": ["rise", "blur"], "D": ["scramble", "rise"],
                  "X": ["punch", "zoom", "outline"], "per_line": True, "sync": True},
        "js": {"cls": "theme-ck", "css": "theme-ck.css", "frame": "print", "tone": "color", "pop": True,
               "karaoke": True, "drift": True, "labels": {"unit": "THÁNG", "file": "SỐ LIỆU"}},
    },
    # Gridcard (GH #727, style_sheet từ video mẫu): MIM với diện mạo "thẻ giao diện nổi trên sàn lưới 3D" -- cùng giọng/nhạc/mood như mim,
    # phụ đề từng từ trong ô trắng + từ khoá vàng (theme-gridcard.css), cảnh riêng "ucard". Không flicker/glitch.
    "gridcard": {
        "voice": "Thanh Bình",
        "img_license": "by",
        "accent": "#ffd400",
        "sound": "music",
        "music_gain": 0.16,
        "music_moods": MIM_MOODS,
        "allowed_music_moods": frozenset({"calm", "tense", "wonder"}),
        "pools": {"N": ["rise", "blur"], "A": ["marker", "outline"], "S": ["rise", "blur"], "D": ["scramble", "rise"],
                  "X": ["punch", "zoom", "outline"], "per_line": True, "sync": True},
        "js": {"cls": "theme-gridcard", "css": "theme-gridcard.css", "frame": "print", "tone": "color", "pop": False,
               "karaoke": False, "drift": False, "labels": {"unit": "NGÀY", "file": "GIẢI MÃ"}},
    },
    # Phật Giáo (BUD): ấm, tĩnh, một màu nhấn vàng nghệ trên nền nâu trầm (theme-bud.css). Giọng nữ "Ngọc Huyền"
    # (giọng của 35 bundle BUD). Beat Text tiết chế: không flicker/glitch/slice (không giật gân với lời Phật dạy).
    "bud": {
        "voice": "Ngọc Huyền",
        "img_license": "by",
        "accent": "#f5b041",
        "sound": "music",
        "music_gain": 0.2,
        "tracks": BUD_TRACKS,
        "ledger": BUD_MUSIC_LEDGER,
        "pools": {"N": ["rise", "blur"], "A": ["marker", "outline"],
                  "S": ["rise", "blur"], "D": ["scramble", "rise"],
                  "X": ["zoom", "punch", "outline"], "per_line": True, "sync": True},
        "js": {"cls": "theme-bud", "css": "theme-bud.css", "frame": "print", "tone": "color", "pop": True,
               "karaoke": True, "drift": False, "labels": {"unit": "NGÀY", "file": "LỜI PHẬT DẠY"}},
    },
}


def theme(spec: dict) -> dict:
    name = spec.get("theme", "case")
    if name not in THEMES:
        raise SystemExit(f"theme lạ {name!r} (có: {', '.join(THEMES)})")
    return THEMES[name]


def pick_track(slug: str, pool: list[str], ledger: Path = MUSIC_LEDGER) -> str:
    """Nhạc cho `slug`: đã chọn rồi thì giữ (dựng lại ra y hệt); chưa thì bài lâu
    chưa dùng nhất trong `pool`. Ghi sổ NGAY sau mỗi lần chọn (Grok: dựng song song
    đọc cùng một sổ sẽ chọn trùng -- dựng MIM tuần tự)."""
    led = json.loads(ledger.read_text(encoding="utf-8")) if ledger.exists() else {"picks": []}
    for p in led["picks"]:
        if p["slug"] == slug and p["file"] in pool:
            return p["file"]
    last = {p["file"]: i for i, p in enumerate(led["picks"])}
    choice = min(pool, key=lambda f: (last.get(f, -1), pool.index(f)))
    led["picks"].append({"slug": slug, "file": choice})
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text(json.dumps(led, ensure_ascii=False, indent=1), encoding="utf-8")
    return choice


def track_offset(slug: str, file: str, need: float) -> int:
    """Giây bắt đầu trong bài nhạc cho `slug` (tất định theo slug): mỗi Short lấy một ĐOẠN khác của bài, không phải lúc nào
    cũng 25 giây đầu. Bước 15 giây, chừa đủ `need` giây + 5 giây cuối bài."""
    import subprocess, zlib
    try:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(MUSIC_DIR / file)], capture_output=True, text=True).stdout.strip())
    except (ValueError, OSError):
        return 0
    steps = int(max(0, dur - need - 5) // 15)
    return 15 * (zlib.crc32(slug.encode()) % (steps + 1)) if steps > 0 else 0


def music_filter(gain: float, quiet: list[tuple[float, float]], duck_ratio: float = 6, sfx_gain: float = 0.5) -> str:
    """filter_complex: [1]=giọng, [2]=sfx, [3]=nhạc. Thông số trộn của video dài
    (build_long.mix_chapter): nhạc ~0.16, nén theo giọng 0.03/6/40/600, cảnh
    `question` gần như tắt nhạc (khoảng lặng là cú đấm), loudnorm SAU khi trộn."""
    duck = "".join(f",volume=enable='between(t,{a - 0.1:.2f},{z:.2f})':volume=0.12" for a, z in quiet)
    return ("[1:a]aresample=48000,pan=stereo|c0=c0|c1=c0,apad,asplit=3[v][vk][vk2];"
            f"[2:a]volume={sfx_gain:g}[s0];[s0][vk]sidechaincompress=threshold=0.05:ratio=4:attack=20:release=300[s];"
            f"[3:a]aresample=48000,volume={gain}{duck}[m0];"
            f"[m0][vk2]sidechaincompress=threshold=0.03:ratio={duck_ratio:g}:attack=40:release=600[m];"
            "[v][s][m]amix=inputs=3:weights='1 1 1':normalize=0:duration=first,"
            "loudnorm=I=-14:TP=-1.5:LRA=11,"
            "aresample=192000,alimiter=limit=0.78:level=0,aresample=48000[a]")   # 26/10/2026: chặn đỉnh thật (như build_long)


def tracks(th: dict) -> dict:
    """Bài nhạc của một theme (mặc định: bộ MIM, như trước khi có theme "ck")."""
    return th.get("tracks", MIM_TRACKS)


def available_music(spec: dict, th: dict) -> tuple[str | None, list[str]]:
    """Bài chỉ định hợp lệ và pool mặc định có file, đã lọc mood theo kênh."""
    available = [f for f in tracks(th) if (MUSIC_DIR / f).exists()]
    explicit = spec.get("music") if spec.get("music") in available else None
    if "music_moods" in th:
        available = [f for f in available if th["music_moods"].get(f) in th["allowed_music_moods"]]
    return explicit, available


def select_music(spec: dict, th: dict, slug: str) -> str:
    explicit, pool = available_music(spec, th)
    if explicit:
        return explicit
    if not pool:
        raise SystemExit(f"không có file nhạc nền hợp mood trong {MUSIC_DIR} -- kiểm tra trước khi render")
    return pick_track(slug, pool, th.get("ledger", MUSIC_LEDGER))


def music_credit(file: str) -> str:
    return (f"Music: \"{({**CK_TRACKS, **MIM_TRACKS, **BUD_TRACKS}).get(file, file)}\" by Kevin MacLeod (incompetech.com). "
            "Licensed under Creative Commons: By Attribution 4.0 — http://creativecommons.org/licenses/by/4.0/")
