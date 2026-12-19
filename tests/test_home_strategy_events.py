"""首页开局（补体力/选马娘/选借用卡/终局结算）与策略事件全链路离线单元测试。"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np
from PIL import Image

from app.core import career_settle, career_start, events, fan_plan, locale_rules, racelist, strategy_config, tp_refill
from app.desktop_api.config_store import ConfigStore
from app.desktop_api.runs_reader import RunsReader


class _FakeOcrLine:
    def __init__(self, text: str, cx: int, cy: int):
        self.text = text
        self.cx = cx
        self.cy = cy


def _make_blank_shot(path: Path, bg: tuple[int, int, int] = (240, 240, 240)) -> Path:
    img = np.full((1280, 720, 3), bg, dtype=np.uint8)
    Image.fromarray(img).save(path)
    return path


class TestStrategyConfigAndLocale(unittest.TestCase):
    def test_strategy_config_roundtrip_and_extract(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "strategy_config.json"
            saved = strategy_config.save_strategy_config(
                {
                    "server": "tw",
                    "uma_id": "106801",
                    "deck_index": 2,
                    "borrow_card_id": "30160",
                    "loop_count": 3,
                    "auto_settle": True,
                    "tp_refill": "jewel",
                    "tp_jewel_cap": 5,
                    "event_default_policy": "smart",
                    "card_event_choices": {"30188": {"射穿的是……": 1}},
                    "g1_thresh": 115,
                    "fallback_thresh": 65,
                    "last_turn_window": 2,
                    "consult_margin": 30,
                    "alarm_limit": 3,
                },
                path=p,
            )
            loaded = strategy_config.load_strategy_config(path=p)
            self.assertEqual(loaded["server"], "tw")
            self.assertEqual(loaded["borrow_card_id"], "30160")
            self.assertEqual(loaded["tp_refill"], "jewel")
            self.assertEqual(loaded["tp_jewel_cap"], 5)
            self.assertEqual(loaded["g1_thresh"], 115)
            self.assertEqual(loaded["card_event_choices"]["30188"]["射穿的是……"], 1)
            self.assertEqual(saved, loaded)

    def test_extract_from_ui_state(self) -> None:
        ui = {
            "activeProfileId": "p1",
            "env": {"server": "tw", "scenario": "uaf"},
            "profiles": [
                {
                    "id": "p1",
                    "umaId": "kitasan",
                    "activeDeckSlot": 1,
                    "deckPresets": {
                        "1": {
                            "name": "主力",
                            "cards": [
                                {"cardId": "1014"}, {"cardId": "1108"}, {"cardId": "1102"},
                                {"cardId": "30188"}, {"cardId": "30161"}, {"cardId": "30160", "borrowed": True},
                            ],
                        }
                    },
                    "run": {"loopCount": 2, "autoSettle": True, "initDeck": False, "initApt": True},
                    "strategy": {
                        "eventDefaultPolicy": "manual_pause",
                        "tpRefill": "jewel",
                        "tpJewelCap": 4,
                        "fanEnabled": False,
                        "g1Thresh": 90,
                        "fallbackThresh": 60,
                        "lastTurnMust": False,
                        "lastTurnWindow": 2,
                        "skipOp": False,
                        "hiddenPriority": False,
                        "minApt": "B",
                        "consultMargin": 25,
                        "samples": 2,
                        "skillPtMode": "manual_pause",
                        "alarmLimit": 1,
                        "friendCapTrain": False,
                        "autoBlockers": False,
                    },
                    "cardEventChoices": {"30160": {"没入寂静": 2}},
                }
            ],
        }
        cfg = strategy_config.extract_from_ui_state(ui)
        self.assertEqual(cfg["borrow_card_id"], "30160")
        self.assertEqual(cfg["event_default_policy"], "manual_pause")
        self.assertFalse(cfg["fan_enabled"])
        self.assertEqual(cfg["min_apt"], "B")
        self.assertEqual(cfg["samples"], 2)
        self.assertEqual(cfg["skill_pt_mode"], "manual_pause")
        self.assertFalse(cfg["init_deck"])
        self.assertEqual(cfg["card_event_choices"]["30160"]["没入寂静"], 2)

    def test_locale_rules_bilingual(self) -> None:
        self.assertTrue(locale_rules.contains_any("回復TP", locale_rules.TP_POPUP_TITLES))
        self.assertTrue(locale_rules.contains_any("回复训练值", locale_rules.TP_POPUP_TITLES))
        self.assertIsNotNone(locale_rules.RE_TP_DRINK_30.search("精力飲料30"))
        self.assertIsNotNone(locale_rules.RE_TP_DRINK_30.search("能量饮料30"))
        self.assertIsNotNone(locale_rules.RE_ALARM_PROMPT.search("是否使用鬧鐘重新挑戰？"))
        self.assertIsNotNone(locale_rules.RE_ALARM_PROMPT.search("是否使用闹钟继续挑战？"))
        self.assertTrue(locale_rules.contains_any("前往商城購買寶石", locale_rules.FORBIDDEN_SHOP_WORDS))


class TestEventsStrategy(unittest.TestCase):
    def test_fixed_choice_cross_server_and_policies(self) -> None:
        lib = events.default_library()
        # 挑一条同时存在 zh_cn 和 zh_tw 且不同的多选项事件验证跨服命中
        target_ev = None
        for ev in lib.choice_events:
            titles = ev.get("titles") or {}
            if titles.get("zh_cn") and titles.get("zh_tw") and len(ev.get("options") or []) >= 2:
                if titles["zh_cn"] != titles["zh_tw"]:
                    target_ev = ev
                    break
        self.assertIsNotNone(target_ev)
        cn_title = target_ev["titles"]["zh_cn"]
        tw_title = target_ev["titles"]["zh_tw"]
        cid = str(target_ev["support_card_id"])
        n_opts = len(target_ev["options"])

        fake_obs = {
            "is_event": True,
            "title": tw_title,
            "category": "support",
            "header": "協助卡事件",
            "options": [
                {"index": i + 1, "text": f"opt{i+1}", "center": (360, 500 + i * 90)}
                for i in range(n_opts)
            ],
        }
        # 1) 用国服名固定选第 2 项 → 在台服标题出现时精准命中！
        d_fixed = events.decide_with_strategy(
            fake_obs,
            context={"deck_card_ids": [cid]},
            strategy={"event_default_policy": "first", "card_event_choices": {cid: {cn_title: 2}}},
            library=lib,
        )
        self.assertEqual(d_fixed["action"], "tap")
        self.assertEqual(d_fixed["pick"], 2)
        self.assertEqual(d_fixed["source"], "user_fixed")

        # 2) 未固定 + smart 策略 → 走事件库打分
        d_smart = events.decide_with_strategy(
            fake_obs,
            context={"deck_card_ids": [cid], "vitality": 40, "max_vitality": 100},
            strategy={"event_default_policy": "smart", "card_event_choices": {}},
            library=lib,
        )
        self.assertEqual(d_smart["action"], "tap")
        self.assertEqual(d_smart["source"], "library")
        self.assertIn(d_smart["pick"], range(1, n_opts + 1))

        # 3) 未固定 + manual_pause → 暂停
        d_pause = events.decide_with_strategy(
            fake_obs,
            context={},
            strategy={"event_default_policy": "manual_pause", "card_event_choices": {}},
            library=lib,
        )
        self.assertEqual(d_pause["action"], "pause")

    def test_export_ui_events_catalog(self) -> None:
        cat = events.export_ui_events_catalog()
        self.assertGreaterEqual(len(cat), 250)
        # 确认每条事件含可读选项摘要
        sample_cid = next(iter(cat))
        self.assertTrue(cat[sample_cid][0]["options"][0].startswith("选 "))


class TestFanPlanAndRacelist(unittest.TestCase):
    def test_fan_plan_respects_dynamic_config(self) -> None:
        apt = {"surface": {"草地": "A", "沙地": "G"}, "distance": {"短距離": "G", "一哩": "B", "中距離": "A", "長距離": "A"}}
        fg = {"is_fan": True, "target": 5000, "remaining": 3000}

        # 关闭粉丝策略
        p_off = fan_plan.make_plan(18, 1, 10, apt, fg, config={"fan_enabled": False})
        self.assertFalse(p_off["want_race"])
        self.assertFalse(p_off["active"])

        # 放宽截止窗口至 2 回合
        p_win = fan_plan.make_plan(18, 2, 180, apt, fg, config={"last_turn_must": True, "last_turn_window": 2})
        self.assertTrue(p_win["want_race"])
        self.assertEqual(p_win["mode"], "last")

        # 关闭截止必跑
        p_nolast = fan_plan.make_plan(18, 1, 180, apt, fg, config={"last_turn_must": False, "g1_thresh": 50, "fallback_thresh": 50})
        self.assertFalse(p_nolast["want_race"])

    def test_racelist_pick_allows_dirt_when_eligible(self) -> None:
        cards = [
            {"grade": "G1", "distance_m": 1800, "surface": "沙地", "tap": (145, 780)},
        ]
        self.assertIsNone(racelist.pick(cards, {1800}))
        hit = racelist.pick(cards, {1800}, eligible_surfaces={"草地", "沙地"})
        self.assertIsNotNone(hit)
        self.assertEqual(hit["surface"], "沙地")


class TestTpRefillAndSettle(unittest.TestCase):
    def test_tp_refill_shop_guard_and_modes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            shot = _make_blank_shot(Path(td) / "tp.png")
            # 1) 含购买/充值字样 → 无论何种模式立即停手
            with mock.patch.object(
                tp_refill,
                "_ocr_lines",
                side_effect=[
                    [_FakeOcrLine("回復TP", 360, 260)],
                    [_FakeOcrLine("購買寶石 前往商城", 360, 520)],
                ],
            ):
                res = tp_refill.analyze_tp_popup(shot, mode="jewel", jewel_used=0, jewel_cap=3)
                self.assertEqual(res["action"], "stop")
                self.assertEqual(res["state"], "forbidden_shop")

            # 2) mode="jewel" 且体力药不可用，选择萝卜行
            # 在图中画一块亮绿区域模拟萝卜行「使用」按钮亮着
            img = np.full((1280, 720, 3), (240, 240, 240), dtype=np.uint8)
            img[630:690, 490:640] = (90, 210, 60)  # RGB 绿色
            Image.fromarray(img).save(shot)
            with mock.patch.object(
                tp_refill,
                "_ocr_lines",
                side_effect=[
                    [_FakeOcrLine("回復TP", 360, 260)],
                    [
                        _FakeOcrLine("精力飲料30", 240, 480),
                        _FakeOcrLine("寶石", 240, 660),
                        _FakeOcrLine("使用", 565, 660),
                    ],
                ],
            ):
                res2 = tp_refill.analyze_tp_popup(shot, mode="jewel", jewel_used=0, jewel_cap=3)
                self.assertEqual(res2["action"], "tap")
                self.assertEqual(res2["state"], "choose_jewel")

            # 3) 已达萝卜上限 → 停手
            with mock.patch.object(
                tp_refill,
                "_ocr_lines",
                side_effect=[
                    [_FakeOcrLine("回復TP", 360, 260)],
                    [
                        _FakeOcrLine("寶石", 240, 660),
                        _FakeOcrLine("使用", 565, 660),
                    ],
                ],
            ):
                res3 = tp_refill.analyze_tp_popup(shot, mode="jewel", jewel_used=3, jewel_cap=3)
                self.assertEqual(res3["action"], "stop")

    def test_career_settle_factor_and_lobby_detection(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            shot = _make_blank_shot(Path(td) / "settle.png")
            img = np.full((1280, 720, 3), (240, 240, 240), dtype=np.uint8)
            # 右下绿按钮（確定因子）
            img[1120:1185, 420:650] = (80, 210, 60)
            Image.fromarray(img).save(shot)
            with mock.patch.object(career_settle, "_lobby_score", return_value=0.1), \
                 mock.patch.object(career_settle, "_ocr_lines", return_value=[_FakeOcrLine("獲得因子 重新獲得因子 確定", 360, 260)]):
                info = career_settle.classify_settle_page(shot)
                self.assertEqual(info["page"], "factor_confirm")
                self.assertEqual(info["action"], "tap")
                self.assertGreaterEqual(info["tap"][0], 360)

            # 实机回归 1：最终「培育結束 / 前往主頁面 / 再次培育」弹窗必须点左侧「前往主頁面」而非右侧绿按钮
            with mock.patch.object(career_settle, "_lobby_score", return_value=0.1), \
                 mock.patch.object(
                     career_settle,
                     "_ocr_lines",
                     return_value=[
                         _FakeOcrLine("培育結束", 311, 329),
                         _FakeOcrLine("前往主頁面", 143, 918),
                         _FakeOcrLine("再次培育", 474, 919),
                     ],
                 ):
                info_home = career_settle.classify_settle_page(shot)
                self.assertEqual(info_home["page"], "career_finish_go_home")
                self.assertEqual(info_home["tap"], (143, 918))

            # 实机回归 2：落入「選擇劇本」选单时回大厅，不往前乱点
            with mock.patch.object(career_settle, "_lobby_score", return_value=0.1), \
                 mock.patch.object(career_settle, "_ocr_lines", return_value=[_FakeOcrLine("選擇劇本", 80, 177)]):
                info_back = career_settle.classify_settle_page(shot)
                self.assertEqual(info_back["page"], "settle_back_to_lobby")
                self.assertEqual(info_back["tap"], (360, 1230))

            # 实机回归 3：称号说明含「完成培育」时不得误判为 career_end_modal
            with mock.patch.object(career_settle, "_lobby_score", return_value=0.1), \
                 mock.patch.object(career_settle, "_ocr_lines", return_value=[_FakeOcrLine("獲得別稱 使用本劇本完成培育", 360, 500)]):
                info_title = career_settle.classify_settle_page(shot)
                self.assertNotEqual(info_title["page"], "career_end_modal")

    def test_resolve_uma_id_and_desktop_api_sync(self) -> None:
        self.assertEqual(career_start.resolve_uma_id("kitasan"), "106801")
        self.assertEqual(career_start.resolve_uma_id("106801"), "106801")

        with tempfile.TemporaryDirectory() as td:
            store = ConfigStore(root=Path(td))
            store.save_ui_state({
                "activeProfileId": "p1",
                "env": {"server": "tw", "scenario": "uaf"},
                "profiles": [
                    {
                        "id": "p1",
                        "umaId": "kitasan",
                        "activeDeckSlot": 1,
                        "deckPresets": {"1": {"cards": [{}, {}, {}, {}, {}, {"cardId": "30160"}]}},
                        "run": {"loopCount": 2, "autoSettle": True},
                        "strategy": {"tpRefill": "jewel", "tpJewelCap": 3, "g1Thresh": 95},
                    }
                ],
            })
            strat = store.load_strategy_config()
            self.assertEqual(strat["borrow_card_id"], "30160")
            self.assertEqual(strat["g1_thresh"], 95)

        reader = RunsReader()
        cat = reader.get_cn_catalog()
        self.assertIn("card_events", cat)
        self.assertGreaterEqual(len(cat["card_events"]), 250)


if __name__ == "__main__":
    unittest.main()
