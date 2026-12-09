"""adb 封装：截图 / 点击 / 滑动，全部走 MuMu 自带的 adb.exe。"""

from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass
class AdbConfig:
    path: str = r"E:\MuMu Player 12-1\shell\adb.exe"
    serial: str = "127.0.0.1:16384"
    timeout: int = 30


class Adb:
    def __init__(self, cfg: AdbConfig | None = None):
        self.cfg = cfg or AdbConfig()
        self._connected = False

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
    def screenshot(self, dst: str | Path) -> Path:
        """截图存到 dst（PNG）。"""
        self.ensure_connected()
        dst = Path(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        proc = self._run("exec-out", "screencap", "-p", timeout=60)
        data = proc.stdout or b""
        if not data.startswith(b"\x89PNG"):
            raise RuntimeError(f"截图失败，前 16 字节: {data[:16]!r}")
        dst.write_bytes(data)
        return dst

    def tap(self, x: int, y: int, settle: float = 0.6) -> None:
        self.ensure_connected()
        self._run("shell", "input", "tap", str(int(x)), str(int(y)))
        if settle:
            time.sleep(settle)

    def swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int = 300) -> None:
        self.ensure_connected()
        self._run(
            "shell", "input", "swipe",
            str(int(x1)), str(int(y1)), str(int(x2)), str(int(y2)), str(int(ms)),
        )

    def resolution(self) -> tuple[int, int]:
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
