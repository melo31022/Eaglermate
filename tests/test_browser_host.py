from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eaglermate.browser_host import find_browser


class BrowserHostTests(unittest.TestCase):
    def test_explicit_browser_override_is_used(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "browser.exe"
            executable.write_bytes(b"test")
            with patch.dict(os.environ, {"EAGLERMATE_BROWSER": str(executable)}):
                self.assertEqual(find_browser(), str(executable))

    def test_invalid_browser_override_fails_clearly(self) -> None:
        with patch.dict(os.environ, {"EAGLERMATE_BROWSER": "missing-browser-file"}):
            with self.assertRaisesRegex(RuntimeError, "EAGLERMATE_BROWSER"):
                find_browser()


if __name__ == "__main__":
    unittest.main()