#!/usr/bin/env python3
"""Vòng lặp Google Flow tất định qua `browsentic mcp` (JSON-RPC thô qua stdio). Dùng chung cho mọi kênh.

Hai chế độ:
  flowloop.py [số ...] [--batch FILE] [--out DIR]      ảnh Nano Banana 3 (0 credit), prompt từ file markdown
  flowloop.py --video --queue FILE.md                  clip Veo 3.1 Lite 720p 8 s (10 credit/clip, trần 50 credit/ngày)
  flowloop.py --probe                                  in thông tin trang để chẩn đoán
  thêm --new-project (hoặc FLOW_NEW_PROJECT=1)         tạo project Flow mới từ trang chủ cho lượt chạy này (xem bên dưới)

Cấu hình (biến môi trường):
  FLOW_PROJECT_URL    BẮT BUỘC, trừ khi dùng --new-project. URL project Flow của đội (không ghi vào repo).
  FLOW_NEW_PROJECT    =1 giống cờ --new-project: mỗi lượt chạy tạo một project mới (rỗng) từ trang chủ Flow, dùng nó
                      cho lượt này và ghi URL vào $FLOW_LIB/projects.log. Tránh các ô "Failed" cũ trong thư viện làm
                      lớp quét an toàn dừng nhầm ở chữ "failed" (lớp quét không bị sửa).
  FLOW_LIB            thư mục làm việc, mặc định ~/flowlib (status.txt, clips/, sổ credit, ảnh chụp lúc dừng)
  FLOW_MCP_CMD        lệnh MCP, mặc định "browsentic mcp"; từ xa: "ssh <host> browsentic mcp"
  FLOW_MODEL          mô hình ảnh, mặc định "nano banana 3"
  FLOW_DAILY_CREDITS  trần credit/ngày (chế độ video), mặc định 50
  FLOW_CLIP_CREDITS   trần credit/clip, mặc định 10
  FLOW_BATCH          file prompt ảnh (hoặc --batch)
  FLOW_OUT            thư mục ảnh ra (hoặc --out), mặc định $FLOW_LIB/<ngày>
  FLOW_LIBRARY_DIRS   (tuỳ chọn) thêm thư mục kho, ngăn cách bằng dấu ';' (Windows) hoặc ':'; file tải về trùng md5 với file trong đó bị coi là hỏng
  FLOW_DOWNLOADS      thư mục Tải xuống của Chrome, mặc định ~/Downloads (phải thấy được từ máy chạy script)

Luật cứng (không có công tắc tắt): gặp captcha / "unusual activity" / hết hạn mức / ô lỗi thì DỪNG.
Không giải captcha, không đổi mô hình khi hết hạn mức, không thử lại khi hết hạn mức. File lưu đúng như Flow tải về (công cụ không xử lý watermark).
"""
import base64
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time

PROMPT_SEL = "flow-base-prompt-box [contenteditable]"
NEWEST_TILE = ("cdk-virtual-scroll-viewport flow-grid-tile-container:nth-of-type(1) "
               "flow-tile-container img")
SETTINGS_BTN = "flow-base-prompt-box > div > div > div:nth-of-type(2) > div > button"
GENERATE_BTN = "flow-generate-icon-button > button"
VIDEO_MODEL = "veo 3.1 - lite"
GAP = 60      # giây giữa hai ảnh
VGAP = 90     # giây giữa hai clip

# Cụm chữ làm dừng ngay. "failed" không nằm ở đây: ô lỗi cũ của project (hay gặp, ví dụ
# "The video failed to load.") không được làm dừng; chỉ ô lỗi MỚI sinh trong lượt chạy mới dừng (xem FAILED_WORD).
BAD = ["unusual activity", "sign in", "captcha", "quota", "limit reached"]
FAILED_WORD = "failed"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------------- cấu hình ----------------
def _int_env(env, key, default):
    raw = (env.get(key) or "").strip()
    if not raw:
        return default
    try:
        v = int(raw)
    except ValueError:
        raise SystemExit("%s phải là số nguyên, nhận %r" % (key, raw))
    if v < 0:
        raise SystemExit("%s không được âm" % key)
    return v


