"""UAF 读取探针：训练格颜色 + 15 个竞技等级。

用法：
    python tools/probe_uaf.py                       # 现截一张（训练界面）然后开面板读
    python tools/probe_uaf.py --tile now.png --panel i_panel.png   # 用现成截图
    python tools/probe_uaf.py --no-panel            # 只看格子颜色，不点 i
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import uaf, vision
from app.core.adb import Adb, AdbConfig

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tile", help="训练界面截图（含左侧類別与底部五格）")
    ap.add_argument("--panel", help="競技類別詳情 面板截图")
    ap.add_argument("--no-panel", action="store_true", help="不开面板，只读格子")
    args = ap.parse_args(argv)

    adb = None
    tile = Path(args.tile) if args.tile else None
    if tile is None:
        adb = Adb(AdbConfig())
        tile = adb.screenshot(IMG / "tile.png")
    print("界面:", vision.classify(vision.load(tile)))

    sel = uaf.selected_tile(tile)
    colors = uaf.read_tile_colors(tile, sel)
    print(f"选中格子: {sel}  五格颜色: {colors}")
    print("→ uaf_trainingColor =", [uaf.COLORS.index(c) + 1 if c else -1 for c in colors])

    if args.no_panel:
        return 0

    if args.panel:
        panel = Path(args.panel)
    else:
        adb = adb or Adb(AdbConfig())
        panel = IMG / "uaf_panel.png"
        levels = uaf.read_levels_live(adb, panel)  # 自己会点 i 再關閉
        for name in uaf.COLORS:
            row = levels[name]
            print(f"  {uaf.COLOR_CN[name]}: Lv{sum(row['levels'])}  {row['levels']}  ok={row['ok']}")
        print("→ uaf_trainingLevel =", uaf.flatten(levels))
        return 0 if all(levels[c]["ok"] for c in uaf.COLORS) else 1

    levels = uaf.read_levels(panel)
    for name in uaf.COLORS:
        row = levels[name]
        print(f"  {uaf.COLOR_CN[name]}: Lv{sum(row['levels'])}  {row['levels']}  ok={row['ok']}")
    print("→ uaf_trainingLevel =", uaf.flatten(levels))
    return 0 if all(levels[c]["ok"] for c in uaf.COLORS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
