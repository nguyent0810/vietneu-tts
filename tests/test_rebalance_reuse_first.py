"""PO 04/12 — bộ cân lại linh hoạt: (1) reuse ảnh AI của chính tập TRƯỚC nguồn cộng đồng cho vai/câu cụ thể, khung cắt
theo hộp chủ thể; (2) `reuse/hold_move` giữ ảnh beat trước + đổi tư thế máy; (3) trần riêng từng tập (`--cap`,
`caps_override`). Không mạng, không Vision (hộp chủ thể giả)."""
import json
import random
from pathlib import Path

import pytest
from PIL import Image

import long_script_lint  # noqa: F401  (nạp bản repo trước khi đổi ROOT)
import hyperframes_bridge as HB
from tools.long import media_plan as M
from tools.long import rebalance_config as RC
from tools.long import shotlist as S

@pytest.fixture(autouse=True)
def _thu_tu_community_first(monkeypatch):
    """File này kiểm thứ tự PO 02–04/12 (community_first); mặc định mới archival_first (PO 18/12) có test riêng."""
    monkeypatch.setattr(RC, "PRIORITY", "community_first")


ROLES = ["ESTAB", "CHAR", "INSERT", "SYMBOL", "PLACE", "CHAR", "BREATH", "INSERT", "SYMBOL", "CHAR"]


def make_sl(n=80, hold=6.0, props=(), roles=ROLES):
    """Một chương, `n` beat 1 câu, mọi beat kế hoạch là ảnh AI."""
    beats = [{"b": i, "lines": [i], "role": roles[(i - 1) % len(roles)], "source": "ai", "hold_s": hold, "cast": [],
              "fact_terms": [], "motif": "", "transition_in": "cut", "role_reason": ""} for i in range(1, n + 1)]
    sl = {"id": "L_bud_t", "version": 1, "script_sha1": "0" * 40, "factpack_sha1": "0" * 40,
          "bible": {"world": "", "world_en": "", "cast": {}, "props": list(props), "palette": {}, "negative": [],
                    "motifs": [], "llm_todo": []}, "beats": beats, "warnings": []}
    sl["quota"] = S.quota(beats)
    return sl


def have_except(sl, missing):
    return {S.beat_image(b) for b in sl["beats"] if b["b"] not in set(missing)}


def by_b(sl):
    return {b["b"]: b for b in sl["beats"]}


def run(sl, missing, **kw):
    kw.setdefault("profile", "bud")
    return S.rebalance(sl, have=have_except(sl, missing), capacity={"images": 0, "clips": 0}, **kw)


# ---------------- 1. reuse trước cộng đồng ----------------
MISSING = [22, 23, 24, 25, 26, 27, 28, 29, 30]   # CHAR 26/30, INSERT 23/28, SYMBOL 24/29, PLACE 25, BREATH 27, ESTAB... (22 = CHAR)


def test_vai_cu_the_reuse_truoc_cong_dong_vai_truu_tuong_giu_cong_dong_truoc():
    sl = make_sl()
    out = run(sl, MISSING)
    rb, bb = out["rebalance"], by_b(out)
    first = [b for b in out["beats"] if "reuse trước cộng đồng" in b.get("demoted", "")]
    assert rb["reuse_first"] == len(first) > 0
    assert {b["role"] for b in first} <= {"CHAR", "INSERT"}                     # bud: CHAR + INSERT có nguồn cộng đồng
    assert all(b["source"] == "reuse" and not b.get("community") for b in first)
    com = [b for b in out["beats"] if b.get("community")]
    assert com and {b["role"] for b in com} <= {"SYMBOL", "PLACE", "BREATH", "ESTAB", "CHAR", "INSERT"}
    for n in (24, 25, 27, 29):                                                   # SYMBOL/PLACE/BREATH trừu tượng: cộng đồng trước
        assert bb[n].get("community") and bb[n]["source"] in ("pexels", "public"), bb[n]
    assert rb["ai_needed"] == rb["demand"] - rb["community"] - rb["reuse_first"]


