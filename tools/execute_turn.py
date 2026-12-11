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

from app.core import consult, glyphs, stats, uaf, vision
from app.core.adb import Adb, AdbConfig
from app.core.umaai import UmaAi

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"
TILE_TAP_Y = 1085
BACK_BTN = (85, 1225)      # 训练界面左下「返回」
REST_BTN = (110, 1030)     # 主界面左边「休息」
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
    # 每回合顺手存一张「剩餘 N」样本（文件名带回合号），攒够做字形模板
    saved = glyphs.capture_remaining(shot, state.get("turn"))
    print(f"[glyph] 存了「剩餘」样本：{saved.name}")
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
    if action == "休息":
        # 休息在主界面点：先退出训练界面（返回），再点「休息」，然后处理确认弹窗
        print("推荐「休息」→ 退回主界面点休息")
        adb.tap(*BACK_BTN, settle=1.6)
        adb.tap(*REST_BTN, settle=1.8)
        p_rest = IMG / "rest_after.png"
        adb.screenshot(p_rest)
        btn = uaf.find_green_button(p_rest)
        if btn is None:
            print("[fail] 点了休息但没看到绿色确认按钮，停手（可能弹了说明/事件）")
            return 3
        adb.tap(*btn, settle=2.5)
        print(f"已点休息确认 {btn}")
        return 0
    if action not in ACTION_TO_TILE:
        print(f"推荐是「{action}」，暂不支持（外出/比赛还没接）→ 停手")
        return 3

    idx = ACTION_TO_TILE[action]
    x = uaf.TILE_CENTERS[idx]
    # 关键发现：**点已经选中的那格 = 直接开始训练**（会马上消耗回合），不会给你再点「確定」的机会。
    # 所以先看「確定」缎带现在在谁下面：已经是目标格就直接点缎带；不是才先点格子再点缎带。
    ribbon = uaf.find_confirm(shot)
    if ribbon is None:
        print("[fail] 屏幕上没有「確定」缎带（可能没选中任何训练），不瞎点")
        return 2
    if abs(ribbon[0] - x) > 30:
        print(f"当前选中的是别的格（缎带在 x={ribbon[0]}），先点第 {idx + 1} 格选中")
        adb.tap(x, 1075, settle=1.8)
        after_shot = IMG / "exec_after.png"
        adb.screenshot(after_shot)
        ribbon = uaf.find_confirm(after_shot)
        if ribbon is None or abs(ribbon[0] - x) > 30:
            print(f"[fail] 点完第 {idx + 1} 格仍找不到它的「確定」缎带：{ribbon}")
            return 2
    else:
        print(f"第 {idx + 1} 格已经是选中状态（缎带就在它下面）")
        after_shot = shot
    print(f"「確定」缎带在 {ribbon}（认出来的，不是写死的）")

    if args.confirm:
        adb.tap(*ribbon, settle=2.0)
        ok = False
        for _ in range(4):
            p2 = IMG / "exec_verify.png"
            adb.screenshot(p2)
            if not uaf.training_screen_evidence(p2)["is_training"]:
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
