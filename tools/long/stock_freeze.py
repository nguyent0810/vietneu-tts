"""Sổ đóng băng stock của một Long: `out/<id>.stock_frozen.json`.

Runner chọn clip stock lúc render. Nhà cung cấp trả kết quả khác nhau giữa hai lần hỏi, nên chạy lại sau khi mất mạng từng đổi
clip ở 15 câu và render lại mọi chương (L_bud_tyluuly, 24/12). Sổ ghi clip đã chọn NGAY khi chọn xong từng câu; lần sau dùng lại.

Khoá = câu + vị trí shot trong câu + kind + query CỦA PLAN. Đổi query thì câu đó chọn mới. Chèn/bớt câu làm lệch số câu thì dò theo
kind + query, lấy câu gần nhất. Chưa có sổ thì dựng từ hồ sơ cũ: render.json của lần render trọn vẹn, thiếu thì chXX.media.json rồi <id>.stock.json.

    python tools/long/stock_freeze.py L_bud_nanda            # chỉ đếm: khôi phục được bao nhiêu câu
    python tools/long/stock_freeze.py L_bud_nanda --write    # ghi sổ (cũng tự làm khi render)
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import asset_safety  # noqa: E402
import stock_image  # noqa: E402

MARK = "_fz"                                  # khoá tạm trên spec trong lúc prepare; `Freezer.finish` gỡ trước khi trả row
EXT = {"image": "jpg", "video": "mp4"}
STOCK_FIELDS = ("kind", "query", "stock_sha256", "stock_source", "stock_fallback", "vibe")


def ledger_path(out_dir: Path, rid: str) -> Path:
    return Path(out_dir) / f"{rid}.stock_frozen.json"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _roots() -> dict[str, Path]:
    from tools import pexels_long as PL
    a, b = PL._stock_roots()
    return {"pexels_long": a, "stock_video": b}


def _pack(path: str) -> str | None:
    """Đường dẫn cache tương đối (sổ không mang đường dẫn máy); ngoài cache -> None."""
    p = Path(path).resolve()
    return next((f"{name}/{p.relative_to(root)}" for name, root in _roots().items() if root in p.parents), None)


def cache_file(packed: str) -> Path | None:
    name, _, rest = str(packed or "").partition("/")
    root = _roots().get(name)
    p = (root / rest).resolve() if root and rest else None
    return p if p and root in p.parents else None


def _read(p: Path, default):
    try:
        got = json.loads(p.read_text(encoding="utf-8"))
        return got if isinstance(got, type(default)) else default
    except (OSError, ValueError):
        return default


def _num(x) -> int | None:
    return int(x) if not isinstance(x, bool) and str(x).isdigit() else None


def _dict(x) -> dict:
    return x if isinstance(x, dict) else {}


def load_ledger(path: Path) -> dict[str, dict]:
    """Các mục còn dùng được của sổ; mục hỏng bị bỏ riêng (câu ấy chọn mới)."""
    out = {}
    for k, e in _dict(_read(path, {}).get("cau")).items():
        line, _, n = str(k).partition("#")
        if _num(line) is None or _num(n) is None or not isinstance(e, dict):
            continue
        res = _dict(e.get("ket_qua"))
        if e.get("bo") is True or _dict(e.get("tai_dung")).get("path") or (
                isinstance(e.get("file"), str) and res.get("kind") in EXT and res.get("stock_sha256") and _dict(res.get("stock_source"))):
            out[k] = e
    return out


def shots(row: dict) -> list[tuple[str, dict]]:
    """[("câu#vị trí", spec)] các shot stock của plan, theo thứ tự câu."""
    out = []
    for k, v in sorted(((k, v) for k, v in (row.get("media") or {}).items() if str(k).isdigit()), key=lambda kv: int(kv[0])):
        if isinstance(v, dict):
            out += [(f"{int(k)}#{j}", s) for j, s in enumerate([v, *(v.get("cuts") or [])])
                    if isinstance(s, dict) and s.get("provider") == "pexels" and s.get("kind") in EXT]
    return out


def line_of(key: str) -> int:
    return int(key.split("#")[0])


def _entry(spec: dict, got: dict) -> dict | None:
    """Mục sổ cho shot `spec` của plan khi kết quả chọn là `got` (có thể đã hạ xuống ảnh, tái dùng, hoặc bỏ)."""
    base = {"kind": spec.get("kind"), "query": spec.get("query")}
    if got.get("_drop"):
        return {**base, "bo": True}
    if got.get("stock_path"):
        packed = _pack(got["stock_path"])
        return {**base, "file": packed, "ket_qua": {k: got[k] for k in STOCK_FIELDS if k in got}} if packed else None
    if got.get("stock_fallback") == "reuse":
        return {**base, "tai_dung": {k: v for k, v in got.items() if k not in (MARK, "cuts")}}
    return None


# ---------------- tải lại đúng clip ----------------
def _duration(cut: dict) -> float:
    """Độ dài clip gốc suy từ đoạn cắt giữa clip (hf_stockvideo.cut_info)."""
    return 2 * float(cut.get("start") or 0) + float(cut.get("dur") or 0)


def _download(url: str) -> bytes:
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": stock_image.USER_AGENT})
    with urllib.request.urlopen(req, timeout=stock_image.TIMEOUT_S) as r:
        return r.read()


def refetch(entry: dict, dst: Path) -> bool:
    """File cache đã bị dọn: tải lại đúng file nguồn (URL + sha256 trong evidence) rồi cắt như lần đầu. Không chắc đúng clip thì False. Hồ sơ an toàn
    còn ghi UNSAFE/REVIEW_REQUIRED (hay bị hỏng) thì ném AssetSafetyBlockedError: không tải, không ghi đè phán quyết của người."""
    from tools import pexels_long as PL
    asset_safety.assert_asset_safe_for_assembly(dst)
    src = (entry.get("ket_qua") or {}).get("stock_source") or {}
    ev = src.get("evidence") or {}
    f = ev.get("file") or {}
    url, kind = str(f.get("source_url") or ""), entry["ket_qua"].get("kind")
    if not url.startswith("https://") or not f.get("source_sha256") or kind == "video" and not ev.get("cut"):
        return False
    try:
        raw = _download(url)
        if hashlib.sha256(raw).hexdigest() != f["source_sha256"]:
            return False
        data = raw if kind == "image" else PL._slow_video(raw, _duration(ev["cut"]), max_h=None if src.get("provider") == "pexels" else 1080)
    except (OSError, ValueError):
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, dst)                                     # bị ngắt giữa chừng không để lại file cụt mang tên thật
    asset_safety.write_asset_safety_record(dst, asset_safety.AssetSafetyStatus.SAFE, reason=f"tải lại đúng {ev.get('asset_id')}; đã dùng ở lần render trước",
                                           source="fetched_stock_no_content_review")
    side = dst.with_suffix(".source.json")
    if not side.is_file():
        side.write_text(json.dumps(src, ensure_ascii=False), encoding="utf-8")
    return True


# ---------------- dựng sổ từ hồ sơ cũ ----------------
@functools.lru_cache(maxsize=4096)                         # sanitize_query đọc lại file cấu hình mỗi lần gọi
def _cache_key(provider: str, kind: str, query: str, series: str) -> str:
    from hyperframes_bridge import sanitize_query
    return hashlib.sha256(f"{provider}|{kind}|{sanitize_query(query, series.upper())}".encode()).hexdigest()[:20]


def _from_chapters(cdir: Path) -> dict[str, dict]:
    out, base = {}, 0
    for txt in sorted(cdir.glob("ch*.txt"), key=lambda p: (len(p.stem), p.stem)):
        media = _read(txt.with_suffix(".media.json"), {})
        for key, s in shots({"media": media}):
            if s.get("stock_path"):
                kind = "video" if s.get("stock_fallback") == "image" else s["kind"]
                if e := _entry({"kind": kind, "query": s.get("query")}, s):
                    out[f"{line_of(key) + base}#{key.split('#')[1]}"] = e
        base += sum(1 for x in txt.read_text(encoding="utf-8").splitlines() if x.strip())
    return out


def _kind_of(plan_kind: str, got_kind: str) -> bool:
    """Shot plan ghi `plan_kind` có thể ra `got_kind`: cùng loại, hoặc hết clip nên hạ xuống ảnh cùng query."""
    return plan_kind == got_kind or (plan_kind, got_kind) == ("video", "image")


def _from_sidecars(row: dict, out_dir: Path, rid: str, final: bool) -> dict[str, dict]:
    """final: media_evidence của render.json (câu, id, file, sha); không thì `<id>.stock.json` (câu, kind, query, nhà, id). Tìm lại file trong cache.
    Mỗi clip ghép với đúng một shot của plan và mang khoá của shot ấy."""
    series, roots = str(row.get("series") or "fs"), _roots()
    proof: dict[tuple, dict] = {}
    for e in _read(out_dir / f"{rid}.render.json", {}).get("media_evidence") or []:
        if isinstance(e, dict) and e.get("source") in ("pexels", "pixabay", "coverr") and _num(e.get("line")) is not None:
            proof[(_num(e["line"]), str(e.get("asset_id")))] = e
    plan, free = shots(row), dict(shots(row))

    def take(line: int, ok) -> str | None:
        """Shot chưa ghép đầu tiên thoả `ok` ở đúng câu."""
        key = next((k for k, s in plan if k in free and line_of(k) == line and ok(s)), None)
        free.pop(key, None)
        return key
    found: list[tuple[int, str, str, str, str, str | None]] = []         # (câu, kind, query, nhà, id, khoá)
    if not final:
        for x in _read(out_dir / f"{rid}.stock.json", []):
            line = _num(x.get("line")) if isinstance(x, dict) else None
            if line is None or x.get("kind") not in EXT or not isinstance(x.get("query"), str) or not x.get("id"):
                continue
            key = (take(line, lambda s, x=x: s.get("query") == x["query"] and s["kind"] == x["kind"])
                   or take(line, lambda s, x=x: s.get("query") == x["query"] and _kind_of(s["kind"], x["kind"])))
            found.append((line, x["kind"], x["query"], str(x.get("provider") or "pexels"), str(x["id"]), key))
    else:                                                    # evidence không ghi query: suy từ khoá băm trong tên file cache
        for (line, ref), e in proof.items():
            prov, _, aid = ref.partition(":")
            name = Path(str((e.get("file") or {}).get("local") or ""))
            kind = next((k for k, x in EXT.items() if name.suffix == f".{x}"), None)
            if not kind:
                continue
            fits = lambda s: _kind_of(s["kind"], kind) and _cache_key(prov, kind, str(s.get("query")), series) == name.name.split("_")[0]  # noqa: B023, E731
            key = take(line, fits)
            spec = dict(plan)[key] if key else next((s for _, s in plan if fits(s)), None)       # câu đã dời số: vẫn biết query
            if spec:
                found.append((line, kind, str(spec["query"]), prov, aid, key))
    out: dict[str, dict] = {}
    taken = {k for *_, k in found if k}
    for line, kind, query, prov, aid, key in found:
        folder = roots["pexels_long"] if prov == "pexels" else roots["stock_video"] / prov
        f = folder / f"{_cache_key(prov, kind, query, series)}_{aid}.{EXT[kind]}"
        ev = proof.get((line, f"{prov}:{aid}")) or {}
        src = _read(f.with_suffix(".source.json"), {}) or (
            {"provider": prov, "id": aid, "page": ev.get("page_url", ""), "author": ev.get("author", ""), "query": query,
             "filename": f.name, "evidence": {k: v for k, v in ev.items() if k != "line"}} if ev else {})
        want = (ev.get("file") or {}).get("local_sha256") or ((src.get("evidence") or {}).get("file") or {}).get("local_sha256")
        sha = want or (_sha(f) if f.is_file() else None)
        if not src or not sha:
            continue
        down = kind == "image" and any(s["kind"] == "video" and s.get("query") == query for k, s in plan if k == key or not key)
        res = {"kind": kind, "query": query, "stock_sha256": sha, "stock_source": src, **({"stock_fallback": "image"} if down else {})}
        if not key:                                          # câu đã dời số: đánh số như hồ sơ chương để cùng một shot cũ mang cùng khoá
            n = 0
            while (key := f"{line}#{n}") in taken or key in out:
                n += 1
        out[key] = {"kind": "video" if down else kind, "query": query, "file": _pack(str(f)), "ket_qua": res}
    return out


def recover(row: dict, out_dir: Path, rid: str) -> dict[str, dict]:
    """Mục sổ dựng từ hồ sơ render cũ. render.json chỉ ghi khi cả video xong, nên là bộ clip Lead đã soát và thắng; stock.json với các
    chXX.media.json có thể thuộc một lượt chạy lại dở dang (L_bud_tyluuly 24/12: 106 câu khác bản đã đăng), chỉ dùng để lấp chỗ thiếu.
    Cùng clip thì lấy mục của chương: nó giữ đủ mọi trường (vibe...) nên khoá chương không đổi."""
    out_dir = Path(out_dir)
    chapters, got = _from_chapters(out_dir / f"{rid}_chapters"), {}
    clip = lambda k, e: (line_of(k), (e.get("ket_qua") or {}).get("stock_sha256"))  # noqa: E731
    full = {clip(k, e): e for k, e in chapters.items()}
    for k, e in _from_sidecars(row, out_dir, rid, final=True).items():
        got[k] = full.get(clip(k, e), e)
    for more in (chapters, _from_sidecars(row, out_dir, rid, final=False)):
        seen = {line_of(k) for k in got}                     # theo CÂU: có `cuts` thì chỉ số shot giữa hai hồ sơ có thể lệch
        got.update({k: e for k, e in more.items() if line_of(k) not in seen})
    return got


# ---------------- dùng lúc render ----------------
def parse_reselect(text: str | None) -> set[int] | None:
    """"het" -> None nghĩa là mọi câu; "12,40" -> {12, 40}; không truyền -> tập rỗng."""
    if text is None:
        return set()
    if str(text).strip().lower() in ("het", "tat-ca", "all"):
        return None
    try:
        lines = {int(x) for x in str(text).split(",")}
    except ValueError:
        raise ValueError('--chon-lai-stock nhận "het" hoặc danh sách câu, vd 12,40') from None
    return lines


class Freezer:
    """Dùng quanh `pexels_long.prepare`: row = fz.start(row) -> prepare(row, avoid | fz.avoid, on_pick=fz.pick) -> row = fz.finish(row)."""

    def __init__(self, out_dir: Path, rid: str, reselect: str | None = None):
        self.path, self.out_dir, self.rid = ledger_path(out_dir, rid), Path(out_dir), rid
        self.again = parse_reselect(reselect)
        self.old: dict[str, dict] = {}
        self.new: dict[str, dict] = {}
        self.spec: dict[str, dict] = {}                      # khoá -> {"kind","query"} của plan
        self.why: dict[str, str] = {}                        # khoá -> vì sao không dùng lại
        self.kept: list[str] = []
        self.moved: list[str] = []
        self.reloaded: list[str] = []
        self.picked: list[str] = []
        self.prev: dict[str, dict] = {}                      # khoá plan -> mục cũ ứng với nó
        self.dead: set[str] = set()                          # shot phải hạ hình vì nguồn đang chết
        self.avoid: set[str] = set()
        self.recovered = False

    def _match(self, plan: list[tuple[str, dict]]) -> dict[str, tuple[str, dict]]:
        """khoá plan -> (khoá sổ, mục): đúng câu trước, rồi cùng kind + query ở câu gần nhất."""
        same = lambda s, e: e.get("kind") == s.get("kind") and e.get("query") == s.get("query")  # noqa: E731
        got = {k: (k, self.old[k]) for k, s in plan if k in self.old and same(s, self.old[k])}
        free = {k: e for k, e in self.old.items() if k not in got}
        for k, s in plan:
            if k in got:
                continue
            near = sorted((abs(line_of(o) - line_of(k)), line_of(o), o) for o, e in free.items() if same(s, e))
            if near:
                o = near[0][2]
                got[k] = (o, free.pop(o))
        return got

    def _blocked(self, src: dict, channel: str, world) -> str | None:
        import hf_stockvideo
        from tools.long import media_blocklist as MB
        prov, aid = str(src.get("provider") or "pexels"), str(src.get("id"))
        if prov != "pexels":
            return hf_stockvideo.acceptable({**src, "provider": prov}, channel, world)
        if aid in MB.ids(channel, world) or f"pexels:{aid}" in MB.ids(channel, world):
            return "id bị chặn"
        text = " ".join(str(src.get(k) or "") for k in ("alt", "url", "page", "query_alt"))
        if (why := MB.caption_blocked(text, channel, world)):
            return why
        return f"tag cấm ({world}): {term}" if (term := hf_stockvideo.tag_reject(text, world)) else None

    def _shun(self, src: dict) -> None:
        if src.get("id"):
            prov = str(src.get("provider") or "pexels")
            self.avoid.add(str(src["id"]) if prov == "pexels" else f"{prov}:{src['id']}")

    def _reuse(self, spec: dict, e: dict, used: set[str], channel: str, world) -> tuple[str | None, bool]:
        """Chép kết quả cũ vào spec. (lý do không dùng được | None, có phải tải lại)."""
        if e.get("bo"):
            spec["_drop"] = True
            return None, False
        if e.get("tai_dung"):
            if not (Path(__file__).resolve().parents[2] / str(e["tai_dung"].get("path"))).is_file():
                return "ảnh tái dùng không còn", False
            keep = {k: spec[k] for k in ("at", "cuts", MARK) if k in spec}
            spec.clear()
            spec.update({**e["tai_dung"], **keep})
            return None, False
        res, f = e.get("ket_qua") or {}, cache_file(e.get("file"))
        src = res.get("stock_source") or {}
        if not f or not res.get("stock_sha256") or res.get("kind") not in EXT:
            return "mục sổ hỏng", False
        if why := self._blocked(src, channel, world):
            return why, False
        try:
            asset_safety.assert_asset_safe_for_assembly(f)
        except asset_safety.AssetSafetyBlockedError:         # không dùng clip này nữa; giữ nguyên hồ sơ, câu đi chọn clip khác
            self._shun(src)
            return "clip bị cổng an toàn chặn", False
        reload_ = not f.is_file()
        if reload_ and not refetch(e, f):
            return "file cache đã mất, không tải lại được đúng clip", False
        sha = _sha(f)
        if sha != res["stock_sha256"] and not reload_:
            now = ((_read(f.with_suffix(".source.json"), {}).get("evidence") or {}).get("file") or {}).get("local_sha256")
            if now != sha:                                   # khớp hồ sơ nguồn hiện tại = cùng id, tải và nén lại ở bài khác
                self._shun(src)                              # fetch hỏi cache trước và không so sha: không né thì nhận lại đúng file hỏng
                return "file cache đã bị đổi (sha khác)", False
        if sha in used:
            return "trùng clip với câu khác", False
        used.add(sha)
        spec.update({**res, "stock_path": str(f), "stock_sha256": sha})
        return None, reload_ or sha != res["stock_sha256"]

    def start(self, row: dict) -> dict:
        import copy

        from tools import pexels_long as PL
        row = copy.deepcopy(row)
        self.old = load_ledger(self.path)
        if not self.old:
            self.old = recover(row, self.out_dir, self.rid)
            self.recovered = bool(self.old)
        plan = shots(row)
        match = self._match(plan)
        self.prev = {k: e for k, (_, e) in match.items()}
        used = {s["stock_sha256"] for _, s in plan if s.get("stock_path") and s.get("stock_sha256")}
        channel, world = str(row.get("series", "fs")).lower(), PL.blocklist_world(row)
        for key, s in plan:
            s[MARK] = key
            self.spec[key] = {"kind": s.get("kind"), "query": s.get("query")}
            if s.get("stock_path"):
                continue                                     # Lead ghim tay trong plan: thắng sổ
            from_, e = match.get(key, (None, None))
            if self.again is None or line_of(key) in self.again:
                self.why[key] = "chủ động chọn lại"
                self._shun(((e or {}).get("ket_qua") or {}).get("stock_source") or {})      # cache được hỏi trước mạng: không né thì ra lại clip cũ
            elif e is None:
                self.why[key] = "đổi query" if any(line_of(o) == line_of(key) for o in self.old) else "câu mới"
            else:
                why, reloaded = self._reuse(s, e, used, channel, world)
                if why:
                    self.why[key] = why
                    continue
                self.new[key] = _entry(self.spec[key], s) or e
                (self.reloaded if reloaded else self.kept).append(key)
                if from_ != key:
                    self.moved.append(key)
        for v in (row.get("media") or {}).values():          # câu lần trước đã phải bỏ hình: bỏ tiếp, không hỏi mạng
            if isinstance(v, dict) and v.get("cuts"):
                v["cuts"] = [c for c in v["cuts"] if not (isinstance(c, dict) and c.get("_drop"))]
        for k in [k for k, v in (row.get("media") or {}).items() if isinstance(v, dict) and v.get("_drop")]:
            del row["media"][k]
        return row

    def pick(self, spec: dict, temporary: bool = False) -> None:
        """prepare vừa chọn xong một shot: ghi sổ ngay (mất mạng ở câu sau không làm mất câu này). temporary = phải hạ hình vì nguồn
        đang chết: không ghi, lần sau hỏi lại (mục cũ còn trong sổ để vẫn biết id nào cần né)."""
        key = spec.get(MARK)
        if key not in self.spec:
            return
        self.picked.append(key)
        if temporary:
            self.dead.add(key)
        if not temporary and (e := _entry(self.spec[key], spec)):
            self.new[key] = e
            self._save()

    def _save(self) -> None:
        # Mục cũ chưa tới lượt vẫn giữ, kể cả mục sắp thay: đứt giữa chừng mà mất nó thì lần sau không biết id hỏng để né
        keep = {k: e for k, e in self.prev.items() if k not in self.new and (k not in self.picked or k in self.dead)}
        cau = {k: v for k, v in sorted({**keep, **self.new}.items(), key=lambda kv: tuple(map(int, kv[0].split("#"))))}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"schema": 1, "cau": cau, "lan_cuoi": self.report()}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def finish(self, row: dict) -> dict:
        for v in (row.get("media") or {}).values():
            for s in [v, *(v.get("cuts") or [])] if isinstance(v, dict) else []:
                if isinstance(s, dict) and (key := s.pop(MARK, None)) and key not in self.new and key not in self.picked and s.get("stock_path"):
                    if e := _entry(self.spec[key], s):       # Lead ghim tay: vào sổ luôn
                        self.new[key] = e
        if self.new:
            self._save()
        return row

    def report(self) -> dict:
        lines = lambda keys: sorted({line_of(k) for k in keys})  # noqa: E731
        return {"giu": len(self.kept), "tai_lai": lines(self.reloaded), "doi": lines(self.why)}

    def lines(self) -> list[str]:
        """Dòng in cho Lead: chỉ các câu ở dòng cuối cần soát lại hình."""
        r, out = self.report(), []
        if self.recovered:
            out.append(f"stock: chưa có sổ đóng băng, dựng lại {len(self.old)} shot từ hồ sơ lần render trước")
        if self.old:
            out.append(f"stock đóng băng: giữ nguyên {r['giu']} shot, tải lại đúng clip {len(self.reloaded)}, chọn mới {len(self.why)}"
                       + (f"; {len(self.moved)} shot đi theo câu đã dời số" if self.moved else ""))
            groups: dict[str, list[str]] = {}
            for k, why in self.why.items():
                groups.setdefault(why, []).append(k)
            for why, keys in groups.items():
                out.append(f"   {why}: câu {', '.join(map(str, lines_of(keys)))}")
            if self.why:
                out.append(f"stock: CHỈ cần soát lại hình câu {', '.join(map(str, r['doi']))}")
        return out


def lines_of(keys) -> list[int]:
    return sorted({line_of(k) for k in keys})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("id")
    ap.add_argument("--write", action="store_true", help="ghi sổ dựng lại được (mặc định chỉ đếm, không tải mạng)")
    a = ap.parse_args(argv)
    from tools.long import media_plan as M
    out = M.DATA / "out"
    _, row = M.load(a.id)
    have = bool(load_ledger(ledger_path(out, a.id)))
    fz = Freezer(out, a.id)
    fz.old = load_ledger(ledger_path(out, a.id)) or recover(row, out, a.id)
    plan = shots(row)
    todo = [(k, s) for k, s in plan if not s.get("stock_path")]
    match = fz._match(todo)
    good = {k: v for k, v in match.items() if v[1].get("bo") or v[1].get("tai_dung")
            or (f := cache_file(v[1].get("file"))) and f.is_file() and _sha(f) == v[1]["ket_qua"]["stock_sha256"]}
    print(f"{a.id}: {len(plan)} shot stock, {len(plan) - len(todo)} đã ghim trong plan; {'sổ' if have else 'hồ sơ cũ'} cho lại {len(good)}/{len(todo)} shot còn lại")
    miss = lines_of(k for k, _ in todo if k not in match)
    lost = lines_of(k for k in match if k not in good)
    if miss:
        print(f"  không có trong hồ sơ, sẽ chọn mới: câu {', '.join(map(str, miss))}")
    if lost:
        print(f"  biết clip nhưng file cache mất hoặc đã đổi, sẽ thử tải lại: câu {', '.join(map(str, lost))}")
    if a.write and not have and fz.old:
        fz.spec = {k: {"kind": s.get("kind"), "query": s.get("query")} for k, s in plan}
        fz.prev = {k: e for k, (_, e) in match.items()}
        fz._save()
        print(f"  đã ghi {ledger_path(out, a.id).name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