def test_reuse_truoc_van_qua_moi_cong_cu():
    sl = make_sl(n=120)
    missing = [b["b"] for b in sl["beats"] if b["b"] > 8 and b["role"] in ("CHAR", "INSERT")]   # rất nhiều beat cụ thể thiếu ảnh
    out = run(sl, missing)
    rb = out["rebalance"]
    assert rb["after"].get("reuse", 0) <= rb["caps"]["reuse"] + 1e-6             # trần reuse 20 % giữ nguyên
    uses: dict[str, list[int]] = {}
    t = 0.0
    seq = []
    for b in out["beats"]:
        seq.append(b["source"])
        if b["source"] == "reuse":
            assert t >= RC.OPENING_S                                             # cấm 0–40 s
            if b.get("via") not in RC.HOLD_VIAS:
                uses.setdefault(b["reuse_of"], []).append(b["lines"][0])
        elif b["source"] == "ai" and S.beat_image(b) not in {S.beat_image(x) for x in sl["beats"] if x["b"] in missing}:
            uses.setdefault(S.beat_image(b), []).append(b["lines"][0])
        t += b["hold_s"]
    for name, lines in uses.items():
        lines.sort()
        assert len(lines) <= RC.REUSE_MAX_USES, (name, lines)
        assert all(y - x >= RC.REUSE_MIN_GAP_LINES for x, y in zip(lines, lines[1:])), (name, lines)
    run_len = 1
    for a, b in zip(seq, seq[1:]):
        run_len = run_len + 1 if a == b == "reuse" else 1
        assert run_len <= RC.SOURCE_RUN_MAX
    assert rb["community"] > 0                                                   # chạm trần reuse -> phần còn lại vẫn đi cộng đồng


def test_tat_co_thi_ve_thu_tu_cu(monkeypatch):
    monkeypatch.setattr(RC, "REUSE_FIRST_ROLES", ())
    monkeypatch.setattr(RC, "REUSE_FIRST_CONCRETE_ROLES", ())
    out = run(make_sl(), MISSING)
    assert out["rebalance"]["reuse_first"] == 0
    assert all(by_b(out)[n].get("community") for n in (23, 26, 28))              # INSERT/CHAR lại đi cộng đồng trước


def test_cau_nhac_dao_cu_o_vai_truu_tuong_reuse_anh_cung_dao_cu():
    sl = make_sl(props=["chìa khóa"])
    script = [f"Câu {i} nói chuyện đời thường." for i in range(1, 81)]
    script[11] = "Chiếc chìa khóa nằm trên bàn."        # beat 12 (CHAR, có ảnh)
    script[23] = "Chiếc chìa khóa vẫn nằm đó."          # beat 24 (SYMBOL, thiếu ảnh) -> câu cụ thể
    out = run(sl, MISSING, script=script)
    bb = by_b(out)
    assert bb[24]["source"] == "reuse" and bb[24]["reuse_of"] == "ai_b012" and "reuse trước" in bb[24]["demoted"]
    assert bb[29].get("community")                        # SYMBOL không nhắc đạo cụ: vẫn cộng đồng trước


def test_khung_cat_theo_hop_chu_the_khong_co_hop_thi_bang_cu():
    sl = make_sl()
    box = [.55, .30, .30, .50]
    seen = []

    def box_of(name):
        seen.append(name)
        return box
    out = run(sl, [26], box_of=box_of)
    b = by_b(out)[26]
    assert b["via"] == "crop" and b["crop"] == S.subject_crops(box, "crop")[0] and b["reuse_of"] in seen
    fx, fy, z = b["crop"]
    left, top = (1 - z) * fx, (1 - z) * fy                # khung cắt chứa tâm hộp chủ thể
    assert left <= box[0] + box[2] / 2 <= left + z and top <= box[1] + box[3] / 2 <= top + z
    assert RC.REUSE_SUBJECT_MIN_ZOOM <= z <= RC.REUSE_SUBJECT_MAX_ZOOM
    plain = by_b(run(sl, [26], box_of=lambda name: None))[26]
    assert plain["crop"] in RC.REUSE_CROPS["crop"]
    assert by_b(run(sl, [26]))[26]["crop"] in RC.REUSE_CROPS["crop"]             # không truyền box_of: y như trước


