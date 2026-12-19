"""界面判定 v2：模板匹配。

先用一张已知的训练界面截图切出锚点模板，再用 matchTemplate 判别当前在哪一屏。
比颜色统计可靠——启动画面那种满屏高饱和也不会误判。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_DIR = ROOT / "data" / "templates"
SCENARIO_DATA_DIR = ROOT / "data" / "scenarios"


@dataclass
class Shot:
    path: Path
    width: int
    height: int
    bgr: np.ndarray | None = None


from app.core import frame_store


def _imread_unicode(path: Path) -> np.ndarray | None:
    """优先命中内存 FrameStore，未命中再走 fromfile + imdecode（兼容中文路径）。"""
    cached = frame_store.get_bgr(path)
    if cached is not None:
        return cached
    try:
        buf = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    if buf.size == 0:
        return None
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def load(path: str | Path) -> Shot:
    p = Path(path)
    arr = _imread_unicode(p)
    if arr is None:
        raise RuntimeError(f"读不到图: {p}")
    h, w = arr.shape[:2]
    return Shot(path=p, width=w, height=h, bgr=arr)


_cache: dict[tuple[str | None, str], np.ndarray] = {}


def template_path(name: str, scenario: str | None = None) -> Path:
    """按「剧本目录优先、通用模板目录兜底」解析模板路径。"""
    if scenario:
        cand = SCENARIO_DATA_DIR / scenario / f"{name}.png"
        if cand.exists():
            return cand
    return TEMPLATE_DIR / f"{name}.png"


def template(name: str, scenario: str | None = None) -> np.ndarray:
    key = (scenario, name)
    if key not in _cache:
        p = template_path(name, scenario=scenario)
        tpl = _imread_unicode(p)
        if tpl is None:
            raise RuntimeError(f"缺模板: {p}")
        _cache[key] = tpl
    return _cache[key]


# 720×1280 竖屏下的固定 UI 模板宽松 ROI（留足 ±70px 余量，模板匹配提速 8~12 倍）
_FIXED_ROI_720: dict[str, tuple[int, int, int, int]] = {
    "vital_bar": (140, 90, 670, 240),
    "class_panel": (0, 210, 260, 650),
    "home_train_btn": (200, 910, 520, 1090),
    "home_race_btn": (0, 960, 720, 1240),
    "tile_row": (0, 990, 720, 1260),
    "confirm_badge": (0, 1040, 720, 1260),
}


def match_score(shot: Shot, name: str, scenario: str | None = None) -> float:
    """返回该模板的最高匹配分（0~1）；720×1280 已知固定位置模板走宽松 ROI 加速。"""
    tpl = template(name, scenario=scenario)
    img = shot.bgr
    roi = _FIXED_ROI_720.get(name) if (shot.width == 720 and shot.height == 1280) else None
    if roi is not None:
        x0, y0, x1, y1 = roi
        sub = img[y0:y1, x0:x1]
        if sub.shape[0] >= tpl.shape[0] and sub.shape[1] >= tpl.shape[1]:
            img = sub
    res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
    return float(res.max())


def scores(shot: Shot) -> dict[str, float]:
    return {
        name: round(match_score(shot, name), 3)
        for name in ("vital_bar", "tile_row", "class_panel", "confirm_badge")
    }


def classify(shot: Shot) -> str:
    s = scores(shot)
    if s["vital_bar"] < 0.75:
        return "unknown"
    # 训练界面：底部挂着「確定」角标（模板匹配对它最敏感）
    if s["confirm_badge"] > 0.82:
        return "training"
    if s["class_panel"] > 0.85:
        return "home"
    return "unknown"


def describe(shot: Shot) -> str:
    return f"{classify(shot)}  " + " ".join(f"{k}={v}" for k, v in scores(shot).items())
