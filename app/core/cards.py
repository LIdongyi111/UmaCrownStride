"""支援卡卡面识别：把「編組資訊」页那 6 张卡认成 cardId。

算法抄 MaaUma-Base `backend/core/support_library/card_matcher.py`：
  1. 卡面只取「插画主体」（按比例内缩，避开边框和底部 LV/稀有度条）
  2. 库里的卡面缩到 36x36，查询卡缩到 28x28
  3. cv2.matchTemplate(TM_CCOEFF_NORMED) 取最高分；分数 ≥0.48 且领先第二名 ≥0.10 才算认出来

库 = `data/cards/<cardId>.png`（362 张，200x267 全卡面），索引缓存到 `data/card_index.npz`。
卡组一局只认一次（开局），别每回合都跑。
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CARDS = ROOT / "data" / "cards"
INDEX = ROOT / "runtime" / "card_index.npz"


def get_card_db() -> Path:
    """优先使用当前生效 UmaAi 引擎或项目内置的 cardDB.json，脱离外部目录依赖。"""
    from app.core import umaai

    candidates = [
        umaai.get_uma_dir() / "db" / "cardDB.json",
        ROOT / "runtime" / "umaai_bin" / "db" / "cardDB.json",
        ROOT / "umaai_src" / "db" / "cardDB.json",
        Path(r"F:\UmaAiUAF\db\cardDB.json"),
    ]
    for cand in candidates:
        if cand.exists():
            return cand
    return candidates[2]


CARD_DB = get_card_db()

# 「編組資訊」页 支援卡片 那一行所在的搜索窗口（720x1280 固定布局）
ROW_WINDOW = (720, 910)


def _imread(path: str | Path) -> np.ndarray | None:
    """cv2.imread 不认中文路径。"""
    buf = np.fromfile(str(path), dtype=np.uint8)
    return cv2.imdecode(buf, cv2.IMREAD_COLOR) if buf.size else None


def template_patch(art: np.ndarray) -> np.ndarray | None:
    """整张卡面 → 36x36 的插画主体（上下 24%~78%，左右 8%~92%）。"""
    if art is None or art.size == 0 or art.ndim != 3:
        return None
    h, w = art.shape[:2]
    interior = art[int(h * 0.24) : int(h * 0.78), int(w * 0.08) : int(w * 0.92), :3]
    if interior.size == 0:
        return None
    return cv2.resize(interior, (36, 36), interpolation=cv2.INTER_AREA).astype(np.uint8)


def query_patch(tile: np.ndarray) -> np.ndarray | None:
    """列表里的小卡 → 28x28。

    内缩比例是按本机（720x1280）实测调过的：x 18%~82%、y 26%~70%。
    往上（MaaUma 原值 28%~74%、12%~88%）会把「劇本連結」横幅和角上的 SSR/卡种图标带进来，
    友人卡直接掉到 0.48 分；现在的比例 6/6 全对，最差领先 0.416。
    """
    if tile is None or tile.size == 0 or tile.ndim != 3:
        return None
    h, w = tile.shape[:2]
    interior = tile[int(h * 0.26) : int(h * 0.70), int(w * 0.18) : int(w * 0.82), :3]
    if interior.size == 0:
        return None
    return cv2.resize(interior, (28, 28), interpolation=cv2.INTER_AREA).astype(np.uint8)


# ---------------------------------------------------------------- 索引


def build_index(force: bool = False) -> Path:
    """把 data/cards 全部卡面压成 36x36 模板，存 npz（只做一次）。"""
    if INDEX.exists() and not force:
        return INDEX
    ids: list[str] = []
    tpls: list[np.ndarray] = []
    for p in sorted(CARDS.glob("*.png")):
        patch = template_patch(_imread(p))
        if patch is None:
            continue
        ids.append(p.stem)
        tpls.append(patch)
    if not ids:
        raise RuntimeError(f"{CARDS} 里没有卡面")
    np.savez_compressed(INDEX, ids=np.array(ids), templates=np.stack(tpls))
    print(f"[cards] 索引建好：{len(ids)} 张 → {INDEX}")
    return INDEX


def load_index() -> dict[str, np.ndarray]:
    build_index()
    with np.load(INDEX, allow_pickle=False) as data:
        return {str(cid): tpl for cid, tpl in zip(data["ids"], data["templates"])}


_db: dict[int, dict] | None = None


def card_db() -> dict[int, dict]:
    """UmaAi 自带的卡库：cardId → {charaId, cardName, rarity, cardType...}。"""
    global _db
    if _db is None:
        raw = json.loads(get_card_db().read_text(encoding="utf-8"))
        _db = {int(v["cardId"]): v for v in raw.values()} if isinstance(raw, dict) else {}
    return _db


# ---------------------------------------------------------------- 定位 6 个卡位


def deck_rects(shot: str | Path) -> list[tuple[int, int, int, int]]:
    """在「編組資訊」截图里找出 支援卡片 那一行的 6 个卡位。"""
    from PIL import Image

    im = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    sat = im.max(axis=2) - im.min(axis=2)

    # 纵向：搜索窗口里最长的彩色行带
    y0, y1 = ROW_WINDOW
    rows = (sat > 35).mean(axis=1)
    best = (0, 0)
    start = None
    for y in range(y0, y1):
        if rows[y] > 0.3:
            start = y if start is None else start
        elif start is not None:
            if y - start > best[1] - best[0]:
                best = (start, y - 1)
            start = None
    if start is not None and y1 - start > best[1] - best[0]:
        best = (start, y1 - 1)
    top, bottom = best

    # 横向：先找彩色列的最左/最右（=这一行的左右边界），再用其中 >=3px 的空档当卡缝
    band = sat[top : bottom + 1, :]
    cols = (band > 35).mean(axis=0)
    on = cols > 0.25
    gaps: list[tuple[int, int]] = []
    start = None
    for x, v in enumerate(on):
        if not v and start is None:
            start = x
        elif v and start is not None:
            if x - start >= 3:
                gaps.append((start, x - 1))
            start = None
    ink = [x for x, v in enumerate(on) if v]
    if not ink:
        return []
    left, right = ink[0], ink[-1]
    inner = [g for g in gaps if g[0] > left and g[1] < right]
    rects: list[tuple[int, int, int, int]] = []
    x = left
    for a, b in inner:
        rects.append((x, top, a - 1, bottom))
        x = b + 1
    rects.append((x, top, right, bottom))
    return [r for r in rects if r[2] - r[0] > 60]


def match_deck(
    shot: str | Path,
    min_score: float = 0.48,
    min_margin: float = 0.10,
) -> list[dict]:
    """认 6 张支援卡。返回每项的 {rect, card_id, score, margin, candidates}。"""
    templates = load_index()
    im = _imread(shot)
    out: list[dict] = []
    for rect in deck_rects(shot):
        x0, y0, x1, y1 = rect
        crop = im[y0:y1, x0:x1] if im is not None else None
        q = query_patch(crop)
        item = {"rect": rect, "card_id": None, "score": 0.0, "margin": 0.0, "candidates": []}
        if q is not None:
            scores = [(cid, float(cv2.matchTemplate(tpl, q, cv2.TM_CCOEFF_NORMED).max()))
                      for cid, tpl in templates.items()]
            scores.sort(key=lambda kv: kv[1], reverse=True)
            best_id, best = scores[0]
            second = scores[1][1] if len(scores) > 1 else 0.0
            item.update(
                score=round(best, 4),
                margin=round(best - second, 4),
                candidates=[(cid, round(s, 4)) for cid, s in scores[:3]],
            )
            if best >= min_score and best - second >= min_margin:
                item["card_id"] = int(best_id)
        out.append(item)
    return out


def read_deck(shot: str | Path) -> list[int | None]:
    """只要 6 个 cardId（认不出来给 None）。"""
    return [item["card_id"] for item in match_deck(shot)]
