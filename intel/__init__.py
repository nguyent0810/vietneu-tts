"""intel/: máy research + analytics cho các kênh (plan oracle_intel 04/12, issue #642).

Chỉ dùng stdlib ở phần nền (config, store, http, quota, tiers). Chạy được trên Mac lẫn Oracle aarch64:

    python -m intel selftest     # tự kiểm ngoại tuyến (máy chủ giả cục bộ, không gọi mạng thật)
    python -m intel migrate      # tạo/nâng cấp DB tại $INTEL_HOME/db/intel.sqlite
    python -m intel status       # phiên bản schema, số dòng, quota hôm nay
"""

__version__ = "0.1.0"
