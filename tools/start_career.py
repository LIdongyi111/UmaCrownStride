"""从游戏大厅自动进入 U.A.F. 剧本培育并到达育成主界面。

用法：
  python tools/start_career.py --dry         # 只截图识别当前页面，不点击
  python tools/start_career.py --go          # 真机执行开局（默认卡组 1）
  python tools/start_career.py --go --deck 1 # 指定支援卡组编号
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.adb import Adb
from app.core.career_start import run_start_career
from app.scenarios import DEFAULT_SCENARIO, get_scenario


def main() -> int:
    ap = argparse.ArgumentParser(description="从大厅自动进入目标剧本培育")
    ap.add_argument("--go", action="store_true", help="真机执行点击（默认仅 --dry 探测）")
    ap.add_argument("--dry", action="store_true", help="只识别当前页不点击")
    ap.add_argument("--deck", type=int, default=1, help="支援卡组编号（默认 1）")
    ap.add_argument("--scenario", type=str, default=DEFAULT_SCENARIO, help="剧本名（默认 uaf）")
    ap.add_argument("--max-steps", type=int, default=35, help="最大状态机步数（默认 35）")
    args = ap.parse_args()

    dry = args.dry or (not args.go)
    scenario = get_scenario(args.scenario)
    res = run_start_career(Adb(), deck_index=args.deck, dry=dry, max_steps=args.max_steps, scenario=scenario)
    if not res.get("ok"):
        print(f"[stop] 自动开局失败：{res.get('reason')}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
