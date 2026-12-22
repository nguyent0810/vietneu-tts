"""Giờ có múi giờ dùng chung (#985): đọc chuỗi ISO, đổi sang UTC và giờ Việt Nam, in cả hai dạng.

Vì sao có file này: giờ hẹn gõ tay là chỗ dễ sai nhất (tự trừ 7 giờ). Nay lệnh đăng nhận được cả
`2026-12-25T19:00:00+07:00` lẫn `2026-12-25T12:00:00Z`, quy về UTC và in lại cả hai dạng trước khi upload.

Chuỗi KHÔNG có múi giờ: `parse_iso` vẫn hiểu là UTC (đúng như `store.norm_utc`). Lệnh đăng gọi
`announce_publish_at(strict=True)` nên DỪNG (mã thoát 2) kèm cách ghi đúng: trước #985 các chuỗi này cũng không đăng
được (Bundle.validate đòi dạng `...Z`), nay lỗi hiện sớm và nói rõ. `strict=False` giữ cách hiểu UTC kèm CẢNH BÁO.

Chỉ dùng thư viện chuẩn. Giờ Việt Nam = UTC+7, không đổi theo mùa.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

VN_TZ = timezone(timedelta(hours=7))
UTC_FMT = "%Y-%m-%dT%H:%M:%SZ"
VN_FMT = "%H:%M %d/%m/%Y"

# Chuỗi có múi giờ: kết thúc bằng Z hoặc ±HH[:MM].
_HAS_TZ = re.compile(r"(?:[Zz]|[+-]\d{2}(?::?\d{2})?)$")

GUIDE = ("ghi giờ kèm múi giờ, ví dụ 2026-12-25T12:00:00Z (UTC) hoặc 2026-12-25T19:00:00+07:00 (giờ Việt Nam)")


def has_tz(value: str) -> bool:
    """Chuỗi giờ có ghi múi giờ (Z, +00:00, +07:00, ...). Chỉ nhìn phần giờ, không nhìn ngày."""
    s = (value or "").strip()
    if "T" not in s and " " not in s:
        return False
    return bool(_HAS_TZ.search(s.split("T", 1)[-1] if "T" in s else s.split(" ", 1)[-1]))


def parse_iso(value: str) -> tuple[datetime, bool]:
    """(giờ UTC có tzinfo, có ghi múi giờ không). Không có múi giờ thì hiểu là UTC. Ném ValueError khi không đọc được."""
    s = (value or "").strip()
    if not s:
        raise ValueError("chuỗi giờ rỗng")
    tz = has_tz(s)
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00").replace("z", "+00:00"))
    except ValueError as e:
        raise ValueError(f"không đọc được giờ {value!r}; {GUIDE}") from e
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return t.astimezone(timezone.utc), tz


def to_utc_z(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime(UTC_FMT)


def to_vn(t: datetime) -> datetime:
    return t.astimezone(VN_TZ)


def fmt_vn(t: datetime) -> str:
    """Giờ Việt Nam kiểu `19:00 25/12/2026`."""
    return to_vn(t).strftime(VN_FMT)


def both(t: datetime) -> str:
    """Cả hai dạng trên một dòng: `2026-12-25T12:00:00Z = 19:00 25/12/2026 giờ VN (+07:00)`."""
    return f"{to_utc_z(t)} = {fmt_vn(t)} giờ VN (+07:00)"


def announce_publish_at(raw: str, say=print, *, strict: bool = False) -> str:
    """Dành cho lệnh đăng: trả chuỗi UTC chuẩn `...Z` và in lại cả hai dạng giờ.

    - Có múi giờ (Z, +00:00, +07:00): đổi sang UTC, in hai dạng. Chuỗi đã là `...Z` chuẩn thì trả y nguyên.
    - Không có múi giờ hoặc không đọc được:
        strict=True  -> in lý do kèm cách ghi đúng rồi SystemExit(2) (lệnh đăng: Bundle.validate vốn đã từ chối các
                        chuỗi này trước khi upload, nên từ chối sớm và rõ ràng không làm mất đường nào đang chạy).
        strict=False -> giữ cách hiểu cũ (UTC), in CẢNH BÁO kèm hai dạng giờ; không đọc được thì trả nguyên chuỗi."""
    try:
        t, tz = parse_iso(raw)
    except ValueError as e:
        if strict:
            _say(say, f"DỪNG: giờ hẹn không đọc được: {e}")
            raise SystemExit(2) from e
        _say(say, f"CẢNH BÁO giờ hẹn: {e}")
        return raw
    canon = to_utc_z(t)
    if tz:
        _say(say, f"giờ hẹn: {both(t)}" + ("" if canon == raw else f" (nhập {raw})"))
    elif strict:
        _say(say, f"DỪNG: giờ hẹn {raw!r} không ghi múi giờ nên không biết là UTC hay giờ Việt Nam "
                  f"(đọc là UTC thì {both(t)}). Hãy {GUIDE}.")
        raise SystemExit(2)
    else:
        _say(say, f"CẢNH BÁO: giờ hẹn {raw!r} KHÔNG ghi múi giờ, đang hiểu là UTC: {both(t)}.")
        _say(say, f"  Đúng ý thì bỏ qua. Nếu bạn định ghi giờ Việt Nam thì dừng lại và {GUIDE}.")
    return canon


def _takes_flush(say) -> bool:
    return say is print


def _say(say, msg: str) -> None:
    if _takes_flush(say):
        say(msg, flush=True)
    else:
        say(msg)
