"""全链路 78 回合稳定性与国服适配专项回归测试。"""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from app.core import career_settle, career_start, fan_goal, locale_rules as lr, outing, racelist, races, skill_planner
from tools import auto_loop, do_race, read_uaf_wins

ROOT = Path(__file__).resolve().parents[1]


class _FakeLine:
    def __init__(self, text: str, cx: int = 360, cy: int = 600, x: int = 300, y: int = 580, w: int = 120, h: int = 40) -> None:
        self.text = text
        self.cx = cx
        self.cy = cy
        self.x = x
        self.y = y
        self.w = w
        self.h = h


class TestCnDateAndUafWins(unittest.TestCase):
    def test_cn_year3_and_finals_dates(self) -> None:
        self.assertEqual(races.parse_date("高级1月上半月"), {"year_index": 3, "month": 1, "half": "first"})
        self.assertEqual(races.parse_date("高级12月下半月"), {"year_index": 3, "month": 12, "half": "second"})
        self.assertEqual(races.turn_from_date("高级1月上半月"), 48)
        self.assertEqual(races.turn_from_date("高级12月下半月"), 71)
        self.assertEqual(read_uaf_wins.event_index_from_date("经典级1月上半月"), (1, 0))
        self.assertEqual(read_uaf_wins.event_index_from_date("高级1月上半月"), (3, 2))
        self.assertEqual(read_uaf_wins.event_index_from_date("高级7月上半月"), (4, 3))
        self.assertEqual(read_uaf_wins.event_index_from_date("正在举办总决赛"), (5, 4))


class TestRaceListAndCareerStartGuards(unittest.TestCase):
    def test_racelist_skips_unknown_grade_and_enforces_pairs(self) -> None:
        cards = [
            {"grade": "?", "distance_m": 1600, "surface": "草地", "tap": (145, 780)},
            {"grade": "OP", "distance_m": 2000, "surface": "草地", "tap": (145, 860)},
            {"grade": "G2", "distance_m": 1600, "surface": "沙地", "tap": (145, 920)},
            {"grade": "G1", "distance_m": 2000, "surface": "草地", "tap": (145, 980)},
        ]
        # 即使距离 1600 与场地 草地 都在集合里，成对校验也不应选中「沙地 1600」
        picked = racelist.pick(
            cards,
            {1600, 2000},
            allow_op=False,
            eligible_surfaces={"草地", "沙地"},
            eligible_pairs={("草地", 2000)},
        )
        self.assertIsNotNone(picked)
        self.assertEqual(picked["grade"], "G1")
        self.assertEqual(picked["distance_m"], 2000)

        # 保底回合允许 OP 时可选 OP，但仍跳过 "?"
        picked_op = racelist.pick(cards[:2], {1600, 2000}, allow_op=True, eligible_surfaces={"草地"})
        self.assertIsNotNone(picked_op)
        self.assertEqual(picked_op["grade"], "OP")

    def test_racelist_surface_ocr_priority(self) -> None:
        dummy_img = np.zeros((1280, 720, 3), dtype=np.uint8)
        with mock.patch.object(racelist, "ocr_region", return_value=[_FakeLine("东京 草地 2000m")]):
            surf, score = racelist._surface("dummy.png", dummy_img, 700)
        self.assertEqual(surf, "草地")
        self.assertEqual(score, 1.0)

        with mock.patch.object(racelist, "ocr_region", return_value=[_FakeLine("大井 泥地 1800m")]):
            surf2, score2 = racelist._surface("dummy.png", dummy_img, 700)
        self.assertEqual(surf2, "沙地")
        self.assertEqual(score2, 1.0)

    def test_career_start_blocks_in_career_race_pages(self) -> None:
        # 国服赛事推荐功能弹窗绝不落入 opening_scene
        with mock.patch.object(career_start.screen, "at_home", return_value=False), \
             mock.patch.object(career_start, "_detect_tp_popup", return_value=None), \
             mock.patch.object(career_start, "_green_ratio", return_value=0.0), \
             mock.patch.object(career_start, "_ocr_text", side_effect=["赛事推荐功能", "确定", "今后不再弹出该提示"]), \
             mock.patch.object(career_start.screen, "find_green_button", return_value=(360, 1185)):
            info = career_start.classify_start_page("dummy.png")
        self.assertEqual(info["page"], "in_career_race_recommend")

        # 赛事一览页绝不落入 opening_scene 点参赛
        with mock.patch.object(career_start.screen, "at_home", return_value=False), \
             mock.patch.object(career_start, "_detect_tp_popup", return_value=None), \
             mock.patch.object(career_start, "_green_ratio", return_value=0.0), \
             mock.patch.object(career_start, "_ocr_text", side_effect=["赛事一览", "参赛", "初级12月上半月"]), \
             mock.patch.object(career_start.screen, "find_green_button", return_value=(360, 1089)):
            info2 = career_start.classify_start_page("dummy.png")
        self.assertEqual(info2["page"], "in_career_race_ui")

    def test_do_race_confirm_popup_green_excludes_list_button(self) -> None:
        with mock.patch.object(do_race, "green", return_value=(360, 1089)):
            self.assertIsNone(do_race._confirm_popup_green(Path("dummy.png")))
        with mock.patch.object(do_race, "green", return_value=(522, 924)):
            self.assertEqual(do_race._confirm_popup_green(Path("dummy.png")), (522, 924))


