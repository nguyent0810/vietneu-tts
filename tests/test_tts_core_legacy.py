"""Plan / spec không có engine_id: khoá cache, lệnh gọi, mốc câu giống từng byte so với trước khi có tts_core.

Mốc nằm ở fixtures/tts_core_legacy.json, sinh bằng chính file này chạy trên mã origin/main 2db660cd (trước khi sửa dòng nào):
    python tests/test_tts_core_legacy.py --ghi
Đỏ ở đây nghĩa là bài đang dở phải đọc lại giọng: sửa mã, đừng sinh lại mốc.
"""
import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
GOLD = Path(__file__).with_name("fixtures") / "tts_core_legacy.json"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LINES = ["**Mở đầu**", "Năm 1984, Kinh Dịch / Đạo giáo nói gì?", "Sāriputta hỏi: ngài đi đâu?", "“Hãy đi, vì lợi ích của số đông.”",
         "Án 03 năm, mã 012.", "Hết 5,1% rồi."]
SPECS = {
    "bud_cu": {"voice": "Binh", "engine": "standard", "tempo": 0.86, "pause": 0.4, "pauses": {"2": 1.4}},
    "bud_moi": {"pause_ctx": True, "temperature": 0.8, "text_mode": "production", "voice": "Thục Đoan", "engine": "v3", "style": "doc_truyen", "tempo": 0.961},
    "fs_moi": {"pause_ctx": True, "temperature": 0.8, "text_mode": "speech", "voice": "Thục Đoan", "engine": "v3", "style": "doc_truyen", "tempo": 0.961, "seed": 7},
    "hai_may": {"voice": "Thục Đoan", "engine": "v3", "donor": "Thanh Bình", "level": True,
                "alt": {"voice": "Binh", "engine": "standard", "tempo": 0.88, "lines": [4]}},
    "ke_ta": {"voice": "Thái Sơn", "engine": "v3", "voices": ["ke", "ke", "ta", "ta", "ke", "ke"], "temperature_ta": 0.7, "tempos": {"5": 0.9}},
}


def _tone(text):
    return np.full(int((0.3 + 0.2 * len(text.split())) * 48000), 0.2, dtype="float32")


def collect(tmp: Path) -> dict:
    import hf_batch_render as H
    import hf_voice as V
    import render_engine as R
    import studio

    out = {"cau": {}, "bai": {}, "khuc": {}, "lenh": {}, "short": {}}
    for name, spec in SPECS.items():
        calls = []

        class Fake:
            retries = 0

            def say(self, text, voice, style, engine="v3", temperature=None, donor=None, seed=None):
                calls.append([text, voice, style, engine, temperature, donor, seed])
                return _tone(text), None

        cache = tmp / name
        with mock.patch.multiple(V, CACHE=cache, MODEL_TAG="", Voices=Fake, tempo=lambda a, sr, k: a):
            man = V.synth(LINES, dict(spec), tmp / f"{name}.wav")
        out["cau"][name] = {"file": sorted(p.name for p in cache.glob("*")), "goi": calls, "manifest": man}
        out["bai"][name] = [H.tts_digest(LINES, spec, True), H.tts_digest(LINES, spec, False)]

    for text, voice, mode, sr in (("xin chào.", "Sơn", "standard", 24000), ("<en>g p u</en> mới.", "Thục Đoan", "v3turbo", 48000)):
        out["khuc"][f"{voice}|{mode}"] = R.chunk_cache_fingerprint(text, voice, mode, sr)

    goi = []

    class FakeV:
        def infer(self, chunk, **kw):
            goi.append([chunk, kw])
            return _tone(chunk)

    ses = object.__new__(R.RenderSession)
    ses.v, ses.mode, ses.voice_name, ses.voice, ses.sample_rate = FakeV(), "v3turbo", "Thục Đoan", "giong", 48000
    ses.render_text("Kinh Dịch / Đạo giáo.\nÁn 03 năm của NVIDIA.\n\nHết.", tmp / "s.wav", cache_dir=tmp / "khuc")
    man = json.loads((tmp / "s.json").read_text(encoding="utf-8"))
    man.pop("generated_at")
    out["short"]["render_text"] = {"goi": goi, "manifest": man, "file": sorted(p.name for p in (tmp / "khuc").glob("*"))}

    def run(cmd, **kw):
        out["lenh"]["short"] = [str(x).replace(str(ROOT), "<repo>").replace(str(tmp), "<tmp>") for x in cmd]
        (tmp / "v.json").write_text('{"segments": []}', encoding="utf-8")
        return mock.Mock(stderr="")

    with mock.patch.object(H.subprocess, "run", run):
        H.render_tts(tmp / "v.txt", tmp / "v.wav", [], "Sơn")
    for spec in ({"channel": "fs"}, {"channel": "bud"}, {"channel": "vsd"}, {"channel": "vsd", "voice": "Đoan Trang"}):
        cfg = studio.short_tts_config(spec)
        if spec["channel"] == "vsd":
            cfg.pop("device")                    # tuỳ máy có GPU hay không
        out["short"][json.dumps(spec, ensure_ascii=False)] = cfg
    return json.loads(json.dumps(out, ensure_ascii=False))


def test_khong_co_engine_id_thi_giong_het_truoc(tmp_path):
    pytest.importorskip("sea_g2p")
    gold, got = json.loads(GOLD.read_text(encoding="utf-8")), collect(tmp_path)
    for k in gold:
        assert got[k] == gold[k], k


if __name__ == "__main__" and "--ghi" in sys.argv:
    with tempfile.TemporaryDirectory() as td:
        GOLD.write_text(json.dumps(collect(Path(td)), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
