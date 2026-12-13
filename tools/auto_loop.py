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

from app.core import events, fan_goal, friend, stats, uaf, vision
from app.core.adb import Adb, AdbConfig

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"
TRAIN_BTN = (360, 1002)
SETTLE = 2.0


def run(cmd: list[str]) -> int:
    return subprocess.run(cmd, cwd=str(ROOT), check=False).returncode


def persist_next_turn(turn: int, fallback: dict, state_file: Path | None = None) -> dict:
    """把「下一回合」写进 state.json，**并保留磁盘上已有的一切**。

    ⚠️ 实测坑（2026-12-13）：原来直接写内存里那份（启动时的快照），会把 read_placement
    每回合刚写进去的站位/颜色/15 级等级/激化/技能Pt 整份覆盖掉——实测把刚读到的
    skillPt 875 写回成 847、五维写回几小时前的值，害得后续按 state 读数的工具全拿错数。
    execute_turn 本身不写 state（它只写 gains.json），所以这里必须先读盘、只改 turn。
    """
    path = state_file or STATE
    try:
        latest = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 —— 读不到就退回内存这份，至少回合不丢
        print(f"[warn] 读不到 state.json（{exc}），用内存里这份写回")
        latest = dict(fallback)
    latest["turn"] = turn
    path.write_text(json.dumps(latest, ensure_ascii=False, indent=2), encoding="utf-8")
    return latest


def shot(adb: Adb, name: str) -> Path:
    p = IMG / name
    adb.screenshot(p)
    return p


def ensure_training(adb: Adb) -> bool:
    p = shot(adb, "loop_screen.png")
    ev = uaf.training_screen_evidence(p)
    if ev["is_training"]:
        return True
    # 主界面判定统一走 `uaf.at_home`（类別面板分 ≥0.70 且不是训练界面）。
    # 以前这里用 tile_row<0.25 / class_panel>=0.88 硬编码，2026-12-11 夜实测 tile_row 已经反了
    # （主界面 0.309 / 训练界面 0.295），那套判据会把主界面当训练界面 → 在主界面上点训练格坐标。
    is_home = uaf.at_home(p) and ev["stats"]
    if not is_home:
        # 训练结算/事件对话框弹出来的那几秒既不是训练页也不是主界面 → 先等一会儿，别急着退出
        for _ in range(10):
            time.sleep(2.0)
            p = shot(adb, "loop_screen.png")
            ev = uaf.training_screen_evidence(p)
            if ev["is_training"]:
                return True
            if uaf.at_home(p) and ev["stats"]:
                is_home = True
                break
            # 「目標粉絲數不足」提醒弹窗会盖在主界面/训练页上，等它自己消失是等不到的
            if fan_goal.warning(p)["present"]:
                fan_goal.dismiss(adb, p)
                continue
        if not is_home:
            print(f"[stop] 等了 20s 仍既不是训练界面也不是主界面：{ev}")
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

    **2026-12-11 夜修的两个坑（都真实踩过）**：
    1. 主界面那个「提示」气泡（如「請針對這方面加强訓練吧。」）会被 `events.parse_event`
       误认成事件，选项还被认成属性行的「速度」→ 于是往属性行上点了一下（无害但没意义）。
    2. 更糟的是「一直没等到事件」时旧代码**也会**走「无选项剧情」分支，往 (655,1215)
       连点 6 次——那个坐标在主界面上就是右下角 ☰ 選單，直接把 選單 弹窗点开。
    现在：只有「既不是主界面、也不是训练界面」的对话框才算事件；没等到事件就什么都不做。
    """
    def dialog_of(p: Path) -> dict:
        """把「对话框」和「主界面/训练界面」分开，返回 parse_event 的结果（不是对话框就清空）。"""
        info = events.parse_event(p)
        if not info.get("is_event"):
            return {}
        if uaf.at_home(p) or uaf.training_screen_evidence(p)["is_training"]:
            return {}   # 主界面「提示」气泡 / 训练界面都被 parse_event 误认过
        return info

    info: dict = {}
    for _ in range(8):
        time.sleep(2.0)
        p = shot(adb, "loop_after.png")
        info = dialog_of(p)
        if info:
            break
    if not info:
        print("[event] 没有事件对话框（主界面/训练界面都不点），跳过事件处理")
        return
    opts = info.get("options") or []
    if not opts:
        # **没有选项的剧情事件**（左上角会出现支援卡/育成马娘图标）。
        # MaaUma 的做法（advance/handlers/dialogue_and_events.py）：认右下角那个「白+橙」的继续箭头，
        # 位置 (655,1215)，点它翻页。剧情可能好几页，所以点几次直到框消失。
        print(f"[event] 无选项剧情事件 {info.get('title')!r} → 点继续箭头翻页")
        for _ in range(6):
            adb.tap(655, 1215, settle=1.6)
            p2 = shot(adb, "loop_after.png")
            if not dialog_of(p2):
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
        # 「目標粉絲數不足」提醒弹窗会盖在当前界面上：照 MaaUma 的做法点「取消」，
        # 它只是自动提醒（不是真要去比赛），不取消的话主循环会卡在「既不是训练页也不是主界面」。
        if fan_goal.warning(probe)["present"]:
            fan_goal.dismiss(adb, probe)
            time.sleep(1.0)
            probe = shot(adb, "loop_turn.png")
        # 粉丝缺口（主界面目标卡）：目标是 5000 名粉絲，还差 N 人
        gap = fan_goal.read_goal(probe)
        if gap["ok"]:
            print(f"[fan] 目标 {gap['target']} 名粉絲 · 還差 {gap['remaining']} 人")
        else:
            print(f"[fan] 粉丝缺口没读到：{gap.get('lines')}")
        rem = stats.remaining_turns(probe)
        uaf_left = stats.uaf_remaining(probe)
        prev = int(state.get("turn", 0))
        # **先用上一回合当先验**去挑 UAF 的候选回合：出道战后「剩餘 N」的含义变了（变成距下一场
        # 目标赛事），用它当先验会把候选挑到上一个 UAF 周期（实测 剩餘5/UAF10 被算成 13 而不是 25）。
        uaf_turn = stats.turn_from_uaf(uaf_left, prev)
        hint_turn = stats.turn_from_remaining(rem)      # 只在出道前有效，出道后仅当交叉校验
        if uaf_turn is not None and hint_turn is not None and abs(uaf_turn - hint_turn) > 3:
            print(f"[warn] 「剩餘 {rem}」推出来是 {hint_turn}，和 UAF 推的 {uaf_turn} 差太多 —— "
                  f"出道战后剩餘的含义变了，以 UAF 为准")
        turn = uaf_turn if uaf_turn is not None else (
            hint_turn if hint_turn is not None else prev)
        # 读数会偶尔错（实例：U.A.F.剩餘 11 被读成 1 → 一下跳 11 回合）。
        # 回合只能往前走 1~2，跳太多就当读错了，按上一回合 +1 处理。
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
        persist_next_turn(turn + 1, state)
        print(f"[ok] 回合 {turn} 完成 → 下一回合记 {turn + 1}")
        time.sleep(1.5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
