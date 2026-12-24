import os
import unittest
from unittest.mock import patch

from telegram.ext import Application, CommandHandler


class BotTests(unittest.TestCase):
    def test_registers_commands_before_polling(self):
        env = {"TELEGRAM_BOT_TOKEN": "123:test", "TELEGRAM_ALLOWED_USER_ID": "42"}
        with (
            patch.dict(os.environ, env),
            patch("dotenv.load_dotenv"),
            patch.object(Application, "run_polling", autospec=True) as polling,
        ):
            from app import bot

            bot.main()

        polling.assert_called_once()
        application = polling.call_args.args[0]
        commands = {
            command
            for group in application.handlers.values()
            for handler in group
            if isinstance(handler, CommandHandler)
            for command in handler.commands
        }
        self.assertEqual(commands, set(bot.BOT_COMMANDS))
