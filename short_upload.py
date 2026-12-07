"""Upload 1 Short lên YouTube -- lớp mỏng quanh youtube_upload.py, chỉ
khác Long ở chỗ category mặc định và không cần thêm playlist "Giải Mã
Kinh Địa Tạng" (Short không thuộc series đó theo cùng cách Long thuộc).

QUAN TRỌNG: bất kỳ script nào gọi module này (hoặc youtube_upload.py trực
tiếp) đều cần set biến môi trường SSL_CERT_FILE trỏ tới bundle cert của
certifi trước khi chạy, nếu không sẽ dính SSLCertVerificationError -- xem
ghi chú trong batch runner.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from youtube_upload import VideoMetadata, needs_ai_disclosure, synthetic_media_description, upload_video  # noqa: E402


def upload_short(video_path: str, title: str, description: str, tags: list[str],
                  publish_at: str, credentials_path: str, language: str | None = None,
                  channel: str | None = None, lane: str | None = None,
                  allow_retire: bool = False, ai_faces: bool = False, ai_realistic: bool = False) -> str:
    """Trả về video_id. category_id=22 (People & Blogs) giống Long -- nhất
    quán với cách kênh đã phân loại nội dung trước đây."""
    if channel and lane:
        from library.tools.lib import enforce_lane
        enforce_lane(channel, lane, allow_retire)
    else:
        missing = "channel" if not channel else "lane"
        print(f"CẢNH BÁO: upload_short thiếu {missing}; bỏ qua kiểm tra retire lane (caller cũ cần cập nhật).")
    metadata = VideoMetadata(
        title=title, description=synthetic_media_description(description, ai_faces, ai_realistic), tags=tags,
        category_id="22", privacy_status="private", publish_at=publish_at, language=language,
        # answer/14328491: bật nhãn khi có mặt AI HOẶC cảnh AI như thật về người/sự kiện/địa điểm có thật, nhạc AI.
        contains_synthetic_media=True if needs_ai_disclosure(ai_faces=ai_faces, ai_realistic=ai_realistic) else None,
    )
    result = upload_video(video_path, metadata, credentials_path)
    return result["id"]
