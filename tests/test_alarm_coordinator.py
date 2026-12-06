"""Tests for alarm polling and event deduplication."""

import unittest

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.yqt.alarm_coordinator import (
    YQTAlarmCoordinator,
)
from custom_components.yqt.const import EVENT_WATCH_ALARM
from custom_components.yqt.core.protocol import YQTError


def alarm(alarm_id):
    return {
        "id": alarm_id,
        "type": "00080000",
        "message": "Test zone",
        "createtime": "2026-12-06 10:00:00",
    }


class AlarmCoordinatorTestCase(
    unittest.IsolatedAsyncioTestCase
):

    async def asyncSetUp(self):
        self.hass = MagicMock()

        self.client = MagicMock()
        self.client.async_find_alarm_info = AsyncMock()

        self.main = MagicMock()
        self.main.data = {
            "test_watch": SimpleNamespace(
                watch=SimpleNamespace(
                    name="Test watch",
                ),
            )
        }

        self.store = MagicMock()
        self.store.async_load = AsyncMock(
            return_value=None,
        )
        self.store.async_save = AsyncMock()

        self.coordinator = self.make_coordinator()

    def make_coordinator(self):

        with patch(
            "custom_components.yqt.alarm_coordinator.Store",
            return_value=self.store,
        ), patch(
            "homeassistant.helpers.update_coordinator."
            "DataUpdateCoordinator.__init__",
            return_value=None,
        ):
            coordinator = YQTAlarmCoordinator(
                self.hass,
                self.client,
                self.main,
                "test_entry",
            )

        coordinator.hass = self.hass

        return coordinator

    def set_alarms(self, *ids):
        self.client.async_find_alarm_info.return_value = {
            "status": 1,
            "data": [alarm(i) for i in ids],
        }

    async def test_first_poll_is_silent(self):

        self.set_alarms(1, 2, 3)

        result = await self.coordinator._async_update_data()

        self.assertEqual(len(result["test_watch"]), 3)

        self.hass.bus.async_fire.assert_not_called()

        self.store.async_save.assert_awaited_once_with({
            "test_watch": [1, 2, 3],
        })

    async def test_new_alarm_emits_event(self):

        self.set_alarms(1, 2)
        await self.coordinator._async_update_data()

        self.set_alarms(1, 2, 3)
        await self.coordinator._async_update_data()

        self.hass.bus.async_fire.assert_called_once()

        event_type, data = (
            self.hass.bus.async_fire.call_args.args
        )

        self.assertEqual(event_type, EVENT_WATCH_ALARM)
        self.assertEqual(data["alarm_id"], 3)

    async def test_duplicate_alarm_is_ignored(self):

        self.set_alarms(1)
        await self.coordinator._async_update_data()

        self.set_alarms(1, 2)
        await self.coordinator._async_update_data()

        await self.coordinator._async_update_data()

        self.hass.bus.async_fire.assert_called_once()

    async def test_restart_does_not_replay_alarms(self):

        self.store.async_load.return_value = {
            "test_watch": [1, 2, 3],
        }

        coordinator = self.make_coordinator()

        self.set_alarms(1, 2, 3)

        await coordinator._async_update_data()

        self.hass.bus.async_fire.assert_not_called()

    async def test_new_alarm_after_restart(self):

        self.store.async_load.return_value = {
            "test_watch": [1, 2, 3],
        }

        coordinator = self.make_coordinator()

        self.set_alarms(1, 2, 3, 4)

        await coordinator._async_update_data()

        self.hass.bus.async_fire.assert_called_once()

        data = self.hass.bus.async_fire.call_args.args[1]

        self.assertEqual(data["alarm_id"], 4)

    async def test_multiple_new_alarms(self):

        self.set_alarms(1)
        await self.coordinator._async_update_data()

        self.set_alarms(1, 2, 3, 4)
        await self.coordinator._async_update_data()

        self.assertEqual(
            self.hass.bus.async_fire.call_count,
            3,
        )

    async def test_api_failure_does_not_emit_events(self):

        self.client.async_find_alarm_info.side_effect = (
            YQTError("Test API failure")
        )

        result = await self.coordinator._async_update_data()

        self.assertIsNone(result["test_watch"])

        self.hass.bus.async_fire.assert_not_called()
        self.store.async_save.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
