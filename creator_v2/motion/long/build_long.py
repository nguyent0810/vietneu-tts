"""Dựng video DÀI 16:9 từ spec theo chương: giọng đọc -> mốc từng từ -> ảnh/video -> HTML -> render -> âm thanh -> ghép.

    python motion/long/build_long.py <topic> tts                # đọc hết các chương (cache theo từng câu), in thời lượng
    python motion/long/build_long.py <topic> html [chNN ...]    # dựng data.js + composition (không render)
    python motion/long/build_long.py <topic> render [chNN ...] [--draft]
    python motion/long/build_long.py <topic> final              # nối các chương + nhạc nền + loudnorm -> final.mp4
    python motion/long/build_long.py <topic> check [--json]     # CHỈ ĐỌC: gom lỗi của mọi cổng sẵn có, chạy được trước `takes` (#983)
    python motion/long/build_long.py <topic> verify [--json]    # CHỈ ĐỌC: từng chương KHỚP / CŨ / THIẾU so với silent.key (#983)

Spec: data/long/<topic>/spec.json (chung: title, accent, acc, imgs{key: "File:..."}, geo{name: {...}}, chapters[])
      data/long/<topic>/chNN.json (mỗi chương: hud{k,t}, bgm{file, at, gain}, lines[], scenes[]).
Một câu (line) là chuỗi, hoặc {"t": "...", "p": giây_nghỉ_sau}. Nghỉ mặc định 0.32s, sau câu hỏi 0.6s.
Mốc thời gian trong scenes giống motion/stier/build.py: i = đầu câu i; [i, "từ", n, lệch]; số thực = giây tuyệt đối.
Cảnh có "vid": "<id Pexels>" (+ "ms" giây bắt đầu trong clip) -> thẻ <video> nướng tĩnh vào HTML.
Ảnh Commons nhận PD/CC0/CC BY/CC BY-SA (không NC/ND); ghi công tự động vào credits.json cho mô tả video.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
import shutil
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HF = ROOT / "motion" / "hf"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motion"))
sys.path.insert(0, str(ROOT / "motion" / "stier"))
sys.path.insert(0, str(HERE))
from factory.render_lock import render_lock  # noqa: E402

import hf_align  # noqa: E402
import hf_geo  # noqa: E402
import build as BLD  # noqa: E402
from build import Anchors, resolve, norm  # noqa: E402  (cùng cú pháp mốc với Short S-tier)

BLD.ANCHORS |= {"sumAt", "zeroAt", "titleAt", "hAt", "countAt", "hitAt", "typeAt", "burnAt", "decodeAt", "endAt", "voiceAt", "voiceEnd", "startAt", "statAt", "fwdAt", "backAt", "drawAt",
                "chipAt", "medianAt", "hlAt", "colorAt", "strikeAt",
                "meetAt",   # cảnh lanes
                "modulesAt", "modulesUntil", "scanAt", "okAt", "crashAt", "tickAt", "selAt", "rowAt",
                "truthAt", "sealAt", "litAt"}   # lab.js qr/flap (12/10/2026)      # mốc riêng của cảnh video dài (breadth/basket theme chart; strikeAt: fx strike)
BLD.ANCHORS |= {"answerAt"}   # #901: question variant guess
BLD.ANCHOR_LISTS |= {"flips", "readAt"}
import floor  # noqa: E402
import ai_remap  # noqa: E402  (khe AI hết hạn mức -> ảnh stk, data/long/<t>/ai_remap.json)
import branch_gate  # noqa: E402
import long_output as LO  # noqa: E402  (ghi nguyên tử + manifest final, GH-170)
import lint_html  # noqa: E402
import factcheck_lint  # noqa: E402
import sfx_long  # noqa: E402
import long_ambience as LAMB  # noqa: E402  (spec "ambience": lớp nền không gian dưới giọng + nhạc, trộn ở final)
import chartdata  # noqa: E402
import scene_params  # noqa: E402
import canvas_scene  # noqa: E402  (cảnh `canvas`: ba cảnh canvas 2D nhận dữ liệu)
import autosplit  # noqa: E402
import idcards  # noqa: E402
import cine_auto  # noqa: E402
import cinematic_v3  # noqa: E402  (#674 P1/P2/P3/P8: 2.5D, rack focus, HUD tự ẩn, letterbox; chỉ Long mới)
import clip_sheet  # noqa: E402
import img_sheet  # noqa: E402
import sheet_stamp  # noqa: E402
import channel_table  # noqa: E402
import pdvideo  # noqa: E402
import photo_layout  # noqa: E402
import take_score  # noqa: E402  (chấm take: dùng chung với stt_takes.py)
import spell_check  # noqa: E402  (#987: soát âm tiết bị đánh vần, chỉ cảnh báo)
import say_lexicon  # noqa: E402  (#987: từ điển phát âm chung, chỉ áp khi spec có say_shared)
import tone_long  # noqa: E402  (spec "tone": true -> chỉnh tông ảnh/clip công cộng và stock, GH tone PR #631)

# ffmpeg: FFMPEG_DIR, rồi bản vendor của máy sản xuất, rồi ffmpeg trong PATH (máy khác).
_FF_VENDOR = r"C:\Tools\Youtuber\video-editor\vendor\ffmpeg"
FF = (os.environ.get("FFMPEG_DIR") or (_FF_VENDOR if os.path.isdir(_FF_VENDOR) else None)
      or os.path.dirname(shutil.which("ffmpeg") or "") or _FF_VENDOR)
EXE = ".exe" if os.name == "nt" else ""        # Linux (máy dựng phụ, docs/ops/render-node.md): không có .exe
NPX = "npx.cmd" if os.name == "nt" else "npx"
FFMPEG = os.path.join(FF, "ffmpeg" + EXE)
FFPROBE = os.path.join(FF, "ffprobe" + EXE)
VOICE = "Anh Khôi"
QUOTE_VOICE = "Minh Đức"     # câu {"q": 1}: lời trích nguyên văn/diễn ý, giọng khác + lọc radio
VOICE2 = None                 # spec "voice2": giọng thứ hai cho câu {"q": 1}; None = giọng trích của kênh như cũ
VOICE2_RADIO = True           # voice2 vẫn qua lọc radio, trừ khi voice2 {"radio": false}
VOICE2_DEFAULT = "Thanh Bình"  # voice2 không ghi "voice": giọng đã dùng cho hồ sơ CL (factory/lines/cl.py), khác hẳn Anh Khôi
ASK_VOICE = None              # câu {"ask": 1}: "người hỏi" chen ngang (câu hỏi của người xem) -- giọng khác, KHÔNG lọc radio
UA = {"User-Agent": "yt-factory/1.0 (documentary research; contact via channel)"}
FREE = re.compile(r"public domain|^pd|cc0|no restrictions|^cc by(-sa)? ?\d|^cc-by|^attribution$", re.I)   # "Attribution" = {{PD-LosAlamos}}/{{Attribution}}: chỉ buộc ghi nguồn, không SA (23/10/2026)
# mastering giọng đọc (đã duyệt ở bản thử Mafia): cắt ù, bớt đục 200Hz, sáng 3.2kHz, khử xì, nén nhẹ.
# Chỉ áp ở bước trộn — mốc chữ vẫn lấy từ voice.wav thô. spec "master": false để tắt (Yakuza đã đăng bản thô).
VOICE_FX = ("highpass=f=70,equalizer=f=200:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1.4:g=2.5,deesser=i=0.4,"
            "acompressor=threshold=-20dB:ratio=3:attack=5:release=120:makeup=2")
TAIL = 0.9          # giây thở cuối mỗi chương
_engine = None
TTS_ENGINE = None            # spec "tts_engine": id trong tts_core/engines.json; vắng = bản vieneu cũ, khoá cache không đổi
TTS_TEMPERATURE = 0.8        # đúng thông số bản mẫu chủ kênh nghe và chọn 25/12/2026


def paths(topic):
    return ROOT / "data" / "long" / topic, ROOT / "output" / "long" / topic


SRC_HASH_TAG = "src-hash:"


def chapter_src_hash(topic, name) -> str:
    """Băm đầu vào của composition chương: chNN.json + spec.json (nguyên byte)."""
    sd = paths(topic)[0]
    h = hashlib.sha256()
    for f in (sd / f"{name}.json", sd / "spec.json"):
        h.update(f.read_bytes() if f.is_file() else b"-")
        h.update(b"|")
    return h.hexdigest()[:16]


def stale_html_problems(topic, names) -> tuple[list[str], list[str]]:
    """(chặn, cảnh báo): composition html phải sinh từ đúng chNN.json/spec.json hiện tại.
    Có dấu src-hash -> lệch là chặn. Html cũ không có dấu -> chỉ so mtime và cảnh báo (không chặn)."""
    bad, warn = [], []
    sd = paths(topic)[0]
    for name in names:
        comp = HF / "compositions" / "long" / f"{topic}_{name}.html"
        if not comp.is_file():
            continue   # thiếu html: các cổng sau báo
        html = comp.read_text(encoding="utf-8")
        m = re.search(rf"<!-- {re.escape(SRC_HASH_TAG)} ([0-9a-f]+) -->", html)
        if m:
            if m.group(1) != chapter_src_hash(topic, name):
                bad.append(f"{name}: composition html cũ so với {name}.json/spec.json (cảnh hoặc spec đã đổi sau lần dựng html); "
                           f"chạy `python motion/long/build_long.py {topic} html {name}` rồi mới render")
        else:
            src = sd / f"{name}.json"
            if src.is_file() and src.stat().st_mtime > comp.stat().st_mtime:
                warn.append(f"{name}: html không có dấu src-hash và cũ hơn {name}.json; nên chạy `... {topic} html {name}`")
    return bad, warn


def _refuse_stale_html(topic, chs, only=None) -> None:
    """Sự cố 07/12: đổi scenes thay clip tối nhưng render dùng lại html cũ nên video vẫn tối."""
    bad, warn = stale_html_problems(topic, [n for n, _ in chs if not only or n in only])
    for w in warn:
        print("  ! " + w, flush=True)
    if bad:
        raise SystemExit("chặn render: html lệch nguồn" + chr(10) + "  " + (chr(10) + "  ").join(bad))


def _refuse_unreviewed_sheets(topic):
    """Dấu QA chỉ hợp lệ khi đúng với ảnh/clip mà scenes hiện đang dùng."""
    data, out = paths(topic)
    checks = (("clip", clip_sheet.clip_uses(data), clip_sheet, clip_sheet.ok_path(out),
               f"python motion/long/clip_sheet.py {topic}"),
              ("ảnh", img_sheet.image_uses(data), img_sheet, img_sheet.ok_path(out),
               f"python motion/long/img_sheet.py {topic}"))
    problems = []
    for kind, uses, sheet, mark, command in checks:
        if not uses:
            continue
        actual, assets = sheet_stamp.parse_stamp(mark.read_text(encoding="utf-8") if mark.exists() else "")
        redo = f"Chạy `{command}`, mở tờ soát, rồi chạy `{command} --ok`."
        if actual != sheet.uses_hash(uses):
            state = "thiếu dấu" if not actual else "dấu đã cũ (cảnh đã đổi sau khi soát)"
            problems.append(f"{kind}: {state}. {redo}")
        elif assets is None:     # dấu ghi trước 29/11/2026: chỉ phủ danh sách dùng, không phủ nội dung file -> không chặn
            print(f"  ! WARNING {kind}: dấu QA kiểu cũ, chưa gắn với nội dung file (file bị thay dưới cùng tên sẽ không bị bắt); "
                  f"lần soát tới `{command} --ok` sẽ ghi dấu mới", flush=True)
        elif assets != sheet.assets_hash(data, out, uses):
            problems.append(f"{kind}: dấu đã cũ (file đã bị thay sau khi soát, cùng tên nhưng khác nội dung). {redo}")
    for line in clip_sheet.dark_clips(data, out):
        problems.append(f"clip gần đen: {line} (thay clip, hoặc spec \"dark_ok\" nếu cố ý)")
    if problems:
        raise SystemExit("chặn render: chưa soát asset\n  " + "\n  ".join(problems))


SAY_EXACT = {}
SAY = {}   # chữ hiển thị -> cách đọc cho TTS (spec["say"]); phụ đề vẫn giữ chữ gốc


def _channels() -> dict:
    sys.path.insert(0, str(ROOT / "motion" / "stier"))
    import themes
    table = {}
    for code, profile in channel_table.load_long_profiles().items():
        voice = profile["voice_profile"]["tham_so"]
        theme = profile.get("theme") or {}
        row = {"voice": voice["dan"], "quote": voice["trich"]}
        if voice.get("hoi"):
            row["ask"] = voice["hoi"]
        # CL deliberately has no theme.long, matching the legacy CL row.
        if theme.get("long"):
            row["theme"] = theme["long"]
            row["brand"] = theme["brand"]
            row["accent"] = profile["typography"]["mau_nhan"]
        if theme.get("pools"):
            row["pools"] = themes.THEMES[theme["pools"]]["pools"]
        if profile.get("anh", {}).get("cam_sa"):
            row["no_sa"] = True
        if voice.get("fx"):
            row["voice_fx"] = getattr(themes, voice["fx"])
        table[code] = row
    return table


CHAN: dict = {}


def license_allowed(lic: str) -> bool:
    if not FREE.search(lic) or re.search(r"\bNC\b|\bND\b|fair use", lic, re.I):
        return False
    return not (CHAN.get("no_sa") and re.search(r"by-sa|\bsa\b", lic, re.I))


def _is_ai_image(key, spec: dict, od: Path) -> bool:
    """Nhận diện asset AI để áp luật hiển thị riêng cho MIM/CK.

    Tên ``aiNN`` giữ tương thích với các helper cũ; manifest trong spec và
    sidecar là bằng chứng khi key không theo tên đó.
    """
    if not isinstance(key, str):
        return False
    if re.fullmatch(r"ai\d+", key, re.I):
        return True
    if str((spec.get("imgs") or {}).get(key, "")).startswith("EXT:ai"):
        return True
    sidecar = od / "img" / f"{key}.json"
    try:
        meta = json.loads(sidecar.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return isinstance(meta, dict) and str(meta.get("file", "")).startswith("EXT:ai")


def _scene_image_keys(scene: dict):
    """Các khóa ảnh mà một cảnh Long có thể dùng, không tính video."""
    yield scene.get("img")
    yield scene.get("bg")
    for part in (scene.get("a"), scene.get("b")):
        if isinstance(part, dict):
            yield part.get("img")
    for pin in scene.get("pins") or []:
        if isinstance(pin, dict):
            yield pin.get("img")
    if scene.get("type") == "desk":   # #674 P7
        for item in scene.get("items") or []:
            if isinstance(item, dict):
                yield item.get("img")


def strip_ai_illustration_labels(spec: dict, chs, od: Path) -> bool:
    """Bỏ ``illus`` chỉ khỏi cảnh AI của MIM/CK, giữ nguyên credit và CL."""
    if spec.get("channel") not in {"MIM", "CK"}:
        return False
    changed = False
    for _, chapter in chs:
        for scene in chapter.get("scenes") or []:
            if scene.get("illus") not in (None, "PHỎNG DỰNG") and any(_is_ai_image(key, spec, od) for key in _scene_image_keys(scene)):
                scene.pop("illus")
                changed = True
    return changed


def is_legacy_topic(topic):
    """Topic có từ trước 12/11/2026 giữ hành vi cũ (#275). Không có danh sách (ROOT tạm trong test) = coi là cũ."""
    path = ROOT / "data" / "long" / "_legacy_topics.json"
    if not path.exists() or not (ROOT / "data" / "long" / topic / "spec.json").exists():
        return True   # topic giả trong test (spec dựng trong bộ nhớ / thư mục tạm) giữ hành vi cũ
    return topic in json.loads(path.read_text(encoding="utf-8"))


TIMELINE_VARIANTS = ("circle", "wave", "vertical", "film", "zoom", "calendar")   # + "rail" (kiểu ngang cũ, mặc định của Long legacy)
MYTH_VARIANTS = ("split", "stamp", "tear", "shatter")                            # + "strike" (gạch hai gạch cũ, mặc định của Long legacy)
COUNTER_VARIANTS = ("flap", "gauge", "receipt")                                 # + "classic" (số đếm giữa khung cũ, mặc định của Long legacy)
DATE_VARIANTS = ("tearcal", "postmark", "typed")                                   # + "reel" (cuộn chữ số cũ, mặc định của Long legacy)
QUESTION_VARIANTS = ("search", "dossier", "ghost")                               # + "plain" (chữ trắng + dấu ? cũ)
SLAM_VARIANTS = ("ink", "news", "banner")                                        # + "punch" (cú đập cũ; s.fx ghi tay khác punch vẫn dùng SLAM[fx])
SOURCE_VARIANTS = ("scan", "circle", "redact")                                   # + "card" (thẻ nguồn cũ)
QUOTE_VARIANTS = ("press", "soft", "plain", "type")                                 # "type" = gõ máy chữ trên tờ giấy (kiểu cũ, cũng là mặc định Long legacy); "radio" chỉ ghi tay (nhãn giọng đọc minh hoạ chỉ đúng với câu {"q":1})
CHAPTER_VARIANTS = ("leader", "dossier", "card")                                    # "card" = số khổng lồ + tiêu đề (kiểu cũ); "classic" chỉ ghi tay (card + cờ classic cho theme shanghai)
KINETIC_VARIANTS = ("ink", "cutout", "beat")                                       # "beat" = 6 bố cục x fx nhịp chữ (kiểu cũ)
# Bảng biến thể theo loại cảnh: type -> (biến thể mới xoay vòng, kiểu cũ = mặc định của Long legacy, khoá spec ép cả video).
# Thêm biến thể cho loại cảnh khác (ledger, counter, bars...) chỉ cần thêm một dòng ở đây + B.<type> đọc s.variant trong casewide.js.
LEDGER_VARIANTS = ("receipt", "register", "notebook")   # + "book" (sổ cũ, mặc định của Long legacy)
BARS_VARIANTS = ("race", "pictograph", "versus")          # + "columns" (cột dọc cũ); versus chỉ hợp đúng 2 mục (VARIANT_GUARD)
SCENE_VARIANTS = {
    "timeline": (TIMELINE_VARIANTS, "rail", "timeline_variant"),
    "myth": (MYTH_VARIANTS, "strike", "myth_variant"),
    "ledger": (LEDGER_VARIANTS, "book", "ledger_variant"),
    "bars": (BARS_VARIANTS, "columns", "bars_variant"),
    "counter": (COUNTER_VARIANTS, "classic", "counter_variant"),
    "date": (DATE_VARIANTS, "reel", "date_variant"),
    "question": (QUESTION_VARIANTS, "plain", "question_variant"),
    "slam": (SLAM_VARIANTS, "punch", "slam_variant"),
    "source": (SOURCE_VARIANTS, "card", "source_variant"),
    "quote": (QUOTE_VARIANTS, "type", "quote_variant"),
    "chapter": (CHAPTER_VARIANTS, "card", "chapter_variant"),
    "kinetic": (KINETIC_VARIANTS, "beat", "kinetic_variant"),
}
# Biến thể chỉ hợp một số cảnh: (type, variant) -> hàm kiểm cảnh; không hợp thì cảnh giữ kiểu cũ.
VARIANT_GUARD = {
    ("bars", "versus"): lambda sc: len(sc.get("items") or []) == 2,
    # register vẽ máy tính bỏ túi hiện giá trị từng dòng: "SÚNG GỖ" trên màn hình máy tính (Dillinger 19/12/2026) -> chỉ khi mọi dòng có số
    ("ledger", "register"): lambda sc: all(re.search(r"\d", str(r.get("v") or "")) for r in sc.get("rows") or []),
}


def scene_variant(stype, topic, spec, chapter_index, k):
    """Biến thể cảnh loại stype thứ k (theo thời gian) của chương chapter_index. Thứ tự: s.variant ghi tay (cảnh) > spec[khoá ép]
    > Long legacy = kiểu cũ (render lại không đổi byte) > Long mới: băm topic chọn điểm xuất phát, các cảnh cùng loại trong video xoay vòng."""
    variants, legacy, key = SCENE_VARIANTS[stype]
    forced = spec.get(key)
    if forced in variants or forced == legacy:
        return forced
    if is_legacy_topic(topic):
        return legacy
    base = int(hashlib.sha1(topic.encode("utf-8")).hexdigest()[:8], 16)
    return variants[(base + chapter_index * 2 + k) % len(variants)]


def apply_scene_variants(topic, spec, chapter_index, scenes):
    """Gán variant cho mọi cảnh thuộc SCENE_VARIANTS chưa ghi tay. Kiểu cũ: không ghi gì (khoá không xuất hiện -> JS dùng kiểu cũ)."""
    ks = {}
    for sc in scenes:
        stype = sc.get("type")
        if stype not in SCENE_VARIANTS:
            continue
        k = ks.get(stype, 0)
        ks[stype] = k + 1
        if "variant" not in sc and not (stype == "slam" and sc.get("fx") not in (None, "punch")):   # slam có fx ghi tay: giữ SLAM[fx]
            v = scene_variant(stype, topic, spec, chapter_index, k)
            if not VARIANT_GUARD.get((stype, v), lambda _sc: True)(sc):
                v = SCENE_VARIANTS[stype][1]
            if v != SCENE_VARIANTS[stype][1]:
                sc["variant"] = v


def timeline_variant(topic, spec, chapter_index, k):
    return scene_variant("timeline", topic, spec, chapter_index, k)


def myth_variant(topic, spec, chapter_index, k):
    return scene_variant("myth", topic, spec, chapter_index, k)


def apply_timeline_variants(topic, spec, chapter_index, scenes):
    apply_scene_variants(topic, spec, chapter_index, [s for s in scenes if s.get("type") == "timeline"])


def apply_myth_variants(topic, spec, chapter_index, scenes):
    apply_scene_variants(topic, spec, chapter_index, [s for s in scenes if s.get("type") == "myth"])


def transitions_mode(topic, spec):
    """"v2" = kỷ luật chuyển cảnh (#674 P4), "v1" = xoay vòng cũ. Thứ tự: khoá spec "transitions" > tệp quyết định đã ghi
    (output/long/<t>/transitions.mode, để Long đang dựng dở không đổi giữa chừng) > Long mới (không thuộc _legacy_topics.json,
    chưa có final.mp4 và chưa có chương nào render) = v2 > còn lại v1 (render_key chương cũ không đổi)."""
    explicit = spec.get("transitions")
    if explicit in ("v1", "v2"):
        return explicit
    if is_legacy_topic(topic):
        return "v1"
    od = paths(topic)[1]
    mode_file = od / "transitions.mode"
    if mode_file.is_file():
        saved = mode_file.read_text(encoding="utf-8").strip()
        if saved in ("v1", "v2"):
            return saved
    mode = "v1" if ((od / "final.mp4").exists() or any(od.glob("*/silent.key"))) else "v2"
    od.mkdir(parents=True, exist_ok=True)
    mode_file.write_text(mode, encoding="utf-8")
    return mode


def cinematic_mode(topic, spec):
    """"v3" = nghệ thuật hoá Long (#674 P1/P2/P3/P8: HUD tự ẩn, letterbox cảnh phỏng dựng, 2.5D + rack focus), "v1" = như cũ.
    MẶC ĐỊNH TẮT cho tới khi chủ kênh duyệt chương mẫu: v3 chỉ khi spec ghi "cinematic": "v3" hoặc tệp
    output/long/<t>/cinematic.mode ghi v3 (ghi tay). Không có gì thì v1, và không ghi tệp nào."""
    explicit = spec.get("cinematic")
    if explicit in ("v1", "v3"):
        return explicit
    if is_legacy_topic(topic):
        return "v1"
    mode_file = paths(topic)[1] / "cinematic.mode"
    if mode_file.is_file() and mode_file.read_text(encoding="utf-8").strip() == "v3":
        return "v3"
    return "v1"


def apply_long_defaults(topic, spec, chapters=()):
    """Apply new-topic defaults in memory, never rewrite an existing spec."""
    mode = transitions_mode(topic, spec)
    if cinematic_mode(topic, spec) == "v3":   # v1 không ghi gì: spec Long cũ giữ nguyên từng khoá
        spec["cinematic"] = "v3"
    if mode == "v2":   # v1 không ghi gì: spec Long cũ giữ nguyên từng khoá
        spec["transitions"] = "v2"
        spec["autoTr"] = False   # chuyển cảnh tự xoay vòng của theme (pickTr) trái kỷ luật v2: cắt thẳng là mặc định
    if is_legacy_topic(topic):
        return spec
    channel = spec.get("channel", "CL")
    spec.setdefault("opening_gate", True)
    spec.setdefault("cine_auto", True)
    spec.setdefault("idcards", True)
    spec.setdefault("voice2", {"voice": "Ngọc Huyền" if channel == "CL" else _channels()[channel]["quote"], "radio": True})
    ambience = []
    if channel == "CL":
        for name, chapter in chapters:
            text = " ".join(line_text(line) for line in chapter.get("lines", [])).lower()
            kind = next((kind for words, kind in [(("mưa", "rain"), "rain"), (("gió", "wind"), "wind"), (("côn trùng",), "night_insects")] if any(w in text for w in words)), None)
            if kind:
                ambience.append({"chapter": name, "kind": kind})
    spec.setdefault("ambience", ambience)
    return spec


def mix_levels(topic, channel, spec=None):
    defaults = {"gain": .16, "threshold": .03, "ratio": 6.0, "ambience_db": 0.0} if is_legacy_topic(topic) else {"gain": .17, "threshold": .05, "ratio": 4.0, "ambience_db": 15.0}
    defaults.update((spec or {}).get("mix_levels", {}).get(channel, {}))
    return defaults


def load(topic):
    global VOICE, QUOTE_VOICE, ASK_VOICE, VOICE2, VOICE2_RADIO, TTS_ENGINE
    sd, od = paths(topic)
    spec = json.loads((sd / "spec.json").read_text(encoding="utf-8"))
    spec["channel"] = channel_table.resolve_long_channel(spec)
    chs = [(c, json.loads((sd / f"{c}.json").read_text(encoding="utf-8"))) for c in spec["chapters"] if (sd / f"{c}.json").exists()]
    apply_long_defaults(topic, spec, chs)
    if spec.get("idcards"):
        idcards.assign(topic, spec, chs)
    CHAN.clear()
    CHAN.update(_channels()[spec["channel"]])
    VOICE, QUOTE_VOICE, ASK_VOICE = CHAN["voice"], CHAN["quote"], CHAN.get("ask")
    v2 = spec.get("voice2")
    VOICE2 = (v2.get("voice") or VOICE2_DEFAULT) if isinstance(v2, dict) else None
    VOICE2_RADIO = bool(v2.get("radio", True)) if isinstance(v2, dict) else True
    TTS_ENGINE = _resolve_engine(spec)
    THEME["name"] = spec.get("theme", CHAN.get("theme", ""))
    BEAT2["on"] = bool(spec.get("beat2"))
    SAY.clear()
    SAY_EXACT.clear()
    for k, v in say_lexicon.effective_say(spec).items():   # "=Di": khớp ĐÚNG hoa/thường (tránh "di cư" thành "Đi cư")
        (SAY_EXACT.__setitem__(k[1:], v) if k.startswith("=") else SAY.__setitem__(k.lower(), v))
    ai_remap.apply_loaded(topic, spec, chs, od)   # trước strip: ảnh stk không còn bị coi là AI
    strip_ai_illustration_labels(spec, chs, od)
    return spec, chs, od


def line_text(x):
    return x["t"] if isinstance(x, dict) else x


def _core(tok):
    m = re.match(r"^([\"“(]*)(.*?)([\"”)…,.;:?!]*)$", tok)
    return m.group(1), m.group(2), m.group(3)


def spoken(text: str) -> str:
    out = []
    for tok in text.split():
        a, c, z = _core(tok)
        out.append(a + SAY_EXACT.get(c, SAY.get(c.lower(), c)) + z)
    return " ".join(out)


def line_pause(x):
    if isinstance(x, dict) and "p" in x:
        return x["p"]
    t = line_text(x).rstrip()
    return 0.6 if t.endswith("?") else 0.45 if t.endswith("…") else 0.32


# ---------------- giọng đọc: cache THEO CÂU (sửa một câu không phải đọc lại cả chương) ----------------
def _tts_core():
    """Gói tts_core ở gốc repo (dùng chung với FS/BUD/VSD). Nối cuối sys.path để không che module cùng tên của creator_v2."""
    root = str(ROOT.parent)
    if root not in sys.path:
        sys.path.append(root)
    from tts_core import client, key, text
    return client, key, text


def _resolve_engine(spec: dict) -> str | None:
    if not any(k in spec for k in ("tts_engine", "engine_id")):
        return None
    _, key, _ = _tts_core()
    key.check_place(spec, "tts_engine", "spec.json của Long")
    return key.resolve(spec.get("tts_engine"), legacy="vieneu-3.8.3")


def _engine_suffix(text: str) -> str:
    """Engine mới: id + cách đọc chung (readings.json) của chữ có trong câu. Bản cũ: rỗng, khoá cache y như trước."""
    return f"|{TTS_ENGINE}|{_tts_core()[2].lines_key([text])}" if TTS_ENGINE else ""


def _key(text: str, take: int = 0, voice: str = VOICE) -> str:
    """take 0 giữ đúng hash cũ (cache Yakuza còn dùng được); take k>0 là bản đọc lại khác của cùng câu."""
    raw = voice + "|" + text + (f"|t{take}" if take else "") + _engine_suffix(text)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _infer(text: str, take: int, voice: str):
    """Một câu -> mẫu âm 48 kHz. Engine mới hỏng thì dừng, không lùi về bản cũ: một bài lẫn hai bản tệ hơn bài dừng."""
    global _engine
    from factory import speak as SP
    if TTS_ENGINE:
        eng = _tts_core()[0].get(TTS_ENGINE)
        if eng.sample_rate != SP.SAMPLE_RATE:
            raise SystemExit(f"{TTS_ENGINE} ra {eng.sample_rate} Hz, xưởng cần {SP.SAMPLE_RATE} Hz")
        return eng.infer(text, eng.get_preset_voice(voice), TTS_TEMPERATURE, seed=take + 1)   # mỗi bản một seed: đọc lại được y hệt
    if _engine is None:
        _engine = SP._load_engine()
    return _engine.infer(text, voice=voice)     # vieneu 3.8.3: "Anh Khôi" là alias của "Thiện Minh" (cùng embedding)


def line_voice(x) -> str:
    if isinstance(x, dict) and x.get("ask") and ASK_VOICE:
        return ASK_VOICE
    if isinstance(x, dict) and x.get("q"):
        return VOICE2 or QUOTE_VOICE       # voice2 vắng -> đúng giọng trích cũ (khoá cache không đổi)
    return VOICE


def radio(a, sr):
    """Lời trích: băng thông điện thoại/radio cũ 300-3400 Hz -> tách hẳn khỏi giọng kể."""
    from scipy.signal import butter, sosfilt
    sos = butter(4, [300, 3400], btype="bandpass", fs=sr, output="sos")
    return (sosfilt(sos, a) * 1.4).astype("float32")


def _wav_ok(p: Path) -> bool:
    """Cache hit hợp lệ: header khớp kích thước thật, giải mã được, không rỗng, hữu hạn (GH-170)."""
    import numpy as np
    import soundfile as sf
    if not LO.wav_complete(p):
        return False
    try:
        a, _ = sf.read(str(p), dtype="float32")
    except Exception:       # noqa: BLE001  (soundfile ném RuntimeError/LibsndfileError)
        return False
    return len(a) > 0 and bool(np.isfinite(a).all())


def tts_line(text: str, cache: Path, take: int = 0, voice: str = VOICE):
    import numpy as np
    import soundfile as sf
    p = cache / f"{_key(text, take, voice)}.wav"
    if p.exists() and not _wav_ok(p):
        print(f"  ! TTS cache dở/hỏng, đọc lại: {p.name}", flush=True)
    if not p.exists() or not _wav_ok(p):
        from factory import integrity, speak as SP
        integrity.require_speakable(text)    # trước engine VÀ trước cache: câu hỏng không được lưu lại
        a = _infer(text, take, voice)
        cache.mkdir(parents=True, exist_ok=True)
        LO.sweep_temps(p)
        temp = LO.temp_path(p)
        try:
            sf.write(str(temp), a, SP.SAMPLE_RATE)
            info = sf.info(str(temp))
            if (not LO.wav_complete(temp) or info.frames != len(a) or len(a) == 0
                    or info.samplerate != SP.SAMPLE_RATE or not np.isfinite(np.asarray(a)).all()):
                raise ValueError("TTS trả về âm thanh rỗng, thiếu mẫu hoặc sai tần số; không lưu cache")
            LO.publish(temp, p, "tts")
        finally:
            temp.unlink(missing_ok=True)
    return sf.read(str(p), dtype="float32")


def _picks(cache: Path) -> dict:
    f = cache / "picks.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


TAIL_GAP_S = 0.55      # đuôi thừa: cách phần nói chính >= khoảng này (VieNeu chèn 0,3 s sau dấu phẩy, 0,5 s sau dấu chấm)
TAIL_MAX_S = 0.30      # ... và ngắn hơn khoảng này
TAIL_KEEP_S = 0.12     # giữ lại sau chữ cuối để hơi thở tắt tự nhiên
FADE_IN_S, FADE_OUT_S = 0.008, 0.015


def clean_edges(a, sr):
    """Làm sạch mép một câu TTS trước khi ghép (chủ kênh 30/11/2026: "âm thanh lạ khi kết thúc và bắt đầu câu mới").

    VieNeu v3 Turbo ghép các chunk của câu thô, không cắt mép, không fade (vieneu_utils.join_audio_chunks),
    nên câu hay bắt đầu ở biên độ 0,1-0,3 ngay mẫu đầu (tiếng tách) và đôi khi kèm một mẩu giọng thừa
    < 0,3 s sau 0,6-0,8 s im lặng ở cuối. Hàm này: (1) bỏ mẩu đuôi thừa đó; (2) fade cosine ở hai mép câu và
    quanh mỗi khoảng zeros VieNeu chèn giữa các chunk. Gọi trước khi đo thời lượng câu, nên timing vẫn khớp."""
    import numpy as np
    a = np.array(a, dtype="float32", copy=True)
    if len(a) < int(0.1 * sr):
        return a
    hop = int(0.02 * sr)
    n = len(a) // hop
    if n >= 2:
        rms = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(axis=1) + 1e-12)
        db = 20 * np.log10(rms)
        on = np.where(db > db.max() - 35)[0]
        runs = []
        for k in on:
            if runs and k - runs[-1][1] <= int(0.25 / 0.02):
                runs[-1][1] = k
            else:
                runs.append([k, k])
        if len(runs) >= 2:
            prev, last = runs[-2], runs[-1]
            gap = (last[0] - prev[1] - 1) * 0.02
            dur = (last[1] - last[0] + 1) * 0.02
            if gap >= TAIL_GAP_S and dur <= TAIL_MAX_S:
                a = a[:min(len(a), (prev[1] + 1) * hop + int(TAIL_KEEP_S * sr))]

    def fade(i0, i1, rising):
        m = i1 - i0
        if m <= 1:
            return
        w = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, m, dtype="float32"))
        a[i0:i1] *= w if rising else w[::-1]

    fi, fo = int(FADE_IN_S * sr), int(FADE_OUT_S * sr)
    zero = a == 0.0
    if zero.any():
        edges = np.flatnonzero(np.diff(zero.astype(np.int8)))
        bounds = np.concatenate(([0] if zero[0] else [], edges + 1, [len(a)] if zero[-1] else [])).astype(int)
        for z0, z1 in zip(bounds[::2], bounds[1::2]):
            if z1 - z0 < int(0.01 * sr):
                continue
            if z0 > 0:
                fade(max(0, z0 - fo), z0, False)
            if z1 < len(a):
                fade(z1, min(len(a), z1 + fi), True)
    fade(0, min(len(a), fi), True)
    fade(max(0, len(a) - fo), len(a), False)
    return a


