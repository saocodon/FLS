"""Real Qt window and spawned-worker startup/shutdown smoke test."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


class ApplicationLifecycleTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("FLS_RUN_QT_SMOKE") == "1",
                         "set FLS_RUN_QT_SMOKE=1 to run the real-window process smoke")
    def test_smoke_test_opens_window_and_exits_after_worker_shutdown(self):
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        # Wait on the application process handle. Captured anonymous pipes can
        # remain open in a spawned worker on Windows after the GUI process exits.
        with tempfile.TemporaryFile() as output:
            process = subprocess.Popen(
                [sys.executable, "-m", "fls", "--smoke-test"],
                cwd=ROOT, env=env, stdout=output, stderr=subprocess.STDOUT)
            try:
                # Full Windows discovery can run Qt/CPU-heavy tests immediately
                # beforehand; keep a bounded but generous startup/shutdown limit.
                return_code = process.wait(timeout=90)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
                output.seek(0)
                self.fail("Application smoke test timed out:\n" + output.read().decode(
                    "utf-8", errors="replace"))
            output.seek(0)
            self.assertEqual(return_code, 0, output.read().decode("utf-8", errors="replace"))


if __name__ == "__main__":
    unittest.main()
