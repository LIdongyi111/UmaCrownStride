"""UAF 剧本专属视觉识别：红黄蓝格色、15 格竞技等级、3 色激化、商量角标、大会舞台与可商量弹窗。

本模块只放 UAF 剧本独有的视觉与坐标逻辑；跨剧本通用界面判定见 `app/core/screen.py`。
"""

from __future__ import annotations

import re
from pathlib import Path

from app.core.ocr import ocr_region
from app.core.screen import TILE_CENTERS, TILE_NAME, selected_tile

COLORS = ("blue", "red", "yellow")
COLOR_CN = {"blue": "蓝", "red": "红", "yellow": "黄"}

# 競技類別詳情 面板：三色的 Lv 行 y 坐标（同一次截图里三色都在）
LEVEL_ROW_Y = {"blue": 211, "red": 506, "yellow": 801}
LEVEL_BOX_X = (270, 690)

# 左「類別」三行：+N 徽章出现在被选中训练所属颜色那一行的右侧
BOOST_BOX_Y = {"blue": 388, "red": 503, "yellow": 588}
BOOST_BOX_X = (122, 168)

EMBLEM_BOX = (14, 1114, 52, 1148)
EMBLEM_REL = (-55, 1110, -10, 1150)  # 相对每格中心：左下角红黄蓝分类徽章
BANNER_SCAN = (60, 330, 150, 270)    # 选中训练上方那条「搏鬥 神速空手道」横幅

PANEL_I = (167, 330)                 # 训练页「類別」右上角的 ⓘ
PANEL_CLOSE = (360, 1180)

# 主界面「商量」按钮 (430,1090) 右上角角标 / 训练页左侧「商量」胶囊 (110,745) 右上角角标
CONSULT_BADGE_SCAN = (400, 1030, 560, 1140)
CONSULT_BADGE_SCAN_TRAINING = (114, 666, 168, 724)

_RE_LV = re.compile(r"Lv\s*(\d{1,3})", re.IGNORECASE)
_LEVEL_SLOT_X = (300, 385, 465, 545, 630)

BUFF_HUE = {"blue": (95, 125), "red": None, "yellow": (18, 38)}
ROW_ANCHORS = {"blue": 378, "red": 500, "yellow": 622}
ROW_ANCHOR_BANDS = {"blue": (360, 435), "red": (470, 545), "yellow": (580, 655)}
DETAIL_ROWS = (("blue", 200, 234), ("red", 500, 534), ("yellow", 800, 834))


# ---------------------------------------------------------------- 竞技类别 15 级等级


def _read_level_slot_glyph(shot: str | Path, cx: int, y: int) -> int | None:
    """单格等级字形库兜底（专补整行 Windows OCR 漏掉的橙色细字如 Lv11）。"""
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import glyphs as _g

    from app.core import frame_store
    img = frame_store.read_rgb(shot).astype(int)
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
    """读「競技類別詳情」面板：三色各自的 5 个设施 Lv。"""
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
    """点 i 按钮 → 事件驱动高频轮询弹窗出现并读 15 级 → 關閉，回训练界面。"""
    import time

    adb.tap(*PANEL_I, settle=0.10)
    last_res: dict = {c: {"levels": [], "ok": False} for c in COLORS}
    try:
        deadline = time.monotonic() + 2.2
        while True:
            adb.screenshot(save)
            res = read_levels(save)
            last_res = res
            if all(res[c]["ok"] for c in COLORS):
                return res
            if time.monotonic() >= deadline:
                return last_res
            time.sleep(0.06)
    finally:
        adb.tap(*PANEL_CLOSE, settle=0.10)


# ---------------------------------------------------------------- 红黄蓝训练格颜色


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
    """已废弃：保留兼容，统一返回 None。"""
    return None


def read_boosted_color(shot: str | Path) -> str | None:
    return boosted_color(shot)


def read_selected_color(shot: str | Path) -> str | None:
    """选中训练上方横幅底色 = 该训练当前的颜色（蓝/红/黄）。"""
    import numpy as np
    from PIL import Image

    from app.core import frame_store
    im = frame_store.read_rgb(shot).astype(int)
    x0, x1, y0, y1 = BANNER_SCAN
    runs: list[tuple[str, int]] = []
    for y in range(y0, min(y1, im.shape[0])):
        name, _ = _classify(im[y : y + 1, x0:x1], min_frac=0.5)
        if name:
            runs.append((name, y))
    if not runs:
        return None
    best = ("", 0, 0)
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
    """五格各自的红黄蓝颜色。"""
    import numpy as np
    from PIL import Image

    from app.core import frame_store
    im = frame_store.read_rgb(shot).astype(int)
    out: list[str | None] = []
    for c in TILE_CENTERS:
        l, t, r, b = EMBLEM_REL
        out.append(_classify(im[t:b, max(0, c + l) : c + r])[0])
    if selected is not None and 0 <= selected < 5:
        banner = read_selected_color(shot)
        if banner:
            out[selected] = banner
    return out


def describe(shot: str | Path) -> str:
    """人看的摘要：选中哪格与五格红黄蓝颜色。"""
    sel = selected_tile(shot)
    colors = read_tile_colors(shot, sel)
    bits = [f"{TILE_NAME[i]}:{COLOR_CN.get(c, '?') if c else '?'}" for i, c in enumerate(colors)]
    head = f"选中 {TILE_NAME[sel] if sel is not None else '?'}（{COLOR_CN.get(colors[sel], '?') if sel is not None else '?'}）"
    return head + "  " + " ".join(bits)


# ---------------------------------------------------------------- 商量角标 & 大会舞台 & 可商量弹窗


