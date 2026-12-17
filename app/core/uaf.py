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

# 主界面「商量」按钮 (430,1090) 右上角的次数角标：粉圆直径 32~34，圆心 ≈(496,1081)
CONSULT_BADGE_SCAN = (400, 1030, 560, 1140)
# 训练页左侧「商量」胶囊 (110,745) 右上角的同名角标：粉圆直径 ≈28，圆心 ≈(138,693)
CONSULT_BADGE_SCAN_TRAINING = (114, 666, 168, 724)

# 主界面模板匹配阈值：普通主界面按钮静态稳定(0.85)，比赛日按钮带呼吸光效会降到 0.73~0.84（非比赛日实测 ≤0.568）
HOME_TRAIN_THRESHOLD = 0.85
RACE_BTN_THRESHOLD = 0.72

_RE_LV = re.compile(r"Lv\s*(\d{1,3})", re.IGNORECASE)


# ---------------------------------------------------------------- 竞技类别面板


_LEVEL_SLOT_X = (300, 385, 465, 545, 630)


def _read_level_slot_glyph(shot: str | Path, cx: int, y: int) -> int | None:
    """单格等级字形库兜底（专补整行 Windows OCR 漏掉的橙色细字如 Lv11）。"""
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import glyphs as _g

    img = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    y0, y1 = max(0, y - 16), min(img.shape[0], y + 20)
    x0, x1 = max(0, cx - 32), min(img.shape[1], cx + 34)
    box = img[y0:y1, x0:x1]
    if box.size == 0:
        return None
    r, g, b = box[:, :, 0], box[:, :, 1], box[:, :, 2]
    gray = (r + g + b) / 3.0
    masks = (
        ((r > 140) & (r - b > 60) & (g > 50) & (g < 200)).astype(np.uint8),
        (gray < 150).astype(np.uint8),
    )
    bank = _g.bank()
    best: tuple[float, int | None] = (0.0, None)
    for mask in masks:
        n, lab, st, _ = cv2.connectedComponentsWithStats(mask, 8)
        chars = []
        for i in range(1, n):
            x, yy, w, h, area = [int(v) for v in st[i]]
            if area >= 12 and 3 <= w <= 16 and 9 <= h <= 18:
                chars.append((x, yy, w, h, i))
        if len(chars) < 3:
            continue
        chars.sort(key=lambda c: c[0])
        take = chars[2:]
        digits, score = "", 0.0
        for x, yy, w, h, i in take:
            sub = (lab == i).astype(np.uint8)[yy : yy + h, x : x + w]
            q = cv2.resize((sub * 255), (24, 32), interpolation=cv2.INTER_AREA)
            qm = (q > 110).astype(np.uint8)
            bd: tuple[float, str | None] = (0.0, None)
            for k, t in enumerate(bank["masks"]):
                sc = int((qm & t).sum()) / max(int((qm | t).sum()), 1)
                if sc > bd[0]:
                    bd = (sc, bank["labels"][k])
            if bd[1] is not None and bd[0] >= 0.45:
                digits += bd[1]
                score += bd[0]
        if digits:
            val = int(digits)
            if 1 <= val <= 100 and score > best[0]:
                best = (score, val)
    return best[1]


def read_levels(shot: str | Path, scale: int = 3) -> dict:
    """读「競技類別詳情」面板：三色各自的合计 Lv 与 5 个设施 Lv。

    返回 {"blue": {"levels": [..5], "ok": bool}, ...}；ok 只要求 5 个都读到。
    """
    out: dict = {}
    for name in COLORS:
        y = LEVEL_ROW_Y[name]
        best_found: list[tuple[int, int]] = []
        levels: list[int] = []
        for sc in (scale, 4):
            found: list[tuple[int, int]] = []
            box = (LEVEL_BOX_X[0], y - 14, LEVEL_BOX_X[1], y + 22)
            for ln in ocr_region(shot, box, scale=sc):
                matches = list(_RE_LV.finditer(ln.text))
                n_txt = max(len(ln.text), 1)
                for m in matches:
                    val = int(m.group(1))
                    if 1 <= val <= 100:
                        mx = ln.x + int(ln.w * m.start() / n_txt)
                        found.append((mx, val))
            found.sort(key=lambda p: p[0])
            if len(found) > len(best_found):
                best_found = found
            levels = [v for _, v in found][:5]
            if len(levels) == 5:
                break
        if len(levels) < 5 and best_found:
            slots: list[int | None] = [None] * 5
            for fx, val in best_found:
                # LvN 的左边界比槽位中心偏左约 20px，故用 fx+20 对齐槽位中心
                idx = min(range(5), key=lambda i: abs(_LEVEL_SLOT_X[i] - (fx + 20)))
                if slots[idx] is None:
                    slots[idx] = val
            for i, v in enumerate(slots):
                if v is None:
                    slots[i] = _read_level_slot_glyph(shot, _LEVEL_SLOT_X[i], y)
            if all(v is not None for v in slots):
                levels = [int(v) for v in slots if v is not None]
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


