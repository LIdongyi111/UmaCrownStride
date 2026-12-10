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

BAR_ROI = (228, 158, 578, 166)  # 抄 MaaUma larc_vitality_preview._ROI：条子中间那一条带
REMAIN_BOX = (30, 45, 130, 140)  # 左上「剩餘 N 回合」的大数字区


def _runs(labels):
    import numpy as np

    edges = np.r_[0, np.flatnonzero(labels[1:] != labels[:-1]) + 1, len(labels)]
    return [(int(a), int(b), int(labels[a])) for a, b in zip(edges[:-1], edges[1:])]


def vital(shot: str | Path) -> dict:
    """体力条：抄 MaaUma `pacer/backend/core/auto_trainer/larc_vitality_preview.py`。

    关键认识（之前我读错就是漏了这条）：条子分三段——
      · 亮色彩虹 = 现在真正剩下的体力（normal）
      · **深褐 = 这次训练要扣掉的量**（cost），它还属于「现在」，不是空的
      · 淡色 = 训练会回复的量（recovery，只有智训练才有）
    所以「当前体力」= (normal + cost) / 条宽，「训练后」= normal / 条宽。全部按 HSV 分类：
      empty  S<35  & 95<=V<=140
      normal S>=150 & V>=205
      cost   S>=100 & 85<=V<=185
      recov  30<=S<150 & V>=225
    """
    import cv2
    import numpy as np
    from PIL import Image

    rgb = np.asarray(Image.open(shot).convert("RGB"))
    if rgb.shape[:2] != (1280, 720):
        return {"value": None, "after": None, "ok": False, "why": "not_720x1280"}
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    x1, y1, x2, y2 = BAR_ROI
    crop = bgr[y1:y2, x1:x2]
    profile = np.median(crop, axis=0).astype(np.uint8)
    hsv = cv2.cvtColor(profile[None], cv2.COLOR_BGR2HSV)[0]
    sat, val = hsv[:, 1], hsv[:, 2]
    labels = np.zeros(len(profile), dtype=np.uint8)
    labels[(sat < 35) & (val >= 95) & (val <= 140)] = 1
    labels[(sat >= 150) & (val >= 205)] = 2
    labels[(sat >= 100) & (val >= 85) & (val <= 185)] = 3
    labels[(sat >= 30) & (sat < 150) & (val >= 225)] = 4

    end = next((a for a, b, kind in _runs(labels) if kind == 0 and b - a >= 3), None)
    if end is None or not 265 <= end <= 340:
        return {"value": None, "after": None, "ok": False, "why": f"bar_geometry_unrecognized(end={end})"}
    body = labels[:end].copy()
    for a, b, kind in _runs(body):
        if kind == 0:
            body[a:b] = body[a - 1] if a else body[b]
    normal = int(np.count_nonzero(body == 2))
    cost = int(np.count_nonzero(body == 3))
    recovery = int(np.count_nonzero(body == 4))
    if normal + cost + recovery == 0:
        return {"value": None, "after": None, "ok": False, "why": "no_segments"}
    # UAF 剧本：智力训练**也扣体力、不回复**（用户确认），所以淡色段（MaaUma 里的 recovery）
    # 在 UAF 一律按「要扣掉的量」算，并进 cost。
    cost += recovery
    now = round(100 * (normal + cost) / end, 1)
    after = round(100 * normal / end, 1)
    return {"value": now, "after": after, "ok": True, "why": "",
            "normal": normal, "cost": cost, "recovery": recovery, "width": int(end)}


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
