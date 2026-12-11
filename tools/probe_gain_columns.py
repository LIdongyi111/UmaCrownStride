"""探针：把「UmaAi 加成表」和「游戏真值」按 5 个训练格逐列对拍。

背景：`uaf_rankGainIncreased` 从 false 改成 true 后，速训练那一列 6 项全部等于游戏真值
（47/4/16/4/8/62）。但我们还不知道这个开关在游戏里对应什么，所以先做一件事：

    把 5 个训练格**一个一个选中**，读游戏真值（属性条上方两行相加），
    然后把 UmaAi 在 flag=false / true 两种状态下的 5 列各 7 个数摆出来逐项对比。

如果 flag=true 在**全部 5 列**都对得上、flag=false 处处差 1~2，
那说明这个开关现在是「开」的（不是某格特有的）。

只做只读动作：选中训练格（不点「確定」）、截图、读图、问 UmaAi。
不写 runtime/state.json，只写 runtime/gain_columns.json。

用法：python tools/probe_gain_columns.py
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np

from app.core import uaf
from app.core.adb import Adb, AdbConfig
from app.core.gain_reader import FIELDS, LightweightGainReader
from app.core.umaai import UmaAi

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"
OUT = ROOT / "runtime" / "gain_columns.json"
CN = ("速", "耐", "力", "根", "智", "Pt")
RE_ROW = re.compile(r"^(速|耐|力|根|智|pt):")


def selected_tile(adb: Adb, shot: Path) -> int | None:
    adb.screenshot(shot)
    rib = uaf.find_confirm(shot)
    if rib is None:
        return None
    idx = min(range(5), key=lambda k: abs(uaf.TILE_CENTERS[k] - rib[0]))
    return idx if abs(uaf.TILE_CENTERS[idx] - rib[0]) <= 45 else None


def read_truth(shot: Path) -> dict:
    frame = cv2.imdecode(np.fromfile(str(shot), dtype=np.uint8), cv2.IMREAD_COLOR)
    gains = LightweightGainReader().read_gains(frame, scenario="larc")
    return {f: gains[f]["value"] for f in FIELDS}


def uma_columns(ai: UmaAi, state: dict) -> list[list[int]]:
    """返回 5 列 × 6 项（速耐力根智Pt）的两段数字之和；读不出给 -1。"""
    panel = ai.analyze(state)
    rows: list[str] = []
    for line in panel.plain.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 5 and RE_ROW.match(cells[0]):
            rows.append(cells[:5])
    cols = [[-1] * 6 for _ in range(5)]
    order = ("速", "耐", "力", "根", "智", "pt")
    for cell_row in rows:
        for c, cell in enumerate(cell_row):
            m = re.match(r"^(速|耐|力|根|智|pt):\s*(\d+)\+(\d+)", cell)
            if not m:
                continue
            cols[c][order.index(m.group(1))] = int(m.group(2)) + int(m.group(3))
    return cols


def main() -> int:
    adb = Adb(AdbConfig())
    shot = IMG / "gc_probe.png"
    truth: dict[int, dict] = {}
    cur = selected_tile(adb, shot)
    print(f"入口选中第 {None if cur is None else cur + 1} 格")
    if cur is None:
        print("认不出「確定」缎带，停手")
        return 1
    for target in range(5):
        cur = selected_tile(adb, shot)
        if cur is None:
            print(f"第 {target + 1} 格前认不出缎带，停手")
            return 1
        if cur != target:
            adb.tap(uaf.TILE_CENTERS[target], 1085, settle=1.8)
            cur = selected_tile(adb, shot)
            if cur != target:
                print(f"点第 {target + 1} 格后选中的是第 {None if cur is None else cur + 1} 格，停手")
                return 1
        truth[target] = read_truth(shot)
        print(f"  第 {target + 1} 格真值："
              + "  ".join(f"{CN[k]}={truth[target][f]}" for k, f in enumerate(FIELDS)))
    time.sleep(0.5)

    base = json.loads(STATE.read_text(encoding="utf-8"))
    ai = UmaAi(timeout=45.0)
    try:
        low = dict(base)
        low["uaf_rankGainIncreased"] = False
        high = dict(base)
        high["uaf_rankGainIncreased"] = True
        cols_low = uma_columns(ai, low)
        cols_high = uma_columns(ai, high)
    finally:
        ai.stop()

    print("\n列 = 训练格；每格 6 项：速 耐 力 根 智 Pt")
    for t in range(5):
        tv = [truth[t][f] for f in FIELDS]
        lo = cols_low[t]
        hi = cols_high[t]

        def diff(col):
            # 真值读不出来（None）时只打 —，免得掩盖「读图失败」当成 0
            return [("—" if a is None or b is None else a - b) for a, b in zip(col, tv)]

        print(f"第 {t + 1} 格（{uaf.TILE_NAME[t]}）  游戏 {['?' if v is None else v for v in tv]}")
        print(f"                     flag=F {lo}  差 {diff(lo)}")
        print(f"                     flag=T {hi}  差 {diff(hi)}")

    OUT.write_text(json.dumps({"truth": truth, "flag_false": cols_low, "flag_true": cols_high},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n已写 {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
