"""MuMu 12 原生极速 IPC 驱动（external_renderer_ipc.dll）。

能力：
1. 共享内存截屏 `nemu_capture_display`：720×1280 单帧约 2.6~4ms（比 adb screencap 快 ~180 倍）；
   MuMu 12 输出 OpenGL 倒置 RGBA，本模块统一翻转并转为连续 RGB ndarray。
2. 原生触控 `nemu_input_event_touch_down / up`：点击耗时 ~2~25ms（无需每次起 adb.exe 子进程）。
3. 自动定位 MuMu 12 安装根目录与实例索引（由 `127.0.0.1:<port>` 推算 `(port - 16384) // 32`）；
   找不到 DLL 或连接失败时由上层 `Adb` 无感降级回标准 ADB。
"""

from __future__ import annotations

import atexit
import contextlib
import ctypes
import os
import re
import sys
import threading
import time
from pathlib import Path

import numpy as np

_PORT_RE = re.compile(r":(\d+)$")


@contextlib.contextmanager
def _silence_c_stdout():
    """屏蔽 MuMu external_renderer_ipc.dll 往 C stdout 刷屏的 `x: ..., after convert...` 调试输出。"""
    saved_fd: int | None = None
    devnull_fd: int | None = None
    try:
        try:
            sys.stdout.flush()
        except Exception:  # noqa: BLE001
            pass
        saved_fd = os.dup(1)
        devnull_fd = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull_fd, 1)
    except OSError:
        if saved_fd is not None:
            try:
                os.close(saved_fd)
            except OSError:
                pass
            saved_fd = None
        if devnull_fd is not None:
            try:
                os.close(devnull_fd)
            except OSError:
                pass
            devnull_fd = None
    try:
        yield
    finally:
        if saved_fd is not None:
            try:
                os.dup2(saved_fd, 1)
            except OSError:
                pass
            try:
                os.close(saved_fd)
            except OSError:
                pass
        if devnull_fd is not None:
            try:
                os.close(devnull_fd)
            except OSError:
                pass

_DLL_REL_CANDIDATES = (
    Path("nx_main") / "sdk" / "external_renderer_ipc.dll",
    Path("nx_device") / "12.0" / "shell" / "sdk" / "external_renderer_ipc.dll",
    Path("shell") / "sdk" / "external_renderer_ipc.dll",
    Path("sdk") / "external_renderer_ipc.dll",
)

_COMMON_ROOTS = (
    r"E:\MuMu Player 12-1",
    r"C:\Program Files\Netease\MuMuPlayer-12.0",
    r"C:\Program Files\Netease\MuMu Player 12",
    r"D:\Program Files\Netease\MuMuPlayer-12.0",
    r"D:\Program Files\Netease\MuMu Player 12",
    r"E:\Program Files\Netease\MuMuPlayer-12.0",
    r"E:\Program Files\Netease\MuMu Player 12",
)


def parse_instance_index(serial: str | None) -> int:
    """从 ADB serial（如 127.0.0.1:16384）推导 MuMu 12 实例序号（16384->0, 16416->1 ...）。"""
    env_idx = os.environ.get("UMAAUTO_MUMU_INDEX")
    if env_idx is not None and env_idx.strip().isdigit():
        return int(env_idx.strip())
    if not serial:
        return 0
    m = _PORT_RE.search(serial.strip())
    if not m:
        return 0
    port = int(m.group(1))
    if 16384 <= port < 16384 + 32 * 64 and (port - 16384) % 32 == 0:
        return (port - 16384) // 32
    return 0


