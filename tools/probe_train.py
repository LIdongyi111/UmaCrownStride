"""探针 2：读训练界面 —— 五个格子的「+增益」与「Lv」，并定位「確定」角标。

用法：python tools/probe_train.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2

from app.core import vision
from app.core.adb import Adb, AdbConfig
from app.core.ocr import numbers_in, ocr_region

SHOT = Path(r"F:\UmaAuto\runtime\shot.png")

# 五个训练格子的横向范围（720 宽）
TILE_X = [(25, 155), (160, 290), (292, 422), (425, 555), (558, 690)]
TILE_Y = (1035, 1205)
NAMES = ["速", "耐", "力", "根", "智"]


def find_confirm(shot: vision.Shot) -> int | None:
    """返回「確定」角标所在的格子下标（从左到右 0~4）。"""
    tpl = vision.template("confirm_badge")
    res = cv2.matchTemplate(shot.bgr, tpl, cv2.TM_CCOEFF_NORMED)
    _, score, _, loc = cv2.minMaxLoc(res)
    if score < 0.82:
        return None
    cx = loc[0] + tpl.shape[1] // 2
    for i, (x0, x1) in enumerate(TILE_X):
        if x0 <= cx <= x1:
            return i
    return None


def main():
    adb = Adb(AdbConfig())
    adb.screenshot(SHOT)
    shot = vision.load(SHOT)
    print("界面:", vision.describe(shot))
    if vision.classify(shot) != "training":
        print("当前不在训练界面，退出")
        return

    sel = find_confirm(shot)
    print(f"「確定」在格子: {sel} ({NAMES[sel] if sel is not None else '-'})")

    print("\n--- 五个训练格子 ---")
    for i, (x0, x1) in enumerate(TILE_X):
        box = (x0, TILE_Y[0], x1, TILE_Y[1])
        rows = []
        for ln in ocr_region(SHOT, box):
            rows.append(f"({ln.x},{ln.y}){ln.text}")
        nums = numbers_in(SHOT, box)
        mark = " ◀ 確定" if i == sel else ""
        print(f"{NAMES[i]} 数字={nums}  行={rows}{mark}")


if __name__ == "__main__":
    main()
