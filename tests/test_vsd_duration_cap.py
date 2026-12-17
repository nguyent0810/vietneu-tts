import pytest

from pipelines.vsd import pipeline as vsd


def _run(monkeypatch, tmp_path, seconds):
    mp4 = tmp_path / "a.mp4"
    mp4.write_bytes(b"x")
    monkeypatch.setattr(vsd, "_json", lambda *a, **k: {"layout": {"ok": True}})
    monkeypatch.setattr(vsd, "_duration_probe", lambda p: (seconds, True))
    vsd.qa_render({"id": "gt4_test"}, mp4)


@pytest.mark.parametrize("sec", [15.0, 59.9, 77.0, 90.0])
def test_giai_thoai_60_90s_qua(monkeypatch, tmp_path, sec):
    _run(monkeypatch, tmp_path, sec)


@pytest.mark.parametrize("sec", [14.9, 90.5])
def test_ngoai_khoang_bi_chan(monkeypatch, tmp_path, sec):
    with pytest.raises(RuntimeError, match="outside"):
        _run(monkeypatch, tmp_path, sec)
