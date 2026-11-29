"""PO 28/11: câu chỉ nhận ảnh vẽ riêng cho nó; script vá ngoài git thay bằng công cụ có test."""
import json
from pathlib import Path

import pytest
from PIL import Image

import long_script_lint  # noqa: F401  (nạp bản repo trước khi đổi ROOT)
from tools.long import media_plan as M
from tools.long import muse_images as MU

PROMPT = """# prompt
## ai_001.png — câu 1
- Prompt (EN): man at gate
## ai_002.png — câu 2
- Prompt (EN): father looks at calendar
## ai_003.png — câu 2
- Prompt (EN): calendar close-up
## ai_004.png — câu 4
- Prompt (EN): empty land
"""


@pytest.fixture
def repo(tmp_path, monkeypatch):
    data = tmp_path / "output/cl_staging/long"
    grok = tmp_path / "output/cl_staging/grokbot"
    (data / "research/ai_media/fs_t").mkdir(parents=True)
    (grok / "fs_t").mkdir(parents=True)
    (grok / "fs_t/prompt.md").write_text(PROMPT, encoding="utf-8")
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "DATA", data)
    monkeypatch.setattr(M, "GROK", grok)
    return tmp_path


def img(root: Path, name: str, color=(200, 10, 10)):
    p = root / "output/cl_staging/long/research/ai_media/fs_t" / f"{name}.png"
    Image.new("RGB", (32, 18), color).save(p)
    return p


def plan(root: Path, row: dict) -> Path:
    row = {"id": "L_fs_t", **row}
    p = root / "output/cl_staging/long/plan_L_fs_t.json"
    p.write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")
    return p


def read(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))[0]


REL = "output/cl_staging/long/research/ai_media/fs_t/"
SCRIPT = ["Câu một.", "Câu hai về lịch.", "**Chương một**", "Câu bốn đất trống."]


def test_parse_prompts_maps_lines():
    by, prompts = M.parse_prompts(PROMPT)
    assert by == {1: ["ai_001"], 2: ["ai_002", "ai_003"], 4: ["ai_004"]}
    assert prompts["ai_003"] == "calendar close-up"


def test_fill_uses_only_own_line_image(repo):
    img(repo, "ai_001"); img(repo, "ai_002", (0, 200, 0))
    p = plan(repo, {"script": SCRIPT, "media": {"1": {"kind": "local", "path": REL + "ai_001.png"}}, "visuals": {}})
    assert M.cmd_fill("L_fs_t", write=True) == 1          # câu 4 chưa có ảnh riêng -> báo, không mượn ảnh khác
    row = read(p)
    assert row["media"]["2"]["path"].endswith("ai_002.png")
    assert "4" not in row["media"]
    assert "3" not in row["media"]                         # tiêu đề chương không gắn ảnh
    assert list(p.parent.glob("plan_L_fs_t.json.bak*"))


def test_todo_lists_missing_own_images(repo):
    img(repo, "ai_001")
    plan(repo, {"script": SCRIPT, "media": {"1": {"kind": "local", "path": REL + "ai_001.png"}}, "visuals": {}})
    M.cmd_todo("L_fs_t", write=False)
    todo = (repo / "output/cl_staging/grokbot/grok_fill/todo_fs_t.txt").read_text(encoding="utf-8").splitlines()
    assert todo == ["fs_t/ai_002 | father looks at calendar", "fs_t/ai_004 | empty land"]
    assert MU.parse_todo(todo) == [("fs_t", "ai_002", "father looks at calendar"), ("fs_t", "ai_004", "empty land")]


def test_relink_moves_paths_to_media_dir(repo):
    img(repo, "ai_001")
    p = plan(repo, {"script": SCRIPT[:1], "media": {"1": {"kind": "local", "path": "output/cl_staging/grokbot/fs_t/ai_001.png"}}})
    assert M.cmd_relink("L_fs_t", write=True) == 0
    assert read(p)["media"]["1"]["path"] == REL + "ai_001.png"


