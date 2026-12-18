"""shotlist.rebalance (thiết kế 02/12 §3, §6): hàm thuần, giữ vai, trần theo loại, thứ tự giữ AI, không nhánh dừng."""
import copy
import json

import pytest

from tools.long import rebalance_config as RC
from tools.long import shotlist as S

@pytest.fixture(autouse=True)
def _thu_tu_community_first(monkeypatch):
    """File này kiểm thứ tự PO 02/12 (community_first); mặc định mới archival_first (PO 18/12): tests/test_media_fill_order.py."""
    monkeypatch.setattr(RC, "PRIORITY", "community_first")


CYCLE = ["ESTAB", "CHAR", "INSERT", "SYMBOL", "CHAR", "REACT", "INSERT", "CHAR", "SYMBOL", "PLACE",
         "CHAR", "INSERT", "CALLBACK", "CHAR", "SYMBOL", "DATA", "CHAR", "INSERT", "BREATH", "CHAR"]


def make_sl(chapters=3, per=20, hold=6.0):
    beats, line, b = [], 1, 1
    for ch in range(chapters):
        if ch:
            beats.append({"b": b, "lines": [line], "role": "CHAPTER", "source": "chapter", "hold_s": 1.0, "cast": [],
                          "fact_terms": [], "transition_in": "dip_black", "role_reason": "thẻ chương"})
            b += 1; line += 1
        for k in range(per):
            role = CYCLE[k % len(CYCLE)]
            src = S.ROLE_SOURCE[role] if role != "SYMBOL" else ("pexels" if b % 2 == 0 else "ai")
            beats.append({"b": b, "lines": [line], "role": role, "source": src, "hold_s": hold,
                          "cast": ["chú Hòa"] if role in ("CHAR", "REACT") else [],
                          "fact_terms": ["tam tai"] if role == "DATA" else [], "motif": "tờ lịch" if role == "CALLBACK" else "",
                          "transition_in": "cut", "role_reason": ""})
            b += 1; line += 1
    sl = {"id": "L_fs_t", "version": 1, "script_sha1": "0" * 40, "factpack_sha1": "0" * 40,
          "bible": {"world": "", "world_en": "", "cast": {"chú Hòa": ""}, "props": [], "palette": {}, "negative": [],
                    "motifs": [], "llm_todo": []}, "beats": beats, "warnings": []}
    sl["quota"] = S.quota(beats)
    return sl


def ai_beats(sl):
    return [b for b in sl["beats"] if b["source"] in ("ai", "flow")]


def have_every(sl, keep_every=2):
    """Ảnh đã có: một nửa beat AI (beat chẵn), đủ ảnh cho reuse."""
    return {S.beat_image(b) for b in ai_beats(sl) if b["b"] % keep_every == 0}


def have_most(sl):
    """Ảnh đã có: 2/3 beat AI -> phần hạ vừa trong trần (bài thật: axathe thiếu 47 %, cần capacity)."""
    return {S.beat_image(b) for b in ai_beats(sl) if b["b"] % 3 != 0}


def starts(sl):
    out, t = {}, 0.0
    for b in sl["beats"]:
        out[b["b"]] = t; t += b["hold_s"]
    return out


def test_ai_first_du_capacity_shotlist_khong_doi():
    sl = make_sl()
    out = S.rebalance(sl, have=have_every(sl), capacity={"images": 999, "clips": 9}, profile="fs", priority="ai_first")
    assert out == sl and out is not sl


def test_community_first_khong_thieu_anh_thi_khong_doi():
    sl = make_sl()
    have = {S.beat_image(b) for b in ai_beats(sl)}
    assert S.rebalance(sl, have=have, capacity={"images": 0, "clips": 0}, profile="fs") == sl