def discover_mumu_root(adb_path: str | Path | None = None) -> tuple[Path, Path] | None:
    """返回 `(mumu_root, dll_path)`；找不到则返回 None。"""
    candidates: list[Path] = []
    env_root = os.environ.get("UMAAUTO_MUMU_ROOT")
    if env_root:
        candidates.append(Path(env_root))
    if adb_path:
        p = Path(adb_path)
        for anc in (p.parent.parent, p.parent.parent.parent, p.parent):
            if anc not in candidates:
                candidates.append(anc)
    for raw in _COMMON_ROOTS:
        cp = Path(raw)
        if cp not in candidates:
            candidates.append(cp)

    for root in candidates:
        if not root.exists():
            continue
        for rel in _DLL_REL_CANDIDATES:
            dll = root / rel
            if dll.is_file():
                return root, dll
    return None


def rgba_bottom_up_to_rgb(buf: bytes | bytearray | memoryview | np.ndarray, width: int, height: int) -> np.ndarray:
    """将 MuMu OpenGL 倒置 RGBA 缓冲转为标准顶向下连续 RGB uint8 数组。"""
    rgba = np.frombuffer(buf, dtype=np.uint8, count=width * height * 4).reshape((height, width, 4))
    return np.ascontiguousarray(rgba[::-1, :, :3])


