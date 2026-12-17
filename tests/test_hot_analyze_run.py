"""tools/hot_analyze run.py + compare.py + report.py: lượt đêm với Fetcher GIẢ (không mạng) — ok, bị chặn bot (dừng cả
lượt, nghỉ 2 đêm), không đầu vào, dry-run, gộp 14 ngày, bảng so với Short của mình."""
import csv
import json
import shutil
import subprocess
from datetime import date

import pytest

from tools.hot_analyze import compare as C
from tools.hot_analyze import run as RUN
from tools.hot_analyze.fetch import BotBlocked

DAY = date(2026, 12, 14)
INTEL = {"breakouts": [
    {"video_id": "fsShort0001", "kenh": "fs", "r": 9.0, "views": 1000, "title": "Short A"},
    {"video_id": "fsShort0002", "kenh": "fs", "r": 8.0, "views": 900, "title": "Short B"},
    {"video_id": "fsLong00003", "kenh": "fs", "r": 7.0, "views": 800, "title": "Long C"},
    {"video_id": "budShort004", "kenh": "bud", "r": 6.0, "views": 700, "title": "Short D"},
]}
VTT = "WEBVTT\n\n00:00:00.400 --> 00:00:03.000\nBạn có biết vì sao không?\n\n00:00:03.000 --> 00:00:05.000\nCuối video sẽ rõ.\n"


@pytest.fixture(autouse=True)
def _work_in_tmp(tmp_path, monkeypatch):
    """Không bao giờ dọn/ghi ~/.cache/hot_analyze/work thật trong test."""
    monkeypatch.setattr(RUN, "DEFAULT_WORK", tmp_path / "default_work")
    monkeypatch.setattr(RUN, "real_today", lambda: DAY)   # ngày thật cố định: nghỉ không phụ thuộc đồng hồ máy chạy test


class FakeFetcher:
    def __init__(self, tmp, block_probe_at=None, block_fetch_at=None, media=None):
        self.tmp, self.requests, self.cmd = tmp, 0, None
        self.block_probe_at, self.block_fetch_at, self.media = block_probe_at, block_fetch_at, media
        self.probes, self.fetches, self.pauses = [], [], 0

    def probe(self, vid):
        self.requests += 1
        self.probes.append(vid)
        if self.block_probe_at is not None and len(self.probes) == self.block_probe_at:
            raise BotBlocked("metadata", "Sign in to confirm you're not a bot")
        dur = 1200 if "Long" in vid else 6
        return {"id": vid, "title": f"Tiêu đề {vid} BÍ MẬT 2027?", "duration": dur, "view_count": 1000,
                "like_count": 50, "comment_count": 5, "channel_follower_count": 2000, "timestamp": 1765674000,
                "description": "mô tả", "subtitles": {"vi": [{}]}}

    def pause_between_videos(self):
        self.pauses += 1

    def fetch(self, vid, info, fmt, want_media, allow_auto_sub):
        self.requests += 1
        self.fetches.append((vid, want_media))
        if self.block_fetch_at is not None and len(self.fetches) == self.block_fetch_at:
            raise BotBlocked("media", "HTTP Error 429: Too Many Requests")
        d = self.tmp / "work" / vid
        d.mkdir(parents=True, exist_ok=True)
        (d / "src.vi.vtt").write_text(VTT, encoding="utf-8")
        return {"dir": str(d), "info": None, "thumb": None, "subs": str(d / "src.vi.vtt"), "sub_kind": "manual",
                "media": self.media if want_media else None, "notes": [], "timings": {"meta_assets_s": 0.1}}


def write_intel(tmp):
    p = tmp / "intel.json"
    p.write_text(json.dumps(INTEL), encoding="utf-8")
    return p


