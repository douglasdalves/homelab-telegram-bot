import os
import unittest
from unittest.mock import AsyncMock, Mock, patch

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
        self.assertIn("versao", commands)
        self.assertIn("deploy_infra", commands)
        handler = next(
            h for group in application.handlers.values() for h in group
            if isinstance(h, CommandHandler) and "deploy" in h.commands
        )
        self.assertFalse(handler.block)


class VersionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        env = {"TELEGRAM_BOT_TOKEN": "123:test", "TELEGRAM_ALLOWED_USER_ID": "42"}
        with patch.dict(os.environ, env), patch("dotenv.load_dotenv"):
            from app import bot

        self.bot = bot
        self.update = Mock()
        self.update.message.reply_text = AsyncMock()
        self.update.effective_user.id = bot.config.TELEGRAM_ALLOWED_USER_ID

    async def test_deploy_recovers_after_mcp_disconnect(self):
        with patch("app.bot.call_mcp_tool", new_callable=AsyncMock) as tool:
            tool.side_effect = [TimeoutError(), {"success": True, "mcp_restart_scheduled": True}]
            with self.assertLogs(self.bot.logger, level="ERROR"):
                await self.bot.deploy_command(self.update, None)
            self.assertIn("/status", self.update.message.reply_text.await_args.args[0])
            await self.bot.deploy_command(self.update, None)
            self.assertIn("agendado", self.update.message.reply_text.await_args.args[0])

    async def test_deploy_infra(self):
        with patch("app.bot.call_mcp_tool", new_callable=AsyncMock) as tool:
            tool.return_value = {"success": True, "commit": "abcd123"}
            await self.bot.deploy_infra_command(self.update, None)
            tool.assert_awaited_once_with("deploy_infra")
            self.assertIn("abcd123", self.update.message.reply_text.await_args.args[0])

    async def test_deploy_infra_denied(self):
        self.update.effective_user.id = -1
        with patch("app.bot.call_mcp_tool") as tool:
            await self.bot.deploy_infra_command(self.update, None)
            tool.assert_not_called()

    async def test_docker_version(self):
        with (
            patch.dict(os.environ, BOT_IMAGE_TAG="v1.0.2"),
            patch("app.bot.platform.machine", return_value="aarch64"),
            patch("app.bot.Path.is_file", return_value=True),
            patch("app.bot.Path.read_text", return_value="abcdef12" * 5 + "\n"),
        ):
            await self.bot.version_command(self.update, None)
        self.update.message.reply_text.assert_awaited_once_with(
            "🤖 NotApHome\n\n📦 Versão: v1.0.2\n🔖 Commit: abcdef1\n"
            "🏗 Arquitetura: ARM64\n🐳 Ambiente: Docker"
        )

    async def test_unauthorized(self):
        self.update.effective_user.id += 1
        with patch("app.bot.format_version") as formatter:
            await self.bot.version_command(self.update, None)
        formatter.assert_not_called()
        self.update.message.reply_text.assert_awaited_once_with("⛔ Acesso não autorizado.")

    def test_local_version(self):
        with (
            patch.dict(os.environ, BOT_IMAGE_TAG=""),
            patch("app.bot.platform.machine", return_value="x86_64"),
            patch("app.bot.Path.is_file", return_value=False),
        ):
            message = self.bot.format_version()
        for text in ("não informada", "indisponível", "AMD64", "Local"):
            self.assertIn(text, message)