class MuMuIpc:
    """MuMu 12 原生共享内存截屏与触控句柄。"""

    def __init__(
        self,
        mumu_root: str | Path,
        dll_path: str | Path,
        *,
        instance_index: int = 0,
        display_id: int = 0,
    ) -> None:
        self.mumu_root = Path(mumu_root)
        self.dll_path = Path(dll_path)
        self.instance_index = int(instance_index)
        self.display_id = int(display_id)
        self._lock = threading.RLock()
        self._cid: int = 0
        self._w: int = 0
        self._h: int = 0
        self._buf = None
        self._buf_size: int = 0
        self._has_touch: bool = False
        self._lib = self._load_dll(self.dll_path)
        self._connect()
        atexit.register(self.close)

    @staticmethod
    def _load_dll(dll_path: Path):
        lib = ctypes.CDLL(str(dll_path))
        lib.nemu_connect.argtypes = [ctypes.c_wchar_p, ctypes.c_int]
        lib.nemu_connect.restype = ctypes.c_int
        lib.nemu_disconnect.argtypes = [ctypes.c_int]
        lib.nemu_disconnect.restype = None
        lib.nemu_capture_display.argtypes = [
            ctypes.c_int,
            ctypes.c_uint,
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),
            ctypes.c_void_p,
        ]
        lib.nemu_capture_display.restype = ctypes.c_int
        if hasattr(lib, "nemu_input_event_touch_down") and hasattr(lib, "nemu_input_event_touch_up"):
            lib.nemu_input_event_touch_down.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
            lib.nemu_input_event_touch_down.restype = ctypes.c_int
            lib.nemu_input_event_touch_up.argtypes = [ctypes.c_int, ctypes.c_int]
            lib.nemu_input_event_touch_up.restype = ctypes.c_int
        return lib

    def _connect(self) -> None:
        with self._lock:
            with _silence_c_stdout():
                cid = int(self._lib.nemu_connect(str(self.mumu_root), self.instance_index))
            if cid <= 0:
                raise RuntimeError(
                    f"nemu_connect 失败 (root={self.mumu_root}, idx={self.instance_index}, rc={cid})"
                )
            self._cid = cid
            self._has_touch = hasattr(self._lib, "nemu_input_event_touch_down") and hasattr(
                self._lib, "nemu_input_event_touch_up"
            )
            self._probe_size()

    def _probe_size(self) -> tuple[int, int]:
        w = ctypes.c_int(0)
        h = ctypes.c_int(0)
        rc = int(self._lib.nemu_capture_display(self._cid, self.display_id, 0, ctypes.byref(w), ctypes.byref(h), None))
        if rc != 0 or w.value <= 0 or h.value <= 0:
            raise RuntimeError(f"nemu_capture_display 探查分辨率失败: rc={rc}, w={w.value}, h={h.value}")
        self._w, self._h = int(w.value), int(h.value)
        need = self._w * self._h * 4
        if self._buf is None or self._buf_size != need:
            self._buf = (ctypes.c_ubyte * need)()
            self._buf_size = need
        return self._w, self._h

    @property
    def connected(self) -> bool:
        return self._cid > 0

    @property
    def has_touch(self) -> bool:
        return self._has_touch and self._cid > 0

    def capture_rgb(self) -> np.ndarray:
        """抓取当前显示画面，返回顶向下连续 RGB uint8 (H, W, 3)。"""
        with self._lock:
            if self._cid <= 0:
                self._connect()
            w = ctypes.c_int(self._w)
            h = ctypes.c_int(self._h)
            rc = int(
                self._lib.nemu_capture_display(
                    self._cid, self.display_id, self._buf_size, ctypes.byref(w), ctypes.byref(h), self._buf
                )
            )
            if rc != 0 or w.value != self._w or h.value != self._h:
                # 可能发生了横竖屏切换（例如 UAF 横屏演唱会 1280×720），重探分辨率再抓一次
                self._probe_size()
                w = ctypes.c_int(self._w)
                h = ctypes.c_int(self._h)
                rc = int(
                    self._lib.nemu_capture_display(
                        self._cid, self.display_id, self._buf_size, ctypes.byref(w), ctypes.byref(h), self._buf
                    )
                )
                if rc != 0:
                    raise RuntimeError(f"nemu_capture_display 截屏失败: rc={rc}")
            return rgba_bottom_up_to_rgb(self._buf, self._w, self._h)

    def tap(self, x: int, y: int, *, hold_ms: int = 24) -> bool:
        """走 MuMu 原生触控点击；成功返回 True（屏蔽 DLL 调试刷屏）。"""
        with self._lock:
            if not self.has_touch:
                return False
            with _silence_c_stdout():
                rc1 = int(self._lib.nemu_input_event_touch_down(self._cid, self.display_id, int(x), int(y)))
            if rc1 != 0:
                return False
            if hold_ms > 0:
                time.sleep(hold_ms / 1000.0)
            with _silence_c_stdout():
                rc2 = int(self._lib.nemu_input_event_touch_up(self._cid, self.display_id))
            return rc2 == 0

    def swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int = 240) -> bool:
        """走 MuMu 原生触控平滑滑动；成功返回 True。"""
        with self._lock:
            if not self.has_touch:
                return False
            steps = max(6, min(28, int(ms // 14)))
            dt = max(0.008, (ms / 1000.0) / steps)
            for k in range(steps + 1):
                t = k / steps
                cx = int(round(x1 + (x2 - x1) * t))
                cy = int(round(y1 + (y2 - y1) * t))
                with _silence_c_stdout():
                    rc = int(self._lib.nemu_input_event_touch_down(self._cid, self.display_id, cx, cy))
                if rc != 0:
                    with _silence_c_stdout():
                        self._lib.nemu_input_event_touch_up(self._cid, self.display_id)
                    return False
                if k < steps:
                    time.sleep(dt)
            with _silence_c_stdout():
                rc_up = int(self._lib.nemu_input_event_touch_up(self._cid, self.display_id))
            return rc_up == 0

    def close(self) -> None:
        with self._lock:
            if self._cid > 0:
                try:
                    self._lib.nemu_disconnect(self._cid)
                except Exception:  # noqa: BLE001
                    pass
                self._cid = 0


def try_create_mumu_ipc(adb_path: str | Path | None = None, serial: str | None = None) -> MuMuIpc | None:
    """尽力建立 MuMu 12 IPC 连接；环境变量禁用或环境不支持时安静返回 None。"""
    if os.environ.get("UMAAUTO_DISABLE_MUMU_IPC", "").strip().lower() in ("1", "true", "yes"):
        return None
    found = discover_mumu_root(adb_path)
    if found is None:
        return None
    root, dll = found
    idx = parse_instance_index(serial)
    try:
        return MuMuIpc(root, dll, instance_index=idx)
    except Exception:  # noqa: BLE001
        return None
