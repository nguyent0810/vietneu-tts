"""stock_image.env_key (thiết kế 03/12 §2.1): khoá API đọc từ video_tool_clone/.env, không in giá trị. Không mạng."""
from pathlib import Path

import stock_image


def test_env_key_doc_file_roi_bien_moi_truong(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text("# ghi chú\nX_KEY=abc\nEMPTY_KEY=\n", encoding="utf-8")
    monkeypatch.setattr(stock_image, "ENV_FILE", f)
    monkeypatch.setenv("X_KEY", "def")
    assert stock_image.env_key("X_KEY") == "abc"            # file thắng (giữ luật load_keys của #619)
    monkeypatch.setenv("EMPTY_KEY", "tu-env")
    assert stock_image.env_key("EMPTY_KEY") == "tu-env"     # dòng rỗng trong file -> lấy biến môi trường
    monkeypatch.delenv("Y_KEY", raising=False)
    assert stock_image.env_key("Y_KEY") is None
    assert stock_image.env_key("X_KEY", tmp_path / "khong-co.env") == "def"


def test_load_keys_giu_chu_ky_cu(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text("PEXELS_API_KEY=pex\nPIXABAY_API_KEY=pix\n", encoding="utf-8")
    monkeypatch.setattr(stock_image, "ENV_FILE", f)
    assert stock_image.load_keys() == ("pex", "pix")
    assert stock_image.load_keys(f) == ("pex", "pix")


def test_env_file_trong_worktree_tro_ve_ban_checkout_chinh(tmp_path, monkeypatch):
    main = tmp_path / "main"
    (main / "video_tool_clone").mkdir(parents=True)
    (main / "video_tool_clone" / ".env").write_text("A=1\n", encoding="utf-8")
    wt = tmp_path / "wt"
    wt.mkdir()
    (wt / ".git").write_text(f"gitdir: {main}/.git/worktrees/wt\n", encoding="utf-8")
    monkeypatch.delenv("VIETNEU_ENV_FILE", raising=False)
    monkeypatch.setattr(stock_image, "PROJECT_ROOT", wt)
    assert stock_image._env_file() == main / "video_tool_clone" / ".env"
    monkeypatch.setenv("VIETNEU_ENV_FILE", str(tmp_path / "rieng.env"))
    assert stock_image._env_file() == Path(tmp_path / "rieng.env")
