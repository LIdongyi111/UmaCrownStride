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
SCROLL_START = (360, 980)
SCROLL_END = (360, 520)  # 460px 重叠滑动，保证相邻两屏有 1 行以上重叠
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


def read_skill_pt(shot: str | Path) -> int | None:
    """读取技能页右上角当前可用技能 Pt。"""
    txt = _ocr_text_box(shot, SKILL_PT_BOX, scale=3)
    nums = [int(m) for m in re.findall(r"\d+", txt) if 0 <= int(m) <= 99999]
    return nums[-1] if nums else None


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
        name_y0 = y1 + (2 if top_partial else 8)
        name_y1 = min(y2, name_y0 + 54)
        name_raw = _ocr_text_box(shot, (x1 + 102, name_y0, x1 + 492, name_y1), scale=2)

        cost_val: int | None = None
        discount_pct = 0
        if not acquired:
            cost_y0 = y1 + (0 if top_partial else 68)
            cost_y1 = min(y2, y1 + 132)
            cost_txt = _ocr_text_box(shot, (x1 + 512, cost_y0, x1 + 602, cost_y1), scale=3)
            nums = [int(n) for n in re.findall(r"\d+", cost_txt) if 10 <= int(n) <= 999]
            if nums:
                cost_val = nums[-1]

            # 橙色折扣气泡检测，仅在存在橙色像素时做 OCR 省时间
            bubble = row[: min(rh, 76), 488:612]
            if bubble.size:
                bhsv = cv2.cvtColor(bubble, cv2.COLOR_BGR2HSV)
                orange = (bhsv[:, :, 0] >= 5) & (bhsv[:, :, 0] <= 26) & (bhsv[:, :, 1] > 160) & (bhsv[:, :, 2] > 180)
                if np.any(orange):
                    htxt = _ocr_text_box(shot, (x1 + 486, y1, x1 + 615, min(y2, y1 + 76)), scale=2)
                    discount_pct = parse_discount_text(htxt)

        matched = cat.resolve_ocr(name_raw, rarity_hint=rarity_hint, cost_hint=cost_val) if name_raw else None
        std_name = matched["skill"]["name"] if matched else ""
        conf = float(matched["confidence"]) if matched else 0.0

        plus_cx = x1 + 622
        plus_cy = y1 + min(rh - 28, max(28, int(rh * 0.60)))
        out.append(
            {
                "page_index": page_index,
                "row_index": r_idx,
                "bbox": (x1, y1, x2, y2),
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


def _frames_same_list(bgr_a: np.ndarray, bgr_b: np.ndarray) -> bool:
    if bgr_a is None or bgr_b is None or bgr_a.shape != bgr_b.shape:
        return False
    x1, y1, x2, y2 = LIST_VIEWPORT
    diff = cv2.absdiff(bgr_a[y1:y2, x1:x2], bgr_b[y1:y2, x1:x2])
    return float(diff.mean()) < 1.8 and float(np.percentile(diff, 98)) < 12.0


def _scroll_list(adb, *, down: bool = True) -> None:
    sx, sy = SCROLL_START if down else SCROLL_BACK_START
    ex, ey = SCROLL_END if down else SCROLL_BACK_END
    adb.swipe(sx, sy, ex, ey, duration_ms=420, settle=0.45)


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
    title_txt = lr.compact(_ocr_text_box(shot, (100, 20, 620, 110), scale=2))
    full_txt = lr.compact(_ocr_text_box(shot, (20, 20, 700, 1250), scale=2))
    if lr.contains_any(full_txt, lr.FORBIDDEN_SHOP_WORDS):
        return {"ok": False, "reason": "forbidden_shop_text", "title": title_txt}

    title_ok = lr.contains_any(title_txt, lr.SKILL_CONFIRM_TITLES) or (
        "技能" in title_txt and ("确认" in title_txt or "確認" in title_txt)
    )
    confirm_pt = _find_text_btn(shot, (360, 1110, 690, 1250), lr.SKILL_ACQUIRE_BTN_LABELS)
    if confirm_pt is None:
        gb = screen.find_green_button(shot)
        if gb is not None and gb[0] >= 360 and 1100 <= gb[1] <= 1245:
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
        adb.screenshot(p)
        cur_bgr = frame_store.read_bgr(p)
        if page_idx == 0:
            pt = read_skill_pt(p)
        if prev_bgr is not None and _frames_same_list(prev_bgr, cur_bgr):
            break

        rows = parse_visible_rows(p, page_index=page_idx, catalog=cat)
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
        adb.screenshot(p)
        cur_bgr = frame_store.read_bgr(p)
        if prev_bgr is not None and _frames_same_list(prev_bgr, cur_bgr):
            break

        rows = parse_visible_rows(p, page_index=page_idx, catalog=catalog)
        tapped_any = False
        for r in rows:
            nm = r["name"]
            if nm and nm in wanted and r["plus_available"] and not r["acquired"]:
                px, py = r["plus_xy"]
                adb.tap(px, py, settle=0.32)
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

    adb.tap(dec_btn[0], dec_btn[1], settle=0.65)
    p_dlg = shot_dir / "skill_buy_dialog.png"
    adb.screenshot(p_dlg)
    ver = verify_confirmation_dialog(p_dlg)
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
        avail_pt, observed = scan_skill_list(adb, shot_dir=sdir, catalog=cat)
        plan: SkillPlan = plan_skill_purchases(
            avail_pt,
            observed,
            cfg,
            phase=phase,
            aptitudes=aptitudes,
            catalog=cat,
        )
        for ln in plan.summary_lines:
            print(ln)

        if dry_run or not plan.selected:
            return {
                "ok": True,
                "dry_run": dry_run,
                "available_pt": avail_pt,
                "bought": [],
                "plan": plan.to_dict(),
                "reason": "dry_run_preview" if dry_run else "no_skills_selected",
            }

        # 分轮购买：若存在需要下位前置的上位技能，先买前置与独立技能，确认解锁后再买上位技能
        prereq_targets = {item.bundled_for for item in plan.selected if item.bundled_for}
        round1 = [item.name for item in plan.selected if item.name not in prereq_targets]
        round2 = [item.name for item in plan.selected if item.name in prereq_targets]

        bought_all: list[str] = []
        for r_idx, batch in enumerate((round1, round2), 1):
            if not batch:
                continue
            print(f"[skill-buy] 第 {r_idx} 轮购买（{len(batch)} 个）：{', '.join(batch)}")
            bres = _select_and_confirm_batch(adb, batch, shot_dir=sdir, catalog=cat)
            bought_all.extend(bres.get("bought") or [])
            if not bres.get("ok"):
                return {
                    "ok": False,
                    "dry_run": False,
                    "available_pt": avail_pt,
                    "bought": bought_all,
                    "plan": plan.to_dict(),
                    "reason": bres.get("reason") or "batch_purchase_failed",
                }

        return {
            "ok": True,
            "dry_run": False,
            "available_pt": avail_pt,
            "bought": bought_all,
            "plan": plan.to_dict(),
        }
    finally:
        if origin != "already_on_skill_page":
            exit_skill_page(adb, shot_dir=sdir)
