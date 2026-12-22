"""#973: sao lưu đủ nội dung Long, chụp nội dung (không git), so sổ giữa hai máy, số đo trong state.py.

Mọi dữ liệu là giả; chuỗi giống khoá hay đường dẫn máy được ghép lúc chạy để bộ quét không bắt chính file test.
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools" / "ops"), str(ROOT / "tools" / "lead")]

import archive_to_mac as am  # noqa: E402
import backup_to_mac as bm  # noqa: E402
import content_snapshot as cs  # noqa: E402
import ledger_sha as ls  # noqa: E402
import state  # noqa: E402

FAKE_KEY = "AK" + "IA" + "ABCDEFGH" + "IJKLMNOP"
FAKE_PATH = "C" + ":" + "\\Users\\" + "ali" + "ce" + "\\work"


def _w(p: Path, text: str | bytes = "x") -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        p.write_bytes(text)
    else:
        p.write_text(text, encoding="utf-8")
    return p


@pytest.fixture
def scanner():
    s = cs.load_scanner(ROOT)
    if s is None:
        pytest.skip("không có scripts/secret_scan.py ở gốc repo")
    return s


@pytest.fixture
def src(tmp_path):
    r = tmp_path / "src"
    d = r / "data" / "long" / "demo"
    _w(d / "script.md", "Lời kể.")
    _w(d / "plan.md", "Kế hoạch.")
    _w(d / "spec.json", json.dumps({"youtube": {"summary": "Mô tả sạch."}}, ensure_ascii=False))
    _w(d / "ch00.json", "{}")
    _w(d / "gen_scenes.py", "x = 1\n")
    _w(d / "pic.png", b"\x89PNG\x00\x00")
    _w(d / "voice.mp3", b"ID3\x00\x00")
    _w(d / "weird.bin", b"\x00\x01")
    _w(d / "notes.txt", "file lạ")
    _w(d / "factcheck.md", f"khoá {FAKE_KEY} và {FAKE_PATH}")
    _w(d / "description.txt", "Đoạn có chữ factcheck.")
    _w(d / "story_review" / "a.md", "x")
    _w(r / "motion" / "long" / "thumbs" / "demo_t1.html", "<html></html>")
    _w(r / "motion" / "long" / "thumbs" / "other_t1.html", "<html></html>")
    return r


def test_plan_chi_gom_file_hop_le(src, scanner):
    pl = cs.plan_topic("demo", src, scanner)
    got = {i["rel"] for i in pl["copy"]}
    assert got == {
        "data/long/demo/script.md", "data/long/demo/plan.md", "data/long/demo/spec.json",
        "data/long/demo/ch00.json", "data/long/demo/gen_scenes.py", "motion/long/thumbs/demo_t1.html",
    }
    why = {e["rel"]: e["reason"] for e in pl["excluded"]}
    assert "ngoài danh sách" in why["data/long/demo/pic.png"]
    assert "ngoài danh sách" in why["data/long/demo/voice.mp3"]
    assert "ngoài danh sách" in why["data/long/demo/notes.txt"]
    assert "bộ quét" in why["data/long/demo/factcheck.md"]
    assert "cụm cấm" in why["data/long/demo/description.txt"]
    assert "data/long/demo/story_review/" in why


def test_spec_youtube_chua_cum_cam_bi_loai(src, scanner):
    _w(src / "data/long/demo/spec.json", json.dumps({"youtube": {"summary": "xem data/long ở đây"}}))
    pl = cs.plan_topic("demo", src, scanner)
    assert "data/long/demo/spec.json" not in {i["rel"] for i in pl["copy"]}


def test_mac_dinh_khong_chep_apply_moi_chep(src, scanner, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cs, "load_scanner", lambda root=None: scanner)
    dest = tmp_path / "dest"
    assert cs.main(["demo", "--dest", str(dest), "--root", str(src)]) == 0
    assert not dest.exists()
    out = capsys.readouterr().out
    assert "KẾ HOẠCH" in out and "KHÔNG qua quét" in out
    assert cs.main(["demo", "--dest", str(dest), "--root", str(src), "--apply"]) == 0
    files = {p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()}
    assert files == {
        "data/long/demo/script.md", "data/long/demo/plan.md", "data/long/demo/spec.json",
        "data/long/demo/ch00.json", "data/long/demo/gen_scenes.py", "motion/long/thumbs/demo_t1.html",
    }


def test_khong_co_bo_quet_thi_khong_chep(src, tmp_path, monkeypatch):
    monkeypatch.setattr(cs, "load_scanner", lambda root=None: None)
    dest = tmp_path / "dest"
    assert cs.main(["demo", "--dest", str(dest), "--root", str(src), "--apply"]) == 0
    assert not any(dest.rglob("*")) if dest.exists() else True


def test_topic_xau_va_thieu_doi_so(src, scanner, tmp_path):
    assert cs.plan_topic("../x", src, scanner)["copy"] == []
    assert cs.main(["--dest", str(tmp_path / "d")]) == 2


def test_all_published_doc_state_chi_doc(src, scanner, tmp_path, monkeypatch):
    db = tmp_path / "s.sqlite"
    c = sqlite3.connect(db)
    c.execute("create table upload_log(slug text, state text)")
    c.executemany("insert into upload_log values(?,?)", [("long-demo", "done"), ("long-nope", "queued"), ("short-x", "done")])
    c.commit(); c.close()
    assert cs.published_topics(db) == ["demo"]
    assert cs.published_topics(tmp_path / "none.sqlite") == []
    monkeypatch.setattr(cs, "load_scanner", lambda root=None: scanner)
    assert cs.main(["--all-published", "--dest", str(tmp_path / "d"), "--root", str(src), "--db", str(db)]) == 0
    assert not (tmp_path / "d").exists()


def test_ma_nguon_snapshot_khong_goi_git():
    code = (ROOT / "tools" / "ops" / "content_snapshot.py").read_text(encoding="utf-8")
    body = code.split('"""', 2)[2]  # bỏ docstring
    assert "subprocess" not in body and "os.system" not in body and "Popen" not in body
    assert not re.search(r"""["']git["']""", body)


