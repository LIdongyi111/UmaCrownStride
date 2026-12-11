"""主循环：把已有工具串起来跑一回合（默认只跑 1 回合，用 --max 放开）。

一回合的动作：
  1. 保证在训练界面（在主界面就点「訓練」进去；判定不过就**停手**，不乱点）
  2. read_placement：遍历 5 格读站位/颜色/羁绊/hint（只选中，不点確定）
  3. execute_turn --confirm：问 UmaAi → 点推荐的那格 → 点「確定」
  4. 训练后会刷新界面；若弹出事件，按用户定的**默认选第一个选项**
  5. state.turn += 1
任何一步不符合预期就停手并打印原因（宁可停，不可乱点）。

用法：
    python tools/auto_loop.py --max 1          # 跑一回合看看
    python tools/auto_loop.py --max 30         # 连跑
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import events, friend, stats, uaf, vision
from app.core.adb import Adb, AdbConfig

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"
TRAIN_BTN = (360, 1002)
SETTLE = 2.0


def run(cmd: list[str]) -> int:
    return subprocess.run(cmd, cwd=str(ROOT), check=False).returncode


def shot(adb: Adb, name: str) -> Path:
    p = IMG / name
    adb.screenshot(p)
    return p


def ensure_training(adb: Adb) -> bool:
    p = shot(adb, "loop_screen.png")
    ev = uaf.training_screen_evidence(p)
    if ev["is_training"]:
        return True
    # home 判定别用 vision.classify（它靠 vital_bar 那个脆模板，主界面常掉到 0.67 → unknown）。
    # 主界面的硬证据：类別面板模板分高 + 5 个属性数字读得全，且不是训练界面。
    sc = vision.scores(vision.load(p))
    # 主界面判定：训练格那一排模板分（tile_row）在主界面只有 0.18~0.20，训练页 0.30~0.58；
    # 再留一个 class_panel 高位兜底（主界面 0.83~0.91）
    is_home = ev["stats"] and (sc["tile_row"] < 0.25 or sc["class_panel"] >= 0.88)
    if not is_home:
        # 训练结算/事件对话框弹出来的那几秒既不是训练页也不是主界面 → 先等一会儿，别急着退出
        for _ in range(10):
            time.sleep(2.0)
            p = shot(adb, "loop_screen.png")
            ev = uaf.training_screen_evidence(p)
            if ev["is_training"]:
                return True
            sc = vision.scores(vision.load(p))
            if ev["stats"] and (sc["tile_row"] < 0.25 or sc["class_panel"] >= 0.88):
                break
        else:
            print(f"[stop] 等了 20s 仍既不是训练界面也不是主界面：{ev} class_panel={sc['class_panel']}")
            return False
    adb.tap(*TRAIN_BTN, settle=SETTLE)
    # 切场景有动画，一次没认出来不算失败：最多再等 3 次（每次 1.5s）
    for attempt in range(3):
        ev = uaf.training_screen_evidence(shot(adb, "loop_screen.png"))
        if ev["is_training"]:
            return True
        print(f"[wait] 点「訓練」后第 {attempt + 1} 次仍不是训练界面，再等 1.5s… {ev}")
        time.sleep(1.5)
    return False


def handle_event(adb: Adb) -> None:
    """训练后可能弹事件；用户定的策略：默认选第一个选项。

    注意：事件对话框是训练结算之后才弹出来的，固定等 2.5s 常常抓不到（踩过），
    所以这里轮询最多 20 秒找事件。
    """
    info = {}
    for _ in range(8):
        time.sleep(2.0)
        p = shot(adb, "loop_after.png")
        info = events.parse_event(p)
        if info.get("is_event"):
            break
    opts = info.get("options") or []
    if not opts:
        # **没有选项的剧情事件**（左上角会出现支援卡/育成马娘图标）。
        # MaaUma 的做法（advance/handlers/dialogue_and_events.py）：认右下角那个「白+橙」的继续箭头，
        # 位置 (655,1215)，点它翻页。剧情可能好几页，所以点几次直到框消失。
        print(f"[event] 无选项剧情事件 {info.get('title')!r} → 点继续箭头翻页")
        for _ in range(6):
            adb.tap(655, 1215, settle=1.6)
            p2 = shot(adb, "loop_after.png")
            if not events.parse_event(p2).get("is_event"):
                print("[event] 剧情结束")
                return
        print("[event] 点了 6 次还在剧情里，停手")
        return
    x, y = opts[0]["center"]
    print(f"[event] {info.get('title')!r} → 默认选第一个：{opts[0].get('text')!r} @ ({x},{y})")
    adb.tap(x, y, settle=2.5)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=1, help="最多跑几回合（默认 1）")
    ap.add_argument("--turn", type=int, help="起始回合（不给就用 state 里的）")
    args = ap.parse_args(argv)

    py = sys.executable
    adb = Adb(AdbConfig())
    state = json.loads(STATE.read_text(encoding="utf-8"))
    if args.turn is not None:
        state["turn"] = args.turn

    for i in range(args.max):
        # 回合数用屏幕上的「剩餘 N」反推（字形库读得出来了），不再盲目 +1
        probe = shot(adb, "loop_turn.png")
        rem = stats.remaining_turns(probe)
        uaf_left = stats.uaf_remaining(probe)
        hint_turn = stats.turn_from_remaining(rem)      # 由「剩餘 N」推：turn = 11 − N（出道前才成立）
        uaf_turn = stats.turn_from_uaf(uaf_left, hint_turn)  # 由「U.A.F.剩餘」推：U.A.F. 在第 24 回合结束后来一次，之后每 12 回合
        if uaf_turn is not None and hint_turn is not None and uaf_turn != hint_turn:
            print(f"[warn] 两个数推出来的回合不一致：剩餘推 {hint_turn} / UAF 推 {uaf_turn}，以 UAF 为准")
        turn = uaf_turn if uaf_turn is not None else (
            hint_turn if hint_turn is not None else int(state["turn"]))
        # 读数会偶尔错（实例：U.A.F.剩餘 11 被读成 1 → 推出 turn 22，一下跳 11 回合）。
        # 回合只能往前走 1~2，跳太多就当读错了，按上一回合 +1 处理。
        prev = int(state.get("turn", turn))
        if abs(turn - prev) > 3:
            print(f"[warn] 推出来的回合 {turn} 和上一回合 {prev} 差太多，判为读数错，按 {prev + 1} 处理")
            turn = prev + 1
        if uaf_turn is None and hint_turn is None:
            print(f"[warn] 两个数都读不出来，沿用 state.turn={turn}")
        print(f"[counts] 剩餘 {rem} · U.A.F.剩餘 {uaf_left} → 回合 {turn}"
              + (f"（state 里原本 {state.get('turn')}，已校正）" if turn != state.get("turn") else ""))
        state["turn"] = turn
        # 主界面上「外出」有红小人 = 外出已解锁 → 友人卡阶段第 4 项
        if uaf.outing_available(probe):
            cur = friend.load()
            if cur.get("stage") != friend.STAGE_AFTER_UNLOCK:
                friend.save({**cur, "stage": friend.STAGE_AFTER_UNLOCK})
                friend.apply_to_state()
                print(f"[friend] 外出已解锁 → 友人卡阶段 4")
        if not ensure_training(adb):
            return 1
        print(f"\n===== 回合 {turn}（第 {i + 1}/{args.max} 次）=====")
        if run([py, "tools/read_placement.py"]) != 0:
            print("[stop] 站位采集失败（可能不在训练界面）")
            return 1
        rc = run([py, "tools/execute_turn.py", "--turn", str(turn), "--confirm"])
        if rc != 0:
            # 2/3 = 没真的执行（找不到缎带 / 推荐不是训练），别把回合数加歪
            print(f"[stop] 本回合没执行（rc={rc}），回合数不加")
            return 1
        handle_event(adb)
        state["turn"] = turn + 1
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[ok] 回合 {turn} 完成 → 下一回合记 {turn + 1}")
        time.sleep(1.5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
