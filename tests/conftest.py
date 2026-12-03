"""Dùng chung cho tests/: bằng chứng giấy phép (hf_evidence) ghi snapshot vào thư mục tạm, không vào chunks_cache thật."""
import pytest


@pytest.fixture(autouse=True)
def _licence_snapshots_tmp(tmp_path, monkeypatch):
    try:
        import hf_evidence
    except ImportError:   # chạy pytest không có gốc repo trên sys.path: test nào cần sẽ tự thêm
        return
    monkeypatch.setattr(hf_evidence, "SNAP_DIR", tmp_path / "licence_snapshots")


@pytest.fixture(autouse=True)
def _no_real_upscaler(tmp_path, monkeypatch):
    """Phóng to AI (hf_upscale) không bao giờ chạy mô hình thật trong test: thư mục trọng số tạm (trống) -> không sẵn sàng,
    trừ khi test tự đặt `hf_upscale.UPSCALER` / `media_plan.UPSCALE`. Máy có spandrel + trọng số vẫn ra kết quả như CI."""
    try:
        import hf_upscale
    except ImportError:
        return
    monkeypatch.setattr(hf_upscale, "MODEL_DIR", tmp_path / "models_none")
    monkeypatch.setattr(hf_upscale, "_STATE", {})
    monkeypatch.setattr(hf_upscale, "weights_path", lambda download=False: None)


@pytest.fixture(autouse=True)
def _openbeelden_offline(tmp_path, monkeypatch):
    """Open Beelden: chỉ mục ở thư mục tạm (trống), không bao giờ gọi mạng thật (test tự đặt GET/PROBE khi cần)."""
    try:
        import hf_openbeelden
    except ImportError:
        return

    def no_net(url):
        raise OSError("không mạng trong test")
    monkeypatch.setattr(hf_openbeelden, "CACHE", tmp_path / "openbeelden_empty")
    monkeypatch.setattr(hf_openbeelden, "GET", no_net)
    monkeypatch.setattr(hf_openbeelden, "PROBE", lambda url: {})
    try:
        from tools.long import media_plan
        monkeypatch.setattr(media_plan, "_OB_STEP", set())
    except ImportError:
        pass
