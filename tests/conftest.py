"""Dùng chung cho tests/: bằng chứng giấy phép (hf_evidence) ghi snapshot vào thư mục tạm, không vào chunks_cache thật."""
import pytest


@pytest.fixture(autouse=True)
def _licence_snapshots_tmp(tmp_path, monkeypatch):
    try:
        import hf_evidence
    except ImportError:   # chạy pytest không có gốc repo trên sys.path: test nào cần sẽ tự thêm
        return
    monkeypatch.setattr(hf_evidence, "SNAP_DIR", tmp_path / "licence_snapshots")
