"""从游戏大厅自动进入目标剧本培育并到达育成主界面。

用法：
  python tools/start_career.py --dry                                  # 只截图识别当前页面，不点击
  python tools/start_career.py --go --deck 1                          # 真机执行开局（默认读取 strategy_config.json）
  python tools/start_career.py --go --deck 1 --borrow 30160           # 指定借用智曼城茶座
  python tools/start_career.py --go --tp-refill jewel --force-refill-once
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
from app.core.strategy_config import load_strategy_config
from app.scenarios import DEFAULT_SCENARIO, get_scenario


def main(argv: list[str] | None = None) -> int:
    cfg = load_strategy_config()
    ap = argparse.ArgumentParser(description="从大厅自动进入目标剧本培育")
    ap.add_argument("--go", action="store_true", help="真机执行点击（默认仅 --dry 探测）")
    ap.add_argument("--dry", action="store_true", help="只识别当前页不点击")
    ap.add_argument("--deck", type=int, default=cfg.get("deck_index", 1), help="支援卡组编号（默认读策略配置）")
    ap.add_argument("--uma", type=str, default=cfg.get("uma_id", ""), help="目标育成马娘 ID（留空沿用默认）")
    ap.add_argument("--uma-name", type=str, default=cfg.get("uma_name", ""), help="目标马娘名（辅助核对）")
    ap.add_argument("--borrow", type=str, default=cfg.get("borrow_card_id", ""), help="目标借用支援卡 ID（留空选第1张）")
    ap.add_argument("--tp-refill", type=str, choices=("none", "bottle", "jewel"), default=cfg.get("tp_refill", "bottle"), help="TP 不足补给策略")
    ap.add_argument("--tp-jewel-cap", type=int, default=cfg.get("tp_jewel_cap", 3), help="单次启动萝卜补 TP 上限")
    ap.add_argument("--force-refill-once", action="store_true", help="在大厅先主动点顶部 TP `+` 实测补 1 次体力")
    ap.add_argument("--scenario", type=str, default=cfg.get("scenario") or DEFAULT_SCENARIO, help="剧本名（默认 uaf）")
    ap.add_argument("--max-steps", type=int, default=110, help="最大状态机步数（默认 110）")
    args = ap.parse_args(argv)

    dry = args.dry or (not args.go)
    scenario = get_scenario(args.scenario)
    res = run_start_career(
        Adb(),
        deck_index=args.deck,
        target_uma_id=args.uma,
        target_uma_name=args.uma_name,
        borrow_card_id=args.borrow,
        tp_refill_mode=args.tp_refill,
        tp_jewel_cap=args.tp_jewel_cap,
        force_refill_once=args.force_refill_once,
        dry=dry,
        max_steps=args.max_steps,
        scenario=scenario,
    )
    if not res.get("ok"):
        print(f"[stop] 自动开局失败：{res.get('reason')}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
