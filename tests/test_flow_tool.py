"""Test phần thuần của tools/flow/flowloop.py: không mạng, không MCP, không Chrome."""
import importlib.util
import json
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "tools" / "flow" / "flowloop.py"
_spec = importlib.util.spec_from_file_location("flowloop", _P)
fl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fl)

URL = "https://flow.google.com/project/abc-123"


def cfg(env=None, argv=()):
    e = {"FLOW_PROJECT_URL": URL, "FLOW_LIB": "/tmp/fl"}
    e.update(env or {})
    return fl.load_config(env=e, argv=list(argv), today="2026-12-10")


def test_defaults():
    c = cfg()
    assert c["model"] == "nano banana 3"
    assert c["day_budget"] == 50 and c["clip_budget"] == 10
    assert c["mcp_cmd"] == ["browsentic", "mcp"]
    assert c["ledger"].endswith("credits_2026-12-10.jsonl")
    assert c["out"].endswith("2026-12-10")


def test_env_overrides():
    c = cfg({"FLOW_MCP_CMD": "ssh box browsentic mcp", "FLOW_DAILY_CREDITS": "30",
             "FLOW_CLIP_CREDITS": "10", "FLOW_MODEL": "Nano Banana Pro", "FLOW_BATCH": "b.md"})
    assert c["mcp_cmd"] == ["ssh", "box", "browsentic", "mcp"]
    assert c["day_budget"] == 30
    assert c["model"] == "nano banana pro"
    assert c["batch"] == "b.md"


def test_args_beat_env_and_nums():
    c = cfg({"FLOW_BATCH": "env.md"}, ["11", "12", "--batch", "arg.md", "--out", "o"])
    assert c["batch"] == "arg.md" and c["out"] == "o" and c["nums"] == [11, 12]


def test_bad_int_env():
    with pytest.raises(SystemExit):
        cfg({"FLOW_DAILY_CREDITS": "abc"})


def test_project_url_required():
    c = fl.load_config(env={}, argv=["--batch", "b.md"], today="2026-12-10")
    assert any("FLOW_PROJECT_URL" in e for e in fl.validate_config(c))
    assert fl.validate_config(cfg(argv=["--batch", "b.md"])) == []


def test_validate_modes():
    assert any("--queue" in e for e in fl.validate_config(cfg(argv=["--video"])))
    assert fl.validate_config(cfg(argv=["--video", "--queue", "q.md"])) == []
    assert any("--batch" in e for e in fl.validate_config(cfg()))
    assert any("lớn hơn" in e for e in fl.validate_config(cfg({"FLOW_CLIP_CREDITS": "60"}, ["--batch", "b"])))


def test_project_id():
    assert fl.project_id(URL + "/") == "abc-123"


BATCH = """# lô
## chung011 — cảnh một
- Prompt (tiếng Anh): A quiet harbor at dawn.
- Tags: a
- Khung: 16:9

## chung012 — cảnh hai
- Tags: không có prompt

## chung013 — cảnh ba
- Prompt (tiếng Anh): Old map on a table.
"""


def test_parse_batch():
    got = fl.parse_batch(BATCH)
    assert got == [("chung011", 11, "A quiet harbor at dawn."), ("chung013", 13, "Old map on a table.")]


QUEUE = """## clip01 — mở đầu
- Prompt (tiếng Anh): Slow push-in on a ledger.
- Dùng cho: long-a

## clip02 — giữa
- Prompt (tiếng Anh): Rain on a window.
- Dùng cho: long-a
"""


def test_parse_clips():
    assert fl.parse_clips(QUEUE) == [("clip01", "Slow push-in on a ledger."), ("clip02", "Rain on a window.")]


def test_ledger_total(tmp_path):
    p = tmp_path / "l.jsonl"
    assert fl.ledger_total(str(p)) == 0
    p.write_text("\n".join(json.dumps({"clip": "c%d" % i, "credits": 10}) for i in range(3)) + "\n\n", encoding="utf-8")
    assert fl.ledger_total(str(p)) == 30


def test_credit_cap():
    assert fl.credit_decision(10, 40, 10, 50) == (True, "")
    ok, why = fl.credit_decision(10, 41, 10, 50)
    assert not ok and "day budget" in why
    ok, why = fl.credit_decision(20, 0, 10, 50)
    assert not ok and "per-clip" in why
    assert fl.credit_decision(10, 50, 10, 50)[0] is False


