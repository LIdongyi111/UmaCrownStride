"""比赛回合：从主界面右下角「競賽」进，一路打到回主界面。

流程（用户确认：和新人赛那次的流程完全一样，只是入口按钮位置不同——点**右下角的「競賽」**）：
    主界面「競賽」(485,1095)
      → 競賽一覽：绿色「參賽」
      → 確認參賽 弹窗：绿色「參賽」
      → 賽前詳情：右下「前往競賽」
      → 競賽播放確認：绿色 OK
      → 比赛播放（约 45 秒）
      → 结果页：绿色「繼續 / 關閉」若干次
      → 回到主界面（剩餘 N 少一格）

原则（沿用 MaaUma 的：按钮靠视觉识别，不写死坐标；每步核对，认不出就停手）：
* 绿色按钮一律用 `uaf.find_green_button`（MaaUma 的 `_safe_green_confirm_button` 同思路）
* 「前往競賽」在赛前详情右下角，用坐标 (490,1140) + 绿按钮兜底
* 结束判据**只看剩餘 N 是否真的少了一格**（比「离开某个界面」可靠；
  实测训练/比赛动画播放期间，页面特征仍然是旧的，容易误判）

用法：
    python tools/do_race.py            # 只走到「确认参赛」前，打印计划（默认不点）
    python tools/do_race.py --go       # 真的打一场
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import stats, uaf, vision
from app.core.adb import Adb, AdbConfig

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
RACE_BTN = (485, 1095)      # 主界面右下「競賽」（粉红按钮）
GO_RACE_BTN = (490, 1140)   # 賽前詳情 右下「前往競賽」
SETTLE = 2.0


def shot(adb: Adb, name: str) -> Path:
    path = IMG / name
    adb.screenshot(path)
    return path


def green(path: Path) -> tuple[int, int] | None:
    return uaf.find_green_button(path)


def wait_green(adb: Adb, name: str, tries: int = 6, gap: float = 1.5) -> tuple[Path, tuple[int, int] | None]:
    """轮询等一个绿色按钮出现。"""
    path = IMG / name
    for _ in range(tries):
        adb.screenshot(path)
        point = green(path)
        if point is not None:
            return path, point
        time.sleep(gap)
    return path, None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="真的点（否则只打印计划）")
    args = ap.parse_args(argv)

    adb = Adb(AdbConfig())
    home = shot(adb, "race_1_home.png")
    before = stats.remaining_turns(home)
    if not uaf.at_home(home):
        print(f"[stop] 现在不在主界面（home={uaf.at_home(home)}），不点")
        return 1
    print(f"[1] 主界面：剩餘 {before} · U.A.F. {stats.uaf_remaining(home)}")
    if not args.go:
        print("    （--go 才真的点：競賽 → 參賽 → 參賽 → 前往競賽 → OK → 結果）")
        return 0

    # 2) 進競賽一覽
    adb.tap(*RACE_BTN, settle=SETTLE)
    page, btn = wait_green(adb, "race_2_list.png")
    print(f"[2] 競賽一覽：绿按钮 {btn}")
    if btn is None:
        print("[stop] 没认出「參賽」按钮（可能不在赛事列表页）")
        return 1

    # 3) 參賽
    adb.tap(*btn, settle=SETTLE)
    page, btn2 = wait_green(adb, "race_3_confirm.png")
    print(f"[3] 確認參賽：绿按钮 {btn2}")
    if btn2 is None:
        print("[stop] 没认出确认弹窗的「參賽」")
        return 1

    # 4) 賽前詳情：「前往競賽」
    adb.tap(*btn2, settle=SETTLE + 1.0)
    detail = shot(adb, "race_4_preview.png")
    adb.tap(*GO_RACE_BTN, settle=SETTLE)
    page, btn3 = wait_green(adb, "race_5_play_confirm.png", tries=4)
    print(f"[4] 賽前詳情 → 前往競賽；播放確認绿按钮 {btn3}")
    if btn3 is None:
        # 有的比赛没有播放确认弹窗，直接开跑；这里不报错，继续看播放
        print("    （没等到播放確認弹窗，继续等比赛播完）")
    else:
        adb.tap(*btn3, settle=SETTLE)

    # 5) 等比赛播完：**只看剩餘 N 是否少了一格**，或已经回到主界面
    ok = False
    for i in range(30):
        time.sleep(3.0)
        page = shot(adb, "race_6_running.png")
        rem = stats.remaining_turns(page)
        if before is not None and rem is not None and rem < before:
            print(f"[ok] 比赛结束：剩餘 {before} → {rem}")
            ok = True
            break
        if uaf.at_home(page):
            print("[ok] 比赛结束，已回主界面")
            ok = True
            break
        # 结果页/播放中可能挂着绿色「繼續 / OK」，顺便点掉
        point = green(page)
        if point is not None and i >= 2:
            print(f"    …播放中/结果页，点一下绿色按钮 {point}")
            adb.tap(*point, settle=2.0)
        else:
            print(f"    …第 {i + 1} 次等待：class={vision.classify(vision.load(page))} 剩餘={rem}")
    if not ok:
        print("[stop] 90 秒内没等到比赛结束，停手（可能卡在播放确认/结果页）")
        return 1

    # 6) 结果页收到主界面
    for i in range(6):
        page = shot(adb, "race_7_after.png")
        if uaf.at_home(page):
            print(f"[ok] 已回主界面（剩餘 {stats.remaining_turns(page)}）")
            return 0
        point = green(page)
        if point is None:
            print("[stop] 结果页上没有绿色按钮，也不在主界面，停手")
            return 1
        print(f"    结果页第 {i + 1} 次：点绿色按钮 {point}")
        adb.tap(*point, settle=2.2)
    print("[stop] 点了 6 次还在结果页，停手")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
