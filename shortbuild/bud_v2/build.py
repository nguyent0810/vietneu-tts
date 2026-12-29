"""Builder Short BUD v2: spec JSON -> TTS -> lịch cảnh/phụ đề -> HyperFrames -> trộn âm -> cổng QA -> plan + packaging.

    .venv/bin/python -m shortbuild.bud_v2 build SPEC.json [--out-root DIR] [--work DIR] [--html-only] [--keep]
    .venv/bin/python -m shortbuild.bud_v2 check SPEC.json          # chỉ kiểm spec (không TTS)
    .venv/bin/python -m shortbuild.bud_v2 qa SPEC.json MP4 [--work DIR]   # chạy lại các cổng trên mp4 đã có

Mặc định ghi như builder cũ: output/cl_staging/bud/{out/<id>.mp4, out/<id>.render.json, plan_<batch_id>.json,
packaging/<id>.json, qa/<id>/qa_sheet.jpg}. CHỈ KHI ĐẠT ĐỦ CỔNG (qa.py: a–f) mới ghi out/ + plan + packaging + content_sha1
(upload_bud không đọc cổng QA, nên video trượt không được nằm ở out/); trượt thì mp4 nằm ở qa/<id>/<id>.mp4.
Row đã duyệt/khoá (frozen_plan) mà nội dung spec khác -> dừng TRƯỚC khi TTS/render, không ghi đè gì.

Đường dẫn tương đối trong spec (ảnh, clip, nhạc) tính theo thư mục spec rồi theo gốc repo của code đang chạy
(xem spec.py); chạy từ worktree thì dùng đường dẫn tuyệt đối tới repo chính.

Exit 0 = đạt mọi cổng; 2 = spec/nhạc sai; 3 = cổng QA/phụ đề lỗi; 4 = thiếu đĩa; 5 = row đã khoá bị đổi nội dung.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from . import audio as A
from . import captions as C
from . import compose as K
from . import qa as Q
from . import spec as S
from . import timing as T

VOICE_DELAY = 0.08      # giọng vào gần như ngay; phụ đề câu mở hiện từ khung 0
TAIL_S = 0.6            # sau từ cuối giữ thẻ kết thêm
GAPS = (0.28, 0.32)     # khe sau câu 1 / các câu sau (đối thủ hAhW: 18 khe ≥0,3 s trong 42 s)
MIN_FREE_GB = 1.5
TRASH = Path.home() / ".Trash" / "vieneu_tu_don" / "bud_v2"
HF_VERSION = "hyperframes@0.8.75"


def rel(p) -> str:
    """Đường dẫn tương đối gốc repo nếu nằm trong repo (plan/render.json đọc được ở máy khác), không thì tuyệt đối."""
    try:
        return str(Path(p).resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def venv_python() -> str:
    p = ROOT / ".venv" / "bin" / "python"
    return str(p) if p.exists() else sys.executable


def to_trash(p: Path) -> None:
    if p.exists():
        TRASH.mkdir(parents=True, exist_ok=True)
        shutil.move(str(p), str(TRASH / f"{p.name}.{int(time.time() * 1000)}"))


def free_gb(path: Path = Path("/")) -> float:
    return shutil.disk_usage(path).free / 1e9


# ---------------------------------------------------------------- TTS
def tts_cache_key(text: str, voice: str) -> str:
    """Khoá cache TTS: lời + giọng (đổi giọng thì đọc lại)."""
    return hashlib.sha1(f"{voice}\n{text}".encode()).hexdigest()


def sfx_seed(rid: str) -> int:
    """Seed tiếng động tất định theo TOÀN BỘ id (id cùng tiền tố không ra cùng tiếng)."""
    return int.from_bytes(hashlib.sha1(rid.encode("utf-8")).digest()[:4], "big")


def tts(spec: dict, work: Path) -> tuple[Path, list[dict]]:
    """TTS từng câu (giọng kênh, cache theo lời), nối lại với khe GAPS. Trả (wav, segments)."""
    import soundfile as sf

    import hf_batch_render as HBR
    rid = spec["id"]
    lines = [T.plain(x) for x in spec["script"]]
    txt, raw, key_file = work / f"{rid}.txt", work / f"{rid}_tts.wav", work / f"{rid}_tts.key"
    man = raw.with_suffix(".json")
    text = "\n".join(lines) + "\n"
    voice = spec.get("voice") or HBR.voice_for(spec.get("series", "bud"))
    key = tts_cache_key(text, voice)
    cached = raw.exists() and man.exists() and key_file.exists() and key_file.read_text(encoding="utf-8").strip() == key
    if not cached:
        key_file.unlink(missing_ok=True)
        txt.write_text(text, encoding="utf-8")
        ok = False
        for attempt in range(1, HBR.MAX_TTS_ATTEMPTS + 1):
            for stale in (raw, man):        # không để wav/manifest của lời cũ lọt qua khi TTS lỗi
                stale.unlink(missing_ok=True)
            proc = subprocess.run([venv_python(), str(ROOT / "_short_tts_render.py"), "--text-file", str(txt), "--voice", voice,
                                   "--mode", "standard", "--device", "mps", "--output-wav", str(raw)],
                                  cwd=ROOT, capture_output=True, text=True, check=False)
            if proc.returncode == 0 and raw.is_file() and man.is_file() and not HBR.runaway_segments(man, lines):
                ok = True
                break
            print(f"  TTS lỗi/đọc lồng lần {attempt} (exit {proc.returncode}): {proc.stderr[-200:]}", file=sys.stderr)
        if not ok:
            raise RuntimeError(f"TTS hỏng {rid}")
        key_file.write_text(key + "\n", encoding="utf-8")
    man = json.loads(raw.with_suffix(".json").read_text(encoding="utf-8"))
    if len(man["segments"]) != len(lines):
        raise RuntimeError(f"TTS ra {len(man['segments'])} đoạn, kịch bản {len(lines)} câu")
    a, sr = sf.read(raw, dtype="float32")
    gaps = tuple(spec.get("audio", {}).get("gaps") or GAPS)
    y, segs = T.stitch(a, sr, man["segments"], gaps)
    out = work / f"{rid}_voice.wav"
    sf.write(out, y, sr)
    return out, segs


# ---------------------------------------------------------------- timeline
def timeline(spec: dict, voice_wav: Path, segs: list[dict]) -> dict:
    import hf_align
    env, hop = hf_align.energy_envelope(voice_wav)
    words = T.word_timeline(spec["script"], segs, offset=VOICE_DELAY, env=env, hop=hop)
    spans = T.line_spans(words)
    card = spec["end_card"]
    card_s = float(card["seconds"])
    card_start = round(max(spans[-1][0], spans[-1][1] + TAIL_S - card_s), 3)
    duration = round(max(spans[-1][1] + TAIL_S, card_start + card_s), 3)   # thẻ kết luôn đủ end_card.seconds
    scenes = T.schedule_scenes(spec["scenes"], words, card_start, end=duration,
                               max_scene=float(spec.get("max_scene_s", 4.5)),
                               whoosh_every=int(spec["audio"].get("whoosh_every", 3)))
    caps = C.finalize(C.chunk_words(words), card_start)
    overlays = T.overlays_timeline(spec["scenes"], scenes, words, card_start)
    tl = {"words": words, "spans": spans, "duration": duration, "card_start": card_start, "scenes": scenes,
          "captions": caps, "labels": T.labels_timeline(scenes), "overlays": overlays, "gaps": T.sentence_gaps(spans),
          "whooshes": A.whoosh_times(scenes)}
    tl["events"] = Q.visual_events(tl)
    return tl


def compose(spec: dict, tl: dict, hf_dir: Path) -> Path:
    from shortbuild.guards import validate as html_guard
    rid = spec["id"]
    media_rel = f"_media/bv2_{rid}"
    media_dir = hf_dir / "compositions" / media_rel
    clips = {str(sc["clip"]) for sc in tl["scenes"] if sc.get("clip")}
    cplan = K.clip_plan(tl["scenes"], tl["duration"], {c: K.media_seconds(Path(c)) for c in clips if Path(c).is_file()})
    for j, sc in enumerate(tl["scenes"]):
        if sc.get("clip"):
            sc["kind"], sc["asset"], sc["clip_k"] = "clip", f"s{j:02d}.mp4", cplan[j]["k"]
            K.prepare_clip(Path(sc["clip"]), media_dir / sc["asset"], K.shown_seconds(tl["scenes"], j, tl["duration"]),
                           start=cplan[j]["start"], slow=cplan[j]["slow"])
        else:
            sc["kind"], sc["asset"] = "image", f"s{j:02d}.jpg"
            sc["size"] = K.prepare_image(Path(sc["image"]), media_dir / sc["asset"], sc["motion"], tuple(sc["focus"]))
    html = K.build_html(rid=rid, scenes=tl["scenes"], caps=tl["captions"], labels=tl["labels"], card=spec["end_card"],
                        card_start=tl["card_start"], duration=tl["duration"], media_rel=media_rel, fonts=K.font_css(hf_dir),
                        overlays=tl.get("overlays", []))
    html_guard([], html)          # cấm phần tử/chữ ghi công trên hình (shortbuild.guards)
    comp = hf_dir / "compositions" / f"_bv2_{rid}.html"
    comp.write_text(html, encoding="utf-8")
    return comp


def render(comp: Path, hf_dir: Path, silent: Path, timeout: int = 2400) -> None:
    silent = Path(silent).resolve()
    cmd = (f'export NVM_DIR="$HOME/.nvm"; . "$NVM_DIR/nvm.sh" >/dev/null 2>&1; nvm use 26 >/dev/null 2>&1 || nvm use 22 >/dev/null 2>&1; '
           f'cd {shlex.quote(str(Path(hf_dir).resolve()))} && npx --yes {HF_VERSION} render . '
           f'-c {shlex.quote("compositions/" + comp.name)} --output {shlex.quote(str(silent))} '
           f'--quality looks --fps 30 --quiet')
    p = subprocess.run(["/bin/bash", "-lc", cmd], capture_output=True, text=True, timeout=timeout, check=False)
    if p.returncode != 0 or not silent.exists():
        raise RuntimeError((p.stdout + p.stderr)[-1500:])


class MusicError(RuntimeError):
    """Không có nhạc để trộn (thiếu thư mục bgm/ hoặc file) — báo rõ thay vì traceback."""


def music_for(spec: dict) -> tuple[Path | None, str]:
    """(file nhạc để trộn, tên ghi vào render.json cho upload_bud.music_cc)."""
    m = spec["audio"].get("music", "auto")
    if m in (None, "none", False):
        return None, "drone_none"          # hf_music.is_procedural -> không ghi nguồn nhạc
    if m == "auto":
        import hf_music
        series = spec.get("series", "bud")
        have = [f for f in hf_music.SHORT_POOL.get(series, []) if (ROOT / "bgm" / f).exists()]
        if not have:
            raise MusicError(f"music=auto: không thấy nhạc nào của kênh {series} trong {ROOT / 'bgm'} "
                             f"(bgm/ là gitignore, worktree không có) — truyền audio.music là đường dẫn file tuyệt đối "
                             f"hoặc \"none\"")
        row = {"id": spec["id"], "series": spec.get("series", "bud"), "day": spec["day"], "slot": spec["slot"]}
        bed, _ = hf_music.short_pick(row, ROOT)
        led = json.loads((ROOT / "output/cl_staging" / row["series"] / "bgm_shorts.json").read_text(encoding="utf-8"))
        return ROOT / bed, f"bgm/{led[spec['id']]['file']}"
    p = Path(m)
    p = p if p.is_absolute() else ROOT / p
    if not p.is_file():
        raise MusicError(f"audio.music: không thấy file {p}")
    return p, f"bgm/{p.name}"


# ---------------------------------------------------------------- QA
def run_qa(spec: dict, tl: dict, mp4: Path) -> tuple[list[Q.Gate], dict]:
    diffs = Q.frame_diffs(Q.probe_frames(mp4))
    ms = Q.motion_stats(diffs)
    y = A.decode_mono(mp4)
    gap = A.gap_level_db(y, A.SR, [tuple(g) for g in tl["gaps"]], tl["whooshes"])
    speech = A.speech_level_db(y, A.SR, [tuple(s) for s in tl.get("spans", [])], tl["whooshes"])
    margin = Q.voice_over_music_db(speech, gap)
    lufs, tp = A.lufs(mp4), A.true_peak(mp4)
    scene_d = [round(sc["t1"] - sc["t0"], 3) for sc in tl["scenes"]]
    ev = None
    if "events" in tl:                      # timeline.json cũ (trước lớp vẽ đè) không có -> bỏ cổng (f)
        ev = Q.event_stats([e["t"] for e in Q.visual_events(tl)], float(tl["card_start"]))
    has_music = spec["audio"].get("music") not in (None, "none", False)
    gates = Q.evaluate(motion_median=ms["motion_median_px"], scene_durations=scene_d, title=spec["title"],
                       lufs=lufs, true_peak=tp, gap_db=gap, voice_margin_db=margin, has_music=has_music, events=ev)
    return gates, {**ms, "scene_durations": scene_d, "lufs": lufs, "true_peak": tp, "gap_db": gap,
                   "speech_db": speech, "voice_over_music_db": margin, "events": ev,
                   "n_overlays": len(tl.get("overlays", [])),
                   "n_scenes": len(scene_d), "n_whip": len(tl["whooshes"]), "duration": tl["duration"]}


# ---------------------------------------------------------------- plan + packaging
def plan_row(spec: dict, tl: dict) -> dict:
    keep = ("id", "day", "slot", "series", "lane", "style", "title", "test_cell", "hypothesis", "batch_id",
            "format_subtag", "hook_type", "narrative_structure", "replaces")
    row = {k: spec[k] for k in keep if spec.get(k) is not None}
    pkg = spec["packaging"]
    row.update(script=[T.plain(x) for x in spec["script"]], source=pkg["source"], dur=tl["duration"],
               ai_faces=bool(pkg.get("ai_faces", False)), format="bud_v2",
               images=[rel(sc.get("image") or sc.get("clip")) for sc in spec["scenes"]],
               media_credit="; ".join(c.get("credit", "") if isinstance(c, dict) else str(c) for c in pkg.get("media_credits", [])))
    row["tags"] = list(pkg.get("tags", []))
    row["tags_vi"] = list(pkg.get("tags_vi", []))
    return row


def packaging(spec: dict) -> dict:
    pkg = spec["packaging"]
    lines = [T.plain(x) for x in spec["script"]]
    return {"id": spec["id"], "title": spec["title"], "insight": pkg.get("insight") or lines[min(3, len(lines) - 1)],
            "tags": list(pkg.get("tags", [])), "tags_vi": list(pkg.get("tags_vi", [])),
            "hashtags": list(pkg.get("hashtags") or ["#Shorts", "#phậtpháp", "#lờiphậtdạy"]),
            "cta": pkg.get("cta") or lines[-1], "source": pkg["source"],
            "media_credits": list(pkg.get("media_credits", [])), "ai_faces": bool(pkg.get("ai_faces", False))}


def plan_path(spec: dict, out_root: Path) -> Path:
    return out_root / f"plan_{spec.get('batch_id', 'bud_v2')}.json"


def frozen_conflict(spec: dict, tl: dict, out_root: Path) -> str | None:
    """Row cùng id trong plan đã duyệt/khoá mà nội dung MỚI (plan row + packaging MỚI từ spec) khác content_sha1 đã
    khoá -> chuỗi lý do; không thì None. Gọi TRƯỚC khi TTS/render/ghi đè out/<id>.mp4 (frozen_plan, sự cố 29/11)."""
    from tools.short.frozen_plan import content_sha1, load_packaging, load_rows
    plan = plan_path(spec, out_root)
    if not plan.exists():
        return None
    old = next((r for r in load_rows(plan) if r["id"] == spec["id"]), None)
    if not old or not (old.get("approved") or old.get("content_sha1")):
        return None
    locked = old.get("content_sha1") or content_sha1(old, load_packaging(out_root / "packaging", spec["id"]))
    new = content_sha1(plan_row(spec, tl), packaging(spec))
    if new != locked:
        return (f"{spec['id']}: row trong {plan.name} đã duyệt/khoá (content_sha1 {locked[:10]}) mà spec mới khác nội dung "
                f"({new[:10]}) — không render/ghi đè. Muốn đổi lời/tiêu đề/packaging: Lead bỏ duyệt rồi duyệt lại.")
    return None


def write_plan_and_packaging(spec: dict, tl: dict, out_root: Path) -> tuple[Path, Path]:
    """Ghi packaging/<id>.json (spec là nguồn sự thật của v2) rồi gộp row vào plan_<batch_id>.json qua
    frozen_plan.guard_write_plan. Kiểm khoá bằng nội dung MỚI trước (frozen_conflict), packaging ghi trước guard để
    sidecar cũ không che thay đổi; guard vẫn ném thì trả sidecar về như cũ."""
    from tools.short.frozen_plan import FrozenContentError, guard_write_plan, load_rows
    plan = plan_path(spec, out_root)
    pdir = out_root / "packaging"
    pdir.mkdir(parents=True, exist_ok=True)
    reason = frozen_conflict(spec, tl, out_root)
    if reason:
        raise FrozenContentError(reason)
    row = plan_row(spec, tl)
    rows = [r for r in (load_rows(plan) if plan.exists() else []) if r["id"] != row["id"]] + [row]
    rows.sort(key=lambda r: (r.get("day", ""), r.get("slot", ""), r["id"]))
    side = pdir / f"{spec['id']}.json"
    old_text = side.read_text(encoding="utf-8") if side.exists() else None
    cur = json.loads(old_text) if old_text else {}
    cur.update(packaging(spec))
    side.write_text(json.dumps(cur, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        guard_write_plan(rows, plan, channel="bud", packaging_dir=pdir)
    except FrozenContentError:
        if old_text is None:
            side.unlink(missing_ok=True)
        else:
            side.write_text(old_text, encoding="utf-8")
        raise
    return plan, side


# ---------------------------------------------------------------- main
def build(spec_path: Path, *, out_root: Path, work_root: Path, hf_dir: Path, html_only: bool = False, keep: bool = False) -> int:
    spec = S.load(spec_path)
    rid = spec["id"]
    work = work_root / rid
    work.mkdir(parents=True, exist_ok=True)
    pre = frozen_conflict(spec, {"duration": 0}, out_root)
    if pre:
        print(f"DỪNG (khoá duyệt): {pre}", file=sys.stderr)
        return 5
    music, bgm_name = (None, "") if html_only else music_for(spec)   # thiếu nhạc: báo trước khi tốn TTS/render
    print(f"[{rid}] TTS")
    voice, segs = tts(spec, work)
    try:
        tl = timeline(spec, voice, segs)
    except ValueError as exc:          # mốc cảnh/nét vẽ sai so với lời đọc thật (chỉ biết sau TTS)
        print(f"SPEC LỖI (mốc theo lời đọc): {exc}", file=sys.stderr)
        return 2
    errs = C.caption_errors(tl["captions"])
    if errs:
        print("LỖI phụ đề:\n  " + "\n  ".join(errs), file=sys.stderr)
        return 3
    comp = compose(spec, tl, hf_dir)
    (work / "timeline.json").write_text(json.dumps({k: v for k, v in tl.items() if k != "words"}, ensure_ascii=False,
                                                   indent=1), encoding="utf-8")
    print(f"[{rid}] {tl['duration']:.2f} s, {len(tl['scenes'])} cảnh, {len(tl['captions'])} chụm phụ đề, "
          f"whip {len(tl['whooshes'])}, {len(tl.get('overlays', []))} nét vẽ, thẻ kết từ {tl['card_start']:.2f} s -> {comp}")
    for sc in tl["scenes"]:
        print(f"   {sc['t0']:6.2f}-{sc['t1']:6.2f}  {sc['motion']:9s} {sc['transition']:5s} {Path(sc.get('image') or sc.get('clip')).name}"
              f"{'  (reframe)' if sc['reframe'] else ''}")
    if html_only:
        return 0
    if free_gb() < MIN_FREE_GB:
        print(f"DỪNG: đĩa còn {free_gb():.2f} GB < {MIN_FREE_GB} GB", file=sys.stderr)
        return 4
    qa_dir = out_root / "qa" / rid
    qa_dir.mkdir(parents=True, exist_ok=True)
    silent, mixed = work / f"{rid}_silent.mp4", work / f"{rid}_mix.wav"
    mp4 = qa_dir / f"{rid}.mp4"               # dựng + soát ở qa/; chỉ đạt đủ cổng mới chuyển sang out/
    print(f"[{rid}] render HyperFrames")
    render(comp, hf_dir, silent, timeout=max(900, int(tl["duration"] * 90)))
    sfx = work / f"{rid}_sfx.wav"
    bowls = [0.0, tl["card_start"]] if spec["audio"].get("ambience") == "bowl" else []
    A.sfx_track(sfx, tl["duration"], whooshes=tl["whooshes"], bowls=bowls, seed=sfx_seed(rid))
    info = A.mix_with_gap_target(gaps=[tuple(g) for g in tl["gaps"]], whooshes=tl["whooshes"],
                                 spans=[tuple(s) for s in tl["spans"]], voice=voice,
                                 voice_delay=VOICE_DELAY, duration=tl["duration"], music=music, sfx=sfx, out_wav=mixed)
    peaks = A.mux_peak_safe(silent, mixed, mp4, tp_max=Q.TP_MAX)
    if len(peaks) > 1:
        print(f"[{rid}] đỉnh sau AAC {peaks[0]:.2f} dBTP > {Q.TP_MAX} -> hạ trần limiter, mux lại: {peaks[-1]:.2f} dBTP")
        info["tp_remaster"] = peaks
    gates, metrics = run_qa(spec, tl, mp4)
    ok = all(g.ok for g in gates)
    Q.qa_sheet(mp4, qa_dir / "qa_sheet.jpg", duration=tl["duration"])
    (qa_dir / "qa.json").write_text(json.dumps({"ok": ok, "gates": Q.as_json(gates), "metrics": metrics, "mix": info},
                                               ensure_ascii=False, indent=1), encoding="utf-8")
    if not keep:
        for p in (silent, mixed, sfx):
            to_trash(p)
        to_trash(hf_dir / "compositions" / f"_media/bv2_{rid}")
    print(f"[{rid}] QA:\n{Q.report(gates)}")
    if not ok:
        print(f"[{rid}] CỔNG QA LỖI — KHÔNG ghi out/, plan, packaging. Bản trượt: {mp4}\n"
              f"       qa_sheet {qa_dir / 'qa_sheet.jpg'}", file=sys.stderr)
        return 3
    return publish(spec, tl, mp4, out_root, metrics=metrics, info=info, gates=gates, bgm_name=bgm_name)


def publish(spec: dict, tl: dict, qa_mp4: Path, out_root: Path, *, metrics: dict, info: dict, gates: list,
            bgm_name: str) -> int:
    """Chỉ gọi khi đạt đủ cổng: kiểm khoá lần nữa, chuyển mp4 sang out/, ghi render.json + plan + packaging + sha."""
    from tools.short.frozen_plan import FrozenContentError, stamp_render
    rid = spec["id"]
    reason = frozen_conflict(spec, tl, out_root)
    if reason:
        print(f"DỪNG (khoá duyệt): {reason}", file=sys.stderr)
        return 5
    out_dir = out_root / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    mp4 = out_dir / f"{rid}.mp4"
    pkg = packaging(spec)
    meta = {"ok": True, "output": rel(mp4), "duration_s": tl["duration"], "style": spec["style"], "lane": spec["lane"],
            "batch_id": spec.get("batch_id"), "format": "bud_v2", "bgm": bgm_name,
            "bgm_gain": info.get("music_gain"), "media_credits": pkg["media_credits"], "ai_faces": pkg["ai_faces"],
            "voice": spec.get("voice") or "Binh", "lufs": {"voice": info["voice_lufs"], "mix": metrics["lufs"]},
            "true_peak": metrics["true_peak"], "gap_db": metrics["gap_db"], "motion_median_px": metrics["motion_median_px"],
            "qa_gates": {g.name: g.ok for g in gates}}
    try:
        plan, side = write_plan_and_packaging(spec, tl, out_root)
    except FrozenContentError as exc:
        print(f"DỪNG (khoá duyệt): {exc}", file=sys.stderr)
        return 5
    shutil.move(str(qa_mp4), str(mp4))
    (out_dir / f"{rid}.render.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    stamp_render(out_dir, rid, plan_row(spec, tl), pkg)
    print(f"[{rid}] mp4 {mp4}\n       qa_sheet {out_root / 'qa' / rid / 'qa_sheet.jpg'}\n       plan {plan}\n"
          f"       packaging {side}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m shortbuild.bud_v2", description="Builder Short BUD v2")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("spec", type=Path)
    b.add_argument("--out-root", type=Path, default=ROOT / "output/cl_staging/bud")
    b.add_argument("--work", type=Path, default=ROOT / "output/cl_staging/bud/work_v2")
    b.add_argument("--hf-dir", type=Path, default=ROOT / "hyperframes_short")
    b.add_argument("--html-only", action="store_true")
    b.add_argument("--keep", action="store_true", help="giữ file tạm (silent mp4, wav, ảnh đã cắt)")
    c = sub.add_parser("check")
    c.add_argument("spec", type=Path)
    q = sub.add_parser("qa")
    q.add_argument("spec", type=Path)
    q.add_argument("mp4", type=Path)
    q.add_argument("--work", type=Path, default=ROOT / "output/cl_staging/bud/work_v2")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "check":
            s = S.load(a.spec)
            print(f"{s['id']}: spec ĐẠT ({len(s['script'])} câu, {len(s['scenes'])} cảnh, tiêu đề {len(S.nfc(s['title']))} ký tự)")
            return 0
        if a.cmd == "qa":
            s = S.load(a.spec, check_files=False)
            tl = json.loads((a.work / s["id"] / "timeline.json").read_text(encoding="utf-8"))
            gates, metrics = run_qa(s, tl, a.mp4)
            print(Q.report(gates))
            print(json.dumps({k: v for k, v in metrics.items() if k != "diff_series"}, ensure_ascii=False))
            return 0 if all(g.ok for g in gates) else 3
        return build(a.spec, out_root=a.out_root, work_root=a.work, hf_dir=a.hf_dir, html_only=a.html_only, keep=a.keep)
    except S.SpecError as exc:
        print(f"SPEC LỖI: {exc}", file=sys.stderr)
        return 2
    except MusicError as exc:
        print(f"NHẠC LỖI: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
