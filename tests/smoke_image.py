"""Executado pela entrada padrão do Python dentro da imagem de CI."""

import asyncio
import os
import runpy
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from telegram.ext import Application

if os.getuid() == 0:
    raise RuntimeError("A imagem deve executar o bot sem privilégios de root")

revision = Path("app/REVISION").read_text(encoding="ascii").strip()
if len(sys.argv) > 1 and revision != sys.argv[1]:
    raise RuntimeError("O commit gravado na imagem não corresponde ao build")

os.environ.update(TELEGRAM_BOT_TOKEN="123:test", TELEGRAM_ALLOWED_USER_ID="42")
with patch.object(Application, "run_polling", autospec=True) as polling:
    runpy.run_module("app.bot", run_name="__main__")
    polling.assert_called_once()


async def check_health(application):
    # Exercise the image's real hooks and probe without contacting Telegram.
    fake = SimpleNamespace(running=True, updater=SimpleNamespace(running=True), bot_data={})
    probe = [sys.executable, "-m", "app.health"]
    await application.post_init(fake)
    try:
        await asyncio.sleep(0)
        subprocess.run(probe, check=True)
    finally:
        await application.post_shutdown(fake)
    if subprocess.run(probe, capture_output=True).returncode != 1:
        raise RuntimeError("O healthcheck deveria falhar após o encerramento")


asyncio.run(check_health(polling.call_args.args[0]))
