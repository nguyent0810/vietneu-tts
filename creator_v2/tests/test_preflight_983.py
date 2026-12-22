"""#983: `build_long.py <t> check` / `verify`, `publish_long.py --check`, `sync_topic_to_node.py --pull` so khoá chương,
`tools/lead/state.py` dùng khoá chương. Dữ liệu giả trong thư mục tạm; không mạng, không ffmpeg, không render."""
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE / "motion" / "long"))
import build_long as B  # noqa: E402
import branch_gate  # noqa: E402
import factcheck_lint  # noqa: E402
import floor  # noqa: E402
import opening_gate  # noqa: E402
import preflight as PF  # noqa: E402
import publish_long as PL  # noqa: E402
import variety  # noqa: E402


def _load(rel, name):
    spec = importlib.util.spec_from_file_location(name, CODE / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sn = _load("tools/ops/sync_topic_to_node.py", "sync_node_983")
st = _load("tools/lead/state.py", "lead_state_983")

T = "cl-demo"
LINES = ["Bạn có tin không?", "Một câu thứ hai khá dài để đếm âm tiết.", "Câu ba.", "Câu bốn nữa đây nhé.", "Câu năm.", "Câu sáu cuối cùng."]


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / "data" / "long").mkdir(parents=True)
    (root / "output" / "long").mkdir(parents=True)
    eng = root / "motion" / "hf" / "assets" / "engine"
    eng.mkdir(parents=True)
    for f in ("casewide.js", "casewide.css", "beat.js", "beat.css"):
        (eng / f).write_text("/* " + f + " */", encoding="utf-8")
    (root / "motion" / "hf" / "compositions" / "long").mkdir(parents=True)
    for mod in (B, floor, opening_gate, factcheck_lint, variety):
        monkeypatch.setattr(mod, "ROOT", root)
    monkeypatch.setattr(B, "HF", root / "motion" / "hf")
    monkeypatch.setattr(variety, "LEDGER", root / "data" / "variety" / "ledger.json")
    monkeypatch.setattr(B, "_chapter_duration_ok", lambda video, data: True)
    return root


def write_topic(root, topic=T, spec=None, chapters=None):
    d = root / "data" / "long" / topic
    d.mkdir(parents=True, exist_ok=True)
    base = {"title": "Demo", "channel": "CL", "chapters": ["ch01"], "look": "classic"}
    if spec is not None:
        base.update(spec)
    (d / "spec.json").write_text(json.dumps(base, ensure_ascii=False), encoding="utf-8")
    chapters = chapters or {"ch01": basic_chapter()}
    for name, ch in chapters.items():
        (d / f"{name}.json").write_text(json.dumps(ch, ensure_ascii=False), encoding="utf-8")
    return d


def basic_chapter(scenes=None):
    return {"hud": {"k": "1", "t": "t"}, "lines": list(LINES),
            "scenes": scenes or [{"type": "chapter", "title": "x"},
                                 {"type": "org", "at": 1, "nodes": [{"label": "a"}, {"label": "b", "at": [3, None, 0, 0.0]}]},
                                 {"type": "kinetic", "at": 3, "items": [{"t": "x"}]},
                                 {"type": "kinectic", "at": 5}]}


def snapshot(root):
    """Danh sách file (kích thước, mtime) + thư mục. Bỏ -shm/-wal: mở SQLite WAL chỉ đọc cũng chạm file chỉ mục chia sẻ."""
    files = {p.relative_to(root).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns) for p in root.rglob("*")
             if p.is_file() and not p.name.endswith(("-shm", "-wal"))}
    return files, sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_dir())


def rows(rep, source=None, level=None):
    return [f for f in rep.findings if (source is None or source in f.source) and (level is None or f.level == level)]


# ------------------------------------------------------------------ check
def test_check_gathers_many_errors_in_one_run(env):
    write_topic(env)       # không có khối youtube, lời quá ngắn, org hiện trễ, loại cảnh gõ sai
    rep = PF.run_check(T, B)
    assert rows(rep, "đóng gói (spec.youtube)", PF.BLOCK), "thiếu khối youtube phải có một dòng"
    assert rows(rep, "floor", PF.BLOCK), "lời dưới sàn âm tiết phải có một dòng"
    assert any("sàn 5000" in f.message for f in rows(rep, "floor"))
    late = rows(rep, "late_first")
    assert late and "org" in late[0].message and "ước lượng" in late[0].message
    assert late[0].level == PF.WARN, "chưa có giọng thật thì nhịp cảnh chỉ là cảnh báo"
    odd = rows(rep, "loại cảnh lạ")
    assert odd and "`kinectic`" in odd[0].message and "`kinetic`" in odd[0].message and odd[0].level == PF.BLOCK
    assert rep.blocks >= 3 and all(f.step in PF.STEPS for f in rep.findings)


