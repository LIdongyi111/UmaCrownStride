"""探针：UmaAi 那张「训练加成」表比游戏真值低 1~2 点，到底是哪个输入造成的。

现状（2026-12-11 21:16 实测，速格）：游戏真值 速47 耐4 力16 根4 智8 Pt62，
UmaAi 给 速33+13=46 耐0+3=3 力9+5=14 根0+3=3 智0+7=7 Pt36+26=62 ——
速/耐/根/智 各低 1、力低 2，Pt 完全一致。

做法：一次只改一个输入，只打印**第 1 列（速训练）**那 7 个数，看谁能让它涨上去。
（只写 thisTurn.json，不碰游戏、不改 runtime/state.json）

用法：python tools/probe_gain_gap.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.umaai import UmaAi

ROOT = Path(r"F:\UmaAuto")
STATE = ROOT / "runtime" / "state.json"
RE_ROW = re.compile(r"^(速|耐|力|根|智|pt):")


def speed_column(panel) -> list[str]:
    out = []
    for line in panel.plain.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and RE_ROW.match(cells[0]):
            out.append(cells[0])
    return out


def set_bond(probe: dict, card: int, value: int) -> None:
    for person in probe.get("persons", []):
        if int(person.get("cardID") or 0) == card:
            person["friendship"] = value


def main() -> int:
    base = json.loads(STATE.read_text(encoding="utf-8"))
    all_cards = (301874, 301884, 301734, 301784, 301614, 301574)
    cases = [
        ("A 原样", lambda p: None),
        ("B 大鸣(301784)羁绊 87→100", lambda p: set_bond(p, 301784, 100)),
        ("C 六张卡全 100", lambda p: [set_bond(p, c, 100) for c in all_cards]),
        ("D 神鹰+大鸣都 100", lambda p: [set_bond(p, c, 100) for c in (301614, 301784)]),
        ("E 干劲 5→4", lambda p: p.__setitem__("motivation", 4)),
        ("F isQieZhe=True（练习上手/切者）", lambda p: p.__setitem__("isQieZhe", True)),
        ("G isAiJiao=True（爱娇）", lambda p: p.__setitem__("isAiJiao", True)),
        ("H cardRecord=4（当突破数用）",
         lambda p: [person.__setitem__("cardRecord", 4) for person in p.get("persons", [])]),
        ("I 全卡 isHint=True", lambda p: [person.__setitem__("isHint", True)
                                          for person in p.get("persons", [])]),
        ("J 体力 100→88", lambda p: p.__setitem__("vital", 88)),
    ]
    ai = UmaAi(timeout=45.0)
    try:
        for label, patch in cases:
            probe = json.loads(json.dumps(base))
            patch(probe)
            panel = ai.analyze(probe)
            col = speed_column(panel)
            print(f"--- {label}")
            print("    " + "  ".join(col) if col else "    (没解析到表)")
            sys.stdout.flush()
    finally:
        ai.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
