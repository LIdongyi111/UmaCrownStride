"""读「大會優勝次數」三色累计值 → 写 UmaAi 的 `uaf_winHistory` 对应槽位。

背景（用户规则，2026-12-12）
---------------------------
* 每次 UAF 大会，**每个颜色最多 +5 次優勝**（5 个设施全胜）；
* 所以「大會結束」页的 `優勝 N` 如果 **不是 15**，就代表有设施输了；
* 要具体到颜色 → 主界面「大會期待度」右边的 ⓘ → 「效果詳情」→ 三个标签
  （球類 / 搏鬥 / 自由）各自显示**累计**優勝次數，**不是 5 的倍数**的那一色就是输过的；
* `uaf_winHistory` 是 UmaAi 的输入：**15 个有效槽位 = 3 色 × 5 场大会**，
  下标 `颜色*5 + 场次`（0=蓝 1=红 2=黄；场次 0 = TEST STAGE，往后 TRIALS 1st/2nd/3rd/SHOW DOWN），
  每槽 true = 那一场该色全胜（= 5 次優勝）。UmaAi 用它显示「UAF目前全胜 / 某色输了N场」，
  也用它算「訓練效果提升 +X%」的档位（1~4→+1%、5~9→+3%、10~14→+7%、15~19→+12%、20~25→+17%）。

用法
----
    python tools/read_uaf_wins.py            # 只读 + 打印，不写 state
    python tools/read_uaf_wins.py --write    # 读到的结果写进 runtime/state.json
    python tools/read_uaf_wins.py --event 1 --write   # 手动指定"这是第几场大会"（0 基）

安全：全程只点「期待度 ⓘ / 效果詳情 / 三个标签 / 關閉」，不碰训练、不碰比赛。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np
from PIL import Image

from app.core import glyphs, uaf
from app.core.adb import Adb, AdbConfig

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"

INFO_BTN = (168, 205)       # 主界面「大會期待度」右边的 ⓘ
DETAIL_BTN = (615, 1045)    # 大會資訊 面板里「效果詳情」
CLOSE_BTN = (360, 1185)     # 兩個面板的「關閉 / 關閉」
TABS = {"blue": (132, 130), "red": (360, 130), "yellow": (588, 130)}
BAR_BOX = (200, 192, 462, 218)   # 「X類的優勝次數」那条彩色横条（用来核对当前是哪个标签）
NUM_BOX = (492, 172, 566, 238)   # 那个数字
COLOR_CN = {"blue": "藍/球類", "red": "紅/搏鬥", "yellow": "黃/自由"}
HUE_RANGES = {"blue": (90, 130), "red": None, "yellow": (13, 45)}


def bar_color(shot: Path) -> str | None:
    """看「X類的優勝次數」横条的颜色，返回 blue/red/yellow（认不出给 None）。"""
    rgb = np.asarray(Image.open(shot).convert("RGB")).astype(int)
    x0, y0, x1, y1 = BAR_BOX
    crop = rgb[y0:y1, x0:x1]
    hsv = cv2.cvtColor(crop.astype(np.uint8), cv2.COLOR_RGB2HSV)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    mask = (s > 120) & (v > 120)
    if int(mask.sum()) < 200:
        return None
    hue = float(np.median(h[mask]))
    if 90 <= hue <= 130:
        return "blue"
    if hue <= 12 or hue >= 165:
        return "red"
    if 13 <= hue <= 45:
        return "yellow"
    return None


def read_count(shot: Path) -> int | None:
    """读累计優勝次數（字形库；读不出再退回 Windows OCR）。"""
    for box in (NUM_BOX, (470, 170, 575, 240)):
        result = glyphs.read_number(shot, box, mode="warm", min_area=80, min_h=20)
        if result["ok"]:
            return int(result["value"])
    try:
        from app.core.ocr import numbers_in

        nums = numbers_in(shot, NUM_BOX, scale=3)
        if len(nums) == 1:
            return int(nums[0])
    except Exception:  # noqa: BLE001
        pass
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="把结果写进 runtime/state.json")
    ap.add_argument("--event", type=int, help="这是第几场大会（0 基）；不给就用 (turn-23)//12")
    ap.add_argument("--keep-open", action="store_true", help="跑完不關閉面板")
    args = ap.parse_args(argv)

    adb = Adb(AdbConfig())
    shot = IMG / "uaf_wins.png"
    adb.screenshot(shot)
    if not uaf.at_home(shot):
        print("[stop] 现在不在育成主界面，什么都不点")
        return 1

    adb.tap(*INFO_BTN, settle=2.0)
    adb.screenshot(shot)
    if uaf.at_home(shot):
        print("[stop] 点了「期待度 ⓘ」但没弹出大會資訊面板，停手")
        return 1
    adb.tap(*DETAIL_BTN, settle=1.8)
    adb.screenshot(shot)

    counts: dict[str, int | None] = {}
    for color, (x, y) in TABS.items():
        got = None
        for attempt in range(2):
            adb.tap(x, y, settle=1.5)
            adb.screenshot(shot)
            if bar_color(shot) == color:
                got = read_count(shot)
                break
            print(f"[warn] 点 {COLOR_CN[color]} 标签后横条颜色不对（{bar_color(shot)}），重试")
        counts[color] = got
        print(f"  {COLOR_CN[color]}：{got if got is not None else '读不出'}")

    if not args.keep_open:
        for _ in range(3):
            adb.tap(*CLOSE_BTN, settle=1.2)
            adb.screenshot(shot)
            if uaf.at_home(shot):
                break
        print("回到主界面：", uaf.at_home(shot))

    if any(v is None for v in counts.values()):
        print("[stop] 有颜色读不出来，不写 state")
        return 2

    total = sum(counts.values())
    print(f"合计 = {total}（全胜应为 15 × 已办场次）")
    for color, value in counts.items():
        print(f"  {COLOR_CN[color]}：累计 {value} → {'全胜' if value % 5 == 0 else '输过（不是 5 的倍数）'}")

    state = json.loads(STATE.read_text(encoding="utf-8"))
    event = args.event if args.event is not None else max(0, min(4, (int(state.get("turn") or 23) - 23) // 12))
    print(f"这次算第 {event + 1} 场大会（槽位下标 = 颜色*5 + {event}）")

    history = list(state.get("uaf_winHistory") or [])
    if len(history) < 75:
        history = list(history) + [True] * (75 - len(history))
    changed = {}
    ok = True
    for idx, color in enumerate(("blue", "red", "yellow")):
        # 只数**这一场之前**的场次：之前有几场全胜 → 已经拿了那么多 ×5 次優勝
        prev_full = sum(1 for slot in range(event) if history[idx * 5 + slot])
        # 这次这一色加了多少 = 累计 − 之前全胜场次×5
        delta = counts[color] - prev_full * 5
        if delta < 0 or delta > 5:
            print(f"[warn] {COLOR_CN[color]}：累计 {counts[color]} 与历史 {prev_full} 场全胜（{prev_full * 5}）对不上（差 {delta}）")
            ok = False
            continue
        history[idx * 5 + event] = (delta == 5)
        changed[color] = (delta == 5)
    print("本次判定：", {COLOR_CN[c]: ("全胜" if v else "输过") for c, v in changed.items()})

    if args.write and ok:
        state["uaf_winHistory"] = history
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已写 {STATE}")
    elif not args.write:
        print("（--write 才写进 state）")
    return 0 if ok else 3


if __name__ == "__main__":
    raise SystemExit(main())
