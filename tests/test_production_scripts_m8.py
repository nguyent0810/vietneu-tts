import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_new_production_scripts_help():
    scripts = [
        "tools/publish/upload_long.py", "tools/publish/upload_bud.py",
        "tools/publish/upload_fs.py", "tools/publish/playlist_apply.py",
        "tools/long/pano_stitch.py", "tools/long/thumb_cb.py",
        "tools/agents/worker_status.py", "tools/review_due.py",
        "tools/long/pace_precheck.py", "tools/long/qa_sheet.py",
    ]
    for script in scripts:
        result = subprocess.run([sys.executable, str(ROOT / script), "--help"], cwd=ROOT,
                                text=True, capture_output=True, timeout=20)
        assert result.returncode == 0, f"{script}: {result.stderr}"
        assert "usage:" in result.stdout.lower(), script
