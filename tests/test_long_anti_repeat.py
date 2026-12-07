"""PO 07/12/2026: chống lặp cho Long MỚI — cảnh mở chặn ở check, sổ xoay cách kể, câu khuôn lặp (cảnh báo)."""
import json
import os
import random
import sys
import unicodedata
from pathlib import Path

import pytest

import hf_batch_render as R
import long_script_lint as L
from tools.long import anti_repeat as AR
from tools.long import cach_ledger as CL
from tools.long import media_plan as M
from tools.long import shotlist as S
from tools.long import visual_ledger as VL

REPO = Path(__file__).resolve().parents[1]
OPEN = "Đêm khuya bạn mở tờ lịch treo tường và dò tới dòng năm sinh của chính mình."
PID = "L_fs_moi"


def _row(pid=PID, day="2026-12-20", **kw):
    return {"id": pid, "series": "fs", "day": day, "style": "laban_long",
            "script": [OPEN] + [f"Câu đệm thứ {i} của bài mới này kể sang một chuyện khác hẳn." for i in range(4)], **kw}


@pytest.fixture
def repo(tmp_path, monkeypatch):
    data = tmp_path / "output/cl_staging/long"
    data.mkdir(parents=True)
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "DATA", data)
    monkeypatch.setattr(M, "problems", lambda pid, row: [])          # chỉ xét cổng cảnh mở
    monkeypatch.setattr(VL, "LEDGER", data / "visual_ledger.json")
    monkeypatch.setattr(AR, "LEGACY_FILE", tmp_path / "library/long_legacy_ids.json")
    sig = S.opening_signature(_row()["script"])
    VL.LEDGER.write_text(json.dumps({"L_fs_cu": {"channel": "fs", "day": "2026-12-10", "opening_signature": sig}}), encoding="utf-8")
    return tmp_path


def _write(root: Path, row: dict):
    (root / "output/cl_staging/long" / f"plan_{row['id']}.json").write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")


# ---------------- 1. cảnh mở

def test_opening_repeat_blocks_new_episode(repo, capsys):
    _write(repo, _row())
    assert M.main(["check", PID]) == 1
    out = capsys.readouterr().out
    assert "MO_DAU_LAP" in out and "opening_repeat_ok" in out and "CHƯA sẵn sàng render" in out


def test_opening_not_repeated_passes(repo):
    row = _row()
    row["script"][0] = "Sáng nay bạn đứng trước cổng nhà, tay cầm chùm chìa khoá mới."
    _write(repo, row)
    assert M.main(["check", PID]) == 0


def test_opening_repeat_lone_time_token_only_warns(repo):
    row = _row()
    row["script"][0] = "Đêm nay bạn chưa ngủ được."
    assert S.opening_signature(row["script"]) == "dem"
    VL.LEDGER.write_text(json.dumps({"L_fs_cu": {"channel": "fs", "day": "2026-12-10", "opening_signature": "dem"}}), encoding="utf-8")
    _write(repo, row)
    assert M.main(["check", PID]) == 0


@pytest.mark.parametrize("opening, sig", [("Tối nay bạn chưa ngủ được.", "toi|toi nay"), ("Đêm khuya bạn vẫn còn thức.", "khuya|dem"),
                                          ("Buổi sáng bạn thức dậy rất sớm.", "sang|buoi sang")])
def test_opening_repeat_time_only_signature_only_warns(repo, opening, sig):
    row = _row()
    row["script"][0] = opening
    assert S.opening_signature(row["script"]) == sig and AR.time_only(sig)
    VL.LEDGER.write_text(json.dumps({"L_fs_cu": {"channel": "fs", "day": "2026-12-10", "opening_signature": sig}}), encoding="utf-8")
    _write(repo, row)
    assert M.main(["check", PID]) == 0