def test_subject_crops_tat_dinh_va_kep_zoom():
    assert S.subject_crops(None, "crop") == [] and S.subject_crops([.1, .1, .5, .5], "estab") == []
    tiny = S.subject_crops([.48, .48, .04, .04], "detail")
    big = S.subject_crops([.05, .05, .9, .9], "crop")
    assert all(c[2] == RC.REUSE_SUBJECT_MIN_ZOOM for c in tiny) and all(c[2] == RC.REUSE_SUBJECT_MAX_ZOOM for c in big)
    face, detail = S.subject_crops([.3, .1, .3, .8], "face")[0], S.subject_crops([.3, .1, .3, .8], "detail")[0]
    assert face[1] < detail[1]                            # mặt lấy phần trên hộp, chi tiết phần dưới
    assert all(0 <= v <= 1 for c in (face, detail) for v in c)
    assert S.subject_crops([.3, .1, .3, .8], "face") == S.subject_crops([.3, .1, .3, .8], "face")


# ---------------- 2. giữ + đổi tư thế máy ----------------
def hold_sl(hold=6.0, role="CHAR"):
    """Beat 10 có ảnh AI, beat 11 (`role`) thiếu; ảnh khác đều cách < 8 câu -> reuse/crop không vừa, còn hold_move."""
    return make_sl(n=14, hold=hold, roles=["ESTAB"] + [role] * 13)


def test_hold_move_giu_anh_beat_truoc_va_dem_duoc(monkeypatch):
    monkeypatch.setattr(RC, "REUSE_MIN_GAP_LINES", 99)    # không ảnh nào đủ cách -> crop/face/detail đều trượt
    out = run(hold_sl(), [11], profile="fs")
    b = by_b(out)[11]
    assert (b["source"], b["via"], b["reuse_of"]) == ("reuse", "hold_move", "ai_b010")
    assert "crop" not in b and out["rebalance"]["hold_move"] == 1
    assert any("hold_move" in line and "1 beat" in line for line in S.rebalance_report(out))
    assert out["rebalance"]["by_role"]["CHAR"] == {"reuse/hold_move": 1}


def test_hold_move_khong_noi_hai_lan_giu_khong_qua_14s_khong_mo_bai(monkeypatch):
    monkeypatch.setattr(RC, "REUSE_MIN_GAP_LINES", 99)
    out = run(hold_sl(role="REACT"), [11, 12], profile="fs")                     # hai beat thiếu liền nhau
    bb = by_b(out)
    assert bb[11]["via"] == "hold_move" and bb[12].get("via") not in RC.HOLD_VIAS
    assert 12 in out["rebalance"]["unresolved"]
    long_ = run(hold_sl(hold=7.5), [11], profile="fs")                           # 7,5 + 7,5 = 15 s > 14 s
    assert by_b(long_)[11].get("via") != "hold_move"
    early = run(hold_sl(), [5], profile="fs")                                    # beat 4 bắt đầu ở 18 s: trong 0–40 s
    assert by_b(early)[5].get("via") != "hold_move"
    monkeypatch.setattr(RC, "HOLD_MOVE_MAX_S", 0)                                # tắt
    assert by_b(run(hold_sl(), [11], profile="fs"))[11].get("via") != "hold_move"


def test_hold_move_khong_dat_len_clip_hoac_parallax(monkeypatch):
    monkeypatch.setattr(RC, "REUSE_MIN_GAP_LINES", 99)
    sl = hold_sl()
    out = S.rebalance(sl, have=have_except(sl, [11]) | {"clip_01"}, capacity={"images": 0, "clips": 0}, profile="fs",
                      clips={"10": "clip_01"})
    assert by_b(out)[11].get("via") != "hold_move"


