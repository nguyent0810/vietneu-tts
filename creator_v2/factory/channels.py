"""Cấu hình 3 kênh — một chỗ duy nhất. Mọi script nhận --channel FS|CL|BUD.

Mỗi kênh: file credential YouTube, module "dòng nội dung", các tiền tố slug
được phép đăng. Ba kênh nằm trên BA Google Cloud project khác nhau (đã kiểm
21/09/2026), nên mỗi kênh có trần upload ~92/ngày riêng.
"""
from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

# Máy sản xuất: C:\Tools\Youtuber\... Máy khác đặt biến môi trường YT_CREDS_DIR.
# Credential (refresh_token) không bao giờ nằm trong repo này.
CREDS_DIR = Path(os.environ.get("YT_CREDS_DIR", r"C:\Tools\Youtuber\vietneu-tts\.youtube_channels"))

# pacing = (khoảng cách tối thiểu giữa hai lần UPLOAD, tính bằng phút; số upload
# tối đa trong 24 giờ trượt). Channel (factory/channel.py) cưỡng chế cho MỌI
# đường đăng. Tính theo giờ upload, không theo giờ lên sóng.
#   CL: chính sách sau sự cố 30/09 (61 upload/ngày -> rơi khỏi feed): 3 giờ/lần.
#   FS/BUD: không giãn phút (run_pipeline giết chặng sau 2 giờ, chưa có lịch tự
#   chạy `resume`), nhưng tối đa 24/ngày -- nhỏ hơn cú dồn đã làm CL dính.
# Lý do: docs/audit/2026-10-05-channel-design.md.
#
# rotate / pinned = thí nghiệm xoay giờ của vòng phản hồi (factory/rotation.py):
# mỗi ngày các dòng không ghim đổi giờ đăng cho nhau, để tách "dòng kém" khỏi
# "giờ kém". Dòng Lịch ghim giờ hẹn quen (FS Lịch nằm ngoài PILLARS, do
# make_lich_month sinh, nên không cần ghim). CL TẮT trong giai đoạn cứu kênh.
# Lý do: docs/audit/2026-10-05-feedback-loop-design.md.
CHANNELS = {
    "FS": {"ten": "Phong Thủy", "creds": "phong_thuy.json", "lines": "factory.pillars.topics",
           "prefixes": ("lich-", "giap-", "tru-", "dich-", "menh-"),
           "pacing": (0, 24), "rotate": True},
    "CL": {"ten": "Hình Sự", "creds": "hinh_su.json", "lines": "factory.lines.cl",
           "prefixes": ("cl-hieusai-", "cl-dieu-", "cl-luadao-", "cl-hoso-", "cl-truyen-", "cl-hs-"),
           "pacing": (0, 90), "rotate": False},   # chủ kênh 16/12/2026: bỏ trần 10/24h, chỉ giới hạn theo quota token kênh (như MIM/CK); uploadLimitExceeded vẫn được publish_batch bắt và hoãn
    "BUD": {"ten": "Phật Giáo", "creds": "phat_giao.json", "lines": "factory.lines.bud",
            "prefixes": ("bud-lich-", "bud-visao-", "bud-hieulam-", "bud-phapcu-", "bud-sophap-"),
            "pacing": (0, 24), "rotate": True, "pinned": ("lich",)},
    # Kênh công nghệ, đổi hướng 05/10/2026 (docs/channels/mind-in-the-machine/2026-10-05-analysis.md):
    # AI dễ hiểu + công nghệ đã thay đổi thế giới. Chưa có dòng nội dung -> lines=None;
    # bật rotate khi có 3 dòng Short.
    # 06/10/2026: upload bằng API qua OAuth client của GCP project kênh CL (đã audit) ->
    # mind_machine_cl.json. (mind_machine.json cũ thuộc project CHƯA audit: video upload
    # bằng nó bị khoá private vĩnh viễn -- chỉ dùng để đọc.) Muốn quay lại upload tay qua
    # Studio: thêm "upload": "manual" (quy trình factory/manual.py).
    "MIM": {"ten": "Mind in the Machine", "creds": "mind_machine_cl.json", "lines": None,
            # pacing 12/10/2026 (chủ kênh): giãn 60 -> 1 phút. Sự cố 30/09 là do nhiều agent upload song song; nay một chuỗi mỗi kênh
            # (scripts/run_chain.py khoá theo tên chuỗi). Trần 6/24 giờ cũng BỎ (chủ kênh, cùng ngày): giới hạn thật là quota ngày của
            # GCP project (~92 upload/ngày, MIM + CK + CL dùng CHUNG project CL) -- hết quota thì publish_batch tự hoãn. 90 = "không chặn".
            "prefixes": ("mim-", "long-"), "pacing": (1, 90), "rotate": False},
    # Kênh tài chính cá nhân "Biểu Đồ Biết Nói" -- tiền bạc, giải thích bằng dữ liệu (cũ: VN-Index Overview, khởi động lại 06/10/2026; 45 video cũ đã ẩn,
    # trạng thái gốc: output/channels/CK/hidden_2026-10-06.json). Chỉ GIẢI THÍCH bằng dữ liệu quá khứ -- không
    # khuyến nghị mua/bán tài sản nào (docs/channels/chung-khoan/). Upload API qua project CL.
    "CK": {"ten": "Biểu Đồ Biết Nói", "creds": "chung_khoan.json", "lines": None,
           "prefixes": ("ck-", "long-"), "pacing": (1, 90), "rotate": False},   # như MIM (12/10/2026)
}


def pick(argv: list[str] | None = None, default: str = "FS") -> str:
    """Đọc --channel X từ argv (mặc định FS để lệnh cũ chạy y như trước)."""
    argv = sys.argv if argv is None else argv
    ch = argv[argv.index("--channel") + 1] if "--channel" in argv else default
    if ch not in CHANNELS:
        sys.exit(f"kênh lạ {ch!r} (có: {', '.join(CHANNELS)})")
    return ch


def creds_path(ch: str) -> Path:
    return CREDS_DIR / CHANNELS[ch]["creds"]


def upload_mode(ch: str) -> str:
    """"api" (mặc định): máy upload qua Channel. "manual": người upload qua Studio."""
    return CHANNELS[ch].get("upload", "api")


def prefixes(ch: str) -> tuple[str, ...]:
    return CHANNELS[ch]["prefixes"]


def lines(ch: str):
    mod = CHANNELS[ch]["lines"]
    if mod is None:
        sys.exit(f"kênh {ch} chưa có dòng nội dung (factory/channels.py: lines=None)")
    return importlib.import_module(mod)


def available() -> list[str]:
    """Kênh có credential trên MÁY NÀY. Script "chạy cho mọi kênh" dùng cái
    này: máy sản xuất không có credential MIM, máy này không có FS/BUD/CL."""
    have = [ch for ch in CHANNELS if creds_path(ch).exists()]
    skipped = [ch for ch in CHANNELS if ch not in have]
    if not have:
        sys.exit(f"không thấy credential kênh nào trong {CREDS_DIR} (đặt YT_CREDS_DIR?)")
    if skipped:
        print(f"bỏ qua (không có credential trên máy này): {', '.join(skipped)}", file=sys.stderr)
    return have
