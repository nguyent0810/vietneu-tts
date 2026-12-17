import json
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import broll_search  # noqa: E402


def test_run_merges_index_into_cands_and_survives_overwrite(tmp_path, monkeypatch):
    monkeypatch.setattr(broll_search, "ROOT", tmp_path)
    tdir = tmp_path / "output" / "long" / "t1"
    (tdir / "broll").mkdir(parents=True)
    (tdir / "broll_cands.json").write_text(json.dumps({"old": {"q": "x"}}), encoding="utf-8")

    def search(topic, queries):
        idx_p = tdir / "broll" / "index.json"
        idx_p.write_text(json.dumps({"1": {"q": "fog"}, "2": {"q": "fog"}}), encoding="utf-8")

    fake = types.ModuleType("fake_src")
    fake.search = search
    monkeypatch.setitem(sys.modules, "fake_src", fake)

    assert broll_search.run("t1", ["fog"], ("fake_src",)) == {"fake_src": "ok"}
    cands_p = tdir / "broll_cands.json"
    assert set(json.loads(cands_p.read_text(encoding="utf-8"))) == {"old", "1", "2"}

    # fetch_broll ghi đè index.json chỉ còn clip đang dùng: ứng viên vẫn còn
    (tdir / "broll" / "index.json").write_text(json.dumps({"1": {"q": "fog"}}), encoding="utf-8")
    assert set(json.loads(cands_p.read_text(encoding="utf-8"))) == {"old", "1", "2"}
