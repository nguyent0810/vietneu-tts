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
    for n in ("ai_001", "ai_002", "ai_004"):
        img(repo, n, (hash(n) % 255, 50, 50))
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
