"""tool_runner / RunLog 去重与原子写 / auto_loop 收尾与 OCR 惰性导入单元测试。"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core import fan_goal, runlog as runlog_mod
from app.core import tool_runner
from tests import FIXTURES, ROOT


def _load_auto_loop():
    spec = importlib.util.spec_from_file_location("test_auto_loop_unit", ROOT / "tools" / "auto_loop.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["test_auto_loop_unit"] = mod
    spec.loader.exec_module(mod)
    return mod


class TestToolRunnerAndRunLog(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.loop = _load_auto_loop()

    def test_run_tool_logs_utf8_strips_ansi_and_echoes(self) -> None:
        with tempfile.TemporaryDirectory(prefix="tool_runner_") as tmp:
            log_file = Path(tmp) / "tool_calls.jsonl"
            buf = io.StringIO()
            cmd = [sys.executable, "-c", "print('\\x1b[32m商量生效：3 → 2\\x1b[0m')"]
            with contextlib.redirect_stdout(buf):
                rc, out = tool_runner.run_tool(cmd, cwd=ROOT, log_path=log_file, timeout=15, echo=True)
            self.assertEqual(rc, 0)
            self.assertNotIn("\x1b", out)
            self.assertIn("商量生效：3 → 2", out)
            self.assertIn("商量生效：3 → 2", buf.getvalue())

            lines = log_file.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)
            entry = json.loads(lines[0])
            self.assertEqual(entry["rc"], 0)
            self.assertEqual(entry["cmd"], cmd)
            self.assertIn("商量生效：3 → 2", entry["output"])

    def test_run_tool_respects_timeout(self) -> None:
        cmd = [sys.executable, "-c", "import time; time.sleep(5)"]
        with self.assertRaises(subprocess.TimeoutExpired):
            tool_runner.run_tool(cmd, cwd=ROOT, log_path=None, timeout=0.2, echo=False)

    def test_runlog_dedups_same_turn_atomically_and_on_resume(self) -> None:
        with tempfile.TemporaryDirectory(prefix="runlog_dedup_") as tmp:
            old_runs = runlog_mod.RUNS
            runlog_mod.RUNS = Path(tmp)
            try:
                rl = runlog_mod.RunLog({"start_turn": 10}, stamp="case1")
                rl.turn({"turn": 10, "executed": "train", "warnings": ["old_warn"]})
                rl.turn({"turn": 11, "executed": "rest"})
                # 同一回合 10 再次写入 → 原地替换，warnings 重建，不留 .jsonl.tmp
                rl.turn({"turn": 10, "executed": "race", "warnings": ["new_warn"]})

                self.assertEqual([r["turn"] for r in rl.records], [10, 11])
                self.assertEqual(rl.records[0]["executed"], "race")
                self.assertEqual(rl.warnings, [{"turn": 10, "warning": "new_warn"}])
                self.assertFalse(rl.turns_path.with_suffix(".jsonl.tmp").exists())

                lines = rl.turns_path.read_text(encoding="utf-8").splitlines()
                self.assertEqual(len(lines), 2)

                # 在磁盘人为注入旧式重复行后，续跑加载应去重保留后者
                with rl.turns_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"turn": 11, "executed": "race"}) + "\n")
                rl2 = runlog_mod.RunLog({"start_turn": 10}, stamp="case1")
                self.assertEqual([r["turn"] for r in rl2.records], [10, 11])
                self.assertEqual(rl2.records[1]["executed"], "race")
            finally:
                runlog_mod.RUNS = old_runs

    def test_count_conferences_uses_do_uaf_tool_calls_and_wincounts(self) -> None:
        records = [
            {
                "turn": 23,
                "tool_calls": [
                    {"at": 100.0, "cmd": ["python", "tools/do_uaf.py", "--go"], "rc": 0},
                    {"at": 101.0, "cmd": ["python", "tools/do_race.py", "--go"], "rc": 0},
                ],
            },
            {
                "turn": 35,
                "tool_calls": [
                    {"at": 200.0, "cmd": ["python", "tools/do_uaf.py", "--go"], "rc": 0},
                    {"at": 200.0, "cmd": ["python", "tools/do_uaf.py", "--go"], "rc": 0},  # 重复时间戳去重
                    {"at": 205.0, "cmd": ["python", "tools/do_uaf.py", "--go"], "rc": 1},  # 失败不计
                ],
            },
        ]
        self.assertEqual(self.loop._count_conferences(records, {"uaf_winCounts": []}), 2)
        self.assertEqual(self.loop._count_conferences(records, {"uaf_winCounts": [[5, 5, 5]] * 5}), 5)

    def test_main_records_ok_then_stop_without_losing_turn(self) -> None:
        with tempfile.TemporaryDirectory(prefix="autoloop_stop_") as tmp:
            tpath = Path(tmp)
            state_path = tpath / "state.json"
            state_path.write_text(json.dumps({"turn": 35}), encoding="utf-8")
            shot_path = FIXTURES / "home_now.png"

            old_runs = runlog_mod.RUNS
            runlog_mod.RUNS = tpath / "runs"
            try:
                with (
                    patch.object(self.loop, "STATE", state_path),
                    patch.object(self.loop, "Adb", return_value=object()),
                    patch.object(self.loop, "AdbConfig", return_value=object()),
                    patch.object(self.loop, "shot", return_value=shot_path),
                    patch.object(self.loop, "screen_date", return_value="經典級6月後半"),
                    patch.object(
                        self.loop,
                        "one_turn",
                        return_value=(
                            "ok_then_stop",
                            {
                                "turn": 35,
                                "counts": (2, 0),
                                "place_text": "place",
                                "exec_text": "exec",
                                "event": "无",
                                "date": "經典級6月後半",
                                "warnings": ["回合后 clear_blockers 失败"],
                                "stop_after_record": ["回合后 clear_blockers 失败"],
                            },
                        ),
                    ),
                ):
                    rc = self.loop.main(["--max", "2", "--run-name", "r_stop"])
            finally:
                runlog_mod.RUNS = old_runs

            self.assertEqual(rc, 1)
            run_dir = tpath / "runs" / "r_stop"
            turns = [json.loads(x) for x in (run_dir / "turns.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(turns), 1)
            self.assertEqual(turns[0]["turn"], 35)
            self.assertEqual(turns[0]["status"], "ok")
            summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["stop_reason"], ["回合后 clear_blockers 失败"])

    def test_main_finishes_cleanly_on_career_end_confirm(self) -> None:
        with tempfile.TemporaryDirectory(prefix="autoloop_end_") as tmp:
            tpath = Path(tmp)
            state_path = tpath / "state.json"
            state_path.write_text(json.dumps({"turn": 77, "uaf_phase": "URA"}), encoding="utf-8")
            shot_path = FIXTURES / "career_end_confirm_sample.png"
            calls = []

            def fake_one_turn(*args, **kwargs):
                calls.append(1)
                args[2]["turn"] = 78
                return (
                    "race",
                    {
                        "turn": 77,
                        "counts": (1, 8),
                        "date": None,
                        "event": "无",
                        "career_finished": True,
                    },
                )

            old_runs = runlog_mod.RUNS
            runlog_mod.RUNS = tpath / "runs"
            try:
                with (
                    patch.object(self.loop, "STATE", state_path),
                    patch.object(self.loop, "Adb", return_value=object()),
                    patch.object(self.loop, "AdbConfig", return_value=object()),
                    patch.object(self.loop, "shot", return_value=shot_path),
                    patch.object(self.loop, "screen_date", return_value="?"),
                    patch.object(self.loop, "one_turn", side_effect=fake_one_turn),
                ):
                    rc = self.loop.main(["--max", "5", "--run-name", "r_end"])
            finally:
                runlog_mod.RUNS = old_runs

            self.assertEqual(rc, 0)
            self.assertEqual(len(calls), 1)
            run_dir = tpath / "runs" / "r_end"
            turns = [json.loads(x) for x in (run_dir / "turns.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(turns), 1)
            self.assertEqual(turns[0]["turn"], 77)
            self.assertEqual(turns[0]["status"], "race")
            summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["stop_reason"], "career_finished")

    def test_ocr_module_lazy_imports_winsdk(self) -> None:
        code = (
            "import sys; "
            "sys.modules['winsdk'] = None; "
            "sys.modules['winsdk.windows.media.ocr'] = None; "
            "import app.core.ocr as o; "
            "assert o.DIGITS.match('123')"
        )
        proc = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_fan_goal_is_fan_requires_positive_target(self) -> None:
        with patch.object(fan_goal, "_lines", return_value=["累積0名粉絲", "達成條件 還剩 0人"]):
            res0 = fan_goal.read_goal(FIXTURES / "home_now.png")
        self.assertEqual(res0["target"], 0)
        self.assertFalse(res0["is_fan"])

        with patch.object(fan_goal, "_lines", return_value=["累積5000名粉絲", "達成條件 還剩 2,571人"]):
            res5k = fan_goal.read_goal(FIXTURES / "home_now.png")
        self.assertEqual(res5k["target"], 5000)
        self.assertTrue(res5k["is_fan"])

    def test_finalize_run_and_build_digest_fallbacks(self) -> None:
        with tempfile.TemporaryDirectory(prefix="finalize_fb_") as tmp:
            old_runs = runlog_mod.RUNS
            runlog_mod.RUNS = Path(tmp)
            try:
                rl = runlog_mod.RunLog({"start_turn": 76}, stamp="fb_case")
                rl.turn({"turn": 76, "date": "URA決勝", "five": [1300, 1100, 1200, 1300, 1150],
                         "vital": 50, "maxVital": 104, "motivation_name": "絕佳", "skillPt": 3341})
                rl.turn({"turn": 77, "date": "URA決勝", "five": None, "status": "race"})
                out = self.loop.finalize_run(rl, {"turn": 78, "uaf_winCounts": [[5, 5, 5]] * 5})
                summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
                self.assertEqual(summary["final_five"], [1300, 1100, 1200, 1300, 1150])
                self.assertEqual(summary["final_pt"], 3341)
            finally:
                runlog_mod.RUNS = old_runs

        d_out = self.loop.build_digest(10, "新手級", {}, "", "推荐「外出」→ 走 do_outing", "无", "剩餘 1", 50.0)
        self.assertIn("执行：外出", d_out)
        d_rest = self.loop.build_digest(10, "新手級", {}, "", "推荐「休息」→ 退回主界面", "无", "剩餘 1", 50.0)
        self.assertIn("执行：休息", d_rest)
        d_race = self.loop.build_digest(10, "新手級", {}, "", "推荐「比赛」→ 走 do_race", "无", "剩餘 1", 50.0)
        self.assertIn("执行：比赛", d_race)


if __name__ == "__main__":
    unittest.main()
