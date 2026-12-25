"""Tiến trình đọc: chạy bằng Python của MÔI TRƯỜNG ENGINE (`python -I worker.py`), nạp mô hình một lần rồi đọc nhiều câu.

File này không import gì của repo: `-I` chặn PYTHONPATH để `src/vieneu` cũ không đè lên gói đã ghim.
Vào: mỗi dòng một JSON {"op": ...}. Ra: một dòng JSON; có "bytes" thì theo sau là ngần ấy byte float32.
Hỏng ở đâu trả {"ok": false, "error": ...} ở đó, không đoán, không đọc thay.
"""
import json
import os
import random
import sys
from pathlib import Path

import numpy as np


# Một khung (80 ms) im lặng của bộ mã tiếng. Mô hình bắt chước chỗ bắt đầu của mẫu giọng: mẫu vào thẳng lời (Thái Sơn: 3/4 số câu,
# Thục Đoan: 1/4) thì câu đọc ra mất phụ âm đầu, "Trời" thành "đời". Cho khung im này làm khung đầu thì câu nào cũng vào từ chỗ lặng.
SILENT_FRAME = [482, 194, 670, 241, 909, 406, 417, 626, 171, 334, 923, 273, 870, 689, 272, 49]


def prime_silence(eng) -> None:
    """Khung đầu của mỗi lượt sinh là SILENT_FRAME. `hist` được tạo mới cho từng lượt (kể cả lượt đọc lại của thư viện) nên nhận ra lượt mới nhờ nó."""
    if not hasattr(eng, "_acoustic_frame") or getattr(eng, "n_vq", None) != len(SILENT_FRAME):
        raise RuntimeError("không mồi được khung im lặng: máy đọc không còn `_acoustic_frame` hoặc đổi số lớp mã")
    raw, seen = eng._acoustic_frame, [None]

    def frame(h, temperature, top_k, top_p, repetition_penalty, hist):
        if hist is None:
            raise RuntimeError("không mồi được khung im lặng: máy đọc không còn sổ chống lặp")
        if hist is not seen[0]:
            seen[0] = hist
            return np.array(SILENT_FRAME, dtype=np.int64), False
        return raw(h, temperature, top_k, top_p, repetition_penalty, hist)
    eng._acoustic_frame = frame


class Reader:
    def __init__(self, engine: dict):
        import importlib.metadata as md
        self.versions = {p: md.version(p) for p in engine["packages"]}
        if self.versions != engine["packages"]:
            raise RuntimeError(f"môi trường lệch khoá: có {self.versions}, cần {engine['packages']}")
        for m in engine["models"]:
            ref = Path(os.environ["HF_HOME"]) / "hub" / f"models--{m['repo'].replace('/', '--')}" / "refs" / "main"
            got = ref.read_text(encoding="utf-8").strip() if ref.is_file() else "chưa tải"
            if got != m["commit"]:
                raise RuntimeError(f"mô hình {m['repo']}: đang có {got}, cần {m['commit']}")
        from vieneu import Vieneu
        from vieneu_utils.phonemize_text import PuncNormalizer
        self.readings = engine["readings"]
        self.norm = PuncNormalizer(overrides=self.readings["text_overrides"])
        self.tts = Vieneu(**engine["init"])
        self.set_style(engine["style"])
        prime_silence(self.tts.engine)

    def set_style(self, name: str) -> None:
        """3.9.1 bỏ qua `style` của infer nhưng mô hình vẫn có nhãn: đặt id mặc định của máy đọc. Đây là cửa sau, bản sau có thể
        đổi, nên thiếu chỗ nào là dừng, không đọc bằng phong cách khác mà không ai biết."""
        eng = self.tts.engine
        for attr in ("style_labels", "default_style_id", "_resolve_style_id"):
            if not hasattr(eng, attr):
                raise RuntimeError(f"không đặt được phong cách {name!r}: máy đọc không còn `{attr}`")
        if name not in eng.style_labels:
            raise RuntimeError(f"mô hình không có phong cách {name!r}. Có: {', '.join(sorted(eng.style_labels))}")
        eng.default_style_id = int(eng.style_labels[name])
        if eng._resolve_style_id() != eng.default_style_id:
            raise RuntimeError(f"đã đặt phong cách {name!r} nhưng máy đọc không theo")

    def hello(self) -> dict:
        names = [vid for _label, vid in self.tts.list_preset_voices()]
        return {"versions": self.versions, "sample_rate": int(self.tts.sample_rate),
                "voices": sorted({*names, *getattr(self.tts, "_voice_aliases", {})})}

    def normalize(self, texts: list, punc_norm: bool = True) -> dict:
        return {"texts": list(self.norm.normalize_batch(texts, punc_norm=punc_norm))}

    def infer(self, text: str, voice: str, donor: str | None = None, temperature: float = 0.8, seed: int | None = None):
        ref = dict(self.tts.get_preset_voice(voice))
        if donor:
            ref["codes"] = self.tts.get_preset_voice(donor)["codes"]
        if seed is not None:                                # đường ONNX lấy mẫu bằng np.random
            np.random.seed(seed)
            random.seed(seed)
        a = np.asarray(self.tts.infer(text, voice=ref, temperature=temperature, apply_watermark=False, **self.readings), dtype="<f4")
        if a.ndim != 1 or not a.size or not np.isfinite(a).all():
            raise ValueError(f"mô hình trả tiếng hỏng (dạng {a.shape}) cho câu: {text[:60]}")
        return a


def serve(inp, out, make=Reader) -> None:
    def send(head: dict, body: bytes = b"") -> None:
        out.write(json.dumps(head, ensure_ascii=False).encode("utf-8") + b"\n" + body)
        out.flush()

    reader = None
    for line in inp:
        try:
            req = json.loads(line)
            op = req.pop("op")
            if op == "init":
                reader = make(req["engine"])
                got = reader.hello()
            elif op in ("normalize", "infer") and reader is not None:
                got = getattr(reader, op)(**req)            # tham số lạ -> TypeError, không nuốt
            else:
                raise ValueError(f"lệnh lạ hoặc chưa init: {op}")
        except Exception as exc:  # noqa: BLE001 -- trả lỗi cho bên gọi quyết
            send({"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            continue
        if isinstance(got, np.ndarray):
            body = got.tobytes()
            send({"ok": True, "bytes": len(body)}, body)
        else:
            send({"ok": True, **got})


if __name__ == "__main__":
    real = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)                                           # thư viện in ra stdout thì sang stderr, không phá giao thức
    serve(sys.stdin.buffer, real)
