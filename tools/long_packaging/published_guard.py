"""Chặn sửa video ĐÃ CÔNG KHAI (sự cố 05/12, mượn từ creator_v2 #652).

apply_meta.py và reschedule.py chỉ dành cho video còn hẹn giờ (private). Video có
`status.privacyStatus == "public"` thì dừng, trừ khi chủ kênh đã duyệt và Lead truyền
`--allow-edit-published "<lý do>"`.
"""

from __future__ import annotations

from typing import Any, Optional


class PublishedVideoError(ValueError):
    """Video đã công khai, không được sửa khi chưa có lý do vượt chặn."""


def check_reason(reason: Optional[str]) -> Optional[str]:
    """None = không vượt chặn. Có truyền thì lý do phải không rỗng."""
    if reason is None:
        return None
    if not str(reason).strip():
        raise ValueError("--allow-edit-published cần lý do không rỗng")
    return str(reason).strip()


def privacy_of(raw: Any) -> str:
    """Đọc privacyStatus từ kết quả videos.list (part=status) hoặc dòng lịch có sẵn trường này."""
    if not isinstance(raw, dict):
        return ""
    status = raw.get("status")
    value = (status.get("privacyStatus") if isinstance(status, dict) else None) or raw.get("privacyStatus") or ""
    return str(value).strip().lower()


def guard_public(label: str, video_id: str, raw: Any, reason: Optional[str]) -> None:
    """Dừng nếu video đang công khai và không có lý do; có lý do thì in ra rồi cho qua."""
    if privacy_of(raw) != "public":
        return
    if reason is None:
        raise PublishedVideoError(
            f"DỪNG: {label} ({video_id}) đã CÔNG KHAI trên YouTube -- không sửa video đã lên sóng. "
            f'Nếu chủ kênh đã duyệt thì thêm --allow-edit-published "<lý do>".'
        )
    print(f"CẢNH BÁO: --allow-edit-published sửa video đã công khai {label} ({video_id}); lý do: {reason}")
