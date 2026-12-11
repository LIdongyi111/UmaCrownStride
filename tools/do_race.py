"""比赛回合：竞爭 → 參賽 → 確認參賽（用户在截图里确认的三步）。

和 MaaUma 的关系：MaaUma 的比赛流程在 `advance/handlers/larc_career.py` +
`advance/classifier_race.py`，是一整套页面分类 + 多分支决策；我们这里只做**最小通路**
（用户明确的三下点击），但沿用他们的核心原则：**按钮靠视觉识别（绿色确认按钮），不写死坐标**，
每一步点完都截图核对，认不出就停手。

用法：
    python tools/do_race.py            # 只走到「确认参赛」前，打印计划
    python tools/do_race.py --go       # 真的点下去并跑完比赛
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
RACE_BTN = (485, 1095)  # 主界面右下「競賽」（粉红按钮，实测位置）
SETTLE = 2.0


def shot(adb: Adb, name: str) -> Path:
    p = IMG / name
    adb.screenshot(p)
    return p


def green(shot_path: Path) -> tuple[int, int] | None:
    return uaf.find_green_button(shot_path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="真的点（否则只打印计划）")
    args = ap.parse_args(argv)

    adb = Adb(AdbConfig())
    p = shot(adb, "race_1_home.png")
    print(f"[1] 主界面：剩餘 {stats.remaining_turns(p)} · U.A.F. {stats.uaf_remaining(p)}")
    if not args.go:
        print("    （--go 才会真的点：競賽 → 參賽 → 參賽）")
        return 0

    adb.tap(*RACE_BTN, settle=SETTLE)
    p2 = shot(adb, "race_2_list.png")
    btn = green(p2)
    print(f"[2] 競賽一覽：绿色按钮 {btn}")
    if btn is None:
        print("[stop] 没认出「參賽」按钮")
        return 1
    adb.tap(*btn, settle=SETTLE)

    p3 = shot(adb, "race_3_confirm.png")
    btn2 = green(p3)
    print(f"[3] 確認參賽：绿色按钮 {btn2}")
    if btn2 is None:
        print("[stop] 没认出确认弹窗的「參賽」")
        return 1
    adb.tap(*btn2, settle=3.0)

    # 比赛本身要跑十几秒，期间会有演出；等它结束（不再是比赛界面）
    for i in range(12):
        time.sleep(3.0)
        p4 = shot(adb, "race_4_running.png")
        sc = vision.scores(vision.load(p4))
        rem = stats.remaining_turns(p4)
        print(f"    …第 {i + 1} 次等待：class={vision.classify(vision.load(p4))} 剩餘={rem}")
        if rem is not None:
            print(f"[ok] 比赛结束，回到有回合数的界面（剩餘 {rem}）")
            return 0
    print("[warn] 等了 36 秒还没回到主界面，停手（可能需要点继续/查看结果）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
