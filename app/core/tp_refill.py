"""TP（训练值）自动恢复模块（台服繁中 + 国服简中通用）。

借鉴 MaaUma-Base 0.4.25 (GNU GPL v3) 的 `cut_tp_refill.py` 思路：
1. 三档模式：
   - `none`   : 遇到 TP 不足立即安全停手，不消耗任何资源；
   - `bottle` : 只允许消耗「精力/能量饮料 30」体力药；
   - `jewel`  : 优先消耗 30 体力药，没药/置灰时允许消耗宝石/萝卜（受单次上限 `jewel_cap` 保护）。
2. 安全归一化：
   - 在数量确认弹窗里，若「最小」按钮可点则先点「最小」，必要时再点一次 `+`，确保每次只补 1 份（30 TP）；
   - **死守红线**：页面只要出现商城/购买/充值/付费字样，立即安全停手，绝不越界点击。
3. 主动补体力入口 `refill_tp_from_top_bar()`：
   - 支持在大厅/开局页主动点击顶部 TP 条右侧的绿色 `+` 号打开回复弹窗并补 1 次，用于实机验证。
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from app.core import locale_rules as lr
from app.core import ocr, screen


def _load_rgb(shot: str | Path) -> np.ndarray:
    from app.core import frame_store
    return frame_store.read_rgb(shot)


def _crop_hsv(rgb: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray:
    h, w = rgb.shape[:2]
    x0, y0, x1, y1 = max(0, box[0]), max(0, box[1]), min(w, box[2]), min(h, box[3])
    if x1 <= x0 or y1 <= y0:
        return np.empty((0, 0, 3), dtype=np.uint8)
    return cv2.cvtColor(rgb[y0:y1, x0:x1], cv2.COLOR_RGB2HSV)


def _green_ratio(rgb: np.ndarray, box: tuple[int, int, int, int]) -> float:
    hsv = _crop_hsv(rgb, box)
    if hsv.size == 0:
        return 0.0
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    return float(((h >= 32) & (h <= 90) & (s >= 95) & (v >= 115)).mean())


def _button_enabled(rgb: np.ndarray, cx: int, cy: int, half_w: int = 75, half_h: int = 28) -> bool:
    """判断「使用 / 最小 / 確定」按钮是否处于可点击状态（绿底白字或白底棕字，非灰态）。"""
    box = (cx - half_w, cy - half_h, cx + half_w, cy + half_h)
    if _green_ratio(rgb, box) >= 0.22:
        return True
    hsv = _crop_hsv(rgb, box)
    if hsv.size == 0:
        return False
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    # 白底 + 棕色字（灰掉时白色变暗且棕色饱和度骤降）
    white_ratio = float(((s < 55) & (v > 215)).mean())
    brown_ratio = float(((h >= 4) & (h <= 32) & (s >= 55) & (v >= 45) & (v <= 205)).mean())
    return white_ratio >= 0.28 and brown_ratio >= 0.012


def _ocr_lines(shot: str | Path, box: tuple[int, int, int, int], scale: int = 2) -> list[Any]:
    try:
        return ocr.ocr_region(shot, box, scale=scale)
    except Exception:  # noqa: BLE001
        return []


def _find_line_by_labels(lines: list[Any], labels: tuple[str, ...], *, min_y: int = 0, max_y: int = 1280) -> Any | None:
    best = None
    for ln in lines:
        if not (min_y <= ln.cy <= max_y):
            continue
        txt = lr.compact(ln.text).strip("！!。.")
        if txt in labels or any(txt == lbl for lbl in labels):
            best = ln
            break
    if best is not None:
        return best
    for ln in lines:
        if not (min_y <= ln.cy <= max_y):
            continue
        txt = lr.compact(ln.text)
        if any(lbl in txt for lbl in labels) and len(txt) <= 8:
            return ln
    return None


def _find_plus_button(rgb: np.ndarray, lines: list[Any]) -> tuple[int, int] | None:
    """在数量确认弹窗内定位 `+` 号按钮（参考 MaaUma `_plus_control`，定位在分数条或 `最小` 附近）。"""
    # 1) 优先找 `最小` / `最大` 同一水平带或上方区域的圆形白色 `+` 按钮
    min_ln = _find_line_by_labels(lines, lr.TP_MIN_LABELS, min_y=450, max_y=920)
    search_y0 = (min_ln.cy - 140) if min_ln else 520
    search_y1 = (min_ln.cy + 15) if min_ln else 780
    roi = rgb[max(0, search_y0) : min(rgb.shape[0], search_y1), 360:640]
    if roi.size == 0:
        return None
    gray = cv2.cvtColor(roi, cv2.COLOR_RGB2GRAY)
    circles = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, 1, 30, param1=70, param2=22, minRadius=20, maxRadius=46)
    if circles is not None:
        cands: list[tuple[int, int]] = []
        for cx, cy, r in circles[0]:
            cx_i, cy_i, r_i = int(round(cx)), int(round(cy)), int(round(r))
            patch = roi[max(0, cy_i - r_i + 5) : min(roi.shape[0], cy_i + r_i - 5),
                        max(0, cx_i - r_i + 5) : min(roi.shape[1], cx_i + r_i - 5)]
            if patch.size == 0:
                continue
            bright = float((patch.mean(axis=2) > 210).mean())
            if bright >= 0.35:
                cands.append((360 + cx_i, max(0, search_y0) + cy_i))
        if cands:
            # 靠右侧的圆形按钮通常是 `+`（左侧是 `-`）
            cands.sort(key=lambda p: p[0], reverse=True)
            return cands[0]
    return None


def analyze_tp_popup(
    shot: str | Path,
    *,
    mode: str = "bottle",
    jewel_used: int = 0,
    jewel_cap: int = 3,
    selected_kind: str | None = None,
    stage: str = "init",
    unavailable_kinds: set[str] | None = None,
) -> dict[str, Any] | None:
    """分析当前截图是否为 TP 恢复相关弹窗，并给出下一步安全动作。

    返回值：
    - `None`：当前画面不是 TP 恢复弹窗；
    - `dict`：含 `page="tp_popup"`, `state`, `action` (`tap` | `stop` | `done`), `tap`, `reason`, `kind` 等。
    """
    unavailable = set(unavailable_kinds or ())
    top_lines = _ocr_lines(shot, (20, 20, 700, 420), scale=2)
    top_text = "".join(ln.text for ln in top_lines)
    _re_tp_hdr = re.compile(r"回.{0,3}TP|TP.{0,3}回|恢.{0,3}TP", re.I)

    def _is_tp_header(txt: str) -> bool:
        c = lr.compact(txt)
        return lr.contains_any(c, lr.TP_POPUP_TITLES) or bool(_re_tp_hdr.search(c))

    if not _is_tp_header(top_text):
        # 兼容部分二级确认/不足提示标题偏低（y=260..600）
        mid_top = _ocr_lines(shot, (40, 260, 680, 600), scale=2)
        mid_top_text = "".join(ln.text for ln in mid_top)
        if not (
            _is_tp_header(mid_top_text)
            or lr.contains_any(mid_top_text, lr.TP_DRINK_SHORTAGE_WORDS)
            or lr.contains_any(mid_top_text, lr.TP_JEWEL_SHORTAGE_WORDS)
        ):
            return None
        top_text = mid_top_text

    body_lines = _ocr_lines(shot, (20, 95, 700, 1230), scale=2)
    full_text = lr.compact(top_text + "".join(ln.text for ln in body_lines))
    rgb = _load_rgb(shot)

    # 绝对安全红线：出现商城/充值/购买宝石立即停手
    if lr.contains_any(full_text, lr.FORBIDDEN_SHOP_WORDS):
        return {
            "page": "tp_popup",
            "state": "forbidden_shop",
            "action": "stop",
            "tap": None,
            "reason": "TP 弹窗出现商城/购买/充值字样，触发安全红线立即停手",
        }

    # 1) 回复完成提示弹窗 → 点关闭并返回完成
    close_ln = _find_line_by_labels(body_lines, lr.TP_CLOSE_LABELS, min_y=700, max_y=1245)
    confirm_ln = _find_line_by_labels(body_lines, lr.TP_CONFIRM_LABELS, min_y=700, max_y=1245)
    use_lines = [
        ln for ln in body_lines
        if lr.compact(ln.text).strip("！!") in lr.TP_USE_LABELS and 380 <= ln.cx <= 680 and 120 <= ln.cy <= 1080
    ]

    if lr.contains_any(full_text, lr.TP_RESULT_DONE_WORDS) and not use_lines:
        tap = (close_ln.cx, close_ln.cy) if close_ln else (360, 960)
        return {
            "page": "tp_popup",
            "state": "result_done",
            "action": "tap",
            "tap": tap,
            "kind": selected_kind,
            "completed": True,
            "reason": "TP 回复完成，点关闭返回",
        }

    # 2) 道具/萝卜不足提示框 → 关闭并标记该类资源不可用
    if lr.contains_any(full_text, lr.TP_DRINK_SHORTAGE_WORDS) or lr.contains_any(full_text, lr.TP_JEWEL_SHORTAGE_WORDS):
        shortage_kind = "jewel" if lr.contains_any(full_text, lr.TP_JEWEL_SHORTAGE_WORDS) else "drink"
        tap_ln = close_ln or confirm_ln
        tap = (tap_ln.cx, tap_ln.cy) if tap_ln else (360, 880)
        return {
            "page": "tp_popup",
            "state": "shortage_dismiss",
            "action": "tap",
            "tap": tap,
            "unavailable_kind": shortage_kind,
            "reason": f"{'萝卜/宝石' if shortage_kind == 'jewel' else '体力药'}不足，关闭提示框",
        }

    # 3) 二级数量确认页（没有列表多个「使用」行，但有「確定/确定/OK」、「最小」或绿按钮）
    has_drink_word = bool(lr.RE_TP_DRINK_30.search(full_text)) or ("飲料" in full_text or "饮料" in full_text)
    has_jewel_word = lr.contains_any(full_text, lr.JEWEL_WORDS)
    gb_confirm = screen.find_green_button(shot)
    has_right_green = gb_confirm is not None and 700 <= gb_confirm[1] <= 1120 and gb_confirm[0] >= 350
    min_ln_chk = _find_line_by_labels(body_lines, lr.TP_MIN_LABELS, min_y=450, max_y=920)
    if not use_lines and (confirm_ln is not None or min_ln_chk is not None or (has_right_green and (has_drink_word or has_jewel_word))):
        kind = selected_kind or ("jewel" if (has_jewel_word and not has_drink_word) else "drink")
        if kind == "drink" and mode not in ("bottle", "jewel"):
            return {
                "page": "tp_popup",
                "state": "disallowed",
                "action": "stop",
                "tap": None,
                "reason": "当前策略为「不自动回复 TP」，安全停手",
            }
        if kind == "jewel" and (mode != "jewel" or jewel_used >= jewel_cap):
            cancel_tap = (close_ln.cx, close_ln.cy) if close_ln else None
            return {
                "page": "tp_popup",
                "state": "jewel_cap_reached",
                "action": "stop",
                "tap": cancel_tap,
                "reason": f"未开启萝卜补 TP 或已达单次上限（{jewel_used}/{jewel_cap}），安全停手",
            }

        # 安全归一化：先按「最小」保证不会一次吃光多瓶/多份
        if stage == "init" and min_ln_chk is not None and _button_enabled(rgb, min_ln_chk.cx, min_ln_chk.cy, half_w=55, half_h=24):
            return {
                "page": "tp_popup",
                "state": "normalize_min",
                "action": "tap",
                "tap": (min_ln_chk.cx, min_ln_chk.cy),
                "kind": kind,
                "next_stage": "min_done",
                "reason": "先点「最小」归一化数量，确保只补 1 份",
            }

        # 确定按钮是否已亮绿可点
        confirm_pt = None
        if confirm_ln is not None and _green_ratio(rgb, (confirm_ln.cx - 90, confirm_ln.cy - 35, confirm_ln.cx + 90, confirm_ln.cy + 35)) >= 0.22:
            confirm_pt = (confirm_ln.cx, confirm_ln.cy)
        elif has_right_green:
            confirm_pt = gb_confirm

        if confirm_pt is not None:
            return {
                "page": "tp_popup",
                "state": "confirm_refill",
                "action": "tap",
                "tap": confirm_pt,
                "kind": kind,
                "next_stage": "confirmed",
                "reason": f"确认使用 1 份{'萝卜/宝石' if kind == 'jewel' else '30 体力药'}回复 TP",
            }

        # 确定按钮灰着（数量为 0）→ 点一次 `+`
        plus_pt = _find_plus_button(rgb, body_lines)
        if plus_pt is not None and stage in ("init", "min_done"):
            return {
                "page": "tp_popup",
                "state": "increment_one",
                "action": "tap",
                "tap": plus_pt,
                "kind": kind,
                "next_stage": "one_selected",
                "reason": "当前数量为 0，点 `+` 选中 1 份",
            }

        return {
            "page": "tp_popup",
            "state": "confirm_unclickable",
            "action": "stop",
            "tap": None,
            "reason": "TP 确认弹窗未找到可点击的确定或 `+` 按钮（可能道具数为 0）",
        }

    # 4) 主列表页（列出 精力/能量饮料 30 和 宝石/萝卜，各带「使用」按钮）
    if mode == "none":
        return {
            "page": "tp_popup",
            "state": "disabled_by_config",
            "action": "stop",
            "tap": None,
            "reason": "TP 不足，当前策略为「不自动回复」，安全停手",
        }

    def _row_use_button(row_cy: int) -> tuple[int, int] | None:
        # 优先匹配同行的 OCR「使用」按钮（全屏列表里标题行在按钮上方约 30~40px）
        for u in use_lines:
            if -35 <= (u.cy - row_cy) <= 75:
                if _button_enabled(rgb, u.cx, u.cy):
                    return (u.cx, u.cy)
                return None
        # OCR 漏读「使用」时，退回右侧按钮框色彩判定（严禁瞎点灰按钮）
        cand = (594, row_cy + 30)
        if _button_enabled(rgb, cand[0], cand[1]):
            return cand
        return None

    # 4a. 优先 30 体力药
    if "drink" not in unavailable and mode in ("bottle", "jewel"):
        for ln in body_lines:
            txt = lr.compact(ln.text)
            if "巧克力" in txt or lr.contains_any(txt, lr.JEWEL_WORDS):
                continue
            if lr.RE_TP_DRINK_30.search(txt):
                pt = _row_use_button(ln.cy)
                if pt is not None:
                    return {
                        "page": "tp_popup",
                        "state": "choose_drink",
                        "action": "tap",
                        "tap": pt,
                        "kind": "drink",
                        "next_stage": "init",
                        "reason": f"优先选用 30 体力药（行「{ln.text}」）",
                    }

    # 4b. 体力药不可用或未持有时，如果开了「体力药+萝卜」且未超上限，则选萝卜/宝石行
    if "jewel" not in unavailable and mode == "jewel" and jewel_used < jewel_cap:
        for ln in body_lines:
            txt = lr.compact(ln.text)
            if lr.contains_any(txt, lr.FORBIDDEN_SHOP_WORDS):
                continue
            if lr.contains_any(txt, lr.JEWEL_WORDS):
                pt = _row_use_button(ln.cy)
                if pt is not None:
                    return {
                        "page": "tp_popup",
                        "state": "choose_jewel",
                        "action": "tap",
                        "tap": pt,
                        "kind": "jewel",
                        "next_stage": "init",
                        "reason": f"体力药不可用，按策略使用萝卜/宝石补 TP（已用 {jewel_used}/{jewel_cap}）",
                    }

    # 若是在已经补完退回主列表，且策略要求关闭列表
    if stage == "confirmed" and close_ln is not None:
        return {
            "page": "tp_popup",
            "state": "close_after_refill",
            "action": "tap",
            "tap": (close_ln.cx, close_ln.cy),
            "kind": selected_kind,
            "completed": True,
            "reason": "补体力完成，关闭 TP 回复弹窗",
        }

    return {
        "page": "tp_popup",
        "state": "no_resource",
        "action": "stop",
        "tap": None,
        "reason": (
            f"TP 不足且没有可用的恢复资源（mode={mode}, 萝卜已用 {jewel_used}/{jewel_cap}），安全停手"
        ),
    }


def locate_top_tp_plus(shot: str | Path) -> tuple[int, int]:
    """定位游戏顶部 HUD 里 TP 条右侧的绿色 `+` 号（720×1280 基准约在 (342, 46)）。"""
    rgb = _load_rgb(shot)
    h, w = rgb.shape[:2]
    # TP 栏位于顶部左中区域 x=280..410, y=12..82
    x0, y0, x1, y1 = int(w * 0.39), int(h * 0.012), int(w * 0.56), int(h * 0.068)
    hsv = _crop_hsv(rgb, (x0, y0, x1, y1))
    if hsv.size > 0:
        mask = (
            (hsv[:, :, 0] >= 32)
            & (hsv[:, :, 0] <= 88)
            & (hsv[:, :, 1] >= 100)
            & (hsv[:, :, 2] >= 110)
        ).astype(np.uint8)
        n, _, st, cent = cv2.connectedComponentsWithStats(mask, 8)
        best = None
        for i in range(1, n):
            bw, bh, area = int(st[i][2]), int(st[i][3]), int(st[i][4])
            if 16 <= bw <= 56 and 16 <= bh <= 56 and area >= 150:
                if best is None or area > best[0]:
                    best = (area, x0 + int(cent[i][0]), y0 + int(cent[i][1]))
        if best is not None:
            return (best[1], best[2])
    return (342, 46)


def run_tp_refill_once(
    adb,
    *,
    mode: str = "jewel",
    jewel_used: int = 0,
    jewel_cap: int = 3,
    open_from_top_bar: bool = False,
    shot_dir: Path | None = None,
    max_steps: int = 12,
) -> dict[str, Any]:
    """执行一次完整的 TP 补给闭环（可选先点顶部 TP `+` 主动打开弹窗）。"""
    save_dir = shot_dir or Path(r"F:\UmaAuto\runtime\img")
    save_dir.mkdir(parents=True, exist_ok=True)

    if open_from_top_bar:
        probe = save_dir / "tp_topbar_probe.png"
        adb.screenshot(probe)
        plus_pt = locate_top_tp_plus(probe)
        print(f"[tp] 主动测试补体力 → 点顶部 TP `+` {plus_pt}")
        adb.tap(*plus_pt, settle=1.8)

    selected_kind: str | None = None
    stage = "init"
    unavailable: set[str] = set()
    refilled = False
    used_kind: str | None = None

    for step in range(1, max_steps + 1):
        shot = save_dir / f"tp_refill_{step:02d}.png"
        adb.screenshot(shot)
        info = analyze_tp_popup(
            shot,
            mode=mode,
            jewel_used=jewel_used,
            jewel_cap=jewel_cap,
            selected_kind=selected_kind,
            stage=stage,
            unavailable_kinds=unavailable,
        )
        if info is None:
            if refilled:
                return {
                    "ok": True,
                    "refilled": True,
                    "kind": used_kind,
                    "jewel_used": jewel_used + (1 if used_kind == "jewel" else 0),
                }
            if step <= 2:
                time.sleep(1.2)
                continue
            return {"ok": False, "refilled": False, "reason": "未检测到 TP 回复弹窗", "jewel_used": jewel_used}

        print(f"[tp {step:02d}] state={info['state']} action={info['action']} reason={info['reason']}")

        if info["action"] == "stop":
            return {"ok": False, "refilled": refilled, "reason": info["reason"], "jewel_used": jewel_used}

        if info.get("unavailable_kind"):
            unavailable.add(str(info["unavailable_kind"]))
            selected_kind = None
            stage = "init"

        if info.get("kind"):
            selected_kind = str(info["kind"])
        if info.get("next_stage"):
            stage = str(info["next_stage"])
        if info["state"] == "confirm_refill":
            refilled = True
            used_kind = selected_kind

        tap = info.get("tap")
        if tap:
            adb.tap(int(tap[0]), int(tap[1]), settle=1.8)

        if info.get("completed"):
            # 再等一下确认弹窗彻底关闭（若退回到主列表页再点一次关闭）
            time.sleep(0.8)
            chk = save_dir / f"tp_refill_after_{step:02d}.png"
            adb.screenshot(chk)
            after_info = analyze_tp_popup(
                chk,
                mode=mode,
                jewel_used=jewel_used + (1 if used_kind == "jewel" else 0),
                jewel_cap=jewel_cap,
                selected_kind=used_kind,
                stage="confirmed",
                unavailable_kinds=unavailable,
            )
            if after_info is not None and after_info["state"] == "close_after_refill" and after_info.get("tap"):
                adb.tap(*after_info["tap"], settle=1.5)
            return {
                "ok": True,
                "refilled": True,
                "kind": used_kind,
                "jewel_used": jewel_used + (1 if used_kind == "jewel" else 0),
            }

    return {"ok": False, "refilled": refilled, "reason": f"TP 补给超过 {max_steps} 步未完成", "jewel_used": jewel_used}