def test_stop_phrases():
    for p in ("unusual activity", "captcha", "quota", "limit reached", "sign in"):
        assert fl.text_hits_stop("Some text " + p.upper() + " here") == p
    assert fl.text_hits_stop("all good, generating 42%") is None


def test_failed_only_counts_new_tiles():
    old = "Failed The video failed to load. retry"
    assert fl.text_hits_stop(old) is None                      # chưa đo mốc: không xét failed
    base = old.lower().count("failed")
    assert fl.text_hits_stop(old, base) is None                # ô lỗi cũ không làm dừng
    assert fl.text_hits_stop(old + " Failed oops", base) == "failed"   # ô lỗi mới sinh thì dừng
    assert fl.text_hits_stop("QUOTA", base) == "quota"


def test_parse_video_settings_new_ui():
    low = ("image\nvideocam\nvideo\ncrop_free\nframes\ncrop_16_9\n16:9\ncrop_9_16\n9:16\n"
           "veo 3.1 - lite\narrow_drop_down\nx1\nx2\nx3\nx4\ngenerating will use 10 credits")
    assert fl.parse_video_settings(low) == (10, None)


def test_parse_video_settings_rejects():
    cr, why = fl.parse_video_settings("videocam video 16:9 veo 3.1 - fast will use 20 credits")
    assert cr is None and "mismatch" in why
    assert fl.parse_video_settings("videocam veo 3.1 - lite 9:16 will use 10 credits")[0] is None


def test_duplicate_of(tmp_path):
    d = tmp_path / "clips"
    d.mkdir()
    (d / "clip01.mp4").write_bytes(b"AAA")
    (d / "clip02.mp4").write_bytes(b"BBB")
    new = tmp_path / "dl.mp4"
    new.write_bytes(b"BBB")
    assert fl.duplicate_of(str(new), str(d), "clip03") == "clip02"
    assert fl.duplicate_of(str(new), str(d), "clip02") is None  # ghi đè chính nó thì không tính
    new.write_bytes(b"CCC")
    assert fl.duplicate_of(str(new), str(d), "clip03") is None


# ---------------- F5: không ghi OK khi Flow tạo hỏng ----------------
class _FakeTime:
    def __init__(self):
        self.now = 1000.0

    def time(self):
        return self.now

    def sleep(self, s):
        self.now += s

    def strftime(self, *a):
        return "00:00:00"


class _FakeM:
    """MCP giả: `tiles` là dãy nhận dạng ô mới nhất theo từng lần hỏi; `on_download` ghi file vào thư mục Tải xuống."""
    def __init__(self, tiles, pct_text, on_download):
        self.tiles, self.pct_text, self.on_download = list(tiles), pct_text, on_download
        self.clicked = []
        self.pct_left = 0

    def call(self, name, **a):
        if name == "page_extractText":
            if "target" in a:
                return {}, "videocam veo 3.1 - lite 16:9 generating will use 10 credits"
            return {}, self._txt()
        return {}, ""

    def _txt(self):
        if self.pct_left > 0:
            self.pct_left -= 1
            return self.pct_text
        return "x1 idle"

    def click_sel(self, sel):
        self.clicked.append(sel)
        if sel == fl.GENERATE_BTN and "%" in self.pct_text:
            self.pct_left = 3  # tiến độ hiện 3 lần hỏi rồi hết

    def click_text(self, t, role=None):
        self.clicked.append(t)
        if t == "720p":
            self.on_download()

    def info(self):
        return '{"url": "x"}'

    def page_text(self):
        return self._txt()

    def shot(self, p):
        return False


def _ctx(tmp_path, monkeypatch, tiles, pct, content):
    ft = _FakeTime()
    monkeypatch.setattr(fl, "time", ft)
    c = cfg({"FLOW_LIB": str(tmp_path / "lib"), "FLOW_DOWNLOADS": str(tmp_path / "dl")},
            ["--video", "--queue", "q.md"])
    (tmp_path / "dl").mkdir()
    Path(c["clipdir"]).mkdir(parents=True)
    Path(c["ledger"]).parent.mkdir(parents=True, exist_ok=True)

    def on_dl():
        if content is not None:
            f = tmp_path / "dl" / "x.mp4"
            f.write_bytes(content)
            import os
            os.utime(f, (ft.now + 5, ft.now + 5))

    m = _FakeM(tiles, pct, on_dl)
    ctx = fl.Ctx(c, m)
    return ctx, m, c


