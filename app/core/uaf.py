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


# ---------------------------------------------------------------- 「確定」缎带（照 MaaUma 的思路：认按钮，不写死坐标）

def find_confirm(shot: str | Path) -> tuple[int, int] | None:
    """找训练界面下方那条「確定」黄缎带的中心。

    MaaUma 在 `advance/handlers/larc_career.py` 里是 `_safe_green_confirm_button(perception, img)`
    ——按视觉特征找按钮再决定点不点，不写死坐标。这里照同一思路：
      · 缎带底色 RGB≈(255,236,40) → HSV H≈27、S≈215、V≈255
      · 中间被深红「確定」两个字切成上下两块，所以先用 11×11 的闭运算合并
      · 合并后约 71×81，比旁边的「連結」小缎带高，用 h≥60 区分
    找不到返回 None（调用方就不点）。
    """
    import cv2
    import numpy as np
    from PIL import Image

    img = np.asarray(Image.open(shot).convert("RGB"))
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    y0 = 1085
    sub = hsv[y0 : min(hsv.shape[0], y0 + 160)]
    mask = ((sub[:, :, 0] >= 20) & (sub[:, :, 0] <= 42)
            & (sub[:, :, 1] > 140) & (sub[:, :, 2] > 170)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    n, _, stats, cents = cv2.connectedComponentsWithStats(mask, 8)
    best = None
    for i in range(1, n):
        x, y, w, h, area = [int(v) for v in stats[i]]
        if 55 <= w <= 110 and h >= 60 and area >= 1500:
            if best is None or area > best[0]:
                best = (area, int(cents[i][0]), int(cents[i][1]) + y0)
    return (best[1], best[2]) if best else None


def find_green_button(shot: str | Path) -> tuple[int, int] | None:
    """找界面上的「绿色确认按钮」（主界面休息确认、弹窗确定那种）。

    MaaUma 的 `_safe_green_confirm_button` 就是按绿色按钮找，不写死坐标；这里同思路：
    绿色（H 40~85、S>120、V>120）里取面积最大、且宽 ≥120 的连通域，返回其中心。
    """
    import cv2
    import numpy as np
    from PIL import Image

    img = np.asarray(Image.open(shot).convert("RGB"))
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    mask = ((hsv[:, :, 0] >= 40) & (hsv[:, :, 0] <= 85)
            & (hsv[:, :, 1] > 120) & (hsv[:, :, 2] > 120)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, _, stats, cents = cv2.connectedComponentsWithStats(mask, 8)
    best = None
    for i in range(1, n):
        w, h, area = int(stats[i][2]), int(stats[i][3]), int(stats[i][4])
        # 只认「下半屏的宽按钮」：弹窗标题栏也是绿色大块，会把 (359,410) 这种误当按钮
        cy = int(cents[i][1])
        if w >= 120 and h >= 40 and area >= 4000 and cy >= 600 and 2.0 <= w / max(h, 1) <= 7.0:
            if best is None or area > best[0]:
                best = (area, int(cents[i][0]), int(cents[i][1]))
    return (best[1], best[2]) if best else None


def outing_available(shot: str | Path) -> bool:
    """主界面「外出」按钮右上角有没有红色小人标（= 现在可以外出/友人已解锁）。

    位置实测：按钮在 x 250~400、y 1040~1120，小人标是粉色圆点，约 (308,1069) 38×36、面积 ≥300。
    判据用洋红（H≥155 或 H≤10）+ 高饱和高亮度，形状只要 25~55 见方。
    """
    import cv2
    import numpy as np
    from PIL import Image

    img = np.asarray(Image.open(shot).convert("RGB"))
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    sub = hsv[1020:1130, 260:400]
    if sub.size == 0:
        return False
    mask = (((sub[:, :, 0] >= 155) | (sub[:, :, 0] <= 10))
            & (sub[:, :, 1] > 120) & (sub[:, :, 2] > 150)).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    for i in range(1, n):
        w, h, area = int(stats[i][2]), int(stats[i][3]), int(stats[i][4])
        if 25 <= w <= 55 and 25 <= h <= 55 and area >= 300:
            return True
    return False


# ---------------------------------------------------------------- 激化（buff）状态

BUFF_HUE = {"blue": (95, 125), "red": None, "yellow": (18, 38)}


# 「類別」三行圆标的 y（固定 UI，实测 378 / 500 / 622，间距 122）
ROW_ANCHORS = {"blue": 378, "red": 500, "yellow": 622}


def _row_anchors(hsv, cv2):
    """三行「类別」的彩色圆标 y 坐标（蓝/红/黄各一个）。胶囊标在它上面。"""
    import numpy as np

    anchors: dict[str, int] = {}
    for color, (lo, hi) in (("blue", (95, 125)), ("red", (0, 12)), ("yellow", (18, 38))):
        sub = hsv[340:790, 80:210]
        m = ((sub[:, :, 0] >= lo) & (sub[:, :, 0] <= hi)
             & (sub[:, :, 1] > 120) & (sub[:, :, 2] > 120)).astype(np.uint8)
        n, _, st, cen = cv2.connectedComponentsWithStats(m, 8)
        best = None
        for i in range(1, n):
            area = int(st[i][4])
            if area >= 900:
                cy = int(cen[i][1]) + 340
                if best is None or area > best[0]:
                    best = (area, cy)
        if best:
            anchors[color] = best[1]
    return anchors


def read_buffs(shot: str | Path) -> dict:
    """读左侧「類別」三行的「還剩N次」粉色小标 → 激化(buff)状态。

    规则（用户确认）：某色竞技设施**合计等级到 50** 触发「激化」，持续 **2 回合**，可叠加。
    UmaAi 字段：`uaf_buffActivated` / `uaf_buffNum`（3 个，蓝/红/黄）。

    ⚠️ 行归属不能按固定 y 段分（踩过：把黄色的胶囊算成红色了）。
    正确做法：先找三行各自的**彩色圆标**当锚点，再看胶囊落在**哪个锚点上方 20~110px**。
    """
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import glyphs as _g

    img = np.asarray(Image.open(shot).convert("RGB"))
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    anchors = dict(ROW_ANCHORS)  # 用固定行锚点（自动找锚点会误抓下方的红色元素）
    out = {c: {"active": False, "num": 0} for c in ("blue", "red", "yellow")}
    if not anchors:
        return out

    band = hsv[340:790, 20:215]
    mask = (((band[:, :, 0] >= 155) | (band[:, :, 0] <= 8))
            & (band[:, :, 1] > 140) & (band[:, :, 2] > 150)).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(mask, 8)
    pills = []
    for i in range(1, n):
        x, y, w, h, area = [int(v) for v in st[i]]
        if 40 <= w <= 110 and 14 <= h <= 32 and area >= 300:
            pills.append((x, y + 340, w, h, area))

    bank = _g.bank()
    for x, y, w, h, _ in pills:
        # 归到「下方 20~110px 内最近的锚点」
        cands = [(ay - y, c) for c, ay in anchors.items() if 20 <= (ay - y) <= 110]
        if not cands:
            continue
        _, color = min(cands)
        crop = img[y : y + h, 20 + x : 20 + x + w]
        chsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
        white = ((chsv[:, :, 1] < 90) & (chsv[:, :, 2] > 190)).astype(np.uint8)
        cn, lab, cst, _ = cv2.connectedComponentsWithStats(white, 8)
        best = (0.0, None)
        for j in range(1, cn):
            gx, gy, gw, gh, ga = [int(v) for v in cst[j]]
            if not (8 <= gw <= 22 and 10 <= gh <= 26 and ga >= 20):
                continue
            m = (lab == j).astype(np.uint8)[gy : gy + gh, gx : gx + gw]
            q = cv2.resize((m * 255), (24, 32), interpolation=cv2.INTER_AREA)
            qm = (q > 110).astype(np.uint8)
            for k, t in enumerate(bank["masks"]):
                sc = int((qm & t).sum()) / max(int((qm | t).sum()), 1)
                if sc > best[0]:
                    best = (sc, bank["labels"][k])
        num = int(best[1]) if best[1] is not None and best[0] >= 0.60 else None
        out[color] = {"active": True, "num": num, "score": round(best[0], 2)}
    return out


# ---------------------------------------------------------------- 競技類別詳情：一次读全 15 个训练等级

DETAIL_ROWS = (("blue", 206, 238), ("red", 606, 638), ("yellow", 806, 838))


def read_levels_detail(shot: str | Path) -> dict | None:
    """「競技類別詳情」面板 → 三色 × 五训练 的等级。

    界面：左侧「類別」旁边点 ⓘ（约 (190,350)）打开；**一屏同时列出三色**，每色右边 5 个小图标，
    下面写 LvN（速/耐/力/根/智 顺序）。实测：球類58→[6,12,13,17,10]、搏鬥27→[1,5,4,11,6]、
    自由102→[26,16,21,26,13]。

    读法：那些 LvN 是**橙色小字**（Windows OCR 完全读不出，实测 2x/3x 放大、多个 y 带都是空），
    所以走字形库：橙掩码 → 连通域按 x 排序 → 按「x 间距 >12」分组＝5 个标签 →
    每组里字形匹配分 ≥0.60 的当数字（"L" 和 "v" 分数低，自然被筛掉）。
    """
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import glyphs as _g

    img = np.asarray(Image.open(shot).convert("RGB"))
    bank = _g.bank()
    out: dict = {}
    for color, y0, y1 in DETAIL_ROWS:
        crop = img[y0:y1, 285:710]
        r, g, b = crop[:, :, 0], crop[:, :, 1], crop[:, :, 2]
        mask = ((r > 140) & (r - b > 60) & (g > 50) & (g < 200)).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(mask, 8)
        chars = []
        for i in range(1, n):
            x, y, w, h, area = [int(v) for v in st[i]]
            # 这些 LvN 只有 ~12px 高，逐字符（L / v / 数字）分开
            if area >= 15 and 3 <= w <= 16 and 9 <= h <= 18:
                chars.append((x, y, w, h, i))
        chars.sort(key=lambda c: c[0])
        groups: list[list] = []
        for c in chars:
            if groups and c[0] - (groups[-1][-1][0] + groups[-1][-1][2]) <= 5:
                groups[-1].append(c)
            else:
                groups.append([c])
        vals = []
        for grp in groups:
            # 每组是 "L" "v" 后面跟 1~2 个数字；丢掉前两个字符
            digits = ""
            for x, y, w, h, i in grp[2:]:
                sub = (lab == i).astype(np.uint8)[y : y + h, x : x + w]
                if sub.shape[0] < 6 or sub.shape[1] < 2:
                    continue
                q = cv2.resize((sub * 255), (24, 32), interpolation=cv2.INTER_AREA)
                qm = (q > 110).astype(np.uint8)
                best = (0.0, None)
                for k, t in enumerate(bank["masks"]):
                    sc = int((qm & t).sum()) / max(int((qm | t).sum()), 1)
                    if sc > best[0]:
                        best = (sc, bank["labels"][k])
                if best[1] is not None and best[0] >= 0.45:
                    digits += best[1]
            if digits:
                vals.append(int(digits))
        if len(vals) != 5:
            return None
        out[color] = vals
    return out
# ---------------------------------------------------------------- 激化（buff）状态

BUFF_HUE = {"blue": (95, 125), "red": None, "yellow": (18, 38)}


# 「類別」三行圆标的 y（固定 UI，实测 378 / 500 / 622，间距 122）
ROW_ANCHORS = {"blue": 378, "red": 500, "yellow": 622}


def _row_anchors(hsv, cv2):
    """三行「类別」的彩色圆标 y 坐标（蓝/红/黄各一个）。胶囊标在它上面。"""
    import numpy as np

    anchors: dict[str, int] = {}
    for color, (lo, hi) in (("blue", (95, 125)), ("red", (0, 12)), ("yellow", (18, 38))):
        sub = hsv[340:790, 80:210]
        m = ((sub[:, :, 0] >= lo) & (sub[:, :, 0] <= hi)
             & (sub[:, :, 1] > 120) & (sub[:, :, 2] > 120)).astype(np.uint8)
        n, _, st, cen = cv2.connectedComponentsWithStats(m, 8)
        best = None
        for i in range(1, n):
            area = int(st[i][4])
            if area >= 900:
                cy = int(cen[i][1]) + 340
                if best is None or area > best[0]:
                    best = (area, cy)
        if best:
            anchors[color] = best[1]
    return anchors


def read_buffs(shot: str | Path) -> dict:
    """读左侧「類別」三行的「還剩N次」粉色小标 → 激化(buff)状态。

    规则（用户确认）：某色竞技设施**合计等级到 50** 触发「激化」，持续 **2 回合**，可叠加。
    UmaAi 字段：`uaf_buffActivated` / `uaf_buffNum`（3 个，蓝/红/黄）。

    ⚠️ 行归属不能按固定 y 段分（踩过：把黄色的胶囊算成红色了）。
    正确做法：先找三行各自的**彩色圆标**当锚点，再看胶囊落在**哪个锚点上方 20~110px**。
    """
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import glyphs as _g

    img = np.asarray(Image.open(shot).convert("RGB"))
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    anchors = dict(ROW_ANCHORS)  # 用固定行锚点（自动找锚点会误抓下方的红色元素）
    out = {c: {"active": False, "num": 0} for c in ("blue", "red", "yellow")}
    if not anchors:
        return out

    band = hsv[340:790, 20:215]
    mask = (((band[:, :, 0] >= 155) | (band[:, :, 0] <= 8))
            & (band[:, :, 1] > 140) & (band[:, :, 2] > 150)).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(mask, 8)
    pills = []
    for i in range(1, n):
        x, y, w, h, area = [int(v) for v in st[i]]
        if 40 <= w <= 110 and 14 <= h <= 32 and area >= 300:
            pills.append((x, y + 340, w, h, area))

    bank = _g.bank()
    for x, y, w, h, _ in pills:
        # 归到「下方 20~110px 内最近的锚点」
        cands = [(ay - y, c) for c, ay in anchors.items() if 20 <= (ay - y) <= 110]
        if not cands:
            continue
        _, color = min(cands)
        crop = img[y : y + h, 20 + x : 20 + x + w]
        chsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
        white = ((chsv[:, :, 1] < 90) & (chsv[:, :, 2] > 190)).astype(np.uint8)
        cn, lab, cst, _ = cv2.connectedComponentsWithStats(white, 8)
        best = (0.0, None)
        for j in range(1, cn):
            gx, gy, gw, gh, ga = [int(v) for v in cst[j]]
            if not (8 <= gw <= 22 and 10 <= gh <= 26 and ga >= 20):
                continue
            m = (lab == j).astype(np.uint8)[gy : gy + gh, gx : gx + gw]
            q = cv2.resize((m * 255), (24, 32), interpolation=cv2.INTER_AREA)
            qm = (q > 110).astype(np.uint8)
            for k, t in enumerate(bank["masks"]):
                sc = int((qm & t).sum()) / max(int((qm | t).sum()), 1)
                if sc > best[0]:
                    best = (sc, bank["labels"][k])
        num = int(best[1]) if best[1] is not None and best[0] >= 0.60 else None
        out[color] = {"active": True, "num": num, "score": round(best[0], 2)}
    return out


# ---------------------------------------------------------------- 競技類別詳情：一次读全 15 个训练等级

DETAIL_ROWS = (("blue", 225, 272), ("red", 625, 672), ("yellow", 825, 872))


def read_levels_detail(shot: str | Path) -> dict | None:
    """「競技類別詳情」面板 → 三色 × 五训练 的等级。

    界面：左侧点「類別」旁边的 ⓘ（约 (190,350)）打开；一屏就同时列出三色，
    每色右边 5 个小图标下面写着 LvN（速/耐/力/根/智 顺序）。
    实测：球類 58 → [6,12,13,17,10]；搏鬥 27 → [1,5,4,11,6]；自由 102 → [26,16,21,26,13]。
    """
    from app.core import ocr

    out: dict = {}
    for color, y0, y1 in DETAIL_ROWS:
        vals = ocr.numbers_in(shot, (290, y0, 700, y1), scale=2)[:5]
        if len(vals) != 5:
            return None
        out[color] = vals
    return out
