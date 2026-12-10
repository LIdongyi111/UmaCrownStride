"""执行一个回合的第一步：把 UmaAi 的推荐落成「选中那个训练格」。

安全设计：**默认只选中格子，不点「確定」**（训练一旦开始就消耗回合，不可逆）。
     python tools/execute_turn.py              # 只选中，然后截图给你看
     python tools/execute_turn.py --confirm    # 选中 + 点確定（真训练，慎用）

推荐 → 格子：UmaAi 的 `mc.action` 是 速/耐/力/根/智/休息/外出/比赛。
  · 前五个 → 对应格子的中心 x（uaf.TILE_CENTERS），y=1085，点一下就是「选中」
  · 休息/外出/比赛 → 不在训练界面点，直接报「本回合该休息/外出」，不执行
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import consult, stats, uaf, vision
from app.core.adb import Adb, AdbConfig
from app.core.umaai import UmaAi

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"
TILE_TAP_Y = 1085
SETTLE = 1.8
CONFIRM_Y = 1200  # 「確定」角标在选中格正下方，x 跟着选中的格子走

ACTION_TO_TILE = {"速": 0, "耐": 1, "力": 2, "根": 3, "智": 4}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--turn", type=int, help="覆盖回合数（0 基）")
    ap.add_argument("--confirm", action="store_true", help="选中后真的点「確定」（会消耗回合）")
    args = ap.parse_args(argv)

    state = json.loads(STATE.read_text(encoding="utf-8"))
    if args.turn is not None:
        state["turn"] = args.turn
    adb = Adb(AdbConfig())

    shot = IMG / "exec_before.png"
    adb.screenshot(shot)
    ev = uaf.training_screen_evidence(shot)
    if not ev["is_training"]:
        print(f"不在训练界面，什么都不做：{ev}")
        return 1

    # 用当前状态问 UmaAi
    ai = UmaAi()
    try:
        state["uaf_xiangtanRemain"] = consult.remaining()
        v = stats.vital(shot)
        if v["ok"]:
            state["vital"] = int(round(v["value"] * int(state.get("maxVital") or 100) / 100))
        panel = ai.analyze(state)
    finally:
        ai.stop()

    if not panel.ok or panel.mc is None:
        print(f"UmaAi 没给建议（ok={panel.ok}），不点")
        return 1

    action = panel.mc.action
    print(f"UmaAi 推荐：{action}" + (f"（相谈 {panel.mc.consult}）" if panel.mc.consult not in (None, "无") else "")
          + f" · 评分 {panel.score}")
    if action not in ACTION_TO_TILE:
        print(f"推荐是「{action}」，不是五种训练之一 → 本回合不该在训练界面点，停手")
        return 0

    idx = ACTION_TO_TILE[action]
    x = uaf.TILE_CENTERS[idx]
    before = uaf.read_selected_color(shot)
    adb.tap(x, TILE_TAP_Y, settle=SETTLE)
    after_shot = IMG / "exec_after.png"
    adb.screenshot(after_shot)
    after = uaf.read_selected_color(after_shot)
    print(f"已点第 {idx + 1} 格（{uaf.TILE_NAME[idx]}，x={x}）：横幅颜色 {before} → {after}")
    print("提示：这一步只是「选中」，游戏还在训练界面等你/我点確定。")

    if args.confirm:
        adb.tap(x, CONFIRM_Y, settle=2.0)
        # ⚠️ 必须验证「训练真的开始了」：之前只打印一句话就返回 0，
        # 实际点空了也报成功（白跑 4 回合，属性和剩餘都没动）。
        ok = False
        for _ in range(4):
            p2 = IMG / "exec_verify.png"
            adb.screenshot(p2)
            still_training = uaf.training_screen_evidence(p2)["is_training"]
            if not still_training:
                ok = True
                break
            time.sleep(1.5)
        if not ok:
            print("[fail] 点了「確定」但一直停在训练界面——这一下没生效，回合没消耗")
            return 2
        print("已点「確定」并确认离开训练界面：训练已开始，回合已消耗")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
