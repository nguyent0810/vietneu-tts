"""scripts/stier_opening_measure.py: đo mở đầu Short MIM/CK/CL (v5, #763). Chỉ đọc, không mạng."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import stier_opening_measure as M  # noqa: E402

SEGS = [{"start": 0.0, "end": 2.0, "text": "Một hai ba bốn"},
        {"start": 2.5, "end": 5.5, "text": "năm sáu bảy tám chín mười"}]


def test_first_voice_and_silences_in_window():
    assert M.first_voice([]) == 0.0
    assert M.first_voice([(0.0, 0.4)]) == 0.4
    assert M.first_voice([(0.0, None)]) is None
    sil = [(0.0, 0.4), (1.0, 1.5), (2.8, 3.6), (4.0, 4.1)]
    assert M.silences_in_window(sil, 0.4) == 1          # 1.0-1.5 tính; 2.8-3.0 (cắt ở 3 s) = 0.2 s thì không
    assert M.silences_in_window([(0.0, 0.4), (2.5, 3.6)], 0.4) == 1
    assert M.silences_in_window(sil, None) is None


def test_words_and_gaps():
    words, t0 = M.words_in_window(SEGS)
    assert t0 == 0.0 and words == pytest.approx(4 + 6 * 0.5 / 3, abs=0.01)
    assert M.gaps_in_window(SEGS) == 1
    assert M.gaps_in_window(SEGS[:1]) == 0
    assert M.words_in_window([]) == (None, None)


def test_lot_and_channel():
    assert M.lot_of("ck-lab-20261211-1-abc") == "ck-lab-20261211"
    assert M.channel_of("mim-lab-20261211-1-abc") == "MIM"


def _slug(tmp, name, segs=SEGS):
    d = tmp / "stier" / name
    d.mkdir(parents=True)
    (d / "timing.json").write_text(json.dumps({"duration": 6.0, "segments": segs}, ensure_ascii=False), encoding="utf-8")
    return d


def test_measure_without_mp4_and_lab_join(tmp_path):
    d = _slug(tmp_path, "ck-lab-20261211-1-x")
    lab = {"ck-lab-20261211-1-x": {"views_24h": 1200, "verdict": "pass"}}
    r = M.measure_slug(d, lab)
    assert r["first_word_s"] == 0.0 and r["first_voice_s"] is None and r["views_24h"] == 1200
    assert "thiếu final.mp4" in r["note"] and r["verdict"] == "pass"


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg trong PATH")
def test_measure_real_mp4_detects_leading_silence(tmp_path):
    d = _slug(tmp_path, "mim-lab-20261211-1-x")
    # 0,5 s lặng rồi tiếng sin
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-f", "lavfi",
                    "-i", "sine=f=440:r=16000", "-filter_complex", "[0]atrim=0:0.5[a];[1]atrim=0:5.5[b];[a][b]concat=n=2:v=0:a=1",
                    str(d / "final.wav")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=64x112:d=6", "-i", str(d / "final.wav"),
                    "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(d / "final.mp4")], check=True)
    r = M.measure_slug(d, {})
    assert r["first_voice_s"] == pytest.approx(0.5, abs=0.1)
    assert r["silences_3s"] == 0


def test_cli_writes_outputs_and_summary(tmp_path, capsys):
    _slug(tmp_path, "ck-lab-20261211-1-x")
    _slug(tmp_path, "cl-other-1")
    out = tmp_path / "out"
    rc = M.main(["*-lab-2026121*", "--stier-dir", str(tmp_path / "stier"), "--lab", str(tmp_path / "none.jsonl"),
                 "--out-dir", str(out), "--date", "2026-12-15", "--no-ffmpeg"])
    assert rc == 0
    data = json.loads((out / "stier_opening_2026-12-15.json").read_text(encoding="utf-8"))
    assert [r["slug"] for r in data["rows"]] == ["ck-lab-20261211-1-x"]
    assert data["summary"]["all"]["enough"] is False
    assert (out / "stier_opening_2026-12-15.csv").read_text(encoding="utf-8").startswith("slug,")
    assert "chưa đủ mẫu" in (out / "stier_opening_2026-12-15.md").read_text(encoding="utf-8")
