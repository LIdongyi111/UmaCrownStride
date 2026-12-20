"""自动点技能模块单元测试：技能词典 / 配置中心 / 四档智能规划 / 实机扫描器离线验证 / 配方联动。"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from app.core import skill_buyer, skill_catalog, skill_config, skill_planner
from app.core.skill_planner import ObservedSkillRow, plan_skill_purchases
from app.desktop_api.config_store import ConfigStore
from app.desktop_api.runs_reader import RunsReader


class TestSkillCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cat = skill_catalog.get_default_catalog()

    def test_catalog_loaded_and_inherited_costs_preserved(self) -> None:
        self.assertGreater(len(self.cat.skills), 1000)
        star = self.cat.get("璀璨流星")
        self.assertIsNotNone(star)
        self.assertEqual(star["rarity"], "inherited")
        self.assertEqual(star["base_cost"], 200)

    def test_lower_upgrade_chain_order(self) -> None:
        chain = self.cat.get_lower_chain("顺时针恶煞")
        self.assertEqual(chain, ["顺时针○", "顺时针◎"])

    def test_cn_tw_and_ocr_resolution(self) -> None:
        # 繁体字自动转简体命中
        m_tw = self.cat.resolve_ocr("順時針◎")
        self.assertIsNotNone(m_tw)
        self.assertEqual(m_tw["skill"]["name"], "顺时针◎")

        # 常见 OCR 把 ○ 误识为 O
        m_circle = self.cat.resolve_ocr("顺时针O")
        self.assertIsNotNone(m_circle)
        self.assertEqual(m_circle["skill"]["name"], "顺时针○")

        # 垃圾文本必须拒识，不能乱匹配
        self.assertIsNone(self.cat.resolve_ocr("随便乱码xyz999"))
        self.assertIsNone(self.cat.resolve_ocr("一"))


class TestSkillConfig(unittest.TestCase):
    def test_normalization_and_mutual_exclusion(self) -> None:
        cfg = skill_config.normalize_skill_config(
            {
                "mid_career_turns": "12， 36, 60, 36, 999",
                "must_buy": ["登山家", "顺时针○"],
                "priority_buy": ["登山家", "弯道恢复○"],
                "blacklist": ["顺时针○"],
            }
        )
        self.assertEqual(cfg["mid_career_turns"], [12, 36, 60])
        # 黑名单 > 必点 > 优先
        self.assertEqual(cfg["blacklist"], ["顺时针○"])
        self.assertEqual(cfg["must_buy"], ["登山家"])
        self.assertEqual(cfg["priority_buy"], ["弯道恢复○"])

    def test_save_and_load_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "skill_config.json"
            saved = skill_config.save_skill_config(
                {"must_buy": ["登山家"], "auto_fill_mode": "cheapest_first", "mid_career_enabled": True},
                path=p,
            )
            loaded = skill_config.load_skill_config(path=p)
            self.assertEqual(loaded["must_buy"], saved["must_buy"])
            self.assertEqual(loaded["auto_fill_mode"], "cheapest_first")
            self.assertTrue(loaded["mid_career_enabled"])


class TestSkillPlanner(unittest.TestCase):
    def test_four_tier_and_gold_bundle_purchase(self) -> None:
        # 顺时针恶煞 需要前置 顺时针○ + 顺时针◎
        rows = [
            ObservedSkillRow(name="顺时针○", cost=90, discount_pct=10),
            ObservedSkillRow(name="顺时针◎", cost=110, discount_pct=10),
            ObservedSkillRow(name="顺时针恶煞", cost=160, discount_pct=20),
            ObservedSkillRow(name="登山家", cost=120, discount_pct=20),
            ObservedSkillRow(name="右回道○", cost=80, discount_pct=20),  # 不存在/未匹配测试
            ObservedSkillRow(name="逆时针○", cost=70, discount_pct=30),
        ]
        cfg = {
            "must_buy": ["顺时针恶煞"],
            "priority_buy": ["登山家"],
            "blacklist": ["逆时针○"],
            "auto_fill_mode": "none",
            "bundle_lower_for_upper": True,
        }
        # 预算 500：刚好买下 90+110+160=360（顺时针全链）+ 120（登山家）= 480
        plan = plan_skill_purchases(500, rows, cfg, phase="final")
        names = [x.name for x in plan.selected]
        self.assertEqual(names, ["顺时针○", "顺时针◎", "顺时针恶煞", "登山家"])
        self.assertEqual(plan.spent_pt, 480)
        self.assertEqual(plan.remaining_pt, 20)
        self.assertEqual(plan.selected[0].tier, "lower_prereq")
        self.assertEqual(plan.selected[2].tier, "must")
        self.assertEqual(plan.selected[3].tier, "priority")

        # 预算仅 250 时：不够买全链 360，绝不单独乱买白技能，直接买优先里的登山家 120
        plan_tight = plan_skill_purchases(250, rows, cfg, phase="final")
        self.assertEqual([x.name for x in plan_tight.selected], ["登山家"])
        self.assertEqual(plan_tight.spent_pt, 120)

    def test_auto_fill_price_vs_value_and_aptitude_filter(self) -> None:
        cat = skill_catalog.get_default_catalog()
        # 找一个限定短距离和一个通用/长距离技能
        short_skill = next(s["name"] for s in cat.skills if s.get("distance") == ["short"] and s.get("base_cost", 0) > 0)
        long_skill = next(s["name"] for s in cat.skills if s.get("distance") == ["long"] and s.get("base_cost", 0) > 0)
        any_skill = "登山家"

        rows = [
            ObservedSkillRow(name=short_skill, cost=60, discount_pct=40),  # 很便宜但距离不符
            ObservedSkillRow(name=long_skill, cost=140, discount_pct=20),
            ObservedSkillRow(name=any_skill, cost=110, discount_pct=10),
        ]
        # 长距离马娘（proper[5]=7=S），开启适性过滤 + 便宜优先
        apt_long = [7, 1, 1, 1, 5, 7, 1, 7, 5, 1]
        plan = plan_skill_purchases(
            300,
            rows,
            {"auto_fill_mode": "cheapest_first", "filter_by_aptitude": True},
            phase="final",
            aptitudes=apt_long,
        )
        bought = [x.name for x in plan.selected]
        self.assertNotIn(short_skill, bought)
        self.assertEqual(bought, [any_skill, long_skill])

    def test_mid_career_mode_respects_discount_reserve_and_no_autofill(self) -> None:
        rows = [
            ObservedSkillRow(name="登山家", cost=120, discount_pct=30),
            ObservedSkillRow(name="顺时针○", cost=90, discount_pct=10),  # 折扣不够 20%
            ObservedSkillRow(name="逆时针○", cost=80, discount_pct=40),  # 不在必点/优先，中盘不可扫尾
        ]
        cfg = {
            "must_buy": ["登山家", "顺时针○"],
            "auto_fill_mode": "cheapest_first",
            "mid_career_min_discount": 20,
            "mid_career_reserve_pt": 150,
            "max_mid_buys_per_trigger": 3,
        }
        # 总 300 Pt，扣预留 150 → 可用预算 150；仅「登山家」满足 >=20% 折扣且 <=150
        plan = plan_skill_purchases(300, rows, cfg, phase="mid")
        self.assertEqual([x.name for x in plan.selected], ["登山家"])
        self.assertEqual(plan.spent_pt, 120)
        self.assertEqual(plan.remaining_pt, 180)


class TestSkillBuyerOffline(unittest.TestCase):
    def test_detect_skill_row_boxes_on_synthetic_frame(self) -> None:
        # 构造 720x1280 合成技能列表帧：列表区背景灰，行间留 20px 纯白缝隙
        img = np.full((1280, 720, 3), 255, dtype=np.uint8)
        y = 480
        for _ in range(3):
            img[y : y + 165, 30:690] = (210, 215, 220)
            y += 185
        boxes = skill_buyer.detect_skill_row_boxes(img)
        self.assertGreaterEqual(len(boxes), 2)
        for x1, y1, x2, y2 in boxes:
            self.assertEqual((x1, x2), (30, 690))
            self.assertGreaterEqual(y2 - y1, skill_buyer.MIN_USABLE_ROW_HEIGHT)

    def test_parse_discount_text(self) -> None:
        self.assertEqual(skill_buyer.parse_discount_text("Lv3 30% OFF"), 30)
        self.assertEqual(skill_buyer.parse_discount_text("等级2"), 20)
        self.assertEqual(skill_buyer.parse_discount_text("无折扣"), 0)

    def test_verify_confirmation_dialog_guard(self) -> None:
        with mock.patch.object(skill_buyer, "_ocr_text_box", side_effect=["技能获取确认", "技能获取确认 登山家 技能获取"]):
            with mock.patch.object(skill_buyer, "_find_text_btn", return_value=(520, 1183)):
                res = skill_buyer.verify_confirmation_dialog("dummy.png")
                self.assertTrue(res["ok"])
                self.assertEqual(res["confirm_xy"], (520, 1183))

        # 若出现商城禁词必须拦截
        with mock.patch.object(skill_buyer, "_ocr_text_box", side_effect=["技能获取确认", "前往商城购买宝石"]):
            res_bad = skill_buyer.verify_confirmation_dialog("dummy.png")
            self.assertFalse(res_bad["ok"])
            self.assertEqual(res_bad["reason"], "forbidden_shop_text")

    def test_dry_run_never_taps_purchase(self) -> None:
        class _FakeAdb:
            def __init__(self) -> None:
                self.taps: list[tuple[int, int]] = []

            def screenshot(self, path) -> None:
                pass

            def tap(self, x: int, y: int, settle: float = 0.0) -> None:
                self.taps.append((x, y))

        adb = _FakeAdb()
        sample_rows = [ObservedSkillRow(name="登山家", cost=120, discount_pct=20)]
        with mock.patch.object(skill_buyer, "enter_skill_page", return_value=(True, "already_on_skill_page")):
            with mock.patch.object(skill_buyer, "scan_skill_list", return_value=(500, sample_rows)):
                res = skill_buyer.run_skill_purchase(
                    adb,
                    phase="final",
                    config={"enabled": True, "must_buy": ["登山家"]},
                    dry_run_override=True,
                )
        self.assertTrue(res["ok"])
        self.assertTrue(res["dry_run"])
        self.assertEqual(res["bought"], [])
        self.assertEqual(adb.taps, [])
        self.assertEqual(res["plan"]["selected"][0]["name"], "登山家")


class TestDesktopPresetSkillCoupling(unittest.TestCase):
    def test_preset_saves_both_weights_and_skill_config_and_applies_immediately(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "runtime" / "umaai_bin").mkdir(parents=True, exist_ok=True)
            store = ConfigStore(root=root)

            weights = {
                "fiveStatusWeight": [1.15, 1.2, 1.1, 1.0, 1.0],
                "fiveStatusTarget": [1650, 1200, 1250, 1200, 1200],
                "fiveStatusBelowTargetPenalty": [2.5, 3.5, 2.5, 2.0, 2.0],
                "skillScoreScale": 1.35,
                "ptScoreRateOverride": 2.5,
                "uafAllWinBonus": 1000.0,
                "uafWinPerColorBonus": [120.0, 120.0, 120.0],
            }
            sk_cfg = {
                "enabled": True,
                "must_buy": ["登山家"],
                "priority_buy": ["顺时针○"],
                "blacklist": ["逆时针○"],
                "auto_fill_mode": "cheapest_first",
            }
            presets = store.save_weight_preset("长距离测试套", weights, skill_config=sk_cfg)
            self.assertEqual(len(presets), 1)
            self.assertEqual(presets[0]["skill_config"]["must_buy"], ["登山家"])

            # 验证保存配方同时把 weightConfig.json 和 skill_config.json 落盘生效
            ai_status = store.get_ai_status()
            self.assertEqual(ai_status["weightConfig"]["fiveStatusTarget"], [1650, 1200, 1250, 1200, 1200])
            self.assertEqual(ai_status["skillConfig"]["must_buy"], ["登山家"])
            self.assertEqual(ai_status["skillConfig"]["auto_fill_mode"], "cheapest_first")

    def test_runs_reader_serves_skill_catalog(self) -> None:
        reader = RunsReader(root=Path(r"F:\UmaAuto"))
        cat = reader.get_skill_catalog()
        self.assertGreater(cat["count"], 1000)
        self.assertIsInstance(cat["skills"], list)


if __name__ == "__main__":
    unittest.main()
