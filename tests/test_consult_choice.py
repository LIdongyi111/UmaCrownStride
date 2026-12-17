"""商量决策（20 分门槛、多块平均、次数不足降级）单元测试。"""

from __future__ import annotations

import unittest

from app.core import consult_choice, umaai
from tests import FIXTURES


class _FakePanel:
    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows


class TestConsultChoice(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        lines = (FIXTURES / "umaai_panel_45_78.txt").read_text(encoding="utf-8").splitlines()
        cls.panel45 = umaai.parse(lines)

    def test_single_panel_margin_blocks_double_consult(self) -> None:
        # 全蓝 163 vs 红->蓝 160（差 3 < 20）→ 不做两次，选红->蓝
        self.assertEqual(self.panel45.mc.action, "根")
        d = consult_choice.decide([self.panel45], self.panel45.mc.action)
        self.assertEqual(d["consult"], "红->蓝")
        self.assertEqual(d["pairs_hint"], 1)

    def test_other_panel_picks_blue_to_yellow(self) -> None:
        other = _FakePanel([
            {"consult": "无", "stats": {"根": 0}},
            {"consult": "蓝->黄", "stats": {"根": 170}},
            {"consult": "全蓝", "stats": {"根": 151}},
        ])
        d = consult_choice.decide([other], "根")
        self.assertEqual(d["consult"], "蓝->黄")
        self.assertEqual(d["pairs_hint"], 1)

    def test_multi_panel_average_picks_blue_to_yellow(self) -> None:
        other = _FakePanel([
            {"consult": "无", "stats": {"根": 0}},
            {"consult": "蓝->黄", "stats": {"根": 170}},
            {"consult": "全蓝", "stats": {"根": 151}},
        ])
        d = consult_choice.decide([self.panel45, other], "根")
        self.assertEqual(d["consult"], "蓝->黄")
        self.assertAlmostEqual(d["scores"]["蓝->黄"], 163.5)

    def test_degrade_when_only_one_consult_left(self) -> None:
        d = consult_choice.decide([self.panel45], "根", left=1)
        self.assertEqual(d["consult"], "红->蓝")
        self.assertEqual(d["pairs_hint"], 1)


if __name__ == "__main__":
    unittest.main()
