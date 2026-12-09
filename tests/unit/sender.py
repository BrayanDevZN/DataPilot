"""Run: python -m tests.unit.sender"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from script.backend.sender.module import get_templates


class TemplatesTests(unittest.TestCase):
    def test_returns_every_html_template(self) -> None:
        templates = get_templates()

        self.assertEqual(
            set(templates),
            {"auth2", "change_password", "create_account", "delete_account"},
        )

    def test_contents_are_html_with_code_placeholder(self) -> None:
        for name, content in get_templates().items():
            with self.subTest(template=name):
                self.assertIsInstance(content, str)
                self.assertTrue(content.strip())
                self.assertIn("{{code}}", content)

    def test_ignores_python_files(self) -> None:
        self.assertNotIn("file", get_templates())
        self.assertNotIn("__init__", get_templates())

    def test_reads_the_files_of_its_own_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "welcome.html").write_text("<p>hi</p>", encoding="utf-8")
            (folder / "file.py").write_text("ignored", encoding="utf-8")
            with patch("script.backend.sender.templates.file.TEMPLATES_DIR", folder):
                templates = get_templates()

        self.assertEqual(templates, {"welcome": "<p>hi</p>"})


if __name__ == "__main__":
    unittest.main(verbosity=2, failfast=True)
