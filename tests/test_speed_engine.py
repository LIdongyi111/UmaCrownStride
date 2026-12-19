"""提速引擎单元测试：RAM FrameStore、MuMu 12 IPC 辅助、内存 OCR、事件零死等与截图开关。"""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

from app.core import frame_store, mumu_ipc, strategy_config, vision
from app.core.adb import Adb, AdbConfig
from app.desktop_api.config_store import ConfigStore
from tools import auto_loop


class TestFrameStore(unittest.TestCase):
    def tearDown(self) -> None:
        frame_store.clear()
        frame_store.set_save_screenshots(False)

    def test_memory_roundtrip_and_disk_newer_override(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "frame.png"
            rgb = np.zeros((40, 60, 3), dtype=np.uint8)
            rgb[:, :, 0] = 200  # R=200
            frame_store.put_rgb(p, rgb)

            # 磁盘不存在，也能从内存秒读 RGB/BGR/PIL/vision.load
            self.assertFalse(p.exists())
            self.assertTrue(frame_store.exists(p))
            got_bgr = frame_store.get_bgr(p)
            self.assertIsNotNone(got_bgr)
            self.assertEqual(int(got_bgr[0, 0, 2]), 200)  # BGR 中 R 在通道 2
            shot = vision.load(p)
            self.assertEqual((shot.width, shot.height), (60, 40))

            # 出错/按需落盘
            out = Path(td) / "err.png"
            saved = frame_store.save_png(p, out)
            self.assertEqual(saved, out)
            self.assertTrue(out.is_file())

            # 若磁盘上写入更新的同名文件（模拟离线测试覆写），优先读磁盘
            rgb2 = np.full((40, 60, 3), 99, dtype=np.uint8)
            Image.fromarray(rgb2, mode="RGB").save(p)
            future = time.time() + 5.0
            os.utime(p, (future, future))
            self.assertIsNone(frame_store.get_rgb(p))
            self.assertEqual(int(frame_store.read_rgb(p)[0, 0, 0]), 99)


class TestMuMuIpcHelpers(unittest.TestCase):
    def test_instance_index_and_bottom_up_flip(self) -> None:
        self.assertEqual(mumu_ipc.parse_instance_index("127.0.0.1:16384"), 0)
        self.assertEqual(mumu_ipc.parse_instance_index("127.0.0.1:16416"), 1)
        self.assertEqual(mumu_ipc.parse_instance_index("127.0.0.1:16448"), 2)
        self.assertEqual(mumu_ipc.parse_instance_index("127.0.0.1:5555"), 0)

        # OpenGL bottom-up RGBA：底行放纯红 (255,0,0,255)，顶行放纯蓝 (0,0,255,255)
        raw = np.zeros((2, 3, 4), dtype=np.uint8)
        raw[0, :, :] = (255, 0, 0, 255)
        raw[1, :, :] = (0, 0, 255, 255)
        rgb = mumu_ipc.rgba_bottom_up_to_rgb(raw.tobytes(), 3, 2)
        self.assertEqual(tuple(rgb[0, 0]), (0, 0, 255))
        self.assertEqual(tuple(rgb[1, 0]), (255, 0, 0))

    def test_adb_falls_back_gracefully_when_mumu_unavailable(self) -> None:
        with mock.patch("app.core.adb.try_create_mumu_ipc", return_value=None):
            a = Adb(AdbConfig(path="nonexistent_adb.exe", serial="127.0.0.1:5555"))
            self.assertEqual(a.backend_name, "adb")


class TestFastEventLoopAndScreenshotSwitch(unittest.TestCase):
    def tearDown(self) -> None:
        frame_store.clear()
        frame_store.set_save_screenshots(False)

    def test_handle_event_exits_immediately_on_home_without_dead_wait(self) -> None:
        class _FakeAdb:
            def __init__(self) -> None:
                self.shots = 0
                self.taps = 0

            def screenshot(self, dst):
                self.shots += 1
                frame_store.put_rgb(dst, np.zeros((10, 10, 3), dtype=np.uint8))
                return Path(dst)

            def fast_tap(self, x, y):
                self.taps += 1

        fake = _FakeAdb()
        t0 = time.perf_counter()
        with mock.patch.object(auto_loop, "_is_non_event_settled", return_value=True):
            outcome, note = auto_loop.handle_event(fake, wait_after_action=False)
        elapsed = time.perf_counter() - t0
        self.assertEqual((outcome, note), ("none", "无"))
        self.assertEqual(fake.shots, 1)
        self.assertEqual(fake.taps, 0)
        self.assertLess(elapsed, 0.5)

    def test_save_screenshots_default_false_and_ui_sync(self) -> None:
        cfg = strategy_config.normalize_strategy_config({})
        self.assertFalse(cfg["save_screenshots"])

        with tempfile.TemporaryDirectory() as td:
            store = ConfigStore(root=Path(td))
            store.save_ui_state({
                "activeProfileId": "p1",
                "env": {"server": "cn", "scenario": "uaf"},
                "profiles": [
                    {
                        "id": "p1",
                        "activeDeckSlot": 1,
                        "run": {"loopCount": 1, "autoSettle": True, "saveScreenshots": True},
                        "strategy": {},
                    }
                ],
            })
            strat = store.load_strategy_config()
            self.assertTrue(strat["save_screenshots"])


if __name__ == "__main__":
    unittest.main()
