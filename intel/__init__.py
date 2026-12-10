"""intel/: máy research + analytics cho các kênh (plan oracle_intel 04/12, issue #642).

Chỉ dùng stdlib ở phần nền (config, store, http, quota, tiers). Chạy được trên Mac lẫn Oracle aarch64:

    python -m intel selftest     # tự kiểm ngoại tuyến (máy chủ giả cục bộ, không gọi mạng thật)
    python -m intel migrate      # tạo/nâng cấp DB tại $INTEL_HOME/db/intel.sqlite
    python -m intel status       # phiên bản schema, số dòng, quota hôm nay
    python -m intel radar        # T2: thu nguồn ngoài, chấm đề nóng, dựng báo cáo ngày (--fixtures DIR để chạy ngoại tuyến)
    python -m intel agent-pack   # gói thống kê ≤ 3 KB/kênh cho agent (radar cũng tự chạy ở cuối)
    python -m intel corpus-import --kenh fs --json chunks_cache/channel_titles/fs.json   # tiêu đề kênh mình để chống trùng
"""

__version__ = "0.1.0"
