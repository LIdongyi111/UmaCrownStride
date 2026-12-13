"""羁绊条读取：头像下面那条 5 格进度条 → 0~100。

MaaUma 的对应实现是 `pacer/backend/core/support_bond_bar.py`
（`measure_bond_bar` → 用 LAB 逐列距离量「左侧填满前缀」的占比，返回 0~1 的 fill_ratio）。
这里沿用同样的思路（量前缀占比），判据换成这套 UI 的实际配色：

  · 条子上/下描边 = 深灰 (73,73,77) / (101,101,101)，横跨整条，很好认
  · 空槽       = 中灰 (109,108,117)
  · 已填       = 青色/绿色/黄色（见 `_fill_color`）；第 4 格起会闪彩（彩虹），所以「填」不写死颜色，只排除空灰
  · 5 格 = 100 → friendship = round(占比 × 100)

⚠️ **75~80 这一段光看比例分不出来**（用户 2026-12-13 确认）：4 格全满但条子还是绿/蓝
就是 79「友情训练未开」，比例到 0.80 也只是恰好填满第 4 格；只有条子变黄才是 80 以上，
金色「MAX」文字才是 100。实测茶座 0.847 → 旧代码报 85，实际是 79。所以 measure()
在「颜色不是黄 且 比例 ≥0.75」时把结果压到 79（`why="band_lt80"`）。

实测（2026-12-11，720x1280）：条子内部高 9px、宽约 85px，每格约 17px，格间 2px 分隔。
"""

from __future__ import annotations

import numpy as np

BORDER_TOP = (73, 73, 77)
EMPTY_GRAY = (109, 108, 117)
CYAN = (42, 192, 255)

SCAN_X = (580, 705)


def _near(px: np.ndarray, ref: tuple[int, int, int], tol: int) -> bool:
    return bool(np.abs(px - np.array(ref)).max() <= tol)


def _longest_run(mask: list[bool]) -> int:
    best = cur = 0
    for v in mask:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


def _find_bar(img: np.ndarray, head_y: int) -> tuple[int, int, int, int] | None:
    """返回条子的 (y_top, y_bottom, x_left, x_right)；找不到给 None。

    认描边不认「深色像素数」：条子的上下描边是**一整条连续横线**（≥60px 连续），
    而头像/头发那种深色是零散的，用连续长度就能区分开。
    """
    h, w = img.shape[:2]
    for y in range(max(0, head_y - 6), min(h, head_y + 60)):
        row = img[y, SCAN_X[0] : SCAN_X[1]]
        mask = [_near(px, BORDER_TOP, 14) for px in row]
        if _longest_run(mask) < 60:
            continue
        xs = [SCAN_X[0] + i for i, v in enumerate(mask) if v]
        x_left, x_right = min(xs), max(xs)
        for y2 in range(y + 9, min(h, y + 22)):
            row2 = img[y2, x_left : x_right + 1]
            # 下描边是「纯灰」的暗线（r≈g≈b），空槽那圈灰是偏蓝的 (109,108,117)，别混
            mask2 = [
                (int(px.max()) - int(px.min()) <= 6) and 60 <= int(px.max()) <= 118
                for px in row2
            ]
            if _longest_run(mask2) >= max(40, int(len(row2) * 0.6)):
                return y + 2, y2 - 1, x_left + 2, x_right - 2
        return y + 2, y + 11, x_left + 2, x_right - 2
    return None


def _looks_like_max(img: np.ndarray, head_y: int) -> bool:
    """羁绊满时那条不是「格子条」，而是深底 + 金色「MAX」字样。

    用户确认：**支援卡羁绊条显示 MAX 就是 100 羁绊**。
    实测这种条子的上下描边跟普通条不一样，`_find_bar` 会直接返回 None（=读不到），
    但条子那一带会有大量金色字（占整行 20% 以上）。所以判据：
    `_find_bar` 找不到 + 头像下方那一带有金色 → 当 MAX 处理。
    """
    best = 0.0
    for y in range(max(0, head_y + 20), min(img.shape[0], head_y + 65)):
        row = img[y, 590:700]
        gold = ((row[:, 0] > 150) & (row[:, 1] > 100) & (row[:, 1] < 210)
                & (row[:, 2] < 130) & ((row[:, 0] - row[:, 2]) > 70))
        best = max(best, float(gold.mean()))
    return best >= 0.20


