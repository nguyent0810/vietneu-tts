"""#979: lỗi cố ý cho motion/long/qa_tech.py. Video thử 320x180, ~90 s, 2 khung/giây, ngưỡng THẬT (không rút ngắn).
Đen 30 s, đứng hình 60 s, lặng 10 s phải bị bắt; bản đồ nền tối hợp lệ không được đỏ."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE / "motion" / "long"))
sys.path.insert(0, str(CODE / "scripts"))
import qa_tech as Q  # noqa: E402

FFMPEG, FFPROBE = shutil.which("ffmpeg"), shutil.which("ffprobe")
pytestmark = pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="máy không có ffmpeg/ffprobe")
pytest.importorskip("numpy")
pytest.importorskip("PIL")

MOVE = "testsrc2=s=320x180:r=2"


def _run(cmd):
    r = subprocess.run([FFMPEG, "-v", "error", "-y", *cmd], capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("ffmpeg không dựng được video thử: " + r.stderr[-200:])


def _enc(out):
    return ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "32k", str(out)]


def _still_png(d):
    from PIL import Image
    import random
    rnd = random.Random(3)
    im = Image.new("RGB", (320, 180))
    im.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(320 * 180)])
    im.save(d / "still.png")
    return d / "still.png"


def _map_png(d):
    """Bản đồ nền tối giả: nền gần đen, lưới và đường mảnh sáng, vài vùng đánh dấu. Rộng hơn khung để trôi ngang."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1600, 180), (10, 12, 16))
    dr = ImageDraw.Draw(im)
    for x in range(0, 1600, 80):
        dr.line([(x, 0), (x, 180)], fill=(48, 56, 70), width=1)
    for y in range(0, 180, 60):
        dr.line([(0, y), (1600, y)], fill=(48, 56, 70), width=1)
    for i in range(0, 1600, 200):
        dr.line([(i, 20), (i + 70, 120), (i + 140, 60)], fill=(200, 180, 110), width=1)
        dr.ellipse([i + 60, 110, i + 70, 120], outline=(220, 90, 70), width=1)
    im.save(d / "map.png")
    return d / "map.png"


@pytest.fixture(scope="module")
def vids(tmp_path_factory):
    d = tmp_path_factory.mktemp("qa979f")
    still, mp = _still_png(d), _map_png(d)
    v = {}
    # 1) đen 30 s (30-60) + lặng 10 s (20-30) trên băng tiếng liên tục
    v["black"] = d / "black.mp4"
    _run(["-f", "lavfi", "-i", f"{MOVE}:d=30", "-f", "lavfi", "-i", "color=c=black:s=320x180:r=2:d=30",
          "-f", "lavfi", "-i", f"{MOVE}:d=30,hue=h=120",
          "-f", "lavfi", "-i", "sine=f=440:r=44100:d=20", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=10",
          "-f", "lavfi", "-i", "sine=f=440:r=44100:d=60",
          "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v];[3:a][4:a][5:a]concat=n=3:v=0:a=1[a]",
          "-map", "[v]", "-map", "[a]", *_enc(v["black"])])
    # 2) ảnh đứng 60 s giữa chương (15-75)
    v["freeze"] = d / "freeze.mp4"
    _run(["-f", "lavfi", "-i", f"{MOVE}:d=15", "-loop", "1", "-framerate", "2", "-t", "60", "-i", str(still),
          "-f", "lavfi", "-i", f"{MOVE}:d=15,hue=h=200", "-f", "lavfi", "-i", "sine=f=440:r=44100:d=90",
          "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]", "-map", "[v]", "-map", "3:a", *_enc(v["freeze"])])
    # 3) bản đồ tối hợp lệ 30 s (20-50), camera trôi ngang
    v["map"] = d / "map.mp4"
    _run(["-f", "lavfi", "-i", f"{MOVE}:d=20", "-loop", "1", "-framerate", "2", "-t", "30", "-i", str(mp),
          "-f", "lavfi", "-i", f"{MOVE}:d=40,hue=h=60", "-f", "lavfi", "-i", "sine=f=440:r=44100:d=90",
          "-filter_complex", "[1:v]crop=320:180:x='t*40':y=0[m];[0:v][m][2:v]concat=n=3:v=1:a=0[v]",
          "-map", "[v]", "-map", "3:a", *_enc(v["map"])])
    # 4) nền trống + dòng HUD trên + phụ đề dưới 20 s (30-50): hình không vẽ được nhưng khung vẫn có chữ
    v["hud"] = d / "hud.mp4"
    boxes = ",".join(f"drawbox=x={x}:y=7:w=9:h=8:color=white:t=fill" for x in range(16, 150, 14)) + "," + \
            ",".join(f"drawbox=x={x}:y=156:w=9:h=10:color=white:t=fill" for x in range(50, 270, 14))
    _run(["-f", "lavfi", "-i", f"{MOVE}:d=30", "-f", "lavfi", "-i", f"color=c=0x0c0e12:s=320x180:r=2:d=20,{boxes}",
          "-f", "lavfi", "-i", f"{MOVE}:d=40,hue=h=60", "-f", "lavfi", "-i", "sine=f=440:r=44100:d=90",
          "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]", "-map", "[v]", "-map", "3:a", *_enc(v["hud"])])
    return v


def _scan(video, **kw):
    rep = Q.scan_video(video, kw.pop("topic", None), ffmpeg=FFMPEG, ffprobe=FFPROBE, timeout=120, **kw)
    assert rep["status"] == "ok", rep["error"]
    return rep