def test_run_ok_writes_only_json_md(tmp_path):
    f = FakeFetcher(tmp_path)
    out = tmp_path / "out"
    st = RUN.run(DAY, write_intel(tmp_path), out, fetcher=f, media_mode="never", versions={"python": "x"},
                 repo_root=tmp_path)
    assert st["status"] == "ok" and st["analyzed"] == 4
    assert f.pauses == 3 and all(not wm for _, wm in f.fetches)
    day = out / DAY.isoformat()
    files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    assert all(p.endswith((".json", ".md")) for p in files)
    assert {"state.json", "2026-12-14/status.json", "2026-12-14/summary.json", "2026-12-14/summary.md"} <= set(files)
    v = json.loads((day / "videos" / "fsShort0001.json").read_text())
    assert v["schema_version"] == 1 and v["format"] == "short" and v["tool_versions"] == {"python": "x"}
    sc = v["analysis"]["script"]["values"]
    assert sc["source"] == "manual_subs" and sc["promise_90s"] is True
    assert v["analysis"]["audio"]["values"]["lufs_integrated"] is None        # không media -> null + lý do
    assert v["analysis"]["audio"]["null_reasons"]["lufs_integrated"]
    assert v["analysis"]["seo"]["method"]["like_rate"]
    assert v["analysis"]["quote_chars_left"] >= 0
    assert "transcript" not in json.dumps(v).lower().replace("first_voice_s_transcript", "").replace("transcript_s", "")
    md = (day / "summary.md").read_text()
    assert "## FS" in md and "Điểm chung của video thắng" in md and "So với kênh mình" in md
    st2 = json.loads((out / "state.json").read_text())
    assert set(st2["analyzed"]) == {"fsShort0001", "fsShort0002", "fsLong00003", "budShort004"}
    # đêm sau: 4 video đã phân tích -> không hỏi mạng lại, không có đầu vào
    f2 = FakeFetcher(tmp_path)
    st = RUN.run(date(2026, 12, 15), write_intel(tmp_path), out, fetcher=f2, versions={}, repo_root=tmp_path)
    assert st["status"] == "no_input" and f2.probes == []


def test_bot_block_on_probe_stops_and_cools_down(tmp_path):
    out = tmp_path / "out"
    f = FakeFetcher(tmp_path, block_probe_at=2)
    st = RUN.run(DAY, write_intel(tmp_path), out, fetcher=f, versions={}, repo_root=tmp_path)
    assert st["status"] == "blocked_by_bot" and st["blocked"]["stage"] == "metadata"
    assert len(f.probes) == 2 and f.fetches == []        # dừng ngay, không thử lại, không tải gì
    assert st["cooldown_until"] == "2026-12-16"
    status = json.loads((out / "2026-12-14" / "status.json").read_text())
    assert status["status"] == "blocked_by_bot"
    assert "BỊ CHẶN" in (out / "2026-12-14" / "summary.md").read_text()
    for d in (date(2026, 12, 15), date(2026, 12, 16)):
        f2 = FakeFetcher(tmp_path)
        st = RUN.run(d, write_intel(tmp_path), out, fetcher=f2, versions={}, repo_root=tmp_path, today=d)
        assert st["status"] == "skipped_cooldown" and f2.requests == 0
    f3 = FakeFetcher(tmp_path)
    st = RUN.run(date(2026, 12, 17), write_intel(tmp_path), out, fetcher=f3, versions={}, repo_root=tmp_path,
                 media_mode="never", today=date(2026, 12, 17))
    assert st["status"] == "ok" and f3.probes


def test_bot_block_mid_run_keeps_done_videos(tmp_path):
    out = tmp_path / "out"
    f = FakeFetcher(tmp_path, block_fetch_at=2)
    st = RUN.run(DAY, write_intel(tmp_path), out, fetcher=f, versions={}, repo_root=tmp_path, media_mode="never")
    assert st["status"] == "blocked_by_bot" and st["analyzed"] == 1 and len(f.fetches) == 2
    assert len(list((out / "2026-12-14" / "videos").glob("*.json"))) == 1


def test_no_input_and_dry_run(tmp_path):
    out = tmp_path / "out"
    f = FakeFetcher(tmp_path)
    st = RUN.run(DAY, tmp_path / "missing.json", out, fetcher=f, versions={}, repo_root=tmp_path)
    assert st["status"] == "no_input" and f.requests == 0
    st = RUN.run(DAY, write_intel(tmp_path), out, fetcher=f, dry_run=True, versions={}, repo_root=tmp_path)
    assert f.requests == 0 and st["candidates"]["fs"] == 3
    plan = json.loads((out / "2026-12-14" / "plan.json").read_text())
    assert plan["candidates"]["fs"][0]["video_id"] == "fsShort0001"


def test_bad_ytdlp_config_is_error_not_no_input(tmp_path):
    """HOT_ANALYZE_YTDLP trỏ sai -> rc 127 -> status error (mã thoát 1), không phải no_input."""
    from tools.hot_analyze.fetch import Fetcher
    f = Fetcher(tmp_path / "w", sleep_range=(0, 0), probe_sleep=(0, 0), cmd=[str(tmp_path / "nonexistent" / "yt-dlp")])
    st = RUN.run(DAY, write_intel(tmp_path), tmp_path / "out", fetcher=f, versions={}, repo_root=tmp_path,
                 work=tmp_path / "w")
    assert st["status"] == "error" and "yt-dlp" in st["errors"][0] and st["status"] != "no_input"


