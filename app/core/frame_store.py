"""进程内共享帧缓存（RAM FrameStore）与按需落盘开关。

设计目标：
1. 默认开启「纯内存流转」(`save_screenshots=False`)：MuMu 12 IPC 抓到的 RGB 帧直接进内存，
   全程 0 PNG 编码、0 磁盘写入，所有既有以 `Path` 传图的模块无缝命中内存帧。
2. 兼容全部离线测试与真机排错：
   - 若外部向磁盘写入了更新的文件（`disk_mtime > cache_ts + 0.05`），自动优先读磁盘；
   - 出错/卡住时调用 `save_png(path, dst)` 立刻从内存落盘 1 张现场图供排查；
   - 开启「保存过程截图」后，每次 `screenshot` 也会同步落盘。
"""

from __future__ import annotations

import os
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

_MAX_ENTRIES = 48
_LOCK = threading.RLock()


@dataclass
class _FrameEntry:
    rgb: np.ndarray
    bgr: np.ndarray | None
    ts: float


_STORE: OrderedDict[str, _FrameEntry] = OrderedDict()
_LAST_KEY: str | None = None
_SAVE_SCREENSHOTS: bool = False


def _norm_key(path: str | Path) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def get_save_screenshots() -> bool:
    env = os.environ.get("UMAAUTO_SAVE_SHOTS")
    if env is not None and env.strip() != "":
        return env.strip().lower() in ("1", "true", "yes", "on")
    return _SAVE_SCREENSHOTS


def set_save_screenshots(enabled: bool) -> None:
    global _SAVE_SCREENSHOTS
    _SAVE_SCREENSHOTS = bool(enabled)


def put_rgb(path: str | Path, rgb: np.ndarray) -> np.ndarray:
    """存入 RGB uint8 连续数组并刷新 LRU。"""
    global _LAST_KEY
    arr = np.ascontiguousarray(rgb, dtype=np.uint8)
    key = _norm_key(path)
    now = time.time()
    with _LOCK:
        _STORE[key] = _FrameEntry(rgb=arr, bgr=None, ts=now)
        _STORE.move_to_end(key)
        _LAST_KEY = key
        while len(_STORE) > _MAX_ENTRIES:
            _STORE.popitem(last=False)
    return arr


def put_bgr(path: str | Path, bgr: np.ndarray) -> np.ndarray:
    """存入 BGR uint8 连续数组（懒转 RGB）。"""
    arr_bgr = np.ascontiguousarray(bgr, dtype=np.uint8)
    rgb = np.ascontiguousarray(arr_bgr[:, :, ::-1])
    key = _norm_key(path)
    now = time.time()
    global _LAST_KEY
    with _LOCK:
        _STORE[key] = _FrameEntry(rgb=rgb, bgr=arr_bgr, ts=now)
        _STORE.move_to_end(key)
        _LAST_KEY = key
        while len(_STORE) > _MAX_ENTRIES:
            _STORE.popitem(last=False)
    return arr_bgr


def _get_entry(path: str | Path) -> _FrameEntry | None:
    key = _norm_key(path)
    with _LOCK:
        entry = _STORE.get(key)
        if entry is None:
            return None
        # 若磁盘文件比缓存更新（例如离线测试覆写了同名文件），放弃旧缓存改读磁盘
        try:
            st = os.stat(path)
            if st.st_mtime > entry.ts + 0.05:
                _STORE.pop(key, None)
                return None
        except OSError:
            pass
        _STORE.move_to_end(key)
        return entry


def get_rgb(path: str | Path) -> np.ndarray | None:
    entry = _get_entry(path)
    return None if entry is None else entry.rgb


def get_bgr(path: str | Path) -> np.ndarray | None:
    entry = _get_entry(path)
    if entry is None:
        return None
    if entry.bgr is None:
        entry.bgr = np.ascontiguousarray(entry.rgb[:, :, ::-1])
    return entry.bgr


def has_frame(path: str | Path) -> bool:
    return _get_entry(path) is not None


def exists(path: str | Path) -> bool:
    return has_frame(path) or Path(path).exists()


def copy_frame(src: str | Path, dst: str | Path) -> bool:
    """在内存中复制一帧到新路径 key（若启用了存图或源在磁盘则按需落盘）。"""
    rgb = get_rgb(src)
    if rgb is not None:
        put_rgb(dst, rgb)
        if get_save_screenshots():
            save_png(dst, dst)
        return True
    src_p = Path(src)
    if src_p.exists():
        dst_p = Path(dst)
        dst_p.parent.mkdir(parents=True, exist_ok=True)
        dst_p.write_bytes(src_p.read_bytes())
        return True
    return False


def open_pil(path: str | Path) -> Image.Image:
    """优先从内存返回 RGB PIL.Image，未命中再回退磁盘 Image.open。"""
    rgb = get_rgb(path)
    if rgb is not None:
        return Image.fromarray(rgb, mode="RGB")
    with Image.open(path) as im:
        return im.convert("RGB")


def read_rgb(path: str | Path) -> np.ndarray:
    rgb = get_rgb(path)
    if rgb is not None:
        return rgb
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"))


def read_bgr(path: str | Path) -> np.ndarray | None:
    bgr = get_bgr(path)
    if bgr is not None:
        return bgr
    try:
        buf = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    if buf.size == 0:
        return None
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def get_last_rgb() -> np.ndarray | None:
    with _LOCK:
        if _LAST_KEY and _LAST_KEY in _STORE:
            return _STORE[_LAST_KEY].rgb
    return None


def save_png(src: str | Path | None, dst: str | Path | None = None) -> Path | None:
    """将内存帧（或最新帧）落盘为 PNG；成功返回目标 Path。"""
    rgb: np.ndarray | None = None
    if src is not None:
        rgb = get_rgb(src)
    if rgb is None:
        rgb = get_last_rgb()
    target = Path(dst if dst is not None else (src or ""))
    if not str(target):
        return None
    if rgb is not None:
        target.parent.mkdir(parents=True, exist_ok=True)
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        ok, enc = cv2.imencode(".png", bgr, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        if ok:
            target.write_bytes(enc.tobytes())
            return target
        Image.fromarray(rgb, mode="RGB").save(target)
        return target
    if src is not None and Path(src).exists():
        if _norm_key(src) != _norm_key(target):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(Path(src).read_bytes())
        return target
    return None


def clear() -> None:
    global _LAST_KEY
    with _LOCK:
        _STORE.clear()
        _LAST_KEY = None