def speak(ch_lines, od: Path, name: str) -> dict:
    import numpy as np
    import soundfile as sf
    picks = _picks(od / "tts")       # câu nào đã chấm best-of-N thì dùng bản thắng, chưa chấm thì take 0
    parts, segs, cur, sr0 = [], [], 0.0, None
    for i, x in enumerate(ch_lines):
        sp, v = spoken(line_text(x)), line_voice(x)
        a, sr = tts_line(sp, od / "tts", picks.get(_key(sp, 0, v), 0), v)
        a = clean_edges(a, sr)
        if isinstance(x, dict) and x.get("q") and (VOICE2_RADIO or not VOICE2):   # chỉ lời TRÍCH mới lọc radio; giọng "người hỏi" để tự nhiên
            a = radio(a, sr)
        sr0 = sr
        d = len(a) / sr
        segs.append({"index": i, "text": line_text(x), "start": round(cur, 3), "end": round(cur + d, 3),
                     **({"ask": 1} if isinstance(x, dict) and x.get("ask") else {})})
        gap = np.zeros(int(line_pause(x) * sr), dtype="float32")
        parts += [a, gap]
        cur += d + len(gap) / sr
    parts.append(np.zeros(int(TAIL * sr0), dtype="float32"))
    wav = od / name / "voice.wav"
    wav.parent.mkdir(parents=True, exist_ok=True)
    LO.sweep_temps(wav)
    temp = LO.temp_path(wav)       # ghi nguyên tử: tiến trình chết giữa chừng không để lại voice.wav dở
    try:
        sf.write(str(temp), np.concatenate(parts), sr0)
        LO.publish(temp, wav, name)
    finally:
        temp.unlink(missing_ok=True)
    return {"duration": round(cur + TAIL, 3), "segments": segs}


# ---------------- dấu giọng: voice.wav + timing.json phải khớp LỜI hiện tại của chNN.json ----------------
# Dấu nằm ở file riêng (voice.stamp.json), KHÔNG nằm trong timing.json: render_key băm timing.json, thêm khoá vào đó
# sẽ buộc mọi chương đã render phải render lại. Chương đọc trước khi có dấu: chỉ cảnh báo, không chặn.
VOICE_STAMP = "voice.stamp.json"


def lines_fingerprint(ch_lines, od: Path | None = None) -> str:
    """Mọi thứ quyết định tiếng của chương: chữ, cách đọc (spec.say), giọng, nghỉ, lọc radio, bản best-of-N được chọn."""
    picks = _picks(od / "tts") if od is not None else {}
    rows = []
    for x in ch_lines:
        sp, v = spoken(line_text(x)), line_voice(x)
        is_dict = isinstance(x, dict)
        rows.append([line_text(x), sp, v + _engine_suffix(sp), round(float(line_pause(x)), 3),
                     int(bool(is_dict and x.get("q") and (VOICE2_RADIO or not VOICE2))),
                     int(bool(is_dict and x.get("ask"))), int(picks.get(_key(sp, 0, v), 0))])
    raw = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def write_voice_stamp(od: Path, name: str, ch_lines) -> None:
    wav, tj = od / name / "voice.wav", od / name / "timing.json"
    if not wav.is_file() or not tj.is_file():
        return
    stamp = {"schema": 1, "lines_sha": lines_fingerprint(ch_lines, od), "lines": len(ch_lines),
             "voice_sha256": LO.sha256(wav), "timing_sha256": LO.sha256(tj)}
    LO.atomic_write_text(od / name / VOICE_STAMP, json.dumps(stamp, ensure_ascii=False, indent=1), name)


