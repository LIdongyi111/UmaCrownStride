"""开局读一次「賽馬娘詳情」面板里的资质 → 写进 runtime/state.json 的 `aptitude`。

用法：
    python tools/read_aptitude.py          # 从主界面读一次并写盘
    python tools/read_aptitude.py --dry    # 只读不写

面板入口：育成主界面右下「能力詳情」(约 (640,800))；面板「關閉」(360,1180)。
读法见 `app/core/aptitude.py`（固定槽位 + 字母模板匹配）。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import aptitude, uaf  # noqa: E402
from app.core.adb import Adb, AdbConfig  # noqa: E402

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"
DETAIL_BTN = (640, 800)   # 主界面右下「能力詳情」
CLOSE_BTN = (360, 1180)   # 面板「關閉」


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="只读不写盘")
    args = ap.parse_args(argv)

    adb = Adb(AdbConfig())
    home = IMG / "aptitude_0_home.png"
    adb.screenshot(home)
    if not uaf.at_home(home):
        print(f"[stop] 不在育成主界面（at_home=False），不点")
        return 1

    adb.tap(*DETAIL_BTN, settle=2.0)
    shot = IMG / "aptitude_panel.png"
    adb.screenshot(shot)
    info = aptitude.read(shot)
    for group in ("surface", "distance", "style"):
        print(f"  {group:9s} {info[group]}")
    print(f"  ok={info['ok']}  raw={info['raw']}")
    if not info["ok"]:
        print("[warn] 有槽位没认出来（字母库里可能缺 D/S），先关面板停手")
        adb.tap(*CLOSE_BTN, settle=1.8)
        return 1

    adb.tap(*CLOSE_BTN, settle=1.8)
    back = IMG / "aptitude_1_back.png"
    adb.screenshot(back)
    print(f"  已回主界面：{uaf.at_home(back)}")

    if not args.dry:
        st = json.loads(STATE.read_text(encoding="utf-8"))
        st["aptitude"] = {"surface": info["surface"], "distance": info["distance"],
                          "style": info["style"]}
        STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  已写 {STATE} 的 aptitude")

    # 顺便把「不跑」的判断打出来，方便核对
    print("  按「场地/距离都要 ≥C」的判定：")
    for name, letter in {**info["surface"], **info["distance"]}.items():
        print(f"    {name:5s} {letter} → {'可以跑' if aptitude.at_least(letter) else '不跑'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
