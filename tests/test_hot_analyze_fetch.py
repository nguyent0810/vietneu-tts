"""tools/hot_analyze/fetch.py: nhận diện chặn bot / 429, không cookie/proxy, không thử lại, chọn phụ đề, dọn media.
Dùng yt-dlp GIẢ (script python trong thư mục tạm) — không bao giờ gọi YouTube."""
import json
import os
import sys
import time

import pytest

from tools.hot_analyze import fetch as F

BOT = "ERROR: [youtube] abcdefghijk: Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies"
AGE = "ERROR: [youtube] abcdefghijk: Sign in to confirm your age. This video may be inappropriate for some users."


@pytest.mark.parametrize("line", [
    BOT, "ERROR: unable to download video data: HTTP Error 429: Too Many Requests",
    "WARNING: [youtube] Unable to download subtitles for 'vi': HTTP Error 429: Too Many Requests",
    "ERROR: [youtube] x: This content isn't available, try again later. Your account has been rate-limited",
])
def test_detect_block_positive(line):
    assert F.detect_block("noise\n" + line + "\nmore") is not None


@pytest.mark.parametrize("line", [AGE, "ERROR: [youtube] x: Video unavailable", "[download] 100% of 3MiB",
                                  "WARNING: [youtube] Falling back to generic n function search"])
def test_detect_block_negative(line):
    assert F.detect_block(line) is None


def test_detect_skip_age_and_private():
    assert F.detect_skip(AGE)
    assert F.detect_skip("ERROR: [youtube] x: Private video. Sign in if you've been granted access")


def test_sanitize_strips_ip_url_path():
    s = F.sanitize("ERROR 429 from 203.0.113.7 at https://rr1.googlevideo.com/videoplayback?ip=1.2.3.4 /home/u/x.mp4")
    assert "203.0.113.7" not in s and "googlevideo" not in s and "/home/u" not in s


def test_choose_sub():
    assert F.choose_sub({"subtitles": {"vi": [{}], "en": [{}]}}, False) == ("vi", "manual")
    auto = {"automatic_captions": {"vi": [{}], "vi-orig": [{}]}}
    assert F.choose_sub(auto, True) == ("vi-orig", "auto")
    assert F.choose_sub(auto, False) is None
    # 'vi' tự động của video tiếng Anh = bản dịch máy -> loại
    assert F.choose_sub({"automatic_captions": {"vi": [{}]}, "language": "en"}, True) is None
    assert F.choose_sub({"automatic_captions": {"vi": [{}]}, "language": "vi"}, True) == ("vi", "auto")
    assert F.choose_sub({"subtitles": {"live_chat": [{}]}}, True) is None


def test_base_opts_no_cookies_no_proxy_small_retries():
    o = F.BASE_OPTS
    assert "--ignore-config" in o and "--no-cookies" in o and "--no-cookies-from-browser" in o
    assert o[o.index("--proxy") + 1] == ""
    assert int(o[o.index("--retries") + 1]) <= 2
    assert not any(x.startswith("--cookies") for x in o)          # không --cookies / --cookies-from-browser nào
    assert o.count("--proxy") == 1                                   # chỉ một --proxy, giá trị rỗng = tắt proxy


def test_base_opts_check_catches_cookie_flags():
    """Phép kiểm trên phải bắt được cờ cookie bị thêm nhầm (kể cả --cookies-from-browser)."""
    for bad in ("--cookies-from-browser", "--cookies"):
        o = F.BASE_OPTS + [bad, "chrome"]
        assert any(x.startswith("--cookies") for x in o)


def test_run_passes_no_cookie_or_proxy_args(tmp_path, monkeypatch):
    """Lệnh yt-dlp thật sự gọi ra không có cookie/proxy nào ngoài BASE_OPTS."""
    seen = []
    monkeypatch.setattr(F, "run_cmd", lambda cmd, timeout=600: (seen.append(cmd), (0, "{}", ""))[1])
    f = F.Fetcher(tmp_path, sleep_range=(0, 0), probe_sleep=(0, 0), cmd=["yt-dlp"])
    f._run("metadata", ["--dump-json", "x"], 10)
    cmd = seen[0]
    assert not any(x.startswith("--cookies") for x in cmd)
    assert cmd.count("--proxy") == 1 and cmd[cmd.index("--proxy") + 1] == ""


