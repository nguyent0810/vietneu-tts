"""PR8 Short: khoá nội dung plan đã duyệt (sự cố bud001c 29/11), cổng đăng theo content_sha1, đa dạng hero. Đỏ trước code."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.short import frozen_plan as F  # noqa: E402
from tools.short import hero_ledger as H  # noqa: E402


def _rows():
    return [{"id": "bud001c_01", "style": "ai_cards", "title": "Khi tu viện Kosambi quá ồn ào, Đức Phật đi đâu?",
             "script": ["Khi tu viện Kosambi quá ồn ào, Đức Phật đi đâu?", "Ngài vào rừng Pārileyya.", "Voi chúa đến hầu."],
             "day": "2026-12-16", "slot": "08:00", "tags": ["duc phat"], "image": "img/a.png"},
            {"id": "bud001c_02", "style": "ai_cards", "title": "Người phong cùi nghe pháp rồi đắc quả?",
             "script": ["Người phong cùi nghe pháp rồi đắc quả?", "Suppabuddha ngồi ngoài rìa."], "day": "2026-12-16", "slot": "15:00",
             "tags": ["duc phat"], "image": "img/b.png"}]


def _pack(d: Path, rid: str, title: str, insight="Một câu trả lời."):
    (d / f"{rid}.json").write_text(json.dumps({"id": rid, "title": title, "insight": insight, "hashtags": ["#Shorts"], "cta": "?"}, ensure_ascii=False), encoding="utf-8")


def test_content_sha1_covers_script_title_and_packaging(tmp_path):
    r = _rows()[0]
    a = F.content_sha1(r)
    assert a == F.content_sha1(dict(r)) and len(a) == 40
    assert F.content_sha1({**r, "title": r["title"] + "!"}) != a
    assert F.content_sha1({**r, "script": r["script"][:-1]}) != a
    assert F.content_sha1(r, {"insight": "khác", "hashtags": ["#x"]}) != F.content_sha1(r, {"insight": "x", "hashtags": ["#x"]})
    assert F.content_sha1({**r, "image": "khac.png", "day": "2027-01-01"}) == a       # ảnh/lịch không thuộc nội dung khoá


def test_incident_builder_rewrites_approved_rows_is_blocked(tmp_path):
    plan = tmp_path / "plan_001c.json"; pack = tmp_path / "packaging"; pack.mkdir()
    rows = _rows()
    F.write_plan(rows, plan, channel="bud", packaging_dir=pack)
    for r in rows:
        _pack(pack, r["id"], r["title"])
    F.freeze(plan, pack, approve=True)                                     # Lead duyệt cả lô
    frozen = json.loads(plan.read_text(encoding="utf-8"))
    assert all(r["approved"] and r["content_sha1"] for r in frozen)
    regen = [dict(r) for r in _rows()]
    regen[1]["title"] = "Tiêu đề máy sinh lại khác hẳn"                   # builder sinh lại kịch bản/tiêu đề
    regen[1]["script"] = ["Câu máy viết lại.", "Khác."]
    with pytest.raises(F.FrozenContentError) as e:
        F.guard_write_plan(regen, plan, channel="bud", packaging_dir=pack)
    assert "bud001c_02" in str(e.value) and "bud001c_01" not in str(e.value)
    assert json.loads(plan.read_text(encoding="utf-8"))[1]["title"] == rows[1]["title"]   # plan trên đĩa không đổi
    F.guard_write_plan([dict(r) for r in _rows()], plan, channel="bud", packaging_dir=pack)   # nội dung y nguyên -> ghi được
    assert json.loads(plan.read_text(encoding="utf-8"))[1]["approved"] is True            # giữ dấu duyệt + sha
    side = json.loads((pack / "bud001c_01.json").read_text(encoding="utf-8"))
    assert side["insight"] == "Một câu trả lời." and side["title"] == rows[0]["title"] and side.get("slot_utc")   # packaging Lead không bị ghi đè
    new_row = {**_rows()[0], "id": "bud001c_63", "title": "Bài mới"}
    F.guard_write_plan([dict(r) for r in _rows()] + [new_row], plan, channel="bud", packaging_dir=pack)
    assert len(json.loads(plan.read_text(encoding="utf-8"))) == 3


def test_row_for_render_and_upload_gate(tmp_path):
    plan = tmp_path / "plan_001c.json"; pack = tmp_path / "packaging"; pack.mkdir(); out = tmp_path / "out"; out.mkdir()
    rows = _rows(); F.write_plan(rows, plan, channel="bud", packaging_dir=pack)
    for r in rows:
        _pack(pack, r["id"], r["title"])
    F.freeze(plan, pack, approve=True)
    row = F.row_for_render(plan, "bud001c_02", packaging_dir=pack)
    assert row["title"] == rows[1]["title"] and row["insight"] == "Một câu trả lời."     # chỉ đọc row, không sinh lại
    (out / "bud001c_02.render.json").write_text(json.dumps({"ok": True, "bgm": "x"}), encoding="utf-8")
    F.stamp_render(out, "bud001c_02", row)                                                 # render ghi sha vào sidecar (giữ khoá cũ)
    side = json.loads((out / "bud001c_02.render.json").read_text(encoding="utf-8"))
    assert side["bgm"] == "x" and side["content_sha1"] == F.content_sha1(row)
    merged = {**rows[1], **json.loads((pack / "bud001c_02.json").read_text(encoding="utf-8"))}
    assert F.upload_block_reason(out, merged) is None
    merged["title"] = "Tiêu đề đổi sau render"                                             # packaging lệch video -> chặn đăng
    assert "content_sha1" in (F.upload_block_reason(out, merged) or "")
    assert F.upload_block_reason(out, {**rows[0]}) is None                                 # chưa có sidecar sha: hành vi cũ
    assert F.upload_block_reason(out, {**rows[0]}, strict=True)


def test_mismatch_report_counts_rows(tmp_path):
    plan = tmp_path / "plan.json"; pack = tmp_path / "packaging"; pack.mkdir(); out = tmp_path / "out"; out.mkdir()
    rows = _rows(); F.write_plan(rows, plan, channel="bud", packaging_dir=pack)
    for r in rows:
        _pack(pack, r["id"], r["title"])
    F.stamp_render(out, "bud001c_01", F.row_for_render(plan, "bud001c_01", packaging_dir=pack))
    _pack(pack, "bud001c_01", "đổi sau render")
    rep = F.mismatch_report(plan, pack, out)
    assert rep["mismatch"] == ["bud001c_01"] and rep["no_sidecar"] == ["bud001c_02"] and rep["ok"] == []


def _img(p: Path, seed: int, noise: bool = False):
    import random
    rng = random.Random(seed)
    im = Image.new("RGB", (64, 36), (rng.randrange(256), rng.randrange(256), rng.randrange(256)))
    if noise:
        im.putdata([(rng.randrange(256), rng.randrange(256), rng.randrange(256)) for _ in range(64 * 36)])
    im.save(p)


def test_hero_ledger_flags_near_duplicate_within_last_8(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "ROOT", tmp_path)
    ch = tmp_path / "output/cl_staging/bud"; ch.mkdir(parents=True)
    imgs = []
    for i in range(9):
        p = tmp_path / f"h{i}.png"; _img(p, i, noise=True); imgs.append(str(p.relative_to(tmp_path)))
    old = [{"id": f"old_{i}", "image": imgs[i], "day": f"2026-11-{10 + i:02d}", "style": "ai_cards"} for i in range(8)]
    H.record(old, "bud")
    assert len(H.ledger("bud")) == 8
    dup = tmp_path / "dup.png"; Image.open(tmp_path / "h7.png").save(dup)
    new = [{"id": "new_1", "image": "dup.png", "style": "ai_cards"}, {"id": "new_2", "image": imgs[8], "style": "ai_cards"},
           {"id": "new_3", "image": imgs[8], "style": "ai_cards"}]
    warns = H.check(new, "bud")
    assert any("new_1" in w and "old_7" in w for w in warns)                 # trùng 8 bài gần
    assert any("new_3" in w and "new_2" in w for w in warns)                 # trùng trong cùng lô
    assert not any("new_2" in w and "old" in w for w in warns)
    H.record(old + [{"id": "old_8", "image": imgs[8], "day": "2026-11-19", "style": "ai_cards"}], "bud")
    assert [k for k, _ in H.recent("bud", 8)][0] == "old_8" and len(H.recent("bud", 8)) == 8


def test_hero_prompt_from_minimal_bible():
    r = {"id": "x", "style": "ai_cards", "script": ["Khi tu viện Kosambi quá ồn ào, Đức Phật đi đâu?", "Ngài vào rừng."], "title": "Khi tu viện Kosambi quá ồn ào, Đức Phật đi đâu?"}
    p = H.hero_prompt(r)
    assert "ancient India" in p and "no text" in p.lower() and "zodiac" in p.lower() and "modern" in p.lower()
    assert "Kosambi" in p
    assert p == H.hero_prompt(r)


# ---------------- vòng sửa ----------------
def test_uploader_gate_path_with_packaging_sidecar(tmp_path, monkeypatch):
    """Đúng đường upload_bud: row plan + packaging sidecar (r.update) + render.json đã stamp -> KHÔNG chặn; sửa packaging sau render -> chặn."""
    sys.path.insert(0, str(ROOT / "tools/publish"))
    import importlib
    up = importlib.import_module("upload_bud")
    here = tmp_path / "bud"; out = here / "out"; pack = here / "packaging"; out.mkdir(parents=True); pack.mkdir()
    monkeypatch.setattr(up, "HERE", here); monkeypatch.setattr(up, "OUT", out)
    plan = here / "plan_x.json"; rows = _rows(); F.write_plan(rows, plan, channel="bud", packaging_dir=pack)
    for r in rows:
        _pack(pack, r["id"], r["title"])
    F.freeze(plan, pack, approve=True)
    row = F.row_for_render(plan, "bud001c_01", packaging_dir=pack)     # render từ row + packaging
    F.stamp_render(out, "bud001c_01", row)
    r = dict(F.load_rows(plan)[0])
    r.update(json.loads((pack / "bud001c_01.json").read_text(encoding="utf-8")))   # như main(): sidecar thắng
    assert up.content_gate(r) is None
    bare = dict(F.load_rows(plan)[0])                                   # chưa gộp sidecar: cổng tự đọc packaging_dir
    assert up.content_gate(bare) is None
    assert F.upload_block_reason(out, bare) and F.upload_block_reason(out, bare, packaging_dir=pack) is None
    _pack(pack, "bud001c_01", "Tiêu đề sửa sau khi render")
    r2 = dict(F.load_rows(plan)[0]); r2.update(json.loads((pack / "bud001c_01.json").read_text(encoding="utf-8")))
    assert "content_sha1" in (up.content_gate(r2) or "")


def test_hero_recheck_does_not_match_itself(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "ROOT", tmp_path)
    (tmp_path / "output/cl_staging/bud").mkdir(parents=True)
    rows = []
    for i in range(3):
        p = tmp_path / f"r{i}.png"; _img(p, 100 + i, noise=True)
        rows.append({"id": f"r_{i}", "image": f"r{i}.png", "style": "ai_cards", "day": "2026-12-01"})
    H.record(rows, "bud")
    assert H.check(rows, "bud") == []                                   # kiểm lại chính lô đã ghi: không 0-bit giả
    plan = tmp_path / "plan.json"; plan.write_text(json.dumps(rows + [{"id": "r_dup", "image": "r2.png", "style": "ai_cards"}]), encoding="utf-8")
    assert H.main(["check", "bud", str(plan)]) == 1                     # có trùng -> mã thoát 1
    plan.write_text(json.dumps(rows), encoding="utf-8")
    assert H.main(["check", "bud", str(plan)]) == 0


def test_guard_keeps_disk_approved_when_builder_drops_it(tmp_path):
    plan = tmp_path / "plan.json"; pack = tmp_path / "packaging"; pack.mkdir()
    rows = _rows(); F.write_plan(rows, plan, channel="bud", packaging_dir=pack)
    F.freeze(plan, pack, approve=True)
    regen = [dict(r) for r in _rows()]
    regen[0]["approved"] = False                                        # builder sinh lại khung, không mang dấu duyệt
    F.guard_write_plan(regen, plan, channel="bud", packaging_dir=pack)
    disk = {r["id"]: r for r in F.load_rows(plan)}
    assert disk["bud001c_01"]["approved"] is True and disk["bud001c_02"]["approved"] is True
    assert disk["bud001c_01"]["content_sha1"] == F.content_sha1(rows[0], F.load_packaging(pack, "bud001c_01"))