def test_library_files_spans_all_days(tmp_path):
    c = cfg({"FLOW_LIB": str(tmp_path)})
    for day in ("2026-12-08", "2026-12-10"):
        d = tmp_path / "clips" / day
        d.mkdir(parents=True)
        (d / "clip01.mp4").write_bytes(b"A" + day.encode())
    got = fl.library_files(c, ".mp4")
    assert len(got) == 2
    new = tmp_path / "n.mp4"
    new.write_bytes(b"A2026-12-08")
    assert fl.duplicate_in_library(str(new), got).endswith("clip01.mp4")


def test_verify_download_cases(tmp_path):
    lib = tmp_path / "old.mp4"
    lib.write_bytes(b"OLD")
    with pytest.raises(fl.GenFail):
        fl.verify_download(str(tmp_path / "nope.mp4"), [str(lib)], "", "c")
    empty = tmp_path / "e.mp4"
    empty.write_bytes(b"")
    with pytest.raises(fl.GenFail, match="empty"):
        fl.verify_download(str(empty), [str(lib)], "", "c")
    assert not empty.exists()
    dup = tmp_path / "d.mp4"
    dup.write_bytes(b"OLD")
    with pytest.raises(fl.GenFail, match="same file"):
        fl.verify_download(str(dup), [str(lib)], "", "c")
    assert not dup.exists()
    ok = tmp_path / "ok.mp4"
    ok.write_bytes(b"NEW")
    fl.verify_download(str(ok), [str(lib)], "", "c")
    assert ok.exists()


def test_new_tile_appeared():
    assert fl.new_tile_appeared("a", "b") is True
    assert fl.new_tile_appeared("a", "a") is False
    assert fl.new_tile_appeared(None, "a") is None


def test_clip_fails_when_no_new_tile(tmp_path, monkeypatch):
    ctx, m, c = _ctx(tmp_path, monkeypatch, [], "x1 page 50%", b"PREV")
    ids = iter(["t1", "t1"])
    monkeypatch.setattr(fl, "tile_identity", lambda m: next(ids))
    with pytest.raises(fl.GenFail, match="no new tile"):
        fl.one_clip(ctx, "clip01", "p")
    assert not (Path(c["clipdir"]) / "clip01.mp4").exists()


def test_clip_never_started_not_counted(tmp_path, monkeypatch):
    # không thấy %, không đọc được nhận dạng ô -> không được coi là xong
    ctx, m, c = _ctx(tmp_path, monkeypatch, [], "x1 idle", b"X")
    with pytest.raises(fl.GenFail, match="never started"):
        fl.one_clip(ctx, "clip01", "p")


def test_clip_duplicate_of_older_day_fails(tmp_path, monkeypatch):
    ctx, m, c = _ctx(tmp_path, monkeypatch, [], "x1 page 50%", b"OLDCLIP")
    old = Path(c["lib"]) / "clips" / "2026-12-14"
    old.mkdir(parents=True)
    (old / "clip05.mp4").write_bytes(b"OLDCLIP")
    with pytest.raises(fl.GenFail, match="same file as clip05"):
        fl.one_clip(ctx, "clip01", "p")


def test_clip_ok_when_identity_unreadable(tmp_path, monkeypatch):
    # tile_identity trả None (mặc định), thấy %, file mới hợp lệ -> OK
    assert fl.tile_identity(None) is None
    ctx, m, c = _ctx(tmp_path, monkeypatch, [],  "x1 page 50%", b"BRANDNEW")
    fl.one_clip(ctx, "clip01", "p")
    assert (Path(c["clipdir"]) / "clip01.mp4").read_bytes() == b"BRANDNEW"


def test_clip_success_saves(tmp_path, monkeypatch):
    ctx, m, c = _ctx(tmp_path, monkeypatch, [], "x1 page 50%", b"FRESH")
    fl.one_clip(ctx, "clip01", "p")
    assert (Path(c["clipdir"]) / "clip01.mp4").read_bytes() == b"FRESH"


