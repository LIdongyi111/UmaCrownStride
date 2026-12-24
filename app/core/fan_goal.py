"""粉丝目标 & 「目標粉絲數不足」弹窗。

参考实现（MaaUma-Base 0.4.25，只读）
------------------------------------
* `core/auto_trainer/larc_fan_goal.py` —— 从**主菜单已经读到的文本**里抓粉丝缺口
  （它那边是「参赛条件剩余 N 人」），注释写着 `no OCR`；本项目用 OCR 读同一块区域，
  因为台服这行是「達成條件 還剩 2,571人」。
* `core/auto_trainer/racing/classifier_entry.py:34` —— 这个弹窗的**文本特征**：
  `目标粉丝数不足` / `距离目标期限还剩 N 回合` / `通过参赛获得粉丝吧` / `前往赛事`，
  并要求 `赛事详情`、`要参加比赛吗` **不出现**（避免把别的弹窗认成它）。
* `core/auto_trainer/advance/handlers/larc_career.py:274` —— 处理方式：
  ```
  # This automatic reminder overlays the home menu. Cancel it so the
  # next fresh home observation can measure the actual fan shortfall.
  ```
  也就是**点「取消」**，点左按钮 x = 屏宽×0.279。MaaUma 不会因为这个弹窗去比赛；
  粉丝能不能补上是由赛程/条件事件决定的另一条路线。

本模块只做两件事：
1. `read_goal(shot)`：读主界面目标卡的「累積 N 名粉絲 / 達成條件 還剩 X 人」→ 粉丝缺口
2. `dismiss(adb, shot)`：认出这个弹窗就点「取消」（点之前先确认「前往競賽」绿按钮在，
   位置按 MaaUma 的 x = 屏宽×0.279 算，不用写死）
"""

from __future__ import annotations

from pathlib import Path

from app.core import uaf

# 主界面目标卡：上面一行「累積5000名粉絲」，下面一行「達成條件 還剩 2,571人」
GOAL_BOX = (150, 78, 665, 140)
# 弹窗：标题区 / 按钮行（实测 OCR 分别读得出「目標粉絲數不足」和「前往競賽」）
WARN_TITLE_BOX = (50, 290, 680, 430)
WARN_BUTTON_BOX = (50, 830, 680, 970)
CANCEL_X_RATIO = 0.279   # 抄 MaaUma：取消按钮在屏宽 27.9% 处


def _lines(shot: Path, box: tuple[int, int, int, int], scale: int = 2) -> list[str]:
    try:
        from app.core.ocr import ocr_region

        return [line.text for line in ocr_region(shot, box, scale)]
    except Exception:  # noqa: BLE001 —— 没装 OCR 就当读不到
        return []


def _digits(text: str) -> int | None:
    """把「2，571人」「3,571」之类解析成整数（两种千分位都处理）。"""
    import re

    cleaned = text.replace("，", "").replace(",", "").replace(" ", "")
    match = re.search(r"\d{1,6}", cleaned)
    return int(match.group()) if match else None


def read_goal(shot: Path) -> dict:
    """读目标卡的粉丝缺口，返回 {"target": int|None, "remaining": int|None, "ok": bool}。"""
    lines = _lines(shot, GOAL_BOX, scale=3)
    target = remaining = None
    _target_markers = ("名粉絲", "名粉丝", "名以上粉絲", "名以上粉丝", "粉絲數達到", "粉丝数达到")
    _rem_markers = ("還剩", "还剩", "剩餘", "剩余")
    for text in lines:
        compact_t = text.replace(" ", "")
        if any(k in compact_t for k in _target_markers):
            target = _digits(compact_t.replace("累積", "").replace("累积", "").replace("获得", "").replace("獲得", ""))
        if any(k in compact_t for k in _rem_markers):
            # 同一行常为「达成条件 剩余 1,664人」，截取标记词之后的数字
            tail = compact_t
            for k in _rem_markers:
                if k in tail:
                    tail = tail.split(k, 1)[1]
                    break
            val_here = _digits(tail)
            if val_here is not None:
                remaining = val_here
    # 「2，571人」常被拆成多行（国服常在中间夹一个「详」字）：數字 + 「達成條件還剩」/「达成条件剩余」
    if remaining is None:
        for i, text in enumerate(lines):
            if "達成條件" in text or "达成条件" in text:
                for j in (i, i - 1, i + 1, i + 2):
                    if 0 <= j < len(lines) and not any(k in lines[j] for k in _target_markers):
                        value = _digits(lines[j])
                        if value is not None:
                            remaining = value
                            break
    if remaining is None and target is not None:
        for text in lines:
            if "人" in text and not any(k in text for k in _target_markers):
                value = _digits(text)
                if value is not None:
                    remaining = value
                    break
    # 只有「累積/获得 N 名粉絲」（target > 0）才是粉丝目标；比赛目标卡没有这个 target。
    return {"target": target, "remaining": remaining,
            "ok": remaining is not None, "is_fan": target is not None and target > 0, "lines": lines}


def warning(shot: Path) -> dict:
    """是不是「目標粉絲數不足 / 目标粉丝数不足」提醒弹窗（兼容国服简中与台服繁中）。"""
    title = "".join(_lines(shot, WARN_TITLE_BOX, scale=2)).replace(" ", "")
    buttons = "".join(_lines(shot, WARN_BUTTON_BOX, scale=2)).replace(" ", "")
    combined = title + buttons
    present = (
        any(k in title for k in ("目標粉絲數不足", "目标粉丝数不足", "粉絲數不足", "粉丝数不足", "目標粉絲數未達到", "粉丝数未达到"))
        and any(k in buttons for k in ("前往競賽", "前往赛事", "前往比赛", "前往比賽"))
        and not any(k in combined for k in ("賽事詳情", "赛事详情", "要參加比賽嗎", "要参加比赛吗"))
    )
    return {"present": present, "title": title, "buttons": buttons}


def cancel_point(shot: Path) -> tuple[int, int] | None:
    """取消按钮的位置：x = 屏宽×0.279（抄 MaaUma），y 跟绿色「前往競賽」按钮同高。"""
    green = uaf.find_green_button(shot)
    if green is None:
        return None
    try:
        from PIL import Image

        from app.core import frame_store
        width = frame_store.read_rgb(shot).shape[1]
    except Exception:  # noqa: BLE001
        width = 720
    return int(round(width * CANCEL_X_RATIO)), int(green[1])


def dismiss(adb, shot: Path) -> bool:
    """如果这个弹窗在，就点「取消」并确认它消失。返回是否真的处理了。"""
    if not warning(shot)["present"]:
        return False
    point = cancel_point(shot)
    if point is None:
        print("[warn] 粉丝不足弹窗在，但找不到「前往競賽」绿按钮 → 不敢点，停手")
        return False
    print(f"[fan] 粉丝不足提醒弹窗 → 点「取消」{point}")
    adb.tap(*point, settle=1.6)
    adb.screenshot(shot)
    gone = not warning(shot)["present"]
    print(f"[fan] 弹窗{'已关闭' if gone else '还在'}")
    return gone
