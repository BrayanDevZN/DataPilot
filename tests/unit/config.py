"""Run: python tests/unit/config.py"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from script.backend.config import settings as settings_module
from script.backend.config.module import Settings, get_templates
from script.backend.exceptions import EnvNotFoundError


class SettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = patch.dict(os.environ, {}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        for key in ("TEST_A", "TEST_B", "TEST_C", "TEST_EMPTY", "TEST_FROM_FILE"):
            os.environ.pop(key, None)

    def test_starts_with_empty_dicts(self) -> None:
        settings = Settings()
        self.assertEqual(settings.requireds, {})
        self.assertEqual(settings.optionals, {})

    def test_loads_env_file_when_it_exists(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text("TEST_FROM_FILE=from-file\n", encoding="utf-8")
            with patch.object(settings_module, "ENV_FILE", env_file):
                settings = Settings()

        settings.get_requireds("TEST_FROM_FILE")
        self.assertEqual(settings.requireds, {"TEST_FROM_FILE": "from-file"})

    def test_loads_empty_dotenv_when_file_is_missing(self) -> None:
        missing = Path(tempfile.gettempdir()) / "datapilot-missing" / ".env"
        with patch.object(settings_module, "ENV_FILE", missing), patch(
            "script.backend.config.settings.load_dotenv"
        ) as load_dotenv:
            Settings()

        load_dotenv.assert_called_once_with()

    def test_get_requireds_with_string(self) -> None:
        os.environ["TEST_A"] = "a"
        settings = Settings()

        settings.get_requireds("TEST_A")

        self.assertEqual(settings.requireds, {"TEST_A": "a"})

    def test_get_requireds_with_list(self) -> None:
        os.environ["TEST_A"] = "a"
        os.environ["TEST_B"] = "b"
        settings = Settings()

        settings.get_requireds(["TEST_A", "TEST_B"])

        self.assertEqual(settings.requireds, {"TEST_A": "a", "TEST_B": "b"})

    def test_get_requireds_returns_nothing(self) -> None:
        os.environ["TEST_A"] = "a"
        self.assertIsNone(Settings().get_requireds("TEST_A"))

    def test_get_requireds_raises_when_missing(self) -> None:
        settings = Settings()

        with self.assertRaises(EnvNotFoundError) as context:
            settings.get_requireds("TEST_A")

        self.assertEqual(context.exception.names, ["TEST_A"])
        self.assertEqual(settings.requireds, {})

    def test_get_requireds_reports_every_missing_name(self) -> None:
        os.environ["TEST_A"] = "a"
        settings = Settings()

        with self.assertRaises(EnvNotFoundError) as context:
            settings.get_requireds(["TEST_A", "TEST_B", "TEST_C"])

        self.assertEqual(context.exception.names, ["TEST_B", "TEST_C"])
        self.assertEqual(settings.requireds, {})

    def test_get_requireds_treats_empty_as_missing(self) -> None:
        os.environ["TEST_EMPTY"] = "   "

        with self.assertRaises(EnvNotFoundError):
            Settings().get_requireds("TEST_EMPTY")

    def test_get_optionals_with_string(self) -> None:
        os.environ["TEST_A"] = "a"
        settings = Settings()

        settings.get_optionals("TEST_A")

        self.assertEqual(settings.optionals, {"TEST_A": "a"})

    def test_get_optionals_with_list_and_missing(self) -> None:
        os.environ["TEST_A"] = "a"
        settings = Settings()

        settings.get_optionals(["TEST_A", "TEST_B"])

        self.assertEqual(settings.optionals, {"TEST_A": "a", "TEST_B": None})

    def test_get_optionals_empty_becomes_none(self) -> None:
        os.environ["TEST_EMPTY"] = ""
        settings = Settings()

        settings.get_optionals("TEST_EMPTY")

        self.assertEqual(settings.optionals, {"TEST_EMPTY": None})

    def test_get_optionals_never_raises_and_returns_nothing(self) -> None:
        self.assertIsNone(Settings().get_optionals(["TEST_B", "TEST_C"]))

    def test_requireds_and_optionals_are_independent(self) -> None:
        os.environ["TEST_A"] = "a"
        settings = Settings()

        settings.get_requireds("TEST_A")
        settings.get_optionals("TEST_B")

        self.assertEqual(settings.requireds, {"TEST_A": "a"})
        self.assertEqual(settings.optionals, {"TEST_B": None})


class TemplatesTests(unittest.TestCase):
    def test_returns_every_html_template(self) -> None:
        templates = get_templates()

        self.assertEqual(
            set(templates),
            {"auth2", "change_password", "create_account"},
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
            with patch("script.backend.config.templates.file.TEMPLATES_DIR", folder):
                templates = get_templates()

        self.assertEqual(templates, {"welcome": "<p>hi</p>"})


if __name__ == "__main__":
    unittest.main(verbosity=2, failfast=True)
