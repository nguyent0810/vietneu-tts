"""tools/lead3: sổ lời chủ kênh + thẻ nhắc sau khi nén. Chạy tiến trình con với thư mục giả, không đụng ~/.claude thật."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

D = Path(__file__).resolve().parents[1] / "tools" / "lead3"


@pytest.fixture
def nha(tmp_path):
    """(chạy, thư mục dự án giả của /…/Kho mã/repo)."""
    repo = tmp_path / "Kho mã" / "repo"
    (repo / "con" / "chau").mkdir(parents=True)
    proj = tmp_path / "cfg" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(repo.resolve()))
    proj.mkdir(parents=True)

    def run(script, *args, cwd=repo, **env):
        e = {k: v for k, v in os.environ.items() if k not in ("LEAD_PROJECT_DIR", "CLAUDE_PROJECT_DIR", "PYTHONUTF8", "PYTHONIOENCODING")}
        return subprocess.run([sys.executable, str(D / script), *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                              env={**e, "CLAUDE_CONFIG_DIR": str(tmp_path / "cfg"), "LC_ALL": "C", "PYTHONCOERCECLOCALE": "0", "PYTHONUTF8": "0", **env})
    return run, proj


def _tin(text, at="2099-01-02T18:30:00Z", **kw):
    return json.dumps({"type": "user", "timestamp": at, "origin": {"kind": "human"}, "message": {"content": text}, **kw}, ensure_ascii=False, separators=(",", ":")) + "\n"


def test_chi_ghi_tin_nguoi_go_va_chay_lai_khong_lap(nha):
    run, proj = nha
    f = proj / "abcdef1234.jsonl"
    f.write_text(_tin("Đổi khung giờ <system-reminder>bí mật</system-reminder>") + _tin("máy", origin={"kind": "agent"}) + _tin("nhánh phụ", isSidechain=True)
                 + json.dumps({"type": "attachment", "timestamp": "2099-01-02T19:00:00Z", "attachment": {"type": "queued_command", "prompt": "chen giữa lượt", "origin": {"kind": "human"}}}) + "\n",
                 encoding="utf-8")
    assert "+2 tin" in run("po_log.py", "update").stdout and "+0 tin" in run("po_log.py", "update").stdout
    so = (proj / "memory" / "po_log" / "2099-01.md").read_text(encoding="utf-8")
    assert "- 2099-01-03 Sat 01:30 [abcdef12] Đổi khung giờ\n" in so and "chen giữa lượt" in so and "bí mật" not in so and "máy" not in so and "nhánh phụ" not in so
    with f.open("a", encoding="utf-8") as h:
        h.write(_tin("Tin mới"))
    assert "+1 tin" in run("po_log.py", "update").stdout
    assert "Đổi khung giờ" in run("po_log.py", "search", "doi khung gio").stdout


def _so(proj):
    return "".join(p.read_text(encoding="utf-8") for p in sorted((proj / "memory" / "po_log").glob("*.md")))


def test_dong_dang_ghi_do_khong_mat_tin(nha):
    run, proj = nha
    f, dong = proj / "s.jsonl", _tin("Lời đang ghi dở").encode()
    f.write_bytes(_tin("Lời một").encode() + dong[:-20])
    assert "+1 tin" in run("po_log.py", "update").stdout and "+0 tin" in run("po_log.py", "update").stdout
    f.write_bytes(_tin("Lời một").encode() + dong + _tin("Lời ba").encode()[:-1])               # dòng cuối đủ JSON, chỉ thiếu xuống dòng
    assert "+2 tin" in run("po_log.py", "update").stdout
    with f.open("ab") as h:
        h.write(b"\n" + _tin("Lời bốn").encode())
    assert "+1 tin" in run("po_log.py", "update").stdout
    so = _so(proj)
    assert [so.count(x) for x in ("Lời một", "Lời đang ghi dở", "Lời ba", "Lời bốn")] == [1, 1, 1, 1]


def test_so_vi_tri_hong_thi_doc_lai_ma_khong_ghi_lap(nha):
    run, proj = nha
    (proj / "s.jsonl").write_text(_tin("Lời một\nhai dòng") + _tin("Lời hai"), encoding="utf-8")
    run("po_log.py", "update")
    truoc, state = _so(proj), proj / "memory" / "po_log" / ".state.json"
    for hong in ("", "{hỏng", "[]", '{"x": "y"}'):
        state.write_text(hong, encoding="utf-8")
        r = run("po_log.py", "update")
        assert r.returncode == 0 and "+0 tin" in r.stdout and _so(proj) == truoc, hong
    assert json.loads(state.read_text(encoding="utf-8")) and not list(state.parent.glob("*.tmp"))


def test_dong_la_khong_lam_sap_va_khong_nuot_tin(nha):
    run, proj = nha
    la = [_tin("x", message=None), _tin(None), _tin([{"type": "text", "text": None}, "chuỗi"]), '"human"\n', '["human"]\n', "{hỏng human\n",
          _tin("x", origin="human"), json.dumps({"type": "attachment", "attachment": {"type": "queued_command", "origin": {"kind": "human"}, "prompt": None}}) + "\n"]
    dai = json.dumps({"parent": "p" * 900, "origin": {"kind": "human"}, "timestamp": "2099-01-02T18:30:00Z", "type": "user",
                      "message": {"content": "type nằm sau byte 600, có khoảng trắng"}}, ensure_ascii=False) + "\n"
    (proj / "s.jsonl").write_text("".join(la) + dai + _tin("Thiếu giờ", at=None) + _tin("Giờ sai", at="hôm qua") + _tin("nửa emoji").replace("nửa emoji", "nửa \\ud83d emoji")
                                  + _tin("Tin cuối"), encoding="utf-8")
    r = run("po_log.py", "update")
    assert r.returncode == 0 and "+5 tin" in r.stdout, r.stderr
    so = _so(proj)
    assert all(x in so for x in ("sau byte 600", "Thiếu giờ", "Giờ sai", "emoji", "Tin cuối"))
    assert "+0 tin" in run("po_log.py", "update").stdout


def test_xuong_dong_kieu_windows_khong_vo_muc_va_khong_ghi_lap(nha):
    run, proj = nha
    (proj / "s.jsonl").write_text(_tin("Dòng một\r\ndòng hai\r- gạch đầu dòng\rhết"), encoding="utf-8")
    run("po_log.py", "update")
    raw = b"".join(p.read_bytes() for p in (proj / "memory" / "po_log").glob("*.md"))
    assert b"\r" not in raw and raw.count(b"\n- ") == 0 and "\n    - gạch đầu dòng\n    hết\n" in raw.decode()
    (proj / "memory" / "po_log" / ".state.json").unlink()
    assert "+0 tin" in run("po_log.py", "update").stdout
    out = run("po_log.py", "search", "gach dau dong").stdout
    assert "Dòng một" in out and "(1 kết quả, in 1 gần nhất)" in out


def test_tim_voi_n(nha):
    run, proj = nha
    (proj / "s.jsonl").write_text("".join(_tin(f"việc số {i}") for i in range(3)), encoding="utf-8")
    run("po_log.py", "update")
    assert run("po_log.py", "search", "viec so", "-n", "0").stdout == "(3 kết quả, in 0 gần nhất)\n"
    hai = run("po_log.py", "search", "viec so", "-n", "2").stdout
    assert "việc số 0" not in hai and "việc số 2" in hai and "in 2 gần" in hai and "in 3 gần" in run("po_log.py", "search", "viec so", "-n", "9").stdout


def test_ghi_tay(nha, tmp_path):
    run, proj = nha
    assert run("po_log.py", "add", "Nhớ việc này\ndòng hai").returncode == 0 and "[chen] Nhớ việc này\n    dòng hai" in _so(proj)
    assert "Nhớ việc này" in run("po_log.py", "recent").stdout
    r = run("po_log.py", "add", "x", cwd=tmp_path)
    assert r.returncode == 1 and len(list((tmp_path / "cfg" / "projects").iterdir())) == 1           # không tự tạo thư mục dự án giả


def test_do_thu_muc_du_an(nha, tmp_path):
    run, proj = nha
    (proj / "x.jsonl").write_text(_tin("một"), encoding="utf-8")
    assert "+1 tin" in run("po_log.py", "update", cwd=tmp_path / "Kho mã" / "repo" / "con" / "chau").stdout       # đứng ở thư mục con
    khac = tmp_path / "khac"
    khac.mkdir()
    (khac / "y.jsonl").write_text(_tin("hai"), encoding="utf-8")
    assert "+1 tin" in run("po_log.py", "update", LEAD_PROJECT_DIR=str(khac)).stdout and (khac / "memory" / "po_log").is_dir()
    r = run("po_log.py", "update", cwd=tmp_path)                                                                   # chưa có dự án: báo, không tự tạo
    assert r.returncode == 1 and "LEAD_PROJECT_DIR" in r.stdout and len(list((tmp_path / "cfg" / "projects").iterdir())) == 1


def test_khong_lac_sang_du_an_cua_thu_muc_nha(nha, tmp_path):
    """Đứng ở worktree ngoài repo: từng leo tới dự án mở ở thư mục nhà rồi tạo sổ trong đó."""
    run, _ = nha
    nha_ = (tmp_path / "nha").resolve()
    (nha_ / "ma" / "wt").mkdir(parents=True)
    for p in (nha_, nha_.parent):
        (tmp_path / "cfg" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(p))).mkdir()
    r = run("po_log.py", "update", cwd=nha_ / "ma" / "wt", HOME=str(nha_))
    assert r.returncode == 1 and "LEAD_PROJECT_DIR" in r.stdout
    assert run("nhac_lead.py", cwd=nha_ / "ma" / "wt", HOME=str(nha_)).returncode == 0
    assert not list((tmp_path / "cfg").rglob("po_log"))


def test_the_nhac(nha, tmp_path):
    run, proj = nha
    (proj / "memory").mkdir()
    (proj / "memory" / "so_viec.md").write_text("<!-- ghi chú ẩn -->\n# Việc dở\n" + "x" * 9000, encoding="utf-8")
    (proj / "x.jsonl").write_text(_tin("Lời mới nhất"), encoding="utf-8")
    out = run("nhac_lead.py").stdout
    assert out.startswith("# THẺ NHẮC LEAD") and "# Việc dở" in out and "ghi chú ẩn" not in out and "Lời mới nhất" in out and len(out) <= 9501
    assert "Luật hay quên" in out and str(D / "po_log.py") in out
    r = run("nhac_lead.py", cwd=tmp_path)                                                                          # chưa có gì: vẫn không chặn phiên
    assert r.returncode == 0 and "Luật hay quên" in r.stdout


def test_the_nhac_khong_bao_gio_chan_phien(nha, tmp_path):
    run, proj = nha
    le = tmp_path / "le"
    le.mkdir()
    (le / "nhac_lead.py").write_bytes((D / "nhac_lead.py").read_bytes())                           # thiếu po_log.py bên cạnh
    r = run(le / "nhac_lead.py")
    assert r.returncode == 0 and "Luật hay quên" in r.stdout
    (le / "po_log.py").write_text("raise RuntimeError('hỏng')", encoding="utf-8")
    assert run(le / "nhac_lead.py").returncode == 0
    code = f"import os, sys, runpy; os.rmdir(os.getcwd()); sys.argv = ['x']; runpy.run_path({str(D / 'nhac_lead.py')!r}, run_name='__main__')"
    mat = tmp_path / "mat"
    mat.mkdir()
    r = subprocess.run([sys.executable, "-c", code], cwd=mat, capture_output=True, text=True, encoding="utf-8",
                       env={**{k: v for k, v in os.environ.items() if k not in ("LEAD_PROJECT_DIR", "CLAUDE_PROJECT_DIR")}, "CLAUDE_CONFIG_DIR": str(tmp_path / "cfg")})
    assert r.returncode == 0 and "Luật hay quên" in r.stdout                                      # thư mục đang đứng đã bị xoá
    # Gọi bằng đường dẫn tương đối, thư mục đang đứng đã mất, locale C
    code = (f"import os; s = open({str(D / 'nhac_lead.py')!r}, encoding='utf-8').read(); os.rmdir(os.getcwd()); "
            "exec(compile(s, 'nhac_lead.py', 'exec'), {'__name__': '__main__', '__file__': 'tools/lead3/nhac_lead.py'})")
    mat.mkdir()
    r = subprocess.run([sys.executable, "-c", code], cwd=mat, capture_output=True, env={
        **{k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "LEAD_", "CLAUDE_"))}, "LC_ALL": "C", "PYTHONCOERCECLOCALE": "0", "PYTHONUTF8": "0"})
    assert r.returncode == 0 and "Luật hay quên" in r.stdout.decode("utf-8"), r.stderr


def test_khong_co_duong_dan_may():
    for f in D.iterdir():
        if f.is_file():
            t = f.read_text(encoding="utf-8")
            assert not re.search(r"/Users/|/home/|-Users-|\b\d{1,3}(?:\.\d{1,3}){3}\b|\w@\w+\.\w+", t), f.name
    cfg = json.loads(re.search(r"```json\n(.+?)```", (D / "README.md").read_text(encoding="utf-8"), re.S)[1])
    assert "tools/lead3/nhac_lead.py" in cfg["hooks"]["SessionStart"][0]["hooks"][0]["command"]


def test_ten_thu_muc_co_dau_khi_he_thong_doc_tung_byte(tmp_path, monkeypatch):
    """Linux + LC_ALL=C: getcwd trả mỗi byte của chữ có dấu thành một ký tự; tên thư mục dự án vẫn phải khớp Claude Code (CI 23/12)."""
    monkeypatch.syspath_prepend(str(D))
    import po_log
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    monkeypatch.delenv("LEAD_PROJECT_DIR", raising=False)
    thuong = "/x/Kho mã Việt/repo"
    vo = thuong.encode().decode("ascii", "surrogateescape")
    for p in (thuong, vo, "/x/Kho mã " + "Việt".encode().decode("ascii", "surrogateescape") + "/repo"):
        assert Path(po_log.project_dir(p)).name == "-x-Kho-m--Vi-t-repo"


def test_doi_so_lenh_co_dau_khi_he_thong_doc_tung_byte(tmp_path, monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(D))
    import po_log
    out = tmp_path / "memory" / "po_log"
    monkeypatch.setattr(po_log, "PROJ", str(tmp_path))
    monkeypatch.setattr(po_log, "OUT", str(out))
    monkeypatch.setattr(po_log, "STATE", str(out / ".state.json"))
    vo = lambda t: t.encode().decode("ascii", "surrogateescape")  # noqa: E731
    monkeypatch.setattr(sys, "argv", ["po_log.py", "add", vo("Nhớ việc này")])
    assert po_log.main() == 0 and "[chen] Nhớ việc này" in "".join(p.read_text(encoding="utf-8") for p in out.glob("*.md"))
    monkeypatch.setattr(sys, "argv", ["po_log.py", "search", vo("việc này")])
    assert po_log.main() == 0 and "Nhớ việc này" in capsys.readouterr().out


def test_the_nhac_in_viec_qua_han_khi_dung_trong_repo(nha, tmp_path):
    run, _ = nha
    (tmp_path / "tools").mkdir()
    f = tmp_path / "tools" / "review_due.py"
    f.write_text("def load(): return {}\ndef due(today, log): return [f'ĐO việc {i} ' + 'x' * 300 for i in range(7)]\n", encoding="utf-8")
    assert "Việc quá hạn" not in run("nhac_lead.py", cwd=tmp_path).stdout          # chưa có sổ review (worktree): không báo oan
    (tmp_path / "output" / "cl_staging").mkdir(parents=True)
    (tmp_path / "output" / "cl_staging" / "review_log.json").write_text("{}", encoding="utf-8")
    out = run("nhac_lead.py", cwd=tmp_path).stdout
    dong = [x for x in out.splitlines() if x.startswith("- ĐO việc")]
    assert len(dong) == 5 and all(len(x) <= 122 for x in dong) and "còn 2 việc nữa" in out
    f.write_text("raise SystemExit(3)\n", encoding="utf-8")
    r = run("nhac_lead.py", cwd=tmp_path)
    assert r.returncode == 0 and "Việc quá hạn" not in r.stdout and "Luật hay quên" in r.stdout
