"""从「賽馬娘詳情」面板左上头像识别育成角色（不看名字 OCR、不看 stat）。

做法照抄 MaaUma-Base 的 `backend/core/uma_library/portrait_matcher.py`：
  - 模板库 `data/uma/uma_portrait_index.npz`（224 个 32x32 头像模板，key=角色服装 id）
  - 把游戏里的头像格缩到 95x95 → 取内区 (5:80, 10:85) → 缩到 24x24 → 对每个模板做
    cv2.TM_CCOEFF_NORMED，取最高分 + 次高分的差（margin）
  - 阈值沿用原版：score >= 0.72 且 margin >= 0.08 才算认出来
  - 名字/称号来自 `data/uma/uma_catalog.json`（MaaUma knowledge 的 entities.json，wiki 数据）

2026-12-14 在台服 720x1280 真机面板（`runtime/img/aptitude_panel.png`）实测：
  头像 ROI (85,115)-(203,233) → 106803 [償願謝幕之花] 北部玄駒  score=0.9308  margin=0.2530
（同一个面板上换 (78,108)-(208,238)、(88,118)-(200,230) 等框也都认到 106803）

`umaId` 就是这里的 6 位服装 id（台服/国服/日服通用，wiki/gametora 同号）。
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(r"F:\UmaAuto")
INDEX_PATH = ROOT / "data" / "uma" / "uma_portrait_index.npz"
CATALOG_PATH = ROOT / "data" / "uma" / "uma_catalog.json"

# 720x1280「賽馬娘詳情」面板左上头像框（框内不含名字/星级）
AVATAR_BOX = (85, 115, 203, 233)
# 头像下方那一排星（金=已有星级、白=空槽），y 取 252 以后是为了避开金色头像框
STAR_ROI = (60, 252, 240, 283)
TILE = 95
MIN_SCORE = 0.72
MIN_MARGIN = 0.08

_templates: dict[str, np.ndarray] | None = None
_catalog: dict[str, dict] | None = None


def _load() -> tuple[dict[str, np.ndarray], dict[str, dict]]:
    global _templates, _catalog
    if _templates is None:
        templates: dict[str, np.ndarray] = {}
        if INDEX_PATH.is_file():
            with np.load(INDEX_PATH, allow_pickle=False) as data:
                for uid, tpl in zip(data["ids"], data["templates"]):
                    key = str(uid).strip()
                    if key and tpl.shape == (32, 32, 3):
                        templates[key] = tpl.astype(np.uint8)
        catalog: dict[str, dict] = {}
        if CATALOG_PATH.is_file():
            try:
                doc = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
                catalog = doc.get("characters") or {}
            except json.JSONDecodeError:
                catalog = {}
        _templates, _catalog = templates, catalog
    return _templates, _catalog


def _query_patch(tile: np.ndarray) -> np.ndarray | None:
    """头像裁切 → 95x95 → 内区 24x24（照抄 MaaUma extract_query_patch）。"""
    if tile is None or tile.size == 0 or tile.ndim != 3:
        return None
    t = cv2.resize(tile, (TILE, TILE), interpolation=cv2.INTER_AREA)
    interior = t[5:80, 10:85]
    if interior.size == 0:
        return None
    return cv2.resize(interior[:, :, :3], (24, 24), interpolation=cv2.INTER_AREA).astype(np.uint8)


def read_avatar(shot: str | Path, box: tuple[int, int, int, int] | None = None) -> dict:
    """识别面板截图里的头像。返回 ok / uma_id / name / title / score / margin / candidates。"""
    templates, catalog = _load()
    out: dict = {"ok": False, "uma_id": None, "name": None, "title": None,
                 "score": 0.0, "margin": 0.0, "candidates": [], "error": None}
    if not templates:
        out["error"] = f"模板库为空：{INDEX_PATH}"
        return out
    path = Path(shot)
    try:
        img = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
    except (OSError, ValueError) as exc:
        out["error"] = f"读不了截图 {path}: {exc}"
        return out
    if img is None:
        out["error"] = f"读不了截图 {path}"
        return out
    h, w = img.shape[:2]
    x0, y0, x1, y1 = box or AVATAR_BOX
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
        out["error"] = f"头像框 {x0, y0, x1, y1} 超出截图 {w}x{h}"
        return out
    query = _query_patch(img[y0:y1, x0:x1])
    if query is None:
        out["error"] = "头像裁切为空"
        return out
    scores: list[tuple[str, float]] = []
    for uid, tpl in templates.items():
        score = float(cv2.matchTemplate(tpl, query, cv2.TM_CCOEFF_NORMED).max())
        scores.append((uid, score))
    scores.sort(key=lambda kv: kv[1], reverse=True)
    best_id, best = scores[0]
    second = scores[1][1] if len(scores) > 1 else 0.0
    margin = best - second
    accepted = best >= MIN_SCORE and margin >= MIN_MARGIN
    info = (catalog.get(best_id) or {}) if accepted else {}
    out.update({
        "ok": accepted,
        "uma_id": best_id if accepted else None,
        "name": info.get("name_zh_tw") or info.get("name_zh_cn"),
        "title": info.get("title_zh_tw") or info.get("title_zh_cn"),
        "score": round(best, 4),
        "margin": round(margin, 4),
        "candidates": [(cid, round(sc, 4)) for cid, sc in scores[:3]],
    })
    if not accepted:
        out["error"] = f"分数不够（best={best:.4f} margin={margin:.4f}）"
    return out


def save_crop(shot: str | Path, out_path: str | Path,
              box: tuple[int, int, int, int] | None = None) -> Path | None:
    """把头像裁切存一份（给人看/留证据）。失败返回 None。"""
    try:
        img = cv2.imdecode(np.fromfile(str(shot), dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return None
        x0, y0, x1, y1 = box or AVATAR_BOX
        crop = img[y0:y1, x0:x1]
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        ok, buf = cv2.imencode(".png", crop)
        if not ok:
            return None
        out.write_bytes(buf.tobytes())
        return out
    except (OSError, ValueError, cv2.error):
        return None


def _gold_peaks(heights: np.ndarray) -> list[int]:
    """一列金色像素高度里的「星峰」位置（每颗金星一个峰）。"""
    k = np.ones(5, dtype=np.float32) / 5.0
    hs = np.convolve(heights.astype(np.float32), k, mode="same")
    mx = float(hs.max()) if len(hs) else 0.0
    if mx <= 0:
        return []
    min_h = 0.55 * mx
    peaks: list[int] = []
    for i in range(1, len(hs) - 1):
        if hs[i] >= hs[i - 1] and hs[i] > hs[i + 1] and hs[i] >= min_h:
            if peaks and i - peaks[-1] < 14:      # 星星节距约 22px
                if hs[i] > hs[peaks[-1]]:
                    peaks[-1] = i
            else:
                peaks.append(i)
    return peaks


def read_stars(shot: str | Path, roi: tuple[int, int, int, int] | None = None) -> dict:
    """数「賽馬娘詳情」面板头像下方的金色星星 = 当前星级（台服 2026-12-15：4 金 + 1 白 → 4）。

    金色掩码沿用 MaaUma `account_inventory.observer._stars` 的 HSV 范围；星星的顶部
    压在头像框下沿（y≈247~251），所以从 y=252 开始取柱高，按「每颗星一个峰」计数。
    白星是空槽、不在金色掩码里。
    """
    out: dict = {"ok": False, "stars": None, "peaks": 0, "error": None}
    path = Path(shot)
    try:
        img = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
    except (OSError, ValueError) as exc:
        out["error"] = f"读不了截图 {path}: {exc}"
        return out
    if img is None:
        out["error"] = f"读不了截图 {path}"
        return out
    h, w = img.shape[:2]
    x0, y0, x1, y1 = roi or STAR_ROI
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
        out["error"] = f"星星框 {x0, y0, x1, y1} 超出截图 {w}x{h}"
        return out
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([18, 100, 180]), np.array([38, 255, 255]))
    sub = (mask[y0:y1, x0:x1] > 0).astype(np.float32)
    heights = sub.sum(axis=0)
    peaks = _gold_peaks(heights)
    n = len(peaks)
    out["peaks"] = n
    if 1 <= n <= 5:
        out.update({"ok": True, "stars": n})
    else:
        out["error"] = f"数到 {n} 颗金星（不是 1~5），判不出星级"
    return out


def character_name(uma_id: str | int | None) -> str | None:
    """查中文名（台服优先），没有返回 None。"""
    if uma_id is None:
        return None
    _, catalog = _load()
    info = catalog.get(str(uma_id)) or {}
    return info.get("name_zh_tw") or info.get("name_zh_cn")
