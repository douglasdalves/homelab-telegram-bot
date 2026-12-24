import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app import health


class HealthTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "heartbeat"
        self.enterContext(patch.object(health, "HEARTBEAT", self.path))
        self.app = SimpleNamespace(
            running=True, updater=SimpleNamespace(running=True), bot_data={}
        )

    def test_missing_expired_and_future(self):
        self.assertFalse(health.healthy())
        self.path.touch()
        with patch("app.health.time.time", return_value=1000):
            for modified, expected in [(985, True), (984, False), (1001, False)]:
                os.utime(self.path, (modified, modified))
                self.assertEqual(health.healthy(), expected)

    async def test_polling_lifecycle(self):
        with patch.object(health, "INTERVAL", 0):
            self.app.running = False
            await health.start(self.app)
            try:
                await asyncio.sleep(0)
                self.assertFalse(health.healthy())
                self.app.running = True
                await asyncio.sleep(0)
                self.assertTrue(health.healthy())
                self.app.updater.running = False
                await asyncio.sleep(0)
                self.assertFalse(health.healthy())
                self.app.updater.running = True
                await asyncio.sleep(0)
                self.assertTrue(health.healthy())
            finally:
                await health.stop(self.app)
            self.assertFalse(self.path.exists())
            self.assertNotIn("heartbeat", self.app.bot_data)
