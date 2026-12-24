"""Executado pela entrada padrão do Python dentro da imagem de CI."""

import os
import runpy
import sys
from pathlib import Path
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
