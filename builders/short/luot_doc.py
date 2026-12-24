"""Đọc nhiều lượt có seed (venv .venv). Vào: JSON [{"text","seed","out"}]. Nạp giọng một lần. Dùng bởi chon_giong.py."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
import _short_tts_render as S  # noqa: E402

jobs = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
ses = S.RenderSession(sys.argv[2], mode="standard", backbone_device="mps", codec_device="mps")
bb = ses.v.backbone
assert hasattr(bb, "set_seed"), type(bb)
for j in jobs:
    bb.set_seed(int(j["seed"]))
    text, _ = S.strip_importance_markers(j["text"])
    ses.render_text(text, Path(j["out"]), manifest_extra={"content_type": "Short"}, already_normalized=True)
