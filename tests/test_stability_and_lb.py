"""稳定性与突破数回归测试：等级→突破数换算、新局彻底清零、友人动态定位与纠偏、2字裁切事件匹配。"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.core import cards, events, friend
from app.scenarios.uaf import consult as uaf_consult
from app.scenarios.uaf.scenario import UafScenario


class TestLevelToLimitBreak(unittest.TestCase):
    def test_ssr_sr_r_level_boundaries(self) -> None:
        # SSR (rarity=3): 30/35/40/45/50
        self.assertEqual(cards.level_to_limit_break(1, rarity=3), 0)
        self.assertEqual(cards.level_to_limit_break(30, rarity=3), 0)
        self.assertEqual(cards.level_to_limit_break(31, rarity=3), 1)
        self.assertEqual(cards.level_to_limit_break(35, rarity=3), 1)
        self.assertEqual(cards.level_to_limit_break(36, rarity=3), 2)
        self.assertEqual(cards.level_to_limit_break(40, rarity=3), 2)
        self.assertEqual(cards.level_to_limit_break(41, rarity=3), 3)
        self.assertEqual(cards.level_to_limit_break(45, rarity=3), 3)
        self.assertEqual(cards.level_to_limit_break(46, rarity=3), 4)
        self.assertEqual(cards.level_to_limit_break(50, rarity=3), 4)

        # SR (rarity=2): 25/30/35/40/45
        self.assertEqual(cards.level_to_limit_break(25, rarity=2), 0)
        self.assertEqual(cards.level_to_limit_break(28, rarity=2), 1)
        self.assertEqual(cards.level_to_limit_break(35, rarity=2), 2)
        self.assertEqual(cards.level_to_limit_break(40, rarity=2), 3)
        self.assertEqual(cards.level_to_limit_break(45, rarity=2), 4)

        # R (rarity=1): 20/25/30/35/40
        self.assertEqual(cards.level_to_limit_break(20, rarity=1), 0)
        self.assertEqual(cards.level_to_limit_break(25, rarity=1), 1)
        self.assertEqual(cards.level_to_limit_break(30, rarity=1), 2)
        self.assertEqual(cards.level_to_limit_break(35, rarity=1), 3)
        self.assertEqual(cards.level_to_limit_break(40, rarity=1), 4)

        # 缺失等级兜底满破；按 card_id 推稀有度
        self.assertEqual(cards.level_to_limit_break(None, card_id=30188), 4)
        self.assertEqual(cards.level_to_limit_break(35, card_id=20001), 2)


class TestFriendDynamicAndNewCareerReset(unittest.TestCase):
    def test_reset_new_career_clears_previous_unlock_and_supports_any_slot_and_lb(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ledger = root / "friend_card.json"
            legacy = root / "friend.json"
            state_p = root / "state.json"
            # 模拟上一局遗留：stage=4, trained_with_friend=True + 旧 friend.json
            ledger.write_text(json.dumps({"stage": 4, "trained_with_friend": True, "person_index": 1}), encoding="utf-8")
            legacy.write_text(json.dumps({"stage": 4}), encoding="utf-8")

            with mock.patch.object(friend, "LEDGER", ledger), \
                 mock.patch.object(friend, "LEGACY_LEDGER", legacy), \
                 mock.patch.object(friend, "STATE", state_p):
                # 新局：把 2 破友人卡 (301882) 放在第 6 格（下标 5）
                st_stage = friend.reset_new_career(True, person_index=5)
                self.assertEqual(st_stage, friend.STAGE_BEFORE_FIRST_CLICK)
                self.assertFalse(legacy.exists())
                self.assertFalse(friend.load()["trained_with_friend"])

                state = {
                    "cardId": [301874, 301734, 301784, 301614, 301574, 301882],
                    "persons": [{"cardID": cid, "friendOrGroupCardStage": 0} for cid in [301874, 301734, 301784, 301614, 301574, 301882]],
                }
                self.assertEqual(friend.get_person_index(state), 5)
                friend.apply_to_dict(state)
                self.assertEqual(state["lianghua_personId"], 5)
                self.assertEqual(state["lianghua_outgoingStage"], 0)
                self.assertEqual(state["persons"][5]["friendOrGroupCardStage"], friend.STAGE_BEFORE_FIRST_CLICK)
                self.assertEqual(state["persons"][1]["friendOrGroupCardStage"], 0)

                # 若误升到 stage=4，实测普通外出弹窗可自动纠偏降回未解锁
                # 友人阶段铁律：只增不减，mark_not_unlocked() 绝不把阶段 4 往回降级
                friend.save({"stage": friend.STAGE_AFTER_UNLOCK, "trained_with_friend": True, "person_index": 5})
                kept = friend.mark_not_unlocked()
                self.assertEqual(kept, friend.STAGE_AFTER_UNLOCK)

                # 没带友人卡时 lianghua_type 清零
                friend.reset_new_career(False, person_index=None)
                state_no_friend = {"cardId": [301874, 301734], "persons": [{"cardID": 301874}, {"cardID": 301734}]}
                friend.apply_to_dict(state_no_friend)
                self.assertEqual(state_no_friend["lianghua_type"], 0)
                self.assertEqual(state_no_friend["lianghua_outgoingStage"], 0)

    def test_uaf_reset_new_career_state_clears_stale_fields(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cpath = Path(td) / "consult.json"
            cpath.write_text(json.dumps({"used": 3, "label": "old"}), encoding="utf-8")
            with mock.patch.object(uaf_consult, "LEDGER", cpath):
                sc = UafScenario()
                st = {
                    "uaf_phase": "URA",
                    "uaf_winCounts": [15, 15, 15],
                    "uaf_trainingLevel": [99] * 15,
                    "uaf_buffActivated": [1, 1, 1],
                    "uaf_buffNum": [2, 2, 2],
                    "uaf_xiangtanRemain": 0,
                    "uafRemain": 1,
                    "lianghua_outgoingUsed": 5,
                    "lianghua_outgoingStage": 2,
                }
                sc.reset_new_career_state(st)
                self.assertEqual(st["uaf_trainingLevel"], [1] * 15)
                self.assertEqual(st["uaf_buffActivated"], [0, 0, 0])
                self.assertEqual(st["uaf_xiangtanRemain"], 3)
                self.assertEqual(st["uafRemain"], 23)
                self.assertEqual(st["lianghua_outgoingUsed"], 0)
                self.assertEqual(st["lianghua_outgoingStage"], 0)
                self.assertEqual(uaf_consult.remaining(), 3)


class TestTwoCharLeadingClipEventMatch(unittest.TestCase):
    def test_leading_two_char_clip_matches_fixed_choice(self) -> None:
        fake_obs = {
            "is_event": True,
            "title": "外的自主訓練",
            "options": [{"index": 1, "text": "a", "center": (360, 600)}, {"index": 2, "text": "b", "center": (360, 720)}],
        }
        hit = events.resolve_fixed_choice(
            fake_obs,
            {"30161": {"意外的自主訓練": 2}},
            deck_card_ids=["301614"],
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["pick"], 2)


if __name__ == "__main__":
    unittest.main()
