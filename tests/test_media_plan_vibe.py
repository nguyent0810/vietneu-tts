"""media_plan + lọc vibe (look PR 2, thiết kế 04/12 §3.5, test 15–18): hook `M.VIBE` trong `_public_still` trước dHash,
shadow chỉ cảnh báo, enforce loại, catalog tuyển tay không bao giờ loại, khối ký ức chỉ lấy tư liệu công cộng, plan không
bật vibe không gọi hook. Không mạng (adapter/tải thử giả của test_media_plan_public_sources)."""
import json

import pytest

from tools.long import media_plan as M
from tools.long import rebalance_config as RC
from tests.test_media_plan_public_sources import PID, _beat, _plan, _row_sl, bt, env  # noqa: F401  (fixture env)

ENF = {"id": "fs.1", "mode": "enforce", "opening": False, "pid": PID}
SHADOW = {**ENF, "mode": "shadow"}


@pytest.fixture
def judge(monkeypatch):
    """VIBE giả: đường dẫn trong `bad` -> reject (điểm −0,2), còn lại pass; ghi các file đã chấm."""
    seen, bad = [], set()

    def fake(path, beat, text, text_en, opening):
        seen.append(path)
        return {"v": "reject", "s": -0.2, "why": "lệch vibe"} if path in bad else {"v": "pass", "s": 0.05}
    monkeypatch.setattr(M, "VIBE", fake)
    return seen, bad


def _two(env):
    a = env.cand("japansearch", "jps:a", seed="anh-a")
    b = env.cand("japansearch", "jps:b", seed="anh-b")
    return env.files[M._spec_id(a["spec"])], env.files[M._spec_id(b["spec"])]


def test_enforce_loai_ung_vien_truoc_dhash(env, judge):
    """Test 16: ứng viên 1 bị loại -> nhận ứng viên 2; dHash ứng viên 1 không vào `hashes`; `rejected` có ref 1."""
    seen, bad = judge
    pa, pb = _two(env)
    bad.add(pa)
    ctx = {"vibe": dict(ENF)}
    got = M._public_still(bt("INSERT"), "bát hương", "fs", set(), ctx)
    assert got["ref"] == "jps:b" and "_vibe" not in got
    assert ctx["rejected"] == {"jps:a"} and ctx["hashes"] == {M._dhash(pb)}
    assert seen == [pa, pb]


def test_shadow_chi_canh_bao(env, judge):
    seen, bad = judge
    pa, _ = _two(env)
    bad.add(pa)
    got = M._public_still(bt("INSERT"), "bát hương", "fs", set(), {"vibe": dict(SHADOW)})
    assert got["ref"] == "jps:a" and got["_vibe"]["v"] == "warn" and got["_vibe"]["would"] == "reject"


def test_moi_ung_vien_bi_loai_thi_het(env, judge, monkeypatch):
    """Test 17 (mức _public_still): hết ứng viên -> None; trần tải thử khi enforce là LOOK_MAX_FETCH_PER_BEAT."""
    seen, bad = judge
    for k in range(7):
        c = env.cand("japansearch", f"jps:x{k}", seed=f"x{k}")
        bad.add(env.files[M._spec_id(c["spec"])])
    assert M._public_still(bt("INSERT"), "bát hương", "fs", set(), {"vibe": dict(ENF)}) is None
    assert len(seen) == RC.LOOK_MAX_FETCH_PER_BEAT


def _look_sl(env, vibe="fs.1", mode="enforce"):
    p = env.root / "output/cl_staging/long/shotlist" / f"{PID}.json"
    sl = json.loads(p.read_text(encoding="utf-8"))
    sl["look"] = {"v": 1, "profile": "fs", "tone": "fs.2", "vibe": vibe, "vibe_mode": mode if vibe else None, "memory": []}
    p.write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")


def test_fill_moi_ung_vien_bi_loai_ve_community_miss(env, judge, monkeypatch):
    """Test 17 (mức fill): beat cộng đồng mà mọi ứng viên bị vibe loại -> community_miss, fill không ném."""
    monkeypatch.setattr(M, "TONE_ENSURE", lambda *a: None)
    seen, bad = judge
    for k in range(3):
        c = env.cand("japansearch", f"jps:y{k}", seed=f"y{k}")
        bad.add(env.files[M._spec_id(c["spec"])])
    _plan(env, [_beat(40, "INSERT", "public", source_plan="ai", via="image", demoted="x", community=True)])
    _look_sl(env)
    M.cmd_fill(PID, write=True)
    sl = M.load_shotlist(PID)
    b40 = next(b for b in sl["beats"] if b["b"] == 40)
    assert b40.get("community_miss") is True and seen


def test_catalog_tuyen_tay_khong_bao_gio_bi_loai(env, judge):
    """Test 18: catalog tuyển tay bị chấm reject (enforce) -> vẫn gắn, spec có vibe.v == warn (would reject)."""
    seen, bad = judge
    item = {"kind": "museum", "ref": "met:77", "roles": ["INSERT"]}
    (env.root / "output/cl_staging/long/public_catalog.json").write_text(json.dumps([item]), encoding="utf-8")
    p = env.root / "imgs" / "cat.jpg"
    from tests.test_media_plan_public_sources import img
    env.files["met:77"] = img(p, (2400, 1600), "cat")
    bad.add(p)
    _plan(env, [_beat(40, "INSERT", "public", source_plan="ai", via="image", demoted="x")])
    _look_sl(env)
    R = M.Realiser(PID, *_row_sl(env))
    R.starts = {n: 500.0 for n in range(1, 61)}
    spec = R._public(_beat(40, "INSERT"), 40, "image")
    assert spec["ref"] == "met:77" and spec["vibe"]["v"] == "warn" and spec["vibe"]["would"] == "reject"


