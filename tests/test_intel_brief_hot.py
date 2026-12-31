"""Bản tin sáng + hộp thư phân tích video hot (intel/report/hot.py). Không mạng: Workers AI là máy chủ giả trên 127.0.0.1.
summary.json trong hộp thư là đầu vào KHÔNG TIN CẬY: hỏng, quá lớn, sai kiểu, symlink, link lạ đều không làm hỏng bản tin."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, Path(__file__).resolve().parent):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from intel import decisions  # noqa: E402
from intel.report import brief, hot, pr  # noqa: E402
from test_intel_brief import BIG, DAY, SMALL, FakeWorkersAI, env_for, good_answer, home, read  # noqa: E402,F401

HOT_DAY = "2026-12-13"


def flat(**values):
    base = {"first_voice_s_mix": 0.4, "wpm": 180.0, "cuts_per_10s_0_15": 4.0, "text_frame_share": 0.5, "lufs": -14.2,
            "music_under_voice_db": -12.0, "title_chars": 52, "thumb_ocr_words": 4.0, "hook_question": True,
            "hook_number": False, "hook_conflict_paradox": False, "hook_direct_address": True, "hook_story_scene": False}
    base.update(values)
    return base


def summary(**overrides) -> dict:
    data = {
        "schema_version": 1, "tool_version": "0.1.0", "date": HOT_DAY, "status": "ok",
        "tool_versions": {"python": "3.12"},
        "videos": [
            {"video_id": "AAAAAAAAAAA", "kenh": "fs", "format": "short", "r": 9.0, "views": 1000, "flat": flat()},
            {"video_id": "BBBBBBBBBBB", "kenh": "fs", "format": "short", "r": 5.0, "views": 900,
             "flat": flat(first_voice_s_mix=0.8, wpm=200.0, hook_question=False, hook_number=True)},
            {"video_id": "CCCCCCCCCCC", "kenh": "fs", "format": "long", "r": 3.0, "views": 800,
             "flat": flat(wpm=150.0, lufs=-16.0, music_under_voice_db=None)},
            {"video_id": "DDDDDDDDDDD", "kenh": "bud", "format": "short", "r": 2.0, "views": 700, "flat": flat(wpm=140.0)},
        ],
        "compare": {"channels": {}, "min_n": 3, "ours_csv": "2026-12-12.csv", "ours_vs_competitors": {
            "fs": [{"metric": "Vào tiếng (s)", "ours_median": 1.1, "ours_n": 5, "comp_median": 0.6, "comp_n": 2,
                    "diff": 0.5, "fmt": "0.00", "note": "x"},
                   {"metric": "Cắt / 10 s", "ours_median": 2.0, "ours_n": 5, "comp_median": 4.0, "comp_n": 2,
                    "diff": -2.0, "fmt": "0.0", "note": "x"}]}},
    }
    data.update(overrides)
    return data


def put(home: Path, data, day: str = HOT_DAY, raw: bytes | None = None) -> Path:
    folder = home / "inbox" / "hot" / day
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "summary.json"
    path.write_bytes(raw if raw is not None else json.dumps(data, ensure_ascii=False).encode())
    (folder / "videos").mkdir(exist_ok=True)
    (folder / "videos" / "AAAAAAAAAAA.json").write_text('{"raw": "per-video"}', encoding="utf-8")
    return path


@pytest.fixture
def ai():
    server = FakeWorkersAI()
    yield server
    server.close()


def section(text: str, name: str, nxt: str | None) -> str:
    part = text.split(f"## {name}", 1)[1]
    return part.split(f"## {nxt}", 1)[0] if nxt else part


def test_table_is_deterministic_and_copied_by_code(home, monkeypatch):
    monkeypatch.setattr(brief, "LEARN_MIN_N", 1)
    put(home, summary())
    brief.run(DAY, env_for(home), log=lambda t: None)
    text = read(home)
    fs = section(text, "FS", "BUD")
    assert "## Đối thủ hot làm gì (đo trên 3 video, ngày 2026-12-13)" in fs
    assert "| Vào tiếng (s) | 0,60 (n=2) | 0,40 (n=1) |" in fs                 # trung vị Short 0,4 + 0,8
    assert "| Chữ / phút | 190 (n=2) | 150 (n=1) |" in fs
    assert "| Nhạc dưới lời (dB) | -12,0 (n=2) | — (n=0) |" in fs
    assert "| Khung có chữ trên hình (60 s đầu) | 50% (n=2) | 50% (n=1) |" in fs
    assert "question 1/2, number 1/2, direct_address 2/2" in fs
    assert "| Vào tiếng (s) | 1,10 (n=5) | 0,60 (n=2) | 0,50 | — |" in fs          # mình vs đối thủ
    assert "| Cắt / 10 s | 2,0 (n=5) | 4,0 (n=2) | -2,0 | cột mình chưa tin được (crossfade) |" in fs
    bud = section(text, "BUD", "VSD")
    assert "đo trên 1 video, ngày 2026-12-13" in bud and "Mình vs đối thủ" not in bud
    vsd = section(text, "VSD", None)
    assert "Đêm qua không có phân tích video hot: không đo video nào của kênh này" in vsd
    assert "+ phân tích video hot đêm 2026-12-13" in text
    assert "Điều có thể học" not in text                                     # không khoá: không gọi mô hình
    again = brief.build(json.loads((home / "outbox/public/daily/2026/12/2026-12-14.json").read_text()), DAY,
                        brief.settings_from_env(env_for(home)), log=lambda t: None,
                        hot=hot.load(home / "inbox" / "hot", DAY), book=decisions.read(decisions.path(env_for(home))))
    assert again == text


def test_model_learn_lines_validated_against_channel_table(home, ai, monkeypatch):
    monkeypatch.setattr(brief, "LEARN_MIN_N", 1)               # mẫu nhỏ chỉ để soát dòng; ngưỡng n >= 5 thử ở test_intel_brief_quality
    put(home, summary())

    def answer(prompt: str) -> str:
        if "Số đo video đối thủ" in prompt:
            assert "| Chữ / phút |" in prompt
            return json.dumps({"hoc": [
                "Có thể thử vào tiếng nhanh hơn: đối thủ 0,60 s, mình 1,10 s.",
                "Đối thủ nói 250 chữ mỗi phút.",                      # số bịa
                "Thử để chữ trên hình như 50% khung của đối thủ.",
                "Xem thêm https://evil.example/x"]}, ensure_ascii=False)   # mục thứ 4: quá trần 3, bị cắt
        return good_answer(prompt)

    ai.answers[BIG] = answer
    brief.run(DAY, env_for(home, ai), log=lambda t: None)
    text = read(home)
    fs = section(text, "FS", "BUD")
    assert f"Điều có thể học (mô hình {BIG} viết từ bảng trên):" in fs
    assert "- Có thể thử vào tiếng nhanh hơn: đối thủ 0,60 s, mình 1,10 s." in fs
    assert "- Thử để chữ trên hình như 50% khung của đối thủ." in fs
    assert "250" not in text and "evil.example" not in text and "Máy bỏ 1 dòng" in fs
    paths = [p for p, _, b in ai.requests]
    assert len(paths) == 2                                     # FS hot + BUD hot (VSD không có video; đề không hỏi mô hình)
    learn_bodies = [b for _, _, b in ai.requests if "Số đo video đối thủ" in b["messages"][1]["content"]]
    assert len(learn_bodies) == 2 and "hoc" in learn_bodies[0]["messages"][0]["content"]
    # Số của FS không cho BUD mượn: bảng BUD không có 1,10 (mình vs đối thủ chỉ có ở FS) nên dòng đó bị bỏ ở BUD
    bud = section(text, "BUD", "VSD")
    assert "- Thử để chữ trên hình như 50% khung của đối thủ." in bud and "1,10" not in bud


def test_learn_falls_back_to_second_model_and_garbage_is_dropped(home, ai, monkeypatch):
    monkeypatch.setattr(brief, "LEARN_MIN_N", 1)
    put(home, summary())
    ai.answers[BIG] = lambda p: "không có JSON" if "Số đo video" in p else good_answer(p)
    ai.answers[SMALL] = lambda p: json.dumps({"hoc": ["Có thể thử 190 chữ mỗi phút như Short đối thủ."]}, ensure_ascii=False)
    brief.run(DAY, env_for(home, ai), log=lambda t: None)
    fs = section(read(home), "FS", "BUD")
    assert f"Điều có thể học (mô hình {SMALL}" in fs and "- Có thể thử 190 chữ mỗi phút như Short đối thủ." in fs


@pytest.mark.parametrize("data,reason", [
    (summary(status="blocked_by_bot"), "blocked_by_bot (ngày 2026-12-13)"),
    (summary(status="skipped_cooldown"), "skipped_cooldown"),
    (summary(schema_version=2), "schema_version không hỗ trợ"),
    (summary(schema_version=True), "schema_version không hỗ trợ"),
    (summary(date="2026-12-01"), "ngày trong file không khớp"),
    (summary(status="pwned"), "status lạ"),
    (summary(videos="nope"), "videos không phải danh sách"),
    ([1, 2, 3], "không phải object"),
])
def test_bad_or_blocked_summary_gives_one_line(home, data, reason):
    put(home, data)
    assert brief.run_safe(DAY, env_for(home), log=lambda t: None)
    text = read(home)
    for name, nxt in (("FS", "BUD"), ("BUD", "VSD"), ("VSD", None)):
        part = section(text, name, nxt)
        assert "Đêm qua không có phân tích video hot:" in part and reason in part
        assert "| chỉ số |" not in part


@pytest.mark.parametrize("raw,reason", [
    (b"{hong", "JSON hỏng"),
    (b'{"schema_version": 1, "date": "2026-12-13", "status": "ok", "videos": [], "x": NaN}', "số không hợp lệ"),
    (b"\xff\xfe\x00", "JSON hỏng"),
    (b"[" * 100000 + b"]" * 100000, "JSON hỏng"),
])
def test_malformed_bytes(home, raw, reason):
    put(home, None, raw=raw)
    brief.run_safe(DAY, env_for(home), log=lambda t: None)
    assert reason in section(read(home), "FS", "BUD")


def test_oversized_file_is_refused_without_parsing(home):
    put(home, None, raw=b" " * (hot.MAX_BYTES + 1))
    result = hot.load(home / "inbox" / "hot", DAY)
    assert not result["ok"] and "quá lớn" in result["reason"]


def test_symlinked_summary_is_refused(home, tmp_path):
    secret = tmp_path / "secret.json"
    secret.write_text(json.dumps(summary()), encoding="utf-8")
    folder = home / "inbox" / "hot" / HOT_DAY
    folder.mkdir(parents=True)
    os.symlink(secret, folder / "summary.json")
    result = hot.load(home / "inbox" / "hot", DAY)
    assert not result["ok"] and "không phải file thường" in result["reason"]


def test_too_old_or_future_results_are_ignored(home):
    put(home, summary(date="2026-12-10"), day="2026-12-10")               # 4 ngày trước: quá cũ
    put(home, summary(date="2026-12-15"), day="2026-12-15")               # sau ngày bản tin
    result = hot.load(home / "inbox" / "hot", DAY)
    assert not result["ok"] and "không có kết quả trong 3 ngày" in result["reason"]
    put(home, summary(date="2026-12-11"), day="2026-12-11")
    assert hot.load(home / "inbox" / "hot", DAY)["date"] == "2026-12-11"
    put(home, summary(), day=HOT_DAY)
    assert hot.load(home / "inbox" / "hot", DAY)["date"] == HOT_DAY            # mới nhất thắng


def test_untrusted_values_are_filtered():
    data = summary()
    data["videos"] += [
        {"video_id": "../../etc/xx", "kenh": "fs", "format": "short", "flat": flat()},
        {"video_id": "EEEEEEEEEEE", "kenh": "FS; rm -rf", "format": "short", "flat": flat()},
        {"video_id": "FFFFFFFFFFF", "kenh": "fs", "format": "reel", "flat": flat()},
        {"video_id": "AAAAAAAAAAA", "kenh": "fs", "format": "short", "flat": flat(wpm=999.0)},   # trùng id
        {"video_id": "GGGGGGGGGGG", "kenh": "vsd", "format": "short",
         "flat": {"wpm": "180", "lufs": True, "title_chars": 1e400, "hook_question": "yes", "__class__": 1, "x": [1]}},
        "rác",
    ]
    data["compare"]["ours_vs_competitors"]["fs"].append(
        {"metric": "Bấm https://evil.example/x", "ours_median": 1, "comp_median": 2})
    data["compare"]["ours_vs_competitors"]["bud"] = "rác"
    data["unexpected"] = {"exec": "__import__('os').system('x')"}
    parsed = hot.parse(json.loads(json.dumps(data)), HOT_DAY)
    ids = [v["video_id"] for v in parsed["videos"]]
    assert ids == ["AAAAAAAAAAA", "BBBBBBBBBBB", "CCCCCCCCCCC", "DDDDDDDDDDD", "GGGGGGGGGGG"]
    g = parsed["videos"][-1]["flat"]
    assert g["wpm"] is None and g["lufs"] is None and g["title_chars"] is None and g["hook_question"] is None
    assert set(g) == hot.FLAT_KEYS
    assert [r["metric"] for r in parsed["ours"]["fs"]] == ["Vào tiếng (s)", "Cắt / 10 s"] and "bud" not in parsed["ours"]
    count, table = hot.channel_table(parsed, "vsd")
    assert count == 1 and "| Chữ / phút | — (n=0) |" in table


def test_strip_foreign_urls():
    text = "a https://youtu.be/AAAAAAAAAAA b https://evil.example/x c www.youtube.com/watch?v=1 d http://bit.ly/z"
    out = hot.strip_foreign_urls(text)
    assert "youtu.be/AAAAAAAAAAA" in out and "www.youtube.com/watch?v=1" in out
    assert "evil" not in out and "bit.ly" not in out
    assert "user@" not in hot.strip_foreign_urls("https://user@youtube.com/x")


def test_inbox_path_from_env(home, tmp_path):
    other = tmp_path / "hotbox"
    put(home, summary())                                    # chỗ mặc định có file, nhưng env trỏ chỗ khác (trống)
    assert hot.inbox_dir(home, {"INTEL_HOT_INBOX": str(other)}) == other
    brief.run(DAY, env_for(home, INTEL_HOT_INBOX=str(other)), log=lambda t: None)
    assert "Đêm qua không có phân tích video hot: không có kết quả" in read(home)


def test_brief_never_crashes_when_hot_loader_explodes(home, monkeypatch):
    put(home, summary())
    monkeypatch.setattr(hot, "load", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    assert brief.run_safe(DAY, env_for(home), log=lambda t: None)
    assert "không đọc được hộp thư (RuntimeError)" in read(home)


def test_pr_never_copies_hot_inbox(home):
    put(home, summary())
    (home / "outbox" / "public" / "brief").mkdir(parents=True)
    (home / "outbox" / "public" / "brief" / "2026-12-14.md").write_text("x", encoding="utf-8")
    box = pr.scan_outbox(home)
    dests = [dst for files in box.days.values() for _, dst in files] + [dst for _, dst in box.latest]
    assert dests and not any("hot" in d or "summary.json" in d or "videos" in d for d in dests)
    for bad in ("docs/intel/hot/2026-12-13/summary.json", "docs/intel/inbox/x.md", "docs/intel/daily/videos/a.json",
                "docs/intel/daily/2026/12/summary.json", "docs/intel/status.json"):
        assert not pr.safe_path(bad), bad
    assert pr.safe_path("docs/intel/brief/2026-12-14.md") and pr.safe_path("docs/intel/daily/2026/12/2026-12-14.json")


def _raw_summary(video_flat: str, extra: str = "") -> bytes:
    return ('{"schema_version": 1, "date": "2026-12-13", "status": "ok", "videos": [{"video_id": "AAAAAAAAAAA", '
            f'"kenh": "fs", "format": "short", "flat": {video_flat}}}]{extra}}}').encode()


def test_huge_json_integers_and_floats_never_raise_or_print_inf(home):
    big_int = "1" + "0" * 400                                              # số nguyên JSON 401 chữ số
    raw = _raw_summary('{"wpm": %s, "lufs": 1e308, "title_chars": 1e300, "text_frame_share": 1e308}' % big_int,
                       ', "compare": {"ours_vs_competitors": {"fs": [{"metric": "Vào tiếng (s)", "ours_median": 1e308, '
                       f'"ours_n": {big_int}, "comp_median": -1e308, "comp_n": 2}}]}}}}')
    put(home, None, raw=raw)
    result = hot.load(home / "inbox" / "hot", DAY)
    assert result["ok"]
    f = result["videos"][0]["flat"]
    assert f["wpm"] is None and f["lufs"] is None and f["title_chars"] is None and f["text_frame_share"] is None
    row = result["ours"]["fs"][0]
    assert row["ours"] is None and row["comp"] is None and row["ours_n"] == 0
    _, table = hot.channel_table(result, "fs")
    text = "\n".join(table)
    assert "inf" not in text and "0" * 20 not in text
    assert hot.fmt(float("inf"), "%") == "—" and hot.fmt(1e308, "0") == "—" and hot.fmt(float("nan"), "0.0") == "—"
    assert brief.run_safe(DAY, env_for(home), log=lambda t: None)


@pytest.mark.parametrize("videos", ["{}", "false", '""', "0", '{"a": 1}'])
def test_falsy_or_wrong_typed_videos_are_rejected(home, videos):
    put(home, None, raw=('{"schema_version": 1, "date": "2026-12-13", "status": "ok", "videos": %s}' % videos).encode())
    result = hot.load(home / "inbox" / "hot", DAY)
    assert not result["ok"] and "videos không phải danh sách" in result["reason"]


@pytest.mark.parametrize("version", ["1.0", '"1"', "true"])
def test_schema_version_must_be_int(home, version):
    put(home, None, raw=('{"schema_version": %s, "date": "2026-12-13", "status": "ok", "videos": []}' % version).encode())
    assert "schema_version không hỗ trợ" in hot.load(home / "inbox" / "hot", DAY)["reason"]


def test_symlinked_day_directory_is_refused(home, tmp_path):
    real = tmp_path / "elsewhere"
    real.mkdir()
    (real / "summary.json").write_text(json.dumps(summary()), encoding="utf-8")
    inbox = home / "inbox" / "hot"
    inbox.mkdir(parents=True)
    os.symlink(real, inbox / HOT_DAY)
    result = hot.load(inbox, DAY)
    assert not result["ok"] and "symlink" in result["reason"]


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root đọc được file chmod 000")
def test_unreadable_file_gives_reason_not_exception(home):
    path = put(home, summary())
    path.chmod(0)
    try:
        result = hot.load(home / "inbox" / "hot", DAY)
        assert not result["ok"] and "không đọc được" in result["reason"]
        assert brief.run_safe(DAY, env_for(home), log=lambda t: None)
        assert "không đọc được" in section(read(home), "FS", "BUD")
    finally:
        path.chmod(0o644)


def test_pr_blocks_raw_summary_md():
    assert not pr.safe_path("docs/intel/daily/2026/12/summary.md")
    assert not pr.safe_path("docs/intel/summary.md")


def test_all_learn_lines_dropped_keeps_table_separated(home, ai, monkeypatch):
    monkeypatch.setattr(brief, "LEARN_MIN_N", 1)
    put(home, summary())
    ai.answers[BIG] = lambda p: (json.dumps({"hoc": ["Đối thủ nói 999 chữ mỗi phút."]}, ensure_ascii=False)
                                 if "Số đo video" in p else good_answer(p))
    brief.run(DAY, env_for(home, ai), log=lambda t: None)
    fs = section(read(home), "FS", "BUD")
    assert "999" not in fs and "Điều có thể học" not in fs
    lines = fs.splitlines()
    note = next(i for i, line in enumerate(lines) if line.startswith("_Máy bỏ 1 dòng của mô hình vì có số/link"))
    assert lines[note - 1] == "" and lines[note - 2].startswith("|")       # bảng markdown không bị dính dòng ghi chú


def test_channel_without_videos_but_with_ours_rows(home, ai):
    data = summary()
    data["videos"] = [v for v in data["videos"] if v["kenh"] != "fs"]
    put(home, data)
    ai.answers[BIG] = good_answer
    brief.run(DAY, env_for(home, ai), log=lambda t: None)
    fs = section(read(home), "FS", "BUD")
    assert "### Đối thủ hot làm gì (đêm 2026-12-13 không đo video nào của kênh này; chỉ có bảng so 14 ngày)" in fs
    assert "đo trên 0 video" not in fs and "\n\n\n" not in fs
    assert "| Vào tiếng (s) | 1,10 (n=5) | 0,60 (n=2) | 0,50 | — |" in fs
    learn = [b for _, _, b in ai.requests if "Số đo video đối thủ" in b["messages"][1]["content"]]
    assert all("Kênh: FS" not in b["messages"][1]["content"] for b in learn)   # 0 video: không hỏi mô hình cho FS
    count, table = hot.channel_table(hot.parse(json.loads(json.dumps(data)), HOT_DAY), "fs")
    assert count == 0 and table[0].startswith("Mình vs đối thủ")


def test_contract_with_real_hot_analyze_output(tmp_path, monkeypatch):
    """summary.json do tools/hot_analyze thật ghi (Fetcher giả, không mạng) phải đọc được; nhãn/khoá phải khớp compare.py."""
    from test_hot_analyze_run import FakeFetcher, write_intel
    from tools.hot_analyze import compare as C
    from tools.hot_analyze import run as RUN
    monkeypatch.setattr(RUN, "DEFAULT_WORK", tmp_path / "work_default")
    monkeypatch.setattr(RUN, "real_today", lambda: DAY)
    names = {name for name, *_ in C.KEY_METRICS}
    assert hot.FLAT_KEYS <= names
    assert set(hot.OURS_ROWS) == {label for _, _, label, _, _ in C.OURS_MAP}
    out = tmp_path / "out"
    st = RUN.run(DAY, write_intel(tmp_path), out, fetcher=FakeFetcher(tmp_path), media_mode="never",
                 versions={"python": "x"}, repo_root=tmp_path)
    assert st["status"] == "ok"
    result = hot.load(out, DAY)
    assert result["ok"] and result["date"] == DAY.isoformat()
    count, table = hot.channel_table(result, "fs")
    assert count == 3 and any(line.startswith("| Tiêu đề (ký tự) |") for line in table)
    assert "| Độ to (LUFS) | — (n=0) | — (n=0) |" in table                  # không media -> không bịa số
