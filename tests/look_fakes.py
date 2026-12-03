"""Scorer CLIP giả cho test look PR 2 (thiết kế 04/12 §7): không torch, không trọng số, không mạng.

Ảnh: màu trung bình -> nguyên mẫu gần nhất (PROTOS) -> vector 10 chiều. Chữ: từ khoá -> chiều. Đủ để kiểm dấu margin, ngưỡng,
cache, văn hoá (gate / expect / hard / soft) và ảnh Phật."""
from __future__ import annotations

import numpy as np
from PIL import Image

DIMS = ("bias", "warm", "neon", "thai", "viet", "temple", "buddha", "land", "cn", "jp")
PROTOS = {   # màu -> {chiều: trọng số}
    "warm": ((150, 90, 40), {"warm": 1.0}),
    "neon": ((40, 200, 220), {"neon": 1.0}),
    "mid": ((128, 128, 128), {"warm": 0.5, "neon": 0.5}),
    "thai": ((230, 190, 40), {"thai": 0.8, "temple": 0.6}),
    "viet": ((120, 40, 30), {"viet": 0.8, "temple": 0.6}),
    "cn": ((200, 30, 30), {"cn": 0.8, "temple": 0.6}),
    "buddha": ((90, 90, 40), {"buddha": 1.0}),
    "land": ((40, 120, 40), {"land": 1.0}),
}
KEYS = {"warm": "warm", "dusk": "warm", "lamplight": "warm", "neon": "neon", "corporate": "neon", "office": "neon",
        "thai": "thai", "vietnamese": "viet", "temple": "temple", "pagoda": "temple", "shrine": "temple",
        "buddha statue": "buddha", "landscape": "land", "chinese": "cn", "japanese": "jp"}


def color(name: str) -> tuple[int, int, int]:
    return PROTOS[name][0]


def save(path, name: str, size=(48, 27)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color(name)).save(path)
    return path


def _vec(weights: dict) -> np.ndarray:
    v = np.zeros(len(DIMS), np.float32)
    v[0] = 0.05
    for k, w in weights.items():
        v[DIMS.index(k)] += w
    return v / np.linalg.norm(v)


class FakeScorer:
    def __init__(self):
        self.image_calls = 0
        self.text_calls = 0

    def embed_images(self, ims):
        self.image_calls += 1
        out = []
        for im in ims:
            m = np.asarray(im.convert("RGB"), np.float32).reshape(-1, 3).mean(0)
            name = min(PROTOS, key=lambda k: float(np.sum((np.asarray(PROTOS[k][0], np.float32) - m) ** 2)))
            out.append(_vec(PROTOS[name][1]))
        return np.stack(out)

    def embed_texts(self, texts):
        self.text_calls += 1
        out = []
        for t in texts:
            low = t.lower()
            out.append(_vec({d: 1.0 for k, d in KEYS.items() if k in low}))
        return np.stack(out)


PROFILES = {
    "tone": {},
    "vibe": {
        "t.1": {"mode": "shadow", "pos": ["warm dusk"], "neg": ["neon office"], "reject_below": -0.3, "warn_below": 0.1,
                "opening_strict": True, "culture": ["worship_vn"]},
        "t.enf": {"mode": "enforce", "pos": ["warm dusk"], "neg": ["neon office"], "reject_below": -0.3, "warn_below": 0.1,
                  "opening_strict": True, "culture": []},
    },
    "culture": {
        "worship_vn": {"when": "chùa|đình làng", "gate": ["a temple"], "gate_vs": ["a landscape", "an object"],
                       "expect": ["a Vietnamese pagoda"], "hard": {"th": ["a Thai temple"]}, "soft": {"cn": ["a Chinese temple"]},
                       "gate_margin": 0.03, "reject_p": 0.6, "reject_gap": 0.35, "warn_gap": 0.1},
    },
}
