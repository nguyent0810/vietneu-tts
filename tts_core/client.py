"""Gọi tiến trình đọc của một engine mới. Một tiến trình cho mỗi engine_id, sống tới khi chương trình gọi kết thúc.

Hỏng thì ném EngineError kèm lý do. Không nơi nào ở đây lùi về bản cũ: bài lẫn hai bản tệ hơn bài dừng lại.
"""
from __future__ import annotations

import atexit
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import numpy as np

from . import key
from .text import before_tts, readings

WORKER = Path(__file__).with_name("worker.py")
INIT_TIMEOUT_S = 900                          # nạp mô hình lần đầu trên máy chậm
CALL_TIMEOUT_S = 900                          # một câu


class EngineError(RuntimeError):
    pass


def env_dir(engine_id: str) -> Path:
    """Chỗ cài của engine: <gốc>/<env>/venv và <gốc>/<env>/hf. Ngoài repo để mọi worktree dùng chung."""
    base = os.environ.get("VIENEU_ENGINES_DIR") or Path.home() / ".vieneu" / "engines"
    return Path(base) / key.engines()[engine_id]["env"]


def python_of(engine_id: str) -> Path:
    return env_dir(engine_id) / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run_env(engine_id: str, offline: bool = True) -> dict[str, str]:
    """HF_HOME riêng: thư viện HF đời mới cất file ở kho chung, onnxruntime cũ của .venv không mở được nên hai bên không dùng chung cache."""
    drop = ("HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE", "HF_XET_CACHE", "HF_ENDPOINT")
    env = {k: v for k, v in os.environ.items() if k not in drop and not k.startswith("PYTHON")}
    env["HF_HOME"] = str(env_dir(engine_id) / "hf")
    env["HF_HUB_OFFLINE"] = env["TRANSFORMERS_OFFLINE"] = "1" if offline else "0"
    return env


class Client:
    """Giả dạng đối tượng Vieneu đủ cho hf_voice và render_engine: sample_rate, get_preset_voice, infer, normalize_batch."""
    remote = True

    def __init__(self, engine_id: str, cmd: list[str] | None = None):
        self.engine_id = engine_id
        self._lock = threading.Lock()
        if cmd is None:
            if not python_of(engine_id).is_file():
                raise EngineError(f"chưa cài {engine_id}: chạy `.venv/bin/python tools/tts_engine.py cai {engine_id}`")
            cmd = [str(python_of(engine_id)), "-I", str(WORKER)]
        self._err = tempfile.TemporaryFile()
        self._p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._err, env=run_env(engine_id))
        atexit.register(self.close)
        try:
            hello = self._call("init", INIT_TIMEOUT_S, engine={**key.engines()[engine_id], "readings": readings()})
        except EngineError:
            self.close()
            raise
        self.sample_rate, self.voices, self.versions = hello["sample_rate"], hello["voices"], hello["versions"]

    def _died(self, op: str, timed_out: bool, limit: float) -> EngineError:
        rc = self._p.wait()
        self._err.seek(0, os.SEEK_END)
        self._err.seek(max(0, self._err.tell() - 600))
        tail = " ".join(self._err.read().decode("utf-8", "replace").split())
        why = f"quá {limit:.0f} giây" if timed_out else f"tắt giữa chừng, mã {rc}"
        return EngineError(f"{self.engine_id} [{op}] {why}. {tail[-300:]}")

    def _call(self, op: str, limit: float = CALL_TIMEOUT_S, **args):
        with self._lock:
            late = threading.Event()
            timer = threading.Timer(limit, lambda: (late.set(), self._p.kill()))
            timer.daemon = True
            timer.start()
            try:
                self._p.stdin.write(json.dumps({"op": op, **args}, ensure_ascii=False).encode("utf-8") + b"\n")
                self._p.stdin.flush()
                line = self._p.stdout.readline()
                head = json.loads(line) if line.endswith(b"\n") else None
                body = self._p.stdout.read(head["bytes"]) if head and head.get("bytes") else b""
                if head is None or len(body) != head.get("bytes", 0):
                    self._p.kill()
                    raise self._died(op, late.is_set(), limit)
            except OSError:                                  # ống đã đứt: tiến trình chết từ trước
                self._p.kill()
                raise self._died(op, late.is_set(), limit) from None
            finally:
                timer.cancel()
        if not head["ok"]:
            raise EngineError(f"{self.engine_id} [{op}] {head['error']}")
        return np.frombuffer(body, dtype="<f4").astype("float32") if "bytes" in head else head

    def normalize_batch(self, texts: list[str], punc_norm: bool = True) -> list[str]:
        """Chuẩn hoá bằng đúng bộ của engine này: bộ cũ đọc "năm năm sinh" mất một chữ "năm"."""
        return self._call("normalize", texts=[before_tts(t) for t in texts], punc_norm=punc_norm)["texts"]

    def get_preset_voice(self, name: str) -> dict:
        """Chỉ mang tên: giọng nằm bên tiến trình đọc. `codes` để hf_voice.mix_donor thay được bằng tên giọng khác."""
        if name not in self.voices:
            raise EngineError(f"giọng có: {', '.join(self.voices)}. {self.engine_id} không có giọng {name!r}")
        return {"voice": name, "codes": name}

    def infer(self, text: str, voice: dict, temperature: float, seed: int | None = None, style: str | None = None,
              skip_normalize: bool = True) -> np.ndarray:
        """`style`: 3.9.1 bỏ qua, phong cách đi theo engine_id (`style` trong engines.json). `skip_normalize`: v3 luôn chuẩn hoá lại, lần hai không đổi lời.
        Cả hai chỉ nhận cho khớp cách gọi bản cũ, không gửi đi."""
        donor = voice["codes"] if voice["codes"] != voice["voice"] else None
        return self._call("infer", text=before_tts(text), voice=voice["voice"], donor=donor, temperature=float(temperature),
                          seed=None if seed is None else int(seed))

    def close(self) -> None:
        if self._p.poll() is None:
            self._p.stdin.close()                           # hết đầu vào là tiến trình tự thoát
            try:
                self._p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self._p.kill()
                self._p.wait()


_open: dict[str, Client] = {}


def get(engine_id: str) -> Client:
    if engine_id not in _open:
        print(f"[tts] nạp {engine_id}", file=sys.stderr, flush=True)
        _open[engine_id] = Client(engine_id)
    return _open[engine_id]
