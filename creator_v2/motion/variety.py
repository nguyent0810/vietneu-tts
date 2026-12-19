"""Độ đa dạng giữa các video của một kênh — chống bị coi là "mass-produced / repetitive".

Chính sách Spam của YouTube nêu đích danh ví dụ: kênh dùng "the exact same background music and repetitive
AI generated imagery across many videos" (motion/long/RESEARCH-million-views.md §2). Module này giữ cho mỗi
video dài khác các video trước về NHẠC NỀN và DIỆN MẠO (bảng màu + cặp font), và kiểm tra trước khi dựng.

  python motion/variety.py audit <topic>     so với 3 video gần nhất cùng kênh trong sổ (thoát 1 nếu quá giống)
  python motion/variety.py record <topic>    ghi video vào sổ (publish_long.py gọi sau khi upload)
  python motion/variety.py next-look [CH]    gợi ý look ít dùng gần đây nhất
  python motion/variety.py library           kho nhạc: số lần mỗi bài đã dùng trong sổ

Sổ: data/variety/ledger.json (commit). Danh mục nhạc + mood: motion/long/music_catalog.json (commit).
Sau khi một Long đã public đủ 9 ngày, monitor.py ghi một lần số 7 ngày đầu vào đúng dòng sổ:
ret1 (% còn xem ở phút 1), suggested (% view từ đề xuất / RELATED_VIDEO), và chênh so với video
ngay trước cùng kênh (ret1_vs_prev, suggested_vs_prev). record() giữ các số này.
File nhạc: output/music/ (không commit; tải về theo danh mục).
Trong chNN.json, bgm có thể ghi {"mood": "tense", "gain": .., "at": ..} thay vì "file": build_long chọn bài
qua resolve_bgm() — cả bộ nhạc được chọn cùng lúc để Jaccard lớn nhất với các video gần đây nhỏ nhất (retro 3 mục 9),
không lặp trong cùng video — và cache vào
output/long/<topic>/bgm_picks.json để render lại vẫn ra đúng bài cũ.
"""
import hashlib
import json
import math
import shutil
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import channel_table

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data" / "variety" / "ledger.json"
CATALOG = ROOT / "motion" / "long" / "music_catalog.json"
LIB = ROOT / "output" / "music"
WINDOW = 3            # so với bao nhiêu video gần nhất cùng kênh
LONGTERM_WINDOW = 5
LONGTERM_PERCENT = 15
MAX_BGM_OVERLAP = 0.35  # Jaccard bộ nhạc nền giữa hai video
CHANNEL_THEME = {code: profile["theme"]["long"] for code, profile in channel_table.load_long_profiles().items()
                 if (profile.get("theme") or {}).get("long")}  # theme mặc định theo kênh khi spec không ghi
WINDOW_DAYS = 7       # cửa sổ số liệu giữ chân / đề xuất
LAG_DAYS = 2          # Analytics trễ 1–2 ngày; chỉ ghi sổ khi cửa sổ đã khép
FEEDBACK_FIELDS = ("ret1", "suggested", "ret1_vs_prev", "suggested_vs_prev", "feedback_on", "feedback_age_days")