def _opt(argv, flag):
    if flag in argv:
        i = argv.index(flag)
        if i + 1 >= len(argv):
            raise SystemExit("thiếu giá trị sau %s" % flag)
        return argv[i + 1]
    return None


def load_config(env=None, argv=None, today=None):
    """Đọc cấu hình từ env + argv. Hàm thuần (không chạm mạng/đĩa) để test."""
    env = os.environ if env is None else env
    argv = list(sys.argv[1:] if argv is None else argv)
    today = today or time.strftime("%F")
    home = os.path.expanduser("~")
    lib = os.path.expanduser(env.get("FLOW_LIB") or os.path.join(home, "flowlib"))
    project = (env.get("FLOW_PROJECT_URL") or "").strip()
    new_project = "--new-project" in argv or (env.get("FLOW_NEW_PROJECT") or "").strip().lower() in ("1", "true", "yes")
    cfg = {
        "lib": lib,
        "project_url": project,
        "new_project": new_project,
        "mcp_cmd": shlex.split(env.get("FLOW_MCP_CMD") or "browsentic mcp"),
        "model": (env.get("FLOW_MODEL") or "nano banana 3").lower(),
        "day_budget": _int_env(env, "FLOW_DAILY_CREDITS", 50),
        "clip_budget": _int_env(env, "FLOW_CLIP_CREDITS", 10),
        "downloads": os.path.expanduser(env.get("FLOW_DOWNLOADS") or os.path.join(home, "Downloads")),
        "extra_libs": [d for d in (env.get("FLOW_LIBRARY_DIRS") or "").split(os.pathsep) if d.strip()],
        "batch": _opt(argv, "--batch") or env.get("FLOW_BATCH") or "",
        "out": _opt(argv, "--out") or env.get("FLOW_OUT") or os.path.join(lib, today),
        "queue": _opt(argv, "--queue") or "",
        "video": "--video" in argv,
        "probe": "--probe" in argv,
        "nums": [int(x) for x in argv if x.isdigit()],
        "today": today,
    }
    cfg["status"] = os.path.join(lib, "status.txt")
    cfg["clipdir"] = os.path.join(lib, "clips", today)
    cfg["ledger"] = os.path.join(lib, "credits_%s.jsonl" % today)
    return cfg


def validate_config(cfg):
    """Trả về danh sách lỗi (rỗng = hợp lệ)."""
    errs = []
    if cfg["new_project"]:
        if cfg["project_url"] and not PROJECT_URL_RE.match(cfg["project_url"]):
            errs.append("FLOW_PROJECT_URL sai dạng (bỏ trống khi dùng --new-project)")
    elif not PROJECT_URL_RE.match(cfg["project_url"]):
        errs.append("FLOW_PROJECT_URL thiếu hoặc sai (dạng https://flow.google.com/project/<id>)")
    if cfg["video"]:
        if not cfg["queue"]:
            errs.append("chế độ --video cần --queue FILE.md")
    elif not cfg["probe"] and not cfg["batch"]:
        errs.append("chế độ ảnh cần --batch FILE.md hoặc FLOW_BATCH")
    if cfg["clip_budget"] > cfg["day_budget"]:
        errs.append("FLOW_CLIP_CREDITS lớn hơn FLOW_DAILY_CREDITS")
    return errs


PROJECT_URL_RE = re.compile(r"^https://flow\.google\.com/project/[\w-]+/?$")
FLOW_HOME = "https://flow.google.com"


def project_url_from_info(info):
    """Lấy URL project từ JSON page info; '' nếu tab chưa ở trong một project."""
    mm = re.search(r'"url"\s*:\s*"(https://flow\.google\.com/project/[\w-]+)', info)
    return mm.group(1) if mm else ""


def project_id(url):
    return url.rstrip("/").rsplit("/", 1)[-1]


# ---------------- phân tích file markdown ----------------
def _sections(text):
    return re.split(r"^## ", text, flags=re.M)[1:]