@pytest.mark.parametrize("rc", [126, 127])
def test_bad_ytdlp_binary_raises(tmp_path, monkeypatch, rc):
    monkeypatch.setattr(F, "run_cmd", lambda cmd, timeout=600: (rc, "", "không tìm thấy /home/u/bin/yt-dlp"))
    f = F.Fetcher(tmp_path, sleep_range=(0, 0), probe_sleep=(0, 0), cmd=["/home/u/bin/yt-dlp"])
    with pytest.raises(RuntimeError, match="yt-dlp không chạy được") as ei:
        f._run("metadata", ["x"], 10)
    assert "/home/u" not in str(ei.value)


def test_nonexistent_ytdlp_path_raises(tmp_path):
    f = F.Fetcher(tmp_path, sleep_range=(0, 0), probe_sleep=(0, 0), cmd=["/nonexistent/yt-dlp"])
    with pytest.raises(RuntimeError):
        f.probe("abcdefghijk")


@pytest.mark.parametrize("raw,leak", [("from 2001:db8::1 now", "2001:db8"), ("via 2607:f8b0:4005:80b::200e.", "f8b0"),
                                      ("lo ::1 x", "::1"), ("full 2001:0db8:85a3:0000:0000:8a2e:0370:7334", "8a2e"),
                                      ("mail owner.name+yt@example.com.vn", "example"),
                                      ("open /Users/someone/x.wav failed", "someone")])
def test_sanitize_ipv6_email_path(raw, leak):
    assert leak not in F.sanitize(raw)


def test_sanitize_keeps_timestamps():
    assert F.sanitize("at 12:34:56 on 2026-12-14 03:00:00") == "at 12:34:56 on 2026-12-14 03:00:00"


def _fake_ytdlp(tmp_path, stderr="", stdout="", rc=0, make=()):
    """yt-dlp giả: ghi argv vào calls.jsonl; lệnh tải media (-o, không --skip-download) tạo các file `make` cạnh -o."""
    log = tmp_path / "calls.jsonl"
    script = tmp_path / "fake_ytdlp.py"
    script.write_text(
        "import json, os, sys\n"
        f"open({str(log)!r}, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
        "a = sys.argv[1:]\n"
        "if '-o' in a and '--skip-download' not in a:\n"
        "    d = os.path.dirname(a[a.index('-o') + 1])\n"
        f"    for n in {list(make)!r}:\n"
        "        open(os.path.join(d, n), 'wb').write(b'x' * 10)\n"
        f"sys.stdout.write({stdout!r}); sys.stderr.write({stderr!r}); sys.exit({rc})\n")
    return [sys.executable, str(script)], log


def test_fetch_media_rc_nonzero_rejects_intermediate_stream(tmp_path):
    cmd, _ = _fake_ytdlp(tmp_path, stderr="ERROR: Postprocessing: audio failed\n", rc=1, make=["media.f136.mp4"])
    f = F.Fetcher(tmp_path / "w", sleep_range=(0, 0), probe_sleep=(0, 0), cmd=cmd)
    r = f.fetch("abcdefghijk", {"id": "abcdefghijk"}, "short", want_media=True, allow_auto_sub=False)
    assert r["media"] is None and any("tải media lỗi" in n for n in r["notes"])


def test_fetch_media_ignores_stale_file_and_picks_final(tmp_path):
    stale = tmp_path / "w" / "abcdefghijk" / "media.mp4"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(b"old")
    cmd, _ = _fake_ytdlp(tmp_path, rc=1)
    f = F.Fetcher(tmp_path / "w", sleep_range=(0, 0), probe_sleep=(0, 0), cmd=cmd)
    r = f.fetch("abcdefghijk", {"id": "abcdefghijk"}, "short", want_media=True, allow_auto_sub=False)
    assert r["media"] is None and not stale.exists()
    cmd, _ = _fake_ytdlp(tmp_path, rc=0, make=["media.f136.mp4", "media.mp4"])
    f = F.Fetcher(tmp_path / "w", sleep_range=(0, 0), probe_sleep=(0, 0), cmd=cmd)
    r = f.fetch("abcdefghijk", {"id": "abcdefghijk"}, "short", want_media=True, allow_auto_sub=False)
    assert r["media"].endswith("/media.mp4")


