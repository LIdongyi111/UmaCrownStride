"""UAF 剧本专属读取：竞技类别等级、训练格颜色、格子 Lv。

两个来源（都已实测）：
1. 训练界面底部的五个格子：每格左下角有个分类徽章，颜色就是该训练当前的类别（蓝/红/黄）；
   被选中的那格被「確定」角标挡住，改用左侧「類別」面板里出现 +N 的那一行来判定。
2. 左「類別」右上角的 i 按钮 → 「競技類別詳情」面板：三色各 5 个设施，一次截图读全 15 个 Lv。

面板布局（720x1280）：蓝行 Lv 文本 y≈211、红 y≈506、黄 y≈801，x 270~690；
每行 5 个 token 从左到右就是 速 耐 力 根 智。關閉 在 (360, 1180)。
"""

from __future__ import annotations

import re
from pathlib import Path

from app.core.ocr import ocr_region

COLORS = ("blue", "red", "yellow")
COLOR_CN = {"blue": "蓝", "red": "红", "yellow": "黄"}

# 競技類別詳情 面板：三色的 Lv 行 y 坐标（同一次截图里三色都在）
LEVEL_ROW_Y = {"blue": 211, "red": 506, "yellow": 801}
LEVEL_BOX_X = (270, 690)

# 左「類別」三行：+N 徽章出现在被选中训练所属颜色那一行的右侧
BOOST_BOX_Y = {"blue": 388, "red": 503, "yellow": 588}
BOOST_BOX_X = (122, 168)

# 训练格
TILE_X = [(25, 155), (160, 290), (292, 422), (425, 555), (558, 690)]
TILE_NAME = ("速", "耐", "力", "根", "智")
EMBLEM_BOX = (14, 1114, 52, 1148)  # 相对每格左上角

PANEL_I = (167, 330)  # 训练页 類別 右上角的 i
PANEL_CLOSE = (360, 1180)

_RE_LV = re.compile(r"Lv\s*(\d{1,3})", re.IGNORECASE)


# ---------------------------------------------------------------- 竞技类别面板


def read_levels(shot: str | Path, scale: int = 3) -> dict:
    """读「競技類別詳情」面板：三色各自的合计 Lv 与 5 个设施 Lv。

    返回 {"blue": {"levels": [..5], "ok": bool}, ...}；ok 只要求 5 个都读到。
    """
    out: dict = {}
    for name in COLORS:
        y = LEVEL_ROW_Y[name]
        levels: list[int] = []
        for sc in (scale, 4):
            found: list[tuple[int, int]] = []
            box = (LEVEL_BOX_X[0], y - 14, LEVEL_BOX_X[1], y + 22)
            for ln in ocr_region(shot, box, scale=sc):
                if m := _RE_LV.search(ln.text):
                    found.append((ln.x, int(m.group(1))))
            found.sort(key=lambda p: p[0])
            levels = [v for _, v in found][:5]
            if len(levels) == 5:
                break
        out[name] = {"levels": levels, "ok": len(levels) == 5}
    return out


def flatten(levels: dict) -> list[int]:
    """拼成 UmaAi 的 uaf_trainingLevel：蓝5 → 红5 → 黄5。"""
    out: list[int] = []
    for name in COLORS:
        row = levels.get(name, {}).get("levels", [])
        out.extend(row + [1] * (5 - len(row)))
    return out


def read_levels_live(adb, save: Path) -> dict:
    """点 i 按钮 → 截图 → 读 15 级 → 關閉，回训练界面。"""
    adb.tap(*PANEL_I, settle=1.0)
    try:
        adb.screenshot(save)
        return read_levels(save)
    finally:
        adb.tap(*PANEL_CLOSE, settle=0.8)


# ---------------------------------------------------------------- 训练格子颜色


def _fractions(patch) -> dict[str, float]:
    r, g, b = patch[:, :, 0], patch[:, :, 1], patch[:, :, 2]
    return {
        "blue": float(((b > 170) & (b > r + 40) & (g > 90)).mean()),
        "red": float(((r > 170) & (r > b + 60) & (g < 160)).mean()),
        "yellow": float(((r > 190) & (g > 150) & (b < 140) & (r - b > 80)).mean()),
    }


def boosted_color(shot: str | Path, min_margin: float = 0.015) -> str | None:
    """左侧「類別」里带 +N 徽章的那一行 = 当前选中训练所属颜色。

    三行的橙色像素占比天然不同（黄行底板本来就偏橙），所以不用固定阈值，改成「谁最高」，
    但最高与次高差不够就返回 None（说明这三行都没徽章，别硬猜）。
    实测：速黄 0.217/0.108、耐红 0.142/0.033、力蓝 0.29/0.167、根蓝 0.129/0.020、智蓝 0.129/0.020。
    """
    import numpy as np
    from PIL import Image

    im = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    frac: dict[str, float] = {}
    for name, y in BOOST_BOX_Y.items():
        patch = im[y : y + 40, BOOST_BOX_X[0] : BOOST_BOX_X[1]]
        r, g, b = patch[:, :, 0], patch[:, :, 1], patch[:, :, 2]
        frac[name] = float(((r > 195) & (g > 85) & (g < 185) & (b < 130)).mean())
    order = sorted(frac, key=lambda k: frac[k], reverse=True)
    return order[0] if frac[order[0]] - frac[order[1]] >= min_margin else None


def read_boosted_color(shot: str | Path) -> str | None:
    """兼容旧名字。"""
    return boosted_color(shot)


def read_tile_colors(shot: str | Path, selected: int | None = None) -> list[str | None]:
    """五个格子各自的颜色；被选中的那格用「類別」+N 行判定（徽章被 確定 挡住）。"""
    import numpy as np
    from PIL import Image

    im = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    boosted = read_boosted_color(shot)
    out: list[str | None] = []
    for i, (x0, _) in enumerate(TILE_X):
        l, t, r, b = EMBLEM_BOX
        patch = im[t:b, x0 + l : x0 + r]
        frac = _fractions(patch)
        name = max(frac, key=lambda k: frac[k])
        out.append(name if frac[name] > 0.25 else None)
    if selected is not None and 0 <= selected < 5:
        out[selected] = boosted or out[selected]
    return out


def selected_tile(shot_path: str | Path) -> int | None:
    """「確定」角标落在哪个格子上（没找到返回 None）。"""
    import cv2

    from app.core import vision

    shot = vision.load(shot_path)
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


# ---------------------------------------------------------------- 一览


def describe(shot: str | Path) -> str:
    """人看的摘要：选中哪格、五格颜色、三色合计。"""
    sel = selected_tile(shot)
    colors = read_tile_colors(shot, sel)
    bits = [f"{TILE_NAME[i]}:{COLOR_CN.get(c, '?') if c else '?'}" for i, c in enumerate(colors)]
    head = f"选中 {TILE_NAME[sel] if sel is not None else '?'}（{COLOR_CN.get(colors[sel], '?') if sel is not None else '?'}）"
    return head + "  " + " ".join(bits)
