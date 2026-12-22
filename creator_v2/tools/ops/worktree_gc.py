"""Dọn worktree đã xong việc, an toàn với junction (#974).

    python tools/ops/worktree_gc.py [--repo <thư mục>] [--pr-json <file>] [--json]
    python tools/ops/worktree_gc.py --remote-branches [--ls-remote]
    python tools/ops/worktree_gc.py --apply --only <đường dẫn hoặc tên thư mục worktree> [--only ...]

Mặc định chỉ LIỆT KÊ (không ghi gì). Mỗi worktree in: nhánh, trạng thái PR (đã merge, đã đóng, đang mở,
không có PR), thay đổi chưa commit, file untracked, file ignored, junction hoặc symlink bên trong (trỏ vào trong
hay ra ngoài worktree), file sửa gần nhất, dung lượng, và kết luận ĐỦ ĐIỀU KIỆN hay BỎ QUA kèm lý do.

Trạng thái PR lấy từ GitHub MỘT lần (`gh pr list`, chỉ đọc), vì repo merge kiểu squash nên `git branch --merged`
không dùng được. Không gọi được `gh` thì mọi worktree là "không rõ PR" và không cái nào đủ điều kiện.
`--pr-json <file>` nạp danh sách PR từ file (cho test và khi không có mạng).

`--apply` BẮT BUỘC kèm `--only`; không có chế độ "dọn tất cả". Chỉ gỡ worktree đủ MỌI điều kiện: PR đã merge, cây
sạch, không untracked, không ignored (trừ junction/symlink), nhánh còn trên origin và commit cục bộ đã nằm trên đó,
không có file sửa trong 24 giờ qua, không phải checkout chính, mọi junction/symlink trỏ ra NGOÀI worktree.
Trình tự cho một đích:
  a. ghi lại từng junction/symlink: đích nó trỏ tới, số file/thư mục/link và tổng dung lượng của đích;
  b. tháo TỪNG link bằng lệnh chỉ gỡ chính cái link (os.rmdir cho junction, os.unlink cho symlink); không xoá
     đệ quy, không đi vào đích; sau mỗi link kiểm đích vẫn còn;
  c. quét lại worktree: còn reparse point nào thì DỪNG đích này;
  d. `git worktree remove <đường dẫn>` không kèm cờ ép; git từ chối thì dừng, in lý do;
  e. xoá nhánh cục bộ (nhánh đã có đủ trên origin, nên không mất commit nào);
  f. đếm lại đích ở bước a: phải bằng trước đó, lệch thì báo động đỏ, thoát mã 3.
Bước f so theo TẬP đường dẫn: đích mất mục là báo động; đích có thêm mục (job khác đang ghi) chỉ in thông tin.
Nên chạy `--apply` khi không có job nào đang ghi vào đích của junction. Chế độ liệt kê chạy lúc nào cũng được
nhưng chậm vì mỗi worktree một lần `git status`.
Nhánh đã bị xoá trên origin vẫn đủ điều kiện nếu HEAD cục bộ đúng bằng `headRefOid` của một PR đã merge của nhánh đó.
Mã thoát: 0 xong (kể cả có đích bị bỏ qua), 1 một bước thất bại, 2 dùng sai, 3 số liệu đích lệch.

`--remote-branches` chỉ liệt kê nhánh trên origin có PR đã merge. Công cụ này không xoá nhánh remote.
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field

GH_REPO = "nguyent0810/vietneu-tts"
GH_LIMIT = 5000
RECENT_HOURS = 24

FILE_ATTRIBUTE_REPARSE_POINT = 0x400
IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003
IO_REPARSE_TAG_SYMLINK = 0xA000000C

PR_LABEL = {"merged": "đã merge", "closed": "đã đóng, không merge", "open": "đang mở",
            "none": "không có PR", "unknown": "không rõ PR"}


# ---------------------------------------------------------------- git

def _text(b: bytes) -> str:
    return b.decode("utf-8", errors="surrogateescape")


def run_git(args: list[str], cwd: str) -> tuple[int, str, str]:
    """Chạy git (danh sách đối số, không qua shell). GIT_OPTIONAL_LOCKS=0 để `status` không làm mới index."""
    env = dict(os.environ)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, env=env)
    return p.returncode, _text(p.stdout), _text(p.stderr)


def parse_worktree_list(text: str) -> list[dict]:
    """Phân tích `git worktree list --porcelain`."""
    out: list[dict] = []
    cur: dict | None = None
    for line in text.splitlines():
        if not line.strip():
            if cur:
                out.append(cur)
            cur = None
            continue
        key, _, val = line.partition(" ")
        if key == "worktree":
            if cur:
                out.append(cur)
            cur = {"path": os.path.normpath(val), "head": "", "branch": None,
                   "detached": False, "bare": False, "locked": False, "prunable": False}
        elif cur is not None:
            if key == "HEAD":
                cur["head"] = val
            elif key == "branch":
                cur["branch"] = val[len("refs/heads/"):] if val.startswith("refs/heads/") else val
            elif key in ("detached", "bare", "locked", "prunable"):
                cur[key] = True
    if cur:
        out.append(cur)
    return out


def parse_status(raw: str) -> tuple[bool, list[str], list[str]]:
    """`git status --porcelain=v1 -z --ignored=traditional` -> (có sửa dở, untracked, ignored)."""
    modified = False
    untracked: list[str] = []
    ignored: list[str] = []
    toks = raw.split("\0")
    i = 0
    while i < len(toks):
        t = toks[i]
        i += 1
        if len(t) < 4:
            continue
        xy, path = t[:2], t[3:]
        if xy == "??":
            untracked.append(path)
        elif xy == "!!":
            ignored.append(path)
        else:
            modified = True
            if xy[0] in "RC" or xy[1] in "RC":
                i += 1  # đường dẫn gốc của đổi tên
    return modified, untracked, ignored


# ---------------------------------------------------------------- PR

def fetch_prs(repo: str = GH_REPO) -> list[dict] | None:
    """Hỏi GitHub một lần (chỉ đọc). None nếu không gọi được."""
    try:
        p = subprocess.run(["gh", "pr", "list", "--repo", repo, "--state", "all", "--json",
                            "number,state,headRefName,headRefOid", "--limit", str(GH_LIMIT)],
                           capture_output=True, timeout=180)
    except (OSError, subprocess.SubprocessError):
        return None
    if p.returncode != 0:
        return None
    try:
        data = json.loads(_text(p.stdout))
    except ValueError:
        return None
    if isinstance(data, list) and len(data) >= GH_LIMIT:
        print(f"CẢNH BÁO: gh trả đủ {GH_LIMIT} PR, có thể còn thiếu PR cũ.", file=sys.stderr)
    return data if isinstance(data, list) else None


def load_prs(path: str) -> list[dict] | None:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, list) else None


def pr_index(prs: list[dict] | None) -> dict[str, str] | None:
    """headRefName -> 'open' | 'merged' | 'closed'. Đang mở thắng, rồi đã merge, rồi đã đóng."""
    if prs is None:
        return None
    rank = {"open": 3, "merged": 2, "closed": 1}
    idx: dict[str, str] = {}
    for pr in prs:
        if not isinstance(pr, dict):
            continue
        head = pr.get("headRefName")
        st = str(pr.get("state", "")).lower()
        if not head or st not in rank:
            continue
        if rank[st] > rank.get(idx.get(head, ""), 0):
            idx[head] = st
    return idx


def merged_oids(prs: list[dict] | None) -> dict[str, set[str]]:
    """headRefName -> các headRefOid của PR ĐÃ MERGE. File PR cũ không có headRefOid thì trả rỗng."""
    out: dict[str, set[str]] = {}
    for pr in prs or []:
        if isinstance(pr, dict) and str(pr.get("state", "")).lower() == "merged":
            head, oid = pr.get("headRefName"), pr.get("headRefOid")
            if head and oid:
                out.setdefault(head, set()).add(str(oid))
    return out


# ---------------------------------------------------------------- link / quét cây

def classify_stat(st: os.stat_result) -> str | None:
    """Phân loại từ kết quả lstat (hoặc DirEntry.stat(follow_symlinks=False)).
    None nếu là file hay thư mục thường; 'symlink', 'junction', hoặc 'reparse' (reparse point lạ)."""
    if stat.S_ISLNK(st.st_mode):
        return "symlink"
    if getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT:
        tag = getattr(st, "st_reparse_tag", 0)
        if tag == IO_REPARSE_TAG_MOUNT_POINT:
            return "junction"
        if tag == IO_REPARSE_TAG_SYMLINK:
            return "symlink"
        return "reparse"
    return None


def classify_link(path: str) -> str | None:
    """Như classify_stat nhưng nhận đường dẫn. None nếu không đọc được."""
    try:
        return classify_stat(os.lstat(path))
    except OSError:
        return None


def _norm(p: str) -> str:
    return os.path.normcase(os.path.realpath(p))


def relation(wt: str, target: str) -> str:
    """Đích của link so với worktree: 'trong', 'chứa' (đích là cha của worktree) hoặc 'ngoài'."""
    w, t = _norm(wt), _norm(target)
    try:
        common = os.path.commonpath([w, t])
    except ValueError:  # khác ổ đĩa
        return "ngoài"
    if common == w:
        return "trong"
    if common == t:
        return "chứa"
    return "ngoài"


@dataclass
class Scan:
    files: int = 0
    dirs: int = 0
    links: int = 0
    bytes: int = 0
    newest: float = 0.0
    errors: list[str] = field(default_factory=list)
    link_paths: list[tuple[str, str]] = field(default_factory=list)  # (đường dẫn, loại)
    paths: set[str] = field(default_factory=set)  # đường dẫn tương đối của mọi mục; chỉ điền khi keep_paths

    def counts(self) -> tuple[int, int, int, int]:
        return (self.files, self.dirs, self.links, self.bytes)


def scan_tree(root: str, keep_paths: bool = False) -> Scan:
    """Duyệt cây KHÔNG đi theo junction/symlink/reparse point: link chỉ được đếm là một mục, không vào đích.
    Mỗi mục chỉ một lời gọi stat (DirEntry.stat, không theo link). Nếu chính `root` là link thì không duyệt (lỗi).
    keep_paths=True giữ tập đường dẫn tương đối của file, thư mục và link (dùng khi quét ĐÍCH của link)."""
    sc = Scan()
    if classify_link(root):
        sc.errors.append(f"{root} là link")
        return sc
    stack = [(root, "")]
    while stack:
        d, rel = stack.pop()
        try:
            with os.scandir(d) as it:
                entries = list(it)
        except OSError as e:
            sc.errors.append(f"{d}: {e}")
            continue
        for e in entries:
            erel = f"{rel}/{e.name}" if rel else e.name
            try:
                st = e.stat(follow_symlinks=False)
            except OSError as ex:
                sc.errors.append(f"{e.path}: {ex}")
                continue
            if keep_paths:
                sc.paths.add(erel)
            kind = classify_stat(st)
            if kind:
                sc.links += 1
                sc.link_paths.append((e.path, kind))
                continue
            if stat.S_ISDIR(st.st_mode):
                sc.dirs += 1
                stack.append((e.path, erel))
            else:
                sc.files += 1
                sc.bytes += st.st_size
                if st.st_mtime > sc.newest:
                    sc.newest = st.st_mtime
    return sc


def behind_link(root: str, rel: str) -> bool:
    """Đường dẫn `rel` (git báo, tính từ gốc worktree) có đi xuyên qua một link không (kể cả chính nó là link)?
    Nếu có thì nó là nội dung của ĐÍCH, không phải của worktree."""
    cur = root
    for part in rel.replace("\\", "/").split("/"):
        if not part:
            continue
        cur = os.path.join(cur, part)
        if classify_link(cur):
            return True
    return False


def has_real_content(path: str) -> bool:
    """Thư mục/file này có file thường nào không (không đi theo link)?"""
    if classify_link(path):
        return False
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if not stat.S_ISDIR(st.st_mode):
        return True
    sc = scan_tree(path)
    return sc.files > 0 or bool(sc.errors)


def remove_link_only(path: str, kind: str) -> None:
    """Gỡ CHÍNH cái link, không đụng đích. Junction và symlink thư mục trên Windows: os.rmdir; còn lại: os.unlink."""
    if kind == "junction" or (os.name == "nt" and os.path.isdir(path)):
        os.rmdir(path)
    else:
        os.unlink(path)


# ---------------------------------------------------------------- đánh giá một worktree

@dataclass
class LinkInfo:
    path: str
    rel: str
    kind: str
    target: str
    where: str  # trong | chứa | ngoài | hỏng
    exists: bool


@dataclass
class WtInfo:
    path: str
    branch: str | None
    head: str
    is_main: bool
    pr: str = "unknown"
    modified: bool = False
    untracked: int = 0
    ignored: int = 0
    links: list[LinkInfo] = field(default_factory=list)
    files: int = 0
    bytes: int = 0
    age_hours: float | None = None
    on_origin: bool | None = None
    head_in_merged_pr: bool = False
    reasons: list[str] = field(default_factory=list)

    @property
    def eligible(self) -> bool:
        return not self.reasons


@dataclass
class Ctx:
    main: str
    prs: dict[str, str] | None
    origin: dict[str, str]  # tên nhánh -> sha
    now: float
    merged_oids: dict[str, set[str]] = field(default_factory=dict)


def list_worktrees(repo: str) -> list[dict]:
    rc, out, err = run_git(["worktree", "list", "--porcelain"], cwd=repo)
    if rc != 0:
        raise RuntimeError(f"git worktree list lỗi: {err.strip()}")
    return parse_worktree_list(out)


def origin_branches(main: str, use_ls_remote: bool) -> dict[str, str]:
    """Nhánh trên origin -> sha. Mặc định đọc ref đã có ở máy; --ls-remote thì hỏi origin một lần."""
    res: dict[str, str] = {}
    if use_ls_remote:
        rc, out, err = run_git(["ls-remote", "--heads", "origin"], cwd=main)
        if rc != 0:
            raise RuntimeError(f"git ls-remote lỗi: {err.strip()}")
        for line in out.splitlines():
            sha, _, ref = line.partition("\t")
            if ref.startswith("refs/heads/"):
                res[ref[len("refs/heads/"):]] = sha.strip()
        return res
    rc, out, err = run_git(["for-each-ref", "--format=%(objectname) %(refname)", "refs/remotes/origin/"], cwd=main)
    if rc != 0:
        raise RuntimeError(f"git for-each-ref lỗi: {err.strip()}")
    pre = "refs/remotes/origin/"
    for line in out.splitlines():
        sha, _, ref = line.partition(" ")
        name = ref[len(pre):] if ref.startswith(pre) else ""
        if name and name != "HEAD":
            res[name] = sha
    return res


def evaluate(ctx: Ctx, entry: dict) -> WtInfo:
    path = entry["path"]
    is_main = os.path.normcase(path) == os.path.normcase(ctx.main)
    info = WtInfo(path=path, branch=entry["branch"], head=entry["head"], is_main=is_main)
    if is_main:
        info.reasons.append("checkout chính")
        return info
    if entry["bare"]:
        info.reasons.append("bare")
    if entry["locked"]:
        info.reasons.append("worktree đang bị khoá")
    if entry["prunable"] or not os.path.isdir(path):
        info.reasons.append("thư mục worktree không còn (prunable)")
        return info
    if classify_link(path):
        info.reasons.append("thư mục worktree là link")
        return info
    if entry["detached"] or not entry["branch"]:
        info.reasons.append("không có nhánh (HEAD rời)")

    # PR
    if ctx.prs is None:
        info.pr = "unknown"
    elif info.branch:
        info.pr = ctx.prs.get(info.branch, "none")
    if info.branch:
        if info.pr == "unknown":
            info.reasons.append("không rõ PR (không gọi được gh)")
        elif info.pr == "none":
            info.reasons.append("không có PR")
        elif info.pr == "open":
            info.reasons.append("PR đang mở")
        elif info.pr == "closed":
            info.reasons.append("PR đã đóng, không merge")

    # cây làm việc
    rc, out, err = run_git(["status", "--porcelain=v1", "-z", "--untracked-files=normal", "--ignored=traditional"],
                           cwd=path)
    real_untracked: list[str] = []
    real_ignored: list[str] = []
    if rc != 0:
        info.reasons.append(f"git status lỗi: {err.strip()[:80]}")
    else:
        modified, untracked, ignored = parse_status(out)
        info.modified = modified
        for rel in untracked:
            if not behind_link(path, rel) and has_real_content(os.path.join(path, rel.rstrip("/\\"))):
                real_untracked.append(rel)
        for rel in ignored:
            if not behind_link(path, rel) and has_real_content(os.path.join(path, rel.rstrip("/\\"))):
                real_ignored.append(rel)
        info.untracked, info.ignored = len(real_untracked), len(real_ignored)
        if modified:
            info.reasons.append("còn thay đổi chưa commit")
        if real_untracked:
            info.reasons.append("còn file untracked")
        if real_ignored:
            info.reasons.append("còn file ignored")

    # quét cây, tìm link
    sc = scan_tree(path)
    info.files, info.bytes = sc.files, sc.bytes
    if sc.newest:
        info.age_hours = max(0.0, (ctx.now - sc.newest) / 3600.0)
        if info.age_hours < RECENT_HOURS:
            info.reasons.append(f"có file sửa trong {RECENT_HOURS} giờ qua")
    if sc.errors:
        info.reasons.append("không đọc được hết cây worktree")
    for lp, kind in sorted(sc.link_paths):
        real = os.path.realpath(lp)
        exists = os.path.exists(real)
        where = relation(path, real) if exists else "hỏng"
        info.links.append(LinkInfo(path=lp, rel=os.path.relpath(lp, path), kind=kind, target=real,
                                   where=where, exists=exists))
        if kind == "reparse":
            info.reasons.append(f"reparse point lạ: {os.path.relpath(lp, path)}")
        elif where in ("trong", "chứa"):
            info.reasons.append(f"link {os.path.relpath(lp, path)} trỏ {'vào trong worktree' if where == 'trong' else 'vào thư mục chứa worktree'}")
        elif where == "hỏng":
            info.reasons.append(f"link {os.path.relpath(lp, path)} hỏng (đích không tồn tại)")

    # origin
    if info.branch:
        osha = ctx.origin.get(info.branch)
        info.on_origin = osha is not None
        in_pr = info.pr == "merged" and info.head in ctx.merged_oids.get(info.branch, ())
        info.head_in_merged_pr = in_pr
        if in_pr:
            pass  # commit cục bộ đúng là đầu của PR đã merge: không mất gì khi gỡ, dù nhánh origin đã xoá hay đổi
        elif osha is None:
            info.reasons.append("nhánh không còn trên origin")
        elif osha != info.head:
            rc2, _, _ = run_git(["merge-base", "--is-ancestor", info.head, osha], cwd=ctx.main)
            if rc2 == 1:
                info.reasons.append("có commit chưa lên origin")
            elif rc2 != 0:
                info.reasons.append("không kiểm được commit chưa lên origin (thiếu object, hãy fetch)")
    return info


def _inside(child: str, parent: str) -> bool:
    c, p = _norm(child), _norm(parent)
    try:
        return os.path.commonpath([c, p]) == p and c != p
    except ValueError:
        return False


def check_nested(info: WtInfo, entries: list[dict]) -> None:
    """Worktree lồng nhau: không gỡ cái chứa worktree khác (kể cả checkout chính). Chỉ so đường dẫn."""
    if info.is_main or not info.eligible:
        return
    for e in entries:
        if e["path"] != info.path and _inside(e["path"], info.path):
            info.reasons.append("chứa worktree khác bên trong")
            return


def evaluate_all(ctx: Ctx, entries: list[dict]) -> list[WtInfo]:
    infos = [evaluate(ctx, e) for e in entries]
    for i in infos:
        check_nested(i, entries)
    return infos


# ---------------------------------------------------------------- in ra

def fmt_size(n: int) -> str:
    if n >= 1 << 30:
        return f"{n / (1 << 30):.2f} GB"
    if n >= 1 << 20:
        return f"{n / (1 << 20):.1f} MB"
    return f"{n / 1024:.0f} KB"


def fmt_age(h: float | None) -> str:
    if h is None:
        return "không rõ"
    return f"{h:.1f} giờ trước" if h < 48 else f"{h / 24:.0f} ngày trước"


def print_info(i: WtInfo) -> None:
    print(f"- {i.path}")
    if i.is_main:
        print("    BỎ QUA: checkout chính")
        return
    org = "có" if i.on_origin else "không" if i.on_origin is False else "không rõ"
    if i.head_in_merged_pr and not i.on_origin:
        org += ", HEAD trùng PR đã merge"
    print(f"    nhánh: {i.branch or '(rời)'} | PR: {PR_LABEL.get(i.pr, i.pr)} | còn trên origin: {org}")
    print(f"    sửa dở: {'có' if i.modified else 'không'} | untracked: {i.untracked} | ignored: {i.ignored} | "
          f"file sửa gần nhất: {fmt_age(i.age_hours)} | dung lượng: {fmt_size(i.bytes)} ({i.files} file)")
    if i.links:
        for lk in i.links:
            print(f"    link {lk.kind}: {lk.rel} -> {lk.target} ({lk.where})")
    else:
        print("    link: không")
    print("    " + ("ĐỦ ĐIỀU KIỆN" if i.eligible else "BỎ QUA: " + "; ".join(i.reasons)))


def summarize(infos: list[WtInfo]) -> tuple[int, int]:
    ok = [i for i in infos if i.eligible]
    return len(ok), sum(i.bytes for i in ok)


# ---------------------------------------------------------------- --apply

def match_only(entries: list[dict], only: list[str]) -> tuple[list[dict], list[str]]:
    """Khớp `--only` với đường dẫn (đầy đủ) hoặc tên thư mục, chỉ trên danh sách entries (không đánh giá).
    Trùng tên thì từ chối, đòi đường dẫn đầy đủ."""
    chosen: list[dict] = []
    errors: list[str] = []
    for o in only:
        full = [e for e in entries if os.path.normcase(os.path.abspath(e["path"])) == os.path.normcase(os.path.abspath(o))]
        if not full:
            base = os.path.normcase(os.path.basename(o.rstrip("/\\")))
            full = [e for e in entries if os.path.normcase(os.path.basename(e["path"])) == base]
        if not full:
            errors.append(f"--only {o}: không khớp worktree nào")
        elif len(full) > 1:
            errors.append(f"--only {o}: khớp {len(full)} worktree, dùng đường dẫn đầy đủ")
        elif full[0] not in chosen:
            chosen.append(full[0])
    return chosen, errors


def apply_one(ctx: Ctx, entries: list[dict], target_path: str) -> int:
    """Gỡ một worktree theo trình tự a..f ở docstring. Trả mã thoát: 0, 1 (thất bại), 3 (số liệu lệch)."""
    entry = next((e for e in entries if e["path"] == target_path), None)
    if entry is None:
        print(f"BỎ QUA {target_path}: không còn trong danh sách worktree")
        return 0
    info = evaluate(ctx, entry)  # đánh giá lại đúng một đích ngay trước khi gỡ
    check_nested(info, entries)
    if not info.eligible:
        print(f"BỎ QUA {info.path}: " + "; ".join(info.reasons))
        return 0
    print(f"GỠ {info.path} (nhánh {info.branch})")

    # a. ghi lại đích của từng link
    inventory: list[tuple[LinkInfo, Scan]] = []
    for lk in info.links:
        before = scan_tree(lk.target, keep_paths=True) if os.path.isdir(lk.target) else _scan_file(lk.target)
        if before.errors:
            print(f"  DỪNG: không đọc được hết đích của {lk.rel}: {before.errors[0]}")
            return 1
        print(f"  ghi lại đích {lk.rel} -> {lk.target}: {before.files} file, {before.dirs} thư mục, "
              f"{before.links} link, {fmt_size(before.bytes)}")
        inventory.append((lk, before))

    # b. tháo từng link
    for lk, _ in inventory:
        kind_now = classify_link(lk.path)
        if kind_now != lk.kind or os.path.normcase(os.path.realpath(lk.path)) != os.path.normcase(lk.target):
            print(f"  DỪNG: {lk.rel} đã đổi so với lúc ghi lại, không gỡ")
            return 1
        try:
            remove_link_only(lk.path, lk.kind)
        except OSError as e:
            print(f"  DỪNG: không gỡ được link {lk.rel}: {e}")
            return 1
        print(f"  đã gỡ link {lk.rel} (đích giữ nguyên; muốn nối lại: trỏ {lk.rel} về {lk.target})")
        if not os.path.exists(lk.target):
            print(f"  BÁO ĐỘNG ĐỎ: đích {lk.target} không còn sau khi gỡ link {lk.rel}")
            return 3

    # c. quét lại, không còn link nào
    sc = scan_tree(info.path)
    if sc.link_paths or sc.errors:
        left = ", ".join(os.path.relpath(p, info.path) for p, _ in sc.link_paths) or sc.errors[0]
        print(f"  DỪNG: worktree còn link/lỗi quét sau khi tháo: {left}")
        return 1

    # d. git worktree remove (không cờ ép)
    rc, out, err = run_git(["worktree", "remove", info.path], cwd=ctx.main)
    if rc != 0:
        print(f"  DỪNG: git từ chối gỡ worktree: {(err or out).strip()}")
        return 1
    print("  đã gỡ worktree")

    # e. xoá nhánh cục bộ (đã kiểm: tip nằm trên origin; -D vì squash làm git không thấy là "đã merge")
    code = 0
    if info.branch:
        rc, cur, _ = run_git(["rev-parse", "--verify", f"refs/heads/{info.branch}"], cwd=ctx.main)
        if rc == 0 and cur.strip() == info.head:
            rc, out, err = run_git(["branch", "-D", info.branch], cwd=ctx.main)
            if rc != 0:
                print(f"  CẢNH BÁO: không xoá được nhánh cục bộ: {(err or out).strip()}")
                code = 1
            else:
                print(f"  đã xoá nhánh cục bộ {info.branch}")
        else:
            print("  nhánh cục bộ đã đổi hoặc không còn, không xoá")

    # f. quét lại đích, so theo TẬP đường dẫn: mục mất là lỗi; mục thêm (job khác ghi) và byte đổi thì không
    for lk, before in inventory:
        after = scan_tree(lk.target, keep_paths=True) if os.path.isdir(lk.target) else _scan_file(lk.target)
        for er in after.errors[:3]:
            print(f"  lưu ý: lúc quét lại đích có lỗi đọc: {er}")
        lost = before.paths - after.paths
        added = after.paths - before.paths
        if lost:
            print(f"  BÁO ĐỘNG ĐỎ: đích {lk.target} mất {len(lost)} mục sau khi gỡ. Ví dụ (tối đa 10):")
            for x in sorted(lost)[:10]:
                print(f"    - {x}")
            print("  Nếu có job đang chạy tự xoá file tạm trong đích thì kiểm các ví dụ này bằng tay. "
                  "DỪNG NGAY và báo Lead.")
            return 3
        if added:
            print(f"  đích {lk.rel} có thêm {len(added)} mục, có job khác đang ghi")
        print(f"  đích {lk.rel} không mất mục nào ({len(before.paths)} mục lúc ghi lại)")
    return code


def _scan_file(path: str) -> Scan:
    sc = Scan()
    try:
        st = os.lstat(path)
    except OSError as e:
        sc.errors.append(f"{path}: {e}")
        return sc
    sc.files = 1
    sc.bytes = st.st_size
    sc.paths.add(".")
    return sc


# ---------------------------------------------------------------- main

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Liệt kê và (khi được phép) gỡ worktree đã merge, an toàn với junction.")
    ap.add_argument("--repo", default=".", help="thư mục bất kỳ của repo (mặc định: thư mục hiện tại)")
    ap.add_argument("--pr-json", help="nạp danh sách PR từ file thay vì gọi gh")
    ap.add_argument("--gh-repo", default=GH_REPO, help="repo GitHub để hỏi PR")
    ap.add_argument("--ls-remote", action="store_true", help="hỏi origin bằng git ls-remote thay vì đọc ref có sẵn")
    ap.add_argument("--json", action="store_true", help="in JSON (chế độ liệt kê)")
    ap.add_argument("--remote-branches", action="store_true",
                    help="liệt kê nhánh trên origin có PR đã merge (không xoá gì)")
    ap.add_argument("--apply", action="store_true", help="gỡ worktree đủ điều kiện; bắt buộc kèm --only")
    ap.add_argument("--only", action="append", default=[], metavar="ĐÍCH",
                    help="đường dẫn hoặc tên thư mục worktree cần gỡ (lặp lại được)")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    a = ap.parse_args(argv)
    if a.apply and not a.only:
        ap.error("--apply bắt buộc kèm --only <worktree>; không có chế độ dọn tất cả")
    if a.only and not a.apply:
        ap.error("--only chỉ dùng với --apply")
    if a.apply and (a.json or a.remote_branches):
        ap.error("--apply không dùng chung với --json hay --remote-branches")

    try:
        entries = list_worktrees(a.repo)
    except (RuntimeError, OSError) as e:
        print(f"LỖI: {e}", file=sys.stderr)
        return 1
    if not entries:
        print("LỖI: không có worktree nào", file=sys.stderr)
        return 1
    main_path = entries[0]["path"]

    prs_raw = load_prs(a.pr_json) if a.pr_json else fetch_prs(a.gh_repo)
    prs = pr_index(prs_raw)
    if prs is None:
        print("CẢNH BÁO: không lấy được danh sách PR, mọi worktree sẽ là 'không rõ PR' và bị bỏ qua.", file=sys.stderr)
    try:
        origin = origin_branches(main_path, a.ls_remote)
    except (RuntimeError, OSError) as e:
        print(f"LỖI: {e}", file=sys.stderr)
        return 1

    if a.remote_branches:
        if prs is None:
            print("LỖI: cần danh sách PR để liệt kê nhánh remote", file=sys.stderr)
            return 1
        names = sorted(n for n in origin if n != "main" and prs.get(n) == "merged")
        print(f"Nhánh trên origin: {len(origin)}; có PR đã merge (và không có PR mở cùng nhánh): {len(names)}")
        for n in names:
            print(f"  {n}")
        print("Chỉ liệt kê. Xoá nhánh remote và bật tự xoá sau merge là quyết định của chủ kênh.")
        return 0

    ctx = Ctx(main=main_path, prs=prs, origin=origin, now=time.time(), merged_oids=merged_oids(prs_raw))

    if a.apply:
        chosen, errors = match_only(entries, a.only)
        for e in errors:
            print(f"LỖI: {e}", file=sys.stderr)
        code = 2 if errors else 0
        for i in chosen:
            c = apply_one(ctx, entries, i["path"])
            code = max(code, c) if c != 3 and code != 3 else 3
            if c == 3:
                print("Dừng toàn bộ vì số liệu đích lệch.")
                break
        return code

    infos = evaluate_all(ctx, entries)
    n_ok, size_ok = summarize(infos)
    if a.json:
        print(json.dumps({"worktrees": [{**asdict(i), "eligible": i.eligible, "verdict":
                                          "ĐỦ ĐIỀU KIỆN" if i.eligible else "BỎ QUA: " + "; ".join(i.reasons)}
                                         for i in infos],
                          "eligible": n_ok, "reclaim_bytes": size_ok}, ensure_ascii=False, indent=1))
        return 0
    for i in infos:
        print_info(i)
    print(f"Tổng: {len(infos)} worktree; đủ điều kiện {n_ok}; ước giải phóng {fmt_size(size_ok)} (chưa tính đích của link).")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # console Windows cp1252 không in được tiếng Việt
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
