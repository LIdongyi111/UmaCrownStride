"""大厅自动开局（U.A.F. 剧本）页面分类与状态机红线测试。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.core import career_start

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class _FakeAdb:
    def __init__(self) -> None:
        self.taps: list[tuple[int, int]] = []

    def screenshot(self, dst: Path) -> Path:
        dst.write_bytes(b"fake")
        return dst

    def tap(self, x: int, y: int, settle: float = 0.0) -> None:
        self.taps.append((x, y))


class TestCareerStart(unittest.TestCase):
    def test_classify_real_start_fixtures(self) -> None:
        r1 = career_start.classify_start_page(FIXTURES / "start_01_lobby.png")
        self.assertEqual(r1["page"], "lobby_home")

        r2 = career_start.classify_start_page(FIXTURES / "start_02_scenario.png")
        self.assertEqual(r2["page"], "scenario_select")
        self.assertTrue(r2["is_uaf"])
        self.assertTrue(r2["can_continue"])

        r3 = career_start.classify_start_page(FIXTURES / "start_03_uma.png")
        self.assertEqual(r3["page"], "uma_select")
        self.assertTrue(r3["can_continue"])

        r4 = career_start.classify_start_page(FIXTURES / "start_04_legacy.png")
        self.assertEqual(r4["page"], "legacy_select")
        self.assertTrue(r4["can_continue"])

        r5 = career_start.classify_start_page(FIXTURES / "start_05_deck.png")
        self.assertEqual(r5["page"], "deck_select")
        self.assertEqual(r5["deck_num"], 1)
        self.assertTrue(r5["can_start"])
        self.assertFalse(r5["friend_empty"])

    def test_state_machine_happy_path_with_deck_switch_and_tp_drink(self) -> None:
        seq = iter([
            {"page": "lobby_home"},
            {"page": "scenario_select", "is_uaf": False, "can_continue": True},
            {"page": "scenario_select", "is_uaf": True, "can_continue": True},
            {"page": "uma_select", "can_continue": True},
            {"page": "legacy_select", "can_continue": True},
            {"page": "deck_select", "deck_num": 2, "can_start": True, "friend_empty": False},
            {"page": "deck_select", "deck_num": 1, "can_start": False, "friend_empty": True},
            {"page": "friend_picker"},
            {"page": "deck_select", "deck_num": 1, "can_start": True, "friend_empty": False},
            {"page": "tp_popup", "has_item": True, "use_btn": (565, 580), "confirm_btn": None},
            {"page": "opening_scene", "tap": (360, 835)},
            {"page": "career_home"},
        ])
        adb = _FakeAdb()
        with tempfile.TemporaryDirectory() as td, mock.patch.object(
            career_start, "classify_start_page", side_effect=lambda _: next(seq)
        ):
            res = career_start.run_start_career(adb, deck_index=1, shot_dir=Path(td))
        self.assertTrue(res["ok"])
        self.assertIn(career_start.LOBBY_CAREER_BTN, adb.taps)
        self.assertIn(career_start.SCENARIO_NEXT_ARROW, adb.taps)
        self.assertIn(career_start.DECK_NEXT_ARROW, adb.taps)
        self.assertIn(career_start.FRIEND_SLOT_POS, adb.taps)
        self.assertIn(career_start.FRIEND_FIRST_ROW, adb.taps)
        self.assertIn((565, 580), adb.taps)

    def test_safety_stops_on_empty_legacy_or_no_tp_item(self) -> None:
        adb1 = _FakeAdb()
        with tempfile.TemporaryDirectory() as td, mock.patch.object(
            career_start, "classify_start_page", return_value={"page": "legacy_select", "can_continue": False}
        ):
            r1 = career_start.run_start_career(adb1, shot_dir=Path(td))
        self.assertFalse(r1["ok"])
        self.assertEqual(adb1.taps, [])

        adb2 = _FakeAdb()
        with tempfile.TemporaryDirectory() as td, mock.patch.object(
            career_start, "classify_start_page", return_value={"page": "tp_popup", "has_item": False, "use_btn": None, "confirm_btn": None}
        ):
            r2 = career_start.run_start_career(adb2, shot_dir=Path(td))
        self.assertFalse(r2["ok"])
        self.assertEqual(adb2.taps, [])


if __name__ == "__main__":
    unittest.main()
