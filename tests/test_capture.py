"""Run with python -m unittest discover -s tests (PowerShell 7 required here)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CAPTURE = Path(__file__).resolve().parents[1] / "scripts" / "capture.ps1"


@unittest.skipUnless(shutil.which("pwsh"), "pwsh not installed")
class CaptureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def capture(self, rc, *command):
        log = self.work / "run 1.log"
        result = subprocess.run(
            ["pwsh", "-NoProfile", "-File", str(CAPTURE), "-Log", str(log),
             "-Cmd", *command], cwd=self.work, capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode, rc, result.stderr)
        lines = log.read_text(encoding="utf-8").splitlines()
        self.assertIn("] START: ", lines[0])
        self.assertTrue(lines[-1].endswith(f"] END rc={rc}"), lines)
        return "\n".join(lines[1:-1])

    def test_program_and_arguments(self):
        script = self.work / "two words.py"
        script.write_text("import sys\nprint(repr(sys.argv[1:]))\n", encoding="utf-8")
        args = ["--label", "a b", "x;y", "-c", "--log", "report.txt"]
        output = self.capture(0, sys.executable, script.name, *args)
        self.assertIn(repr(args), output)

    def test_nonzero_exit_and_stderr(self):
        output = self.capture(7, sys.executable, "-c",
                              "import sys; print('failure', file=sys.stderr); sys.exit(7)")
        self.assertIn("failure", output)

    def test_missing_command(self):
        self.assertIn("missing-shiwori-command", self.capture(1, "missing-shiwori-command"))

    def test_powershell_script(self):
        script = self.work / "run 1.ps1"
        script.write_text("Write-Output 'done'\n", encoding="utf-8")
        self.assertIn("done", self.capture(0, "./run 1.ps1"))
        script.write_text("throw 'failed'\n", encoding="utf-8")
        self.assertIn("failed", self.capture(1, "./run 1.ps1"))