def _live(rep, kind=None):
    return [i for i in rep["items"] if not i["excused"] and (kind is None or i["kind"] == kind)]


def _topic(tmp_path, scenes, dur=90.0):
    root = tmp_path / "repo"
    (root / "data" / "long" / "t").mkdir(parents=True)
    (root / "data" / "long" / "t" / "spec.json").write_text(json.dumps({"chapters": ["ch01"]}), encoding="utf-8")
    d = root / "output" / "long" / "t" / "ch01"
    d.mkdir(parents=True)
    (d / "data.js").write_text("window.CASE = " + json.dumps({"dur": dur, "scenes": scenes}) + ";", encoding="utf-8")
    return root


def test_planted_black_30s_is_one_red_event_and_silence_10s_is_caught(vids):
    rep = _scan(vids["black"])
    blacks = [i for i in _live(rep) if i["kind"] == "black"]
    assert len(blacks) == 1 and abs(blacks[0]["start"] - 30) <= 1 and abs(blacks[0]["end"] - 60) <= 1.5
    assert blacks[0]["level"] == "đỏ" and "blank" in blacks[0]["kinds"]      # đen + trống gộp một sự kiện
    assert not [i for i in _live(rep) if i["kind"] == "blank"]
    sil = _live(rep, "silence")
    assert len(sil) == 1 and abs(sil[0]["start"] - 20) <= 1 and 8 <= sil[0]["duration"] <= 12 and sil[0]["level"] == "vàng"


def test_planted_freeze_60s_is_red(vids):
    rep = _scan(vids["freeze"])
    fr = _live(rep, "freeze")
    assert len(fr) == 1 and fr[0]["level"] == "đỏ" and fr[0]["duration"] >= 55 and abs(fr[0]["start"] - 15) <= 3


def test_dark_valid_map_is_not_red_with_or_without_scene_data(vids, tmp_path):
    for topic_root in (None, _topic(tmp_path, [{"type": "broll", "t0": 0, "t1": 20}, {"type": "map", "t0": 20, "t1": 50},
                                              {"type": "broll", "t0": 50, "t1": 90}])):
        rep = _scan(vids["map"], topic="t" if topic_root else None, root=topic_root)
        assert not [i for i in _live(rep) if i["level"] == "đỏ" and i["kind"] in ("black", "blank")], rep["items"]
        dark = [i for i in rep["items"] if i["kind"] in ("black", "blank")]
        assert dark, "mục vẫn phải nằm trong JSON kèm lý do, không bị bỏ"
        assert all(i["level"] == "vàng" and i["level_reason"] and i["measure"] for i in dark)


def test_map_that_fails_to_draw_stays_red_even_on_map_scene(vids, tmp_path):
    root = _topic(tmp_path, [{"type": "broll", "t0": 0, "t1": 30}, {"type": "map", "t0": 30, "t1": 60}, {"type": "broll", "t0": 60, "t1": 90}])
    rep = _scan(vids["black"], topic="t", root=root)
    red = [i for i in _live(rep) if i["kind"] == "black"]
    assert len(red) == 1 and red[0]["level"] == "đỏ" and red[0]["scene_type"] == "map" and "không có hình" in red[0]["level_reason"]


def test_fade_in_at_scene_start_is_yellow_but_same_gap_mid_scene_is_red():
    seg = {"black": [(30.0, 33.0)], "blank": [(30.25, 33.0)], "frame_stats": [(0.0, 0.0, 0.0)] * 400, "fps": 4.0}
    fade = [{"chapter": "c", "index": 0, "type": "myth", "t0": 30.0, "t1": 60.0}]
    mid = [{"chapter": "c", "index": 0, "type": "myth", "t0": 0.0, "t1": 60.0}]
    a, b = Q.make_items(seg, 90.0, fade), Q.make_items(seg, 90.0, mid)
    assert len(a) == 1 and a[0]["level"] == "vàng" and "hiện dần" in a[0]["level_reason"] and a[0]["kinds"] == ["black", "blank"]
    assert len(b) == 1 and b[0]["level"] == "đỏ"
    assert len(a[0]["parts"]) == 2      # cả hai mục gốc còn trong JSON


def test_without_numpy_measure_stays_red():
    items = Q.make_items({"black": [(10.0, 20.0)]}, 99.0, None)
    assert items[0]["level"] == "đỏ" and items[0]["measure"] is None


@pytest.mark.parametrize("ty", ["map", "photo"])
def test_empty_background_with_hud_and_caption_is_red_on_map_and_photo(vids, tmp_path, ty):
    """Hình không vẽ được nhưng dòng HUD trên và phụ đề dưới vẫn hiện (có ở mọi cảnh): đo vùng giữa nên vẫn đỏ."""
    root = _topic(tmp_path, [{"type": "broll", "t0": 0, "t1": 30}, {"type": ty, "t0": 30, "t1": 50}, {"type": "broll", "t0": 50, "t1": 90}])
    rep = _scan(vids["hud"], topic="t", root=root)
    ev = [i for i in _live(rep) if i["kind"] in ("black", "blank")]
    assert len(ev) == 1 and ev[0]["scene_type"] == ty and ev[0]["level"] == "đỏ", rep["items"]
    assert ev[0]["measure"]["edge_frac"] < Q.DRAWN_EDGE
