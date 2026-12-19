"""UAF 剧本专属倒计时读取与回合号推算。"""

from __future__ import annotations

from pathlib import Path

UAF_TARGET_TURNS = tuple(23 + 12 * k for k in range(0, 7))  # 23, 35, 47, 59, 71, 83, 95


def uaf_remaining(shot: str | Path) -> int | None:
    """左上橙色块「U.A.F.舉辦剩餘 N 回合」的 N。"""
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import glyphs, stats

    from app.core import frame_store
    img = frame_store.read_rgb(shot).astype(int)
    box = (22, 148, 100, 190)
    if img.shape[0] < box[3] or img.shape[1] < box[2]:
        return None
    crop = img[box[1] : box[3], box[0] : box[2]]
    r, g, b = crop[:, :, 0], crop[:, :, 1], crop[:, :, 2]
    white = ((r > 220) & (g > 215) & (b > 200)).astype(np.uint8)
    white = cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, labels, st, _ = cv2.connectedComponentsWithStats(white, 8)
    comps = []
    for i in range(1, n):
        x, y, w, h, area = [int(v) for v in st[i]]
        if x > 52 or area < 25:
            continue
        if 12 <= h <= 30 and 2 <= w <= 20:
            comps.append((x, y, w, h, area, i, labels))
    if not comps:
        return None
    comps.sort(key=lambda c: c[0])
    return stats._match_digits(crop, comps, glyphs.bank(), cv2, min_score=0.50, digit_w=24.0)


def turn_from_uaf(uaf: int | None, hint: int | None = None) -> int | None:
    """UAF 倒计时 → 当前回合（0 基）。"""
    if uaf is None:
        return None
    cands = [tgt - uaf for tgt in UAF_TARGET_TURNS]
    cands = [c for c in cands if 0 <= c <= 77]
    if not cands:
        return None
    if hint is None:
        return cands[0]
    return min(cands, key=lambda c: abs(c - hint))