def test_check_exit_code_and_json(env, capsys):
    write_topic(env)
    assert PF.cli_check(T, ["--json"], B) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["counts"]["block"] >= 1 and data["findings"][0].keys() >= {"level", "step", "source", "message", "auto"}
    assert PF.cli_check(T, [], B) == 1
    assert "Tổng:" in capsys.readouterr().out


def test_check_without_spec_does_not_crash(env):
    d = env / "data" / "long" / "cl-nospec"
    d.mkdir(parents=True)
    (d / "ch01.json").write_text(json.dumps(basic_chapter()), encoding="utf-8")
    rep = PF.run_check("cl-nospec", B)
    assert any(f.message == "thiếu spec.json" for f in rep.findings)
    assert rows(rep, "floor"), "các cổng không cần spec vẫn chạy cùng lượt"
    assert not rows(rep, "đóng gói (spec.youtube)"), "không lặp lại 'thiếu youtube' khi cả spec đã thiếu"


def test_check_missing_chapter_and_missing_topic(env):
    write_topic(env, spec={"chapters": ["ch01", "ch02"]})
    rep = PF.run_check(T, B)
    assert any(f.message == "thiếu ch02.json" for f in rep.findings)
    rep = PF.run_check("cl-khongco", B)
    assert [f.message for f in rep.findings] == ["thiếu thư mục data/long/cl-khongco/"]


def test_check_bad_json_is_one_line(env):
    d = write_topic(env)
    (d / "ch01.json").write_text("{không phải json", encoding="utf-8")
    rep = PF.run_check(T, B)
    assert any("ch01.json không đọc được" in f.message for f in rep.findings)


def test_unknown_scene_type_suggests_nearest_name(env):
    known = PF.engine_scene_types(B) | {"kinetic", "photo"}
    out = PF.unknown_scene_types([("ch01", {"scenes": [{"type": "photoo"}, {"type": "kinetic"}, {"type": "xyzxyz"}, {}]})], known)
    assert "gợi ý: `photo`" in out[0]
    assert "xyzxyz" in out[1] and "gợi ý" not in out[1]
    assert "thiếu `type`" in out[2]


def test_engine_scene_types_read_from_engine_files(env):
    (env / "motion/hf/assets/engine/casewide.js").write_text("B.chapter = function(){}; B.hero = (s)=>1; B.x == 3;", encoding="utf-8")
    names = PF.engine_scene_types(B)
    assert {"chapter", "hero"} <= names and "x" not in names and "woodcut" in names


def test_check_look_duplicate_with_ledger(env):
    write_topic(env, spec={"look": "classic"})
    ledger = env / "data" / "variety" / "ledger.json"
    ledger.parent.mkdir(parents=True)
    ledger.write_text(json.dumps([{"topic": "cl-truoc", "channel": "CL", "look": "classic", "date": "2026-12-01", "bgm": [], "theme": ""}]), encoding="utf-8")
    rep = PF.run_check(T, B)
    hit = rows(rep, "variety (look/nhạc so với sổ)")
    assert hit and hit[0].level == PF.BLOCK and hit[0].step == "final" and "cl-truoc" in hit[0].message


def test_check_sees_unpublished_sibling_with_same_look(env):
    write_topic(env, "cl-mot", spec={"look": "classic"})
    write_topic(env, "cl-hai", spec={"look": "classic"})
    rep = PF.run_check("cl-hai", B)
    sib = rows(rep, "topic chưa đăng cùng kênh")
    assert sib and "cl-mot" in sib[0].message and sib[0].level == PF.WARN
    # topic đã đăng (result.json có video_id) thì không tính
    pub = env / "output" / "long" / "cl-mot" / "pub"
    pub.mkdir(parents=True)
    (pub / "result.json").write_text(json.dumps({"video_id": "abc"}), encoding="utf-8")
    assert not rows(PF.run_check("cl-hai", B), "topic chưa đăng cùng kênh")
    # kênh khác thì không tính
    write_topic(env, "mim-ba", spec={"look": "classic", "channel": "MIM"})
    assert not any("mim-ba" in f.message for f in PF.run_check("cl-hai", B).findings)


def test_check_is_read_only(env):
    write_topic(env, spec={"chapters": ["ch01"]}, chapters={"ch01": basic_chapter([
        {"type": "chapter", "title": "x"}, {"type": "photo", "at": 1, "vid": "77"}])})
    od = env / "output" / "long" / T
    (od / "broll").mkdir(parents=True)
    (od / "broll" / "77.mp4").write_bytes(b"not a video")
    (env / "motion/hf/compositions/long" / f"{T}_ch01.html").write_text("<html></html>", encoding="utf-8")
    before = snapshot(env)
    rep = PF.run_check(T, B)
    assert snapshot(env) == before, "check không được tạo hay đổi file nào"
    assert not (od / "broll_luma.json").exists()
    assert rows(rep, "soát asset", PF.BLOCK), "cổng soát asset vẫn chạy (thiếu dấu clip)"