def voice_problems(topic, chs, od: Path, only=None) -> tuple[list[str], list[str]]:
    """(lỗi chặn, cảnh báo). Chặn chỉ khi CÓ dấu và dấu lệch; chương chưa có dấu (đọc trước 29/11/2026) chỉ cảnh báo."""
    bad, warn, legacy = [], [], []
    for name, ch in chs:
        if only and name not in only:
            continue
        cd = od / name
        tj, wav, sp = cd / "timing.json", cd / "voice.wav", cd / VOICE_STAMP
        if not tj.is_file() or not wav.is_file():
            continue      # chưa đọc: bước html/long_gate đã báo thiếu giọng
        redo = f"chạy lại `python motion/long/build_long.py {topic} tts {name}` rồi html"
        if not sp.is_file():
            legacy.append(name)
            try:
                old = [s.get("text") for s in json.loads(tj.read_text(encoding="utf-8")).get("segments", [])]
            except (OSError, ValueError):
                old = None
            new = [line_text(x) for x in ch.get("lines", [])]
            if old is not None and old != new:
                i = next((k for k, (a, b) in enumerate(zip(old, new)) if a != b), min(len(old), len(new)))
                warn.append(f"{name}: lời trong chNN.json KHÁC lời đã đọc (câu {i}; {len(old)} câu đã đọc, {len(new)} câu hiện tại) "
                            f"— chương cũ chưa có dấu giọng nên không chặn; nếu đã sửa lời thì {redo}")
            continue
        try:
            st = json.loads(sp.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            bad.append(f"{name}: {VOICE_STAMP} không đọc được ({e}); {redo}")
            continue
        if st.get("lines_sha") != lines_fingerprint(ch.get("lines", []), od):
            bad.append(f"{name}: lời/nghỉ/giọng/cách đọc đã đổi sau TTS (voice.wav đang là tiếng cũ); {redo}")
        elif st.get("voice_sha256") != LO.sha256(wav):
            bad.append(f"{name}: voice.wav không phải bản lượt TTS đã ghi dấu (ghi dở hoặc bị thay); {redo}")
        elif st.get("timing_sha256") != LO.sha256(tj):
            bad.append(f"{name}: timing.json không khớp voice.wav của lượt TTS đã ghi dấu; {redo}")
    if legacy:
        warn.insert(0, f"giọng {topic}: {len(legacy)} chương chưa có dấu giọng ({', '.join(legacy)}), không kiểm được lời sửa sau TTS; "
                       "dấu sẽ được ghi ở lượt `tts` kế tiếp")
    return bad, warn


def _refuse_stale_voice(topic, chs, od: Path, only=None) -> None:
    bad, warn = voice_problems(topic, chs, od, only)
    for w in warn:
        print(f"  ! WARNING {w}", flush=True)
    if bad:
        raise SystemExit("giọng cũ (lời đã sửa sau TTS):\n  " + "\n  ".join(bad))


# ---------------- best-of-N: đọc mỗi câu N lần, Whisper nghe lại, chọn bản khớp chữ nhất ----------------
# vieneu không tất định: cùng câu mỗi lần đọc một khác, đôi khi đọc sai số ("57" -> "27") hay nuốt chữ.
#   1) build_long.py <topic> takes [N=3]      (venv vieneu)  -> tts/takes.json
#   2) stt_takes.py <topic>                   (.venv-video, CUDA) -> tts/transcripts.json
#   3) build_long.py <topic> pick             (venv vieneu)  -> tts/picks.json, rồi chạy lại `tts`
def lines_stale(topic):
    """Lý do chNN.json chưa dùng được cho TTS (thiếu, hoặc cũ hơn script.md), hoặc None khi ổn / không có script.md."""
    sd = paths(topic)[0]
    script, spec_path = sd / "script.md", sd / "spec.json"
    if not script.exists() or not spec_path.exists():
        return None
    chapters = json.loads(spec_path.read_text(encoding="utf-8")).get("chapters") or []
    files = [sd / f"{c}.json" for c in chapters]
    missing = [f.name for f in files if not f.exists()]
    if missing:
        return f"thiếu {', '.join(missing)}"
    newest = script.stat().st_mtime
    old = [f.name for f in files if f.stat().st_mtime < newest]
    return f"script.md mới hơn {', '.join(old)}" if old else None


def ensure_lines(topic, runner=None):
    """Chuỗi giọng (takes) chỉ đọc chNN.json: thiếu hoặc cũ hơn script.md thì sinh lại bằng script_lines.py trước (GH runner-robustness)."""
    why = lines_stale(topic)
    if not why:
        return False
    print(f"takes guard: {why} -> chạy script_lines.py {topic} trước", flush=True)
    run = runner or (lambda cmd: subprocess.run(cmd, cwd=str(ROOT)).returncode)
    rc = run([sys.executable, str(HERE / "script_lines.py"), topic])
    if rc:
        raise SystemExit(f"takes guard: script_lines.py {topic} lỗi (mã {rc}); sửa script.md rồi chạy lại takes")
    return True


def _weak_state(cache: Path, rows_old: list, early=None, nz=None):
    """#987: {khoá câu: điểm bản 1} từ takes.json + transcripts.json cũ (chỉ đọc). Ngưỡng là đúng hằng số dừng sớm của stt_takes."""
    if early is None:
        import stt_takes
        early = stt_takes.get_early()
    if nz is None:
        nz = _load_normalizer_or_none()
    if nz is None:
        raise SystemExit("takes --weak-only: cần bộ chuẩn hoá vieneu (PuncNormalizer) để chấm điểm bản 1; không có thì chạy `takes 3` như thường")
    tj = cache / "transcripts.json"
    hyp = json.loads(tj.read_text(encoding="utf-8")) if tj.exists() else {}
    score = {}
    for r in rows_old:
        if r["files"] and r["files"][0] in hyp:
            score[r["key"]] = take_score.line_error(r["text"], hyp[r["files"][0]], nz)
    return score, early


def _load_normalizer_or_none():
    try:
        from vieneu_utils.phonemize_text import PuncNormalizer
        return PuncNormalizer()
    except Exception:      # noqa: BLE001
        return None


def do_takes(topic, n=3, only=None, weak_only=False, early=None, nz=None):
    """weak_only (#987, tuỳ chọn): chỉ đọc bản 2..N cho câu mà bản 1 đã nghe lại và có lỗi > ngưỡng dừng sớm của stt_takes.
    Chạy sau `takes 1` + `stt_takes.py`. Câu chưa có điểm bản 1 thì in và bỏ qua. Không cờ: đọc đủ N bản mọi câu như cũ."""
    ensure_lines(topic)
    spec, chs, od = load(topic)
    cache, rows, t0 = od / "tts", [], time.time()
    spell_check.warn_before_takes(chs, spoken, line_text, only)   # #987: trước mọi lượt đọc; chỉ cảnh báo
    if weak_only:
        return _do_takes_weak(chs, cache, n, only, early, nz, t0)
    for name, ch in chs:
        if only and name not in only:
            continue
        for x in ch["lines"]:
            sp, v = spoken(line_text(x)), line_voice(x)
            files = []
            for k in range(n):
                tts_line(sp, cache, k, v)
                files.append(f"{_key(sp, k, v)}.wav")
            rows.append({"key": _key(sp, 0, v), "ch": name, "text": sp, "files": files})
        print(f"{name}: {len(ch['lines'])} câu x{n} ({time.time() - t0:.0f}s)", flush=True)
    LO.atomic_write_text(cache / "takes.json", json.dumps(rows, ensure_ascii=False, indent=1), "takes.json")
    print(f"takes.json: {len(rows)} câu")


def _do_takes_weak(chs, cache: Path, n: int, only, early, nz, t0):
    tk = cache / "takes.json"
    if not tk.exists():
        raise SystemExit("takes --weak-only: chưa có tts/takes.json; chạy `takes 1` rồi `stt_takes.py` trước")
    old = json.loads(tk.read_text(encoding="utf-8"))
    score, thr = _weak_state(cache, old, early, nz)
    old_by_key = {r["key"]: r for r in old}
    rows, weak, ok, nosc = [], 0, 0, 0
    for name, ch in chs:
        if only and name not in only:
            # chương không làm lần này: giữ nguyên các dòng cũ của chương đó
            rows += [r for r in old if r.get("ch") == name]
            continue
        for x in ch["lines"]:
            sp, v = spoken(line_text(x)), line_voice(x)
            key = _key(sp, 0, v)
            prev = old_by_key.get(key)
            files = list(prev["files"]) if prev else []
            if key not in score:
                nosc += 1
                print(f"  ? {name}: chưa có điểm bản 1, bỏ qua: {sp[:60]}", flush=True)
            elif score[key] <= thr:
                ok += 1
            else:
                weak += 1
                for k in range(n):
                    tts_line(sp, cache, k, v)
                    f = f"{_key(sp, k, v)}.wav"
                    if f not in files:
                        files.append(f)
            if not files:
                continue       # chưa từng đọc bản nào: không đoán
            rows.append({"key": key, "ch": name, "text": sp, "files": files})
        print(f"{name}: {len(ch['lines'])} câu ({time.time() - t0:.0f}s)", flush=True)
    LO.atomic_write_text(cache / "takes.json", json.dumps(rows, ensure_ascii=False, indent=1), "takes.json")
    print(f"takes.json: {len(rows)} câu; đọc thêm cho {weak} câu vượt ngưỡng {thr}, {ok} câu đã đạt ở bản 1, {nosc} câu chưa có điểm bản 1")


def do_pick(topic):
    """Lỗi = khoảng cách sửa theo KÝ TỰ / độ dài (cả hai phía qua cùng bộ chuẩn hoá của vieneu: số -> chữ).
    Hoà thì chọn bản có độ dài gần trung vị nhất (tránh bản kéo lê / đọc vội)."""
    import soundfile as sf
    from vieneu_utils.phonemize_text import PuncNormalizer
    nz = PuncNormalizer()
    spec, chs, od = load(topic)
    cache = od / "tts"
    rows = json.loads((cache / "takes.json").read_text(encoding="utf-8"))
    hyp = json.loads((cache / "transcripts.json").read_text(encoding="utf-8"))
    picks, bad, gain = _picks(cache), [], 0
    for r in rows:
        sc = []
        for k, f in enumerate(r["files"]):
            if f not in hyp:     # take chưa nghe (STT dừng sớm): coi như không được chọn
                continue
            e = take_score.line_error(r["text"], hyp[f], nz)
            sc.append((k, e, sf.info(str(cache / f)).duration))
        if not sc:
            continue
        med = sorted(d for _, _, d in sc)[len(sc) // 2]
        k, e, _ = min(sc, key=lambda z: (round(z[1], 3), abs(z[2] - med)))
        gain += sc[0][1] > e
        picks[r["key"]] = k
        if e > 0.08:
            bad.append((r["ch"], e, r["text"], hyp[r["files"][k]]))
    LO.atomic_write_text(cache / "picks.json", json.dumps(picks, indent=1), "picks.json")
    print(f"picks.json: {len(picks)} câu; {gain} câu bản 0 kém hơn bản được chọn")
    for ch, e, t, h in sorted(bad, key=lambda z: -z[1]):
        print(f"  ! {ch} {e:.0%}\n    viết: {t}\n    nghe: {h}")


def word_lines(t: dict, wav: Path) -> list[dict]:
    env, hop = hf_align.energy_envelope(wav)
    out = []
    for seg in t["segments"]:
        toks = seg["text"].split()
        wts = [sum(hf_align.token_weight(y) for y in spoken(x).split()) for x in toks]   # chữ đọc khác -> trọng số theo cách đọc
        times = hf_align.word_times(env, hop, seg["start"], seg["end"], wts)
        out.append({"text": seg["text"], "start": seg["start"], "end": seg["end"], **({"ask": 1} if seg.get("ask") else {}),
                    "words": [{"w": x, "t": a, "d": d} for x, (a, d) in zip(toks, times)]})
    return out


# ---------------- ảnh Commons (dùng tự do, có ghi công) ----------------
def fetch_img(file: str, dst: Path, credits: dict) -> dict:
    from PIL import Image
    meta = dst.with_suffix(".json")
    if file.startswith("EXT:") and not (dst.exists() and meta.exists()):   # ảnh ngoài Commons: tải trước bằng media_search.py
        raise SystemExit(f"{file}: chưa có {dst.name} — chạy motion/long/media_search.py get/sat trước")
    if not dst.exists() or not meta.exists():
        def info(width=None):
            prm = {"action": "query", "prop": "imageinfo", "titles": file, "iiprop": "url|size|extmetadata", "format": "json", "formatversion": "2"}
            if width:
                prm["iiurlwidth"] = width
            with urllib.request.urlopen(urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(prm), headers=UA), timeout=60) as r:
                return json.loads(r.read())["query"]["pages"][0]["imageinfo"][0]
        for k in range(6):
            try:
                ii = info()
                Wd = next((w for w in (1920, 1280, 960, 500, 330) if w < ii["width"]), None)   # bản gốc bị 429 -> thumb cỡ chuẩn
                if Wd:
                    ii = info(Wd)
                md = ii.get("extmetadata", {})
                lic = md.get("LicenseShortName", {}).get("value", "")
                if not license_allowed(lic):
                    raise SystemExit(f"{file}: giấy phép '{lic}' không dùng được cho kênh này")
                artist = re.sub(r"<[^>]+>", "", md.get("Artist", {}).get("value", "")).strip()[:120]
                url = ii.get("thumburl") or ii["url"]
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                    raw = r.read()
                break
            except SystemExit:
                raise
            except Exception as e:
                if k == 5:
                    raise
                time.sleep(4 * (k + 1) + (10 if "429" in str(e) else 0))
        im = Image.open(io.BytesIO(raw))
        if im.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", im.size, (255, 255, 255)); im = im.convert("RGBA"); bg.paste(im, mask=im.split()[-1]); im = bg
        im = im.convert("RGB")
        if max(im.size) > 2400:
            im.thumbnail((2400, 2400))
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, quality=90)
        meta.write_text(json.dumps({"file": file, "license": lic, "artist": artist}, ensure_ascii=False), encoding="utf-8")
        time.sleep(1.0)
    m = json.loads(meta.read_text(encoding="utf-8"))
    if not re.search(r"public domain|^pd|cc0|no restrictions", m["license"], re.I):
        credits[file] = m
    # ảnh AI không phải tư liệu: để trống giấy phép thì engine không hiện dòng "ẢNH: TƯ LIỆU · PHẠM VI CÔNG CỘNG" (22/12)
    ai = str(file).startswith("EXT:ai") or str(m.get("file", "")).startswith("EXT:ai")
    with Image.open(dst) as im:
        if ai:
            return {"w": im.size[0], "h": im.size[1], "lic": "", "by": "", "pd": False}
        return {"w": im.size[0], "h": im.size[1], "lic": m["license"], "by": m.get("artist", ""),
                "pd": bool(re.search(r"public domain|^pd|cc0|no restrictions", m["license"], re.I))}


def probe_dur(p: Path) -> float:
    r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    return float(r.stdout.strip())


def probe_color(p: Path) -> dict:
    """color_transfer / primaries / matrix của stream hình. Lỗi ffprobe nằm ở khóa ``_error``."""
    r = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=color_transfer,color_primaries,color_space",
         "-of", "json", str(p)],
        capture_output=True, text=True)
    if r.returncode != 0 or not (r.stdout or "").strip():
        return {"_error": (r.stderr or "ffprobe không trả màu").strip()[-240:]}
    try:
        streams = json.loads(r.stdout).get("streams") or []
    except json.JSONDecodeError:
        return {"_error": "ffprobe trả JSON hỏng"}
    return streams[0] if streams else {}


def collect_html_lint(topic: str, only=None) -> list[str]:
    """Con dấu, tiêu đề thẻ, clip HDR. Chương chưa có giọng thì bỏ qua (bước html sẽ báo thiếu file)."""
    spec, chs, od = load(topic)
    problems: list[str] = []
    seen: set[str] = set()
    geo_pins: dict = {}   # toạ độ ghim trên sân khấu, cho kiểm tra nhãn bản đồ zoom
    for g, v in (spec.get("geo") or {}).items():
        hf_geo.BOX = tuple(v.get("box", (180, 130, 1740, 850)))
        geo_pins[g] = {p["name"]: (p["x"], p.get("label", "")) for p in hf_geo.bake({"countries": [], "bbox": v["bbox"], "pins": v["pins"]})["_geo"]["pins"]}
    for name, ch in chs:
        if only and name not in only:
            continue
        tj, wav = od / name / "timing.json", od / name / "voice.wav"
        if not tj.exists() or not wav.exists():
            continue
        t = json.loads(tj.read_text(encoding="utf-8"))
        d = float(t["duration"])
        scenes = plan(ch, word_lines(t, wav), d, name)
        ec = spec.get("endcard", 0) if name == spec["chapters"][-1] else 0
        if ec:
            scenes.append({"type": "endcard", "t0": d, "t1": d + ec, "bg": spec.get("endcardBg"),
                           "sub": spec.get("endcardSub", "HỒ SƠ TIẾP THEO")})
        problems.extend(lint_html.check_scenes(name, scenes, geo_pins))
        problems.extend(lint_html.kinetic_problems(name, scenes, variety.LOOKS[spec.get("look") or "classic"]["sans"][0], variety.LOOKS[spec.get("look") or "classic"].get("kw", 1.0)))
        for i, s in enumerate(scenes):
            if not s.get("vid"):
                continue
            vid = str(s["vid"])
            if vid in seen:
                continue
            src = od / "broll" / f"{vid}.mp4"
            if not src.exists():
                continue
            seen.add(vid)
            msg = lint_html.hdr_problem(name, i, vid, probe_color(src))
            if msg:
                problems.append(msg)
            wh = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                 "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout.strip().split(",")
            if len(wh) == 2 and wh[0].isdigit() and int(wh[1]) > int(wh[0]):   # clip quay dọc tràn khung 16:9 sẽ mất 2/3 hình
                problems.append(f"{name} cảnh {i}: clip {vid} quay dọc ({wh[0]}x{wh[1]}), sẽ bị cắt trên khung ngang — đổi clip ngang")
    return problems


def _refuse_html_lint(topic: str, only=None) -> None:
    bad = collect_html_lint(topic, only)
    if bad:
        raise SystemExit("html lint:\n  " + "\n  ".join(bad))


# ---------------- beat text: motion/beatfx.py chọn hiệu ứng chữ (engine/beat.js), dùng chung với Short ----------------
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from beatfx import assign_beats as _assign_beats  # noqa: E402
import variety  # noqa: E402  (nhạc nền theo mood + diện mạo riêng từng video, chống "repetitive content")
THEME = {"name": ""}
BEAT2 = {"on": False}    # spec "beat2": true -> bố cục cảnh chữ + từ nhấn + giới hạn sync (PM 09/10/2026). Video cũ: tắt, y hệt từng byte.


def assign_beats(sc: list[dict], ch: dict, lines: list[dict] | None = None) -> None:
    pools = CHAN.get("pools")
    if pools and pools.get("sync") and lines:   # MIM: dòng lớn được đọc trọn -> hiện từng chữ theo giọng
        from beatfx import apply_sync
        apply_sync(sc, lines, every=3 if BEAT2["on"] else 1, max_lead=1.2 if BEAT2["on"] else None)
    _assign_beats(sc, THEME["name"] + "|" + ch.get("title", ""), pools=pools)
    if BEAT2["on"]:
        from beatfx import assign_layouts, layout_items, pick_em, pull_main
        pull_main(sc)
        assign_layouts(sc, THEME["name"] + "|" + ch.get("title", ""))
        layout_items(sc)
        pick_em(sc)


# ---------------- kế hoạch cảnh ----------------
def aligned_source(ch: dict) -> list[dict]:
    """Spec cảnh khớp chỉ số với kết quả plan() gần nhất (đã tính cảnh autosplit); chưa plan thì là ch["scenes"]."""
    return ch.get("_aligned_scenes") or ch.get("scenes", [])


