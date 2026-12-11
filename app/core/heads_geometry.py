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

import json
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
CLUSTER_RATIO = 0.50  # 同一个圆被检出多次时的合并距离 = 0.50*P0
COLUMN_RATIO = 0.30  # 头像列容忍宽度 = 0.30W（远处别的圆形控件不在这一列）
LATTICE_TOL_RATIO = 0.25  # 槽位节距容忍 = 0.25*P0

# ---------------------------------------------------------------- 固定槽位（抄 MaaUma LarcSupportReader）
#
# 出处：`pacer/backend/core/larc_support_reader.py::LarcSupportReader.read()` 第 71~104 行。
# 它不用「先找圆再按节距延伸」，而是**写死 5 个槽位**再逐个确认：
#     lane = gray[180:760, 590:710]
#     HoughCircles(lane, dp=1.2, minDist=80, param1=80, param2=20, minRadius=30, maxRadius=44)
#     for slot in range(5):
#         cy = 242 + 115 * slot                       # 整屏坐标
#         near = 有没有落在 (644, cy) ±(20, 22) 的圆
#         rim_visible = 下半弧(半径 41~47, yy>=-20) 近白像素占比 >= 0.20
#         has_ui_anchor = 羁绊条/充能面板读出来了
#         if (not near and not (rim_visible and has_ui_anchor)) or std(portrait) < 20:
#             continue
#         if not rim_visible and not has_ui_anchor:
#             continue
#
# 为什么必须换（2026-12-11 夜，实测 tile0）：
#   羁绊到第 4 格起头像会带**闪彩**（彩虹光圈，条子也变金色，见 F:\UmaAiUAF\手填对照表.md 第 13 项），
#   闪彩会盖掉白环、金色条也没有青色段——本项目原来那两道门（白环 ≥0.55 且青色条 ≥0.30）
#   因此把整个头丢掉：速格上站着「神鹰(羁绊 MAX) + 大鸣大放」，只认出了大鸣，
#   神鹰（白环 0.75 但条是 MAX、bar 只有 0.24）和闪彩的大鸣（白环 0.48、金色条 0.43）都被扔了。
#   MaaUma 的注释写得很清楚：`Friendship glow can replace the white rim`（友谊发光会顶掉白环），
#   所以他们把白环阈值降到 0.20（且只看下半弧），并用羁绊条/充能面板当独立锚点。
SLOT_X = 644
SLOT_Y0 = 242
SLOT_PITCH = 115
SLOT_COUNT = 5
LANE = (590, 180, 710, 760)          # 支援卡竖列 ROI（x1,y1,x2,y2，720×1280 基准）
LANE_HOUGH = dict(dp=1.2, minDist=80, param1=80, param2=20, minRadius=30, maxRadius=44)
CIRCLE_TOL_X = 20                     # 圆点离槽心的容差
CIRCLE_TOL_Y = 22
RIM_R = (41, 47)                      # 白环半径带
RIM_MIN = 0.20                        # 白环只要 20%（闪彩会顶掉它）
PORTRAIT_STD_MIN = 20                 # 头像那块灰度标准差下限（空槽/纯天空过不了）
BOND_CAP_X = (601, 681)               # 羁绊条两端圆帽的 x
BOND_CAP_DY = (39, 44)                # 圆帽相对槽心 y 的偏移
BOND_MAX_BOX = (615, 672, 26, 57)     # 「MAX」文字区：x1,x2, dy1,dy2（相对槽心）
BOND_MAX_GOLD_MIN = 0.22              # MAX 文字的金色占比下限（实测 0.25~0.40）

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
    # 只留两道门：白环（这是一颗圆头像）+ 正下方的羁绊条（这是一颗**支援卡**头像）。
    # 故意不加「圆内方差 ≥25」那类真假判据：实测它在本项目所有训练页截图上一票都不投
    # （去掉后 20+ 张截图结果完全一致），却会在脸糊掉/平涂时把真头一起筛掉——
    # 正是本模块要避免的「丢头」。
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
        cands.append(
            {
                "x": float(bx),
                "y": float(by),
                "radius": float(br),
                "ring": ring,
                "bar": bar,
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
    #   * ROI 上半段（0.55H 以内）里通过验证的候选**一律保留**——它们已经过了白环 + 羁绊条
    #     两道门，再拿节距去卡就会误杀（比如某一格的头刚好被弹窗盖住，节距在这里断一次，
    #     下面的真头就全被吞掉，那正是本模块要避免的「丢头」）；
    #   * 只有下半段（0.55H 以外，那里是 +2/+9 结算面板和各种圆形控件）才要求
    #     「接着已有节距往下数」才收——MaaUma 原文就是
    #     `lower roster slots are admitted only as a continuation of an existing lattice`。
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
    accepted = list(upper)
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


# ---------------------------------------------------------------- 2b) 固定槽位（MaaUma 版，默认走这条）

def _lane_circles(frame: np.ndarray) -> list[tuple[float, float, float]]:
    """在支援卡竖列里找头像圆（参数逐字抄 LarcSupportReader.read 第 72~76 行）。

    注意它和上面 `_hough_circles` 的区别：MaaUma 是在**已经裁好的 lane** 上跑的，
    半径直接给 30~44（绝对像素，不按 ROI 宽缩放），minDist=80（比半径带还大，
    保证一个头最多一个圆），param2=20 单档不扫描。
    """
    x1, y1, x2, y2 = LANE
    lane = cv2.medianBlur(cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY), 5)
    circles = cv2.HoughCircles(lane, cv2.HOUGH_GRADIENT, **LANE_HOUGH)
    if circles is None:
        return []
    return [(float(cx) + x1, float(cy) + y1, float(r)) for cx, cy, r in circles[0]]


def _rim_visible(hsv: np.ndarray, cy: int) -> float:
    """头像下半弧的白环占比（抄 MaaUma 第 87~93 行，含 `yy >= -20` 只取下半圈）。

    为什么要只取下半圈：上半圈是头发/耳朵，白的比例天然低；只量下半圈再配合
    0.20 的低阈值，才能让「闪彩把白环顶掉」的头像也过门（MaaUma 注释：
    `Exclude the hair/ears at the top` / `Friendship glow can replace the white rim`）。
    """
    patch = hsv[cy - 48 : cy + 49, SLOT_X - 48 : SLOT_X + 49]
    if patch.shape[:2] != (97, 97):
        return 0.0
    yy, xx = np.ogrid[-48:49, -48:49]
    radius_squared = xx * xx + yy * yy
    arc = (radius_squared >= RIM_R[0] ** 2) & (radius_squared <= RIM_R[1] ** 2) & (yy >= -20)
    white = (patch[:, :, 1] < 60) & (patch[:, :, 2] > 200)
    return float(white[arc].mean())


def _bond_present(hsv: np.ndarray, cy: int) -> bool:
    """槽位下方有没有羁绊条：只看**两端圆帽**（抄 MaaUma `_read_bond` 第 239~244 行）。

    MaaUma 的注释：`Both dark rounded end caps are independent of fill colour or MAX text.`
    ——圆帽是深色低饱和的，跟条子里面填的是青色、金色、还是「MAX」三个字都无关，
    所以这是「这一格确实有羁绊条」的最稳判据，正好补上闪彩/MAX 条的青色段缺失。
    """
    y0, y1 = cy + BOND_CAP_DY[0], cy + BOND_CAP_DY[1]
    caps = hsv[y0:y1, list(BOND_CAP_X)]
    if caps.shape[0] == 0:
        return False
    if float(np.median(caps[:, :, 2], axis=0).max()) >= 155:
        return False
    if float(np.median(caps[:, :, 1], axis=0).max()) >= 65:
        return False
    return True


def _max_label_gold(hsv: np.ndarray, cy: int) -> float:
    """「MAX」那段金色字占的比重（本项目没有 MaaUma 的 bond_max.png 模板，用金色占比代替）。

    MaaUma 的做法是拿 `assets/larc_support/bond_max.png` 做 TM_CCOEFF_NORMED ≥0.70；
    我们没有那个资源，但 MAX 字样是棕金色（H 12~35、S>90、V<235，正是它的 `_max_text_mask`），
    实测金色占比 0.25~0.40、普通条子的青色/空灰都 <0.05，够分开。
    """
    x1, x2, dy1, dy2 = BOND_MAX_BOX
    patch = hsv[cy + dy1 : cy + dy2, x1:x2]
    if patch.size == 0:
        return 0.0
    gold = ((patch[:, :, 0] >= 12) & (patch[:, :, 0] <= 35)
            & (patch[:, :, 1] > 90) & (patch[:, :, 2] < 235))
    return float(gold.mean())


def _detect_slots_fixed(frame: np.ndarray) -> list[dict]:
    """固定 5 槽位 + 两条证据（圆 / 白环+羁绊条锚点）——MaaUma LarcSupportReader 的移植。

    判定逐条对应 LarcSupportReader.read()：
        near         有 Hough 圆落在 (644, 242+115*slot) ± (20, 22)
        rim          下半弧白环 ≥ 0.20
        anchor       下方那条羁绊条的两端圆帽是深色（MAX 条、闪彩条同样成立）
        std(portrait) ≥ 20（空槽/纯天空过不了）
        收：(near 或 (rim 且 anchor)) 且 std≥20 且 (rim 或 anchor)

    MaaUma 还有一份「充能面板」当锚点（`_read_charge`），本项目不用它（不是我们需要的字段），
    所以 `charge.abstained` 那条分支换成「anchor 成立即可」。
    """
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    circles = _lane_circles(frame)
    out: list[dict] = []
    for slot in range(SLOT_COUNT):
        cy = SLOT_Y0 + SLOT_PITCH * slot
        near = [c for c in circles
                if abs(c[0] - SLOT_X) <= CIRCLE_TOL_X and abs(c[1] - cy) <= CIRCLE_TOL_Y]
        rim = _rim_visible(hsv, cy)
        anchor = _bond_present(hsv, cy)
        portrait = gray[cy - 30 : cy + 28, SLOT_X - 28 : SLOT_X + 28]
        deviation = float(np.std(portrait)) if portrait.size else 0.0
        accepted = (
            (near or (rim >= RIM_MIN and anchor))
            and deviation >= PORTRAIT_STD_MIN
            and (rim >= RIM_MIN or anchor)
        )
        if not accepted:
            continue
        radius = (max(near, key=lambda c: c[2])[2] if near else 44.0)
        out.append({
            "slot": slot,
            "y": int(cy),
            "x": int(SLOT_X),
            "radius": int(round(radius)),
            "ring": round(rim, 3),
            "bar": 1.0 if anchor else 0.0,
            "max_label": round(_max_label_gold(hsv, cy), 3),
            "near_circle": bool(near),
        })
    return out


# ---------------------------------------------------------------- 2c) 卡种徽章（抄 MaaUma _read_role）
#
# 出处：`larc_support_reader.py::LarcSupportReader._read_role`（第 167~194 行）+ 资源
# `assets/larc_support/role_badges.json`（已复制到 data/uaf/role_badges.json，GPL v3，
# 和 data/glyphs/game_glyphs.json 一样是上游资源）。
#
# 头像左上角有个小徽章，底色=卡种：速=蓝、耐=红、力=橙、根=粉、智=青、友人=橙金。
# 有了它就能**不靠头像匹配**认出友人卡（我们这一局就是凉花），
# 也能把「两个长得像的头像」按卡种先筛一遍。
ROLE_BADGES = Path(r"F:\UmaAuto\data\uaf\role_badges.json")
ROLE_BOX = (596, 626)          # 徽章横向范围（整屏 x）
ROLE_DY = (-49, -17)           # 相对槽心 y 的偏移
ROLE_SCORE_MIN = 0.80          # 白字模板分下限（抄 MaaUma）
ROLE_SAT_MIN = 0.25            # 徽章里高饱和像素占比下限
ROLE_HUE_TOL = 9               # 色相差容忍（抄 MaaUma）
ROLE_ICON_TO_TAG = {"speed": "速", "stamina": "耐", "power": "力",
                    "guts": "根", "wisdom": "智", "friend": "友"}

_role_badges: list[tuple[dict, np.ndarray]] | None = None


def _role_templates() -> list[tuple[dict, np.ndarray]]:
    global _role_badges
    if _role_badges is None:
        try:
            payload = json.loads(ROLE_BADGES.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            payload = []
        _role_badges = [
            (item, np.array([[int(v) for v in row] for row in item["mask"]], np.uint8))
            for item in payload
        ]
    return _role_badges


def _read_role(hsv: np.ndarray, cy: int) -> tuple[str | None, float]:
    """读槽位左上角的卡种徽章，返回 (icon, 分数)；认不出给 (None, 分)。"""
    x1, x2 = ROLE_BOX
    patch = hsv[cy + ROLE_DY[0] : cy + ROLE_DY[1], x1:x2]
    if patch.size == 0:
        return None, 0.0
    white = ((patch[:, :, 1] < 70) & (patch[:, :, 2] > 205)).astype(np.uint8)
    best: tuple[float, str] | None = None
    for item, template in _role_templates():
        if white.shape[0] < template.shape[0] or white.shape[1] < template.shape[1]:
            continue
        _, score, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(white, template, cv2.TM_CCOEFF_NORMED))
        if score < ROLE_SCORE_MIN:
            continue
        h, w = template.shape
        badge = patch[y : y + h, x : x + w]
        saturated = (badge[:, :, 1] > 100) & (badge[:, :, 2] > 170)
        if float(saturated.mean()) < ROLE_SAT_MIN:
            continue
        hue_delta = np.abs(badge[:, :, 0].astype(int) - int(item["hue"]))
        same_hue = np.minimum(hue_delta, 180 - hue_delta) <= ROLE_HUE_TOL
        if float(same_hue[saturated].mean()) < 0.90:
            continue
        if best is None or score > best[0]:
            best = (float(score), str(item["icon"]))
    return (best[1], round(best[0], 3)) if best else (None, 0.0)


# ---------------------------------------------------------------- 3) 身份

_portrait_ids: list[str] | None = None


def _portrait_ids_cached() -> list[str]:
    """头像库里可用的 charaId（只列一次，避免每个头都去 glob 一遍）。"""
    global _portrait_ids
    if _portrait_ids is None:
        _portrait_ids = sorted(p.stem for p in _h.PORTRAITS.glob("*.png"))
    return _portrait_ids


def _score_window(frame: np.ndarray, y: int, x: int, radius: int,
                  candidates: list[str] | None = None) -> list[tuple[float, str]]:
    """在给定圆心周围开窗，把每个候选头像的匹配分算出来（高分在前）。

    窗口以**几何圆心**为中心（不是 heads.py 里写死的槽位 y），上下给得宽一点，
    因为 9001/9044 这两张是自采头像，脸裁框相对圆心偏下 ~25px，库里的头像大约居中；
    半径大的头像给大一点的窗（1.6r），换分辨率/缩放时也不会切到脸。

    `candidates`：只在这些人里比。**这是 MaaUma 的设计**——`LarcSupportReader` 的
    `identity_matcher` 默认是 None，注释说「An explicitly bound identity matcher can be
    supplied by a caller with a verified deck」。我们有确认过的卡组（runtime/deck.json），
    所以只拿卡组里那 6 个 + 记者/理事长去比：既快，也把「两个相近头像是谁」的 margin 拉开
    （实测 tile1 上面那个头原来在全库 150 张里比出 0.665/0.661 分不开）。
    """
    height, width = frame.shape[:2]
    # 720×1280 时 ROI 宽固定 160（正是 compute_roi 的 1120→1440 那一段）；
    # 换分辨率时按同一个比例跟着缩放。
    rx1, _, rx2, _ = compute_roi(width, height)
    roi_w = rx2 - rx1
    hw = max(int(round(WIN_HALF_W * roi_w)), int(round(1.6 * radius)))
    hh = max(int(round(WIN_HALF_H * PITCH_RATIO * roi_w)), int(round(1.6 * radius)))
    x0, x1 = max(0, x - hw), min(width, x + hw)
    y0, y1 = max(0, y - hh), min(height, y + hh)
    window = frame[y0:y1, x0:x1]
    if window.size == 0:
        return []
    scored: list[tuple[float, str]] = []
    for chara_id in (candidates or _portrait_ids_cached()):
        best = 0.0
        for tpl in _h.templates(chara_id):
            if window.shape[0] < tpl.shape[0] or window.shape[1] < tpl.shape[1]:
                continue
            best = max(best, float(cv2.matchTemplate(window, tpl, cv2.TM_CCOEFF_NORMED).max()))
        if best > 0.0:
            scored.append((best, chara_id))
    scored.sort(reverse=True)
    return scored


def _match_identity(frame: np.ndarray, y: int, x: int, radius: int,
                    candidates: list[str] | None = None) -> tuple[int | None, float, float]:
    """单个头认身份，返回 (chara_id, score, margin)；分数不够就 chara_id=None。"""
    scored = _score_window(frame, y, x, radius, candidates)
    if not scored:
        return None, 0.0, 0.0
    top_score, top_id = scored[0]
    second = scored[1][0] if len(scored) > 1 else 0.0
    margin = top_score - second
    ok = top_score >= _h.THRESHOLD and margin >= _h.MARGIN
    return (int(top_id) if ok else None), round(top_score, 3), round(margin, 3)


# ---------------------------------------------------------------- 对外接口


def read_heads(image_path, candidates: list[int | str] | None = None,
               types: dict[int | str, str] | None = None) -> list[dict]:
    """识别训练页右侧支援卡人头。

    参数
    ----
    image_path : str | Path | numpy.ndarray
        720×1280 的整屏截图（其它分辨率按 720×1280 缩放）。
    candidates : list[int|str] | None
        只在这些人里比身份（一般传卡组的 charaId + 记者/理事长）。None = 全库 150 张。
    types : dict[charaId, "速"/"耐"/"力"/"根"/"智"/"友"] | None
        每个人是什么卡种。给了就能用头像左上角的**卡种徽章**先筛一遍候选
        （徽章认出来了就只在同卡种的人里比，友人卡必须因此认出凉花）。

    返回
    ----
    list[dict]，按 y 从上到下，每项::

        {"y": 头像槽心 y（整屏坐标，int）, "x": 槽心 x, "radius": 半径,
         "chara_id": int | None, "score": float, "margin": float, "ok": bool,
         "role"/"role_score": 卡种徽章, "ring"/"bar"/"max_label"/"near_circle": 判定依据}

    **人头个数和位置只由几何层决定**：认不出身份就 `chara_id=None, ok=False`，
    但这个人头照样在列表里——不允许因为分数低就把整个头丢掉。
    """
    frame = _frame(image_path)
    if frame is None:
        return []
    if candidates is not None:
        # 去重但保序：调用方常把「卡组 charaId」和「记者/理事长」拼一起，凉花(9044) 这种
        # 既在卡组又可能被列进 NPC 的会重复两次，而「卡种只剩一个人」那条规则靠 len(pool)==1。
        candidates = list(dict.fromkeys(str(c) for c in candidates))
    type_of = {str(k): v for k, v in (types or {}).items()}
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    slots = _detect_slots_fixed(frame)
    if not slots:
        return []
    # 每个槽位：先读卡种徽章 → 用徽章把候选收窄到同卡种 → 再把候选分数全算出来。
    pools: list[list[str]] = []
    for slot in slots:
        role, role_score = _read_role(hsv, slot["y"])
        slot["role"], slot["role_score"] = role, role_score
        pool = candidates or _portrait_ids_cached()
        if role and type_of:
            tag = ROLE_ICON_TO_TAG.get(role)
            same = [c for c in pool if type_of.get(c) == tag]
            if same:
                pool = same
        pools.append(pool)
    # 再做一次**「同格不重复」的贪心分配**：
    # 6 张支援卡每张只站在一个训练上，同一格里两个头不可能是同一个人。
    # 实测 tile1 里两个头都匹配到曼城茶座(1025)——上面那个明显是别人，
    # 排除已占用的 id 之后就能落到正确的人身上。
    ranked = [(_score_window(frame, s["y"], s["x"], s["radius"], pool), s, pool)
              for s, pool in zip(slots, pools)]
    ranked.sort(key=lambda item: item[0][0][0] if item[0] else 0.0, reverse=True)
    taken: dict[str, int] = {}
    assigned: list[dict] = []
    for scored, slot, pool in ranked:
        chara_id, score, margin = None, 0.0, 0.0
        # 卡种徽章把候选收到**只剩一个人**时（本局：友人卡只有凉花一张），徽章本身就是身份证据，
        # 不必非等头像匹配到 0.62（凉花那张头像是自采的，实测只有 0.615）。
        # 门槛卡在 role_score ≥0.95，防止徽章认错时把人认飞。
        if (len(pool) == 1 and slot.get("role") and (slot.get("role_score") or 0) >= 0.95
                and scored):
            best, cid = scored[0][0], scored[0][1]
            assigned.append({
                "y": int(slot["y"]),
                "x": int(slot["x"]),
                "radius": int(slot["radius"]),
                "chara_id": int(cid),
                "score": round(best, 3),
                "margin": round(best, 3),
                "ok": True,
                "by_role": True,
                "role": slot["role"],
                "role_score": slot["role_score"],
                "ring": slot["ring"],
                "bar": slot["bar"],
                "max_label": slot["max_label"],
                "near_circle": slot["near_circle"],
            })
            taken[cid] = slot["slot"]
            continue
        for best, cid in scored:
            if cid in taken:
                continue
            runner_up = max((s for s, c in scored if c != cid and c not in taken), default=0.0)
            score, margin = round(best, 3), round(best - runner_up, 3)
            if best >= _h.THRESHOLD and (best - runner_up) >= _h.MARGIN:
                chara_id = int(cid)
                taken[cid] = slot["slot"]
            break
        assigned.append({
            "y": int(slot["y"]),
            "x": int(slot["x"]),
            "radius": int(slot["radius"]),
            "chara_id": chara_id,
            "score": score,
            "margin": margin,
            "ok": bool(chara_id is not None),
            "role": slot["role"],
            "role_score": slot["role_score"],
            "ring": slot["ring"],
            "bar": slot["bar"],
            "max_label": slot["max_label"],
            "near_circle": slot["near_circle"],
        })
    assigned.sort(key=lambda item: item["y"])
    return assigned
