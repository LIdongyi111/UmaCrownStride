"""页面判定 / 主界面一票否决 / 绿按钮 / 緞带映射 / 终局确认页视觉回归测试。"""

from __future__ import annotations

import unittest

from app.core import uaf
from tests import FIXTURES


def _ribbon_tile(p) -> int | None:
    rib = uaf.find_confirm(p)
    if rib is None:
        return None
    idx = min(range(5), key=lambda k: abs(uaf.TILE_CENTERS[k] - rib[0]))
    return idx if abs(uaf.TILE_CENTERS[idx] - rib[0]) <= 45 else None


class TestVisionScreens(unittest.TestCase):
    def test_at_home_normal_and_race_day(self) -> None:
        expect_true = [
            "uaf_home_after.png",
            "pre_consult.png",
            "loop_after2.png",
            "home_now.png",
            "outing_0_home.png",
            "before_race_tap.png",
            "now_check_home.png",
            "handoff_1.png",
            "home_after_conf_2.png",
            "loop_screen.png",
        ]
        expect_false = [
            "uaf_enter.png",
            "tile0.png",
            "tile1.png",
            "tile2.png",
            "place_selected.png",
            "pre_read.png",
            "consult_dialog.png",
            "uaf_go3.png",
            "uaf_detail.png",
            "uaf_p1.png",
            "uaf_s2.png",
            "story1.png",
            "race_2_list.png",
            "race_list.png",
            "uaf_levels.png",
            "uaf_wait5.png",
            "uaf_back2.png",
            "uaf_after35.png",
            "pre_ask.png",
            "uaf_stage.png",   # SHOW DOWN「開幕！」舞台页
            "loop_after.png",  # 支援卡事件页
        ]
        for fn in expect_true:
            with self.subTest(home=fn):
                self.assertTrue(uaf.at_home(FIXTURES / fn))
        for fn in expect_false:
            with self.subTest(non_home=fn):
                self.assertFalse(uaf.at_home(FIXTURES / fn))

    def test_home_veto_on_training_screen_evidence(self) -> None:
        home_frames = [
            "now_check_home.png",
            "final_state.png",
            "uaf_home_after.png",
            "home_now.png",
            "pre_consult.png",
            "loop_after2.png",
            "outing_0_home.png",
            "before_race_tap.png",
            "handoff_1.png",
            "loop_screen.png",
        ]
        train_frames = [
            "tile0.png",
            "tile1.png",
            "tile2.png",
            "place_selected.png",
            "pre_read.png",
            "uaf_enter.png",
            "exec_gain.png",
            "now.png",
        ]
        for fn in home_frames:
            with self.subTest(home=fn):
                ev = uaf.training_screen_evidence(FIXTURES / fn)
                self.assertTrue(ev["home"])
                self.assertFalse(ev["is_training"])
        for fn in train_frames:
            with self.subTest(train=fn):
                ev = uaf.training_screen_evidence(FIXTURES / fn)
                self.assertFalse(ev["home"])
                self.assertTrue(ev["is_training"])

    def test_festival_stage_popup_and_race_day(self) -> None:
        cases = [
            ("conf_00_stage.png", True, False, False, False),
            ("uaf_stage.png", True, False, False, False),
            ("conf_12.png", False, False, False, False),
            ("conf2_2.png", False, False, False, False),
            ("conf4_4.png", False, False, False, False),
            ("conf6_3.png", False, True, False, False),
            ("conf6_4.png", False, True, False, False),
            ("handoff_1.png", False, False, True, True),
            ("before_race_tap.png", False, False, True, True),
            ("home_after_conf_2.png", False, False, False, True),
            ("now_check_home.png", False, False, False, True),
            ("exec_gain.png", False, False, False, False),
        ]
        for fn, want_stage, want_popup, want_race, want_home in cases:
            p = FIXTURES / fn
            with self.subTest(frame=fn):
                self.assertEqual(uaf.festival_stage(p), want_stage)
                self.assertEqual(uaf.consultable_popup(p), want_popup)
                self.assertEqual(uaf.race_day(p), want_race)
                self.assertEqual(uaf.at_home(p), want_home)

    def test_find_green_button(self) -> None:
        cases = {
            "conf_12.png": (334, 1076),
            "conf2_2.png": (361, 1182),
            "conf4_4.png": (333, 1076),
            "race_2_list.png": (359, 1089),
            "race_3_confirm.png": (518, 923),
            "race_stuck.png": (512, 1227),
            "race_after_finish.png": (360, 1116),
        }
        for fn, (wx, wy) in cases.items():
            with self.subTest(frame=fn):
                got = uaf.find_green_button(FIXTURES / fn)
                self.assertIsNotNone(got)
                self.assertLessEqual(abs(got[0] - wx), 25)
                self.assertLessEqual(abs(got[1] - wy), 25)

    def test_ribbon_tile_mapping(self) -> None:
        train = {
            "tile0.png": 0,
            "tile1.png": 1,
            "tile2.png": 2,
            "tile3.png": 3,
            "tile4.png": 4,
            "place_selected.png": 3,
            "exec_gain.png": 3,
            "pre_read.png": 3,
            "uaf_enter.png": 0,
            "now.png": 0,
        }
        normal_home = [
            "now_check_home.png",
            "final_state.png",
            "uaf_home_after.png",
            "home_now.png",
            "pre_consult.png",
            "loop_after2.png",
            "outing_0_home.png",
        ]
        for fn, want in train.items():
            with self.subTest(train=fn):
                self.assertEqual(_ribbon_tile(FIXTURES / fn), want)
        for fn in normal_home:
            with self.subTest(home=fn):
                self.assertIsNone(_ribbon_tile(FIXTURES / fn))

    def test_career_end_confirm_all_fixtures(self) -> None:
        self.assertTrue(uaf.career_end_confirm(FIXTURES / "career_end_confirm_sample.png"))
        for p in sorted(FIXTURES.glob("*.png")):
            if p.name == "career_end_confirm_sample.png":
                continue
            with self.subTest(neg=p.name):
                self.assertFalse(uaf.career_end_confirm(p))

    def test_non_training_veto_on_stage_end_and_popup(self) -> None:
        for fn in ("conf_00_stage.png", "uaf_stage.png", "career_end_confirm_sample.png",
                   "conf6_3.png", "conf6_4.png"):
            with self.subTest(non_train=fn):
                ev = uaf.training_screen_evidence(FIXTURES / fn)
                self.assertFalse(ev["is_training"])
        self.assertEqual(uaf.RACE_BTN_THRESHOLD, 0.72)

    def test_find_race_skip_button(self) -> None:
        pt = uaf.find_race_skip_button(FIXTURES / "conf_02.png")
        self.assertIsNotNone(pt)
        self.assertTrue(620 <= pt[0] <= 685, f"unexpected x={pt[0]}")
        self.assertTrue(1170 <= pt[1] <= 1235, f"unexpected y={pt[1]}")
        for p in sorted(FIXTURES.rglob("*.png")):
            if p.name == "conf_02.png":
                continue
            with self.subTest(neg=str(p.relative_to(FIXTURES))):
                self.assertIsNone(uaf.find_race_skip_button(p))


if __name__ == "__main__":
    unittest.main()
