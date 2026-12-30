import importlib.machinery
import importlib.util
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


def load_server():
    path = Path(__file__).resolve().parents[1] / "bin/claude-host-task-server"
    loader = importlib.machinery.SourceFileLoader("claude_host_task_server", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class HostTaskTest(unittest.TestCase):
    def setUp(self):
        self.module = load_server()
        self.handler = self.module.TaskHandler.__new__(self.module.TaskHandler)
        self.handler.server = SimpleNamespace(tasks={"triage": ("triage.service", frozenset({"start", "status"}))})

    def request(self, action, task):
        self.handler.rfile = io.BytesIO(json.dumps({"action": action, "task": task}).encode() + b"\n")
        return self.handler.handle_request()

    def test_only_allowlisted_tasks_and_actions(self):
        with self.assertRaisesRegex(ValueError, "task is not in the host allowlist"):
            self.request("start", "other")
        with self.assertRaisesRegex(ValueError, "action is not allowed"):
            self.request("restart", "triage")

    def test_status_uses_fixed_systemctl_arguments(self):
        result = subprocess.CompletedProcess([], 0, "ActiveState=failed\n", "")
        with patch.object(self.module.subprocess, "run", return_value=result) as run:
            self.assertEqual(self.request("status", "triage"), {"ok": True, "output": "ActiveState=failed\n"})
        self.assertEqual(
            run.call_args.args[0],
            ["/usr/bin/systemctl", "--user", "show", f"--property={self.module.PROPERTIES}", "--", "triage.service"],
        )

    def test_start_queues_only_the_allowlisted_unit(self):
        result = subprocess.CompletedProcess([], 0, "", "")
        with patch.object(self.module.subprocess, "run", return_value=result) as run:
            self.assertEqual(
                self.request("start", "triage"),
                {"ok": True, "output": "Queued triage (triage.service) on the host.\n"},
            )
        self.assertEqual(
            run.call_args.args[0],
            ["/usr/bin/systemctl", "--user", "start", "--no-block", "--", "triage.service"],
        )

    def test_config_rejects_an_option_as_unit(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "tasks.json"
            path.write_text(json.dumps({"tasks": {"triage": {"unit": "-bad.service", "actions": ["start"]}}}))
            with self.assertRaisesRegex(ValueError, "invalid systemd unit"):
                self.module.load_tasks(path)


if __name__ == "__main__":
    unittest.main()
