"""Nhạc nền video dài BUD / FS: kho bài theo kênh + sổ bài đã dùng, để mỗi video nghe khác các video gần nó.

Ý từ motion/variety.py của Youtube_Creator_V2 (04/10/2026). Chính sách Spam của YouTube nêu đích danh ví dụ kênh dùng
"the exact same background music" trên nhiều video; trước ngày này mọi Long BUD chạy đúng 3 bản Meditation Impromptu,
mọi Long FS đúng 3 bản (Deliberate/Thinking/Comfortable Mystery 4).

- Mỗi video được một THỨ TỰ bài (pool) chọn một lần rồi ghi sổ -> render/trộn lại vẫn ra đúng bài cũ, ghi nguồn không lệch.
- Chọn bài ít dùng nhất trong 3 video cùng kênh gần ngày đăng nhất (hai phía), bài cũ trước 04/10 bị coi như đã dùng nhiều.
- hf_foley.music_bed phát lần lượt theo pool, chỉ đổi bài ở thẻ chương; bài thực sự vang lên ghi vào sổ (`used`).
- audit(): bộ bài đã dùng trùng > 35% (Jaccard) với một video gần đó -> cảnh báo.

    python hf_music.py library            # kho bài + số video đã dùng
    python hf_music.py audit L_bud_19     # so với 3 video gần nhất cùng kênh
    python hf_music.py shorts bud         # bài của các short gần nhất

SHORT (từ lịch SHORT_FROM): trước đây cả 240 short BUD dùng Meditation Impromptu 01, cả 113 short FS dùng Asian Drums.
Giờ mỗi short một bài (ít dùng nhất trong 8 short gần nhất cùng kênh, sổ output/cl_staging/<kênh>/bgm_shorts.json).
Mỗi bài có một bản cắt riêng cho short (chunks_cache/bgm_short/): bỏ đoạn mở nhỏ, đưa về cùng độ to với bài chuẩn của
kênh -> hệ số nhạc short đã duyệt (bud .33, fs .2) giữ nguyên.

File nhạc: bgm/*.mp3 (gitignore; tải từ incompetech.com theo bgm/LICENSE.txt). Sổ: output/cl_staging/long/bgm_ledger.json.

Tự chuyển (17/12): Long chọn bộ bài kho mà vẫn trùng > MAX_OVERLAP với video gần, hết bài hợp lệ, hoặc audit sau trộn
trùng quá ngưỡng (hf_batch_render.audit_switch_gen) -> TỰ dùng nhạc tự tạo; sổ ghi `auto_gen` = lý do (chỉ Long chưa đăng, chỉ so video đăng trước), render.json ghi
`bgm_source: gen` + `bgm_auto_gen`.

Ghi tay: plan `"bgm_source": "gen"` -> pool là GEN_TRACKS bài nhạc cụ tự tạo bằng creator_v2/motion/bgm/gen.py
(#677/#678; mood êm theo kênh, không bộ gõ, seed = id plan), cache ở chunks_cache/bgm_gen/, ghi sổ như pool thường
(`source: "gen"`) để audit vẫn chạy; ghi nguồn "Nhạc nền: tự tạo (mẫu nhạc cụ VSCO2 CC0)". Không dùng chế độ score.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
LEDGER = ROOT / "output" / "cl_staging" / "long" / "bgm_ledger.json"
WINDOW = 3
MAX_OVERLAP = .35
N_PICK = 4

# (file trong bgm/, tên gốc để ghi nguồn). Tất cả Kevin MacLeod, incompetech.com, CC BY 4.0.
# Lọc theo độ to: RMS 5 giây dao động <= ~14 dB như bộ Meditation đã duyệt (10-12). Loại 04/10: Ghost Story (21),
# On the Passing of Time (19), Moonstone (17), Clear Waters (16) -- có đoạn dâng to đè giọng.
CATALOG = {
    "bud": [("white_lotus.mp3", "White Lotus"), ("peace_of_mind.mp3", "Peace of Mind"), ("garden_music.mp3", "Garden Music"),
            ("wood_and_metal_and_water.mp3", "Wood and Metal and Water"), ("that_zen_moment.mp3", "That Zen Moment"),
            ("ripples.mp3", "Ripples"), ("starry.mp3", "Starry"),
            ("parting_of_the_ways_part_1.mp3", "Parting of the Ways - Part 1"),
            ("meditation_impromptu_01.mp3", "Meditation Impromptu 01"), ("meditation_impromptu_02.mp3", "Meditation Impromptu 02"),
            ("meditation_impromptu_03.mp3", "Meditation Impromptu 03"),
            # 28/11 (#555): thêm, RMS 5 giây dao động ≤ 14 dB
            ("healing.mp3", "Healing"), ("calmant.mp3", "Calmant"), ("gymnopedie_no_1.mp3", "Gymnopedie No 1"),
            ("gymnopedie_no_2.mp3", "Gymnopedie No 2"), ("bathed_in_the_light.mp3", "Bathed in the Light"), ("angel_share.mp3", "Angel Share"),
            ("at_rest.mp3", "At Rest"), ("wholesome.mp3", "Wholesome"), ("morning.mp3", "Morning"),
            ("dreams_become_real.mp3", "Dreams Become Real"), ("relaxing_piano_music.mp3", "Relaxing Piano Music"), ("dewdrop_fantasy.mp3", "Dewdrop Fantasy")],
    "fs": [("eastern_thought.mp3", "Eastern Thought"), ("ishikari_lore.mp3", "Ishikari Lore"), ("senbazuru.mp3", "Senbazuru"),
           ("eastminster.mp3", "Eastminster"), ("frozen_star.mp3", "Frozen Star"), ("clean_soul.mp3", "Clean Soul"),
           ("shores_of_avalon.mp3", "Shores of Avalon"),
           ("deliberate_thought.mp3", "Deliberate Thought"), ("thinking_music.mp3", "Thinking Music"),
           ("comfortable_mystery_4.mp3", "Comfortable Mystery 4"),
           # 28/11 (#555): thêm, RMS 5 giây dao động ≤ 14 dB
           ("mesmerize.mp3", "Mesmerize"), ("dark_fog.mp3", "Dark Fog"), ("floating_cities.mp3", "Floating Cities"),
           ("spellbound.mp3", "Spellbound"), ("hiding_your_reality.mp3", "Hiding Your Reality"), ("enchanted_journey.mp3", "Enchanted Journey"),
           ("anamalie.mp3", "Anamalie"), ("kalimba_relaxation_music.mp3", "Kalimba Relaxation Music"), ("mystic_force.mp3", "Mystic Force"),
           ("crypto.mp3", "Crypto"), ("lightless_dawn.mp3", "Lightless Dawn"),
           ("darkling.mp3", "Darkling"), ("lost_time.mp3", "Lost Time"), ("ossuary_1_a_beginning.mp3", "Ossuary 1 - A Beginning")],
}
# Ticket 68 (đo 23/10): RMS 5 giây dao động > 14 dB hoặc dồn năng lượng dải giữa (trùng dải giọng) -> dễ lấn lời.
# Bỏ khỏi vòng xoay nhạc Long (vẫn giữ trong CATALOG/TITLES để ghi nguồn video cũ và cho Short).
MASKS_VOICE = {"eastern_thought.mp3", "comfortable_mystery_4.mp3", "parting_of_the_ways_part_1.mp3",
               "wood_and_metal_and_water.mp3", "asian_drums.mp3"}
# Bài mọi Long trước 04/10/2026 đều dùng: coi như đã có mặt trong cả cửa sổ so sánh.
LEGACY = {"meditation_impromptu_01.mp3", "meditation_impromptu_02.mp3", "meditation_impromptu_03.mp3",
          "deliberate_thought.mp3", "thinking_music.mp3", "comfortable_mystery_4.mp3"}
TITLES = {f: t for rows in CATALOG.values() for f, t in rows} | {"asian_drums.mp3": "Asian Drums"}

SHORT_FROM = "2026-11-18"   # short đã hẹn tới 15/11 (BUD), 17/11 (FS) giữ bài cũ, không render lại
SHORT_REF = {"bud": ("meditation_impromptu_01.mp3", .33), "fs": ("asian_drums.mp3", .2), "vsd": ("asian_drums.mp3", .2)}
SHORT_POOL = {"bud": [f for f, _ in CATALOG["bud"]], "fs": [f for f, _ in CATALOG["fs"]] + ["asian_drums.mp3"],
              # Văn Sử Địa: kể sử cần nhịp trống, không mượn nhạc thiền BUD (theme archive trước đây trỏ "bud").
              "vsd": ["asian_drums.mp3", "mystic_force.mp3", "lightless_dawn.mp3", "darkling.mp3", "ishikari_lore.mp3"]}
SHORT_WINDOW = 8
SHORT_DIR = ROOT / "chunks_cache" / "bgm_short"


# Nhạc tự tạo (bgm_source "gen"). Mood của gen.MOODS không có bộ gõ ở cả hai engine: warm/melancholy/wonder.
GEN_REL = "chunks_cache/bgm_gen"      # gitignore (chunks_cache/)
GEN_PREFIX = "gen_"
GEN_MOODS = {"bud": ("warm", "melancholy"), "fs": ("wonder", "warm")}
GEN_SECONDS = 420.0          # 4 bài x 7 phút = 28 phút mới lặp; music_bed đổi bài / lặp có chồng mờ ở thẻ chương
GEN_TRACKS = 4
GEN_CREDIT = "Nhạc nền: tự tạo (mẫu nhạc cụ VSCO2 CC0)"
GEN_CREDIT_SYNTH = "Nhạc nền: tự tạo"


def is_generated(name: str) -> bool:
    return Path(name).name.startswith(GEN_PREFIX)


def _gen_mod():
    """creator_v2/motion/bgm/gen.py (cùng cách variety.py nạp: motion/ trong sys.path, `from bgm import gen`)."""
    p = str(ROOT / "creator_v2" / "motion")
    if p not in sys.path:
        sys.path.insert(0, p)
    from bgm import gen  # noqa: PLC0415
    return gen


def gen_track(series: str, rid: str, i: int, seconds: float = GEN_SECONDS, root: Path = ROOT) -> str:
    """Sinh (nếu chưa có trong cache) bài thứ i của video `rid`; trả đường dẫn tương đối ROOT. Tất định theo
    (kênh, mood, id plan, i, độ dài, engine): render/trộn lại dùng đúng file cũ."""
    gen = _gen_mod()
    moods = GEN_MOODS[series]
    mood = moods[i % len(moods)]
    eng = gen.engine_for()
    seed = f"{rid}:{i}"
    key = f"{series}|{mood}|{seed}|{seconds:g}|{eng}"
    name = f"{GEN_PREFIX}{series}_{mood}_{eng}_{hashlib.sha1(key.encode()).hexdigest()[:10]}.wav"   # engine trong tên: ghi nguồn không cần cache
    d = root / GEN_REL
    dst, meta = d / name, d / (Path(name).stem + ".gen.json")
    if not (dst.exists() and meta.exists()):
        d.mkdir(parents=True, exist_ok=True)
        if eng != "orch":
            print("    !! bgm_source gen: chưa có mẫu VSCO2 (creator_v2: python motion/bgm/fetch_samples.py) -- dùng engine tổng hợp",
                  flush=True)
        print(f"    nhạc tự tạo: {mood} seed '{seed}' ({seconds:.0f}s, {eng}) -> {name}", flush=True)
        tmp = dst.with_name(dst.stem + ".part.wav")
        gen.write_wav(tmp, gen.generate(mood, seconds, seed, engine=eng))
        tmp.replace(dst)
        meta.write_text(json.dumps({"mood": mood, "seed": seed, "engine": eng, "seconds": seconds, "series": series},
                                   ensure_ascii=False), encoding="utf-8")
    return f"{GEN_REL}/{name}"


def gen_pool(row: dict, root: Path = ROOT, reason: str | None = None, keep_auto: bool = True) -> list[str]:
    """Pool nhạc tự tạo của video; giữ trong sổ (source "gen"), file thiếu (cache bị dọn) thì sinh lại đúng như cũ.
    `reason`: tự chuyển (không do plan ghi) -> sổ giữ `auto_gen` = lý do, các lần sau vẫn gen. Plan tự ghi bgm_source gen
    (keep_auto False) -> bỏ lý do tự chuyển cũ."""
    rid, series = row["id"], row["series"]
    if series not in GEN_MOODS:
        raise SystemExit(f"hf_music: bgm_source gen chỉ cho BUD/FS (kênh {series})")
    d = ledger()
    pool = [gen_track(series, rid, i, root=root) for i in range(GEN_TRACKS)]
    me = d.get(rid) or {}
    reason = reason or (me.get("auto_gen") if keep_auto and me.get("source") == "gen" else None)
    if me.get("source") != "gen" or me.get("pool") != pool or me.get("auto_gen") != reason:
        d[rid] = {"series": series, "day": row.get("day") or date.today().isoformat(), "pool": pool, "used": [],
                  "source": "gen", "moods": [GEN_MOODS[series][i % len(GEN_MOODS[series])] for i in range(GEN_TRACKS)],
                  "engines": [gen_engine(p, root) for p in pool], **({"auto_gen": reason} if reason else {})}
        _save(d)
    return pool


def auto_gen_reason(rid: str) -> str | None:
    """Lý do Long `rid` bị TỰ chuyển sang nhạc tự soạn (None: kho incompetech, hoặc plan tự ghi bgm_source gen)."""
    me = ledger().get(rid) or {}
    return me.get("auto_gen") if me.get("source") == "gen" else None


def switch_to_gen(row: dict, reason: str, root: Path = ROOT) -> list[str]:
    """Chuyển Long sang nhạc tự soạn (audit trùng sau trộn) và ghi lý do vào sổ."""
    return gen_pool(row, root, reason=reason)


def _overlap(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def gen_engine(name: str, root: Path | None = None) -> str | None:
    """Engine của bài tự tạo: .gen.json nếu cache còn, không thì đọc từ tên file (`_orch_` / `_synth_`)."""
    meta = (root or ROOT) / GEN_REL / (Path(name).stem + ".gen.json")
    if meta.exists():
        return json.loads(meta.read_text(encoding="utf-8")).get("engine")
    m = re.search(r"_(orch|synth)_[0-9a-f]{10}$", Path(name).stem)
    return m.group(1) if m else None


def gen_credit(names: list[str], root: Path | None = None) -> str:
    """Có bài nào phối bằng mẫu VSCO2 (engine orch) -> ghi kèm mẫu; chỉ engine tổng hợp -> "tự tạo"."""
    engines = {gen_engine(n, root) for n in names}
    return GEN_CREDIT if "orch" in engines else GEN_CREDIT_SYNTH


def title(name: str) -> str:
    """Tên gốc để ghi nguồn; KeyError = bài chưa có trong danh mục -> không đăng thiếu ghi nguồn."""
    return TITLES[Path(name).name]


def is_procedural(name: str) -> bool:
    """Lớp nhạc tự tổng hợp (hf_sound: track "drone*") -- không phải bài của ai, không cần ghi nguồn."""
    return Path(name).name.startswith("drone")


def credit(names: list[str]) -> str:
    names = [n for n in names if not is_procedural(n)]
    if not names:          # chỉ có lớp tự tổng hợp -> không có bài nào để ghi nguồn
        return ""
    gen = [n for n in names if is_generated(n)]
    names = [n for n in names if not is_generated(n)]
    out = []
    if names:
        tracks = ", ".join(f'"{title(n)}"' for n in dict.fromkeys(Path(n).name for n in names))
        out.append(f"Nhạc nền: {tracks} by Kevin MacLeod (incompetech.com), "
                   "licensed under CC BY 4.0 (http://creativecommons.org/licenses/by/4.0/)")
    if gen:
        out.append(gen_credit(gen))
    return "\n".join(out)


def ledger() -> dict:
    return json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {}


def _save(d: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _day(s: str) -> int:
    y, m, d = (int(x) for x in s[:10].split("-"))
    return y * 372 + m * 31 + d


def neighbors(d: dict, rid: str, series: str, day: str, n: int = WINDOW) -> list[str]:
    """n video cùng kênh gần ngày đăng nhất (cả trước lẫn sau): người xem lướt kênh theo cả hai chiều."""
    rows = [(abs(_day(v["day"]) - _day(day)), k) for k, v in d.items()
            if k != rid and v.get("series") == series and v.get("day")]
    return [k for _, k in sorted(rows)[:n]]


def pool_for(row: dict, root: Path = ROOT) -> list[str]:
    """Thứ tự bài ("bgm/x.mp3") cho video dài `row`; chọn một lần rồi giữ trong sổ."""
    if row.get("bgm_source"):
        if row["bgm_source"] != "gen":
            raise SystemExit(f"hf_music: bgm_source '{row['bgm_source']}' không có (dùng gen)")
        return gen_pool(row, root, keep_auto=False)
    rid, series = row["id"], row["series"]
    d = ledger()
    if rid in d and d[rid].get("pool") and d[rid].get("source") != "gen":   # bỏ gen thì chọn lại kho incompetech
        return d[rid]["pool"]
    if (d.get(rid) or {}).get("auto_gen") and series in GEN_MOODS:   # đã TỰ chuyển gen (trùng/hết bài): giữ, không chọn lại
        return gen_pool(row, root)
    # Plan Long đang giữ (hold, chưa hẹn ngày): lấy hôm nay làm mốc tìm video lân cận
    day = row.get("day") or date.today().isoformat()
    near = neighbors(d, rid, series, day)
    uses = {}
    for k in near:
        for f in d[k].get("used") or d[k].get("pool") or []:
            uses[Path(f).name] = uses.get(Path(f).name, 0) + 1
    have = [f for f, _ in CATALOG[series] if (root / "bgm" / f).exists() and f not in MASKS_VOICE]
    if not have:
        if series in GEN_MOODS:   # 17/12: hết bài hợp lệ -> nhạc tự soạn thay vì dừng render
            return gen_pool(row, root, reason=f"không còn bài hợp lệ của kênh {series} trong bgm/")
        raise SystemExit(f"hf_music: chưa có file nhạc nào của kênh {series} trong bgm/")
    h = lambda f: hashlib.sha1(f"{rid}|{f}".encode()).hexdigest()
    pick = sorted(have, key=lambda f: (uses.get(f, 0) + (1 if f in LEGACY else 0), h(f)))[:N_PICK]   # phạt bài cũ 1 lượt: kho FS chỉ 10 bài, phạt nặng thì các tập liền nhau trùng nhiều (F17 05/10: 60%)
    clash = [(k, _overlap(set(pick), {Path(f).name for f in (d[k].get("used") or d[k].get("pool") or [])}))
             for k in near if _day(d[k]["day"]) < _day(day)]   # chỉ video đăng TRƯỚC nó
    clash = [(k, x) for k, x in clash if x > MAX_OVERLAP]
    if clash and series in GEN_MOODS:   # 17/12: bộ bài chọn được vẫn trùng > ngưỡng với video gần -> nhạc tự soạn
        return gen_pool(row, root, reason="bộ bài kho trùng " + ", ".join(f"{x:.0%} với {k}" for k, x in clash)
                        + f" (> {MAX_OVERLAP:.0%})")
    d[rid] = {"series": series, "day": row["day"], "pool": [f"bgm/{f}" for f in pick], "used": []}
    _save(d)
    return d[rid]["pool"]


def record(rid: str, used: list[str]) -> None:
    d = ledger()
    if rid in d:
        d[rid]["used"] = list(dict.fromkeys(Path(u).name for u in used))
        _save(d)


def audit(rid: str, earlier_only: bool = False) -> list[str]:
    """earlier_only: chỉ so với video đăng TRƯỚC nó (tự chuyển gen không được đổi video cũ vì video sau trùng)."""
    d = ledger()
    me = d.get(rid)
    if not me or not me.get("used"):
        return []
    a, out = set(me["used"]), []
    for k in neighbors(d, rid, me["series"], me["day"]):
        if earlier_only and not _day(d[k]["day"]) < _day(me["day"]):
            continue
        b = set(d[k].get("used") or [])
        if b and len(a & b) / len(a | b) > MAX_OVERLAP:
            out.append(f"nhạc nền trùng {len(a & b) / len(a | b):.0%} với {k} ({', '.join(sorted(a & b))})")
    return out


def _lufs(path: Path, ss: float = 0, t: float = 40) -> float:
    res = subprocess.run(["ffmpeg", "-nostats", "-ss", f"{ss:.1f}", "-t", f"{t:.0f}", "-i", str(path), "-af", "ebur128",
                          "-f", "null", "-"], capture_output=True, text=True)
    return float(re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", res.stderr)[-1])


def _body_start(path: Path) -> float:
    """Giây đầu tiên bài đạt độ to thân bài (bỏ đoạn mở nhỏ/fade-in), tối đa 30 giây."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-t", "150", "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, dtype="float32")
    db = 20 * np.log10(np.sqrt((a[: len(a) // 8000 * 8000].reshape(-1, 8000) ** 2).mean(axis=1)) + 1e-9)
    ok = np.where(db >= np.median(db) - 6)[0]
    return float(min(ok[0], 30)) if len(ok) else 0.0


def short_bed(name: str, series: str, root: Path = ROOT) -> Path:
    """Bản cắt cho short: từ thân bài, cùng độ to với bài chuẩn của kênh (tạo một lần, cache). Giữ tên file gốc để ghi nguồn."""
    out = SHORT_DIR / series / name
    if out.exists():
        return out
    src, ref = root / "bgm" / name, root / "bgm" / SHORT_REF[series][0]
    ss, rs = _body_start(src), _body_start(ref)
    db = _lufs(ref, rs) - _lufs(src, ss)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{ss:.1f}", "-t", "240", "-i", str(src), "-af",
                    f"volume={db:.2f}dB,afade=t=in:d=0.4,aresample=44100", "-c:a", "libmp3lame", "-b:a", "192k", str(out)], check=True)
    return out


def short_pick(row: dict, root: Path = ROOT) -> tuple[str, float]:
    """(đường dẫn bản cắt, hệ số) cho một short BUD/FS lịch >= SHORT_FROM; chọn một lần rồi giữ trong sổ của kênh."""
    series = row["series"]
    led_path = root / "output" / "cl_staging" / series / "bgm_shorts.json"
    led = json.loads(led_path.read_text(encoding="utf-8")) if led_path.exists() else {}
    if row["id"] not in led:
        key = (row["day"], row.get("slot", ""))
        near = sorted(((abs(_day(v["day"]) - _day(key[0])), v["day"], v["slot"], v["file"]) for k, v in led.items()
                       if k != row["id"]))[:SHORT_WINDOW]
        uses = {}
        for *_, f in near:
            uses[f] = uses.get(f, 0) + 1
        have = [f for f in SHORT_POOL[series] if (root / "bgm" / f).exists()]
        h = lambda f: hashlib.sha1(f"{row['id']}|{f}".encode()).hexdigest()
        led[row["id"]] = {"day": key[0], "slot": key[1], "file": min(have, key=lambda f: (uses.get(f, 0), h(f)))}
        led_path.parent.mkdir(parents=True, exist_ok=True)
        led_path.write_text(json.dumps(led, ensure_ascii=False, indent=0), encoding="utf-8")
    bed = short_bed(led[row["id"]]["file"], series, root)
    return str(bed.relative_to(root)), SHORT_REF[series][1]


def main() -> int:
    cmd, *rest = sys.argv[1:] or ["help"]
    if cmd == "library":
        d = ledger()
        for series, rows in CATALOG.items():
            print(series)
            for f, t in rows:
                n = sum(f in (v.get("used") or []) for v in d.values())
                print(f"  {n:2d} video  {'✓' if (ROOT / 'bgm' / f).exists() else 'thiếu':5s} {t}")
    elif cmd == "shorts":
        p = ROOT / "output" / "cl_staging" / rest[0] / "bgm_shorts.json"
        led = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        for k, v in sorted(led.items(), key=lambda kv: (kv[1]["day"], kv[1]["slot"]))[-20:]:
            print(f"  {v['day']} {v['slot']} {k:10s} {title(v['file'])}")
    elif cmd == "audit":
        p = audit(rest[0])
        print(ledger().get(rest[0]))
        for x in p:
            print("  !", x)
        return 1 if p else 0
    else:
        print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
