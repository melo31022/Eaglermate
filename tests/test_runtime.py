from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from eaglermate.runtime import EaglerForgeRuntime


class RuntimeClientConfigTests(unittest.TestCase):
    def test_session_client_skips_initial_mod_manager_and_keeps_bridge_mod(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            injected = root / "injected.html"
            output = root / "session.html"

            injected.write_text(
                "<!doctype html><html><head></head><body>"
                "<script>window.eaglercraftXOpts = {};</script>"
                "</body></html>",
                encoding="utf-8",
            )

            runtime = EaglerForgeRuntime.__new__(EaglerForgeRuntime)
            runtime.progress = lambda _message: None
            runtime.injected_path = injected
            runtime.session_path = output

            result = runtime._make_session_client(
                "http://127.0.0.1:45678/mod.js?token=test-token",
                "qkn72",
            )
            html = result.read_text(encoding="utf-8")

            self.assertIn("window.eaglercraftXOpts.noInitialModGui = true;", html)
            self.assertIn('window.__EAGLERMATE_JOIN_CODE__ = "qkn72";', html)
            self.assertIn("http://127.0.0.1:45678/mod.js?token=test-token", html)
            self.assertIn("window.eaglercraftXOpts.Mods", html)


if __name__ == "__main__":
    unittest.main()
