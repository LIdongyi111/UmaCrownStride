"""探针：UmaAi 的「友人卡」那行文字到底由哪个字段决定。

背景：`persons[i].friendOrGroupCardStage` 填 4（After unlocking outgoing）之后，
面板仍然打印「友人卡未点击」。所以要么这行不看这个字段，要么 4 对应的文案就是这句。
做法：把 stage 依次改成 0/1/2/3/4/5，每次问一遍 UmaAi，把面板里含「友人卡」的行打出来。
（只写 thisTurn.json，不碰游戏、不改 runtime/state.json）

用法：python tools/probe_friend_stage.py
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
FRIEND_CARD = 301884  # 都留岐凉花，persons 里 cardID = 30188*10+4
RE_FRIEND = re.compile(r"友人|涼花|凉花|外出|friend", re.IGNORECASE)


def friend_lines(panel) -> list[str]:
    return [ln for ln in panel.plain.splitlines() if RE_FRIEND.search(ln)]


def main() -> int:
    state = json.loads(STATE.read_text(encoding="utf-8"))
    ai = UmaAi()
    try:
        for stage in (0, 1, 2, 3, 4, 5):
            probe = json.loads(json.dumps(state))
            for person in probe.get("persons", []):
                if int(person.get("cardID") or 0) == FRIEND_CARD:
                    person["friendOrGroupCardStage"] = stage
            probe["uaf_xiangtanRemain"] = 1
            panel = ai.analyze(probe)
            print(f"stage={stage}: ok={panel.ok} 推荐={panel.mc.action if panel.mc else '?'}")
            for ln in friend_lines(panel):
                print("    |", ln)
            if not panel.ok:
                print("    (面板不完整，看 runtime/umaai.log)")
    finally:
        ai.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
