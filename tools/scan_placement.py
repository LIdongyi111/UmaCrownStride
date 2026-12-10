"""站位采集：把 5 个训练格挨个点一遍（跳过默认选中那格），每格截一张图。

人头只显示「当前选中」那个训练的，所以站位必须遍历。规则来自旧会话实测：
  点 1/2/3/4 格、跳过挂着「確定」的那格，就不会触发训练。

用法：
    python tools/scan_placement.py            # 逐格截图到 runtime/img/tile{i}.png
    python tools/scan_placement.py --keep     # 采完不点回原来那格
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import uaf, vision
from app.core.adb import Adb, AdbConfig

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
TILE_TAP_Y = 1085  # 格子中部图标位置，避开下方的「確定」角标
SETTLE = 1.8  # 切格子有动画；太快截图会拍到过渡帧（背景变教学楼、右侧人头栏空）


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="采完不点回原来那格")
    args = ap.parse_args(argv)

    adb = Adb(AdbConfig())
    first = IMG / "place_selected.png"
    adb.screenshot(first)
    if vision.classify(vision.load(first)) != "training":
        print("不在训练界面，先切到训练界面再来")
        return 1

    selected = uaf.selected_tile(first)
    print(f"默认选中第 {selected + 1 if selected is not None else '?'} 格（跳过它，避免重复点）")

    order = [i for i in range(5) if i != selected]
    for i in order:
        x = (uaf.TILE_X[i][0] + uaf.TILE_X[i][1]) // 2
        adb.tap(x, TILE_TAP_Y, settle=SETTLE)
        p = IMG / f"tile{i}.png"
        adb.screenshot(p)
        print(f"  第 {i + 1} 格（{uaf.TILE_NAME[i]}）→ {p.name}")

    if not args.keep and selected is not None:
        x = (uaf.TILE_X[selected][0] + uaf.TILE_X[selected][1]) // 2
        adb.tap(x, TILE_TAP_Y, settle=SETTLE)
        print(f"已点回第 {selected + 1} 格")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