def parse_batch(text):
    """Lô ảnh: '## chung011 — tiêu đề' + '- Prompt (tiếng Anh): ...'. Trả về [(tên, số, prompt)] theo thứ tự file."""
    out = []
    for sec in _sections(text):
        mm = re.match(r"([A-Za-z_]*?)(\d+)", sec)
        pm = re.search(r"^- Prompt \(tiếng Anh\):\s*(.+)$", sec, flags=re.M)
        if mm and pm:
            out.append((mm.group(1) + mm.group(2), int(mm.group(2)), pm.group(1).strip()))
    return out


def parse_clips(text):
    """Hàng đợi clip: '## clip01 — tiêu đề' + '- Prompt (tiếng Anh): ...'. Trả về [(tên, prompt)]."""
    out = []
    for sec in _sections(text):
        mm = re.match(r"(clip\d+)", sec)
        pm = re.search(r"^- Prompt \(tiếng Anh\):\s*(.+)$", sec, flags=re.M)
        if mm and pm:
            out.append((mm.group(1), pm.group(1).strip()))
    return out


# ---------------- sổ credit ----------------
def ledger_total(path):
    if not os.path.exists(path):
        return 0
    total = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                total += int(json.loads(line).get("credits", 0))
    return total


def credit_decision(per_clip, used_today, clip_budget, day_budget):
    """(ok, lý do). Dừng nếu một clip vượt trần clip hoặc cộng dồn vượt trần ngày."""
    if per_clip > clip_budget:
        return False, "needs %d credits > per-clip budget %d" % (per_clip, clip_budget)
    if used_today + per_clip > day_budget:
        return False, "day budget %d would be exceeded (used %d + %d)" % (day_budget, used_today, per_clip)
    return True, ""


def text_hits_stop(text, failed_base=None):
    """Cụm dừng đầu tiên có trong chữ trang, hoặc None.
    failed_base: số lần chữ "failed" đã có trên trang trước khi bấm tạo (ô lỗi cũ). None = chưa đo, không xét "failed".
    Có thêm "failed" so với mốc nghĩa là một ô mới sinh trong lượt này đã lỗi."""
    low = text.lower()
    for b in BAD:
        if b in low:
            return b
    if failed_base is not None and low.count(FAILED_WORD) > failed_base:
        return FAILED_WORD
    return None


