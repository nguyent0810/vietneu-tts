from pathlib import Path

import stock_image


def test_keys_fall_back_to_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("PEXELS_API_KEY", "pex-env")
    monkeypatch.setenv("PIXABAY_API_KEY", "pix-env")
    assert stock_image.load_keys(tmp_path / "missing.env") == ("pex-env", "pix-env")


def test_env_file_wins_over_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("PIXABAY_API_KEY", "pix-env")
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    f = tmp_path / ".env"
    f.write_text("PIXABAY_API_KEY=pix-file\n", encoding="utf-8")
    assert stock_image.load_keys(f) == (None, "pix-file")


def test_no_file_no_env(tmp_path, monkeypatch):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    assert stock_image.load_keys(Path(tmp_path / "missing.env")) == (None, None)