# Diện mạo: chỉ font có bộ ký tự tiếng Việt trên Google Fonts (đã kiểm 04/10/2026).
# "classic" = diện mạo của mọi video trước ngày có module này (spec không ghi look -> classic, render y như cũ).
LOOKS = {
    "classic": {"serif": ("Playfair Display", "0,700;0,900;1,700"), "sans": ("Be Vietnam Pro", "0,400;0,600;0,700;0,800;0,900;1,600"),
                "vars": {}},
    "amber": {"serif": ("Literata", "0,700;0,900;1,700"), "sans": ("Montserrat", "0,400;0,600;0,700;0,800;0,900;1,600"),
              "kw": 1.07,   # Montserrat đậm rộng hơn Be Vietnam Pro ~7%: engine thu chữ kinetic lại cho vừa khung (đo bằng font thật, Escobar ch13)
              "vars": {"--red": "#e39a2d", "--gold": "#f2cf86", "--paper": "#f2e7cf", "--bed1": "#1d150c", "--bed2": "#0c0905"}},
    "steel": {"serif": ("Noto Serif Display", "0,700;0,900;1,700"), "sans": ("Inter", "0,400;0,600;0,700;0,800;0,900;1,600"),
              "kw": 1.02, "kws": 1.15,   # Noto Serif Display rộng hơn Playfair: câu hỏi 35 ký tự bị rớt một chữ xuống dòng (Capone ch00)
              "vars": {"--red": "#3d9ad6", "--gold": "#bcd0dc", "--paper": "#e8ecef", "--ink": "#121619", "--bed1": "#0f151b", "--bed2": "#07090c"}},
    "jade": {"serif": ("Source Serif 4", "0,700;0,900;1,700"), "sans": ("Barlow Condensed", "0,400;0,600;0,700;0,800;0,900;1,600"),
             "kw": 0.74,   # Barlow Condensed hẹp: không nới thì chữ kinetic chỉ chiếm nửa khung (Bulger ch00); dòng dài nhất đo được vẫn < 1720px
             "vars": {"--red": "#2fb489", "--gold": "#d6c07a", "--paper": "#ebe5d0", "--bed1": "#0e1713", "--bed2": "#060a08"}},
    "rose": {"serif": ("Spectral", "0,700;0,800;1,700"), "sans": ("Archivo", "0,400;0,600;0,700;0,800;0,900;1,600"),
             "vars": {"--red": "#c9457d", "--gold": "#e7c58f", "--paper": "#efe3d6", "--bed1": "#170d12", "--bed2": "#09060a"}},
    "sulfur": {"serif": ("Noto Serif", "0,700;0,900;1,700"), "sans": ("Roboto Condensed", "0,400;0,600;0,700;0,800;0,900;1,600"),
               "vars": {"--red": "#e2c534", "--gold": "#f0e2a0", "--paper": "#efe8cf", "--bed1": "#15140b", "--bed2": "#090905"}},
    # "collage" (#732): giải thích cắt dán giấy (giấy xé, hình cắt rời, băng dính, halftone). Nền giấy sáng do casewide.css (.lk-collage) vẽ nên KHÔNG có --bed1/--bed2.
    "collage": {"serif": ("Bitter", "0,700;0,900;1,700"), "sans": ("Archivo", "0,400;0,600;0,700;0,800;0,900;1,600"),
                "vars": {"--red": "#c8321f", "--gold": "#f2c230", "--paper": "#f4eedd"}},
}


def look(name: str | None) -> dict:
    """Look cho data.js (casewide.js đọc C.look) + URL Google Fonts."""
    L = LOOKS[name or "classic"]
    v = dict(L["vars"])
    v["--serif"] = f"'{L['serif'][0]}'"
    v["--sans"] = f"'{L['sans'][0]}'"
    out = {"name": name or "classic", "vars": v}
    for k in ("kw", "kws"):
        if L.get(k):
            out[k] = L[k]
    return out


def fonts_url(name: str | None) -> str:
    L = LOOKS[name or "classic"]
    fam = [f"family={L['sans'][0].replace(' ', '+')}:ital,wght@{L['sans'][1]}",
           f"family={L['serif'][0].replace(' ', '+')}:ital,wght@{L['serif'][1]}",
           "family=JetBrains+Mono:wght@500;700", "family=Noto+Serif+SC:wght@900",
           "family=Itim", "family=IBM+Plex+Mono:wght@400;700"]
    if "Be Vietnam Pro" not in (L["sans"][0], L["serif"][0]):   # theme lab/chart đặt --serif = Be Vietnam Pro ở MỌI look; thiếu thì rơi về Times (19/12/2026)
        fam.append("family=Be+Vietnam+Pro:wght@700;800;900")
    return "https://fonts.googleapis.com/css2?" + "&".join(fam) + "&display=swap"


# ---------------- sổ ----------------
def ledger() -> list[dict]:
    return json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else []


def save_ledger(rows: list[dict]) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


