"""游戏字体数字识别：抄 MaaUma 的 `failure_rate_glyph_kernel.py` 思路 + 它的字形库。

字形库：`data/glyphs/game_glyphs.json`（原样搬自 MaaUma `pacer/backend/core/assets/failure_rate_glyphs_v1.json`）
  0~9 每个字母有 2~6 个变体，每个变体是 24×32 的点阵（"0"/"1" 字符串），还带 aspect（宽高比）。

流程（和 MaaUma 一致的部分）：二值化抠出每个字形 → 归一 24×32 → 和库里的变体逐个比 → 取最高分。
不一样的地方：MaaUma 用 ZNCC + canvas/box 双比对，我这里用「归一化重叠率 + 宽高比惩罚」，
够用且好懂；分数不过阈值就返回 None（宁可读不出，也别读错）。

用途（一套库解决三处）：
  · 左上「剩餘 N 回合」的几个艺术字 → 回合
  · 商量角标里的小白字 → 剩余商量次数
  · 训练格上的失败率数字 → 对拍用
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

BANK = Path(r"F:\UmaAuto\data\glyphs\game_glyphs.json")
# 激化胶囊那排**小号粗体**数字的专用字库（2026-12-14 用户自己截图提供样本）。
# 为什么单独一套：胶囊里「還剩1次」的字只有 4~7px 宽、9px 高，和上面这套大号艺术字
# 不是一套字体；共用一套时「1」会掉到 0.54 不及格（还被 8~22px 的宽度门槛直接滤掉）。
BUFF_BANK = Path(r"F:\UmaAuto\data\glyphs\buff_digits.json")
GRID = (32, 24)  # h, w

_bank: dict | None = None
_buff_bank: dict | None = None


def _load_bank(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    masks: list[np.ndarray] = []
    labels: list[str] = []
    aspects: list[float] = []
    for digit in sorted(payload["digits"]):
        for entry in payload["digits"][digit]:
            masks.append(_lines_to_mask(entry["box_24x32"]))
            labels.append(digit)
            aspects.append(float(entry.get("aspect") or 0.0))
    return {"masks": np.stack(masks), "labels": labels, "aspects": np.array(aspects)}


def _lines_to_mask(lines: list[str]) -> np.ndarray:
    return np.array([[1 if ch == "1" else 0 for ch in row] for row in lines], dtype=np.uint8)


def bank() -> dict:
    global _bank
    if _bank is None:
        _bank = _load_bank(BANK)
    return _bank


def buff_bank() -> dict:
    """激化胶囊小字的专用字库（`data/glyphs/buff_digits.json`）；没这个文件就返回空库。"""
    global _buff_bank
    if _buff_bank is None:
        try:
            _buff_bank = _load_bank(BUFF_BANK)
        except Exception:  # noqa: BLE001 —— 缺文件/坏文件时退回空库，调用方会退到 OCR
            _buff_bank = {"masks": np.zeros((0, 32, 24), dtype=np.uint8),
                          "labels": [], "aspects": np.zeros(0)}
    return _buff_bank


def _norm(patch: np.ndarray) -> np.ndarray:
    ys, xs = np.nonzero(patch)
    if len(xs) < 8:
        return np.zeros(GRID, dtype=np.uint8)
    crop = patch[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    return (cv2.resize(crop.astype(np.uint8) * 255, (GRID[1], GRID[0]), interpolation=cv2.INTER_AREA) > 110).astype(np.uint8)


def match_glyph(mask: np.ndarray) -> dict:
    """一个字形掩码 → {"digit", "score", "margin", "ok"}。"""
    q = _norm(mask)
    if q.sum() < 15:
        return {"digit": None, "score": 0.0, "margin": 0.0, "ok": False}
    ys, xs = np.nonzero(mask)
    h = ys.max() - ys.min() + 1
    w = xs.max() - xs.min() + 1
    aspect = w / h if h else 0.0
    b = bank()
    # **每个数字只留最高分的那个变体**，再在「数字类」之间比 margin。
    # 直接在变体之间比会冤枉变体多的数字（2 有 6 个变体，真实角标 "2" 内部 margin 只有 0.036
    # 被卡掉）。MaaUma 也是这么做的：main_menu_state_parts/glyphs.py::_rank_glyph_digits
    # 先 best_by_digit 合并，再算相邻分差。
    best_by_digit: dict[int, float] = {}
    for i, tmpl in enumerate(b["masks"]):
        inter = float((q & tmpl).sum())
        union = float((q | tmpl).sum()) or 1.0
        iou = inter / union
        penalty = min(0.25, abs(aspect - b["aspects"][i]) * 0.35)
        digit = int(b["labels"][i])
        if digit not in best_by_digit or iou - penalty > best_by_digit[digit]:
            best_by_digit[digit] = iou - penalty
    ranked = sorted(best_by_digit.items(), key=lambda kv: kv[1], reverse=True)
    best_digit, best_score = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else 0.0
    ok = best_score >= 0.55 and (best_score - second) >= 0.04
    return {"digit": best_digit if ok else None, "score": round(best_score, 3),
            "margin": round(best_score - second, 3), "ok": ok}


def _components(mask: np.ndarray, min_area: int, min_h: int) -> list[tuple[int, int, int, int]]:
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area >= min_area and h >= min_h:
            out.append((int(x), int(y), int(w), int(h)))
    return sorted(out)


def read_number(
    shot: str | Path,
    box: tuple[int, int, int, int],
    *,
    mode: str = "bright",
    min_area: int = 25,
    min_h: int = 8,
) -> dict:
    """在 box 里读一串数字。

    mode="bright"：白字（商量角标那种，亮像素=字）
    mode="warm"  ：橙红艺术字（剩餘 N 那种，饱和的暖色=字）
    返回 {"value": int|None, "digits": [...], "ok": bool}。
    """
    from PIL import Image

    from app.core import frame_store
    rgb = frame_store.read_rgb(shot)
    x0, y0, x1, y1 = box
    crop = rgb[y0:y1, x0:x1].astype(int)
    if crop.size == 0:
        return {"value": None, "digits": [], "ok": False}
    hsv = cv2.cvtColor(crop.astype(np.uint8), cv2.COLOR_RGB2HSV)
    h, s, v = hsv[:, :, 0].astype(int), hsv[:, :, 1].astype(int), hsv[:, :, 2].astype(int)
    if mode == "bright":
        mask = (crop.min(axis=2) > 200).astype(np.uint8)
    else:  # warm
        mask = ((s > 120) & (v > 120) & ((h < 30) | (h > 170))).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    comps = _components(mask, min_area, min_h)
    digits: list[int] = []
    detail: list[dict] = []
    for (x, y, w, hh) in comps:
        if hh > (y1 - y0) * 0.95:  # 整块连通（比如圆框）不是字形
            continue
        m = np.zeros_like(mask)
        m[y : y + hh, x : x + w] = mask[y : y + hh, x : x + w]
        r = match_glyph(m)
        detail.append({"rect": (x + x0, y + y0, w, hh), **r})
        if not r["ok"]:
            return {"value": None, "digits": digits, "ok": False, "detail": detail}
        digits.append(r["digit"])
    if not digits:
        return {"value": None, "digits": [], "ok": False, "detail": detail}
    return {"value": int("".join(map(str, digits))), "digits": digits, "ok": True, "detail": detail}


# ---------------------------------------------------------------- 顺手存样本

REMAIN_CROP = (20, 45, 150, 155)   # 左上「剩餘 N 回合」整块（含标签，方便以后量）
CAPTURE_DIR = Path(r"F:\UmaAuto\runtime\glyphs_capture")


def capture_remaining(shot: str | Path, turn: int | None) -> Path:
    """把「剩餘 N 回合」那块裁下来存一份，留着以后做模板。

    单独一个数字读不准，就先攒样本：每见一个新回合存一张，文件名带回合数，
    以后用 `read_number(..., mode="warm")` 反查哪张对应哪个数，直接把字形抠出来当模板。
    """
    from PIL import Image

    CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
    tag = f"turn{turn:02d}" if isinstance(turn, int) else "turnNN"
    dst = CAPTURE_DIR / f"remaining_{tag}.png"
    if dst.exists():
        return dst
    from app.core import frame_store
    if not frame_store.get_save_screenshots():
        return dst
    frame_store.open_pil(shot).crop(REMAIN_CROP).save(dst)
    return dst
