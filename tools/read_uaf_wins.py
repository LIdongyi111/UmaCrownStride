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
import re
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

DATE_BOX = (160, 40, 440, 90)   # 左上「經典級 1月前半」那行日期（实测 OCR 读得很准）
# 用户给的场次映射（按**日期**数已经办过几场大会）：
#   第一年 0 次；第二年上/下半年 = 1/2 次；第三年上/下半年 = 3/4 次；URA 回合 = 5 次
YEAR_ORDER = {"新手級": 0, "經典級": 1, "資深級": 2}


def date_text(shot: Path) -> str | None:
    """读左上那行日期，兼容国服简中（初级/经典/高级/总决赛）与台服繁中。"""
    try:
        from app.core.ocr import ocr_region

        lines = ocr_region(shot, DATE_BOX, scale=3)
    except Exception:  # noqa: BLE001
        return None
    for line in lines:
        t = line.text.replace(" ", "")
        if any(k in t for k in ("級", "级", "初级", "经典", "高级", "资深", "总决赛", "決賽", "决赛", "月")) or "URA" in t.upper():
            return t
    return lines[0].text.replace(" ", "") if lines else None


def event_index_from_date(text: str | None) -> tuple[int, int] | None:
    """日期 → (已办场次, 槽位下标)。槽位 = 已办场次 − 1（0 基）。

    映射按用户给的规则：
        第一年(新手級/初级)          → 已办 0 场（还没打过大会）
        第二年(經典級/经典) 上半年    → 1 场 → 槽位 0
        第二年(經典級/经典) 下半年    → 2 场 → 槽位 1
        第三年(資深級/高级) 上半年    → 3 场 → 槽位 2
        第三年(資深級/高级) 下半年    → 4 场 → 槽位 3
        URA / 总决赛 / 決勝系列賽    → 5 场 → 槽位 4
    """
    if not text:
        return None
    if "URA" in text.upper() or any(k in text for k in ("总决赛", "總決賽", "決勝", "决赛", "決賽")):
        return 5, 4
    from app.core import races as _races

    parsed = _races.parse_date(text)
    if parsed is not None:
        year = int(parsed["year_index"]) - 1
        month = int(parsed["month"])
    else:
        year = next((v for k, v in YEAR_ORDER.items() if k in text), None)
        if year is None:
            return None
        m = re.search(r"(\d{1,2})月", text)
        if not m:
            return None
        month = int(m.group(1))
    # 注意：日期里的「前半/後半」是**半月**（1月前半=1月上半月），不是年的上下半年；
    # 年的上下半年只看月份：1~6 月 = 上半年，7~12 月 = 下半年。
    second_half = month >= 7
    # year: 新手級 0 / 經典級 1 / 資深級 2 → 已办场次 = 2*year - 1 + (下半年?1:0)
    held = 2 * year - 1 + (1 if second_half else 0)
    if held < 1:
        return 0, -1        # 第一年：一场都没办，不该写
    return held, held - 1


def bar_color(shot: Path) -> str | None:
    """看「X類的優勝次數」横条的颜色，返回 blue/red/yellow（认不出给 None）。"""
    from app.core import frame_store
    rgb = frame_store.read_rgb(shot).astype(int)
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
    # 先留一张主界面截图：场次要按上面那行日期算，后面面板会把画面盖住
    HOME_SHOT = IMG / "uaf_wins_home.png"
    adb.screenshot(HOME_SHOT)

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
    # 场次默认按**屏幕上的日期**算（用户给的规则：第二年上/下半年=1/2 场，第三年上/下=3/4，URA=5）
    date = date_text(HOME_SHOT)
    mapped = event_index_from_date(date)
    if args.event is not None:
        event = args.event
        print(f"场次：命令行指定 --event {event}")
    elif mapped is not None:
        held, event = mapped
        print(f"场次：按日期「{date}」→ 已办 {held} 场 → 槽位 {event}")
    else:
        event = max(0, min(4, (int(state.get("turn") or 23) - 23) // 12))
        print(f"[warn] 日期读不出来（{date!r}），退回用回合推：槽位 {event}")
    if event < 0:
        print("[stop] 现在是第一年（还没打过大会），不该写 uaf_winHistory")
        return 2
    print(f"这次算第 {event + 1} 场大会（槽位下标 = 颜色*5 + {event}）")

    history = list(state.get("uaf_winHistory") or [])
    if len(history) < 75:
        history = list(history) + [True] * (75 - len(history))
    # **每个颜色每场大会的真实胜场数**（不是「全胜/没全胜」的布尔值）。
    # 2026-12-14 用户指出：黄色第一场 4 胜（输 1 场）后，第二场累计 9 胜（= 4+5，第二场其实是全胜），
    # 但老算法用「之前几场全胜 × 5」当基线 → 黄 9−0=9 超范围 → 判「对不上」不写；
    # 蓝/红 第二场 10−5=5 也写成 True? 不——老代码只认「之前全胜场次」，黄没被写进去就永久错位。
    # 所以改成**按真实胜场数累加**：uaf_winCounts[场次][颜色] = 这一场赢了几次。
    counts_ledger = state.get("uaf_winCounts") or []
    # 老状态没有这个账本时，先用已有历史（全胜=5、否则 0）做一次退化估算
    while len(counts_ledger) < event:
        slot = len(counts_ledger)
        counts_ledger.append([5 if history[i * 5 + slot] else 0 for i in range(3)])
    changed = {}
    ok = True
    for idx, color in enumerate(("blue", "red", "yellow")):
        prev = sum(entry[idx] for entry in counts_ledger[:event]) if counts_ledger else 0
        delta = counts[color] - prev
        if delta < 0 or delta > 5:
            print(f"[warn] {COLOR_CN[color]}：累计 {counts[color]} 与账本前 {event} 场累计 {prev} 对不上（差 {delta}）")
            ok = False
            continue
        history[idx * 5 + event] = (delta == 5)
        changed[color] = (delta == 5)
        if len(counts_ledger) <= event:
            counts_ledger.append([0, 0, 0])
        counts_ledger[event][idx] = delta
    print("本次判定：", {COLOR_CN[c]: ("全胜" if v else "输过") for c, v in changed.items()})

    if args.write and ok:
        state["uaf_winHistory"] = history
        state["uaf_winCounts"] = counts_ledger
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已写 {STATE}")
    elif not args.write:
        print("（--write 才写进 state）")
    return 0 if ok else 3


if __name__ == "__main__":
    raise SystemExit(main())
