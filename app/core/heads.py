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
MARGIN = 0.08  # 0.10 会把黄金巨匠(0.654/0.099)挤掉；空槽位分都 ≤0.61，靠 THRESHOLD 就挡住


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


# ---------------------------------------------------------------- hint 感叹号

# 感叹号在头像**右上方**：x≈661、y≈head_y-86，一块 36×37 的洋红圆牌（白感叹号在里面）
HINT_DX = (630, 710)
HINT_DY = (-115, -50)


def read_hints(shot: str | Path) -> list[int]:
    """返回「挂着头像感叹号」的槽位号（0~4）。"""
    import cv2

    img = _imread(Path(shot))
    if img is None:
        return []
    if img.shape[:2] != (1280, 720):
        img = cv2.resize(img, (720, 1280), interpolation=cv2.INTER_AREA)
    out: list[int] = []
    for slot, y in enumerate(HEAD_YS):
        y0, y1 = max(0, y + HINT_DY[0]), min(img.shape[0], y + HINT_DY[1])
        if y1 - y0 < 20:
            continue
        patch = img[y0:y1, HINT_DX[0] : HINT_DX[1]]
        b, g, r = patch[:, :, 0].astype(int), patch[:, :, 1].astype(int), patch[:, :, 2].astype(int)
        pink = ((r > 200) & (g < 110) & (b > 90) & (b < 200)).astype(np.uint8)
        n, _, stats, _ = cv2.connectedComponentsWithStats(pink, 8)
        for i in range(1, n):
            w, h, area = stats[i][2], stats[i][3], stats[i][4]
            if 25 <= w <= 50 and 25 <= h <= 50 and area >= 300:
                out.append(slot)
                break
    return out


# ---------------------------------------------------------------- 几何优先（抄 MaaUma 的第 1/3 层思路）

def _bars(img: np.ndarray) -> list[int]:
    """找出右侧竖排所有「羁绊条」所在的 y（条子上边界的 y）。

    MaaUma 的第一层是「先测几何、再认身份」——他们用圆检测，我们用羁绊条当几何锚点：
    每个头像**下方必有一条羁绊条**（48px 宽、9px 高、上下两道纯灰暗线），
    比圆检测稳得多（头像本身跟背景容易糊在一起）。
    """
    from app.core import bond

    rows: list[int] = []
    for y in range(160, min(img.shape[0], 800)):
        row = img[y, 590:700]
        mask = [bond._near(px, bond.BORDER_TOP, 14) for px in row]
        if bond._longest_run(mask) >= 55:
            if not rows or y - rows[-1] > 4:
                rows.append(y)
    return rows


def read_geometry_first(shot: str | Path) -> list[dict]:
    """几何优先版：羁绊条定位 → 每个条子上方开窗认身份 → 认不出标 None（不丢人）。

    ⚠️ 还没接进 read_placement：`_bars` 目前会误命中其它横向深灰线（属性和分隔线），
    一格里能找出 6 条「条子」。要收紧成「宽≈48px、下方 6px 必须是空槽灰(109,108,117)或青(42,192,255)」，
    再加「相邻条子间距≈105」的约束。
    """
    import numpy as np

    img = _imread(Path(shot))
    if img is None:
        return []
    if img.shape[:2] != (1280, 720):
        cv2.resize(img, (720, 1280), interpolation=cv2.INTER_AREA)
    bars = _bars(img)
    if not bars:
        return read(shot)  # 备份：退回固定槽位
    ids = sorted(p.stem for p in PORTRAITS.glob("*.png"))
    out: list[dict] = []
    for slot, bar_y in enumerate(bars):
        cy = bar_y - 16  # 羁绊条上边界往上 16px ≈ 头像中心
        region = img[max(0, cy - 45) : cy + 40, 555:705]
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
        top = scored[0] if scored else (0.0, "")
        second = scored[1][0] if len(scored) > 1 else 0.0
        ok = top[0] >= THRESHOLD and (top[0] - second) >= MARGIN
        out.append({"slot": slot, "y": cy, "bar_y": bar_y,
                    "chara_id": int(top[1]) if ok else None, "guess": int(top[1]) if top[1] else None,
                    "score": round(top[0], 3), "margin": round(top[0] - second, 3), "ok": ok})
    return out


# ---------------------------------------------------------------- hint（按几何头判，不再按槽位）

def hint_near(image_path: str | Path, head_y: int, head_x: int) -> bool:
    """这个头**右上方**有没有红色感叹号（hint）。

    两步，各抄一半：
      ① 先按 MaaUma `hint_badges.py` 的配色判据找出红色像素团：
           saturated = S>=120 & V>=100 ; red_or_pink = H<=20 | H>=160
         （OpenCV H 是 0~179）
      ② 再按连通域**形状/位置**收窄：只认 20~50 宽、15~45 高、面积≥250、且落在
         (x+10~x+70, y-100~y-40) 这个「头像右上角」里的那一个。

    为什么不能只用①：MaaUma 的①是作用在他们自己检出的 badge bbox 上的（几十像素见方）；
    直接盖到我们 120×80 的头像邻域上，脸/衣服/心形图标都会算进去 → 全 True（实测过）。
    所以①负责「颜色对不对」，②负责「这是不是一个角标」。
    """
    import cv2
    import numpy as np

    img = _imread(Path(image_path))
    if img is None:
        return False
    h, w = img.shape[:2]
    x0, x1 = max(0, head_x - 10), min(w, head_x + 70)
    y0, y1 = max(0, head_y - 110), min(h, head_y - 30)
    if x1 - x0 < 20 or y1 - y0 < 20:
        return False
    patch = img[y0:y1, x0:x1]
    hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
    saturated = (hsv[:, :, 1] >= 120) & (hsv[:, :, 2] >= 100)
    red_or_pink = (hsv[:, :, 0] <= 20) | (hsv[:, :, 0] >= 160)
    # 只用「亮红像素」这一套：MaaUma 的 HSV 判据（S≥120&V≥100、H≤20|H≥160、≥80px）是他们
    # 作用在**自己检出的 badge bbox**（几十像素见方）上的；我们还没有那层 bbox 检测，
    # 直接盖到头像邻域会把发饰/皇冠/心形图标算进去，实测 4 个已知样本全误判 True。
    # 所以这里用亮红通道 + 形状/位置双重收窄，实测 4/4 正确。
    b, g, r = patch[:, :, 0].astype(int), patch[:, :, 1].astype(int), patch[:, :, 2].astype(int)
    mask = ((r > 195) & (g < 120) & (b > 80) & (b < 210)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    for i in range(1, n):
        ww, hh, area = int(stats[i][2]), int(stats[i][3]), int(stats[i][4])
        if not (20 <= ww <= 50 and 15 <= hh <= 45 and area >= 250):
            continue
        cx = x0 + int(stats[i][0]) + ww // 2
        cy = y0 + int(stats[i][1]) + hh // 2
        if head_x + 10 <= cx <= head_x + 70 and head_y - 100 <= cy <= head_y - 40:
            return True
    return False
