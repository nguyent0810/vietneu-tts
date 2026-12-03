"""Lọc "vibe" lúc chọn ứng viên media Long BUD/FS bằng CLIP cục bộ (thiết kế `docs/research/2026-12-04-vibe-filter-tone-unify-
design.md` §3, PR 2). Ra mắt ở chế độ `shadow` (PO 04/12): chấm + ghi + cảnh báo, KHÔNG loại, 3 tập đầu mỗi kênh; enforce chỉ
bằng sửa cấu hình (id vibe mới `mode: enforce`) sau khi hiệu chỉnh (≤ 2 % ảnh tốt bị loại oan, ~200 ảnh có nhãn/kênh).

- Điểm vibe = margin `cos(ảnh, P) − cos(ảnh, N)` (P/N = trung bình chuẩn hoá các câu pos/neg của profile vibe).
- Lệch văn hoá (chỉ profile có `culture`, khởi đầu FS): chỉ xét khi LỜI nhắc đối tượng VÀ ảnh đúng loại đối tượng (§3.4).
- Ảnh Phật (PO 04/12: luôn gentle): `buddha(path)` = margin "tượng/tranh Phật" − "phong cảnh"; CHỈ được THÊM gentle.
- Lọc sáng/trời xanh cho stock (Lead 04/12, không mô hình): `stock_bright(path)` — L trung bình > ~55 hoặc trời xanh ban
  ngày ở 1/3 trên. Loại hay chỉ cảnh báo do `RC.LOOK_STOCK_BRIGHT_REJECT` (None = theo vibe_mode).

Mô hình `openai/clip-vit-base-patch32` (MIT) nạp bằng transformers (đã có trong .venv, không thêm gói), trọng số ghim sha256
trong `chunks_cache/models/clip-vit-base-patch32/`. Tải CHỈ bằng CLI tường minh (đường tự động không bao giờ gọi mạng):

    .venv/bin/python tools/long/look_calibrate.py fetch-model          # (= .venv/bin/python hf_vibe.py --fetch-model)
    .venv/bin/python hf_vibe.py --selftest                             # nạp mô hình + tự kiểm khớp CPU, in thiết bị
    .venv/bin/python hf_vibe.py a.jpg b.mp4 --vibe fs.1                # chấm thử

Luật (như hf_upscale): hàm công khai KHÔNG BAO GIỜ ném. Thiếu torch/transformers/trọng số hoặc lỗi bất kỳ -> lớp vibe bỏ qua
(`verdict` trả `{"v": "skip"}`, coi như đạt) + MỘT dòng cảnh báo to. Bẫy MPS (§0.2): trọng số projection nạp từ safetensors
không liền mạch, `F.linear` trên MPS (torch 2.8) tính sai -> `.contiguous()` mọi tham số TRƯỚC `.to("mps")` + tự kiểm khớp CPU
(cosine ≥ 0,999), không đạt thì chạy CPU. Không được bỏ tự kiểm khi nâng phiên bản torch/transformers.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
def _model_dir(root: Path = ROOT, sub: str = "clip-vit-base-patch32") -> Path:
    """Thư mục trọng số dùng chung: `VIETNEU_MODEL_DIR` nếu đặt; không thì `chunks_cache/models` của repo này nếu đã có mô
    hình; chạy trong git worktree mà chưa có thì lấy của bản checkout CHÍNH (file `.git` của worktree: `gitdir: <chính>/.git/
    worktrees/<tên>`, như stock_image.ENV_FILE) -> worktree không phải tải lại 605 MB."""
    env = os.environ.get("VIETNEU_MODEL_DIR")
    if env:
        return Path(env)
    own = Path(root) / "chunks_cache" / "models"
    if (own / sub).is_dir():
        return own
    try:
        gitdir = (Path(root) / ".git").read_text(encoding="utf-8").strip()
    except OSError:
        return own
    if gitdir.startswith("gitdir:") and "/worktrees/" in gitdir:
        main = Path(gitdir.split(":", 1)[1].strip().split("/worktrees/")[0]).parent / "chunks_cache" / "models"
        if (main / sub).is_dir():
            return main
    return own


MODEL_DIR = _model_dir()
CACHE = ROOT / "chunks_cache" / "vibe"
PROFILES = ROOT / "library" / "look" / "profiles.json"
_REV_SMALL = "3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268"
MODEL = {"tag": "clip-vit-b32-openai", "dir": "clip-vit-base-patch32", "licence": "MIT",
         "base": "https://huggingface.co/openai/clip-vit-base-patch32/resolve/",
         "files": {   # tên: (revision, sha256, bytes)
             "model.safetensors": ("c237dc49a33fc61debc9276459120b7eac67e7ef",
                                   "99d28a652e6ec46629ab7047a0ac82c69b1fe11e0ce672c43af65d3a9a3fc05d", 605157884),
             "config.json": (_REV_SMALL, "b575ef3c36f2a057fa19e221650105052d61cc9c1a972ec15019c6261ec98770", 4186),
             "preprocessor_config.json": (_REV_SMALL, "910e70b3956ac9879ebc90b22fb3bc8a75b6a0677814500101a4c072bd7857bd", 316),
             "tokenizer.json": (_REV_SMALL, "b556ac8c99757ffb677208af34bc8c6721572114111a6e0aaf5fa69ff0b8d842", 2224041),
             "tokenizer_config.json": (_REV_SMALL, "34b7336e4bee12e0a9730eaf5189f582ef3c3eea5027f65730e5717256755aad", 592),
             "vocab.json": (_REV_SMALL, "5047b556ce86ccaf6aa22b3ffccfc52d391ea4accdab9c2f2407da5b742d4363", 862328),
             "merges.txt": (_REV_SMALL, "f526393189112391ce6f9795d4695f704121ce452c3aad1f5335cc41337eba85", 524657),
             "special_tokens_map.json": (_REV_SMALL, "f8c0d6c39aee3f8431078ef6646567b0aba7f2246e9c54b8b99d55c22b707cbf", 389)}}
VIDEO_EXT = (".mp4", ".mov", ".webm", ".m4v", ".ogv", ".mkv")
CLIP_FRACS = (0.2, 0.5, 0.8)
BATCH = 32
SELFTEST_MIN_COS = 0.999
BUDDHA = {"pos": ["a Buddha statue or Buddhist painting"], "vs": ["a landscape"], "margin": 0.05}   # §4.3
SCORER = None      # test: object có embed_images(list[PIL]) -> ndarray[n,d], embed_texts(list[str]) -> ndarray[n,d] (đã chuẩn hoá)
_STATE: dict = {}  # {"model", "proc", "device", "error", "selftest"}
_TEXT: dict = {}   # bộ nhớ trong tiến trình: sha1 -> vector chữ
_PROF: dict = {}


def _warn(msg: str) -> None:
    """Một dòng cảnh báo to, một lần mỗi tiến trình mỗi nội dung."""
    seen = _STATE.setdefault("_warned", set())
    if msg not in seen:
        seen.add(msg)
        print(f"  !! vibe: {msg}", file=sys.stderr, flush=True)


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------- trọng số ----------------
def weights_dir(download: bool = False) -> Path | None:
    """Thư mục trọng số đã kiểm sha256 từng file; thiếu file thì tải CHỈ khi download=True (CLI `fetch-model`). File sai sha
    -> đổi tên `.bad`, None. Đường tự động (`fill`, `prepare`) luôn gọi download=False (không mạng)."""
    d = MODEL_DIR / MODEL["dir"]
    try:
        for name, (rev, sha, size) in MODEL["files"].items():
            p = d / name
            if not p.is_file() and download:
                d.mkdir(parents=True, exist_ok=True)
                part = p.with_name(p.name + ".part")
                url = f"{MODEL['base']}{rev}/{name}"
                print(f"  · tải {name} ({size / 1e6:.1f} MB)", flush=True)
                with urllib.request.urlopen(url, timeout=300) as r, open(part, "wb") as f:
                    while chunk := r.read(1 << 20):
                        f.write(chunk)
                part.replace(p)
            if not p.is_file():
                _STATE.setdefault("error", f"thiếu trọng số {name} (chạy `look_calibrate.py fetch-model`)")
                return None
            key = (str(p), p.stat().st_size, p.stat().st_mtime)
            ok = _STATE.setdefault("weights_ok", {})
            if ok.get(name) == key:
                continue
            if _sha(p) != sha:
                _STATE["error"] = f"sha256 trọng số sai: {name}"
                p.rename(p.with_name(p.name + ".bad"))
                return None
            ok[name] = key
        return d
    except Exception as e:  # noqa: BLE001
        _STATE["error"] = f"trọng số lỗi: {type(e).__name__}: {e}"
        return None


# ---------------- mô hình ----------------
def _features(o):
    """transformers 4.x trả tensor; 5.x trả BaseModelOutputWithPooling (pooler_output đã qua projection)."""
    import torch  # noqa: PLC0415
    return o if torch.is_tensor(o) else o.pooler_output


def _selftest_inputs():
    import numpy as np  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415
    rng = np.random.default_rng(20261204)
    ims = []
    for k in range(4):
        y, x = np.mgrid[0:224, 0:224].astype(np.float32) / 223.0
        base = rng.uniform(0, 255, 3)
        arr = np.stack([base[c] * (x if c == k % 3 else y) + rng.normal(0, 12, (224, 224)) for c in range(3)], -1)
        ims.append(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)))
    return ims, ["a quiet temple at dusk", "a bright office with business people"]


def _encode(model, proc, device, ims=None, texts=None):
    import torch  # noqa: PLC0415
    with torch.no_grad():
        if ims is not None:
            px = proc(images=ims, return_tensors="pt")["pixel_values"].to(device)
            v = _features(model.get_image_features(pixel_values=px))
        else:
            tk = proc(text=texts, return_tensors="pt", padding=True, truncation=True)
            v = _features(model.get_text_features(input_ids=tk["input_ids"].to(device),
                                                  attention_mask=tk["attention_mask"].to(device)))
        v = v.float()
        v = v / v.norm(dim=-1, keepdim=True).clamp_min(1e-8)
    return v.cpu().numpy()


def _model():
    if "model" in _STATE:
        return _STATE["model"]
    _STATE["model"] = None
    try:
        d = weights_dir(download=False)
        if d is None:
            return None
        import numpy as np  # noqa: PLC0415
        import torch  # noqa: PLC0415
        from transformers import CLIPModel, CLIPProcessor  # noqa: PLC0415
        t0 = time.time()
        model = CLIPModel.from_pretrained(str(d), local_files_only=True).eval()
        proc = CLIPProcessor.from_pretrained(str(d), local_files_only=True)
        # Bẫy MPS (thiết kế §0.2): visual_projection/text_projection nạp từ safetensors KHÔNG liền mạch; F.linear trên MPS
        # (torch 2.8) tính sai với trọng số như vậy (cosine ảnh–chữ −0,03 thay vì 0,29). Bắt buộc, TRƯỚC .to(thiết bị).
        for p in model.parameters():
            p.data = p.data.contiguous()
        dev = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
        if os.environ.get("VIETNEU_VIBE_DEVICE"):
            dev = os.environ["VIETNEU_VIBE_DEVICE"]
        st = {"device": "cpu", "min_cos": None}
        if dev != "cpu":
            ims, texts = _selftest_inputs()
            ref_i, ref_t = _encode(model, proc, "cpu", ims=ims), _encode(model, proc, "cpu", texts=texts)
            try:
                model.to(dev)
                got_i, got_t = _encode(model, proc, dev, ims=ims), _encode(model, proc, dev, texts=texts)
                cos = float(min((ref_i * got_i).sum(1).min(), (ref_t * got_t).sum(1).min()))
            except Exception as e:  # noqa: BLE001
                cos, _STATE["error"] = -1.0, f"{dev}: {type(e).__name__}: {e}"
            st = {"device": dev, "min_cos": round(cos, 6)}
            if not np.isfinite(cos) or cos < SELFTEST_MIN_COS:
                model.to("cpu")
                st["device"] = "cpu"
                _STATE["error"] = f"{dev}_mismatch"
                _warn(f"tự kiểm {dev} lệch CPU (cosine {cos:.4f} < {SELFTEST_MIN_COS}) -> chạy CPU")
        _STATE.update(model=model, proc=proc, device=st["device"], selftest=st, load_s=round(time.time() - t0, 2))
    except Exception as e:  # noqa: BLE001  thiếu torch/transformers, file hỏng...
        _STATE["error"] = f"{type(e).__name__}: {e}"
        _STATE["model"] = None
    return _STATE["model"]


def available() -> bool:
    """Lớp vibe dùng được: SCORER (test) hoặc torch + transformers + trọng số đúng sha + nạp + tự kiểm đạt. Không mạng.
    Không được -> False + một dòng cảnh báo to (không ném)."""
    if SCORER is not None:
        return True
    if "available" in _STATE:
        return _STATE["available"]
    ok = False
    try:
        import importlib.util  # noqa: PLC0415
        if importlib.util.find_spec("torch") is None or importlib.util.find_spec("transformers") is None:
            _STATE["error"] = "thiếu torch/transformers"
        else:
            ok = _model() is not None
    except (ImportError, ValueError) as e:
        _STATE["error"] = f"{type(e).__name__}: {e}"
    if not ok:
        _warn(f"lớp vibe BỎ QUA ({_STATE.get('error') or 'không nạp được mô hình'})")
    _STATE["available"] = ok
    return ok


def device() -> str | None:
    return "fake" if SCORER is not None else _STATE.get("device")


# ---------------- nhúng (có cache) ----------------
def _open_image(path: Path):
    from PIL import Image  # noqa: PLC0415
    with Image.open(path) as im:
        im.draft("RGB", (448, 448))
        im = im.convert("RGB")
    im.thumbnail((448, 448))
    return im


def _frames(path: Path, fracs=CLIP_FRACS) -> list:
    import hf_tone  # noqa: PLC0415  (một bộ lấy khung ffmpeg dùng chung; test thay hf_tone.FRAMES)
    return hf_tone._frames(Path(path), fracs)


def _embed_images(ims: list):
    import numpy as np  # noqa: PLC0415
    if SCORER is not None:
        v = np.asarray(SCORER.embed_images(ims), dtype=np.float32)
    else:
        if _model() is None:
            raise RuntimeError(_STATE.get("error") or "mô hình không sẵn sàng")
        v = np.concatenate([_encode(_STATE["model"], _STATE["proc"], _STATE["device"], ims=ims[i:i + BATCH])
                            for i in range(0, len(ims), BATCH)])
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-8)


def _tag() -> str:
    return "fake" if SCORER is not None else MODEL["tag"]


def _vec_path(sha: str) -> Path:
    return CACHE / _tag() / sha[:2] / f"{sha}.npy"


def embed_file(path: Path, *, frames: int = 3):
    """Vector ảnh (đã chuẩn hoá); clip = trung bình chuẩn hoá của khung 20/50/80 %. Cache theo sha256 NỘI DUNG file (đổi
    tên vẫn trúng; đổi câu vibe/ngưỡng không phải mã hoá lại). Lỗi / lớp tắt -> None."""
    try:
        import numpy as np  # noqa: PLC0415
        path = Path(path)
        if not path.is_file() or not available():
            return None
        sha = _sha(path)
        vp = _vec_path(sha)
        if vp.is_file():
            try:
                os.utime(vp)
                return np.load(vp).astype(np.float32)
            except (OSError, ValueError):
                pass
        if path.suffix.lower() in VIDEO_EXT:
            ims = _frames(path, CLIP_FRACS[:frames] if frames < 3 else CLIP_FRACS)
            if not ims:
                return None
            v = _embed_images(ims).mean(0)
        else:
            v = _embed_images([_open_image(path)])[0]
        v16 = (v / max(float(np.linalg.norm(v)), 1e-8)).astype(np.float16)   # lần đầu = lần đọc cache, từng bit
        vp.parent.mkdir(parents=True, exist_ok=True)
        tmp = vp.with_name(vp.stem + ".part.npy")
        np.save(tmp, v16)
        tmp.replace(vp)
        return v16.astype(np.float32)
    except Exception as e:  # noqa: BLE001
        print(f"  ! vibe: nhúng {Path(path).name} lỗi ({type(e).__name__}: {str(e)[:80]})", file=sys.stderr)
        return None


def embed_texts(texts: list[str]):
    """Vector chữ (đã chuẩn hoá), cache theo sha1(tag + câu) trên đĩa + trong tiến trình. Lỗi -> None."""
    try:
        import numpy as np  # noqa: PLC0415
        if not available():
            return None
        keys = [hashlib.sha1(f"{_tag()}|{t}".encode()).hexdigest() for t in texts]
        todo = []
        for k in keys:
            if k in _TEXT:
                continue
            p = CACHE / _tag() / "text" / f"{k}.npy"
            if p.is_file():
                try:
                    _TEXT[k] = np.load(p).astype(np.float32)
                    os.utime(p)   # hf_cleanup dọn theo lần dùng
                    continue
                except (OSError, ValueError):
                    pass
            todo.append(k)
        if todo:
            want = [t for t, k in zip(texts, keys) if k in set(todo)]
            uniq = list(dict.fromkeys(want))
            if SCORER is not None:
                v = np.asarray(SCORER.embed_texts(uniq), dtype=np.float32)
            else:
                if _model() is None:
                    return None
                v = _encode(_STATE["model"], _STATE["proc"], _STATE["device"], texts=uniq)
            v = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-8)
            for t, vec in zip(uniq, v):
                k = hashlib.sha1(f"{_tag()}|{t}".encode()).hexdigest()
                _TEXT[k] = vec.astype(np.float32)
                p = CACHE / _tag() / "text" / f"{k}.npy"
                p.parent.mkdir(parents=True, exist_ok=True)
                np.save(p, vec.astype(np.float32))
        return np.stack([_TEXT[k] for k in keys])
    except Exception as e:  # noqa: BLE001
        print(f"  ! vibe: nhúng chữ lỗi ({type(e).__name__}: {str(e)[:80]})", file=sys.stderr)
        return None


# ---------------- profile ----------------
def _profiles() -> dict:
    key = (str(PROFILES), PROFILES.stat().st_mtime if PROFILES.is_file() else 0)
    if _PROF.get("key") != key:
        _PROF.clear()
        _PROF["key"] = key
        _PROF["data"] = json.loads(PROFILES.read_text(encoding="utf-8")) if PROFILES.is_file() else {}
    return _PROF["data"]


def profile(vibe_id: str) -> dict:
    """Profile vibe; id lạ -> ValueError."""
    prof = (_profiles().get("vibe") or {}).get(str(vibe_id))
    if not isinstance(prof, dict):
        raise ValueError(f"vibe id lạ {vibe_id!r} (có: {', '.join(_profiles().get('vibe') or {})})")
    return prof


def culture_set(set_id: str) -> dict | None:
    s = (_profiles().get("culture") or {}).get(str(set_id))
    return s if isinstance(s, dict) else None


def _centroid(texts: list[str]):
    import numpy as np  # noqa: PLC0415
    v = embed_texts(list(texts))
    if v is None or not len(v):
        return None
    c = v.mean(0)
    return c / max(float(np.linalg.norm(c)), 1e-8)


# ---------------- điểm ----------------
def vibe(path: Path, profile_id: str) -> dict | None:
    """{"s": margin, "pos": cos P, "neg": cos N}; lớp tắt / lỗi -> None."""
    try:
        prof = profile(profile_id)
        v = embed_file(path)
        if v is None:
            return None
        P, N = _centroid(prof.get("pos") or []), _centroid(prof.get("neg") or [])
        if P is None or N is None:
            return None
        cp, cn = float(v @ P), float(v @ N)
        return {"s": round(cp - cn, 4), "pos": round(cp, 4), "neg": round(cn, 4)}
    except Exception as e:  # noqa: BLE001
        print(f"  ! vibe: chấm {Path(path).name} lỗi ({type(e).__name__}: {str(e)[:80]})", file=sys.stderr)
        return None


def beat(path: Path, text_en: str) -> float | None:
    """Cosine ảnh–chữ EN của beat (chỉ ghi log hiệu chỉnh; `beat_floor` mặc định null)."""
    try:
        if not text_en:
            return None
        v, t = embed_file(path), embed_texts([text_en])
        return None if v is None or t is None else round(float(v @ t[0]), 4)
    except Exception:  # noqa: BLE001
        return None


def buddha(path: Path) -> float | None:
    """margin cos(ảnh, "tượng/tranh Phật") − max cos(ảnh, "phong cảnh") (§4.3). Lớp tắt -> None."""
    try:
        v = embed_file(path)
        if v is None:
            return None
        P, V = embed_texts(BUDDHA["pos"]), embed_texts(BUDDHA["vs"])
        if P is None or V is None:
            return None
        return round(float((P @ v).max() - (V @ v).max()), 4)
    except Exception:  # noqa: BLE001
        return None


def is_buddha(path: Path) -> bool:
    """CLIP nhận ảnh Phật (margin ≥ BUDDHA["margin"]). Chỉ dùng để THÊM gentle, không bao giờ bỏ."""
    m = buddha(path)
    return m is not None and m >= float(BUDDHA["margin"])


def culture(path: Path, text_vi: str, set_ids: list[str]) -> dict | None:
    """Lệch văn hoá (§3.4). -> {"v": pass|warn|reject, "set", "o", "p_o", "p_e"} của bộ nặng nhất; không bộ nào xét -> None."""
    try:
        import numpy as np  # noqa: PLC0415
        import unicodedata  # noqa: PLC0415
        text = unicodedata.normalize("NFC", str(text_vi or "")).lower()   # `when` viết CÓ dấu: "chùa" không khớp "chưa"
        v = None
        worst = None
        rank = {"pass": 0, "warn": 1, "reject": 2}
        for sid in set_ids or []:
            cs = culture_set(sid)
            if not cs or not re.search(rf"\b(?:{cs.get('when') or '$^'})\b", text):
                continue
            if v is None:
                v = embed_file(path)
                if v is None:
                    return None
            g, gv = embed_texts(cs.get("gate") or []), embed_texts(cs.get("gate_vs") or [])
            if g is None or gv is None:
                return None
            if float((g @ v).max() - (gv @ v).max()) < float(cs.get("gate_margin", 0.03)):
                continue
            labels = [("expect", "expect", cs.get("expect") or [])]
            labels += [("hard", k, t) for k, t in (cs.get("hard") or {}).items()]
            labels += [("soft", k, t) for k, t in (cs.get("soft") or {}).items()]
            sims = []
            for _, _, texts in labels:
                e = embed_texts(list(texts))
                sims.append(float((e @ v).max()) if e is not None and len(e) else -1.0)
            z = np.exp(100.0 * (np.asarray(sims) - max(sims)))
            prob = z / z.sum()
            p_e = float(prob[0])
            j = int(np.argmax(prob[1:])) + 1 if len(prob) > 1 else 0
            kind, name, _ = labels[j]
            p_o = float(prob[j]) if j else 0.0
            if kind == "hard" and p_o >= float(cs.get("reject_p", 0.6)) and p_o - p_e >= float(cs.get("reject_gap", 0.35)):
                vv = "reject"
            elif j and p_o - p_e >= float(cs.get("warn_gap", 0.10)):
                vv = "warn"
            else:
                vv = "pass"
            res = {"v": vv, "set": sid, "o": name, "p_o": round(p_o, 3), "p_e": round(p_e, 3)}
            if worst is None or rank[vv] > rank[worst["v"]]:
                worst = res
        return worst
    except Exception as e:  # noqa: BLE001
        print(f"  ! vibe: văn hoá {Path(path).name} lỗi ({type(e).__name__}: {str(e)[:80]})", file=sys.stderr)
        return None


def verdict(path: Path, *, profile_id: str, text_vi: str = "", text_en: str = "", opening: bool = False,
            mode: str | None = None, curated: bool = False) -> dict:
    """Xem `_verdict`. Bọc toàn bộ: lỗi bất kỳ (profile hỏng, ngưỡng null...) -> {"v": "skip"} (luật module: không ném)."""
    try:
        return _verdict(path, profile_id=profile_id, text_vi=text_vi, text_en=text_en, opening=opening, mode=mode,
                        curated=curated)
    except Exception as e:  # noqa: BLE001
        print(f"  ! vibe: phán quyết {Path(path).name} lỗi ({type(e).__name__}: {str(e)[:80]})", file=sys.stderr)
        return {"v": "skip", "why": f"{type(e).__name__}: {str(e)[:60]}"}


def _verdict(path: Path, *, profile_id: str, text_vi: str = "", text_en: str = "", opening: bool = False,
             mode: str | None = None, curated: bool = False) -> dict:
    """{"v": pass|warn|reject|skip, "s", "why", "culture", "would"}. `mode` (từ `sl.look.vibe_mode`; None = mode của profile):
    `shadow` hạ reject -> warn (giữ `would: reject` để đo); `curated` (catalog tuyển tay / asset có lock): không bao giờ reject.
    `opening` + `opening_strict`: dải warn thành reject. Lớp tắt / lỗi -> {"v": "skip"} (coi như đạt). Không ném."""
    try:
        prof = profile(profile_id)
    except (ValueError, OSError) as e:
        return {"v": "skip", "why": str(e)[:80]}
    vb = vibe(path, profile_id)
    if vb is None:
        return {"v": "skip", "why": _STATE.get("error") or "vibe tắt"}
    s = vb["s"]
    why = []
    v = "pass"
    rb, wb = prof.get("reject_below"), prof.get("warn_below")
    if rb is not None and s < float(rb):
        v = "reject"; why.append(f"vibe {s:+.3f} < {rb}")
    elif wb is not None and s < float(wb):
        v = "reject" if opening and prof.get("opening_strict") else "warn"
        why.append(f"vibe {s:+.3f} < {prof.get('warn_below')}" + (" (mở bài)" if v == "reject" else ""))
    cul = culture(path, text_vi, prof.get("culture") or []) if prof.get("culture") and text_vi else None
    if cul and cul["v"] != "pass":
        why.append(f"văn hoá {cul['set']}: giống {cul['o']} ({cul['p_o']:.2f} vs {cul['p_e']:.2f})")
        if {"pass": 0, "warn": 1, "reject": 2}[cul["v"]] > {"pass": 0, "warn": 1, "reject": 2}[v]:
            v = cul["v"]
    out = {"v": v, "s": s, "why": "; ".join(why), "culture": cul}
    bs = beat(path, text_en) if text_en else None
    if bs is not None:
        out["beat"] = bs
    mode = mode or prof.get("mode") or "shadow"
    if v == "reject" and (mode != "enforce" or curated):
        out["v"], out["would"] = "warn", "reject"
    return out


# ---------------- lọc sáng / trời xanh cho stock (không mô hình) ----------------
def stock_bright(path: Path, cfg: dict | None = None) -> dict | None:
    """Số đo tất định (numpy): L trung bình (clip: trung vị khung 20/50/80 %) và tỉ lệ điểm "trời xanh ban ngày" ở 1/3 trên
    (b* ≤ sky_b, L ≥ sky_L, |a*| ≤ 20). -> {"L", "sky", "bright", "blue_sky", "bad"}; lỗi -> None."""
    try:
        import numpy as np  # noqa: PLC0415
        import hf_tone  # noqa: PLC0415
        if cfg is None:
            from tools.long import rebalance_config as RC  # noqa: PLC0415
            cfg = RC.LOOK_STOCK_BRIGHT
        path = Path(path)
        if path.suffix.lower() in VIDEO_EXT:
            ims = _frames(path, CLIP_FRACS)
        else:
            ims = [_open_image(path)]
        if not ims:
            return None
        Ls, skies = [], []
        for im in ims:
            t = im.copy()
            t.thumbnail((256, 256))
            lab = hf_tone.rgb_to_lab(np.asarray(t.convert("RGB"), dtype=np.float32))
            Ls.append(float(lab[..., 0].mean()))
            top = lab[: max(1, lab.shape[0] // 3)].reshape(-1, 3)
            sky = (top[:, 2] <= float(cfg["sky_b"])) & (top[:, 0] >= float(cfg["sky_L"])) & (np.abs(top[:, 1]) <= 20)
            skies.append(float(sky.mean()))
        L, sk = float(np.median(Ls)), float(np.median(skies))
        bright, blue = L > float(cfg["L"]), sk >= float(cfg["sky_frac"])
        return {"L": round(L, 1), "sky": round(sk, 3), "bright": bright, "blue_sky": blue, "bad": bright or blue}
    except Exception as e:  # noqa: BLE001
        print(f"  ! vibe: đo sáng {Path(path).name} lỗi ({type(e).__name__}: {str(e)[:80]})", file=sys.stderr)
        return None


_RANK = {"skip": 0, "pass": 0, "warn": 1, "reject": 2}


def stock_verdict(path: Path, *, look: dict, query: str = "", text_vi: str = "", opening: bool = False) -> dict:
    """Ứng viên stock (pexels_long/hf_stockvideo lúc `prepare`): lọc sáng/trời xanh (tất định, chạy cả khi không có torch) +
    vibe CLIP. Lọc sáng loại khi `RC.LOOK_STOCK_BRIGHT_REJECT` True, hoặc None và `look.vibe_mode == "enforce"`; còn lại chỉ
    cảnh báo (`would: reject`). Vibe theo luật `verdict` (shadow không loại). Ghi log hiệu chỉnh. Không ném."""
    try:
        from tools.long import rebalance_config as RC  # noqa: PLC0415
        mode = str(look.get("vibe_mode") or "shadow")
        force = getattr(RC, "LOOK_STOCK_BRIGHT_REJECT", None)
        hard = (mode == "enforce") if force is None else bool(force)
        out: dict = {"v": "pass"}
        br = stock_bright(path)
        if br and br["bad"]:
            why = " + ".join(x for x in (f"quá sáng L {br['L']:.0f} > {RC.LOOK_STOCK_BRIGHT['L']:.0f}" if br["bright"] else "",
                                         f"trời xanh {br['sky']:.0%} 1/3 trên" if br["blue_sky"] else "") if x)
            out = {"v": "reject" if hard else "warn", "why": why}
            if not hard:
                out["would"] = "reject"
        if br:
            out["bright"] = br
        vd = verdict(path, profile_id=str(look.get("vibe")), text_vi=text_vi, text_en=query, mode=mode, opening=opening)
        if vd.get("s") is not None:
            out["s"] = vd["s"]
        if _RANK.get(vd.get("v"), 0) >= 1:
            out["why"] = "; ".join(x for x in (out.get("why"), vd.get("why")) if x)
            if _RANK[vd["v"]] > _RANK[out["v"]]:
                out["v"] = vd["v"]
            if vd.get("would") and out["v"] != "reject":
                out["would"] = vd["would"]
        if vd.get("culture"):
            out["culture"] = vd["culture"]
        log({"kind": "stock", "path": str(path), "q": query, "vibe": look.get("vibe"), "mode": mode,
             "text_vi": str(text_vi or "")[:300], "opening": bool(opening),
             **{k: out.get(k) for k in ("v", "s", "would", "why", "bright") if out.get(k) is not None}})
        return out
    except Exception as e:  # noqa: BLE001
        print(f"  ! vibe: stock {Path(path).name} lỗi ({type(e).__name__}: {str(e)[:80]})", file=sys.stderr)
        return {"v": "skip"}


# ---------------- log hiệu chỉnh ----------------
def log(rec: dict) -> None:
    """Một dòng jsonl vào chunks_cache/vibe/scores.jsonl (look_calibrate đọc). Lỗi -> bỏ qua."""
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        with open(CACHE / "scores.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time()), **rec}, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


def main(argv: list[str] | None = None) -> int:
    import argparse  # noqa: PLC0415
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--fetch-model", action="store_true", help="tải trọng số CLIP (một lần) vào chunks_cache/models")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--vibe", default="fs.1")
    a = ap.parse_args(argv)
    if a.fetch_model:
        d = weights_dir(download=True)
        print(f"trọng số: {d or 'LỖI ' + str(_STATE.get('error'))}")
        if d is None:
            return 1
    if a.selftest or a.fetch_model:
        ok = available()
        print(json.dumps({"available": ok, "device": _STATE.get("device"), "selftest": _STATE.get("selftest"),
                          "load_s": _STATE.get("load_s"), "error": _STATE.get("error")}, ensure_ascii=False))
        if not ok:
            return 1
    for f in a.files:
        print(f, json.dumps(verdict(Path(f), profile_id=a.vibe), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