# ---------------- MCP ----------------
class MCP:
    def __init__(self, cmd):
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
        self.n = 0
        self._rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                 "clientInfo": {"name": "flowloop", "version": "2"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        tools = {t["name"] for t in self._rpc("tools/list", {})["tools"]}
        for need in ("page_trustedClick", "page_typeText", "page_waitForElement", "page_getPageInfo", "page_screenshot"):
            if need not in tools:
                raise RuntimeError("missing tool " + need)

    def _send(self, o):
        self.p.stdin.write(json.dumps(o) + "\n")
        self.p.stdin.flush()

    def _rpc(self, method, params):
        self.n += 1
        self._send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("mcp closed")
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError(str(m["error"])[:300])
                return m["result"]

    def call(self, name, **args):
        r = self._rpc("tools/call", {"name": name, "arguments": args})
        txt = "\n".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text")
        return r, txt

    def click_sel(self, sel):
        r, t = self.call("page_trustedClick", target={"selector": sel})
        if r.get("isError"):
            raise RuntimeError("click selector failed: %s -> %s" % (sel, t[:150]))
        return t

    def click_text(self, text, role=None):
        tgt = {"text": text}
        if role:
            tgt["role"] = role
        r, t = self.call("page_trustedClick", target=tgt)
        if r.get("isError"):
            raise RuntimeError("click text failed: %s -> %s" % (text, t[:150]))
        return t

    def wait(self, text, state, ms=30000):
        r, _ = self.call("page_waitForElement", target={"text": text}, state=state, timeoutMs=ms)
        return not r.get("isError")

    def info(self):
        return self.call("page_getPageInfo")[1]

    def page_text(self):
        return self.call("page_extractText", maxLength=6000)[1]

    def shot(self, path):
        r, _ = self.call("page_screenshot", format="png")
        for c in r.get("content", []):
            if c.get("type") == "image":
                with open(path, "wb") as f:
                    f.write(base64.b64decode(c["data"]))
                return True
        return False

    def close(self):
        try:
            self.p.stdin.close()
            self.p.terminate()
        except Exception:
            pass


class Ctx:
    """Gói cấu hình + kết nối MCP + tab của người dùng để trả lại."""
    def __init__(self, cfg, m=None):
        self.cfg = cfg
        self.m = m
        self.user_tab = ""
        self.failed_base = None   # số "failed" trên trang lúc bắt đầu một lượt tạo (ô lỗi cũ)


def write_status(cfg, msg):
    os.makedirs(cfg["lib"], exist_ok=True)
    with open(cfg["status"], "w", encoding="utf-8") as f:
        f.write(time.strftime("%F %T") + " " + msg + "\n")


def stop(ctx, reason):
    write_status(ctx.cfg, "STOP: " + reason)
    try:
        ctx.m.shot(os.path.join(ctx.cfg["lib"], "stop_%s.png" % time.strftime("%H%M%S")))
    except Exception:
        pass
    log("STOP", reason)
    sys.exit(2)


def safety(ctx, where):
    m = ctx.m
    info = m.info()
    if re.search(r'"captcha"\s*:\s*(true|\{|\[\s*\{)', info.lower()):
        stop(ctx, "captcha at " + where)
    txt = m.page_text().lower()
    hit = text_hits_stop(txt, getattr(ctx, "failed_base", None))
    if hit:
        stop(ctx, "text '%s' at %s" % (hit, where))
    return info, txt


def _active_tab_url(info):
    mm = re.search(r'"url"\s*:\s*"([^"]+)"', info)
    return mm.group(1) if mm else ""


def create_new_project(ctx):
    """Từ trang chủ Flow bấm 'New project', chờ vào project rỗng, ghi URL vào cfg và $FLOW_LIB/projects.log."""
    m = ctx.m
    r, _ = m.call("page_switchTab", match="flow.google.com")
    if r.get("isError"):
        r, _ = m.call("page_openTab", url=FLOW_HOME)
        if r.get("isError"):
            stop(ctx, "cannot open Flow home")
    else:
        m.call("page_navigate", url=FLOW_HOME)
    time.sleep(6)
    if not m.wait("New project", "visible", 30000):
        stop(ctx, "Flow home has no 'New project' button")
    m.click_text("New project")
    url = ""
    for _ in range(15):
        time.sleep(2)
        url = project_url_from_info(m.info())
        if url:
            break
    if not url:
        stop(ctx, "new project did not open")
    ctx.cfg["project_url"] = url
    os.makedirs(ctx.cfg["lib"], exist_ok=True)
    with open(os.path.join(ctx.cfg["lib"], "projects.log"), "a", encoding="utf-8") as f:
        f.write("%s %s\n" % (time.strftime("%F %T"), url))
    log("new project created (url in projects.log)")
    time.sleep(3)


def ensure_video_mode(ctx):
    """Project mới mở ở chế độ ảnh: bấm tab Video trong bảng cài đặt (model/tỉ lệ/credit vẫn do video_settings kiểm)."""
    m = ctx.m
    m.click_sel(SETTINGS_BTN)
    time.sleep(1.5)
    m.click_text("Video")
    time.sleep(1.5)
    m.call("page_pressKey", key="Escape")
    time.sleep(1)


def open_flow_tab(ctx):
    """Nhớ tab đang mở của người dùng, rồi chuyển sang tab Flow của project (mở tab mới nếu chưa có)."""
    m = ctx.m
    try:
        ctx.user_tab = _active_tab_url(m.info())
    except Exception:
        ctx.user_tab = ""
    if ctx.cfg["new_project"]:
        create_new_project(ctx)
    pid = project_id(ctx.cfg["project_url"])
    r, _ = m.call("page_switchTab", match=pid)
    if r.get("isError"):
        r, _ = m.call("page_openTab", url=ctx.cfg["project_url"])
        if r.get("isError"):
            stop(ctx, "cannot open Flow project tab")
        time.sleep(6)
    if pid not in m.info():
        stop(ctx, "active tab is not the configured Flow project")


def restore_tab(ctx):
    """Trả lại tab người dùng đang dùng (best effort, không bao giờ làm hỏng lượt chạy)."""
    if ctx.m and ctx.user_tab and "flow.google.com" not in ctx.user_tab:
        try:
            ctx.m.call("page_switchTab", match=ctx.user_tab)
        except Exception:
            pass


def newest_download(downloads, since):
    fs = [f for f in glob.glob(os.path.join(downloads, "*")) if os.path.isfile(f)
          and not f.endswith((".crdownload", ".tmp")) and os.path.getmtime(f) >= since - 1]
    return max(fs, key=os.path.getmtime) if fs else None


def mark_failed_baseline(ctx):
    """Đếm chữ "failed" đang có (ô lỗi cũ trong project) để luật dừng chỉ xét ô lỗi mới sinh sau lúc này."""
    ctx.failed_base = ctx.m.page_text().lower().count(FAILED_WORD)
    return ctx.failed_base


def type_prompt(m, prompt):
    m.click_sel(PROMPT_SEL)
    time.sleep(1)
    m.call("page_typeText", text=prompt[:2000], speed="fast")
    time.sleep(1)


# ---------------- ảnh ----------------
def _leave_detail(m):
    """Rời màn xem chi tiết clip/ảnh về lưới project. Thông báo nổi 'Dismiss' có thể che nút Done,
    nên bấm Dismiss trước; còn thấy 'Hide history'/'Animate' nghĩa là chưa rời, thử Escape + Done lại (tối đa 3 lượt)."""
    for _ in range(3):
        try:
            m.click_text("Dismiss")
        except RuntimeError:
            pass
        try:
            m.click_text("Done")
        except RuntimeError:
            pass
        time.sleep(1)
        low = m.page_text().lower()
        if "hide history" not in low and "animate" not in low:
            return True
        try:
            m.call("page_pressKey", key="Escape")
        except RuntimeError:
            pass
        time.sleep(1)
    return False


def one_image(ctx, name, prompt):
    cfg, m = ctx.cfg, ctx.m
    dst = os.path.join(cfg["out"], name + ".png")
    info, txt = safety(ctx, "before " + name)
    if cfg["model"] not in txt and cfg["model"] not in info.lower():
        stop(ctx, "settings chip lost '%s'" % cfg["model"])
    type_prompt(m, prompt)
    mark_failed_baseline(ctx)
    tile_before = tile_identity(m)
    t0 = time.time()
    m.click_sel(GENERATE_BTN)
    time.sleep(3)
    started = False
    for _ in range(6):  # tối đa ~3 phút
        if m.wait("%", "visible", 30000):
            started = True
            if m.wait("%", "hidden", 30000):
                break
        elif started:
            break
        safety(ctx, "generating " + name)
    else:
        stop(ctx, "generation did not finish in time")
    time.sleep(2)
    safety(ctx, "after gen " + name)
    if new_tile_appeared(tile_before, tile_identity(m)) is False:
        _recover_ui(m)
        raise GenFail("%s: no new tile after generate (generation did not produce an image)" % name)
    m.click_sel(NEWEST_TILE)
    time.sleep(3)
    ts = time.time()
    m.click_text("Download")
    time.sleep(1.5)
    m.click_text("Original size")
    f = None
    for _ in range(30):
        time.sleep(1)
        f = newest_download(cfg["downloads"], ts)
        if f:
            time.sleep(1)
            break
    if not f:
        _recover_ui(m)
        raise GenFail("%s: download missing after 30 s" % name)
    try:
        verify_download(f, library_files(cfg, ".png"), dst, name)
    except GenFail:
        _recover_ui(m)
        raise
    shutil.move(f, dst)
    _leave_detail(m)
    time.sleep(2)
    return time.time() - t0


def main_image(ctx):
    cfg, m = ctx.cfg, ctx.m
    with open(cfg["batch"], encoding="utf-8") as f:
        items = parse_batch(f.read())
    only = set(cfg["nums"])
    todo = [(n, num, p) for n, num, p in items if (not only or num in only)
            and not os.path.exists(os.path.join(cfg["out"], n + ".png"))]
    os.makedirs(cfg["out"], exist_ok=True)
    m.click_sel(SETTINGS_BTN)
    time.sleep(2)
    t = m.page_text().lower()
    m.call("page_pressKey", key="Escape")
    time.sleep(1)
    if "will use 0 credits" not in t or cfg["model"] not in t or "x1" not in t:
        stop(ctx, "settings check failed (credits != 0 / model / x1)")
    log("settings ok: %s, x1, 0 credits; %d prompt(s) to do" % (cfg["model"], len(todo)))
    problems, last, fails = 0, 0, []
    for name, _num, prompt in todo:
        wait = GAP - (time.time() - last)
        if last and wait > 0:
            time.sleep(wait)
        last = time.time()
        try:
            d = one_image(ctx, name, prompt)
            problems = 0
            log("OK %s %.0fs" % (name, d))
            write_status(cfg, "last ok " + name)
        except SystemExit:
            raise
        except GenFail as e:
            problems += 1
            fails.append(name)
            log("FAIL %s %s" % (name, e))
            write_status(cfg, "last fail %s: %s" % (name, e))
            if problems >= 3:
                stop(ctx, "3 consecutive failures: " + str(e)[:150])
        except Exception as e:
            problems += 1
            log("problem", name, repr(e)[:200])
            if problems >= 3:
                stop(ctx, "3 consecutive problems: " + repr(e)[:150])
    write_status(cfg, "DONE" + (" (%d FAIL: %s)" % (len(fails), " ".join(fails)) if fails else ""))
    log("DONE")


# ---------------- video ----------------
def file_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def duplicate_of(path, clipdir, own_name=""):
    """Tên clip đã lưu trong clipdir có nội dung giống hệt `path` (md5), hoặc None.
    Bỏ qua chính own_name (được ghi đè). Bắt trường hợp Flow tạo hỏng nên ô mới nhất vẫn là clip cũ."""
    h = file_md5(path)
    for q in sorted(glob.glob(os.path.join(clipdir, "*.mp4"))):
        name = os.path.splitext(os.path.basename(q))[0]
        if name != own_name and file_md5(q) == h:
            return name
    return None


class GenFail(Exception):
    """Một lượt tạo hỏng (không có ô mới, file tải về thiếu/rỗng/trùng kho). Ghi FAIL rồi chạy tiếp prompt sau.
    Khác stop(): stop() dành cho captcha/hạn mức/giao diện lạ và kết thúc cả lượt chạy."""


def library_files(cfg, ext, extra_dirs=()):
    """Mọi file `ext` đã có trong kho: toàn bộ thư mục ngày của clips/ hoặc ảnh (không chỉ hôm nay),
    thư mục --out và FLOW_LIBRARY_DIRS (đệ quy)."""
    lib = cfg["lib"]
    pats = [os.path.join(lib, "clips", "*", "*" + ext)] if ext == ".mp4" else [os.path.join(lib, "*", "*" + ext)]
    if ext != ".mp4":
        pats.append(os.path.join(cfg["out"], "*" + ext))
    out = set()
    for pat in pats:
        out.update(glob.glob(pat))
    for d in list(cfg.get("extra_libs") or []) + list(extra_dirs):
        out.update(glob.glob(os.path.join(d, "**", "*" + ext), recursive=True))
    return sorted(out)


def duplicate_in_library(path, files, own_path=""):
    """Đường dẫn file trong `files` có cùng nội dung (md5) với `path`, hoặc None. Bỏ qua chính own_path.
    Lọc theo kích thước trước nên không băm cả kho."""
    size = os.path.getsize(path)
    own = os.path.abspath(own_path) if own_path else ""
    h = None
    for q in files:
        if os.path.abspath(q) == own or os.path.abspath(q) == os.path.abspath(path):
            continue
        try:
            if os.path.getsize(q) != size:
                continue
            h = h or file_md5(path)
            if file_md5(q) == h:
                return q
        except OSError:
            continue
    return None


def verify_download(path, files, own_path, label):
    """Kiểm file vừa tải: tồn tại, size > 0, md5 không trùng file nào trong kho. Lỗi thì xoá file tải và ném GenFail."""
    if not path or not os.path.isfile(path):
        raise GenFail("%s: downloaded file missing" % label)
    if os.path.getsize(path) <= 0:
        os.remove(path)
        raise GenFail("%s: downloaded file is empty" % label)
    dup = duplicate_in_library(path, files, own_path)
    if dup:
        os.remove(path)
        raise GenFail("%s: downloaded the same file as %s (generation probably failed, newest tile is old)"
                      % (label, os.path.splitext(os.path.basename(dup))[0]))


def tile_identity(m):
    """Nhận dạng ô mới nhất để so trước/sau khi tạo. Các lệnh Browsentic flowloop đang dùng
    (page_extractText, page_getPageInfo, ...) không đọc được src của ảnh trong ô, và page_runCode cần
    toolkit cài trước qua page_injectCode (người dùng duyệt từng site) nên không dùng. Hiện trả None:
    khi đó quyết định dựa trên "đã thấy % tiến độ" + kiểm file (tồn tại, size > 0, md5 không trùng kho).
    Khi có cách đọc đáng tin, chỉ cần trả chuỗi ở đây; phần so sánh phía dưới tự dùng."""
    return None


def new_tile_appeared(before, after):
    """True/False khi so được; None khi thiếu dữ liệu (không đọc được nhận dạng)."""
    if before is None or after is None:
        return None
    return before != after


def _recover_ui(m):
    """Sau một lượt hỏng: đóng menu/hộp thoại đang mở (best effort)."""
    try:
        m.call("page_pressKey", key="Escape")
    except Exception:
        pass


SETTINGS_PANEL = "flow-prompt-box-settings"


def parse_video_settings(low):
    """Kiểm tra chữ của bảng cài đặt. Trả về (credit, None) nếu đúng, (None, lý do) nếu sai.
    Giao diện Flow mới: tab 'videocam Video', '16:9', 'Veo 3.1 - Lite', 'Generating will use N credits'
    (cũ: 'will use N credits')."""
    mc = re.search(r"will use (\d+) credits", low)
    if "videocam" not in low or VIDEO_MODEL not in low or not mc or "16:9" not in low:
        return None, "video settings mismatch: " + low[-200:].replace(chr(10), " ")
    return int(mc.group(1)), None


def _panel_text(m):
    """Chữ của bảng cài đặt đang mở. Thử selector bảng, rồi cả trang (bảng nằm trong cdk-overlay)."""
    r, t = m.call("page_extractText", target={"selector": SETTINGS_PANEL}, maxLength=2000)
    low = t.lower()
    if not r.get("isError") and "credits" in low:
        return low
    low = m.page_text().lower()
    return low if "will use" in low else ""


def open_settings(m):
    """Mở bảng cài đặt. Giao diện Flow đổi nên thử lần lượt: nút 'Settings trigger' (theo chữ/aria),
    selector cũ, rồi chip hiển thị tỉ lệ. Không bao giờ bấm nút tạo."""
    attempts = (lambda: m.click_text("Settings trigger"),
                lambda: m.click_sel(SETTINGS_BTN),
                lambda: m.click_text("crop_16_9"))
    for go in attempts:
        try:
            go()
        except RuntimeError:
            continue
        time.sleep(1.5)
        low = _panel_text(m)
        if low:
            return low
    return ""


def video_settings(ctx):
    """Mở bảng cài đặt, kiểm tra, trả về credit cho một clip."""
    m = ctx.m
    low = open_settings(m)
    if not low:
        _leave_detail(m)
        low = open_settings(m)
    if not low:
        stop(ctx, "video settings mismatch: target_not_found: settings panel did not open")
    cr, why = parse_video_settings(low)
    m.call("page_pressKey", key="Escape")
    if why:
        stop(ctx, why)
    time.sleep(1)
    chip = m.page_text().lower()
    if "x1" not in chip:
        stop(ctx, "batch is not x1")
    return cr


def one_clip(ctx, name, prompt):
    cfg, m = ctx.cfg, ctx.m
    dst = os.path.join(cfg["clipdir"], name + ".mp4")
    safety(ctx, "before " + name)
    cr = video_settings(ctx)
    ok, why = credit_decision(cr, ledger_total(cfg["ledger"]), cfg["clip_budget"], cfg["day_budget"])
    if not ok:
        stop(ctx, "%s %s" % (name, why))
    type_prompt(m, prompt)
    mark_failed_baseline(ctx)
    tile_before = tile_identity(m)
    t0 = time.time()
    m.click_sel(GENERATE_BTN)
    with open(cfg["ledger"], "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.strftime("%F %T"), "clip": name, "credits": cr}) + "\n")
    time.sleep(5)
    seen, quiet = False, 0
    while time.time() - t0 < 6 * 60:
        time.sleep(10)
        txt = safety(ctx, "generating " + name)[1]
        if re.search(r"\d{1,3}%", txt):
            seen, quiet = True, 0
        else:
            quiet += 1
            if (seen and quiet >= 2) or (not seen and quiet >= 6 and time.time() - t0 > 60):
                break
    else:
        stop(ctx, "video did not finish in 6 min for " + name)
    time.sleep(3)
    safety(ctx, "after gen " + name)
    appeared = new_tile_appeared(tile_before, tile_identity(m))
    if appeared is False:
        _recover_ui(m)
        raise GenFail("%s: no new tile after generate (generation did not start or failed)" % name)
    if not seen and appeared is None:
        # Không thấy % và cũng không có bằng chứng ô mới: không coi là đã tạo xong.
        _recover_ui(m)
        raise GenFail("%s: generation never started (no progress seen, new tile not confirmed)" % name)
    m.click_sel(NEWEST_TILE)
    time.sleep(5)
    ts = time.time()
    m.click_text("Download")
    time.sleep(1.5)
    m.click_text("720p")
    f = None
    for _ in range(60):
        time.sleep(1)
        f = newest_download(cfg["downloads"], ts)
        if f and f.endswith(".mp4"):
            time.sleep(1)
            break
        f = None
    if not f:
        _recover_ui(m)
        raise GenFail("%s: video download missing after 60 s" % name)
    try:
        verify_download(f, library_files(cfg, ".mp4"), dst, name)
    except GenFail:
        _recover_ui(m)
        raise
    shutil.move(f, dst)
    if not os.path.isfile(dst) or os.path.getsize(dst) <= 0:
        raise GenFail("%s: saved file missing or empty" % name)
    _leave_detail(m)
    time.sleep(2)
    return time.time() - t0


def main_video(ctx):
    cfg = ctx.cfg
    os.makedirs(cfg["clipdir"], exist_ok=True)
    if cfg["new_project"]:
        ensure_video_mode(ctx)
    with open(cfg["queue"], encoding="utf-8") as f:
        clips = parse_clips(f.read())
    last, streak, fails = 0, 0, []
    for name, prompt in clips:
        if os.path.exists(os.path.join(cfg["clipdir"], name + ".mp4")):
            continue
        wait = VGAP - (time.time() - last)
        if last and wait > 0:
            time.sleep(wait)
        last = time.time()
        try:
            d = one_clip(ctx, name, prompt)
        except GenFail as e:
            streak += 1
            fails.append(name)
            log("FAIL %s %s" % (name, e))
            write_status(cfg, "last fail %s: %s" % (name, e))
            if streak >= 3:
                stop(ctx, "3 consecutive failures: " + str(e)[:150])
            continue
        streak = 0
        log("OK %s %.0fs credits_today=%d" % (name, d, ledger_total(cfg["ledger"])))
        write_status(cfg, "last ok " + name)
    write_status(cfg, "DONE video" + (" (%d FAIL: %s)" % (len(fails), " ".join(fails)) if fails else ""))
    log("DONE video")


def main():
    cfg = load_config()
    errs = validate_config(cfg)
    if errs:
        for e in errs:
            print("LOI:", e, file=sys.stderr)
        sys.exit(1)
    ctx = Ctx(cfg)
    ctx.m = MCP(cfg["mcp_cmd"])
    try:
        open_flow_tab(ctx)
        if cfg["probe"]:
            print(ctx.m.info()[:6000])
            print(ctx.m.page_text()[:3000])
            os.makedirs(cfg["lib"], exist_ok=True)
            ctx.m.shot(os.path.join(cfg["lib"], "probe.png"))
        elif cfg["video"]:
            main_video(ctx)
        else:
            main_image(ctx)
    finally:
        restore_tab(ctx)
        ctx.m.close()


if __name__ == "__main__":
    main()
