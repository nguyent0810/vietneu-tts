"""Nối kho tài sản (library/assets/manifest.jsonl, `library/tools/assets.py`) vào pipeline Long BUD/FS (PO 04/12:
"vừa dựng AI vừa nối vào kho" — ảnh/clip AI đã làm có giá trị dùng lại khi hết lượt AI).

Bốn việc, mỗi việc một hàm (media_plan.py gọi khi dựng; upload_long.py gọi sau khi đăng):

    Library(...).pick(beat, lời, prompt, taken)   nguồn `library/image` của `shotlist.rebalance` (khớp câu, tất định)
    place(root, pid, asset_id, src)                      chép (hardlink) ảnh kho vào research/ai_media/<key>/lib_<asset_id>.<ext>
    ingest(pid, row, sl, ...)                     nạp ảnh/clip AI plan đang dùng vào kho (`media_plan.py ingest <id> [--write]`;
                                                  upload_long gọi sau khi đăng; `--disk`, `--backfill-phash` chỉ chạy tay)
    mark_plan_used(row, video_id, ...)            ghi lần dùng (mark-used) cho ảnh kho + ảnh AI của tập sau khi đăng

Khớp câu (không LLM, không mạng): lời Việt -> từ khoá tiếng Anh qua RC.LIBRARY_GLOSS + chủ đề RC.PUBLIC_THEMES, so với
prompt / tag / tên file của ảnh kho; bigram lời Việt còn dấu so với lời nằm trong prompt của ảnh đã nạp từ tập trước; bigram
bỏ dấu so với tag/tên file kiểu `bat_khat_thuc`. Điểm = tổng IDF trên chính kho; cần ít nhất một tín hiệu "mạnh" và
≥ RC.LIBRARY_MIN_SCORE. Ứng viên lấy từ `assets.find_assets` (kênh trước rồi `chung`, kho_loc, loại ảnh đã dùng trên kênh
trong RC.LIBRARY_EXCLUDE_USED_DAYS ngày), rồi lọc: file còn trên máy (hoặc chỉ còn trên kho xa: có `remote_path` + pHash
trong manifest / cache, fill tải về khi gắn — `Library.fetch`), ảnh ngang đủ rộng, giấy phép (mặc định chỉ ảnh AI),
không phải ảnh của chính tập, từ cấm (tôn giáo khác, đồ hiện đại ở thế giới cổ), thư viện chặn, pHash gần ảnh đã có của tập.

`ASSET_MANIFEST=<file>` đổi manifest (test, thử nghiệm). Không ghi gì nếu không gọi `ingest(write=True)` / `mark_plan_used`.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path

from tools.long import rebalance_config as RC

ROOT = Path(__file__).resolve().parents[2]
AI_MEDIA_REL = "output/cl_staging/long/research/ai_media"
GROK_REL = "output/cl_staging/grokbot"
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")
VID_EXT = (".mp4", ".mov", ".webm")
PLACED_PREFIX = "lib_"            # file kho đã chép vào thư mục tập: lib_<asset_id>.<ext>
SKIP_PREFIXES = (PLACED_PREFIX, "pano_")   # không nạp ngược: ảnh kho đã chép, pano ghép từ hai ảnh của tập
PHASH_CACHE_REL = "chunks_cache/asset_phash.json"


def manifest_path(root: Path | None = None) -> Path:
    env = os.environ.get("ASSET_MANIFEST")
    return Path(env) if env else (root or ROOT) / "library" / "assets" / "manifest.jsonl"


def assets_mod():
    from library.tools import assets as A   # noqa: PLC0415
    return A


def key_of(pid: str) -> str:
    return pid[2:] if pid.startswith("L_") else pid


CHANNELS = ("bud", "fs", "mim", "ck", "cl", "vsd")


def channel_of(profile: str, channel: str | None = None) -> str:
    """Kênh của kho. `channel` rõ ràng (một trong sáu kênh, #984) thắng; không truyền thì suy từ profile như cũ:
    `bud*` -> bud, còn lại -> fs (BUD/FS giữ nguyên từng kết quả)."""
    explicit = str(channel or "").strip().lower()
    if explicit in CHANNELS:
        return explicit
    return "bud" if str(profile).startswith("bud") else "fs"


# ---------------- chữ ----------------
def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", str(text or "")).lower()


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFD", str(text or "").lower()).replace("đ", "d")
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _sing(tok: str) -> str:
    return tok[:-1] if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss") else tok


def _en_text(text: str) -> str:
    """Chuỗi so từ khoá tiếng Anh: chữ thường, chỉ a-z0-9, bỏ -s số nhiều, có dấu cách hai đầu (so nguyên từ / cụm)."""
    return " " + " ".join(_sing(t) for t in re.findall(r"[a-z0-9]+", _fold(text))) + " "


def _en_key(term: str) -> str:
    return " ".join(_sing(t) for t in re.findall(r"[a-z0-9]+", term.lower()))


def _vi_bigrams(text: str) -> set[str]:
    """Bigram âm tiết lời Việt CÒN dấu, bỏ cặp có hư từ (RC.LIBRARY_VI_STOP) hoặc không có chữ có dấu / chữ đ (tiếng Anh)."""
    out: set[str] = set()
    for chunk in re.split(r"[^\w\s]+", _nfc(text)):
        toks = [t for t in chunk.split() if t.isalpha()]
        for a, b in zip(toks, toks[1:]):
            if a in RC.LIBRARY_VI_STOP or b in RC.LIBRARY_VI_STOP:
                continue
            if not any(ord(c) > 127 for c in a + b):
                continue
            out.add(f"{a} {b}")
    return out


_FOLD_STOP = frozenset(_fold(t) for t in RC.LIBRARY_VI_STOP)


def _fold_bigrams(tokens: list[str]) -> set[str]:
    return {f"{a} {b}" for a, b in zip(tokens, tokens[1:])
            if a.isalpha() and b.isalpha() and a not in _FOLD_STOP and b not in _FOLD_STOP and len(a) > 1 and len(b) > 1}


def _disjoint(grams) -> int:
    """Số bigram KHÔNG chung âm tiết (tham lam theo thứ tự chữ cái): "ngay lập" + "lập tức" là một cụm, chỉ tính 1."""
    seen: set[str] = set()
    n = 0
    for g in sorted(grams):
        a, b = g.split(" ", 1)
        if a not in seen and b not in seen:
            seen.update((a, b))
            n += 1
    return n


def beat_keywords(text: str, profile: str) -> dict[str, str]:
    """{từ khoá EN đã chuẩn hoá: từ Việt/chủ đề sinh ra nó} từ LỜI của beat (RC.LIBRARY_GLOSS + RC.PUBLIC_THEMES)."""
    raw = _nfc(re.sub(r"\*+", "", text))
    out: dict[str, str] = {}
    for vi, ens in RC.LIBRARY_GLOSS.items():
        if re.search(rf"(?<!\w){re.escape(_nfc(vi))}(?!\w)", raw):
            for en in ens:
                if _en_key(en):   # khoá rỗng khớp nhầm chuỗi rỗng "  " của ảnh không có chữ
                    out.setdefault(_en_key(en), vi)
    folded = _fold(raw)
    for theme in RC.PUBLIC_THEMES:
        rx, en, profiles = theme[0], theme[2], theme[3]
        if profile in profiles and re.search(rf"\b(?:{rx})\b", folded):
            for term in ((en,) if isinstance(en, str) else tuple(en or ())):
                if _en_key(term):
                    out.setdefault(_en_key(term), f"chủ đề {term}")
    return out


# ---------------- pHash (cache theo đường dẫn + cỡ + mtime) ----------------
class _Phash:
    def __init__(self, root: Path):
        self.root, self.file, self.data, self.dirty = root, root / PHASH_CACHE_REL, None, False

    def _load(self) -> dict:
        if self.data is None:
            try:
                self.data = json.loads(self.file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.data = {}
        return self.data

    def hashes(self, path: Path, kind: str = "img", duration: float | None = None, sha: str | None = None) -> list[str]:
        """pHash dạng hex như manifest ghi (ảnh: 1; video: 5 khung). File hỏng -> []. Có `sha` (sha256 của bản ghi kho):
        ghi thêm khoá `sha:<sha256>` để tra được khi file đã dời lên kho xa (`by_sha`)."""
        try:
            st = path.stat()
        except OSError:
            return []
        key = f"{path}|{st.st_size}|{st.st_mtime_ns}"
        data = self._load()
        if key not in data:
            try:
                data[key] = ",".join(assets_mod().media_phashes(path, kind, duration))
            except Exception:  # noqa: BLE001  file hỏng: không có hash, không chặn
                data[key] = ""
            self.dirty = True
        if sha and data[key] and data.get(f"sha:{sha}") != data[key]:
            data[f"sha:{sha}"] = data[key]
            self.dirty = True
        return [h for h in str(data[key]).split(",") if h]

    def by_sha(self, sha: str | None) -> list[str]:
        """pHash đã tính của bản ghi kho theo sha256 (không cần file)."""
        return [h for h in str(self._load().get(f"sha:{sha}") or "").split(",") if h] if sha else []

    def of(self, path: Path) -> int | None:
        got = self.hashes(path)
        return int(got[0], 16) if got else None

    def save(self) -> None:
        if self.dirty and self.data is not None:
            try:
                self.file.parent.mkdir(parents=True, exist_ok=True)
                self.file.write_text(json.dumps(self.data, sort_keys=True), encoding="utf-8")
                self.dirty = False
            except OSError:
                pass


def _near(h: int | None, others, bits: int) -> bool:
    return h is not None and any((h ^ o).bit_count() <= bits for o in others if o is not None)


# ---------------- kho ----------------
_ASSET_ID_RE = re.compile(r"[A-Za-z0-9._-]+")


def safe_path(root: Path, rel) -> Path | None:
    """`root/rel` nếu `rel` là đường dẫn TƯƠNG ĐỐI, không có `..`, và sau khi resolve (theo symlink) vẫn nằm trong `root`;
    không thì None. Đường dẫn trong manifest / plan là dữ liệu: không cho nó trỏ ra ngoài repo."""
    rel = str(rel or "")
    if not rel or "\x00" in rel:
        return None
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts:
        return None
    base = Path(root)
    f = base / p
    try:
        if not f.resolve().is_relative_to(base.resolve()):
            return None
    except (OSError, RuntimeError):
        return None
    return f


def record_file(root: Path, rec: dict) -> Path | None:
    for rel in [rec.get("path"), *(rec.get("paths") or [])]:
        f = safe_path(root, rel)
        if f is not None and f.is_file():
            return f
    return None


def _positive(prompt: str) -> str:
    """Prompt bỏ phần phủ định ("No people, no faces. No legible text, ..., distorted hands", ", no text, no blood"): từ ở đó
    là thứ ảnh KHÔNG có, không được tính là nội dung."""
    s = str(prompt or "").split(" Palette:")[0]
    s = re.sub(r"(?:(?<=[.;!])|^)\s*(?:No|Avoid|Negative)\b[^.;!]*[.;!]?", " ", s)
    return re.sub(r"\b(?:no|without)\s+[a-z]+(?:\s+[a-z]+)?", " ", s, flags=re.I)


def _subject(rec: dict) -> str:
    """Chủ thể của ảnh kho (chuỗi so từ khoá EN): tag + tên file + mệnh đề ĐẦU của prompt (bỏ câu khuôn máy ảnh "full-bleed
    ... shot with an 85mm ..."). Ảnh nạp từ tập Long (tag `long`): prompt mở bằng khuôn shot + đạo cụ của bible, không tả
    đúng câu -> không lấy mệnh đề đầu (nội dung của nó là LỜI nằm trong prompt, so bằng `concepts` + bigram lời)."""
    tags = rec.get("tags") or {}
    core = [str(t) for t in tags.get("core") or []]
    parts = [" ".join(t.replace("_", " ") for t in core + [str(t) for t in tags.get("domain") or []]),
             Path(str(rec.get("path") or "")).stem.replace("_", " ").replace("-", " ")]
    if "long" not in core:
        sents = [x for x in re.split(r"(?<=[.!?])\s+", _positive(rec.get("prompt") or ""))
                 if x.strip() and not re.search(r"full-bleed|shot with an?\b", x, re.I)]
        if sents:
            parts.append(" ".join(re.split(r"[,;:]", sents[0])[0].split()[:16]))
    return " \n ".join(parts)


def _record_text(rec: dict) -> str:
    tags = rec.get("tags") or {}
    parts = [_positive(rec.get("prompt") or ""), " ".join(str(t).replace("_", " ") for t in (tags.get("core") or []) + (tags.get("domain") or [])),
             Path(str(rec.get("path") or "")).stem.replace("_", " ").replace("-", " ")]
    return " \n ".join(parts)


def _licence_ok(rec: dict) -> bool:
    if rec.get("ai_generated"):
        return True
    if RC.LIBRARY_AI_ONLY:
        return False
    fam = assets_mod().license_family(str((rec.get("license") or {}).get("type") or "")).strip().upper()
    return bool(fam) and fam in {x.upper() for x in RC.LIBRARY_FREE_LICENSES}


def _from_episode(rec: dict, pid: str) -> bool:
    key = key_of(pid)
    dirs = (f"{AI_MEDIA_REL}/{key}/", f"{GROK_REL}/{key}/")
    paths = [str(p) for p in [rec.get("path"), *(rec.get("paths") or [])] if p]
    tags = (rec.get("tags") or {}).get("core") or []
    used = [u.get("video_id") if isinstance(u, dict) else u for u in rec.get("video_da_dung") or []]
    return any(p.startswith(dirs) for p in paths) or f"tap_{_fold(key)}" in tags or pid in used


def reject_reason(rec: dict, profile: str, pid: str = "", channel: str | None = None) -> str | None:
    """Lý do ảnh kho không được vào tập (None = được). Không xét điểm khớp / pHash / lượt dùng (find_assets lo)."""
    from tools.long import media_blocklist as MB   # noqa: PLC0415
    if rec.get("kind") != "img":
        return "không phải ảnh"
    w, h = int(rec.get("w") or 0), int(rec.get("h") or 0)
    if w < RC.LIBRARY_MIN_W or h <= 0 or w / h < RC.LIBRARY_MIN_ASPECT:
        return f"cỡ {w}x{h} (cần ngang ≥ {RC.LIBRARY_MIN_W})"
    if not _licence_ok(rec):
        return "giấy phép (chỉ ảnh AI / không bắt ghi công)"
    if pid and _from_episode(rec, pid):
        return "ảnh của chính tập"
    paths = " ".join(str(p) for p in [rec.get("path"), *(rec.get("paths") or [])] if p).lower()
    if any(t in paths for t in RC.LIBRARY_PATH_REJECT):
        return "thư mục không phải ảnh nội dung"
    text = _record_text(rec)
    en = _en_text(text)
    for term in tuple(RC.LIBRARY_TAG_REJECT.get("all", ())) + tuple(RC.LIBRARY_TAG_REJECT.get(profile, ())):
        if f" {_en_key(term)} " in en:
            return f"từ cấm {term!r}"
    ancient = ("the_gioi_co" in ((rec.get("tags") or {}).get("core") or [])
               or bool(re.search(RC.LIBRARY_ANCIENT_RE, _fold(text))))
    if ancient and profile != "bud_ancient":
        return "ảnh thế giới cổ, tập bối cảnh hiện đại"
    channel = channel_of(profile, channel)
    world = profile if profile != channel else None
    if f"library:{rec.get('asset_id')}" in MB.ids(channel, world):
        return "thư viện chặn (id)"
    why = MB.caption_blocked(text, channel, world)
    if why:
        return f"thư viện chặn: {why}"
    return None


class Library:
    """Bộ tìm ảnh kho cho MỘT tập. Dựng một lần mỗi lượt rebalance/fill; `pick` tất định theo (lời, prompt, taken)."""

    def __init__(self, pid: str, profile: str, *, root: Path | None = None, manifest: Path | None = None,
                 today: date | None = None, episode_dir: Path | None = None, ancient_lines=None,
                 channel: str | None = None):
        self.pid, self.profile, self.root = pid, profile, Path(root or ROOT)
        # tập lai (RC: `ancient_lines`): chỉ tập BUD bối cảnh hiện đại mới cần; tập bud_ancient / FS bỏ qua khoá này
        self.ancient = parse_ancient_lines(ancient_lines) if profile == "bud" else []
        self.channel = channel_of(profile, channel)
        self.manifest = Path(manifest) if manifest else manifest_path(self.root)
        self.episode_dir = episode_dir or self.root / AI_MEDIA_REL / key_of(pid)
        self.phash = _Phash(self.root)
        self._episode_hashes: list | None = None
        self.pool: list[dict] = []
        self.rejected: dict[str, int] = {}
        self.warnings: list[str] = []
        self._known: dict[str, dict] = {}   # mọi bản ghi kho find_assets trả (kể cả bị loại): pHash của ảnh đã gắn
        A = assets_mod()
        try:
            found = A.find_assets(pham_vi=self.channel, kind="img", manifest_path=self.manifest, root=self.root,
                                  exclude_used_days=RC.LIBRARY_EXCLUDE_USED_DAYS, channel=self.channel, today=today)
        except FileNotFoundError:
            found = []
        for rec in found:   # thứ tự find_assets: kênh trước, rồi chung
            self._known.setdefault(str(rec.get("asset_id")), rec)
            why = reject_reason(rec, profile, pid, channel)
            why_old = reject_reason(rec, "bud_ancient", pid, channel) if self.ancient else why
            worlds = {"main": why is None, "ancient": why_old is None}
            if why and not why_old:
                why = None   # chỉ hợp đoạn truyện cổ: vào pool, pick lọc theo câu
            # bản tải về asset_cache KHÔNG tính là file trên máy: rebalance tất định theo manifest, fill so sha khi gắn
            f = record_file(self.root, rec) if not why else None
            if not why and f is None:   # chỉ còn trên kho xa: hợp lệ khi có remote_path + sha256 + pHash không cần file
                if not (rec.get("remote_path") and rec.get("sha256")):
                    why = "file không còn trên máy"
                elif self._stored_hash(rec) is None:
                    why = "chỉ còn trên kho xa, chưa có phash"
            if why:
                k = re.sub(r"\s+\d.*$", "", why.split(" (")[0].split(":")[0].split(" '")[0])
                self.rejected[k] = self.rejected.get(k, 0) + 1
                continue
            text = _record_text(rec)
            tags = (rec.get("tags") or {})
            grams: set[str] = set()
            for t in list(tags.get("core") or []) + list(tags.get("domain") or []) + [Path(str(rec.get("path"))).stem]:
                toks = [x for x in re.split(r"[^a-z0-9]+", _fold(str(t))) if x]
                grams |= _fold_bigrams(toks)
            self.pool.append({"rec": rec, "file": f, "en": _en_text(text), "vi": _vi_bigrams(rec.get("prompt") or ""),
                              "subj": _en_text(_subject(rec)), "concepts": set(beat_keywords(rec.get("prompt") or "", profile)),
                              "tag2": grams, "kenh": rec.get("hang_pham_vi") == "kenh", "worlds": worlds,
                              "roles": {t[4:].upper() for t in tags.get("core") or [] if str(t).startswith("vai_")}})
        self.n = len(self.pool)
        self._df: dict[tuple[str, str], int] = {}

    # --- IDF trên chính kho ---
    def _idf(self, kind: str, term: str) -> float:
        key = (kind, term)
        if key not in self._df:
            if kind == "en":
                self._df[key] = sum(1 for c in self.pool if self._has(c, term))
            else:
                self._df[key] = sum(1 for c in self.pool if term in c[kind])
        df = self._df[key]
        if df > max(RC.LIBRARY_COMMON_MIN, RC.LIBRARY_COMMON_SHARE * self.n):
            return 0.0   # có ở quá nhiều ảnh kho = chữ khuôn của prompt ("roof tiles", "warm light"), không phải nội dung
        return max(RC.LIBRARY_IDF_MIN, math.log((self.n + 1) / (df + 1)))   # sàn: kho nhỏ thì một từ nội dung vẫn đủ nặng

    @staticmethod
    def _has(c: dict, term: str) -> bool:
        """Từ khoá là NỘI DUNG của ảnh: nằm ở chủ thể (tag / tên file / mệnh đề đầu prompt) hoặc là khái niệm của lời Việt
        trong prompt (ảnh nạp từ tập Long)."""
        return term in c["concepts"] or f" {term} " in c["subj"]

    def episode_hashes(self) -> list:
        """pHash ảnh đã có của tập (trừ ảnh kho đã chép `lib_*`: ảnh kho đang gắn được theo dõi bằng asset_id)."""
        if self._episode_hashes is None:
            files = sorted(f for f in self.episode_dir.iterdir() if f.is_file() and f.suffix.lower() in IMG_EXT
                           and not f.name.startswith(PLACED_PREFIX)) if self.episode_dir.is_dir() else []
            self._episode_hashes = [self.phash.of(f) for f in files]
            self.phash.save()
        return self._episode_hashes

    def asset_hash(self, asset_id: str) -> int | None:
        """pHash của một ảnh kho ĐÃ gắn vào tập (để so ảnh mới với nó), kể cả khi nó không còn trong `pool` (vừa lên kênh ở
        tập khác, bị chặn...): pool -> `phash` trong manifest -> file `lib_<asset_id>.*` đã chép trong thư mục tập."""
        aid = str(asset_id or "")
        c = self.get(aid)
        if c is not None:
            return self.record_hash(c)
        known = self._known.get(aid)
        if known is not None:
            h = self._stored_hash(known)   # `phash` của manifest, rồi cache theo sha256
            if h is not None:
                return h
        if aid and _ASSET_ID_RE.fullmatch(aid) and self.episode_dir.is_dir():
            for f in sorted(self.episode_dir.glob(f"{PLACED_PREFIX}{aid}.*")):
                if f.suffix.lower() in IMG_EXT and f.is_file():
                    return self.phash.of(f)
        return None

    def _stored_hash(self, rec: dict) -> int | None:
        """pHash không cần mở file: `phash` của manifest, rồi cache theo sha256."""
        ph = rec.get("phash")
        if isinstance(ph, str) and ph:
            try:
                return int(ph, 16)
            except ValueError:
                pass
        got = self.phash.by_sha(rec.get("sha256"))
        return int(got[0], 16) if got else None

    def record_hash(self, c: dict) -> int | None:
        h = self._stored_hash(c["rec"])
        if h is not None or c["file"] is None:
            return h
        got = self.phash.hashes(c["file"], "img", sha=c["rec"].get("sha256"))
        return int(got[0], 16) if got else None

    def fetch(self, c: dict) -> Path | None:
        """File trên máy của ứng viên; chỉ còn trên kho xa thì lấy bản trong asset_cache NẾU khớp sha256, không thì tải
        lại (rclone copyto + so sha256). Kho xa không tới được / sha lệch -> cảnh báo (không lộ tên remote), None (người
        gọi bỏ ảnh này, đi tiếp ứng viên sau)."""
        f = c.get("file")
        if f is not None and Path(f).is_file():
            return Path(f)
        rec = c["rec"]
        A = assets_mod()
        try:
            got = A.ensure_local(rec, self.manifest, self.root)
        except (ValueError, OSError, subprocess.SubprocessError, KeyError) as e:
            msg = f"ảnh kho {rec.get('asset_id')}: không tải được từ kho xa ({A.safe_error(e)[:160]}) -> bỏ qua"
            self.warnings.append(msg)
            print(f"CẢNH BÁO: {msg}", file=sys.stderr)
            return None
        c["file"] = got
        return got

    def rank(self, text: str, prompt: str = "", role: str = "") -> list[dict]:
        """Ứng viên đạt ngưỡng, điểm cao trước (hoà: kênh trước chung, rồi asset_id). Chưa xét pHash / taken."""
        kws = beat_keywords(text, self.profile)
        vi = _vi_bigrams(re.sub(r"\*+", "", text))
        fold2 = _fold_bigrams([x for x in re.split(r"[^a-z0-9]+", _fold(text)) if x])
        from tools.long.shotlist import concrete_terms   # noqa: PLC0415  (tín hiệu #643: từ cụ thể trong prompt ảnh)
        weak = sorted({_en_key(t) for t in concrete_terms(self.profile, "", prompt) if t.isascii()} - set(kws) - {""})
        out = []
        for c in self.pool:
            hit_en = [k for k in kws if self._has(c, k) and self._idf("en", k) > 0]
            side = [k for k in kws if k not in hit_en and f" {k} " in c["en"]]   # chỉ nhắc ở thân prompt: tín hiệu phụ
            hit_vi = sorted(g for g in vi & c["vi"] if self._idf("vi", g) > 0)
            hit_tag = sorted(g for g in fold2 & c["tag2"] if self._idf("tag2", g) > 0)
            if not (hit_en or _disjoint(hit_vi) >= 2 or hit_tag):   # tín hiệu mạnh: từ khoá chủ thể / hai cụm lời rời nhau / tag
                continue
            score = (2.0 * sum(self._idf("en", k) for k in hit_en) + sum(self._idf("vi", g) for g in hit_vi)
                     + 1.5 * sum(self._idf("tag2", g) for g in hit_tag)
                     + 0.5 * sum(self._idf("en", k) for k in weak + side if f" {k} " in c["en"]))
            if role and role in c["roles"]:
                score += 0.5
            if score < RC.LIBRARY_MIN_SCORE:
                continue
            why = "; ".join(x for x in (
                ", ".join(f"{kws[k]}→{k}" for k in hit_en), ("lời: " + ", ".join(hit_vi[:4])) if hit_vi else "",
                ("tag: " + ", ".join(hit_tag[:3])) if hit_tag else "") if x)
            out.append({"asset": c["rec"]["asset_id"], "score": round(score, 3), "why": why, "_c": c})
        out.sort(key=lambda r: (-r["score"], not r["_c"]["kenh"], r["asset"]))
        return out

    def pick(self, beat: dict, text: str, prompt: str = "", taken=frozenset()) -> dict | None:
        """Ảnh kho khớp nhất chưa lấy trong tập và không gần trùng (pHash) ảnh đã có của tập / ảnh kho đã lấy."""
        world = self.world_of(beat)
        ranked = [r for r in self.rank(text, prompt, str(beat.get("role") or "")) if r["_c"]["worlds"].get(world, True)]
        if not ranked:
            return None
        taken_hashes = [self.asset_hash(a) for a in sorted(taken)]   # kể cả ảnh đã gắn mà nay không còn trong pool
        for r in ranked:
            if r["asset"] in taken:
                continue
            h = self.record_hash(r["_c"])
            if _near(h, self.episode_hashes(), RC.LIBRARY_PHASH_NEAR) or _near(h, taken_hashes, RC.LIBRARY_PHASH_NEAR):
                continue
            self.phash.save()
            f = r["_c"]["file"]
            path = (str(r["_c"]["rec"].get("path") or "") if f is None
                    else str(f.relative_to(self.root)) if f.is_relative_to(self.root) else str(f))
            return {"asset": r["asset"], "score": r["score"], "why": f"{r['why']} (điểm {r['score']:.1f})", "path": path}
        self.phash.save()
        return None

    def world_of(self, beat: dict) -> str:
        """"ancient" khi câu đầu của beat nằm trong một đoạn `ancient_lines` của tập lai, còn lại "main"."""
        lines = [int(n) for n in beat.get("lines") or [] if str(n).isdigit()]
        return "ancient" if lines and any(a <= lines[0] <= b for a, b in self.ancient) else "main"

    def get(self, asset_id: str) -> dict | None:
        """Ứng viên hợp lệ theo asset_id (fill gắn đúng ảnh rebalance đã chọn; ảnh bị loại từ đó tới giờ -> None)."""
        return next((c for c in self.pool if c["rec"]["asset_id"] == asset_id), None)


def parse_ancient_lines(spec) -> list[tuple[int, int]]:
    """`ancient_lines` của plan -> [(từ, tới)] đã kiểm. Nhận [[a, b], ...] hoặc [a, b] lẻ; sai dạng thì ValueError (library_for in lỗi, lượt đó không dùng kho)."""
    if spec is None:
        return []
    if not isinstance(spec, (list, tuple)):
        raise ValueError(f"ancient_lines sai dạng: {spec!r} (cần [[từ, tới], ...])")
    if not spec:
        return []
    if len(spec) == 2 and all(isinstance(x, int) for x in spec):
        spec = [spec]
    out = []
    for r in spec:
        if (not isinstance(r, (list, tuple)) or len(r) != 2 or not all(isinstance(x, int) and not isinstance(x, bool) for x in r)
                or r[0] < 1 or r[1] < r[0]):
            raise ValueError(f"ancient_lines sai dạng: {r!r} (cần [từ, tới], số câu 1-based, từ ≤ tới)")
        out.append((r[0], r[1]))
    return sorted(out)


def open_library(pid: str, profile: str, *, root: Path | None = None, today: date | None = None,
                 ancient_lines=None, channel: str | None = None) -> Library | None:
    """None khi tắt cờ, không có manifest, hoặc kho không còn ảnh hợp lệ cho kênh."""
    if not RC.LIBRARY_SOURCE:
        return None
    root = Path(root or ROOT)
    if not manifest_path(root).is_file():
        return None
    lib = Library(pid, profile, root=root, today=today, ancient_lines=ancient_lines, channel=channel)
    return lib if lib.pool else None


def _check_asset_id(asset_id: str) -> str:
    aid = str(asset_id or "")
    if not _ASSET_ID_RE.fullmatch(aid) or ".." in aid:
        raise ValueError(f"asset_id không hợp lệ: {asset_id!r}")
    return aid


def placed_rel(pid: str, asset_id: str, src: Path) -> str:
    ext = Path(src).suffix.lower()
    if ext not in IMG_EXT:
        raise ValueError(f"đuôi ảnh kho không hợp lệ: {ext!r}")
    if not _ASSET_ID_RE.fullmatch(key_of(pid)) or ".." in key_of(pid):
        raise ValueError(f"id tập không hợp lệ: {pid!r}")
    return f"{AI_MEDIA_REL}/{key_of(pid)}/{PLACED_PREFIX}{_check_asset_id(asset_id)}{ext}"


def place(root: Path, pid: str, asset_id: str, src: Path) -> str:
    """Chép ảnh kho vào thư mục ảnh của tập (hardlink, không được thì copy) -> đường dẫn tương đối gốc repo. Có sẵn thì giữ.
    Luôn chép kể cả khi file kho đã nằm trong ai_media/grokbot: tên `lib_<asset_id>` không đụng luật tên `ai_bNNN` / `ai_NN`
    của fill, và thư mục của tập cũ bị dọn thì tập này không mất ảnh."""
    rel = placed_rel(pid, asset_id, src)
    root = Path(root)
    folder = root / AI_MEDIA_REL / key_of(pid)
    dest = folder / Path(rel).name
    if dest.is_symlink():   # kể cả symlink gãy: không ghi xuyên qua symlink
        raise ValueError(f"{rel} là symlink, không chép ảnh kho đè lên")
    if dest.is_file():
        return rel
    if dest.exists():
        raise ValueError(f"{rel} đã có nhưng không phải file")
    folder.mkdir(parents=True, exist_ok=True)
    if not folder.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"thư mục tập {folder} trỏ ra ngoài {root}")
    try:
        os.link(src, dest)
    except FileExistsError:   # có ai vừa tạo dest: chỉ nhận khi là file thường
        if dest.is_symlink() or not dest.is_file():
            raise ValueError(f"{rel} vừa xuất hiện nhưng không phải file thường") from None
    except OSError:   # khác ổ (EXDEV), không quyền link (EPERM), quá số link (EMLINK)...: chép, KHÔNG theo symlink ở đích
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        with open(src, "rb") as fi, os.fdopen(os.open(dest, flags, 0o644), "wb") as fo:
            shutil.copyfileobj(fi, fo)
        shutil.copystat(src, dest)
    return rel


# ---------------- nạp ảnh/clip AI của tập vào kho ----------------
def backfill_phash(manifest: Path, root: Path, cache_root: Path | None = None) -> int:
    """Ghi `phash` cho bản ghi kho CHƯA có mà file còn trên máy (`assets.backfill_phash`; cũng chạy được bằng
    `assets.py phash-backfill`). Không có bước này, `assets.near_match` phải mở lại hàng trăm ảnh/video cũ ở MỖI lượt nạp
    (đo 04/12: > 5 phút), và bản đã prune (chỉ còn trên kho xa) không chọn được. Hash lấy từ cache
    chunks_cache/asset_phash.json (thêm khoá theo sha256) nên lần sau không tính lại. -> số bản ghi được thêm hash."""
    cache = _Phash(cache_root or root)
    n = assets_mod().backfill_phash(
        manifest, root, lambda f, r: cache.hashes(f, r["kind"], r.get("duration_s"), sha=r.get("sha256")))
    cache.save()
    return n


def _shots(spec: dict) -> list[dict]:
    return [spec] + [c for c in spec.get("cuts") or [] if isinstance(c, dict)]


def _ai_clip(f: Path) -> bool:
    try:
        engine = json.loads(f.with_suffix(".src.json").read_text(encoding="utf-8")).get("engine")
    except (OSError, ValueError):
        engine = None
    return engine in RC.CLIP_ENGINES


def episode_ai_files(pid: str, row: dict, root: Path | None = None, sl: dict | None = None, disk: bool = False) -> dict[str, int]:
    """{đường dẫn tương đối: câu dùng nó} — ảnh/clip AI của tập trong research/ai_media/<key>/ mà PLAN ĐANG DÙNG (media
    local, kể cả `cuts`): đó là ảnh đã qua QA của bản được đăng. `disk=True` (chỉ lệnh tay `ingest --disk`): thêm ảnh
    `ai_bNNN` / `ai_NN` có trên đĩa mà plan không trỏ tới (câu = câu đầu beat theo shotlist, 0 = không rõ) — ảnh chưa qua QA,
    Lead tự chịu. Trừ ảnh kho chép vào (`lib_*`) và pano ghép. Clip phải có `<clip>.src.json` engine AI (RC.CLIP_ENGINES)."""
    root = Path(root or ROOT)
    base = f"{AI_MEDIA_REL}/{key_of(pid)}/"
    out: dict[str, int] = {}

    def take(rel: str, line: int) -> None:
        f = safe_path(root, rel)
        if f is None:
            return
        ext = f.suffix.lower()
        if (rel in out or f.name.startswith(SKIP_PREFIXES) or not f.is_file() or ext not in IMG_EXT + VID_EXT
                or (ext in VID_EXT and not _ai_clip(f))):
            return
        out[rel] = line

    for k, spec in sorted((row.get("media") or {}).items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 0):
        if not str(k).isdigit() or not isinstance(spec, dict):
            continue
        for x in _shots(spec):
            rel = str(x.get("path") or "")
            if x.get("kind") == "local" and rel.startswith(base) and not x.get("asset_id"):
                take(rel, int(k))
    first = {f"ai_b{int(b['b']):03d}": int(b["lines"][0]) for b in (sl or {}).get("beats", []) if b.get("lines")}
    d = root / base
    for f in sorted(d.iterdir()) if disk and d.is_dir() else []:
        if re.fullmatch(r"ai_b?\d+", f.stem) and f.suffix.lower() in IMG_EXT:
            take(base + f.name, first.get(f.stem, 0))
    return out


def ingest(pid: str, row: dict, sl: dict | None = None, *, prompts: dict | None = None, full_prompts: dict | None = None,
           root: Path | None = None, manifest: Path | None = None, write: bool = False, profile: str | None = None,
           cache_root: Path | None = None, disk: bool = False, backfill: bool = False) -> dict:
    """Nạp ảnh/clip AI của tập (`episode_ai_files`) vào kho: `pham_vi` = kênh, `ai_generated: true`, prompt = phần riêng của prompt ảnh (có lời
    của beat), tag `long`, `tap_<key>`, `vai_<vai>`, thế giới cổ `the_gioi_co`, từ cụ thể của câu. Chống trùng: sha đã có ->
    bỏ qua; pHash gần ảnh kho (≤ RC.LIBRARY_PHASH_NEAR) -> bỏ qua. `write=False`: chạy trên bản sao manifest (không ghi kho).
    -> {"added": [...], "existing": n, "near_duplicates": [...], "errors": [...], "files": n}."""
    import tempfile   # noqa: PLC0415
    from tools.long import shotlist as S   # noqa: PLC0415
    A = assets_mod()
    root = Path(root or ROOT)
    manifest = Path(manifest) if manifest else manifest_path(root)
    series = str(row.get("series") or "fs").lower()
    profile = profile or ("bud_ancient" if series == "bud_ancient"
                          else S.rebalance_profile(series, ((sl or {}).get("bible") or {}).get("world_en", "")))
    channel = channel_of(profile)
    script = [str(x) for x in row.get("script") or []]
    beats = {S.beat_image(b): b for b in (sl or {}).get("beats", []) if b.get("lines")}
    beat_of_line = {n: b for b in (sl or {}).get("beats", []) for n in b.get("lines") or []}
    files = episode_ai_files(pid, row, root, sl, disk=disk)
    result = {"added": [], "existing": 0, "near_duplicates": [], "errors": [], "files": len(files), "pham_vi": channel}
    known = {r.get("sha256") for r in A.load_manifest(manifest)} if manifest.is_file() else set()

    def run(active: Path) -> None:
        todo = []
        for rel, line in files.items():
            if A.sha256_file(root / rel) in known:
                result["existing"] += 1
            else:
                todo.append((rel, line))
        if backfill and active.is_file():   # chỉ khi gọi rõ (`ingest --backfill-phash`): một lần ~5 phút cho kho hiện tại
            result["phash_backfilled"] = backfill_phash(active, root, cache_root)
        for rel, line in todo:
            f = root / rel
            stem = f.stem
            b = beats.get(stem) or beat_of_line.get(line) or {}
            text = " ".join(S.plain(script[n - 1]) for n in (b.get("lines") or ([line] if line else [])) if 0 < n <= len(script))
            prompt = (prompts or {}).get(stem) or (full_prompts or {}).get(stem) or ""
            if text and _nfc(text[:40]) not in _nfc(prompt):
                prompt = (prompt + " " if prompt else "") + f"Lời: {text}"
            tags = ["long", f"tap_{key_of(pid)}"]
            if b.get("role"):
                tags.append(f"vai_{str(b['role']).lower()}")
            if profile == "bud_ancient":
                tags.append("the_gioi_co")
            tags += [t for t in S.concrete_terms(profile, text, "")]
            try:
                rec = A.add_asset(f, channel, prompt=prompt, tags=tags, root=root, manifest_path=active, ai=True,
                                  near_threshold=RC.LIBRARY_PHASH_NEAR, reject_existing=True,
                                  compute_missing_phash=False)   # không mở lại ảnh cũ chưa có phash (xem backfill)
                result["added"].append({"path": rel, "asset_id": rec["asset_id"]})
            except A.NearDuplicateError as e:
                result["near_duplicates"].append({"path": rel, "near_id": e.asset_id})
            except Exception as e:  # noqa: BLE001  một file hỏng không chặn cả tập
                result["errors"].append({"path": rel, "error": str(e)[:200]})

    if write:
        run(manifest)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp) / "manifest.jsonl"
            if manifest.is_file():
                scratch.write_bytes(manifest.read_bytes())
            run(scratch)
    return result


# ---------------- ghi lần dùng sau khi đăng ----------------
def mark_plan_used(row: dict, video_id: str, *, day: str | None = None, public_day: str | None = None,
                   root: Path | None = None, manifest: Path | None = None) -> dict:
    """Ghi `video_da_dung` (assets.mark_used) cho mọi ảnh/clip local của plan có trong kho: media mang `asset_id` (ảnh kho
    gắn qua nguồn library) và file AI của tập đã nạp (tra theo sha256). `video_id` = id plan (find --chua-dung-trong và
    luật "không lấy ảnh của chính tập" đọc khoá này). -> {"marked": [asset_id], "not_in_library": [đường dẫn]}."""
    A = assets_mod()
    root = Path(root or ROOT)
    manifest = Path(manifest) if manifest else manifest_path(root)
    out = {"marked": [], "not_in_library": []}
    if not manifest.is_file():
        return out
    records = A.load_manifest(manifest)
    by_id = {r.get("asset_id"): r for r in records}
    by_sha = {r.get("sha256"): r.get("asset_id") for r in records}
    channel = channel_of(str(row.get("series") or "").lower())
    day = (day or date.today().isoformat())[:10]
    if A.parse_iso_date(day) is None or (public_day and A.parse_iso_date(str(public_day)[:10]) is None):
        raise ValueError(f"ngày không hợp lệ: {day!r} / {public_day!r}")
    changed = False
    for k, spec in sorted((row.get("media") or {}).items(), key=lambda kv: str(kv[0])):
        if not isinstance(spec, dict):
            continue
        for x in _shots(spec):
            rel = str(x.get("path") or "")
            if x.get("kind") != "local" or not rel or Path(rel).name.startswith("pano_"):
                continue
            aid = x.get("asset_id")
            if not aid or aid not in by_id:
                f = safe_path(root, rel)
                aid = by_sha.get(A.sha256_file(f)) if f is not None and f.is_file() else None
            if not aid:
                if rel not in out["not_in_library"]:
                    out["not_in_library"].append(rel)
                continue
            if aid in out["marked"]:
                continue
            out["marked"].append(aid)
            rec = by_id[aid]
            used = list(rec.get("video_da_dung") or [])
            mine = next((u for u in used if isinstance(u, dict) and u.get("video_id") == str(video_id) and str(u.get("kenh") or "").strip().lower() == channel), None)
            if mine is None:   # cùng khuôn với assets.mark_used (một lần ghi cho cả tập thay vì ghi manifest từng ảnh)
                mine = {"video_id": str(video_id), "kenh": channel, "ngay": day}
                used.append(mine); changed = True
            if public_day and mine.get("ngay_public") != str(public_day)[:10]:
                mine["ngay_public"] = str(public_day)[:10]; changed = True
            rec["video_da_dung"] = used
    if changed:
        A.write_manifest(manifest, records)
    # Ảnh thuộc danh mục chung 6 kênh (#650): ghi thêm sổ shared/used/<kênh>.jsonl để kênh khác không lấy trùng.
    # Gọi cả khi manifest local đã có lần dùng (bù sổ chung cho tập đăng trước bản vá); shared_mark_used tự khử trùng.
    shared_dir = A.shared_dir_for(manifest)
    shared_ids = A.shared_catalog_ids(shared_dir) if out["marked"] else set()
    for aid in out["marked"]:
        if aid in shared_ids:
            A.shared_mark_used(aid, video_id, channel, day, shared_dir)
    return out
