import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motion" / "long"))
import describe  # noqa: E402
import pixabay  # noqa: E402

HIT = {"id": 12345, "pageURL": "https://pixabay.com/videos/fog-forest-mist-12345/", "duration": 14, "user": "Nature_Films",
       "videos": {"large": {"url": "https://cdn.pixabay.com/l.mp4", "width": 3840, "height": 2160},
                  "medium": {"url": "https://cdn.pixabay.com/m.mp4", "width": 1920, "height": 1080},
                  "small": {"url": "https://cdn.pixabay.com/s.mp4", "width": 1280, "height": 720},
                  "tiny": {"url": "", "width": 0, "height": 0}}}


def test_catalog_id_is_digits_and_offset():
    i = pixabay.cat_id(12345)
    assert i == "900012345" and i.isdigit()          # ban.txt / gen_scenes đọc id bằng \d+
    assert int(i) > 99_999_999                       # không đụng clip Flow 99xxxxxx hay id Pexels


def test_entry_shape_matches_pexels_catalog():
    e = pixabay.entry(HIT, "fog forest")
    assert e["src"] == "pixabay" and e["pid"] == 12345 and e["q"] == "fog forest"
    assert e["dur"] == 14 and e["slug"] == "fog-forest-mist-12345" and e["user"] == "Nature_Films"
    assert {f["w"] for f in e["files"]} == {3840, 1920, 1280}   # bỏ bản rỗng
    assert pixabay.pick(e["files"])["w"] == 1920                  # ≤1920, ngang, lớn nhất


def test_key_from_env_then_file(tmp_path, monkeypatch):
    monkeypatch.setenv("PIXABAY_API_KEY", " env-key ")
    assert pixabay.key(files=()) == "env-key"
    monkeypatch.delenv("PIXABAY_API_KEY")
    f = tmp_path / ".local.env"
    f.write_text('PIXABAY_API_KEY="file-key"\n', encoding="utf-8")
    assert pixabay.key(files=(f,)) == "file-key"


def test_describe_credits_pexels_and_pixabay_separately():
    idx = {"111": {"user": "Pex A"}, pixabay.cat_id(5): {"user": "Pix B", "src": "pixabay"}}
    lines = describe.broll_credit({"111", pixabay.cat_id(5)}, idx)
    text = "\n".join(lines)
    assert "Pexels (pexels.com)" in text and "Pex A" in text
    assert "Pixabay (pixabay.com)" in text and "Pix B" in text
    only_pixa = "\n".join(describe.broll_credit({pixabay.cat_id(5)}, idx))
    assert "Pexels" not in only_pixa


def test_broll_lines_pixabay(tmp_path):
    (tmp_path / "broll").mkdir()
    (tmp_path / "broll" / "index.json").write_text(json.dumps({pixabay.cat_id(7): {"src": "pixabay", "user": "x"}}), encoding="utf-8")
    out = describe.broll_lines(tmp_path, [pixabay.cat_id(7)])
    assert len(out) == 1 and "Pixabay" in out[0]