class TestFanGoalSkillAptitudeAndLocaleRules(unittest.TestCase):
    def test_fan_goal_cn_single_line_and_warning(self) -> None:
        with mock.patch.object(fan_goal, "_lines", return_value=["获得3000名以上粉丝", "达成条件 剩余 1,664人"]):
            g = fan_goal.read_goal(Path("dummy.png"))
        self.assertTrue(g["is_fan"])
        self.assertEqual(g["target"], 3000)
        self.assertEqual(g["remaining"], 1664)

        with mock.patch.object(fan_goal, "_lines", side_effect=[["目标粉丝数不足"], ["取消", "前往比赛"]]):
            w = fan_goal.warning(Path("dummy.png"))
        self.assertTrue(w["present"])

    def test_skill_planner_nested_aptitude_cn_and_tw(self) -> None:
        state_apt = {
            "surface": {"草地": "A", "沙地": "G"},
            "distance": {"短距離": "G", "一哩": "C", "中距離": "A", "長距離": "A"},
            "style": {"領頭": "A", "前列": "B", "居中": "D", "後追": "E"},
        }
        dists, styles = skill_planner.extract_good_aptitudes(state_apt)
        self.assertEqual(dists, {"middle", "long"})
        self.assertEqual(styles, {"leader"})  # 仅 S/A 视为适配，B 不入选

    def test_tp_drink_cn_huoli_and_unknown_continue_label(self) -> None:
        self.assertIsNotNone(lr.RE_TP_DRINK_30.search("活力饮料30"))
        self.assertIsNotNone(lr.RE_TP_DRINK_30.search("精力饮料（30）"))
        self.assertIn("继续", lr.UNKNOWN_POPUP_DISMISS_LABELS)
        self.assertIn("繼續", lr.UNKNOWN_POPUP_DISMISS_LABELS)

    def test_outing_cn_chooser_substring(self) -> None:
        fake_rows = [
            {"text": "外出", "x": 300, "y": 220, "w": 80, "h": 40},
            {"text": "事件进度", "x": 450, "y": 380, "w": 120, "h": 30},
            {"text": "都留岐凉花(SSR)", "x": 180, "y": 400, "w": 160, "h": 36},
            {"text": "取消", "x": 300, "y": 900, "w": 120, "h": 40},
        ]
        with mock.patch.object(outing, "_ocr_rows", return_value=fake_rows), \
             mock.patch.object(outing, "read_arrows", return_value={"completed": 2, "detail": []}):
            info = outing.read_chooser("dummy.png", ("都留岐涼花", "都留岐凉花", "凉花"))
        self.assertTrue(info["ok"])
        self.assertEqual(info["completed"], 2)

    def test_career_settle_exits_skill_page(self) -> None:
        with mock.patch.object(career_settle, "_lobby_score", return_value=0.1), \
             mock.patch.object(career_settle, "_ocr_lines", return_value=[_FakeLine("技能获取", 120, 60)]):
            res = career_settle.classify_settle_page("dummy.png")
        self.assertEqual(res["page"], "settle_exit_skill_page")
        self.assertEqual(res["tap"], (85, 1225))

    def test_auto_loop_one_turn_career_end_early_exit(self) -> None:
        fake_adb = mock.MagicMock()
        with mock.patch.object(auto_loop, "shot", return_value=Path("dummy.png")), \
             mock.patch.object(auto_loop.frame_store, "copy_frame"), \
             mock.patch.object(auto_loop.screen, "career_end_confirm", return_value=True), \
             mock.patch.object(auto_loop, "load_strategy_config", return_value={}):
            status, extra = auto_loop.one_turn(fake_adb, "py", {"turn": 77}, 0, 78, None)
        self.assertEqual(status, "ok")
        self.assertTrue(extra.get("career_finished"))

    def test_dismiss_race_recommend_coords_and_race_list_recovery(self) -> None:
        fake_adb = mock.MagicMock()
        with mock.patch.object(do_race, "green", return_value=(363, 1187)):
            do_race.dismiss_race_recommend(fake_adb, Path("dummy.png"))
        taps = [c.args[:2] for c in fake_adb.tap.call_args_list]
        self.assertEqual(taps, [(360, 820), (258, 1040), (363, 1187)])

        # clear_blockers 停在「赛事一览」时应点左下角返回退回主页
        fake_adb2 = mock.MagicMock()
        fake_sc = mock.MagicMock()
        fake_sc.handle_blocker.return_value = (False, "", None)
        fake_sc.opening_popup_tap.return_value = None
        fake_sc.is_non_training_page.return_value = False
        fake_sc.training_tile_evidence = None
        at_home_seq = [False, False, False, False, False, True, True, True, True, True]
        with mock.patch.object(auto_loop, "shot", return_value=Path("dummy.png")), \
             mock.patch.object(auto_loop.inherit, "is_scene", return_value=False), \
             mock.patch.object(auto_loop, "fan_deadline_reminder_popup", return_value=None), \
             mock.patch.object(auto_loop, "goal_achieved", return_value=False), \
             mock.patch.object(auto_loop, "goal_list_page", return_value=False), \
             mock.patch.object(auto_loop, "skill_screen", return_value=False), \
             mock.patch.object(auto_loop.screen, "training_screen_evidence", return_value={"is_training": False}), \
             mock.patch.object(auto_loop.screen, "at_home", side_effect=at_home_seq), \
             mock.patch.object(auto_loop.screen, "race_day", return_value=False), \
             mock.patch.object(auto_loop.screen, "career_end_confirm", return_value=False), \
             mock.patch.object(do_race, "is_race_recommend", return_value=False), \
             mock.patch.object(do_race, "is_race_list_page", return_value=True):
            ok, _, _, _ = auto_loop.clear_blockers(fake_adb2, "py", allow_race=False, scenario=fake_sc)
        self.assertTrue(ok)
        self.assertIn((78, 1232), [c.args[:2] for c in fake_adb2.tap.call_args_list])

    def test_career_start_reads_cn_top_bar_y0(self) -> None:
        seen_rois: list[tuple[int, int, int, int]] = []

        def _fake_ocr(shot, roi, scale=2):
            seen_rois.append(roi)
            return "赛事一览" if roi[1] == 0 else ""

        with mock.patch.object(career_start.screen, "at_home", return_value=False), \
             mock.patch.object(career_start, "_detect_tp_popup", return_value=None), \
             mock.patch.object(career_start, "_green_ratio", return_value=0.0), \
             mock.patch.object(career_start, "_ocr_text", side_effect=_fake_ocr):
            info = career_start.classify_start_page("dummy.png")
        self.assertEqual(info["page"], "in_career_race_ui")
        self.assertIn((0, 0, 720, 265), seen_rois)

    def test_uaf_landscape_skip_confirm_and_portrait_skip_live(self) -> None:
        from tools import do_uaf

        # 构造 1280x720 横屏图，在 (660..940, 520..590) 放绿色确认按钮
        rgb = np.full((720, 1280, 3), 240, dtype=np.uint8)
        rgb[520:590, 660:940] = (90, 200, 30)
        pt = do_uaf._find_landscape_green_confirm(rgb)
        self.assertIsNotNone(pt)
        self.assertTrue(750 <= pt[0] <= 850 and 530 <= pt[1] <= 580)

        with mock.patch("app.core.ocr.ocr_region", return_value=[_FakeLine("跳过演出", 190, 1120)]):
            skip_pt = do_uaf._find_portrait_skip_live_button(Path("dummy.png"))
        self.assertEqual(skip_pt, (190, 1120))

    def test_skill_pt_orange_mask_fallback(self) -> None:
        from app.core import skill_buyer

        # 构造含橙色像素的 720x1280 图，当 _ocr_text_box 返回空时应触发 orange-mask 补救
        bgr = np.full((1280, 720, 3), 240, dtype=np.uint8)
        bgr[405:440, 560:640] = (20, 120, 240)  # BGR 橙色
        with mock.patch.object(skill_buyer, "_ocr_text_box", return_value=""), \
             mock.patch.object(skill_buyer.frame_store, "read_bgr", return_value=bgr), \
             mock.patch.object(skill_buyer, "_ocr_bgr_padded", return_value="919") as m_pad:
            pt = skill_buyer.read_skill_pt(Path("dummy.png"))
        self.assertEqual(pt, 919)
        self.assertTrue(m_pad.called)


if __name__ == "__main__":
    unittest.main()
