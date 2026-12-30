import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


def load_config():
    path = Path(__file__).resolve().parents[1] / "bin/sandbox_config.py"
    spec = importlib.util.spec_from_file_location("sandbox_config", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class WorkspaceConfigTest(unittest.TestCase):
    def test_file_selects_workspace_and_environment_overrides_it(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            projects = home / "projects"
            other = home / "other"
            projects.mkdir()
            other.mkdir()
            config = home / "config.json"
            config.write_text(json.dumps({"workspace": str(projects)}))
            module = load_config()
            with patch.object(module, "CONFIG", config), patch.dict(os.environ, {"HOME": str(home)}, clear=True):
                self.assertEqual(module.workspace_root(), projects)
                config.write_text("invalid JSON")
                with patch.dict(os.environ, {"CLAUDE_SANDBOX_ROOT": str(other)}):
                    self.assertEqual(module.workspace_root(), other)

    def test_home_directory_is_too_broad(self):
        with tempfile.TemporaryDirectory() as temporary:
            module = load_config()
            with patch.dict(os.environ, {"HOME": temporary, "CLAUDE_SANDBOX_ROOT": temporary}, clear=True):
                with self.assertRaisesRegex(ValueError, "narrower than the home directory"):
                    module.workspace_root()


if __name__ == "__main__":
    unittest.main()
