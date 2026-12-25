"""Sổ upload BUD/FS: giữ chỗ trước byte đầu, hỏi lại phiên khi đứt, trần upload/24 giờ mặc định tắt (bật lại bằng GUARDED), CL không đổi."""
from datetime import datetime, timedelta, timezone

import pytest

import youtube_upload as U


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(U, "UPLOAD_LOG", tmp_path / "log.json")
    monkeypatch.setattr(U, "_refresh_or_raise", lambda c: "tok")
    vid = tmp_path / "a.mp4"
    vid.write_bytes(b"x" * 100)
    calls = {"init": 0}

    def init(*a, **k):
        calls["init"] += 1
        return "https://upload/session1"
    monkeypatch.setattr(U, "_init_resumable_session", init)
    return vid, calls, monkeypatch


def test_interrupted_upload_resumes_instead_of_new_video(env):
    vid, calls, mp = env
    mp.setattr(U, "_upload_chunks", lambda *a, **k: (_ for _ in ()).throw(U.YouTubeUploadError("mất mạng")))
    with pytest.raises(U.YouTubeUploadError):
        U.upload_video(vid, U.VideoMetadata(title="t"), ".youtube_channels/phat_giao.json")
    assert U._log_load()[next(iter(U._log_load()))]["session"] == "https://upload/session1"   # giữ trước byte đầu
    mp.setattr(U, "_query_session", lambda url, n: ("done", {"id": "VID1"}))                 # thật ra đã tạo xong
    assert U.upload_video(vid, U.VideoMetadata(title="t"), ".youtube_channels/phat_giao.json")["id"] == "VID1"
    assert calls["init"] == 1                                                                 # không mở phiên thứ hai
    with pytest.raises(U.YouTubeUploadError, match="đã upload"):
        U.upload_video(vid, U.VideoMetadata(title="t"), ".youtube_channels/phat_giao.json")


def test_dead_session_needs_human(env):
    vid, calls, mp = env
    mp.setattr(U, "_upload_chunks", lambda *a, **k: (_ for _ in ()).throw(U.YouTubeUploadError("x")))
    with pytest.raises(U.YouTubeUploadError):
        U.upload_video(vid, U.VideoMetadata(title="t"), ".youtube_channels/phong_thuy.json")
    mp.setattr(U, "_query_session", lambda url, n: ("dead", 404))
    with pytest.raises(U.UploadInDoubt):
        U.upload_video(vid, U.VideoMetadata(title="t"), ".youtube_channels/phong_thuy.json")
    assert U.forget(vid) == 1


def test_no_cap_by_default():
    now = datetime(2026, 10, 5, 12, tzinfo=timezone.utc)
    log = {f"phat_giao.json|/v{i}|1": {"key": "phat_giao.json", "ts": (now - timedelta(minutes=i)).isoformat()}
           for i in range(60)}
    assert U.pacing_hold_until("phat_giao.json", log, now) is None
    assert U.pacing_hold_until("phong_thuy.json", log, now) is None


@pytest.mark.parametrize("bad", [0, -1, True, "24"])
def test_bad_cap_rejected(monkeypatch, bad):
    monkeypatch.setitem(U.GUARDED, "phat_giao.json", bad)
    with pytest.raises(ValueError):
        U.pacing_hold_until("phat_giao.json", {}, datetime(2026, 10, 5, tzinfo=timezone.utc))


def test_pacing_cap_24_per_24h_by_upload_time(monkeypatch):
    monkeypatch.setitem(U.GUARDED, "phat_giao.json", 24)
    now = datetime(2026, 10, 5, 12, tzinfo=timezone.utc)
    log = {f"phat_giao.json|/v{i}|1": {"key": "phat_giao.json", "ts": (now - timedelta(hours=1, minutes=i)).isoformat()}
           for i in range(24)}
    until = U.pacing_hold_until("phat_giao.json", log, now)
    assert until and until > now
    log.popitem()
    assert U.pacing_hold_until("phat_giao.json", log, now) is None


def test_other_channels_untouched(env):
    vid, calls, mp = env
    mp.setattr(U, "_upload_chunks", lambda *a, **k: {"id": "CL1"})
    assert U.upload_video(vid, U.VideoMetadata(title="t"), ".youtube_channels/hinh_su.json")["id"] == "CL1"
    assert not U.UPLOAD_LOG.exists()


def test_language_khai_bao_vao_snippet_khi_co():
    from youtube_upload import VideoMetadata
    body = VideoMetadata(title="t", language="vi").to_api_body()
    assert body["snippet"]["defaultLanguage"] == "vi"
    assert body["snippet"]["defaultAudioLanguage"] == "vi"


def test_language_mac_dinh_khong_khai_bao():
    from youtube_upload import VideoMetadata
    body = VideoMetadata(title="t").to_api_body()
    assert "defaultLanguage" not in body["snippet"] and "defaultAudioLanguage" not in body["snippet"]
