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
        # 窗口上下各试 ±12px：羁绊条锚点给的 cy 会有十几像素误差，固定窗口会把理事长(9001)这种认丢
        scored: list[tuple[float, str]] = []
        for cid in ids:
            best = 0.0
            for dy in (-12, 0, 12):
                region = img[max(0, cy - 45 + dy) : cy + 40 + dy, 555:705]
                if region.shape[0] < 20:
                    continue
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
    """这个头**右上角**有没有红色感叹号角标（hint）。

    按 MaaUma 的**顺序**来（`support_slot_recognizer_parts/hint_badges.py`）：
      ① 先找「角标」这个 badge bbox —— 他是先有 badge 再验里面的感叹号；
         我们这里用「洋红圆点」当 badge：实测真角标 RGB(255,70,132) → HSV H≈170,S≈185,V≈255
      ② 再在 badge 里找感叹号的字形拓扑（白竖杠 stem + 白点 dot，竖杠高/宽≥1.35，dot 在杠下方 3~12px）
    两道都要过。只有颜色没有字形 → 会被发饰骗（理事长帽子上的粉花）；
    只有字形没有颜色 → 会被头像白色内缘骗。
    """
    import cv2
    import numpy as np

    img = _imread(Path(image_path))
    if img is None:
        return False
    h, w = img.shape[:2]
    scale = w / 1440.0
    # badge 只在头像右上角的固定偏移处
    x0, x1 = max(0, head_x + 10), min(w, head_x + 65)
    # 角标实测在头像中心上方约 55px（cur2：头 y=237、角标 y=182~219），
    # 所以窗口要盖到 head_y-25，之前卡在 -45 把角标切掉一半 → 一个都认不出
    y0, y1 = max(0, head_y - 130), min(h, head_y - 25)
    if x1 - x0 < 20 or y1 - y0 < 20:
        return False
    hsv = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    pink = ((hsv[:, :, 0] >= 158) & (hsv[:, :, 0] <= 178)
            & (hsv[:, :, 1] >= 150) & (hsv[:, :, 2] >= 190)).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(pink, 8)
    best = None
    for i in range(1, n):
        bx, by, bw, bh, area = [int(v) for v in stats[i]]
        if 22 <= bw <= 55 and 22 <= bh <= 55 and area >= 250:
            if best is None or area > best[0]:
                best = (area, bx, by, bw, bh, i)
    if best is None:
        return False
    _, bx, by, bw, bh, idx = best
    badge = img[y0 + by : y0 + by + bh, x0 + bx : x0 + bx + bw]
    bsv = cv2.cvtColor(badge, cv2.COLOR_BGR2HSV)
    white = (((bsv[:, :, 1] <= 70) & (bsv[:, :, 2] >= 185)).astype(np.uint8)) * 255
    cnt, _, wst, _ = cv2.connectedComponentsWithStats(white, 8)
    stems, dots = [], []
    for j in range(1, cnt):
        wx, wy, ww, wh, wa = [int(v) for v in wst[j]]
        if (int(8 * scale) <= ww <= int(26 * scale) and wh >= int(16 * scale)
                and wh >= ww * 1.25 and wa >= int(100 * scale * scale)):
            stems.append((wx, wy, ww, wh))
        elif (max(2, int(3 * scale)) <= ww <= int(20 * scale)
                and max(2, int(2 * scale)) <= wh <= int(16 * scale)
                and wa >= max(5, int(12 * scale * scale))):
            dots.append((wx, wy, ww, wh))
    for sx, sy, sw, sh in stems:
        for dx, dy, dw, dh in dots:
            if abs((dx + dw / 2.0) - (sx + sw / 2.0)) <= max(5, sw * 0.9) and \
               sy + sh - 4 <= dy <= sy + sh + 14:
                return True
    return False


# ---------------------------------------------------------------- 几何+羁绊条 并集（修「少人头」）

def read_heads_union(shot: str | Path) -> list[dict]:
    """圆检测 ∪ 羁绊条锚点 → 合并去重 → 逐个认身份。

    为什么需要并集：纯圆检测在「3 个人头竖排」时只认到第 1 个（实测 tile4：屏幕 3 个，只出 1 个，
    还把半径拟合成 57）。而每个头像下面必有一条羁绊条，条子扫描实测稳定（tile4 正好 3 条）。
    所以：圆检测管「可能有的」，羁绊条管「一定有的」，两者并集才是真人数。
    """
    import numpy as np

    from app.core import bond, heads_geometry

    img = _imread(Path(shot))
    if img is None:
        return []
    if img.shape[:2] != (1280, 720):
        img = cv2.resize(img, (720, 1280), interpolation=cv2.INTER_AREA)

    cands: list[tuple[int, int]] = []
    try:
        for hh in heads_geometry.read_heads(shot):
            cands.append((int(hh["y"]), int(hh.get("x") or 630)))
    except Exception:
        pass

    y = 150
    im_i = img.astype(int)
    while y < 700:
        bar = bond._find_bar(im_i, y)
        if bar:
            cands.append((int(bar[0]) - 37, 630))
            y = int(bar[0]) + 20
        else:
            y += 10

    if not cands:
        return []
    cands.sort()
    merged: list[tuple[int, int]] = []
    for cy, cx in cands:
        if merged and abs(cy - merged[-1][0]) < 40:
            continue
        merged.append((cy, cx))

    ids = sorted(pp.stem for pp in PORTRAITS.glob("*.png"))
    out: list[dict] = []
    for slot, (cy, cx) in enumerate(merged):
        scored: list[tuple[float, str]] = []
        for cid in ids:
            best = 0.0
            for dy in (-12, 0, 12):
                region = img[max(0, cy - 45 + dy) : cy + 40 + dy, 555:705]
                if region.shape[0] < 20:
                    continue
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
        out.append({"slot": slot, "y": cy, "x": cx,
                    "chara_id": int(top[1]) if ok else None,
                    "guess": int(top[1]) if top[1] else None,
                    "score": round(top[0], 3), "margin": round(top[0] - second, 3), "ok": ok})
    return out
