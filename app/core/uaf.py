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

# 2026-12-11 实测修正：格子行左右边界稳定在 ≈49/158/285/413/540/667（换选中格只挪 ±6px），
# 所以直接用这五个中心点，比按 TILE_X 算准（老坐标 102/230/358/486/614 后面几格偏了 11px）
TILE_CENTERS = (103, 221, 349, 476, 603)
EMBLEM_REL = (-55, 1110, -10, 1150)  # 相对中心：左下角分类徽章
BANNER_SCAN = (60, 330, 150, 270)    # 选中训练上方那条「搏鬥 神速空手道」横幅的扫描范围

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


def _classify(patch, min_frac: float = 0.25) -> tuple[str | None, float]:
    frac = _fractions(patch)
    name = max(frac, key=lambda k: frac[k])
    return (name, frac[name]) if frac[name] >= min_frac else (None, frac[name])


def boosted_color(shot: str | Path, min_margin: float = 0.015) -> str | None:
    """已废弃：侧栏 +N 判颜色在这台设备上不稳（背景一变就全判蓝），改用 read_tile_colors。

    保留这个名字只是为了不让老代码炸；一律返回 None，让调用方走新路径。
    """
    return None


def read_boosted_color(shot: str | Path) -> str | None:
    """兼容旧名字。"""
    return boosted_color(shot)


def read_selected_color(shot: str | Path) -> str | None:
    """选中训练上方那条横幅（「搏鬥 神速空手道」）的底色 = 该训练当前的颜色。

    为什么读横幅：选中那格的格子会被金色高亮盖住，底色读出来是黄的；横幅没被盖，颜色是真的。
    做法：在扫描范围里逐行给整行分类，取最长的同色连续行段（横幅有 30~40px 高）。
    """
    import numpy as np
    from PIL import Image

    im = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    x0, x1, y0, y1 = BANNER_SCAN
    runs: list[tuple[str, int]] = []
    for y in range(y0, min(y1, im.shape[0])):
        name, _ = _classify(im[y : y + 1, x0:x1], min_frac=0.5)
        if name:
            runs.append((name, y))
    if not runs:
        return None
    best = ("", 0, 0)  # (颜色, 起点下标, 长度)
    start = 0
    for i in range(1, len(runs) + 1):
        broken = (
            i == len(runs)
            or runs[i][0] != runs[start][0]
            or runs[i][1] - runs[i - 1][1] > 2
        )
        if broken:
            if i - start > best[2]:
                best = (runs[start][0], start, i - start)
            start = i
    return best[0] if best[2] >= 10 else None


def read_tile_colors(shot: str | Path, selected: int | None = None) -> list[str | None]:
    """五格各自的颜色。

    非选中格：读左下角的分类徽章（在格子上，不会被高亮盖住）。
    选中格：读上方横幅底色（格子本身被金色高亮盖了）。
    """
    import numpy as np
    from PIL import Image

    im = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    out: list[str | None] = []
    for c in TILE_CENTERS:
        l, t, r, b = EMBLEM_REL
        out.append(_classify(im[t:b, max(0, c + l) : c + r])[0])
    if selected is not None and 0 <= selected < 5:
        banner = read_selected_color(shot)
        if banner:
            out[selected] = banner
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


def find_consult_badge(shot: str | Path) -> dict:
    """找「商量」牌子右上角那个粉色数字角标，并把白字抠出来。

    返回 {"rect": (x,y,w,h), "glyph": 0/1 掩码 ndarray 或 None}；找不到 rect=None。

    现状（2026-12-11）：**角标能稳定定位、白字能干净抠出来，但还没有「认数字」的可靠办法**——
    Windows OCR 对这种 11×16 的白字死活不出数；`data/digit_templates` 那 72 张是 40×50 的
    增益数字，二值化后是大块实心，拿来做 IoU 比对上会全部撞在一起（5/8/9 分不开）。
    要真正读出来，需要 1/2/3 三档各一张真实角标样本做模板。
    """
    import cv2
    import numpy as np
    from PIL import Image

    im = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    region = im[620:820, 20:260]
    r, g, b = region[:, :, 0], region[:, :, 1], region[:, :, 2]
    pink = ((r > 190) & (g < 130) & (b > 80) & (b < 200)).astype(np.uint8)
    n, lab, stats, cent = cv2.connectedComponentsWithStats(pink, 8)
    cands = [
        (stats[i][0] + 20, stats[i][1] + 620, stats[i][2], stats[i][3], stats[i][4])
        for i in range(1, n)
        if 20 <= stats[i][2] <= 45 and 20 <= stats[i][3] <= 45 and stats[i][4] >= 250
    ]
    if not cands:
        return {"rect": None, "glyph": None}
    x, y, w, h, _ = max(cands, key=lambda t: t[4])
    patch = im[y : y + h, x : x + w].astype(np.uint8)
    white = ((patch[:, :, 0] > 200) & (patch[:, :, 1] > 200) & (patch[:, :, 2] > 200)).astype(np.uint8)
    white = cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    nn, ll, ss, cc = cv2.connectedComponentsWithStats(white, 8)
    best = None
    for i in range(1, nn):
        cx, cy = cc[i]
        if ss[i][4] >= 25 and ((cx - w / 2) ** 2 + (cy - h / 2) ** 2) ** 0.5 < 10:
            if best is None or ss[i][4] > best[0]:
                best = (ss[i][4], i, ss[i])
    glyph = None
    if best:
        _, i, st = best
        glyph = (ll == i).astype(np.uint8)[st[1] : st[1] + st[3], st[0] : st[0] + st[2]]
    return {"rect": (int(x), int(y), int(w), int(h)), "glyph": glyph}


# ---------------------------------------------------------------- 一览


def describe(shot: str | Path) -> str:
    """人看的摘要：选中哪格、五格颜色、三色合计。"""
    sel = selected_tile(shot)
    colors = read_tile_colors(shot, sel)
    bits = [f"{TILE_NAME[i]}:{COLOR_CN.get(c, '?') if c else '?'}" for i, c in enumerate(colors)]
    head = f"选中 {TILE_NAME[sel] if sel is not None else '?'}（{COLOR_CN.get(colors[sel], '?') if sel is not None else '?'}）"
    return head + "  " + " ".join(bits)


# ---------------------------------------------------------------- 界面判定（多证据投票）

def training_screen_evidence(shot: str | Path) -> dict:
    """训练界面 vs 育成主界面：四条证据里满足几条。

    为什么要多证据：主界面**也有**属性行和左侧类別面板，只看数字会把主界面当训练界面
    （2026-12-11 踩过：在主界面按训练格坐标点，点开了「商量」弹窗）。
    训练界面独有的是：① y185~235 那条「球類/搏鬥/自由 + 設施名」横幅，
    ② 底部 5 个训练格（点得到分类徽章），③「確定/連結」角标一带的 tile_row 模板分。
    主界面只有属性行和类別面板。
    """
    from app.core import vision
    from app.core.ocr import numbers_in

    ev = {}
    ev["banner"] = read_selected_color(shot) is not None
    colors = read_tile_colors(shot, None)
    ev["tiles"] = sum(1 for c in colors if c) >= 4
    sc = vision.scores(vision.load(shot))
    ev["tile_row"] = sc["tile_row"] >= 0.28
    ev["stats"] = len(numbers_in(shot, (55, 846, 665, 884), scale=2)) >= 5
    ev["count"] = sum(1 for k, v in ev.items() if k != "count" and v)
    ev["is_training"] = ev["banner"] and ev["count"] >= 3
    return ev
