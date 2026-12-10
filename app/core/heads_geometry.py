"""训练页右侧支援卡人头识别：几何优先（先数头、定位，再认身份）。

移植自 MaaUma-Base 0.4.25 的三层结构::

    1) 几何层   → 在训练页右侧支援卡 ROI 里找候选圆头像
    2) 过滤/对位 → 用「白色圆环 + 羁绊条 + 竖直槽位节距」把候选收敛成真正的头像槽
    3) 身份层   → 复用 app.core.heads 的头像模板匹配，只负责回答「这个头是谁」

和现在 `app/core/heads.py::read()` 的区别：`read()` 是「先写死 5 个槽位、再挨个认身份」，
所以槽位一变就全错、认不出就把整张卡丢掉。本模块反过来：**几何先给出「有几个头、在哪」**，
身份只做命名，认不出就 `chara_id=None / ok=False`，但这个人头本身照样返回。

代码来源标注
------------
* ROI / 分辨率换算：抄自
  `support_slot_recognizer.py` 的 `REF_W=1440 / REF_H=2560 / ROI_X1..Y2`
  和 `support_slot_recognizer_parts/geometry.py::compute_roi`（逐字一致）。
* 候选圆：以 `passive_skip.py::continue_point` 的
  `HoughCircles(gray, HOUGH_GRADIENT, 1, 50, param1=80, param2=16, minRadius=25, maxRadius=45)`
  为基准，参数按「本 ROI 的头像圆环半径」缩放；又参考
  `support_slot_recognizer_parts/geometry.py::_detect_avatar_candidates`
  的做法（medianBlur + 按 ROI 宽度缩放 minDist/半径 + 按 cy 排序），但**没有照抄它的
  minRadius=36*scale/maxRadius=76*scale**：那套是给 1440×2560 的 320px 宽 ROI 调出来的，
  在 720×1280 的 160px 宽 ROI 上算出来是 18~38，会去拟合头像内侧的脸而不是白色圆环，
  加上 minDist=26 太小，一个头上会叠好几个圆（我们实测 3 个头的格子出 8 个圆）。
  这里把半径带收窄到 0.22W~0.34W（W=ROI 宽），并用 param2 扫描代替单一阈值。
* 白色圆环判据：**自写**。MaaUma 没有这一层（它靠羁绊条 + 模板几何兜底），
  但本项目的羁绊条检测会跟属性行/分隔线撞（见 `heads.py::read_geometry_first` 的注释），
  所以改用「头像外圈那道细白环」当第一判据：对候选圆用极坐标沿圆周采样，
  微调中心/半径取「环上是近白像素的占比」最大值。头像是**细环**，
  所以这里只统计圆周上（r-1/r/r+1 三圈取并集）的白像素，不去看环内——环内是脸，本来就不是白的。
* 羁绊条判据：改造自 `support_slot_recognizer_parts/geometry.py::_detect_bond_bars`
  和 `support_slot_recognizer_parts/slot_summary.py::_band_score`（同一条配色规则：
  暗色主体 + 高饱和青色段），但**不做整图连通域再挑宽高**（我们实测低分辨率下头像下缘会和
  草地/栏杆粘成一个大连通域，tile0 第 3 个头的条子就被吞掉了），改成「就着每个候选圆，
  在它正下方扫一条带子算像不像羁绊条」，只当证据用。
* 竖直槽位节距：抄自 `support_slot_recognizer_parts/geometry.py::_detect_avatar_candidates`
  的「upper band + 沿已观测节距向下延伸」那一段（原文：`lower roster slots are admitted only
  as a continuation of an already-observed three-slot vertical lattice`），
  阈值按 slot_scale=ROI宽/160 换算。
* 身份层：**不重写**，直接用 `app.core.heads`：`templates()`（它内部就是
  「256×256 → 按 FACE 裁脸 → SCALES 五个尺度 → matchTemplate(TM_CCOEFF_NORMED)」）、
  `PORTRAITS`（头像库目录）以及它标定好的 `THRESHOLD` / `MARGIN` 作为
  「认不认得出」的门槛——阈值跟着 heads.py 走，不另立一套。

约束：只用项目里已有的 cv2 / numpy / Pillow（本文件实际只用 cv2 + numpy + heads），
不写文件、不碰 adb、不碰游戏；除了 heads 那边的模板缓存，本模块没有可变状态，
同一帧连跑多次结果逐字段一致（HoughCircles / matchTemplate 都是确定性的）。

已知边界：本模块假定调用时**已经在训练页**。在别的页面（例如「類別詳情」弹层）上，
面板的白色圆角胶囊 + 下方彩色条也可能凑够白环/羁绊条证据，得到一个 `ok=False` 的
幽灵槽位（实测 `runtime/img/after_bad_tap.png` 会出现 1 个）。调用方按训练页状态调即可。
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from app.core import heads as _h

# ---------------------------------------------------------------- ROI（抄 MaaUma）
#
# support_slot_recognizer.py 顶部就是这四个常量；它按 1440×2560 的参考分辨率给，
# 任何分辨率都按比例换算（geometry.py::compute_roi 逐字如此）。
REF_W = 1440
REF_H = 2560
ROI_X1 = 1120
ROI_Y1 = 250
ROI_X2 = 1440
ROI_Y2 = 1700

# ---------------------------------------------------------------- 几何尺度常量
#
# 本 ROI 在 720×1280 上是 160×725（W=160）。以下比例按 ROI 宽度归一化，
# 换分辨率时 ROI 宽跟着变，这些像素量会自动缩放。
# 实测：头像白环半径 ≈ 0.275W（160→44px），相邻槽位节距 ≈ 0.71W（160→114px）。
PITCH_RATIO = 0.71  # 相邻支援卡槽位节距 ≈ 0.71 * W（160→114px）
HOUGH_R_MIN = 0.22  # 候选半径下限（=0.22W，160→35px）
HOUGH_R_MAX = 0.34  # 候选半径上限（=0.34W，160→54px）
HOUGH_MIN_DIST = 0.40  # HoughCircles minDist（=0.40W，160→64px）
HOUGH_PARAM2 = (18, 20, 22, 24)  # param2 扫描：单一阈值在 4 张不同背景上找不到全

# ---------------------------------------------------------------- 判据阈值
RING_WHITE_MIN = 0.55  # 白环覆盖率下限（真头实测 0.61~0.93；栏杆/“+2+9”UI ≤0.50）
BAR_GAUGE_MIN = 0.30  # 羁绊条像不像（真头 0.42~0.94；“良好”气泡 ≤0.19；纯背景 0.00）
INTERIOR_STD_MIN = 25.0  # 圆内亮度标准差（真头 40~78；天空/白墙 0~22）
CLUSTER_RATIO = 0.50  # 同一个圆被检出多次时的合并距离 = 0.50*P0
COLUMN_RATIO = 0.30  # 头像列容忍宽度 = 0.30W（远处别的圆形控件不在这一列）
LATTICE_TOL_RATIO = 0.25  # 槽位节距容忍 = 0.25*P0

# 身份匹配窗口（相对候选中心）：头像是圆的，脸在圆里偏下 → 上下给得比左右宽
WIN_HALF_W = 0.47  # ±0.47W（160→±75px）
WIN_HALF_H = 0.62  # ±0.62P0（114→±71px）


# ---------------------------------------------------------------- 基础工具


def _imread(path: str | Path) -> np.ndarray | None:
    """读图（和 heads.py 一样走 np.fromfile，兼容中文路径）。"""
    try:
        buf = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    return cv2.imdecode(buf, cv2.IMREAD_COLOR) if buf.size else None


def compute_roi(width: int, height: int) -> tuple[int, int, int, int]:
    """支援卡 ROI（抄 support_slot_recognizer_parts/geometry.py::compute_roi）。"""
    sx = width / float(REF_W)
    sy = height / float(REF_H)
    return (
        int(ROI_X1 * sx),
        int(ROI_Y1 * sy),
        int(ROI_X2 * sx),
        int(ROI_Y2 * sy),
    )


def _frame(image) -> np.ndarray | None:
    """统一成 720×1280 BGR（和 heads.py::read 一致）。"""
    if isinstance(image, np.ndarray):
        img = image
    else:
        img = _imread(image)
    if img is None:
        return None
    if img.shape[:2] != (1280, 720):
        img = cv2.resize(img, (720, 1280), interpolation=cv2.INTER_AREA)
    return img


# ---------------------------------------------------------------- 1) 候选圆


def _hough_circles(gray: np.ndarray) -> list[tuple[float, float, float]]:
    """在 ROI 里找「头像圆环大小」的候选圆。

    参数出处见模块 docstring：passive_skip.py 的 (param1=80, 半径 25~45) 打底，
    半径带和 minDist 按 ROI 宽缩放，param2 扫一遍取并集。
    minDist 抬到 0.40W 是为了让一个头只出一个圆（MaaUma 的 26px 会让一个头出 3~4 个）。
    注意：这里 param2 最低 18（不是 passive_skip 的 16）——16 在天空/教室背景上会喷出几十个
    假圆，而 18~24 的并集已经能在 5 张回归图上把真头全找到。
    """
    h, w = gray.shape[:2]
    r_min = max(6, int(round(HOUGH_R_MIN * w)))
    r_max = max(r_min + 2, int(round(HOUGH_R_MAX * w)))
    min_dist = max(8, int(round(HOUGH_MIN_DIST * w)))
    found: list[tuple[float, float, float]] = []
    for p2 in HOUGH_PARAM2:
        circles = cv2.HoughCircles(
            gray,
            cv2.HOUGH_GRADIENT,
            dp=1.2,
            minDist=min_dist,
            param1=80,
            param2=p2,
            minRadius=r_min,
            maxRadius=r_max,
        )
        if circles is None:
            continue
        for cx, cy, r in circles[0]:
            found.append((float(cx), float(cy), float(r)))
    return found


def _ring_white_score(
    white: np.ndarray, cx: float, cy: float, r: float, r_band: int = 6
) -> tuple[float, int, int, int]:
    """白环覆盖率：沿圆周采样，返回 (覆盖率, 拟合中心x, 拟合中心y, 拟合半径)。

    `white` 是「近白像素」布尔图。头像外圈那道白环只有 2~3px 宽，所以：
      * 半径先按 Hough 给的 r 在 ±6px 内重拟合（Hough 的半径估计常差 5px 左右，
        实测同一张 1115 的头像在有的帧上给 r=40、有的帧给 r=49，信 Hough 就会漏）；
      * 再按 r-1/r/r+1 三圈取**并集**（吸收圆环粗细和 1px 量化误差）；
      * 中心在 ±3px 内平移（Hough 给的圆心常有 2~3px 偏差），取覆盖率最高的位置。
    `heads.py` 里那种「环内 S<60 且 V>210 占比」的粗判是错的：环内是脸，不是白的。
    """
    h, w = white.shape[:2]
    theta = np.linspace(0.0, 2.0 * np.pi, 240, endpoint=False)
    cos_t, sin_t = np.cos(theta), np.sin(theta)

    def coverage(ccx: int, ccy: int, rr: int) -> float:
        if rr < 4:
            return 0.0
        hit = np.zeros(theta.shape, dtype=bool)
        for rrr in (rr - 1, rr, rr + 1):
            xs = np.clip(np.round(ccx + rrr * cos_t).astype(int), 0, w - 1)
            ys = np.clip(np.round(ccy + rrr * sin_t).astype(int), 0, h - 1)
            hit |= white[ys, xs]
        return float(hit.mean())

    ccx0, ccy0 = int(round(cx)), int(round(cy))
    # 第一步：圆心不动，先把半径重新拟合出来
    r0 = max(4, int(round(r)))
    best_r, best_plain = r0, -1.0
    for rr in range(max(4, r0 - r_band), r0 + r_band + 1):
        score = coverage(ccx0, ccy0, rr)
        if score > best_plain:
            best_r, best_plain = rr, score
    # 第二步：半径定了，再在 ±3px 内平移圆心
    best = (best_plain, ccx0, ccy0, best_r)
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            score = coverage(ccx0 + dx, ccy0 + dy, best_r)
            if score > best[0]:
                best = (score, ccx0 + dx, ccy0 + dy, best_r)
    return best


def _bond_bar_score(hsv: np.ndarray, cx: float, cy: float, r: float) -> float:
    """候选圆正下方有没有「羁绊条」。

    羁绊条的样子：一条 ~0.5W 宽、~0.08W 高的圆角横条，主体是暗蓝灰，里面有 2~3 段
    高饱和青色。所以评分 = max over 纵向偏移 (青色占比 + 0.5*暗色占比)。
    配色规则沿用 geometry.py::_detect_bond_bars / slot_summary.py::_band_score
    （`(gray < 210 & S > 20) | gray < 120` 的暗色/彩色判据，这里拆成青色段 + 暗色主体）。
    纵向扫描是自写的：低分辨率下头像下缘会和背景粘在一起，固定偏移（cy+r+2）会漏。
    """
    h, w = hsv.shape[:2]
    half = int(round(0.30 * w))
    band_h = max(4, int(round(0.075 * w)))
    best = 0.0
    y_start = int(round(cy + 0.65 * r))
    y_stop = min(h - band_h, int(round(cy + r)) + int(round(0.16 * w)))
    x1 = max(0, int(round(cx)) - half)
    x2 = min(w, int(round(cx)) + half)
    if x2 - x1 < 8:
        return 0.0
    for y1 in range(max(0, y_start), max(0, y_stop) + 1):
        sub = hsv[y1 : y1 + band_h, x1:x2]
        if sub.size == 0:
            continue
        hue, sat, val = sub[:, :, 0], sub[:, :, 1], sub[:, :, 2]
        cyan = (hue >= 85) & (hue <= 110) & (sat >= 140) & (val >= 170)
        dark = (val >= 50) & (val <= 150) & (sat <= 90)
        score = float(cyan.mean()) + 0.5 * float(dark.mean())
        if score > best:
            best = score
    return best


def _interior_std(gray: np.ndarray, cx: float, cy: float, r: float) -> float:
    """圆内（0.7r 内切圆）的亮度标准差。

    用途：把「圆里是一片平坦天空/白墙」的假圆筛掉（真头是脸，std 40~78；
    栏杆后面的天空 std 5~22）。这一条是自写的——MaaUma 的 `_portrait_visual_evidence`
    用的是「肤色占比 ≥0.18」的判据，我们实测在深色皮肤/侧脸上会掉到 0.19，
    而亮度标准差在 5 张图上都能把纯背景和脸分开。
    注意**不要**反过来用「环内近白像素占比」当判据：tile2 的 1115（白毛白背景）实测
    环内近白占比 0.78，比「類別詳情」白色胶囊还高，正判会直接筛掉真头。
    """
    h, w = gray.shape[:2]
    ri = int(round(0.70 * r))
    if ri < 4:
        return 0.0
    x1, x2 = max(0, int(round(cx)) - ri), min(w, int(round(cx)) + ri + 1)
    y1, y2 = max(0, int(round(cy)) - ri), min(h, int(round(cy)) + ri + 1)
    if x2 - x1 < 4 or y2 - y1 < 4:
        return 0.0
    yy, xx = np.ogrid[y1 - int(round(cy)) : y2 - int(round(cy)), x1 - int(round(cx)) : x2 - int(round(cx))]
    mask = yy * yy + xx * xx <= ri * ri
    if not bool(mask.any()):
        return 0.0
    return float(gray[y1:y2, x1:x2][mask].std())


# ---------------------------------------------------------------- 2) 过滤 + 对位


def _detect_slots(frame: np.ndarray) -> list[dict]:
    """几何层 + 过滤层：返回「有几个头、圆心/半径在哪」（不含身份）。"""
    height, width = frame.shape[:2]
    rx1, ry1, rx2, ry2 = compute_roi(width, height)
    roi = frame[ry1:ry2, rx1:rx2]
    if roi.size == 0:
        return []
    roi_w = roi.shape[1]
    pitch = PITCH_RATIO * roi_w

    gray = cv2.medianBlur(cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY), 5)
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    white = (hsv[:, :, 1] < 60) & (hsv[:, :, 2] > 180)

    # 2.1 候选 + 逐项验证 -------------------------------------------------
    cands: list[dict] = []
    for cx, cy, r in _hough_circles(gray):
        if not (HOUGH_R_MIN * roi_w * 0.9 <= r <= HOUGH_R_MAX * roi_w * 1.1):
            continue
        ring, bx, by, br = _ring_white_score(white, cx, cy, r)
        if ring < RING_WHITE_MIN:
            continue
        bar = _bond_bar_score(hsv, bx, by, br)
        if bar < BAR_GAUGE_MIN:
            continue
        std = _interior_std(gray, bx, by, br)
        if std < INTERIOR_STD_MIN:
            continue
        cands.append(
            {
                "x": float(bx),
                "y": float(by),
                "radius": float(br),
                "ring": ring,
                "bar": bar,
                "std": std,
                "score": ring + 0.5 * bar,
            }
        )
    if not cands:
        return []

    # 2.2 合并重复圆 ------------------------------------------------------
    # 同一个头常被 2~3 个 param2/半径组合各检出一次，按「证据强度」从高到低贪心保留，
    # 距离 < 0.5*P0 的算同一个（MaaUma 是「和上一条比 dy<58 且 dx<58 就留强的」，
    # 它那条链式比较会在低分辨率下把头 1、头 2 串成一个，这里改成按强度贪心 + 全量距离）。
    cluster_d = CLUSTER_RATIO * pitch
    cands.sort(key=lambda c: c["score"], reverse=True)
    clusters: list[dict] = []
    for cand in cands:
        if any((cand["x"] - c["x"]) ** 2 + (cand["y"] - c["y"]) ** 2 < cluster_d ** 2 for c in clusters):
            continue
        clusters.append(cand)

    # 2.3 只留「头像列」这一竖列 ------------------------------------------
    # 支援卡头像是一列排下来的；ROI 里其它圆形（下方 +2/+9 结算面板、左侧横幅）不在这一列。
    # 列心用证据最强的那个候选定（它是真头的概率最高），宽度 0.30W。
    seed = clusters[0]
    column_tol = COLUMN_RATIO * roi_w
    clusters = [c for c in clusters if abs(c["x"] - seed["x"]) <= column_tol]

    # 2.4 竖直槽位节距 ----------------------------------------------------
    # 抄 geometry.py::_detect_avatar_candidates 的「upper band + 节距向下延伸」：
    # 先只信 ROI 上半段（0.55H 以内）的候选，若它们能连成一条 0.71W 左右节距的竖列，
    # 才允许继续向下延伸；否则就只认上半段。
    clusters.sort(key=lambda c: c["y"])
    upper_limit = 0.55 * roi.shape[0]
    upper = [c for c in clusters if c["y"] <= upper_limit]
    lower = [c for c in clusters if c["y"] > upper_limit]
    if len(upper) >= 2:
        gaps = np.diff([c["y"] for c in upper]).tolist()
        # 中位数自己算：np.median 会懒加载 numpy.ma，而 numpy.ma 依赖 inspect.cleandoc，
        # 只要运行目录里躺着一个 inspect.py（本项目历史上就踩过），这里就会被带崩。
        ordered = sorted(gaps)
        mid = len(ordered) // 2
        expected = float(ordered[mid]) if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2.0
        if not (0.75 * pitch <= expected <= 1.25 * pitch
                and max(abs(g - expected) for g in gaps) <= LATTICE_TOL_RATIO * pitch):
            expected = pitch
    else:
        expected = pitch
    # 节距吸附：从最上面那个头开始，按 expected 往下走，跳空一步以内也算（漏检时补位）
    accepted = [upper[0]] if upper else []
    for cand in (upper[1:] if upper else []):
        if not accepted:
            accepted.append(cand)
            continue
        prev = accepted[-1]
        if abs(cand["y"] - (prev["y"] + expected)) <= LATTICE_TOL_RATIO * pitch:
            accepted.append(cand)
    tail = accepted[-1]["y"] if accepted else 0.0
    for cand in lower:
        gap = cand["y"] - tail
        if gap < 0.7 * expected:  # 太近：不是下一格
            continue
        if abs(gap - expected) > LATTICE_TOL_RATIO * pitch:  # 节距断裂 → 后面都不算（MaaUma 同样只顺序延伸）
            break
        accepted.append(cand)
        tail = cand["y"]

    out = []
    for slot, cand in enumerate(sorted(accepted, key=lambda c: c["y"])):
        out.append(
            {
                "slot": slot,
                "y": int(round(cand["y"])) + ry1,
                "x": int(round(cand["x"])) + rx1,
                "radius": int(round(cand["radius"])),
                "ring": round(float(cand["ring"]), 3),
                "bar": round(float(cand["bar"]), 3),
            }
        )
    return out


# ---------------------------------------------------------------- 3) 身份

_portrait_ids: list[str] | None = None


def _portrait_ids_cached() -> list[str]:
    """头像库里可用的 charaId（只列一次，避免每个头都去 glob 一遍）。"""
    global _portrait_ids
    if _portrait_ids is None:
        _portrait_ids = sorted(p.stem for p in _h.PORTRAITS.glob("*.png"))
    return _portrait_ids


def _match_identity(frame: np.ndarray, y: int, x: int, radius: int) -> tuple[int | None, float, float]:
    """在给定圆心周围开窗认身份，返回 (chara_id, score, margin)。

    身份层原样复用 `app.core.heads`：templates() 已经把头像库图片缩到 256×256、
    按 FACE 裁脸、生成 SCALES 五个尺度；这里只负责开窗 + 取最高分（TM_CCOEFF_NORMED）。
    窗口以**几何圆心**为中心（不是 heads.py 里写死的槽位 y），上下给得宽一点，
    因为 9001/9044 这两张是自采头像，脸裁框相对圆心偏下 ~25px，库里的头像大约居中。
    radius 只做形状校验用（保留参数以便以后按半径缩放窗口）。
    """
    height, width = frame.shape[:2]
    # 720×1280 时 ROI 宽固定 160（正是 compute_roi 的 1120→1440 那一段）；
    # 换分辨率时按同一个比例跟着缩放。
    rx1, _, rx2, _ = compute_roi(width, height)
    roi_w = rx2 - rx1
    hw = int(round(WIN_HALF_W * roi_w))
    hh = int(round(WIN_HALF_H * PITCH_RATIO * roi_w))
    x0, x1 = max(0, x - hw), min(width, x + hw)
    y0, y1 = max(0, y - hh), min(height, y + hh)
    window = frame[y0:y1, x0:x1]
    if window.size == 0:
        return None, 0.0, 0.0

    scored: list[tuple[float, str]] = []
    for chara_id in _portrait_ids_cached():
        best = 0.0
        for tpl in _h.templates(chara_id):
            if window.shape[0] < tpl.shape[0] or window.shape[1] < tpl.shape[1]:
                continue
            best = max(best, float(cv2.matchTemplate(window, tpl, cv2.TM_CCOEFF_NORMED).max()))
        if best > 0.0:
            scored.append((best, chara_id))
    if not scored:
        return None, 0.0, 0.0
    scored.sort(reverse=True)
    top_score, top_id = scored[0]
    second = scored[1][0] if len(scored) > 1 else 0.0
    margin = top_score - second
    ok = top_score >= _h.THRESHOLD and margin >= _h.MARGIN
    return (int(top_id) if ok else None), round(top_score, 3), round(margin, 3)


# ---------------------------------------------------------------- 对外接口


def read_heads(image_path) -> list[dict]:
    """识别训练页右侧支援卡人头。

    参数
    ----
    image_path : str | Path | numpy.ndarray
        720×1280 的整屏截图（其它分辨率按 720×1280 缩放）。

    返回
    ----
    list[dict]，按 y 从上到下，每项::

        {"y": 头像圆心 y（整屏坐标，int）, "x": 圆心 x, "radius": 半径,
         "chara_id": int | None, "score": float, "margin": float, "ok": bool}

    **人头个数和位置只由几何层决定**：认不出身份就 `chara_id=None, ok=False`，
    但这个人头照样在列表里——不允许因为分数低就把整个头丢掉。
    """
    frame = _frame(image_path)
    if frame is None:
        return []
    out: list[dict] = []
    for slot in _detect_slots(frame):
        chara_id, score, margin = _match_identity(frame, slot["y"], slot["x"], slot["radius"])
        out.append(
            {
                "y": int(slot["y"]),
                "x": int(slot["x"]),
                "radius": int(slot["radius"]),
                "chara_id": chara_id,
                "score": score,
                "margin": margin,
                "ok": bool(chara_id is not None),
            }
        )
    out.sort(key=lambda item: item["y"])
    return out
