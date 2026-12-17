"""数值读取 / 激化胶囊 / 羁绊分档 / 商量圆按钮 / 角色头像与星级回归测试。"""

from __future__ import annotations

import importlib.util
import sys
import unittest

import cv2
import numpy as np

from app.core import aptitude, bond, heads_geometry, racelist, stats, uaf, uma_avatar
from app.core.ocr import numbers_in
from tests import FIXTURES, ROOT


def _load_tool(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _rgb(path) -> np.ndarray:
    bgr = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
    assert bgr is not None, f"cannot read {path}"
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


class TestVisionReaders(unittest.TestCase):
    def test_skill_pt_buff_and_five_stats_readers(self) -> None:
        pt_frame = FIXTURES / "place_pt.png"
        old = numbers_in(pt_frame, (600, 840, 700, 900), scale=2)
        new = numbers_in(pt_frame, (590, 835, 710, 905), scale=2)
        self.assertTrue(new)
        self.assertTrue(not old or new[0] == old[0] or new[0] >= old[0] * 5)

        buffs = uaf.read_buffs(FIXTURES / "place_buff.png")
        active = [c for c in ("blue", "red", "yellow") if buffs.get(c, {}).get("active")]
        self.assertEqual(set(active), {"blue", "yellow"})
        self.assertEqual(buffs["blue"]["num"], 1)
        self.assertEqual(buffs["yellow"]["num"], 2)

        five = stats.read_five_stats(FIXTURES / "exec_before.png")
        self.assertTrue(five["ok"])
        self.assertEqual(len(five["values"]), 5)
        self.assertTrue(all(0 < v <= 1999 for v in five["values"]))

    def test_buff_digits_user_samples(self) -> None:
        for fn, want in (("sample_pill2.png", 2), ("sample_pill1.png", 1)):
            with self.subTest(sample=fn):
                num, _ = uaf._pill_digit(_rgb(FIXTURES / fn))
                self.assertEqual(num, want)

    def test_bond_measurement_and_75_80_cap(self) -> None:
        rp = _load_tool("test_rp_bond", "tools/read_placement.py")
        rp.DECK_JSON = FIXTURES / "deck.json"
        c2p = rp.deck_chara_map()
        c2t = rp.deck_chara_type()
        cands = [str(c) for c in c2p]

        seen = 0
        for name in ("tile0.png", "tile1.png", "tile2.png", "tile3.png", "tile4.png",
                     "cap1.png", "cap2.png", "lag_probe.png", "pre_read.png", "cap_probe0.png"):
            p = FIXTURES / name
            img = _rgb(p)
            for r in heads_geometry.read_heads(str(p), candidates=cands, types=c2t):
                if not r.get("ok"):
                    continue
                seen += 1
                m = bond.measure(img, r["y"])
                self.assertGreaterEqual(m["friendship"], 0)
                self.assertLessEqual(m["friendship"], 100)
                if m.get("why") == "max":
                    self.assertEqual(m["friendship"], 100)
                elif m.get("ratio") is not None and m["ratio"] >= 0.75 and m.get("color") != "yellow":
                    self.assertLessEqual(m["friendship"], 79)
        self.assertGreater(seen, 0)

    def test_consult_btn_y_finds_enabled_discs(self) -> None:
        dc = _load_tool("test_dc_btny", "tools/do_consult.py")
        shot = FIXTURES / "consult_dialog.png"

        dc.BTN_Y = (930, 1015)
        old_discs = dc.find_color_discs(shot)
        old_reds = [d for d in old_discs if d["color"] == "red"]
        self.assertEqual(old_reds, [])  # 旧窗口把 cy=1025 的红按钮切掉

        dc.BTN_Y = (960, 1040)
        new_discs = dc.find_color_discs(shot)
        got = {(d["col"], d["color"]) for d in new_discs}
        self.assertEqual(got, {(0, "red"), (0, "yellow"), (2, "blue"), (2, "red")})

    def test_uma_avatar_and_stars(self) -> None:
        for fn in ("aptitude_panel.png", "uma_panel_106803.png"):
            with self.subTest(pos=fn):
                r = uma_avatar.read_avatar(FIXTURES / fn)
                self.assertTrue(r["ok"])
                self.assertEqual(r["uma_id"], "106803")

        for fn in ("career_home.png", "deck.png"):
            with self.subTest(neg=fn):
                r = uma_avatar.read_avatar(FIXTURES / fn)
                self.assertFalse(r["ok"])

        panel = FIXTURES / "uma_panel_106803.png"
        star_cases = [
            (None, 4),
            ((60, 252, 155, 283), 3),
            ((60, 252, 133, 283), 2),
            ((60, 252, 108, 283), 1),
        ]
        for roi, want in star_cases:
            with self.subTest(stars=want):
                r = uma_avatar.read_stars(panel, roi)
                self.assertTrue(r["ok"])
                self.assertEqual(r["stars"], want)

    def test_aptitude_read_and_sand_g_glyph(self) -> None:
        r = aptitude.read(FIXTURES / "aptitude_panel.png")
        self.assertTrue(r["ok"])
        self.assertEqual(r["surface"], {"草地": "A", "沙地": "F"})
        self.assertEqual(r["distance"]["長距離"], "A")
        bank = aptitude._bank_data()
        self.assertGreaterEqual(bank["labels"].count("G"), 2)

    def test_racelist_g1_g2_g3_hue_classification(self) -> None:
        self.assertEqual(racelist._hue_class(106.0), "G1")
        r22 = racelist.read(FIXTURES / "t022_race_2_list.png")
        self.assertTrue(r22["ok"])
        self.assertTrue(all(c["grade"] == "G1" and c["distance_m"] == 1600 and c["surface"] == "草地"
                            for c in r22["cards"]))
        r48 = racelist.read(FIXTURES / "t048_race_2_list.png")
        self.assertTrue(r48["ok"])
        self.assertEqual([(c["grade"], c["distance_m"]) for c in r48["cards"]],
                         [("G2", 2400), ("G3", 1600)])

    def test_five_stats_no_trailing_digit_clip_or_over_expand(self) -> None:
        r49 = stats.read_five_stats(FIXTURES / "t049_exec_before.png")
        self.assertTrue(r49["ok"])
        self.assertEqual(r49["values"], [973, 596, 854, 1123, 489])

        r54 = stats.read_five_stats(FIXTURES / "t054_exec_before.png")
        self.assertTrue(r54["ok"])
        self.assertEqual(r54["fields"]["power"], 998)

        r64 = stats.read_five_stats(FIXTURES / "t064_exec_before.png")
        self.assertTrue(r64["ok"])
        self.assertEqual(r64["values"], [1240, 883, 1149, 1272, 962])

    def test_consult_badge_normal_and_summer_camp(self) -> None:
        r1 = uaf.read_consult_times(FIXTURES / "t001_consult_before.png")
        self.assertTrue(r1["ok"])
        self.assertEqual(r1["value"], 3)

        r38 = uaf.read_consult_times(FIXTURES / "t038_consult_before.png")
        self.assertTrue(r38["ok"])
        self.assertEqual(r38["value"], 2)
        self.assertLess(r38["rect"][0], 430)

    def test_buffs_row_anchors_and_pill_digit_regressions(self) -> None:
        b29 = uaf.read_buffs(FIXTURES / "t029_place_buff.png")
        self.assertEqual((b29["blue"]["active"], b29["blue"]["num"]), (True, 2))
        self.assertEqual((b29["red"]["active"], b29["red"]["num"]), (True, 1))
        self.assertEqual((b29["yellow"]["active"], b29["yellow"]["num"]), (True, 2))

        b58 = uaf.read_buffs(FIXTURES / "t058_place_buff.png")
        self.assertEqual((b58["blue"]["active"], b58["blue"]["num"]), (True, 1))
        self.assertEqual((b58["red"]["active"], b58["red"]["num"]), (True, 2))
        self.assertFalse(b58["yellow"]["active"])

        for fn in ("t064_exec_before.png", "t076_exec_before.png"):
            with self.subTest(frame=fn):
                b = uaf.read_buffs(FIXTURES / fn)
                self.assertEqual((b["yellow"]["active"], b["yellow"]["num"]), (True, 2))

    def test_five_stats_wisdom_binary_ocr_regressions(self) -> None:
        r61 = stats.read_five_stats(FIXTURES / "nc4_t061_exec_before.png")
        self.assertTrue(r61["ok"])
        self.assertEqual(r61["values"], [1316, 873, 1058, 1203, 861])

        r68 = stats.read_five_stats(FIXTURES / "nc4_t068_exec_before.png")
        self.assertTrue(r68["ok"])
        self.assertEqual(r68["values"], [1420, 951, 1139, 1363, 968])

    def test_read_levels_merged_lv100_and_orange_glyph_fallback(self) -> None:
        lv7 = uaf.read_levels(FIXTURES / "nc4_t007_uaf_levels.png")
        self.assertTrue(all(lv7[c]["ok"] for c in uaf.COLORS))
        self.assertEqual(lv7["blue"]["levels"], [9, 11, 10, 9, 9])
        self.assertEqual(lv7["red"]["levels"], [5, 20, 7, 4, 15])
        self.assertEqual(lv7["yellow"]["levels"], [4, 6, 1, 7, 1])

        lv76 = uaf.read_levels(FIXTURES / "nc4_t076_uaf_levels.png")
        self.assertTrue(all(lv76[c]["ok"] for c in uaf.COLORS))
        self.assertEqual(lv76["blue"]["levels"], [100, 87, 74, 98, 83])
        self.assertEqual(lv76["red"]["levels"], [66, 62, 49, 85, 67])
        self.assertEqual(lv76["yellow"]["levels"], [100, 93, 93, 100, 100])


if __name__ == "__main__":
    unittest.main()
