#!/usr/bin/env python3
"""Cài và kiểm môi trường đọc của một bản VieNeu mới (tts_core/engines.json). Không đụng `.venv` của repo.

    .venv/bin/python tools/tts_engine.py cai  vieneu-3.9.1-fp32     # một lần mỗi máy, cần mạng và `uv`; chạy lại được
    .venv/bin/python tools/tts_engine.py kiem vieneu-3.9.1-fp32     # không cần mạng: đúng phiên bản, đúng mô hình, đọc thử một câu
    .venv/bin/python tools/tts_engine.py kiem vieneu-3.9.1-fp32 --cau "Câu muốn nghe." --giong "Thục Đoan" --wav /tmp/thu.wav

Chỗ cài: ~/.vieneu/engines/<môi trường>/{venv,hf}, đổi gốc bằng VIENEU_ENGINES_DIR.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tts_core import client, key  # noqa: E402

LOCKS = ROOT / "tts_core" / "locks"
# Chạy trong venv của engine. Tải theo commit rồi mới ghi refs/main: chạy offline thì thư viện chỉ tra "main" qua file này.
FETCH = """
import json, os, sys
from pathlib import Path
from huggingface_hub import hf_hub_download
for m in json.loads(sys.argv[1]):
    for f in m["files"]:
        print("tải", m["repo"], f, flush=True)
        hf_hub_download(m["repo"], f, revision=m["commit"])
    ref = Path(os.environ["HF_HOME"]) / "hub" / ("models--" + m["repo"].replace("/", "--")) / "refs" / "main"
    ref.parent.mkdir(parents=True, exist_ok=True)
    ref.write_text(m["commit"], encoding="utf-8")
"""


def install_commands(engine_id: str) -> list[list[str]]:
    eng, py = key.engines()[engine_id], client.python_of(engine_id)
    venv = client.env_dir(engine_id) / "venv"
    return [*([] if py.is_file() else [["uv", "venv", "--no-config", "--python", eng["python"], str(venv)]]),
            ["uv", "pip", "install", "--no-config", "--python", str(py), "--require-hashes", "-r", str(LOCKS / f"{eng['env']}.txt")],
            [str(py), "-I", "-X", "utf8", "-c", FETCH, json.dumps(eng["models"])]]


def install(engine_id: str) -> None:
    client.env_dir(engine_id).mkdir(parents=True, exist_ok=True)
    for cmd in install_commands(engine_id):
        subprocess.run(cmd, check=True, env=client.run_env(engine_id, offline=False))


def check(engine_id: str, text: str, voice: str, wav: str | None) -> None:
    t0 = time.perf_counter()
    eng = client.Client(engine_id)
    t1 = time.perf_counter()
    audio = eng.infer(text, eng.get_preset_voice(voice), 0.8, seed=1)
    t2 = time.perf_counter()
    eng.close()
    secs = len(audio) / eng.sample_rate
    print(f"{engine_id}: " + ", ".join(f"{k} {v}" for k, v in eng.versions.items()) + f", {len(eng.voices)} giọng")
    print(f"nạp {t1 - t0:.1f} giây; đọc {t2 - t1:.1f} giây ra {secs:.1f} giây tiếng ({(t2 - t1) / secs:.2f} giây máy cho mỗi giây tiếng)")
    if wav:
        import soundfile as sf
        sf.write(wav, audio, eng.sample_rate)
        print(wav)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("viec", choices=["cai", "kiem"])
    ap.add_argument("engine_id", choices=list(key.engines()))
    ap.add_argument("--cau", default="Bảng năm năm sinh, xem ngay ở đây.")
    ap.add_argument("--giong", default="Thục Đoan")
    ap.add_argument("--wav")
    a = ap.parse_args(argv)
    try:
        if a.viec == "cai":
            install(a.engine_id)
        check(a.engine_id, a.cau, a.giong, a.wav)
    except (client.EngineError, subprocess.CalledProcessError, FileNotFoundError) as exc:
        why = f"lệnh {exc.cmd[0]} lỗi, mã {exc.returncode}" if isinstance(exc, subprocess.CalledProcessError) else exc
        print(f"HỎNG: {why}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