class _DetailM:
    """MCP giả cho màn chi tiết: Done chỉ có tác dụng sau `needs` lần bấm; Dismiss có thể ném lỗi."""
    def __init__(self, needs, dismiss_raises=False):
        self.needs, self.done_clicks, self.dismiss_raises = needs, 0, dismiss_raises
        self.keys = []

    def click_text(self, t, role=None):
        if t == "Dismiss" and self.dismiss_raises:
            raise RuntimeError("target_not_found")
        if t == "Done":
            self.done_clicks += 1

    def call(self, name, **a):
        if name == "page_pressKey":
            self.keys.append(a.get("key"))
        return {}, ""

    def page_text(self):
        if self.done_clicks >= self.needs:
            return "project grid"
        return "Done Hide history Animate Edit"


def test_leave_detail_first_try(monkeypatch):
    monkeypatch.setattr(fl, "time", _FakeTime())
    m = _DetailM(1, dismiss_raises=True)
    assert fl._leave_detail(m) is True
    assert m.done_clicks == 1 and m.keys == []


def test_leave_detail_retries_with_escape(monkeypatch):
    monkeypatch.setattr(fl, "time", _FakeTime())
    m = _DetailM(2)
    assert fl._leave_detail(m) is True
    assert m.done_clicks == 2 and m.keys == ["Escape"]


def test_leave_detail_gives_up(monkeypatch):
    monkeypatch.setattr(fl, "time", _FakeTime())
    m = _DetailM(99)
    assert fl._leave_detail(m) is False
    assert m.done_clicks == 3


def test_video_settings_leaves_detail_then_retries(tmp_path, monkeypatch):
    ctx, m, c = _ctx(tmp_path, monkeypatch, [], "x1 page 50%", b"X")
    calls = []
    seq = iter(["", "videocam veo 3.1 - lite 16:9 will use 10 credits x1"])
    monkeypatch.setattr(fl, "open_settings", lambda mm: next(seq))
    monkeypatch.setattr(fl, "_leave_detail", lambda mm: calls.append(1) or True)
    fl.video_settings(ctx)
    assert calls == [1]


def test_main_video_logs_fail_and_continues(tmp_path, monkeypatch, capsys):
    ctx, m, c = _ctx(tmp_path, monkeypatch, [], "x1 page 50%", b"FRESH")
    ids = iter(["t1", "t1", "t1", "t2"])  # clip01: trước/sau giống nhau -> FAIL; clip02: khác -> OK
    monkeypatch.setattr(fl, "tile_identity", lambda m: next(ids))
    q = tmp_path / "q.md"
    q.write_text("## clip01 — a\n- Prompt (tiếng Anh): one\n\n## clip02 — b\n- Prompt (tiếng Anh): two\n",
                 encoding="utf-8")
    c["queue"] = str(q)
    monkeypatch.setattr(fl, "VGAP", 0)
    fl.main_video(ctx)
    out = capsys.readouterr().out
    assert "FAIL clip01" in out and "OK clip02" in out and "OK clip01" not in out
    st = Path(c["status"]).read_text(encoding="utf-8")
    assert "DONE video (1 FAIL: clip01)" in st


def test_new_project_flag_and_env():
    c = fl.load_config(env={"FLOW_LIB": "/tmp/fl"}, argv=["--video", "--queue", "q.md", "--new-project"], today="2026-12-10")
    assert c["new_project"] and fl.validate_config(c) == []
    c = fl.load_config(env={"FLOW_LIB": "/tmp/fl", "FLOW_NEW_PROJECT": "1"}, argv=["--video", "--queue", "q.md"], today="2026-12-10")
    assert c["new_project"] and fl.validate_config(c) == []
    assert not cfg(argv=["--probe"])["new_project"]
    c = fl.load_config(env={"FLOW_LIB": "/tmp/fl", "FLOW_NEW_PROJECT": "0"}, argv=["--video", "--queue", "q.md"], today="2026-12-10")
    assert not c["new_project"] and any("FLOW_PROJECT_URL" in e for e in fl.validate_config(c))


def test_project_url_from_info():
    info = '{"document":{"url":"https://flow.google.com/project/abc-123?x=1","title":"t"}}'
    assert fl.project_url_from_info(info) == "https://flow.google.com/project/abc-123"
    assert fl.project_url_from_info('{"document":{"url":"https://flow.google.com/"}}') == ""
