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
        self.assertNotIn('deploy_finance', commands)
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
            patch("app.bot.call_mcp_tool", return_value={"api": "v1.0.0", "web": "v1.0.0"}),
            patch.dict(os.environ, BOT_IMAGE_TAG="v1.0.2"),
            patch("app.bot.platform.machine", return_value="aarch64"),
            patch("app.bot.Path.is_file", return_value=True),
            patch("app.bot.Path.read_text", return_value="abcdef12" * 5 + "\n"),
        ):
            await self.bot.version_command(self.update, None)
        self.update.message.reply_text.assert_awaited_once_with(
            "🤖 NotApHome\n\n📦 Versão: v1.0.2\n🔖 Commit: abcdef1\n"
            "🏗 Arquitetura: ARM64\n🐳 Ambiente: Docker\n\n💰 Finance\nAPI: v1.0.0\nDashboard: v1.0.0"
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


    async def test_finance_versions(self):
        with patch("app.bot.call_mcp_tool", return_value={"api": "v1.0.1", "web": "v1.0.0"}):
            self.assertIn("diferentes", await self.bot.finance_version_text())
        with patch("app.bot.call_mcp_tool", side_effect=TimeoutError()):
            await self.bot.version_command(self.update, None)
            text = self.update.message.reply_text.await_args.args[0]
            self.assertIn("NotApHome", text)
            self.assertIn("indisponível", text)

    async def test_finance_confirmation_once(self):
        context = Mock(args=["Luz", "120,50", "Dez/26"], user_data={})
        with (
            patch.object(self.bot.config, "FINANCE_WRITE_TOKEN", "test"),
            patch("app.handlers.finance_handlers.call_mcp_tool", return_value={"success": True}) as tool,
        ):
            await self.bot.finance_fixed_account_command(self.update, context)
            tool.assert_not_called()
            markup = self.update.message.reply_text.await_args.kwargs["reply_markup"]
            query = AsyncMock()
            self.update.callback_query = query
            query.data = markup.inline_keyboard[0][0].callback_data
            await self.bot.finance_fixed_account_callback(self.update, context)
            await self.bot.finance_fixed_account_callback(self.update, context)
            tool.assert_awaited_once_with(
                "set_current_finance_fixed_account",
                {"item": "Luz", "amount": 120.5, "month": "Dez/26", "write_token": "test"},
            )

    async def test_backup(self):
        with patch("app.handlers.finance_handlers.call_mcp_tool", return_value={"success": True}) as tool:
            await self.bot.finance_backup_command(self.update, None)
            tool.assert_awaited_once_with("start_finance_backup")


    async def test_backup_diagnostics(self):
        data = {"status": "ok", "backup": {
            "status": "ok", "timestamp": "2026-12-28", "last_file": "finance-latest.zip",
        }}
        with patch("app.bot.call_mcp_tool", return_value=data) as tool:
            await self.bot.diagnostic_command(self.update, None)
            tool.assert_awaited_once_with("get_homelab_diagnostics")
            self.assertIn("finance-latest.zip", self.update.message.reply_text.await_args.args[0])