def test_render_hook_runs_in_child_process_and_never_breaks_render(monkeypatch, capsys):
    import subprocess
    seen = {}

    def ok(cmd, **kw):
        seen.update(cmd=cmd, kw=kw)
        return SimpleNamespace(returncode=0, stdout="== check trước render x ==\nTổng: 0 dòng".encode("utf-8"))
    B._render_precheck(T, run=ok)
    out = capsys.readouterr().out
    assert "Tổng: 0 dòng" in out
    assert seen["cmd"][-3:] == [T, "check", "--for-render"] and seen["cmd"][0] == sys.executable
    kw = seen["kw"]
    assert kw["stdin"] is subprocess.DEVNULL and kw["timeout"] == 120 and kw["env"]["PYTHONIOENCODING"] == "utf-8"

    def timeout(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 120)

    def exit1(cmd, **kw):
        return SimpleNamespace(returncode=1, stdout=b"rac")

    def junk(cmd, **kw):
        return SimpleNamespace(returncode=0, stdout=b"\xff\xfe\x00 rac \xc3")

    def sysexit(cmd, **kw):
        raise SystemExit(5)

    def oserr(cmd, **kw):
        raise OSError("không có python")
    for fake in (timeout, exit1, sysexit, oserr):
        B._render_precheck(T, run=fake)      # không raise, không đổi luồng
        lines = [ln for ln in capsys.readouterr().out.splitlines() if ln.strip()]
        assert len(lines) == 1 and "check trước render" in lines[0] and lines[0].lstrip().startswith("! WARNING")
    B._render_precheck(T, run=junk)      # rác: giải mã errors=replace, vẫn đi tiếp
    assert "rac" in capsys.readouterr().out


def test_render_hook_disabled_by_env_and_no_preflight_import_in_render(monkeypatch):
    import subprocess
    monkeypatch.setenv("LONG_PRECHECK", "0")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("LONG_PRECHECK=0 không được tạo tiến trình con"))
    B._render_precheck(T)
    src = (CODE / "motion/long/build_long.py").read_text(encoding="utf-8")
    assert "print_for_render" not in src
    hook = src[src.index("_render_precheck(topic)      # #983"):][:200]
    assert "import preflight" not in src[src.index('elif cmd == "render":'):src.index("_render_precheck(topic)      # #983")]
    assert hook


def test_check_for_render_is_light_and_returns_zero(env, capsys, monkeypatch):
    write_topic(env)
    od = env / "output" / "long" / T
    make_rendered(env, ["ch01"])
    calls = []
    monkeypatch.setattr(PF, "verify_rows", lambda *a, **k: calls.append("verify") or [])
    monkeypatch.setattr(PF, "_music_level", lambda *a, **k: calls.append("music"))
    monkeypatch.setattr(B, "render_key", lambda *a, **k: calls.append("render_key") or "k")
    assert PF.cli_check(T, ["--for-render"], B) == 0       # có CHẶN vẫn thoát 0
    out = capsys.readouterr().out
    assert "check trước render" in out and "chỉ in; render tự chặn theo cổng của nó" in out and "Tổng:" in out
    assert calls == [], "chế độ nhẹ không tính render_key, không băm mix.wav, không verify"
    assert od.exists()
    assert "CẢNH BÁO " not in out and "chưa gom được" not in out and "ghi chú:" not in out, "bảng trước render chỉ in dòng CHẶN"


def test_brief_table_keeps_blocks_and_counts_warnings():
    rep = PF.Report("t")
    rep.add(PF.BLOCK, "final", "cổng a", "lỗi chặn")
    rep.add(PF.WARN, "html", "cổng b", "chỉ cảnh báo")
    rep.skip("cổng c", "chưa gom")
    full, brief = rep.render_text(), rep.render_text(brief=True)
    assert "lỗi chặn" in full and "chỉ cảnh báo" in full and "chưa gom được: cổng c" in full
    assert "lỗi chặn" in brief and "chỉ cảnh báo" not in brief and "chưa gom được" not in brief
    assert "không in 1 cảnh báo" in brief and "build_long.py t check" in brief
    assert "1 CHẶN, 1 CẢNH BÁO" in brief


def test_gate_wrapper_explodes_systemexit_and_lists():
    rep = PF.Report("t")

    def refuse():
        print("  ! cảnh báo in ra")
        raise SystemExit("tiêu đề:\n  lỗi một\n  lỗi hai\ngợi ý không thụt")
    rep.run("cổng", "html", refuse)
    assert [f.message for f in rep.findings if f.level == PF.BLOCK] == ["lỗi một", "lỗi hai"]
    assert any(f.level == PF.WARN and "cảnh báo in ra" in f.message for f in rep.findings)
    rep.run("cổng2", "html", lambda: ["a", "b"], level=PF.WARN)
    assert sum(f.source == "cổng2" for f in rep.findings) == 2
    rep.run("cổng3", "html", lambda: 1 / 0)
    assert rep.skipped and "ZeroDivisionError" in rep.skipped[0]["reason"] and rep.skipped[0]["source"] == "cổng3"


