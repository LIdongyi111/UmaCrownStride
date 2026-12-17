"""训练页顶部状态：体力（血条）与「剩餘 N 回合」。

体力条：x≈235~500、y≈150~175 的一条彩虹渐变，**有体力=高饱和亮色，没体力=深褐**。
所以逐列判「亮」还是「褐」，左侧连续亮的部分占整条的比例 ×100 就是当前体力（上限 100）。
（UmaAi 对应实现在 `pacer/backend/core/auto_trainer/larc_vitality_preview.py`，那边是「训练后预估值」，
  我们这边要的是「当前的」，所以只借它的思路：按颜色分段量比例。）

回合：新手级顶部显示「剩餘 N 回合」，此时 turn = 11 − N（用户确认）。出道后这个数含义会变，
所以只在 N ≤ 11 时用，否则返回 None 让调用方保留原值。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

BAR_ROI = (228, 158, 578, 166)  # 抄 MaaUma larc_vitality_preview._ROI：条子中间那一条带
# 体力上限 100 时，体力条从 ROI 左沿到右端的像素长（2026-12-15 真机：上限 100→279px；
# 事件「體力最大值+4」后上限 104→290px）。上限变大时条子会变长，所以 maxVital = 长度 / 2.79。
VITAL_BAR_WIDTH_AT_100 = 279.0
REMAIN_BOX = (30, 45, 130, 140)  # 左上「剩餘 N 回合」的大数字区

# ---------------------------------------------------------------- 五维（速耐力根智）
#
# 抄 **MaaUma** 的做法：`pacer/backend/core/auto_trainer/training_current_stats.py` 是
# **一格里一格的读**，每格的 ROI 写在 `assets/main_menu_state_templates/manifest.json` 的
# `rois.speed/stamina/power/guts/wisdom`（数值 0~1999、最多 4 位、每位槽距 20px）。
# 关键点：**ROI 的左边界正好跳过每格左边的评级徽章**（UG/A+/A/B…）——
# 2026-12-13 我们原来是把整个行 `(55,846,665,884)` 一把丢给 Windows OCR，徽章被一起读进去，
# `S` 被当成 `9`（速 1052→91052）、或者跨格粘连（力 812 读成 804119），
# 而且还会掉尾位（意志力 1207→120）。改成逐格、且用 MaaUma 的框后就稳了。
FIVE_STAT_ROIS = (
    ("speed", (74, 854, 142, 884)),
    ("stamina", (188, 854, 256, 884)),
    ("power", (300, 854, 368, 884)),
    ("guts", (413, 854, 481, 884)),
    ("wisdom", (526, 854, 594, 884)),
)
STAT_MAX = 1999      # MaaUma manifest 里每项 max


def _ocr_warm_binary(shot: str | Path, box: tuple[int, int, int, int], maximum: int) -> tuple[list[int], list[int]]:
    """用 warm 暖色掩码把五维橙棕数字抠成白底黑字再送 Windows OCR。

    解决浅米底+橙棕字在原图对比度不足时 Windows OCR 返回空（如 t068 wisdom=968）
    或放大后在数字右侧产生中文噪点（如 t061 wisdom=861 被读成 '86．了'）的问题。
    仅保留有效字符连通域（排除边缘细边框），返回 (clean_votes, noisy_votes)。
    """
    import re
    import tempfile

    import cv2
    from PIL import Image

    from app.core import ocr

    rgb = np.asarray(Image.open(shot).convert("RGB"))
    x0, y0, x1, y1 = box
    crop = rgb[y0:y1, x0:x1]
    if crop.size == 0:
        return [], []
    hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    h, s, v = hsv[:, :, 0].astype(int), hsv[:, :, 1].astype(int), hsv[:, :, 2].astype(int)
    mask = ((s > 120) & (v > 120) & ((h < 30) | (h > 170))).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    # 只保留有效数字连通域，去掉右沿边框线/细碎噪点
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask, 8)
    clean_mask = np.zeros_like(mask)
    box_h = y1 - y0
    for i in range(1, n):
        cx, cy, cw, ch, area = [int(v) for v in st[i]]
        if area >= 25 and 8 <= ch <= box_h * 0.95 and cw <= 28:
            clean_mask[lab == i] = 1
    if int(clean_mask.sum()) < 20:
        return [], []
    # 白底黑字 + 四周留白，方便 Windows OCR 切词
    pad = 12
    canvas = np.full((clean_mask.shape[0] + pad * 2, clean_mask.shape[1] + pad * 2), 255, dtype=np.uint8)
    canvas[pad : pad + clean_mask.shape[0], pad : pad + clean_mask.shape[1]] = np.where(clean_mask > 0, 0, 255)
    im = Image.fromarray(canvas, mode="L").convert("RGB")
    tmp = Path(tempfile.gettempdir()) / "umaauto_ocr_bin.png"
    clean_out: list[int] = []
    noisy_out: list[int] = []
    for scale in (2, 3, 4):
        im.resize((im.width * scale, im.height * scale), Image.LANCZOS).save(tmp)
        try:
            lines = ocr.ocr_image(tmp)
        except Exception:  # noqa: BLE001
            continue
        toks = [t for ln in lines for t in re.findall(r"\d{1,6}", ln.text)]
        if len(toks) != 1:
            continue
        val = int(toks[0])
        if not (0 < val <= maximum):
            continue
        joined = "".join(ln.text.strip() for ln in lines)
        if re.fullmatch(r"[\d\s]+", joined):
            clean_out.append(val)
        else:
            noisy_out.append(val)
    return clean_out, noisy_out


def _read_small_number(shot: str | Path, box: tuple[int, int, int, int], maximum: int) -> int | None:
    """在一格小数字里读数：**先字形库（warm 掩码，橙棕字），再多尺度原图 + 二值化白底黑字 OCR 投票**。

    实测（回合 62 那帧，真值 1286/855/812/1207/854）：字形库只有 3 格能中（855/854 认不出），
    所以必须两路都试；单看 scale=4 在某些字体宽度下会掉尾位（2026-12-17 t064 883→88），
    而原图 scale=3/5/6 偶发中文噪点（2026-12-18 t061 861→'86．了'）或对比度不足全空（t068 964→[]）。
    优先采信不含杂字的纯数字 OCR（含 warm 掩码白底黑字二值图），无纯数字票时才退回含杂字候选。
    """
    from collections import Counter
    import re

    from app.core import glyphs, ocr

    try:
        got = glyphs.read_number(shot, box, mode="warm")
        if got.get("ok") and 0 < int(got["value"]) <= maximum:
            return int(got["value"])
    except Exception:  # noqa: BLE001 —— 字形库挂了还有 OCR
        pass
    clean_votes: list[int] = []
    noisy_votes: list[int] = []
    for scale in (2, 3, 4, 5, 6):
        try:
            lines = ocr.ocr_region(shot, box, scale=scale)
        except Exception:  # noqa: BLE001
            continue
        toks = [t for ln in lines for t in re.findall(r"\d{1,6}", ln.text)]
        if len(toks) != 1:
            continue
        val = int(toks[0])
        if not (0 < val <= maximum):
            continue
        joined = "".join(ln.text.strip() for ln in lines)
        if re.fullmatch(r"[\d\s]+", joined):
            clean_votes.append(val)
        else:
            noisy_votes.append(val)
    try:
        bin_clean, bin_noisy = _ocr_warm_binary(shot, box, maximum)
        clean_votes.extend(bin_clean)
        noisy_votes.extend(bin_noisy)
    except Exception:  # noqa: BLE001
        pass
    votes = clean_votes if clean_votes else noisy_votes
    if not votes:
        return None
    counts = Counter(votes)
    return max(counts.items(), key=lambda kv: (kv[1], len(str(kv[0])), kv[0]))[0]


def read_five_stats(shot: str | Path) -> dict:
    """五维 → {"ok": bool, "values": [速,耐,力,根,智], "fields": {名字: 值或None}}。"""
    values: list[int | None] = []
    fields: dict[str, int | None] = {}
    for name, box in FIVE_STAT_ROIS:
        v = _read_small_number(shot, box, STAT_MAX)
        fields[name] = v
        values.append(v)
    return {"ok": all(v is not None for v in values), "values": values, "fields": fields}



def _runs(labels):
    import numpy as np

    edges = np.r_[0, np.flatnonzero(labels[1:] != labels[:-1]) + 1, len(labels)]
    return [(int(a), int(b), int(labels[a])) for a, b in zip(edges[:-1], edges[1:])]


def vital(shot: str | Path) -> dict:
    """体力条：抄 MaaUma `pacer/backend/core/auto_trainer/larc_vitality_preview.py`。

    关键认识（之前我读错就是漏了这条）：条子分三段——
      · 亮色彩虹 = 现在真正剩下的体力（normal）
      · **深褐 = 这次训练要扣掉的量**（cost），它还属于「现在」，不是空的
      · 淡色 = 训练会回复的量（recovery，只有智训练才有）
    所以「当前体力」= (normal + cost) / 条宽，「训练后」= normal / 条宽。全部按 HSV 分类：
      empty  S<35  & 95<=V<=140
      normal S>=150 & V>=205
      cost   S>=100 & 85<=V<=185
      recov  30<=S<150 & V>=225

    `max` 是体力上限：**条子全长随上限变长**（上限 100 → 279px、104 → 290px，2026-12-15 真机），
    所以用 width / 2.79 反推，不再一直写死 100。
    """
    import cv2
    import numpy as np
    from PIL import Image

    rgb = np.asarray(Image.open(shot).convert("RGB"))
    if rgb.shape[:2] != (1280, 720):
        return {"value": None, "after": None, "max": None, "ok": False, "why": "not_720x1280"}
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    x1, y1, x2, y2 = BAR_ROI
    crop = bgr[y1:y2, x1:x2]
    profile = np.median(crop, axis=0).astype(np.uint8)
    hsv = cv2.cvtColor(profile[None], cv2.COLOR_BGR2HSV)[0]
    sat, val = hsv[:, 1], hsv[:, 2]
    labels = np.zeros(len(profile), dtype=np.uint8)
    labels[(sat < 35) & (val >= 95) & (val <= 140)] = 1
    labels[(sat >= 150) & (val >= 205)] = 2
    labels[(sat >= 100) & (val >= 85) & (val <= 185)] = 3
    labels[(sat >= 30) & (sat < 150) & (val >= 225)] = 4

    end = next((a for a, b, kind in _runs(labels) if kind == 0 and b - a >= 3), None)
    if end is None or not 265 <= end <= 340:
        return {"value": None, "after": None, "max": None, "ok": False,
                "why": f"bar_geometry_unrecognized(end={end})"}
    body = labels[:end].copy()
    for a, b, kind in _runs(body):
        if kind == 0:
            body[a:b] = body[a - 1] if a else body[b]
    normal = int(np.count_nonzero(body == 2))
    cost = int(np.count_nonzero(body == 3))
    recovery = int(np.count_nonzero(body == 4))
    if normal + cost + recovery == 0:
        return {"value": None, "after": None, "max": None, "ok": False, "why": "no_segments"}
    # UAF 剧本：智力训练**也扣体力、不回复**（用户确认），所以淡色段（MaaUma 里的 recovery）
    # 在 UAF 一律按「要扣掉的量」算，并进 cost。
    cost += recovery
    now = round(100 * (normal + cost) / end, 1)
    after = round(100 * normal / end, 1)
    max_vital = int(round(100.0 * end / VITAL_BAR_WIDTH_AT_100))
    if not (50 <= max_vital <= 300):
        max_vital = None
    return {"value": now, "after": after, "max": max_vital, "ok": True, "why": "",
            "normal": normal, "cost": cost, "recovery": recovery, "width": int(end)}




def _match_digits(crop_mask, comps, bank, cv2, min_score: float = 0.55, digit_w: float = 16.0) -> int | None:
    """把若干连通域按「可能是一位也可能被粘成两位」来切分，再逐位认。

    踩过的坑：18 里的 1 和 8 粘在一起 → 当成一位去比，结果读成 88；11 粘一起 → 读成 1。
    所以按宽度切：一位数字约 16px 宽，`round(w/16)` 就是这坨里有几位，切成等宽再各自比。
    """
    import numpy as np

    digests: list[str] = []
    for x, y, w, h, area, lab_idx, labels in comps:
        digits = max(1, min(3, round(w / digit_w)))
        # 切分点不用等分，用「列墨水量最少的谷」——18 这种 1 和 8 宽度差很大，等分会把两个字都切坏
        cols = (labels == lab_idx).astype(np.uint8)[y : y + h, x : x + w].sum(axis=0)
        cuts = [0]
        for d in range(1, digits):
            lo = int(w * (d - 0.35) / digits)
            hi = int(w * (d + 0.35) / digits)
            lo, hi = max(1, lo), min(w - 1, max(hi, lo + 1))
            if hi > lo:
                cuts.append(lo + int(np.argmin(cols[lo:hi])))
            else:
                cuts.append(int(round(w * d / digits)))
        cuts.append(w)
        for d in range(digits):
            x0 = int(round(x + cuts[d]))
            x1 = int(round(x + cuts[d + 1]))
            if x1 <= x0:
                continue
            sub = (labels == lab_idx).astype(np.uint8)[y : y + h, x0:x1]
            if sub.shape[0] < 8 or sub.shape[1] < 3:
                return None
            q = cv2.resize((sub * 255), (24, 32), interpolation=cv2.INTER_AREA)
            qm = (q > 110).astype(np.uint8)
            best = None
            for j, t in enumerate(bank["masks"]):
                inter = int((qm & t).sum())
                union = int((qm | t).sum()) or 1
                sc = inter / union
                if best is None or sc > best[0]:
                    best = (sc, bank["labels"][j])
            if best is None or best[0] < min_score:
                return None
            digests.append(best[1])
    if not digests:
        return None
    try:
        return int("".join(digests))
    except ValueError:
        return None


def remaining_turns(shot: str | Path) -> int | None:
    """左上「剩餘 N 回合」的数字。**用字形库匹配，不用 OCR**。

    做法（2026-12-11 实测有效）：
      1. 只裁白卡内部 (42,68)-(112,140)，避开橙色边框
      2. 橙色掩码（r>180 且 r-b>70 且 g<200）→ 取面积最大的连通域＝数字
      3. 归一 24×32 → 和 MaaUma 的游戏字形库比 IoU，取最高分
    实测：剩餘 3 的截图 → 最高分 0.792「3」；剩餘 7 的样本 → 也是 7。
    Windows OCR 对这个大号艺术字完全无效（试过原图/放大/二值化），别再试。
    """
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import glyphs

    img = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    # 全屏截图用 (42,68)-(112,140)；runtime/glyphs_capture 里存的样本是从 (20,45) 开始裁的 130×110，
    # 所以小图要换算成相对坐标 (22,23)-(92,95)
    box = (22, 23, 100, 95) if img.shape[1] <= 200 else (22, 60, 120, 142)
    if img.shape[0] < box[3] or img.shape[1] < box[2]:
        return None
    crop = img[box[1] : box[3], box[0] : box[2]]
    r, g, b = crop[:, :, 0], crop[:, :, 1], crop[:, :, 2]
    mask = ((r > 180) & (r - b > 70) & (g < 200) & (b < 160)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, labels, stats_c, _ = cv2.connectedComponentsWithStats(mask, 8)
    comps = []
    for i in range(1, n):
        x, y, w, h, area = [int(v) for v in stats_c[i]]
        if area >= 120 and h >= 28:
            comps.append((x, y, w, h, area, i, labels))
    if not comps:
        return None
    comps.sort(key=lambda c: c[0])
    from app.core import glyphs as _g

    return _match_digits(crop, comps, _g.bank(), cv2, digit_w=55.0)


def turn_from_remaining(n: int | None) -> int | None:
    """新手级：剩餘 N 回合 → turn = 11 − N。出道后不适用，所以只接受 0..11。"""
    if n is None or not (0 <= n <= 11):
        return None
    return 11 - n


# ---------------------------------------------------------------- 干劲（干劲标签）

MOTIV_BOX = (540, 148, 620, 176)  # 体力条右边那个「良好 / 普通 …」标签
MOTIV_NAMES = {5: "絕佳", 4: "良好", 3: "普通", 2: "不佳", 1: "極差"}


def motivation(shot: str | Path) -> dict:
    """干劲：按标签底色判档（不 OCR 中文）。

    取标签里高饱和像素的中位 HSV 的 H 判：
      良好 ≈ H12（橙 255,163,60）· 普通 ≈ H20（金黄 255,195,25，实测）
      不佳 ≈ H105~125（蓝）· 極差 ≈ H130~155（紫）· 絕佳 ≈ H>=155 或 <5（洋红）
    H 用 OpenCV 的 0~179 标度。
    """
    import cv2
    import numpy as np
    from PIL import Image

    rgb = np.asarray(Image.open(shot).convert("RGB"))
    x0, y0, x1, y1 = MOTIV_BOX
    crop = rgb[y0:y1, x0:x1]
    if crop.size == 0:
        return {"level": None, "name": None, "ok": False}
    hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    mask = (s > 120) & (v > 120)
    if int(mask.sum()) < 200:
        return {"level": None, "name": None, "ok": False}
    hue = float(np.median(h[mask]))
    sat = float(np.median(s[mask]))
    if hue >= 155 or hue < 5:
        level = 5
    elif 95 <= hue < 130:
        level = 2
    elif 130 <= hue < 155:
        level = 1
    elif hue < 17:
        level = 4
    else:
        level = 3
    return {"level": level, "name": MOTIV_NAMES[level], "ok": True,
            "hue": round(hue, 1), "sat": round(sat, 1)}


# ---------------------------------------------------------------- U.A.F. 舉辦剩餘（左边橙色块里那个数）

def uaf_remaining(shot: str | Path) -> int | None:
    """左上橙色块「U.A.F.舉辦剩餘 N 回合」的 N。

    和「剩餘 N 回合」一起读：**上面那个是距离目标赛事、这个是距离下次 U.A.F.**，
    两个都读才能互校（出道战后「剩餘 N」含义会变，UAF 这个还稳）。
    实测数字在 (43..78, 155..180)：白字带橙描边、约 16×25 一个，和 剩餘 那套共用字形库。
    """
    import cv2
    import numpy as np
    from PIL import Image

    from app.core import glyphs

    img = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    box = (22, 148, 100, 190)
    if img.shape[0] < box[3] or img.shape[1] < box[2]:
        return None
    crop = img[box[1] : box[3], box[0] : box[2]]
    r, g, b = crop[:, :, 0], crop[:, :, 1], crop[:, :, 2]
    white = ((r > 220) & (g > 215) & (b > 200)).astype(np.uint8)
    white = cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, labels, st, _ = cv2.connectedComponentsWithStats(white, 8)
    comps = []
    for i in range(1, n):
        x, y, w, h, area = [int(v) for v in st[i]]
        # 2026-12-12 修：原来只有 `area >= 50`，把「11」的第二个 1 滤掉了
        # （实测左 1 面积 55、右 1 面积 42 → 只剩一个，11 读成 1，回合数因此会漂）。
        # 同时盒子里 x≈65 混进了「回合」两个字的笔画（2×13、面积 26），一放宽就会被当成数字，
        # 所以按 x 把标签区切掉：数字都在 x≤43，x>52 一律不要。
        if x > 52 or area < 25:
            continue
        if 12 <= h <= 30 and 2 <= w <= 20:
            comps.append((x, y, w, h, area, i, labels))
    if not comps:
        return None
    comps.sort(key=lambda c: c[0])
    from app.core import glyphs as _g2

    return _match_digits(crop, comps, _g2.bank(), cv2, min_score=0.50, digit_w=24.0)


# ---------------------------------------------------------------- 回合数：用 U.A.F. 倒计时反推（用户给的规则）

# 用户确认：一年 24 回合、一个月 2 回合；**第一次 U.A.F. 在第一年结束时（第 24 回合之后）**，
# 之后每半年（12 回合）一次。UmaAi 的 turn 是 0 基的「现在是第几回合」，界面上不直接显示。
# 所以「第 24 回合」对应 turn=23，第一次 U.A.F. 发生在 turn 23 结算之后。
# 反推：turn = 目标回合 - UAF倒计时。
UAF_TARGET_TURNS = tuple(23 + 12 * k for k in range(0, 7))  # 23, 35, 47, 59, 71, 83, 95


def turn_from_uaf(uaf: int | None, hint: int | None = None) -> int | None:
    """UAF 倒计时 → 当前回合（0 基）。

    同一个倒计时可能有多个候选（每 12 回合一次 U.A.F.），所以**必须给一个先验**
    （一般用「剩餘 N 回合」反推的 turn），取离先验最近的那个候选。
    """
    if uaf is None:
        return None
    cands = [tgt - uaf for tgt in UAF_TARGET_TURNS]
    cands = [c for c in cands if 0 <= c <= 77]
    if not cands:
        return None
    if hint is None:
        return cands[0]
    return min(cands, key=lambda c: abs(c - hint))
