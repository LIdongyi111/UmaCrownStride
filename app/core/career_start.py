"""从游戏大厅自动开局（台服繁中 + 国服简中通用）并进入育成主界面的状态机。

借鉴 MaaUma-Base 0.4.25 (GNU GPL v3) 的 `career_start_perception.py` /
`career_setup_perception.py` / `career_setup_friend_support.py` / `cut_tp_refill.py` 思路：
  - 大厅 (lobby_home) → （可选先测一次主动补 TP）→ 点右下角绿色「培育」(537, 1103)
  - 剧本选择 (scenario_select) → 确认目标剧本（否则点右侧箭头切换）→ 点「繼續」(360, 1083)
  - 马娘选择 (uma_select) → 若指定了 `target_uma_id`，自动头像匹配选中（支持滚动翻页）；否则沿用默认 → 点「繼續」
  - 种马选择 (legacy_select) → 暂不管选种马，沿用当前默认种马 → 点「繼續」(360, 1083)；置灰则安全停手
  - 支援卡编成 (deck_select) → 切到目标卡组（1~10）→ 核对第 6 格借用卡：
      · 已是目标借用卡 `borrow_card_id` → 直接点「開始培育！」(360, 1083)
      · 空槽或不是目标卡 → 点借用槽 (560, 670) 进入好友选择页
  - 好友借用选择 (friend_picker) → 按卡面模板 + ORB 特征匹配目标 `borrow_card_id`（支持翻页 + 点刷新按钮），
      未指定目标时选第 1 位
  - 開始培育確認弹窗 (start_confirm) → 点绿色确认按钮
  - TP 恢复弹窗 (tp_popup) → 交由 `app/core/tp_refill.py` 按 3 档策略（不补/体力药/体力药+萝卜上限）处理
  - 开场动画/确认页 (opening_scene) → 点跳过/继续直到 `screen.at_home()` 成立
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from app.core import cards as cards_mod
from app.core import locale_rules as lr
from app.core import ocr, screen, tp_refill, uma_avatar, vision

ROOT = Path(__file__).resolve().parents[2]
TPL_DIR = ROOT / "data" / "templates"
UMA_ICONS_DIR = ROOT / "data" / "uma_icons"
CN_UMAS_JSON = ROOT / "data" / "cn_umas.json"
CN_CARDS_JSON = ROOT / "data" / "cn_cards.json"
LOBBY_CAREER_TPL = TPL_DIR / "lobby_career_btn.png"
UAF_BANNER_TPL = TPL_DIR / "scenario_uaf_banner.png"

# 720x1280 实测关键坐标
LOBBY_CAREER_BTN = (537, 1103)
CONTINUE_BTN = (360, 1083)
SCENARIO_NEXT_ARROW = (675, 580)
DECK_PREV_ARROW = (190, 230)
DECK_NEXT_ARROW = (530, 230)
FRIEND_SLOT_POS = (560, 670)
FRIEND_FIRST_ROW = (360, 420)
OPENING_SKIP_POS = (652, 1200)

# 兼容 UI 旧预设马娘短 ID → 6 位标准服装 ID
_LEGACY_UMA_ID_MAP: dict[str, str] = {
    "kitasan": "106801",
    "oguri": "100601",
    "duramente": "110801",
    "condor": "101401",
    "cafe": "102501",
    "teio": "100301",
    "mcqueen": "101301",
    "spe": "100101",
    "suzuka": "100201",
    "golshi": "100701",
}

# 好友借用列表默认 5 行左侧卡面框（参考 MaaUma career_setup_friend_support.py）
FRIEND_CARD_BBOXES: tuple[tuple[int, int, int, int], ...] = tuple(
    (28, y, 152, y + 150) for y in (220, 395, 570, 745, 920)
)
# 支援卡编成页第 6 格（借用槽）卡面区域（2 行 × 3 列右下格）
DECK_BORROW_SLOT_ROI = (462, 540, 658, 815)


def _imread_bgr(path: str | Path) -> np.ndarray | None:
    from app.core import frame_store
    return frame_store.read_bgr(path)


def _green_ratio(shot: str | Path, box: tuple[int, int, int, int]) -> float:
    from app.core import frame_store
    rgb = frame_store.read_rgb(shot)
    x0, y0, x1, y1 = box
    crop = rgb[y0:y1, x0:x1]
    if crop.size == 0:
        return 0.0
    hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    return float(((h >= 32) & (h <= 85) & (s >= 100) & (v >= 120)).mean())


def _tpl_score(shot: str | Path, tpl_path: Path, roi: tuple[int, int, int, int] | None = None) -> float:
    if not tpl_path.exists():
        return 0.0
    img = vision.load(shot).bgr
    tpl = vision.load(tpl_path).bgr
    if roi is not None:
        x0, y0, x1, y1 = roi
        img = img[y0:y1, x0:x1]
    if img.shape[0] < tpl.shape[0] or img.shape[1] < tpl.shape[1]:
        return 0.0
    res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
    return float(res.max())


def _ocr_lines(shot: str | Path, box: tuple[int, int, int, int], scale: int = 2) -> list[Any]:
    try:
        return ocr.ocr_region(shot, box, scale=scale)
    except Exception:  # noqa: BLE001
        return []


def _ocr_text(shot: str | Path, box: tuple[int, int, int, int], scale: int = 2) -> str:
    return " ".join(ln.text for ln in _ocr_lines(shot, box, scale=scale))


# ------------------------------------------------------------ 马娘识别与挑选

def resolve_uma_id(uma_id: str | None) -> str:
    """将 UI 传入的马娘 ID（可能是旧短名如 kitasan，或 6 位服装 ID）统一成 6 位数字 ID。"""
    raw = str(uma_id or "").strip()
    if not raw:
        return ""
    if raw.isdigit():
        return raw
    if raw.lower() in _LEGACY_UMA_ID_MAP:
        return _LEGACY_UMA_ID_MAP[raw.lower()]
    if CN_UMAS_JSON.is_file():
        try:
            items = json.loads(CN_UMAS_JSON.read_text(encoding="utf-8")).get("items") or []
            for it in items:
                if str(it.get("id")) == raw or it.get("name") == raw or it.get("full_name") == raw:
                    return str(it.get("id") or "")
        except Exception:  # noqa: BLE001
            pass
    return ""


def _load_uma_template_bgr(uma_id: str) -> np.ndarray | None:
    """加载目标马娘 200x200 本地头像（优先 data/uma_icons/<id>.png），返回内缩插画主体。"""
    icon = UMA_ICONS_DIR / f"{uma_id}.png"
    if icon.is_file():
        im = _imread_bgr(icon)
        if im is not None and im.size:
            h, w = im.shape[:2]
            return im[int(h * 0.14) : int(h * 0.80), int(w * 0.14) : int(w * 0.86)]
    return None


def _lookup_uma_names(target_uid: str) -> tuple[str, str]:
    """从 cn_umas.json 反查目标马娘的称号片段与名字，用于选马页顶部文字核对。"""
    if not target_uid or not CN_UMAS_JSON.is_file():
        return "", ""
    try:
        items = json.loads(CN_UMAS_JSON.read_text(encoding="utf-8")).get("items") or []
        for it in items:
            if str(it.get("id") or "") == target_uid:
                return str(it.get("title") or "").strip(), str(it.get("name") or "").strip()
    except Exception:  # noqa: BLE001
        pass
    return "", ""


def _current_selected_uma_matches(shot: str | Path, target_uid: str, target_name: str = "") -> tuple[bool, dict[str, Any]]:
    """检查「選擇培育賽馬娘」页顶部当前已选中的角色是不是目标马娘。"""
    # 1) 用 uma_avatar 模板库识别左上选中头像（实测框支持多个微调区域）
    for box in ((34, 175, 194, 335), (42, 185, 186, 329), (30, 165, 200, 335)):
        res = uma_avatar.read_avatar(shot, box=box)
        if res.get("ok") and str(res.get("uma_id") or "") == target_uid:
            return True, {"via": "uma_avatar", "uma_id": res["uma_id"], "score": res["score"]}

    # 2) 用 data/uma_icons/<id>.png 直接多尺度匹配顶部左半区域（支持 159 只全部国服/新衣装）
    tpl = _load_uma_template_bgr(target_uid)
    img = _imread_bgr(shot)
    best_sc = 0.0
    if tpl is not None and img is not None:
        roi = img[155:365, 18:225]
        for sz in (76, 84, 92, 100, 114, 128):
            t_rs = cv2.resize(tpl, (sz, sz), interpolation=cv2.INTER_AREA)
            if roi.shape[0] >= sz and roi.shape[1] >= sz:
                sc = float(cv2.matchTemplate(roi, t_rs, cv2.TM_CCOEFF_NORMED).max())
                if sc > best_sc:
                    best_sc = sc
        if best_sc >= 0.72:
            return True, {"via": "icon_top_match", "uma_id": target_uid, "score": round(best_sc, 4)}

    # 3) 选马页顶部 3D 立绘下方称号/姓名 OCR（y=365..465）核对（区分同马不同皮肤）
    cat_title, cat_name = _lookup_uma_names(target_uid)
    check_name = lr.compact(target_name or cat_name)
    check_title = lr.compact(cat_title)
    mid_txt = lr.compact(_ocr_text(shot, (20, 365, 450, 465), scale=2))
    if check_title and len(check_title) >= 3:
        # 称号前/后 3 字片段命中即确认皮肤唯一匹配（抗部分遮挡）
        title_hits = sum(1 for ch in check_title if ch in mid_txt)
        if title_hits >= max(3, int(len(check_title) * 0.55)):
            return True, {"via": "title_ocr", "uma_id": target_uid, "ocr": mid_txt[:30]}
    if check_name and check_name in mid_txt and not check_title:
        return True, {"via": "name_ocr", "uma_id": target_uid, "ocr": mid_txt[:30]}

    # 4) 旧版顶部名字框 + 图标弱校验兜底
    if target_name and tpl is not None:
        top_name_txt = lr.compact(_ocr_text(shot, (190, 165, 620, 310), scale=2))
        if lr.compact(target_name) and lr.compact(target_name) in top_name_txt and best_sc >= 0.58:
            return True, {"via": "icon_and_name", "uma_id": target_uid, "score": round(best_sc, 4)}

    return False, {"via": "none", "best_icon_score": round(best_sc, 4)}


def _find_uma_in_grid(shot: str | Path, target_uid: str) -> tuple[tuple[int, int] | None, float]:
    """在「選擇培育賽馬娘」下方头像网格（y=550..980）中搜寻目标马娘头像，返回点击中心与置信分。"""
    tpl = _load_uma_template_bgr(target_uid)
    img = _imread_bgr(shot)
    if tpl is None or img is None:
        return None, 0.0
    y0, y1, x0, x1 = 635, 965, 16, 704
    roi = img[y0:y1, x0:x1]
    if roi.size == 0:
        return None, 0.0

    best_score = 0.0
    best_pt: tuple[int, int] | None = None
    for sz in (74, 80, 86, 92, 98, 104, 110, 116, 124):
        if roi.shape[0] < sz or roi.shape[1] < sz:
            continue
        t_rs = cv2.resize(tpl, (sz, sz), interpolation=cv2.INTER_AREA)
        res = cv2.matchTemplate(roi, t_rs, cv2.TM_CCOEFF_NORMED)
        _, mx, _, loc = cv2.minMaxLoc(res)
        if float(mx) > best_score:
            best_score = float(mx)
            best_pt = (x0 + int(loc[0]) + sz // 2, y0 + int(loc[1]) + sz // 2)

    if best_pt is not None and best_score >= 0.72:
        return best_pt, round(best_score, 4)
    return None, round(best_score, 4)


def _uma_grid_same(bgr_a: np.ndarray | None, bgr_b: np.ndarray | None) -> bool:
    """判断选马娘网格区 (y=635..965) 前后两帧是否静止未移动（用于触顶/触底检测）。"""
    if bgr_a is None or bgr_b is None or bgr_a.shape != bgr_b.shape:
        return False
    diff = cv2.absdiff(bgr_a[635:965, 16:704], bgr_b[635:965, 16:704])
    return float(diff.mean()) < 2.0 and float(np.percentile(diff, 98)) < 14.0


# ------------------------------------------------------------ 借用支援卡识别与挑选

def match_card_in_crop(crop_bgr: np.ndarray, *, target_card_id: str | None = None) -> dict[str, Any]:
    """用 `cards.py` 的插画模板索引 + 可选 ORB 局部特征识别单张支援卡卡面。"""
    out: dict[str, Any] = {"card_id": None, "score": 0.0, "margin": 0.0, "target_score": 0.0, "matched_target": False}
    if crop_bgr is None or crop_bgr.size == 0:
        return out
    q = cards_mod.query_patch(crop_bgr)
    if q is None:
        return out
    templates = cards_mod.load_index()
    scores = [
        (cid, float(cv2.matchTemplate(tpl, q, cv2.TM_CCOEFF_NORMED).max()))
        for cid, tpl in templates.items()
    ]
    if not scores:
        return out
    scores.sort(key=lambda kv: kv[1], reverse=True)
    best_id, best = scores[0]
    second = scores[1][1] if len(scores) > 1 else 0.0
    margin = best - second
    out["score"] = round(best, 4)
    out["margin"] = round(margin, 4)
    if best >= 0.45 and margin >= 0.06:
        out["card_id"] = str(best_id)

    if target_card_id:
        tgt = str(target_card_id).strip()
        tgt_score = next((s for cid, s in scores if str(cid) == tgt), 0.0)
        out["target_score"] = round(tgt_score, 4)
        # 模板直接头名命中，或与头名极接近且绝对分高
        if str(best_id) == tgt and best >= 0.48 and margin >= 0.06:
            out["matched_target"] = True
            out["card_id"] = tgt
        elif tgt_score >= 0.56 and (best - tgt_score) <= 0.03:
            # 用 ORB 关键点做二次复核（参考 MaaUma career_setup_friend_support.py）
            tpl_file = cards_mod.CARDS / f"{tgt}.png"
            if tpl_file.is_file():
                tpl_full = _imread_bgr(tpl_file)
                if tpl_full is not None and _orb_card_verify(tpl_full, crop_bgr):
                    out["matched_target"] = True
                    out["card_id"] = tgt
    return out


def _orb_card_verify(template_bgr: np.ndarray, crop_bgr: np.ndarray) -> bool:
    """轻量 ORB 特征比对复核，避免卡面极相似时误认（参考 MaaUma career_setup_friend_support）。"""
    try:
        g1 = cv2.cvtColor(template_bgr, cv2.COLOR_BGR2GRAY)
        g2 = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
        orb = cv2.ORB_create(nfeatures=500)
        kp1, d1 = orb.detectAndCompute(g1, None)
        kp2, d2 = orb.detectAndCompute(g2, None)
        if d1 is None or d2 is None or len(kp1) < 12 or len(kp2) < 12:
            return False
        good = []
        for pair in cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(d1, d2, k=2):
            if len(pair) == 2 and pair[0].distance < 0.75 * pair[1].distance:
                good.append(pair[0])
        return len(good) >= 18
    except Exception:  # noqa: BLE001
        return False


def _count_card_lb_diamonds(img_bgr: np.ndarray | None, card_bbox: tuple[int, int, int, int]) -> int | None:
    """统计支援卡底部 4 颗突破蓝钻的亮灯数量（0~4）；无法裁切时返回 None。"""
    if img_bgr is None or img_bgr.size == 0:
        return None
    h_img, w_img = img_bgr.shape[:2]
    x0, y0, x1, y1 = card_bbox
    x0, y0 = max(0, int(x0)), max(0, int(y0))
    x1, y1 = min(w_img, int(x1)), min(h_img, int(y1))
    cw, ch = x1 - x0, y1 - y0
    if cw < 60 or ch < 70:
        return None
    # 突破 4 钻条位于国服/台服缩略图左下角（左半边 6%~54% 宽度，右侧为「等级50」文字）
    band = img_bgr[y0 + int(ch * 0.78) : min(h_img, y1 + 8), x0 + int(cw * 0.06) : x0 + int(cw * 0.54)]
    if band.size == 0:
        return None
    hsv = cv2.cvtColor(band, cv2.COLOR_BGR2HSV)
    # 满破/突破亮钻呈高饱和青蓝色（H: 82..122, S > 110, V > 135）
    cyan = (hsv[:, :, 0] >= 82) & (hsv[:, :, 0] <= 122) & (hsv[:, :, 1] > 110) & (hsv[:, :, 2] > 135)
    bw = cyan.shape[1]
    if bw < 16:
        return None
    slot_w = bw / 4.0
    lit = 0
    for i in range(4):
        sx0 = int(round(i * slot_w))
        sx1 = int(round((i + 1) * slot_w))
        if float(cyan[:, sx0:sx1].mean()) >= 0.03:
            lit += 1
    return lit


def _check_card_max_lb50(
    img_bgr: np.ndarray | None,
    shot: str | Path,
    card_bbox: tuple[int, int, int, int],
    *,
    row_ocr_lines: list[Any] | None = None,
) -> tuple[bool, dict[str, Any]]:
    """严格校验支援卡是否为满破 50 级（Lv50 / 4 破）。绝不妥协放行 3 破（Lv45）及以下卡。"""
    lv: int | None = None
    # 1) 优先复用本行已 OCR 的文本提取「等级50 / Lv50」
    x0, y0, x1, y1 = card_bbox
    if row_ocr_lines:
        rtxt = "".join(ln.text for ln in row_ocr_lines if (y0 - 20) <= ln.cy <= (y1 + 20))
        m = cards_mod._RE_LV.search(rtxt)
        if m:
            v = int(m.group(1))
            if 1 <= v <= 50:
                lv = v
    # 2) 若行 OCR 未覆盖卡面底部等级角标，专门对卡面底部条做高精度等级 OCR
    if lv is None:
        lv = cards_mod.read_card_level(shot, card_bbox)

    # 3) 4 颗突破蓝钻视觉兜底
    lb_diamonds = _count_card_lb_diamonds(img_bgr, card_bbox)

    detail = {"level": lv, "lb_diamonds": lb_diamonds}
    if lv is not None:
        # SSR 只有满破 4 破才能达到 50 级；明确读出 50 级即放行，小于 50 级一律拒绝
        if lv >= 50:
            return True, {**detail, "reason": "lv50_ok"}
        return False, {**detail, "reason": f"level_{lv}_not_50"}

    # 未读出数字等级时，仅当清晰检测到 4 颗满破亮钻才放行
    if lb_diamonds == 4:
        return True, {**detail, "reason": "lb4_diamonds_ok"}
    return False, {**detail, "reason": f"unverified_max_lb(lv=None,lb={lb_diamonds})"}


def check_deck_borrow_slot(shot: str | Path, target_card_id: str) -> dict[str, Any]:
    """检查「編組支援卡片」页第 6 格（借用位）是否已经是目标借用卡且为满破 50 级。"""
    img = _imread_bgr(shot)
    if img is None:
        return {"matched_target": False, "card_id": None, "score": 0.0}
    # 尝试 3 个稍微偏移的裁切框，适配台服/国服微小的边框差异
    best_res: dict[str, Any] = {"matched_target": False, "card_id": None, "score": 0.0, "target_score": 0.0}
    for box in (
        (482, 560, 646, 785),
        (472, 548, 654, 795),
        (488, 578, 640, 778),
    ):
        x0, y0, x1, y1 = box
        res = match_card_in_crop(img[y0:y1, x0:x1], target_card_id=target_card_id)
        if res.get("matched_target"):
            max_ok, lb_info = _check_card_max_lb50(img, shot, box)
            res = {**res, "max_lb50": max_ok, **lb_info}
            if max_ok:
                return res
            res["matched_target"] = False
            return res
        if res.get("target_score", 0.0) > best_res.get("target_score", 0.0):
            best_res = res
    return best_res


def _lookup_card_names(target_card_id: str) -> tuple[str, str]:
    """从 cn_cards.json 反查目标支援卡的称号与角色名，供好友借卡列表行 OCR 双保险核对。"""
    tid = str(target_card_id or "").strip()
    if not tid or not CN_CARDS_JSON.is_file():
        return "", ""
    try:
        items = json.loads(CN_CARDS_JSON.read_text(encoding="utf-8")).get("items") or []
        for it in items:
            if str(it.get("id") or "") == tid:
                return str(it.get("title") or "").strip(), str(it.get("name") or "").strip()
    except Exception:  # noqa: BLE001
        pass
    return "", ""


def find_borrow_card_in_friend_picker(shot: str | Path, target_card_id: str) -> dict[str, Any]:
    """在「選擇好友」列表页扫描所有可见好友卡面（图像模板 + 右侧卡名/称号 OCR 双保险）。"""
    img = _imread_bgr(shot)
    if img is None:
        return {"found": False, "tap": None, "candidates": []}

    h, w = img.shape[:2]
    # 1) 扫描固定 5 行候选框 + 滑动步长扫描左侧卡面列（适配列表任意滚动位置！）
    boxes: list[tuple[int, int, int, int]] = list(FRIEND_CARD_BBOXES)
    # 动态定位左侧卡面列（x=28..152）里高饱和度连续纵向色带，兼容滚动后错位的卡片行
    col = img[170:1080, 32:148]
    if col.size > 0:
        hsv = cv2.cvtColor(col, cv2.COLOR_BGR2HSV)
        row_sat = ((hsv[:, :, 1] > 55) & (hsv[:, :, 2] > 60)).mean(axis=1)
        in_band = False
        start = 0
        for idx, val in enumerate(row_sat):
            if val > 0.30 and not in_band:
                start = idx
                in_band = True
            elif val <= 0.30 and in_band:
                if idx - start >= 95:
                    boxes.append((28, 170 + start, 152, min(h, 170 + idx)))
                in_band = False
        if in_band and len(row_sat) - start >= 95:
            boxes.append((28, 170 + start, 152, min(h, 170 + len(row_sat))))

    # 去重接近的 y 框
    dedup_boxes: list[tuple[int, int, int, int]] = []
    for b in boxes:
        if b[3] - b[1] < 80 or b[3] > 1100:
            continue
        if not any(abs(b[1] - prev[1]) <= 24 for prev in dedup_boxes):
            dedup_boxes.append(b)

    # 预先 OCR 中右文字区（卡称号 + 角色名），抗国服「等级50」角标遮挡缩略图
    card_title, card_name = _lookup_card_names(target_card_id)
    ct_norm = lr.compact(card_title)
    cn_norm = lr.compact(card_name)
    row_ocr_lines = _ocr_lines(shot, (140, 185, 560, 1060), scale=2) if (ct_norm or cn_norm) else []

    candidates: list[dict[str, Any]] = []
    best_hit: dict[str, Any] | None = None
    for b in dedup_boxes:
        x0, y0, x1, y1 = b
        res = match_card_in_crop(img[y0:y1, x0:x1], target_card_id=target_card_id)
        if not res.get("matched_target") and row_ocr_lines:
            rtxt = lr.compact("".join(ln.text for ln in row_ocr_lines if (y0 - 16) <= ln.cy <= (y1 + 16)))
            title_ok = False
            if ct_norm:
                title_hits = sum(1 for ch in ct_norm if ch in rtxt)
                title_ok = title_hits >= max(3, int(len(ct_norm) * 0.6))
            name_ok = bool(cn_norm) and (
                cn_norm in rtxt or sum(1 for ch in cn_norm if ch in rtxt) >= max(2, int(len(cn_norm) * 0.65))
            )
            if (title_ok and name_ok) or (title_ok and res.get("target_score", 0.0) >= 0.35):
                res = dict(res)
                res["matched_target"] = True
                res["card_id"] = str(target_card_id).strip()
                res["via"] = "row_ocr"
                res["target_score"] = max(float(res.get("target_score", 0.0)), 0.85)
        entry = {"bbox": b, "cy": (y0 + y1) // 2, **res}
        if res.get("matched_target"):
            max_ok, lb_info = _check_card_max_lb50(img, shot, b, row_ocr_lines=row_ocr_lines)
            entry.update({"max_lb50": max_ok, **lb_info})
            if not max_ok:
                entry["matched_target"] = False
                print(
                    f"[start] 跳过非满破50级目标卡 {target_card_id}（y={entry['cy']} lv={lb_info.get('level')} "
                    f"lb={lb_info.get('lb_diamonds')} reason={lb_info.get('reason')}）"
                )
        candidates.append(entry)
        if entry.get("matched_target"):
            if best_hit is None or entry["target_score"] > best_hit["target_score"]:
                best_hit = entry

    if best_hit is not None:
        return {
            "found": True,
            "tap": (360, int(best_hit["cy"])),
            "match": best_hit,
            "candidates": candidates,
        }
    return {"found": False, "tap": None, "candidates": candidates}


def _find_refresh_button(shot: str | Path) -> tuple[int, int]:
    """在好友列表页定位「更新 / 刷新」按钮。"""
    lines = _ocr_lines(shot, (440, 920, 710, 1240), scale=2)
    for ln in lines:
        txt = lr.compact(ln.text)
        if any(lbl in txt for lbl in lr.REFRESH_LABELS):
            return (int(ln.cx), int(ln.cy))
    return (648, 1005)


def _detect_tp_popup(
    shot: str | Path,
    *,
    mode: str = "bottle",
    jewel_used: int = 0,
    jewel_cap: int = 3,
) -> dict[str, Any] | None:
    """识别 TP 恢复弹窗（兼容旧调用与单元测试 patch 点）。"""
    return tp_refill.analyze_tp_popup(shot, mode=mode, jewel_used=jewel_used, jewel_cap=jewel_cap)


# ------------------------------------------------------------ 页面分类主入口

def classify_start_page(
    shot: str | Path,
    scenario=None,
    *,
    tp_mode: str = "bottle",
    jewel_used: int = 0,
    jewel_cap: int = 3,
) -> dict[str, Any]:
    """对当前截图做开局链路页面分类（支持台服 + 国服双服，剧本判定通过 `scenario` 插件解耦）。"""
    if scenario is None:
        from app.scenarios import get_scenario

        scenario = get_scenario()

    if screen.at_home(shot):
        return {"page": "career_home"}

    # 1. 优先识别 TP 恢复弹窗（防止遮挡背景被误判成卡组页）
    try:
        tp = _detect_tp_popup(shot, mode=tp_mode, jewel_used=jewel_used, jewel_cap=jewel_cap)
    except TypeError:
        tp = _detect_tp_popup(shot)
    if tp is not None:
        return tp

    # 2. 顶部标题区（含国服 y=0..90 顶栏如「赛事一览」与台服 y=120..265 标题）与底部按钮区 OCR
    top_txt = _ocr_text(shot, (0, 0, 720, 265), scale=2)
    bot_txt = _ocr_text(shot, (0, 940, 720, 1140), scale=2)
    continue_green = _green_ratio(shot, (220, 1045, 500, 1118)) >= 0.28

    if lr.contains_any(top_txt, lr.MODE_SELECT_TITLES):
        gb = screen.find_green_button(shot)
        return {"page": "mode_select", "confirm_btn": gb or (521, 1187)}

    if lr.contains_any(top_txt, lr.SCENARIO_SELECT_TITLES):
        matched, extra = scenario.match_scenario_select(shot, bot_txt)
        res: dict[str, Any] = {
            "page": "scenario_select",
            "matched": matched,
            "scenario": scenario.name,
            "can_continue": continue_green,
        }
        res.update(extra)
        return res

    if lr.contains_any(top_txt, lr.UMA_SELECT_TITLES):
        return {"page": "uma_select", "can_continue": continue_green}

    if lr.contains_any(top_txt, lr.LEGACY_SELECT_TITLES):
        return {"page": "legacy_select", "can_continue": continue_green}

    if lr.contains_any(top_txt, lr.FRIEND_PICKER_TITLES):
        return {"page": "friend_picker"}

    if lr.contains_any(top_txt, lr.DECK_SELECT_TITLES):
        m = lr.RE_DECK_NUM.search(top_txt)
        deck_num = int(m.group(1)) if m else None
        return {
            "page": "deck_select",
            "deck_num": deck_num,
            "can_start": continue_green,
            "friend_empty": not continue_green,
        }

    # 3. 開始培育確認弹窗（有「開始培育/最终确认/消費TP」字样 + 绿按钮，排除商城词）
    modal_txt = _ocr_text(shot, (40, 240, 680, 1120), scale=2)
    confirm_txt = top_txt + " " + modal_txt + " " + bot_txt
    if lr.contains_any(confirm_txt, lr.START_CONFIRM_KEYWORDS):
        if not lr.contains_any(confirm_txt, lr.FORBIDDEN_SHOP_WORDS):
            gb = screen.find_green_button(shot)
            if gb and 740 <= gb[1] <= 1220:
                return {"page": "start_confirm", "confirm_btn": gb}

    # 4. 大厅常见公告/活动确认/通行证续费提示/误入一并编组页 → 安全点取消/关闭
    if lr.contains_any(top_txt + modal_txt, ("一併編組支援", "一供編組支援", "一并编组支援", "編組中的支援卡片")):
        return {"page": "dismiss_popup", "tap": (180, 1184)}
    if lr.contains_any(modal_txt, lr.DISMISSIBLE_LOBBY_POPUP_WORDS) and not lr.contains_any(modal_txt, lr.FORBIDDEN_SHOP_WORDS):
        lines = _ocr_lines(shot, (40, 600, 680, 1180), scale=2)
        for ln in lines:
            if lr.compact(ln.text) in lr.TP_CLOSE_LABELS:
                return {"page": "dismiss_popup", "tap": (int(ln.cx), int(ln.cy))}

    # 4.5 严禁把育成中途的比赛相关页当成开场动画盲点绿按钮（防止一键乱点进 OP 赛并跳过查看结果）
    if lr.contains_any(top_txt, lr.RACE_RECOMMEND_KEYWORDS):
        gb_rec = screen.find_green_button(shot)
        return {"page": "in_career_race_recommend", "confirm_btn": gb_rec or (360, 1185)}
    if lr.contains_any(top_txt, lr.RACE_LIST_TITLES) or lr.contains_any(top_txt + modal_txt, lr.RACE_CONFIRM_TITLES):
        return {"page": "in_career_race_ui", "tap": (85, 1225)}
    try:
        from app.core import racing as _racing

        if _racing.preview_actions(shot).get("ok"):
            return {"page": "in_career_race_ui", "tap": (85, 1225)}
    except Exception:  # noqa: BLE001
        pass

    # 5. 大厅主界面（右下角绿色「培育/养成」模板，自动兼容国服与台服）
    try:
        lobby_score = vision.match_score(vision.load(shot), "lobby_career_btn", roi=(440, 1040, 640, 1160))
    except Exception:  # noqa: BLE001
        lobby_score = _tpl_score(shot, LOBBY_CAREER_TPL, (440, 1040, 640, 1160))
    if lobby_score >= 0.78:
        return {"page": "lobby_home", "lobby_score": round(lobby_score, 3)}

    # 6. 开场动画/跳过/确认页/开场剧情对话/剧本开局特有弹窗
    popup_tap = scenario.opening_popup_tap(shot)
    if popup_tap is not None:
        return {"page": "opening_scene", "tap": popup_tap}
    gb = screen.find_green_button(shot)
    # 弹窗绿色确认按钮（如「跳过确认」在 y=839）优先于右下跳过按钮，避免反复开关弹窗
    if gb is not None and 740 <= gb[1] <= 1040:
        if not (abs(gb[0] - 571) <= 40 and abs(gb[1] - 929) <= 35):
            return {"page": "opening_scene", "tap": gb}
    skip = screen.find_race_skip_button(shot)
    if skip is not None:
        return {"page": "opening_scene", "tap": skip}
    if gb is not None and 1040 < gb[1] < 1220:
        if not (abs(gb[0] - 515) <= 40 and abs(gb[1] - 1185) <= 35):
            return {"page": "opening_scene", "tap": gb}
    if any(k in bot_txt for k in ("繼承完畢", "继承完毕", "靈感Lv", "灵感Lv", "測試大會", "测试大会", "收穫", "收获", "開始", "开始")) or ("舉辦剩餘" in top_txt or "举办剩余" in top_txt):
        return {"page": "opening_scene", "tap": (360, 900)}

    return {"page": "unknown", "top": top_txt[:60], "bot": bot_txt[:60]}


# ------------------------------------------------------------ 自动开局执行主循环

def run_start_career(
    adb,
    *,
    deck_index: int = 1,
    target_uma_id: str = "",
    target_uma_name: str = "",
    borrow_card_id: str = "",
    tp_refill_mode: str = "bottle",
    tp_jewel_cap: int = 3,
    force_refill_once: bool = False,
    dry: bool = False,
    max_steps: int = 110,
    shot_dir: Path | None = None,
    scenario=None,
) -> dict[str, Any]:
    """从大厅自动进入目标剧本培育，直到到达育成主界面 (`screen.at_home == True`)。"""
    explicit_scenario = scenario is not None
    if scenario is None:
        from app.scenarios import get_scenario

        scenario = get_scenario()

    save_dir = shot_dir or Path(r"F:\UmaAuto\runtime\img")
    save_dir.mkdir(parents=True, exist_ok=True)

    target_uid = resolve_uma_id(target_uma_id)
    borrow_cid = str(borrow_card_id or "").strip()
    if borrow_cid and not borrow_cid.isdigit():
        borrow_cid = ""

    jewel_used = 0
    did_force_refill = False
    uma_scrolls = 0
    uma_at_top = False
    uma_top_swipes = 0
    uma_prev_grid: np.ndarray | None = None
    uma_tap_retries = 0
    uma_verified = not bool(target_uid)
    friend_scrolls = 0
    friend_refreshes = 0
    friend_prev_list: np.ndarray | None = None
    borrow_verified = not bool(borrow_cid)

    last_page: str | None = None
    same_count = 0
    unknown_count = 0
    started_career = False

    for step in range(1, max_steps + 1):
        shot = save_dir / f"career_start_{step:02d}.png"
        adb.screenshot(shot)
        try:
            info = (
                classify_start_page(shot, scenario=scenario, tp_mode=tp_refill_mode, jewel_used=jewel_used, jewel_cap=tp_jewel_cap)
                if explicit_scenario
                else classify_start_page(shot, tp_mode=tp_refill_mode, jewel_used=jewel_used, jewel_cap=tp_jewel_cap)
            )
        except TypeError:
            info = classify_start_page(shot, scenario=scenario) if explicit_scenario else classify_start_page(shot)
        page = info["page"]
        print(f"[start {step:02d}] page={page} info={info}")

        if page == "career_home":
            print("[start] 已进入育成主界面")
            return {"ok": True, "steps": step, "jewel_used": jewel_used}

        if started_career and page in ("uma_select", "legacy_select", "scenario_select"):
            # 已点过開始培育进入开场演出，开场横幅里的「培育賽馬娘」字样不能误判为选马页
            page = "opening_scene"
            info = {"page": "opening_scene", "tap": (360, 900)}

        if dry:
            return {"ok": True, "dry": True, "info": info}

        if page == last_page and page not in (
            "scenario_select", "uma_select", "deck_select", "friend_picker", "tp_popup", "opening_scene", "unknown"
        ):
            same_count += 1
            if same_count >= 5:
                return {"ok": False, "reason": f"页面 {page} 连续停滞无进展"}
        else:
            same_count = 0
            last_page = page

        if page == "dismiss_popup":
            unknown_count = 0
            adb.tap(*info["tap"], settle=1.5)

        elif page == "in_career_race_recommend":
            unknown_count = 0
            print("[start] 识别到育成中「赛事推荐功能」提示窗 → 选孤高自我、勾不再弹出、点确定退出")
            adb.tap(360, 820, settle=0.25)
            adb.tap(258, 1040, settle=0.25)
            adb.tap(*info.get("confirm_btn", (360, 1185)), settle=0.8)

        elif page == "in_career_race_ui":
            unknown_count = 0
            print("[start] 识别到育成中比赛列表/详情页（严禁盲点参赛）→ 点左下返回退回育成主页")
            adb.tap(*info.get("tap", (85, 1225)), settle=0.8)

        elif page == "lobby_home":
            unknown_count = 0
            if force_refill_once and not did_force_refill:
                did_force_refill = True
                refill_mode = tp_refill_mode if tp_refill_mode in ("bottle", "jewel") else "jewel"
                print(f"[start] 按实测要求在大厅主动补 1 次体力（mode={refill_mode}, cap={tp_jewel_cap}）…")
                rf = tp_refill.run_tp_refill_once(
                    adb,
                    mode=refill_mode,
                    jewel_used=jewel_used,
                    jewel_cap=max(1, tp_jewel_cap),
                    open_from_top_bar=True,
                    shot_dir=save_dir,
                )
                jewel_used = int(rf.get("jewel_used", jewel_used))
                if not rf.get("ok"):
                    return {"ok": False, "reason": f"主动补体力测试未完成：{rf.get('reason')}"}
                print(f"[start] 主动补体力完成（方式={rf.get('kind')}，萝卜已用={jewel_used}），继续点培育")
                continue
            adb.tap(*LOBBY_CAREER_BTN, settle=1.2)

        elif page == "mode_select":
            unknown_count = 0
            # 默认选中「普通模式」并点击右下绿色确认按钮（避开技能考试等活动模式）
            adb.tap(360, 230, settle=0.45)
            adb.tap(*info["confirm_btn"], settle=1.3)

        elif page == "scenario_select":
            unknown_count = 0
            if info.get("matched", info.get("is_uaf")):
                if not info.get("can_continue"):
                    return {"ok": False, "reason": f"{scenario.display_name} 剧本页「繼續」按钮不可用"}
                adb.tap(*CONTINUE_BTN, settle=1.2)
            else:
                adb.tap(*SCENARIO_NEXT_ARROW, settle=0.7)

        elif page == "uma_select":
            unknown_count = 0
            if target_uid and not uma_verified:
                matched, detail = _current_selected_uma_matches(shot, target_uid, target_uma_name)
                if matched:
                    uma_verified = True
                    print(f"[start] 当前已选中目标马娘 {target_uid} ({detail}) → 点繼續")
                else:
                    pt, sc = _find_uma_in_grid(shot, target_uid)
                    if pt is not None:
                        uma_tap_retries += 1
                        print(f"[start] 在列表找到目标马娘 {target_uid} (score={sc}) → 点 {pt}（第 {uma_tap_retries} 次）")
                        adb.tap(*pt, settle=0.9)
                        uma_prev_grid = None
                        if uma_tap_retries >= 2:
                            uma_verified = True
                        continue
                    cur_grid = _imread_bgr(shot)
                    if not uma_at_top:
                        # 游戏默认停在上次选中的马娘位置，先滑回顶部再从头完整扫描
                        if uma_top_swipes > 0 and _uma_grid_same(uma_prev_grid, cur_grid):
                            uma_at_top = True
                            uma_prev_grid = None
                            print(f"[start] 马娘列表已回到顶部（上滑 {uma_top_swipes} 次），开始从顶到底扫描 {target_uid}")
                        elif uma_top_swipes < 12:
                            uma_top_swipes += 1
                            uma_prev_grid = cur_grid
                            print(f"[start] 当前屏未找到目标马娘 {target_uid} (best={sc})，先回顶第 {uma_top_swipes}/12 次")
                            adb.swipe(360, 670, 360, 930, ms=260)
                            time.sleep(0.55)
                            continue
                        else:
                            uma_at_top = True
                            uma_prev_grid = None
                    if uma_scrolls > 0 and _uma_grid_same(uma_prev_grid, cur_grid):
                        return {"ok": False, "reason": f"已从顶到底扫完马娘列表（下翻 {uma_scrolls} 次），仍未找到目标马娘 {target_uid}（{target_uma_name}）"}
                    if uma_scrolls < 40:
                        uma_scrolls += 1
                        uma_prev_grid = cur_grid
                        print(f"[start] 向下扫描目标马娘 {target_uid} (best={sc})，第 {uma_scrolls}/40 次")
                        # 网格可视高度仅 ~330px（约 2 整行），必须慢速短距(180px)防止惯性甩飞整行
                        adb.swipe(360, 880, 360, 700, ms=580)
                        time.sleep(0.75)
                        continue
                    return {"ok": False, "reason": f"翻页 40 次仍未在马娘列表找到目标马娘 {target_uid}（{target_uma_name}）"}
            if not info.get("can_continue"):
                return {"ok": False, "reason": "马娘选择页「繼續」按钮不可用"}
            adb.tap(*CONTINUE_BTN, settle=1.3)

        elif page == "legacy_select":
            unknown_count = 0
            if not info.get("can_continue"):
                return {"ok": False, "reason": "种马选择页存在空槽或借用次数耗尽，安全停手"}
            adb.tap(*CONTINUE_BTN, settle=1.3)

        elif page == "deck_select":
            unknown_count = 0
            cur_deck = info.get("deck_num")
            if cur_deck is not None and cur_deck != deck_index:
                arrow = DECK_PREV_ARROW if cur_deck > deck_index else DECK_NEXT_ARROW
                adb.tap(*arrow, settle=1.0)
                continue
            if info.get("friend_empty"):
                borrow_verified = not bool(borrow_cid)
                adb.tap(*FRIEND_SLOT_POS, settle=1.6)
                continue
            if borrow_cid and not borrow_verified:
                slot_res = check_deck_borrow_slot(shot, borrow_cid)
                print(f"[start] 核对借用槽：目标={borrow_cid} 识别={slot_res}")
                if slot_res.get("matched_target"):
                    borrow_verified = True
                    print(f"[start] 第 6 格借用位已是目标卡 {borrow_cid}，直接开始培育！")
                else:
                    print(f"[start] 第 6 格不是目标卡 {borrow_cid}（当前识别={slot_res.get('card_id')}），点开好友列表换卡")
                    adb.tap(*FRIEND_SLOT_POS, settle=1.6)
                    continue
            adb.tap(*CONTINUE_BTN, settle=2.0)

        elif page == "friend_picker":
            unknown_count = 0
            if not borrow_cid:
                adb.tap(*FRIEND_FIRST_ROW, settle=1.5)
                continue
            res = find_borrow_card_in_friend_picker(shot, borrow_cid)
            if res.get("found") and res.get("tap"):
                print(f"[start] 好友列表找到目标满破50级借用卡 {borrow_cid} (score={res['match']['target_score']}) → 点 {res['tap']}")
                borrow_verified = True
                friend_scrolls = 0
                friend_prev_list = None
                adb.tap(*res["tap"], settle=1.6)
                continue
            cur_fl = _imread_bgr(shot)
            list_stuck = (
                friend_scrolls > 0
                and friend_prev_list is not None
                and cur_fl is not None
                and friend_prev_list.shape == cur_fl.shape
                and float(cv2.absdiff(friend_prev_list[200:900, 20:690], cur_fl[200:900, 20:690]).mean()) < 2.0
            )
            if friend_scrolls < 3 and not list_stuck:
                friend_scrolls += 1
                friend_prev_list = cur_fl
                print(f"[start] 好友列表当前屏未见满破50级目标卡 {borrow_cid}，下滑翻页第 {friend_scrolls}/3 次")
                adb.swipe(360, 760, 360, 360, ms=450)
                time.sleep(1.0)
                continue
            if friend_refreshes < 5:
                friend_refreshes += 1
                friend_scrolls = 0
                friend_prev_list = None
                rbtn = _find_refresh_button(shot)
                print(f"[start] 翻到底未找到满破50级目标卡 {borrow_cid}，点刷新按钮 {rbtn}（第 {friend_refreshes}/5 次）")
                adb.tap(*rbtn, settle=2.0)
                continue
            return {"ok": False, "reason": f"好友列表翻页并刷新 5 次仍未找到目标借用支援卡 {borrow_cid}，安全停手"}

        elif page == "start_confirm":
            unknown_count = 0
            btn = info.get("confirm_btn")
            if not btn:
                return {"ok": False, "reason": "開始培育確認弹窗未找到绿色按钮"}
            started_career = True
            adb.tap(*btn, settle=2.0)

        elif page == "tp_popup":
            unknown_count = 0
            # 兼容旧结构 mock（含 has_item / use_btn / confirm_btn）
            if "has_item" in info:
                if not info.get("has_item"):
                    return {"ok": False, "reason": "TP 不足且未检测到可用 TP 恢复道具，安全停手"}
                btn = info.get("use_btn") or info.get("confirm_btn")
                if btn:
                    adb.tap(*btn, settle=1.8)
                continue
            rf = tp_refill.run_tp_refill_once(
                adb,
                mode=tp_refill_mode,
                jewel_used=jewel_used,
                jewel_cap=tp_jewel_cap,
                open_from_top_bar=False,
                shot_dir=save_dir,
            )
            jewel_used = int(rf.get("jewel_used", jewel_used))
            if not rf.get("ok"):
                return {"ok": False, "reason": rf.get("reason") or "TP 不足恢复失败，安全停手"}
            print(f"[start] TP 恢复成功（方式={rf.get('kind')}，萝卜已用={jewel_used}/{tp_jewel_cap}）")

        elif page == "opening_scene":
            unknown_count = 0
            tap = info.get("tap") or OPENING_SKIP_POS
            adb.tap(*tap, settle=0.5)

        else:
            unknown_count += 1
            if unknown_count >= 25:
                return {"ok": False, "reason": f"连续 {unknown_count} 帧未知页面，安全停手：{info}"}
            time.sleep(0.5)

    return {"ok": False, "reason": f"超过最大步数 {max_steps} 仍未进入育成主界面"}
