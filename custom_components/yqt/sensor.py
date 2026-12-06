from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfSpeed, UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import YQTDndSettingsCoordinator
from .core.protocol import YQTWatch, supports_dnd_schedule
from .entity import YQTEntity, watch_device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    runtime = hass.data[DOMAIN][entry.entry_id]
    coordinator = runtime["coordinator"]
    dnd_coordinator = runtime["dnd_coordinator"]
    alarm_coordinator = runtime["alarm_coordinator"]
    entities = []
    for did in coordinator.data:
        entities.append(YQTBatterySensor(coordinator, did))
        for alarm_field in (
            "last_alarm",
            "last_alarm_type",
            "last_alarm_time",
            "last_alarm_id",
            "alarm_count",
        ):
            entities.append(
                YQTAlarmSensor(
                    alarm_coordinator,
                    coordinator.data[did].watch,
                    alarm_field,
                )
            )

        entities.append(YQTLastFixSensor(coordinator, did))
        entities.append(YQTSpeedSensor(coordinator, did))
        entities.append(YQTAccuracySensor(coordinator, did))
        entities.append(YQTDirectionSensor(coordinator, did))
        entities.append(YQTPositionSourceSensor(coordinator, did))
        entities.append(YQTApiStatusSensor(coordinator, did))
        entities.append(YQTWifiAccessPointsSensor(coordinator, did))
        entities.append(YQTCellTowersSensor(coordinator, did))
        if supports_dnd_schedule(coordinator.data[did].watch.config):
            entities.append(YQTDndSensor(dnd_coordinator, coordinator.data[did].watch))
    async_add_entities(entities)


class YQTBatterySensor(YQTEntity, SensorEntity):
    _attr_translation_key = "battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, did: str) -> None:
        super().__init__(coordinator, did)
        self._attr_unique_id = f"{did}_battery"

    @property
    def native_value(self) -> int | None:
        return self.snapshot.battery


class YQTLastFixSensor(YQTEntity, SensorEntity):
    _attr_translation_key = "last_fix"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator, did: str) -> None:
        super().__init__(coordinator, did)
        self._attr_unique_id = f"{did}_last_fix"

    @property
    def native_value(self):
        return self.snapshot.last_fix


class YQTSpeedSensor(YQTEntity, SensorEntity):
    _attr_translation_key = "speed"
    _attr_device_class = SensorDeviceClass.SPEED
    _attr_native_unit_of_measurement = UnitOfSpeed.KILOMETERS_PER_HOUR
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, did: str) -> None:
        super().__init__(coordinator, did)
        self._attr_unique_id = f"{did}_speed"

    @property
    def native_value(self) -> float | None:
        return self.snapshot.speed


class YQTWifiAccessPointsSensor(YQTEntity, SensorEntity):
    _attr_translation_key = "wifi_access_points"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator, did: str) -> None:
        super().__init__(coordinator, did)
        self._attr_unique_id = f"{did}_wifi_access_points"

    @property
    def native_value(self) -> int:
        return len(self.snapshot.wifi_access_points)

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {"access_points": self.snapshot.wifi_access_points}


class YQTCellTowersSensor(YQTEntity, SensorEntity):
    _attr_translation_key = "cell_towers"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator, did: str) -> None:
        super().__init__(coordinator, did)
        self._attr_unique_id = f"{did}_cell_towers"

    @property
    def native_value(self) -> int:
        return len(self.snapshot.cell_towers)

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {"cell_towers": self.snapshot.cell_towers}


class YQTDndSensor(CoordinatorEntity[YQTDndSettingsCoordinator], SensorEntity):
    """Configured schedule, not the watch's current DND state."""

    _attr_has_entity_name = True
    _attr_translation_key = "dnd_schedule"
    _attr_icon = "mdi:bell-sleep"

    def __init__(self, coordinator: YQTDndSettingsCoordinator, watch: YQTWatch) -> None:
        super().__init__(coordinator)
        self._did = watch.did
        self._attr_unique_id = f"{watch.did}_dnd_schedule"
        self._attr_device_info = watch_device_info(watch)

    @property
    def native_value(self) -> str | None:
        periods = (self.coordinator.data or {}).get(self._did)
        if periods is None:
            return None
        return "; ".join(str(period) for period in periods) or "off"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attributes: dict[str, Any] = {}
        periods = (self.coordinator.data or {}).get(self._did)
        if periods is not None:
            attributes["periods"] = [
                {
                    "start": period.start,
                    "end": period.end,
                    "weekdays": period.weekday_names,
                }
                for period in periods
            ]
        return attributes


