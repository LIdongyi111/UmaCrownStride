"""国服 U.A.F. 适配与双服模板共存的离线单元测试。"""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from app.core import aptitude, cards, career_start, screen, vision
from app.scenarios.uaf import vision as uaf_vision

ROOT = Path(__file__).resolve().parents[1]
CN_TPL_DIR = ROOT / "data" / "templates_cn"
FIXTURES = ROOT / "tests" / "fixtures"


class TestCnUafAdaptation(unittest.TestCase):
    def test_cn_templates_directory_and_dual_loading(self) -> None:
        expected = [
            "lobby_career_btn.png",
            "scenario_uaf_banner.png",
            "consultable_popup.png",
            "class_panel.png",
            "home_train_btn.png",
            "tile_row.png",
            "uaf_stage_btn.png",
            "uaf_opening_btn.png",
            "career_end_confirm.png",
        ]
        for fname in expected:
            self.assertTrue((CN_TPL_DIR / fname).is_file(), f"缺少国服模板: {fname}")

        paths = vision.template_paths("home_train_btn")
        self.assertGreaterEqual(len(paths), 2)
        self.assertTrue(any(p.parent == CN_TPL_DIR for p in paths))
        self.assertTrue(any(p.parent == vision.TEMPLATE_DIR for p in paths))

    def test_aptitude_bank_contains_d_glyph(self) -> None:
        payload = json.loads(aptitude.BANK.read_text(encoding="utf-8"))
        self.assertIn("D", payload["letters"])
        entries = payload["letters"]["D"]
        self.assertGreaterEqual(len(entries), 1)
        grid = entries[0]["box_24x32"]
        self.assertEqual(len(grid), 32)
        self.assertTrue(all(len(row) == 24 for row in grid))

    def test_cn_level_regexes(self) -> None:
        # 支援卡国服等级正则
        for sample, want in [
            ("Lv50", "50"),
            ("等级50", "50"),
            ("等缎50", "50"),
            ("以等级45", "45"),
            ("专00铲等级50", "50"),
        ]:
            m = cards._RE_LV.search(sample)
            self.assertIsNotNone(m, sample)
            self.assertEqual(m.group(1), want)

        # UAF 15 项竞技等级国服正则
        for sample, want in [
            ("Lv1", ["1"]),
            ("等级12", ["12"]),
            ("等级15等级19等级25", ["15", "19", "25"]),
            ("等缎7", ["7"]),
        ]:
            got = [m.group(1) for m in uaf_vision._RE_LV.finditer(sample)]
            self.assertEqual(got, want)

    def test_find_confirm_tile_center_guard(self) -> None:
        # 训练 5 格中心附近返回 True，主界面「外出」按钮 x=277 返回 False
        for cx in screen.TILE_CENTERS:
            self.assertTrue(screen._near_tile_center(cx))
        self.assertFalse(screen._near_tile_center(277))
        self.assertFalse(screen._near_tile_center(360 - 60))

    def test_outing_available_tw_fixtures_preserved(self) -> None:
        for fn in ("home_now.png", "loop_after2.png", "pre_consult.png", "home_after_conf_2.png"):
            p = FIXTURES / fn
            if p.is_file():
                self.assertTrue(screen.outing_available(p), f"台服友人已解锁图误报 False: {fn}")
        lobby = FIXTURES / "start_01_lobby.png"
        if lobby.is_file():
            self.assertFalse(screen.outing_available(lobby), "大厅页不应误报友人外出已解锁")

    def test_career_start_mode_select_classification(self) -> None:
        dummy_shot = FIXTURES / "start_02_scenario.png"
        if not dummy_shot.is_file():
            self.skipTest("缺少 start_02_scenario.png 夹具")
        fake_lines = [type("L", (), {"text": "选择养成模式", "x": 260, "y": 60, "w": 200, "h": 30})()]
        with (
            patch.object(career_start.vision, "match_score", return_value=0.1),
            patch.object(career_start.ocr, "ocr_region", return_value=fake_lines),
        ):
            page = career_start.classify_start_page(dummy_shot)
            self.assertEqual(page["page"], "mode_select")

    def test_friend_borrow_rejects_3lb_lv45_and_accepts_lv50(self) -> None:
        import numpy as np

        dummy_img = np.zeros((1280, 720, 3), dtype=np.uint8)
        line_45 = [type("L", (), {"text": "都留岐凉花 等级45", "cy": 300})()]
        line_50 = [type("L", (), {"text": "都留岐凉花 等级50", "cy": 300})()]

        ok_45, det_45 = career_start._check_card_max_lb50(
            dummy_img, "dummy.png", (30, 220, 150, 380), row_ocr_lines=line_45
        )
        self.assertFalse(ok_45)
        self.assertEqual(det_45["level"], 45)

        ok_50, det_50 = career_start._check_card_max_lb50(
            dummy_img, "dummy.png", (30, 220, 150, 380), row_ocr_lines=line_50
        )
        self.assertTrue(ok_50)
        self.assertEqual(det_50["level"], 50)

    def test_check_deck_borrow_slot_rejects_non_lv50(self) -> None:
        import numpy as np

        dummy_img = np.zeros((1280, 720, 3), dtype=np.uint8)
        with (
            patch.object(career_start, "_imread_bgr", return_value=dummy_img),
            patch.object(
                career_start,
                "match_card_in_crop",
                return_value={"matched_target": True, "card_id": "30188", "score": 0.9, "target_score": 0.9},
            ),
            patch.object(
                career_start,
                "_check_card_max_lb50",
                return_value=(False, {"level": 45, "lb_diamonds": 3, "reason": "level_45_not_50"}),
            ),
        ):
            res = career_start.check_deck_borrow_slot("dummy.png", "30188")
            self.assertFalse(res["matched_target"])
            self.assertFalse(res["max_lb50"])

    def test_process_manager_pause_resume_and_auto_start(self) -> None:
        import tempfile
        from app.desktop_api.config_store import ConfigStore
        from app.desktop_api.process_manager import EventBus, ProcessManager

        class _FakeProc:
            def poll(self):
                return None

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "runtime" / "umaai_bin").mkdir(parents=True, exist_ok=True)
            pm = ProcessManager(root, ConfigStore(root), EventBus())
            pm._procs["career"] = _FakeProc()  # type: ignore[assignment]
            pm._states["career"]["status"] = "running"

            st_p = pm.pause_career()
            self.assertEqual(st_p["status"], "paused")
            self.assertTrue(pm.pause_flag.exists())

            st_r = pm.resume_career()
            self.assertEqual(st_r["status"], "running")
            self.assertFalse(pm.pause_flag.exists())

            # 停止态点续跑时，必须保留 auto_start=True 走全场景智能识别
            pm._procs["career"] = None
            pm._states["career"]["status"] = "alert_stopped"
            pm._states["career"]["last_params"] = {"scenario": "uaf", "max_turns": 78, "deck": 1, "auto_start": False}
            with patch.object(pm, "start_career", side_effect=lambda params: params) as m_start:
                called = pm.resume_career()
                self.assertTrue(called["auto_start"])
                m_start.assert_called_once()

    def test_friend_stage_is_strictly_monotonic(self) -> None:
        import tempfile
        from app.core import friend

        with tempfile.TemporaryDirectory() as td:
            old_ledger = friend.LEDGER
            try:
                friend.LEDGER = Path(td) / "friend_card.json"
                self.assertEqual(friend.reset_new_career(True, person_index=5), friend.STAGE_BEFORE_FIRST_CLICK)
                self.assertEqual(friend.mark_trained_with_friend(), friend.STAGE_BEFORE_UNLOCK)
                # 已经在阶段 3，尝试回退到 2 必须被拒绝
                self.assertEqual(friend.advance_stage(friend.STAGE_BEFORE_FIRST_CLICK), friend.STAGE_BEFORE_UNLOCK)
                # 升到阶段 4
                self.assertEqual(friend.mark_outing_unlocked(), friend.STAGE_AFTER_UNLOCK)
                # 已经在阶段 4，调用 mark_trained_with_friend / mark_not_unlocked / advance_stage(3) 均不可降级
                self.assertEqual(friend.mark_trained_with_friend(), friend.STAGE_AFTER_UNLOCK)
                self.assertEqual(friend.mark_not_unlocked(), friend.STAGE_AFTER_UNLOCK)
                self.assertEqual(friend.advance_stage(friend.STAGE_BEFORE_UNLOCK), friend.STAGE_AFTER_UNLOCK)
            finally:
                friend.LEDGER = old_ledger

    def test_probe_friend_progress_reads_used_and_cancels(self) -> None:
        import json
        import tempfile
        from app.core import friend
        from tools import do_outing

        class _FakeAdb:
            def __init__(self) -> None:
                self.taps: list[tuple[int, int]] = []

            def screenshot(self, path) -> None:
                pass

            def tap(self, x: int, y: int, settle: float = 0.0) -> None:
                self.taps.append((x, y))

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            st_path = tdp / "state.json"
            st_path.write_text(json.dumps({"cardId": [301474, 301884], "persons": [], "lianghua_outgoingUsed": 0}), encoding="utf-8")
            old_state_o, old_state_f, old_ledger = do_outing.STATE, friend.STATE, friend.LEDGER
            try:
                do_outing.STATE = st_path
                friend.STATE = st_path
                friend.LEDGER = tdp / "friend_card.json"
                friend.reset_new_career(True, person_index=1)
                adb = _FakeAdb()
                with (
                    patch.object(do_outing.screen, "at_home", return_value=True),
                    patch.object(do_outing.screen, "race_day", return_value=False),
                    patch.object(do_outing.screen, "career_end_confirm", return_value=False),
                    patch.object(do_outing.screen, "outing_available", return_value=True),
                    patch.object(
                        do_outing,
                        "read_chooser",
                        return_value=(tdp / "c.png", {"ok": True, "completed": 3, "cancel": (360, 1140)}),
                    ),
                ):
                    res = do_outing.probe_friend_progress(adb)
                self.assertTrue(res["checked"])
                self.assertTrue(res["unlocked"])
                self.assertEqual(res["completed"], 3)
                # 必须点外出 + 点取消，绝不点选友人确认
                self.assertEqual(adb.taps, [do_outing.OUTING_BTN, (360, 1140)])
                saved = json.loads(st_path.read_text(encoding="utf-8"))
                self.assertEqual(saved["lianghua_outgoingUsed"], 3)
                self.assertEqual(saved["lianghua_outgoingStage"], 2)
                self.assertEqual(friend.load()["stage"], friend.STAGE_AFTER_UNLOCK)
            finally:
                do_outing.STATE, friend.STATE, friend.LEDGER = old_state_o, old_state_f, old_ledger

    def test_uaf_infer_turn_pre_debut_remaining_and_post_debut_date(self) -> None:
        from app.scenarios import get_scenario
        from app.core import ocr as core_ocr

        sc = get_scenario("uaf")
        # 1) 出道赛前：用左上角「还剩 N 回合」算 11 - N（无视 UAF 倒计时）
        fake_pre = [type("L", (), {"text": "初级出道前"})()]
        with (
            patch("app.scenarios.uaf.turn.uaf_remaining", return_value=None),
            patch.object(core_ocr, "ocr_region", return_value=fake_pre),
        ):
            t0, _ = sc.infer_turn("dummy.png", rem=11, prev_turn=0, state={})
            t9, _ = sc.infer_turn("dummy.png", rem=2, prev_turn=8, state={})
            self.assertEqual(t0, 0)
            self.assertEqual(t9, 9)

        # 2) 出道赛后：直接看顶部日期（初级12月下半月 → 23，无视旧 prev_turn=11）
        fake_post = [type("L", (), {"text": "初级12月下半月"})()]
        with (
            patch("app.scenarios.uaf.turn.uaf_remaining", return_value=None),
            patch.object(core_ocr, "ocr_region", return_value=fake_post),
        ):
            t23, _ = sc.infer_turn("dummy.png", rem=2, prev_turn=11, state={})
            self.assertEqual(t23, 23)


if __name__ == "__main__":
    unittest.main()
