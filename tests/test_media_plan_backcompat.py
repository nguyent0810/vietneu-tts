"""Hồi quy (PR ảnh tĩnh cộng đồng 03/12): plan + shotlist cân lại, catalog cục bộ, không `--online` -> `fill` cho ra
ĐÚNG kết quả của code trước PR (golden sinh từ origin/main 6547a6e, `tests/fixtures/media_plan_fill_backcompat.json`)."""
import json
import random
from pathlib import Path

import pytest
from PIL import Image

import long_script_lint  # noqa: F401  (nạp bản repo trước khi đổi ROOT)
from tools.long import media_plan as M
from tools.long import rebalance_config as RC
from tools.long import shotlist as S

GOLDEN = Path(__file__).parent / "fixtures/media_plan_fill_backcompat.json"
KEY, PID = "fs_bc", "L_fs_bc"
WORDS = " ".join(["chữ"] * 20)


def _noise(p, seed):
    rnd = random.Random(str(seed))
    im = Image.new("RGB", (48, 27))
    im.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(48 * 27)])
    im.save(p)


def _beat(b, role="CHAR", src="ai", **kw):
    return {"b": b, "lines": [b], "role": role, "source": src, "hold_s": S.est_duration(f"Câu {b} {WORDS}."),
            "cast": [], "fact_terms": [], "transition_in": "cut", "role_reason": "", **kw}


@pytest.fixture
def repo(tmp_path, monkeypatch):
    data = tmp_path / "output/cl_staging/long"
    rel = f"output/cl_staging/long/research/ai_media/{KEY}/"
    (data / "research/ai_media" / KEY).mkdir(parents=True)
    (data / "shotlist").mkdir(parents=True)
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "DATA", data)
    monkeypatch.setattr(M, "GROK", tmp_path / "output/cl_staging/grokbot")
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", None)
    monkeypatch.setattr(M, "ONLINE", False)
    monkeypatch.setattr(M, "DEPTH_READY", lambda p: False)
    monkeypatch.setattr(M, "FRAMES", lambda p: None)
    monkeypatch.setattr(M, "STILL_ADAPTERS", {})   # không được gọi khi không online
    monkeypatch.setenv("SOURCE_CAPACITY", str(tmp_path / "sc.json"))
    bl = tmp_path / "bl.json"
    bl.write_text(json.dumps({"entries": []}), encoding="utf-8")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(bl))
    for i in range(1, 31):
        if i not in (10, 15, 20, 24, 28):
            _noise(tmp_path / rel / f"ai_b{i:03d}.png", i)
    return data


def test_plan_cu_fill_khong_online_y_nhu_truoc_pr(repo):
    beats = [_beat(i, "ESTAB" if i == 1 else "CHAR") for i in range(1, 31)]
    beats[9] = _beat(10, "INSERT", "public", source_plan="ai", via="image", community=True, demoted="cộng đồng trước")
    beats[14] = _beat(15, "SYMBOL", "hf", source_plan="ai", via="scene", fact_terms=["kim lâu"], demoted="x")
    beats[19] = _beat(20, "CHAR", "reuse", source_plan="ai", via="crop", reuse_of="ai_b002", crop=[.5, .35, .62], cam="push_in", demoted="x")
    beats[23] = _beat(24, "INSERT", "public", source_plan="ai", via="image", demoted="x")
    beats[27] = _beat(28, "CHAR", "public", source_plan="ai", via="image", demoted="x")
    scr = [f"Câu {i} {WORDS}." for i in range(1, 31)]
    sl = {"id": PID, "version": 2, "script_sha1": S.sha1_lines(scr), "factpack_sha1": "0" * 40,
          "bible": {"world": "", "world_en": "", "cast": {}, "props": [], "palette": {}, "negative": [], "motifs": [], "llm_todo": []},
          "beats": beats, "warnings": [],
          "rebalance": {"profile": "fs", "caps": RC._CAPS["current"]["fs"], "kept": [], "clip_fallback": {}, "ai_slack": 0}}
    sl["quota"] = S.quota(beats)
    (repo / "shotlist" / f"{PID}.json").write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
    (repo / f"plan_{PID}.json").write_text(json.dumps([{"id": PID, "series": "fs", "script": scr, "media": {}, "visuals": {}}],
                                                      ensure_ascii=False), encoding="utf-8")
    (repo / "public_catalog.json").write_text(json.dumps([
        {"kind": "museum", "ref": "met:5", "title": "Bình gốm", "year": 1700, "roles": ["INSERT"], "note": "tuyển tay"},
        {"kind": "commons", "file": "File:Hanoi 1900.jpg", "by": True, "profiles": ["fs"], "roles": ["INSERT"]}],
        ensure_ascii=False), encoding="utf-8")
    rc = M.cmd_fill(PID, write=True)
    row = json.loads((repo / f"plan_{PID}.json").read_text(encoding="utf-8"))[0]
    out = json.loads((repo / "shotlist" / f"{PID}.json").read_text(encoding="utf-8"))
    got = {"rc": rc, "media": row["media"], "visuals": row["visuals"], "chapter_bg": row.get("chapter_bg"),
           "beats": [{k: b.get(k) for k in ("b", "source", "via", "fill_note", "community_miss")}
                     for b in out["beats"] if b["b"] in (10, 15, 20, 24, 28)],
           "rebalance": out["rebalance"]}
    want = json.loads(GOLDEN.read_text(encoding="utf-8"))
    want.pop("_note")
    assert json.loads(json.dumps(got, ensure_ascii=False)) == want