# ---------------- 3. trần riêng từng tập ----------------
def test_caps_override_ghi_de_luu_lai_va_bo_duoc():
    sl = make_sl()
    base = run(sl, MISSING)
    assert base["rebalance"]["caps"] == S._caps_for("bud") and "caps_override" not in base
    assert base["rebalance"]["caps_source"] == {"set": RC.CAPS_SET, "profile": "bud", "override": {}, "override_from": None}
    out = run(sl, MISSING, caps={"pexels": .5, "public": .4})
    rb = out["rebalance"]
    assert rb["caps"]["pexels"] == .5 and rb["caps"]["public"] == .4 and rb["caps"]["reuse"] == S._caps_for("bud")["reuse"]
    assert out["caps_override"] == {"pexels": .5, "public": .4} and rb["caps_source"]["override"] == out["caps_override"]
    again = S.rebalance(out, have=have_except(sl, MISSING), capacity={"images": 0, "clips": 0}, profile="bud")
    assert again["caps_override"] == out["caps_override"] and again["rebalance"]["caps"] == rb["caps"]   # giữ qua lần ghi lại
    assert again["rebalance"]["caps_source"]["override_from"] == "shotlist.caps_override"
    assert any("ghi đè riêng tập" in x and "pexels=50%" in x for x in S.rebalance_report(again))
    cleared = S.rebalance(out, have=have_except(sl, MISSING), capacity={"images": 0, "clips": 0}, profile="bud", caps={})
    assert "caps_override" not in cleared and cleared["rebalance"]["caps"] == S._caps_for("bud")
    assert RC.REBALANCE_CAPS["bud"]["pexels"] == S._caps_for("bud")["pexels"]    # bảng mặc định không bị sửa


def test_caps_override_ha_tran_thi_cong_dong_nhan_it_hon():
    sl = make_sl(n=120)
    missing = [b["b"] for b in sl["beats"] if b["b"] > 8 and b["role"] in ("SYMBOL", "PLACE", "BREATH")]
    wide = run(sl, missing)["rebalance"]
    tight = run(sl, missing, caps={"pexels": .05, "public": .05})["rebalance"]
    assert tight["community"] < wide["community"]
    assert tight["after"].get("pexels", 0) <= .05 + 1e-6 and tight["after"].get("public", 0) <= .05 + 1e-6


def test_caps_override_sai_thi_bao_loi():
    sl = make_sl()
    for bad in ({"pexel": .5}, {"pexels": 1.5}, {"pexels": "nhiều"}, {"ai": .5}):
        with pytest.raises(ValueError):
            run(sl, MISSING, caps=bad)
    assert M.parse_caps(None) is None and M.parse_caps(["pexels=.5", "public=0.4"]) == {"pexels": .5, "public": .4}
    assert M.parse_caps(["reset", "hf=.1"]) == {"__reset__": True, "hf": .1}
    with pytest.raises(ValueError):
        M.parse_caps(["pexels"])


# ---------------- media_plan: CLI + fill ----------------
KEY = "fs_r"
PID = "L_fs_r"
REL = f"output/cl_staging/long/research/ai_media/{KEY}/"
WORDS = " ".join(["chữ"] * 12)


def noise(p: Path, seed, size=(48, 27)):
    rnd = random.Random(str(seed))
    im = Image.new("RGB", size)
    im.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(size[0] * size[1])])
    im.save(p)
    return p


@pytest.fixture
def repo(tmp_path, monkeypatch):
    data = tmp_path / "output/cl_staging/long"
    grok = tmp_path / "output/cl_staging/grokbot"
    (data / "research/ai_media" / KEY).mkdir(parents=True)
    (data / "shotlist").mkdir(parents=True)
    (grok / KEY).mkdir(parents=True)
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "DATA", data)
    monkeypatch.setattr(M, "GROK", grok)
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", lambda *a, **k: None)
    monkeypatch.setattr(M, "DEPTH_READY", lambda p: False)
    monkeypatch.setattr(M, "FRAMES", lambda p: None)
    monkeypatch.setenv("SOURCE_CAPACITY", str(tmp_path / "source_capacity.json"))
    return tmp_path


def script(n=30):
    return [f"Câu {i} {WORDS}." for i in range(1, n + 1)]


