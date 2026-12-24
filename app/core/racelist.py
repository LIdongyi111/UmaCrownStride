"""读「競賽一覧」里的比赛卡片：等级（OP / G1 / G2 / G3）+ 距离 + 场地。

用户 2026-12-14 的规则：**除了 OP 都跑**、**场地和距离资质都要 ≥C**。
赛程表（哪天有哪些比赛）来自 `app/core/races.py`（抄 MaaUma 的 race_catalog.json）；
这里只负责把屏幕上的卡片读出来，好决定「点哪一张」。

实测版式（720×1280）：

```
[ OP ] 京都 草地 1800m (一哩) 順・外        ← 等级徽章 + 元信息行
  +1,700 人      ★草地 ★一哩
```

* 等级徽章：x 265~360 的彩色小条，**按色相分**（OpenCV HSV 0~179 标度）：OP 橙(H≈8~34)、
  G3 绿(H≈50~85)、G2 红/粉(H≈160~180 或 0~6)、G1 蓝(H≈95~125)。认不出色相就记 "?"（调用方应当跳过）。
* 元信息行在徽章同一水平带的右侧：距离用 OCR（`ocr.numbers_in` 只认数字，稳），
  场地用「草地」模板匹配（匹配不上就当沙地 → 沙地资质 F，本来也不跑）。
* 卡片点选：点名字框 (145, 徽章y+95) 可以选中该卡（不消耗回合）。
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from app.core.ocr import numbers_in, ocr_region

BADGE_X0, BADGE_X1 = 262, 362
CANVAS_Y0, CANVAS_Y1 = 680, 1040


def _hue_class(mean_h: float) -> str:
    if 8 <= mean_h <= 34:
        return "OP"
    if 50 <= mean_h <= 85:
        return "G3"
    if 160 <= mean_h <= 180 or 0 <= mean_h <= 6:
        return "G2"
    if 95 <= mean_h <= 125:
        return "G1"
    return "?"


def _badges(hsv: np.ndarray) -> list[dict]:
    sub = hsv[CANVAS_Y0:CANVAS_Y1, BADGE_X0:BADGE_X1]
    H, S, V = sub[:, :, 0].astype(int), sub[:, :, 1].astype(int), sub[:, :, 2].astype(int)
    mask = ((S > 90) & (V > 90)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, _, st, ce = cv2.connectedComponentsWithStats(mask, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = [int(v) for v in st[i]]
        if w >= 55 and 20 <= h <= 60 and area >= 800:
            sel = mask[y:y + h, x:x + w].astype(bool)
            hue = H[y:y + h, x:x + w][sel]
            out.append({"y": y + CANVAS_Y0, "x": x + BADGE_X0, "w": w, "h": h,
                        "grade": _hue_class(float(np.median(hue))),
                        "hue": int(np.median(hue))})
    out.sort(key=lambda b: b["y"])
    return out


def _surface(shot: str | Path, img: np.ndarray, meta_y: int) -> tuple[str | None, float]:
    """元信息行里「草地/沙地/泥地」识别：优先 OCR（国服/台服零误差），读不到再回退多服模板匹配。"""
    box = (366, max(0, meta_y - 8), 460, min(img.shape[0], meta_y + 40))
    # 1) 优先用 OCR 直接读「草 / 泥 / 沙」，彻底摆脱台服单一模板在国服字体上误判的问题
    try:
        lines = ocr_region(shot, box, scale=3)
        txt = "".join(ln.text for ln in lines).replace(" ", "")
        if "草" in txt:
            return "草地", 1.0
        if "泥" in txt or "沙" in txt or "ダ" in txt:
            return "沙地", 1.0
    except Exception:  # noqa: BLE001
        pass

    # 2) 回退跨服模板匹配（自动遍历 data/templates_cn 与 data/templates）
    crop = img[box[1]:box[3], box[0]:box[2]]
    if crop.size == 0:
        return None, 0.0
    try:
        from app.core import vision

        tpls = vision.templates("race_turf")
    except Exception:  # noqa: BLE001
        tpls = []
    if not tpls:
        return None, 0.0
    crop_bgr = cv2.cvtColor(crop, cv2.COLOR_RGB2BGR)
    best_score = -1.0
    for tpl in tpls:
        cand = crop_bgr
        if tpl.shape[0] > cand.shape[0] or tpl.shape[1] > cand.shape[1]:
            cand = cv2.resize(cand, (max(tpl.shape[1], cand.shape[1]), max(tpl.shape[0], cand.shape[0])))
        res = cv2.matchTemplate(cand, tpl, cv2.TM_CCOEFF_NORMED)
        best_score = max(best_score, float(res.max()))
    return ("草地" if best_score >= 0.70 else "沙地"), max(0.0, best_score)


def read(shot: str | Path) -> dict:
    from app.core import frame_store
    img = frame_store.read_rgb(shot)
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    cards = []
    for b in _badges(hsv):
        meta_y = b["y"] - 6
        nums = numbers_in(shot, (350, meta_y, 700, meta_y + 34), scale=3) or []
        dist = None
        for cand in nums:      # numbers_in 返回的是 int 列表（如 [1800]）
            if isinstance(cand, int) and 1000 <= cand <= 3600 and cand % 100 == 0:
                dist = int(cand)
                break
        surface, score = _surface(shot, img, meta_y)
        cards.append({
            "grade": b["grade"], "hue": b["hue"], "distance_m": dist,
            "surface": surface, "surface_score": round(score, 2),
            "badge_y": b["y"], "tap": (145, min(b["y"] + 95, 1025)),
        })
    return {"ok": bool(cards), "cards": cards}


def pick(cards: list[dict], eligible_distances: set[int], allow_op: bool = False,
         preferred_distances: set[int] | None = None,
         eligible_surfaces: set[str] | None = None,
         eligible_pairs: set[tuple[str, int]] | None = None) -> dict | None:
    """在卡片里挑一张：非 OP（除非 allow_op）、等级已识别、场地与距离成对合格，默认优先靠上。

    `preferred_distances`：已经决定要跑比赛时，隐藏事件比赛优先（用户 2026-12-15）。
    `eligible_surfaces`：允许的场地集合（默认 `{"草地"}`，由调用方按马娘资质传入）。
    `eligible_pairs`：可选的 `(surface, distance_m)` 精确成对白名单，避免草/沙跨场次笛卡尔积误配。
    """
    allowed_surfaces = eligible_surfaces if eligible_surfaces is not None else {"草地"}
    eligible = []
    for c in cards:
        if c["distance_m"] is None:
            continue
        if c["grade"] == "?":
            continue
        if not allow_op and c["grade"] == "OP":
            continue
        if eligible_pairs is not None:
            if (c["surface"], c["distance_m"]) not in eligible_pairs:
                continue
        else:
            if c["surface"] not in allowed_surfaces:
                continue
            if c["distance_m"] not in eligible_distances:
                continue
        eligible.append(c)
    if preferred_distances:
        for c in eligible:
            if c["distance_m"] in preferred_distances:
                return c
    return eligible[0] if eligible else None
