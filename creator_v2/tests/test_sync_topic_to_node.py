"""sync_topic_to_node: chọn đủ ảnh/clip dấu soát băm, và không bỏ qua file nhỏ cùng kích thước khác nội dung. Không mạng."""
import hashlib
import importlib.util
import json
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("sync_node", CODE / "tools/ops/sync_topic_to_node.py")
sn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sn)
T = "demo-topic"


def _make(root: Path):
    d = root / "data/long" / T
    o = root / "output/long" / T
    (d).mkdir(parents=True)
    (o / "img").mkdir(parents=True)
    (o / "broll").mkdir()
    (d / "spec.json").write_text(json.dumps({"imgs": {"t03": "x", "a01": "y"}}), encoding="utf-8")
    (d / "ch01.json").write_text(json.dumps({"scenes": [{"type": "photo", "img": "t03"}, {"type": "photo", "bg": "a01"},
                                                         {"type": "clip", "vid": "77"}]}), encoding="utf-8")
    for n in ("t03.jpg", "a01.jpg"):
        (o / "img" / n).write_bytes(b"jpg" + n.encode())
    (o / "broll" / "77.mp4").write_bytes(b"mp4")
    (o / "qa_imgs.ok").write_text("a" * 64, encoding="utf-8")
    (o / "t03.jpg").write_bytes(b"thumb")   # thumb ở gốc: vẫn không được chép
    (root / "motion/hf/compositions/long").mkdir(parents=True)
    (root / "data/channel_titles").mkdir(parents=True)


def test_img_t03_duoc_chon(tmp_path, monkeypatch):
    _make(tmp_path)
    monkeypatch.setattr(sn, "ROOT", tmp_path)
    rels = {r for _, r in sn.plan_files(T, "full", False, False)}
    assert f"output/long/{T}/img/t03.jpg" in rels      # trước đây trượt vì mẫu thumb t[0-9]*.jpg
    assert f"output/long/{T}/img/a01.jpg" in rels
    assert f"output/long/{T}/broll/77.mp4" in rels
    assert f"output/long/{T}/qa_imgs.ok" in rels
    assert f"output/long/{T}/t03.jpg" not in rels      # thumb gốc vẫn bị bỏ


def test_cung_kich_thuoc_khac_noi_dung_van_gui(tmp_path, monkeypatch):
    _make(tmp_path)
    monkeypatch.setattr(sn, "ROOT", tmp_path)
    monkeypatch.setattr(sn, "REMOTE_DIR", "R")
    files = [(p, r) for p, r in sn.plan_files(T, "full", False, False) if r.endswith(("qa_imgs.ok", "img/a01.jpg"))]
    assert len(files) == 2
    sizes, hashes, sent = {}, {}, []
    for p, r in files:
        sizes[sn.rpath(r)] = p.stat().st_size
        hashes[sn.rpath(r)] = hashlib.sha256(p.read_bytes()).hexdigest()
    hashes[sn.rpath(files[0][1]) if files[0][1].endswith("ok") else sn.rpath(files[1][1])] = "0" * 64   # stamp khác nội dung
    monkeypatch.setattr(sn, "remote_sizes", lambda h, rels: sizes)
    monkeypatch.setattr(sn, "remote_hashes", lambda h, rels: {k: v for k, v in hashes.items() if k in rels})

    class P:
        stdin = None
        def wait(self): return 0
    class Tar:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def add(self, p, arcname=None, recursive=False): sent.append(arcname)
    monkeypatch.setattr(sn.subprocess, "Popen", lambda *a, **k: type("Q", (), {"stdin": type("S", (), {"close": lambda s: None})(), "wait": lambda s, *a, **k: 0})())
    monkeypatch.setattr(sn.tarfile, "open", lambda *a, **k: Tar())
    sn.push("h", files, False)
    assert [s for s in sent if s.endswith("qa_imgs.ok")] and not [s for s in sent if s.endswith("a01.jpg")]


