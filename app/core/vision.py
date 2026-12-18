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


def _imread_unicode(path: Path) -> np.ndarray | None:
    """cv2.imread 不认中文路径，走 fromfile + imdecode。"""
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


def match_score(shot: Shot, name: str, scenario: str | None = None) -> float:
    """返回整图里该模板的最高匹配分（0~1）。"""
    tpl = template(name, scenario=scenario)
    res = cv2.matchTemplate(shot.bgr, tpl, cv2.TM_CCOEFF_NORMED)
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
