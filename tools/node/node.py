"""Máy phụ dùng chung cho mọi kênh (FS, BUD, Văn Sử Địa, MIM, CK, CL). Chạy trên máy chính.

    python tools/node/node.py render --name <job> --dir <thư mục>... --cmd "<lệnh chạy trong ~/vietneu-main trên mint>"
                              [--pull <glob>...] [--priority N] [--team T] [--exclude <glob>...] [--no-wait] [--dry-run]
    python tools/node/node.py busy                    # mint đang bận không? (thoát 0 = bận)
    python tools/node/node.py status | log <job> [-n 60] | cancel <job> | fetch <job>
    python tools/node/node.py qa <file.mp4>            # mac: blackdetect, loudness, silence, lưới 16 khung; ghi <file>_qa/ cạnh file
    python tools/node/node.py archive <thư mục> --team T   # mac: lưu + kiểm sha256, KHÔNG xoá bản máy chính
    python tools/node/node.py img <prompts.md> --out <tên> [--to <thư mục>]   # mac: Grok tạo ảnh, kéo ảnh về

Bí danh ssh: NODE_HOST (mặc định mint), MAC_HOST (mặc định mac). Xem docs/ops/may-phu.md.
Upload YouTube và credentials KHÔNG BAO GIỜ đi qua máy phụ.
"""
from __future__ import annotations

import shlex
import argparse
import json
import os
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nodelib as L  # noqa: E402

RUNNER_SRC = Path(__file__).resolve().parent / "runner.py"
RUNNER = "python3 ~/nodeq/runner.py"


def default_team() -> str:
    """Team của người chạy: NODE_TEAM (mim-ck-cl | fsbud), không có thì tên máy."""
    return os.environ.get("NODE_TEAM") or socket.gethostname().split(".")[0] or "unknown"


def install_runner(host: str, run=L.ssh) -> None:
    run(host, "mkdir -p ~/nodeq && cat > ~/nodeq/runner.py", stdin=RUNNER_SRC.read_bytes(), check=True)


def start_runner(host: str, run=L.ssh) -> None:
    run(host, "nohup setsid nice -n 10 python3 ~/nodeq/runner.py run >> ~/nodeq/runner.log 2>&1 < /dev/null &", check=True)


def submit_job(host: str, job: dict, run=L.ssh) -> None:
    install_runner(host, run)
    r = run(host, f"{RUNNER} submit", stdin=json.dumps(job, ensure_ascii=False))
    if r.returncode:
        raise SystemExit((r.stderr or r.stdout).strip())
    start_runner(host, run)


def get_status(host: str, run=L.ssh) -> dict:
    install_runner(host, run)
    r = run(host, f"{RUNNER} status", check=True)
    return json.loads(r.stdout)


def fmt_status(st: dict) -> str:
    out = []
    run = st.get("running")
    out.append("ĐANG CHẠY: " + (f"{run['name']} (team {run.get('team') or '-'}, {run.get('elapsed_s', 0)}s)" if run else "không"))
    if st.get("waiting"):
        out.append("ĐANG CHỜ: " + st["waiting"].get("reason", ""))
    out.append(f"HÀNG ĐỢI ({len(st.get('queue', []))}):")
    for i, j in enumerate(st.get("queue", []), 1):
        out.append(f"  {i}. {j['name']}  ưu tiên {j.get('priority', 0)}  team {j.get('team') or '-'}")
    out.append("XONG GẦN NHẤT:")
    for j in st.get("done", []):
        tag = " (đã huỷ)" if j.get("cancelled") else ""
        out.append(f"  {j['name']}  rc={j.get('rc')}  {j.get('duration_s')}s{tag}")
    return "\n".join(out)


