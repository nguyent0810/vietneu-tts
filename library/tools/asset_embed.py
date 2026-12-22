"""Tìm ảnh theo nghĩa (#984): vector ảnh/câu cho `assets.py embed` và `assets.py find --semantic`.

TẮT MẶC ĐỊNH. Không lệnh nào của kho gọi file này nếu người dùng không gõ `embed` hoặc `--semantic`.
Chỉ dùng thư viện chuẩn ở mức module; torch/transformers/PIL chỉ nạp BÊN TRONG `ClipEmbedder` khi thật sự cần.

Bộ tính vector là một lớp thay được (`Embedder`): test dùng bộ giả cho vector cố định, không nạp model.
Vector lưu NGOÀI git, mỗi dòng một ảnh: `<thư mục>/<tên bộ>.jsonl` = {"asset_id": ..., "v": [số thực]}.
Thư mục: tham số, hoặc biến `ASSET_EMBED_DIR`, hoặc `output/asset_library/embeddings` dưới gốc repo.

Bật bằng tay (một lần, trên máy lưu trữ hoặc node chạy đêm):
  - cần gói `torch`, `transformers`, `pillow` và trọng số CLIP `clip-vit-base-patch32` đã tải sẵn vào
    `chunks_cache/models/clip-vit-base-patch32/` (cùng chỗ `hf_vibe.py` dùng; công cụ này không tự tải).
  - `python library/tools/assets.py embed --apply`, rồi `assets.py find --semantic "<câu>"`.
CLIP bản này hiểu tiếng Anh tốt hơn tiếng Việt: câu hỏi nên viết tiếng Anh hoặc kèm từ khoá tiếng Anh.
"""
from __future__ import annotations

import json
import math
import os
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = "clip-vit-b32"
CLIP_MODEL_REL = Path("chunks_cache") / "models" / "clip-vit-base-patch32"


class EmbedUnavailable(RuntimeError):
    """Không có gói hoặc model để tính vector (không phải lỗi dữ liệu): người gọi in hướng dẫn rồi thoát mã khác 0."""


class Embedder:
    """Giao diện bộ tính vector. `name` là khoá lưu file (đổi model thì đổi tên, vector cũ không lẫn)."""
    name = "base"

    def embed_images(self, paths: list[Path]) -> list[list[float]]:
        raise NotImplementedError

    def embed_text(self, text: str) -> list[float]:
        raise NotImplementedError


class ClipEmbedder(Embedder):
    """CLIP ViT-B/32 qua transformers, chỉ nạp từ thư mục cục bộ (không gọi mạng)."""
    name = DEFAULT_MODEL

    def __init__(self, root: Path | None = None):
        model_dir = Path(root or REPO_ROOT) / CLIP_MODEL_REL
        if not model_dir.is_dir():   # kiểm trước khi nạp gói nặng
            raise EmbedUnavailable(f"chưa có trọng số CLIP ở {CLIP_MODEL_REL.as_posix()} (tải bằng `hf_vibe.py --fetch-model`)")
        try:
            import torch  # noqa: PLC0415
            from transformers import CLIPModel, CLIPProcessor  # noqa: PLC0415
        except ImportError as exc:
            raise EmbedUnavailable(f"thiếu gói ({exc.name}): cần torch, transformers, pillow") from exc
        self._torch = torch
        self._model = CLIPModel.from_pretrained(str(model_dir), local_files_only=True).eval()
        self._proc = CLIPProcessor.from_pretrained(str(model_dir), local_files_only=True)

    def _norm(self, t) -> list[list[float]]:
        t = t / t.norm(dim=-1, keepdim=True)
        return [[round(float(x), 5) for x in row] for row in t.tolist()]

    def embed_images(self, paths: list[Path]) -> list[list[float]]:
        from PIL import Image  # noqa: PLC0415
        ims = []
        for p in paths:
            with Image.open(p) as im:
                ims.append(im.convert("RGB").copy())
        with self._torch.no_grad():
            feats = self._model.get_image_features(**self._proc(images=ims, return_tensors="pt"))
        return self._norm(feats)

    def embed_text(self, text: str) -> list[float]:
        with self._torch.no_grad():
            feats = self._model.get_text_features(**self._proc(text=[text], return_tensors="pt", padding=True, truncation=True))
        return self._norm(feats)[0]


