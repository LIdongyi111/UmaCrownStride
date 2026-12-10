"""训练页人头识别：抄 `tools/probe_heads.py`（原样搬过来，加了 5 个槽位和结果结构）。

做法（MaaUma trainee.py 的思路）：
  头像模板统一缩到 256、只留脸部 → 生成 0.40~0.60 五个尺度 → 在候选点周围开窗 matchTemplate
  → 分数够高且领先第二名够多才认定。

2026-12-11 实测校准：
  - 槽位 y = 268/373/478/583/688（最多 5 个），x≈630
  - 阈值 0.62 + 领先 0.10：真头 1014(0.886)/1025(0.825)/1108(0.922)/1115(0.659)/9044(0.766)/9001(0.784) 全收；
    空槽位最高只有 0.55~0.61，领先 <0.11，靠「分数 ≥0.62」就挡住了
  - 9044（都留岐凉花）和 9001（理事长）的头像库里原本没有，是从游戏截图自采的：
    把圆形头像贴到 256x256 的 (55,65)-(185,210) —— 正好是 FACE 裁切框的位置，这样后面的匹配流程不用改
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

PORTRAITS = Path(r"F:\UmaAuto\data\portraits")

HEAD_X = 630
HEAD_YS = (268, 373, 478, 583, 688)
HEAD_BOX = (75, 60)  # 相对候选点：左右 ±75，上 -60，下 +45

SCALES = (0.40, 0.45, 0.50, 0.55, 0.60)
FACE = (slice(65, 185), slice(55, 200))
THRESHOLD = 0.62
MARGIN = 0.10


def _imread(path: Path) -> np.ndarray | None:
    try:
        buf = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    return cv2.imdecode(buf, cv2.IMREAD_COLOR) if buf.size else None


_cache: dict[str, list[np.ndarray]] = {}


def templates(chara_id: str) -> list[np.ndarray]:
    if chara_id in _cache:
        return _cache[chara_id]
    out: list[np.ndarray] = []
    img = _imread(PORTRAITS / f"{chara_id}.png")
    if img is not None:
        small = cv2.resize(img, (256, 256), interpolation=cv2.INTER_AREA)
        face = small[FACE]
        for s in SCALES:
            out.append(cv2.resize(face, None, fx=s, fy=s, interpolation=cv2.INTER_AREA))
    _cache[chara_id] = out
    return out


def read(shot: str | Path) -> list[dict]:
    """返回 5 个槽位的结果：{slot, y, chara_id, score, margin, ok}。"""
    img = _imread(Path(shot))
    if img is None:
        return []
    if img.shape[:2] != (1280, 720):
        img = cv2.resize(img, (720, 1280), interpolation=cv2.INTER_AREA)
    h, w = img.shape[:2]
    ids = sorted(p.stem for p in PORTRAITS.glob("*.png"))
    out: list[dict] = []
    for slot, y in enumerate(HEAD_YS):
        x0, x1 = max(0, HEAD_X - HEAD_BOX[0]), min(w, HEAD_X + HEAD_BOX[0])
        y0, y1 = max(0, y - HEAD_BOX[1]), min(h, y + 45)
        region = img[y0:y1, x0:x1]
        if region.size == 0:
            continue
        scored: list[tuple[float, str]] = []
        for cid in ids:
            best = 0.0
            for tpl in templates(cid):
                if region.shape[0] < tpl.shape[0] or region.shape[1] < tpl.shape[1]:
                    continue
                best = max(best, float(cv2.matchTemplate(region, tpl, cv2.TM_CCOEFF_NORMED).max()))
            if best > 0:
                scored.append((best, cid))
        scored.sort(reverse=True)
        if not scored:
            continue
        top_score, top_id = scored[0]
        second = scored[1][0] if len(scored) > 1 else 0.0
        ok = top_score >= THRESHOLD and (top_score - second) >= MARGIN
        out.append({
            "slot": slot,
            "y": y,
            "chara_id": int(top_id) if ok else None,
            "guess": int(top_id),
            "score": round(top_score, 3),
            "margin": round(top_score - second, 3),
            "ok": ok,
        })
    return out


def chara_ids(shot: str | Path) -> list[int]:
    """只要认出来的 charaId（按槽位从上到下）。"""
    return [r["chara_id"] for r in read(shot) if r["ok"]]