def catalog() -> dict:
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def _chapters(topic: str):
    d = ROOT / "data" / "long" / topic
    spec = json.loads((d / "spec.json").read_text(encoding="utf-8"))
    return spec, [(n, json.loads((d / f"{n}.json").read_text(encoding="utf-8"))) for n in spec["chapters"]]


def _bgm_files(topic: str, chs) -> set[str]:
    picks = _picks(topic)
    out = set()
    for name, ch in chs:
        b = ch.get("bgm") or []
        for k, q in enumerate([b] if isinstance(b, dict) else b):
            f = q.get("file") or picks.get(f"{name}.{k}")
            if f:
                out.add(Path(f).stem)
    return out


def profile(topic: str) -> dict:
    spec, chs = _chapters(topic)
    return {"topic": topic, "channel": spec.get("channel", "CL"), "theme": spec.get("theme") or CHANNEL_THEME.get(spec.get("channel", "CL"), ""), "look": spec.get("look") or "classic",
            "bgm": sorted(_bgm_files(topic, chs))}


def _chans(track: dict) -> tuple:
    """Kênh được dùng bài nhạc: "channel" là một mã ("MIM") hoặc danh sách (["MIM", "CK"]); thiếu = kênh Hình Sự."""
    c = track.get("channel", "CL")
    return tuple(c) if isinstance(c, list) else (c,)


def recent(channel: str, exclude: str, n: int = WINDOW) -> list[dict]:
    rows = [r for r in ledger() if r["channel"] == channel and r["topic"] != exclude]
    return sorted(rows, key=lambda r: r.get("date", ""))[-n:]