def test_khong_vibe_khong_goi_hook(env, monkeypatch):
    """Test 15 (PR 2): look có tone nhưng vibe null -> VIBE không bao giờ được gọi; spec không có khoá vibe."""
    monkeypatch.setattr(M, "VIBE", lambda *a: pytest.fail("vibe tắt thì không chấm"))
    env.cand("japansearch", "jps:z", seed="z")
    _plan(env, [_beat(40, "INSERT", "public", source_plan="ai", via="image", demoted="x")])
    _look_sl(env, vibe=None)
    R = M.Realiser(PID, *_row_sl(env))
    R.starts = {n: 500.0 for n in range(1, 61)}
    spec = R._public(_beat(40, "INSERT"), 40, "image")
    assert spec["ref"] == "jps:z" and "vibe" not in spec


def test_beat_ky_uc_chi_lay_tu_lieu_cong_cong(env, monkeypatch):
    """Beat khối ký ức (b.memory, do rebalance đặt): fill chỉ thử nguồn public; ctx archival -> truy vấn tư liệu trước."""
    calls = []
    real = M.Realiser._public

    def spy(self, b, line, via):
        calls.append(via)
        return real(self, b, line, via)
    monkeypatch.setattr(M.Realiser, "_public", spy)
    monkeypatch.setattr(M.Realiser, "_pexels", lambda *a: pytest.fail("khối ký ức không lấy stock"))
    monkeypatch.setattr(M, "TONE_ENSURE", lambda *a: None)
    env.cand("commons", "commons:File:Old_1900.jpg", seed="old",
             spec={"kind": "commons", "file": "File:Old_1900.jpg"})
    _plan(env, [_beat(40, "ESTAB", "public", source_plan="ai", via="image", demoted="x", community=True, memory=1)])
    _look_sl(env, mode="shadow")
    M.cmd_fill(PID, write=True)
    assert calls and set(calls) <= {"image", "pdvideo"}
    assert any(q in RC.PUBLIC_QUERIES["fs"]["ESTAB"] for _, q in env.calls)


def test_khoi_ky_uc_goc_pexels_khong_co_tu_lieu_ve_pexels(env, monkeypatch):
    """agy #2: beat Pexels (PLACE) bị kéo vào khối ký ức mà không có tư liệu -> về Pexels, community_miss, KHÔNG tiêu lượt AI."""
    monkeypatch.setattr(M, "TONE_ENSURE", lambda *a: None)
    monkeypatch.setattr(M.Realiser, "_public", lambda *a: None)
    _plan(env, [_beat(40, "PLACE", "public", source_plan="pexels", via="image", demoted="x", community=True, memory=1)])
    p = env.root / "output/cl_staging/long/shotlist" / f"{PID}.json"
    sl = json.loads(p.read_text(encoding="utf-8"))
    sl["rebalance"]["ai_slack"] = 2
    p.write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
    _look_sl(env, mode="shadow")
    M.cmd_fill(PID, write=True)
    sl = M.load_shotlist(PID)
    b = next(x for x in sl["beats"] if x["b"] == 40)
    assert b["source"] == "pexels" and b["community_miss"] is True and "memory" not in b
    assert sl["rebalance"]["ai_slack"] == 2
    _, row = M.load(PID)
    assert row["media"]["40"]["provider"] == "pexels"


def test_pdvideo_shadow_khong_tai_chi_de_cham(env, judge, monkeypatch):
    """Review 04/12: catalog pdvideo chưa có trong cache: shadow thường -> không tải; beat khối ký ức -> tải để chấm."""
    pulled = []
    monkeypatch.setattr(M, "_pdvideo_fetch", lambda spec: pulled.append(spec["ref"]) or None)
    item = {"kind": "pdvideo", "ref": "commons:File:P.webm", "dur": 6, "roles": ["ESTAB"]}
    (env.root / "output/cl_staging/long/public_catalog.json").write_text(json.dumps([item]), encoding="utf-8")
    ctx = {"vibe": dict(SHADOW)}
    assert M.resolve_public(bt("ESTAB"), "x", "fs", "pdvideo", set(), ctx)["ref"] == "commons:File:P.webm"
    assert pulled == []
    M.resolve_public(bt("ESTAB"), "x", "fs", "pdvideo", set(), {**ctx, "archival": True})
    assert pulled == ["commons:File:P.webm"]


def test_log_ghi_loi_viet(env, judge):
    import hf_vibe
    _two(env)
    M._public_still(bt("INSERT"), "bát hương trên bàn thờ", "fs", set(), {"vibe": dict(SHADOW)})
    rec = json.loads((hf_vibe.CACHE / "scores.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert rec["text_vi"] == "bát hương trên bàn thờ" and rec["pid"] == PID
