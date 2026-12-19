"""adb 封装：优先走 MuMu 12 原生极速 IPC（截屏 ~3.5ms / 触控 ~25ms），非 MuMu 环境自动降级回 adb.exe。"""

from __future__ import annotations

import io
import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image

from app.core import frame_store
from app.core.mumu_ipc import MuMuIpc, try_create_mumu_ipc

DEFAULT_ADB_PATH = r"E:\MuMu Player 12-1\shell\adb.exe"
DEFAULT_ADB_SERIAL = "127.0.0.1:16384"


def _default_adb_path() -> str:
    return os.environ.get("UMAAUTO_ADB_PATH") or DEFAULT_ADB_PATH


def _default_adb_serial() -> str:
    return os.environ.get("UMAAUTO_ADB_SERIAL") or DEFAULT_ADB_SERIAL


@dataclass
class AdbConfig:
    path: str = field(default_factory=_default_adb_path)
    serial: str = field(default_factory=_default_adb_serial)
    timeout: int = 30
    use_mumu_ipc: bool = True


class Adb:
    def __init__(self, cfg: AdbConfig | None = None):
        self.cfg = cfg or AdbConfig()
        self._connected = False
        self._mumu_tried = False
        self._mumu: MuMuIpc | None = None
        self._mumu_touch_ok = True

    def _get_mumu(self) -> MuMuIpc | None:
        if not self.cfg.use_mumu_ipc:
            return None
        if not self._mumu_tried:
            self._mumu_tried = True
            self._mumu = try_create_mumu_ipc(self.cfg.path, self.cfg.serial)
        return self._mumu

    @property
    def backend_name(self) -> str:
        return "mumu_ipc" if self._get_mumu() is not None else "adb"

    # ---------- 底层 ----------
    def _run(self, *args: str, timeout: int | None = None) -> subprocess.CompletedProcess:
        cmd = [self.cfg.path, "-s", self.cfg.serial, *args]
        return subprocess.run(
            cmd,
            capture_output=True,
            timeout=timeout or self.cfg.timeout,
            check=False,
        )

    def ensure_connected(self) -> None:
        if self._connected:
            return
        out = subprocess.run(
            [self.cfg.path, "connect", self.cfg.serial],
            capture_output=True,
            timeout=self.cfg.timeout,
        )
        text = (out.stdout or b"").decode("utf-8", "replace")
        if "connected" not in text and "already" not in text:
            raise RuntimeError(f"adb connect 失败: {text.strip()} | {out.stderr!r}")
        self._connected = True

    # ---------- 操作 ----------
    def screenshot(self, dst: str | Path, *, persist: bool | None = None) -> Path:
        """抓帧写入内存 FrameStore；仅当 persist=True 或全局开启存截图时写 PNG 到磁盘。"""
        dst = Path(dst)
        want_disk = frame_store.get_save_screenshots() if persist is None else bool(persist)

        mumu = self._get_mumu()
        if mumu is not None:
            try:
                rgb = mumu.capture_rgb()
                frame_store.put_rgb(dst, rgb)
                if want_disk:
                    frame_store.save_png(dst, dst)
                return dst
            except Exception:  # noqa: BLE001
                # MuMu IPC 意外断开时自动无感降级回 ADB
                try:
                    mumu.close()
                except Exception:  # noqa: BLE001
                    pass
                self._mumu = None

        self.ensure_connected()
        proc = self._run("exec-out", "screencap", "-p", timeout=60)
        data = proc.stdout or b""
        if not data.startswith(b"\x89PNG"):
            raise RuntimeError(f"截图失败，前 16 字节: {data[:16]!r}")
        try:
            with Image.open(io.BytesIO(data)) as im:
                frame_store.put_rgb(dst, np.asarray(im.convert("RGB")))
        except Exception:  # noqa: BLE001
            pass
        if want_disk or not frame_store.has_frame(dst):
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
        return dst

    def save_error_shot(self, dst: str | Path, src: str | Path | None = None) -> Path | None:
        """卡住/报错时自动保存 1 张现场图（优先直接导出内存最新帧，零延迟）。"""
        saved = frame_store.save_png(src, dst)
        if saved is not None:
            return saved
        try:
            return self.screenshot(dst, persist=True)
        except Exception:  # noqa: BLE001
            return None

    def tap(self, x: int, y: int, settle: float = 0.6) -> None:
        mumu = self._get_mumu()
        if mumu is not None and self._mumu_touch_ok and mumu.has_touch:
            if mumu.tap(int(x), int(y)):
                if settle:
                    time.sleep(settle)
                return
            self._mumu_touch_ok = False
        self.ensure_connected()
        self._run("shell", "input", "tap", str(int(x)), str(int(y)))
        if settle:
            time.sleep(settle)

    def fast_tap(self, x: int, y: int) -> None:
        """零等待轻点（供安全演出/对话快进使用）。"""
        self.tap(x, y, settle=0.0)

    def swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int = 300) -> None:
        mumu = self._get_mumu()
        if mumu is not None and self._mumu_touch_ok and mumu.has_touch:
            if mumu.swipe(int(x1), int(y1), int(x2), int(y2), ms=int(ms)):
                return
            self._mumu_touch_ok = False
        self.ensure_connected()
        self._run(
            "shell", "input", "swipe",
            str(int(x1)), str(int(y1)), str(int(x2)), str(int(y2)), str(int(ms)),
        )

    def wait_until(
        self,
        dst: str | Path,
        predicate: Callable[[Path], Any],
        *,
        timeout: float = 6.0,
        interval: float = 0.08,
        fast_tap_pt: tuple[int, int] | None = None,
        tap_every: float = 0.28,
    ) -> tuple[Path, Any]:
        """事件驱动高频轮询：条件一满足立刻返回，不再盲目 sleep。"""
        dst = Path(dst)
        deadline = time.monotonic() + max(0.05, float(timeout))
        last_tap = 0.0
        last_res = None
        while True:
            self.screenshot(dst)
            last_res = predicate(dst)
            if last_res:
                return dst, last_res
            now = time.monotonic()
            if now >= deadline:
                return dst, last_res
            if fast_tap_pt is not None and now - last_tap >= tap_every:
                self.fast_tap(fast_tap_pt[0], fast_tap_pt[1])
                last_tap = time.monotonic()
            sleep_for = min(interval, max(0.01, deadline - time.monotonic()))
            if sleep_for > 0:
                time.sleep(sleep_for)

    def resolution(self) -> tuple[int, int]:
        mumu = self._get_mumu()
        if mumu is not None:
            try:
                rgb = mumu.capture_rgb()
                return int(rgb.shape[1]), int(rgb.shape[0])
            except Exception:  # noqa: BLE001
                pass
        self.ensure_connected()
        proc = self._run("shell", "wm", "size")
        text = (proc.stdout or b"").decode("utf-8", "replace")
        # 形如 "Physical size: 720x1280"
        for line in text.splitlines():
            if "x" in line and ":" in line:
                size = line.split(":")[-1].strip()
                w, h = size.split("x")
                return int(w), int(h)
        raise RuntimeError(f"无法解析分辨率: {text!r}")

    def foreground(self) -> str:
        self.ensure_connected()
        proc = self._run("shell", "dumpsys", "window")
        text = (proc.stdout or b"").decode("utf-8", "replace")
        for line in text.splitlines():
            if "mCurrentFocus" in line:
                return line.strip()
        return ""

    def close(self) -> None:
        if self._mumu is not None:
            self._mumu.close()
            self._mumu = None


