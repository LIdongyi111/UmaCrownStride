"""persist_next_turn / persist_readbacks / run_consult_pairs 单元测试。"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core import consult, events, inherit, racing, screen, stats, tool_runner, uaf, umaai
from app.scenarios.uaf import consult as uaf_consult, turn as uaf_turn, vision as uaf_vision
from tests import FIXTURES, ROOT


def _load_module(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class TestFixesAndPersistence(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.loop = _load_module("test_loop_mod", "tools/auto_loop.py")
        cls.et = _load_module("test_et_mod", "tools/execute_turn.py")
        cls.outing = _load_module("test_outing_mod", "tools/do_outing.py")
        cls.uaf_tool = _load_module("test_uaf_mod", "tools/do_uaf.py")
        cls.race_tool = _load_module("test_race_mod", "tools/do_race.py")

    def test_persist_next_turn_preserves_new_disk_data(self) -> None:
        with tempfile.TemporaryDirectory(prefix="persist_") as tmp:
            sf = Path(tmp) / "state.json"
            sf.write_text(
                json.dumps(
                    {
                        "turn": 30,
                        "skillPt": 875,
                        "fiveStatus": [516, 312, 394, 488, 361],
                        "uaf_trainingLevel": [27, 20, 30, 34, 28, 15, 6, 11, 23, 20, 48, 48, 29, 38, 28],
                        "personDistribution": [[0], [3, 4, 5], [], [1, 2], []],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            stale = {
                "turn": 30,
                "skillPt": 847,
                "fiveStatus": [460, 266, 328, 400, 347],
                "personDistribution": [[7, 2], [4], [5], [1, 0], [6, 3]],
            }
            self.loop.persist_next_turn(32, stale, state_file=sf)
            after = json.loads(sf.read_text(encoding="utf-8"))
            self.assertEqual(after["turn"], 32)
            self.assertEqual(after["skillPt"], 875)
            self.assertEqual(after["fiveStatus"], [516, 312, 394, 488, 361])
            self.assertEqual(after["personDistribution"], [[0], [3, 4, 5], [], [1, 2], []])

            missing = Path(tmp) / "nope.json"
            out = self.loop.persist_next_turn(33, stale, state_file=missing)
            self.assertEqual(out["turn"], 33)
            self.assertEqual(json.loads(missing.read_text(encoding="utf-8"))["turn"], 33)

    def test_persist_readbacks_and_no_thisturn_rewrite(self) -> None:
        base = {
            "turn": 49,
            "fiveStatus": [1, 2, 3, 4, 5],
            "vital": 31,
            "uaf_trainingColor": [1, 3, 1, 3, 3],
            "uaf_trainingLevel": [57, 43, 49, 64, 60, 54, 45, 35, 46, 56, 50, 61, 31, 45, 42],
            "personDistribution": [[7, 2, 4, 5], [6, 0, 3], [-1], [-1], [1]],
            "skillPt": 1715,
            "uaf_xiangtanRemain": 3,
            "uaf_winHistory": [True] * 75,
        }
        with tempfile.TemporaryDirectory(prefix="umauto_persist_") as tmp:
            state_file = Path(tmp) / "state.json"
            fake_turn = Path(tmp) / "thisTurn.json"
            state_file.write_text(json.dumps(base, ensure_ascii=False), encoding="utf-8")

            self.et.persist_readbacks(
                {"fiveStatus": [867, 582, 580, 853, 610], "vital": 75},
                state_file,
            )
            after = json.loads(state_file.read_text(encoding="utf-8"))
            self.assertEqual(after["fiveStatus"], [867, 582, 580, 853, 610])
            self.assertEqual(after["vital"], 75)
            self.assertEqual(after["personDistribution"], base["personDistribution"])
            self.assertEqual(after["skillPt"], 1715)
            self.assertEqual(after["uaf_xiangtanRemain"], 3)

            old_turn_state = umaai.STATE
            umaai.STATE = fake_turn
            try:
                self.loop.persist_next_turn(50, base, state_file)
            finally:
                umaai.STATE = old_turn_state

            after2 = json.loads(state_file.read_text(encoding="utf-8"))
            self.assertEqual(after2["turn"], 50)
            self.assertEqual(after2["skillPt"], 1715)
            self.assertFalse(fake_turn.exists())

    def test_run_consult_pairs_uses_tool_runner_and_ledger_guard(self) -> None:
        cn = {"blue": "蓝", "red": "红", "yellow": "黄"}

        def run_case(rc: int, drop: int, pairs: list[tuple[str, str]]) -> tuple[bool, int]:
            ledger = {"used": 0}
            calls: list[list[str]] = []

            def fake_run_tool(cmd, **kwargs):
                calls.append(cmd)
                ledger["used"] += drop
                return rc, ""

            with (
                patch.object(tool_runner, "run_tool", side_effect=fake_run_tool),
                patch.object(uaf_consult, "remaining", side_effect=lambda lg=None: max(0, 3 - ledger["used"])),
            ):
                ok = self.et.run_consult_pairs(pairs, cn)
            return ok, len(calls)

        ok, calls = run_case(0, 1, [("red", "yellow")])
        self.assertTrue(ok)
        self.assertEqual(calls, 1)

        ok, calls = run_case(1, 0, [("red", "yellow")])
        self.assertFalse(ok)
        self.assertEqual(calls, 1)

        ok, calls = run_case(0, 0, [("red", "yellow")])
        self.assertFalse(ok)
        self.assertEqual(calls, 1)

        ok, calls = run_case(1, 0, [("red", "yellow"), ("blue", "yellow")])
        self.assertFalse(ok)
        self.assertEqual(calls, 1)

    def test_do_outing_settle_exits_on_inherit_stage_race_and_rollover(self) -> None:
        class DummyAdb:
            def __init__(self) -> None:
                self.taps: list[tuple[int, int]] = []

            def screenshot(self, path: Path) -> None:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"")

            def tap(self, x: int, y: int, settle: float = 0.0) -> None:
                self.taps.append((x, y))

        cases = [
            ("inherit", 3, None, {"inherit": True}),
            ("festival_stage", 1, None, {"stage": True}),
            ("race_day", 1, None, {"race": True}),
            ("rollover", 1, 12, {}),
        ]
        with tempfile.TemporaryDirectory(prefix="outing_settle_") as tmp:
            old_img = self.outing.IMG
            self.outing.IMG = Path(tmp)
            try:
                for label, before, rem_val, flags in cases:
                    with self.subTest(case=label):
                        adb = DummyAdb()
                        with (
                            patch.object(self.outing.time, "sleep", return_value=None),
                            patch.object(stats, "remaining_turns", return_value=rem_val),
                            patch.object(screen, "at_home", return_value=False),
                            patch.object(screen, "race_day", return_value=flags.get("race", False)),
                            patch.object(uaf_vision, "festival_stage", return_value=flags.get("stage", False)),
                            patch.object(screen, "career_end_confirm", return_value=False),
                            patch.object(uaf_vision, "consultable_popup", return_value=False),
                            patch.object(inherit, "is_scene", return_value=flags.get("inherit", False)),
                        ):
                            ok, rem = self.outing.settle(adb, before=before)
                        self.assertTrue(ok)
                        self.assertEqual(rem, rem_val)
                        self.assertEqual(adb.taps, [])
            finally:
                self.outing.IMG = old_img

    def test_ensure_training_refuses_to_tap_on_race_day_stage_or_end(self) -> None:
        class FakeAdb:
            def __init__(self) -> None:
                self.taps: list[tuple[int, int]] = []

            def tap(self, x: int, y: int, settle: float = 0.0) -> None:
                self.taps.append((x, y))

        for fn in ("before_race_tap.png", "uaf_stage.png", "career_end_confirm_sample.png"):
            with self.subTest(frame=fn):
                adb = FakeAdb()
                with patch.object(self.loop, "shot", return_value=FIXTURES / fn):
                    ok = self.loop.ensure_training(adb)
                self.assertFalse(ok)
                self.assertEqual(adb.taps, [])

    def test_execute_turn_rest_succeeds_on_race_day_and_rollover(self) -> None:
        class FakeAdb:
            def __init__(self) -> None:
                self.taps: list[tuple[int, int]] = []

            def screenshot(self, path: Path) -> None:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"")

            def tap(self, x: int, y: int, settle: float = 0.0) -> None:
                self.taps.append((x, y))

        for label, rem_after, is_race in (("race_day_after_rest", 1, True), ("rollover_after_rest", 10, False)):
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory(prefix="rest_ok_") as tmp:
                    tpath = Path(tmp)
                    state_file = tpath / "state.json"
                    exec_json = tpath / "last_exec.json"
                    state_file.write_text(json.dumps({"turn": 40, "fiveStatus": [500] * 5}), encoding="utf-8")
                    adb = FakeAdb()
                    fake_panel = umaai.Panel(
                        ok=True,
                        mc=umaai.Advice(action="休息", consult="无"),
                        nn=umaai.Advice(action="休息", consult="无"),
                        score=100.0,
                        consult_left=0,
                    )
                    fake_ai = type("FakeAi", (), {
                        "analyze": lambda self, st: fake_panel,
                        "stop": lambda self: None,
                    })()
                    rem_fn = lambda p, _after=rem_after: 1 if Path(p).name == "exec_before.png" else _after

                    patches = [
                        patch.object(self.et, "IMG", tpath),
                        patch.object(self.et, "STATE", state_file),
                        patch.object(self.et, "EXEC_JSON", exec_json),
                        patch.object(self.et, "Adb", return_value=adb),
                        patch.object(self.et, "AdbConfig", return_value=object()),
                        patch.object(self.et, "UmaAi", return_value=fake_ai),
                        patch.object(self.et.time, "sleep", return_value=None),
                        patch.object(self.et, "persist_readbacks", return_value=None),
                        patch.object(screen, "training_screen_evidence", return_value={"is_training": True}),
                        patch.object(uaf_vision, "read_buffs", return_value={
                            "blue": {"active": False, "num": 0},
                            "red": {"active": False, "num": 0},
                            "yellow": {"active": False, "num": 0},
                        }),
                        patch.object(screen, "outing_available", return_value=False),
                        patch.object(uaf_vision, "read_consult_times", return_value={"ok": False}),
                        patch.object(screen, "find_green_button", return_value=(514, 839)),
                        patch.object(screen, "at_home", return_value=True),
                        patch.object(screen, "race_day", return_value=is_race),
                        patch.object(uaf_vision, "festival_stage", return_value=False),
                        patch.object(uaf_vision, "consultable_popup", return_value=False),
                        patch.object(screen, "career_end_confirm", return_value=False),
                        patch.object(inherit, "is_scene", return_value=False),
                        patch.object(stats, "read_five_stats", return_value={"ok": False, "values": [], "fields": {}}),
                        patch.object(stats, "vital", return_value={"ok": False}),
                        patch.object(stats, "motivation", return_value={"ok": False}),
                        patch.object(stats, "remaining_turns", side_effect=rem_fn),
                    ]
                    with contextlib.ExitStack() as stack:
                        for cm in patches:
                            stack.enter_context(cm)
                        rc = self.et.main(["--turn", "40", "--confirm"])
                    self.assertEqual(rc, 0)
                    rec = json.loads(exec_json.read_text(encoding="utf-8"))
                    self.assertEqual(rec["executed"], "rest")

    def test_do_uaf_taps_race_skip_button(self) -> None:
        class FakeAdb:
            def __init__(self) -> None:
                self.taps: list[tuple[int, int]] = []

            def screenshot(self, path: Path) -> None:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"")

            def tap(self, x: int, y: int, settle: float = 0.0) -> None:
                self.taps.append((x, y))

        step_calls = {"n": 0}

        def fake_shot(adb_obj, name: str) -> Path:
            p = Path(tmp_dir) / name
            adb_obj.screenshot(p)
            if name == "uaf_step.png":
                step_calls["n"] += 1
            return p

        with tempfile.TemporaryDirectory(prefix="uaf_skip_") as tmp_dir:
            adb = FakeAdb()
            patches = [
                patch.object(self.uaf_tool, "IMG", Path(tmp_dir)),
                patch.object(self.uaf_tool, "Adb", return_value=adb),
                patch.object(self.uaf_tool, "AdbConfig", return_value=object()),
                patch.object(self.uaf_tool, "shot", side_effect=fake_shot),
                patch.object(self.uaf_tool.time, "sleep", return_value=None),
                patch.object(uaf, "festival_stage", side_effect=lambda p: Path(p).name == "uaf_stage.png"),
                patch.object(uaf, "at_home", side_effect=lambda p: Path(p).name == "uaf_step.png" and step_calls["n"] >= 2),
                patch.object(uaf, "race_day", return_value=False),
                patch.object(uaf, "consultable_popup", return_value=False),
                patch.object(events, "parse_event", return_value={"is_event": False}),
                patch.object(uaf, "find_green_button", return_value=None),
                patch.object(
                    uaf,
                    "find_race_skip_button",
                    side_effect=lambda p: (652, 1200) if step_calls["n"] == 1 else None,
                ),
            ]
            with contextlib.ExitStack() as stack:
                for cm in patches:
                    stack.enter_context(cm)
                rc = self.uaf_tool.main(["--go", "--max-steps", "5"])
            self.assertEqual(rc, 0)
            self.assertEqual(adb.taps, [self.uaf_tool.STAGE_BTN, (652, 1200)])

    def test_do_race_taps_race_skip_button_before_tap_anywhere(self) -> None:
        class FakeAdb:
            def __init__(self) -> None:
                self.taps: list[tuple[int, int]] = []

            def screenshot(self, path: Path) -> None:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"")

            def tap(self, x: int, y: int, settle: float = 0.0) -> None:
                self.taps.append((x, y))

        run_calls = {"n": 0}

        def fake_shot(adb_obj, name: str) -> Path:
            p = Path(tmp_dir) / name
            adb_obj.screenshot(p)
            if name == "race_6_running.png":
                run_calls["n"] += 1
            return p

        def fake_at_home(p: Path) -> bool:
            name = Path(p).name
            if name in ("race_1_home.png", "race_7_after.png"):
                return True
            if name == "race_6_running.png":
                return run_calls["n"] >= 4
            return False

        def fake_green(p: Path):
            name = Path(p).name
            if name == "race_2_list.png":
                return (359, 1089)
            if name in ("race_3_confirm.png", "race_5_play_confirm.png"):
                return (518, 923)
            return None

        with tempfile.TemporaryDirectory(prefix="race_skip_") as tmp_dir:
            adb = FakeAdb()
            patches = [
                patch.object(self.race_tool, "IMG", Path(tmp_dir)),
                patch.object(self.race_tool, "Adb", return_value=adb),
                patch.object(self.race_tool, "AdbConfig", return_value=object()),
                patch.object(self.race_tool, "shot", side_effect=fake_shot),
                patch.object(self.race_tool, "green", side_effect=fake_green),
                patch.object(self.race_tool, "is_race_recommend", return_value=False),
                patch.object(self.race_tool.time, "sleep", return_value=None),
                patch.object(screen, "at_home", side_effect=fake_at_home),
                patch.object(screen, "race_day", return_value=True),
                patch.object(screen, "career_end_confirm", return_value=False),
                patch.object(uaf_vision, "consultable_popup", return_value=False),
                patch.object(uaf_vision, "festival_stage", return_value=False),
                patch.object(screen, "training_screen_evidence", return_value={"is_training": False}),
                patch.object(
                    screen,
                    "find_race_skip_button",
                    side_effect=lambda p: (560, 1221) if run_calls["n"] <= 3 else None,
                ),
                patch.object(events, "parse_event", return_value={"is_event": False}),
                patch.object(stats, "remaining_turns", return_value=None),
                patch.object(uaf_turn, "uaf_remaining", return_value=5),
                patch.object(
                    racing,
                    "preview_actions",
                    return_value={"ok": True, "locked": True, "go_to_race": (465, 1173), "view_result": None},
                ),
            ]
            with contextlib.ExitStack() as stack:
                for cm in patches:
                    stack.enter_context(cm)
                rc = self.race_tool.main(["--go"])
            self.assertEqual(rc, 0)
            self.assertIn((560, 1221), adb.taps)
            self.assertNotIn(self.race_tool.TAP_ANYWHERE, adb.taps)


if __name__ == "__main__":
    unittest.main()
