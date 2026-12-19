"""因子繼承（經典級/資深級 4月前半 的那个过场）的识别与推进。

**抄 MaaUma**：`pacer/backend/core/auto_trainer/advance/handlers/settlement_goals.py`
里的 `_inheritance_factor_confirm_button()`：

* 这个过场画面是「金色光球 + 底部 SKIP ▶▶ / 縮短版」；
* 判据是**光球内部**（x 285~435、y 970~1125 这块 ROI）的橙色占比 > 0.80，
  同时底部那个 SKIP 按钮存在（`_bottom_skip_state` 能判出 on/off）；
* 满足时 MaaUma 点的是 **(文宽*0.5, 文高*1047/1280) = (360, 1047)** —— **不是** 点 SKIP 按钮。
  （2026-12-14 实测：点 SKIP 只会把按钮在 on/off 之间来回拨、画面推进不了；
    点 (360,1047) 一下就进下一幕，再点几次就回到主界面。）

所以这里只做两件事：`is_scene()` 判断在不在这个过场，`advance_point()` 给出该点的位置。
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

# 720×1280 基准
ORB_ROI = (285, 970, 435, 1125)      # 光球内部（不含金色衣服/粒子）
ADVANCE_POINT = (360, 1047)          # MaaUma 点这里推进
SKIP_BTN_ROI = (140, 1230, 330, 1268)  # 底部「SKIP ▶▶」/「SKIP OFF」


def orb_ratio(shot: str | Path) -> float:
    from app.core import frame_store
    img = frame_store.read_rgb(shot)
    h, w = img.shape[:2]
    x0, y0, x1, y1 = ORB_ROI
    crop = img[int(y0 * h / 1280): int(y1 * h / 1280), int(x0 * w / 720): int(x1 * w / 720)]
    if crop.size == 0:
        return 0.0
    hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    orange = ((hsv[:, :, 0] >= 8) & (hsv[:, :, 0] <= 40)
              & (hsv[:, :, 1] > 110) & (hsv[:, :, 2] > 180))
    return float(orange.mean())


def skip_present(shot: str | Path) -> bool:
    """底部 SKIP 按钮在不在（绿色底 + 白字，位置固定）。"""
    from app.core import frame_store
    img = frame_store.read_rgb(shot)
    h, w = img.shape[:2]
    x0, y0, x1, y1 = SKIP_BTN_ROI
    crop = img[int(y0 * h / 1280): int(y1 * h / 1280), int(x0 * w / 720): int(x1 * w / 720)]
    if crop.size == 0:
        return False
    hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    green = (hsv[:, :, 0] >= 35) & (hsv[:, :, 0] <= 95) & (hsv[:, :, 1] > 90) & (hsv[:, :, 2] > 120)
    return float(green.mean()) > 0.25


def is_scene(shot: str | Path) -> bool:
    """在「因子繼承」过场里：光球占比够高 + 底部有 SKIP 按钮。"""
    return orb_ratio(shot) > 0.80 and skip_present(shot)


def advance_point() -> tuple[int, int]:
    return ADVANCE_POINT
