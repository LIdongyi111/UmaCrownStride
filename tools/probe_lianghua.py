"""探针：UmaAi 的「友人卡」那行文字由哪个字段决定（收窄到安全取值）。

已确认的事实：
1. `persons[i].friendOrGroupCardStage` 试过 0~5，那行文字**一个字都不变**
   （`tools/probe_friend_stage.py`），所以这行不看这个字段。
2. 改顶层 `lianghua_outgoingStage` 时 UmaAi 会 **断言崩溃**：
   `Assertion failed: lianghua_stage <= 2, file ... NNInput.cpp, line 512`
   → 说明 UmaAi 神经网络只接受 **0/1/2** 三档，绝不能塞 3/4/5（会直接崩进程）。

所以这个探针只试 0/1/2，并且**每次新建一个 UmaAi 实例 + 短超时**，崩了就跳过继续。

用法：python tools/probe_lianghua.py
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
RE_LINE = re.compile(r"友人|外出|凉花|涼花")


def lines_of(panel) -> list[str]:
    return [ln for ln in panel.plain.splitlines() if RE_LINE.search(ln)]


def run_case(base: dict, case: dict) -> None:
    probe = json.loads(json.dumps(base))
    probe.update(case)
    ai = UmaAi(timeout=40.0)
    try:
        panel = ai.analyze(probe)
    finally:
        ai.stop()
    print(f"{case}: ok={panel.ok} 推荐={panel.mc.action if panel.mc else '?'}")
    for ln in lines_of(panel):
        print("    |", ln)
    if not panel.ok:
        print("    (面板不完整——UmaAi 可能崩了，看 runtime/umaai.log 的 Assertion)")
    sys.stdout.flush()


def main() -> int:
    base = json.loads(STATE.read_text(encoding="utf-8"))
    cases = [
        {"lianghua_outgoingStage": 0},
        {"lianghua_outgoingStage": 1},
        {"lianghua_outgoingStage": 2},
        {"lianghua_outgoingStage": 2, "lianghua_personId": 1},
        {"lianghua_outgoingStage": 2, "lianghua_type": 2},
    ]
    for case in cases:
        run_case(base, case)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