def beat(b, role="CHAR", src="ai", **kw):
    return {"b": b, "lines": [b], "role": role, "source": src, "hold_s": S.est_duration(f"Câu {b} {WORDS}."),
            "cast": [], "fact_terms": [], "transition_in": "cut", "role_reason": "", **kw}


def write(repo, beats, rebalanced=True, media=None):
    scr = script()
    sl = {"id": PID, "version": 2 if rebalanced else 1, "script_sha1": S.sha1_lines(scr), "factpack_sha1": "0" * 40,
          "bible": {"world": "", "world_en": "", "cast": {}, "props": [], "palette": {}, "negative": [], "motifs": [], "llm_todo": []},
          "beats": beats, "warnings": []}
    sl["quota"] = S.quota(beats)
    if rebalanced:
        sl["rebalance"] = {"profile": "fs", "caps": S.REBALANCE_CAPS["fs"], "kept": [], "clip_fallback": {}}
    (repo / "output/cl_staging/long/shotlist" / f"{PID}.json").write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
    row = {"id": PID, "series": "fs", "script": scr, "media": media or {}, "visuals": {}}
    p = repo / f"output/cl_staging/long/plan_{PID}.json"
    p.write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")
    return p


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))[0]


def test_cli_cap_in_tran_dang_dung_va_luu_caps_override(repo, capsys):
    for i in range(1, 31):
        if i % 3:
            noise(repo / REL / f"ai_b{i:03d}.png", i)
    write(repo, [beat(i, "ESTAB" if i == 1 else ("SYMBOL" if i % 5 == 0 else "CHAR")) for i in range(1, 31)], rebalanced=False)
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--cap", "pexels=.5", "--cap", "public=.4"]) == 0
    out = capsys.readouterr().out
    assert "trần đang dùng" in out and "pexels=50%" in out and "public=40%" in out
    assert "caps_override" not in M.load_shotlist(PID)                            # không --write: chỉ in
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--cap", "pexels=.5", "--write"]) == 0
    sl = M.load_shotlist(PID)
    assert sl["caps_override"] == {"pexels": .5} and sl["rebalance"]["caps"]["pexels"] == .5
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--cap", "public=.4", "--write"]) == 0   # cộng dồn
    assert M.load_shotlist(PID)["caps_override"] == {"pexels": .5, "public": .4}
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--write"]) == 0                         # giữ qua lần ghi lại
    sl = M.load_shotlist(PID)
    assert sl["caps_override"] == {"pexels": .5, "public": .4} and sl["rebalance"]["caps"]["public"] == .4
    assert M.Realiser(PID, read(repo / f"output/cl_staging/long/plan_{PID}.json"), sl).caps["pexels"] == .5       # fill dùng đúng trần
    assert M.main(["rebalance", PID, "--ai-images", "0", "--clips", "0", "--cap", "reset", "--write"]) == 0
    sl = M.load_shotlist(PID)
    assert "caps_override" not in sl and sl["rebalance"]["caps"] == S._caps_for("fs")
    assert M.main(["rebalance", PID, "--cap", "pexel=.5"]) == 2 and "khoá lạ" in capsys.readouterr().out


def test_fill_hold_move_ghi_pan_len_anh_beat_truoc(repo):
    for i in range(1, 31):
        if i != 11:
            noise(repo / REL / f"ai_b{i:03d}.png", i)
    beats = [beat(i, "ESTAB" if i == 1 else "CHAR") for i in range(1, 31)]
    beats[10] = beat(11, "CHAR", "reuse", source_plan="ai", via="hold_move", reuse_of="ai_b010", demoted="x")
    assert beats[9]["hold_s"] + beats[10]["hold_s"] <= RC.HOLD_MOVE_MAX_S
    p = write(repo, beats)
    assert M.cmd_fill(PID, write=True) == 0
    row = read(p)
    own = row["media"]["10"]
    assert "11" not in row["media"] and own["path"].endswith("ai_b010.png")
    assert own["hold_move"] == 11 and own["layout"] == "full" and "cine" not in own
    assert [(s["line"], s["zoom"]) for s in own["pan"]["stops"]] == [(10, RC.HOLD_MOVE_ZOOMS[0]), (11, RC.HOLD_MOVE_ZOOMS[1])]
    assert HB.parse_pan(own["pan"])["end_zoom"] == RC.HOLD_MOVE_ZOOMS[2]          # bridge nhận nguyên khoá pan
    assert M.hold_owner(row)[11] == 10 and M.bare_lines(row) == [] and M.problems(PID, row) == []
    sl = M.load_shotlist(PID)
    b11 = next(b for b in sl["beats"] if b["b"] == 11)
    assert (b11["source"], b11["via"]) == ("reuse", "hold_move") and M._realised(row, b11)
    assert 11 in M.keep_realised(row, sl)
    assert "ai_b010" not in {k for k, v in M.plan_uses(row).items() if len(v) > 1}   # giữ ảnh không phải lượt dùng mới
    assert M.cmd_fill(PID, write=True) == 0 and read(p)["media"]["10"] == own     # chạy lại: y nguyên