def fmt_busy(info: dict) -> str:
    run = info.get("running")
    if run:
        eta = f", còn khoảng {info['eta_s']}s" if info.get("eta_s") is not None else ", chưa rõ ETA"
        since = time.strftime("%F %T", time.localtime(run.get("started", 0)))
        return (f"BẬN: job {run['name']} của team {run.get('team') or '-'}, lệnh `{str(run.get('cmd'))[:100]}`, "
                f"từ {since} ({run.get('elapsed_s', 0)}s){eta}; hàng đợi {info.get('queued', 0)} job")
    if info.get("queued"):
        return f"BẬN: {info['queued']} job đang chờ trong hàng đợi (runner sắp chạy)"
    if info.get("foreign"):
        f = info["foreign"][0]
        return f"BẬN: render ngoài hàng đợi, pid {f['pid']} {f['cmd']} (đã chạy {f['etimes']}s). KHÔNG giết, hãy xếp hàng và chờ"
    return "RẢNH"


def wait_done(host: str, name: str, poll: int = 30, run=L.ssh, sleep=time.sleep) -> dict | None:
    while True:
        st = get_status(host, run)
        for j in st["done"]:
            if j["name"] == name:
                return j
        if not any(j["name"] == name for j in st["queue"]) and not (st["running"] and st["running"]["name"] == name):
            # đã xong nhưng bị đẩy khỏi 5 dòng gần nhất, hoặc bị huỷ lúc chờ
            r = run(host, f"cat ~/nodeq/done/{name}.json 2>/dev/null")
            return json.loads(r.stdout) if r.stdout.strip() else None
        sleep(poll)


def cmd_render(a) -> int:
    from_pull = a.pull or []
    if a.dir:
        files = L.collect(a.dir, a.exclude)
        L.push(a.host, files, a.dry_run)
    if a.dry_run:
        return 0
    job = {"name": a.name, "team": a.team or default_team(), "cmd": a.job_cmd, "priority": a.priority, "eta_s": a.eta, "pull": from_pull,
           "submitted": time.time()}
    submit_job(a.host, job)
    print(f"đã xếp hàng {a.name} (ưu tiên {a.priority}). Theo dõi: node.py status / log {a.name}", flush=True)
    if a.no_wait:
        return 0
    res = wait_done(a.host, a.name)
    if res is None:
        print("job không còn trong hàng (đã huỷ?)")
        return 1
    print(f"xong: rc={res.get('rc')} sau {res.get('duration_s')}s", flush=True)
    if res.get("rc") == 0 and from_pull:
        print(f"đã kéo {L.pull(a.host, from_pull)} file")
    return int(res.get("rc") or 0)