def find_consult_badge(shot: str | Path, region: tuple[int, int, int, int] | None = None) -> dict:
    """找「商量」牌子右上角那个粉色数字角标，并把白字抠出来。

    返回 {"rect": (x,y,w,h), "glyph": 0/1 掩码 ndarray 或 None}；找不到 rect=None。

    2026-12-11 晚修正：**搜索区域以前是错的**（620~820 / 20~260，那是左侧类別面板里
    「還剩N次」激化胶囊的位置，读出来的数字跟商量次数毫无关系）。实测角标在
    「商量」按钮 (430,1090) 的右上角：粉色圆直径 32~34px，圆心 ≈(496,1081)，
    白字居中，笔画宽 5~6px。

    数字识别用 `glyphs.match_glyph`（`data/glyphs/game_glyphs.json` 那套字形库），
    实测「2」的 IoU 0.809、类间 margin 0.036——margin 比官方 MaaUma 的 0.04 阈值略低一点点，
    所以 match_glyph 里已经把「同一数字的多个变体」先合并再比类间差值。
    """
    import cv2
    import numpy as np
    from PIL import Image

    x0, y0, x1, y1 = region or CONSULT_BADGE_SCAN
    im = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    region_rgb = im[y0:y1, x0:x1]
    r, g, b = region_rgb[:, :, 0], region_rgb[:, :, 1], region_rgb[:, :, 2]
    pink = ((r > 190) & (g < 130) & (b > 80) & (b < 200)).astype(np.uint8)
    n, lab, stats, cent = cv2.connectedComponentsWithStats(pink, 8)
    cands = [
        (stats[i][0] + x0, stats[i][1] + y0, stats[i][2], stats[i][3], stats[i][4])
        for i in range(1, n)
        if 20 <= stats[i][2] <= 45 and 20 <= stats[i][3] <= 45 and stats[i][4] >= 250
    ]
    if not cands:
        return {"rect": None, "glyph": None}
    x, y, w, h, _ = max(cands, key=lambda t: t[4])
    # **裁切要留边**：只裁粉圆 bbox 时，白字（笔画 5~6px 且是反锯齿的）可能被切掉一部分，
    # 或被 2x2 开运算打断成半截（2026-12-14 实测 t001 的「3」只剩 7x13、分到 0.519）。
    # 改成向外扩 8px、不做开运算，按离圆心距离挑分量。
    pad = 8
    patch = im[max(0, y - pad): y + h + pad, max(0, x - pad): x + w + pad].astype(np.uint8)
    white = ((patch[:, :, 0] > 200) & (patch[:, :, 1] > 200) & (patch[:, :, 2] > 200)).astype(np.uint8)
    nn, ll, ss, cc = cv2.connectedComponentsWithStats(white, 8)
    cx0, cy0 = min(pad, x), min(pad, y)
    cx0 += w / 2
    cy0 += h / 2
    best = None
    for i in range(1, nn):
        cx, cy = cc[i]
        w_i, h_i, area_i = int(ss[i][2]), int(ss[i][3]), int(ss[i][4])
        if (area_i >= 25 and 4 <= w_i <= 22 and 10 <= h_i <= 24
                and ((cx - cx0) ** 2 + (cy - cy0) ** 2) ** 0.5 < 14):
            if best is None or area_i > best[0]:
                best = (area_i, i, ss[i])
    glyph = None
    if best:
        _, i, st = best
        glyph = (ll == i).astype(np.uint8)[st[1] : st[1] + st[3], st[0] : st[0] + st[2]]
    return {"rect": (int(x), int(y), int(w), int(h)), "glyph": glyph}


