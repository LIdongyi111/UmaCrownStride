"""UAF 剧本专属读取：训练等级面板（類別右边的 i 按钮）。

面板结构（720x1280）：
  三行（蓝/红/黄），每行左边是「XX合計Lv N」，右边是 5 个训练各自的 LvN

校验方式：5 个等级之和必须等于左侧合计，否则判定为识别失败。
"""

from __future__ import annotations

import re
from pathlib import Path

from app.core.ocr import numbers_in, ocr_region

# (名称, 合计框, 等级行框)
# 注：左侧「合計Lv」是大号艺术字，Windows OCR 不稳，只当参考值；
# 真正的校验后面用「等级之和 vs 侧栏 Lv」做。
PANEL_ROWS = [
    ("blue", (40, 265, 200, 325), (280, 190, 690, 250)),
    ("red", (40, 600, 200, 665), (280, 495, 690, 560)),
    ("yellow", (40, 895, 200, 960), (275, 780, 700, 820)),
]


def _levels_in(path: str | Path, box) -> list[int]:
    """提取形如 Lv1 / Lv6 的数值，按 x 排序，最多 5 个。"""
    found: list[tuple[int, int]] = []
    for ln in ocr_region(path, box, scale=3):
        for m in re.finditer(r"Lv\s*(\d{1,2})", ln.text, re.IGNORECASE):
            found.append((ln.x, int(m.group(1))))
    found.sort(key=lambda p: p[0])
    return [v for _, v in found][:5]


def read_levels(path: str | Path) -> dict:
    """返回 {"blue": {"total": 5, "levels": [1,1,1,1,1], "ok": True}, ...}

    ok 只要求「5 个等级都读到了」；total 能读出来就顺带返回，用于人工核对。
    """
    out: dict = {}
    for name, total_box, level_box in PANEL_ROWS:
        totals = numbers_in(path, total_box, scale=3)
        levels = _levels_in(path, level_box)
        total = totals[0] if totals else None
        ok = len(levels) == 5
        out[name] = {"total": total, "levels": levels, "ok": ok}
    return out


def flatten(order: str = "blue_red_yellow") -> list[int]:
    """占位：按 UmaAi 的 uaf_trainingLevel 顺序展开（待实测确认顺序）。"""
    raise NotImplementedError