# ------------------------------------------------------------------ verify
def make_rendered(env, names, topic=T):
    od = env / "output" / "long" / topic
    for n in names:
        (env / "motion/hf/compositions/long" / f"{topic}_{n}.html").write_text("<html></html>", encoding="utf-8")
        (od / n).mkdir(parents=True, exist_ok=True)
        (od / n / "data.js").write_text('window.CASE = {"dur": 1};\n', encoding="utf-8")
        (od / n / "silent.mp4").write_bytes(b"x")
        (od / n / "silent.key").write_text(B.render_key(topic, n, od, False), encoding="utf-8")


def test_verify_marks_only_the_changed_chapter_and_writes_nothing(env, capsys):
    write_topic(env, spec={"chapters": ["ch01", "ch02", "ch03"]},
                chapters={"ch01": basic_chapter(), "ch02": basic_chapter(), "ch03": basic_chapter()})
    make_rendered(env, ["ch01", "ch02"])
    st_ok = {r["chapter"]: r["status"] for r in PF.verify_rows(B, T)}
    assert st_ok == {"ch01": "KHỚP", "ch02": "KHỚP", "ch03": "THIẾU"}
    ch2 = env / "data" / "long" / T / "ch02.json"
    ch2.write_text(ch2.read_text(encoding="utf-8").replace("Câu ba.", "Câu ba đã sửa."), encoding="utf-8")
    before = snapshot(env)
    code = PF.cli_verify(T, [], B)
    out = capsys.readouterr().out
    assert snapshot(env) == before, "verify chỉ đọc: không tạo .frozen_ok, không xoá .key, không đổi mtime"
    assert code == 1
    by = {r["chapter"]: r for r in PF.verify_rows(B, T)}
    assert by["ch01"]["status"] == "KHỚP" and by["ch02"]["status"] == "CŨ" and "khoá lệch" in by["ch02"]["reason"]
    assert by["ch03"]["status"] == "THIẾU" and "silent.mp4" in by["ch03"]["reason"]
    assert "1 khớp, 1 cũ, 1 thiếu, 0 không kiểm được" in out
    assert "chạy `verify` ở chính máy đã dựng" in out and "CRLF" not in out and "xuống dòng" in out
    assert PF.cli_verify(T, ["--json"], B) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is False and [c["status"] for c in data["chapters"]] == ["KHỚP", "CŨ", "THIẾU"]


def test_verify_all_match_exit_zero_and_duration_and_missing_key(env, monkeypatch):
    write_topic(env, spec={"chapters": ["ch01", "ch02"]}, chapters={"ch01": basic_chapter(), "ch02": basic_chapter()})
    make_rendered(env, ["ch01", "ch02"])
    assert PF.cli_verify(T, [], B) == 0
    monkeypatch.setattr(B, "_chapter_duration_ok", lambda video, data: False)
    assert {r["reason"] for r in PF.verify_rows(B, T)} == {"video sai độ dài so với composition (data.js)"}
    monkeypatch.setattr(B, "_chapter_duration_ok", lambda video, data: True)
    (env / "output/long" / T / "ch01" / "silent.key").unlink()
    assert PF.verify_rows(B, T)[0]["status"] == "CŨ"
    (env / "motion/hf/compositions/long" / f"{T}_ch02.html").unlink()
    r2 = PF.verify_rows(B, T)[1]
    assert r2["status"] == "KHÔNG KIỂM ĐƯỢC" and "không tính được khoá" in r2["reason"] and "render lại" not in r2["reason"]


def test_verify_missing_input_file_is_not_old_and_exit_code_3(env, capsys):
    write_topic(env, spec={"chapters": ["ch01", "ch02"]}, chapters={"ch01": basic_chapter(), "ch02": basic_chapter()})
    make_rendered(env, ["ch01", "ch02"])
    od = env / "output" / "long" / T

    def missing(topic, name, od_, draft):
        raise FileNotFoundError(2, "No such file", str(od / name / "broll" / "77.mp4"))
    real = B.render_key
    B.render_key = missing
    try:
        rows = PF.verify_rows(B, T)
        assert {r["status"] for r in rows} == {"KHÔNG KIỂM ĐƯỢC"} and all("77.mp4" in r["reason"] for r in rows)
        assert PF.cli_verify(T, [], B) == 3
        out = capsys.readouterr().out
        assert "0 khớp, 0 cũ, 0 thiếu, 2 không kiểm được" in out and "Ghi chú" not in out
        assert PF.cli_verify(T, ["--json"], B) == 3
        assert json.loads(capsys.readouterr().out)["exit_code"] == 3
    finally:
        B.render_key = real
    # CŨ hay THIẾU lấn át: mã 1
    (od / "ch02" / "silent.key").unlink()
    assert PF.cli_verify(T, [], B) == 1
    assert PF.verify_exit_code([{"status": "KHÔNG KIỂM ĐƯỢC"}, {"status": "THIẾU"}]) == 1
    assert PF.verify_exit_code([{"status": "KHỚP"}, {"status": "KHÔNG KIỂM ĐƯỢC"}]) == 3
    assert PF.verify_exit_code([{"status": "KHỚP"}]) == 0