def read_consult_times(shot: str | Path, regions: tuple | None = None) -> dict:
    """读「商量」角标上的剩余次数（1~3，用字形库认）。

    **角标有两个位置**（实测）：
      · 主界面：商量按钮 (430,1090) 右上角，粉圆圆心 ≈(496,1081) → CONSULT_BADGE_SCAN
      · 训练页：左侧「商量」胶囊 (110,745) 右上角，粉圆圆心 ≈(138,693) → CONSULT_BADGE_SCAN_TRAINING
    只认主界面那个的话，每回合在训练页就永远读不到，只能靠「半年换一次」去猜——实测猜错过。

    返回 {"ok": bool, "value": int|None, "rect": ..., "score": float}。
    读不出来（次数 0 时角标不显示 / 字形库不认）时 ok=False，调用方**不要**拿它去覆盖账本。
    """
    from app.core import glyphs

    for region in (regions or (CONSULT_BADGE_SCAN, CONSULT_BADGE_SCAN_TRAINING)):
        badge = find_consult_badge(shot, region)
        if badge["glyph"] is None:
            continue
        r = glyphs.match_glyph(badge["glyph"])
        value = r["digit"] if r["ok"] and 0 <= (r["digit"] or 99) <= 3 else None
        if value is not None:
            return {"ok": True, "value": value, "rect": badge["rect"], "score": r["score"]}
        return {"ok": False, "value": None, "rect": badge["rect"], "score": r["score"]}
    return {"ok": False, "value": None, "rect": None, "score": 0.0}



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
    """训练界面 vs 育成主界面：几条证据里满足几条。

    为什么要多证据：主界面**也有**属性行和左侧类別面板，只看数字会把主界面当训练界面
    （2026-12-11 踩过：在主界面按训练格坐标点，点开了「商量」弹窗）。
    训练界面独有的是：① y185~235 那条「球類/搏鬥/自由 + 設施名」横幅，
    ② 底部 5 个训练格（点得到分类徽章），③「確定/連結」角标一带的 tile_row 模板分。

    **2026-12-11 夜修正（重要）**：`tile_row` 模板分不能再当主判据了——实测主界面
    0.309、训练界面 0.295，完全反过来了（模板是底部那条 674×156 的格子带，主界面底部
    那排圆按钮也能蹭到分）。现在以 **「確定」黄缎带** 为硬标志（`find_confirm`）：
    主界面实测 None、训练界面 (486,1134)/(614,1135)，两边干净分开。
    旧判据（横幅 + 3 条证据投票）只在缎带缺失时做兜底。
    """
    from app.core import vision
    from app.core.ocr import numbers_in

    ev = {}
    ev["banner"] = read_selected_color(shot) is not None
    colors = read_tile_colors(shot, None)
    # 底部 5 格的分类徽章能认出 ≥3 个 → 只有训练界面有这 5 个格子
    # （实测主界面只认得 1 个：那个位置的圆按钮蹭出来的假阳性）
    ev["tiles"] = sum(1 for c in colors if c) >= 3
    sc = vision.scores(vision.load(shot))
    ev["tile_row"] = sc["tile_row"] >= 0.28
    # 五维那一行能不能读全，也当「这是育成界面（主界面/训练界面）」的一条证据。
    # 2026-12-13 改：别再用整行 OCR（`numbers_in(55,846,665,884)` 读 5 个数）——
    # 那一行会被评级徽章污染（S→9、跨格粘连、掉尾位），`ensure_training` 里
    # 「at_home 且 stats」就偶发判成 False → 白等 20 秒然后停手（回合 70 踩到）。
    # 现在复用逐格读法（MaaUma 的 rois）。
    from app.core import stats as _stats

    ev["stats"] = _stats.read_five_stats(shot)["ok"]
    ev["ribbon"] = find_confirm(shot) is not None
    # **主界面一票否决**（2026-12-13 加）：`find_confirm` 会在主界面**误报**——把右下角
    # 「競賽」按钮那一带的黄色连通块当成「確定」缎带（实测 `ribbon=(673,1115)`，而真缎带
    # 都在 `y 1123~1135 / x 105~494`）。这样主界面会被判成训练界面，`read_placement` 白跑一轮
    # （虽然缎带-格心校验会让它停手，不会乱点，但等于空转）。
    # 底部「訓練」大按钮模板（`home_train_btn`）正好能一票否决：主界面 1.000、训练界面 ≤0.42。
    ev["home"] = at_home(shot)
    non_training = (ev["home"] or festival_stage(shot)
                    or career_end_confirm(shot) or consultable_popup(shot))
    ev["count"] = sum(1 for k, v in ev.items() if k not in ("count", "ribbon", "home") and v)
    # 缎带是硬标志（主界面 None / 训练界面有）；「刚进训练页、什么都没选中」那种帧没有缎带，
    # 靠 5 格徽章兜底（exec_verify 那种：徽章 3 个、缎带无）。
    # `not non_training` 是硬约束：主界面/比赛日/大会舞台/终局确认/可商量弹窗一律不算训练界面。
    ev["is_training"] = (ev["ribbon"] or ev["tiles"]) and not non_training
    return ev


def at_home(shot: str | Path) -> bool:
    """是不是停在「育成主界面」（休息/外出/商量/訓練/競賽 那排按钮那一页）。

    **2026-12-13 改判据**：底部按钮模板分，两种主界面形态各一个模板：
    · `home_train_btn`（普通主界面：底部「訓練」大按钮，阈值 0.85）——实测 1.000，其它页面 ≤0.424
    · `home_race_btn`（**比赛日**主界面：没有訓練/休息，右下「競賽+上場」，阈值 0.72）——
      非比赛日实测 ≤0.568，呼吸光效帧可低至 0.73~0.84

    为什么换掉 class_panel：那个模板（160×282）把**每回合都在变的 Lv 数字和「還剩N」**
    也框进去了，分数在 0.66~0.84 之间飘；夏天那次界面掉到 **0.664**（阈值 0.70）→ 主界面
    被判成「不在主界面」，主循环的 ensure_training 就会走错分支，`do_race` 也没法在比赛日启动。
    底部那排按钮是**静态 UI**：实测真主界面（含夏天版）**1.000**，训练界面 / 商量面板 /
    大會結束页 / 事件对话框 / 赛事列表 最高只有 0.424。

    为什么**不再**依赖「不是训练界面」这条 guard：`training_screen_evidence` 的硬证据是
    `find_confirm`（「確定」缎带），而它会在主界面上误报——把右下角「競賽」按钮那一带的
    黄色连通块当成缎带（2026-12-13 实测 `ribbon=(673,1115)`，真缎带都在 `y 1123~1135 / x 105~494`），
    `is_training=True`，结果主界面被这条 guard 直接否掉。底部按钮模板本身分得干干净净
    （1.000 vs ≤0.424），不需要它。
    （反方向的修法已经加在 `training_screen_evidence` 里：`ev["home"]` 一票否决。）
    """
    from app.core import vision

    try:
        shot = vision.load(shot)
        return (vision.match_score(shot, "home_train_btn") >= HOME_TRAIN_THRESHOLD
                or vision.match_score(shot, "home_race_btn") >= RACE_BTN_THRESHOLD)
    except Exception:  # noqa: BLE001 —— 读图失败就当「不在主界面」，调用方会去点返回
        return False