def longterm_limits(channel: str, exclude: str) -> tuple[set[str], dict[str, int], int]:
    """Giới hạn cho video đang xét: năm video trước và tỷ lệ sau khi thêm video này."""
    rows = [r for r in ledger() if r["channel"] == channel and r["topic"] != exclude]
    rows.sort(key=lambda r: r.get("date", ""))
    recent_tracks = {t for r in rows[-LONGTERM_WINDOW:] for t in set(r.get("bgm", []))}
    counts = {}
    for row in rows:
        for track in set(row.get("bgm", [])):
            counts[track] = counts.get(track, 0) + 1
    cap = max(1, (LONGTERM_PERCENT * (len(rows) + 1) + 99) // 100)
    return recent_tracks, counts, cap


# ---------------- nhạc nền theo mood ----------------
def _picks_path(topic: str) -> Path:
    return ROOT / "output" / "long" / topic / "bgm_picks.json"


def _picks(topic: str) -> dict:
    p = _picks_path(topic)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _jac(a: set, b: set) -> float:
    return len(a & b) / max(1, len(a | b))


def optimise_picks(slots: list[tuple[str, list[str]]], fixed: set[str], prev: list[set[str]], salt: str = "",
                   rounds: int = 6) -> dict[str, str]:
    """Chọn MỘT bài cho mỗi ô (key, [bài hợp mood]) sao cho bộ nhạc cả video (fixed ∪ bài chọn) có Jaccard LỚN NHẤT với các
    video gần đây (prev) nhỏ nhất (retro 3 mục 9: chọn "ít dùng nhất" từng ô cho MIM #6 trùng 64–70% hai lần, PM phải chọn tay).
    Thứ tự ưu tiên: ít bài lặp trong video -> max Jaccard -> tổng Jaccard -> số lần dùng gần đây -> băm (tất định).
    Tham lam theo ô rồi đổi từng ô tới khi không cải thiện (thư viện nhỏ: 14–20 bài, 5–10 ô -> rất nhanh)."""
    uses = {}
    for p in prev:
        for t in p:
            uses[t] = uses.get(t, 0) + 1
    h = lambda key, t: int(hashlib.md5(f"{salt}|{key}|{t}".encode()).hexdigest()[:8], 16)

    # 15/10/2026: video 20+ chương mà cấm lặp bài -> buộc dùng gần hết thư viện -> trùng 78% với video dài trước (MIM game).
    # Cho mỗi bài dùng tới `cap` ô (1 với video ≤ 8 ô -- như cũ); bộ nhạc nhỏ hơn thì Jaccard với video gần đây thấp hơn.
    cap = max(1, -(-len(slots) // 8))

    def score(ch: dict[str, str]):
        picked = list(ch.values())
        s = fixed | set(picked)
        cnt = {}
        for t in picked:
            cnt[t] = cnt.get(t, 0) + 1
        dup = sum(max(0, n - cap) for n in cnt.values()) + len(set(picked) & fixed)
        js = [_jac(s, p) for p in prev] or [0.0]
        return (dup, round(max(js), 6), round(sum(js), 6), sum(uses.get(t, 0) for t in picked), sum(h(k, t) for k, t in ch.items()))

    choice: dict[str, str] = {}
    for key, cands in slots:
        choice[key] = min(cands, key=lambda t: score({**choice, key: t}))
    for _ in range(rounds):
        better = False
        for key, cands in slots:
            cur = score(choice)
            best = min(cands, key=lambda t: score({**choice, key: t}))
            if score({**choice, key: best}) < cur:
                choice[key], better = best, True
        if not better:
            break
    return choice


# Mood đã chọn không còn bài dùng được (thiếu file, luật lặp, trần số lần) -> thử lần lượt các mood gần nhất, có WARNING.
# 30/11/2026: c13 hỏng bước html vì "ch04 (mood epic) không có bài". Chỉ áp dụng khi mood gốc có 0 bài; bgm_picks.json vẫn là nguồn chính.
MOOD_FALLBACK = {
    "epic": ("tense", "mystery", "dark", "curious"),
    "tense": ("dark", "mystery", "epic", "curious"),
    "dark": ("tense", "mystery", "sad", "quiet"),
    "mystery": ("dark", "curious", "tense", "quiet"),
    "curious": ("mystery", "calm", "warm", "upbeat"),
    "calm": ("quiet", "warm", "curious", "sad"),
    "quiet": ("calm", "sad", "warm", "mystery"),
    "warm": ("calm", "upbeat", "curious", "quiet"),
    "sad": ("quiet", "calm", "dark", "warm"),
    "upbeat": ("warm", "curious", "epic", "calm"),
}
MOOD_FALLBACK_DEFAULT = ("mystery", "curious", "calm")


# ---------------- nhạc tự tạo (opt-in) ----------------
# Bật: spec "bgm_source": "gen" (mọi ô bgm có mood không có file/pick), hoặc ghi tay trong bgm_picks.json "gen:<mood>:<seed>".
# File sinh bằng motion/bgm/gen.py vào output/music/gen_<mood>_<băm>.wav (cache); mỗi seed là một "bài" riêng với audit.
GEN_PREFIX = "gen_"
GEN_MOOD = {"tense": "dark_tension", "dark": "dark_tension", "epic": "epic_reveal", "mystery": "investigative", "curious": "wonder",
            "calm": "melancholy", "quiet": "melancholy", "sad": "melancholy", "warm": "warm", "upbeat": "warm"}
GEN_SECONDS = 420     # đủ cho chương dài; chương ngắn hơn chỉ dùng đoạn đầu


def is_generated(file: str) -> bool:
    return Path(file).name.startswith(GEN_PREFIX)


def gen_track(mood: str, seed: str, seconds: float | None = None) -> str:
    """Sinh (nếu chưa có) và trả tên file nhạc tự tạo trong LIB. mood: mood gen hoặc mood chương (tense, mystery...).
    Có thư viện mẫu -> phối khí nhạc cụ thật (tên file mang băm 'orch'); không có -> engine tổng hợp cũ (tên file như bản đầu)."""
    from bgm import gen
    if seconds is None:
        seconds = GEN_SECONDS      # đọc lúc gọi (không buộc lúc import) để test đổi được
    gm = mood if mood in gen.MOODS else GEN_MOOD.get(mood, "investigative")
    eng = gen.engine_for()
    if eng == "synth" and gm == "epic_reveal":
        gm = "dark_tension"
    key = f"{gm}|{seed}" + ("|orch" if eng == "orch" else "")
    name = f"{GEN_PREFIX}{gm}_{hashlib.md5(key.encode()).hexdigest()[:8]}.wav"
    dst = LIB / name
    if not dst.exists():
        _gen_write(dst, gm, seed, seconds, eng)
    return name


def _gen_write(dst: Path, gm: str, seed: str, seconds: float, eng: str) -> None:
    from bgm import gen
    LIB.mkdir(parents=True, exist_ok=True)
    print(f"  nhạc tự tạo: {gm} seed '{seed}' ({seconds:.0f}s, {eng}) -> {dst.name}", flush=True)
    gen.write_wav(dst, gen.generate(gm, seconds, seed, engine="orch" if eng == "orch" else "synth"))
    dst.with_suffix(".gen.json").write_text(json.dumps({"mood": gm, "seed": seed, "engine": eng, "seconds": seconds}), encoding="utf-8")


def ensure_gen_length(file: str, bgm_dir: Path, need: float) -> None:
    """Chương dài hơn file đã sinh thì sinh lại ĐÚNG độ dài cần (cùng mood/seed/engine), ghi đè LIB và bản trong thư mục video.
    Làm tròn lên bội 60 s để nhiều chương cùng bài không sinh lại liên tục."""
    import soundfile as sf
    src = LIB / file
    meta_p = src.with_suffix(".gen.json")
    if not (src.exists() and meta_p.exists()):
        return
    if sf.info(str(src)).duration >= need:
        if not (bgm_dir / file).exists() or sf.info(str(bgm_dir / file)).duration < need:
            shutil.copy2(src, bgm_dir / file)
        return
    m = json.loads(meta_p.read_text(encoding="utf-8"))
    secs = math.ceil(need / 60.0) * 60.0
    _gen_write(src, m["mood"], m["seed"], secs, m["engine"])
    bgm_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, bgm_dir / file)


def _gen_pick(val: str) -> str | None:
    """"gen:<mood>:<seed>" -> tên file đã sinh; giá trị khác -> None."""
    if not isinstance(val, str) or not val.startswith("gen:"):
        return None
    _, mood, seed = (val.split(":", 2) + ["", ""])[:3]
    return gen_track(mood, seed or "0")


def resolve_bgm(topic: str, spec: dict, chs, od: Path) -> None:
    """Điền "file" cho mọi đoạn bgm chỉ có "mood". Tất định + cache: chọn một lần, render lại vẫn giữ.
    bgm_picks.json là NGUỒN CHÍNH: ô đã có trong đó (chọn tay hoặc chọn trước) không bao giờ đổi -> video đã dựng giữ đúng nhạc.
    Ô còn thiếu được chọn CÙNG LÚC bằng optimise_picks (tối thiểu Jaccard lớn nhất với WINDOW video gần nhất của kênh)."""
    picks, cat = _picks(topic), None
    gen_changed = False
    me = spec.get("channel", "CL")       # bài không gắn kênh = của kênh Hình Sự (Grok: lỗ hổng ở danh mục)
    prev = [set(r["bgm"]) for r in recent(me, topic, WINDOW)]
    recent_tracks, counts, cap = longterm_limits(me, topic)
    in_video = {Path(q["file"]).stem for _, ch in chs for q in _items(ch) if q.get("file")}
    slots = []
    for name, ch in chs:
        for k, q in enumerate(_items(ch)):
            if q.get("file") or not q.get("mood"):
                continue
            key = f"{name}.{k}"
            if spec.get("bgm_source") == "score" and key not in picks:
                # "nhạc theo kịch bản": file sinh riêng từng ô lúc html (bgm/score.py), chưa sinh ở đây; không ghi picks
                from bgm import gen, score
                q["file"] = score.score_name(GEN_MOOD.get(q["mood"], q["mood"]) if q["mood"] not in gen.MOODS else q["mood"], topic, name, k)
                continue
            g = _gen_pick(picks.get(key)) if key in picks else (
                gen_track(q["mood"], f"{topic}:{GEN_MOOD.get(q['mood'], q['mood'])}") if spec.get("bgm_source") == "gen" else None)
            if g:
                picks[key] = g
                gen_changed = True
            if key in picks:
                in_video.add(Path(picks[key]).stem)
                continue
            if cat is None:
                try:
                    cat = catalog()
                except (OSError, ValueError):      # máy dựng không có thư viện/catalog: coi như hết bài -> soạn nhạc
                    cat = {"tracks": {}}
            usable = lambda mood: [Path(m["file"]).stem for t, m in cat["tracks"].items() if mood in m["mood"] and me in _chans(m)
                                   and (LIB / m["file"]).exists() and Path(m["file"]).stem not in recent_tracks
                                   and counts.get(Path(m["file"]).stem, 0) + 1 <= cap]
            cands = usable(q["mood"])
            if not cands:
                for alt in MOOD_FALLBACK.get(q["mood"], MOOD_FALLBACK_DEFAULT):
                    cands = usable(alt) if alt != q["mood"] else []
                    if cands:
                        print(f"  ! WARNING variety: {name} mood '{q['mood']}' không còn bài dùng được cho {me}; "
                              f"dùng mood gần nhất '{alt}' (đổi bằng bgm_picks.json nếu không hợp)", flush=True)
                        break
            if not cands:
                # Hết bài hợp lệ: tự soạn nhạc (gen.py), seed tất định theo chủ đề + ô -> chạy lại giữ nguyên, video khác bài khác.
                try:
                    picks[key] = gen_track(q["mood"], f"{topic}:{key}")
                except Exception as e:      # noqa: BLE001  (thiếu numpy/engine: giữ hành vi cũ, chỉ cảnh báo)
                    print(f"  ! WARNING variety: không còn bài hợp lệ mood '{q['mood']}' cho {me} ({name}) và không soạn được nhạc ({e}); "
                          "kiểm tra file, luật lặp hoặc chọn tay bgm_picks.json", flush=True)
                    continue
                gen_changed = True
                in_video.add(Path(picks[key]).stem)
                print(f"  variety: {name} ({key}) hết bài hợp lệ mood '{q['mood']}' cho {me}: soạn nhạc mới {picks[key]}", flush=True)
                continue
            slots.append((key, sorted(set(cands))))
    changed = bool(slots) or gen_changed
    if slots:
        by_stem = {Path(m["file"]).stem: m["file"] for m in cat["tracks"].values()}
        got = optimise_picks(slots, in_video, prev, salt=topic)
        for key, stem in got.items():
            picks[key] = by_stem[stem]
        s = in_video | set(got.values())
        worst = max((_jac(s, p) for p in prev), default=0.0)
        if worst > MAX_BGM_OVERLAP:
            print(f"  ! WARNING variety: thư viện {me} không đủ bài — bộ nhạc tốt nhất vẫn trùng {worst:.0%} với video gần đây "
                  f"(ngưỡng {MAX_BGM_OVERLAP:.0%}); thêm bài vào music_catalog.json hoặc chọn tay bgm_picks.json", flush=True)
    for name, ch in chs:
        for k, q in enumerate(_items(ch)):
            if q.get("file") or not q.get("mood"):
                continue
            key = f"{name}.{k}"
            if key not in picks:
                continue
            q["file"] = picks[key]
            dst = od / "bgm" / q["file"]
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(LIB / q["file"], dst)
    if changed:
        _picks_path(topic).write_text(json.dumps(picks, indent=1), encoding="utf-8")


def _items(ch: dict) -> list[dict]:
    b = ch.get("bgm") or []
    return [b] if isinstance(b, dict) else b


# ---------------- kiểm tra ----------------
def audit_split(topic: str) -> tuple[list[str], set[str], list[str]]:
    """(vấn đề nhạc, bài nhạc bị nêu, vấn đề khác như look). Chỉ nhạc mới tự chọn lại được."""
    me = profile(topic)
    music, tracks, other = [], set(), []
    prev = recent(me["channel"], topic)
    recent_tracks, counts, cap = longterm_limits(me["channel"], topic)
    for track in sorted(set(me["bgm"])):
        if track in recent_tracks:
            music.append(f"nhạc '{track}' đã có trong 5 Long gần nhất của kênh")
            tracks.add(track)
        if counts.get(track, 0) + 1 > cap:
            music.append(f"nhạc '{track}' vượt giới hạn 15%: {counts[track] + 1} video, tối đa {cap}")
            tracks.add(track)
    for r in prev:
        a, b = set(me["bgm"]), set(r["bgm"])
        j = len(a & b) / max(1, len(a | b))
        if j > MAX_BGM_OVERLAP:
            music.append(f"nhạc nền trùng {j:.0%} với '{r['topic']}' ({len(a & b)}/{len(a | b)} bài) — ngưỡng {MAX_BGM_OVERLAP:.0%}")
            tracks |= a & b
    if prev and prev[-1]["look"] == me["look"] and me.get("theme") not in ("lab", "chart"):   # lab (MIM) / chart (CK): diện mạo kênh cố định -- khác nhau bằng nội dung, không bằng look
        other.append(f"look '{me['look']}' giống video ngay trước ('{prev[-1]['topic']}') — đổi \"look\" trong spec (gợi ý: {next_look(me['channel'], topic)})")
    return music, tracks, other


def audit(topic: str) -> list[str]:
    music, _, other = audit_split(topic)
    return music + other


def repick_bgm(topic: str, spec: dict, chs, od: Path, tracks: set[str]) -> tuple[list[tuple[str, str, str]], list[str]]:
    """Bỏ các ô bgm_picks có bài trong `tracks`, chọn lại bằng resolve_bgm (bài mới theo đúng luật gần đây/15%).
    Trả (đổi [(ô, bài cũ, bài mới)], ô không còn bài để chọn). Ô cạn bài giữ nguyên bài cũ để audit tiếp tục báo."""
    picks = _picks(topic)
    old = {k: v for k, v in picks.items() if Path(v).stem in tracks and not _gen_pick(v)}
    if not old:
        return [], []
    for k in old:
        picks.pop(k)
    _picks_path(topic).write_text(json.dumps(picks, indent=1), encoding="utf-8")
    resolve_bgm(topic, spec, chs, od)
    now = _picks(topic)
    changes, stuck = [], []
    for k, v in old.items():
        if k in now and Path(now[k]).stem != Path(v).stem:
            changes.append((k, v, now[k]))
        else:
            now[k] = v
            stuck.append(k)
    _picks_path(topic).write_text(json.dumps(now, indent=1), encoding="utf-8")
    return changes, stuck


# Look chỉ chọn tay trong spec, không vào gợi ý tự động: chủ kênh 11/12/2026 dặn dùng collage có chủ đích
# (cảnh/chủ đề hợp), không dùng đại trà kẻo trùng lặp nhàm chán.
HAND_PICKED_LOOKS = {"collage"}


def next_look(channel: str = "CL", exclude: str = "") -> str:
    rows = [r for r in ledger() if r["channel"] == channel and r["topic"] != exclude]
    last = {}
    for i, r in enumerate(sorted(rows, key=lambda r: r.get("date", ""))):
        last[r["look"]] = i
    return min((k for k in LOOKS if k not in HAND_PICKED_LOOKS), key=lambda k: (last.get(k, -1), k))


def record(topic: str, when: str | None = None) -> dict:
    old = next((r for r in ledger() if r["topic"] == topic), None)
    row = keep_feedback({**profile(topic), "date": when or date.today().isoformat()}, old)
    rows = [r for r in ledger() if r["topic"] != topic] + [row]
    save_ledger(rows)
    return row


def keep_feedback(fresh: dict, old: dict | None) -> dict:
    """record() ghi lại look/nhạc/ngày, và giữ số giữ chân đã chốt."""
    row = dict(fresh)
    if old:
        for k in FEEDBACK_FIELDS:
            if k in old:
                row[k] = old[k]
    return row


def feedback_ready(published: datetime, now: datetime) -> bool:
    """Đủ 7 ngày phát sóng cộng 2 ngày Analytics trễ thì cửa sổ số liệu đã khép."""
    return now - published >= timedelta(days=WINDOW_DAYS + LAG_DAYS)


def feedback_window(published: datetime) -> tuple[str, str]:
    """startDate, endDate (UTC) của 7 ngày đầu. Lùi 1 ngày để khỏi cắt mất giờ Thái Bình Dương."""
    d = published.date()
    return (d - timedelta(days=1)).isoformat(), (d + timedelta(days=WINDOW_DAYS)).isoformat()


def minute_retention(curve, dur: float, sec: float):
    """% người xem còn lại ở giây `sec`. None nếu chưa có đường giữ chân hoặc không có độ dài."""
    if not curve or not dur:
        return None
    hit = min(curve, key=lambda c: abs(float(c["elapsedVideoTimeRatio"]) * dur - sec))
    return round(float(hit["audienceWatchRatio"]) * 100, 1)


def suggested_share(sources):
    """% view từ RELATED_VIDEO. 0 nếu có view mà không có đề xuất. None nếu chưa có số."""
    if not sources:
        return None
    total = sum(int(s["views"]) for s in sources)
    if not total:
        return None
    related = next((int(s["views"]) for s in sources if s["insightTrafficSourceType"] == "RELATED_VIDEO"), 0)
    return round(related / total * 100, 1)


def stamp_feedback(rows: list[dict], topic: str, *, ret1: float, suggested: float, age_days: float, today: str):
    """Ghi một lần số 7 ngày vào dòng `topic`. Không đè số đã có. Không tạo dòng mới.

    Video trước = dòng cùng kênh có ngày sổ sớm hơn. Chênh chỉ có khi video đó đã có số.
    Trả (danh sách mới, dòng đã ghi hoặc None).
    """
    idx = next((i for i, r in enumerate(rows) if r["topic"] == topic), None)
    if idx is None or rows[idx].get("ret1") is not None:
        return rows, None
    row = rows[idx]
    prevs = [r for r in rows if r.get("channel") == row.get("channel") and r["topic"] != topic and r.get("date", "") < row.get("date", "")]
    prev = max(prevs, key=lambda r: r.get("date", "")) if prevs else None
    patch = {"ret1": ret1, "suggested": suggested, "feedback_on": today, "feedback_age_days": age_days}
    if prev is not None and prev.get("ret1") is not None:
        patch["ret1_vs_prev"] = round(ret1 - prev["ret1"], 1)
    if prev is not None and prev.get("suggested") is not None:
        patch["suggested_vs_prev"] = round(suggested - prev["suggested"], 1)
    updated = dict(row)
    updated.update(patch)
    out = list(rows)
    out[idx] = updated
    return out, updated


def main():
    cmd, *rest = sys.argv[1:] or ["help"]
    if cmd == "audit":
        p = audit(rest[0])
        print(json.dumps(profile(rest[0]), ensure_ascii=False))
        for x in p:
            print("  !", x)
        print("OK: đủ khác các video gần đây" if not p else f"{len(p)} vấn đề")
        sys.exit(1 if p else 0)
    elif cmd == "record":
        print(record(rest[0], rest[1] if len(rest) > 1 else None))
    elif cmd == "next-look":
        print(next_look(rest[0] if rest else "CL"))
    elif cmd == "library":
        cat, uses = catalog(), {}
        for r in ledger():
            for f in r["bgm"]:
                uses[f] = uses.get(f, 0) + 1
        for t, m in sorted(cat["tracks"].items(), key=lambda x: uses.get(x[0], 0)):
            have = "✓" if (LIB / m["file"]).exists() else "thiếu"
            print(f"{uses.get(t, 0):3d} lần  {have:5s} {t:28s} {','.join(m['mood'])}")
        for channel in sorted({c for m in cat["tracks"].values() for c in _chans(m)}):
            available = [m for m in cat["tracks"].values() if channel in _chans(m) and (LIB / m["file"]).is_file()]
            authors = sorted({m.get("author", "không rõ") for m in available})
            print(f"Kênh {channel}: {len(available)} bài có file, {len(authors)} tác giả: {', '.join(authors)}")
            for author in authors:
                print(f"  {author}: {sum(m.get('author', 'không rõ') == author for m in available)} bài")
        missing = [m['file'] for m in cat['tracks'].values() if not (LIB / m['file']).is_file()]
        print(f"Thiếu file: {len(missing)}" + (f" — {', '.join(missing)}" if missing else ""))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
