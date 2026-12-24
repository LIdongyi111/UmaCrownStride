"""友人外出（外出 → 选友人 → 確定 → 事件 → 回主界面）的**读数层**。

抄自 MaaUma-Base 0.4.25 的 `core/larc_outing_reader.py`（GNU GPL v3）：
* 主界面「外出」是橙色按钮，实测在 (210..355, 1090..1190)，点 (280,1125) 或我们的 (320,1090)
* 选人界面（`outing_chooser`）：标题「外出」+ 友人名列 + 「事件進度」+ 五支箭头 + 底部「取消」
  —— 五支箭头 x = **449 / 500 / 550 / 601 / 651**（720 基准），y = **友人名字中心 + 64**；
  蓝色 = 已完成、灰色 = 未完成，且必须**蓝在前灰在后**，中间混着的算「认不出」
* 「外出确认」弹窗：左边「取消」、右边绿色「確定」（MaaUma 要求白底 + 绿色按钮 ≥0.65）

和上游的差别：他们那一局友人卡是「佐岳メイ」，我们是「都留岐涼花」，所以名字是**按我们卡组里
的友人卡名字**去匹配，不是写死。识别不出来就不返回 select（不瞎点）。

本模块只读图，不碰 adb；点按流程在 `tools/do_outing.py`。
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ARROW_X = (449, 500, 550, 601, 651)   # 五支「事件進度」箭头（720 基准，抄上游）
SELECT_X = 350                          # 点这一列选中友人（上游 point(350, y-30)）
CONFIRM_MIN_GREEN = 0.25                # 確定按钮的绿色占比下限（上游弹窗判据 0.65，这里放宽到 0.25 再用「在右半边」兜）


def _load(shot: str | Path) -> np.ndarray:
    from app.core import frame_store
    rgb = frame_store.read_rgb(shot)
    if rgb.shape[:2] != (1280, 720):
        rgb = cv2.resize(rgb, (720, 1280), interpolation=cv2.INTER_AREA)
    return rgb


def _hsv(shot: str | Path) -> np.ndarray:
    return cv2.cvtColor(_load(shot), cv2.COLOR_RGB2HSV)


def _ocr_rows(shot: str | Path) -> list[dict]:
    try:
        from app.core.ocr import ocr_image

        return [{"text": "".join(l.text.split()), "x": l.x, "y": l.y,
                 "w": l.w, "h": l.h} for l in ocr_image(shot)]
    except Exception:  # noqa: BLE001
        return []


def read_arrows(shot: str | Path, y: int) -> dict:
    """读五支「事件進度」箭头：蓝=已完成、灰=未完成。返回 {"completed": n|None, "detail": [...]}。"""
    hsv = _hsv(shot)
    arrows, detail = [], []
    for x in ARROW_X:
        patch = hsv[y - 16 : y + 16, x - 7 : x + 7]
        if patch.size == 0:
            arrows.append(None)
            continue
        blue = float(((patch[:, :, 0] >= 85) & (patch[:, :, 0] <= 115)
                      & (patch[:, :, 1] > 100) & (patch[:, :, 2] > 150)).mean())
        gray = float(((patch[:, :, 1] < 55) & (patch[:, :, 2] >= 130)
                      & (patch[:, :, 2] <= 235)).mean())
        value = True if blue >= 0.65 else False if gray >= 0.65 else None
        arrows.append(value)
        detail.append({"x": x, "blue": round(blue, 3), "gray": round(gray, 3)})
    if None in arrows or arrows != sorted(arrows, reverse=True):
        return {"completed": None, "detail": detail}
    return {"completed": sum(arrows), "detail": detail}


def _white_button(shot: str | Path, y0: int = 850, y1: int = 980) -> tuple[int, int] | None:
    """底部那个白底圆角按钮（「取消」）的中心。OCR 经常读不出「取消」（艺术字），
    所以退一步按视觉找：那一带最大的近白连通块。"""
    hsv = _hsv(shot)
    band = hsv[y0:y1, 120:600]
    if band.size == 0:
        return None
    white = ((band[:, :, 1] < 45) & (band[:, :, 2] > 225)).astype(np.uint8)
    n, _, stats, cent = cv2.connectedComponentsWithStats(white, 8)
    best = None
    for i in range(1, n):
        w, h, area = int(stats[i][2]), int(stats[i][3]), int(stats[i][4])
        if w >= 150 and 40 <= h <= 90 and area >= 3000:
            if best is None or area > best[0]:
                best = (area, int(cent[i][0]) + 120, int(cent[i][1]) + y0)
    return (best[1], best[2]) if best else None


def read_chooser(shot: str | Path, friend_names: tuple[str, ...]) -> dict:
    """认出「选人界面」，返回友人名的位置、事件进度、以及 select/cancel 的点击点（兼容简繁）。"""
    rows = _ocr_rows(shot)
    title = next((r for r in rows if r["text"] == "外出" and 150 < r["y"] < 700), None)
    cancel = next((r for r in rows if r["text"] in ("取消", "返回", "关闭", "關閉") and r["y"] > 650), None)
    # 友人名支持精确匹配与子串匹配（防国服 OCR 粘连/掉字）
    name = next((r for r in rows if r["text"] in friend_names), None)
    if name is None:
        name = next((r for r in rows if any(fn and fn in r["text"] for fn in friend_names)), None)
    # 「取消」的 OCR 常常读不出（艺术字），所以用「标题 外出 + 事件进度/友人名」当界面判据，
    # 取消按钮的位置退化成视觉找白底圆角按钮（和上游一样：不确定就不给点）
    _body_words = ("事件進度", "事件进度", "友情槽", "情誼量條", "情谊量条", "羁绊槽", "羈絆槽", "羁绊量条")
    has_body = any(any(w in r["text"] for w in _body_words) for r in rows) or name is not None
    if title is None or not has_body:
        return {"ok": False, "reason": "not_outing_chooser", "rows": rows}
    cancel_point = None
    if cancel is not None:
        cancel_point = (cancel["x"] + cancel["w"] // 2, cancel["y"] + cancel["h"] // 2)
    else:
        cancel_point = _white_button(shot)
    if name is None:
        # 在选人页但没读到友人名（OCR 糊了）→ 只给 cancel，不给 select
        return {"ok": False, "reason": "friend_name_not_read", "cancel": cancel_point, "rows": rows}
    name_cy = name["y"] + name["h"] // 2
    arrows = read_arrows(shot, name_cy + 64)
    return {
        "ok": True,
        "friend": name["text"],
        "name": (name["x"], name["y"], name["w"], name["h"]),
        "completed": arrows["completed"],
        "arrow_detail": arrows["detail"],
        # 选人：点**名字右边一点点**（实测 (350, y) 落在「事件進度」白条上，点不动；
        # 名字右侧 (name.x+60, name_cy) 和头像 (80, name_cy) 都能选中）
        "select": (name["x"] + 60, name_cy),
        "cancel": cancel_point,
        "rows": rows,
    }


def _right_green_button(shot: str | Path, y0: int = 790, y1: int = 890) -> tuple[int, int] | None:
    """弹窗右下角那个绿色确认按钮（OK）。

    实测 2026-12-12：这个弹窗的确认按钮写的是 **「OK」**（不是「確定」），而且 OCR 读不出白字，
    所以主判据退化成「右半边 y 800~870 一带的绿色大按钮」（MaaUma 的 layout ratio 也是这个区）。
    """
    hsv = _hsv(shot)
    band = hsv[y0:y1, 360:690]
    if band.size == 0:
        return None
    green = ((band[:, :, 0] > 30) & (band[:, :, 0] < 85)
             & (band[:, :, 1] > 90) & (band[:, :, 2] > 120)).astype(np.uint8)
    n, _, stats, cent = cv2.connectedComponentsWithStats(green, 8)
    best = None
    for i in range(1, n):
        w, h, area = int(stats[i][2]), int(stats[i][3]), int(stats[i][4])
        if w >= 120 and 40 <= h <= 110 and area >= 4000:
            if best is None or area > best[0]:
                best = (area, int(cent[i][0]) + 360, int(cent[i][1]) + y0)
    return (best[1], best[2]) if best else None


def read_confirm(shot: str | Path) -> dict:
    """「外出确认」弹窗：右侧绿色「OK / 確定」+ 左侧「取消」。返回 confirm/cancel 点击点。"""
    rows = _ocr_rows(shot)
    labels = {r["text"]: r for r in rows}
    confirm = next((r for r in rows
                    if r["text"] in ("確定", "确定", "OK", "Ok", "ok") and r["x"] > 300), None)
    cancel = next((r for r in rows if r["text"] == "取消" and r.get("x", 999) < 320), None)
    if confirm is not None:
        hsv = _hsv(shot)
        cx, cy = confirm["x"] + confirm["w"] // 2, confirm["y"] + confirm["h"] // 2
        green = hsv[max(0, cy - 32) : cy + 32, max(0, cx - 90) : cx + 90]
        green_ratio = float(((green[:, :, 0] > 30) & (green[:, :, 0] < 85)
                             & (green[:, :, 1] > 90) & (green[:, :, 2] > 120)).mean()) if green.size else 0.0
        if green_ratio >= CONFIRM_MIN_GREEN:
            return {"ok": True, "title": next((t for t in ("外出确认", "外出確認") if t in labels), None),
                    "confirm": (cx, cy),
                    "cancel": ((cancel["x"] + cancel["w"] // 2, cancel["y"] + cancel["h"] // 2) if cancel else None),
                    "green_ratio": round(green_ratio, 3)}
    # OCR 读不出按钮文字（实测「OK」是白字读不到）→ 用右下角绿色大按钮兜底
    point = _right_green_button(shot)
    if point is not None and any(t in labels for t in ("外出确认", "外出確認")):
        return {"ok": True, "title": "外出確認", "confirm": point,
                "cancel": ((cancel["x"] + cancel["w"] // 2, cancel["y"] + cancel["h"] // 2) if cancel else None),
                "green_ratio": None, "basis": "right_green_button"}
    return {"ok": False, "reason": "confirm_button_not_read", "rows": rows}


def looks_like_main_menu(shot: str | Path) -> bool:
    """主界面上「外出」是橙色按钮（抄上游：区域 210..355 × 1090..1190 的橙色占比 > 0.18）。"""
    hsv = _hsv(shot)
    button = hsv[1090:1190, 210:355]
    orange = float(((button[:, :, 0] >= 14) & (button[:, :, 0] <= 40)
                    & (button[:, :, 1] > 100) & (button[:, :, 2] > 160)).mean())
    return orange > 0.18
