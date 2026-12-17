"""人头识别：抄 MaaUma trainee.py 的「裁脸 + 多尺度 + 窗口匹配」。

用法：
    python tools/probe_heads.py 图片路径

思路：
1. 头像模板统一 resize 到 256，只取脸部区域 (65:185, 55:200)
2. 生成 0.4~0.6 五个缩放（游戏里人头约 70px）
3. 在给定候选点周围开窗，matchTemplate 取最高分
4. 分数过阈值且领先第二名足够多，才认定
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(r"F:\UmaAuto")
PORTRAITS = ROOT / "data" / "portraits"
OUT_DIR = ROOT / "runtime" / "img"

# 候选人头位置（720×1280 实测）：右侧竖排
HEAD_X = 630
HEAD_YS = [268, 373, 478, 583]
HEAD_BOX = (75, 60)  # 相对候选点的窗口：左右 ±75，上 -60 +45

SCALES = (0.40, 0.45, 0.50, 0.55, 0.60)
FACE = (slice(65, 185), slice(55, 200))  # 256 空间里的脸部
THRESHOLD = 0.70
MARGIN = 0.08


def imread(path: Path) -> np.ndarray | None:
    try:
        raw = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    return cv2.imdecode(raw, cv2.IMREAD_COLOR) if raw.size else None


_cache: dict[str, list[np.ndarray]] = {}


def templates(cid: str) -> list[np.ndarray]:
    if cid in _cache:
        return _cache[cid]
    img = imread(PORTRAITS / f"{cid}.png")
    out: list[np.ndarray] = []
    if img is not None:
        small = cv2.resize(img, (256, 256), interpolation=cv2.INTER_AREA)
        face = small[FACE]
        for s in SCALES:
            out.append(cv2.resize(face, None, fx=s, fy=s, interpolation=cv2.INTER_AREA))
    _cache[cid] = out
    return out


def scan(image: np.ndarray) -> list[dict]:
    # 统一到 720x1280 再按固定坐标扫描
    if image.shape[:2] != (1280, 720):
        image = cv2.resize(image, (720, 1280), interpolation=cv2.INTER_AREA)
    h, w = image.shape[:2]
    ids = sorted(p.stem for p in PORTRAITS.glob("*.png"))
    results = []

    for y in HEAD_YS:
        if y >= h:
            continue
        x0, x1 = max(0, HEAD_X - HEAD_BOX[0]), min(w, HEAD_X + HEAD_BOX[0])
        y0, y1 = max(0, y - HEAD_BOX[1]), min(h, y + 45)
        region = image[y0:y1, x0:x1]
        if region.size == 0:
            continue

        scored: list[tuple[float, str]] = []
        for cid in ids:
            best = 0.0
            for tpl in templates(cid):
                if region.shape[0] < tpl.shape[0] or region.shape[1] < tpl.shape[1]:
                    continue
                best = max(best, float(cv2.minMaxLoc(cv2.matchTemplate(region, tpl, cv2.TM_CCOEFF_NORMED))[1]))
            if best > 0:
                scored.append((best, cid))

        scored.sort(reverse=True)
        if not scored:
            continue
        top = scored[0]
        second = scored[1][0] if len(scored) > 1 else 0.0
        ok = top[0] >= THRESHOLD and (top[0] - second) >= MARGIN
        results.append({
            "y": y,
            "cid": top[1],
            "score": round(top[0], 3),
            "second": round(second, 3),
            "margin": round(top[0] - second, 3),
            "ok": ok,
        })
    return results


def main(argv: list[str]) -> None:
    paths = [Path(p) for p in argv[1:]] or sorted(OUT_DIR.glob("*.png"))
    for p in paths:
        img = imread(p)
        if img is None:
            print(f"{p.name}: 读不到")
            continue
        print(f"\n=== {p.name} ({img.shape[1]}x{img.shape[0]}) ===")
        for r in scan(img):
            flag = "OK" if r["ok"] else "NG"
            print(f"  y={r['y']:>4}  {r['cid']:>5}  score={r['score']:.3f}  second={r['second']:.3f}  margin={r['margin']:.3f} {flag}")


if __name__ == "__main__":
    main(sys.argv)
