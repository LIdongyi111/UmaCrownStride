"""UmaAi 引擎 profile 解析、切换、模型同步与进程启动路径测试。"""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from app.core import cards, umaai
from tests import ROOT


def _load_profile_cli():
    spec = importlib.util.spec_from_file_location("test_umaai_profile_cli", ROOT / "tools" / "umaai_profile.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["test_umaai_profile_cli"] = mod
    spec.loader.exec_module(mod)
    return mod


class TestUmaAiProfile(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cli = _load_profile_cli()

    def test_resolve_runtime_priority_default_profile_env_arg(self) -> None:
        with tempfile.TemporaryDirectory(prefix="umaai_prof_") as tmp:
            pf = Path(tmp) / "umaai_profile.json"
            prof_dir = Path(tmp) / "custom_bin"
            env_dir = Path(tmp) / "env_bin"
            arg_dir = Path(tmp) / "arg_bin"

            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("UMAAI_DIR", None)
                os.environ.pop("UMAAI_EXE", None)
                rt0 = umaai.resolve_runtime(profile_file=pf)
                self.assertEqual(rt0["source"], "default")
                self.assertEqual(rt0["uma_dir"], umaai.DEFAULT_UMA_DIR)

                umaai.save_profile({"name": "custom", "uma_dir": str(prof_dir)}, pf)
                rt1 = umaai.resolve_runtime(profile_file=pf)
                self.assertEqual(rt1["source"], "profile")
                self.assertEqual(rt1["uma_dir"], prof_dir)
                self.assertEqual(rt1["state_path"], prof_dir / "thisTurn.json")

                with patch.dict(os.environ, {"UMAAI_DIR": str(env_dir), "UMAAI_EXE": "CustomAi.exe"}):
                    rt2 = umaai.resolve_runtime(profile_file=pf)
                    self.assertEqual(rt2["source"], "env")
                    self.assertEqual(rt2["uma_dir"], env_dir)
                    self.assertEqual(rt2["exe_path"], env_dir / "CustomAi.exe")

                    rt3 = umaai.resolve_runtime(profile_file=pf, uma_dir=arg_dir, exe_name="ArgAi.exe")
                    self.assertEqual(rt3["source"], "arg")
                    self.assertEqual(rt3["uma_dir"], arg_dir)
                    self.assertEqual(rt3["exe_path"], arg_dir / "ArgAi.exe")

    def test_sync_model_and_cli_switch(self) -> None:
        with tempfile.TemporaryDirectory(prefix="umaai_cli_") as tmp:
            t = Path(tmp)
            pf = t / "profile.json"
            bin_dir = t / "bin"
            src_model = t / "trained.onnx"
            src_model.write_bytes(b"FAKE_ONNX_V2")

            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("UMAAI_DIR", None)
                os.environ.pop("UMAAI_EXE", None)
                rc = self.cli.main(["--profile-file", str(pf), "--dir", str(bin_dir), "--model", str(src_model)])
                self.assertEqual(rc, 0)
                rt = umaai.resolve_runtime(profile_file=pf)
                self.assertEqual(rt["uma_dir"], bin_dir.resolve())
                dst = umaai.sync_model_if_configured(rt)
                self.assertEqual(dst, bin_dir.resolve() / "db" / "model.onnx")
                self.assertEqual(dst.read_bytes(), b"FAKE_ONNX_V2")

                rc2 = self.cli.main(["--profile-file", str(pf), "--use", "official", "--clear-model"])
                self.assertEqual(rc2, 0)
                rt2 = umaai.resolve_runtime(profile_file=pf)
                self.assertEqual(rt2["uma_dir"], umaai.DEFAULT_UMA_DIR)
                self.assertNotIn("model_path", rt2["profile"])

    def test_umaai_start_uses_resolved_cwd_and_exe(self) -> None:
        with tempfile.TemporaryDirectory(prefix="umaai_start_") as tmp:
            t = Path(tmp)
            pf = t / "profile.json"
            bin_dir = t / "custom_engine"
            bin_dir.mkdir(parents=True, exist_ok=True)
            umaai.save_profile({"name": "custom", "uma_dir": str(bin_dir)}, pf)

            fake_proc = MagicMock()
            fake_proc.poll.return_value = None
            fake_proc.stdout.readline.return_value = b""

            with (
                patch.dict(os.environ, {}, clear=False),
                patch.object(umaai, "LOG", t / "umaai.log"),
                patch.object(umaai.subprocess, "Popen", return_value=fake_proc) as popen_mock,
            ):
                os.environ.pop("UMAAI_DIR", None)
                os.environ.pop("UMAAI_EXE", None)
                ai = umaai.UmaAi(profile_file=pf)
                ai.start()
                ai.stop()

            args, kwargs = popen_mock.call_args
            self.assertEqual(args[0], [str(bin_dir / "UmaAi.exe")])
            self.assertEqual(kwargs["cwd"], str(bin_dir))

    def test_cards_db_resolves_inside_project(self) -> None:
        db_path = cards.get_card_db()
        self.assertTrue(db_path.exists())
        self.assertTrue(str(db_path.resolve()).startswith(str(ROOT.resolve())))
        db = cards.card_db()
        self.assertIn(30188, db)


if __name__ == "__main__":
    unittest.main()