# ---------- backup_to_mac --list ----------

def _backup_tree(tmp_path):
    r = tmp_path / "cv2"
    _w(r / "data/long/t1/script.md", "abc")
    _w(r / "data/variety/ledger.json", "{}")
    _w(r / "data/ab_log.json", "[]")
    _w(r / "motion/long/thumbs/t1_t1.html", "<p/>")
    _w(r / "output/ops/journal.jsonl", "{}\n")
    _w(r / "docs/pm/new.md", "m")
    return r


def test_backup_list_khong_goi_ssh(tmp_path, monkeypatch, capsys):
    r = _backup_tree(tmp_path)
    calls = []
    monkeypatch.setattr(bm, "ssh", lambda *a, **k: calls.append(("ssh", a)))
    monkeypatch.setattr(bm, "scp_to", lambda *a, **k: calls.append(("scp", a)))
    monkeypatch.setattr(bm, "CREATOR_ROOT", r)
    monkeypatch.delenv("VIDEO_LEDGER_DB", raising=False)
    monkeypatch.delenv("OPS_JOURNAL_PATH", raising=False)
    monkeypatch.setattr(bm, "_git_untracked", lambda root, rel: ["docs/pm/new.md"])
    monkeypatch.setattr(sys, "argv", ["backup_to_mac.py", "--list"])
    assert bm.main() == 0
    out = capsys.readouterr().out
    assert calls == []
    for want in ("data/long/t1/script.md", "data/variety/ledger.json", "data/ab_log.json",
                 "motion/long/thumbs/t1_t1.html", "output/ops/journal.jsonl", "docs/pm/new.md"):
        assert want in out
    for missing in ("data/stier/", "data/playlists.json", "sổ video", "predictions_scored"):
        assert f"bỏ qua" in out and missing in out
    assert "Tổng gói extras: 6 file" in out


def test_backup_dry_run_va_git_loi(tmp_path, monkeypatch, capsys):
    r = _backup_tree(tmp_path)
    monkeypatch.setattr(bm, "ssh", lambda *a, **k: pytest.fail("không được gọi ssh"))
    monkeypatch.setattr(bm, "CREATOR_ROOT", r)
    monkeypatch.setattr(bm, "_git_untracked", lambda root, rel: (_ for _ in ()).throw(OSError("git hỏng")))
    monkeypatch.setattr(sys, "argv", ["backup_to_mac.py", "--dry-run"])
    assert bm.main() == 0
    out = capsys.readouterr().out
    assert "docs/pm (chưa track): không chạy được git" in out


def test_build_extras_tar_va_sqlite(tmp_path):
    f = _w(tmp_path / "a" / "x.txt", "hello")
    db = tmp_path / "led.sqlite"
    c = sqlite3.connect(db); c.execute("create table t(a)"); c.execute("insert into t values(1)"); c.commit(); c.close()
    out = tmp_path / "out"; out.mkdir()
    names = bm.build_extras([(f, "a/x.txt"), (db, "data/analytics/led.sqlite")], out)
    assert names == ["extras.tar.gz", "extras_manifest.json"]
    man = json.loads((out / "extras_manifest.json").read_text(encoding="utf-8"))
    assert set(man) == {"a/x.txt", "data/analytics/led.sqlite"} and man["a/x.txt"]["size"] == 5
    with tarfile.open(out / "extras.tar.gz") as tf:
        assert set(tf.getnames()) == set(man)


# ---------- archive_to_mac nội dung ----------

