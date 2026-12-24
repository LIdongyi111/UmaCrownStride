"""720×1280 技能页实机扫描、勾选与安全确认执行器（国服简中 + 台服繁中通用）。

借鉴 MaaUma-Base 0.4.25 (GNU GPL v3) 的 720×1280 技能列表几何与滑动重叠策略：
- 列表可视区：`LIST_VIEWPORT = (30, 468, 690, 1029)`，卡片高度 `165px`，步距 `185px`。
- 使用本项目内存 FrameStore + WinRT OCR 实现高速扫描，无额外落盘开销。
- 支持 `dry_run=True` 仅扫描试算模式（绝不点 `+` 或最终确认）。
- 上位金技能 / 双圈 `◎` 若需先点完下位白技能 / 单圈 `○` 才会解锁 `+` 按钮，自动分轮完成购买。
"""

from __future__ import annotations

import hashlib
import re
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

import cv2
import numpy as np

from app.core import frame_store, locale_rules as lr, ocr, screen
from app.core.skill_catalog import SkillCatalog, get_default_catalog
from app.core.skill_config import load_skill_config, normalize_skill_config
from app.core.skill_planner import ObservedSkillRow, SkillPlan, plan_skill_purchases

IMG_DIR = Path(r"F:\UmaAuto\runtime\img")

# 720×1280 技能页核心几何常量（参考 MaaUma skill_acquisition_parser / skill_scroll）
LIST_VIEWPORT = (30, 468, 690, 1029)
ROW_STRIDE = 185
ROW_HEIGHT = 165
MIN_USABLE_ROW_HEIGHT = 95
SKILL_PT_BOX = (510, 392, 675, 452)
TITLE_BOX = (10, 0, 260, 58)
SCROLL_START = (360, 920)
SCROLL_END = (360, 580)  # 340px（约 1.8 行）保守滑动，保证每屏至少有 1 整行重叠不漏技能
SCROLL_BACK_START = (360, 520)
SCROLL_BACK_END = (360, 1020)

# 入口与返回兜底坐标（优先 OCR 定位，找不到再用兜底坐标）
HOME_SKILL_BTN_FALLBACK = (508, 1078)
CAREER_END_SKILL_BTN_FALLBACK = (208, 1055)
SKILL_BACK_BTN_FALLBACK = (130, 1185)
SKILL_CONFIRM_FINAL_BTN_FALLBACK = (520, 1183)
SKILL_CONFIRM_CANCEL_BTN_FALLBACK = (201, 1183)

_RE_DISCOUNT = re.compile(r"(10|20|30|35|40)\s*%")
_RE_HINT_LV = re.compile(r"(?:等级|等級|LV\.?|Lv\.?)\s*([1-5])", re.IGNORECASE)
_HINT_LV_TO_DISCOUNT = {1: 10, 2: 20, 3: 30, 4: 35, 5: 40}


def _green_ratio(bgr: np.ndarray) -> float:
    if bgr.size == 0:
        return 0.0
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    mask = (hsv[:, :, 0] >= 35) & (hsv[:, :, 0] <= 90) & (hsv[:, :, 1] > 95) & (hsv[:, :, 2] > 95)
    return float(mask.mean())


def _pink_ratio(bgr: np.ndarray) -> float:
    if bgr.size == 0:
        return 0.0
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    mask = (hsv[:, :, 0] >= 145) & (hsv[:, :, 0] <= 179) & (hsv[:, :, 1] > 95) & (hsv[:, :, 2] > 140)
    return float(mask.mean())


def _row_rarity_hint(row_bgr: np.ndarray, acquired: bool) -> str | None:
    if acquired or row_bgr.shape[0] < 120 or row_bgr.shape[1] < 450:
        return None
    sample = row_bgr[min(100, row_bgr.shape[0] - 20):min(145, row_bgr.shape[0]), 270:450]
    if sample.size == 0:
        return None
    sat = float(cv2.cvtColor(sample, cv2.COLOR_BGR2HSV)[:, :, 1].mean())
    return "gold" if sat > 50.0 else "normal"