def test_missing_ytdlp_is_error_not_crash(tmp_path):
    from tools.hot_analyze.fetch import Fetcher
    f = Fetcher(tmp_path / "w", sleep_range=(0, 0), probe_sleep=(0, 0), cmd=[])
    f.cmd = None
    st = RUN.run(DAY, write_intel(tmp_path), tmp_path / "out", fetcher=f, versions={}, repo_root=tmp_path)
    assert st["status"] == "error" and "yt-dlp" in st["errors"][0]


def _old_media(work):
    import os
    import time
    p = work / "someid" / "media.mp4"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x")
    past = time.time() - 49 * 3600
    os.utime(p, (past, past))
    return p


def test_cleanup_runs_on_cooldown_and_no_input(tmp_path):
    out, work = tmp_path / "out", tmp_path / "work"
    (out).mkdir()
    (out / "state.json").write_text(json.dumps({"analyzed": {}, "runs": [], "last_blocked": "2026-12-13"}))
    p = _old_media(work)
    f = FakeFetcher(tmp_path)
    st = RUN.run(DAY, write_intel(tmp_path), out, fetcher=f, versions={}, repo_root=tmp_path, work=work)
    assert st["status"] == "skipped_cooldown" and f.requests == 0 and not p.exists() and st["media_deleted_old"] == 1
    p = _old_media(work)
    st = RUN.run(date(2026, 12, 20), tmp_path / "missing.json", out, fetcher=f, versions={}, repo_root=tmp_path,
                 work=work, today=date(2026, 12, 20))
    assert st["status"] == "no_input" and not p.exists()


def test_rerun_same_day_after_block_is_cooldown(tmp_path):
    out = tmp_path / "out"
    st = RUN.run(DAY, write_intel(tmp_path), out, fetcher=FakeFetcher(tmp_path, block_probe_at=1), versions={},
                 repo_root=tmp_path, work=tmp_path / "w")
    assert st["status"] == "blocked_by_bot"
    f2 = FakeFetcher(tmp_path)
    st = RUN.run(DAY, write_intel(tmp_path), out, fetcher=f2, versions={}, repo_root=tmp_path, work=tmp_path / "w")
    assert st["status"] == "skipped_cooldown" and f2.requests == 0


def test_earlier_date_cannot_bypass_cooldown(tmp_path):
    """Bị chặn đêm 14 (ngày thật). Đêm 15 cron chạy intel lùi --date 13: vẫn phải nghỉ theo ngày THẬT."""
    out = tmp_path / "out"
    st = RUN.run(DAY, write_intel(tmp_path), out, fetcher=FakeFetcher(tmp_path, block_probe_at=1), versions={},
                 repo_root=tmp_path, work=tmp_path / "w", today=DAY)
    assert st["status"] == "blocked_by_bot"
    for real in (date(2026, 12, 15), date(2026, 12, 16)):
        f2 = FakeFetcher(tmp_path)
        st = RUN.run(date(2026, 12, 13), write_intel(tmp_path), out, fetcher=f2, versions={}, repo_root=tmp_path,
                     work=tmp_path / "w", today=real)
        assert st["status"] == "skipped_cooldown" and f2.requests == 0 and st["cooldown_until"] == "2026-12-16"


def test_block_with_earlier_date_records_real_day(tmp_path):
    """Bị chặn khi chạy --date lùi: last_blocked = ngày thật, không rút ngắn nghỉ."""
    out = tmp_path / "out"
    st = RUN.run(date(2026, 12, 12), write_intel(tmp_path), out, fetcher=FakeFetcher(tmp_path, block_probe_at=1),
                 versions={}, repo_root=tmp_path, work=tmp_path / "w", today=DAY)
    assert st["status"] == "blocked_by_bot" and st["cooldown_until"] == "2026-12-16"
    assert json.loads((out / "state.json").read_text())["last_blocked"] == "2026-12-14"


def test_cli_error_exit_code_nonzero(tmp_path, monkeypatch):
    from tools.hot_analyze import __main__ as CLI

    class NoYtdlp(FakeFetcher):
        def probe(self, vid):
            raise RuntimeError("không có yt-dlp (cài vào venv hoặc đặt HOT_ANALYZE_YTDLP)")
    monkeypatch.setattr(RUN, "Fetcher", lambda work: NoYtdlp(tmp_path))
    monkeypatch.setattr(RUN, "tool_versions", lambda cmd=None: {})
    rc = CLI.main(["run", "--date", "2026-12-14", "--intel-json", str(write_intel(tmp_path)), "--out",
                   str(tmp_path / "out"), "--work", str(tmp_path / "w")])
    assert rc == 1
    monkeypatch.setattr(RUN, "Fetcher", lambda work: FakeFetcher(tmp_path, block_probe_at=1))
    rc = CLI.main(["run", "--date", "2026-12-15", "--intel-json", str(write_intel(tmp_path)), "--out",
                   str(tmp_path / "out2"), "--work", str(tmp_path / "w")])
    assert rc == 3


