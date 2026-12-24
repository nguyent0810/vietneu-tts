#!/usr/bin/env python3
"""Hook SessionStart (compact, resume): in thẻ nhắc cho Lead FS/BUD/VSD vào ngữ cảnh sau khi hội thoại bị nén.
Chỉ đọc file cục bộ. Mọi lỗi đều thoát 0, không chặn phiên. Trần 10.000 ký tự của hook nên cắt ở 9.500."""
import datetime as dt
import re
import subprocess
import sys
from pathlib import Path

LUAT = """## Luật hay quên
- Báo PO tiếng Việt, ngắn, "em/anh", kết quả trước. Tra lời PO: `python3 "@PO_LOG@" search "<từ khoá>"`.
- PO bác hoặc đổi ý thì theo lời mới nhất. Gỡ lịch, xoá, thay bài đã đăng: phải có lời PO.
- Merge PR: đọc `gh pr checks` ở một lượt, merge ở lượt SAU, kèm `--match-head-commit`. Luôn `--repo nguyent0810/vietneu-tts`.
- Không: rm (chuyển ~/.Trash), pkill, git stash, reset --hard, worktree remove --force, in token/IP. Brief agent con phải chép đủ danh sách cấm.
- Danh sách phát YouTube bỏ sót video hẹn giờ: xem lịch từ sổ uploaded*.json rồi hỏi videos.list.
- Đổi chuẩn (thumbnail, khuôn, giọng) thì rà CẢ bài đang hẹn, không chỉ bài mới.
- hf_cleanup.py: Long bắt đầu dựng lại trước bản vá này chưa có dấu bảo vệ; xem danh sách trước khi --apply.
- Playwright: dùng creator_v2/.venv. Whisper: video_tool_clone/.venv-video. Còn lại: .venv.
- Oracle: bài hỏng lúc đăng dùng `tool.py retry-upload`, `retry` chỉ cho đề. Lead góp ý qua SO_TAY.md khi agent nghỉ."""


def _tools() -> Path:
    try:
        return Path(__file__).resolve().parent
    except OSError:                                          # đường dẫn tương đối mà thư mục đang đứng đã bị xoá
        return Path(__file__).parent


def _so_viec(tools: Path) -> list[str]:
    try:
        sys.path.insert(0, str(tools))
        import po_log
        f = Path(po_log.PROJ) / "memory" / "so_viec.md"
        if not f.exists():
            return []
        gio = (dt.datetime.now().timestamp() - f.stat().st_mtime) / 3600
        text = re.sub(r"<!--.*?-->\n?", "", f.read_text(encoding="utf-8", errors="replace"), flags=re.S).strip()[:5200]
        return [text] + ([f"(Sổ việc đã {gio:.0f} giờ chưa sửa: đối chiếu thực tế rồi cập nhật {f.name}.)"] if gio > 3 else [])
    except Exception as e:  # noqa: BLE001 -- mất sổ việc thì vẫn phải in được phần luật
        return [f"(không đọc được sổ việc: {type(e).__name__})"]


def _toi_han() -> list[str]:
    """Việc quá hạn theo tools/review_due.py của repo đang mở; không ở repo thì bỏ qua. Mỗi việc một dòng ngắn."""
    ma = "import sys; sys.path.insert(0, 'tools'); import review_due as R; from datetime import date; print('\\n'.join(R.due(date.today(), R.load())))"
    try:
        if not all(Path(p).is_file() for p in ("tools/review_due.py", "output/cl_staging/review_log.json")):   # worktree không có sổ: đừng báo oan
            return []
        r = subprocess.run([sys.executable, "-X", "utf8", "-c", ma], capture_output=True, encoding="utf-8", errors="replace", timeout=15)
        viec = [x.strip()[:120] for x in r.stdout.splitlines() if x.strip()]
    except Exception:  # noqa: BLE001 -- lời nhắc phụ, hỏng thì thôi
        return []
    return ["## Việc quá hạn (tools/review_due.py)\n" + "\n".join(f"- {x}" for x in viec[:5]) + (f"\n- còn {len(viec) - 5} việc nữa" if len(viec) > 5 else "")] if viec else []


def main() -> None:
    tools = _tools()
    parts = ["# THẺ NHẮC LEAD (tự in sau khi nén). Coi trí nhớ chi tiết là đã mất; tin các mục dưới hơn bản tóm tắt."]
    parts += _so_viec(tools)
    parts += _toi_han()
    parts.append(LUAT.replace("@PO_LOG@", str(tools / "po_log.py")))
    try:
        subprocess.run([sys.executable, str(tools / "po_log.py"), "update"], capture_output=True, timeout=20)
        r = subprocess.run([sys.executable, str(tools / "po_log.py"), "recent", "--days", "2"], capture_output=True, encoding="utf-8", errors="replace", timeout=20).stdout
        parts.append("## Lời PO gần nhất, nguyên văn (cũ đến mới)\n" + r.strip()[-1700:])
    except Exception as e:  # noqa: BLE001
        parts.append(f"(không đọc được sổ lời PO: {e})")
    parts.append("Quy trình đầy đủ: `git show origin/main:docs/ops/lead-runbook-fs-bud-vsd.md`. Skill đang dùng hằng ngày thì gọi bằng công cụ Skill, đừng Read.")
    print("\n\n".join(parts)[:9500])


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")      # trước hết: câu báo lỗi cũng là tiếng Việt
        main()
    except Exception as e:  # noqa: BLE001
        print(f"(thẻ nhắc Lead lỗi: {e})")
    sys.exit(0)