def _row_fingerprint(row_bgr: np.ndarray) -> str:
    gray = cv2.cvtColor(row_bgr, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(gray, (96, 48), interpolation=cv2.INTER_AREA)
    bits = small > float(small.mean())
    return hashlib.sha256(np.packbits(bits.astype(np.uint8)).tobytes()).hexdigest()[:16]


def _contiguous_segments(mask: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    segs: list[tuple[int, int]] = []
    start: int | None = None
    for idx, v in enumerate(mask.tolist()):
        if v and start is None:
            start = idx
        elif not v and start is not None:
            if idx - start >= min_len:
                segs.append((start, idx - 1))
            start = None
    if start is not None and len(mask) - start >= min_len:
        segs.append((start, len(mask) - 1))
    return segs


def detect_skill_row_boxes(bgr: np.ndarray) -> list[tuple[int, int, int, int]]:
    """定位技能页列表区内全部完整/可用的技能行卡片框 (x1, y1, x2, y2)。"""
    if bgr is None or bgr.ndim != 3:
        return []
    h, w = bgr.shape[:2]
    if (w, h) != (720, 1280):
        bgr = cv2.resize(bgr, (720, 1280), interpolation=cv2.INTER_AREA)
    x1, top, x2, bottom = LIST_VIEWPORT
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    # 跳过左侧 x1..x1+130，避开偶尔突出的「达成进化条件」角标
    hmean = gray[:, x1 + 130 : x2 - 20].mean(axis=1)
    gaps = _contiguous_segments(hmean[top:bottom] > 248.0, min_len=8)
    if not gaps:
        # 兜底：若顶行刚好贴齐列表上缘，直接按固定步距切分
        boxes: list[tuple[int, int, int, int]] = []
        y = top + 6
        while y + MIN_USABLE_ROW_HEIGHT <= bottom:
            boxes.append((x1, y, x2, min(y + ROW_HEIGHT, bottom)))
            y += ROW_STRIDE
        return boxes

    gap_start = top + gaps[0][0]
    gap_end = top + gaps[0][1]
    boxes = []
    if gap_start - top >= MIN_USABLE_ROW_HEIGHT:
        boxes.append((x1, top, x2, gap_start))
    row_y = gap_end + 1
    while row_y < bottom:
        row_end = min(row_y + ROW_HEIGHT, bottom)
        if row_end - row_y >= MIN_USABLE_ROW_HEIGHT:
            boxes.append((x1, row_y, x2, row_end))
        row_y += ROW_STRIDE
    return boxes


def _ocr_text_box(shot: str | Path, box: tuple[int, int, int, int], scale: int = 2) -> str:
    try:
        lines = ocr.ocr_region(shot, box, scale=scale)
        return " ".join(ln.text.strip() for ln in lines if ln.text.strip())
    except Exception:  # noqa: BLE001
        return ""


def _ocr_bgr_padded(
    bgr_crop: np.ndarray,
    *,
    scale: int = 2,
    pad: int = 18,
    mode: str = "raw",
) -> str:
    """对局部 BGR 裁剪做加白边/颜色增强后走纯内存 WinRT OCR，根治紧贴边缘和描边数字漏认。"""
    if bgr_crop is None or bgr_crop.size == 0:
        return ""
    try:
        from PIL import Image

        if mode == "orange":
            hsv = cv2.cvtColor(bgr_crop, cv2.COLOR_BGR2HSV)
            mask = (
                (hsv[:, :, 0] >= 5)
                & (hsv[:, :, 0] <= 28)
                & (hsv[:, :, 1] >= 95)
                & (hsv[:, :, 2] >= 135)
            )
            if not np.any(mask):
                return ""
            work = np.full_like(bgr_crop, 255)
            work[mask] = (0, 0, 0)
        elif mode == "dark":
            gray = cv2.cvtColor(bgr_crop, cv2.COLOR_BGR2GRAY)
            bw = np.where(gray < 145, 0, 255).astype(np.uint8)
            work = cv2.cvtColor(bw, cv2.COLOR_GRAY2BGR)
        else:
            work = bgr_crop

        padded = cv2.copyMakeBorder(work, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        rgb = cv2.cvtColor(padded, cv2.COLOR_BGR2RGB)
        im = Image.fromarray(rgb, mode="RGB")
        if scale != 1:
            im = im.resize((im.width * scale, im.height * scale), Image.LANCZOS)
        lines = ocr.ocr_pil(im)
        return " ".join(ln.text.strip() for ln in lines if ln.text.strip())
    except Exception:  # noqa: BLE001
        return ""


def read_skill_pt(shot: str | Path) -> int | None:
    """读取技能页右上角当前可用技能 Pt（原图失败时自动启用橙色描边掩码 + 白边增强，兼容国服 3 位数）。"""
    for box in (SKILL_PT_BOX, (300, 380, 710, 455)):
        txt = _ocr_text_box(shot, box, scale=3)
        nums = [int(m) for m in re.findall(r"\d+", txt) if 0 <= int(m) <= 99999]
        if nums:
            return nums[-1]
    try:
        bgr = frame_store.read_bgr(shot)
        if bgr.shape[:2] != (1280, 720):
            bgr = cv2.resize(bgr, (720, 1280), interpolation=cv2.INTER_AREA)
        x0, y0, x1, y1 = SKILL_PT_BOX
        crop = bgr[y0:y1, x0:x1]
        for mode in ("orange", "raw"):
            txt = _ocr_bgr_padded(crop, scale=3, pad=20, mode=mode)
            nums = [int(m) for m in re.findall(r"\d+", txt) if 0 <= int(m) <= 99999]
            if nums:
                return nums[-1]
    except Exception:  # noqa: BLE001
        pass
    return None


def is_skill_page(shot: str | Path) -> dict[str, Any]:
    """检测当前画面是否为技能获取页。"""
    bgr = frame_store.read_bgr(shot)
    h, w = bgr.shape[:2]
    if (w, h) != (720, 1280):
        bgr = cv2.resize(bgr, (720, 1280), interpolation=cv2.INTER_AREA)

    # 1. 顶部标题条视觉特征（紫/绿栏 + 白字）+ OCR
    title_roi = bgr[0:48, 0:200]
    hsv = cv2.cvtColor(title_roi, cv2.COLOR_BGR2HSV)
    purple_ratio = float(np.mean((hsv[:, :, 0] >= 110) & (hsv[:, :, 0] <= 165) & (hsv[:, :, 1] > 35) & (hsv[:, :, 2] > 55)))
    title_txt = lr.compact(_ocr_text_box(shot, TITLE_BOX, scale=2))
    title_ok = lr.contains_any(title_txt, lr.SKILL_PAGE_TITLES) or purple_ratio > 0.30

    pt = read_skill_pt(shot)
    rows = detect_skill_row_boxes(bgr)
    ok = bool(title_ok and pt is not None and len(rows) >= 1)
    return {
        "ok": ok,
        "title": title_txt,
        "purple_ratio": round(purple_ratio, 3),
        "pt": pt,
        "row_count": len(rows),
    }


def parse_discount_text(raw: str) -> int:
    """从气泡 OCR 文本中提取折扣百分比（0/10/20/30/35/40）。"""
    s = lr.compact(raw).upper().replace("O", "0")
    m = _RE_DISCOUNT.search(s)
    if m:
        return int(m.group(1))
    mlv = _RE_HINT_LV.search(s)
    if mlv:
        return _HINT_LV_TO_DISCOUNT.get(int(mlv.group(1)), 0)
    return 0


def parse_visible_rows(
    shot: str | Path,
    *,
    page_index: int = 0,
    catalog: SkillCatalog | None = None,
    ocr_scale: int = 2,
    wide_retry: bool = False,
) -> list[dict[str, Any]]:
    """解析当前技能页截图里的所有可见技能行（含坐标、名称、价格、折扣、+/- 按钮状态）。"""
    cat = catalog or get_default_catalog()
    bgr = frame_store.read_bgr(shot)
    if bgr.shape[:2] != (1280, 720):
        bgr = cv2.resize(bgr, (720, 1280), interpolation=cv2.INTER_AREA)

    boxes = detect_skill_row_boxes(bgr)
    out: list[dict[str, Any]] = []
    for r_idx, (x1, y1, x2, y2) in enumerate(boxes):
        row = bgr[y1:y2, x1:x2]
        rh, rw = row.shape[:2]
        if rh < MIN_USABLE_ROW_HEIGHT or rw < 550:
            continue

        acquired = _pink_ratio(row[:, 490:655]) > 0.012
        plus_available = (not acquired) and (_green_ratio(row[:, 588:655]) > 0.012)
        minus_active = (not acquired) and (_green_ratio(row[:, 462:528]) > 0.012)
        rarity_hint = _row_rarity_hint(row, acquired)
        fp = _row_fingerprint(row)

        # 行内各字段相对全图坐标
        top_partial = y1 <= LIST_VIEWPORT[1] + 2 and rh < ROW_HEIGHT - 10
        bottom_partial = y2 >= LIST_VIEWPORT[3] - 2 and rh < ROW_HEIGHT - 10
        is_full_card = (rh >= 145) and (not top_partial) and (not bottom_partial)

        name_y0 = y1 + (2 if top_partial else 8)
        name_y1 = min(y2, name_y0 + 54)
        if wide_retry:
            name_box = (max(0, x1 + 94), max(LIST_VIEWPORT[1], name_y0 - 4), min(720, x1 + 502), min(y2, name_y1 + 4))
        else:
            name_box = (x1 + 102, name_y0, x1 + 492, name_y1)
        name_raw = _ocr_text_box(shot, name_box, scale=ocr_scale)

        cost_val: int | None = None
        discount_pct = 0
        if not acquired:
            cost_y0 = y1 + (0 if top_partial else 68)
            cost_y1 = min(y2, y1 + 132)
            if wide_retry:
                cost_box = (max(0, x1 + 494), max(y1, cost_y0 - 6), min(720, x1 + 622), min(y2, cost_y1 + 6))
            else:
                cost_box = (x1 + 504, cost_y0, x1 + 612, cost_y1)
            cost_txt = _ocr_text_box(shot, cost_box, scale=max(3, ocr_scale))
            nums = [int(n) for n in re.findall(r"\d+", cost_txt) if 40 <= int(n) <= 999]
            if not nums:
                # 加白边 + 深色文字二值化补救（根治国服技能价如 84/91/144 贴边漏认）
                cx0, cy0, cx1, cy1 = max(0, cost_box[0] - 4), max(y1, cost_box[1] - 6), min(720, cost_box[2]), min(y2, cost_box[3])
                cost_crop = bgr[cy0:cy1, cx0:cx1]
                for cmode in ("raw", "dark"):
                    ctxt2 = _ocr_bgr_padded(cost_crop, scale=3, pad=18, mode=cmode)
                    nums = [int(n) for n in re.findall(r"\d+", ctxt2) if 40 <= int(n) <= 999]
                    if nums:
                        break
            if nums:
                cost_val = nums[-1]

            # 橙色折扣气泡检测，仅在存在橙色像素时做 OCR 省时间
            bubble = row[: min(rh, 78), 482:618]
            if bubble.size:
                bhsv = cv2.cvtColor(bubble, cv2.COLOR_BGR2HSV)
                orange = (bhsv[:, :, 0] >= 5) & (bhsv[:, :, 0] <= 26) & (bhsv[:, :, 1] > 150) & (bhsv[:, :, 2] > 170)
                if np.any(orange):
                    htxt = _ocr_text_box(shot, (x1 + 480, y1, x1 + 618, min(y2, y1 + 78)), scale=max(2, ocr_scale))
                    discount_pct = parse_discount_text(htxt)

        matched = cat.resolve_ocr(name_raw, rarity_hint=rarity_hint, cost_hint=cost_val) if name_raw else None
        if matched is None:
            # 紧贴裁切易导致 WinRT OCR 漏字或返回空（如「登山家」→''、「跟前弯道○」→'跟前穹道'），加白边重识一次
            nx0, ny0, nx1, ny1 = max(0, name_box[0] - 2), max(y1, name_box[1] - 2), min(720, name_box[2] + 4), min(y2, name_box[3] + 2)
            name_crop = bgr[ny0:ny1, nx0:nx1]
            for nmode in ("raw", "dark"):
                alt_raw = _ocr_bgr_padded(name_crop, scale=max(2, ocr_scale), pad=20, mode=nmode)
                if not alt_raw:
                    continue
                alt_m = cat.resolve_ocr(alt_raw, rarity_hint=rarity_hint, cost_hint=cost_val)
                if alt_m is not None:
                    name_raw = alt_raw
                    matched = alt_m
                    break
                if not name_raw:
                    name_raw = alt_raw
        std_name = matched["skill"]["name"] if matched else ""
        conf = float(matched["confidence"]) if matched else 0.0

        # 用行内右侧绿色「+」按钮像素质心精准定位（兜底 y1 + 46% 高度），避免偏低漏点
        plus_cx = x1 + 620
        plus_cy = y1 + min(rh - 28, max(28, int(rh * 0.46)))
        plus_patch = row[:, 588:655]
        if plus_patch.size:
            phsv = cv2.cvtColor(plus_patch, cv2.COLOR_BGR2HSV)
            pmask = (phsv[:, :, 0] >= 35) & (phsv[:, :, 0] <= 85) & (phsv[:, :, 1] > 100) & (phsv[:, :, 2] > 120)
            pys, pxs = np.nonzero(pmask)
            if len(pxs) >= 80:
                plus_cx = x1 + 588 + int(round(float(pxs.mean())))
                plus_cy = y1 + int(round(float(pys.mean())))
        out.append(
            {
                "page_index": page_index,
                "row_index": r_idx,
                "bbox": (x1, y1, x2, y2),
                "is_full_card": is_full_card,
                "fingerprint": fp,
                "ocr_raw": name_raw,
                "name": std_name,
                "confidence": conf,
                "cost": cost_val,
                "discount_pct": discount_pct,
                "acquired": acquired,
                "plus_available": plus_available,
                "minus_active": minus_active,
                "rarity_hint": rarity_hint,
                "plus_xy": (plus_cx, plus_cy),
            }
        )
    return out


def _frames_same_list(bgr_a: np.ndarray, bgr_b: np.ndarray, *, strict: bool = False) -> bool:
    if bgr_a is None or bgr_b is None or bgr_a.shape != bgr_b.shape:
        return False
    x1, y1, x2, y2 = LIST_VIEWPORT
    diff = cv2.absdiff(bgr_a[y1:y2, x1:x2], bgr_b[y1:y2, x1:x2])
    mean_thr = 1.2 if strict else 1.8
    p98_thr = 8.0 if strict else 12.0
    return float(diff.mean()) < mean_thr and float(np.percentile(diff, 98)) < p98_thr


def _wait_list_settled(adb, shot_path: Path, *, max_checks: int = 4, interval: float = 0.22) -> np.ndarray | None:
    """等待技能列表完全静止（连续两帧列表区差异极小）后再返回当前帧，根治惯性模糊。"""
    adb.screenshot(shot_path)
    prev = frame_store.read_bgr(shot_path)
    for _ in range(max_checks):
        time.sleep(interval)
        adb.screenshot(shot_path)
        cur = frame_store.read_bgr(shot_path)
        if _frames_same_list(prev, cur, strict=True):
            return cur
        prev = cur
    return prev


def _incomplete_full_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """返回本页中「完整可见且未习得，但缺少词库匹配名或缺少有效价格」的异常行。"""
    bad: list[dict[str, Any]] = []
    for r in rows:
        if not r.get("is_full_card", True) or r.get("acquired"):
            continue
        has_name = bool(r.get("name"))
        has_cost = r.get("cost") is not None and 40 <= int(r["cost"]) <= 999
        if not has_name or not has_cost:
            bad.append(r)
    return bad


def _scan_page_with_retry(
    adb,
    shot_path: Path,
    *,
    page_index: int,
    catalog: SkillCatalog,
    shot_dir: Path,
    max_retries: int = 3,
) -> tuple[np.ndarray | None, list[dict[str, Any]]]:
    """逐页识别门禁：等静止 → 识别整页 → 若完整卡片缺名或缺价则绝不往下滑，最多重试 3 次（强化OCR+微调）。"""
    cur_bgr = _wait_list_settled(adb, shot_path)
    rows = parse_visible_rows(shot_path, page_index=page_index, catalog=catalog)
    best_bgr, best_rows = cur_bgr, rows
    best_bad = _incomplete_full_rows(rows)
    if not best_bad:
        return best_bgr, best_rows

    for retry_idx in range(1, max_retries + 1):
        if retry_idx == 1:
            time.sleep(0.30)
            adb.screenshot(shot_path)
            cur_bgr = frame_store.read_bgr(shot_path)
        elif retry_idx == 2:
            # 轻微下移 45px 避开可能压线的卡片边缘
            adb.swipe(360, 820, 360, 775, ms=320)
            cur_bgr = _wait_list_settled(adb, shot_path, max_checks=3, interval=0.20)
        else:
            # 轻微回拉 45px 复原并再测
            adb.swipe(360, 775, 360, 820, ms=320)
            cur_bgr = _wait_list_settled(adb, shot_path, max_checks=3, interval=0.20)

        cand_rows = parse_visible_rows(
            shot_path,
            page_index=page_index,
            catalog=catalog,
            ocr_scale=3,
            wide_retry=True,
        )
        cand_bad = _incomplete_full_rows(cand_rows)
        if len(cand_bad) < len(best_bad) or (
            len(cand_bad) == len(best_bad)
            and sum(1 for r in cand_rows if r.get("name")) > sum(1 for r in best_rows if r.get("name"))
        ):
            best_bgr, best_rows, best_bad = cur_bgr, cand_rows, cand_bad
        if not best_bad:
            break

    if best_bad:
        warn_path = shot_dir / f"skill_ocr_warn_p{page_index:02d}.png"
        if best_bgr is not None:
            cv2.imencode(".png", best_bgr)[1].tofile(str(warn_path))
        desc = ", ".join(
            f"raw='{r.get('ocr_raw')}' name='{r.get('name')}' cost={r.get('cost')}"
            for r in best_bad
        )
        print(f"[skill-scan][warn] 第 {page_index} 页重试 {max_retries} 次后仍有未完整识别行（已存 {warn_path.name}）：{desc}")
    return best_bgr, best_rows


def _scroll_list(adb, *, down: bool = True) -> None:
    sx, sy = SCROLL_START if down else SCROLL_BACK_START
    ex, ey = SCROLL_END if down else SCROLL_BACK_END
    adb.swipe(sx, sy, ex, ey, ms=560)
    time.sleep(0.80)


def _scroll_to_top(adb, shot_dir: Path, max_swipes: int = 16) -> None:
    prev_bgr = None
    for i in range(max_swipes):
        p = shot_dir / f"skill_top_{i:02d}.png"
        adb.screenshot(p)
        cur_bgr = frame_store.read_bgr(p)
        if prev_bgr is not None and _frames_same_list(prev_bgr, cur_bgr):
            break
        prev_bgr = cur_bgr
        _scroll_list(adb, down=False)


def _find_text_btn(shot: str | Path, box: tuple[int, int, int, int], labels: tuple[str, ...]) -> tuple[int, int] | None:
    try:
        lines = ocr.ocr_region(shot, box, scale=2)
    except Exception:  # noqa: BLE001
        return None
    for ln in lines:
        txt = lr.compact(ln.text).strip("！!。.")
        if txt in labels or (any(lbl in txt for lbl in labels) and len(txt) <= 8):
            return (int(ln.cx), int(ln.cy))
    return None


def enter_skill_page(adb, *, from_page: str = "auto", shot_dir: Path | None = None) -> tuple[bool, str]:
    """从育成主页或培育结束确认页进入技能页；若已在技能页则直接返回 True。"""
    sdir = shot_dir or IMG_DIR
    sdir.mkdir(parents=True, exist_ok=True)
    p0 = sdir / "skill_enter_0.png"
    adb.screenshot(p0)
    if is_skill_page(p0)["ok"]:
        return True, "already_on_skill_page"

    origin = from_page
    if origin == "auto":
        if screen.career_end_confirm(p0):
            origin = "career_end"
        elif screen.at_home(p0):
            origin = "home"
        else:
            origin = "home"

    if origin == "career_end":
        btn = _find_text_btn(p0, (40, 960, 360, 1140), lr.SKILL_ENTRY_LABELS) or CAREER_END_SKILL_BTN_FALLBACK
    else:
        btn = _find_text_btn(p0, (400, 980, 680, 1170), lr.SKILL_ENTRY_LABELS) or HOME_SKILL_BTN_FALLBACK

    adb.tap(btn[0], btn[1], settle=0.8)
    for k in range(1, 5):
        pk = sdir / f"skill_enter_{k}.png"
        adb.screenshot(pk)
        if is_skill_page(pk)["ok"]:
            return True, origin
        time.sleep(0.35)
    return False, origin


def exit_skill_page(adb, *, shot_dir: Path | None = None) -> bool:
    """从技能页安全退回育成主页或终局结算确认页。"""
    sdir = shot_dir or IMG_DIR
    for k in range(5):
        pk = sdir / f"skill_exit_{k}.png"
        adb.screenshot(pk)
        if not is_skill_page(pk)["ok"]:
            return True
        btn = _find_text_btn(pk, (20, 1120, 280, 1255), lr.SKILL_BACK_LABELS) or SKILL_BACK_BTN_FALLBACK
        adb.tap(btn[0], btn[1], settle=0.7)
    return False


def verify_confirmation_dialog(shot: str | Path) -> dict[str, Any]:
    """校验技能获取确认弹窗（仅核实确实是技能确认框且不含商城禁词）。"""
    title_txt = lr.compact(_ocr_text_box(shot, (60, 20, 660, 460), scale=2))
    full_txt = lr.compact(_ocr_text_box(shot, (20, 20, 700, 1250), scale=2))
    if lr.contains_any(full_txt, lr.FORBIDDEN_SHOP_WORDS):
        return {"ok": False, "reason": "forbidden_shop_text", "title": title_txt}

    title_ok = lr.contains_any(title_txt, lr.SKILL_CONFIRM_TITLES) or (
        "技能" in title_txt and ("确认" in title_txt or "確認" in title_txt)
    )
    confirm_pt = _find_text_btn(shot, (360, 760, 690, 1250), lr.SKILL_ACQUIRE_BTN_LABELS)
    if confirm_pt is None:
        gb = screen.find_green_button(shot)
        if gb is not None and gb[0] >= 360 and 760 <= gb[1] <= 1245:
            confirm_pt = gb
    return {
        "ok": bool(title_ok and confirm_pt is not None),
        "title": title_txt,
        "confirm_xy": confirm_pt,
        "reason": "" if (title_ok and confirm_pt is not None) else f"dialog_mismatch(title={title_txt})",
    }


def scan_skill_list(
    adb,
    *,
    shot_dir: Path | None = None,
    catalog: SkillCatalog | None = None,
    max_pages: int = 25,
) -> tuple[int, list[ObservedSkillRow]]:
    """从顶到底完整扫描技能页，返回 (当前技能Pt, 去重后的技能观测列表)。"""
    sdir = shot_dir or IMG_DIR
    sdir.mkdir(parents=True, exist_ok=True)
    cat = catalog or get_default_catalog()

    _scroll_to_top(adb, sdir)
    pt: int | None = None
    observed: list[ObservedSkillRow] = []
    seen_fps: set[str] = set()
    prev_bgr = None

    for page_idx in range(max_pages):
        p = sdir / f"skill_scan_{page_idx:02d}.png"
        cur_bgr, rows = _scan_page_with_retry(
            adb,
            p,
            page_index=page_idx,
            catalog=cat,
            shot_dir=sdir,
        )
        if pt is None:
            pt = read_skill_pt(p)
        if prev_bgr is not None and _frames_same_list(prev_bgr, cur_bgr):
            break

        for r in rows:
            if r["fingerprint"] in seen_fps:
                continue
            seen_fps.add(r["fingerprint"])
            observed.append(
                ObservedSkillRow(
                    name=r["name"] or r["ocr_raw"],
                    cost=r["cost"],
                    acquired=r["acquired"],
                    plus_available=r["plus_available"],
                    discount_pct=r["discount_pct"],
                    rarity_hint=r["rarity_hint"],
                    page_index=page_idx,
                    row_index=r["row_index"],
                    ocr_raw=r["ocr_raw"],
                    confidence=r["confidence"],
                )
            )
        prev_bgr = cur_bgr
        _scroll_list(adb, down=True)

    return int(pt or 0), observed


def _select_and_confirm_batch(
    adb,
    target_names: list[str],
    *,
    shot_dir: Path,
    catalog: SkillCatalog,
    max_pages: int = 25,
) -> dict[str, Any]:
    """在技能页中从顶到底勾选目标技能的 `+`，点「决定」并二次确认完成购买。"""
    wanted = list(target_names)
    selected_done: list[str] = []
    _scroll_to_top(adb, shot_dir)
    prev_bgr = None

    for page_idx in range(max_pages):
        if not wanted:
            break
        p = shot_dir / f"skill_buy_p{page_idx:02d}.png"
        cur_bgr = _wait_list_settled(adb, p, max_checks=3, interval=0.18)
        if prev_bgr is not None and _frames_same_list(prev_bgr, cur_bgr):
            break

        rows = parse_visible_rows(p, page_index=page_idx, catalog=catalog)
        tapped_any = False
        for r in rows:
            nm = r["name"] or (r["ocr_raw"] or "").strip()
            if nm and nm in wanted and r["plus_available"] and not r["acquired"]:
                pt_before = read_skill_pt(p)
                px, py = r["plus_xy"]
                adb.tap(px, py, settle=0.45)
                # 校验勾选确实生效（当前技能点数减少），防止列表惯性尾帧吃掉点击
                adb.screenshot(p)
                pt_after = read_skill_pt(p)
                if pt_before is not None and pt_after is not None and pt_after >= pt_before:
                    adb.tap(px, py, settle=0.45)
                    adb.screenshot(p)
                wanted.remove(nm)
                selected_done.append(nm)
                tapped_any = True
                print(f"[skill-buy] 勾选 + ：{nm} ({r['cost']}Pt)")
        if tapped_any:
            # 勾选后重拍当前页作为滚动对比基线
            adb.screenshot(p)
            cur_bgr = frame_store.read_bgr(p)
        prev_bgr = cur_bgr
        if wanted:
            _scroll_list(adb, down=True)

    if not selected_done:
        return {"ok": True, "bought": [], "remaining_unselected": wanted}

    # 点击底部绿色「決定 / 决定」按钮弹出二次确认窗
    p_dec = shot_dir / "skill_buy_decide.png"
    adb.screenshot(p_dec)
    dec_btn = _find_text_btn(p_dec, (240, 1080, 680, 1255), ("決定", "决定", "確定", "确定"))
    if dec_btn is None:
        gb = screen.find_green_button(p_dec)
        if gb is not None and 1070 <= gb[1] <= 1248:
            dec_btn = gb
    if dec_btn is None:
        return {"ok": False, "bought": [], "reason": "未找到技能页底部绿色「决定」按钮"}

    adb.tap(dec_btn[0], dec_btn[1], settle=0.55)
    p_dlg = shot_dir / "skill_buy_dialog.png"
    ver: dict[str, Any] = {"ok": False, "reason": "timeout"}
    for _ in range(5):
        adb.screenshot(p_dlg)
        ver = verify_confirmation_dialog(p_dlg)
        if ver["ok"]:
            break
        time.sleep(0.35)
    if not ver["ok"]:
        # 未通过安全校验：点击左侧取消，绝不硬点确认
        adb.tap(SKILL_CONFIRM_CANCEL_BTN_FALLBACK[0], SKILL_CONFIRM_CANCEL_BTN_FALLBACK[1], settle=0.5)
        return {"ok": False, "bought": [], "reason": f"确认弹窗校验未通过：{ver.get('reason')}"}

    cx, cy = ver["confirm_xy"]
    adb.tap(cx, cy, settle=0.85)
    print(f"[skill-buy] 已确认获取 {len(selected_done)} 个技能：{', '.join(selected_done)}")

    # 关闭「技能获得完成」提示窗并等待回到技能页
    for k in range(6):
        pk = shot_dir / f"skill_buy_done_{k}.png"
        adb.screenshot(pk)
        if is_skill_page(pk)["ok"]:
            break
        cbtn = _find_text_btn(pk, (120, 740, 620, 1240), lr.TP_CLOSE_LABELS + lr.TP_CONFIRM_LABELS)
        if cbtn:
            adb.tap(cbtn[0], cbtn[1], settle=0.55)
        else:
            adb.tap(360, 920, settle=0.55)

    return {"ok": True, "bought": selected_done, "remaining_unselected": wanted}


def run_skill_purchase(
    adb,
    *,
    phase: str = "final",
    config: Mapping[str, Any] | None = None,
    aptitudes: Mapping[str, Any] | Sequence[int] | None = None,
    from_page: str = "auto",
    shot_dir: Path | None = None,
    catalog: SkillCatalog | None = None,
    dry_run_override: bool | None = None,
) -> dict[str, Any]:
    """完整执行一次自动点技能闭环：进技能页 → 扫描 → 规划 → 分轮勾选确认 → 安全返回。"""
    cfg = normalize_skill_config(dict(config) if config is not None else load_skill_config())
    if not cfg["enabled"] and dry_run_override is None:
        return {"ok": True, "skipped": True, "reason": "skill_auto_buy_disabled", "bought": []}

    dry_run = cfg["dry_run"] if dry_run_override is None else bool(dry_run_override)
    sdir = shot_dir or IMG_DIR
    sdir.mkdir(parents=True, exist_ok=True)
    cat = catalog or get_default_catalog()

    entered, origin = enter_skill_page(adb, from_page=from_page, shot_dir=sdir)
    if not entered:
        return {"ok": False, "bought": [], "reason": f"未能进入技能页（origin={origin}）"}

    try:
        bought_all: list[str] = []
        last_plan: SkillPlan | None = None
        first_avail_pt = 0
        last_avail_pt = 0
        max_passes = 1 if dry_run else (10 if phase == "final" else 1)

        for pass_idx in range(1, max_passes + 1):
            avail_pt, observed = scan_skill_list(adb, shot_dir=sdir, catalog=cat)
            last_avail_pt = avail_pt
            if pass_idx == 1:
                first_avail_pt = avail_pt
            plan: SkillPlan = plan_skill_purchases(
                avail_pt,
                observed,
                cfg,
                phase=phase,
                aptitudes=aptitudes,
                catalog=cat,
            )
            last_plan = plan
            for ln in plan.summary_lines:
                print(ln)

            if dry_run or not plan.selected:
                if pass_idx == 1:
                    return {
                        "ok": True,
                        "dry_run": dry_run,
                        "available_pt": first_avail_pt,
                        "remaining_pt": avail_pt,
                        "min_unbought_cost": plan.min_unbought_cost,
                        "pt_exhausted": plan.pt_exhausted,
                        "bought": [],
                        "plan": plan.to_dict(),
                        "reason": "dry_run_preview" if dry_run else "no_skills_selected",
                    }
                if plan.pt_exhausted:
                    print(f"[skill-buy] 铁律达标：剩余 {avail_pt} Pt < 最低未购技能价 {plan.min_unbought_cost} Pt，结束购买")
                break

            # 分轮购买：若存在需要下位前置的上位技能，先买前置与独立技能，确认解锁后再买上位技能
            prereq_targets = {item.bundled_for for item in plan.selected if item.bundled_for}
            round1 = [item.name for item in plan.selected if item.name not in prereq_targets]
            round2 = [item.name for item in plan.selected if item.name in prereq_targets]

            bought_this_pass: list[str] = []
            for r_idx, batch in enumerate((round1, round2), 1):
                if not batch:
                    continue
                print(f"[skill-buy] 第 {pass_idx}-{r_idx} 轮购买（{len(batch)} 个）：{', '.join(batch)}")
                bres = _select_and_confirm_batch(adb, batch, shot_dir=sdir, catalog=cat)
                got = bres.get("bought") or []
                bought_this_pass.extend(got)
                bought_all.extend(got)
                if not bres.get("ok"):
                    return {
                        "ok": False,
                        "dry_run": False,
                        "available_pt": first_avail_pt,
                        "remaining_pt": last_avail_pt,
                        "bought": bought_all,
                        "plan": plan.to_dict(),
                        "reason": bres.get("reason") or "batch_purchase_failed",
                    }

            if not bought_this_pass:
                break

            # 确认后读取剩余 Pt：只要可能解锁双圈◎/上位技或剩余Pt仍可能买得起技能，继续下一趟完整重扫验证铁律
            p_rem = sdir / f"skill_after_pass{pass_idx}.png"
            adb.screenshot(p_rem)
            rem_pt = read_skill_pt(p_rem)
            if rem_pt is not None:
                last_avail_pt = rem_pt
            if rem_pt is not None and rem_pt < 40:
                print(f"[skill-buy] 铁律达标：剩余技能点 {rem_pt} Pt（<40，买不起任何技能），结束购买")
                break
            if pass_idx < max_passes:
                print(f"[skill-buy] 确认后尚余 {rem_pt} Pt，开始第 {pass_idx + 1} 趟重扫检查是否还有可买/新解锁技能…")

        final_rem = last_avail_pt
        final_min = last_plan.min_unbought_cost if last_plan else None
        final_exhausted = (final_rem < 40) or (
            last_plan is not None and last_plan.pt_exhausted and (final_min is None or final_rem < final_min)
        )
        return {
            "ok": True,
            "dry_run": False,
            "available_pt": first_avail_pt,
            "remaining_pt": final_rem,
            "min_unbought_cost": final_min,
            "pt_exhausted": final_exhausted,
            "bought": bought_all,
            "plan": last_plan.to_dict() if last_plan else {},
        }
    finally:
        if origin != "already_on_skill_page":
            exit_skill_page(adb, shot_dir=sdir)