def test_community_first_mac_dinh_lay_nguon_cong_dong_truoc_ai_chi_lap_phan_thieu():
    sl = make_sl(chapters=4, per=20)
    have = have_every(sl)
    out = S.rebalance(sl, have=have, capacity={"images": 999, "clips": 0}, profile="bud_ancient")
    rb = out["rebalance"]
    com = [b for b in out["beats"] if b.get("community")]
    assert rb["priority"] == "community_first" and rb["community"] == len(com) > 0
    assert rb["ai_needed"] == rb["demand"] - rb["community"] - rb["reuse_first"] and rb["images_to_make"] == rb["ai_needed"]
    assert {b["role"] for b in com} >= {"CHAR"}                        # BUD cổ: CHAR nhận tranh/phù điêu bảo tàng
    assert all(b["source"] in ("pexels", "public") for b in com)
    assert not [b for b in com if b["role"] in ("REACT", "CALLBACK")]   # mặt người / mô-típ riêng: vẫn AI
    t0 = starts(out)
    assert all((b["source"], b["via"]) in RC.COMMUNITY_OPENING for b in com if t0[b["b"]] < 40)   # mở bài: chỉ nguồn động
    _check_caps(out, "bud_ancient")
    ai_first = S.rebalance(sl, have=have, capacity={"images": 999, "clips": 0}, profile="bud_ancient", priority="ai_first")
    assert ai_first == sl   # công tắc trả về thứ tự cũ


def test_fs_char_khong_lay_tranh_bao_tang_va_beat_community_miss_di_ai():
    sl = make_sl(chapters=4, per=20)
    have = have_most(sl)
    out = S.rebalance(sl, have=have, capacity={"images": 999, "clips": 0}, profile="fs")
    assert not [b for b in out["beats"] if b.get("community") and b["role"] == "CHAR"]
    miss = next(b for b in out["beats"] if b.get("community"))
    sl2 = copy.deepcopy(out)
    next(b for b in sl2["beats"] if b["b"] == miss["b"])["community_miss"] = True
    out2 = S.rebalance(sl2, have=have, capacity={"images": 999, "clips": 0}, profile="fs")
    b2 = next(b for b in out2["beats"] if b["b"] == miss["b"])
    assert b2["source"] in ("ai", "flow") and b2["community_miss"] and not b2.get("community")


def test_capacity_0_khong_loi_va_khong_beat_ai_nao_thieu_file():
    sl = make_sl()
    have = have_every(sl)
    out = S.rebalance(sl, have=have, capacity={"images": 0, "clips": 0}, profile="fs")
    rb = out["rebalance"]
    assert out["version"] == 2 and not rb["unresolved"]
    assert all(S.beat_image(b) in have for b in ai_beats(out))   # mọi beat còn AI đều đã có file
    assert rb["images_to_make"] == 0
    assert rb["degraded"] == (rb["ai_share"] < RC.AI_SOFT_FLOOR or bool(rb["over_cap"]))
    assert [b["role"] for b in out["beats"]] == [b["role"] for b in sl["beats"]]   # vai không đổi
    assert S.validate(out) == []


def test_capacity_nho_giu_mo_bai_va_estab_dau_chuong_ha_symbol_truoc():
    sl = make_sl()
    have = {S.beat_image(b) for b in ai_beats(sl) if b["b"] % 4 == 0}
    t0 = starts(sl)
    demand = [b for b in ai_beats(sl) if S.beat_image(b) not in have]
    opening = [b["b"] for b in demand if t0[b["b"]] < 40]
    estab_first = [b["b"] for b in demand if b["role"] == "ESTAB"]
    n = len(opening) + len(estab_first) + 1
    out = S.rebalance(sl, have=have, capacity={"images": n, "clips": 0}, profile="fs", priority="ai_first")
    kept = out["rebalance"]["kept"]
    assert set(opening) | set(estab_first) <= set(kept)
    after = {b["b"]: b for b in out["beats"]}
    sym_demoted = [b for b in demand if b["role"] in ("SYMBOL", "CALLBACK") and b["b"] not in kept]
    assert len(sym_demoted) == len([b for b in demand if b["role"] in ("SYMBOL", "CALLBACK")])   # SYMBOL hạ trước hết
    assert all(after[b]["source"] in ("ai", "flow") for b in kept)


def _check_caps(out, profile="fs"):
    caps = RC.REBALANCE_CAPS[profile]
    eff = out["quota"]["effective"]
    for k in ("pexels", "public", "hf", "reuse", "pexels_video", "pdvideo"):
        assert eff.get(k, 0) <= caps[k] + 1e-6, (k, eff.get(k), caps[k])
    assert eff.get("text", 0) <= .09 + 1e-6