def find_consult_badge(shot: str | Path, region: tuple[int, int, int, int] | None = None) -> dict:
    """找「商量」牌子右上角粉色数字角标，并把白字抠出来。"""
    import cv2
    import numpy as np
    from PIL import Image

    x0, y0, x1, y1 = region or CONSULT_BADGE_SCAN
    from app.core import frame_store
    im = frame_store.read_rgb(shot).astype(int)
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
    pad = 8
    patch = im[max(0, y - pad) : y + h + pad, max(0, x - pad) : x + w + pad].astype(np.uint8)
    white = ((patch[:, :, 0] > 200) & (patch[:, :, 1] > 200) & (patch[:, :, 2] > 200)).astype(np.uint8)
    nn, ll, ss, cc = cv2.connectedComponentsWithStats(white, 8)
    cx0, cy0 = min(pad, x), min(pad, y)
    cx0 += w / 2
    cy0 += h / 2
    best = None
    for i in range(1, nn):
        cx, cy = cc[i]
        w_i, h_i, area_i = int(ss[i][2]), int(ss[i][3]), int(ss[i][4])
        if (
            area_i >= 25
            and 4 <= w_i <= 22
            and 10 <= h_i <= 24
            and ((cx - cx0) ** 2 + (cy - cy0) ** 2) ** 0.5 < 14
        ):
            if best is None or area_i > best[0]:
                best = (area_i, i, ss[i])
    glyph = None
    if best:
        _, i, st = best
        glyph = (ll == i).astype(np.uint8)[st[1] : st[1] + st[3], st[0] : st[0] + st[2]]
    return {"rect": (int(x), int(y), int(w), int(h)), "glyph": glyph}


def read_consult_times(shot: str | Path, regions: tuple | None = None) -> dict:
    """读「商量」角标上的剩余次数（1~3）。"""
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


def festival_stage(shot: str | Path) -> bool:
    """是不是 U.A.F. 大会的舞台页（普通场次 uaf_stage_btn 或 SHOW DOWN uaf_opening_btn）。"""
    from app.core import vision

    try:
        im = vision.load(shot)
        return (
            vision.match_score(im, "uaf_stage_btn", scenario="uaf") >= 0.80
            or vision.match_score(im, "uaf_opening_btn", scenario="uaf") >= 0.80
        )
    except Exception:  # noqa: BLE001
        return False


def consultable_popup(shot: str | Path) -> bool:
    """主界面上的「可商量！」弹窗。"""
    from app.core import vision

    try:
        return vision.match_score(vision.load(shot), "consultable_popup", scenario="uaf") >= 0.85
    except Exception:  # noqa: BLE001
        return False


def training_tile_evidence(shot: str | Path) -> dict[str, bool]:
    """提供给 `screen.training_screen_evidence` 的 UAF 专属辅助证据。"""
    colors = read_tile_colors(shot, None)
    return {
        "banner": read_selected_color(shot) is not None,
        "tiles": sum(1 for c in colors if c) >= 3,
    }


def is_non_training_page(shot: str | Path) -> bool:
    """UAF 专属非训练页（大会舞台页或可商量弹窗）。"""
    return festival_stage(shot) or consultable_popup(shot)


# ---------------------------------------------------------------- 3 色激化（buff）


def _row_anchors(hsv, cv2):
    import numpy as np

    sub = hsv[335:670, 55:215]
    mask = ((sub[:, :, 1] > 130) & (sub[:, :, 2] > 130)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, lab, stats, cent = cv2.connectedComponentsWithStats(mask, 8)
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
        color = (
            "blue" if 90 <= hue <= 130 else
            "red" if (hue <= 12 or hue >= 165) else
            "yellow" if 13 <= hue <= 45 else None
        )
        if color is None:
            continue
        cy = int(cent[i][1]) + 335
        lo, hi = ROW_ANCHOR_BANDS[color]
        if not (lo <= cy <= hi):
            continue
        target = icons if is_icon else badges
        if color not in target or area > target[color][1]:
            target[color] = (cy, area)
    found = dict(badges)
    found.update(icons)
    anchors = {c: v[0] for c, v in found.items()}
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
    """读左侧「類別」三行的「還剩N次」粉色小标 → 激化(buff)状态。"""
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import frame_store
    img = frame_store.read_rgb(shot)
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    anchors = _row_anchors(hsv, cv2)
    out = {c: {"active": False, "num": 0} for c in ("blue", "red", "yellow")}
    if not anchors:
        return out
    out["_anchors"] = dict(anchors)

    band = hsv[340:790, 20:215]
    mask = (
        ((band[:, :, 0] >= 155) | (band[:, :, 0] <= 8))
        & (band[:, :, 1] > 140)
        & (band[:, :, 2] > 150)
    ).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(mask, 8)
    pills = []
    for i in range(1, n):
        x, y, w, h, area = [int(v) for v in st[i]]
        if 40 <= w <= 110 and 14 <= h <= 32 and area >= 300:
            pills.append((x, y + 340, w, h, area))

    for x, y, w, h, _ in pills:
        cands = [(ay - y, c) for c, ay in anchors.items() if 10 <= (ay - y) <= 140]
        if not cands:
            continue
        _, color = min(cands)
        crop = img[y : y + h, 20 + x : 20 + x + w]
        num, score = _pill_digit(crop)
        if num is None:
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
            except Exception:  # noqa: BLE001
                pass
        out[color] = {
            "active": True,
            "num": num,
            "score": round(score, 2),
            "pill_y": y,
            "row_y": anchors[color],
        }
    return out


def read_levels_detail(shot: str | Path) -> dict | None:
    """「競技類別詳情」面板 → 三色 × 五训练 的等级（字形库直读版）。"""
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import glyphs as _g

    from app.core import frame_store
    img = frame_store.read_rgb(shot).astype(int)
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