def cmd_fetch(a) -> int:
    r = L.ssh(a.host, f"cat ~/nodeq/done/{shlex.quote(a.job)}.json")
    if r.returncode:
        print("chưa có job xong tên này")
        return 1
    job = json.loads(r.stdout)
    print(f"đã kéo {L.pull(a.host, job.get('pull') or [], overwrite=a.overwrite)} file")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):    # console Windows mặc định cp1252: tiếng Việt làm lỗi in
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default=L.NODE_HOST, help="bí danh ssh máy dựng (NODE_HOST, mặc định mint)")
    ap.add_argument("--mac", default=L.MAC_HOST, help="bí danh ssh máy mac (MAC_HOST, mặc định mac)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render", help="đồng bộ + xếp hàng một job nặng trên mint")
    r.add_argument("--name", required=True)
    r.add_argument("--dir", nargs="*", default=[], help="thư mục/file (tương đối so với gốc repo) cần có trên mint")
    r.add_argument("--exclude", nargs="*", default=[], help="glob tên file/đường dẫn bỏ qua")
    r.add_argument("--cmd", required=True, dest="job_cmd")
    r.add_argument("--pull", nargs="*", default=[], help="glob (tương đối gốc repo, hỗ trợ **) kéo về khi job xong rc=0")
    r.add_argument("--priority", type=int, default=0, help="lớn chạy trước; cùng mức thì vào trước ra trước")
    r.add_argument("--team", default=None, help="chủ job: mim-ck-cl | fsbud (mặc định NODE_TEAM, rồi tên máy)")
    r.add_argument("--eta", type=int, default=None, help="ước lượng số giây dựng (hiện ở `busy`)")
    r.add_argument("--no-wait", action="store_true")
    r.add_argument("--dry-run", action="store_true", help="chỉ in file sẽ gửi")
    sub.add_parser("status")
    lg = sub.add_parser("log")
    lg.add_argument("job")
    lg.add_argument("-n", type=int, default=60)
    sub.add_parser("busy", help="thoát 0 nếu mint bận (kèm ai/việc gì/từ khi nào/ETA), 1 nếu rảnh")
    c = sub.add_parser("cancel", help="chỉ khớp ĐÚNG tên job và chỉ job của team mình")
    c.add_argument("job")
    c.add_argument("--team", default=None)
    c.add_argument("--force-owner-approved", action="store_true", help="chỉ khi chủ kênh đã đồng ý huỷ job của team khác")
    f = sub.add_parser("fetch", help="kéo kết quả (--pull đã khai lúc render) của job đã xong")
    f.add_argument("job")
    f.add_argument("--overwrite", action="store_true")
    q = sub.add_parser("qa")
    q.add_argument("mp4")
    ar = sub.add_parser("archive")
    ar.add_argument("dir")
    ar.add_argument("--team", required=True)
    im = sub.add_parser("img")
    im.add_argument("md")
    im.add_argument("--out", required=True)
    im.add_argument("--to", default=None, help="thư mục lưu ảnh kéo về (mặc định output/node_img/<out>)")
    im.add_argument("--no-wait", action="store_true")
    a = ap.parse_args(argv)

    if a.cmd == "render":
        return cmd_render(a)
    if a.cmd == "status":
        print(fmt_status(get_status(a.host)))
        return 0
    if a.cmd == "log":
        install_runner(a.host)
        r = L.ssh(a.host, f"{RUNNER} log {shlex.quote(str(a.job))} {int(a.n)}")
        print(r.stdout, end="")
        return r.returncode
    if a.cmd == "cancel":
        install_runner(a.host)
        team = a.team or default_team()
        force = " --force" if a.force_owner_approved else ""
        r = L.ssh(a.host, f"{RUNNER} cancel {shlex.quote(a.job)} {shlex.quote(team)}{force}")
        print({"queued": "đã gỡ khỏi hàng đợi", "running": "đã gửi SIGTERM cho nhóm tiến trình của job",
               "denied": f"TỪ CHỐI: job này không thuộc team {team}; chỉ huỷ job của mình"}.get(r.stdout.strip(),
              "không có job nào tên đúng như vậy"))
        return 0 if r.returncode == 0 else 1
    if a.cmd == "busy":
        install_runner(a.host)
        r = L.ssh(a.host, f"{RUNNER} busy")
        print(fmt_busy(json.loads(r.stdout)))
        return r.returncode
    if a.cmd == "fetch":
        return cmd_fetch(a)
    if a.cmd == "qa":
        out = L.qa_mp4(Path(a.mp4), a.mac)
        rep = json.loads((out / "report.json").read_text(encoding="utf-8"))
        print(f"thời lượng {rep['duration_s']}s; đen: {rep['blackdetect']}; loudness: {rep['loudness']}; "
              f"im lặng: {len(rep['silencedetect'])} đoạn; {rep['elapsed_s']}s\n-> {out}")
        return 0
    if a.cmd == "archive":
        print(L.archive_dir(Path(a.dir), a.team, a.mac))
        print("đã lưu; máy chính giữ nguyên (lệnh này không xoá gì)")
        return 0
    if a.cmd == "img":
        L.grok_images(Path(a.md), a.out, Path(a.to) if a.to else L.ROOT / "output" / "node_img" / a.out, a.mac, not a.no_wait)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
