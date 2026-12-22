"""Ảnh cho Short VSD tự động: kho (library) -> Wikimedia Commons -> Cloudflare Workers AI (FLUX), theo thứ tự.

Mỗi ảnh lấy về đều qua cổng tất định: đủ lớn, không quá tối, cắt dải đen viền (letterbox/pillarbox) và loại nếu sau
cắt còn quá ít hình. Ảnh AI còn qua lượt soát agy (không chữ, không đồ hiện đại, người Việt/Đông Á cổ) ở loop.

Cloudflare: khoá đọc từ file env trên máy (mặc định ~/.config/vsd/cf_ai.env: CF_ACCOUNT_ID, CF_AI_TOKEN), không bao giờ
in. Sổ neuron theo ngày UTC ở <state_dir>/cf_usage.json; chạm VSD_CF_DAILY_NEURONS thì dừng làn AI tới 00:00 UTC.
"""
from __future__ import annotations

import base64
import io
import json
import re
import shutil
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .config import ROOT, Config, read_env_file

MIN_SHORT_SIDE = 640
MIN_LUMA = 50            # = studio.MIN_IMG_LUMA
BAR_LUMA = 18            # hàng/cột trung bình dưới mức này coi là dải đen
BAR_MIN_FRAC = 0.03      # dải < 3% cạnh thì bỏ qua
KEEP_MIN_FRAC = 0.55     # sau cắt dải đen phải còn >= 55% diện tích

AI_STYLE = ("historical illustration of Vietnam before 1858, Vietnamese and East Asian people in period clothing, "
            "natural light, painterly realism, single scene, vertical composition. "
            "No text, no letters, no writing, no watermark, no logo, no modern objects, no electric lights, "
            "no buildings with glass, no picture frames, no tattoos, no markings on skin, no collage, no split panels.")


class MediaError(RuntimeError):
    """Ảnh không đạt / không lấy được (lỗi nội dung của nguồn đó, thử nguồn kế)."""


class CFQuota(MediaError):
    """Hết hạn mức Cloudflare (sổ ngày hoặc 429): làn AI nghỉ tới ngày UTC sau, đề được hoãn chứ không failed."""


class CFUnavailable(MediaError):
    """Thiếu khoá / lỗi mạng Cloudflare: hoãn."""


