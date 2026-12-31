"""Exercise C2 and C3 through the CLI with a small, otherwise valid handoff."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


VERIFY = Path(__file__).resolve().parents[1] / "scripts" / "verify_run.py"
TS = "[2026-12-28 12:34:56 +09:00] "
PS_LOG = f"{TS}START: ./run.ps1\n{TS}run ok\n{TS}END rc=0\n"
TRAILER = '[capture.sh] start=2026-12-28T03:34:56Z end=2026-12-28T03:34:57Z rc=0 cmd="run"\n'


class VerifyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "base").mkdir()
        (self.root / "base/runs.jsonl").write_bytes(b"")
        self.c = self.root / "candidate"
        (self.c / "logs").mkdir(parents=True)
        self.log = self.c / "logs/run.log"
        self.log.write_text(PS_LOG, encoding="utf-8")
        (self.c / "git.txt").write_text("0123456 base\nabcdef0 run\n" + "abcdef01" * 5 + "\n")
        (self.c / "trace_run.json").write_text('{"status":"ended","ended":"2026-12-28"}')
        self.spec = dict(expected_stdout="run ok", baseline_commits=["0123456"],
                         git_evidence="git.txt", runs_file="runs.jsonl",
                         log_files=["logs/run.log"], new_run_ids=["run"])
        self.run_row = dict(run_id="run", evidence="logs/run.log (capture.ps1)")

    def check_result(self, *rows, fail=None):
        (self.root / "spec.json").write_text(json.dumps(self.spec), encoding="utf-8")
        (self.c / "runs.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-X", "utf8", str(VERIFY), "--baseline", "base",
             "--candidate", "candidate", "--spec", "spec.json"], cwd=self.root,
            capture_output=True, encoding="utf-8", timeout=15)
        self.assertEqual(result.returncode, 1 if fail else 0, result.stdout + result.stderr)
        self.assertIn(f"[FAIL] {fail} " if fail else "7/7 PASS", result.stdout)

    def test_windows_log_and_flattened_linux_log(self):
        self.check_result(self.run_row)
        self.log.rename(self.c / "run.log")
        (self.c / "run.log").write_text("run ok\n" + TRAILER, encoding="utf-8")
        self.spec["log_files"] = [dict(baseline="logs/run.log", candidate="run.log")]
        self.check_result(dict(run_id="run", evidence="logs/run.log (capture.sh)"))

    def test_final_exit_status_wins(self):
        for log in (PS_LOG + TS + "END rc=7\n", "run ok\n" + TRAILER.replace("rc=0", "rc=7")):
            with self.subTest(log=log):
                self.log.write_text(log, encoding="utf-8")
                self.check_result(self.run_row, fail="C2")

    def test_command_text_is_not_output(self):
        for log in (f"{TS}START: run ok\n{TS}other\n{TS}END rc=0\n",
                    'Script started [COMMAND="run ok"]\nother\n' + TRAILER.replace('"run"', '"run ok"')):
            with self.subTest(log=log):
                self.log.write_text(log, encoding="utf-8")
                self.check_result(self.run_row, fail="C2")

    def test_missing_or_invalid_evidence(self):
        for fields in ({}, {"evidence": ""}, {"evidence": "  "}, {"evidence": None},
                       {"evidence": True}, {"evidence": "missing.log"}):
            with self.subTest(fields=fields):
                self.check_result(dict(run_id="run", **fields), fail="C3")

    def test_unverified_file_is_not_evidence(self):
        self.check_result(dict(run_id="run", evidence="git.txt"), fail="C3")

    def test_empty_log_list(self):
        self.spec["log_files"] = []
        self.check_result(self.run_row, fail="C2")

    def test_same_name_does_not_override_existing_path(self):
        (self.c / "run.log").write_text(PS_LOG, encoding="utf-8")
        self.spec["log_files"] = ["run.log"]
        self.check_result(self.run_row, fail="C3")

    def test_duplicate_cannot_replace_another_run(self):
        self.spec["new_run_ids"].append("other")
        self.check_result(self.run_row, self.run_row, fail="C3")

    def test_windows_path_and_spaces(self):
        self.log.rename(self.c / "logs/run 1.log")
        self.spec["log_files"] = ["logs/run 1.log"]
        self.check_result(dict(run_id="run", evidence=r"logs\run 1.log (capture.ps1)"))
