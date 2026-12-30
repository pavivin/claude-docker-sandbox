import importlib.machinery
import importlib.util
import unittest
from pathlib import Path


def load_relay():
    path = Path(__file__).resolve().parents[1] / "bin/claude-clipboard-pty"
    loader = importlib.machinery.SourceFileLoader("claude_clipboard_pty", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class TerminalRelayTest(unittest.TestCase):
    def setUp(self):
        self.relay = load_relay()

    def test_mouse_modes_are_removed_across_chunks(self):
        filter_ = self.relay.MouseModeFilter()
        chunks = [b"hello\x1b[?100", b"7;1000;1049hworld\x1b[?1007", b"l!"]
        output = b"".join(filter_.feed(chunk) for chunk in chunks) + filter_.flush()
        self.assertEqual(output, b"hello\x1b[?1049hworld!")

    def test_unrelated_terminal_mode_is_preserved(self):
        self.assertEqual(
            self.relay.MouseModeFilter().feed(b"\x1b[?2004h"), b"\x1b[?2004h"
        )

    def test_ctrl_v_pastes_image_path_only_when_available(self):
        written = []
        self.relay.forward_input(
            b"before\x16after", written.append, lambda: b"/workspace/image.png"
        )
        self.assertEqual(b"".join(written), b"before /workspace/image.png after")

        written = []
        self.relay.forward_input(b"before\x16after", written.append, lambda: None)
        self.assertEqual(b"".join(written), b"before\x16after")


if __name__ == "__main__":
    unittest.main()
