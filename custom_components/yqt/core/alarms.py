"""Alarm history helpers for YQT Smart watches."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class YQTAlarm:
    """Alarm record returned by the cloud API."""

    id: int
    type: str
    message: str
    createtime: str


def parse_alarms(
    response: dict[str, Any],
) -> list[YQTAlarm]:
    """Normalize and deduplicate alarm records."""

    rows = response.get("data")

    if not isinstance(rows, list):
        return []

    alarms: dict[int, YQTAlarm] = {}

    for row in rows:
        if not isinstance(row, dict):
            continue

        try:
            alarm_id = int(row["id"])
        except (KeyError, TypeError, ValueError):
            continue

        if alarm_id <= 0:
            continue

        alarms[alarm_id] = YQTAlarm(
            id=alarm_id,
            type=str(row.get("type") or ""),
            message=str(row.get("message") or ""),
            createtime=str(row.get("createtime") or ""),
        )

    return sorted(
        alarms.values(),
        key=lambda alarm: (
            alarm.createtime,
            alarm.id,
        ),
    )
