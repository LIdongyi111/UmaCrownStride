"""读「賽馬娘詳情」面板里的**资质**（场地 / 距离 / 脚质）。用户 2026-12-14 要求：开局读一次存进 state。

面板从主界面右下「能力詳情」(约 (640,800)) 打开，版式固定（720×1280）：

```
場地資質   草地 [A]   沙地 [F]
距離資質   短距離 [E]  一哩 [B]  中距離 [A]  長距離 [A]
腳質資質   領頭 [A]  前列 [B]  居中 [C]  後追 [G]
成長率     +10% +0% +0% +20% +0%
```

每个等级是一个 20×21 的彩色字母，位置固定（列 x=246/379/510/642，行 y=409/449/489）。
字母模板来自真机截图（`data/glyphs/aptitude_letters.json`，A/F/E/B/C/G 各 1~3 个），
24×32 归一化后按 IoU 匹配（和 `glyphs` 一个思路）。

**注意**：字母库目前只有 A/B/C/E/F/G（本局马娘身上出现的），遇到 D/S 会返回 None —— 那时补样本即可。
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

BANK = Path(r"F:\UmaAuto\data\glyphs\aptitude_letters.json")
COLS = (246, 379, 510, 642)
ROWS = (409, 449, 489)
BOX = (36, 32)   # w, h
GRADES = "SABCDEFG"          # 由好到差
SLOTS = {
    (0, 0): ("surface", "草地"), (0, 1): ("surface", "沙地"),
    (1, 0): ("distance", "短距離"), (1, 1): ("distance", "一哩"),
    (1, 2): ("distance", "中距離"), (1, 3): ("distance", "長距離"),
    (2, 0): ("style", "領頭"), (2, 1): ("style", "前列"),
    (2, 2): ("style", "居中"), (2, 3): ("style", "後追"),
}

_bank: dict | None = None


def _bank_data() -> dict:
    global _bank
    if _bank is None:
        payload = json.loads(BANK.read_text(encoding="utf-8"))
        masks, labels = [], []
        for letter, entries in payload["letters"].items():
            for e in entries:
                masks.append(np.array([[1 if ch == "1" else 0 for ch in row]
                                       for row in e["box_24x32"]], dtype=np.uint8))
                labels.append(letter)
        _bank = {"masks": np.stack(masks), "labels": labels}
    return _bank


def _glyph_mask(crop: np.ndarray) -> np.ndarray | None:
    hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    nonwhite = ((hsv[:, :, 1] > 80) | (hsv[:, :, 2] < 170)).astype(np.uint8)
    ys, xs = np.nonzero(nonwhite)
    if len(xs) == 0:
        return None
    c = nonwhite[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]
    m = cv2.resize(c * 255, (24, 32), interpolation=cv2.INTER_AREA) > 110
    return m.astype(np.uint8)


def read(shot: str | Path) -> dict:
    """返回 {"ok": bool, "surface": {...}, "distance": {...}, "style": {...}, "raw": {槽名: 字母}}。"""
    img = np.asarray(Image_open(shot).convert("RGB"))
    bank = _bank_data()
    out = {"ok": True, "surface": {}, "distance": {}, "style": {}, "raw": {}}
    for (r, c), (group, name) in SLOTS.items():
        x, y = COLS[c] - 8, ROWS[r] - 6
        crop = img[y: y + BOX[1], x: x + BOX[0]]
        m = _glyph_mask(crop) if crop.size else None
        letter, score = None, 0.0
        if m is not None:
            for k, t in enumerate(bank["masks"]):
                sc = int((m & t).sum()) / max(int((m | t).sum()), 1)
                if sc > score:
                    score, letter = sc, bank["labels"][k]
        if letter is None or score < 0.85:
            # 兜底：若 4 月继承出 S 级（字形库暂未收录 S）或字形轻微偏色，改用单格 OCR 补识
            ocr_letter = _ocr_grade_slot(shot, (x - 4, y - 4, x + BOX[0] + 4, y + BOX[1] + 4))
            if ocr_letter is not None:
                letter = ocr_letter
            else:
                out["ok"] = False
                out["raw"][name] = None
                continue
        out[group][name] = letter
        out["raw"][name] = letter
    return out


def _ocr_grade_slot(shot: str | Path, box: tuple[int, int, int, int]) -> str | None:
    """单格适性字母 OCR 兜底（主要补齐字形库未收录的 S 级）。"""
    try:
        from app.core import ocr as _ocr

        lines = _ocr.ocr_region(shot, box, scale=4)
    except Exception:  # noqa: BLE001
        return None
    txt = "".join(ln.text for ln in lines).strip().upper()
    for ch in txt:
        if ch in GRADES:
            return ch
    return None


def rank(letter: str | None) -> int | None:
    """A→1, B→2 …（越小越好）；认不出返回 None。"""
    if not letter or letter not in GRADES:
        return None
    return GRADES.index(letter)


def at_least(letter: str | None, floor: str = "C") -> bool:
    """该资质是否 **≥ floor**（例如 ≥C）。认不出算 False（宁可少跑一场）。"""
    r, f = rank(letter), rank(floor)
    if r is None or f is None:
        return False
    return r <= f


def Image_open(path):
    from PIL import Image

    from app.core import frame_store
    return frame_store.open_pil(path)