def race_day(shot: str | Path) -> bool:
    """是不是**比赛日**的主界面（底部没有「訓練/休息」，右下换成「競賽 + 上場」）。

    为什么单独一个函数：`at_home` 两种主界面形态都算「在家」，主循环拿到 True 就会去点
    「訓練」(360,1002)——比赛日那个位置没有训练按钮，点空了会白等一轮。所以主循环要先问
    `race_day()`，是的话改去跑 `tools/do_race.py`。
    模板 `home_race_btn` 取的是**左下「技能」按钮**：⚠️「競賽」按钮里的 1/2/3 门图标有动画，
    两个比赛日之间只有 0.507~0.597（2026-12-13 实测踩过）；呼吸光效帧在 0.73~0.84，
    非比赛日全量实测 ≤0.568，因此阈值设为 `RACE_BTN_THRESHOLD = 0.72`。
    """
    from app.core import vision

    try:
        return vision.match_score(vision.load(shot), "home_race_btn") >= RACE_BTN_THRESHOLD
    except Exception:  # noqa: BLE001 —— 读图失败就当不是比赛日
        return False


def festival_stage(shot: str | Path) -> bool:
    """是不是 U.A.F. 大会的**舞台页**（要做的是点下去开打）。

    两种形态（都实测过）：
    · 普通场次（TEST STAGE / TRIALS 1~3rd）：底部中间「上場 / U.A.F.」圆按钮 → 模板 `uaf_stage_btn`
      （2026-12-13 TRIALS 2nd 实测：舞台页 1.000，主界面 0.405 / 比赛日 0.290 / 大會結束 0.326 /
      綜合優勝 0.351 / 赛程表 0.460 / 训练界面 0.309）
    · **SHOW DOWN（最后一场）**：同一位置换成一个橙色大圆「開幕！」→ 模板 `uaf_opening_btn`
      （2026-12-13 資深級12月後半实测：本页 1.000，其它页 ≤0.48）
    两者都当「舞台页」，`do_uaf` 点 (360,1075) 两种按钮都能点到（圆心都在 (360,~1050)）。
    """
    from app.core import vision

    try:
        im = vision.load(shot)
        return (vision.match_score(im, "uaf_stage_btn") >= 0.80
                or vision.match_score(im, "uaf_opening_btn") >= 0.80)
    except Exception:  # noqa: BLE001
        return False


def consultable_popup(shot: str | Path) -> bool:
    """主界面上的「可商量！可以在 TRIALS xx 前进行 3 次商量了！」弹窗。

    大会结束（或半年刷新）后它盖在主界面上，**这时候 `at_home` 只有 0.842 < 0.85**，
    主循环会以为既不在主界面也不是训练界面而停手；而且它没有绿色按钮，`find_green_button`
    也认不出来 → 必须单独认、单独点「關閉(360,835)」。
    2026-12-13 实测：弹窗 1.000 / 半透明出现中 0.986，其它页面最高 0.51（阈值 0.85）。
    """
    from app.core import vision

    try:
        return vision.match_score(vision.load(shot), "consultable_popup") >= 0.85
    except Exception:  # noqa: BLE001
        return False


