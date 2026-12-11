#!/usr/bin/env python3
"""Cron 15 phút/lần trên máy phụ: kiểm tra máy chính / máy C / máy ảnh qua `tailscale status`.

Cấu hình ở ~/ops/watch.conf (KEY=VALUE, không đưa vào repo):
  MAIN_PC=<tên máy trong tailscale>   MACHINE_C=<tên>   IMAGE_PC=<tên>
  OFFLINE_MIN=60   MAIN_PC_SSH=<alias ssh, tuỳ chọn, để đo ổ D:>   MIN_FREE_GB=10
Ghi log ~/ops/logs/watch.log; khi có sự cố ghi thêm một dòng vào ~/ops/alerts.txt (mỗi sự cố một lần/giờ).
"""
import json
import subprocess
import time
from pathlib import Path

H = Path.home() / "ops"
LOGS = H / "logs"
STATE = H / "watch_state.json"
ALERTS = H / "alerts.txt"


def conf() -> dict:
    d = {"OFFLINE_MIN": "60", "MIN_FREE_GB": "10"}
    p = H / "watch.conf"
    if p.exists():
        for l in p.read_text().splitlines():
            if "=" in l and not l.lstrip().startswith("#"):
                k, v = l.split("=", 1); d[k.strip()] = v.strip()
    return d


def online_map() -> dict:
    r = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
    j = json.loads(r.stdout)
    peers = {}
    for p in j.get("Peer", {}).values():  # khớp cả HostName lẫn nhãn đầu của tên DNS (tên đổi trong admin)
        on = bool(p.get("Online"))
        peers[p["HostName"].lower()] = on
        peers[p.get("DNSName", "").split(".")[0].lower()] = on
    return peers


def main() -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    c, now = conf(), time.time()
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    lines, alerts = [], []
    try:
        peers = online_map()
    except Exception as e:  # tailscale hỏng
        peers = {}
        alerts.append(f"tailscale lỗi: {e}")
    for role in ("MAIN_PC", "MACHINE_C", "IMAGE_PC"):
        name = c.get(role, "").lower()
        if not name:
            continue
        on = peers.get(name)
        s = st.setdefault(role, {"since": now, "online": True, "alerted": 0})
        if on is None:
            lines.append(f"{role}: không thấy trong tailscale"); on = False
        else:
            lines.append(f"{role}: {'online' if on else 'OFFLINE'}")
        if on:
            s["since"], s["online"] = now, True
        else:
            if s["online"]:
                s["since"], s["online"] = now, False
            mins = (now - s["since"]) / 60
            if mins >= float(c["OFFLINE_MIN"]) and now - s["alerted"] > 3600:
                alerts.append(f"{role} offline {mins:.0f} phút"); s["alerted"] = now
    ssh = c.get("MAIN_PC_SSH")
    if ssh:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", ssh,
                            "powershell -NoProfile -Command \"[math]::Round((Get-PSDrive D).Free/1GB,1)\""],
                           capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
        try:
            gb = float(r.stdout.strip().replace(",", "."))
            lines.append(f"D: trống {gb} GB")
            if gb < float(c["MIN_FREE_GB"]) and now - st.get("disk_alerted", 0) > 3600:
                alerts.append(f"ổ D: máy chính còn {gb} GB"); st["disk_alerted"] = now
        except ValueError:
            lines.append("D: không đo được (ssh tới máy chính không được)")
    with open(LOGS / "watch.log", "a", encoding="utf-8") as f:
        f.write(f"{ts} " + "; ".join(lines) + "\n")
    if alerts:
        with open(ALERTS, "a", encoding="utf-8") as f:
            for a in alerts:
                f.write(f"{ts} {a}\n")
    STATE.write_text(json.dumps(st))


if __name__ == "__main__":
    main()
