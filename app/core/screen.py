"""跨剧本通用的育成界面判定与基础按钮识别（720×1280 竖屏）。

本模块只包含所有剧本共用的基础界面元素，严禁依赖任何具体剧本（`app.scenarios.*`）：
- 主界面判定：`at_home`、`race_day`、`career_end_confirm`、`outing_available`
- 训练界面通用判据：`selected_tile`、`find_confirm`、`training_screen_evidence`
- 通用交互按钮：`find_green_button`、`find_race_skip_button`
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

# 底部 5 个训练格（速/耐/力/根/智）坐标：全剧本固定布局
TILE_X = [(25, 155), (160, 290), (292, 422), (425, 555), (558, 690)]
TILE_NAME = ("速", "耐", "力", "根", "智")
TILE_CENTERS = (103, 221, 349, 476, 603)

# 主界面模板匹配阈值：普通主界面静态稳定(0.85)，比赛日按钮带呼吸光效会降到 0.73~0.84（非比赛日 ≤0.568）
HOME_TRAIN_THRESHOLD = 0.85
RACE_BTN_THRESHOLD = 0.72


def selected_tile(shot_path: str | Path) -> int | None:
    """「確定」角标落在哪个训练格子上（没找到返回 None）。"""
    import cv2

    from app.core import vision

    shot = vision.load(shot_path)
    tpl = vision.template("confirm_badge")
    res = cv2.matchTemplate(shot.bgr, tpl, cv2.TM_CCOEFF_NORMED)
    _, score, _, loc = cv2.minMaxLoc(res)
    if score < 0.82:
        return None
    cx = loc[0] + tpl.shape[1] // 2
    for i, (x0, x1) in enumerate(TILE_X):
        if x0 <= cx <= x1:
            return i
    return None


def at_home(shot: str | Path) -> bool:
    """是不是停在「育成主界面」（普通主界面或比赛日主界面）。"""
    from app.core import vision

    try:
        im = vision.load(shot)
        return (
            vision.match_score(im, "home_train_btn") >= HOME_TRAIN_THRESHOLD
            or vision.match_score(im, "home_race_btn") >= RACE_BTN_THRESHOLD
        )
    except Exception:  # noqa: BLE001
        return False


def race_day(shot: str | Path) -> bool:
    """是不是比赛日的主界面（底部没有「訓練/休息」，右下换成「競賽 + 上場」）。"""
    from app.core import vision

    try:
        return vision.match_score(vision.load(shot), "home_race_btn") >= RACE_BTN_THRESHOLD
    except Exception:  # noqa: BLE001
        return False


def career_end_confirm(shot: str | Path) -> bool:
    """是不是「培育結束確認」终局页（看到必须停手，保留技能 Pt）。"""
    from app.core import vision

    try:
        return vision.match_score(vision.load(shot), "career_end_confirm") >= 0.85
    except Exception:  # noqa: BLE001
        return False


def find_confirm(shot: str | Path) -> tuple[int, int] | None:
    """找训练界面下方那条「確定」黄缎带的中心。找不到返回 None。"""
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import frame_store
    img = frame_store.read_rgb(shot)
    y0 = 1085
    sub_rgb = img[y0 : min(img.shape[0], y0 + 160)]
    sub = cv2.cvtColor(sub_rgb, cv2.COLOR_RGB2HSV)
    mask = (
        (sub[:, :, 0] >= 20)
        & (sub[:, :, 0] <= 42)
        & (sub[:, :, 1] > 140)
        & (sub[:, :, 2] > 170)
    ).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    n, _, stats, cents = cv2.connectedComponentsWithStats(mask, 8)
    best = None
    for i in range(1, n):
        x, y, w, h, area = [int(v) for v in stats[i]]
        if 55 <= w <= 130 and h >= 75 and area >= 1500:
            if best is None or area > best[0]:
                best = (area, int(cents[i][0]), int(cents[i][1]) + y0)
        elif w > 130 and h >= 75 and area >= 1500:
            yy0 = y + int(h * 0.55)
            band = mask[yy0 : y + h, x : x + w]
            cols = band.sum(axis=0)
            xs = [j for j, v in enumerate(cols) if v > 0]
            if xs:
                runs = []
                start = prev = xs[0]
                for j in xs[1:]:
                    if j - prev <= 3:
                        prev = j
                    else:
                        runs.append((start, prev))
                        start = prev = j
                runs.append((start, prev))
                runs.sort(key=lambda r: r[1] - r[0])
                s0, s1 = runs[-1]
                cx = x + (s0 + s1) // 2
                if best is None or area > best[0]:
                    best = (area, cx, y + h // 2 + y0)
    if best is None:
        try:
            from app.core import vision

            im = vision.load(shot)
            tpl = vision.template("confirm_badge")
            res = cv2.matchTemplate(im.bgr, tpl, cv2.TM_CCOEFF_NORMED)
            _, mx, _, loc = cv2.minMaxLoc(res)
            if mx >= 0.80:
                th, tw = tpl.shape[:2]
                return (loc[0] + tw // 2, loc[1] + th // 2)
        except Exception:  # noqa: BLE001
            pass
    return (best[1], best[2]) if best is not None else None


def find_green_button(shot: str | Path) -> tuple[int, int] | None:
    """找界面上的「绿色确认按钮」（饱和度优先，排除左下底栏 SKIP/縮短版）。"""
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import frame_store
    img = frame_store.read_rgb(shot)
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    mask = (
        (hsv[:, :, 0] >= 40)
        & (hsv[:, :, 0] <= 85)
        & (hsv[:, :, 1] > 120)
        & (hsv[:, :, 2] > 120)
    ).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, stats, cents = cv2.connectedComponentsWithStats(mask, 8)
    sat = hsv[:, :, 1]
    best = None
    for i in range(1, n):
        w, h, area = int(stats[i][2]), int(stats[i][3]), int(stats[i][4])
        cx, cy = int(cents[i][0]), int(cents[i][1])
        if not (w >= 120 and h >= 40 and area >= 4000 and cy >= 600 and 2.0 <= w / max(h, 1) <= 7.0):
            continue
        if cy >= 1238 and cx <= 480:
            continue
        s_mean = float(sat[lab == i].mean()) if area else 0.0
        key = (round(s_mean), cy, area)
        if best is None or key > best[0]:
            best = (key, cx, cy)
    return (best[1], best[2]) if best else None


def outing_available(shot: str | Path) -> bool:
    """主界面「外出」按钮右上角有没有红色小人标（= 友人外出已解锁）。

    收紧到外出按钮右上角小窗 (315..395, 1030..1110) + 紧凑比例校验，避免背景人物衣服/橙色按钮边缘误判。
    """
    import cv2
    import numpy as np

    from app.core import frame_store
    img = frame_store.read_rgb(shot)
    crop = img[1030:1110, 315:395]
    if crop.size == 0:
        return False
    sub = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    mask = (
        ((sub[:, :, 0] >= 158) | (sub[:, :, 0] <= 8))
        & (sub[:, :, 1] > 135)
        & (sub[:, :, 2] > 155)
    ).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    for i in range(1, n):
        w, h, area = int(stats[i][2]), int(stats[i][3]), int(stats[i][4])
        ratio = w / max(h, 1)
        if 22 <= w <= 56 and 22 <= h <= 56 and 0.55 <= ratio <= 1.75 and area >= 320:
            return True
    return False


def find_race_skip_button(shot_path: str | Path, threshold: float = 0.78) -> tuple[int, int] | None:
    """比赛/演出右下角双箭头跳过按钮（▶▶|，720×1280 约在 (560..652, 1200..1221)）。"""
    import cv2

    from app.core import vision

    shot = vision.load(shot_path)
    if shot.bgr.shape[0] < 1280 or shot.bgr.shape[1] < 720:
        return None
    tpl = vision.template("race_skip_btn")
    x0, y0, x1, y1 = 490, 1160, 690, 1280
    roi = shot.bgr[y0:y1, x0:x1]
    if roi.shape[0] < tpl.shape[0] or roi.shape[1] < tpl.shape[1]:
        return None
    res = cv2.matchTemplate(roi, tpl, cv2.TM_CCOEFF_NORMED)
    _, score, _, loc = cv2.minMaxLoc(res)
    if float(score) < threshold:
        return None
    return (x0 + int(loc[0]) + tpl.shape[1] // 2, y0 + int(loc[1]) + tpl.shape[0] // 2)


def training_screen_evidence(
    shot: str | Path,
    extra_evidence: Callable[[str | Path], dict] | None = None,
    extra_non_training: Callable[[str | Path], bool] | None = None,
) -> dict:
    """通用训练界面判定：支持剧本注入额外训练特征与非训练页一票否决。"""
    from app.core import stats as _stats
    from app.core import vision

    ev: dict = {}
    if extra_evidence is not None:
        ev.update(extra_evidence(shot))
    else:
        ev.setdefault("banner", False)
        ev.setdefault("tiles", False)

    sc = vision.scores(vision.load(shot))
    ev["tile_row"] = sc["tile_row"] >= 0.28
    ev["stats"] = _stats.read_five_stats(shot)["ok"]
    ev["ribbon"] = find_confirm(shot) is not None
    ev["home"] = at_home(shot)
    non_training = ev["home"] or career_end_confirm(shot)
    if extra_non_training is not None and not non_training:
        non_training = bool(extra_non_training(shot))
    ev["count"] = sum(1 for k, v in ev.items() if k not in ("count", "ribbon", "home") and v)
    # 严防单点黄色误判成训练页（如比赛日主界面/选单）：ribbon 或 tiles 必须搭配至少一项训练页辅助特征
    has_ribbon_ctx = bool(ev["ribbon"]) and (bool(ev["stats"]) or bool(ev["tile_row"]) or bool(ev.get("tiles")) or bool(ev.get("banner")))
    has_tiles_ctx = bool(ev.get("tiles")) and (bool(ev["stats"]) or bool(ev["tile_row"]) or bool(ev.get("banner")))
    ev["is_training"] = (has_ribbon_ctx or has_tiles_ctx) and not non_training
    return ev