def test_time_only_needs_every_part_to_be_a_time():
    assert AR.time_only("dem") and AR.time_only("trua|giua trua")
    assert not AR.time_only("khuya|to lich|dem") and not AR.time_only("sang|ngoai san") and not AR.time_only("")


def test_opening_repeat_legacy_by_day_exempt(repo):
    _write(repo, _row(day="2026-12-07"))
    assert M.main(["check", PID]) == 0


def test_opening_repeat_legacy_by_file_exempt(repo):
    AR.LEGACY_FILE.parent.mkdir(parents=True)
    AR.LEGACY_FILE.write_text(json.dumps({"ids": [PID]}), encoding="utf-8")
    _write(repo, _row(day="2026-12-24"))        # đã viết trước 07/12 nhưng hẹn đăng sau
    assert M.main(["check", PID]) == 0
    _write(repo, _row(pid="L_fs_khac", day="2026-12-24"))
    assert M.main(["check", "L_fs_khac"]) == 1


def test_opening_repeat_override_with_reason(repo):
    _write(repo, _row(opening_repeat_ok="loạt 3 tập cố ý mở cùng một cảnh"))
    assert M.main(["check", PID]) == 0
    _write(repo, _row(opening_repeat_ok="  "))   # lý do rỗng không tính
    assert M.main(["check", PID]) == 1


def test_repo_legacy_file_lists_pre_1207_episodes():
    ids = AR.legacy_ids(REPO / "library/long_legacy_ids.json")
    assert ids and {"L_bw_a3_giadinh", "L_bw_c3_capcodoc"} <= ids


# ---------------- 2. sổ xoay cách kể

def test_cach_ledger_rotation_avoids_recent(tmp_path):
    f = tmp_path / "rot.json"
    V = CL._v3()
    for ch in ("FS", "BUD", "VSD"):
        used = []
        for i in range(V.RECENT_N):
            c = CL.pick(ch, f, rng=random.Random(i))
            assert c in V.CACH_KENH[ch] and c not in used
            CL.record(ch, f"L_{ch.lower()}_{i}", c, f)
            used.append(c)
        assert json.loads(f.read_text(encoding="utf-8"))[ch]["recent"] == used[::-1]
        for seed in range(30):
            assert CL.pick(ch, f, rng=random.Random(seed)) not in used


def test_cach_ledger_shares_viet_loi_v3_rotation_and_rejects_unknown(tmp_path, capsys):
    f = tmp_path / "rot.json"
    V = CL._v3()
    assert CL.main(["pick", "fs", "--record", "L_fs_x", "nghich_ly", "--file", str(f)]) == 0
    rot = V.load_json(f)
    assert rot["FS"]["last"] == "NGHICH_LY" and rot["FS"]["slug"] == "L_fs_x"
    assert all(V.pick_cach("FS", rot, rng=random.Random(s)) != "NGHICH_LY" for s in range(30))
    assert CL.main(["pick", "FS", "--file", str(f)]) == 0
    assert "--record <id>" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        CL.record("FS", "L_fs_y", "MOT_NGUOI_MOT_QUYET_DINH", f)
    before = list(sys.path)
    CL._v3()
    assert sys.path == before          # nạp viet_loi_v3 không để lại đường dẫn creator_v2


# ---------------- 3. câu khuôn lặp

KHUON = "Người xưa luận rằng năm tuổi là năm phải giữ mình hơn là năm phải sợ hãi."


def _plans(d: Path, n=3, khuon_in=2):
    for i in range(n):
        script = ["**Mở**", f"Bài cũ số {i} mở bằng một cảnh riêng không giống bài nào khác cả."]
        script += [f"Tập cũ {i}, ý đệm {j}, chỉ có ở riêng tập này mà thôi nhé." for j in range(4)]
        if i < khuon_in:
            script.append(KHUON if i else KHUON.replace("luận rằng", "luận rằng,"))
        (d / f"plan_L_fs_cu{i}.json").write_text(json.dumps(
            [{"id": f"L_fs_cu{i}", "series": "fs", "day": f"2026-12-1{i}", "script": script}], ensure_ascii=False), encoding="utf-8")
    (d / "plan_L_bud_cu.json").write_text(json.dumps(
        [{"id": "L_bud_cu", "series": "bud", "day": "2026-12-12", "script": [OPEN, KHUON]}], ensure_ascii=False), encoding="utf-8")


