"""PR2: prompt EN tất định từ bible + template theo vai (tools/long/prompt_builder.py). Test đỏ trước khi viết code."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.test_shotlist import FACT, SCRIPT, row  # noqa: E402
from tools.long import prompt_builder as PB  # noqa: E402
from tools.long import shotlist as S  # noqa: E402


def _sl():
    return S.build(row(), FACT)


def test_names_prompts_and_bible_token():
    sl = _sl()
    prompts = PB.prompts_for(sl, SCRIPT)
    assert prompts and all(n.startswith("ai_b") for n in prompts)
    token = PB.bible_token(sl)
    assert token and all(token in p for p in prompts.values())
    assert PB.lint(sl, prompts) == []
    # beat nào cần ảnh (ai/flow) thì có đúng một prompt, tên theo số beat
    need = [b for b in sl["beats"] if b["source"] in ("ai", "flow")]
    assert sorted(prompts) == sorted(PB.image_name(b) for b in need)


def test_cast_only_in_person_roles_and_no_people_elsewhere():
    sl = _sl()
    prompts = PB.prompts_for(sl, SCRIPT)
    by_name = {PB.image_name(b): b for b in sl["beats"]}
    for name, p in prompts.items():
        b = by_name[name]
        assert "Show Vietnamese people" not in p
        if b["role"] in PB.PERSON_ROLES:
            for c in b["cast"]:
                assert c.split()[-1] in p, (name, b["role"], c)
        else:
            assert "no people" in p.lower(), (name, b["role"])
            for c in sl["bible"]["cast"]:
                assert c.split()[-1] not in p, (name, b["role"], c)


def test_role_templates_differ():
    sl = _sl()
    prompts = PB.prompts_for(sl, SCRIPT)
    by_role = {}
    for b in sl["beats"]:
        n = PB.image_name(b)
        if n in prompts:
            by_role.setdefault(b["role"], prompts[n])
    assert "INSERT" in by_role and "hands" in by_role["INSERT"].lower()
    assert "ESTAB" in by_role and "wide" in by_role["ESTAB"].lower()
    assert len(set(by_role.values())) == len(by_role)


def test_reshoot_prefix_by_role():
    assert PB.reshoot_prefix("CHAR", 0) != PB.reshoot_prefix("INSERT", 0)
    assert PB.reshoot_prefix("CHAR", 0) != PB.reshoot_prefix("CHAR", 1)
    assert PB.reshoot_prefix("KHONG_CO", 0)


def test_lint_catches_duplicate_missing_token_and_cast_leak():
    sl = _sl()
    prompts = PB.prompts_for(sl, SCRIPT)
    names = list(prompts)
    bad = dict(prompts)
    bad[names[1]] = bad[names[0]]
    assert any("lặp" in e for e in PB.lint(sl, bad))
    bad = dict(prompts); bad[names[0]] = "a lone sentence"
    assert any("bible" in e for e in PB.lint(sl, bad))
    estab = next(PB.image_name(b) for b in sl["beats"] if b["role"] == "ESTAB")
    bad = dict(prompts); bad[estab] = prompts[estab] + " Thảo smiles."
    assert any("cast" in e for e in PB.lint(sl, bad))


def test_strip_cast_applies_to_world_en_and_is_case_insensitive():
    sl = _sl()
    sl["bible"]["world_en"] = "Evening tailor shop of Thảo and Chú Hòa, damp wall"
    token = PB.bible_token(sl)
    assert "Thảo" not in token and "Hòa" not in token and "tailor shop" in token
    assert PB._strip_cast("Chú Hòa cười hiền", ["chú Hòa"]) == "cười hiền"


def test_reshoot_n_prepends_role_angle():
    sl = _sl()
    b = next(b for b in sl["beats"] if b["source"] == "ai")
    base = PB.build_prompt(sl, b, SCRIPT)
    assert PB.reshoot_prefix(b["role"], 1) not in base
    b["reshoot_n"] = 1
    again = PB.build_prompt(sl, b, SCRIPT)
    assert PB.reshoot_prefix(b["role"], 1) in again and again != base


def test_cau_lap_nguyen_van_cho_prompt_khac_nhau():
    """14/12 A Di Đà: "Nam mô A Di Đà Phật." lặp ở câu 1179/1193 -> 2 beat CHAR cùng prompt, qa_gate chặn."""
    import copy
    sl = _sl()
    first = next(b for b in sl["beats"] if b.get("source") in PB.IMAGE_SOURCES)
    beats = []
    for k in range(4):
        b = copy.deepcopy(first)
        b["b"] = 900 + k
        beats.append(b)
    sl2 = dict(sl, beats=beats)
    prompts = PB.prompts_for(sl2, SCRIPT)
    vals = list(prompts.values())
    assert len(set(vals)) == 4
    base = PB.build_prompt(sl2, first, SCRIPT)
    assert vals[0] == base
    opts = PB.RESHOOT.get(first["role"], PB.GENERIC_RESHOOT)
    assert vals[1].startswith(opts[0]) and vals[2].startswith(opts[1 % len(opts)])
    assert not [e for e in PB.lint(sl2, prompts) if "lặp" in e]
