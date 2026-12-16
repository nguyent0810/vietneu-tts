"""Một render một lúc (Oracle 16/12: 3 render song song trên 2 OCPU -> quá giờ hàng loạt)."""
import fcntl

from pipelines.vsd import pipeline


def test_render_ban_thi_bo_qua(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "QUEUED", tmp_path)
    called = []
    monkeypatch.setattr(pipeline, "_next_render_locked", lambda timeout: called.append(timeout) or 0)
    monkeypatch.setattr(pipeline, "log_event", lambda *a, **k: None)
    with (tmp_path / ".render.lock").open("a+") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        assert pipeline.next_render(10) == pipeline.EXIT_EMPTY
        assert called == []
        fcntl.flock(held, fcntl.LOCK_UN)
    assert pipeline.next_render(10) == 0
    assert called == [10]
