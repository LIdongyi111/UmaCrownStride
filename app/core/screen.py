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
    """「確定」角标落在哪个训练格子上（没找到返回 None；遍历全部国服/台服模板取最高分）。"""
    import cv2

    from app.core import vision

    shot = vision.load(shot_path)
    best_score = -1.0
    best_cx: int | None = None
    for tpl in vision.templates("confirm_badge"):
        res = cv2.matchTemplate(shot.bgr, tpl, cv2.TM_CCOEFF_NORMED)
        _, score, _, loc = cv2.minMaxLoc(res)
        if float(score) > best_score:
            best_score = float(score)
            best_cx = int(loc[0]) + tpl.shape[1] // 2
    if best_cx is None or best_score < 0.82:
        return None
    for i, (x0, x1) in enumerate(TILE_X):
        if x0 <= best_cx <= x1:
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


def _near_tile_center(cx: int, tol: int = 32) -> bool:
    return any(abs(cx - tc) <= tol for tc in TILE_CENTERS)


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
            cx = int(cents[i][0])
            if not _near_tile_center(cx):
                continue
            if best is None or area > best[0]:
                best = (area, cx, int(cents[i][1]) + y0)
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
                if not _near_tile_center(cx):
                    continue
                if best is None or area > best[0]:
                    best = (area, cx, y + h // 2 + y0)
    if best is None:
        try:
            from app.core import vision

            im = vision.load(shot)
            best_mx = -1.0
            best_pt: tuple[int, int] | None = None
            for tpl in vision.templates("confirm_badge"):
                res = cv2.matchTemplate(im.bgr, tpl, cv2.TM_CCOEFF_NORMED)
                _, mx, _, loc = cv2.minMaxLoc(res)
                if float(mx) > best_mx:
                    th, tw = tpl.shape[:2]
                    cx = loc[0] + tw // 2
                    if _near_tile_center(cx):
                        best_mx = float(mx)
                        best_pt = (cx, loc[1] + th // 2)
            if best_pt is not None and best_mx >= 0.80:
                return best_pt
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

    实测红小人固定位于外出按钮右上角 (310..358, 1064..1110)，31x36px、高亮纯红/玫红（V>=220）。
    严格避开 y<1064 与 x>358，防止 3D 马娘服装（如圣诞目白光明的红裙）误触发友人已解锁。
    """
    import cv2
    import numpy as np

    from app.core import frame_store
    img = frame_store.read_rgb(shot)
    crop = img[1064:1110, 310:358]
    if crop.size == 0:
        return False
    sub = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    mask = (
        ((sub[:, :, 0] >= 158) | (sub[:, :, 0] <= 8))
        & (sub[:, :, 1] > 135)
        & (sub[:, :, 2] >= 220)
    ).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    for i in range(1, n):
        w, h, area = int(stats[i][2]), int(stats[i][3]), int(stats[i][4])
        ratio = w / max(h, 1)
        if 22 <= w <= 44 and 24 <= h <= 46 and 0.55 <= ratio <= 1.50 and 260 <= area <= 750:
            return True
    return False


def find_race_skip_button(shot_path: str | Path, threshold: float = 0.78) -> tuple[int, int] | None:
    """比赛/演出右下角双箭头跳过按钮（▶▶|，720×1280 约在 (560..652, 1200..1221)）。"""
    import cv2

    from app.core import vision

    shot = vision.load(shot_path)
    if shot.bgr.shape[0] < 1280 or shot.bgr.shape[1] < 720:
        return None
    x0, y0, x1, y1 = 490, 1160, 690, 1280
    roi = shot.bgr[y0:y1, x0:x1]
    best_score = -1.0
    best_pt: tuple[int, int] | None = None
    for tpl in vision.templates("race_skip_btn"):
        if roi.shape[0] < tpl.shape[0] or roi.shape[1] < tpl.shape[1]:
            continue
        res = cv2.matchTemplate(roi, tpl, cv2.TM_CCOEFF_NORMED)
        _, score, _, loc = cv2.minMaxLoc(res)
        if float(score) > best_score:
            best_score = float(score)
            best_pt = (x0 + int(loc[0]) + tpl.shape[1] // 2, y0 + int(loc[1]) + tpl.shape[0] // 2)
    if best_pt is None or best_score < threshold:
        return None
    return best_pt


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
    # 严防单点黄色误判成训练页：find_confirm 已限定必须落在 5 格中心 ±32px（排除主界面「外出」按钮 x≈277），
    # 再搭配任一训练页特征（stats/tile_row/tiles/banner）即可在 4/5 格连携发白光时也稳定判真
    has_ribbon_ctx = bool(ev["ribbon"]) and (bool(ev["stats"]) or bool(ev["tile_row"]) or bool(ev.get("tiles")) or bool(ev.get("banner")))
    has_tiles_ctx = bool(ev.get("tiles")) and (bool(ev["stats"]) or bool(ev["tile_row"]) or bool(ev.get("banner")))
    ev["is_training"] = (has_ribbon_ctx or has_tiles_ctx) and not non_training
    return ev


def find_unknown_popup_dismiss_button(shot: str | Path) -> dict | None:
    """不确定页面/提示弹窗的安全兜底：仅在不含付费/不可逆敏感词时返回「确定/关闭/OK」按钮。

    注意：调用方必须先排除主界面、训练页、比赛日、技能页、事件框与终局结算页。
    """
    from app.core import locale_rules as lr
    from app.core import ocr

    try:
        full_lines = ocr.ocr_region(shot, (0, 0, 720, 1280), scale=1)
    except Exception:  # noqa: BLE001
        return None
    full_txt = lr.compact("".join(ln.text for ln in full_lines))
    if lr.contains_any(full_txt, lr.UNKNOWN_POPUP_FORBIDDEN_WORDS):
        return None

    # 重点扫描中下部弹窗按钮区，排除左下角底栏 SKIP / 縮短版
    try:
        btn_lines = ocr.ocr_region(shot, (40, 620, 680, 1245), scale=2)
    except Exception:  # noqa: BLE001
        btn_lines = full_lines

    candidates: list[tuple[int, tuple[int, int], str]] = []
    for ln in btn_lines:
        txt = lr.compact(ln.text)
        if not txt or len(txt) > 6:
            continue
        cx, cy = int(ln.cx), int(ln.cy)
        # 排除左下底栏 SKIP ▶▶ / 縮短版
        if cy >= 1200 and cx <= 480:
            continue
        if cy < 620 or cy > 1245:
            continue
        matched = None
        for lbl in lr.UNKNOWN_POPUP_DISMISS_LABELS:
            if txt == lbl or (txt.upper() == "OK" and lbl == "OK"):
                matched = lbl
                break
        if matched is None:
            continue
        # 优先级：确定/确认/决定/OK 高于 关闭；越靠下越可能是弹窗主按钮
        prio = 1 if matched not in ("關閉", "关闭") else 0
        candidates.append((prio * 10000 + cy, (cx, cy), matched))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    _, tap, label = candidates[0]
    return {"tap": tap, "label": label, "kind": "ocr"}
