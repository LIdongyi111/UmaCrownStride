"""商量次数账本（每半年 3 次、用完不自动恢复）。

用法：
    python tools/consult.py                # 看现在还剩几次
    python tools/consult.py --use 1        # 手动记一笔（比如你自己点了相谈）
    python tools/consult.py --reset        # 清零（换半年时自动做，一般不用手动）
    python tools/consult.py --label "第1年2月前半"   # 换半年
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import consult


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--use", type=int, default=None, help="记一笔（用掉几次）")
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--label", help="当前半年标签，如「第1年2月前半」")
    args = ap.parse_args(argv)

    if args.reset:
        consult.reset()
    if args.label:
        consult.update_label(args.label)
    if args.use:
        consult.use(args.use)

    lg = consult.load()
    left = consult.remaining(lg)
    sync = consult.sync_state()
    print(f"半年: {lg.get('label') or '(未记录)'}  已用: {lg.get('used', 0)}  剩余: {left}")
    print(f"已同步到 state.uaf_xiangtanRemain = {sync}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
