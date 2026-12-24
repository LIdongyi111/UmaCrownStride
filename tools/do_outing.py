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

from app.core import events, fan_goal, friend, inherit, outing, screen, stats
from app.core import adb as adb_mod
from app.core.adb import Adb, AdbConfig
from app.scenarios import DEFAULT_SCENARIO, get_scenario

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"
OUTING_BTN = (320, 1090)      # 主界面下方「外出」（橙色）
SETTLE = 0.25
FRIEND_NAMES = ("都留岐涼花", "都留岐凉花", "涼花", "凉花")


def shot(adb: Adb, name: str) -> Path:
    path = IMG / name
    adb.screenshot(path)
    return path


def read_chooser(adb: Adb, name: str = "outing_1_chooser.png", friend_names: tuple[str, ...] = FRIEND_NAMES) -> tuple[Path, dict]:
    path = IMG / name
    info: dict = {}
    deadline = time.monotonic() + 3.2
    while True:
        adb.screenshot(path)
        info = outing.read_chooser(path, friend_names)
        if info.get("ok"):
            break
        if time.monotonic() >= deadline:
            break
        time.sleep(0.10)
    return path, info


def settle(adb: Adb, before: int | None, name: str = "outing_9_after.png", scenario=None) -> tuple[bool, int | None]:
    """等外出的事件/剧情走完：事件驱动高频轮询 + 上方安全空白区 (360,420) 防点穿快进。"""
    sc = scenario or get_scenario()
    path = IMG / name
    SAFE_FF = (360, 420)
    deadline = time.monotonic() + 60.0
    last_ff = 0.0
    anim_streak = 0
    left_home = False
    while time.monotonic() < deadline:
        time.sleep(0.20)
        adb.screenshot(path)
        rem = stats.remaining_turns(path)
        if before is not None and rem is not None and (rem < before or (before == 1 and rem > before)):
            return True, rem
        in_home = screen.at_home(path)
        if not in_home:
            left_home = True
        if (
            screen.race_day(path)
            or screen.career_end_confirm(path)
            or inherit.is_scene(path)
            or sc.settle_stop_reason(path) is not None
        ):
            return True, rem
        # 防止确认弹窗刚关闭露出 1 帧旧主界面就误判成功：必须先离开主界面再返回（或 rem 已减）
        if in_home and left_home:
            if before is None or rem is None or rem != before:
                return True, rem
            # 若已离开过主界面但回合数没变，再等 0.4s 确认是否刚切换回来
            if time.monotonic() - last_ff >= 1.5 and anim_streak >= 2:
                return True, rem
        if fan_goal.warning(path)["present"]:
            anim_streak = 0
            try:
                if STATE.is_file():
                    st_disk = json.loads(STATE.read_text(encoding="utf-8"))
                    st_disk["fan_shortage_pending"] = True
                    STATE.write_text(json.dumps(st_disk, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:  # noqa: BLE001
                pass
            fan_goal.dismiss(adb, path)
            continue
        info = events.parse_event(path)
        if info.get("is_event"):
            anim_streak = 0
            opts = info.get("options") or []
            if opts:
                from app.core.strategy_config import load_strategy_config

                ctx = {}
                try:
                    st = json.loads(STATE.read_text(encoding="utf-8"))
                    mx = st.get("maxVital") or 100
                    if isinstance(st.get("vital"), (int, float)) and mx:
                        ctx["vitality"] = round(float(st["vital"]) * 100.0 / float(mx), 1)
                        ctx["max_vitality"] = float(mx)
                    ctx["deck_card_ids"] = [str(c) for c in (st.get("cardId") or []) if c]
                except Exception:  # noqa: BLE001
                    pass
                d = events.decide_with_strategy(info, context=ctx, strategy=load_strategy_config())
                if d.get("action") == "pause":
                    print(f"[stop] 外出事件触发暂停策略：{d.get('reason')}")
                    return False, rem
                pick = int(d.get("pick") or 1)
                idx = max(0, min(len(opts) - 1, pick - 1))
                x, y = opts[idx]["center"]
                print(f"[outing] 事件 {info.get('title')!r} → 选第 {idx + 1} 项 [{d.get('source')}] @({x},{y})")
                adb.tap(x, y, settle=0.40)
            else:
                adb_mod.fast_tap(adb, *SAFE_FF)
                last_ff = time.monotonic()
            continue
        # 仅点击中间右侧确认弹窗绿色按钮，绝不误点左下角 SKIP/AUTO/设置按钮
        btn = screen.find_green_button(path)
        if btn is not None and 340 <= btn[0] <= 640 and 760 <= btn[1] <= 1040:
            anim_streak = 0
            print(f"[outing] 点确认弹窗绿色按钮 {btn}")
            adb.tap(*btn, settle=0.35)
            continue
        anim_streak += 1
        if anim_streak >= 2 and time.monotonic() - last_ff >= 0.55:
            adb_mod.fast_tap(adb, *SAFE_FF)
            last_ff = time.monotonic()
    return False, None


def probe_friend_progress(adb: Adb, scenario=None) -> dict:
    """在育成主界面验证一次友人状态：若友人已解锁，点开「外出」看一眼走了几段（0~5）同步状态后点取消退回（绝不消耗回合）。"""
    sc = scenario or get_scenario()
    f_cid = sc.friend.card_id or friend.FRIEND_CARD_ID
    f_names = sc.friend.names or FRIEND_NAMES
    used_key = sc.friend.used_state_key
    max_out = sc.friend.max_outings

    home = shot(adb, "outing_probe_home.png")
    if not screen.at_home(home) or screen.race_day(home) or screen.career_end_confirm(home):
        return {"checked": False, "reason": "not_normal_home"}

    state = {}
    if STATE.exists():
        try:
            state = json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            state = {}
    has_friend = friend.get_person_index(state, friend_card_id=f_cid) is not None
    if not has_friend:
        return {"checked": False, "reason": "no_friend_card"}

    cur_stage = int(friend.load().get("stage") or friend.STAGE_NO_CARD)
    unlocked = screen.outing_available(home) or cur_stage >= friend.STAGE_AFTER_UNLOCK
    if not unlocked:
        print(f"[friend-probe] 友人尚未解锁外出（stage={cur_stage}），不点外出")
        return {"checked": False, "unlocked": False, "stage": cur_stage}

    print(f"[friend-probe] 检测到友人外出已解锁（stage={cur_stage}），点开「外出」查看已走段数…")
    adb.tap(*OUTING_BTN, settle=SETTLE)
    _, info = read_chooser(adb, name="outing_probe_chooser.png", friend_names=f_names)

    result: dict = {"checked": True, "unlocked": False, "completed": None}
    if info.get("ok"):
        raw_completed = info.get("completed")
        friend.mark_outing_unlocked()
        if raw_completed is not None:
            completed = max(0, min(max_out, int(raw_completed)))
            if STATE.exists():
                try:
                    st = json.loads(STATE.read_text(encoding="utf-8"))
                    st[used_key] = completed
                    friend.apply_to_dict(st, friend_card_id=f_cid)
                    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
                except Exception:  # noqa: BLE001
                    pass
            print(f"[friend-probe] 友人外出已解锁 → 实测已走 {completed}/{max_out} 段，已同步 {used_key}={completed} & 阶段 4")
            result.update(unlocked=True, completed=completed, stage=friend.STAGE_AFTER_UNLOCK)
        else:
            # 箭头没读清时保留现有进度，绝不把已走段数覆写归零
            print(f"[friend-probe] 友人外出已解锁，但进度箭头未读清（completed=None）→ 保持原 {used_key} 不清零")
            result.update(unlocked=True, completed=None, stage=friend.STAGE_AFTER_UNLOCK)
        cancel_pt = info.get("cancel") or (360, 1140)
    else:
        print(f"[friend-probe] 未看到友人选人面板（{info.get('reason', 'ordinary_outing')}），点取消安全退回主界面")
        cancel_pt = (203, 839)

    for _ in range(3):
        adb.tap(*cancel_pt, settle=0.45)
        chk = shot(adb, "outing_probe_back.png")
        if screen.at_home(chk):
            break
    return result


def run(adb: Adb, go: bool = True, scenario=None) -> int:
    """跑一次友人外出。返回 0=成功（或 dry-run 正常）、1=停手。"""
    sc = scenario or get_scenario()
    f_names = sc.friend.names or FRIEND_NAMES
    used_key = sc.friend.used_state_key
    max_out = sc.friend.max_outings

    home = shot(adb, "outing_0_home.png")
    before = stats.remaining_turns(home)
    if not screen.at_home(home):
        print(f"[outing] 不在主界面（at_home={screen.at_home(home)}），不点")
        return 1
    print(f"[outing] 主界面：剩餘 {before}；外出按钮橙色判定={outing.looks_like_main_menu(home)}")

    adb.tap(*OUTING_BTN, settle=SETTLE)
    path, info = read_chooser(adb, friend_names=f_names)
    if not info.get("ok"):
        p_simple = shot(adb, "outing_1_simple_confirm.png")
        g = screen.find_green_button(p_simple)
        if g is not None and 340 <= g[0] <= 640 and 740 <= g[1] <= 980:
            # 遵守「友人阶段只增不减」铁律，不降级阶段，正常完成普通外出确认
            print(f"[outing] 「外出確認」弹窗（普通外出）→ 点 OK {g}")
            if not go:
                print("    （--go 才真的点）")
                adb.tap(203, 839, settle=0.45)
                return 0
            time.sleep(0.20)
            adb.tap(*g, settle=0.45)
            ok, rem = settle(adb, before, scenario=sc)
            if not ok:
                print("[outing] 60 秒内没等到回合推进/回主界面，停手")
                return 1
            print(f"[outing] 完成（普通外出）：剩餘 {before} → {rem}")
            print(f"[outing] 普通外出（未解锁友人出行）→ 不动 {used_key}")
            return 0
        print(f"[outing] 没认出选人界面（{info.get('reason')}）→ 尝试退回去")
        adb.tap(203, 839, settle=1.5)
        return 1
    print(f"[outing] 选人界面：友人={info['friend']}  事件進度={info['completed']}/{max_out}  "
          f"select={info['select']}  cancel={info['cancel']}")
    for row in info.get("arrow_detail", []):
        print(f"   箭头 x={row['x']} 蓝={row['blue']} 灰={row['gray']}")

    raw_progress = info.get("completed")
    progress: int | None = max(0, min(max_out, int(raw_progress))) if raw_progress is not None else None
    old_used = 0
    try:
        st = json.loads(STATE.read_text(encoding="utf-8"))
        old_used = int(st.get(used_key) or 0)
        if progress is not None and old_used != progress:
            st[used_key] = progress
            STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[outing] 已走段数与游戏面板同步：{old_used} → {progress}")
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] 读取/同步已走段数失败：{exc}")

    if not go:
        print("    （--go 才真的选人 + 確定）")
        return 0
    effective_used = progress if progress is not None else old_used
    if effective_used >= max_out:
        print(f"[outing] 友人事件进度已满 {effective_used}/{max_out}，这次不外出")
        if info.get("cancel"):
            adb.tap(*info["cancel"], settle=1.5)
        return 1

    adb.tap(*info["select"], settle=0.22)
    confirm_shot = IMG / "outing_2_select.png"
    conf: dict = {}
    deadline_c = time.monotonic() + 2.5
    while True:
        adb.screenshot(confirm_shot)
        conf = outing.read_confirm(confirm_shot)
        if conf.get("ok") or time.monotonic() >= deadline_c:
            break
        if not outing.read_chooser(confirm_shot, f_names).get("ok"):
            break
        time.sleep(0.08)
    if not conf.get("ok"):
        still_chooser = outing.read_chooser(confirm_shot, f_names).get("ok")
        if still_chooser:
            print(f"[outing] 点了选人但没反应（既没弹窗也没进事件，{conf.get('reason')}）→ 停手")
            if info.get("cancel"):
                adb.tap(*info["cancel"], settle=0.25)
            return 1
        print("[outing] 没有「外出確認」弹窗（不再顯示已勾选）→ 直接进事件流程")
    else:
        print(f"[outing] 外出確認：確定={conf['confirm']} 绿={conf.get('green_ratio')}"
              f"{'（视觉兜底）' if conf.get('basis') else ''}")
        adb.tap(*conf["confirm"], settle=0.30)

    ok, rem = settle(adb, before, scenario=sc)
    if not ok:
        print("[outing] 60 秒内没等到回合推进/回主界面，停手")
        return 1
    print(f"[outing] 完成：剩餘 {before} → {rem}")

    # 记账：已外出次数 + 友人卡阶段（外出解锁 = 4）
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
        base_used = progress if progress is not None else int(state.get(used_key) or 0)
        state[used_key] = min(max_out, base_used + 1)
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        friend.mark_outing_unlocked()
        friend.apply_to_state()
        print(f"[outing] 已外出次数 → {state[used_key]}")
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] 外出记账失败：{exc}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="真的外出（消耗一个回合）")
    ap.add_argument("--scenario", type=str, default=DEFAULT_SCENARIO, help="剧本名（默认 uaf）")
    args = ap.parse_args(argv)
    return run(Adb(AdbConfig()), go=args.go, scenario=get_scenario(args.scenario))


if __name__ == "__main__":
    raise SystemExit(main())
