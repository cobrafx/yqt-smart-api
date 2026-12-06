"""Tests for alarm history parsing."""

import unittest

from custom_components.yqt.core.alarms import parse_alarms


class AlarmParsingTestCase(unittest.TestCase):

    def test_empty_response(self):
        self.assertEqual(parse_alarms({}), [])
        self.assertEqual(parse_alarms({"data": []}), [])
        self.assertEqual(parse_alarms({"data": None}), [])

    def test_alarm_fields(self):
        alarms = parse_alarms({
            "data": [{
                "id": 100,
                "type": "00080000",
                "message": "Test zone",
                "createtime": "2026-01-01 10:00:00",
            }]
        })

        self.assertEqual(len(alarms), 1)
        self.assertEqual(alarms[0].id, 100)
        self.assertEqual(alarms[0].type, "00080000")
        self.assertEqual(alarms[0].message, "Test zone")

    def test_deduplication_and_sorting(self):
        alarms = parse_alarms({
            "data": [
                {"id": 3, "createtime": "2026-01-01 12:00:00"},
                {"id": 1, "createtime": "2026-01-01 10:00:00"},
                {"id": 2, "createtime": "2026-01-01 11:00:00"},
                {"id": 2, "createtime": "2026-01-01 11:00:00"},
            ]
        })

        self.assertEqual(
            [alarm.id for alarm in alarms],
            [1, 2, 3],
        )

    def test_invalid_records(self):
        alarms = parse_alarms({
            "data": [
                None,
                "invalid",
                {},
                {"id": "invalid"},
                {"id": -1},
                {"id": 5},
            ]
        })

        self.assertEqual(len(alarms), 1)
        self.assertEqual(alarms[0].id, 5)


if __name__ == "__main__":
    unittest.main()