def plan(ch: dict, lines: list[dict], dur: float, name: str | None = None) -> list[dict]:
    A = Anchors(lines)
    # Cảnh dài hơn MAX_SHOT_S (giọng thật lâu hơn giờ ước lượng lúc viết bảng cắt) được tách tự động (autosplit.py).
    # ch["scenes"] giữ nguyên (mọi lint khác đọc nó); danh sách đã tách đặt ở ch["_aligned_scenes"], khớp chỉ số với kết quả plan
    # (dùng cho kinetic_style.apply qua aligned_source). Tính lại mỗi lần gọi từ spec gốc nên xác định và lặp lại không đổi.
    new_specs, split_n = autosplit.apply(ch["scenes"], lines, dur, A)
    # Ngược lại: cảnh ảnh/clip NGẮN hơn MIN_SHOT_S (giọng thật nhanh hơn giờ ước lượng) được gộp vào cảnh kề, in từng lần gộp.
    new_specs, merged, unmerged = autosplit.merge_short(new_specs, lines, dur, A)
    ch["_aligned_scenes"] = new_specs
    for m in merged:
        print(f"  automerge {name or ch.get('title') or '?'}: {m}", flush=True)
    for m in unmerged:
        print(f"  ! automerge {name or ch.get('title') or '?'}: {m} (cổng thời lượng sẽ báo)", flush=True)
    if split_n:
        print(f"  autosplit {name or ch.get('title') or '?'}: {sum(split_n.values())} cảnh dài đã tách ("
              + ", ".join(f"{k} {v}" for k, v in sorted(split_n.items())) + ")", flush=True)
    sc = []
    for i, s in enumerate(new_specs):
        # data của canvas đổi mốc riêng (số = giây từ đầu cảnh, không phải chỉ số câu) sau khi biết t0
        raw = s.get("type") == "canvas" and isinstance(s.get("data"), dict)
        r = resolve({k: v for k, v in s.items() if k != "at" and not (raw and k == "data")}, A)
        if raw:
            r["data"] = s["data"]
        r["t0"] = 0.0 if i == 0 else A(s["at"])
        sc.append(r)
    errs = []      # báo MỌI cảnh quá ngắn của chương trong một lần, không dừng ở cảnh đầu tiên
    for i, r in enumerate(sc):
        r["t1"] = sc[i + 1]["t0"] if i + 1 < len(sc) else dur
        if r["t1"] <= r["t0"] + 0.6:
            if i + 1 < len(sc):     # lỗi nằm ở mốc "at" của cảnh SAU, không phải cảnh bị báo (retro 3 mục 13: "cảnh 0 (chapter) quá ngắn" ×3)
                nxt = new_specs[i + 1]
                why = (f" — cảnh {i + 1} ({nxt.get('type')}) neo at={nxt.get('at')!r} trùng mốc với cảnh {i}"
                       + (" (thẻ chương luôn bắt đầu ở 0): neo cảnh sau vào câu 1 hoặc một từ ≥ 0,6 s sau đầu câu 0" if i == 0 and r["type"] == "chapter" else ""))
            else:
                why = " — cảnh cuối chạm hết chương"
            errs.append(f"cảnh {i} ({r['type']}) quá ngắn: {r['t0']:.2f}-{r['t1']:.2f}{why}")
    if errs:
        raise ValueError("; ".join(errs))
    for i, r in enumerate(sc):
        t0, t1, ty = r["t0"], r["t1"], r["type"]
        if ty == "canvas" and isinstance(r.get("data"), dict):
            r["data"] = {**canvas_scene.relative(r["data"], A, t0), "dai": round(t1 - t0, 3)}
        if ty == "candles":            # dữ liệu nến + chỉ báo tính ở Python (motion/long/chartdata.py), JS chỉ vẽ
            chartdata.attach(r)
        if ty == "race":
            chartdata.attach_race(r)
        if ty in ("breadth", "basket"):   # độ rộng / treemap vốn hoá HOSE (chartdata.attach_breadth / attach_basket)
            r.setdefault("drawAt", round(t0 + 0.4, 3))
            r.setdefault("until", round(max(r["drawAt"] + 0.3, min(t1 - 0.8, r["drawAt"] + (2.4 if ty == "breadth" else 2.2))), 3))
            if ty == "breadth" and r.get("animate"):
                r["animate"].setdefault("at", round(r["until"] + 0.4, 3))
                r["animate"].setdefault("until", round(max(r["animate"]["at"] + 0.5, min(t1 - 0.6, r["animate"]["at"] + 4)), 3))
            (chartdata.attach_breadth if ty == "breadth" else chartdata.attach_basket)(r)
        if ty == "date":
            if sum(c.isalpha() for c in r["date"]) > 1:   # mỗi ký tự không phải số là ô 44px -> chữ chồng nhau ("GIỮA 2027", CK E6 23/10/2026)
                print(f"  ! WARNING cảnh date '{r['date']}': chữ cái trong 'date' chồng nhau — để chữ vào 'day' (vd day 'GIỮA NĂM', date '2027')")
            r.setdefault("dayAt", t0 + 0.15)
            ng = len("".join(c if c.isdigit() else " " for c in r["date"]).split())
            r.setdefault("groupAt", [t0 + 0.4 + 0.3 * g for g in range(ng)])
            if isinstance(r.get("sub"), str):   # engine đọc sub.text/sub.at; chuỗi trần hiện chữ "undefined" (retro 23/10/2026: CK E4/E5/E6)
                r["sub"] = {"text": r["sub"], "at": round(r["groupAt"][-1] + 0.6 if r["groupAt"] else t0 + 0.6, 3)}
        if ty == "quote":
            if "typeAt" in r:
                r["at"] = r.pop("typeAt")
            r.setdefault("at", t0 + 0.45)
            r.setdefault("typeDur", round(min(len(r["text"]) * 0.035, (t1 - r["at"]) * 0.75), 3))
        if ty == "counter":
            if "countAt" in r:
                r["at"] = r.pop("countAt")
            r.setdefault("at", t0 + 0.2)
            r.setdefault("until", round(r["at"] + min(1.8, (t1 - t0) * 0.6), 3))
        if ty == "map":
            for k, p in enumerate(r.get("pins") or []):
                p.setdefault("at", round(t0 + 0.5 + 0.35 * k, 3))
            for q in r.get("routes") or []:
                q.setdefault("until", round(q["at"] + 1.0, 3))
        if ty == "slam":
            if "hitAt" in r:
                r["at"] = r.pop("hitAt")
            r.setdefault("at", round(t0 + 0.15, 3))
        if ty == "split":
            r["a"].setdefault("at", t0 + 0.15); r["b"].setdefault("at", t0 + 0.5)
            if r.get("sign"):
                r.setdefault("signAt", t0 + 0.9)
        if ty == "bars":
            for k, q in enumerate(r["items"]):
                q.setdefault("at", round(t0 + 0.4 + 0.35 * k, 3))
        if ty == "timeline":
            for k, q in enumerate(r["items"]):
                q.setdefault("at", round(t0 + 0.3 + 0.5 * k, 3))
        if ty == "org":
            for k, q in enumerate(r["nodes"]):
                q.setdefault("at", round(t0 + 0.3 + 0.3 * k, 3))
        if ty == "cards":
            r.setdefault("flips", [round(t0 + 0.8 + 0.5 * k, 3) for k in range(len(r["cards"]))])
        if ty in ("kinetic",) or r.get("kin"):
            for k, q in enumerate(r.get("items") or r.get("kin") or []):
                q.setdefault("at", round(t0 + 0.2 + 0.4 * k, 3))
        if ty == "print" and r.get("side"):
            for k, q in enumerate(r["side"].get("lines") or []):
                q.setdefault("at", round(t0 + 0.8 + 0.6 * k, 3))
        if ty == "quote" and r.get("qline") is not None:     # câu đọc giọng trích -> sóng âm chạy đúng lúc giọng vang
            q = lines[r["qline"]]
            r.setdefault("voiceAt", q["start"]); r.setdefault("voiceEnd", q["end"]); r["radio"] = True
        if ty == "seismo":
            r.setdefault("hitAt", round(t0 + 2.0, 3))
        if ty == "saint":
            r.setdefault("burnAt", round(t0 + 1.5, 3))
            r.setdefault("burnDur", round(max(1.5, min(4.5, t1 - r["burnAt"] - 0.4)), 3))
        if ty == "pizzini":
            for k, q in enumerate(r.get("notes") or []):
                q.setdefault("at", round(t0 + 0.5 + 1.2 * k, 3))
                q.setdefault("typeDur", round(min(len(q["text"]) * 0.045, 2.6), 3))
            if r.get("cipher"):
                r["cipher"].setdefault("at", round(t0 + 0.6, 3))
                r["cipher"].setdefault("decodeAt", round(r["cipher"]["at"] + 0.3 + 0.18 * len(r["cipher"]["word"]), 3))
        if ty == "dots":
            for k, q in enumerate(r.get("groups") or []):
                q.setdefault("at", round(t0 + 1.8 + 1.2 * k, 3))
        if ty == "board":
            for k, q in enumerate(r.get("pins") or []):
                q.setdefault("at", round(t0 + 0.3 + 0.45 * k, 3))
            for k, q in enumerate(r.get("links") or []):
                q.setdefault("at", round(t0 + 0.6 + 0.45 * k, 3))
        if ty == "memorial":
            for k, q in enumerate(r["names"]):
                q.setdefault("at", round(t0 + 0.8 + 0.7 * k, 3))
        if ty == "calendar":
            r.setdefault("endAt", round(t1 - 1.0, 3))
        if ty == "sticker":
            for k, q in enumerate(r["items"]):
                q.setdefault("at", round(t0 + 0.4 + 0.7 * k, 3))
        if ty == "file":
            for k, q in enumerate(r.get("rows") or []):
                q.setdefault("at", round(t0 + 0.9 + 0.5 * k, 3))
        if ty == "ledger":
            for k, q in enumerate(r.get("rows") or []):
                q.setdefault("at", round(t0 + 0.6 + 0.5 * k, 3))
        if ty in ("waterfall", "stack"):   # chart.js 27/10/2026: bước/cột chưa neo thì hiện lần lượt sau đầu cảnh
            if ty == "waterfall":
                r["start"].setdefault("at", round(t0 + 0.4, 3))
            for k, q in enumerate(r.get("steps" if ty == "waterfall" else "groups") or []):
                q.setdefault("at", round(t0 + 0.9 + 0.6 * k, 3))
            if ty == "waterfall" and r.get("end"):
                last = max([q["at"] for q in r.get("steps") or []] + [r["start"]["at"]])
                r["end"].setdefault("at", round(min(t1 - 0.5, last + 0.7), 3))
        if ty == "heat":
            r.setdefault("drawAt", round(t0 + 0.5, 3))
            r.setdefault("until", round(max(r["drawAt"] + 0.3, min(t1 - 1.2, r["drawAt"] + 0.35 * len(r["cells"]))), 3))
    assign_beats(sc, ch, lines)
    return sc


# ---------------- lint "chữ đầu tiên đến muộn" (retro 1 mục 4 -> lặp ở retro 2 mục 2 = LỖI QUY TRÌNH) ----------------
# Luật "neo dòng đầu vào từ ĐẦU câu" có từ 06/10 nhưng không có công cụ chặn -> D1 ×4, MIM #2 ×5 màn trống 1,7–4,2 s.
# Lint đọc chính danh sách cảnh sẽ nướng vào data.js: cảnh KHÔNG có nền (img/vid/bg) mà phần tử đầu tiên hiện > LATE_MAX
# giây sau đầu cảnh -> `html` cảnh báo, `render` từ chối (trừ khi --allow-late). Hiệu chỉnh 07/10 trên mim-ai-voice +
# ck-c2-phien-giao-dich: 0 cảnh vượt (kinetic sớm nhất ≤ 0,4 s; slam ≤ 0,76 s; counter ≤ 0,2 s).
LATE_MAX = 1.0
# Loại cảnh mà engine tự dựng khung/tiêu đề trong ≤ 0,5 s đầu cảnh, độc lập với mốc neo (casewide.js/lab.js/chart.js):
# thẻ chương, logo, màn kết, câu hỏi, giấy trích, sổ, khung biểu đồ (tiêu đề t0+0.1), cửa sổ chat, ảnh in/ảnh, hồ sơ, bản đồ.
# Bộ style #258. Script chỉ được nhét vào HTML khi chương có cảnh này, để chương cũ giữ nguyên từng byte.
STYLE_VISUAL_TYPES = frozenset({"woodcut", "papercut", "oneline", "film16", "blueprint", "pencil"})
FRAME_TYPES = {"chapter", "brand", "endcard", "question", "quote", "ledger", "bars", "chat", "print", "photo", "pano", "broll", "file",
               "candles", "race", "breadth", "basket", "book", "map", "guess", "nn", "go", "qr", "barcode", "flap", "captcha", "keyboard",
               "myth", "source", "units", "chess", "waterfall", "heat", "stack",
               "escape", "glass", "zoom",   # #733: khung/kính/ảnh nền dựng ngay đầu cảnh
               "desk",   # #674 P7: mặt bàn dựng ngay từ đầu cảnh
               "ruler",   # đồ hoạ dựng khung và bậc đầu ngay từ đầu cảnh
               "flow",
               "lanes",
               "canvas",   # canvas vẽ khung đầu ngay khi dựng
               *STYLE_VISUAL_TYPES}   # style: khung đầy từ build(); 3 tên trước style: lab.js (khung ≤ t0+0.2)
_NOT_START = {"t0", "t1", "until", "voiceEnd", "endAt", "typeDur", "burnDur", "dur"}
_DATA_LISTS = {"dots", "rects", "vals", "bars", "candles", "ohlc", "series", "cells", "keys"}     # mảng số liệu biểu đồ, không phải mốc