def test_check_full_marks_only_real_old_chapters_and_notes_machine(env):
    write_topic(env, spec={"chapters": ["ch01", "ch02", "ch03"]},
                chapters={"ch01": basic_chapter(), "ch02": basic_chapter(), "ch03": basic_chapter()})
    make_rendered(env, ["ch01", "ch02", "ch03"])
    ch2 = env / "data" / "long" / T / "ch02.json"
    ch2.write_text(ch2.read_text(encoding="utf-8").replace("Câu ba.", "Câu ba đã sửa."), encoding="utf-8")
    real = B.render_key

    def key(topic, name, od, draft):
        if name == "ch03":
            raise FileNotFoundError(2, "x", "clip.mp4")
        return real(topic, name, od, draft)
    B.render_key = key
    try:
        rep = PF.run_check(T, B)
    finally:
        B.render_key = real
    v = rows(rep, "khoá chương (verify)")
    assert len(v) == 1 and v[0].message.startswith("ch02: final ở MÁY NÀY sẽ từ chối chương này")
    assert any(sk["source"] == "khoá chương (verify)" and "1 chương không kiểm được" in sk["reason"] for sk in rep.skipped)
    assert any("chỉ đúng ở máy đã dựng" in line for line in rep.info)


def test_verify_without_spec(env, capsys):
    assert PF.cli_verify("cl-khongco", ["--json"], B) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False


# ------------------------------------------------------------------ state.py
def test_state_does_not_count_stale_chapters(tmp_path):
    root = tmp_path
    d, o = root / "data/long/mim-x", root / "output/long/mim-x"
    d.mkdir(parents=True)
    for n in ("ch01", "ch02"):
        (d / f"{n}.json").write_text(json.dumps({"scenes": [{"type": "photo"}]}), encoding="utf-8")
        (o / n).mkdir(parents=True)
        (o / n / "voice.wav").write_bytes(b"w")
        (o / n / "timing.json").write_text("{}", encoding="utf-8")
        (o / n / "silent.mp4").write_bytes(b"v")
    (root / "motion/hf/compositions/long").mkdir(parents=True)
    (root / "motion/hf/compositions/long/mim-x_ch01.html").write_text("x", encoding="utf-8")
    old = st.topic_state("mim-x", root)
    assert old["stage"] == "render" and old["render_stale"] == []        # cách cũ: có silent.mp4 là đủ
    new = st.topic_state("mim-x", root, keyed=lambda t, r, names: {"ch01"})
    assert new["stage"] == "html" and "render 1/2" in new["detail"] and "render cũ 1 (ch02)" in new["detail"]
    assert new["render_stale"] == ["ch02"]
    same = st.topic_state("mim-x", root, keyed=lambda t, r, names: set(names))
    assert same["stage"] == "render" and same["render_stale"] == []
    fall = st.topic_state("mim-x", root, keyed=lambda t, r, names: None)       # không tính được khoá: rơi về cách cũ
    assert fall["stage"] == "render"


def test_state_keyed_chapters_falls_back_outside_code_root(tmp_path):
    assert st.keyed_chapters("t", tmp_path, ["ch01"]) is None
    data = st.collect(tmp_path, tmp_path / "state.sqlite")
    assert data["rows"] == []


def test_state_default_never_calls_keyed_and_key_check_does(tmp_path, monkeypatch):
    root = tmp_path
    d, o = root / "data/long/mim-x", root / "output/long/mim-x"
    d.mkdir(parents=True)
    (d / "ch01.json").write_text(json.dumps({"scenes": [{"type": "photo"}]}), encoding="utf-8")
    (o / "ch01").mkdir(parents=True)
    (o / "ch01" / "silent.mp4").write_bytes(b"v")
    calls = []
    monkeypatch.setattr(st, "keyed_chapters", lambda *a: calls.append(a) or set())
    rows = st.collect(root, root / "state.sqlite")["rows"]
    assert calls == [] and rows[0]["render_stale"] == []
    rows = st.collect(root, root / "state.sqlite", keyed=st.keyed_chapters)["rows"]
    assert calls and rows[0]["render_stale"] == ["ch01"]
    # --key-check không hạ bậc chương KHÔNG KIỂM ĐƯỢC: keyed_chapters chỉ loại chương CŨ
    monkeypatch.undo()
    fake_pf = SimpleNamespace(verify_rows=lambda bl, t, names, check_duration=True: [
        {"chapter": "ch01", "status": "KHÔNG KIỂM ĐƯỢC", "reason": ""}, {"chapter": "ch02", "status": "CŨ", "reason": ""},
        {"chapter": "ch03", "status": "KHỚP", "reason": ""}])
    monkeypatch.setattr(st, "ROOT", root)
    monkeypatch.setitem(st._VERIFY, "m", (None, fake_pf))
    assert st.keyed_chapters("mim-x", root, ["ch01", "ch02", "ch03"]) == {"ch01", "ch03"}


