import os
import runpy
import unittest
from unittest.mock import patch


def load_config(**variables):
    with patch.dict(os.environ, variables, clear=True), patch("dotenv.load_dotenv"):
        return runpy.run_path("app/config.py")


class ConfigTests(unittest.TestCase):
    def test_missing_token(self):
        with self.assertRaisesRegex(ValueError, "TELEGRAM_BOT_TOKEN"):
            load_config(TELEGRAM_ALLOWED_USER_ID="42")

    def test_invalid_user_id(self):
        for value in ("", "abc", "0", "-1"):
            with self.subTest(value=value), self.assertRaisesRegex(
                ValueError, "TELEGRAM_ALLOWED_USER_ID"
            ):
                load_config(TELEGRAM_BOT_TOKEN="123:test", TELEGRAM_ALLOWED_USER_ID=value)

    def test_minimal_config(self):
        config = load_config(TELEGRAM_BOT_TOKEN="123:test", TELEGRAM_ALLOWED_USER_ID="42")
        self.assertEqual(config["TELEGRAM_ALLOWED_USER_ID"], 42)
        self.assertEqual(config["MCP_URL"], "http://127.0.0.1:5080/mcp")