def _fill_color(filled_px: list) -> str | None:
    """已填格的主色（用户 2026-12-13 确认的规则）：

    · 蓝 / 绿  → **还没到 80**
    · 黄 / 橙  → **80 以上**（满格也是黄的，不等于 100）
    · 金色「MAX」文字 → 100（走 `_looks_like_max`，跟这里无关）

    实测（RGB）：记者 (42,189,250) 蓝、茶座 (160,228,30) 绿、万籁 (253,172,30) 黄。
    所以 4 格全满也可能是「79 还没到 80」，光看填充比例分不出来，必须看颜色。
    """
    if not filled_px:
        return None
    r, g, b = np.array(filled_px, dtype=float).mean(axis=0)
    if b > r + 30:
        return "blue"
    if g >= r and g >= b:
        return "green"
    return "yellow"


def measure(img_rgb: np.ndarray, head_y: int, is_friend: bool = False) -> dict:
    """返回 {"ratio": 0~1, "friendship": 0~100, "ok": bool}。

    is_friend=True（友人卡，如 `[友]都留岐涼花`）：**不套下面那两条颜色推断**，
    直接按填充比例给值。用户 2026-12-13 确认：友人卡不参与「满格黄=99 / 绿=未到80」这套判断。
    """
    img = img_rgb.astype(int)
    bar = _find_bar(img, head_y)
    if bar is None:
        # MAX（满羁绊）：条子被「MAX」字样取代，识别不出普通条 → 直接记 100
        if _looks_like_max(img, head_y):
            return {"ratio": 1.0, "friendship": 100, "ok": True, "why": "max"}
        return {"ratio": None, "friendship": None, "ok": False, "why": "no_bar"}
    y0, y1, x0, x1 = bar
    if y1 - y0 < 4 or x1 - x0 < 30:
        return {"ratio": None, "friendship": None, "ok": False, "why": "bar_too_small"}

    y = (y0 + y1) // 2
    row = img[y, x0:x1]
    filled = empty = 0
    filled_px: list = []
    for px in row:
        if _near(px, EMPTY_GRAY, 14):
            empty += 1
        elif _near(px, CYAN, 60) or (int(px.max()) - int(px.min()) >= 50 and int(px.min()) < 210):
            filled += 1
            filled_px.append(px)
    total = filled + empty
    if total < 25:
        return {"ratio": None, "friendship": None, "ok": False, "why": f"few_cells({total})"}
    ratio = filled / total
    friendship = int(round(ratio * 100))
    color = _fill_color(filled_px)
    band_capped = False
    if not is_friend:
        # **100 只有金色「MAX」文字才算**（那种条 `_find_bar` 找不到，上面已提前 return）。
        # 条子满格变黄最多到 99：实测万籁 5 格全黄但没写 MAX，用户确认实际是 98/99。
        if color == "yellow" and friendship > 99:
            friendship = 99
        # **75~80 这一段只有颜色能分辨**：4 格填满但还没变黄 = 79（友情训练还没开），
        # 不能因为「比例到 0.8 了」就报成 80 以上——实测茶座就是 0.847 → 85 的假高值。
        if color != "yellow" and ratio >= 0.75:
            if friendship > 79:
                friendship = 79
                band_capped = True
    return {
        "ratio": round(ratio, 3),
        "friendship": friendship,
        "ok": True,
        "why": ("band_lt80" if band_capped else ("friend_card" if is_friend else "")),
        "row": y,
        "filled": filled,
        "empty": empty,
        "color": color,
    }