def test_fill_hold_move_khong_gan_duoc_thi_di_tiep_bang_thay_the(repo):
    for i in range(1, 31):
        if i != 11:
            noise(repo / REL / f"ai_b{i:03d}.png", i)
    beats = [beat(i, "ESTAB" if i == 1 else "CHAR") for i in range(1, 31)]
    beats[10] = beat(11, "CHAR", "reuse", source_plan="ai", via="hold_move", reuse_of="ai_b010", demoted="x")
    p = write(repo, beats, media={"10": {"kind": "local", "path": f"{REL}ai_b010.png", "lock": True, "layout": "full",
                                         "cine": {"cam": "push_in"}}})
    M.cmd_fill(PID, write=True)
    row = read(p)
    assert "pan" not in row["media"]["10"] and "hold_move" not in row["media"]["10"]   # ảnh khoá tay: không đụng
    b11 = next(b for b in M.load_shotlist(PID)["beats"] if b["b"] == 11)
    assert b11.get("via") != "hold_move" and "hold_move" in b11.get("fill_note", "")


def test_beat_gan_tay_concrete_thu_reuse_truoc_va_reuse_khong_an_phan_cua_vai_chi_co_reuse():
    sl = make_sl()
    next(b for b in sl["beats"] if b["b"] == 24)["concrete"] = True               # SYMBOL "hai chiếc chén úp trên chạn"
    bb = by_b(run(sl, MISSING))
    assert bb[24]["source"] == "reuse" and bb[24]["concrete"] is True and bb[29].get("community")
    # FS: CHAR/REACT/CALLBACK không có nguồn cộng đồng -> INSERT (có Pexels/bảo tàng) nhường trần reuse, không beat nào kẹt
    roles = ["ESTAB", "CHAR", "INSERT", "CHAR", "CALLBACK", "CHAR", "INSERT", "REACT", "CHAR", "INSERT"]
    fs = make_sl(n=120, roles=roles)
    missing = [b["b"] for b in fs["beats"] if b["b"] > 8 and b["b"] % 2]
    out = run(fs, missing, profile="fs")
    rb = out["rebalance"]
    assert not rb["unresolved"] and rb["after"]["reuse"] <= rb["caps"]["reuse"] + 1e-6
    off = dict(RC.__dict__)
    try:
        RC.REUSE_FIRST_ROLES = ()
        old = run(fs, missing, profile="fs")["rebalance"]
    finally:
        RC.REUSE_FIRST_ROLES = off["REUSE_FIRST_ROLES"]
    assert len(rb["unresolved"]) <= len(old["unresolved"])


# ---------------- vòng sửa Lead 04/12: chỉ khi thiếu lượt AI + từ điển câu cụ thể ----------------
def cap_run(sl, missing, images, **kw):
    kw.setdefault("profile", "bud")
    return S.rebalance(sl, have=have_except(sl, missing), capacity={"images": images, "clips": 0}, **kw)


