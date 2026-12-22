"""worktree_gc: liệt kê an toàn, --apply chỉ theo --only, junction/symlink không làm mất dữ liệu đích.

Mọi lệnh git chạy trong repo tạm ở thư mục tạm của hệ thống. Không gọi gh, không mạng.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

CODE = Path(__file__).resolve().parent.parent
SRC = CODE / "tools/ops/worktree_gc.py"
spec = importlib.util.spec_from_file_location("worktree_gc", SRC)
gc = importlib.util.module_from_spec(spec)
sys.modules["worktree_gc"] = gc
spec.loader.exec_module(gc)

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="thiếu git")

GIT_ID = ["-c", "user.name=tester", "-c", "user.email=tester@example.invalid", "-c", "commit.gpgsign=false"]


def git(cwd, *args):
    p = subprocess.run(["git", *GIT_ID, *args], cwd=str(cwd), capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return p.stdout.strip()


def make_dir_link(link: Path, target: Path):
    try:
        if os.name == "nt":
            p = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, text=True)
            if p.returncode != 0:
                pytest.skip(f"không tạo được junction: {p.stdout} {p.stderr}")
        else:
            os.symlink(target, link, target_is_directory=True)
    except OSError as e:
        pytest.skip(f"không tạo được symlink: {e}")


def age_files(root: Path, hours=100):
    """Làm cũ mtime file thường (gọi TRƯỚC khi tạo link)."""
    t = time.time() - hours * 3600
    for dp, _, fns in os.walk(root):
        for fn in fns:
            os.utime(os.path.join(dp, fn), (t, t))


@pytest.fixture
def env(tmp_path_factory):
    base = Path(tempfile.mkdtemp(prefix="wtgc_"))
    repo = base / "main"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    assert Path(git(repo, "rev-parse", "--show-toplevel")).resolve() == repo.resolve()
    (repo / ".gitignore").write_text("output/\n", encoding="utf-8")
    (repo / "a.txt").write_text("a\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "init")
    outside = base / "outside"
    (outside / "sub").mkdir(parents=True)
    (outside / "f1.txt").write_text("một", encoding="utf-8")
    (outside / "sub" / "f2.txt").write_text("hai", encoding="utf-8")
    prs = base / "prs.json"
    e = type("E", (), {})()
    e.base, e.repo, e.outside, e.prs, e.states, e.oids = base, repo, outside, prs, {}, {}

    def add_wt(name, state="merged", on_origin=True, link=False, old=True, oid=None):
        branch = f"feat/{name}"
        wt = base / name
        git(repo, "worktree", "add", "-b", branch, str(wt))
        if on_origin:
            git(repo, "update-ref", f"refs/remotes/origin/{branch}", branch)
        if old:
            age_files(wt)
        if link:
            make_dir_link(wt / (link if isinstance(link, str) else "output"), outside)
        if state:
            e.states[branch] = state
        if oid:
            e.oids[branch] = git(repo, "rev-parse", branch) if oid == "head" else oid
        rows = []
        for i, (b, st) in enumerate(e.states.items(), 1):
            row = {"number": i, "state": st.upper(), "headRefName": b}
            if b in e.oids:
                row["headRefOid"] = e.oids[b]
            rows.append(row)
        prs.write_text(json.dumps(rows), encoding="utf-8")
        return wt

    e.add_wt = add_wt
    prs.write_text("[]", encoding="utf-8")
    yield e
    # dọn: tháo link trước, chỉ xoá trong thư mục tạm của chính test
    for dp, dns, _ in os.walk(base):
        for d in list(dns):
            p = os.path.join(dp, d)
            if gc.classify_link(p):
                gc.remove_link_only(p, gc.classify_link(p))
                dns.remove(d)
    shutil.rmtree(base, ignore_errors=True)


def run(env, capsys, *args):
    code = gc.main(["--repo", str(env.repo), "--pr-json", str(env.prs), *args])
    return code, capsys.readouterr().out


def outside_state(env):
    return {str(p.relative_to(env.outside)): p.read_text(encoding="utf-8")
            for p in env.outside.rglob("*") if p.is_file()}


def snapshot(base: Path):
    snap = {}
    stack = [str(base)]
    while stack:
        d = stack.pop()
        for e in os.scandir(d):
            st = os.lstat(e.path)
            snap[e.path] = (st.st_size, st.st_mtime_ns)
            if gc.classify_link(e.path) is None and e.is_dir(follow_symlinks=False):
                stack.append(e.path)
    return snap


def test_apply_junction_target_survives(env, capsys):
    wt = env.add_wt("junc", link=True)
    before = outside_state(env)
    assert (wt / "output" / "f1.txt").exists()
    code, out = run(env, capsys, "--apply", "--only", "junc")
    assert code == 0, out
    assert not wt.exists()
    assert outside_state(env) == before
    assert "feat/junc" not in git(env.repo, "branch", "--list")
    assert "BÁO ĐỘNG" not in out


def test_apply_without_only_refused(env, capsys):
    env.add_wt("x")
    with pytest.raises(SystemExit) as ei:
        gc.main(["--repo", str(env.repo), "--pr-json", str(env.prs), "--apply"])
    assert ei.value.code == 2


def test_only_unknown_target(env, capsys):
    env.add_wt("x")
    code, _ = run(env, capsys, "--apply", "--only", "khong-co")
    assert code == 2
    assert (env.base / "x").exists()


@pytest.mark.parametrize("case,reason", [
    ("dirty", "thay đổi chưa commit"),
    ("untracked", "untracked"),
    ("open", "PR đang mở"),
    ("nopr", "không có PR"),
    ("closed", "đã đóng"),
    ("notorigin", "không còn trên origin"),
    ("ignored", "file ignored"),
    ("recent", "24 giờ"),
])
def test_skipped_and_untouched(env, capsys, case, reason):
    state = {"open": "open", "nopr": None, "closed": "closed"}.get(case, "merged")
    wt = env.add_wt("s", state=state, on_origin=(case != "notorigin"), link=True, old=(case != "recent"))
    if case == "dirty":
        (wt / "a.txt").write_text("sửa\n", encoding="utf-8")
    if case == "untracked":
        (wt / "moi.txt").write_text("x", encoding="utf-8")
    if case == "ignored":
        (wt / "output.bak").write_text("x", encoding="utf-8")
        # exclude chung của repo (không làm worktree thành sửa dở)
        (env.repo / ".git" / "info").mkdir(exist_ok=True)
        (env.repo / ".git" / "info" / "exclude").write_text("*.bak\n", encoding="utf-8")
    before = outside_state(env)
    code, out = run(env, capsys, "--apply", "--only", "s")
    assert code == 0
    assert "BỎ QUA" in out and reason in out, out
    assert wt.exists() and (wt / "output" / "f1.txt").exists()  # link còn nguyên, chưa tháo
    assert outside_state(env) == before


def test_main_checkout_never_target(env, capsys):
    env.add_wt("x")
    code, out = run(env, capsys, "--apply", "--only", str(env.repo))
    assert "checkout chính" in out
    assert env.repo.exists() and (env.repo / "a.txt").exists()


def test_unknown_pr_not_eligible(env, capsys, monkeypatch):
    env.add_wt("x")
    code = gc.main(["--repo", str(env.repo), "--pr-json", str(env.base / "khong-co.json")])
    out = capsys.readouterr().out
    assert code == 0 and "không rõ PR" in out and "đủ điều kiện 0" in out


def test_link_pointing_inside_skipped(env, capsys):
    wt = env.add_wt("in")
    (wt / "real").mkdir()
    (wt / "real" / "k.txt").write_text("k", encoding="utf-8")
    age_files(wt)
    make_dir_link(wt / "output", wt / "real")
    code, out = run(env, capsys, "--apply", "--only", "in")
    assert "trỏ vào trong worktree" in out
    assert wt.exists()


def test_listing_changes_nothing(env, capsys):
    env.add_wt("j", link=True)
    env.add_wt("k", state="open")
    before = snapshot(env.base)
    code, out = run(env, capsys)
    assert code == 0 and "ĐỦ ĐIỀU KIỆN" in out and "PR đang mở" in out
    assert "(ngoài)" in out
    assert snapshot(env.base) == before


def test_listing_json(env, capsys):
    env.add_wt("j", link=True)
    code, out = run(env, capsys, "--json")
    data = json.loads(out)
    names = {os.path.basename(w["path"]): w for w in data["worktrees"]}
    assert names["j"]["eligible"] and names["j"]["links"][0]["where"] == "ngoài"
    assert names["main"]["verdict"].startswith("BỎ QUA")
    assert data["eligible"] == 1


def test_remote_branches_listing(env, capsys):
    env.add_wt("m1")
    env.add_wt("o1", state="open")
    code, out = run(env, capsys, "--remote-branches")
    assert code == 0 and "feat/m1" in out and "feat/o1" not in out
    assert "có PR đã merge (và không có PR mở cùng nhánh): 1" in out


def _hook_outside_on_second_scan(env, monkeypatch, action):
    """Gọi `action()` ngay trước lần quét đích thứ hai (bước f) để giả lập job khác đang ghi/xoá."""
    real = gc.scan_tree
    calls = {"n": 0}
    out = os.path.normcase(os.path.realpath(str(env.outside)))

    def fake(root, *a, **k):
        if os.path.normcase(os.path.realpath(root)) == out:
            calls["n"] += 1
            if calls["n"] == 2:
                action()
        return real(root, *a, **k)

    monkeypatch.setattr(gc, "scan_tree", fake)


def test_target_gets_new_file_is_not_error(env, capsys, monkeypatch):
    env.add_wt("ad", link=True)
    _hook_outside_on_second_scan(env, monkeypatch, lambda: (env.outside / "sub" / "moi.bin").write_bytes(b"x" * 99))
    code, out = run(env, capsys, "--apply", "--only", "ad")
    assert code == 0, out
    assert "có thêm 1 mục" in out and "BÁO ĐỘNG" not in out
    assert not (env.base / "ad").exists()


def test_alarm_when_target_loses_file(env, capsys, monkeypatch):
    env.add_wt("lo", link=True)
    _hook_outside_on_second_scan(env, monkeypatch, lambda: (env.outside / "sub" / "f2.txt").unlink())
    code, out = run(env, capsys, "--apply", "--only", "lo")
    assert code == 3 and "BÁO ĐỘNG ĐỎ" in out
    assert "sub/f2.txt" in out and "kiểm các ví dụ này bằng tay" in out


def test_bytes_change_without_lost_entry_is_ok(env, capsys, monkeypatch):
    env.add_wt("by", link=True)
    _hook_outside_on_second_scan(env, monkeypatch, lambda: (env.outside / "f1.txt").write_text("dài hơn nhiều", encoding="utf-8"))
    code, out = run(env, capsys, "--apply", "--only", "by")
    assert code == 0 and "BÁO ĐỘNG" not in out


def test_file_behind_link_not_counted_as_ignored(env, capsys):
    (env.repo / ".git" / "info").mkdir(exist_ok=True)
    (env.repo / ".git" / "info" / "exclude").write_text("*.wav\n", encoding="utf-8")
    (env.outside / "tieng.wav").write_bytes(b"RIFF")
    wt = env.add_wt("bl", link="media")
    code, out = run(env, capsys)
    assert code == 0
    assert "ĐỦ ĐIỀU KIỆN" in out.split(str(wt))[1].split("- ")[0], out
    code, out = run(env, capsys, "--apply", "--only", "bl")
    assert code == 0 and not wt.exists()
    assert (env.outside / "tieng.wav").exists()


def test_branch_gone_but_head_equals_merged_pr(env, capsys):
    wt = env.add_wt("gone", on_origin=False, oid="head", link=True)
    code, out = run(env, capsys)
    assert "HEAD trùng PR đã merge" in out
    code, out = run(env, capsys, "--apply", "--only", "gone")
    assert code == 0 and not wt.exists()
    assert outside_state(env)["f1.txt"] == "một"


def test_branch_gone_head_differs_from_pr_skipped(env, capsys):
    wt = env.add_wt("gone2", on_origin=False, oid="0" * 40)
    code, out = run(env, capsys, "--apply", "--only", "gone2")
    assert "không còn trên origin" in out and wt.exists()


def test_pr_json_without_oid_still_read(env, capsys):
    env.add_wt("old", on_origin=False)  # không headRefOid
    code, out = run(env, capsys)
    assert code == 0 and "không còn trên origin" in out


def test_git_refusal_stops(env, capsys, monkeypatch):
    wt = env.add_wt("rf", link=True)
    real = gc.run_git

    def fake(args, cwd):
        if args[:2] == ["worktree", "remove"]:
            return 1, "", "từ chối giả"
        return real(args, cwd)

    monkeypatch.setattr(gc, "run_git", fake)
    code, out = run(env, capsys, "--apply", "--only", "rf")
    assert code == 1 and "từ chối giả" in out
    assert "feat/rf" in git(env.repo, "branch", "--list")
    assert outside_state(env)["f1.txt"] == "một"


def test_apply_does_not_evaluate_other_worktrees(env, capsys, monkeypatch):
    for n in ("a1", "a2", "a3"):
        env.add_wt(n)
    seen = []
    real = gc.evaluate
    monkeypatch.setattr(gc, "evaluate", lambda ctx, e: (seen.append(e["path"]), real(ctx, e))[1])
    code, out = run(env, capsys, "--apply", "--only", "a2")
    assert code == 0
    assert [os.path.basename(p) for p in seen] == ["a2"]


def test_classify_link_and_remove_keeps_target(tmp_path):
    tgt = tmp_path / "t"
    tgt.mkdir()
    (tgt / "f").write_text("x", encoding="utf-8")
    link = tmp_path / "l"
    make_dir_link(link, tgt)
    kind = gc.classify_link(str(link))
    assert kind in ("junction", "symlink")
    assert gc.classify_link(str(tgt)) is None
    sc = gc.scan_tree(str(tmp_path))
    assert sc.links == 1 and sc.files == 1  # không đi vào đích qua link
    gc.remove_link_only(str(link), kind)
    assert not os.path.lexists(link) and (tgt / "f").read_text(encoding="utf-8") == "x"


def test_parse_helpers():
    wl = gc.parse_worktree_list("worktree /a/main\nHEAD abc\nbranch refs/heads/main\n\n"
                                "worktree /a/w\nHEAD def\ndetached\nlocked why\n")
    assert wl[0]["branch"] == "main" and wl[1]["detached"] and wl[1]["locked"]
    m, u, i = gc.parse_status(" M a\0?? b\0!! c/\0R  new\0old\0")
    assert m and u == ["b"] and i == ["c/"]
    idx = gc.pr_index([{"state": "MERGED", "headRefName": "x"}, {"state": "OPEN", "headRefName": "x"},
                       {"state": "CLOSED", "headRefName": "y"}, {"state": "MERGED", "headRefName": "y"}])
    assert idx == {"x": "open", "y": "merged"}


def test_source_has_no_forced_or_recursive_delete():
    text = SRC.read_text(encoding="utf-8")
    assert "--force" not in text
    assert "rmtree" not in text
    assert "shell=True" not in text
    assert "os.system" not in text
