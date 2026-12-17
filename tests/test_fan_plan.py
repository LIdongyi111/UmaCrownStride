"""粉丝目标比赛计划、G1 窗口、隐藏事件优先与赛程库单元测试。"""

from __future__ import annotations

import unittest

from app.core import fan_plan, hidden_events, racelist, races


APT = {
    "surface": {"草地": "A", "沙地": "F"},
    "distance": {"短距離": "E", "一哩": "B", "中距離": "A", "長距離": "A"},
}
FG = {"is_fan": True, "target": 5000, "remaining": 2487}


class TestFanPlan(unittest.TestCase):
    def test_date_for_turn(self) -> None:
        self.assertEqual(fan_plan.date_for_turn(12), {"year_index": 1, "month": 7, "half": "first"})
        self.assertEqual(fan_plan.date_for_turn(29), {"year_index": 2, "month": 3, "half": "second"})
        self.assertEqual(fan_plan.date_for_turn(33), {"year_index": 2, "month": 5, "half": "second"})

    def test_g1_window_and_thresholds(self) -> None:
        p = fan_plan.make_plan(12, 18, 117, APT, FG)
        self.assertTrue(p["active"])
        self.assertEqual(p["mode"], "wait")
        self.assertEqual([x["turn"] for x in p["g1_turns"]], [22, 23])

        p = fan_plan.make_plan(22, 7, 80, APT, FG)
        self.assertTrue(p["want_race"])
        self.assertEqual(p["mode"], "g1")

        p = fan_plan.make_plan(22, 7, 150, APT, FG)
        self.assertFalse(p["want_race"])
        self.assertTrue(p["later_g1"])

        p = fan_plan.make_plan(23, 6, 150, APT, FG)
        self.assertFalse(p["want_race"])
        self.assertFalse(p["later_g1"])

    def test_fallback_and_last_turn(self) -> None:
        p = fan_plan.make_plan(24, 5, 60, APT, FG)
        self.assertTrue(p["want_race"])
        self.assertEqual(p["mode"], "fallback")

        p = fan_plan.make_plan(24, 5, 150, APT, FG)
        self.assertFalse(p["want_race"])

        p = fan_plan.make_plan(27, 3, 60, APT, FG)
        self.assertTrue(p["want_race"])
        self.assertEqual(p["mode"], "fallback")

        p = fan_plan.make_plan(29, 1, 150, APT, FG)
        self.assertTrue(p["want_race"])
        self.assertEqual(p["mode"], "last")

        p = fan_plan.make_plan(29, 1, 0, APT, FG)
        self.assertTrue(p["want_race"])
        self.assertEqual(p["mode"], "last")

    def test_inactive_when_fans_met_or_non_fan_goal(self) -> None:
        self.assertFalse(
            fan_plan.make_plan(29, 1, 0, APT, {"is_fan": True, "target": 5000, "remaining": 0})["want_race"]
        )
        self.assertFalse(
            fan_plan.make_plan(12, 18, 0, APT, {"is_fan": False, "target": None, "remaining": None})["want_race"]
        )

    def test_hidden_events_and_race_catalog(self) -> None:
        ids = hidden_events.priority_race_ids(106803)
        self.assertEqual(len(ids), 7)
        self.assertIn("race.1005.classic.04.first", ids)
        self.assertIn("race.1023.senior.12.second", ids)
        self.assertNotIn("race.1023.classic.12.second", ids)
        self.assertFalse(hidden_events.priority_races_on(106803, 2, 6, "second"))

        catalog = races.load()
        g1 = [r for r in catalog if r.get("grade") == "G1"]
        self.assertEqual(len(g1), 48)
        all_ids = {r.get("race_id") for r in catalog}
        self.assertTrue(all(x in all_ids for x in ids))

    def test_racelist_preferred_distances(self) -> None:
        cards = [
            {"grade": "G1", "distance_m": 1600, "surface": "草地", "hue": 210, "badge_y": 0, "tap": (1, 1)},
            {"grade": "G1", "distance_m": 2000, "surface": "草地", "hue": 210, "badge_y": 100, "tap": (1, 1)},
        ]
        self.assertEqual(
            racelist.pick(cards, {1600, 2000}, preferred_distances={2000})["distance_m"],
            2000,
        )
        self.assertEqual(racelist.pick(cards, {1600, 2000})["distance_m"], 1600)


if __name__ == "__main__":
    unittest.main()
