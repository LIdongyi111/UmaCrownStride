"""read_placement 离线采集顺序与防误触守卫测试（完全不碰 adb/游戏）。"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from app.core import heads_geometry, uaf
from tests import FIXTURES, ROOT


OLD_REV = "f576f81"
FRAMES = {
    0: ("cap1.png", 105),
    1: ("cap2.png", 231),
    2: ("lag_probe.png", 358),
    3: ("pre_read.png", 494),
    4: ("cap_probe0.png", 613),
}
LINE_RE = re.compile(r"^\s+(速|耐|力|根|智)\(.+?\)\s+人头 (\d+):\s*(.*)$")


class _FakeAdb:
    def __init__(
        self,
        screen: int | None,
        frames: dict[int, Path],
        freeze: bool = False,
        flicker: dict[int, list[Path]] | None = None,
        lag: int = 0,
    ) -> None:
        self.screen = screen
        self.frames = frames
        self.freeze = freeze
        self.flicker = flicker or {}
        self.lag = lag
        self._n: dict[int, int] = {}
        self._prev_screen: int | None = None
        self._stale = 0
        self.taps: list[int] = []

    def tap(self, x: int, y: int, settle: float = 0.0) -> None:
        self.taps.append(x)
        if self.freeze:
            return
        self._prev_screen = self.screen
        self._stale = self.lag
        self.screen = min(range(5), key=lambda i: abs(uaf.TILE_CENTERS[i] - x))

    def screenshot(self, path) -> None:
        if self._stale > 0 and self._prev_screen is not None:
            self._stale -= 1
            shutil.copyfile(self.frames[self._prev_screen], path)
            return
        if self.screen is not None and self.screen in self.flicker:
            seq = self.flicker[self.screen]
            k = self._n.get(self.screen, 0)
            self._n[self.screen] = k + 1
            shutil.copyfile(seq[k % len(seq)], path)
            return
        src = (FIXTURES / "home_now.png") if self.screen is None else self.frames[self.screen]
        shutil.copyfile(src, path)


def _load_rp(name: str, path: Path, tmp_dir: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    mod.IMG = tmp_dir
    mod.STATE_FILE = tmp_dir / "state.json"
    mod.DECK_JSON = FIXTURES / "deck.json"
    return mod


def _run_main(mod, argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = mod.main(argv)
    return code, buf.getvalue()


def _parse_tiles(out: str) -> dict[str, list[int]]:
    got: dict[str, list[int]] = {}
    for line in out.splitlines():
        m = LINE_RE.match(line)
        if not m:
            continue
        got[m.group(1)] = [int(x) for x in re.findall(r"人(\d+)", m.group(3))]
    return got


def _truth(mod, frames: dict[int, Path]) -> dict[str, list[int]]:
    chara2person = mod.deck_chara_map()
    chara2type = mod.deck_chara_type()
    cands = [str(c) for c in chara2person]
    rows_by_tile = {
        i: heads_geometry.read_heads(frames[i], candidates=cands, types=chara2type)
        for i in frames
    }
    owner: dict[int, tuple[int, float]] = {}
    for i, rows in rows_by_tile.items():
        for r in rows:
            if not r["ok"]:
                continue
            keep = owner.get(r["chara_id"])
            if keep is None or r["score"] > keep[1]:
                owner[r["chara_id"]] = (i, r["score"])
    out: dict[str, list[int]] = {}
    for i, rows in rows_by_tile.items():
        persons = [
            chara2person[r["chara_id"]]
            for r in rows
            if r["ok"] and owner.get(r["chara_id"], (None, 0))[0] == i and r["chara_id"] in chara2person
        ]
        out[uaf.TILE_NAME[i]] = persons
    return out


class TestPlacementOffline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.frames = {i: FIXTURES / v[0] for i, v in FRAMES.items()}
        cls.tap_x = [(uaf.TILE_X[i][0] + uaf.TILE_X[i][1]) // 2 for i in range(5)]

    def setUp(self) -> None:
        self._orig_sleep = time.sleep
        time.sleep = lambda *a, **k: None

    def tearDown(self) -> None:
        time.sleep = self._orig_sleep

    def test_fixture_ribbons_match_tiles(self) -> None:
        for i, (_, expected_x) in FRAMES.items():
            real = uaf.find_confirm(self.frames[i])
            self.assertIsNotNone(real)
            self.assertLessEqual(abs(real[0] - expected_x), 45)

    def test_scenario_a_normal_single_loop(self) -> None:
        with tempfile.TemporaryDirectory(prefix="place_new_") as tmp:
            mod = _load_rp("rp_new_test", ROOT / "tools" / "read_placement.py", Path(tmp))
            adb = _FakeAdb(screen=4, frames=self.frames)
            mod.Adb = lambda _cfg: adb
            mod.AdbConfig = lambda: None
            code, out = _run_main(mod, ["--dry"])
            want = _truth(mod, self.frames)
            self.assertEqual(code, 0)
            self.assertEqual(_parse_tiles(out), want)
            self.assertEqual(adb.taps, self.tap_x[:4])

    def test_scenario_b_old_revision_regression_baseline(self) -> None:
        with tempfile.TemporaryDirectory(prefix="place_old_") as tmp:
            old_src = Path(tmp) / "_old_read_placement.py"
            blob = subprocess.run(
                ["git", "show", f"{OLD_REV}:tools/read_placement.py"],
                cwd=str(ROOT),
                capture_output=True,
                check=True,
            )
            old_src.write_bytes(blob.stdout)
            mod_old = _load_rp("rp_old_test", old_src, Path(tmp))
            adb_old = _FakeAdb(screen=4, frames=self.frames)
            mod_old.Adb = lambda _cfg: adb_old
            mod_old.AdbConfig = lambda: None
            code_old, out_old = _run_main(mod_old, ["--dry"])
            want = _truth(mod_old, self.frames)
            got_old = _parse_tiles(out_old)
            lost = [k for k, v in want.items() if v and not got_old.get(k)]
            self.assertEqual(code_old, 0)
            self.assertEqual(len(got_old), 5)
            self.assertEqual(len(lost), 4)

    def test_scenario_c_freeze_stops_after_one_tap(self) -> None:
        with tempfile.TemporaryDirectory(prefix="place_freeze_") as tmp:
            mod = _load_rp("rp_freeze_test", ROOT / "tools" / "read_placement.py", Path(tmp))
            adb = _FakeAdb(screen=4, frames=self.frames, freeze=True)
            mod.Adb = lambda _cfg: adb
            mod.AdbConfig = lambda: None
            code, out = _run_main(mod, ["--dry"])
            self.assertEqual(code, 1)
            self.assertEqual(_parse_tiles(out), {})
            self.assertIn("不敢重按", out)
            self.assertEqual(len(adb.taps), 1)

    def test_scenario_d_missing_ribbon_never_taps(self) -> None:
        with tempfile.TemporaryDirectory(prefix="place_norib_") as tmp:
            mod = _load_rp("rp_norib_test", ROOT / "tools" / "read_placement.py", Path(tmp))
            adb = _FakeAdb(screen=4, frames=self.frames)
            mod.Adb = lambda _cfg: adb
            mod.AdbConfig = lambda: None
            real_find, real_sel = mod.screen.find_confirm, mod.screen.selected_tile
            try:
                mod.screen.find_confirm = lambda *_a, **_k: None
                mod.screen.selected_tile = lambda *_a, **_k: None
                code, out = _run_main(mod, ["--dry"])
            finally:
                mod.screen.find_confirm, mod.screen.selected_tile = real_find, real_sel
            self.assertEqual(code, 1)
            self.assertEqual(adb.taps, [])
            self.assertIn("认不出「確定」缎带", out)

    def test_scenario_e_flicker_rejects_unstable_heads(self) -> None:
        with tempfile.TemporaryDirectory(prefix="place_flick_") as tmp:
            mod = _load_rp("rp_flick_test", ROOT / "tools" / "read_placement.py", Path(tmp))
            adb = _FakeAdb(screen=4, frames=self.frames, flicker={0: [FIXTURES / "cap1.png", FIXTURES / "cur.png"]})
            mod.Adb = lambda _cfg: adb
            mod.AdbConfig = lambda: None
            code, out = _run_main(mod, ["--dry"])
            self.assertEqual(code, 1)
            self.assertEqual(_parse_tiles(out), {})
            self.assertIn("隔帧读了几次人头都不一致", out)

    def test_scenario_f_ribbon_template_conflict_stops(self) -> None:
        with tempfile.TemporaryDirectory(prefix="place_conflict_") as tmp:
            mod = _load_rp("rp_conflict_test", ROOT / "tools" / "read_placement.py", Path(tmp))
            adb = _FakeAdb(screen=4, frames=self.frames)
            mod.Adb = lambda _cfg: adb
            mod.AdbConfig = lambda: None
            real_sel = mod.screen.selected_tile
            try:
                mod.screen.selected_tile = lambda *_a, **_k: 0
                code, out = _run_main(mod, ["--dry"])
            finally:
                mod.screen.selected_tile = real_sel
            self.assertEqual(code, 1)
            self.assertEqual(adb.taps, [])
            self.assertIn("两种方法判出的选中格不一致", out)

    def test_scenario_g_lagged_ribbon_waits_and_succeeds(self) -> None:
        with tempfile.TemporaryDirectory(prefix="place_lag_") as tmp:
            mod = _load_rp("rp_lag_test", ROOT / "tools" / "read_placement.py", Path(tmp))
            adb = _FakeAdb(screen=4, frames=self.frames, lag=1)
            mod.Adb = lambda _cfg: adb
            mod.AdbConfig = lambda: None
            code, out = _run_main(mod, ["--dry"])
            want = _truth(mod, self.frames)
            self.assertEqual(code, 0)
            self.assertEqual(_parse_tiles(out), want)
            self.assertEqual(adb.taps, self.tap_x[:4])


if __name__ == "__main__":
    unittest.main()
