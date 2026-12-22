import pytest


@pytest.fixture(autouse=True)
def _no_qa_tech(monkeypatch):
    """#979: `final` tự quét qa_tech sau khi xong; test do_final dùng final.mp4 giả nên tắt mặc định (test qa_tech tự bật lại)."""
    monkeypatch.setenv("LONG_QA_TECH", "0")


@pytest.fixture(autouse=True)
def _no_channel_titles(monkeypatch, request):
    """Test không phụ thuộc tiêu đề THẬT trên kênh (data/channel_titles thay đổi
    theo ngày). Test nào cần thì tự nạp dữ liệu giả."""
    if "real_titles" in request.keywords:
        return
    from factory.lines import novelty
    monkeypatch.setattr(novelty, "_load", lambda ch: ([], frozenset()))


@pytest.fixture(autouse=True)
def _journal_to_tmp(monkeypatch, tmp_path_factory):
    """Nhật ký thao tác (#978) không được ghi vào output/ops/journal.jsonl thật khi chạy test."""
    monkeypatch.setenv("OPS_JOURNAL_PATH", str(tmp_path_factory.mktemp("ops_journal") / "journal.jsonl"))
