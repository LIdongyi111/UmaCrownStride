"""单元测试：国服赛事推荐弹窗识别、不确定弹窗安全兜底、蓝因子配置归一化。"""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

from app.core import locale_rules as lr
from app.core import screen
from app.core import strategy_config as sc
from tools import do_race

ROOT = Path(__file__).resolve().parents[1]


class _FakeLine:
    def __init__(self, text: str, cx: int, cy: int) -> None:
        self.text = text
        self.cx = cx
        self.cy = cy


class TestRaceRecommendAndUnknownPopup(unittest.TestCase):
    def test_race_recommend_keywords_cn_and_tw(self) -> None:
        self.assertTrue(lr.contains_any("赛事推荐功能", lr.RACE_RECOMMEND_KEYWORDS))
        self.assertTrue(lr.contains_any("競賽推薦功能", lr.RACE_RECOMMEND_KEYWORDS))
        self.assertTrue(lr.contains_any("孤高自我之旅路线", lr.RACE_RECOMMEND_KEYWORDS))
        self.assertTrue(lr.contains_any("堅持自我的孤傲賽程", lr.RACE_RECOMMEND_KEYWORDS))
        self.assertFalse(lr.contains_any("赛事一览", lr.RACE_RECOMMEND_KEYWORDS))

    def test_is_race_recommend_live_shot_if_present(self) -> None:
        shot = ROOT / "runtime" / "img" / "loop_screen.png"
        if not shot.is_file():
            self.skipTest("缺少 runtime/img/loop_screen.png")
        with mock.patch.object(
            do_race.ocr,
            "ocr_region",
            return_value=[_FakeLine("赛事推荐功能", 360, 80)],
        ):
            self.assertTrue(do_race.is_race_recommend(shot))

    def test_unknown_popup_blocks_forbidden_words(self) -> None:
        for bad in ("前往商城购买", "是否消耗宝石", "确认结束培育", "因子重抽"):
            with mock.patch.object(
                screen,
                "__name__",
                screen.__name__,
            ), mock.patch("app.core.ocr.ocr_region", side_effect=[
                [_FakeLine(bad, 360, 500), _FakeLine("确定", 360, 1100)],
                [_FakeLine("确定", 360, 1100)],
            ]):
                self.assertIsNone(screen.find_unknown_popup_dismiss_button("dummy.png"))

    def test_unknown_popup_finds_safe_confirm_and_skips_bottom_bar(self) -> None:
        with mock.patch("app.core.ocr.ocr_region", side_effect=[
            [_FakeLine("系统提示", 360, 200), _FakeLine("确定", 360, 1120)],
            [
                _FakeLine("确定", 200, 1230),  # 落入左下底栏区域，应被排除
                _FakeLine("关闭", 360, 1020),
                _FakeLine("确定", 360, 1120),
            ],
        ]):
            res = screen.find_unknown_popup_dismiss_button("dummy.png")
        self.assertIsNotNone(res)
        self.assertEqual(res["tap"], (360, 1120))
        self.assertEqual(res["label"], "确定")


class TestBlueFactorConfig(unittest.TestCase):
    def test_normalize_blue_count(self) -> None:
        cfg_default = sc.normalize_strategy_config({})
        self.assertEqual(cfg_default["blue_count"], [18, 0, 0, 0, 0])

        cfg_clamped = sc.normalize_strategy_config({"blue_count": [-3, 9, 25, "6", 0]})
        self.assertEqual(cfg_clamped["blue_count"], [0, 9, 18, 6, 0])

        cfg_bad = sc.normalize_strategy_config({"blue_count": [9, 9]})
        self.assertEqual(cfg_bad["blue_count"], [18, 0, 0, 0, 0])

    def test_extract_from_ui_state(self) -> None:
        ui = {
            "activeProfileId": "p1",
            "env": {"server": "cn", "scenario": "uaf"},
            "profiles": [
                {
                    "id": "p1",
                    "blueCount": [9, 0, 9, 0, 0],
                    "run": {},
                    "strategy": {},
                }
            ],
        }
        cfg = sc.extract_from_ui_state(ui)
        self.assertEqual(cfg["blue_count"], [9, 0, 9, 0, 0])


if __name__ == "__main__":
    unittest.main()