def test_du_luot_ai_thi_khong_reuse_truoc_va_y_nhu_tat_co(monkeypatch):
    sl = make_sl()
    script = [f"Câu {i} nói về cái chén trên bàn." for i in range(1, 81)]        # mọi SYMBOL đều "cụ thể" theo từ điển
    for images in (len(MISSING), 999):
        on = cap_run(sl, MISSING, images, script=script)
        assert on["rebalance"]["reuse_first"] == 0
        assert not [b for b in on["beats"] if "reuse trước" in b.get("demoted", "")]
        with monkeypatch.context() as m:
            m.setattr(RC, "REUSE_FIRST_ROLES", ())
            m.setattr(RC, "REUSE_FIRST_CONCRETE_ROLES", ())
            off = cap_run(sl, MISSING, images, script=script)
        assert on == off


def test_thieu_mot_phan_luot_ai_thi_reuse_truoc_khong_lam_giam_anh_ai_moi(monkeypatch):
    sl = make_sl(n=120)
    missing = [b["b"] for b in sl["beats"] if b["b"] > 8 and b["role"] in ("CHAR", "INSERT")]
    with monkeypatch.context() as m:
        m.setattr(RC, "REUSE_FIRST_ROLES", ())
        m.setattr(RC, "REUSE_FIRST_CONCRETE_ROLES", ())
        off = cap_run(sl, missing, len(missing) - 5)["rebalance"]
    on = cap_run(sl, missing, len(missing) - 5)["rebalance"]
    assert len(on["kept"]) >= len(off["kept"])                                    # không ít ảnh AI mới hơn bản tắt cờ
    assert on["reuse_first"] == 0 or len(on["kept"]) == len(missing) - 5          # còn reuse-trước thì lượt AI đã dùng hết
    full = cap_run(sl, missing, 3)["rebalance"]
    assert full["reuse_first"] > 0 and len(full["kept"]) == 3 and not full["unresolved"]


def test_tu_dien_cau_cu_the_cho_symbol():
    T = S.concrete_terms
    assert T("bud", "Hai chiếc chén sứ úp cạnh nhau trên chạn.") == ["chén", "chạn"]
    assert T("bud", "Điều ấy bất ngờ, chẳng ai nhận ra.") == []                   # "bất" không khớp "bát", "nhận" không khớp "nhà"
    assert T("bud", "Chìa khoá bình yên.") == ["chìa khoá"] and T("bud", "chìa khóa") == ["chìa khóa"]
    assert T("bud", "Một điều rất hiền.", "Close view of two porcelain BOWLS by the Window") == ["bowl", "window"]
    assert T("bud", "x", "a keyboard and a bedroom") == []                        # biên từ tiếng Anh
    assert T("fs", "Hai chiếc chén sứ.") == [] and T("bud_ancient", "cái bát") == []   # profile chưa có từ điển
    sl = make_sl()
    script = [f"Câu {i} nói chuyện đời thường." for i in range(1, 81)]
    script[23] = "Hai chiếc chén sứ úp cạnh nhau trên chạn."                      # beat 24 SYMBOL
    script[24] = "Hai chiếc chén sứ úp cạnh nhau trên chạn."                      # beat 25 PLACE: từ điển chỉ áp cho SYMBOL
    bb = by_b(run(sl, MISSING, script=script))
    assert bb[24]["source"] == "reuse" and "reuse trước" in bb[24]["demoted"]
    assert bb[25].get("community") and bb[29].get("community")
    bb = by_b(run(sl, MISSING, script=script[:23] + ["Một điều rất hiền."] + script[24:], prompts={"ai_b024": "two bowls on a shelf"}))
    assert bb[24]["source"] == "reuse"                                            # prompt ảnh của beat cũng là tín hiệu
    forced = make_sl()
    by_b(forced)[24]["concrete"] = False                                          # gắn tay thắng từ điển
    assert by_b(run(forced, MISSING, script=script))[24].get("community")
    assert by_b(run(sl, MISSING, script=script, profile="fs"))[24].get("community") or by_b(run(sl, MISSING, script=script, profile="fs"))[24]["source"] != "reuse"


