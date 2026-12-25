"""Dùng chung cho tests/: bằng chứng giấy phép (hf_evidence) ghi snapshot vào thư mục tạm, không vào chunks_cache thật."""
import sys
from pathlib import Path

import pytest

# Test từ gốc repo dời vào đây (#1058) import thẳng module gốc: `pytest tests/test_x.py` chạy riêng vẫn phải thấy gốc repo.
_ROOT = str(Path(__file__).resolve().parents[1])
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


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


@pytest.fixture(autouse=True)
def _no_real_look(tmp_path, monkeypatch):
    """Look (hf_tone, 04/12): cache bản chỉnh tông ở thư mục tạm; clip không bao giờ gọi ffmpeg thật (RUN_FFMPEG giả ghi
    file đích, FRAMES giả trả khung xám) -> chạy được trên CI không ffmpeg. Test cần ffmpeg thật tự đặt lại hai hook."""
    try:
        import hf_tone
    except ImportError:
        return
    from PIL import Image

    def fake_ffmpeg(cmd):
        Path(cmd[-1]).write_bytes(b"toned:" + Path(cmd[cmd.index("-i") + 1]).read_bytes()[:64])
        return 0
    monkeypatch.setattr(hf_tone, "CACHE", tmp_path / "tone_cache")
    monkeypatch.setattr(hf_tone, "RUN_FFMPEG", fake_ffmpeg)
    monkeypatch.setattr(hf_tone, "FRAMES", lambda path, fracs: [Image.new("RGB", (64, 36), (90, 90, 96)) for _ in fracs])
    monkeypatch.setattr(hf_tone, "_MEASURE", {})


@pytest.fixture(autouse=True)
def _no_real_vibe(tmp_path, monkeypatch):
    """Look PR 2 (hf_vibe): không torch, không trọng số, không mạng trong test. Cache vector + log hiệu chỉnh ở thư mục tạm;
    `weights_dir` luôn None -> `available()` False trừ khi test đặt `hf_vibe.SCORER` (scorer giả, tests/look_fakes.py)."""
    try:
        import hf_vibe
    except ImportError:
        return
    monkeypatch.setattr(hf_vibe, "CACHE", tmp_path / "vibe_cache")
    monkeypatch.setattr(hf_vibe, "MODEL_DIR", tmp_path / "models_empty")
    monkeypatch.setattr(hf_vibe, "weights_dir", lambda download=False: None)
    monkeypatch.setattr(hf_vibe, "_STATE", {})
    monkeypatch.setattr(hf_vibe, "_TEXT", {})
    monkeypatch.setattr(hf_vibe, "SCORER", None)


@pytest.fixture(autouse=True)
def _asset_remote_isolated(tmp_path, monkeypatch):
    """Kho xa (library/tools/assets.py): không dùng remote/cấu hình thật (env của shell, ~/.config), cache tải về ở tmp,
    prune không dời file vào ~/.Trash thật."""
    monkeypatch.delenv("ASSET_REMOTE", raising=False)
    monkeypatch.delenv("ASSET_REMOTE_ROOT", raising=False)
    monkeypatch.setenv("ASSET_REMOTE_ENV_FILE", str(tmp_path / "no_asset_remote.env"))
    monkeypatch.setenv("ASSET_CACHE", str(tmp_path / "asset_cache"))
    monkeypatch.setenv("ASSET_PRUNE_TRASH", str(tmp_path / "trash"))