def test_remote_hashes_mot_lan_ssh(monkeypatch):
    calls = []
    class R: stdout = ("a" * 64) + "  x/y.json\n" + ("b" * 64) + "  z.ok\n"
    monkeypatch.setattr(sn, "ssh", lambda host, cmd, **kw: (calls.append((cmd, kw)), R)[1])
    out = sn.remote_hashes("h", ["x/y.json", "z.ok"])
    assert out == {"x/y.json": "a" * 64, "z.ok": "b" * 64}
    assert len(calls) == 1 and calls[0][1]["input"] == "x/y.json\nz.ok\n"


def test_ssh_stdin_not_combined_with_input(monkeypatch):
    calls = []
    monkeypatch.setattr(sn.subprocess, "run", lambda *a, **k: calls.append(k))
    sn.ssh("h", "ls", input="x")
    sn.ssh("h", "ls")
    assert "stdin" not in calls[0] and calls[0]["input"] == "x"
    assert calls[1]["stdin"] == sn.subprocess.DEVNULL


def test_pull_keo_ca_captions_srt(tmp_path, monkeypatch):
    """#842: --pull phải kéo captions.vi.srt cùng final.*; ssh giả, không mạng."""
    (tmp_path / "output/long" / T).mkdir(parents=True)
    monkeypatch.setattr(sn, "ROOT", tmp_path)
    listing = "final.mp4\t4\ncaptions.vi.srt\t5\nfinal.commit\t3\nimg/a.jpg\t9\nch01/silent.mp4\t2\n"
    cmds = []

    class R:
        stdout = listing

    monkeypatch.setattr(sn, "ssh", lambda host, cmd, **kw: (cmds.append(cmd), R)[1])
    fetched = []

    def fake_run(args, stdout=None, **kw):
        rel = args[-1].rsplit(f"{T}/", 1)[1]
        fetched.append(rel)
        stdout.write(b"x" * {"final.mp4": 4, "captions.vi.srt": 5, "final.commit": 3, "ch01/silent.mp4": 2}[rel])
        class P: returncode = 0
        return P

    monkeypatch.setattr(sn.subprocess, "run", fake_run)
    sn.pull("h", T, False)
    assert "captions.vi.srt" in cmds[0]
    assert sorted(fetched) == ["captions.vi.srt", "ch01/silent.mp4", "final.commit", "final.mp4"]
    assert (tmp_path / "output/long" / T / "captions.vi.srt").read_bytes() == b"xxxxx"


def test_phu_de_cung_co_so_bang_noi_dung():
    """Thu giọng lại chỉ đổi mốc giờ: captions.vi.srt giữ nguyên số byte."""
    assert sn._small_by_content("captions.vi.srt", 78687)
    assert not sn._small_by_content("final.mp4", 78687)


def test_giong_cung_kich_thuoc_khac_noi_dung_van_gui(tmp_path, monkeypatch, capsys):
    """voice.wav lớn hơn SMALL_FILE, thu lại ra đúng số byte cũ: vẫn phải nằm trong danh sách gửi."""
    monkeypatch.setattr(sn, "SMALL_FILE", 4)
    monkeypatch.setattr(sn, "REMOTE_DIR", "R")
    files = []
    for n, rel in (("voice.wav", "output/long/demo/ch02/voice.wav"), ("77.mp4", "output/long/demo/broll/77.mp4")):
        p = tmp_path / n
        p.write_bytes(b"giong moi")
        files.append((p, rel))
    monkeypatch.setattr(sn, "remote_sizes", lambda h, rels: {sn.rpath(r): p.stat().st_size for p, r in files})
    monkeypatch.setattr(sn, "remote_hashes", lambda h, rels: {r: "0" * 64 for r in rels})
    sn.push("mint", files, dry=True)
    assert "cần gửi 1 " in capsys.readouterr().out      # giọng gửi lại; clip lớn cùng kích thước vẫn bỏ qua