def _codes(row, plan):
    return [msg for lv, code, msg in L.lint(row, plan)["issues"] if code == "cau_khuon_lap" and lv == L.WARN]


def test_cau_khuon_lap_fires_on_body_and_opening(tmp_path, monkeypatch):
    monkeypatch.setattr(AR, "LEGACY_FILE", tmp_path / "none.json")
    _plans(tmp_path)
    row = _row()
    row["script"] += ["Người xưa luận rằng năm tuổi là năm phải giữ mình hơn là năm phải sợ hãi!"]
    row["script"][0] = "Bài cũ số 2 mở bằng một cảnh riêng không giống bài nào khác cả."
    plan = tmp_path / f"plan_{PID}.json"
    plan.write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")
    msgs = _codes(row, plan)
    assert len(msgs) == 2
    assert any("mở bài" in m and "L_fs_cu2" in m for m in msgs)
    assert any("2 tập gần đây" in m and "L_fs_cu0" in m and "L_fs_cu1" in m for m in msgs)
    assert all(lv != L.ERROR for lv, code, _ in L.lint(row, plan)["issues"] if code == "cau_khuon_lap")


def test_cau_khuon_lap_silent_otherwise(tmp_path, monkeypatch):
    monkeypatch.setattr(AR, "LEGACY_FILE", tmp_path / "none.json")
    row = _row()
    row["script"].append(KHUON)
    plan = tmp_path / f"plan_{PID}.json"
    plan.write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")
    assert _codes(row, plan) == []                       # chưa có plan gần đây
    _plans(tmp_path, khuon_in=1)
    assert _codes(row, plan) == []                       # câu chỉ có ở MỘT tập; kênh khác không tính
    _plans(tmp_path, khuon_in=2)
    assert len(_codes(row, plan)) == 1
    assert _codes({**row, "day": "2026-12-07"}, plan) == []     # tập cũ
    assert _codes({**row, "day": "2026-12-10"}, plan) == []     # chỉ so plan không sau ngày của bài
    assert _codes(row, None) == []                       # không biết thư mục plan
    assert _codes({k: v for k, v in row.items() if k != "series"}, plan) == []


def test_cau_khuon_lap_only_five_most_recent(tmp_path, monkeypatch):
    monkeypatch.setattr(AR, "LEGACY_FILE", tmp_path / "none.json")
    for i in range(8):
        body = [KHUON] if i < 2 else [f"Tập {i} có một câu thân bài riêng, không lặp ở đâu khác hết."]
        (tmp_path / f"plan_L_fs_o{i}.json").write_text(json.dumps(
            [{"id": f"L_fs_o{i}", "series": "fs", "day": f"2026-12-1{i}", "script": [f"Mở riêng {j} của tập số {i} đây." for j in range(5)] + body}],
            ensure_ascii=False), encoding="utf-8")
    row = _row(day="2026-12-25")
    row["script"].append(KHUON)
    assert AR.khuon_lap(row, tmp_path) == []             # hai tập có câu khuôn đã ra khỏi 5 tập gần nhất
    assert [r["id"] for r in AR.recent_rows(row, tmp_path)] == [f"L_fs_o{i}" for i in (7, 6, 5, 4, 3)]