def fast_tap(adb_obj: Any, x: int, y: int) -> None:
    """兼容仅实现 tap() 的轻量 FakeAdb 的零等待轻点辅助。"""
    if hasattr(adb_obj, "fast_tap"):
        adb_obj.fast_tap(x, y)
    else:
        adb_obj.tap(x, y, settle=0.0)


def wait_until(
    adb_obj: Any,
    dst: str | Path,
    predicate: Callable[[Path], Any],
    *,
    timeout: float = 6.0,
    interval: float = 0.08,
    fast_tap_pt: tuple[int, int] | None = None,
    tap_every: float = 0.28,
) -> tuple[Path, Any]:
    """兼容轻量 FakeAdb 的事件驱动轮询辅助。"""
    if hasattr(adb_obj, "wait_until"):
        return adb_obj.wait_until(
            dst,
            predicate,
            timeout=timeout,
            interval=interval,
            fast_tap_pt=fast_tap_pt,
            tap_every=tap_every,
        )
    dst_p = Path(dst)
    deadline = time.monotonic() + max(0.05, float(timeout))
    last_tap = 0.0
    last_res = None
    while True:
        adb_obj.screenshot(dst_p)
        last_res = predicate(dst_p)
        if last_res:
            return dst_p, last_res
        now = time.monotonic()
        if now >= deadline:
            return dst_p, last_res
        if fast_tap_pt is not None and now - last_tap >= tap_every:
            fast_tap(adb_obj, fast_tap_pt[0], fast_tap_pt[1])
            last_tap = time.monotonic()
        sleep_for = min(interval, max(0.01, deadline - time.monotonic()))
        if sleep_for > 0:
            time.sleep(sleep_for)
