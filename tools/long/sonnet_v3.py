"""Sonnet viết lời Long dự phòng khi agy (và Gemini web) hết lượt — khuôn v3, hai lượt viết rồi tự đọc lại.

Cách làm và số đo: docs/prompts/long-v3/sonnet_du_phong.md (PO 12/12/2026 duyệt làm dự phòng).

    python tools/long/sonnet_v3.py --prompt prompt.txt --sample giong_mau.txt --out <thư mục>

`prompt.txt` là prompt v3 Long vừa đã điền đủ (khuon_long_vua.md), giống hệt bản gửi agy. Khuôn Long dài viết nhiều lượt
trong một chat ("viết tiếp"), script chưa hỗ trợ nên từ chối. Script:
1. thay khối "Nhịp điệu và Hơi thở" (luật câu ngắn làm Sonnet chặt câu cụt) bằng khối dòng chảy + tối đa 3 mục liệt kê;
2. chèn giọng mẫu trước mục "MỞ BÀI KHÁC CÁC BÀI GẦN ĐÂY";
3. chạy `claude -p --model sonnet` trong một thư mục tạm NGOÀI repo (người viết không đọc CLAUDE.md, tài liệu kỹ thuật);
4. lượt hai: chính Sonnet đọc lại bản nháp như người nghe, nối câu cụt, soát dữ kiện, bỏ câu nói về chính bài.
Ra `draft.txt` (lượt một) và `prose.txt` (lượt hai). Lead vẫn biên tập cuối như với bản agy.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

NHIP_OLD_START = "1. Nhịp điệu và Hơi thở:"
NHIP_OLD_END = "2. Xử lý thông tin cho thính giác:"
NHIP_NEW = """1. Nhịp điệu và Hơi thở:
◦ Viết như một dòng chảy liền: câu dài câu ngắn xen nhau, nối ý bằng dấu phẩy và các chữ "nhưng", "vì vậy", "mà"; câu ngắn chỉ để dành cho chỗ nhấn. Không chặt một ý thành nhiều câu cụt.
◦ Một danh sách dài (năm sinh, tên tuổi) chỉ đọc tối đa ba mục trong lời, phần còn lại nói người nghe dừng hình xem bảng.
"""
SAMPLE_ANCHOR = "MỞ BÀI KHÁC CÁC BÀI GẦN ĐÂY"
FACTS_MARK = "=== DỮ KIỆN ==="
START_LINE = "Hãy bắt đầu viết kịch bản ngay bây giờ."
LONG_DAI_MARK = "Lượt này viết từ đầu tới hết hồi thứ hai"

REVISE_HEAD = """Dưới đây là bản nháp lời đọc của bạn và phần DỮ KIỆN gốc. Hãy đọc to bản nháp trong đầu như một thính giả nghe lần đầu, rồi viết lại thành bản cuối:
- Chỗ nào nghe cụt, khô, như đang giải thích luật: nối thành dòng chảy, thêm hình ảnh cụ thể, giữ câu ngắn chỉ ở chỗ nhấn.
- Soát từng ngày, tháng, năm, tên riêng, con số với DỮ KIỆN; sai thì sửa, không có trong DỮ KIỆN thì bỏ.
- Bỏ mọi câu nói về chính bài ("tôi sẽ trả lời", "câu trả lời sẽ khiến bạn", "trong video này").
- Giữ nguyên cấu trúc kịch, cú lật và câu kết nếu chúng đã tốt; giữ câu khép bắt buộc của kênh nếu bản nháp có. Không thêm luận giải mới ngoài dữ kiện.
Chỉ xuất bản cuối, văn bản thuần, không ghi chú.

"""


def check_prompt(prompt: str) -> None:
    """Chặn sớm (trước khi tốn lượt gọi model): prompt Long dài hoặc thiếu khối DỮ KIỆN."""
    if LONG_DAI_MARK in prompt:
        raise ValueError("prompt Long dài (viết nhiều lượt) chưa hỗ trợ: dùng khuon_long_vua.md")
    if FACTS_MARK not in prompt:
        raise ValueError(f"prompt không có '{FACTS_MARK}'")


def adapt_prompt(prompt: str, sample: str | None) -> str:
    """Prompt v3 -> prompt cho Sonnet: đổi khối nhịp, chèn giọng mẫu. Lỗi nếu prompt không có khối mong đợi."""
    check_prompt(prompt)
    a = prompt.find(NHIP_OLD_START)
    b = prompt.find(NHIP_OLD_END, a + 1) if a >= 0 else -1
    if a < 0 or b < 0:
        raise ValueError("prompt không có khối 'Nhịp điệu và Hơi thở' (rồi tới mục 2) của khuôn v3")
    out = prompt[:a] + NHIP_NEW + prompt[b:]
    if sample and sample.strip():
        if SAMPLE_ANCHOR not in out:
            raise ValueError(f"prompt không có mục '{SAMPLE_ANCHOR}' để chèn giọng mẫu")
        block = ("GIỌNG MẪU ĐỂ NGHE NHỊP (bài khác của kênh; học nhịp câu và cách dẫn, không chép câu, "
                 "không chép đề tài):\n\"" + sample.strip() + "\"\n\n")
        out = out.replace(SAMPLE_ANCHOR, block + SAMPLE_ANCHOR, 1)
    return out


def revise_prompt(prompt: str, draft: str) -> str:
    """Lời giao lượt hai: DỮ KIỆN gốc (cắt từ prompt) + bản nháp."""
    if FACTS_MARK not in prompt:
        raise ValueError(f"prompt không có '{FACTS_MARK}'")
    facts = prompt.split(FACTS_MARK, 1)[1].split(START_LINE, 1)[0].strip()   # bỏ cả phần sau dòng bắt đầu viết
    return REVISE_HEAD + FACTS_MARK + "\n" + facts + "\n\n=== BẢN NHÁP ===\n" + draft.strip() + "\n"


def run_sonnet(text: str, model: str = "sonnet", timeout: int = 1800) -> str:
    with tempfile.TemporaryDirectory(prefix="sonnet_v3_") as tmp:   # ngoài repo: không nạp CLAUDE.md của dự án
        r = subprocess.run([shutil.which("claude") or "claude", "-p", "--model", model], input=text, text=True,
                           encoding="utf-8", errors="replace", capture_output=True, cwd=tmp, timeout=timeout)
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError(f"claude -p lỗi (exit {r.returncode}): {r.stderr.strip()[:500]}")
    return r.stdout


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--prompt", required=True, help="prompt v3 đã điền (giống bản gửi agy)")
    ap.add_argument("--sample", help="file giọng mẫu: một đoạn ~200 chữ của bài cùng kênh nghe hay")
    ap.add_argument("--out", required=True, help="thư mục ghi draft.txt, prose.txt")
    ap.add_argument("--model", default="sonnet")
    a = ap.parse_args(argv)
    prompt = Path(a.prompt).read_text(encoding="utf-8")
    sample = Path(a.sample).read_text(encoding="utf-8") if a.sample else None
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    p1 = adapt_prompt(prompt, sample)          # kiểm prompt trước khi tốn lượt gọi model
    (out / "prompt_sonnet.txt").write_text(p1, encoding="utf-8")
    draft = run_sonnet(p1, a.model)
    (out / "draft.txt").write_text(draft, encoding="utf-8")
    prose = run_sonnet(revise_prompt(prompt, draft), a.model)
    (out / "prose.txt").write_text(prose, encoding="utf-8")
    print(f"draft {len(draft.split())} chữ, prose {len(prose.split())} chữ -> {out / 'prose.txt'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
