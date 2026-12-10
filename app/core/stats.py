"""训练页顶部状态：体力（血条）与「剩餘 N 回合」。

体力条：x≈235~500、y≈150~175 的一条彩虹渐变，**有体力=高饱和亮色，没体力=深褐**。
所以逐列判「亮」还是「褐」，左侧连续亮的部分占整条的比例 ×100 就是当前体力（上限 100）。
（UmaAi 对应实现在 `pacer/backend/core/auto_trainer/larc_vitality_preview.py`，那边是「训练后预估值」，
  我们这边要的是「当前的」，所以只借它的思路：按颜色分段量比例。）

回合：新手级顶部显示「剩餘 N 回合」，此时 turn = 11 − N（用户确认）。出道后这个数含义会变，
所以只在 N ≤ 11 时用，否则返回 None 让调用方保留原值。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

BAR_BOX = (230, 148, 505, 178)  # 体力条：左, 上, 右, 下
REMAIN_BOX = (30, 45, 130, 140)  # 左上「剩餘 N 回合」的大数字区


def _dark_brown(px: np.ndarray) -> bool:
    r, g, b = int(px[0]), int(px[1]), int(px[2])
    return r < 130 and g < 100 and b < 80 and r >= g >= b


def _vivid(px: np.ndarray) -> bool:
    return int(px.max()) >= 150 and (int(px.max()) - int(px.min())) >= 40


def vital(shot: str | Path) -> dict:
    """返回 {"value": 0~100, "max": 100, "ok": bool, "row": y}。

    取条子中间那一行，逐列算亮度：>120 算「有体力」（彩虹段），≤110 算「空」（深褐段）。
    条子左右各内缩 6px 避开圆角白边。
    """
    from PIL import Image

    im = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    x0, y0, x1, y1 = BAR_BOX
    y = (y0 + y1) // 2  # 取条子正中间那一行；别扫全框，否则会选中亮成一片的上下白边
    if y >= im.shape[0]:
        return {"value": None, "max": None, "ok": False, "row": None}
    v = im[y, x0 + 6 : x1 - 6].mean(axis=1)
    width = len(v)
    bright = int((v > 120).sum())
    dark = int((v < 110).sum())
    if dark == 0 and bright < width * 0.5:  # 一片糊、既没亮也没褐 → 不是血条
        return {"value": None, "max": None, "ok": False, "row": y}
    return {"value": int(round(bright / width * 100)), "max": 100, "ok": True, "row": y}


def remaining_turns(shot: str | Path) -> int | None:
    """左上「剩餘 N 回合」的 N（读不出来给 None）。"""
    from app.core.ocr import numbers_in

    nums = [v for v in numbers_in(shot, REMAIN_BOX, scale=4) if 1 <= v <= 11]
    return nums[0] if len(nums) == 1 else None


def turn_from_remaining(n: int | None) -> int | None:
    """新手级：剩餘 N 回合 → turn = 11 − N。出道后不适用，所以只接受 0..11。"""
    if n is None or not (0 <= n <= 11):
        return None
    return 11 - n
