"""`python -m intel pr`: một PR cuốn chiếu `intel/daily` chở báo cáo công khai lên `docs/intel/` (plan mục 4.1, T4).

Mỗi lượt:
1. Đọc `$INTEL_HOME/outbox/public/` (CHỈ thư mục này; `outbox/private/` và hộp thư video hot `inbox/` không bao giờ được
   đọc để chép; cổng đường dẫn còn chặn mọi `inbox/`, `hot/`, `videos/`, `summary.{json,md}`, `status.json` dưới docs/intel/).
2. Kho nháp trần `$INTEL_HOME/prwork/repo.git` (không đụng bản clone chạy code): fetch nông, không tải blob, `origin/main`.
3. Ngày nào có file khác/thiếu trên main là ngày chờ. Dựng lại nhánh từ `origin/main`, mỗi ngày một commit
   (`intel: báo cáo <ngày>`), `latest/` đi cùng commit cuối. Dựng bằng plumbing (index tạm), không cần working tree.
4. Cổng trước push: mọi đường dẫn đổi so với `origin/main` phải nằm trong `docs/intel/`; file mới không có bí mật.
   Trượt cổng thì dừng, không push gì.
5. `push --force-with-lease`, rồi mở PR (chưa có) hoặc sửa tiêu đề/thân (đã có).
6. Chỉ khi chạy với `--merge` (PO duyệt 14/12, #778): kiểm thuật toán trên CHÍNH danh sách file GitHub báo cho PR
   (`auto_merge`), đạt hết thì merge (kiểu "merge", ghim sha đỉnh); trượt thì gắn nhãn `intel-hold` + một bình luận chỉ
   ghi TÊN cổng trượt, PR để mở, mã thoát 4. PR đã mang nhãn `intel-hold` thì máy không merge nữa: Lead gỡ nhãn để thử lại.
   Không có LLM nào trong cổng này.

Không bao giờ approve hay đóng PR, không xoá nhánh: client REST chỉ cho phép đúng các đường trong `_ALLOWED` (liệt kê/
tạo/sửa tiêu đề-thân PR, đọc commit/file/trạng thái PR, merge kiểu "merge", gắn nhãn `intel-hold`, bình luận), mỗi đường
một tập khoá payload cố định; mọi thứ khác bị chặn ngay trong `GitHub._call`.

PR mở quá 7 ngày mà ngày chờ cũ nhất cũng quá 7 ngày: ngừng thêm commit. Có `--merge` thì thử kiểm + merge PR đó
trước (đạt cổng là merge, không ghi thân tạm dừng); không merge được (hoặc không `--merge`) thì chỉ sửa thân PR thành
"tạm dừng, chờ Lead" rồi dừng lượt, không bao giờ vừa ghi tạm dừng vừa merge.
Nhánh có commit không phải của máy (vd Lead ghi `decisions.jsonl` lên nhánh PR): không ghi đè, dừng với mã 3.

Token (`INTEL_GH_TOKEN`) chỉ đi qua biến môi trường: git đọc bằng `GIT_ASKPASS` (script tạm đọc biến môi trường, không
chứa token), REST dùng header `Authorization: Bearer`. Không nằm trong URL remote, không vào `.git/config`. Mọi chữ in ra
đi qua `_clean` (redact.scrub + thay chuỗi token thô).
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import stat
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from ..redact import findings, scrub

BRANCH = "intel/daily"
BASE = "main"
PREFIX = "docs/intel/"
PAUSE_DAYS = 7
MAX_COMMIT_PAGES = 3                       # 300 commit: quá trần 250 của API thì coi như không kiểm được
BOT_NAME = "intel-bot"
BOT_EMAIL = "intel-bot@users.noreply.github.com"
DEFAULT_REPO = "nguyent0810/vietneu-tts"
DEFAULT_API = "https://api.github.com"
VN = timezone(timedelta(hours=7))          # Việt Nam không có giờ mùa hè
DAY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
KENH_RE = re.compile(r"^[a-z0-9_]+$")
RAW_HOT_PARTS = frozenset({"inbox", "hot", "videos"})          # hộp thư video hot không bao giờ lên docs/intel/
RAW_HOT_FILES = frozenset({"summary.json", "summary.md", "status.json", "state.json", "plan.json"})
COMMIT_RE = re.compile(r"^intel: báo cáo (\d{4}-\d{2}-\d{2})$")
SECRET_SCAN = Path(__file__).resolve().parents[2] / "scripts" / "secret_scan.py"
HOLD_LABEL = "intel-hold"
MAX_FILE_BYTES = 512 * 1024                # một file báo cáo lớn nhất hiện ~60 KB
MAX_TOTAL_BYTES = 4 * 1024 * 1024
MAX_FILE_PAGES = 30                        # /pulls/N/files: GitHub trả tối đa 3.000 file
MERGEABLE_POLLS = 6                        # GitHub tính `mergeable` bất đồng bộ: hỏi lại tối đa 6 lần
MERGEABLE_WAIT = 10.0
# Biến môi trường chứa bí mật: giá trị thô của chúng không được nằm trong file sắp merge.
SECRET_ENV = ("INTEL_GH_TOKEN", "INTEL_YT_API_KEY", "CF_AI_TOKEN", "CF_ACCOUNT_ID")

EXIT_OK, EXIT_ERROR, EXIT_CONFIG, EXIT_GUARD, EXIT_HOLD = 0, 1, 2, 3, 4


class PrError(RuntimeError):
    """Lỗi chạy (git, mạng). Thông điệp đã che bí mật."""


class GuardError(PrError):
    """Cổng an toàn chặn: không push, không sửa PR."""


@dataclass
class Settings:
    home: Path
    token: str
    repo: str = DEFAULT_REPO
    api: str = DEFAULT_API
    remote: str = ""
    today: date | None = None
    dry_run: bool = False
    log: Callable[[str], None] = print
    merge: bool = False                                     # --merge: tự merge sau kiểm thuật toán
    secrets: tuple[str, ...] = ()                           # giá trị bí mật khác (khoá API...) để soát nội dung
    sleep: Callable[[float], None] = time.sleep

    def __post_init__(self):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.repo):
            raise PrError(f"repo sai dạng: {self.repo!r}")
        self.remote = self.remote or f"https://github.com/{self.repo}.git"
        if "@" in self.remote.split("://", 1)[-1].split("/", 1)[0]:
            raise PrError("URL remote không được chứa thông tin đăng nhập")
        self.today = self.today or datetime.now(VN).date()

    @classmethod
    def from_env(cls, env: dict | None = None, **overrides) -> "Settings":
        env = os.environ if env is None else env
        from .. import config
        values = {"home": config.home(env), "token": env.get("INTEL_GH_TOKEN", ""),
                  "repo": env.get("INTEL_GH_REPO") or DEFAULT_REPO, "api": env.get("INTEL_GH_API") or DEFAULT_API,
                  "remote": env.get("INTEL_GH_REMOTE") or "",
                  "secrets": tuple(v for v in ((env.get(name) or "").strip() for name in SECRET_ENV) if v)}
        values.update({key: value for key, value in overrides.items() if value is not None})
        return cls(**values)


def _cleaner(token: str) -> Callable[[object], str]:
    def clean(text: object) -> str:
        out = scrub(text)
        return out.replace(token, "***") if token else out
    return clean


# ---------------------------------------------------------------- outbox

@dataclass
class Outbox:
    days: dict[str, list[tuple[Path, str]]] = field(default_factory=dict)   # ngày -> [(file nguồn, đường dẫn repo)]
    latest: list[tuple[Path, str]] = field(default_factory=list)
    private_days: set[str] = field(default_factory=set)


def _regular(path: Path) -> bool:
    """File thường, không phải symlink (symlink có thể trỏ sang private/ hay file bí mật)."""
    try:
        return stat.S_ISREG(path.lstat().st_mode)
    except OSError:
        return False


def scan_outbox(home: Path) -> Outbox:
    """Chỉ duyệt `outbox/public/daily/YYYY/MM/<ngày>.{md,json}`, `outbox/public/brief/<ngày>.md`, `outbox/public/latest/<kênh>.md` và
    `outbox/public/agent/<kênh>.{md,json}` (đi cùng latest, vào `docs/intel/agent/`).
    `outbox/private/` chỉ được nhìn tên file để ghi "có bản riêng tư: có/không", không bao giờ đọc nội dung."""
    public = home / "outbox" / "public"
    box = Outbox()
    daily = public / "daily"
    if daily.is_dir() and not daily.is_symlink():
        for path in sorted(daily.glob("*/*/*")):
            stem, suffix = path.stem, path.suffix
            match = DAY_RE.match(stem)
            if suffix not in (".md", ".json") or not match or not _regular(path):
                continue
            year, month = path.parent.parent.name, path.parent.name
            if (year, month) != match.group(1, 2) or path.parent.is_symlink() or path.parent.parent.is_symlink():
                continue
            try:
                date.fromisoformat(stem)
            except ValueError:
                continue
            box.days.setdefault(stem, []).append((path, f"{PREFIX}daily/{year}/{month}/{path.name}"))
    brief = public / "brief"                     # bản tin tư vấn (`intel brief`): public/brief/<ngày>.md, đi cùng ngày đó
    if brief.is_dir() and not brief.is_symlink():
        for path in sorted(brief.glob("*.md")):
            if not DAY_RE.match(path.stem) or not _regular(path):
                continue
            try:
                date.fromisoformat(path.stem)
            except ValueError:
                continue
            box.days.setdefault(path.stem, []).append((path, f"{PREFIX}brief/{path.name}"))
    latest = public / "latest"
    if latest.is_dir() and not latest.is_symlink():
        for path in sorted(latest.glob("*.md")):
            if KENH_RE.match(path.stem) and _regular(path):
                box.latest.append((path, f"{PREFIX}latest/{path.name}"))
    agent = public / "agent"                     # gói agent: public/agent/<kênh>.{json,md} -> docs/intel/agent/
    if agent.is_dir() and not agent.is_symlink():
        for path in sorted(agent.glob("*")):
            if path.suffix in (".md", ".json") and KENH_RE.match(path.stem) and _regular(path):
                box.latest.append((path, f"{PREFIX}agent/{path.name}"))
    private = home / "outbox" / "private"
    if private.is_dir():
        box.private_days = {p.stem for p in private.glob("*.json") if DAY_RE.match(p.stem)}
    return box


# ---------------------------------------------------------------- git

class Git:
    """Kho nháp trần, partial clone (blob:none) + nông. Token chỉ qua GIT_ASKPASS."""

    def __init__(self, settings: Settings, clean: Callable[[object], str]):
        self.dir = settings.home / "prwork" / "repo.git"
        self.settings, self.clean = settings, clean
        self._askdir = Path(tempfile.mkdtemp(prefix="intel_askpass_"))
        askpass = self._askdir / "askpass.sh"
        # Script KHÔNG chứa token: đọc biến môi trường lúc git gọi.
        askpass.write_text('#!/bin/sh\ncase "$1" in\n  Username*) echo x-access-token ;;\n'
                           '  *) printf \'%s\\n\' "$INTEL_GH_TOKEN" ;;\nesac\n', encoding="utf-8")
        askpass.chmod(0o700)
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env.update({
            "INTEL_GH_TOKEN": settings.token, "GIT_ASKPASS": str(askpass), "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_NAME": BOT_NAME, "GIT_AUTHOR_EMAIL": BOT_EMAIL,
            "GIT_COMMITTER_NAME": BOT_NAME, "GIT_COMMITTER_EMAIL": BOT_EMAIL,
            "LC_ALL": "C",
        })

    def close(self) -> None:
        for path in self._askdir.iterdir():
            path.unlink()
        self._askdir.rmdir()

    def __call__(self, *args: str, input: bytes | None = None, env: dict | None = None, check: bool = True,
                 rc: bool = False):
        cmd = ["git", "-c", "credential.helper=", "-c", "core.askPass=" + self.env["GIT_ASKPASS"],
               "--git-dir", str(self.dir), *args]
        proc = subprocess.run(cmd, input=input, capture_output=True, env={**self.env, **(env or {})}, timeout=600)
        if check and proc.returncode != 0:
            err = proc.stderr.decode("utf-8", "replace").strip()
            raise PrError(self.clean(f"git {args[0]} lỗi ({proc.returncode}): {err}"))
        if rc:
            return proc.returncode
        return proc.stdout.decode("utf-8", "replace")

    def blob(self, sha: str) -> bytes:
        """Nội dung thô của một blob (không giải mã utf-8 kiểu 'replace' như __call__)."""
        cmd = ["git", "-c", "credential.helper=", "-c", "core.askPass=" + self.env["GIT_ASKPASS"],
               "--git-dir", str(self.dir), "cat-file", "blob", sha]
        proc = subprocess.run(cmd, capture_output=True, env=self.env, timeout=600)
        if proc.returncode != 0:
            raise PrError(self.clean(f"git cat-file blob {sha[:12]} lỗi ({proc.returncode})"))
        return proc.stdout

    def setup(self) -> None:
        if not (self.dir / "HEAD").is_file():
            self.dir.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "init", "-q", "--bare", str(self.dir)], check=True, capture_output=True, env=self.env)
            for key, value in (("core.repositoryformatversion", "1"), ("extensions.partialClone", "origin"),
                               ("remote.origin.promisor", "true"), ("remote.origin.partialclonefilter", "blob:none")):
                self("config", key, value)
        self("config", "remote.origin.url", self.settings.remote)   # URL không token, đặt lại mỗi lượt

    def fetch(self) -> str | None:
        """Fetch nông main (+ nhánh PR nếu có). Trả sha của nhánh PR trên remote (None nếu chưa có)."""
        out = self("ls-remote", "origin", f"refs/heads/{BASE}", f"refs/heads/{BRANCH}")
        heads = {ref: sha for sha, ref in (line.split("\t", 1) for line in out.splitlines() if "\t" in line)}
        if f"refs/heads/{BASE}" not in heads:
            raise PrError(f"remote không có nhánh {BASE}")
        refspecs = [f"+refs/heads/{BASE}:refs/remotes/origin/{BASE}"]
        branch_sha = heads.get(f"refs/heads/{BRANCH}")
        if branch_sha:
            refspecs.append(f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}")
        else:
            self("update-ref", "-d", f"refs/remotes/origin/{BRANCH}", check=False)
        self("fetch", "-q", "--no-tags", "--depth=1", "--filter=blob:none", "origin", refspecs[0])
        if branch_sha:
            # Lấy đủ lịch sử nhánh PR tới chỗ nó tách khỏi main (không hơn): kiểm được từng commit và gốc của nhánh.
            try:
                self("fetch", "-q", "--no-tags", f"--shallow-exclude=refs/heads/{BASE}", "--filter=blob:none",
                     "origin", refspecs[1])
            except PrError as exc:
                text = str(exc)
                if "no commits selected" in text:
                    # Mọi commit của nhánh đã nằm trong main (PR cũ đã merge): không có gì để kiểm.
                    self("update-ref", "-d", f"refs/remotes/origin/{BRANCH}", check=False)
                elif "shallow info" in text and self._merged_into_base(refspecs):
                    # git 2.43 trên Oracle báo "error processing shallow info" thay vì "no commits selected" khi nhánh
                    # đã merge (08–09/12 bot dừng 2 ngày). Chỉ coi là đã merge khi kiểm thật bằng merge-base.
                    self("update-ref", "-d", f"refs/remotes/origin/{BRANCH}", check=False)
                else:
                    raise
        return branch_sha

    def _merged_into_base(self, refspecs: list[str], depth: int = 300) -> bool:
        """Đỉnh nhánh PR có nằm trong main không? Kiểm trong một repo trần TẠM, mới tinh (không mang file shallow cũ, nơi
        git 2.43/2.56 báo "error processing shallow info"): fetch `--depth` cả main lẫn nhánh rồi `merge-base --is-ancestor`.
        Không chắc (lỗi fetch, lịch sử sâu hơn `depth`) -> False để người gọi dừng, không đoán. Repo tạm dời vào prwork/old."""
        tmp = Path(tempfile.mkdtemp(prefix="merged_", dir=str(self.dir.parent)))
        base = ["git", "-c", "credential.helper=", "-c", "core.askPass=" + self.env["GIT_ASKPASS"], "--git-dir", str(tmp)]

        def git(*args: str) -> int:
            proc = subprocess.run([*base, *args], capture_output=True, env=self.env, timeout=600)
            return proc.returncode
        try:
            if subprocess.run(["git", "init", "-q", "--bare", str(tmp)], capture_output=True, env=self.env).returncode:
                return False
            if git("fetch", "-q", "--no-tags", f"--depth={depth}", "--filter=blob:none", self.settings.remote, *refspecs):
                return False
            return git("merge-base", "--is-ancestor", f"refs/remotes/origin/{BRANCH}", f"refs/remotes/origin/{BASE}") == 0
        finally:
            old = self.dir.parent / "old"
            old.mkdir(exist_ok=True)
            tmp.rename(old / tmp.name)

    def branch_commits(self, main_ref: str, branch_ref: str) -> list[dict]:
        """Commit có trên nhánh PR mà không có trên main, mới trước cũ: sha, email tác giả/committer, cha thật, tiêu đề.
        Cha đọc từ chính object commit (commit ở biên nông bị git coi là gốc nhưng object vẫn ghi cha)."""
        if not self("rev-parse", "--verify", "-q", branch_ref, check=False).strip():
            return []
        out = self("log", "-z", "--format=%H%x01%ae%x01%ce%x01%s", branch_ref, "--not", main_ref)
        commits = []
        for record in filter(None, out.split("\0")):
            sha, author, committer, subject = record.strip("\n").split("\x01", 3)
            raw = self("cat-file", "commit", sha)
            parents = [line.split()[1] for line in raw.split("\n\n", 1)[0].splitlines() if line.startswith("parent ")]
            commits.append({"sha": sha, "author": author, "committer": committer, "subject": subject,
                            "parents": parents})
        return commits

    def blobs(self, ref: str, prefix: str) -> dict[str, str]:
        out = self("ls-tree", "-r", "-z", "--full-tree", ref, "--", prefix)
        result = {}
        for entry in filter(None, out.split("\0")):
            meta, path = entry.split("\t", 1)
            result[path] = meta.split()[2]
        return result

    def touched(self, base_ref: str, tip: str) -> list[str]:
        """Mọi đường dẫn mà TỪNG commit trong base..tip chạm tới (không chỉ diff ròng).

        So từng commit với cha THẬT ghi trong object commit, không dùng `git log --name-only`: ở repo nông, commit
        biên bị git coi là gốc và git 2.43 (Ubuntu 24.04, máy CI, Oracle) liệt kê cả cây của nó, kể cả file của
        main. Cha không có trong repo -> PrError (fail closed, không đoán)."""
        paths: list[str] = []
        for sha in filter(None, self("rev-list", tip, "--not", base_ref).split()):
            raw = self("cat-file", "commit", sha)
            parents = [ln.split()[1] for ln in raw.split("\n\n", 1)[0].splitlines() if ln.startswith("parent ")]
            if not parents:   # commit gốc thật: mọi file trong cây đều tính là bị chạm
                paths += [p for p in self("ls-tree", "-r", "-z", "--name-only", "--full-tree", sha).split("\0") if p]
                continue
            for parent in parents:
                if not self("rev-parse", "--verify", "-q", f"{parent}^{{commit}}", check=False).strip():
                    raise PrError(f"thiếu commit cha {parent[:12]} của {sha[:12]}: không kiểm được đường dẫn")
                out = self("diff-tree", "-r", "-z", "--name-only", "--no-renames", parent, sha)
                paths += [p for p in out.split("\0") if p]
        return paths


def safe_path(path: str) -> bool:
    """Trong docs/intel/, không thoát ra ngoài, và không phải file THÔ của hộp thư video hot (`inbox/hot/<ngày>/`:
    summary.json, summary.md, status.json, videos/*.json): chỉ chữ bản tin (bảng số) được lên repo, file thô ở lại máy."""
    parts = path.split("/")
    return (path.startswith(PREFIX) and not path.startswith("/") and ".." not in parts and "" not in parts
            and "\\" not in path and not any(ord(ch) < 32 for ch in path)
            and not RAW_HOT_PARTS.intersection(parts) and parts[-1] not in RAW_HOT_FILES)


def hash_files(git: Git, paths: list[Path], write: bool = False) -> list[str]:
    """sha blob của nhiều file trong một lần gọi git."""
    if not paths:
        return []
    args = ["hash-object", "--no-filters"] + (["-w"] if write else []) + ["--stdin-paths"]
    out = git(*args, input="".join(f"{p}\n" for p in paths).encode("utf-8")).split()
    if len(out) != len(paths):
        raise PrError("hash-object trả thiếu kết quả")
    return out


# ---------------------------------------------------------------- GitHub REST

_ALLOWED = (                                     # (phương thức, mẫu đường dẫn sau /repos/<repo>, khoá payload được phép)
    ("GET", re.compile(r"/pulls\?[A-Za-z0-9_=&%:/.-]*\Z"), None),
    ("POST", re.compile(r"/pulls\Z"), frozenset({"title", "body", "head", "base", "maintainer_can_modify"})),
    ("PATCH", re.compile(r"/pulls/[0-9]+\Z"), frozenset({"title", "body"})),
    ("GET", re.compile(r"/pulls/[0-9]+/commits\?[A-Za-z0-9_=&]*\Z"), None),
    ("GET", re.compile(r"/pulls/[0-9]+\Z"), None),
    ("GET", re.compile(r"/pulls/[0-9]+/files\?[A-Za-z0-9_=&]*\Z"), None),
    ("PUT", re.compile(r"/pulls/[0-9]+/merge\Z"), frozenset({"merge_method", "sha", "commit_title"})),
    ("POST", re.compile(r"/issues/[0-9]+/labels\Z"), frozenset({"labels"})),
    ("POST", re.compile(r"/issues/[0-9]+/comments\Z"), frozenset({"body"})),
)


class GitHub:
    def __init__(self, settings: Settings, clean: Callable[[object], str]):
        self.settings, self.clean = settings, clean
        self.base = settings.api.rstrip("/") + f"/repos/{settings.repo}"

    def _call(self, method: str, path: str, payload: dict | None = None):
        rule = next((keys for m, pattern, keys in _ALLOWED if method == m and pattern.fullmatch(path)), False)
        if rule is False:
            raise GuardError(f"chặn lời gọi GitHub ngoài danh sách cho phép: {method} {path}")
        if rule is None and payload is not None:
            raise GuardError(f"{method} {path}: không được gửi payload")
        if rule is not None and (not isinstance(payload, dict) or set(payload) - rule):
            raise GuardError(f"{method} {path}: khoá lạ trong payload")
        if method == "PUT" and (payload.get("merge_method") != "merge" or not re.fullmatch(r"[0-9a-f]{40}", str(payload.get("sha")))):
            raise GuardError("merge chỉ được kiểu 'merge' và phải ghim sha đỉnh")
        if path.endswith("/labels") and payload.get("labels") != [HOLD_LABEL]:
            raise GuardError(f"chỉ được gắn nhãn {HOLD_LABEL}")
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(self.base + path, data=data, method=method, headers={
            "Authorization": f"Bearer {self.settings.token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "vietneu-intel-pr",
            **({"Content-Type": "application/json"} if data is not None else {})})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                body = response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read()[:500].decode("utf-8", "replace")
            raise PrError(self.clean(f"GitHub {method} {path}: HTTP {exc.code} {detail}")) from None
        except (urllib.error.URLError, OSError) as exc:
            raise PrError(self.clean(f"GitHub {method} {path}: {exc}")) from None
        return json.loads(body) if body else None

    def open_pr(self) -> dict | None:
        owner = self.settings.repo.split("/")[0]
        pulls = self._call("GET", f"/pulls?state=open&base={BASE}&head={owner}:{BRANCH}&per_page=10") or []
        pulls = [p for p in pulls if p.get("head", {}).get("ref") == BRANCH and p.get("state") == "open"]
        return min(pulls, key=lambda p: p["number"]) if pulls else None

    def pr_commits(self, number: int) -> list[dict]:
        """Mọi commit của PR, đủ trang. GitHub chỉ trả tối đa 250 commit/PR: chạm trần mà trang vẫn đầy thì dừng."""
        commits: list[dict] = []
        for page in range(1, MAX_COMMIT_PAGES + 1):
            batch = self._call("GET", f"/pulls/{number}/commits?per_page=100&page={page}") or []
            commits.extend(batch)
            if len(batch) < 100:
                return commits
        raise GuardError(f"PR #{number} có quá {MAX_COMMIT_PAGES * 100} commit, không kiểm hết được")

    def create_pr(self, title: str, body: str) -> dict:
        return self._call("POST", "/pulls", {"title": title, "body": body, "head": BRANCH, "base": BASE,
                                            "maintainer_can_modify": True})

    def edit_pr(self, number: int, title: str | None, body: str) -> dict:
        payload = {"body": body} if title is None else {"title": title, "body": body}
        return self._call("PATCH", f"/pulls/{number}", payload)

    def get_pr(self, number: int) -> dict:
        return self._call("GET", f"/pulls/{number}") or {}

    def pr_files(self, number: int) -> list[dict]:
        """Mọi file của PR (đường dẫn, trạng thái, sha blob). Quá trần 3.000 file thì GuardError (không kiểm hết được)."""
        files: list[dict] = []
        for page in range(1, MAX_FILE_PAGES + 1):
            batch = self._call("GET", f"/pulls/{number}/files?per_page=100&page={page}") or []
            files.extend(batch)
            if len(batch) < 100:
                return files
        raise GuardError(f"PR #{number} có quá {MAX_FILE_PAGES * 100} file, không kiểm hết được")

    def merge(self, number: int, sha: str, title: str) -> dict:
        return self._call("PUT", f"/pulls/{number}/merge", {"merge_method": "merge", "sha": sha, "commit_title": title})

    def hold(self, number: int, comment: str) -> None:
        self._call("POST", f"/issues/{number}/labels", {"labels": [HOLD_LABEL]})
        self._call("POST", f"/issues/{number}/comments", {"body": comment})


# ---------------------------------------------------------------- nội dung PR

def pr_title(days: list[str]) -> str:
    return f"intel: báo cáo ngày {days[0]}" + (f"…{days[-1]}" if days[-1] != days[0] else "")


MERGE_NOTE = {
    True: (f"Máy tự merge sau kiểm thuật toán (chỉ `{PREFIX}`, cỡ file, JSON đọc được, không chuỗi dạng bí mật, GitHub "
           f"báo merge được); trượt thì gắn nhãn `{HOLD_LABEL}` và chờ Lead. Lead vẫn đọc."),
    False: "Lead merge bằng tay; lượt này máy không merge (chạy không có --merge).",
}


def pr_body(days: list[str], box: Outbox, latest: list[str], merge: bool = False) -> str:
    lines = ["Báo cáo intel tự động từ máy Oracle: nhánh `intel/daily`, mỗi ngày một commit, chỉ chạm `docs/intel/`.", "",
             "Ngày trong PR:"]
    for day in days:
        lines.append(f"- {day}: `{PREFIX}daily/{day[:4]}/{day[5:7]}/{day}.md` · có bản riêng tư: "
                     f"{'có' if day in box.private_days else 'không'}")
    if latest:
        lines += ["", "Cập nhật bản mới nhất: " + ", ".join(f"`{p}`" for p in latest)]
    lines += ["", MERGE_NOTE[merge]]
    return "\n".join(lines) + "\n"


def paused_body(days: list[str], oldest: str, merge: bool = False) -> str:
    listed = ", ".join(days) if days else "(không đọc được)"
    return (f"**Tạm dừng, chờ Lead.** PR mở quá {PAUSE_DAYS} ngày chưa merge (ngày chờ cũ nhất {oldest}); máy ngừng "
            f"thêm commit cho tới khi PR này được merge.\n\nNgày đang có trong PR: {listed}\n\n{MERGE_NOTE[merge]}\n")


def _secret_scanner() -> Callable[[str, bytes], list[str]] | None:
    if not SECRET_SCAN.is_file():
        return None
    spec = importlib.util.spec_from_file_location("_intel_secret_scan", SECRET_SCAN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return lambda rel, blob: module.scan_blob(rel, blob)[0]


def target_path(repo_path: str) -> str:
    """Điểm nối cho test: đường dẫn trong repo mà một file outbox sẽ được ghi vào."""
    return repo_path


# ---------------------------------------------------------------- chạy

def run(settings: Settings) -> int:
    clean = _cleaner(settings.token)

    def log(text: str) -> None:
        settings.log(clean(text))

    if not settings.token:
        log("thiếu INTEL_GH_TOKEN: không chạy")
        return EXIT_CONFIG
    box = scan_outbox(settings.home)
    git = Git(settings, clean)
    try:
        return _run(settings, box, git, GitHub(settings, clean), log)
    except GuardError as exc:
        log(f"DỪNG (cổng an toàn): {exc}")
        return EXIT_GUARD
    except PrError as exc:
        log(f"lỗi: {exc}")
        return EXIT_ERROR
    finally:
        git.close()


def _run(settings: Settings, box: Outbox, git: Git, gh: GitHub, log: Callable[[str], None]) -> int:
    git.setup()
    remote_branch = git.fetch()
    main_ref = f"refs/remotes/origin/{BASE}"
    on_main = git.blobs(main_ref, PREFIX)

    every = [pair for day in sorted(box.days) for pair in box.days[day]] + box.latest
    sha = dict(zip((dst for _, dst in every), hash_files(git, [src for src, _ in every])))
    differs = lambda dst: on_main.get(target_path(dst)) != sha[dst]  # noqa: E731
    pending = [day for day in sorted(box.days) if any(differs(dst) for _, dst in box.days[day])]
    latest = [(src, dst) for src, dst in box.latest if differs(dst)]

    pr = gh.open_pr()
    pr_days: list[str] = []
    if pr:
        for commit in gh.pr_commits(pr["number"]):
            meta = commit.get("commit") or {}
            emails = ((meta.get("author") or {}).get("email"), (meta.get("committer") or {}).get("email"))
            if emails != (BOT_EMAIL, BOT_EMAIL):
                raise GuardError(f"PR #{pr['number']} có commit không phải của máy ({commit.get('sha', '')[:10]}); "
                                 "không ghi đè nhánh. Lead merge hoặc đóng PR.")
            message = (meta.get("message") or "").strip()
            match = COMMIT_RE.match(message.splitlines()[0] if message else "")
            if match:
                pr_days.append(match.group(1))
    # Kiểm cả trên git (có PR hay không): nhánh còn commit chưa vào main mà không phải của máy thì không ghi đè.
    branch_commits = git.branch_commits(main_ref, f"refs/remotes/origin/{BRANCH}") if remote_branch else []
    for commit in branch_commits:
        if (commit["author"], commit["committer"]) != (BOT_EMAIL, BOT_EMAIL):
            raise GuardError(f"nhánh {BRANCH} có commit không phải của máy ({commit['sha'][:10]}); không ghi đè. "
                             "Lead merge, hoặc xoá nhánh nếu bỏ.")

    def merged_or_held(code: int = EXIT_OK, outcome: dict | None = None) -> int:
        """Bước 6: chỉ khi --merge, có PR mở, nhánh PR có đỉnh đã biết, không chạy thử."""
        if not (settings.merge and pr and remote_branch) or settings.dry_run:
            return code
        result = auto_merge(settings, git, gh, pr["number"], remote_branch, log, outcome)
        return result if result != EXIT_OK else code

    if not pending and not latest:
        if pr:
            log(f"không có gì mới; PR #{pr['number']} giữ nguyên")
        return merged_or_held()

    today = settings.today
    if pr and pending:
        oldest = pending[0]
        created = _parse_time(pr.get("created_at"))
        if (today - date.fromisoformat(oldest)).days > PAUSE_DAYS and created and (today - created).days > PAUSE_DAYS:
            # PR quá PAUSE_DAYS: với --merge thử kiểm + merge TRƯỚC (PR không nhãn intel-hold, đạt mọi cổng thì merge
            # luôn, không ghi thân "Tạm dừng"); chỉ khi không merge được (giữ, GitHub chưa tính xong, đỉnh lệch, không
            # --merge) mới ghi thân tạm dừng rồi dừng. Không bao giờ vừa ghi "Tạm dừng, chờ Lead" vừa merge cùng lượt.
            outcome: dict = {}
            code = merged_or_held(outcome=outcome)
            if outcome.get("merged"):
                return code
            body = paused_body(sorted(set(pr_days)), oldest, settings.merge)
            if settings.dry_run:
                log(f"[thử] tạm dừng PR #{pr['number']}")
            elif (pr.get("body") or "") != body:
                gh.edit_pr(pr["number"], None, body)
                log(f"PR #{pr['number']}: tạm dừng, chờ Lead (ngày chờ cũ nhất {oldest})")
            else:
                log(f"PR #{pr['number']} vẫn đang tạm dừng")
            return code

    # Dựng commit: index tạm chép từ origin/main, mỗi ngày một commit, latest/ đi cùng commit cuối.
    scan = _secret_scanner()
    if scan is None:
        log("cảnh báo: không thấy scripts/secret_scan.py, chỉ dùng kiểm token + redact")
    index = git.dir / "intel_pr.index"
    if index.exists():
        index.unlink()
    idx_env = {"GIT_INDEX_FILE": str(index)}
    git("read-tree", main_ref, env=idx_env)
    parent = git("rev-parse", main_ref).strip()
    groups: list[tuple[str, list[tuple[Path, str]]]] = [(day, list(box.days[day])) for day in pending]
    if groups:
        groups[-1][1].extend(latest)
    else:
        groups = [("latest", list(latest))]
    for label, files in groups:
        for src, dst in files:
            blob = src.read_bytes()
            path = target_path(dst)
            if not safe_path(path):
                raise GuardError(f"đường dẫn ngoài {PREFIX} hoặc sai dạng: {path!r}")
            _check_secret(path, blob, settings.token, scan, settings.secrets)
            blob_sha = git("hash-object", "--no-filters", "-w", "--stdin", input=blob).strip()
            git("update-index", "--add", "--cacheinfo", f"100644,{blob_sha},{path}", env=idx_env)
        tree = git("write-tree", "--missing-ok", env=idx_env).strip()   # blob của main không tải về (blob:none)
        message = f"intel: báo cáo {label}" if label != "latest" else "intel: cập nhật latest"
        parent = git("commit-tree", tree, "-p", parent, "-m", message).strip()
    index.unlink()

    # Cổng: từng commit (không chỉ diff ròng) chỉ được chạm docs/intel/.
    touched = git.touched(main_ref, parent)
    outside = sorted({p for p in touched if not safe_path(p)})
    if outside:
        raise GuardError(f"commit chạm đường dẫn ngoài {PREFIX}: {outside[:5]}")
    changed = [p for p in git("diff", "-z", "--name-only", "--no-renames", main_ref, parent).split("\0") if p]
    if not changed:
        log("không có thay đổi so với main")
        return EXIT_OK

    days = pending                                 # nhánh vừa dựng lại chứa đúng các ngày này
    title = pr_title(days) if days else "intel: cập nhật latest"
    body = pr_body(days, box, [target_path(d) for _, d in latest], settings.merge)
    if settings.dry_run:
        log(f"[thử] sẽ đẩy {len(groups)} commit ({', '.join(label for label, _ in groups)}), {len(changed)} file"
            + ("; sau đó kiểm + merge" if settings.merge else ""))
        return EXIT_OK

    same_tree = bool(pr and remote_branch and branch_commits) and \
        git("rev-parse", f"refs/remotes/origin/{BRANCH}^{{tree}}").strip() == git("rev-parse", f"{parent}^{{tree}}").strip() \
        and branch_commits[-1]["parents"] == [git("rev-parse", main_ref).strip()] \
        and [c["subject"] for c in reversed(branch_commits)] == [git("log", "-1", "--format=%s", c).strip()
                                                                for c in _chain(git, main_ref, parent)]
    tip = parent
    if same_tree:
        log(f"nhánh {BRANCH} đã đúng nội dung, không push")
        tip = remote_branch                        # đỉnh trên GitHub vẫn là commit cũ (cùng cây)
    else:
        git("push", "-q", "origin", f"{parent}:refs/heads/{BRANCH}",
            f"--force-with-lease=refs/heads/{BRANCH}:{remote_branch or ''}")
        log(f"đã đẩy {BRANCH}: {len(groups)} commit, {len(changed)} file")

    if pr:
        if pr.get("title") != title or (pr.get("body") or "") != body:
            gh.edit_pr(pr["number"], title, body)
        log(f"đã cập nhật PR #{pr['number']}: {title}")
        number = pr["number"]
    else:
        created_pr = gh.create_pr(title, body)
        log(f"đã mở PR #{created_pr.get('number')}: {title}")
        number = created_pr.get("number")
    if settings.merge and isinstance(number, int):
        return auto_merge(settings, git, gh, number, tip, log)
    return EXIT_OK


# ---------------------------------------------------------------- tự merge (bước 6)

def check_files(git: Git, files: list[dict], secrets: tuple[str, ...], scan=None) -> list[tuple[str, str]]:
    """Cổng thuật toán trên danh sách file GitHub báo cho PR. Trả [(tên cổng, đường dẫn)] trượt; rỗng = đạt.

    Cổng: path (mọi đường dẫn, kể cả tên cũ khi đổi tên, nằm trong docs/intel/), size (mỗi file <= 512 KB), total_size
    (tổng <= 4 MB), utf8, json (file .json đọc được), secret:<luật> (hình dạng token, khối PEM, email, IPv4, `key=`,
    giá trị bí mật trong env, scripts/secret_scan.py). Nội dung đọc từ ĐÚNG blob sha mà GitHub báo (không đọc outbox)."""
    failed: list[tuple[str, str]] = []
    if not files:
        return [("empty", "")]
    total = 0
    for item in files:
        path, status = str(item.get("filename") or ""), item.get("status")
        old = item.get("previous_filename")
        if not safe_path(path) or (old is not None and not safe_path(str(old))):
            failed.append(("path", path))
            continue
        if status == "removed":
            continue
        sha = str(item.get("sha") or "")
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            failed.append(("blob", path))
            continue
        try:                                     # repo blob:none: git tự tải blob thiếu từ origin
            if git("cat-file", "-t", sha).strip() != "blob":       # gitlink/submodule, tree...: không kiểm được
                failed.append(("blob", path))
                continue
            size = int(git("cat-file", "-s", sha).strip())
        except (PrError, ValueError):            # sha không có cả ở origin: giữ PR, không làm hỏng lượt chạy
            failed.append(("blob", path))
            continue
        total += size
        if size > MAX_FILE_BYTES:
            failed.append(("size", path))
            continue
        try:
            blob = git.blob(sha)
        except PrError:
            failed.append(("blob", path))
            continue
        try:
            text = blob.decode("utf-8")
        except UnicodeDecodeError:
            failed.append(("utf8", path))
            continue
        if path.endswith(".json"):
            try:
                json.loads(text)
            except ValueError:
                failed.append(("json", path))
        failed += [(f"secret:{name}", path) for name in findings(text, secrets)]
        if scan and scan(path, blob):
            failed.append(("secret:secret_scan", path))
    if total > MAX_TOTAL_BYTES:
        failed.append(("total_size", ""))
    return failed


def hold_comment(failed: list[tuple[str, str]]) -> str:
    names = sorted({name for name, _ in failed})
    rows = [f"- `{name}`" + (f": `{path}`" if path and name != "path" else "") for name, path in failed[:20]]
    more = [f"- … và {len(failed) - 20} mục khác"] if len(failed) > 20 else []
    return ("Máy **không merge** PR này: trượt kiểm thuật toán " + ", ".join(f"`{n}`" for n in names) + ".\n\n"
            + "\n".join(rows + more) + "\n\n"
            f"Lead xem diff (máy không chép nội dung trượt vào đây), sửa outbox hoặc merge tay. Gỡ nhãn `{HOLD_LABEL}` "
            "để máy thử kiểm + merge lại ở lượt sau.\n")


def auto_merge(settings: Settings, git: Git, gh: GitHub, number: int, tip: str, log: Callable[[str], None],
               outcome: dict | None = None) -> int:
    """Kiểm thuật toán rồi merge PR `number` có đỉnh `tip` (sha máy vừa đẩy / đã thấy). EXIT_OK khi đã merge hoặc chưa
    tới lúc (GitHub chưa tính xong, đỉnh PR khác `tip`); EXIT_HOLD khi PR bị giữ (vừa gắn nhãn hoặc đã có nhãn).
    `outcome` (nếu truyền) nhận `merged=True` khi lượt này merge thật, để người gọi phân biệt với "chưa tới lúc"."""
    info: dict = {}
    for attempt in range(MERGEABLE_POLLS):
        info = gh.get_pr(number)
        if info.get("state") != "open" or info.get("merged"):
            log(f"PR #{number} không còn mở: không merge")
            return EXIT_OK
        if HOLD_LABEL in {str(label.get("name")) for label in info.get("labels") or [] if isinstance(label, dict)}:
            log(f"PR #{number} đang mang nhãn {HOLD_LABEL}: máy không merge, chờ Lead (gỡ nhãn để thử lại)")
            return EXIT_HOLD
        if str((info.get("head") or {}).get("sha") or "") == tip and info.get("mergeable") is not None:
            break                               # GitHub đã thấy commit vừa đẩy và tính xong trạng thái merge
        if attempt + 1 < MERGEABLE_POLLS:
            settings.sleep(MERGEABLE_WAIT)
    head = str((info.get("head") or {}).get("sha") or "")
    if head != tip:
        log(f"PR #{number}: đỉnh trên GitHub ({head[:10] or '?'}) khác commit máy biết ({tip[:10]}); không merge lượt này")
        return EXIT_OK
    failed = check_files(git, gh.pr_files(number), (settings.token, *settings.secrets), _secret_scanner())
    if info.get("mergeable") is None:
        if not failed:
            log(f"PR #{number}: GitHub chưa tính xong trạng thái merge; thử lại lượt sau")
            return EXIT_OK
    elif info.get("mergeable") is False or info.get("mergeable_state") == "dirty":
        failed.append(("mergeable", ""))
    if not failed:
        try:
            result = gh.merge(number, tip, f"intel: merge PR #{number} (tự merge sau kiểm thuật toán)") or {}
        except GuardError:
            raise
        except PrError as exc:                  # 405 không merge được, 409 đỉnh đổi giữa chừng...
            log(f"PR #{number}: GitHub từ chối merge ({exc})")
            failed.append(("merge_api", ""))
        else:
            if result.get("merged"):
                log(f"đã merge PR #{number} sau kiểm thuật toán ({tip[:10]})")
                if outcome is not None:
                    outcome["merged"] = True
                return EXIT_OK
            failed.append(("merge_api", ""))
    gh.hold(number, hold_comment(failed))
    log(f"GIỮ PR #{number} (nhãn {HOLD_LABEL}): trượt {', '.join(sorted({name for name, _ in failed}))}")
    return EXIT_HOLD


def _chain(git: Git, base_ref: str, tip: str) -> list[str]:
    """Commit trong base..tip, cũ trước mới."""
    return git("rev-list", "--reverse", tip, "--not", base_ref).split()


def _check_secret(path: str, blob: bytes, token: str, scan, secrets: tuple[str, ...] = ()) -> None:
    """Cổng TRƯỚC push (dừng, không đẩy gì): token GitHub, mọi giá trị bí mật trong env, `redact.findings` (token
    GitHub/Google/Cloudflare, PEM, email, IPv4, key=/Bearer), scripts/secret_scan.py. Cổng merge kiểm lại lần hai."""
    if token and token.encode("utf-8") in blob:
        raise GuardError(f"{path} chứa token GitHub")
    text = blob.decode("utf-8", "replace")
    if scrub(text) != text:
        raise GuardError(f"{path} có chuỗi dạng bí mật (key=/token=/Bearer)")
    hits = findings(text, (token, *secrets))
    if hits:
        raise GuardError(f"{path} có chuỗi dạng bí mật: {', '.join(hits)}")
    scanned = scan(path, blob) if scan else []
    if scanned:
        raise GuardError(f"quét bí mật: {scanned[:3]}")


def _parse_time(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(VN).date()
    except ValueError:
        return None


def main_from_args(args) -> int:
    today = date.fromisoformat(args.today) if args.today else None
    settings = Settings.from_env(home=args.home, today=today, dry_run=args.dry_run, merge=getattr(args, "merge", False),
                                 log=lambda text: print(text, flush=True))
    if getattr(args, "brief", False) and not settings.dry_run:
        # Bản tin tư vấn chạy TRƯỚC khi quét outbox để đi cùng commit của ngày. Hỏng kiểu gì cũng không chặn PR.
        from . import brief
        env = dict(os.environ)
        env["INTEL_HOME"] = str(settings.home)
        brief.run_safe(settings.today, env=env, log=settings.log)
    return run(settings)

