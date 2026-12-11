"""探针：UmaAi 面板那张「每个训练能给多少属性」的表，到底被哪些输入影响。

背景（2026-12-11 夜）：训练页选中的那格会显示两行加成，MaaUma 的
`core/lightweight_gain_reader.py` 明确按 **两行相加** 取值（`gain_rows_total`），
也就是「基础 + 加成」。实测速格两行是：

    上面一行（彩色小圈）：速+14 耐+4 力+7 根+4 智+8  Pt+26
    下面一行（大号橙字）：速+33           力+9            Pt+36
    → 真值合计：速47 耐4 力16 根4 智8 Pt62

而 UmaAi 面板的速列是「速33+7 耐0+0 力9+3 根0+0 智0+3 pt36+6」，
合计 40/0/12/0/3/42 —— 明显偏低。这个探针一次改一个输入，看哪一项能让它靠近真值。

用法：python tools/probe_gain_inputs.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.umaai import UmaAi

ROOT = Path(r"F:\UmaAuto")
STATE = ROOT / "runtime" / "state.json"
RE_GAIN = re.compile(r"^\|\s*(速|耐|力|根|智):|^\|\s*pt:|^\|\s*体:")


def gain_table(panel) -> list[str]:
    return [ln.strip() for ln in panel.plain.splitlines() if RE_GAIN.match(ln.strip())]


def run_case(base: dict, label: str, patch) -> None:
    probe = json.loads(json.dumps(base))
    patch(probe)
    ai = UmaAi(timeout=45.0)
    try:
        panel = ai.analyze(probe)
    finally:
        ai.stop()
    print(f"--- {label}")
    for ln in gain_table(panel):
        print("   ", ln)
    if not panel.ok:
        print("    (面板不完整)")
    sys.stdout.flush()


def set_bond(probe: dict, card_chara: int, value: int) -> None:
    for person in probe.get("persons", []):
        if int(person.get("cardID") or 0) == card_chara:
            person["friendship"] = value


def main() -> int:
    base = json.loads(STATE.read_text(encoding="utf-8"))
    cases = [
        ("A 原样（现状态）", lambda p: None),
        ("B 神鹰羁绊补成 100", lambda p: set_bond(p, 301614, 100)),
        ("C 种马蓝因子改成 [1,3,0,0,2]（手填清单：速1/力3/智2）",
         lambda p: p.__setitem__("zhongMaBlueCount", [1, 3, 0, 0, 2])),
        ("D 所有卡羁绊拉满 100", lambda p: [set_bond(p, c, 100) for c in
                                            (301874, 301884, 301734, 301784, 301614, 301574)]),
        ("E 所有人 isHint=True", lambda p: [person.__setitem__("isHint", True)
                                            for person in p.get("persons", [])]),
        ("F cardRecord 全 50（试当卡等级用）",
         lambda p: [person.__setitem__("cardRecord", 50) for person in p.get("persons", [])]),
    ]
    for label, patch in cases:
        run_case(base, label, patch)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