def test_beat_prompts_bo_doan_mo_chung_va_duoi_khuon(repo):
    pre = "Setting for this whole video: a home with a kitchen, a lamp and a child asleep. "
    (repo / "output/cl_staging/grokbot" / KEY / "prompt.md").write_text(
        "# Prompt\n\n## ai_b003.png — câu 3\n- Prompt (EN): " + pre + "Close view: two bowls on a shelf. Palette: brown; avoid: lamp.\n\n"
        "## ai_b004.png — câu 4\n- Prompt (EN): " + pre + "Wide view of a quiet moment. Palette: brown.\n", encoding="utf-8")
    got = M.beat_prompts(PID)
    assert got == {"ai_b003": "Close view: two bowls on a shelf.", "ai_b004": "Wide view of a quiet moment."}
    assert S.concrete_terms("bud", "", got["ai_b003"]) == ["bowl"] and S.concrete_terms("bud", "", got["ai_b004"]) == []
    (repo / "output/cl_staging/grokbot" / KEY / "prompt.md").unlink()
    assert M.beat_prompts(PID) == {}


# ---------------- vòng sửa Lead 04/12 (review gate) ----------------
def test_khong_can_can_va_khong_truyen_cap_thi_tra_y_nguyen_caps_override():
    sl = make_sl()
    sl["caps_override"] = {}                                                      # khoá rỗng còn sót từ lần trước
    same = S.rebalance(sl, have=have_except(sl, []), capacity={"images": 0, "clips": 0}, profile="bud")
    assert same == sl                                                             # không truyền --cap: không đụng caps_override
    kept = S.rebalance(sl, have=have_except(sl, []), capacity={"images": 0, "clips": 0}, profile="bud", caps={"public": .4})
    assert kept["caps_override"] == {"public": .4} and "rebalance" not in kept    # có --cap: ghi nhớ cho lần sau


def test_beat_mo_bai_thieu_anh_khong_an_phan_reuse_cua_reuse_truoc():
    sl = make_sl()
    tight = {"reuse": .06}                                                       # trần reuse chật: phần dành oan hiện ra
    base = run(sl, MISSING, caps=tight)
    more = run(sl, [2, 3, 5] + MISSING, caps=tight)                              # CHAR/INSERT/PLACE trong 0–40 s cũng thiếu ảnh
    assert more["rebalance"]["reuse_first"] == base["rebalance"]["reuse_first"] > 0
    t = 0.0
    for b in more["beats"]:
        assert not (b["source"] == "reuse" and t < RC.OPENING_S)
        t += b["hold_s"]


def test_beat_prompts_cat_tien_to_theo_bien_tu(repo):
    (repo / "output/cl_staging/grokbot" / KEY / "prompt.md").write_text(
        "# Prompt\n\n## ai_b003.png — câu 3\n- Prompt (EN): A house by the river. Palette: brown.\n\n"
        "## ai_b004.png — câu 4\n- Prompt (EN): A horse in a field. Palette: brown.\n", encoding="utf-8")
    got = M.beat_prompts(PID)
    assert got["ai_b003"].endswith("house by the river.") and got["ai_b004"].endswith("horse in a field.")
    assert S.concrete_terms("bud", "", got["ai_b003"]) == ["house"]


def test_fill_go_hold_move_cu_khi_beat_dich_da_co_anh_moi(repo):
    for i in range(1, 31):
        if i != 11:
            noise(repo / REL / f"ai_b{i:03d}.png", i)
    beats = [beat(i, "ESTAB" if i == 1 else "CHAR") for i in range(1, 31)]
    beats[10] = beat(11, "CHAR", "reuse", source_plan="ai", via="hold_move", reuse_of="ai_b010", demoted="x")
    p = write(repo, beats)
    assert M.cmd_fill(PID, write=True) == 0 and read(p)["media"]["10"].get("hold_move") == 11
    noise(repo / REL / "ai_b011.png", 11)                                         # ảnh AI của beat 11 tới muộn
    beats[10] = beat(11, "CHAR")
    row = read(p)
    write(repo, beats, media=row["media"])
    assert M.cmd_fill(PID, write=True) == 0
    row = read(p)
    assert "hold_move" not in row["media"]["10"] and "pan" not in row["media"]["10"]
    assert row["media"]["11"]["path"].endswith("ai_b011.png")
