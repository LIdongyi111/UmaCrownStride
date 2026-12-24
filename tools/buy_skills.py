"""独立自动点技能工具（命令行 & 桌面端工具箱复用）。

用法示例：
  # 只扫描并试算演练（绝不花 Pt，不点确认）
  python tools/buy_skills.py --dry-run

  # 按当前 runtime/skill_config.json 执行终局全自动点技能
  python tools/buy_skills.py --phase final

  # 按中盘模式（仅点必点/优先且满足折扣条件）执行
  python tools/buy_skills.py --phase mid
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core import adb as adb_mod  # noqa: E402
from app.core import skill_buyer, skill_config  # noqa: E402

STATE_PATH = ROOT / "runtime" / "state.json"


def _load_aptitudes() -> dict | list[int] | None:
    if not STATE_PATH.is_file():
        return None
    try:
        st = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        apt = st.get("aptitude")
        if isinstance(apt, dict) and apt:
            return apt
        proper = st.get("proper")
        if isinstance(proper, list) and len(proper) >= 10:
            return proper
    except Exception:  # noqa: BLE001
        pass
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="CrownStride 自动点技能工具")
    ap.add_argument("--phase", choices=("final", "mid"), default="final", help="final=终局全点，mid=育成中只点必点/优先")
    ap.add_argument("--dry-run", action="store_true", help="仅扫描试算演练，绝不点确认或消耗 Pt")
    ap.add_argument("--from-page", choices=("auto", "home", "career_end"), default="auto", help="当前所在页面提示")
    args = ap.parse_args(argv)

    cfg = skill_config.load_skill_config()
    cfg["enabled"] = True
    adb = adb_mod.Adb(adb_mod.AdbConfig())
    try:
        adb.ensure_connected()
        res = skill_buyer.run_skill_purchase(
            adb,
            phase=args.phase,
            config=cfg,
            aptitudes=_load_aptitudes(),
            from_page=args.from_page,
            dry_run_override=True if args.dry_run else None,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1
    finally:
        if hasattr(adb, "close"):
            adb.close()


if __name__ == "__main__":
    raise SystemExit(main())
