"""比赛「賽前詳情」界面的两个按钮：觀看結果（跳过演出）/ 前往競賽。

抄自 MaaUma-Base 0.4.25（GNU GPL v3）：
* `core/auto_trainer/racing/classifier_entry.py::..._preview_actions`（第 300~365 行）
  —— 左右两个按钮的 ROI 与颜色判据：
      left  = hsv[0.875~0.955H, 0.18~0.50W]      （觀看結果，白底棕字）
      right = hsv[0.875~0.955H, 0.50~0.82W]      （前往競賽，绿底）
    可用（enabled）：left_white > 0.42 且 left_brown > 0.04 且 right_green > 0.35 且 right_white < 0.20
    锁定（locked）：  left_gray > 0.45 且 left_white < 0.10 且 left_green < 0.10 且 right_green > 0.35
  位置：view_result = (0.351W, 0.919H)，go_to_race = 底部中间绿色按钮（兜底 (0.65W, 0.919H)）
* `advance/.../stage_preview.py:130~146` —— 决策：
    允许快速看结果且 left 没锁 → **点「觀看結果」**（跳过 45 秒演出）
    left 锁着（灰）→ 只能点「前往競賽」；两者都不允许 → 停手

用户确认（2026-12-12）：赛前界面「觀看結果」能点就直接点它。

本模块只读图，不碰 adb。
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def _hsv(shot: str | Path) -> np.ndarray:
    from app.core import frame_store
    rgb = frame_store.read_rgb(shot)
    if rgb.shape[:2] != (1280, 720):
        rgb = cv2.resize(rgb, (720, 1280), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)


def _ratio(patch: np.ndarray, mask: np.ndarray) -> float:
    return float(mask.mean()) if patch.size else 0.0


def preview_actions(shot: str | Path) -> dict:
    """认出「賽前詳情」的两个按钮。

    返回 {"ok": bool, "view_result": (x,y), "go_to_race": (x,y), "locked": bool, "detail": {...}}
    """
    hsv = _hsv(shot)
    h, w = hsv.shape[:2]
    left = hsv[int(h * 0.875) : int(h * 0.955), int(w * 0.18) : int(w * 0.50)]
    right = hsv[int(h * 0.875) : int(h * 0.955), int(w * 0.50) : int(w * 0.82)]
    if left.size == 0 or right.size == 0:
        return {"ok": False, "reason": "image_too_small"}

    def white(p):
        return _ratio(p, (p[:, :, 1] < 60) & (p[:, :, 2] > 200))

    def brown(p):
        return _ratio(p, (p[:, :, 0] >= 5) & (p[:, :, 0] <= 30)
                      & (p[:, :, 1] > 60) & (p[:, :, 2] > 60) & (p[:, :, 2] < 170))

    def green(p):
        return _ratio(p, (p[:, :, 0] >= 38) & (p[:, :, 0] <= 92)
                      & (p[:, :, 1] > 70) & (p[:, :, 2] > 80))

    def gray(p):
        return _ratio(p, (p[:, :, 1] < 60) & (p[:, :, 2] > 80) & (p[:, :, 2] < 210))

    detail = {"left_white": round(white(left), 3), "left_brown": round(brown(left), 3),
              "left_green": round(green(left), 3), "left_gray": round(gray(left), 3),
              "right_green": round(green(right), 3), "right_white": round(white(right), 3)}

    enabled = (detail["left_white"] > 0.42 and detail["left_brown"] > 0.04
               and detail["right_green"] > 0.35 and detail["right_white"] < 0.20)
    locked = (detail["left_gray"] > 0.45 and detail["left_white"] < 0.10
              and detail["left_green"] < 0.10 and detail["right_green"] > 0.35)
    if not enabled and not locked:
        return {"ok": False, "reason": "not_race_preview", "detail": detail}

    go = _bottom_green_center(hsv) or (int(w * 0.65), int(h * 0.919))
    return {
        "ok": True,
        "view_result": (int(w * 0.351), int(h * 0.919)),
        "go_to_race": go,
        "locked": bool(locked and not enabled),
        "detail": detail,
    }


def _bottom_green_center(hsv: np.ndarray, min_y_ratio: float = 0.86) -> tuple[int, int] | None:
    """底部那个绿色大按钮（前往競賽）的中心——兜底用。"""
    h, w = hsv.shape[:2]
    band = hsv[int(h * min_y_ratio) : int(h * 0.98), :]
    if band.size == 0:
        return None
    green = ((band[:, :, 0] >= 38) & (band[:, :, 0] <= 92)
             & (band[:, :, 1] > 90) & (band[:, :, 2] > 120)).astype(np.uint8)
    n, _, stats, cent = cv2.connectedComponentsWithStats(green, 8)
    best = None
    for i in range(1, n):
        bw, bh, area = int(stats[i][2]), int(stats[i][3]), int(stats[i][4])
        if bw >= 120 and 40 <= bh <= 120 and area >= 4000:
            if best is None or area > best[0]:
                best = (area, int(cent[i][0]), int(cent[i][1]) + int(h * min_y_ratio))
    return (best[1], best[2]) if best else None
