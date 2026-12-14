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
  FLOW_DOWNLOADS      thư mục Tải xuống của Chrome, mặc định ~/Downloads (phải thấy được từ máy chạy script)

Luật cứng (không có công tắc tắt): gặp captcha / "unusual activity" / hết hạn mức / ô lỗi thì DỪNG.
Không giải captcha, không đổi mô hình khi hết hạn mức, không thử lại khi hết hạn mức. File lưu đúng như Flow tải về (công cụ không xử lý watermark).
"""
import base64
import glob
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

# Cụm chữ làm dừng ngay. Giữ "unusual activity" và "failed".
BAD = ["unusual activity", "sign in", "captcha", "quota", "limit reached", "failed"]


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


def text_hits_stop(text):
    """Cụm dừng đầu tiên có trong chữ trang, hoặc None."""
    low = text.lower()
    for b in BAD:
        if b in low:
            return b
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
    hit = text_hits_stop(txt)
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


def type_prompt(m, prompt):
    m.click_sel(PROMPT_SEL)
    time.sleep(1)
    m.call("page_typeText", text=prompt[:2000], speed="fast")
    time.sleep(1)


# ---------------- ảnh ----------------
def one_image(ctx, name, prompt):
    cfg, m = ctx.cfg, ctx.m
    dst = os.path.join(cfg["out"], name + ".png")
    info, txt = safety(ctx, "before " + name)
    if cfg["model"] not in txt and cfg["model"] not in info.lower():
        stop(ctx, "settings chip lost '%s'" % cfg["model"])
    type_prompt(m, prompt)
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
        stop(ctx, "download missing after 30 s for " + name)
    shutil.move(f, dst)
    m.click_text("Done")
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
    problems, last = 0, 0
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
        except Exception as e:
            problems += 1
            log("problem", name, repr(e)[:200])
            if problems >= 3:
                stop(ctx, "3 consecutive problems: " + repr(e)[:150])
    write_status(cfg, "DONE")
    log("DONE")


# ---------------- video ----------------
def video_settings(ctx):
    """Mở bảng cài đặt, kiểm tra, trả về credit cho một clip."""
    m = ctx.m
    m.click_sel(SETTINGS_BTN)
    time.sleep(1.5)
    low = m.call("page_extractText", target={"selector": "flow-prompt-box-settings"}, maxLength=2000)[1].lower()
    mc = re.search(r"will use (\d+) credits", low)
    if "videocam" not in low or VIDEO_MODEL not in low or not mc or "16:9" not in low:
        m.call("page_pressKey", key="Escape")
        stop(ctx, "video settings mismatch: " + low[-200:].replace(chr(10), " "))
    m.call("page_pressKey", key="Escape")
    time.sleep(1)
    if "x1" not in m.page_text().lower():
        stop(ctx, "batch is not x1")
    return int(mc.group(1))


def one_clip(ctx, name, prompt):
    cfg, m = ctx.cfg, ctx.m
    dst = os.path.join(cfg["clipdir"], name + ".mp4")
    safety(ctx, "before " + name)
    cr = video_settings(ctx)
    ok, why = credit_decision(cr, ledger_total(cfg["ledger"]), cfg["clip_budget"], cfg["day_budget"])
    if not ok:
        stop(ctx, "%s %s" % (name, why))
    type_prompt(m, prompt)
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
        stop(ctx, "video download missing after 60 s for " + name)
    shutil.move(f, dst)
    m.click_text("Done")
    time.sleep(2)
    return time.time() - t0


def main_video(ctx):
    cfg = ctx.cfg
    os.makedirs(cfg["clipdir"], exist_ok=True)
    if cfg["new_project"]:
        ensure_video_mode(ctx)
    with open(cfg["queue"], encoding="utf-8") as f:
        clips = parse_clips(f.read())
    last = 0
    for name, prompt in clips:
        if os.path.exists(os.path.join(cfg["clipdir"], name + ".mp4")):
            continue
        wait = VGAP - (time.time() - last)
        if last and wait > 0:
            time.sleep(wait)
        last = time.time()
        d = one_clip(ctx, name, prompt)
        log("OK %s %.0fs credits_today=%d" % (name, d, ledger_total(cfg["ledger"])))
        write_status(cfg, "last ok " + name)
    write_status(cfg, "DONE video")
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