def test_corpus_dedupes_ids_and_ignores_series_case(tmp_path, monkeypatch):
    monkeypatch.setattr(AR, "LEGACY_FILE", tmp_path / "none.json")
    mk = lambda i, tail: [f"Mở riêng {j} của tập số {i} đây nhé." for j in range(5)] + [tail]
    weekly = [{"id": f"L_fs_o{i}", "series": "FS", "day": f"2026-12-1{i}", "script": mk(i, "Bản cũ trong plan tuần, đã bị viết lại ở plan riêng rồi nhé.")}
              for i in range(6)]
    (tmp_path / "plan_long_w50.json").write_text(json.dumps(weekly, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "plan_L_fs_o5.json").write_text(json.dumps(
        [{"id": "L_fs_o5", "series": "fs", "day": "2026-12-15", "script": mk(5, KHUON)}], ensure_ascii=False), encoding="utf-8")
    (tmp_path / "plan_L_fs_o4.json").write_text(json.dumps(
        [{"id": "L_fs_o4", "series": "fs", "day": "2026-12-14", "script": mk(4, KHUON)}], ensure_ascii=False), encoding="utf-8")
    os.utime(tmp_path / "plan_long_w50.json", (2e9, 2e9))          # plan tuần MỚI hơn vẫn thua plan riêng
    row = _row(day="2026-12-25")
    row["script"].append(KHUON)
    rec = AR.recent_rows(row, tmp_path)
    assert [r["id"] for r in rec] == [f"L_fs_o{i}" for i in (5, 4, 3, 2, 1)]       # mỗi id một lần, series "FS" vẫn tính
    assert rec[0]["script"][-1] == KHUON
    msgs = AR.khuon_lap(row, tmp_path)
    assert len(msgs) == 1 and "L_fs_o4" in msgs[0][1] and "L_fs_o5" in msgs[0][1]
    assert AR.khuon_lap({**row, "series": "FS"}, tmp_path) == msgs


def test_norm_is_nfc_and_matches_decomposed_text(tmp_path, monkeypatch):
    nfd = unicodedata.normalize("NFD", KHUON)
    assert nfd != KHUON and AR.norm(nfd) == AR.norm(KHUON) and len(AR.norm(nfd)) == len(KHUON.split())
    monkeypatch.setattr(AR, "LEGACY_FILE", tmp_path / "none.json")
    _plans(tmp_path)
    row = _row()
    row["script"].append(nfd)
    assert len(AR.khuon_lap(row, tmp_path)) == 1


def test_record_cach_keeps_last_when_recent_missing():
    V = CL._v3()
    rot = V.record_cach({"FS": {"last": "VONG_MO"}}, "FS", "NGHICH_LY", "L_fs_x")
    assert rot["FS"]["recent"] == ["NGHICH_LY", "VONG_MO"]
    assert all(V.pick_cach("FS", rot, rng=random.Random(s)) not in ("VONG_MO", "NGHICH_LY") for s in range(30))


def test_kenh_luat_prompt_maps_every_person_to_viewer():
    V = CL._v3()
    for ch in ("FS", "BUD"):
        luat, _ = V.channel_rules(ch)
        for word in ('"nhân vật"', '"một người"', '"cùng một người"', '"ca đã gặp"', '"ba thế hệ"', "Không dựng người khách"):
            assert word in luat, (ch, word)
    assert 'ngôi "bạn"' in V.EXTRA["HAI_CAU_CHUYEN_SOI_NHAU"]


# ---------------- 4. khoá render không đổi

def test_render_keys_untouched():
    row = {"script": ["**Chương 1**", "Câu một.", "**Chương 2**", "Câu hai.", "Câu ba."], "style": "inkwash_long",
           "media": {"4": {"kind": "image", "query": "cảnh núi"}}, "visuals": {}, "series": "fs", "day": "2026-12-20"}
    segs = [{"start": 0, "end": 1}, {"start": 1, "end": 9}, {"start": 10, "end": 11}, {"start": 11, "end": 13}, {"start": 13, "end": 15}]
    key = lambda r: R.chapter_key(r, 2, 5, 10, 15, "looks", segments=segs, chapter_base=1)
    assert key(row) == key({**row, "opening_repeat_ok": "lý do"})
