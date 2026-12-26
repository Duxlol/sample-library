import os
import re
import subprocess
import sys
import time
from pathlib import Path

import httpx2


def test_runs_until_the_window_closes(tmp_path: Path) -> None:
    process = subprocess.Popen(  # noqa: S603
        [sys.executable, "-m", "app.desktop"],
        cwd=Path(__file__).parents[1],
        env=os.environ
        | {
            "SAMPLE_LIBRARY_DATA_DIR": str(tmp_path),
            "SAMPLE_LIBRARY_STARTED_AT": str(time.time() - 100),
        },
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        assert process.stdout
        port = int(process.stdout.readline())

        response = httpx2.get(f"http://127.0.0.1:{port}/api/samples", timeout=10)
        assert response.json() == {"total": 0, "items": []}

        # This closes its input, as Windows does when the app ends.
        _, log = process.communicate(timeout=10)
        assert process.returncode == 0
        steps = re.findall(r"Start: (.+) after 1\d\d\.\d\d seconds", log.decode())
        assert steps == [
            "Python loaded",
            "library opened",
            "window asked for the library",
            "first sounds sent",
        ]
    finally:
        process.kill()


def test_starts_without_the_packages_that_only_the_analysis_needs() -> None:
    heavy = "{'librosa', 'numba', 'onnxruntime', 'pyloudnorm', 'scipy'}"
    subprocess.run(  # noqa: S603
        [sys.executable, "-c", f"import sys, app.desktop; assert not {heavy} & set(sys.modules)"],
        cwd=Path(__file__).parents[1],
        check=True,
    )