def test_khong_loai_nao_vuot_tran_va_khong_chuoi_qua_3_beat_ha():
    sl = make_sl(chapters=4, per=20)
    out = S.rebalance(sl, have=have_most(sl), capacity={"images": 2, "clips": 0}, profile="fs")
    assert not out["rebalance"]["over_cap"] and out["rebalance"]["demoted"] + out["rebalance"]["community"] + out["rebalance"]["reuse_first"] >= 15
    _check_caps(out)
    seq = [b["source"] for b in out["beats"]]
    dem = [b.get("source_plan") != b["source"] for b in out["beats"]]
    run = 1
    for i in range(1, len(seq)):
        run = run + 1 if seq[i] == seq[i - 1] and seq[i] not in ("ai", "flow") else 1
        if dem[i]:
            assert run <= RC.SOURCE_RUN_MAX, (i, seq[i - 3:i + 1])
    assert all(b["source"] != "text" for b in out["beats"] if b.get("source_plan") != b["source"])   # không hạ sang chữ


def test_0_40s_khong_reuse_va_reuse_dung_luat_lan_dung():
    sl = make_sl(chapters=4, per=20)
    have = have_every(sl)
    out = S.rebalance(sl, have=have, capacity={"images": 0, "clips": 0}, profile="fs")
    t0 = starts(out)
    early = [b for b in out["beats"] if t0[b["b"]] < 40 and b["role"] != "CHAPTER"]
    assert all(not (b["source"] == "reuse" and b.get("via") != "pano") for b in early)
    files = {b.get("reuse_of") or S.beat_image(b) for b in early if b["source"] in ("ai", "flow", "reuse")}
    assert len(early) >= 6 and len({S.beat_image(b) for b in early}) >= 6 and len(files) >= 1
    uses: dict[str, list] = {}
    for b in out["beats"]:
        if b["source"] in ("ai", "flow") and S.beat_image(b) in have:
            uses.setdefault(S.beat_image(b), []).append((b["lines"][0], None))
    for b in out["beats"]:
        if b["source"] == "reuse" and b.get("reuse_of") and b.get("via") != "hold":
            uses.setdefault(b["reuse_of"], []).append((b["lines"][0], json.dumps(b["crop"])))
    assert any(len(u) > 1 for u in uses.values())
    for name, u in uses.items():
        assert len(u) <= RC.REUSE_MAX_USES, name
        lines = sorted(x for x, _ in u)
        assert all(b - a >= RC.REUSE_MIN_GAP_LINES for a, b in zip(lines, lines[1:])), (name, lines)
        crops = [c for _, c in u]
        assert len(crops) == len(set(crops)), name   # mỗi lần dùng một khung khác


def test_bud_ancient_char_insert_khong_di_pexels():
    sl = make_sl(chapters=4, per=20)
    out = S.rebalance(sl, have=have_most(sl), capacity={"images": 0, "clips": 0}, profile="bud_ancient")
    assert out["rebalance"]["demoted"] and not out["rebalance"]["over_cap"]
    assert not [b for b in out["beats"] if b["role"] in ("CHAR", "INSERT") and b["source"] == "pexels"]
    _check_caps(out, "bud_ancient")


def test_hf_chi_cho_cau_co_du_lieu():
    sl = make_sl(chapters=4, per=20)
    out = S.rebalance(sl, have=set(), capacity={"images": 0, "clips": 0}, profile="fs",
                      script=["Ông ngồi xuống."] * 90)
    for b in out["beats"]:
        if b["source"] == "hf" and b.get("source_plan") != "hf":
            assert b["fact_terms"]


def test_tat_dinh_va_khong_doi_dau_vao():
    sl = make_sl(chapters=4, per=20)
    snap = copy.deepcopy(sl)
    kw = dict(have=have_every(sl), capacity={"images": 7, "clips": 0}, profile="bud")
    a, b = S.rebalance(sl, **kw), S.rebalance(sl, **kw)
    assert json.dumps(a, sort_keys=True, ensure_ascii=False) == json.dumps(b, sort_keys=True, ensure_ascii=False)
    assert sl == snap
    c = S.rebalance(a, **kw)   # chạy lại trên bản đã cân: tính từ source_plan -> cùng kết quả
    assert [(x["source"], x.get("via"), x.get("reuse_of")) for x in c["beats"]] == [(x["source"], x.get("via"), x.get("reuse_of")) for x in a["beats"]]


