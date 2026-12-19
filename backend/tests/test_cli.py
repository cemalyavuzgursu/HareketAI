import os
import subprocess
import sys


def test_reset_db_refuses_outside_dev():
    # dev dışındaki her ortamda reddetmeli.
    r = subprocess.run(
        [sys.executable, "-m", "app.cli", "reset-db", "--yes"],
        capture_output=True,
        text=True,
        env={**os.environ, "APP_ENV": "prod"},
    )
    assert r.returncode == 1
    assert "Yalnızca geliştirme ortamında" in r.stderr
