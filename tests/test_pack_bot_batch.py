import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "library" / "tools"))
import pack_bot_batch as pb  # noqa: E402


def _img(path: Path, color=(10, 20, 30)):
    from PIL import Image
    Image.new("RGB", (32, 18), color).save(path)


def test_pack_layout_tags_drop(tmp_path):
    src = tmp_path / "bot"
    src.mkdir()
    _img(src / "bud_c001_quan_am.png")
    _img(src / "bud_c002_dia_tang.png", (40, 50, 60))
    _img(src / "fs_congiap_0003.png", (70, 80, 90))
    csvf = tmp_path / "p.csv"
    csvf.write_text("file,channel,group,tags,prompt\nfs_congiap_0003.png,fs,congiap,\"fs,con_giap\",a cat\n", encoding="utf-8")
    res = pb.pack(src, "b1", tmp_path / "out", pb.load_prompts(csvf), {"002"}, {})
    assert res["packed"] == 2 and res["dropped"] == ["bud_c002_dia_tang.png"]
    rows = [json.loads(l) for l in (tmp_path / "out" / "b1" / "manifest.jsonl").read_text().splitlines()]
    by = {r["file"]: r for r in rows}
    assert set(by) == {"bud/bud_c001_quan_am.png", "fs/fs_congiap_0003.png"}
    assert (tmp_path / "out" / "b1" / "bud" / "bud_c001_quan_am.png").is_file()
    assert by["bud/bud_c001_quan_am.png"]["tags"] == {"core": ["phat_giao", "ai"], "domain": ["quan_am"]}
    assert by["fs/fs_congiap_0003.png"]["tags"] == {"core": ["phong_thuy", "ai"], "domain": ["con_giap", "congiap"]}
    assert by["fs/fs_congiap_0003.png"]["prompt"] == "a cat"
    assert res["missing_prompt"] == ["bud_c001_quan_am.png"]
    r = by["bud/bud_c001_quan_am.png"]
    assert r["asset_id"] == r["sha256"][:16] and r["pham_vi"] == "bud" and r["ai_generated"] is True


def test_retag_and_bad_prefix(tmp_path):
    src = tmp_path / "bot"
    src.mkdir()
    _img(src / "bud_c003_phat_thich_ca.png")
    res = pb.pack(src, "b2", tmp_path / "out", {}, set(), pb.parse_retag(["003=tang_si,khat_thuc"]))
    row = json.loads((tmp_path / "out" / "b2" / "manifest.jsonl").read_text().splitlines()[0])
    assert row["tags"]["domain"] == ["khat_thuc", "tang_si"]
    assert res["packed"] == 1
    _img(src / "xyz_001.png")
    try:
        pb.pack(src, "b3", tmp_path / "out", {}, set(), {})
    except ValueError as e:
        assert "tiền tố" in str(e)
    else:
        raise AssertionError("cần lỗi khi tên file không có tiền tố kênh")


def test_md_prompts_retag_by_stem_and_bad_syntax(tmp_path):
    md = tmp_path / "p.md"
    md.write_text("1. `bud_c001_quan_am.PNG` — Quan Am on a lotus\n2. `vsd_dia_ly_0002.jpg` — Ha Long\n", encoding="utf-8")
    p = pb.load_prompts(md)
    assert p["bud_c001_quan_am"]["prompt"] == "Quan Am on a lotus" and p["vsd_dia_ly_0002"]["prompt"] == "Ha Long"
    src = tmp_path / "bot"
    src.mkdir()
    _img(src / "bud_c003_phat.png")
    _img(src / "vsd_dia_ly_0003.png", (1, 2, 3))
    pb.pack(src, "b4", tmp_path / "out", {}, set(), pb.parse_retag(["bud_c003_phat=tang_si"]))
    rows = {json.loads(l)["file"]: json.loads(l) for l in (tmp_path / "out" / "b4" / "manifest.jsonl").read_text().splitlines()}
    assert rows["bud/bud_c003_phat.png"]["tags"]["domain"] == ["tang_si"]
    assert rows["vsd/vsd_dia_ly_0003.png"]["tags"]["domain"] == ["dia_ly"]
    for bad in ("003", "=x", "003="):
        try:
            pb.parse_retag([bad])
        except ValueError:
            continue
        raise AssertionError(bad)
    try:
        pb.channel_of("bud")
    except ValueError:
        pass
    else:
        raise AssertionError("bud không có _ phải lỗi")


def test_duplicates_dirs_and_redrop(tmp_path):
    src = tmp_path / "bot"
    src.mkdir()
    _img(src / "fs_a_0001.png")
    _img(src / "fs_a_0002.png")  # trùng nội dung với 0001
    (src / "fs_dir_0009.png").mkdir()
    res = pb.pack(src, "b5", tmp_path / "out", {}, set(), {})
    assert res["packed"] == 1 and res["duplicates"] == ["fs_a_0002.png"]
    assert not (tmp_path / "out" / "b5" / "fs" / "fs_a_0002.png").exists()
    res = pb.pack(src, "b5", tmp_path / "out", {}, {"0001"}, {})
    assert not (tmp_path / "out" / "b5" / "fs" / "fs_a_0001.png").exists()