def unresolved_cues(o, path=""):
    """Mốc còn ở dạng [dòng, "từ", …] sau khi plan = khoá chưa khai trong BLD.ANCHORS -> engine nhận mảng thay vì giây.
    Retro 12/10/2026 (MIM "Mã QR"): modulesAt/hl/okAt của cảnh qr và crashAt của cảnh flap không được đổi ra giây,
    chấm đen không hiện, chữ "vẫn đọc được" hiện ngay đầu cảnh; qa_blank và freezedetect đều không bắt được."""
    out = []
    if isinstance(o, dict):
        for k, v in o.items():
            if k in _DATA_LISTS:
                continue
            if isinstance(v, list) and len(v) >= 2 and isinstance(v[0], int) and not isinstance(v[0], bool) and (v[1] is None or isinstance(v[1], str)):
                out.append(f"{path}.{k}={v}")
            else:
                out += unresolved_cues(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            out += unresolved_cues(v, f"{path}[{i}]")
    return out


# Thẻ sổ (ledger): mỗi dòng là "khoá  giá trị" trên MỘT hàng, chữ JetBrains Mono (rộng 0,6 em), không xuống dòng.
# (ô trong, cỡ chữ dòng, cỡ chữ dòng tổng, khoảng cách, bề rộng tối thiểu của khoá tính theo em) -- lấy từ casewide.css.
# 15/10/2026: "chart" theo .th-chart .ledger .row 44px / tot 50px / gap 48 (trước ghi 34/40/24 -> B4 lọt dòng tràn thẻ)
LEDGER_BOX = {"lab": (1128, 46, 52, 48, 2.2), "chart": (1208, 44, 50, 48, 0), None: (968, 34, 40, 24, 0)}


def ledger_overflow(scenes, theme) -> list[str]:
    """Dòng sổ dài hơn ô -> khoá và giá trị đè lên nhau / tràn khỏi thẻ. Retro 4 (12/10/2026): MIM "Flappy Bird" đã upload với
    2 dòng như vậy (ch02, ch05); soi khung hình chỉ bắt được 1 dòng (ch04). Chốt: đo trước khi render, vượt là dừng."""
    box, fs, fst, gap, kmin = LEDGER_BOX.get(theme, LEDGER_BOX[None])
    out = []
    for k, sc in enumerate(scenes):
        if sc["type"] != "ledger":
            continue
        # The ledger has no clipping boundary of its own.  A row that reaches
        # #caps hides the subtitles even when every individual row fits.
        row_h, row_limit, caps_top = scene_params.LEDGER_LIMITS.get(theme, scene_params.LEDGER_LIMITS["default"])
        row_count = len(sc.get("rows") or []) + (1 if sc.get("total") else 0)
        if row_count > row_limit:
            out.append(f"ledger#{k} {row_count} dòng (rows + total) > {row_limit} (row {row_h}px, #caps y={caps_top}px)")
        for r in [*sc.get("rows", []), *([{**sc["total"], "tot": True}] if sc.get("total") else [])]:
            f = fst if r.get("tot") else fs
            w = (max(len(str(r.get("k", ""))) * 0.6, kmin) + len(str(r.get("v", ""))) * 0.6) * f + gap
            if w > box:
                out.append(f"ledger#{k} \"{r.get('k')} | {r.get('v')}\" ≈ {w:.0f}px > {box}px")
    return out


# Trang của công ty chứng khoán / ngân hàng / ví: không dẫn làm nguồn trên kênh CK (retro 15/10/2026: C5 dẫn dsc.com.vn).
CK_BRAND_DOMAINS = ("dsc.com.vn", "ssi.com.vn", "vndirect", "vps.com.vn", "tcbs", "hsc.com.vn", "mbs.com.vn", "vcbs", "bsc.com.vn",
                    "fpts", "kbsec", "kbsv", "mirae", "shs.com.vn", "techcombank", "vietcombank", "vietinbank",
                    "bidv", "agribank", "acb.com.vn", "vpbank", "mbbank", "tpbank", "sacombank", "hdbank", "momo", "zalopay")


def ck_source_brands(spec) -> list[str]:
    if (spec.get("channel") or "") != "CK":
        return []
    srcs = (spec.get("youtube") or {}).get("sources") or spec.get("sources") or []
    return [u for u in srcs if any(d in u.lower() for d in CK_BRAND_DOMAINS)]


def bars_collide(scenes) -> list[str]:
    """Tiêu đề biểu đồ (.bch .t 44px, trái) và chú thích (.bch .u 22px mono +.18em, phải) cùng một hàng 1620px, không xuống
    dòng -> dài là đè nhau. Retro 15/10/2026: B4 ch02, MIM khuôn mặt ch06 đè chữ; soi khung hình mới thấy."""
    out = []
    for k, sc in enumerate(scenes):
        if sc.get("title") and sc.get("unit") and sc["type"] in ("bars", "chart", "line"):
            w = len(sc["title"]) * 26.8 + len(sc["unit"]) * 17.1 + 24     # đo trên khung D3 ch02: 26.7 / 17.1 px mỗi ký tự, chừa 24px
            if w > 1620:
                out.append(f"{sc['type']}#{k} tiêu đề {len(sc['title'])} + chú thích {len(sc['unit'])} ký tự ≈ {w:.0f}px > 1620px")
        # Nhãn trục cột (.bk 24px mono +.1em, nowrap) trong ô 1620/n px: dài là đè nhãn cột bên (retro 23/10/2026: CK E5 ch01
        # "MỖI NGƯỜI PHỤ THUỘC · 2025" chồng nhãn 2026; A2 ch04 8 cột nhãn 16–22 ký tự).
        if sc["type"] == "bars" and sc.get("items"):
            slot, it = 1620 / len(sc["items"]), sc["items"]
            ws = [len(str(q.get("k", ""))) * 16.8 for q in it]          # đo trên khung E5 ch01: ~16,8 px mỗi ký tự
            for a in range(len(it) - 1):                                # hai nhãn kề nhau, mỗi nhãn canh giữa ô của nó
                if (ws[a] + ws[a + 1]) / 2 > slot - 16:
                    out.append(f"bars#{k} nhãn cột '{it[a].get('k')}' + '{it[a + 1].get('k')}' chồng nhau (ô {slot:.0f}px)")
            if ws and (ws[0] / 2 > slot / 2 + 140 or ws[-1] / 2 > slot / 2 + 140):   # nhãn đầu/cuối tràn mép khung
                out.append(f"bars#{k} nhãn cột đầu/cuối tràn mép khung")
    return out


def _starts(o, key=None):
    """Mọi mốc BẮT ĐẦU hiện (at, *At, flips, wt[0]) trong một cảnh đã plan."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k not in _NOT_START:
                yield from _starts(v, k)
    elif isinstance(o, list):
        if key in _DATA_LISTS:
            return
        if key == "wt":
            if o and isinstance(o[0], (int, float)):
                yield float(o[0])
            return
        for v in o:
            yield from _starts(v, key)
    elif isinstance(o, (int, float)) and not isinstance(o, bool) and key and (key == "at" or key.endswith("At") or key == "flips"):
        yield float(o)


def first_delay(s: dict) -> float | None:
    """Giây từ đầu cảnh tới lúc phần tử đầu tiên của cảnh hiện (theo cách engine dựng). None = không có mốc nào."""
    ts = [t for t in _starts(s) if t >= s["t0"] - 0.5]
    if not ts:
        return None
    d = min(ts) - s["t0"]
    if s["type"] == "kinetic" and d > 2.0:     # casewide.js B.kinetic: dòng đầu đến muộn > 2 s -> kéo về t0+0.5
        d = 0.5
    return d


def late_first(scenes: list[dict], ch: str = "", child_deadline: bool = True) -> list[str]:
    """Cảnh trống đầu: [chương, chỉ số cảnh, loại, độ trễ]. Counter: số đứng yên ở giá trị `from` (vd. "+0%") tới lúc đếm
    -> sai nghĩa dù có nền (retro 2 mục 3), nên soi cả khi có ảnh/clip."""
    out = []
    children = {
        "org": "nodes", "timeline": "items", "ledger": "rows", "file": "rows",
        # Kinetic lines are deliberately sequential narration, unlike the
        # independently meaningful children below.
        "dots": "groups", "board": "pins", "sticker": "items",
        "memorial": "names", "evidence": "callouts", "pizzini": "notes",
        "map": "pins", "split": None,
    }
    for i, s in enumerate(scenes):
        ty = s.get("type", "?")
        field = children.get(ty)
        parts = list(s.get(field) or []) if field else ([s.get("a"), s.get("b")] if ty == "split" else [])
        if ty == "ledger" and s.get("total"):
            parts.append(s["total"])
        if child_deadline and len(parts) >= 2:
            second = parts[1]
            at = second.get("at") if isinstance(second, dict) else None
            if isinstance(at, (int, float)) and not isinstance(at, bool) and at - s["t0"] > LATE_MAX:
                out.append(f"{ch} cảnh {i} {ty}: phần tử con thứ hai hiện sau {at - s['t0']:.1f}s — phải <= {LATE_MAX:.1f}s")
        if ty == "counter":
            d = s.get("at", s["t0"]) - s["t0"]
            if d > LATE_MAX:
                out.append(f"{ch} cảnh {i} counter: số đứng yên ở {s.get('prefix', '')}{s.get('from', 0)}{s.get('suffix', '')} "
                           f"{d:.1f}s rồi mới đếm (bỏ countAt hoặc neo vào từ đầu câu)")
            continue
        if ty in FRAME_TYPES or s.get("img") or s.get("vid") or s.get("bg"):
            continue
        d = first_delay(s)
        if d is not None and d > LATE_MAX:
            out.append(f"{ch} cảnh {i} {ty}: phần tử đầu tiên hiện sau {d:.1f}s — màn trống (neo dòng đầu vào từ ĐẦU câu, "
                       f"hoặc thêm nền img/bg)")
    return out


def late_report(topic, only=None) -> list[str]:
    """Đọc data.js đã dựng của các chương (sẽ render) -> danh sách cảnh trống đầu."""
    spec, chs, od = load(topic)
    out = []
    for name, _ in chs:
        f = od / name / "data.js"
        if only and name not in only:
            continue
        if not f.exists():      # `html` hỏng giữa chừng -> chương không có data.js; trước đây bị bỏ qua và báo "OK" (MIM #7 09/10)
            out.append(f"{name}: THIẾU data.js — `html` chưa dựng được chương này (xem lỗi của lệnh html)")
            continue
        case = json.loads(f.read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))
        # Existing rendered data is kept as a baseline for the historical
        # blank-screen lint.  The stricter child rhythm gate is enforced in
        # do_html on every newly planned chapter.
        out += late_first(case["scenes"], name, child_deadline=False)
        if BEAT2["on"]:      # beat2: cả dòng CHÍNH cũng phải hiện sớm (late_first chỉ nhìn phần tử đầu tiên)
            from beatfx import light_start, overflow_lines
            out += light_start(case["scenes"], name)
            # tràn chữ vượt cả mức beat2.js tự co (40%) = chắc chắn cắt mép -> render từ chối như màn trống (retro 3 mục 15, LỖI QUY TRÌNH)
            out += [w for w in overflow_lines(case["scenes"], name) if "CẮT MÉP" in w]
    return out


# ---------------- lint mốc cảnh trùng thẻ chương (retro 3 mục 13: lặp 3 lần trong một ngày — MIM #6 ch04–07, D2 ch01–02, MIM #7 ch06) -------
# Thẻ chương (cảnh 0) luôn bắt đầu ở 0; cảnh 1 neo vào câu 0 / chữ đầu câu 0 -> cũng ở ~0 -> plan() báo "cảnh 0 (chapter) quá ngắn"
# giữa lúc `html` (sau TTS, sau khi tải ảnh, có khi trong chuỗi render). Lint TĨNH (không cần timing) chạy trước TTS và trước html,
# báo MỌI chương cùng lúc, nêu đúng cảnh cần sửa.
EARLY_WORDS = 2       # chữ thứ 1–2 của câu 0 (≈ < 0,6 s) coi là trùng mốc thẻ chương


def chapter_collisions(chs) -> list[str]:
    out = []
    for name, ch in chs:
        scenes, lines = ch.get("scenes") or [], ch.get("lines") or []
        if len(scenes) < 2 or scenes[0].get("type") != "chapter":
            continue
        at, bad = scenes[1].get("at"), False
        if isinstance(at, bool) or at is None:
            bad = at is None
        elif isinstance(at, int):
            bad = at == 0
        elif isinstance(at, float):
            bad = at < 0.6
        elif isinstance(at, list) and at and at[0] == 0:
            off = at[3] if len(at) > 3 else 0.0
            if len(at) < 2 or at[1] is None:
                bad = off < 0.6
            elif lines:
                ws = [norm(w) for w in line_text(lines[0]).split()]
                hits = [k for k, w in enumerate(ws) if w == norm(str(at[1]))]
                n = at[2] if len(at) > 2 else 0
                bad = n < len(hits) and hits[n] < EARLY_WORDS and off < 0.6
        if bad:
            out.append(f"{name} cảnh 1 ({scenes[1].get('type')}) neo at={at!r} trùng mốc 0 với thẻ chương (cảnh 0) — neo vào câu 1, "
                       f"hoặc một chữ từ thứ {EARLY_WORDS + 1} trở đi của câu 0")
    return out


def scene_gate(chs) -> None:
    bad = chapter_collisions(chs)
    if bad:
        raise SystemExit("lint cảnh (sửa gen_scenes.py rồi chạy lại):\n  " + "\n  ".join(bad))


def integrity_gate(chs, allow_repeat: bool = False, spec: dict | None = None) -> None:
    """Cổng toàn vẹn TRƯỚC TTS (retro 2 mục 16) — cùng luật với motion/long/script_lines.py, cho cả chNN.json sửa tay."""
    import script_lines
    bad = script_lines.gate([{"name": n, "lines": c["lines"]} for n, c in chs], allow_repeat, spec)
    if bad:
        raise SystemExit("integrity: lời đọc chưa qua cổng, chưa đọc câu nào:\n  " + "\n  ".join(bad)
                         + "\n(câu lặp cố ý: thêm --allow-repeat-line)")


HTML = """<!doctype html>
<html lang="vi" data-resolution="landscape">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1920, height=1080" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="{fonts}" rel="stylesheet" />
<link rel="stylesheet" href="assets/engine/casewide.css" />
<link rel="stylesheet" href="assets/engine/beat.css" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<script src="{data}"></script>
</head>
<body>
<!-- Video dài: {title} — sinh bởi motion/long/build_long.py, đừng sửa tay. -->
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="1920" data-height="1080" data-fps="30">
  <div class="layer" id="bed"></div>
{videos}
  <div class="layer" id="motes"></div>
  <div class="layer" id="stage"></div>
  <div class="layer" id="leak"></div>
  <svg class="layer" id="grain" width="1920" height="1080"><filter id="gn"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="3" seed="7"/></filter><rect width="100%" height="100%" filter="url(#gn)"/></svg>
  <div class="layer" id="vig"></div>
  <div class="layer" id="scrims"></div>
  <div id="prog"><i></i></div>
  <div id="hud"><div class="bar"></div><div class="t"></div></div>
  <div id="caps"></div>
  <div class="layer" id="flash"></div>
</div>
<script src="assets/engine/beat.js"></script>
<script src="assets/engine/lab.js"></script>
<script src="assets/engine/chart.js"></script>
<script src="assets/engine/casewide.js"></script>
</body>
</html>
"""


B2_CSS = '<link rel="stylesheet" href="assets/engine/beat2.css" />\n'
B2_JS = '<script src="assets/engine/beat2.js"></script>\n'


def beat2_advice(spec: dict) -> str | None:
    """Kênh MIM/CK mà spec chưa bật beat2 -> engine chữ cũ (sync mờ chờ lời, khuôn lặp): MIM #5 09/10 có 9 đoạn trống ở QA final,
    phải bật beat2 rồi render lại (retro 3 mục 17). Chỉ nhắc (video cũ dựng lại giữ đúng hình cũ)."""
    if spec.get("channel") in ("MIM", "CK") and not spec.get("beat2"):
        return f"spec chưa bật \"beat2\": true (kênh {spec['channel']}) — engine chữ cũ gây màn trống/lặp khuôn (retro 3 mục 17)"
    return None


STYLE_SNIP = (
    '<style>.hf-style-host{position:absolute;inset:0}.hf-style-host .lf-stage{position:absolute;inset:0}</style>\n'
    '<link rel="stylesheet" href="compositions/longform_styles.css" />\n'
    '<script src="compositions/longform_styles_boot.js"></script>\n'
    '<script src="compositions/longform_styles.js"></script>\n'
    '<script src="assets/engine/hf_styles.js"></script>\n'
)


TX_SNIP = '<script src="assets/engine/hf_transitions.js"></script>\n'
TX_NAMES = ("light_leak", "match_dissolve")


CV3_SNIP = '<script src="assets/engine/cine_v3.js"></script>\n'
CV3_PRE = '<script src="assets/engine/cine_v3_pre.js"></script>\n'   # P7: đăng ký cảnh `desk` TRƯỚC khi casewide dựng cảnh


def html_for(styles: bool = False, tx2: bool = False, cv3: bool = False, canh: tuple = ()) -> str:
    """HTML của composition; beat2 bật -> thêm beat2.css (sau beat.css) + beat2.js (sau beat.js, trước casewide.js).
    styles bật -> nạp bộ style #258 ngay trước casewide.js.
    canh: tên cảnh canvas chương có dùng -> nạp đúng scene.js đó ngay trước casewide.js.
    Cả hai tắt -> đúng HTML cũ từng byte (render_key của video cũ không đổi)."""
    if not BEAT2["on"] and not styles and not tx2 and not cv3 and not canh:
        return HTML
    h = HTML
    if BEAT2["on"]:
        h = h.replace('beat.css" />\n', 'beat.css" />\n' + B2_CSS, 1).replace('beat.js"></script>\n', 'beat.js"></script>\n' + B2_JS, 1)
        assert B2_CSS in h and B2_JS in h
    if canh:
        snip = "".join(f'<script src="assets/engine/canh/{c}/scene.js"></script>\n' for c in canh)
        h = h.replace('<script src="assets/engine/casewide.js"></script>', snip + '<script src="assets/engine/casewide.js"></script>', 1)
        assert snip in h
    if styles:
        h = h.replace('<script src="assets/engine/casewide.js"></script>',
                      STYLE_SNIP + '<script src="assets/engine/casewide.js"></script>', 1)
        assert "longform_styles.js" in h and h.index("longform_styles.js") < h.index("casewide.js")
    if tx2:   # chuyển cảnh light_leak / match_dissolve: chỉ nạp khi chương có dùng (chương cũ không đổi một byte)
        h = h.replace('<script src="assets/engine/casewide.js"></script>', TX_SNIP + '<script src="assets/engine/casewide.js"></script>', 1)
        assert "hf_transitions.js" in h
    if cv3:   # cinematic v3 (#674 P7): cine_v3_pre.js nạp ngay TRƯỚC casewide.js (bọc window.chartScenes để thêm B.desk)
        h = h.replace('<script src="assets/engine/casewide.js"></script>', CV3_PRE + '<script src="assets/engine/casewide.js"></script>', 1)
        assert h.index("cine_v3_pre.js") < h.index("casewide.js")
    if cv3:   # cinematic v3 (#674): nạp SAU casewide.js để thêm tween vào timeline đã dựng; chương cũ không có thẻ này
        h = h.replace('<script src="assets/engine/casewide.js"></script>\n', '<script src="assets/engine/casewide.js"></script>\n' + CV3_SNIP, 1)
        assert h.index("casewide.js") < h.index("cine_v3.js")
    return h


# hyperframes 0.8.75 huỷ render ("render_cancelled_parent_exited") khi BẤT KỲ tiến trình tổ tiên nào thoát (shell, phiên agent).
# Biến này tắt cơ chế đó; đổi lại bên gọi phải tự dọn cây tiến trình con (xem _run_watched).
HF_DETACHED = {"HYPERFRAMES_RENDER_DETACHED": "1"}
DISK_FULL_RE = re.compile(r"ENOSPC|no space left|not enough space on the disk|disk full", re.I)


def hf_env(extra_env=None):
    """Môi trường cho mọi lệnh `hyperframes render` của Long (thumb, still, gallery... dùng chung)."""
    return {**os.environ, **HF_DETACHED, **(extra_env or {})}


def run(cmd, extra_env=None, watch=None, log=None, **kw):
    """watch=<file đầu ra tạm>: chạy có nhịp tim, ghi log, canh treo và tự dọn cây tiến trình (render chương)."""
    env = hf_env(extra_env)
    env["PATH"] = FF + os.pathsep + env["PATH"]
    if watch is None:
        return subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    return _run_watched(cmd, env, Path(watch), log, **kw)


def _env_num(name, default):
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return float(default)


def _kill_tree(proc):
    """Dừng tiến trình con VÀ con cháu của nó (npx -> node -> Chrome/ffmpeg); không để render mồ côi giữ máy."""
    if proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        pass
    try:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=10)
    except (OSError, subprocess.SubprocessError):
        pass


def run_hf(cmd, env=None, **kw):
    """Lệnh `hyperframes render` nhỏ (thumb, still, sting, demo, gallery): như subprocess.run(capture_output=True, text=True)
    nhưng chạy trong nhóm tiến trình riêng và dừng CẢ CÂY (npx -> node -> Chrome/ffmpeg) khi có ngoại lệ, kể cả Ctrl+C.
    Cần vì HYPERFRAMES_RENDER_DETACHED tắt cơ chế tự huỷ của hyperframes. Không nhịp tim, không canh treo."""
    group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    proc = subprocess.Popen(cmd, env=hf_env() if env is None else env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace", **group, **kw)
    try:
        out, err = proc.communicate()
    except BaseException:
        _kill_tree(proc)
        raise
    return SimpleNamespace(returncode=proc.returncode, stdout=out or "", stderr=err or "")


FINAL_TIMEOUT_MIN_S = 300.0


def final_timeout(dur) -> float:
    """Hạn chờ một lệnh ffmpeg của bước final: max(300 s, 3 × thời lượng media)."""
    try:
        dur = float(dur)
    except (TypeError, ValueError):
        dur = 0.0
    return max(FINAL_TIMEOUT_MIN_S, 3.0 * dur) if math.isfinite(dur) else FINAL_TIMEOUT_MIN_S


def _run_final(step, cmd, dur):
    """run() có hạn chờ: 30/11/2026 final treo 1,5 giờ ở một lệnh ffmpeg khi máy quá tải. Quá hạn -> `final_stalled: <bước>`."""
    limit = final_timeout(dur)
    try:
        return run(cmd, timeout=limit)
    except subprocess.TimeoutExpired as e:
        raise SystemExit(f"final_stalled: {step}: ffmpeg không xong sau {limit:.0f} s (media {float(dur):.0f} s); "
                         "máy quá tải hoặc lệnh treo, chạy lại final") from e


def frozen_marker(video: Path) -> Path:
    return Path(video).with_suffix(".frozen_ok")


def _frozen_token(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def frozen_marked(video: Path, key: str) -> bool:
    """True khi video (đúng key này) đã qua _refuse_frozen: lúc render, hoặc ở một lượt final trước."""
    try:
        return frozen_marker(video).read_text(encoding="utf-8").strip() == _frozen_token(key)
    except OSError:
        return False


def mark_frozen_ok(video: Path, key: str, name: str) -> None:
    LO.atomic_write_text(frozen_marker(video), _frozen_token(key), name)


def _render_bytes(watch: Path, since: float) -> int:
    """Số byte render đã ghi: file -o, thư mục transaction cạnh nó, và thư mục làm việc %TEMP%/hf-render-* tạo sau `since`
    (trên Windows hyperframes ghi video-only.mp4 ở đó; file -o chỉ xuất hiện lúc cuối)."""
    def tree(root):
        total = 0
        for base, _, files in os.walk(root):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(base, f))
                except OSError:
                    pass
        return total

    total = 0
    try:
        total += watch.stat().st_size
    except OSError:
        pass
    try:
        for d in watch.parent.glob(f".{watch.stem}.*"):
            total += tree(d)
        for d in Path(tempfile.gettempdir()).glob("hf-render-*"):
            if d.stat().st_ctime >= since - 5:
                total += tree(d)
    except OSError:
        pass
    return total


def _run_watched(cmd, env, watch, log=None, **kw):
    """Như run() nhưng: in nhịp tim mỗi ~60 s, ghi output của tiến trình con vào `log`, và nếu không có output lẫn
    không ghi thêm byte nào trong LONG_RENDER_STALL_MIN phút (mặc định 30; 0 = tắt) thì dừng cả cây, báo `render_stalled`.
    Mọi ngoại lệ (kể cả Ctrl+C) đều dừng cây tiến trình con trước khi ném tiếp."""
    stall_s = _env_num("LONG_RENDER_STALL_MIN", 30) * 60
    beat_s = max(0.01, _env_num("LONG_RENDER_HEARTBEAT_S", 60))
    # Nhóm tiến trình riêng: Ctrl+C không tự giết lẻ npx để lại node/Chrome; _kill_tree dọn cả cây.
    group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    t0 = time.time()
    logf = open(log, "w", encoding="utf-8", errors="replace") if log else None
    out, last, lock = {"stdout": [], "stderr": []}, [t0], threading.Lock()

    def pump(stream, key):
        for line in stream:
            with lock:
                out[key].append(line)
                last[0] = time.time()
                if logf and not logf.closed:
                    logf.write(line)
                    logf.flush()

    threads = []
    try:
        proc = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                encoding="utf-8", errors="replace", **group, **kw)
        try:
            threads = [threading.Thread(target=pump, args=(getattr(proc, k), k), daemon=True) for k in out]
            for th in threads:
                th.start()
            seen, next_beat = None, t0 + beat_s
            while True:
                try:
                    proc.wait(timeout=min(1.0, beat_s))
                    break
                except subprocess.TimeoutExpired:
                    pass
                now = time.time()
                if now < next_beat:
                    continue
                next_beat = now + beat_s
                size = _render_bytes(watch, t0)
                if size != seen:
                    seen, last[0] = size, now
                quiet = now - last[0]
                print(f"  ... render {(now - t0) / 60:.1f} phút, đã ghi {size / 1e6:.1f} MB, im lặng {quiet:.0f}s", flush=True)
                if stall_s and quiet >= stall_s:
                    raise SystemExit(f"render_stalled: không có output và không ghi thêm byte nào trong {quiet / 60:.0f} phút "
                                     f"(đã chạy {(now - t0) / 60:.0f} phút); đã dừng cả cây tiến trình"
                                     + (f"; log: {log}" if log else ""))
        except BaseException:
            _kill_tree(proc)
            raise
        finally:
            for th in threads:
                th.join(timeout=5)
    finally:
        if logf:
            with lock:
                logf.close()
    return SimpleNamespace(returncode=proc.returncode, stdout="".join(out["stdout"]), stderr="".join(out["stderr"]))


def check_only(only, chs):
    """Tên chương gõ sai (`ch3`, `CH03`) từng bị bỏ qua im lặng với mã thoát 0; giờ dừng và liệt kê tên hợp lệ."""
    valid = [name for name, _ in chs]
    unknown = [x for x in only or [] if x not in valid]
    if unknown:
        raise SystemExit(f"chương không có trong spec (hoặc thiếu chNN.json): {', '.join(unknown)}; hợp lệ: {', '.join(valid) or '(không có)'}")
    if not valid:
        raise SystemExit("không có chương nào để làm: spec.chapters rỗng hoặc thiếu mọi chNN.json")


def only_arg(cmd, rest):
    """Danh sách chương từ dòng lệnh (None = tất cả). `takes N`: số N là số bản đọc, không phải tên chương."""
    return [x for x in rest if not x.startswith("--") and not (cmd == "takes" and x.isdigit())] or None


def _refuse_disk_full(label, od, need_bytes=0):
    """Ổ đầy làm render hỏng sau nhiều phút với thông báo chung chung; kiểm trước, báo `disk_full` riêng.
    Sàn LONG_MIN_FREE_GB (mặc định 3; 0 = tắt) + need_bytes, trên ổ chứa output (đi qua junction) và ổ %TEMP%."""
    floor = _env_num("LONG_MIN_FREE_GB", 3) * 1e9
    if floor <= 0:
        return
    for p in (Path(od).resolve(), Path(tempfile.gettempdir())):
        try:
            free = shutil.disk_usage(p).free
        except OSError as e:
            print(f"  ! không đo được dung lượng trống của {p}: {e}", flush=True)
            continue
        if free < floor + need_bytes:
            raise SystemExit(f"disk_full: {label}: {p} còn {free / 1e9:.1f} GB, cần >= {(floor + need_bytes) / 1e9:.1f} GB; dọn ổ rồi chạy lại")


def _disk_full_tag(*texts) -> str:
    return "disk_full: " if any(DISK_FULL_RE.search(t or "") for t in texts) else ""


def _refuse_frozen(video, name):
    """#284: hyperframes thoát 0 dù video đứng hình. Kiểm NGAY trên file tạm để key không bao giờ đi kèm video chưa soát."""
    import frozen_check
    try:
        frozen = frozen_check.check(video, FFMPEG, probe_dur(video))
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        raise SystemExit(f"{name}: không kiểm được video đứng hình: {e}") from e
    if frozen:
        raise SystemExit(f"{name}: video đứng hình; cần sửa và render lại")


def do_tts(topic, only=None):
    spec, chs, od = load(topic)
    check_only(only, chs)
    if not is_legacy_topic(topic):
        review_dir = ROOT / "data" / "long" / topic / "story_review"
        missing = [name for name, _ in chs if not (review_dir / f"{name}.md").is_file()]
        if missing:
            import warnings
            warnings.warn(f"STORY_REVIEW [{topic}] thiếu: {', '.join(missing)}", stacklevel=2)
    tot, rows = 0.0, []
    for name, ch in chs:
        if only and name not in only:
            continue
        t = speak(ch["lines"], od, name)
        (od / name).mkdir(parents=True, exist_ok=True)
        LO.atomic_write_text(od / name / "timing.json", json.dumps(t, ensure_ascii=False, indent=1), name)   # voice trước, timing sau
        write_voice_stamp(od, name, ch["lines"])     # dấu sau cùng: chết giữa chừng thì dấu cũ lệch -> html/render/final chặn
        syl = sum(len(line_text(x).split()) for x in ch["lines"])
        rows.append((name, syl, t["duration"]))
        tot += t["duration"]
    for name, syl, d in rows:
        print(f"{name}: {syl:5d} âm tiết  {d / 60:5.2f} phút  ({syl / (d / 60):.0f}/phút)")
    print(f"TỔNG: {sum(r[1] for r in rows)} âm tiết, {tot / 60:.2f} phút")


def _refuse_craft(topic: str, spec: dict, chs) -> None:
    """Video mới ghi `"craft": true`. Video cũ không bật cờ, nên không bị chặn lại."""
    if not spec.get("craft"):
        return
    import craft
    import script_lines
    bad: list[str] = []
    md = ROOT / "data" / "long" / topic / "script.md"
    if md.exists():
        bad.extend(craft.audio_problems(script_lines.parse(md.read_text(encoding="utf-8"))))
    for name, ch in chs:
        if ch.get("scenes"):
            bad.extend(craft.graphic_problems(name, ch["scenes"]))
    if bad:
        raise SystemExit("craft:\n  " + "\n  ".join(bad))


def _refuse_opening(topic: str, spec: dict, allow: bool) -> None:
    """Video mới ghi `"opening_gate": true` (GH-228). `--allow-opening` bỏ qua có chủ ý."""
    if allow:
        return
    if not spec.get("opening_gate"):
        if not is_legacy_topic(topic):
            raise SystemExit('Long mới cần opening_gate: true; bỏ qua có chủ ý bằng --allow-opening')
        return
    import opening_gate
    bad = opening_gate.problems(topic)
    if bad:
        raise SystemExit("opening gate:\n  " + "\n  ".join(bad) + "\n(bỏ qua có chủ ý: --allow-opening)")


def _refuse_floor(topic: str, chs, channel: str, idcards_enabled=False) -> None:
    """Sàn sản xuất theo kênh; render thật/final không được bỏ qua kênh nào."""
    bad = floor.problems(chs, channel, topic, idcards_enabled)
    if bad:
        raise SystemExit(f"floor ({topic}): video này kém các Long đã đăng, không dựng bản thật:\n  " + "\n  ".join(bad))


def do_html(topic, only=None, allow_opening=False):
    spec, chs, od = load(topic)
    _refuse_stale_voice(topic, chs, od, only)   # lời sửa sau TTS: mốc chữ + phụ đề sẽ theo tiếng cũ
    _refuse_html_lint(topic, only)   # chặn trước khi tải ảnh và trộn tiếng
    spec, chs, od = load(topic)
    if spec.get("idcards"):
        print("  idcards:", json.dumps(dict(idcards.assign(topic, spec, chs)), ensure_ascii=False, sort_keys=True), flush=True)
        unsafe = [x for x in idcards.problems(chs) if "cần bằng chứng kết án" in x]
        if unsafe:
            raise SystemExit("idcards:\n  " + "\n  ".join(unsafe))
    # ``plan()`` resolves cue aliases (hitAt/typeAt/countAt) before the engine
    # sees a scene. At this point only check image declarations; the complete
    # scene contract runs below on each planned scene.
    source_chapters = [(name, list(ch.get("scenes") or [])) for name, ch in chs if not only or name in only]
    if spec.get("endcard") and spec.get("endcardBg") and source_chapters and source_chapters[-1][0] == spec["chapters"][-1]:
        source_chapters[-1][1].append({"type": "endcard", "bg": spec["endcardBg"]})
    source_check = scene_params.validate_topic(
        source_chapters,
        spec.get("imgs") or {}, THEME["name"], check_scenes=False,
        check_unused=not only,
    )
    if source_check["errors"]:
        raise SystemExit("tham số cảnh:\n  " + "\n  ".join(source_check["errors"]))
    for warning in source_check["warnings"]:
        print(f"  ! WARNING tham số cảnh: {warning}", flush=True)
    _refuse_craft(topic, spec, chs)
    _refuse_opening(topic, spec, allow_opening)
    durs = {}
    for name, ch in chs:
        tj = od / name / "timing.json"
        durs[name] = json.loads(tj.read_text(encoding="utf-8"))["duration"] if tj.exists() else 150.0   # chương chưa đọc: ước lượng
    existing_panos = sum(s.get('type') == 'pano' for _, ch in chs for s in ch.get('scenes', []))
    # Each existing pano is at most 20 seconds; reserve that worst case so
    # auto-conversion cannot push the complete film above the duration floor.
    director = cine_auto.Director(topic, sum(durs.values()), existing_panos, 20 * existing_panos, spec.get('transitions', 'v1'))
    cine_scenes = []
    cine_before = []
    from collections import Counter
    import kinetic_style
    text_counts = (Counter(), Counter())
    cine_offset = 0.0
    credits_path = od / "credits.json"
    credits = json.loads(credits_path.read_text(encoding="utf-8")) if only and credits_path.exists() else {}
    imgs = {}
    if beat2_advice(spec):
        print(f"  ! WARNING {beat2_advice(spec)}", flush=True)
    bad_src = ck_source_brands(spec)
    if bad_src:
        raise SystemExit("CK: nguồn trong mô tả là trang của công ty chứng khoán/ngân hàng (luật kênh: không tên thương hiệu): " + ", ".join(bad_src))
    variety.resolve_bgm(topic, spec, chs, od)   # bgm {"mood": ...} -> file cụ thể, tối thiểu trùng với video gần đây (retro 3 mục 9)
    missing_bgm = []
    for name, ch in chs:
        bgm = ch.get("bgm")
        items = [bgm] if isinstance(bgm, dict) else (bgm or [])
        if bgm and not any(item.get("file") for item in items):
            moods = ", ".join(str(item.get("mood") or "?") for item in items)
            missing_bgm.append(f"{name} (mood {moods})")
    if missing_bgm:
        raise SystemExit(f"nhạc nền: {', '.join(missing_bgm)} không có bài cho mood đã chọn; chọn tay output/long/{topic}/bgm_picks.json")
    look = variety.look(spec.get("look"))
    for key, file in spec.get("imgs", {}).items():
        wh = fetch_img(file, od / "img" / f"{key}.jpg", credits)
        imgs[key] = {"src": f"assets/long/{topic}/img/{key}.jpg", **wh}
    if spec.get("photo_layout") == "auto":   # #532: bố cục ảnh theo tỉ lệ + vùng an toàn của mặt (không bật thì giữ nguyên như cũ)
        for key in spec.get("imgs", {}):
            box = photo_layout.ensure_face_box(od / "img" / f"{key}.jpg")
            if box:
                imgs[key]["face_box"] = box
    tone_on = tone_long.enabled(spec)
    if tone_on:   # opt-in: ảnh công cộng kéo về tông kênh; ảnh AI là tham chiếu, giữ nguyên
        from PIL import Image
        first_keys = tone_long.opening_keys((chs[0][1].get("scenes") if chs else None), _scene_image_keys)
        for key, file in spec.get("imgs", {}).items():
            tp = tone_long.tone_image(od, key, file, spec, opening=key in first_keys)
            if tp:
                with Image.open(tp) as im:
                    imgs[key].update(src=f"assets/long/{topic}/tone/{key}.jpg", w=im.size[0], h=im.size[1])
    has_escape = any(sc.get("type") == "escape" for _n, _c in chs for sc in (_c.get("scenes") or []))
    if spec.get("look") == "collage" or has_escape:
        # #732: look collage: PNG cắt rời cạnh ảnh (img/<khoá>_cut.png) -> cảnh photo vẽ hình cắt; không có thì khung giấy xé
        # #733: cảnh escape cần PNG cắt rời img/<khoá>_cut.png (look khác collage cũng nhận)
        import collage as collage_look
        collage_look.attach_cuts(imgs, od, topic)
        no_cut = collage_look.missing_escape_cuts(chs, imgs) if has_escape else []
        if no_cut:   # #734: báo ở bước html; để tới render thì casewide.js ném lỗi và chương đứng hình
            raise SystemExit("cảnh escape thiếu PNG cắt rời:\n  " + "\n  ".join(no_cut)
                             + f"\n  -> python motion/long/collage.py cut {topic} --keys <khoá> --clean")
    geo = {}
    for gname, g in (spec.get("geo") or {}).items():
        hf_geo.BOX = tuple(g.get("box", (180, 130, 1740, 850)))
        geo[gname] = hf_geo.bake({"countries": g["countries"], "context": g.get("context", []), "labels": g.get("labels", {}),
                                  "bbox": g["bbox"], "pins": g["pins"]})["_geo"]
    vdur = {}
    scene_errors = []
    for chapter_index, (name, ch) in enumerate(chs):
        d = durs[name]
        selected = not only or name in only
        if not selected and (not spec.get('cine_auto') or not any(n in only for n, _ in chs[chapter_index + 1:])):
            cine_offset += d
            continue
        t = json.loads((od / name / "timing.json").read_text(encoding="utf-8"))
        lines = word_lines(t, od / name / "voice.wav")
        try:
            scenes = plan(ch, lines, d, name)
        except ValueError as exc:
            if "quá ngắn" not in str(exc):
                raise
            if selected:
                scene_errors.append(f"{name}: {exc}")
            cine_offset += d
            continue
        apply_scene_variants(topic, spec, chapter_index, scenes)
        if spec.get('cine_auto'):
            amb = [e for e in spec.get('ambience') or [] if isinstance(e, dict) and (not e.get('chapter') or LAMB.chapter_name(e['chapter']) == name)]
            import copy
            before = copy.deepcopy(scenes)
            director.apply(scenes, imgs, cine_offset, ' '.join(line_text(x) for x in ch.get('lines', [])), amb)
            for source, target in ((before, cine_before), (scenes, cine_scenes)):
                target.extend([{**s, 't0': s['t0'] + cine_offset, 't1': s['t1'] + cine_offset} for s in source])
        cine_offset += d
        if not selected:
            continue
        if spec.get("kinetic_auto", not is_legacy_topic(topic)):
            fx_dist, type_dist = kinetic_style.apply(topic, name, scenes, aligned_source(ch), lines,
                                                     spec.get("look") or "classic")
            text_counts[0].update(fx_dist)
            text_counts[1].update(type_dist)
            print("  text fx:", json.dumps(dict(fx_dist), ensure_ascii=False, sort_keys=True), flush=True)
            print("  text style:", json.dumps(dict(type_dist), ensure_ascii=False, sort_keys=True), flush=True)
            warning = kinetic_style.distribution_warning(scenes, aligned_source(ch), fx_dist)
            if warning:
                print("  ! WARNING text effects:", warning, flush=True)
        ec = spec.get("endcard", 0) if name == spec["chapters"][-1] else 0
        if ec:   # 20 giây cuối cho end screen: kéo dài chương cuối, nhạc nền chạy tiếp rồi tắt dần
            scenes.append({"type": "endcard", "t0": d, "t1": d + ec, "bg": spec.get("endcardBg"),
                           "sub": spec.get("endcardSub", None if THEME["name"] == "lab" else "HỒ SƠ TIẾP THEO")})
            d = d + ec
        pd_paths = {}
        for k, scene in enumerate(scenes):
            if "pd" in scene:
                try:
                    path, label = pdvideo.prepare(scene, od, credits)
                except (ValueError, OSError, RuntimeError) as exc:
                    raise SystemExit(str(exc)) from exc
                if tone_on:
                    path = tone_long.tone_clip(od, path, spec, "pdvideo", opening=(name == chs[0][0] and scene["t0"] < tone_long.OPENING_S)) or path
                pd_paths[k] = path
                for key in ("pd", "start", "dur", "fit"):
                    scene.pop(key, None)
                if scene["type"] == "broll":   # cảnh chữ (date, kinetic…) giữ "label" riêng; nhãn tư liệu nằm trong chip "illus"
                    scene["label"] = {"k": label} if isinstance(label, str) else dict(label)
                    scene["label"].setdefault("at", round(scene["t0"] + 0.3, 2))   # sfx_long gõ nhịp theo label.at
        credits_path.write_text(json.dumps(credits, ensure_ascii=False, indent=1), encoding="utf-8")
        planned_check = scene_params.validate_topic([(name, scenes)], None, THEME["name"])
        chapter_errors = list(planned_check["errors"])
        if not chapter_errors:
            chapter_errors += canvas_scene.attach(name, scenes, imgs)
        for warning in planned_check["warnings"]:
            print(f"  ! WARNING tham số cảnh: {warning}", flush=True)
        layout_bad, layout_warn = photo_layout.apply(name, scenes, imgs, spec)   # #532 (chỉ gắn bố cục khi photo_layout = "auto" hoặc cảnh có layout)
        for warning in layout_warn:
            print(f"  ! WARNING {warning}", flush=True)
        pano_bad = scene_params.pano_speed_problems(name, scenes, imgs) + layout_bad
        chapter_errors.extend(pano_bad)
        for i, scene in enumerate(scenes):
            if scene.get("type") == "date":
                groups = len("".join(c if c.isdigit() else " " for c in scene["date"]).split())
                count = len(scene.get("groupAt") or [])
                if count < groups:
                    chapter_errors.append(f"{name}#{i} date: groupAt có {count} mốc, date có {groups} nhóm số")
        if chapter_errors:
            scene_errors.extend(chapter_errors)
            continue
        late = late_first(scenes, name)
        if late:
            raise SystemExit("nhịp cảnh:\n  " + "\n  ".join(late))
        vids = []
        for k, s in enumerate(scenes):
            if k in pd_paths:
                src = pd_paths[k]
                need = s["t1"] - s["t0"] + 0.5
                available = probe_dur(src)
                if need > available + 0.05:
                    raise SystemExit(f"{name} cảnh {k}: clip tư liệu dài {available:.1f}s, cần {need:.1f}s")
                s["vid"] = f"v{k}"
                tone = {"bw": "bw", "noir": "noir", "color": "color", "night": "night", "dim": "dimbg", "sepia": "sepia"}[s.get("tone", "night")]
                st = max(0.0, s["t0"] - 0.2)
                vids.append(f'  <video id="v{k}" class="clip bv {tone}" src="{tone_long.rel_src(od, topic, src, "pd")}" data-start="{st:.3f}" '
                            f'data-duration="{min(need, d - st):.3f}" data-media-start="0.00" muted playsinline data-track-index="1"></video>')
            if s.get("vid"):
                if k in pd_paths:
                    continue
                vid = str(s["vid"])
                src = od / "broll" / f"{vid}.mp4"
                import mediafit
                if src.exists() and mediafit.decide(*mediafit.probe(src), 1920, 1080) == "blur":
                    fit = od / "broll" / f"{vid}fit.mp4"     # tên chỉ gồm số + "fit": khớp regex kiểm clip lúc render
                    if not fit.exists():
                        mediafit.fit_video(src, fit, 1920, 1080, seconds=600)
                        print(f"  mediafit: clip {vid} lệch khung ngang -> đặt trọn hình trên nền nhoè ({fit.name})")
                    src, vid = fit, f"{vid}fit"
                if vid not in vdur:
                    vdur[vid] = probe_dur(src)
                stock = tone_long.stock_source(od, str(s["vid"])) if tone_on else None
                if stock:
                    src = tone_long.tone_clip(od, src, spec, stock) or src
                ms = float(s.get("ms", 0))
                need = s["t1"] - s["t0"] + 0.5
                if ms + need > vdur[vid] + 0.05:
                    raise SystemExit(f"{name} cảnh {k}: clip {vid} dài {vdur[vid]:.1f}s, cần {ms:.1f}+{need:.1f}s")
                s["vid"] = f"v{k}"
                tone = {"bw": "bw", "noir": "noir", "color": "color", "night": "night", "dim": "dimbg", "sepia": "sepia"}[s.get("tone", "night")]
                st = max(0.0, s["t0"] - 0.2)
                vids.append(f'  <video id="v{k}" class="clip bv {tone}" src="{tone_long.rel_src(od, topic, src, "broll")}" data-start="{st:.3f}" '
                            f'data-duration="{min(need, d - st):.3f}" data-media-start="{ms:.2f}" muted playsinline data-track-index="1"></video>')
        bad = [c for k, sc in enumerate(scenes) for c in unresolved_cues(sc, f"{sc['type']}#{k}")]
        if bad:
            raise SystemExit(f"{name}: mốc chưa đổi ra giây (thêm khoá vào BLD.ANCHORS): " + "; ".join(bad))
        # Retro 5 (14/10/2026): (a) "label" của cảnh bars/chart là thẻ góc dưới trái, đè lên nhãn trục (che chữ "MÁY", "99% THẮNG");
        # nguồn/ghi chú của biểu đồ đặt vào "unit". (b) counter có chữ số trong "prefix": số trung gian "1 / 7.698" đọc như dữ kiện thật.
        over = [f"{sc['type']}#{k}: label {sc['label'].get('k') or sc['label'].get('v')!r}" for k, sc in enumerate(scenes)
                if sc["type"] == "chart" and isinstance(sc.get("label"), dict)]   # bars: engine đã vẽ label thành dòng chú thích dưới tiêu đề
        if over:
            raise SystemExit(f"{name}: label đè nhãn trục biểu đồ (chuyển sang \"unit\"): " + "; ".join(over))
        pre = [f"counter#{k}: prefix {sc['prefix']!r}" for k, sc in enumerate(scenes)
               if sc["type"] == "counter" and any(c.isdigit() or c in "<>≈~" for c in str(sc.get("prefix") or "")) and sc.get("from", 0) != sc["to"]]
        if pre:   # retro 15/10/2026: thêm "<>≈~" cho khớp gate Shorts ("> 1.478 QUYẾT ĐỊNH" giữa chừng)
            raise SystemExit(f"{name}: counter có chữ số/dấu so sánh trong prefix (đặt \"from\" = \"to\" hoặc dùng kinetic): " + "; ".join(pre))
        tl = re.findall(r"~\s*\d[\d.,]*", json.dumps(scenes, ensure_ascii=False))
        if tl:    # retro 15/10/2026: "~120" trên màn hình đọc thành "-120"
            raise SystemExit(f"{name}: dấu ~ trước số dễ đọc thành dấu trừ (dùng ≈): " + ", ".join(tl))
        wide = ledger_overflow(scenes, THEME["name"])
        if wide:
            raise SystemExit(f"{name}: dòng sổ dài hơn thẻ (rút gọn khoá/giá trị): " + "; ".join(wide))
        bc = bars_collide(scenes)
        if bc:
            raise SystemExit(f"{name}: tiêu đề biểu đồ đè chú thích (rút gọn một trong hai): " + "; ".join(bc))
        cv3 = None
        if spec.get("cinematic") == "v3" and name in (spec.get("cinematic_chapters") or [name]):   # cinematic_chapters: thử riêng vài chương
            cv3_run = cinematic_v3.apply(topic, name, scenes, imgs, lambda src: od / src.split(f"assets/long/{topic}/", 1)[1],
                                         lambda path: cinematic_v3.cutout(path, od / "depth", fallback=cinematic_v3.run_general), float(spec.get("depth_ratio", cinematic_v3.DEFAULT_RATIO)),
                                         spec.get("channel"), tuple(spec.get("cine_features", cinematic_v3.FEATURES)))
            cv3 = cv3_run["cv3"]
            print(f"  cinematic v3 {name}: " + json.dumps(cv3_run["stats"], ensure_ascii=False, sort_keys=True), flush=True)
        seed = sum(ord(c) * (i + 1) for i, c in enumerate(topic + name)) % 100000 + 7
        # Chỉ mang ảnh được cảnh này tham chiếu (GH-21: ảnh của chương khác không làm đổi key).
        scene_text = json.dumps(scenes, ensure_ascii=False)
        chapter_imgs = {k: v for k, v in imgs.items() if json.dumps(k, ensure_ascii=False) in scene_text}
        chapter_index = spec["chapters"].index(name)
        case = {"topic": topic, "ch": name, "dur": d, "seed": seed, "accent": spec.get("accent", CHAN.get("accent", "#e2402d")), "look": look,
                "theme": THEME["name"] or None, **({"brand": CHAN["brand"]} if CHAN.get("brand") else {}), **({"sfx_source": spec["sfx_source"]} if spec.get("sfx_source") else {}), "autoTr": spec.get("autoTr", spec.get("theme") == "shanghai"), "hud": ch.get("hud", {}),
                "acc": spec.get("acc", []) + ch.get("acc", []), "lines": lines, "imgs": chapter_imgs, "geo": geo, "scenes": scenes,
                "prog0": chapter_index / len(spec["chapters"]), "prog1": (chapter_index + 1) / len(spec["chapters"])}
        if cv3:
            case["cv3"] = cv3
        (od / name / "data.js").write_text("window.CASE = " + json.dumps(case, ensure_ascii=False) + ";\n", encoding="utf-8")
        comp = HF / "compositions" / "long" / f"{topic}_{name}.html"
        comp.parent.mkdir(parents=True, exist_ok=True)
        use_styles = any(str(s.get("type") or "") in STYLE_VISUAL_TYPES for s in scenes)
        comp.write_text(html_for(use_styles, any(s.get("transition_in") in TX_NAMES for s in scenes), bool(cv3), canvas_scene.used(scenes)).replace("{fonts}", variety.fonts_url(spec.get("look"))).replace("{data}", f"assets/long/{topic}/{name}/data.js").replace("{dur}", f"{d:.3f}")
                        .replace("{title}", spec["title"]).replace("{videos}", "\n".join(vids)) + f"\n<!-- {SRC_HASH_TAG} {chapter_src_hash(topic, name)} -->\n", encoding="utf-8")
        sfx_long.build(case, od / name / "sfx.wav")
        quiet = [(s["t0"], s["t1"]) for s in scenes if s["type"] == "question"]
        quiet += [(s["at"] - 1.0, s["at"] + 0.4) for s in scenes if s["type"] == "slam" and spec.get("slamDrop", True)]
        quiet += [(s["t0"] - 0.2, s["t1"]) for s in scenes if s["type"] == "brand"]   # né nhạc nền cho âm hiệu kênh
        lift = [(s['t0'], s['t1']) for s in scenes if s['type'] == 'chapter'] if not is_legacy_topic(topic) else []
        items = bgm_items(ch, lines, d)
        if spec.get("bgm_source") == "score":
            items = score_items(topic, name, ch, items, scenes, d, [n for n, _ in chs], durs, od)
        mix_chapter(ch, od / name, d, quiet, spec.get("master", True), items, mix_levels(topic, spec['channel'], spec), not is_legacy_topic(topic), lift)
        print(f"{name}: {len(scenes)} cảnh, {len(vids)} clip, {d:.1f}s -> {comp.name}", flush=True)
        if spec.get('cine_auto'):
            print('  cine:', json.dumps(cine_auto.distribution(cine_scenes), ensure_ascii=False), flush=True)
            print('  cine windows before/after:', json.dumps({'before': cine_auto.window_stats(cine_before), 'after': cine_auto.window_stats(cine_scenes)}), flush=True)
            if cine_auto.window_stats(cine_scenes)['under_3']:
                print('  ! WARNING cửa sổ 120s có dưới 3 kiểu chuyển động; cần rà cảnh và lựa chọn ghi tay', flush=True)
            warning = floor.cine_warning(cine_scenes)
            if warning:
                print('  ! WARNING ' + warning, flush=True)
        for w in late_first(scenes, name):      # cảnh báo sớm; `render` sẽ từ chối nếu chưa sửa
            print(f"  ! WARNING màn trống đầu cảnh: {w}", flush=True)
        if BEAT2["on"]:
            from beatfx import light_start
            for w in light_start(scenes, name):
                print(f"  ! WARNING đầu cảnh chỉ có chữ nhỏ: {w}", flush=True)
        if BEAT2["on"]:    # tràn chữ beat2 (retro 3 mục 15: D2, C4 lên kênh mang lỗi cắt mép; QA khung hình không bắt)
            from beatfx import overflow_lines
            for w in overflow_lines(scenes, name):
                print(f"  ! WARNING tràn chữ beat2: {w}", flush=True)
        if BEAT2["on"]:    # chữ trên màn hình chép nguyên lời đọc = phụ đề phóng to (PM 09/10/2026)
            from beatfx import verbatim_share
            hit, tot = verbatim_share(scenes, lines)
            if tot and hit / tot > 0.4:
                print(f"  ! WARNING {name}: {hit}/{tot} dòng chữ lớn chép nguyên lời đọc — đổi thành từ khoá, con số, vế đối lập", flush=True)

    if scene_errors:
        raise SystemExit("tham số cảnh:\n  " + "\n  ".join(scene_errors))
    if spec.get("kinetic_auto", not is_legacy_topic(topic)):
        print("  text total fx:", json.dumps(dict(text_counts[0]), ensure_ascii=False, sort_keys=True), flush=True)
        print("  text total style:", json.dumps(dict(text_counts[1]), ensure_ascii=False, sort_keys=True), flush=True)
        if only:
            print("  ! WARNING text totals cover selected chapters only", flush=True)

    for issue in factcheck_lint.lint(topic):
        print(f"  ! factcheck: {issue}", flush=True)


def score_items(topic, name, ch, items, scenes, dur, names, durs, od) -> list[dict]:
    """spec "bgm_source": "score": sinh nhạc theo kịch bản cho từng ô nhạc của chương (motif chung, cường độ theo mạch, stinger).
    Mỗi ô đã có tên file giả từ variety.resolve_bgm; ở đây sinh file thật đúng độ dài ô vào output/long/<topic>/bgm/ và ghi plan cue cạnh nó."""
    from bgm import gen, score
    out = []
    idx = names.index(name)
    offset = sum(durs[n] for n in names[:idx])
    total = sum(durs[n] for n in names)
    for k, q in enumerate(items):
        if not score.is_score(q["file"]):
            out.append(q)
            continue
        mood = q.get("mood") or (ch.get("bgm") or {}).get("mood") or "investigative"
        gm = mood if mood in gen.MOODS else variety.GEN_MOOD.get(mood, "investigative")
        plan = score.plan_item(topic, gm, scenes, dur, q["start"], q["end"], idx, len(names), offset, total)
        score.build_item(plan, od / "bgm" / q["file"], variety.LIB)
        out.append({**q, "at": 0})
        print(f"  nhạc theo kịch bản {name}.{k}: {len(plan['cues'])} cue, motif {plan['motif_at']}, {len(plan['skipped'])} bỏ", flush=True)
    return out


def bgm_items(ch, lines, dur) -> list[dict]:
    """bgm: một dict (cả chương) hoặc danh sách đoạn {file, at (giây trong file), gain, start, end (mốc lời), fin, fout}."""
    b = ch.get("bgm") or []
    A = Anchors(lines)
    out = []
    for q in ([b] if isinstance(b, dict) else b):
        if not q.get("file"):
            continue
        st = A(q["start"]) if q.get("start") is not None else 0.0
        en = A(q["end"]) if q.get("end") is not None else dur
        out.append({**q, "start": round(st, 3), "end": round(min(en, dur), 3)})
    return out


# Nhạc nền Long nằm dưới giọng MUSIC_UNDER_VOICE_DB; chương mở (ch00, cold open) thấp thêm OPEN_EXTRA_DB.
# Chủ kênh 25/11/2026 (Hoàng Kim Vinh): nhạc mở đầu quá to; mức cũ -14 dB cộng gain cảnh .2 thành ~-10 dB.
MUSIC_UNDER_VOICE_DB = 16.0
OPEN_EXTRA_DB = 3.0


def calibrated_bgm_gain(voice_path, music_path, item, dur, levels, quiet=(), master=True, music_lift=(), extra_db=0.0):
    """Measure this segment through the actual voice and sidechain filters at unit gain."""
    import numpy as np

    length = max(0.5, item['end'] - item['start'])
    delay = int(item['start'] * 1000)
    fi, fo = item.get('fin', 1.5), item.get('fout', 2.0)
    duck = "".join(f",volume=enable='between(t,{a - 0.1:.2f},{z:.2f})':volume=0.12" for a, z in quiet)
    lift = ''.join(f",volume=enable='between(t,{a:.3f},{z:.3f})':volume=0" for a, z in music_lift)
    voice_fx = CHAN.get('voice_fx', VOICE_FX) + ',' if master else ''
    filters = (
        f"[0:a]aresample=48000,{voice_fx}pan=stereo|c0=c0|c1=c0,apad,asplit=2[v][key];"
        f"[1:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{length:.3f},"
        f"asetpts=PTS-STARTPTS,afade=t=in:d={fi},afade=t=out:st={max(0, length - fo):.3f}:d={fo},"
        f"adelay={delay}|{delay},apad,atrim=0:{dur:.3f}{duck}[music];"
        f"[key]anull{lift}[k];[music][k]sidechaincompress=threshold={levels['threshold']}:"
        f"ratio={levels['ratio']}:attack=40:release=600[m];"
        "[v][m]join=inputs=2:channel_layout=quad:map=0.0-FL|0.1-FR|1.0-BL|1.1-BR[out]"
    )
    cmd = [FFMPEG, '-v', 'error', '-i', str(voice_path), '-ss', str(item.get('at', 0)),
           '-i', str(music_path), '-filter_complex', filters, '-map', '[out]', '-t', f'{dur:.3f}',
           '-ar', '48000', '-c:a', 'pcm_f32le', '-f', 'f32le', 'pipe:1']
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    vp = mp = 0.0
    blocks = 0
    block_bytes = 24000 * 4 * 4
    while True:
        data = proc.stdout.read(block_bytes)
        if len(data) < block_bytes:
            break
        samples = np.frombuffer(data, dtype='<f4').reshape(-1, 4).astype(np.float64)
        v, m = float(np.mean(samples[:, :2] ** 2)), float(np.mean(samples[:, 2:] ** 2))
        if v > 1e-5 and m > 1e-10:
            vp += v
            mp += m
            blocks += 1
    error = proc.stderr.read().decode('utf-8', errors='replace')
    if proc.wait():
        raise ValueError(f'\u006b\u0068\u00f4ng \u0111o \u0111\u01b0\u1ee3c nh\u1ea1c {music_path}: {error[-1000:]}')
    if not blocks:
        raise ValueError(f'\u006b\u0068\u00f4ng c\u00f3 \u0111o\u1ea1n gi\u1ecdng v\u00e0 nh\u1ea1c c\u00f9ng ph\u00e1t \u0111\u1ec3 c\u00e2n gain: {music_path}')
    # The sidechain detector depends on voice, so its output scales linearly with music gain.
    # gain của từng đoạn chỉ được HẠ nhạc (<= 1), không đẩy nhạc lên trên mức chuẩn.
    return (10 ** (-(MUSIC_UNDER_VOICE_DB + extra_db) / 20) * math.sqrt(vp / mp)
            * levels['gain'] / .17 * min(1.0, item.get('gain', .12) / .12))


def mix_chapter(ch, cd: Path, dur: float, quiet=(), master=True, items=None, levels=None, measure_music=False, music_lift=()):
    """voice + sfx + nhạc nền (né giọng) -> mix.wav 48k stereo, CHƯA loudnorm (làm một lần cho cả video).
    Nhạc nền có thể nhiều đoạn (bgm_items). Cảnh `question`: nhạc nền gần như tắt (khoảng lặng là cú đấm)."""
    if items is None:
        b = ch.get("bgm") or {}
        items = [{**b, "start": 0.0, "end": dur}] if b.get("file") else []
    levels = levels or {"gain": .16, "threshold": .03, "ratio": 6}
    duck = "".join(f",volume=enable='between(t,{a - 0.1:.2f},{z:.2f})':volume=0.12" for a, z in quiet)
    inputs = ["-i", str(cd / "voice.wav"), "-i", str(cd / "sfx.wav")]
    fc = "[0:a]aresample=48000," + (CHAN.get("voice_fx", VOICE_FX) + "," if master else "") + "pan=stereo|c0=c0|c1=c0,apad," + ("asplit=3[v][vk][vk2];" if items else "asplit=2[v][vk];") + "[1:a]volume=0.42[s0];[s0][vk]sidechaincompress=threshold=0.05:ratio=4:attack=20:release=300[s];"
    if items:
        tags = []
        for k, q in enumerate(items):
            L = max(0.5, q["end"] - q["start"])
            if variety.is_generated(q["file"]):   # nhạc tự tạo: chương dài hơn file thì sinh lại đủ dài (không để hết nhạc giữa chương)
                variety.ensure_gen_length(q["file"], cd.parent / "bgm", float(q.get("at", 0)) + L + 4.0)
            inputs += ["-ss", str(q.get("at", 0)), "-i", str(cd.parent / "bgm" / q["file"])]
            fi, fo = q.get("fin", 1.5), q.get("fout", 2.0)
            ms = int(q["start"] * 1000)
            gain = (calibrated_bgm_gain(cd / 'voice.wav', cd.parent / 'bgm' / q['file'], q, dur, levels, quiet, master, music_lift,
                                        extra_db=OPEN_EXTRA_DB if cd.name == 'ch00' else 0.0)
                    if measure_music else q.get('gain', .16))
            fc += (f"[{k + 2}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{L:.3f},asetpts=PTS-STARTPTS,afade=t=in:d={fi},"
                   f"afade=t=out:st={max(0, L - fo):.3f}:d={fo},volume={gain},adelay={ms}|{ms},apad[b{k}];")
            tags.append(f"[b{k}]")
        fc += "".join(tags) + f"amix=inputs={len(tags)}:normalize=0:duration=longest,atrim=0:{dur:.3f}{duck}[m0];"
        key = 'vk2'
        if music_lift:
            lift = ''.join(f",volume=enable='between(t,{a:.3f},{z:.3f})':volume=0" for a, z in music_lift)
            fc += f'[vk2]anull{lift}[music_key];'
            key = 'music_key'
        fc += (f"[m0][{key}]sidechaincompress=threshold={levels['threshold']}:ratio={levels['ratio']}:attack=40:release=600[m];"
               + ("[v]asplit=2[vmain][vmeasure];[m]asplit=2[mmain][mmeasure];[vmain][s][mmain]amix=inputs=3:weights='1 1 1':normalize=0:duration=first[a]" if measure_music else
               "[v][s][m]amix=inputs=3:weights='1 1 1':normalize=0:duration=first[a]")
               )
    else:
        fc += "[v][s]amix=inputs=2:weights='1 1':normalize=0:duration=first[a]"
    cmd = [FFMPEG, "-v", "error", "-y", *inputs, "-filter_complex", fc, "-map", "[a]", "-t", f"{dur:.3f}", "-ar", "48000", "-ac", "2", str(cd / "mix.wav")]
    if measure_music and items:
        cmd += ['-map', '[vmeasure]', '-t', f'{dur:.3f}', str(cd / 'voice_level.wav'), '-map', '[mmeasure]', '-t', f'{dur:.3f}', str(cd / 'music_level.wav')]
    r = run(cmd)
    if r.returncode != 0:
        raise SystemExit(f"mix hỏng {cd}: {r.stderr[-1500:]}")
    if measure_music and items:
        result = measure_mix_level(cd / 'voice_level.wav', cd / 'music_level.wav')
        result['mix_sha256'] = hashlib.sha256((cd / 'mix.wav').read_bytes()).hexdigest()
        (cd / 'music_level.json').write_text(json.dumps(result, indent=2), encoding='utf-8')


def measure_mix_level(voice_path, music_path):
    """RMS of processed stems in 0.5 s blocks containing both speech and music."""
    import numpy as np
    import soundfile as sf
    voice, sr = sf.read(str(voice_path), always_2d=True)
    music, msr = sf.read(str(music_path), always_2d=True)
    if sr != msr:
        raise ValueError('tần số lấy mẫu của hai stem khác nhau')
    step = max(1, sr // 2)
    vp = mp = 0.0
    blocks = 0
    for i in range(0, min(len(voice), len(music)) - step + 1, step):
        v = float(np.mean(voice[i:i+step] ** 2))
        m = float(np.mean(music[i:i+step] ** 2))
        if v > 1e-5 and m > 1e-10:
            vp += v
            mp += m
            blocks += 1
    if not blocks:
        raise ValueError('không có đoạn giọng và nhạc cùng phát để đo')
    return {'music_minus_voice_db': 10 * math.log10(mp / vp), 'blocks': blocks}


def check_mix_level(result):
    db = result.get('music_minus_voice_db')
    if not isinstance(db, (int, float)) or not math.isfinite(db) or not result.get('blocks'):
        return 'không đo được mức nhạc so với giọng; chạy lại html/mix'
    low = MUSIC_UNDER_VOICE_DB + OPEN_EXTRA_DB + 2
    if db < -low:
        return f'nhạc nhỏ hơn giọng {-db:.1f} dB (>{low:.0f} dB); tăng gain hoặc giảm nén rồi chạy lại html/mix'
    if db > -12:
        return f'nhạc to hơn mức cho phép (nhỏ hơn giọng {-db:.1f} dB; cần ít nhất 12 dB, chủ kênh 25/11/2026)'
    return None


# Cùng phiên bản với lệnh npx trong do_render.
LONG_NODE = 'node@22'
LONG_HYPERFRAMES = 'hyperframes@0.8.75'
LONG_RENDERER = f'{LONG_HYPERFRAMES};{LONG_NODE};fps=30;crf=20'


def render_key(topic, name, od, draft) -> str:
    """Key nội dung của chương; không băm mã nguồn mà composition không nạp (GH-21)."""
    hsh = hashlib.sha256()

    def add(label, value):
        label = label.encode('utf-8')
        hsh.update(len(label).to_bytes(8, 'big') + label)
        hsh.update(len(value).to_bytes(8, 'big') + value)

    def add_file(label, path):
        digest = hashlib.sha256()
        with path.open('rb') as f:
            for block in iter(lambda: f.read(1024 * 1024), b''):
                digest.update(block)
        add(label, digest.digest())

    add('format', b'long-chapter-v21')
    add('renderer', LONG_RENDERER.encode())
    add('quality', b'draft' if draft else b'final')
    comp = HF / 'compositions' / 'long' / f'{topic}_{name}.html'
    data = od / name / 'data.js'
    html = comp.read_text(encoding='utf-8')
    refs = data.read_text(encoding='utf-8') + html
    add_file('data', data)
    add_file('composition', comp)
    for label, path in (('spec', ROOT / 'data' / 'long' / topic / f'{name}.json'),
                        ('voice', od / name / 'voice.wav'), ('timing', od / name / 'timing.json')):
        if path.is_file():
            add_file(label, path)
    engine_refs = set(re.findall(r'''["'](assets/engine/[^"']+\.(?:js|css))["']''', html, re.I))
    if not engine_refs:  # fixture composition rỗng của các phiên bản cũ
        engine_refs = {f'assets/engine/{n}' for n in ('casewide.js', 'casewide.css', 'beat.js', 'beat.css')}
    for rel in sorted(engine_refs):
        add_file(rel, HF / rel)
    # Bộ style chỉ có trong HTML chương opt-in. Chương cũ không có thẻ này nên key không đổi.
    style_refs = set(re.findall(r'''["'](compositions/longform_styles[^"']+)["']''', html))
    for rel in sorted(style_refs):
        add_file(rel, HF / rel)
    asset_refs = set(re.findall(r'''["'(]((?:assets|broll)/[^"')]+\.(?:jpe?g|png|webp|gif|svg|mp4|webm))''', refs, re.I))
    for rel in sorted(asset_refs):
        add_file(rel, HF / rel)
    return hsh.hexdigest()[:16]


def _chapter_duration_ok(video: Path, data: Path) -> bool:
    """Use the generated composition duration, including the final endcard."""
    try:
        raw = data.read_text(encoding="utf-8").strip()
        if not raw.startswith("window.CASE = ") or not raw.endswith(";"):
            return False
        expected = float(json.loads(raw[len("window.CASE = "):-1])["dur"])
        actual = probe_dur(video)
        stream = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0",
                                 "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(video)],
                                capture_output=True, text=True)
        return (stream.returncode == 0 and stream.stdout.strip() == "video"
                and math.isfinite(expected) and expected > 0 and math.isfinite(actual)
                and abs(expected - actual) <= 0.1)
    except (OSError, ValueError, TypeError, KeyError):
        return False


def chapter_problems(topic, name, od) -> str | None:
    """None = chương hợp lệ (video có hình, đúng độ dài, key khớp render_key hiện tại)."""
    video = od / name / "silent.mp4"
    try:
        ok = (video.is_file() and (od / name / "silent.key").read_text() == render_key(topic, name, od, False)
              and _chapter_duration_ok(video, od / name / "data.js"))
    except (OSError, ValueError):
        ok = False
    return None if ok else f"{name}: video chương thiếu, cũ hoặc không hợp lệ; cần render lại"


def do_render(topic, only=None, draft=False, force=False, allow_opening=False):
    if not draft:
        branch_gate.refuse(ROOT)  # bản nháp chỉ để soi cảnh, không cần nhánh đã đồng bộ
    _refuse_unreviewed_sheets(topic)  # áp dụng cả --draft: tờ soát phải đi trước mọi pixel render
    spec, chs, od = load(topic)
    _refuse_stale_voice(topic, chs, od, only)
    _refuse_html_lint(topic, only)   # không render 70 phút một bản html đã biết là hỏng
    spec, chs, od = load(topic)
    check_only(only, chs)
    _refuse_stale_html(topic, chs, only)
    if not is_legacy_topic(topic):
        _refuse_opening(topic, spec, allow_opening)
    if not draft:
        _refuse_floor(topic, chs, spec["channel"], bool(spec.get("idcards")))   # bản nháp (--draft) vẫn cho chạy để soi từng chương khi đang viết
    _refuse_craft(topic, spec, chs)
    for name, ch in chs:
        if only and name not in only:
            continue
        t0 = time.time()
        out = od / name / ("draft.mp4" if draft else "silent.mp4")
        key, kf = render_key(topic, name, od, draft), out.with_suffix(".key")
        with render_lock(f"long {topic} {name}"):   # một render một lúc trên cả máy (retro mục 9)
            data = od / name / "data.js"
            if not force and out.exists() and kf.exists() and kf.read_text() == key and _chapter_duration_ok(out, data):
                print(f"{name}: không đổi, bỏ qua", flush=True)
                continue
            _refuse_disk_full(name, od)
            LO.sweep_temps(out)
            LO.sweep_temps(out.parent / "draft_av.mp4")
            LO.sweep_temps(kf)
            # Xoá key TRƯỚC: crash hay replace hỏng giữa chừng không được để key cũ khớp bản dở (GH-170).
            LO.remove(kf, name)
            LO.remove(frozen_marker(out), name)   # --force giữ nguyên key: dấu cũ không được đi theo video mới
            temp = LO.temp_path(out)
            try:
                cmd = [NPX, "-y", "-p", LONG_NODE, "-p", LONG_HYPERFRAMES, "hyperframes", "render", ".", "-c",
                       f"compositions/long/{topic}_{name}.html", "-o", str(temp), "--fps", "30", "--quiet"]
                cmd += ["-q", "draft"] if draft else ["--crf", "20"]
                r = run(cmd, cwd=HF, extra_env={"HF_CAPTURE_PARALLEL_STREAM": "true"} if spec.get("stream", True) else None,
                        watch=temp, log=od / name / "render.log")
                if r.returncode != 0 or not temp.is_file() or temp.stat().st_size == 0:
                    raise SystemExit(f"{name}: {_disk_full_tag(r.stdout, r.stderr)}render hỏng\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
                if not _chapter_duration_ok(temp, data):
                    raise SystemExit(f"{name}: thời lượng video render không hợp lệ hoặc không khớp composition")
                _refuse_frozen(temp, name)                      # trước khi công bố: key luôn đi kèm video đã soát đứng hình
                LO.publish(temp, out, name)                     # video trước,
                LO.atomic_write_text(kf, key, name)             # key SAU khi video đã công bố
                mark_frozen_ok(out, key, name)                  # final không soát đứng hình lại chương đã soát ở đây
            finally:
                temp.unlink(missing_ok=True)
        if draft:   # bản nháp có tiếng để xem nhanh
            av = od / name / "draft_av.mp4"
            tav = LO.temp_path(av)
            try:
                r = run([FFMPEG, "-v", "error", "-y", "-i", str(out), "-i", str(od / name / "mix.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                         "-c:a", "aac", "-b:a", "160k", "-shortest", str(tav)])
                if r.returncode != 0 or not tav.is_file():
                    raise SystemExit(f"{name}: ghép tiếng bản nháp lỗi\n{r.stderr[-1500:]}")
                LO.publish(tav, av, name)
            finally:
                tav.unlink(missing_ok=True)
        print(f"{name}: {out.name} ({time.time() - t0:.0f}s)", flush=True)


def _has_factcheck(topic) -> bool:
    return (factcheck_lint.ROOT / "data" / "long" / topic / "factcheck.md").exists()


def _refuse_factcheck(topic, rest):
    if "--draft" in rest or "--allow-factcheck" in rest:
        return
    if not _has_factcheck(topic):
        print(f"  ! factcheck: chưa có data/long/{topic}/factcheck.md (publish sẽ chặn)", flush=True)
        return
    issues = factcheck_lint.lint(topic)
    if issues:
        raise SystemExit("factcheck:\n  " + "\n  ".join(issues)
                         + f"\nThêm nguồn vào data/long/{topic}/factcheck.md hoặc chạy với --allow-factcheck")


def cmd_render(topic, only=None, rest=()):
    """`render`: lint màn trống đầu cảnh TRƯỚC khi xếp hàng render (retro 1 mục 4 lặp ở retro 2 mục 2: chặn bằng máy)."""
    _refuse_factcheck(topic, rest)
    late = late_report(topic, only)
    if late and "--allow-late" not in rest:
        raise SystemExit("màn trống đầu cảnh (phần tử đầu tiên > %.1fs, cảnh không nền):\n  " % LATE_MAX + "\n  ".join(late)
                         + "\nSửa neo trong gen_scenes.py rồi chạy lại `html`, hoặc thêm --allow-late nếu đã xem và chấp nhận.")
    for w in late:
        print(f"  ! WARNING (--allow-late) {w}", flush=True)
    try:     # engine đổi mà chưa soát gallery chữ có dấu (retro 2 mục 4) -> nhắc, không chặn
        import diacritics_gallery
        th = THEME["name"]
        if th in diacritics_gallery.THEMES and th in diacritics_gallery.stale():
            print(f"  ! WARNING engine đã đổi từ lần soát dấu cuối: python motion/long/diacritics_gallery.py render {th}", flush=True)
    except Exception as e:      # noqa: BLE001
        print(f"  ! WARNING không kiểm được gallery dấu: {e}", flush=True)
    with render_lock(f"long {topic} (cả lượt)"):   # giữ khoá cả lượt: không bị render khác chen giữa các chương
        names, od = pre_render_check(topic, only)
        do_render(topic, only, draft="--draft" in rest, force="--force" in rest, allow_opening="--allow-opening" in rest)
        post_render_check(names, od, draft="--draft" in rest)


def pre_render_check(topic, only=None):
    """#284: mở composition từng chương trong Chrome headless; pageerror thì dừng trước khi render (lỗi trang = video đứng hình)."""
    import pagecheck
    _, chs, od = load(topic)
    names = [name for name, _ in chs if not only or name in only]
    for name in names:
        errors = pagecheck.check(HF / "compositions" / "long" / f"{topic}_{name}.html", HF)
        if errors:
            raise SystemExit(f"{name}: lỗi trang dựng, dừng trước render:\n  " + "\n  ".join(errors))
    return names, od


def post_render_check(names, od, draft=False):
    """#284: ba khung 10/50/90% gần như giống nhau = video đứng hình; hủy key để lần sau render lại."""
    import frozen_check
    for name in names:
        video = od / name / ("draft.mp4" if draft else "silent.mp4")
        try:
            frozen = frozen_check.check(video, FFMPEG, probe_dur(video))
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            LO.remove(video.with_suffix(".key"), name)
            raise SystemExit(f"{name}: không kiểm được video đứng hình: {e}") from e
        if frozen:
            LO.remove(video.with_suffix(".key"), name)
            raise SystemExit(f"{name}: video đứng hình; cần sửa và render lại")


def _write_final_commit(od: Path) -> None:
    """Ghi dấu QA của bản final sau khi video và phụ đề đều đã hoàn tất."""
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, encoding="utf-8", errors="replace")
        status = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True,
                                text=True, encoding="utf-8", errors="replace")
    except OSError as e:
        raise SystemExit(f"final: không đọc được Git: {e}")
    if head.returncode != 0 or status.returncode != 0 or not head.stdout.strip():
        detail = (head.stderr or status.stderr or head.stdout or status.stdout).strip()
        raise SystemExit(f"final: không đọc được Git{': ' + detail if detail else ''}")
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    LO.atomic_write_text(
        od / "final.commit",
        f"commit: {head.stdout.strip()}\nworking_tree: {'dirty' if status.stdout.strip() else 'clean'}\ncreated_at: {stamp}\n",
        "final.commit")


BGM_REPICK_ROUNDS = 3


def _final_variety_gate(topic, spec, chs, od, allow_repeat=False):
    """Cổng đa dạng ở final. Chỉ lặp NHẠC thì bỏ ô bgm_picks bị nêu, chọn lại bằng resolve_bgm, trộn lại tiếng (html chương đó, không render hình)
    rồi audit lại, tối đa BGM_REPICK_ROUNDS lượt (các Long cùng kênh dựng song song đã ghi sổ sau bước html). Lặp look hay cạn bài: dừng như cũ."""
    for rnd in range(BGM_REPICK_ROUNDS + 1):
        music, tracks, other = variety.audit_split(topic)
        bad = music + other
        if not bad or allow_repeat:
            return
        err = ("variety audit:\n  " + "\n  ".join(bad) + "\nĐổi nhạc/look rồi dựng lại, hoặc thêm --allow-repeat nếu chấp nhận.")
        if other or not tracks or rnd == BGM_REPICK_ROUNDS:
            raise SystemExit(err)
        changes, stuck = variety.repick_bgm(topic, spec, chs, od, tracks)
        if not changes:
            raise SystemExit(err + "\n(không còn bài nào hợp lệ để chọn lại; chọn tay output/long/" + topic + "/bgm_picks.json)")
        for key, a, b in changes:
            print(f"  variety: nhạc {key}: {Path(a).stem} -> {Path(b).stem} (chọn lại)", flush=True)
        names = sorted({k.split(".")[0] for k, _, _ in changes})
        do_html(topic, only=names)      # trộn lại tiếng chương có đổi nhạc
        spec, chs, od = load(topic)


def do_final(topic, check_variety=False, allow_repeat=False, rest=()):
    """Một lượt final có manifest (GH-170): `running` trước, `ok` chỉ sau khi final + phụ đề đã công bố.
    Thất bại để final cũ nguyên nhưng manifest `failed`: publish_long/qa_mark từ chối."""
    _refuse_factcheck(topic, rest)
    with render_lock(f"long {topic} final"):     # cùng khoá với render chương
        branch_gate.refuse(ROOT)     # từ chối trước khi bắt đầu thì chưa động tới manifest/final cũ
        _refuse_unreviewed_sheets(topic)
        spec, chs, od = load(topic)
        run_m = LO.begin_run(od)
        try:
            result = _do_final_locked(topic, spec, chs, od, run_m, check_variety, allow_repeat)
        except BaseException as e:      # noqa: BLE001  (kể cả Ctrl+C; kill -9 để lại `running`)
            LO.finish_failed(od, run_m, e)
            raise
        _qa_tech_after_final(topic, od, rest)      # #979: NGOÀI khối try trên (final đã `ok`), vẫn giữ khoá render; chỉ cảnh báo
        return result


def _qa_tech_after_final(topic, od, rest=()):
    """#979: lượt QA kỹ thuật (đen, trống, đứng hình, lặng) sau final. Mọi lỗi chỉ thành MỘT dòng cảnh báo; không đổi mã thoát/manifest.
    Ctrl+C KHÔNG bị nuốt: final đã `ok` và giữ nguyên, nhưng lệnh dừng với mã khác 0 để chuỗi lệnh phía sau không chạy tiếp."""
    try:
        import qa_tech
        qa_tech.run_after_final(topic, od, ffmpeg=FFMPEG, ffprobe=FFPROBE, root=ROOT, rest=rest)
    except (Exception, SystemExit) as _e:      # noqa: BLE001
        print(f"  ! WARNING qa_tech bị lỗi, bỏ qua: {type(_e).__name__}: {_e}", flush=True)


def _load_amb_kinds():
    return LAMB._load_amb().KINDS


def _check_first_frames(topic, final):
    if is_legacy_topic(topic):
        return
    from motion import first_frames
    try:
        errors = first_frames.problems(final, [0.5, 1.5, 2.5])
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"LỖI khung đầu: không đo được: {exc}") from exc
    if errors:
        raise SystemExit("LỖI khung đầu: " + "; ".join(errors))


def _do_final_locked(topic, spec, chs, od, run_m, check_variety=False, allow_repeat=False):
    if check_variety:
        _final_variety_gate(topic, spec, chs, od, allow_repeat)
    _refuse_floor(topic, chs, spec["channel"], bool(spec.get("idcards")))
    _refuse_craft(topic, spec, chs)
    _refuse_stale_voice(topic, chs, od)
    if not is_legacy_topic(topic):
        for n, ch in chs:
            bgm = ch.get('bgm') or []
            if not bgm:
                continue
            try:
                level = json.loads((od / n / 'music_level.json').read_text(encoding='utf-8'))
                if level.get('mix_sha256') != hashlib.sha256((od / n / 'mix.wav').read_bytes()).hexdigest():
                    raise ValueError('số đo không khớp mix.wav')
                problem = check_mix_level(level)
            except (OSError, ValueError) as e:
                problem = f'không đo được mức nhạc: {e}; chạy lại html/mix'
            if problem:
                raise SystemExit(f'{n}: {problem}')
    # Không ghép chương cũ/dở sau một lượt render hỏng hay bị ngắt.
    for n, _ in chs:
        problem = chapter_problems(topic, n, od)
        if problem:
            raise SystemExit(problem + " trước final")
    # Chương render trước #583 (không có dấu .frozen_ok khớp key) được soát đứng hình MỘT lần ở đây rồi đánh dấu.
    for n, _ in chs:
        video = od / n / "silent.mp4"
        key = (od / n / "silent.key").read_text()
        if not frozen_marked(video, key):
            _refuse_frozen(video, n)
            mark_frozen_ok(video, key, n)
    # final tạm nằm cạnh final cũ và to cỡ tổng các chương; mixpad.wav nhỏ hơn nhiều, nằm trong sàn chung.
    _refuse_disk_full("final", od, sum((od / n / "silent.mp4").stat().st_size for n, _ in chs))
    lst = od / "concat.txt"
    lst.write_text("".join(f"file '{(od / n / 'silent.mp4').as_posix()}'\n" for n, _ in chs), encoding="utf-8")
    if spec.get("ambience"):
        bad = LAMB.validate(spec, [n for n, _ in chs], _load_amb_kinds())
        if bad:
            raise SystemExit("spec.ambience sai: " + "; ".join(bad))
    # hình render làm tròn lên khung 1/30s -> đệm tiếng từng chương cho ĐÚNG bằng hình, không thì lệch cộng dồn (~0,2s ở chương cuối)
    total_dur = 0.0
    for n, _ in chs:
        vd = probe_dur(od / n / "silent.mp4")
        # 23/10/2026: fade 5 ms hai đầu mỗi chương -- chỗ nối không còn bước nhảy ("tách" đầu chương, CL lẫn MIM)
        af = f"apad=whole_dur={vd:.6f},afade=t=in:d=0.005,afade=t=out:st={max(0.0, vd - 0.005):.6f}:d=0.005"
        bed = LAMB.bed_for_chapter(spec, n, od, vd, FF)      # None khi spec không có ambience -> lệnh y như cũ
        if bed:
            amb_db = mix_levels(topic, spec['channel'], spec)['ambience_db']
            r = _run_final(f"{n} mixpad", [FFMPEG, "-v", "error", "-y", "-i", str(od / n / "mix.wav"), "-i", str(bed), "-filter_complex",
                     f"[1:a]volume={amb_db}dB[amb];[0:a][amb]amix=inputs=2:weights='1 1':normalize=0:duration=first,{af}[o]", "-map", "[o]",
                     "-t", f"{vd:.6f}", str(od / n / "mixpad.wav")], vd)
        else:
            r = _run_final(f"{n} mixpad", [FFMPEG, "-v", "error", "-y", "-i", str(od / n / "mix.wav"), "-af", af, "-t", f"{vd:.6f}",
                                           str(od / n / "mixpad.wav")], vd)
        total_dur += vd
        if r.returncode != 0:
            raise SystemExit(_disk_full_tag(r.stderr) + r.stderr[-1500:])
    # Kỹ thuật (cạnh nối/clip) hỏng thì mọi kênh đều chặn; buzz giọng giữ ngưỡng CL
    # vì chúng được hiệu chuẩn cho bộ lọc giọng CL, MIM/CK chỉ nhận cảnh báo cùng số đo.
    import audio_lint as AL
    try:
        technical = AL.check_parts([od / n / "mixpad.wav" for n, _ in chs], [od / n / "sfx.wav" for n, _ in chs if (od / n / "sfx.wav").exists()])
    except Exception as e:      # công cụ đo kỹ thuật hỏng: không xuất final không kiểm được
        AL.report(topic, [f"không đo được kỹ thuật: {e}"], [], True)
    AL.report(topic, technical, [], True)
    voice_block = spec["channel"] == "CL"
    try:
        verr, vwarn, _ = AL.check_voices([(n, od / n / "voice.wav") for n, _ in chs],
                                         CHAN.get("voice_fx", VOICE_FX) if spec.get("master", True) else None, FFMPEG)
    except Exception as e:      # đo buzz chỉ là cổng giọng CL; MIM/CK vẫn xuất kèm cảnh báo
        if voice_block:
            AL.report(topic, [f"không đo được buzz giọng: {e}"], [], True)
        verr, vwarn = [], [f"không đo được buzz giọng: {e}"]
    if not spec.get("master", True):   # "master": false (Yakuza) = cố ý giữ giọng thô -> buzz chỉ cảnh báo
        vwarn, verr = vwarn + verr, []
    AL.report(topic, verr, vwarn, voice_block)
    alst = od / "concat_a.txt"
    alst.write_text("".join(f"file '{(od / n / 'mixpad.wav').as_posix()}'\n" for n, _ in chs), encoding="utf-8")
    LO.sweep_temps(od / "final.mp4")
    LO.sweep_temps(od / "captions.vi.srt")
    tfinal, tsrt = LO.temp_path(od / "final.mp4"), LO.temp_path(od / "captions.vi.srt")
    try:
        r = _run_final("concat", [FFMPEG, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-f", "concat", "-safe", "0", "-i", str(alst),
                 "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=192000,alimiter=limit=0.78:level=0,aresample=48000",   # 26/10/2026: chặn đỉnh thật ở 4x (5/25 Long từng vọt > −1 dBTP sau AAC; KAL đã thử limit 0.78 -> −1,7 dBTP, −14,2 LUFS)
                 "-c:a", "aac", "-aac_tns", "0", "-b:a", "192k", "-ar", "48000",   # 02/01/2027: TNS của bộ mã hoá ffmpeg tự sinh tiếng tách (chỗ -8 dB vọt +1,3 dBTP)
                 "-shortest", "-movflags", "+faststart", str(tfinal)], total_dur)
        if r.returncode != 0 or not tfinal.is_file() or tfinal.stat().st_size == 0:
            raise SystemExit(_disk_full_tag(r.stderr) + "ghép final lỗi\n" + (r.stderr or "")[-2000:])
        _check_first_frames(topic, tfinal)
        try:
            ferr, fm = AL.check_final(tfinal, FFMPEG)   # true peak ≤ −1 dBTP sau AAC; đo trên file tạm, final cũ không bị đụng
        except Exception as e:
            AL.report(topic, [f"không đo được final sau AAC: {e}"], [], True)
        print(f"  audio_lint: true peak {fm['tp']} dBTP, {fm['lufs']} LUFS", flush=True)
        AL.report(topic, ferr, [], True)   # chặn = SystemExit -> manifest failed: final cũ không còn được consumer chấp nhận (15/10)
        # Phụ đề là đầu ra bắt buộc của final; srt.py lỗi phải làm lượt final lỗi.
        r = run([sys.executable, str(ROOT / "motion" / "long" / "srt.py"), topic, "--out", str(tsrt)])
        if r.returncode != 0:
            raise SystemExit((r.stderr or r.stdout)[-2000:])
        if not tsrt.is_file() or tsrt.stat().st_size == 0:
            raise SystemExit("srt.py không tạo phụ đề")
        LO.publish(tfinal, od / "final.mp4", "final")
        LO.publish(tsrt, od / "captions.vi.srt", "final")
    finally:
        tfinal.unlink(missing_ok=True)
        tsrt.unlink(missing_ok=True)
    _write_final_commit(od)
    LO.finish_ok(od, run_m, {n: (od / n / "silent.key").read_text() for n, _ in chs},
                 inputs=LO.chapter_inputs(paths(topic)[0], od, [n for n, _ in chs]))
    print(od / "final.mp4", f"{probe_dur(od / 'final.mp4') / 60:.2f} phút")


def _render_precheck(topic, run=None):
    """#983: in bảng `check --for-render` trước `render`, chạy ở TIẾN TRÌNH CON (không nạp topic, không đổi biến toàn cục,
    không chuyển hướng stdout của tiến trình dựng). Mọi lỗi (hết giờ, mã thoát khác 0, OSError, SystemExit) chỉ thành MỘT
    dòng cảnh báo; không đổi luồng hay mã thoát của render. LONG_PRECHECK=0 tắt hẳn (không tạo tiến trình con)."""
    try:
        if os.environ.get("LONG_PRECHECK") == "0":
            return
        import subprocess
        run = run or subprocess.run
        r = run([sys.executable, str(Path(__file__).resolve()), topic, "check", "--for-render"], stdin=subprocess.DEVNULL,
                capture_output=True, timeout=120, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        if r.returncode != 0:
            print(f"  ! WARNING check trước render: tiến trình con thoát mã {r.returncode}, bỏ qua", flush=True)
            return
        text = (r.stdout or b"").decode("utf-8", errors="replace")
        if text.strip():
            print(text.rstrip(), flush=True)
    except (Exception, SystemExit) as _e:      # noqa: BLE001
        print(f"  ! WARNING check trước render bị lỗi, bỏ qua: {type(_e).__name__}: {_e}", flush=True)


if __name__ == "__main__":
    from factory.console import utf8_console  # noqa: E402
    utf8_console()  # console Windows cp1252 không in được tiếng Việt (retro 2 mục 7)
    from factory.proc_tune import tune_process  # noqa: E402
    tune_process()  # job nền: tắt EcoQoS, ưu tiên trên thường (03/12: takes 1,6 -> 4,4 nhân)
    topic, cmd, *rest = sys.argv[1:]
    if cmd in ("check", "verify"):      # #983: hai lệnh CHỈ ĐỌC; logic ở motion/long/preflight.py
        import preflight
        raise SystemExit((preflight.cli_check if cmd == "check" else preflight.cli_verify)(topic, rest, sys.modules[__name__]))
    import plan_fields
    _skip = None
    if cmd in ("render", "html"):      # `--skip-plan-fields "<lý do>"` mang một đối số: tách trước only_arg
        rest, _skip = plan_fields.pop_skip(rest)
    only = only_arg(cmd, rest)
    if cmd in ("tts", "takes", "html", "render"):   # tên chương sai -> dừng, không còn lặng lẽ làm 0 chương (mã thoát 0)
        check_only(only, load(topic)[1])
    if cmd in ("tts", "takes"):     # cổng toàn vẹn trước MỌI lần gọi TTS (retro 2 mục 16)
        spec, chs, _ = load(topic)
        integrity_gate(chs, allow_repeat="--allow-repeat-line" in rest, spec=spec)
    if cmd == "html":
        plan_fields.gate(topic, ROOT, _skip)     # cùng cổng + thông báo với render: bắt thiếu plan.md trước khi tốn html/đồng bộ máy phụ
        spec, chs, _ = load(topic)
        integrity_gate(chs, allow_repeat="--allow-repeat-line" in rest, spec=spec)
    if cmd in ("tts", "takes", "html"):      # mốc cảnh trùng thẻ chương: báo mọi chương TRƯỚC khi tốn TTS/tải ảnh (retro 3 mục 13)
        scene_gate([(n, c) for n, c in load(topic)[1] if not only or n in only])
    if cmd == "tts":
        do_tts(topic, only)
    elif cmd == "html":
        do_html(topic, only, allow_opening="--allow-opening" in rest)
        for x in variety.audit(topic):
            print("  ! variety:", x)
        _spec, _chs, _ = load(topic)
        print("  floor:", floor.report(_chs))
        print(floor.visual_mix_report(_chs, topic), flush=True)
        for x in floor.problems(_chs, _spec["channel"], topic, bool(_spec.get("idcards"))):
            print("  ! floor:", x)
        for x in floor.style_warnings(_chs):
            print("  ! style (cảnh báo):", x)
    elif cmd == "render":
        _render_precheck(topic)      # #983: chỉ in bảng `check --for-render` từ tiến trình con; không bao giờ chặn render
        _pf_conn = None      # #672: Long mới phải có đủ 5 trường plan trước khi tốn render
        try:
            from factory import store as _store
            _pf_conn = _store.connect()
        except Exception:      # noqa: BLE001  # không mở được sổ thì chỉ dựa vào legacy/final.mp4
            pass
        plan_fields.gate(topic, ROOT, _skip, _pf_conn)
        if "--allow-published" not in rest:      # 05/12: topic đã công khai bị render lại -> chặn trước khi tốn render
            sys.path.insert(0, str(ROOT / "scripts"))
            import topic_live_check
            _live = topic_live_check.check(topic)
            if _live:
                raise SystemExit("KHÔNG RENDER, topic đã đăng/trùng:\n  " + "\n  ".join(_live)
                                 + "\nChủ kênh đã duyệt dựng lại thì thêm --allow-published.")
        cmd_render(topic, only, rest)
    elif cmd == "takes":
        nums = [x for x in rest if x.isdigit()]
        do_takes(topic, int(nums[0]) if nums else 3, only, weak_only="--weak-only" in rest)
    elif cmd == "pick":
        do_pick(topic)
    elif cmd == "final":
        do_final(topic, check_variety=True, allow_repeat="--allow-repeat" in rest, rest=rest)   # manifest lượt + final nguyên tử (GH-170)
