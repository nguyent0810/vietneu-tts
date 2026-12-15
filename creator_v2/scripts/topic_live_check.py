"""Chặn dựng lại topic ĐÃ ĐĂNG (sự cố 05/12: cl-kawashima-yoshiko đã công khai từ 01/12 mà vẫn bị render lại).

    python scripts/topic_live_check.py <topic> [<topic> ...]     # mã thoát 1 nếu có topic đã đăng/trùng tiêu đề

Một topic bị coi là đã đăng khi:
  1. upload_log (state done) có dòng slug "long-<topic>" của kênh trong spec; hoặc
  2. một tiêu đề trong spec.youtube.titles (hoặc spec.title) trùng, sau khi chuẩn hoá NFC + bỏ dấu câu +
     chữ thường, với tiêu đề trong data/channel_titles/<CH>.json (do schedule_audit.py lưu).
Chỉ đọc sổ + file, không gọi mạng.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def norm_title(t: str) -> str:
    t = unicodedata.normalize("NFC", t or "").lower()
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def check(topic: str, conn=None, data_dir: Path | None = None, titles_dir: Path | None = None) -> list[str]:
    """Danh sách lý do topic đã đăng (rỗng = chưa thấy dấu hiệu đã đăng)."""
    data_dir = data_dir or ROOT / "data" / "long"
    titles_dir = titles_dir or ROOT / "data" / "channel_titles"
    sp = data_dir / topic / "spec.json"
    if not sp.is_file():
        return [f"{topic}: không có spec.json ({sp})"]
    spec = json.loads(sp.read_text(encoding="utf-8"))
    ch = spec.get("channel", "CL")
    if conn is None:
        from factory import store
        with store.connect() as c:
            return _check(topic, spec, ch, c, titles_dir)
    return _check(topic, spec, ch, conn, titles_dir)


def _check(topic, spec, ch, conn, titles_dir) -> list[str]:
    out = []
    row = conn.execute("SELECT video_id, publish_at FROM upload_log WHERE channel = ? AND slug = ? AND state = 'done'",
                       (ch, f"long-{topic}")).fetchone()
    if row:
        out.append(f"{topic}: đã có trong upload_log (video {row['video_id']}, hẹn {row['publish_at']})")
    tp = titles_dir / f"{ch}.json"
    if tp.is_file():
        live = {}
        for v in json.loads(tp.read_text(encoding="utf-8")).get("videos", []):
            live.setdefault(norm_title(v.get("title", "")), v)
        mine = [t for t in ((spec.get("youtube") or {}).get("titles") or []) + [spec.get("title")] if t]
        for t in mine:
            v = live.get(norm_title(t))
            if v:
                out.append(f"{topic}: tiêu đề \"{t}\" trùng video đã có trên kênh {ch} ({v.get('id')}, {str(v.get('live_at', ''))[:10]})")
    return list(dict.fromkeys(out))


OFF_FORMAT_LIMIT = 2      # #672: quá 2 Long liên tiếp ngoài khuôn đang thử thì cảnh báo


def _format_code(plan_path: Path) -> str | None:
    """Mã H# trong dòng `khuôn:` của plan.md (None nếu không có plan/không mã)."""
    if not plan_path.is_file():
        return None
    sys.path.insert(0, str(ROOT / "motion" / "long"))
    import plan_fields
    return plan_fields.experiment_code(plan_path.read_text(encoding="utf-8"))


def format_drift(topic: str, conn=None, data_dir: Path | None = None, limit: int = OFF_FORMAT_LIMIT) -> list[str]:
    """Cảnh báo (KHÔNG chặn) khi kênh đã lệch khuôn đang thử quá `limit` Long liên tiếp, tính cả `topic` đang định làm.

    Khuôn đang thử mỗi kênh khai trong data/long/_trial_formats.json: {"MIM": "H23", ...} (thiếu file/kênh thì bỏ qua).
    Một Long là "ngoài khuôn" khi plan.md không có mã đó trong dòng `khuôn:`. Các Long trước lấy từ upload_log (state done).
    """
    data_dir = data_dir or ROOT / "data" / "long"
    sp, tf = data_dir / topic / "spec.json", data_dir / "_trial_formats.json"
    if not sp.is_file() or not tf.is_file():
        return []
    ch = json.loads(sp.read_text(encoding="utf-8")).get("channel", "CL")
    code = json.loads(tf.read_text(encoding="utf-8")).get(ch)
    if not code:
        return []
    if _format_code(data_dir / topic / "plan.md") == code:
        return []
    if conn is None:
        from factory import store
        with store.connect() as c:
            return format_drift(topic, c, data_dir, limit)
    rows = conn.execute("SELECT slug FROM upload_log WHERE channel = ? AND slug LIKE 'long-%' AND state = 'done' "
                        "ORDER BY publish_at DESC LIMIT ?", (ch, limit)).fetchall()
    prev = [r["slug"][5:] for r in rows]
    if len(prev) >= limit and all(_format_code(data_dir / t / "plan.md") != code for t in prev):
        return [f"{topic}: kênh {ch} đã {limit} Long liên tiếp ({', '.join(prev)}) ngoài khuôn đang thử {code}; "
                f"Long này cũng ngoài khuôn (xem luat-tam.md, #672)"]
    return []


def main(argv: list[str]) -> int:
    from factory.console import utf8_console
    utf8_console()
    topics = [a for a in argv if not a.startswith("--")]
    if not topics:
        print(__doc__)
        return 2
    bad = 0
    for t in topics:
        probs = check(t)
        for p in probs:
            print("ĐÃ ĐĂNG/TRÙNG:", p)
        bad += bool(probs)
        try:
            for w in format_drift(t):
                print("CẢNH BÁO:", w)
        except Exception as e:      # noqa: BLE001  # cảnh báo không được làm hỏng kiểm tra chính
            print(f"CẢNH BÁO: không kiểm được lệch khuôn ({e})")
        if not probs:
            print(f"{t}: chưa thấy đã đăng")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