def test_state_main_flag_key_check(tmp_path, monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(st, "collect", lambda *a, keyed=None, **k: seen.append(keyed) or {"rows": [], "scheduled": [], "hidden_old": 0, "hidden_published": 0})
    for argv in ([], ["--key-check"]):
        st.main(["--root", str(tmp_path), "--no-jobs", *argv])
    assert seen == [None, st.keyed_chapters]


# ------------------------------------------------------------------ sync --pull
def _pull_env(tmp_path, monkeypatch, local_key, remote_key):
    od = tmp_path / "output/long/tp"
    (od / "ch01").mkdir(parents=True)
    (od / "ch01" / "silent.mp4").write_bytes(b"AAAA")
    (od / "ch01" / "silent.key").write_text(local_key, encoding="utf-8")
    monkeypatch.setattr(sn, "ROOT", tmp_path)
    monkeypatch.setattr(sn, "REMOTE_DIR", "R")
    remote = {"ch01/silent.mp4": b"BBBB", "ch01/silent.key": remote_key.encode()}      # mp4 CÙNG kích thước, khác nội dung
    monkeypatch.setattr(sn, "ssh", lambda host, cmd, **kw: SimpleNamespace(stdout="".join(f"{k}\t{len(v)}\n" for k, v in remote.items()), returncode=0))
    monkeypatch.setattr(sn, "remote_hashes", lambda host, rels: {r: hashlib.sha256(remote[r.split("tp/", 1)[1]]).hexdigest()
                                                               for r in rels if r.split("tp/", 1)[1] in remote})
    pulled = []

    def fake_run(cmd, stdout=None, **kw):
        rel = cmd[-1].split("output/long/tp/", 1)[1]
        pulled.append(rel)
        stdout.write(remote[rel])
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(sn.subprocess, "run", fake_run)
    return od, pulled


def test_pull_warns_when_same_size_chapter_is_older_than_node(tmp_path, monkeypatch, capsys):
    od, pulled = _pull_env(tmp_path, monkeypatch, "keyold", "keynew")
    assert sn.pull("host", "tp", overwrite=False) == ["ch01/silent.mp4"]
    out = capsys.readouterr().out
    assert "CẢNH BÁO ch01/silent.mp4" in out and "cũ hơn node" in out
    assert pulled == [] and (od / "ch01" / "silent.mp4").read_bytes() == b"AAAA", "không --overwrite: hành vi cũ, không thay file"


def test_pull_overwrite_repulls_same_size_when_key_differs(tmp_path, monkeypatch, capsys):
    od, pulled = _pull_env(tmp_path, monkeypatch, "keyold", "keynew")
    sn.pull("host", "tp", overwrite=True)
    assert sorted(pulled) == ["ch01/silent.key", "ch01/silent.mp4"]
    assert (od / "ch01" / "silent.mp4").read_bytes() == b"BBBB" and (od / "ch01" / "silent.key").read_text(encoding="utf-8") == "keynew"


def test_pull_same_key_is_unchanged_behaviour(tmp_path, monkeypatch, capsys):
    od, pulled = _pull_env(tmp_path, monkeypatch, "keynew", "keynew")
    assert sn.pull("host", "tp", overwrite=False) == []
    out = capsys.readouterr().out
    assert "CẢNH BÁO" not in out and "bỏ qua ch01/silent.mp4 (đã có" in out
    sn.pull("host", "tp", overwrite=True)
    assert pulled == [], "cùng kích thước và cùng khoá: không kéo lại"
    assert "bỏ qua ch01/silent.mp4 (cùng kích thước)" in capsys.readouterr().out


def test_pull_survives_unreadable_remote_keys(tmp_path, monkeypatch, capsys):
    od, pulled = _pull_env(tmp_path, monkeypatch, "keyold", "keynew")
    monkeypatch.setattr(sn, "key_compare", lambda *a: (_ for _ in ()).throw(SystemExit("ssh chết")))
    assert sn.pull("host", "tp", overwrite=False) == []
    assert "không so được khoá chương" in capsys.readouterr().err


def test_pull_prints_key_summary(tmp_path, monkeypatch, capsys):
    _pull_env(tmp_path, monkeypatch, "keyold", "keynew")
    sn.pull("host", "tp", overwrite=False)
    assert "khoá chương so với node: 0 trùng; 1 lệch (cần --overwrite để lấy bản của node)" in capsys.readouterr().out
    sn.pull("host", "tp", overwrite=True)
    assert "1 lệch (đã kéo lại vì có --overwrite)" in capsys.readouterr().out
    _pull_env(tmp_path / "b", monkeypatch, "keynew", "keynew")
    sn.pull("host", "tp", overwrite=False)
    assert "khoá chương so với node: 1 trùng" in capsys.readouterr().out


def test_pull_main_does_not_verify_by_default_but_with_flag(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(sn, "pull", lambda *a: calls.append("pull") or [])
    monkeypatch.setattr(sn, "_verify_after_pull", lambda t: calls.append("verify"))
    for argv, want in ((["tp", "--pull", "--root", str(tmp_path)], ["pull"]),
                       (["tp", "--pull", "--verify", "--root", str(tmp_path)], ["pull", "verify"])):
        calls.clear()
        monkeypatch.setattr(sys, "argv", ["sync", *argv])
        monkeypatch.setattr(sn, "ROOT", tmp_path)
        sn.main()
        assert calls == want


def test_verify_after_pull_prints_non_matching(monkeypatch, capsys):
    monkeypatch.setattr(PF, "verify_rows", lambda bl, topic, names=None, check_duration=True: [
        {"chapter": "ch01", "status": "KHỚP", "reason": ""}, {"chapter": "ch02", "status": "CŨ", "reason": "khoá lệch: x"}])
    sn._verify_after_pull("tp")
    out = capsys.readouterr().out
    assert "1/2 chương KHỚP" in out and "ch02 CŨ: khoá lệch" in out and "chạy `verify` ở chính máy đã dựng" in out
    monkeypatch.setattr(sn, "ROOT", Path("/khac"))
    sn._verify_after_pull("tp")
    assert "bỏ qua" in capsys.readouterr().out


# ------------------------------------------------------------------ publish --check
@pytest.fixture
def pub(env, monkeypatch):
    from factory import store
    monkeypatch.setattr(PL, "ROOT", env)
    monkeypatch.setattr(branch_gate, "problem", lambda root=None: None)
    monkeypatch.setattr(floor, "problems", lambda *a, **k: [])
    monkeypatch.setattr(factcheck_lint, "lint", lambda topic: [])
    db = env / "state.sqlite"
    from factory import channel as channel_mod
    with store.connect(db) as conn:
        conn.executescript(channel_mod._SCHEMA)
    return SimpleNamespace(root=env, db=db, store=store)


def ready_topic(env, thumb=True):
    spec = {"channel": "CK", "approved": "2026-12-22 chủ kênh duyệt",
            "youtube": {"titles": ["Một tiêu đề thử"], "tags": ["a", "b"], "sources": ["https://example.org/x"]}}
    write_topic(env, spec=spec)
    od = env / "output" / "long" / T
    od.mkdir(parents=True, exist_ok=True)
    (od / "final.mp4").write_bytes(b"video")
    (od / "captions.vi.srt").write_text("1\n00:00:01,000 --> 00:00:02,000\nxin chào\n", encoding="utf-8")
    (od / "description.txt").write_text("Mô tả về Demo.\n\n00:00 Mở đầu\n00:20 Phần giữa\n00:45 Phần cuối\n", encoding="utf-8")
    if thumb:
        (od / "t1.jpg").write_bytes(b"jpg")
    ops = env / "output" / "ops"
    ops.mkdir(parents=True, exist_ok=True)
    (ops / "predictions.jsonl").write_text(json.dumps({"topic": T, "pred": {"views_7d": [10, 20]}, "check": "2030-01-08"}) + "\n", encoding="utf-8")
    return od


def test_publish_check_missing_thumbnail_lists_it_and_writes_nothing(pub, monkeypatch, capsys):
    od = ready_topic(pub.root, thumb=False)
    monkeypatch.setattr(PL, "Channel", SimpleNamespace(open=lambda *a, **k: pytest.fail("không được mở Channel")))
    monkeypatch.setattr(PL, "upload_when_free", lambda *a, **k: pytest.fail("không được upload"))
    monkeypatch.setattr(PL.P, "access_token", lambda *a, **k: pytest.fail("không được lấy token"))
    before = snapshot(pub.root)
    monkeypatch.setattr(sys, "argv", ["publish_long.py", T, "CK", "2030-01-01T10:00:00Z", "--check"])
    with pytest.raises(SystemExit) as exc:
        PL.main()
    assert exc.value.code == 1
    out = capsys.readouterr().out
    assert "chưa có t1.jpg" in out and "CHƯA SẴN SÀNG ĐĂNG" in out
    assert snapshot(pub.root) == before, "không tạo pub/, không đổi sổ, không đổi file nào"
    assert not (od / "pub").exists()
    import sqlite3
    c = sqlite3.connect(f"file:{pub.db.as_posix()}?mode=ro", uri=True)
    assert c.execute("SELECT COUNT(*) FROM upload_log").fetchone()[0] == 0
    c.close()


def test_publish_check_ready(pub, monkeypatch, capsys):
    ready_topic(pub.root)
    monkeypatch.setattr(sys, "argv", ["publish_long.py", T, "CK", "2030-01-01T10:00:00Z", "--check"])
    before = snapshot(pub.root)
    with pytest.raises(SystemExit) as exc:
        PL.main()
    out = capsys.readouterr().out
    assert exc.value.code == 0, out
    assert "SẴN SÀNG ĐĂNG" in out
    assert snapshot(pub.root) == before


def test_publish_check_collects_several_problems(pub, monkeypatch):
    od = ready_topic(pub.root)
    spec_p = pub.root / "data/long" / T / "spec.json"
    spec = json.loads(spec_p.read_text(encoding="utf-8"))
    spec.pop("approved")
    spec["youtube"]["tags"] = ["x" * 600]
    spec_p.write_text(json.dumps(spec), encoding="utf-8")
    (od / "qa_ok").write_text("0" * 64, encoding="utf-8")
    (od / "description.txt").write_text("không có mốc chương, còn CẦN KIỂM", encoding="utf-8")
    (pub.root / "output/ops/predictions.jsonl").write_text("", encoding="utf-8")
    monkeypatch.setattr(floor, "problems", lambda *a, **k: ["kịch bản quá ngắn"])
    rep = PF.publish_check(T, "CK", "2030-01-01T10:00:00Z", PL, pub.db)
    srcs = {f.source for f in rep.findings if f.level == PF.BLOCK}
    assert {"duyệt (approved)", "floor (sàn nội dung)", "đóng gói (tag)", "qa_ok", "dự đoán (prediction_gate)", "meta_lint"} <= srcs
    assert any("CẦN KIỂM" in f.message for f in rep.findings), "ghi chú nội bộ trong mô tả"


def test_publish_check_slot_and_already_posted(pub, monkeypatch):
    ready_topic(pub.root)
    with pub.store.connect(pub.db) as conn:
        conn.execute("INSERT INTO upload_log (channel, slug, state, publish_at, started_at) VALUES ('CK', 'long-khac', 'done', '2030-01-01T10:00:00Z', '2029-12-01T00:00:00Z')")
        conn.execute("INSERT INTO upload_log (channel, slug, state, publish_at, video_id, started_at) VALUES ('CK', ?, 'done', '2030-02-02T10:00:00Z', 'vid', '2029-12-01T00:00:00Z')", (f"long-{T}",))
    rep = PF.publish_check(T, "CK", "2030-01-01T10:00:00Z", PL, pub.db)
    msgs = [f.message for f in rep.findings if f.level == PF.BLOCK]
    assert any("trùng giờ" in m and "long-khac" in m for m in msgs)
    assert any("đã có trong upload_log" in m for m in msgs)


def test_publish_check_without_db_is_noted_not_fatal(pub):
    ready_topic(pub.root)
    rep = PF.publish_check(T, "CK", "2030-01-01T10:00:00Z", PL, pub.root / "khong-co.sqlite")
    assert rep.blocks == 0 and any("state.sqlite" in s["reason"] for s in rep.skipped)


def test_publish_real_path_unchanged(pub, monkeypatch):
    """Không có --check: vẫn đi đúng đường cũ (cổng nhánh trước, rồi đọc spec)."""
    calls = []
    monkeypatch.setattr(PL.branch_gate, "refuse", lambda root: calls.append("refuse"))
    monkeypatch.setattr(sys, "argv", ["publish_long.py", "cl-khongco", "CL", "2030-01-01T10:00:00Z"])
    with pytest.raises(FileNotFoundError):      # spec.json không có: lỗi ở đúng chỗ cũ, sau cổng nhánh
        PL.main()
    assert calls == ["refuse"]
    assert PL.argv_problem(["t", "CL", "2030-01-01T10:00:00Z", "--wait", "--check"]) is None
    assert "--check" in PL.KNOWN_FLAGS and PL.argv_problem(["t", "CL", "x", "--bogus"]) == "cờ không biết: --bogus"


# ------------------------------------------------------------------ CLI thật (một tiến trình, chỉ đọc)
def test_cli_check_runs_as_script(tmp_path):
    r = subprocess.run([sys.executable, str(CODE / "motion/long/build_long.py"), "cl-khong-co-topic-nay", "check", "--json"],
                       capture_output=True, text=True, encoding="utf-8", cwd=str(CODE), timeout=240)
    assert r.returncode == 1, r.stderr[-800:]
    assert json.loads(r.stdout)["findings"][0]["message"] == "thiếu thư mục data/long/cl-khong-co-topic-nay/"