def test_probe_bot_check_raises_once_no_retry(tmp_path):
    cmd, log = _fake_ytdlp(tmp_path, stderr=BOT + "\n", rc=1)
    f = F.Fetcher(tmp_path / "work", sleep_range=(0, 0), probe_sleep=(0, 0), cmd=cmd)
    with pytest.raises(F.BotBlocked) as e:
        f.probe("abcdefghijk")
    assert e.value.stage == "metadata"
    calls = [json.loads(x) for x in log.read_text().splitlines()]
    assert len(calls) == 1 and f.requests == 1
    a = calls[0]
    assert "--no-cookies" in a and a[a.index("--proxy") + 1] == "" and "-J" in a and "--skip-download" in a


def test_probe_ok_and_unavailable(tmp_path):
    cmd, _ = _fake_ytdlp(tmp_path, stdout=json.dumps({"id": "abcdefghijk", "duration": 42}))
    f = F.Fetcher(tmp_path / "w", sleep_range=(0, 0), probe_sleep=(0, 0), cmd=cmd)
    assert f.probe("abcdefghijk")["duration"] == 42
    cmd, _ = _fake_ytdlp(tmp_path, stderr="ERROR: [youtube] x: Video unavailable\n", rc=1)
    f = F.Fetcher(tmp_path / "w", sleep_range=(0, 0), probe_sleep=(0, 0), cmd=cmd)
    assert f.probe("abcdefghijk") is None


def test_fetch_subtitle_429_stops(tmp_path):
    cmd, log = _fake_ytdlp(tmp_path, stderr="WARNING: Unable to download video subtitles: HTTP Error 429\n", rc=0)
    f = F.Fetcher(tmp_path / "w", sleep_range=(0, 0), probe_sleep=(0, 0), cmd=cmd)
    with pytest.raises(F.BotBlocked):
        f.fetch("abcdefghijk", {"id": "abcdefghijk", "subtitles": {"vi": [{}]}}, "short", want_media=True,
                allow_auto_sub=False)
    calls = [json.loads(x) for x in log.read_text().splitlines()]
    assert len(calls) == 1                              # không đi tiếp sang bước media
    assert "--write-subs" in calls[0] and "--load-info-json" in calls[0]


def test_fetch_no_media_mode_and_long_sections(tmp_path):
    cmd, log = _fake_ytdlp(tmp_path)
    f = F.Fetcher(tmp_path / "w", sleep_range=(0, 0), probe_sleep=(0, 0), cmd=cmd)
    r = f.fetch("abcdefghijk", {"id": "abcdefghijk"}, "long", want_media=False, allow_auto_sub=True)
    assert r["media"] is None and any("không tải media" in n for n in r["notes"])
    assert len(log.read_text().splitlines()) == 1
    f.fetch("abcdefghijk", {"id": "abcdefghijk"}, "long", want_media=True, allow_auto_sub=True)
    last = json.loads(log.read_text().splitlines()[-1])
    assert last[last.index("--download-sections") + 1] == "*0-300"
    assert "height<=720" in last[last.index("-f") + 1]


def test_cleanup_media(tmp_path):
    old = tmp_path / "vid" / "media.mp4"
    old.parent.mkdir()
    old.write_bytes(b"x")
    new = tmp_path / "vid2" / "media.mp4"
    new.parent.mkdir()
    new.write_bytes(b"x")
    past = time.time() - 49 * 3600
    os.utime(old, (past, past))
    assert F.cleanup_media(tmp_path) == 1
    assert not old.exists() and not old.parent.exists() and new.exists()