def test_cli_analyze_leaves_no_temp_media_and_no_guessed_duration(tmp_path):
    from tools.hot_analyze import __main__ as CLI
    vtt = tmp_path / "in" / "s.vtt"
    vtt.parent.mkdir()
    vtt.write_text(VTT, encoding="utf-8")
    out = tmp_path / "res" / "x.json"
    assert CLI.main(["analyze", "--subs", str(vtt), "--out", str(out)]) == 0
    assert [p.name for p in out.parent.iterdir()] == ["x.json"]
    sc = json.loads(out.read_text())["analysis"]["script"]
    assert sc["values"]["words"] > 0 and sc["values"]["wpm"] is None and sc["null_reasons"]["wpm"]
    assert RUN.window_for("short", None) is None and RUN.window_for("long", 0) is None


def test_media_budget_prefers_shorts():
    chosen = [{"video_id": "L", "format": "long"}, {"video_id": "S1", "format": "short"},
              {"video_id": "S2", "format": "short"}]
    assert RUN._plan_media(chosen, "auto", 2) == {"S1", "S2"}
    assert RUN._plan_media(chosen, "never", 9) == set()
    assert RUN._plan_media(chosen, "always", 0) == {"L", "S1", "S2"}
    assert RUN.window_for("long", 1200) == 300 and RUN.window_for("short", 59) == 59


def _video(vid, kenh, fmt, **vals):
    area = {"seo": {}, "thumb": {}, "script": {}, "audio": {}, "edit": {}}
    for k, v in vals.items():
        a, key = k.split("__")
        area[a][key] = v
    return {"video_id": vid, "kenh": kenh, "format": fmt, "analysis": {a: {"values": v} for a, v in area.items()}}


def test_compare_rolling_winners_and_ours(tmp_path):
    out = tmp_path / "out"
    for i, d in enumerate(("2026-12-01", "2026-12-10", "2026-12-14")):
        p = out / d / "videos" / f"v{i}.json"
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps(_video(f"v{i}", "fs", "short", audio__first_voice_s_mix=0.1 * (i + 1),
                                       script__words_per_s_3s=4.0, script__promise_90s=True,
                                       script__hook_types=["question"], audio__pauses_per_min=10.0,
                                       edit__cuts_per_10s_all=3.0)))
    old = out / "2026-11-20" / "videos" / "old.json"
    old.parent.mkdir(parents=True)
    old.write_text(json.dumps(_video("old", "fs", "short", audio__first_voice_s_mix=9.9)))
    csv_p = tmp_path / "ours.csv"
    with csv_p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["channel", "duration_s", "first_voice_s", "pauses_gt_0_3", "words_per_s_3s",
                                           "cuts_per_10s"])
        w.writeheader()
        w.writerow({"channel": "fs", "duration_s": 30, "first_voice_s": 0.5, "pauses_gt_0_3": 10,
                    "words_per_s_3s": "", "cuts_per_10s": 0.0})
        w.writerow({"channel": "fs", "duration_s": 60, "first_voice_s": "UNKNOWN", "pauses_gt_0_3": 30,
                    "words_per_s_3s": 3.0, "cuts_per_10s": 0.0})
    res = C.build([], out, DAY, tmp_path, ours_csv=csv_p)
    sh = res["channels"]["fs"]["short"]
    assert sh["rolling14_n"] == 3 and sh["day_n"] == 0
    assert sh["rolling14"]["first_voice_s_mix"]["median"] == pytest.approx(0.2)
    texts = " | ".join(w["text"] for w in sh["winners_share"])
    assert "Có lời hứa trong 90 s đầu: 3/3" in texts and "Móc mở đầu: question: 3/3" in texts
    assert "Móc mở đầu: story_scene: chỉ 0/3 video" in texts       # điểm chung theo chiều "không dùng"
    assert "Like / view" not in texts                               # không có số -> n=0, không nói gì
    rows = {r["metric"]: r for r in res["ours_vs_competitors"]["fs"]}
    assert rows["Vào tiếng (s)"]["ours_median"] == 0.5 and rows["Vào tiếng (s)"]["ours_n"] == 1
    assert rows["Vào tiếng (s)"]["comp_median"] == pytest.approx(0.2) and rows["Vào tiếng (s)"]["comp_n"] == 3
    assert rows["Quãng lặng > 0,3 s / phút"]["ours_median"] == 25.0
    assert rows["Chữ / giây 3 s đầu"]["diff"] == pytest.approx(-1.0)