class YQTAccuracySensor(YQTEntity, SensorEntity):
    """Reported positioning accuracy."""

    _attr_translation_key = "position_accuracy"
    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_native_unit_of_measurement = UnitOfLength.METERS
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, did: str) -> None:
        super().__init__(coordinator, did)
        self._attr_unique_id = f"{did}_position_accuracy"

    @property
    def native_value(self) -> int | None:
        accuracy = self.snapshot.accuracy
        if accuracy is not None and accuracy > 0:
            return accuracy
        return None


class YQTDirectionSensor(YQTEntity, SensorEntity):
    """Reported movement direction."""

    _attr_translation_key = "direction"
    _attr_native_unit_of_measurement = "°"
    _attr_icon = "mdi:compass-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator, did: str) -> None:
        super().__init__(coordinator, did)
        self._attr_unique_id = f"{did}_direction"

    @property
    def native_value(self) -> float | None:
        return self.snapshot.direction


class YQTPositionSourceSensor(YQTEntity, SensorEntity):
    """Raw positioning source code."""

    _attr_translation_key = "position_source"
    _attr_icon = "mdi:satellite-variant"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, did: str) -> None:
        super().__init__(coordinator, did)
        self._attr_unique_id = f"{did}_position_source"

    @property
    def native_value(self) -> str | None:
        value = self.snapshot.raw_position.get("datatype")
        return str(value) if value is not None else None


class YQTApiStatusSensor(YQTEntity, SensorEntity):
    """Status of the last position API request."""

    _attr_translation_key = "api_status"
    _attr_icon = "mdi:server-network"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator, did: str) -> None:
        super().__init__(coordinator, did)
        self._attr_unique_id = f"{did}_api_status"

    @property
    def native_value(self) -> int | None:
        return self.snapshot.last_poll_status

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {
            "message": self.snapshot.last_poll_message,
        }


class YQTAlarmSensor(CoordinatorEntity, SensorEntity):
    """Expose information from the alarm history."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator,
        watch: YQTWatch,
        field: str,
    ) -> None:
        super().__init__(coordinator)

        self._did = watch.did
        self._field = field
        self._attr_translation_key = field
        self._attr_unique_id = f"{watch.did}_{field}"
        self._attr_device_info = watch_device_info(watch)

        icons = {
            "last_alarm": "mdi:bell-alert-outline",
            "last_alarm_type": "mdi:identifier",
            "last_alarm_time": "mdi:clock-outline",
            "last_alarm_id": "mdi:identifier",
            "alarm_count": "mdi:bell-badge-outline",
        }

        self._attr_icon = icons[field]

        if field in ("last_alarm_id", "last_alarm_type"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self) -> bool:
        return (
            super().available
            and (self.coordinator.data or {}).get(
                self._did
            ) is not None
        )

    @property
    def native_value(self):
        alarms = (self.coordinator.data or {}).get(
            self._did
        )

        if alarms is None:
            return None

        if self._field == "alarm_count":
            return len(alarms)

        if not alarms:
            return None

        alarm = alarms[-1]

        return {
            "last_alarm": alarm.message[:255] or alarm.type,
            "last_alarm_type": alarm.type,
            "last_alarm_time": alarm.createtime,
            "last_alarm_id": alarm.id,
        }.get(self._field)

    @property
    def extra_state_attributes(self):
        if self._field != "last_alarm":
            return None

        alarms = (self.coordinator.data or {}).get(
            self._did
        )

        if not alarms:
            return {}

        alarm = alarms[-1]

        return {
            "alarm_id": alarm.id,
            "alarm_type": alarm.type,
            "createtime": alarm.createtime,
        }
