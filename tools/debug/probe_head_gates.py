"""探针：人头几何层「为什么这个头被丢掉」——逐个候选圆打印两道门的分。

`heads_geometry._detect_slots` 只留下同时过「白环 ≥0.55」「羁绊条 ≥0.30」的圆，过不了的
**不留痕迹**，所以现场只能看到「少了一个头」。本探针把每个 Hough 候选的白环分、羁绊条分
都打出来，用来判断是环被闪彩(彩虹光圈)糊住了，还是羁绊条变成了「MAX」那种没有青色段的条子。

用法：
    python tools/probe_head_gates.py runtime/img/tile0.png [more.png ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2

ROOT = Path(r"F:\UmaAuto")
sys.path.insert(0, str(ROOT))

from app.core import heads_geometry as g  # noqa: E402


def _ring_stats(hsv_roi, cx: float, cy: float, r: int) -> dict:
    """沿圆周采样，同时统计「白环」和「闪彩(彩虹)环」两种证据。

    heads_geometry 的环判据只看白环（S<60 且 V>180）。实测**羁绊到第 4 格起头像会带闪彩
    （彩虹光圈，见 F:\\UmaAiUAF\\手填对照表.md 第 13 项）**，彩虹环把白环盖掉之后白环分掉到
    0.48 以下就被丢掉——tile0 的两个头（神鹰 MAX + 大鸣）就是这样整颗消失的。
    """
    import numpy as np

    theta = np.linspace(0.0, 2.0 * np.pi, 360, endpoint=False)
    h, w = hsv_roi.shape[:2]
    xs = np.clip(np.round(cx + r * np.cos(theta)).astype(int), 0, w - 1)
    ys = np.clip(np.round(cy + r * np.sin(theta)).astype(int), 0, h - 1)
    hue, sat, val = hsv_roi[ys, xs, 0].astype(int), hsv_roi[ys, xs, 1].astype(int), hsv_roi[ys, xs, 2].astype(int)
    white = (sat < 60) & (val > 180)
    colour = (sat > 120) & (val > 140)
    buckets = {int(hh // 30) for hh, ok in zip(hue, colour) if ok}
    return {
        "white": float(white.mean()),
        "colour": float(colour.mean()),
        "buckets": len(buckets),
    }


def _bar_stats(hsv_roi, cx: float, cy: float, r: int, roi_w: int) -> dict:
    """头像正下方那条羁绊条，按「青色段」和「金色段」两种情况分别打分。

    heads_geometry 只认青色段（低羁绊时的样子）。实测**羁绊到第 4 格起会闪彩**，此时条子里
    的段会变成金色/橙色（见 F:\\UmaAiUAF\\手填对照表.md 第 13 项），青色段分掉到 0.2 以下
    就被丢掉——tile0 的大鸣（羁绊 76）就是这样消失的。
    """
    half = int(round(0.30 * roi_w))
    band_h = max(4, int(round(0.075 * roi_w)))
    x1 = max(0, int(round(cx)) - half)
    x2 = min(hsv_roi.shape[1], int(round(cx)) + half)
    y_start = max(0, int(round(cy + 0.65 * r)))
    y_stop = min(hsv_roi.shape[0] - band_h, int(round(cy + r)) + int(round(0.16 * roi_w)))
    best_cyan = best_gold = 0.0
    for y1 in range(y_start, y_stop + 1):
        sub = hsv_roi[y1 : y1 + band_h, x1:x2]
        if sub.size == 0:
            continue
        hue, sat, val = sub[:, :, 0], sub[:, :, 1], sub[:, :, 2]
        cyan = (hue >= 85) & (hue <= 110) & (sat >= 140) & (val >= 170)
        gold = (hue >= 12) & (hue <= 40) & (sat >= 140) & (val >= 170)
        best_cyan = max(best_cyan, float(cyan.mean()))
        best_gold = max(best_gold, float(gold.mean()))
    return {"cyan": best_cyan, "gold": best_gold}


def main(argv: list[str]) -> int:
    paths = [Path(a) for a in argv[1:]] or [ROOT / "runtime" / "img" / "tile0.png"]
    for path in paths:
        frame = g._frame(path)
        if frame is None:
            print(f"{path.name}: 读不到图")
            continue
        height, width = frame.shape[:2]
        rx1, ry1, rx2, ry2 = g.compute_roi(width, height)
        roi = frame[ry1:ry2, rx1:rx2]
        roi_w = roi.shape[1]
        gray = cv2.medianBlur(cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY), 5)
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        white = (hsv[:, :, 1] < 60) & (hsv[:, :, 2] > 180)
        print(f"== {path.name}  roi={rx1},{ry1}-{rx2},{ry2} w={roi_w} "
              f"门限 ring>={g.RING_WHITE_MIN} bar>={g.BAR_GAUGE_MIN}")
        cands = []
        for cx, cy, r in g._hough_circles(gray):
            if not (g.HOUGH_R_MIN * roi_w * 0.9 <= r <= g.HOUGH_R_MAX * roi_w * 1.1):
                continue
            ring, bx, by, br = g._ring_white_score(white, cx, cy, r)
            bar = g._bond_bar_score(hsv, bx, by, br)
            bars = _bar_stats(hsv, bx, by, br, roi_w)
            stats = _ring_stats(hsv, bx, by, br)
            cands.append((by, cx, br, ring, bar, bars, stats))
        seen: list[tuple[float, float]] = []
        for by, cx, br, ring, bar, bars, stats in sorted(cands):
            if any(abs(by - y) < 25 for y, _ in seen):
                continue
            seen.append((by, cx))
            verdict = "PASS" if (ring >= g.RING_WHITE_MIN and bar >= g.BAR_GAUGE_MIN) else "DROP"
            print(f"  y={int(by) + ry1:4d} x={int(cx) + rx1:4d} r={int(br):3d} "
                  f"white={ring:.2f} bar={bar:.2f} 青={bars['cyan']:.2f} 金={bars['gold']:.2f} "
                  f"彩={stats['colour']:.2f}/{stats['buckets']}  {verdict}")
        rows = g.read_heads(path)
        print(f"  read_heads → {len(rows)} 个: "
              + " | ".join(f"y={r['y']} {r['chara_id']} s={r['score']:.3f}" for r in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
