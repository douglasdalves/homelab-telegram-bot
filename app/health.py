"""Local Docker liveness probe, independent of Telegram and MCP requests."""

import asyncio
import logging
import time
from contextlib import suppress
from pathlib import Path

HEARTBEAT = Path("/dev/shm/telegram-bot.heartbeat")
INTERVAL = 5
MAX_AGE = 15


def healthy():
    try:
        modified = HEARTBEAT.stat().st_mtime
    except OSError:
        return False
    return 0 <= time.time() - modified <= MAX_AGE


async def _heartbeat(application):
    while True:
        try:
            if application.running and application.updater.running:
                HEARTBEAT.touch()
            else:
                HEARTBEAT.unlink(missing_ok=True)
        except OSError:
            logging.getLogger(__name__).exception("Falha ao atualizar o heartbeat")
        await asyncio.sleep(INTERVAL)


async def start(application):
    # post_init runs before polling starts. The task waits for both running flags.
    application.bot_data["heartbeat"] = asyncio.create_task(_heartbeat(application))


async def stop(application):
    task = application.bot_data.pop("heartbeat", None)
    if task is not None:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
    HEARTBEAT.unlink(missing_ok=True)


if __name__ == "__main__":
    if not healthy():
        raise SystemExit("Heartbeat do bot ausente ou desatualizado")
