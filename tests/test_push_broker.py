import importlib.machinery
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace


def load_broker():
    path = Path(__file__).resolve().parents[1] / "bin/claude-git-push-server"
    loader = importlib.machinery.SourceFileLoader("claude_git_push_server", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class PushBrokerTest(unittest.TestCase):
    def setUp(self):
        self.broker = load_broker()

    def test_allowlist_requires_branch_prefixes(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "allowlist.json"
            path.write_text(json.dumps({"repositories": [{"path": temporary, "github": "owner/repo", "branch_prefixes": []}]}))
            with self.assertRaisesRegex(ValueError, "Invalid branch prefixes"):
                self.broker.load_repositories(path)

    def test_push_refuses_unlisted_repository_and_branch(self):
        handler = self.broker.PushHandler.__new__(self.broker.PushHandler)
        handler.server = SimpleNamespace(repositories={"/workspace/repo": ("owner/repo", ["feature/"])})
        request = {"repo": "/workspace/other", "branch": "feature/test", "remote_url": "https://github.com/owner/repo.git", "size": 1, "dry_run": True}
        handler.rfile = io.BytesIO(json.dumps(request).encode() + b"\n")
        with self.assertRaisesRegex(ValueError, "Repository is not in the host allowlist"):
            handler.handle_push()

        request["repo"] = "/workspace/repo"
        request["branch"] = "main"
        handler.rfile = io.BytesIO(json.dumps(request).encode() + b"\n")
        with self.assertRaisesRegex(ValueError, "Branch is not in the host allowlist"):
            handler.handle_push()


if __name__ == "__main__":
    unittest.main()