def test_clean_removes_junk_and_check_flags(repo):
    from PIL import Image, ImageDraw
    for j, n in enumerate(("ai_001", "ai_002", "ai_004")):
        im = Image.new("RGB", (32, 18), "white")
        draw = ImageDraw.Draw(im)
        if j == 0: draw.rectangle((0, 0, 15, 17), fill="black")
        elif j == 1:
            draw.rectangle((16, 0, 31, 17), fill="black")
        else:
            for x in range(0,32,4):
                for y in range(0,18,4):
                    if (x//4+y//4)%2: draw.rectangle((x,y,x+3,y+3),fill="black")
        folder = repo / "output/cl_staging/long/research/ai_media/fs_t"; folder.mkdir(parents=True, exist_ok=True)
        im.save(folder/f"{n}.png")
    media = {"1": {"kind": "local", "path": REL + "ai_001.png"}, "2": {"kind": "local", "path": REL + "ai_002.png"}}
    p = plan(repo, {"script": SCRIPT, "media": media,
                    "visuals": {"3": {"type": "ask"}, "4": {"type": "word", "text": "Câu bốn đất"}}})
    assert M.cmd_check("L_fs_t", write=False) == 1
    M.cmd_clean("L_fs_t", write=True)
    assert read(p)["visuals"] == {}
    assert M.cmd_fill("L_fs_t", write=True) == 0
    assert M.cmd_check("L_fs_t", write=False) == 0


def test_check_flags_byte_duplicate_in_chapter(repo):
    img(repo, "ai_001")
    media = {"1": {"kind": "local", "path": REL + "ai_001.png"}, "2": {"kind": "local", "path": REL + "ai_001.png"}}
    plan(repo, {"script": SCRIPT[:2], "media": media})
    bad = M.problems("L_fs_t", M.load("L_fs_t")[1])
    assert any("trùng hệt" in x for x in bad)


def test_clips_attach_without_cuts(repo):
    (repo / REL / "clip_01.mp4").write_bytes(b"v")
    img(repo, "ai_001")
    p = plan(repo, {"script": SCRIPT[:1], "clip_todo": {"Câu một.": "clip_01", "Không có.": "clip_02"},
                    "media": {"1": {"kind": "local", "path": REL + "ai_001.png", "cuts": [{"at": "một"}]}}})
    M.cmd_clips("L_fs_t", write=True)
    assert read(p)["media"]["1"] == {"kind": "local", "path": REL + "clip_01.mp4", "layout": "full"}


def test_muse_dup_index_is_per_folder(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(); b.mkdir()
    Image.new("RGB", (4, 4), (1, 2, 3)).save(a / "ai_001.png")
    idx = MU.DupIndex()
    import hashlib
    digest = hashlib.md5(Image.new("RGB", (4, 4), (1, 2, 3)).tobytes()).hexdigest()
    assert idx.seen(a, digest) and not idx.seen(b, digest)
    idx.add(b, digest)
    assert idx.seen(b, digest)


def test_muse_to_16x9():
    assert MU.to_16x9(Image.new("RGB", (1024, 1024))).size == (1920, 1080)
    assert MU.to_16x9(Image.new("RGB", (2000, 800))).size == (1920, 1080)


def test_parse_prompts_accepts_en_dash():
    by, _ = M.parse_prompts("## ai_007.png – câu 3\n- Prompt (EN): x\n")
    assert by == {3: ["ai_007"]}


def test_check_same_line_multi_shot_not_duplicate_and_missing_counted_once(repo):
    img(repo, "ai_001")
    media = {"1": {"kind": "local", "path": REL + "ai_001.png", "cuts": [{"path": REL + "ai_001.png", "kind": "local"}]},
             "2": {"kind": "local", "path": REL + "ai_x.png", "cuts": [{"path": REL + "ai_x.png", "kind": "local"}]}}
    plan(repo, {"script": SCRIPT[:2], "media": media})
    bad = M.problems("L_fs_t", M.load("L_fs_t")[1])
    assert not any("trùng hệt" in x for x in bad)
    assert any("thiếu file media ở 1 câu" in x for x in bad)


def test_muse_todo_rejects_escaping_keys():
    got = MU.parse_todo(["../../x/ai_001 | p", "a/b/ai_002 | p", "..x/ai_003 | p", "fs_t/ai_004 | ok"])
    assert got == [("fs_t", "ai_004", "ok")]


def test_malformed_media_counts_as_bare(repo):
    plan(repo, {"script": SCRIPT[:2], "media": {"1": None, "2": {"kind": "local"}}})
    assert M.bare_lines(M.load("L_fs_t")[1]) == [1, 2]


def test_mix_builds_factpack_elements_years_timeline_and_wheel(repo):
    fact = """| Năm sinh | Can chi | Tuổi mụ | Nạp âm sinh | Quan hệ nạp âm với năm | Sao nam / hạn | Sao nữ / hạn | Kim Lâu | Hoang Ốc | Tam Tai | Quan hệ chi với Mùi | Thái Tuế |
| 1986 | Bính Dần | 42 | Lư Trung Hỏa | khắc Thiên Hà Thủy | La Hầu / Tam Kheo | Kế Đô / Ngũ Mộ | phạm | tốt | — | — | — |
- 1986: Tết 1986-02-09; sinh 1986-01-01–1986-02-08 thuộc Ất Sửu.
- 1987: Tết 1987-01-29; sinh 1987-01-01–1987-01-28 thuộc Bính Dần.
- 1988: Tết 1988-02-17; sinh 1988-01-01–1988-02-16 thuộc Đinh Mão.
Tam hợp của Mùi: Hợi, Mão.
"""
    fp = repo / "output/cl_staging/long/research/d25/fs_t/factpack.md"
    fp.parent.mkdir(parents=True, exist_ok=True); fp.write_text(fact, encoding="utf-8")
    fill = "Trong phần này chúng ta lần lượt xem xét các dữ kiện trong bảng."
    row = {"script": [fill] * 16 + ["Thảo sinh năm 1986, tuổi Bính Dần.", "Nạp âm của tuổi này khắc với năm."] + [fill] * 3 +
           ["Năm 1986 Tết đến muộn.", "Năm 1987 Tết đến sớm.", "Năm 1988 Tết đến giữa tháng hai."] + [fill] * 3 +
           ["Tuổi Hợi tam hợp với Mùi."], "media": {str(i): {"kind":"local","path":f"x{i}.png"} for i in range(17,29)}, "visuals": {}}
    assert M._mix_data_visuals(row, fact) >= 3
    assert row["visuals"]["18"]["type"] == "elements"
    card = row["visuals"]["18"]["steps"][0]["card"]
    assert card["sub"] == "42 tuổi mụ"
    assert card["note"] == "khắc Thiên Hà Thủy"
    assert row["visuals"]["22"]["type"] == "timeline"
    assert row["visuals"]["22"]["items"][0]["label"] == "Tết 09/02"
    assert row["visuals"]["28"]["type"] == "wheel"
    assert row["visuals"]["28"]["steps"][0]["label"] == "Hợi tam hợp Mùi"   # không lấy nhầm "Mùi"
    assert not {"23", "24"} & set(row["media"])                           # câu giữa sơ đồ không còn ảnh
    assert set(M.bare_lines(row)).isdisjoint({22, 23, 24})                 # fill không coi là câu trống


def test_mix_skips_two_point_timeline_and_adjacent_scenes():
    fact = """- 1986: Tết 1986-02-09; x.
- 1987: Tết 1987-01-29; x.
"""
    fill = "Trong phần này chúng ta lần lượt xem xét các dữ kiện trong bảng."
    row = {"script": [fill] * 16 + ["Năm 1986 Tết đến muộn.", "Năm 1987 Tết đến sớm."], "media": {}, "visuals": {}}
    assert M._mix_data_visuals(row, fact) == 0          # timeline < 3 mốc là visual vụn (lint)


def test_mix_removes_media_across_visual_span_and_bridge_accepts(repo, monkeypatch):
    fact = """Ranh Tết:
- 1986: Tết 1986-02-09; sinh 1986-01-01–1986-02-08 thuộc Ất Sửu.
- 1987: Tết 1987-01-29; sinh 1987-01-01–1987-01-28 thuộc Bính Dần.
"""
    fill = "Trong phần này chúng ta lần lượt xem xét các dữ kiện trong bảng."
    script = [fill] * 16 + ["Năm 1986 Tết đến vào ngày chín tháng hai.",
              "Đoạn giải thích vẫn thuộc sơ đồ.",
              "Năm 1987 Tết đến vào ngày hai mươi chín tháng một.",
              "Năm 1988 Tết đến vào ngày mười bảy tháng hai."] + ["Câu thường."] * 27
    row = {"script": script,
           "media": {"18": {"kind": "local", "path": "x.png"}}, "visuals": {}}
    monkeypatch.setattr(M, "_mix_shares", lambda _row: {"cảnh HF": .10})
    assert M._mix_data_visuals(row, fact + "- 1988: Tết 1988-02-17; x.\n") == 1
    assert row["visuals"]["17"]["items"][0]["label"] == "Tết 09/02"
    assert "18" not in row["media"]
    from hyperframes_bridge import apply_visuals
    lines = [{"figure": {"type": "none"}} for _ in row["script"]]
    apply_visuals(lines, row["visuals"], row["media"])
    assert all(str(i) not in row["media"] for i in (18,19,20,21))


def test_fill_and_clean_preserve_stock_and_data_visual(repo):
    stock = {"kind":"image", "provider":"pexels", "query":"rain drops leaves", "mix_auto":True}
    p = plan(repo, {"script": SCRIPT[:2], "media":{"2":stock}, "visuals":{"1":{"type":"years","items":[{"yr":"2027","sub":"Đinh Mùi","at":1}]}}})
    M.cmd_clean("L_fs_t", write=True)
    M.cmd_fill("L_fs_t", write=True)
    result = read(p)
    assert result["media"]["2"] == stock
    assert result["visuals"]["1"]["type"] == "years"


def test_dhash_warning_and_reshoot_moves_second_image_to_trash(repo, monkeypatch):
    from PIL import Image, ImageDraw
    folder = repo / REL; folder.mkdir(parents=True, exist_ok=True)
    a = Image.new("RGB", (90, 80), "white"); ImageDraw.Draw(a).rectangle((10,10,40,50), fill="black")
    b = a.copy(); ImageDraw.Draw(b).point((70,70), fill="black")
    a.save(folder/"ai_001.png"); b.save(folder/"ai_002.png")
    p = plan(repo, {"script":["Câu một.","Câu hai."], "media":{
        "1":{"kind":"local","path":REL+"ai_001.png"}, "2":{"kind":"local","path":REL+"ai_002.png"}}})
    assert any("ANH_GAN_GIONG" in msg for msg in M.problems("L_fs_t", M.load("L_fs_t")[1]))
    monkeypatch.setattr(M, "TRASH_ROOT", repo/"Trash")
    pm = repo/"output/cl_staging/grokbot/fs_t/prompt.md"
    pm.write_text("## ai_002.png — câu 2\n- Prompt (EN): old prompt\n", encoding="utf-8")
    M.cmd_reshoot("L_fs_t", write=True)
    assert not (folder/"ai_002.png").exists()
    trashed = list((repo/"Trash").glob("reshoot_L_fs_t_*/ai_002.png"))
    assert len(trashed) == 1
    assert "old prompt" in pm.read_text(encoding="utf-8")


def test_mix_wraps_factpack_keyword_and_calls_offline_stock_selector(repo, monkeypatch):
    import tools.long_media_mix as stock
    row = {"script":["Trong phần này chúng ta lần lượt xem xét các dữ kiện trong bảng."]*16 + ["Theo factpack, La Hầu là sao cần lưu ý."] + ["Mưa rơi trên mái nhà trong buổi chiều bình yên."]*100,
           "series":"fs", "media":{}, "visuals":{}, "media_mix":{"enabled":True}}
    fp = repo/"output/cl_staging/long/research/d25/fs_t/factpack.md"
    fp.parent.mkdir(parents=True, exist_ok=True); fp.write_text("| 1986 | Bính Dần | 42 | Lư Trung Hỏa | x | La Hầu / Tam Kheo | Kế Đô / Ngũ Mộ | không | tốt | — | — | — |\n", encoding="utf-8")
    p = plan(repo, row)
    monkeypatch.setattr("library.tools.plan_enrich.line_spans", lambda r: ([(i*2.,(i+1)*2.) for i in range(len(r["script"]))], "ước"))
    seen = {}
    def fake_stock(r, channel, spans):
        seen["channel"] = channel; seen["n"] = len(spans)
        r["media"]["30"] = stock._stock_spec({}, "image", "rain drops leaves")
    monkeypatch.setattr(stock, "enrich_stock", fake_stock)
    M.cmd_mix("L_fs_t", write=True)
    result = read(p)
    assert seen == {"channel":"fs", "n":117}
    assert result["media"]["30"]["provider"] == "pexels"
    assert "**La Hầu**" in result["script"][16]
    assert result["media_mix_report"]["before"] and result["media_mix_report"]["after"]


def test_mix_builds_years_card_from_factpack_row():
    fact = "| Năm sinh | Can chi | Tuổi mụ | Nạp âm sinh | Quan hệ nạp âm với năm | Sao nam / hạn | Sao nữ / hạn | Kim Lâu | Hoang Ốc | Tam Tai | Quan hệ chi với Mùi | Thái Tuế |\n| 1986 | Bính Dần | 42 | Lư Trung Hỏa | khắc Thiên Hà Thủy | La Hầu / Tam Kheo | Kế Đô / Ngũ Mộ | phạm | tốt | — | — | — |"
    row = {"script":["Trong phần này chúng ta lần lượt xem xét các dữ kiện trong bảng."]*16 +
           ["Thảo sinh năm 1986.", "Nam mạng gặp sao La Hầu và Kim Lâu được nêu trong bảng."] , "media":{}, "visuals":{}}
    assert M._mix_data_visuals(row, fact) == 1
    assert row["visuals"]["18"]["type"] == "years"
    assert row["visuals"]["18"]["items"][0]["sub"] == "Bính Dần · 42 tuổi mụ"
    assert row["visuals"]["18"]["items"][0]["note"] == "Nam: La Hầu · Tam Kheo"


def test_keyword_share_ignores_chapter_headings(monkeypatch):
    monkeypatch.setattr("hf_batch_render.visual_mix_scenes", lambda r: [])
    row = {"script": ["**Chương một**", "Câu thường.", "Câu có **La Hầu**.", "Câu thường."]}
    assert M._mix_shares(row)["chữ khoá"] == .25


def test_reshoot_same_second_image_in_two_pairs_moves_once(repo, monkeypatch):
    from PIL import Image, ImageDraw
    folder = repo / REL; folder.mkdir(parents=True, exist_ok=True)
    a = Image.new("RGB", (90, 80), "white"); ImageDraw.Draw(a).rectangle((10,10,40,50), fill="black")
    for n in ("ai_001", "ai_002", "ai_003"):
        a.save(folder / f"{n}.png")
    plan(repo, {"script": ["Câu một.", "Câu hai.", "Câu ba."], "media": {
        str(i): {"kind": "local", "path": REL + f"ai_00{i}.png"} for i in (1, 2, 3)}})
    monkeypatch.setattr(M, "TRASH_ROOT", repo / "Trash")
    monkeypatch.setattr(M, "similar_pairs", lambda r: [(1, 3), (2, 3), (1, 2)])
    pm = repo / "output/cl_staging/grokbot/fs_t/prompt.md"
    pm.write_text("## ai_002.png — câu 2\n- Prompt (EN): p2\n## ai_003.png — câu 3\n- Prompt (EN): p3\n", encoding="utf-8")
    assert M.cmd_reshoot("L_fs_t", write=True) == 0
    assert len(list((repo / "Trash").glob("reshoot_L_fs_t_*/ai_003.png"))) == 1


def test_wheel_rejects_relation_not_in_standard_table():
    fill = "Trong phần này chúng ta lần lượt xem xét các dữ kiện trong bảng."
    row = {"script": [fill] * 16 + ["Tuổi Dần tam hợp với Mùi."], "media": {}, "visuals": {}}
    assert M._mix_data_visuals(row, "Dần") == 0          # Dần không tam hợp Mùi -> không lên màn hình


def test_visual_span_honours_until():
    assert list(M.visual_span(5, {"type": "years", "items": [{"at": 5}], "until": 8})) == [5, 6, 7, 8]
def test_muse_saved_download_dir_is_cleared_so_regen_sends_new_prompt(tmp_path, monkeypatch):
    """29/11: thư mục tải tạm còn lại làm lần tạo lại cùng tên dùng ảnh cũ ("OK 0s")."""
    import json as _json
    monkeypatch.setattr(MU, "TMP", tmp_path / "tmp")
    monkeypatch.setattr(MU, "MEDIA", tmp_path / "media")
    monkeypatch.setattr(MU, "thread_id", lambda: "t")
    monkeypatch.setattr(MU.time, "sleep", lambda s: None)
    sent = []
    def fake_cli(*a, timeout=120):
        if a[0] == "send":
            sent.append(a[-1]); return ""
        if a[0] == "files":
            return _json.dumps([{"seq": len(sent), "kind": "image", "message_id": f"m{len(sent)}"}] if sent else [])
        if a[0] == "download":
            out = Path(a[a.index("-o") + 1]); out.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (64, 36), (len(sent) * 40 % 255, 0, 0)).save(out / f"x{len(sent)}.png")
        return ""
    monkeypatch.setattr(MU, "cli", fake_cli)
    todo = tmp_path / "todo.txt"; todo.write_text("fs_t/ai_001 | prompt\n", encoding="utf-8")
    assert MU.main([str(todo)]) == 0
    (tmp_path / "media/fs_t/ai_001.png").unlink()            # Lead chuyển ảnh vào Thùng rác để tạo lại
    assert MU.main([str(todo)]) == 0
    assert len(sent) == 2                                     # lần hai gửi prompt mới, không dùng file cũ


def test_clean_drops_junk_data_visual_but_keeps_stock(repo):
    """29/11: timeline 1 mốc (tiêu đề = câu cụt) là rác; miễn trừ theo loại làm check kẹt mãi."""
    stock = {"kind": "image", "provider": "pexels", "query": "rain drops leaves", "mix_auto": True}
    p = plan(repo, {"script": SCRIPT[:3], "media": {"3": stock},
                    "visuals": {"1": {"type": "timeline", "title": "Năm 2027 mang tên Đinh Mùi, nạp âm",
                                      "items": [{"yr": "2027", "label": "2027", "at": 1}]}}})
    M.cmd_clean("L_fs_t", write=True)
    result = read(p)
    assert "1" not in (result.get("visuals") or {})
    assert result["media"]["3"] == stock


# ---------------- PR2: todo / reshoot đọc shotlist khi CÓ file ----------------
def _shotlist_file(repo: Path, script: list[str]) -> dict:
    from tools.long import shotlist as S
    sl = S.build({"id": "L_fs_t", "series": "fs", "script": script, "media": {}, "visuals": {}}, "")
    S.write(sl, repo / "output/cl_staging/long")
    return sl


SCRIPT2 = ["Tối nay chú Hòa ghé qua tiệm may nhỏ, ngồi xuống chiếc ghế đẩu cạnh bàn máy may.",
           "Thảo ôm chặt cuộn bản vẽ, mảnh phấn may kẹp giữa hai ngón tay.",
           "Chú Hòa lắc đầu, bảo điều đó mới đúng có một nửa.",
           "**Chương một**",
           "Cô ngẩng lên nhìn tờ lịch trên tường."]


def test_todo_uses_shotlist_when_present(repo):
    from tools.long import prompt_builder as PB
    sl = _shotlist_file(repo, SCRIPT2)
    need = [b for b in sl["beats"] if b["source"] in ("ai", "flow")]
    img(repo, PB.image_name(need[0]))                      # ảnh beat đầu đã có -> không vào todo
    plan(repo, {"script": SCRIPT2, "media": {}, "visuals": {}})
    M.cmd_todo("L_fs_t", write=False)
    todo = (repo / "output/cl_staging/grokbot/grok_fill/todo_fs_t.txt").read_text(encoding="utf-8").splitlines()
    names = [t.split(" | ")[0] for t in todo]
    assert names == [f"fs_t/{PB.image_name(b)}" for b in need[1:]]
    assert all(PB.bible_token(sl) in t for t in todo)
    assert MU.parse_todo(todo)[0][1].startswith("ai_b")


def test_todo_without_shotlist_keeps_prompt_md_path(repo):
    img(repo, "ai_001")
    plan(repo, {"script": SCRIPT, "media": {"1": {"kind": "local", "path": REL + "ai_001.png"}}, "visuals": {}})
    M.cmd_todo("L_fs_t", write=False)
    todo = (repo / "output/cl_staging/grokbot/grok_fill/todo_fs_t.txt").read_text(encoding="utf-8").splitlines()
    assert todo == ["fs_t/ai_002 | father looks at calendar", "fs_t/ai_004 | empty land"]


def test_reshoot_with_shotlist_bumps_reshoot_n_and_trashes_beat_image(repo, monkeypatch):
    from tools.long import prompt_builder as PB
    sl = _shotlist_file(repo, SCRIPT2)
    b1 = next(b for b in sl["beats"] if 1 in b["lines"]); b2 = next(b for b in sl["beats"] if 2 in b["lines"])
    n1, n2 = PB.image_name(b1), PB.image_name(b2)
    img(repo, n1); img(repo, n2)                           # cùng màu -> dHash trùng -> cặp (1, 2)
    plan(repo, {"script": SCRIPT2, "media": {"1": {"kind": "local", "path": REL + n1 + ".png"},
                                              "2": {"kind": "local", "path": REL + n2 + ".png"}}, "visuals": {}})
    monkeypatch.setattr(M, "TRASH_ROOT", repo / "trash")
    M.cmd_reshoot("L_fs_t", write=False)
    assert (repo / REL / (n2 + ".png")).exists()           # không --write: không đụng gì
    M.cmd_reshoot("L_fs_t", write=True)
    sl2 = M.load_shotlist("L_fs_t")
    b2b = next(b for b in sl2["beats"] if 2 in b["lines"])
    assert b2b.get("reshoot_n") == 1 and not next(b for b in sl2["beats"] if 1 in b["lines"]).get("reshoot_n")
    assert not (repo / REL / (n2 + ".png")).exists() and (repo / REL / (n1 + ".png")).exists()
    prompts = PB.prompts_for(sl2, SCRIPT2)
    assert PB.reshoot_prefix(b2b["role"], 1) in prompts[n2]
    assert PB.reshoot_prefix(b1["role"], 0) not in prompts[n1] and PB.reshoot_prefix(b1["role"], 1) not in prompts[n1]
    assert not (repo / "output/cl_staging/grokbot/fs_t/prompt.md").read_text(encoding="utf-8").count("Reshoot")



# ---------------- PR3: fill theo beat khi CÓ shotlist; câu được hold không trần ----------------
def test_bare_lines_counts_media_hold(repo):
    img(repo, "ai_001")
    plan(repo, {"script": ["Câu một.", "Câu hai nối tiếp.", "Câu ba nữa."],
                "media": {"1": {"kind": "local", "path": REL + "ai_001.png"}}, "visuals": {}})
    _, row = M.load("L_fs_t")
    import hf_batch_render as HBR
    assert HBR.bare_lines(row) == []
    assert M.bare_lines(row) == []                       # trước PR3: [2, 3]
    row["media"]["1"]["hold"] = False
    assert M.bare_lines(row) == [2, 3]                   # hold: false thì không giữ


def test_fill_by_beat_with_shotlist(repo):
    from tools.long import prompt_builder as PB
    import hf_batch_render as HBR
    sl = _shotlist_file(repo, SCRIPT2)
    for b in sl["beats"]:
        img(repo, PB.image_name(b), color=(b["b"] * 9 % 255, 50, 90))
    img(repo, "ai_002")                                   # ảnh theo câu cũ nằm giữa một beat
    old = {"2": {"kind": "local", "path": REL + "ai_002.png", "layout": "full", "cine": {"cam": "push_in"}, "hold": False}}
    plan(repo, {"script": SCRIPT2, "media": old, "visuals": {}})
    assert M.cmd_fill("L_fs_t", write=True) == 0
    row = read(repo / "output/cl_staging/long/plan_L_fs_t.json")
    media = row["media"]
    firsts = {b["lines"][0]: b for b in sl["beats"] if b["role"] != "CHAPTER"}
    for n, b in firsts.items():
        spec = media.get(str(n))
        if b["source"] in ("ai", "flow"):
            assert spec and spec["path"].endswith(PB.image_name(b) + ".png"), (n, b["role"])
            assert spec["role"] == b["role"] and spec["beat"] == b["b"] and spec["transition_in"] == b["transition_in"]
            assert "cine" not in spec and spec.get("hold") is not False
        for k in b["lines"][1:]:
            assert str(k) not in media                     # câu sau trong beat: giữ ảnh, không media riêng
    assert M.bare_lines(row) == [] and HBR.bare_lines(row) == []
    assert HBR.visual_mix_scenes(row)


def test_fill_with_shotlist_keeps_clip_and_pexels(repo):
    from tools.long import prompt_builder as PB
    sl = _shotlist_file(repo, SCRIPT2)
    for b in sl["beats"]:
        img(repo, PB.image_name(b))
    clip = repo / REL / "clip_01.mp4"; clip.write_bytes(b"0")
    b2 = next(b for b in sl["beats"] if 2 in b["lines"])
    media = {"1": {"kind": "local", "path": REL + "clip_01.mp4", "layout": "full"},
             str(b2["lines"][0]): {"kind": "image", "provider": "pexels", "query": "street", "mix_auto": True, "layout": "full"}}
    plan(repo, {"script": SCRIPT2, "media": media, "visuals": {}})
    M.cmd_fill("L_fs_t", write=True)
    row = read(repo / "output/cl_staging/long/plan_L_fs_t.json")
    assert row["media"]["1"]["path"].endswith("clip_01.mp4")
    assert row["media"][str(b2["lines"][0])].get("provider") == "pexels"
    assert M.bare_lines(row) == []


def test_fill_without_shotlist_keeps_cams(repo):
    img(repo, "ai_002"); img(repo, "ai_004")
    plan(repo, {"script": SCRIPT, "media": {}, "visuals": {}})
    M.cmd_fill("L_fs_t", write=True)
    row = read(repo / "output/cl_staging/long/plan_L_fs_t.json")
    assert row["media"]["2"]["cine"] == {"cam": M.CAMS[2 % len(M.CAMS)]} and "role" not in row["media"]["2"]


# ---------------- PR3 vòng sửa: beat nhiều câu, ghi đĩa khi chỉ tỉa/gỡ cine, câu 1 tiếng, ảnh beat thiếu ----------------
SCRIPT3 = ["Tối nay trong tiệm may nhỏ, đèn vẫn sáng.", "Chú Hòa nói về chuyện nhà.", "Chú Hòa kể tiếp chuyện cũ.",
           "Chú Hòa dừng lại một chút.", "**Chương hai**", "Thảo ôm cuộn bản vẽ, mảnh phấn kẹp giữa hai ngón tay."]


def _sl3(repo, monkeypatch):
    from tools.long import shotlist as S
    monkeypatch.setattr(S, "OPENING_SOLO_S", 0.0)          # cho phép gộp beat 2–3 câu ngay từ đầu
    sl = _shotlist_file(repo, SCRIPT3)
    assert next(b for b in sl["beats"] if 2 in b["lines"])["lines"] == [2, 3, 4]
    return sl


def test_fill_beat_many_lines_held_not_bare(repo, monkeypatch):
    from tools.long import prompt_builder as PB
    import hf_batch_render as HBR
    sl = _sl3(repo, monkeypatch)
    b2 = next(b for b in sl["beats"] if 2 in b["lines"])
    for b in sl["beats"]:
        img(repo, PB.image_name(b), color=(b["b"] * 40 % 255, 20, 20))
    img(repo, "ai_003")
    plan(repo, {"script": SCRIPT3, "media": {"3": {"kind": "local", "path": REL + "ai_003.png", "cine": {"cam": "push_in"}}}, "visuals": {}})
    M.cmd_fill("L_fs_t", write=True)
    row = read(repo / "output/cl_staging/long/plan_L_fs_t.json")
    assert row["media"]["2"]["path"].endswith(PB.image_name(b2) + ".png")
    assert "3" not in row["media"] and "4" not in row["media"]       # câu sau trong beat: không media riêng
    assert {3, 4} <= M.held_lines(row)                                 # ... và được hold phủ
    assert M.bare_lines(row) == [] and HBR.bare_lines(row) == []


def test_fill_saves_when_only_cine_stripped(repo, monkeypatch):
    sl = _sl3(repo, monkeypatch)
    for n in ("ai_001", "ai_002", "ai_006"):
        img(repo, n)
    media = {"1": {"kind": "local", "path": REL + "ai_001.png", "lock": True, "cine": {"cam": "pan_left"}},
             "2": {"kind": "local", "path": REL + "ai_002.png", "lock": True, "cine": {"cam": "pull_out"}},
             "6": {"kind": "local", "path": REL + "ai_006.png", "lock": True, "cine": {"cam": "push_in"}}}
    plan(repo, {"script": SCRIPT3, "media": media, "visuals": {}})
    assert M.cmd_fill("L_fs_t", write=True) == 0
    row = read(repo / "output/cl_staging/long/plan_L_fs_t.json")
    assert row["media"]["1"]["path"].endswith("ai_001.png") and "cine" not in row["media"]["1"]   # không gắn gì, chỉ gỡ cine -> vẫn ghi
    assert "cine" not in row["media"]["2"] and "cine" not in row["media"]["6"]


def test_held_lines_one_syllable_sentence(repo):
    img(repo, "ai_001")
    row = {"id": "L_fs_t", "script": ["Vâng.", "Dạ.", "Câu ba nối tiếp."],
           "media": {"1": {"kind": "local", "path": REL + "ai_001.png"}}, "visuals": {}}
    assert M.held_lines(row) == {2, 3}


def test_fill_keeps_later_image_when_beat_image_missing(repo, monkeypatch):
    _sl3(repo, monkeypatch)
    img(repo, "ai_003")                                     # không tạo ai_b* -> mọi beat thiếu ảnh
    plan(repo, {"script": SCRIPT3, "media": {"3": {"kind": "local", "path": REL + "ai_003.png"}}, "visuals": {}})
    assert M.cmd_fill("L_fs_t", write=True) == 1
    row = read(repo / "output/cl_staging/long/plan_L_fs_t.json")
    assert row["media"]["3"]["path"].endswith("ai_003.png")   # ảnh câu sau giữ nguyên khi ảnh beat chưa có
def test_muse_dup_rotates_thread_and_retries_once(tmp_path, monkeypatch):
    """29/11: cùng luồng Muse gửi lại nguyên ảnh cũ ("TRÙNG" 91/207) -> mở luồng mới và thử lại ngay."""
    import json as _json
    monkeypatch.setattr(MU, "TMP", tmp_path / "tmp")
    monkeypatch.setattr(MU, "MEDIA", tmp_path / "media")
    monkeypatch.setattr(MU, "thread_id", lambda: "t0")
    monkeypatch.setattr(MU.time, "sleep", lambda s: None)
    monkeypatch.setattr(MU, "ROTATE_EVERY", 0)
    state = {"sent": [], "threads": []}
    def fake_cli(*a, timeout=120):
        if a[0] == "session-start":
            state["threads"].append(f"t{len(state['threads']) + 1}")
            return _json.dumps({"session_id": state["threads"][-1]})
        if a[0] == "send":
            state["sent"].append(a[2]); return ""
        if a[0] == "files":
            return _json.dumps([{"seq": len(state["sent"]), "kind": "image", "message_id": "m"}] if state["sent"] else [])
        if a[0] == "download":
            out = Path(a[a.index("-o") + 1]); out.mkdir(parents=True, exist_ok=True)
            red = len(state["sent"]) <= 2          # luồng cũ trả lại cùng ảnh đỏ cho ảnh thứ hai
            Image.new("RGB", (64, 36), (200, 0, 0) if red else (0, 0, 200)).save(out / f"x{len(state['sent'])}.png")
        return ""
    monkeypatch.setattr(MU, "cli", fake_cli)
    todo = tmp_path / "todo.txt"; todo.write_text("fs_t/ai_001 | a\nfs_t/ai_002 | b\n", encoding="utf-8")
    assert MU.main([str(todo)]) == 0
    assert (tmp_path / "media/fs_t/ai_002.png").exists()
    assert state["threads"] == ["t1"] and state["sent"][-1] == "t1"   # ảnh 2 vẽ lại trên luồng mới


# ---------------- PR4: mix/clips theo shotlist ----------------
TAMTAI = "Với cả nhóm tuổi này, Tam Tai rơi vào các năm Thân, Dậu và Tuất."
FILLER = ["Câu kể dài về buổi tối hôm ấy trong tiệm may nhỏ của gia đình."] * 12   # ~47 s: qua cửa mở 40 s


def _mix_env(monkeypatch, fact):
    import tools.long_media_mix as stock
    monkeypatch.setattr(M, "_factpack", lambda _pid: fact)
    monkeypatch.setattr(stock, "enrich_stock", lambda *a, **k: None)


def test_mix_with_shotlist_dedupes_identical_visuals(repo, monkeypatch):
    from tests.test_shotlist import FACT
    _mix_env(monkeypatch, FACT)
    script = FILLER + [TAMTAI, "Câu thường một.", "Câu thường hai.", "Câu thường ba.", TAMTAI]
    plan(repo, {"script": script, "media": {}, "visuals": {}, "series": "fs"})
    M.cmd_mix("L_fs_t", write=True)
    wheels = [k for k, v in read(repo / "output/cl_staging/long/plan_L_fs_t.json")["visuals"].items() if v["type"] == "wheel"]
    assert len(wheels) == 2                                   # không shotlist: hành vi cũ (hai wheel y hệt)
    plan(repo, {"script": script, "media": {}, "visuals": {}, "series": "fs"})
    from tools.long import shotlist as S
    S.write(S.build({"id": "L_fs_t", "series": "fs", "script": script, "media": {}, "visuals": {}}, FACT), repo / "output/cl_staging/long")
    M.cmd_mix("L_fs_t", write=True)
    vis = read(repo / "output/cl_staging/long/plan_L_fs_t.json")["visuals"]
    assert [k for k, v in vis.items() if v["type"] == "wheel"] == ["13"]   # có shotlist: một wheel, spec thứ hai trùng bị bỏ
    assert M.visual_sig(vis["13"]) == M.visual_sig({**vis["13"], "steps": [{**s, "at": 17} for s in vis["13"]["steps"]]})


def test_clips_moves_out_of_visual_span_or_fails(repo):
    from tools.long import shotlist as S
    script = ["Câu một.", "Câu hai năm 1986.", "Câu ba.", "Câu bốn.", "Câu năm.", "Câu sáu."]
    (repo / REL / "clip_01.mp4").write_bytes(b"0")
    vis = {"2": {"type": "years", "items": [{"yr": "1986", "sub": "", "note": "", "at": 2}, {"yr": "1974", "sub": "", "note": "", "at": 4}]}}
    plan(repo, {"script": script, "media": {}, "visuals": vis, "clip_todo": {"3": "clip_01"}})
    assert M.cmd_clips("L_fs_t", write=True) == 1               # không shotlist: câu 3 trong span 2..4 -> lỗi, không gắn
    assert "3" not in read(repo / "output/cl_staging/long/plan_L_fs_t.json")["media"]
    S.write({"id": "L_fs_t", "version": 1, "script_sha1": "0" * 40, "factpack_sha1": "0" * 40, "warnings": [],
             "quota": {"target": {}, "actual": {}, "seconds": 1}, "bible": {"world": "", "cast": {}, "props": [], "palette": {}, "negative": [], "motifs": [], "llm_todo": []},
             "beats": [{"b": 1, "lines": [3, 4, 5], "role": "CHAR", "source": "ai", "hold_s": 5, "transition_in": "cut", "role_reason": ""}]},
            repo / "output/cl_staging/long")
    assert M.cmd_clips("L_fs_t", write=True) == 0
    media = read(repo / "output/cl_staging/long/plan_L_fs_t.json")["media"]
    assert "3" not in media and media["5"]["path"].endswith("clip_01.mp4")   # dời sang câu 5 (ngoài span, cùng beat)


def test_mix_with_shotlist_writes_clips_md_once(repo, monkeypatch):
    from tools.long import prompt_builder as PB, shotlist as S
    _mix_env(monkeypatch, "")
    script = FILLER + ["Tối nay chú Hòa ghé qua tiệm may.", "Cứ hình dung như cơn mưa tạt ngang mái hiên."]
    plan(repo, {"script": script, "media": {}, "visuals": {}, "series": "fs"})
    sl = S.build({"id": "L_fs_t", "series": "fs", "script": script, "media": {}, "visuals": {}}, "")
    S.write(sl, repo / "output/cl_staging/long")
    M.cmd_mix("L_fs_t", write=True)
    cm = repo / "output/cl_staging/grokbot/fs_t/clips.md"
    text = cm.read_text(encoding="utf-8")
    assert "## clip_01.mp4" in text and f"Khung đầu `{PB.image_name(sl['beats'][0])}.png`" in text
    row = read(repo / "output/cl_staging/long/plan_L_fs_t.json")
    assert row["clip_todo"].get("1") == "clip_01"
    cm.write_text("# giữ\n", encoding="utf-8")
    M.cmd_mix("L_fs_t", write=True)
    assert cm.read_text(encoding="utf-8") == "# giữ\n"           # không đè clips.md có sẵn
    monkeypatch.setattr(M, "REGEN", True)
    M.cmd_mix("L_fs_t", write=True)
    assert "## clip_01.mp4" in cm.read_text(encoding="utf-8")   # --regen mới sinh lại


# ---------------- PR4 vòng sửa ----------------
def test_mix_with_shotlist_drops_existing_small_timeline_and_list(repo, monkeypatch):
    from tests.test_shotlist import FACT
    from tools.long import shotlist as S
    _mix_env(monkeypatch, FACT)
    script = FILLER + [TAMTAI, "Câu thường một.", "Câu thường hai.", "Câu thường ba.", "Năm 2027 nạp âm Thiên Hà Thủy."]
    vis = {"14": {"type": "timeline", "title": "Mốc", "items": [{"yr": "2027", "label": "2027", "at": 14}]},
           "16": {"type": "list", "title": "Hai mục", "items": [{"at": 16, "text": "a"}, {"at": 16, "text": "b"}]}}
    plan(repo, {"script": script, "media": {}, "visuals": vis, "series": "fs"})
    S.write(S.build({"id": "L_fs_t", "series": "fs", "script": script, "media": {}, "visuals": {}}, FACT), repo / "output/cl_staging/long")
    M.cmd_mix("L_fs_t", write=True)
    vis2 = read(repo / "output/cl_staging/long/plan_L_fs_t.json")["visuals"]
    assert "14" not in vis2 and "16" not in vis2                                  # có sẵn < 3 mục -> bỏ
    assert all(len(v.get("items") or [3] * 3) >= 3 for v in vis2.values() if v["type"] in ("timeline", "list"))


def test_mix_keyword_cap_prefers_data_beat_over_symbol(repo, monkeypatch):
    from tests.test_shotlist import FACT
    from tools.long import shotlist as S
    _mix_env(monkeypatch, FACT)
    script = FILLER + ["Gặp năm Thiên Hà Thủy giống như cơn mưa tạt mái hiên.", "Câu thường một.", "Câu thường hai.",
                       "Câu thường ba.", "Năm nay nạp âm Thiên Hà Thủy rõ ràng."]        # 17 câu -> keyword_cap = 2
    plan(repo, {"script": script, "media": {}, "visuals": {}, "series": "fs"})
    sl = S.build({"id": "L_fs_t", "series": "fs", "script": script, "media": {}, "visuals": {}}, FACT)
    roles = {n: b["role"] for b in sl["beats"] for n in b["lines"]}
    assert roles[13] == "SYMBOL" and roles[17] == "DATA"
    S.write(sl, repo / "output/cl_staging/long")
    monkeypatch.setattr(M, "KEYWORD_SHARE", 1 / 17)                               # trần = 1 chữ khoá
    M.cmd_mix("L_fs_t", write=True)
    out = read(repo / "output/cl_staging/long/plan_L_fs_t.json")["script"]
    assert "**" in out[16] and "**" not in out[12]                                 # beat DATA thắng SYMBOL khi chạm trần


def test_cap_stock_share_restores_newest_first(repo):
    script = ["Câu %d dài vừa phải để đo giây." % i for i in range(1, 11)]
    media = {"2": {"kind": "image", "provider": "pexels", "query": "a", "mix_auto": True, "layout": "full", "hold": True,
                   "replaced_media": {"kind": "local", "path": REL + "ai_002.png"}},
             "5": {"kind": "image", "provider": "pexels", "query": "b", "mix_auto": True, "layout": "full", "hold": True, "role": "SYMBOL", "beat": 5},
             "8": {"kind": "video", "provider": "pexels", "query": "c", "mix_auto": True, "layout": "full", "hold": True, "role": "PLACE", "beat": 8,
                   "replaced_media": {"kind": "local", "path": REL + "ai_008.png"}}}
    row = {"id": "L_fs_t", "script": script, "media": media, "visuals": {}}
    assert M._mix_shares(row)["Pexels"] > .15
    undone = M._cap_stock_share(row, .15)
    assert undone[0] == 8                                                          # mới (có role) + muộn nhất hoàn trước
    assert row["media"]["8"]["path"].endswith("ai_008.png") and M._mix_shares(row)["Pexels"] <= .15


def test_clips_second_run_is_noop_after_span_move(repo):
    from tools.long import shotlist as S
    script = ["Câu một.", "Câu hai năm 1986.", "Câu ba.", "Câu bốn.", "Câu năm.", "Câu sáu."]
    (repo / REL / "clip_01.mp4").write_bytes(b"0")
    vis = {"2": {"type": "years", "items": [{"yr": "1986", "sub": "", "note": "", "at": 2}, {"yr": "1974", "sub": "", "note": "", "at": 4}]}}
    plan(repo, {"script": script, "media": {}, "visuals": vis, "clip_todo": {"3": "clip_01"}})
    S.write({"id": "L_fs_t", "version": 1, "script_sha1": "0" * 40, "factpack_sha1": "0" * 40, "warnings": [],
             "quota": {"target": {}, "actual": {}, "seconds": 1}, "bible": {"world": "", "cast": {}, "props": [], "palette": {}, "negative": [], "motifs": [], "llm_todo": []},
             "beats": [{"b": 1, "lines": [3, 4, 5], "role": "CHAR", "source": "ai", "hold_s": 5, "transition_in": "cut", "role_reason": ""}]},
            repo / "output/cl_staging/long")
    assert M.cmd_clips("L_fs_t", write=True) == 0
    p = repo / "output/cl_staging/long/plan_L_fs_t.json"
    first = p.read_text(encoding="utf-8"); n_bak = len(list(p.parent.glob("plan_L_fs_t.json.bak*")))
    assert M.cmd_clips("L_fs_t", write=True) == 0
    assert p.read_text(encoding="utf-8") == first and len(list(p.parent.glob("plan_L_fs_t.json.bak*"))) == n_bak   # lần 2 không ghi gì


# ---------------- PR5: fill ghi chapter_bg + transition_in cho visual DATA ----------------
def test_fill_writes_chapter_bg_and_visual_transition(repo, monkeypatch):
    from tools.long import prompt_builder as PB, shotlist as S
    from tests.test_shotlist import FACT
    monkeypatch.setattr(S, "OPENING_SOLO_S", 0.0)
    script = ["Tối nay trong tiệm may nhỏ, đèn vẫn sáng.", "Chú Hòa nói về chuyện nhà.", "**Chương hai**",
              "Thảo gật đầu nhìn chú.", "Với cả nhóm tuổi này, Tam Tai rơi vào các năm Thân, Dậu và Tuất.", "Thảo cười."]
    sl = S.build({"id": "L_fs_t", "series": "fs", "script": script, "media": {}, "visuals": {}}, FACT)
    S.write(sl, repo / "output/cl_staging/long")
    for b in sl["beats"]:
        img(repo, PB.image_name(b), color=(b["b"] * 30 % 255, 40, 40))
    vis = {"5": {"type": "wheel", "title": "Quan hệ với Mùi", "steps": [{"at": 5, "rel": "focus", "chi": ["Thân", "Dậu", "Tuất"], "label": "Tam Tai"}]}}
    plan(repo, {"script": script, "media": {}, "visuals": vis, "series": "fs"})
    M.cmd_fill("L_fs_t", write=True)
    row = read(repo / "output/cl_staging/long/plan_L_fs_t.json")
    estab = next(b for b in sl["beats"] if b["role"] == "ESTAB")
    assert row["chapter_bg"]["3"].endswith(PB.image_name(estab) + ".png")            # thẻ chương lấy nền ESTAB gần nhất trước nó
    assert next(b for b in sl["beats"] if 5 in b["lines"])["role"] == "DATA"
    assert row["visuals"]["5"]["transition_in"] == "iris"                              # visual DATA mang transition_in của beat
    assert M.bare_lines(row) == []


def test_fill_opening_chapter_bg_and_data_visual_inside_beat(repo, monkeypatch):
    from tools.long import prompt_builder as PB, shotlist as S
    from tests.test_shotlist import FACT
    monkeypatch.setattr(S, "OPENING_SOLO_S", 0.0)
    script = ["**Mở đầu**", "Tối nay trong tiệm may nhỏ, đèn vẫn sáng.", "Thảo gật đầu nhìn chú.",
              "Cả sáu năm sinh tuổi Dần không phạm Tam Tai.", "Nhưng đều chạm cung kiêng Hoang Ốc và Kim Lâu.", "Thảo cười."]
    sl = S.build({"id": "L_fs_t", "series": "fs", "script": script, "media": {}, "visuals": {}}, FACT)
    data_beat = next(b for b in sl["beats"] if b["role"] == "DATA")
    assert data_beat["lines"] == [4, 5]
    S.write(sl, repo / "output/cl_staging/long")
    for b in sl["beats"]:
        img(repo, PB.image_name(b), color=(b["b"] * 30 % 255, 40, 40))
    vis = {"5": {"type": "years", "items": [{"yr": "1986", "sub": "Bính Dần", "note": "Hoang Ốc", "at": 5}]}}
    plan(repo, {"script": script, "media": {}, "visuals": vis, "series": "fs"})
    M.cmd_fill("L_fs_t", write=True)
    row = read(repo / "output/cl_staging/long/plan_L_fs_t.json")
    estab = next(b for b in sl["beats"] if b["role"] == "ESTAB")
    assert row["chapter_bg"]["1"].endswith(PB.image_name(estab) + ".png")     # thẻ chương mở đầu lấy ESTAB đầu tiên SAU nó
    assert row["visuals"]["5"]["transition_in"] == data_beat["transition_in"]   # visual DATA ở câu thứ hai của beat vẫn nhận