def test_beat_da_co_media_thay_khong_tu_nang_lai_tru_khi_promote():
    sl = make_sl()
    have = have_every(sl)
    a = S.rebalance(sl, have=have, capacity={"images": 0, "clips": 0}, profile="fs", priority="ai_first")
    dem = next(b for b in a["beats"] if b.get("source_plan") != b["source"])
    keep = {dem["b"]: {}}
    b2 = S.rebalance(a, have=have, capacity={"images": 999, "clips": 0}, profile="fs", keep=keep, priority="ai_first")
    assert next(x for x in b2["beats"] if x["b"] == dem["b"])["source"] == dem["source"]
    b3 = S.rebalance(a, have=have, capacity={"images": 999, "clips": 0}, profile="fs", keep=keep, promote=True, priority="ai_first")
    assert next(x for x in b3["beats"] if x["b"] == dem["b"])["source"] == dem["source_plan"]


def test_clip_het_luot_lap_ke_hoach_du_phong_va_san_canh_dong():
    sl = make_sl(chapters=6, per=20, hold=6.0)   # 6×120 s + thẻ chương ≥ 600 s
    have = {S.beat_image(b) for b in ai_beats(sl)}
    out = S.rebalance(sl, have=have, capacity={"images": 99, "clips": 0}, profile="fs", clips={"1": "clip_01", "70": "clip_02"})
    rb = out["rebalance"]
    assert rb["clip_fallback"]["clip_01"] == list(RC.CLIP_FALLBACK_LINE1)
    assert rb["clip_fallback"]["clip_02"] == list(RC.CLIP_FALLBACK_ORDER)
    m = rb["motion"]
    assert m["required"] == -(-int(sum(b["hold_s"] for b in sl["beats"])) // RC.SECONDS_PER_MOTION_SCENE)
    assert m["planned"] + m["missing"] >= m["required"] and m["added_parallax"]
    assert all(next(b for b in out["beats"] if b["b"] == n).get("motion") == "parallax" for n in m["added_parallax"])


def test_bao_cao_truoc_sau_luu_trong_shotlist_va_in_du():
    sl = make_sl()
    out = S.rebalance(sl, have=have_every(sl), capacity={"images": 2, "clips": 0}, profile="fs")
    text = "\n".join(S.report(out))
    for needle in ("cân lại", "kế hoạch/hiệu lực/trần", "hạ ", "degraded"):
        assert needle in text
    rb = out["rebalance"]
    assert set(rb) >= {"capacity", "before", "after", "by_role", "degraded", "images_to_make"}
    for b in out["beats"]:
        if b.get("source_plan") != b["source"]:
            assert b["demoted"] and b["via"]


def test_quota_v1_khong_doi_khoa():
    sl = make_sl()
    q = S.quota(sl["beats"])
    assert list(q["actual"]) == list(S.QUOTA_TARGET) and "effective" not in q


def test_beat_flow_khong_bi_cong_dong_lay_khi_chua_co_clip_todo():
    sl = make_sl(chapters=4, per=20)
    for b in sl["beats"]:
        if b["role"] == "ESTAB":
            b["source"] = "flow"
    out = S.rebalance(sl, have=set(), capacity={"images": 999, "clips": 0}, profile="fs", clips=None)
    assert all(b["source"] == "flow" for b in out["beats"] if b["role"] == "ESTAB")


def test_reuse_hold_khong_noi_hai_lan_giu():
    sl = make_sl(chapters=1, per=20, hold=3.0)
    for k in (5, 6):   # CHAR(b5) có ảnh, REACT b6 + REACT b7 liền nhau đều thiếu ảnh
        sl["beats"][k]["role"] = "REACT"; sl["beats"][k]["cast"] = ["chú Hòa"]
    have = {S.beat_image(b) for b in ai_beats(sl) if b["b"] not in (6, 7)}
    out = S.rebalance(sl, have=have, capacity={"images": 0, "clips": 0}, profile="fs", priority="ai_first")
    b6, b7 = (next(b for b in out["beats"] if b["b"] == n) for n in (6, 7))
    assert not (b6.get("via") == "hold" and b7.get("via") == "hold")


def test_khong_nguon_nao_vua_tran_thi_o_lai_ai_khong_vuot_tran(monkeypatch):
    caps = {k: dict(v) for k, v in RC.REBALANCE_CAPS.items()}
    for v in caps.values():
        v.update(pexels=.0, public=.0, hf=.0, reuse=.03)   # gần như không còn chỗ
    monkeypatch.setattr(S, "REBALANCE_CAPS", caps)
    sl = make_sl(chapters=4, per=20)
    out = S.rebalance(sl, have=have_every(sl), capacity={"images": 0, "clips": 0}, profile="fs")
    rb = out["rebalance"]
    assert rb["unresolved"] and rb["degraded"] and rb["over_cap"] == []
    assert out["quota"]["effective"].get("reuse", 0) <= .03 + 1e-6
    assert all(b["source"] in ("ai", "flow") for b in out["beats"] if b["b"] in rb["unresolved"])
    assert rb["images_to_make"] == len(rb["unresolved"])


def test_bud_ancient_symbol_thu_public_truoc():
    assert RC.community_first("bud_ancient", "SYMBOL")[0] == ("public", "image")
    sl = make_sl(chapters=4, per=20)
    out = S.rebalance(sl, have=have_every(sl), capacity={"images": 999, "clips": 0}, profile="bud_ancient")
    t0 = starts(out)
    sym = [b for b in out["beats"] if b.get("community") and b["role"] == "SYMBOL" and t0[b["b"]] >= RC.OPENING_S]
    assert sym and sym[0]["source"] == "public"


def test_fs_va_bud_giu_thu_tu_cu():
    for prof in ("fs", "bud"):
        for role, opts in RC.COMMUNITY_FIRST.items():
            assert RC.community_first(prof, role) == list(opts)
    assert RC.community_first("bud_ancient", "CHAR") == list(RC.COMMUNITY_FIRST["CHAR"])
    assert RC.community_first("fs", "REACT") == []


# ---------------- PR 2 (03/12): bộ trần chờ PO + thứ tự xoay nhà video stock ----------------
def test_caps_set_current_bang_so_cu():
    assert RC._CAPS["current"] == {
        "fs":          {"pexels": .28, "pexels_video": .15, "public": .15, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
        "bud":         {"pexels": .25, "pexels_video": .15, "public": .20, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
        "bud_ancient": {"pexels": .22, "pexels_video": .15, "public": .20, "pdvideo": .05, "hf": .25, "text": .09, "reuse": .20},
    }


def test_caps_community_1204_dang_chay():
    """PO 04/12: trần là mức tối đa; nâng stock + bảo tàng, không trần riêng từng nhà."""
    assert RC.CAPS_SET == "community_1204"
    assert RC.REBALANCE_CAPS is RC._CAPS["community_1204"] and S.REBALANCE_CAPS is RC.REBALANCE_CAPS
    c, cur = RC.REBALANCE_CAPS, RC._CAPS["current"]
    for prof in c:
        assert "stock_video_per_source" not in c[prof]
        assert c[prof]["pexels_video"] <= c[prof]["pexels"]                 # trần con ≤ trần tổng stock
        assert c[prof]["pexels"] >= cur[prof]["pexels"] and c[prof]["public"] >= cur[prof]["public"]
        assert {k: c[prof][k] for k in ("hf", "text", "reuse")} == {k: cur[prof][k] for k in ("hf", "text", "reuse")}
    assert c["fs"]["pdvideo"] == .08 and c["bud_ancient"]["public"] > c["bud_ancient"]["pexels_video"]


def test_caps_proposed_1203():
    p = RC._CAPS["proposed_1203"]
    assert all(p[k]["pexels_video"] == .22 and p[k]["stock_video_per_source"] == .12 for k in p)
    assert p["fs"]["pdvideo"] == .08 and p["bud"]["pdvideo"] == .05
    for prof in p:   # trần tổng stock không đổi
        assert p[prof]["pexels"] == RC._CAPS["current"][prof]["pexels"]


def test_rebalance_ghi_stock_order():
    for prof, want in (("fs", ["pixabay", "pexels", "coverr"]), ("bud_ancient", ["pixabay", "coverr", "pexels"])):
        sl = make_sl(chapters=2, per=10)
        out = S.rebalance(sl, have=set(), capacity={"images": 0, "clips": 0}, profile=prof)
        assert out["rebalance"]["stock_order"] == want
        assert set(want) <= set(RC.SOURCE_REGISTRY)


def test_shotlist_cu_khong_stock_order_van_validate():
    from tools.long import media_plan as M  # noqa: F401  (đọc shotlist cũ không lỗi)
    sl = make_sl(chapters=2, per=10)
    out = S.rebalance(sl, have=set(), capacity={"images": 0, "clips": 0}, profile="fs")
    out["rebalance"].pop("stock_order")
    assert S.rebalance_report(out)