def test_import_then_find(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "library" / "tools"))
    import assets
    src = tmp_path / "bot"
    src.mkdir()
    _img(src / "bud_c001_quan_am.png", (5, 6, 7))
    pb.pack(src, "b6", tmp_path / "lots", {}, set(), {})
    root = tmp_path / "repo"
    man = root / "library" / "assets" / "manifest.jsonl"
    man.parent.mkdir(parents=True)
    man.write_text("", encoding="utf-8")
    res = assets.shared_import(tmp_path / "lots" / "b6", root=root, manifest_path=man)
    assert res["imported"] == 1 and not res["errors"]
    row = json.loads(man.read_text().splitlines()[0])
    assert row["source"]["type"] == "grokbot" and row["tags"]["domain"] == ["quan_am"]
    assert (root / "library" / "assets" / "shared" / "b6.jsonl").is_file()


def test_number_year_bom_unmatched_and_find(tmp_path):
    assert pb.number_of("fs_tuvi_2027_0003") == "0003" and pb.number_of("bud_c048_quan_am") == "048"
    csvf = tmp_path / "p.csv"
    csvf.write_text("\ufefffile,channel,group,tags,prompt\nbud_c001_quan_am.png,bud,  ,\"bud,ai\",x\n,,,,\n", encoding="utf-8")
    p = pb.load_prompts(csvf)
    src = tmp_path / "bot"
    src.mkdir()
    _img(src / "bud_c001_quan_am.png", (9, 9, 9))
    res = pb.pack(src, "b7", tmp_path / "lots", p, set(), {})
    row = json.loads((tmp_path / "lots" / "b7" / "manifest.jsonl").read_text().splitlines()[0])
    assert row["tags"]["domain"] == ["quan_am"]
    try:
        pb.pack(src, "b8", tmp_path / "lots", p, {"48"}, {})
    except ValueError as e:
        assert "không khớp" in str(e)
    else:
        raise AssertionError("drop sai số phải lỗi")
    import assets
    root = tmp_path / "repo"
    man = root / "library" / "assets" / "manifest.jsonl"
    man.parent.mkdir(parents=True)
    man.write_text("", encoding="utf-8")
    assets.shared_import(tmp_path / "lots" / "b7", root=root, manifest_path=man)
    assert pb.main([str(src), "--batch", "b9", "--out", str(tmp_path / "lots"), "--retag", "001=quan_am"]) == 0
    found = assets.find_assets(pham_vi="bud", tag="quan_am", manifest_path=man)
    assert [f["asset_id"] if isinstance(f, dict) else f.asset_id for f in found] == [row["asset_id"]]


def test_new_channels_and_tool_codex(tmp_path):
    import assets
    src = tmp_path / "bot"
    src.mkdir()
    exp = {"mim": "cong_nghe", "ck": "tien_bac", "cl": "toi_pham", "chung": "minh_hoa_chung"}
    for i, ch in enumerate(exp):
        _img(src / f"{ch}_a_{i + 1:04d}.png", (i, 5, 9))
    res = pb.pack(src, "n1", tmp_path / "out", {}, set(), {})
    assert res["packed"] == 4
    rows = {json.loads(l)["pham_vi"]: json.loads(l) for l in (tmp_path / "out" / "n1" / "manifest.jsonl").read_text().splitlines()}
    for ch, core in exp.items():
        r = rows[ch]
        assert r["tags"]["core"] == [core, "ai"] and isinstance(r["tags"], dict)
        assert r["source"]["type"] == "grokbot" and r["license"]["name"].startswith("AI Generated (GrokBot")
    pb.pack(src, "n2", tmp_path / "out", {}, set(), {}, tool="codex")
    for l in (tmp_path / "out" / "n2" / "manifest.jsonl").read_text().splitlines():
        r = json.loads(l)
        assert r["source"]["type"] == "codex_image" and r["source"]["tool"] == "codex"
        assert r["license"]["name"] == "AI Generated (Codex image tool)" and r["license"]["basis"] == "tool_tos"
        assert "Codex/OpenAI" in r["license"]["basis_ref"] and r["license"]["commercial_allowed"] is True
    assert pb.main([str(src), "--batch", "n3", "--out", str(tmp_path / "out"), "--tool", "codex"]) == 0
    root = tmp_path / "repo"
    man = root / "library" / "assets" / "manifest.jsonl"
    man.parent.mkdir(parents=True)
    man.write_text("", encoding="utf-8")
    res = assets.shared_import(tmp_path / "out" / "n2", root=root, manifest_path=man)
    assert res["imported"] == 4 and not res["errors"]
    try:
        pb.pack(src, "n4", tmp_path / "out", {}, set(), {}, tool="x")
    except ValueError:
        pass
    else:
        raise AssertionError("tool lạ phải lỗi")
