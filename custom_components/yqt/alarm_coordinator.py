"""Independent alarm history coordinator."""

from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .const import (
    ALARM_HISTORY_LIMIT,
    ALARM_POLL_INTERVAL,
    DOMAIN,
    EVENT_WATCH_ALARM,
)
from .core.alarms import YQTAlarm, parse_alarms
from .core.async_client import YQTApiClient
from .core.protocol import YQTError
from .coordinator import YQTDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


class YQTAlarmCoordinator(
    DataUpdateCoordinator[dict[str, list[YQTAlarm] | None]]
):
    """Poll alarms and remember previously processed records."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: YQTApiClient,
        main_coordinator: YQTDataUpdateCoordinator,
        entry_id: str,
    ) -> None:

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_alarms",
            update_interval=ALARM_POLL_INTERVAL,
        )

        self.client = client
        self._main_coordinator = main_coordinator

        self._store = Store(
            hass,
            1,
            f"{DOMAIN}.alarms.{entry_id}",
        )

        self._seen: dict[str, set[int]] = {}
        self._loaded = False

    async def _async_load(self) -> None:
        if self._loaded:
            return

        stored = await self._store.async_load() or {}

        self._seen = {
            did: set(ids)
            for did, ids in stored.items()
        }

        self._loaded = True

    async def _async_update_data(
        self,
    ) -> dict[str, list[YQTAlarm] | None]:

        await self._async_load()

        results = {}
        pending = []

        next_seen = {
            did: set(ids)
            for did, ids in self._seen.items()
        }

        changed = False

        for did, state in (
            self._main_coordinator.data or {}
        ).items():

            try:
                response = await self.client.async_find_alarm_info(
                    did,
                    count=ALARM_HISTORY_LIMIT,
                )

                alarms = parse_alarms(response)

            except YQTError as exc:
                _LOGGER.debug(
                    "Alarm history unavailable: %s",
                    type(exc).__name__,
                )
                results[did] = None
                continue

            results[did] = alarms

            current_ids = {
                alarm.id for alarm in alarms
            }

            if did not in next_seen:
                # First successful poll establishes a baseline.
                # Historical alarms must not trigger automations.
                next_seen[did] = current_ids
                changed = True
                continue

            known = next_seen[did]

            new_alarms = [
                alarm for alarm in alarms
                if alarm.id not in known
            ]

            if new_alarms:
                known.update(current_ids)
                changed = True

                for alarm in new_alarms:
                    pending.append({
                        "watch_id": did,
                        "watch_name": state.watch.name,
                        "alarm_id": alarm.id,
                        "alarm_type": alarm.type,
                        "message": alarm.message,
                        "createtime": alarm.createtime,
                    })

        if changed:
            # Persist IDs before publishing events to avoid
            # replaying alarms after a normal restart.
            try:
                await self._store.async_save({
                    did: sorted(ids)
                    for did, ids in next_seen.items()
                })
            except Exception as exc:
                raise UpdateFailed(
                    "Unable to save alarm history state"
                ) from exc

            self._seen = next_seen

        for event in pending:
            self.hass.bus.async_fire(
                EVENT_WATCH_ALARM,
                event,
            )

        return results