def test_winners_share_requires_n3():
    agg = C.aggregate([C.flatten(_video("a", "fs", "short", script__promise_90s=True))] * 2)
    assert C.winners_share(agg) == []
    assert C.fmt_num(0.256, "%") == "26%" and C.fmt_num(1.5, "0.00") == "1,50" and C.fmt_num(None, "0") == "—"


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="không có ffmpeg")
def test_run_with_generated_media(tmp_path):
    media = tmp_path / "v.mp4"
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=180x320:r=30:d=6",
           "-f", "lavfi", "-i", "sine=f=300:d=6", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
           str(media)]
    if subprocess.run(cmd).returncode != 0:
        pytest.skip("ffmpeg không dựng được video thử")
    out = tmp_path / "out"
    f = FakeFetcher(tmp_path, media=str(media))
    st = RUN.run(DAY, write_intel(tmp_path), out, fetcher=f, versions={}, repo_root=tmp_path, max_total=1)
    assert st["status"] == "ok" and st["analyzed"] == 1
    v = json.loads(next((out / "2026-12-14" / "videos").glob("*.json")).read_text())
    a = v["analysis"]
    assert a["audio"]["values"]["lufs_integrated"] is not None
    assert a["edit"]["values"]["aspect"] == "9:16"
    assert v["timings"]["total_s"] >= 0 and "edit_s" in v["timings"]
    assert not any(p.suffix in (".mp4", ".wav", ".jpg", ".png") for p in out.rglob("*"))


def test_dry_run_never_overwrites_real_day_outputs(tmp_path):
    out = tmp_path / "out"
    st = RUN.run(DAY, write_intel(tmp_path), out, fetcher=FakeFetcher(tmp_path), versions={}, repo_root=tmp_path,
                 media_mode="never")
    assert st["status"] == "ok"
    day = out / "2026-12-14"
    before = {p.name: p.read_bytes() for p in day.iterdir() if p.name in ("status.json", "summary.json", "summary.md")}
    RUN.run(DAY, write_intel(tmp_path), out, fetcher=FakeFetcher(tmp_path), dry_run=True, versions={}, repo_root=tmp_path)
    after = {p.name: p.read_bytes() for p in day.iterdir() if p.name in before}
    assert after == before and (day / "plan.json").exists()
    plan = json.loads((day / "plan.json").read_text())
    assert plan["schema_version"] and plan["tool_version"]


def test_early_exit_status_has_tool_versions(tmp_path, monkeypatch):
    monkeypatch.setattr(RUN, "tool_versions", lambda *a, **k: {"yt-dlp": "x"})
    st = RUN.run(DAY, tmp_path / "missing.json", tmp_path / "out", fetcher=FakeFetcher(tmp_path), repo_root=tmp_path)
    assert st["status"] == "no_input" and st["tool_versions"] == {"yt-dlp": "x"}
    summ = json.loads((tmp_path / "out" / "2026-12-14" / "summary.json").read_text())
    assert summ["tool_versions"] == {"yt-dlp": "x"}


def test_cli_analyze_null_duration_probes_media(tmp_path, monkeypatch):
    """--info có "duration": null -> phải ffprobe, không đoán short."""
    from tools.hot_analyze import __main__ as CLI
    from tools.hot_analyze import edit as E
    seen = {}
    monkeypatch.setattr(E, "probe", lambda media: {"duration": 1200.0})
    monkeypatch.setattr(RUN, "analyze_local", lambda info, fmt, paths, work: (seen.update(fmt=fmt, d=info["duration"]) or {}, {}))
    monkeypatch.setattr(RUN, "tool_versions", lambda *a, **k: {})
    info = tmp_path / "i.json"
    info.write_text('{"duration": null}', encoding="utf-8")
    media = tmp_path / "m.mp4"
    media.write_bytes(b"x")
    out = tmp_path / "o" / "r.json"
    assert CLI.main(["analyze", "--info", str(info), "--media", str(media), "--out", str(out)]) == 0
    assert seen == {"fmt": "long", "d": 1200.0}
    doc = json.loads(out.read_text())
    assert doc["schema_version"] and doc["tool_version"] and "tool_versions" in doc