def career_end_confirm(shot: str | Path) -> bool:
    """是不是「培育結束確認」页（URA 决赛结束后或未达标结束时进入的终局页）。

    模板 `career_end_confirm` 取左上角静态横幅「培育結束確認」，不含角色/属性/粉丝数，全角色通用。
    实测（2026-12-16 全量回归）：终局页（`race_6_running`/`goal_after_*`/`dl_*`）1.000，
    其余 770+ 张非终局帧与 `20261215_newcareer2/shots/` 全量帧最高 0.525（阈值 0.85）。
    看到此页必须停手、绝不点「技能」或「培育結束！」，保留技能 Pt 给用户处理。
    """
    from app.core import vision

    try:
        return vision.match_score(vision.load(shot), "career_end_confirm") >= 0.85
    except Exception:  # noqa: BLE001
        return False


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
        # h≥75（原来 60）：**实测 720p 下真「確定」缎带 h=82~90**，而旁边「連結」小缎带 h=61~64、
        # 选中格发光边框 h≈61~63。用 60 做门槛时这些假阳性会以「面积更大」压过真缎带
        # （2026-12-13 实测 place_selected.png：真缎带 cx=116 h=82 area=3006 被 cx=243 h=63 area=2740 顶掉）。
        # w 上限放宽到 130：真缎带实测宽 72~112（第 2 格那帧 112，原来卡 110 会把真缎带也筛掉）。
        if 55 <= w <= 130 and h >= 75 and area >= 1500:
            if best is None or area > best[0]:
                best = (area, int(cents[i][0]), int(cents[i][1]) + y0)
        elif w > 130 and h >= 75 and area >= 1500:
            # 选中格的金色发光会和缎带连成一大块（实测 214x90，w 超过 130 上限）。
            # 发光只出现在**格子那一层**，缎带在格子下方 → 取这块的**下半带**（y 55%~100%）里
            # 黄色像素的最长连续段，它的中点就是缎带中心（实测 tile1→104、tile4→486，误差 ≤3px）。
            yy0 = y + int(h * 0.55)
            band = mask[yy0: y + h, x: x + w]
            cols = band.sum(axis=0)
            xs = [j for j, v in enumerate(cols) if v > 0]
            if xs:
                runs = []
                start = prev = xs[0]
                for j in xs[1:]:
                    if j - prev <= 3:
                        prev = j
                    else:
                        runs.append((start, prev))
                        start = prev = j
                runs.append((start, prev))
                runs.sort(key=lambda r: r[1] - r[0])
                s0, s1 = runs[-1]
                cx = x + (s0 + s1) // 2
                if best is None or area > best[0]:
                    best = (area, cx, y + h // 2 + y0)
    if best is None:
        # **兜底：模板匹配**（2026-12-14 实测）。选中格的**金色发光边框**会和黄缎带连成一块
        # （2114x90 area 6174，w 超过 130 上限）→ 色块法直接失败、read_placement 只好停手。
        # 这时用 confirm_badge 模板（74×66 的整块缎带）取 argmax：训练界面 0.84~0.85、
        # 主界面误命中只有 0.72 → 阈值 0.80 分得开。
        try:
            from app.core import vision

            im = vision.load(shot)
            tpl = vision.template("confirm_badge")
            res = cv2.matchTemplate(im.bgr, tpl, cv2.TM_CCOEFF_NORMED)
            _, mx, _, loc = cv2.minMaxLoc(res)
            if mx >= 0.80:
                th, tw = tpl.shape[:2]
                return (loc[0] + tw // 2, loc[1] + th // 2)
        except Exception:  # noqa: BLE001
            pass
    return (best[1], best[2]) if best is not None else None


def find_green_button(shot: str | Path) -> tuple[int, int] | None:
    """找界面上的「绿色确认按钮」（主界面休息确认、弹窗确定那种）。

    MaaUma 的 `_safe_green_confirm_button` 就是按绿色按钮找，不写死坐标；这里同思路：
    绿色（H 40~85、S>120、V>120）里挑**最「纯」的那块**（平均饱和度 S 最高），
    同分再比「谁更靠下」、再比面积。

    为什么是这个排序（2026-12-13 两次实测踩出来的）：
    · 大阪盃『目標達成！』页有两条斜绿缎带（532×129、area 23251）比真「繼續」(282×73、14455)
      **更大** → 原来按面积取会一路点缎带，回合卡死。换成「最靠下优先」后又踩到第二个坑：
    · 「確認商量內容」弹窗盖在商量面板上时，**下面那层被人为压暗**的「決定」在 y=1186、
      弹窗里真正的「商量」在 y=923 —— 按「最靠下」会点到压暗的假按钮，商量永远不执行。
      实测两者平均饱和度：真按钮 **228**、压暗的 **150**；缎带 160~161、奖励页真「繼續」168，
      所以「S 最高优先」正好把「真按钮 vs 压暗层 vs 缎带」区分开。
    """
    import cv2
    import numpy as np
    from PIL import Image

    img = np.asarray(Image.open(shot).convert("RGB"))
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    mask = ((hsv[:, :, 0] >= 40) & (hsv[:, :, 0] <= 85)
            & (hsv[:, :, 1] > 120) & (hsv[:, :, 2] > 120)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, stats, cents = cv2.connectedComponentsWithStats(mask, 8)
    sat = hsv[:, :, 1]
    best = None
    for i in range(1, n):
        w, h, area = int(stats[i][2]), int(stats[i][3]), int(stats[i][4])
        cx, cy = int(cents[i][0]), int(cents[i][1])
        # 只认「下半屏的宽按钮」：弹窗标题栏也是绿色大块，会把 (359,410) 这种误当按钮
        if not (w >= 120 and h >= 40 and area >= 4000 and cy >= 600
                and 2.0 <= w / max(h, 1) <= 7.0):
            continue
        # 左下角那对 `SKIP ▶▶`(≈255,1249) / `縮短版`(≈415,1249) 也是绿的，永远不是「確認/繼續」。
        # ⚠️ 阈值用 **1238**（不是 1200）：URA 決勝预赛的奖励页「繼續」在 **(360,1204)**，
        # 正中偏下，按 1200 会被当成底栏按钮砍掉（2026-12-13 实测卡在那一页）。
        if cy >= 1238 and cx <= 480:
            continue
        s_mean = float(sat[lab == i].mean()) if area else 0.0
        key = (round(s_mean), cy, area)
        if best is None or key > best[0]:
            best = (key, cx, cy)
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


# 「類別」三行圆标的 y（固定 UI，实测 378 / 500 / 622，间距 122）与合理区间
ROW_ANCHORS = {"blue": 378, "red": 500, "yellow": 622}
ROW_ANCHOR_BANDS = {"blue": (360, 435), "red": (470, 545), "yellow": (580, 655)}


def _row_anchors(hsv, cv2):
    """三行「类別」的圆标 y 坐标（蓝/红/黄各一个）。胶囊标在它上面。

    2026-12-11 夜重写：原来用的是**写死的三个 y**（378/500/622），
    但面板高度会随 Lv 位数变（Lv5 和 Lv112 的三行不一样高），
    实测现在三行圆标在 386 / ~500 / 607，写死那组只有「蓝」还对得上，
    一旦红或黄在激化，胶囊就落不进 20~110px 的窗口 → **静默漏检**。

    现在：在左侧面板找「圆标大小的高饱和块」（实测 72×(74~107)），
    按块内**中位色相**认色（蓝 90~130 / 红 ≤12 或 ≥165 / 黄 13~45），
    缺哪行就用另两行的间距把中点补出来。
    2026-12-17 修：扫描下界收窄到 y=670（避开左下角 y=703 的黄色「商量」按钮），
    并校验每行锚点落在对应 UI 区间且行距在 80..145px，异常时回退到 `ROW_ANCHORS`。
    """
    import numpy as np

    sub = hsv[335:670, 55:215]
    mask = ((sub[:, :, 1] > 130) & (sub[:, :, 2] > 130)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, lab, stats, cent = cv2.connectedComponentsWithStats(mask, 8)
    # 两档尺寸：① 行首圆标 72×(74~107)；② 「LvNN」彩色铭牌 ~66×40（圆标被面板底色粘住时用它顶上）
    ICON = (55, 90, 55, 120)
    BADGE = (50, 95, 30, 55)
    icons: dict[str, tuple[int, int]] = {}
    badges: dict[str, tuple[int, int]] = {}
    for i in range(1, n):
        x, y, w, h, area = [int(v) for v in stats[i]]
        is_icon = ICON[0] <= w <= ICON[1] and ICON[2] <= h <= ICON[3] and area >= 1500
        is_badge = BADGE[0] <= w <= BADGE[1] and BADGE[2] <= h <= BADGE[3] and area >= 600
        if not (is_icon or is_badge):
            continue
        patch = lab[y : y + h, x : x + w] == i
        hue = float(np.median(hsv[335 + y : 335 + y + h, 55 + x : 55 + x + w, 0][patch]))
        color = ("blue" if 90 <= hue <= 130 else
                 "red" if (hue <= 12 or hue >= 165) else
                 "yellow" if 13 <= hue <= 45 else None)
        if color is None:
            continue
        cy = int(cent[i][1]) + 335
        lo, hi = ROW_ANCHOR_BANDS[color]
        if not (lo <= cy <= hi):
            continue
        target = icons if is_icon else badges
        if color not in target or area > target[color][1]:
            target[color] = (cy, area)
    found = dict(badges)          # 先用铭牌打底
    found.update(icons)           # 圆标更靠上、更稳，有就用圆标
    anchors = {c: v[0] for c, v in found.items()}
    # 三行是等间距的，缺一行就用另两行补——**不能假设「上面那个就是蓝」**：
    # 实测蓝行圆标常被面板底色粘成一个 160×390 的大块而丢掉（tile3/stopped_now），
    # 那时剩下的是红(510)+黄(607)，按「上=蓝」会把胶囊判给红。
    if "red" in anchors and "yellow" in anchors and "blue" not in anchors:
        anchors["blue"] = 2 * anchors["red"] - anchors["yellow"]
    elif "blue" in anchors and "red" in anchors and "yellow" not in anchors:
        anchors["yellow"] = 2 * anchors["red"] - anchors["blue"]
    elif "blue" in anchors and "yellow" in anchors:
        anchors.setdefault("red", (anchors["blue"] + anchors["yellow"]) // 2)
    if len(anchors) < 3:
        return dict(ROW_ANCHORS)
    valid = all(ROW_ANCHOR_BANDS[c][0] <= anchors[c] <= ROW_ANCHOR_BANDS[c][1] for c in COLORS)
    g1 = anchors["red"] - anchors["blue"]
    g2 = anchors["yellow"] - anchors["red"]
    if not (valid and 80 <= g1 <= 145 and 80 <= g2 <= 145):
        return dict(ROW_ANCHORS)
    return anchors


def _pill_digit(crop) -> tuple[int | None, float]:
    """一颗激化胶囊（RGB 小图）→ (数字, 匹配分)。

    两套字库：先用**胶囊小字专用库** `data/glyphs/buff_digits.json`（用户 2026-12-14 自己截的
    「還剩1次 / 還剩2次」样本），达标（≥0.65）直接采信；不足再退到大号艺术字库 `game_glyphs.json`。

    ⚠️ 尺寸与位置门槛（2026-12-17 加固）：
      · 胶囊里数字宽 3~10px / 高 7~18px，位于「還剩」与「次」之间的中段水平区
      · 右上角贴边白噪声（`gy==0` 或 `gx+gw > crop_w-6`）实测会以 0.76~0.81 的高分误匹成 '1'，
        压过真正的 '2' → 过滤贴边连通域与左右非数字区即可根治。
    """
    import cv2
    import numpy as np

    from app.core import glyphs as _g

    crop_h, crop_w = crop.shape[:2]
    chsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    white = ((chsv[:, :, 1] < 90) & (chsv[:, :, 2] > 190)).astype(np.uint8)
    cn, lab, cst, _ = cv2.connectedComponentsWithStats(white, 8)
    buff_bk = _g.buff_bank()
    main_bk = _g.bank()
    best_buff: tuple[float, str | None] = (0.0, None)
    best_main: tuple[float, str | None] = (0.0, None)
    x_min = int(crop_w * 0.35)
    x_max = crop_w - 6
    for j in range(1, cn):
        gx, gy, gw, gh, ga = [int(v) for v in cst[j]]
        if not (3 <= gw <= 10 and 7 <= gh <= 18 and ga >= 10):
            continue
        if gy == 0 or gx < x_min or (gx + gw) > x_max:
            continue
        m = (lab == j).astype(np.uint8)[gy : gy + gh, gx : gx + gw]
        q = cv2.resize((m * 255), (24, 32), interpolation=cv2.INTER_AREA)
        qm = (q > 110).astype(np.uint8)
        for k, t in enumerate(buff_bk["masks"]):
            sc = int((qm & t).sum()) / max(int((qm | t).sum()), 1)
            if sc > best_buff[0]:
                best_buff = (sc, buff_bk["labels"][k])
        for k, t in enumerate(main_bk["masks"]):
            sc = int((qm & t).sum()) / max(int((qm | t).sum()), 1)
            if sc > best_main[0]:
                best_main = (sc, main_bk["labels"][k])
    if best_buff[1] is not None and best_buff[0] >= 0.65:
        return int(best_buff[1]), float(best_buff[0])
    best = best_buff if best_buff[0] >= best_main[0] else best_main
    digit = int(best[1]) if best[1] is not None and best[0] >= 0.60 else None
    return digit, float(best[0])


def read_buffs(shot: str | Path) -> dict:
    """读左侧「類別」三行的「還剩N次」粉色小标 → 激化(buff)状态。

    规则（用户确认，2026-12-11 纠正版）：
      · 某色竞技设施**跨过 50 的整倍数**（50 / 100 / 150…）时触发一次激化
      · **每次触发固定给 2 次训练**的加成（效果持续「两次训练」，不是两回合）
      · **只有训练会消耗激化次数**；休息 / 外出 / 比赛都不消耗
      · 所以界面上「還剩N次」= **还剩几次训练能吃到加成**，N 与当前等级没有换算关系
        （多次触发可以叠加，N 可能是 2、4、6…）
    UmaAi 字段：`uaf_buffActivated` / `uaf_buffNum`（3 个，蓝/红/黄），
    Num 直接照抄屏幕上的 N，不要自己拿等级去推。

    ⚠️ 行归属不能按固定 y 段分（踩过：把黄色的胶囊算成红色了）。
    正确做法：先找三行各自的**圆标**当锚点（见 `_row_anchors`），再看胶囊落在
    **哪个锚点上方 10~140px**。
    """
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import glyphs as _g

    img = np.asarray(Image.open(shot).convert("RGB"))
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    anchors = _row_anchors(hsv, cv2)
    out = {c: {"active": False, "num": 0} for c in ("blue", "red", "yellow")}
    if not anchors:
        return out
    out["_anchors"] = dict(anchors)

    band = hsv[340:790, 20:215]
    mask = (((band[:, :, 0] >= 155) | (band[:, :, 0] <= 8))
            & (band[:, :, 1] > 140) & (band[:, :, 2] > 150)).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(mask, 8)
    pills = []
    for i in range(1, n):
        x, y, w, h, area = [int(v) for v in st[i]]
        if 40 <= w <= 110 and 14 <= h <= 32 and area >= 300:
            pills.append((x, y + 340, w, h, area))

    for x, y, w, h, _ in pills:
        # 归到「下方 10~140px 内最近的锚点」（面板高度会变，窗口不能太窄）
        cands = [(ay - y, c) for c, ay in anchors.items() if 10 <= (ay - y) <= 140]
        if not cands:
            continue
        _, color = min(cands)
        crop = img[y : y + h, 20 + x : 20 + x + w]
        num, score = _pill_digit(crop)
        if num is None:
            # 兜底：字形都认不出时，整颗胶囊先试 OCR（3~6 倍），再试「只裁数字区」（6/8 倍）。
            try:
                from app.core.ocr import numbers_in

                for _scale in (3, 4, 5, 6):
                    got = numbers_in(shot, (20 + x, y, 20 + x + w, y + h), scale=_scale)
                    if len(got) == 1 and 0 <= got[0] <= 9:
                        num = int(got[0])
                        break
                if num is None:
                    box = (20 + x + 28, y, 20 + x + 50, y + h)
                    for _scale in (6, 8):
                        nums = numbers_in(shot, box, scale=_scale)
                        if len(nums) == 1 and 0 <= nums[0] <= 9:
                            num = int(nums[0])
                            break
            except Exception:  # noqa: BLE001 —— 兜底失败就保持 None，上层会 warn
                pass
        out[color] = {"active": True, "num": num, "score": round(score, 2),
                      "pill_y": y, "row_y": anchors[color]}
    return out


# ---------------------------------------------------------------- 競技類別詳情：一次读全 15 个训练等级

DETAIL_ROWS = (("blue", 200, 234), ("red", 500, 534), ("yellow", 800, 834))


def read_levels_detail(shot: str | Path) -> dict | None:
    """「競技類別詳情」面板 → 三色 × 五训练 的等级。

    点「類別」右边的 ⓘ（约 (190,350)）打开，**一屏同时列出三色**；每色右侧 5 个图标下面写 LvN
    （速/耐/力/根/智）。实测真值：球類 → [6,12,13,17,10]，搏鬥 → [1,5,4,11,6]，自由 → [26,16,21,26,13]。

    读法（踩了很多坑后的做法）：
      · 这 5 个标签的 x 是固定的（绝对 300/385/465/545/630），y 是三行固定带
      · 字色**不统一**（橙 / 深色 / 同一行里混着来），所以每个标签**两种掩码都试一遍**，取匹配分高的
      · 每组是 "L" "v" + 1~2 个数字，跳过前面两个字符；少于 3 个字符时取最后一个
    """
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import glyphs as _g

    img = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    bank = _g.bank()
    x_centers = (300, 385, 465, 545, 630)
    out: dict = {}
    for color, y0, y1 in DETAIL_ROWS:
        vals: list[int] = []
        for cx in x_centers:
            box = img[y0:y1, max(0, cx - 30) : cx + 32]
            if box.size == 0:
                vals = []
                break
            r, g, b = box[:, :, 0], box[:, :, 1], box[:, :, 2]
            gray = (r + g + b) / 3.0
            masks = {
                "orange": ((r > 140) & (r - b > 60) & (g > 50) & (g < 200)).astype(np.uint8),
                "dark": (gray < 150).astype(np.uint8),
            }
            best_digit = (0.0, None)
            for mask in masks.values():
                n, lab, st, _ = cv2.connectedComponentsWithStats(mask, 8)
                chars = []
                for i in range(1, n):
                    x, y, w, h, area = [int(v) for v in st[i]]
                    if area >= 12 and 3 <= w <= 16 and 9 <= h <= 18:
                        chars.append((x, y, w, h, i))
                if not chars:
                    continue
                chars.sort(key=lambda c: c[0])
                take = chars[2:] if len(chars) > 2 else chars[-1:]
                digits, score = "", 0.0
                for x, y, w, h, i in take:
                    sub = (lab == i).astype(np.uint8)[y : y + h, x : x + w]
                    q = cv2.resize((sub * 255), (24, 32), interpolation=cv2.INTER_AREA)
                    qm = (q > 110).astype(np.uint8)
                    bd = (0.0, None)
                    for k, t in enumerate(bank["masks"]):
                        sc = int((qm & t).sum()) / max(int((qm | t).sum()), 1)
                        if sc > bd[0]:
                            bd = (sc, bank["labels"][k])
                    if bd[1] is not None and bd[0] >= 0.45:
                        digits += bd[1]
                        score += bd[0]
                # 两位数被吃掉一位的兜底：字符 ≥4 个却只读出 1 位，就再试「从第 2 个字符起」并取 2 位
                if len(digits) == 1 and len(chars) >= 4:
                    alt = ""
                    for x, y, w, h, i in chars[1:]:
                        sub = (lab == i).astype(np.uint8)[y : y + h, x : x + w]
                        q = cv2.resize((sub * 255), (24, 32), interpolation=cv2.INTER_AREA)
                        qm = (q > 110).astype(np.uint8)
                        bd = (0.0, None)
                        for k, t in enumerate(bank["masks"]):
                            sc = int((qm & t).sum()) / max(int((qm | t).sum()), 1)
                            if sc > bd[0]:
                                bd = (sc, bank["labels"][k])
                        if bd[1] is not None and bd[0] >= 0.45:
                            alt += bd[1]
                    if len(alt) == 2:
                        digits, score = alt, score + 0.1
                if digits and score > best_digit[0]:
                    best_digit = (score, digits)
            if best_digit[1] is None:
                vals = []
                break
            vals.append(int(best_digit[1]))
        out[color] = vals if len(vals) == 5 else None
    return out if any(out.values()) else None


def find_race_skip_button(shot_path: str | Path, threshold: float = 0.78) -> tuple[int, int] | None:
    """比赛/演出右下角双箭头跳过按钮（▶▶|，720×1280 约在 (560, 1221)）。

    只在右下角区域 (490..690, 1160..1280) 匹配静态白底棕标模板，避免误触其他页面。
    """
    import cv2

    from app.core import vision

    shot = vision.load(shot_path)
    if shot.bgr.shape[0] < 1280 or shot.bgr.shape[1] < 720:
        return None
    tpl = vision.template("race_skip_btn")
    x0, y0, x1, y1 = 490, 1160, 690, 1280
    roi = shot.bgr[y0:y1, x0:x1]
    if roi.shape[0] < tpl.shape[0] or roi.shape[1] < tpl.shape[1]:
        return None
    res = cv2.matchTemplate(roi, tpl, cv2.TM_CCOEFF_NORMED)
    _, score, _, loc = cv2.minMaxLoc(res)
    if float(score) < threshold:
        return None
    return (x0 + int(loc[0]) + tpl.shape[1] // 2, y0 + int(loc[1]) + tpl.shape[0] // 2)