def test_archive_content_sha(tmp_path):
    r = tmp_path / "cv2"
    a = _w(r / "data/long/demo/script.md", "abc")
    b = _w(r / "motion/long/thumbs/demo_t1.html", "<p/>")
    _w(r / "motion/long/thumbs/demo2_t1.html", "no")
    sent = []

    def fake_ssh(cmd, **k):
        class R: pass
        x = R(); x.stdout = ""
        if "sha256sum" in cmd:
            x.stdout = "\n".join(f"{am.sha256(p)}  ./{p.relative_to(r).as_posix()}" for p in (a, b))
        return x

    n, bad = am.archive_content("demo", "/d", root=r, ssh_fn=fake_ssh, scp_fn=lambda names, rdir, cwd: sent.append((rdir, names)))
    assert n == 2 and bad == []
    assert ("/d/content/data/long/demo", ["data/long/demo/script.md"]) in sent

    def bad_ssh(cmd, **k):
        x = fake_ssh(cmd); x.stdout = x.stdout.replace(am.sha256(a), "0" * 64); return x

    n, bad = am.archive_content("demo", "/d", root=r, ssh_fn=bad_ssh, scp_fn=lambda *a, **k: None)
    assert bad == ["data/long/demo/script.md"]
    assert am.archive_content("khong-co", "/d", root=r, ssh_fn=fake_ssh, scp_fn=lambda *a, **k: None) == (0, [])


def test_archive_content_step_chi_canh_bao(capsys):
    """Phần nội dung hỏng không được đổi mã thoát của archive_to_mac: chỉ in CẢNH BÁO và ghi ok=false vào manifest."""
    def boom(topic, dest):
        raise RuntimeError("ssh rớt")
    assert am.content_step("demo", "/d", archive=boom) == {"files": 0, "ok": False}
    assert "CẢNH BÁO" in capsys.readouterr().out
    assert am.content_step("demo", "/d", archive=lambda t, d: (3, ["data/long/demo/script.md"])) == {"files": 3, "ok": False}
    assert "CẢNH BÁO" in capsys.readouterr().out
    assert am.content_step("demo", "/d", archive=lambda t, d: (3, [])) == {"files": 3, "ok": True}
    assert "sha256 khớp" in capsys.readouterr().out
    assert am.content_step("demo", "/d", archive=lambda t, d: (0, [])) == {"files": 0, "ok": True}


def test_archive_scp_khong_doi_stdin():
    import _macssh
    assert "stdin=subprocess.DEVNULL" in Path(_macssh.__file__).read_text(encoding="utf-8")


# ---------- ledger_sha ----------

def test_ledger_sha_compare(tmp_path, capsys):
    a, b = tmp_path / "a", tmp_path / "b"
    for r in (a, b):
        _w(r / "data/ab_log.json", "[1]")
        _w(r / "data/playlists.json", "{}")
        _w(r / "data/variety/ledger.json", "{}")
    _w(b / "data/variety/ledger.json", '{"x": 1}')
    _w(a / "data/variety/only_a.json", "{}")
    other = tmp_path / "other.json"
    assert ls.main(["--root", str(b), "--out", str(other)]) == 0
    assert ls.main(["--root", str(a), "--compare", str(other)]) == 1
    out = capsys.readouterr().out
    assert "LỆCH: data/variety/ledger.json" in out
    assert "chỉ có ở máy này: data/variety/only_a.json" in out
    assert "ab_log" not in out
    _w(a / "data/variety/ledger.json", '{"x": 1}')
    (a / "data/variety/only_a.json").unlink()
    assert ls.main(["--root", str(a), "--compare", str(other)]) == 0
    assert ls.main(["--root", str(a), "--compare", str(tmp_path / "none.json")]) == 2


def test_ledger_sha_crlf_khop(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    _w(a / "data/ab_log.json", b"[1,\n2]")
    _w(b / "data/ab_log.json", b"[1,\r\n2]")
    assert ls.compare(ls.describe(a), ls.describe(b)) == []


# ---------- state.py ----------

def _git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@invalid.test", "-c", "commit.gpgsign=false", *args],
                   cwd=cwd, check=True, capture_output=True, stdin=subprocess.DEVNULL)


def test_state_so_do_tren_repo_tam(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("không có git")
    r = tmp_path / "repo"; r.mkdir()
    _git(r, "init", "-q")
    _w(r / "data/long/a/script.md", "a")
    _w(r / "data/ab_log.json", "[]")
    _w(r / "data/playlists.json", "{}")
    _git(r, "add", "-A"); _git(r, "commit", "-qm", "init")
    _w(r / "data/long/b/script.md", "b")      # chưa vào git
    _w(r / "data/ab_log.json", "[1]")         # lệch
    uploads = {("CL", "a"): None, ("CL", "b"): None, ("CL", "c"): None}  # c không có thư mục
    assert state.measure_unversioned_longs(r, uploads) == 2
    assert state.measure_ledger_drift(r) == 1
    lines, js = state.content_lines(uploads, r)
    assert js == {"unversioned_longs": 2, "ledger_drift": 1}
    assert any("chưa có nội dung trong git: 2" in l for l in lines)


def test_state_git_loi_thi_khong_do_duoc(tmp_path):
    def boom(args, root, timeout=5.0):
        raise OSError("git hỏng")
    lines, js = state.content_lines({("CL", "a"): None}, tmp_path, run=boom)
    assert js == {"unversioned_longs": None, "ledger_drift": None}
    assert sum("không đo được" in l for l in lines) == 2
