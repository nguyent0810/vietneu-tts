"""Nhập 65 SFX đã tải từ YouTube Audio Library (chủ kênh duyệt 08/12/2026) vào thư viện chung.

    python motion/sfxlib/ytal_import.py --manifest <manifest.jsonl> --src <thư mục mp3> [--out <sfx_lib>]

- Chỉ nhận file tiền tố `20261208-`; trùng sha256 nguồn hoặc trùng (tiêu đề, độ dài) bị loại (Chrome có thể lưu bản sao).
- Định dạng đích: WAV 16-bit 48 kHz stereo. Lý do: mọi pipeline (numpy/soundfile/ffmpeg/HyperFrames) đọc thẳng, không giải mã
  lại mp3 hai lần (nguồn đã là mp3, thêm một vòng lossy sẽ tích lỗi), sha256 ổn định; cả thư viện ~0,3 GB, chấp nhận được.
- Cắt lặng đầu/đuôi (-60 dB). Bed (>60 s hoặc cờ LOOP_BEDS): chuẩn hoá -30 LUFS tích hợp (chỉ đổi gain, giữ động),
  ghi chú lặp crossfade. Hit: chuẩn hoá đỉnh -6 dBFS, fade 5 ms hai đầu.
- Ghi catalog_ytal.json (KHÔNG chứa âm thanh). File âm thanh nằm trong output/ (gitignored), không bao giờ commit.
Chạy ffmpeg tuần tự, -threads 2.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sfxlib import lookup  # noqa: E402

PREFIX = "20261208-"
BED_LUFS, HIT_PEAK_DB, BED_MAX_PEAK_DB = -30.0, -6.0, -3.0
LOOP_XFADE = 1.5
SOURCE = "YouTube Audio Library"
# Bed ngắn hơn 60 s nhưng là nền lặp được
LOOP_BEDS = {"Rain Water Dripping Fast Hard", "Rain Water Dripping Fast", "Soft Wind", "Stream Rapids"}

# (regex trên tiêu đề, tag en, tag vi). Các luật cùng khớp thì hợp tag.
TAGS = [
    (r"Rain", ["rain", "water", "weather", "drip"], ["mưa", "nước", "giọt nước", "thời tiết"]),
    (r"Thunder", ["thunder", "storm", "weather"], ["sấm", "sét", "bão", "giông"]),
    (r"Bell", ["bell", "chime"], ["chuông", "hồi chuông"]),
    (r"Ship Bell", ["ship", "harbor", "sea"], ["tàu", "bến cảng", "biển"]),
    (r"Crowd Talking", ["crowd", "talking", "voices", "street"], ["đám đông", "người nói", "phố", "ồn ào"]),
    (r"Marketplace", ["marketplace", "market", "crowd", "outdoor", "ambience"], ["chợ", "phiên chợ", "đám đông", "ngoài trời"]),
    (r"Crickets", ["crickets", "night", "traffic", "ambience"], ["dế", "đêm", "khuya", "xe cộ", "thành phố"]),
    (r"Horse|Carriage", ["horse", "carriage", "hooves", "old"], ["ngựa", "xe ngựa", "vó ngựa", "cổ"]),
    (r"Footsteps", ["footsteps", "walking"], ["bước chân", "đi bộ"]),
    (r"Footsteps On Wood|Footsteps solid wood", ["wood", "floor"], ["gỗ", "sàn gỗ"]),
    (r"Footsteps concrete", ["concrete"], ["bê tông", "hành lang"]),
    (r"Door|Push Bar", ["door"], ["cửa"]),
    (r"Door Close|Rattle", ["door", "close", "rattle"], ["đóng cửa", "lắc cửa"]),
    (r"Slam", ["slam", "impact"], ["đập", "sập cửa"]),
    (r"Telephone|Phone", ["phone", "ring", "telephone"], ["điện thoại", "chuông điện thoại", "reo"]),
    (r"Siren", ["siren", "police", "emergency"], ["còi", "còi hú", "cảnh sát", "khẩn cấp"]),
    (r"Key In Lock|Deadbolt", ["lock", "key", "deadbolt"], ["khóa", "chìa khóa", "ổ khóa", "chốt cửa"]),
    (r"Newspaper|Paper", ["paper", "newspaper", "pages"], ["giấy", "tờ báo", "lật trang", "báo"]),
    (r"Explosion", ["explosion", "bomb", "blast"], ["nổ", "vụ nổ", "bom"]),
    (r"Gunfire", ["gunfire", "gun", "shots", "war"], ["súng", "tiếng súng", "nổ súng", "chiến tranh"]),
    (r"Plane", ["plane", "aircraft", "propeller"], ["máy bay", "cánh quạt"]),
    (r"Rocket", ["rocket", "airplane", "fire"], ["tên lửa", "máy bay"]),
    (r"Radio Static|Emergency Radio", ["radio", "static", "transmission"], ["radio", "đài", "nhiễu sóng", "điện đài"]),
    (r"Radio Alert|Beeper", ["alert", "alarm", "beep"], ["báo động", "cảnh báo", "bíp"]),
    (r"Crowd Yelling|Battle Crowd", ["crowd", "battle", "yelling", "war"], ["đám đông", "la hét", "trận đánh", "chiến trường"]),
    (r"Beeps|Computer", ["computer", "beeps", "tech", "machine"], ["máy tính", "bíp", "công nghệ"]),
    (r"Alarm Clock", ["alarm", "clock", "wake"], ["báo thức", "đồng hồ"]),
    (r"Typing|Keyboard", ["typing", "keyboard", "office"], ["gõ phím", "bàn phím", "đánh máy", "văn phòng"]),
    (r"Coins", ["coins", "money"], ["tiền xu", "đồng xu", "tiền"]),
    (r"Wind", ["wind", "weather", "ambience"], ["gió", "thời tiết"]),
    (r"Desert", ["desert", "howling", "empty"], ["sa mạc", "hoang vắng", "gió hú"]),
    (r"Creaks", ["creaks", "wood", "old"], ["cót két", "gỗ", "nhà cổ"]),
    (r"Stream|Rapids", ["stream", "river", "water", "nature"], ["suối", "dòng suối", "sông", "nước", "thiên nhiên"]),
    (r"Songbirds", ["birds", "songbirds", "morning", "nature"], ["chim", "chim hót", "buổi sáng", "thiên nhiên"]),
    (r"Crows", ["crows", "ominous"], ["quạ", "điềm gở"]),
    (r"Woodblock", ["woodblock", "knock", "temple"], ["mõ", "gõ mõ", "chùa"]),
    (r"Wind Chimes", ["chimes", "shells", "spiritual"], ["chuông gió", "vỏ sò", "tâm linh"]),
    (r"Waves", ["waves", "sea", "beach", "ocean"], ["sóng", "biển", "bờ biển", "sóng vỗ"]),
    (r"Thunder Crack", ["crack", "hit"], ["nổ vang", "sét đánh"]),
    (r"Clock Ticking", ["clock", "ticking", "tension", "time"], ["đồng hồ", "tích tắc", "căng thẳng", "thời gian"]),
    (r"Whoosh", ["whoosh", "swing", "transition"], ["vút", "vung", "chuyển cảnh"]),
    (r"Crash Impact", ["impact", "crash", "sweetener", "hit"], ["va đập", "cú đập", "nhấn"]),
    (r"Smashing Car Window", ["glass", "smash", "car", "crash"], ["vỡ kính", "cửa kính xe", "đập vỡ"]),
]


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def parse_dur(s: str) -> int:
    p = [int(x) for x in s.split(":")]
    return p[0] * 60 + p[1] if len(p) == 2 else p[0] * 3600 + p[1] * 60 + p[2]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def ff(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-threads", "2", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


def decode_trim(src: Path, dst: Path) -> None:
    """Cắt lặng đầu/đuôi; nếu ngưỡng nuốt hết (file rất nhỏ tiếng) thì hạ ngưỡng, cuối cùng giữ nguyên."""
    for thr in ("-60dB", "-75dB", "-90dB", None):
        sil = f"silenceremove=start_periods=1:start_threshold={thr}:start_silence=0.03" if thr else "anull"
        r = ff(["-y", "-i", str(src), "-af", f"{sil},areverse,{sil},areverse,aresample=48000", "-ac", "2", "-c:a", "pcm_f32le", str(dst)])
        if r.returncode:
            raise RuntimeError(f"ffmpeg lỗi {src.name}: {r.stderr[-300:]}")
        if dst.stat().st_size > 4096 + 8 * 4800:      # >= ~0,05 s âm thanh
            return
    raise RuntimeError(f"{src.name}: rỗng sau khi giải mã")


def lufs(p: Path) -> float:
    r = ff(["-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"])
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(m[-1]) if m else float("-inf")


def tags_for(title: str) -> tuple[list[str], list[str]]:
    en, vi = [], []
    for pat, e, v in TAGS:
        if re.search(pat, title, re.I):
            en += [x for x in e if x not in en]
            vi += [x for x in v if x not in vi]
    if not en:
        raise SystemExit(f"thiếu tag cho '{title}' — thêm vào TAGS")
    return en, vi


def process(src: Path, dst: Path, kind: str) -> dict:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "t.wav"
        decode_trim(src, tmp)
        x, sr = sf.read(str(tmp), dtype="float32", always_2d=True)
        assert sr == 48000 and x.shape[1] == 2
        if kind == "bed":
            pk = 20 * np.log10(max(1e-9, np.abs(x).max()))
            pre = -20.0 - pk                         # đo trên bản đã nâng đỉnh về -20 dBFS (file rất nhỏ tiếng nằm dưới cổng -70 LUFS của ebur128)
            mt = Path(td) / "m.wav"
            sf.write(str(mt), np.clip(x * (10 ** (pre / 20)), -1, 1), 48000, subtype="FLOAT")
            g = BED_LUFS - (lufs(mt) - pre)
            g = min(g, BED_MAX_PEAK_DB - pk)          # không để đỉnh vượt -3 dBFS (hiếm)
        else:
            pk = 20 * np.log10(max(1e-9, np.abs(x).max()))
            g = HIT_PEAK_DB - pk
        y = x * (10 ** (g / 20))
        f = min(int(0.005 * 48000), len(y) // 4)
        if f:
            ramp = np.linspace(0, 1, f)[:, None]
            y[:f] *= ramp
            y[-f:] *= ramp[::-1]
        dst.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(dst), y, 48000, subtype="PCM_16")
        out_peak = float(20 * np.log10(max(1e-9, np.abs(y).max())))
        out_lufs = lufs(dst)
    return {"duration": round(len(y) / 48000, 2), "loudness_lufs": round(out_lufs, 1), "peak_db": round(out_peak, 1)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--src", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=lookup.lib_dir())
    ap.add_argument("--catalog", type=Path, default=lookup.CATALOG)
    a = ap.parse_args()

    rows = [json.loads(l) for l in a.manifest.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [r for r in rows if r["file"].startswith(PREFIX) and (a.src / r["file"]).is_file()]
    seen_sha, seen_td, uniq, dropped = set(), set(), [], []
    for r in sorted(rows, key=lambda r: r["file"]):
        h = sha256_file(a.src / r["file"])
        k = (r["title"].lower(), r["duration"])
        if h in seen_sha or k in seen_td:
            dropped.append(r["file"]); continue
        seen_sha.add(h); seen_td.add(k); uniq.append(r)
    count: dict[str, int] = {}
    for r in uniq:
        count[slug(r["title"])] = count.get(slug(r["title"]), 0) + 1
    nth: dict[str, int] = {}
    items = []
    for r in uniq:
        s = slug(r["title"])
        nth[s] = nth.get(s, 0) + 1
        iid = f"ytal-{s}" + (f"-{nth[s]}" if count[s] > 1 else "")
        dur = parse_dur(r["duration"])
        kind = "bed" if dur > 60 or r["title"] in LOOP_BEDS else "hit"
        en, vi = tags_for(r["title"])
        rel = f"ytal/{iid}.wav"
        info = process(a.src / r["file"], a.out / rel, kind)
        e = {"id": iid, "title": r["title"], "group": r["group"], "group_name": lookup.GROUPS[r["group"]], "category_src": r["category"],
             "kind": kind, "tags_en": en, "tags_vi": vi, **info, "bed": kind == "bed",
             "file": rel, "remote_path": "sfx/ytal/" + iid + ".wav", "sha256": sha256_file(a.out / rel), "bytes": (a.out / rel).stat().st_size,
             "source": SOURCE, "license": r["license"], "attribution_required": "no attribution" not in r["license"].lower()}
        if kind == "bed":
            e["loop_note"] = f"lặp bằng lookup.loop_fill(audio, giây, xfade={LOOP_XFADE}): đuôi trộn vào đầu, crossfade đều công suất"
        items.append(e)
        print(iid, kind, info)
    cat = {"version": 1, "source": SOURCE, "format": "wav pcm16 48000 Hz stereo", "lib_subdir": "ytal",
           "normalization": {"bed_lufs": BED_LUFS, "hit_peak_db": HIT_PEAK_DB},
           "note": "Không có file âm thanh trong repo (giấy phép không cho phát tán công khai). File nằm trên Drive riêng (remote_path, kéo bằng motion/sfxlib/remote.py pull). Xem motion/sfxlib/README.md.",
           "items": items}
    a.catalog.write_text(json.dumps(cat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    by: dict[int, int] = {}
    for e in items:
        by[e["group"]] = by.get(e["group"], 0) + 1
    print("tổng", len(items), "loại trùng", len(dropped), "theo nhóm", dict(sorted(by.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