def get_embedder(name: str = DEFAULT_MODEL, root: Path | None = None) -> Embedder:
    if name != DEFAULT_MODEL:
        raise EmbedUnavailable(f"chưa có bộ tính vector tên {name!r} (hiện chỉ có {DEFAULT_MODEL})")
    return ClipEmbedder(root)


def embed_dir(path: Path | str | None = None, root: Path | None = None) -> Path:
    if path:
        return Path(path)
    env = os.environ.get("ASSET_EMBED_DIR")
    return Path(env) if env else Path(root or REPO_ROOT) / "output" / "asset_library" / "embeddings"


def vectors_file(directory: Path, name: str) -> Path:
    return Path(directory) / f"{name}.jsonl"


def load_vectors(directory: Path, name: str) -> dict[str, list[float]]:
    """asset_id -> vector. Thiếu file hoặc dòng hỏng: bỏ qua (trả dict rỗng nếu chưa có gì)."""
    f = vectors_file(directory, name)
    out: dict[str, list[float]] = {}
    if not f.is_file():
        return out
    with open(f, "r", encoding="utf-8") as fp:
        for line in fp:
            try:
                row = json.loads(line)
                vec = row["v"]
                if row.get("asset_id") and isinstance(vec, list) and vec:
                    out[str(row["asset_id"])] = [float(x) for x in vec]
            except (ValueError, KeyError, TypeError):
                continue
    return out


def save_vectors(directory: Path, name: str, vectors: dict[str, list[float]]) -> Path:
    f = vectors_file(directory, name)
    f.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f.name + ".", suffix=".part", dir=str(f.parent))
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
        for aid in sorted(vectors):
            out.write(json.dumps({"asset_id": aid, "v": vectors[aid]}, ensure_ascii=False) + "\n")
    os.replace(tmp, f)
    return f


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def rank(query_vec: list[float], vectors: dict[str, list[float]], candidates: list[dict], tag_weight: float = 0.05) -> list[dict]:
    """Xếp ứng viên theo độ gần của vector, cộng nhẹ thứ hạng cũ (kết quả tag đứng trước thì hơn một chút).
    Ứng viên không có vector xếp cuối, giữ nguyên thứ tự cũ. Hoà điểm: thứ tự cũ rồi asset_id (tất định)."""
    n = max(len(candidates), 1)
    scored, no_vec = [], []
    for i, rec in enumerate(candidates):
        v = vectors.get(str(rec.get("asset_id")))
        if v is None:
            no_vec.append(rec)
            continue
        scored.append((cosine(query_vec, v) + tag_weight * (1 - i / n), i, str(rec.get("asset_id")), rec))
    scored.sort(key=lambda t: (-t[0], t[1], t[2]))
    out = []
    for score, _i, _aid, rec in scored:
        row = dict(rec)
        row["semantic_score"] = round(score, 4)
        out.append(row)
    return out + no_vec


def embed_missing(items: list[tuple[str, Path]], embedder: Embedder, directory: Path, batch_size: int = 16,
                  limit: int | None = None) -> dict:
    """Tính vector cho (asset_id, file) chưa có vector, ghi sau mỗi lô. -> {"computed", "failed", "had"}."""
    vectors = load_vectors(directory, embedder.name)
    todo = [(a, p) for a, p in items if a not in vectors]
    had = len(items) - len(todo)
    if limit is not None:
        todo = todo[: max(limit, 0)]
    done = failed = 0
    for i in range(0, len(todo), batch_size):
        chunk = todo[i:i + batch_size]
        try:
            vecs = embedder.embed_images([p for _a, p in chunk])
        except Exception:   # noqa: BLE001  một lô hỏng: thử từng ảnh để không mất cả lô
            vecs = []
            for _a, p in chunk:
                try:
                    vecs.append(embedder.embed_images([p])[0])
                except Exception:   # noqa: BLE001
                    vecs.append(None)
        for (aid, _p), v in zip(chunk, vecs):
            if v is None:
                failed += 1
            else:
                vectors[aid] = v
                done += 1
        save_vectors(directory, embedder.name, vectors)
    return {"computed": done, "failed": failed, "had": had}