# ---------------------------------------------------------------- cổng ảnh
def black_bars(im) -> tuple[int, int, int, int]:
    """(left, top, right, bottom) số px dải đen ở mỗi cạnh (0 nếu dưới BAR_MIN_FRAC)."""
    g = im.convert("L")
    w, h = g.size
    px = g.load()
    step_x, step_y = max(1, w // 200), max(1, h // 200)

    def row_dark(y):
        vals = [px[x, y] for x in range(0, w, step_x)]
        return sum(vals) / len(vals) < BAR_LUMA

    def col_dark(x):
        vals = [px[x, y] for y in range(0, h, step_y)]
        return sum(vals) / len(vals) < BAR_LUMA

    def run(n, dark, rev=False):
        k = 0
        rng = range(n - 1, -1, -1) if rev else range(n)
        for i in rng:
            if not dark(i):
                break
            k += 1
        return k

    top, bottom = run(h, row_dark), run(h, row_dark, rev=True)
    left, right = run(w, col_dark), run(w, col_dark, rev=True)
    fix = lambda v, n: v if v >= n * BAR_MIN_FRAC else 0  # noqa: E731
    return fix(left, w), fix(top, h), fix(right, w), fix(bottom, h)


def qa_image(path: Path, hook: bool = False) -> dict:
    """Cổng ảnh; cắt dải đen tại chỗ. Trả {w,h,luma,cropped}. Ném MediaError nếu không đạt."""
    from PIL import Image, ImageStat
    try:
        im = Image.open(path)
        im.load()
    except Exception as exc:  # noqa: BLE001
        raise MediaError(f"{path.name}: không mở được ảnh ({type(exc).__name__})") from exc
    im = im.convert("RGB")
    l, t, r, b = black_bars(im)
    w, h = im.size
    cropped = False
    if l or t or r or b:
        box = (l, t, w - r, h - b)
        cw, ch = box[2] - box[0], box[3] - box[1]
        if cw <= 0 or ch <= 0 or cw * ch < KEEP_MIN_FRAC * w * h:   # ảnh toàn đen: cw, ch âm
            raise MediaError(f"{path.name}: dải đen chiếm quá nhiều ({l},{t},{r},{b} px)")
        im = im.crop(box)
        im.save(path, quality=92)
        cropped = True
        w, h = im.size
    if min(w, h) < MIN_SHORT_SIDE:
        raise MediaError(f"{path.name}: ảnh nhỏ {w}x{h} (cạnh ngắn < {MIN_SHORT_SIDE})")
    luma = ImageStat.Stat(im.convert("L")).mean[0]
    if luma < MIN_LUMA and hook:
        raise MediaError(f"{path.name}: ảnh khung 0 quá tối (độ sáng {luma:.0f} < {MIN_LUMA})")
    return {"w": w, "h": h, "luma": round(luma, 1), "cropped": cropped}


# ---------------------------------------------------------------- sổ Cloudflare
def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def cf_usage(cfg: Config) -> dict:
    p = cfg.state_dir / "cf_usage.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        data = {}
    return data


def cf_used_today(cfg: Config) -> int:
    return int(cf_usage(cfg).get(_today(), {}).get("neurons", 0))


def _cf_record(cfg: Config, neurons: int, ok: bool, note: str = "", kind: str = "images") -> None:
    """kind: images (vẽ ảnh) | llm (cf_llm soát lời) -- cùng một trần neuron/ngày."""
    p = cfg.state_dir / "cf_usage.json"
    data = cf_usage(cfg)
    day = data.setdefault(_today(), {"neurons": 0, "images": 0, "errors": 0})
    if ok:
        day["neurons"] += neurons
        day[kind] = day.get(kind, 0) + 1
    else:
        day["errors"] += 1
        if note == "quota":
            day["exhausted"] = True
    for k in sorted(data)[:-30]:          # giữ 30 ngày
        data.pop(k)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # không chép header Authorization sang máy khác
        return None


def cf_has_budget(cfg: Config, neurons: int | None = None) -> bool:
    """Còn đủ neuron hôm nay cho thêm một ảnh (hoặc `neurons` cho một lượt cf_llm) -- cùng phép đo cf_generate dùng để chặn."""
    day = cf_usage(cfg).get(_today(), {})
    need = cfg.cf_neurons_per_image if neurons is None else neurons
    return not day.get("exhausted") and int(day.get("neurons", 0)) + need <= cfg.cf_daily_neurons


def cf_generate(cfg: Config, prompt: str, dst: Path, opener=None) -> Path:
    """Vẽ một ảnh dọc 1088x1920. Ném CFQuota / CFUnavailable / MediaError."""
    day = cf_usage(cfg).get(_today(), {})
    if not cf_has_budget(cfg):
        raise CFQuota(f"đã dùng {day.get('neurons', 0)}/{cfg.cf_daily_neurons} neuron hôm nay")
    env = read_env_file(cfg.cf_env_file)
    acct, token = env.get("CF_ACCOUNT_ID", ""), env.get("CF_AI_TOKEN", "")
    if not (acct and token):
        raise CFUnavailable(f"thiếu CF_ACCOUNT_ID/CF_AI_TOKEN trong {cfg.cf_env_file}")
    if not re.fullmatch(r"[0-9a-f]{32}", acct) or not cfg.cf_model.startswith("@cf/"):
        raise CFUnavailable("CF_ACCOUNT_ID hoặc VSD_CF_MODEL sai dạng")
    url = f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/{cfg.cf_model}"
    boundary = uuid.uuid4().hex
    fields = {"prompt": f"{prompt.strip()}. {AI_STYLE}", "width": "1088", "height": "1920"}
    body = b"".join(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
                    for k, v in fields.items()) + f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Authorization": f"Bearer {token}", "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": "vietneu-vsd-autoloop"})
    opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)
    try:
        with opener.open(req, timeout=120) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 429 or exc.code == 402:
            try:
                why = exc.read(500).decode("utf-8", "replace")
            except (OSError, ValueError):
                why = ""
            # 429 vì gọi dồn thì chỉ hỏng lượt này; không đọc được lý do thì coi là hết ngày như cũ.
            burst = exc.code == 429 and why.strip() and not re.search(r"neuron|daily|allocation|quota", why, re.I)
            _cf_record(cfg, 0, False, "" if burst else "quota")
            raise (CFUnavailable if burst else CFQuota)(f"Cloudflare HTTP {exc.code}: {why[:120]}") from exc
        _cf_record(cfg, 0, False)
        if exc.code in (401, 403):
            raise CFUnavailable(f"Cloudflare HTTP {exc.code} (khoá sai/hết quyền)") from exc
        raise CFUnavailable(f"Cloudflare HTTP {exc.code}") from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        _cf_record(cfg, 0, False)
        raise CFUnavailable(f"Cloudflare lỗi mạng: {type(exc).__name__}") from exc
    img = (payload.get("result") or {}).get("image") if isinstance(payload, dict) else None
    if not img:
        _cf_record(cfg, 0, False)
        errs = json.dumps((payload or {}).get("errors") or [])[:200] if isinstance(payload, dict) else ""
        if re.search(r"neuron|quota|limit", errs, re.I):
            _cf_record(cfg, 0, False, "quota")
            raise CFQuota("Cloudflare báo hết neuron")
        raise MediaError(f"Cloudflare không trả ảnh {errs}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    from PIL import Image
    Image.open(io.BytesIO(base64.b64decode(img))).convert("RGB").save(dst, quality=92)
    _cf_record(cfg, cfg.cf_neurons_per_image, True)
    return dst


# ---------------------------------------------------------------- các nguồn
def from_library(tag: str) -> tuple[Path, str] | None:
    """Kho tài sản kênh vsd (rồi bộ chung). Trả (đường dẫn, ghi công) hoặc None."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    try:
        from library.tools import assets
        recs = assets.find_assets(pham_vi="vsd", tag=tag, kind="img", top=3)
    except Exception:  # noqa: BLE001  kho hỏng/thiếu -> nguồn kế
        return None
    for r in recs:
        p = Path(r.get("path") or r.get("file") or "")
        p = p if p.is_absolute() else ROOT / p
        if p.is_file():
            lic = r.get("license") or {}
            credit = r.get("credit") or (lic.get("credit") if isinstance(lic, dict) else "") or ""
            return p, str(credit)
    return None


def from_commons(file: str) -> tuple[Path, str]:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import hf_commons
    try:
        path, credit = hf_commons.fetch(file, allow_by=True)
    except Exception as exc:  # noqa: BLE001
        raise MediaError(f"Commons {file}: {type(exc).__name__}: {str(exc)[:160]}") from exc
    return Path(path), str(credit)


def paper_texture(dst: Path, seed: str) -> dict:
    """Nền giấy dó dựng tất định (không chữ, không hình người/tôn giáo) cho khung 0 khi KHÔNG còn ảnh nào: cổng 3 giây
    đầu của studio chặn cảnh mở chữ trần, nên thẻ mở cần một nền ảnh. Chữ khung 0 vẫn là hook_words đã soát."""
    import hashlib
    import random
    from PIL import Image, ImageFilter
    rnd = random.Random(int(hashlib.sha1(seed.encode()).hexdigest()[:8], 16))
    w, h = 1088, 1920
    small = Image.new("RGB", (w // 8, h // 8))
    px = small.load()
    base = (196 + rnd.randint(-8, 8), 172 + rnd.randint(-8, 8), 128 + rnd.randint(-8, 8))
    for y in range(h // 8):
        for x in range(w // 8):
            d = rnd.randint(-14, 14) - int(18 * abs(y / (h / 8) - 0.5))
            px[x, y] = tuple(max(0, min(255, c + d)) for c in base)
    im = small.resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(3))
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, quality=90)
    try:
        rel = str(dst.relative_to(ROOT))
    except ValueError:
        rel = str(dst)
    return {"path": rel, "abs": str(dst), "credit": "", "ai": False, "source": "texture", "qa": qa_image(dst, hook=True)}


class NoImage(MediaError):
    """Không nguồn ảnh nào đạt: cảnh rơi xuống dựng bằng HyperFrames không cần ảnh (spec.fallback_scene)."""


def commons_search(query: str, limit: int = 6, log=None) -> list[str]:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import hf_commons
    try:
        rows = hf_commons.search(query, limit=limit * 3, allow_by=True)
    except Exception as exc:  # noqa: BLE001  mạng/Commons lỗi -> nguồn kế
        if log:
            log("media", None, "commons_error", f"{query}: {type(exc).__name__}: {exc}"[:300])
        return []
    rows = [r for r in rows if (r.get("w") or 0) >= MIN_SHORT_SIDE and (r.get("h") or 0) >= MIN_SHORT_SIDE]
    return [r["file"] for r in rows[:limit]]


class Resolver:
    """Chuỗi nguồn cho một hình (PO 16/12): kho -> Commons (file chỉ định, rồi tìm theo commons_query) -> Cloudflare khi
    còn neuron -> NoImage (cảnh dựng HyperFrames). Hết neuron / thiếu khoá Cloudflare KHÔNG làm hoãn đề.
    Các hàm nguồn tiêm được (test giả lập không gọi mạng)."""

    def __init__(self, cfg: Config, topic_id: str, library=from_library, commons=from_commons, cloudflare=cf_generate,
                 search=commons_search, log=None):
        self.cfg, self.dir = cfg, cfg.img_dir / topic_id
        self.library, self.commons, self.cloudflare, self.search = library, commons, cloudflare, search
        self.log = log or (lambda *a, **k: None)
        if search is commons_search:       # Commons báo bận phải thấy được trong log, đừng trông như "không có ảnh"
            self.search = lambda q: commons_search(q, log=self.log)
        self.tried: dict[str, set] = {}

    def get(self, key: str, spec: dict, hook: bool = False, skip: tuple = ()) -> dict:
        """{path, abs, credit, ai, source, qa}. skip: nguồn đã bị soát ảnh loại cho key này ("library", "commons:<file>",
        "ai"). Ném NoImage khi không còn nguồn đạt."""
        self.dir.mkdir(parents=True, exist_ok=True)
        dst = self.dir / f"{key}.jpg"
        problems = []
        if spec.get("library_tag") and "library" not in skip:
            hit = self.library(spec["library_tag"])
            if hit:
                try:
                    shutil.copyfile(hit[0], dst)
                    return self._done(dst, hit[1], "library", hook)
                except MediaError as exc:
                    problems.append(str(exc))
        files = [spec["commons"]] if spec.get("commons") else []
        if self.cfg.commons_search and spec.get("commons_query"):
            files += [f for f in self.search(spec["commons_query"]) if f not in files]
        for f in files:
            if f"commons:{f}" in skip:
                continue
            try:
                src, credit = self.commons(f)
                shutil.copyfile(src, dst)
                got = self._done(dst, credit, "commons" if f == spec.get("commons") else "commons_search", hook)
                got["file"] = f
                return got
            except MediaError as exc:
                problems.append(str(exc))
        if spec.get("draw") and "ai" not in skip:
            for _ in range(2):                    # vẽ tối đa 2 bản nếu bản đầu trượt cổng tất định
                try:
                    self.cloudflare(self.cfg, spec["draw"], dst)
                    return self._done(dst, "", "ai", hook)
                except (CFQuota, CFUnavailable) as exc:
                    problems.append(f"Cloudflare: {exc}")
                    self.log("media", None, "cloudflare_skip", f"{key}: {exc}"[:300])
                    break
                except MediaError as exc:
                    problems.append(str(exc))
        raise NoImage(f"hình {key}: không nguồn ảnh nào đạt ({'; '.join(problems) or 'không có nguồn'})")

    def _done(self, dst: Path, credit: str, source: str, hook: bool) -> dict:
        qa = qa_image(dst, hook=hook)
        try:
            rel = str(dst.relative_to(ROOT))
        except ValueError:
            rel = str(dst)
        return {"path": rel, "abs": str(dst), "credit": credit, "ai": source == "ai", "source": source, "qa": qa}
