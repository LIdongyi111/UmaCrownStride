"""友人外出：主界面「外出」→ 选友人（凉花）→ 確定 → 事件/剧情 → 回主界面。

流程抄 MaaUma-Base 0.4.25（GNU GPL v3）：
* `core/larc_outing_reader.py` —— 选人界面（标题「外出」/友人名/「事件進度」五支箭头/「取消」）
  和「外出确认」弹窗（左取消 / 右绿色確定）的判据，见 `app/core/outing.py`
* `core/auto_trainer/larc_friend_outing.py` —— 友人外出的收益表（1~5 阶段体力/根性），
  只用于决策，不影响这里的点按

和「休息」的区别（踩过的坑）：休息是「点一下 → 弹窗 → 绿色 OK」，**外出不是**——
它先开一个选人面板，要点友人那一行，再在「外出确认」里点绿色「確定」。

用法：
    python tools/do_outing.py            # 只走到选人界面并打印读到的内容（不点选人）
    python tools/do_outing.py --go       # 真的外出（会消耗一个回合）
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import events, fan_goal, friend, inherit, outing, stats, uaf
from app.core.adb import Adb, AdbConfig

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"
OUTING_BTN = (320, 1090)      # 主界面下方「外出」（橙色）
SETTLE = 2.0
FRIEND_NAMES = ("都留岐涼花", "都留岐凉花", "涼花", "凉花")


def shot(adb: Adb, name: str) -> Path:
    path = IMG / name
    adb.screenshot(path)
    return path


def read_chooser(adb: Adb, name: str = "outing_1_chooser.png") -> tuple[Path, dict]:
    path = IMG / name
    info: dict = {}
    for _ in range(4):
        adb.screenshot(path)
        info = outing.read_chooser(path, FRIEND_NAMES)
        if info.get("ok"):
            break
        time.sleep(1.0)
    return path, info


def settle(adb: Adb, before: int | None, name: str = "outing_9_after.png") -> tuple[bool, int | None]:
    """等外出的事件/剧情走完：轮询最多 60 秒，遇到事件选第一个、遇到绿色按钮就点。"""
    path = IMG / name
    for i in range(20):
        time.sleep(2.0)
        adb.screenshot(path)
        rem = stats.remaining_turns(path)
        if before is not None and rem is not None and (rem < before or (before == 1 and rem > before)):
            return True, rem
        if (uaf.at_home(path) or uaf.race_day(path) or uaf.festival_stage(path)
                or uaf.career_end_confirm(path) or uaf.consultable_popup(path) or inherit.is_scene(path)):
            return True, rem
        if fan_goal.warning(path)["present"]:
            fan_goal.dismiss(adb, path)
            continue
        info = events.parse_event(path)
        if info.get("is_event"):
            opts = info.get("options") or []
            if opts:
                x, y = opts[0]["center"]
                print(f"[outing] 事件 {info.get('title')!r} → 选第一个 @({x},{y})")
                adb.tap(x, y, settle=2.0)
            else:
                print("[outing] 无选项剧情 → 点继续箭头")
                adb.tap(655, 1215, settle=1.6)
            continue
        btn = uaf.find_green_button(path)
        if btn is not None:
            print(f"[outing] 点绿色按钮 {btn}")
            adb.tap(*btn, settle=2.0)
            continue
        print(f"[outing] …第 {i + 1} 次等待：剩餘={rem}")
    return False, None


def run(adb: Adb, go: bool = True) -> int:
    """跑一次友人外出。返回 0=成功（或 dry-run 正常）、1=停手。"""
    home = shot(adb, "outing_0_home.png")
    before = stats.remaining_turns(home)
    if not uaf.at_home(home):
        print(f"[outing] 不在主界面（at_home={uaf.at_home(home)}），不点")
        return 1
    print(f"[outing] 主界面：剩餘 {before}；外出按钮橙色判定={outing.looks_like_main_menu(home)}")

    adb.tap(*OUTING_BTN, settle=SETTLE)
    path, info = read_chooser(adb)
    if not info.get("ok"):
        # **早期的「外出」不是选人面板**：点下去直接弹「外出確認」——
        # 「確定要外出嗎？⚠ 將消耗回合數」+ 取消/OK（实测 2026-12-14 回合 4 新手級，绿 OK 在 (514,839)）。
        # 这一形态没有友人可选（还没解锁），点 OK 就是普通外出，照样消耗 1 回合、回体力。
        p_simple = shot(adb, "outing_1_simple_confirm.png")
        g = uaf.find_green_button(p_simple)
        if g is not None and 700 <= g[1] <= 1000:
            print(f"[outing] 「外出確認」弹窗（未解锁选人面板的形态）→ 点 OK {g}")
            if not go:
                print("    （--go 才真的点）")
                adb.tap(203, 839, settle=1.5)   # 取消，别把弹窗留在屏幕上
                return 0
            adb.tap(*g, settle=SETTLE)
            ok, rem = settle(adb, before)
            if not ok:
                print("[outing] 60 秒内没等到回合推进/回主界面，停手")
                return 1
            print(f"[outing] 完成（普通外出）：剩餘 {before} → {rem}")
            # ⚠️ **这一形态不是「友人外出」**（用户 2026-12-14 指出：友人还没出行，别把它记进
            # lianghua_outgoingUsed，那个字段对应 UmaAi 的「友人出行已走N段」）。普通外出只消耗回合。
            print("[outing] 普通外出（未解锁友人出行）→ 不动 lianghua_outgoingUsed")
            return 0
        print(f"[outing] 没认出选人界面（{info.get('reason')}）→ 尝试退回去")
        # 不管什么形态，先按「外出確認」弹窗的取消按钮关掉（(203,839)），别把弹窗留在屏幕上
        adb.tap(203, 839, settle=1.5)
        return 1
    print(f"[outing] 选人界面：友人={info['friend']}  事件進度={info['completed']}/5  "
          f"select={info['select']}  cancel={info['cancel']}")
    for row in info.get("arrow_detail", []):
        print(f"   箭头 x={row['x']} 蓝={row['blue']} 灰={row['gray']}")

    # **「已走N段」以游戏面板为准**（2026-12-13 用户反馈：游戏显示 4 段、UmaAi 只显示 3 段）。
    # UmaAi 那行文字用的是 `lianghua_outgoingUsed`，而这个数以前只有我们自己每次外出 +1 在维护，
    # 一旦有一次不是我们点的（手动玩/事件带出去），账本就会永远落后 1。
    # 选人面板的「事件進度」箭头刚好就是这个段数 → 每次打开面板都对齐一次。
    progress = int(info.get("completed") or 0)
    try:
        st = json.loads(STATE.read_text(encoding="utf-8"))
        old_used = int(st.get("lianghua_outgoingUsed") or 0)
        if progress and old_used != progress:
            st["lianghua_outgoingUsed"] = progress
            STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[outing] 已走段数与游戏面板同步：{old_used} → {progress}")
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] 读取/同步已走段数失败：{exc}")

    if not go:
        print("    （--go 才真的选人 + 確定）")
        return 0
    if info.get("completed") == 5:
        print("[outing] 友人事件进度已满 5/5，这次不外出")
        if info.get("cancel"):
            adb.tap(*info["cancel"], settle=1.5)
        return 1

    adb.tap(*info["select"], settle=SETTLE)
    confirm_shot = shot(adb, "outing_2_select.png")
    conf = outing.read_confirm(confirm_shot)
    for _ in range(3):
        if conf.get("ok"):
            break
        time.sleep(1.0)
        confirm_shot = shot(adb, "outing_2_select.png")
        conf = outing.read_confirm(confirm_shot)
    if not conf.get("ok"):
        # 「不再顯示此視窗」被勾上之后，这个確認弹窗不会再出现——那就直接进事件流程，
        # 只有当「选人面板还在」时才认为是没点中、停手。
        still_chooser = outing.read_chooser(confirm_shot, FRIEND_NAMES).get("ok")
        if still_chooser:
            print(f"[outing] 点了选人但没反应（既没弹窗也没进事件，{conf.get('reason')}）→ 停手")
            if info.get("cancel"):
                adb.tap(*info["cancel"], settle=1.5)
            return 1
        print("[outing] 没有「外出確認」弹窗（不再顯示已勾选）→ 直接进事件流程")
    else:
        print(f"[outing] 外出確認：確定={conf['confirm']} 绿={conf.get('green_ratio')}"
              f"{'（视觉兜底）' if conf.get('basis') else ''}")
        adb.tap(*conf["confirm"], settle=2.5)

    ok, rem = settle(adb, before)
    if not ok:
        print("[outing] 60 秒内没等到回合推进/回主界面，停手")
        return 1
    print(f"[outing] 完成：剩餘 {before} → {rem}")

    # 记账：已外出次数 + 友人卡阶段（外出解锁 = 4）
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
        # 以刚才面板上的「事件進度」为基准 +1（而不是在可能已经落后的旧账本上 +1）
        state["lianghua_outgoingUsed"] = progress + 1 if progress else (
            int(state.get("lianghua_outgoingUsed") or 0) + 1)
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        cur = friend.load()
        if cur.get("stage") != friend.STAGE_AFTER_UNLOCK:
            friend.save({**cur, "stage": friend.STAGE_AFTER_UNLOCK})
            friend.apply_to_state()
        print(f"[outing] 已外出次数 → {state['lianghua_outgoingUsed']}")
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] 外出记账失败：{exc}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="真的外出（消耗一个回合）")
    args = ap.parse_args(argv)
    return run(Adb(AdbConfig()), go=args.go)


if __name__ == "__main__":
    raise SystemExit(main())
