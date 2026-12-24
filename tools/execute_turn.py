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
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import friend, glyphs, inherit, ocr, screen, stats, tool_runner, vision
from app.core import adb as adb_mod
from app.core.adb import Adb, AdbConfig
from app.core.strategy_config import load_strategy_config
from app.core.umaai import UmaAi
from app.scenarios import DEFAULT_SCENARIO, get_scenario
from app.scenarios.uaf import consult, consult_choice

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
EXEC_JSON = ROOT / "runtime" / "last_exec.json"
STATE = ROOT / "runtime" / "state.json"
TILE_TAP_Y = 1085
BACK_BTN = (85, 1225)      # 训练界面左下「返回」
REST_BTN = (110, 1030)     # 主界面左边「休息」
OUTING_BTN = (320, 1090)   # 主界面下方「外出」
SETTLE = 1.8
CONFIRM_Y = 1200  # 「確定」角标在选中格正下方，x 跟着选中的格子走
SAMPLES = 1       # 问 UmaAi 的次数：**用户 2026-12-13 傍晚定的「只传一次数据」**
# 背景：之前 2 次采样求平均，结果跟用户自己盯着的 UmaAi 面板对不上（回合 49 面板给「黄->蓝」、
# 我们的平均给「蓝->黄」，而两者只差 5 分，属 MC 抽样噪声）。用户要「只传一次」→ 我们看到的
# 就是面板那一次的 MC，不再被平均拉到另一个方向；代价是失去降噪（`consult_choice` 的 20 分门槛
# 仍然生效，只是样本数=1）。每次 analyze 都会重写 thisTurn.json 并触发一次完整重算（~8s），
# 所以 1 次采样同时也把「一回合写几次 thisTurn.json」降到了最少。

ACTION_TO_TILE = {"速": 0, "耐": 1, "力": 2, "根": 3, "智": 4}
COLOR_KEY = {"蓝": "blue", "红": "red", "黄": "yellow"}
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def consult_pairs(text: str | None) -> list[tuple[str, str]]:
    """把 UmaAi 的「相谈」建议翻成要执行的变更序列。

    · 无            → []
    · 黄->蓝        → [("yellow","blue")]      一次商量
    · 全蓝/全红/全黄 → 把另外两种颜色都改成它（两次商量）：
                      面板是**一次把所有相谈结果都算出来了**，所以直接按它给的行执行，
                      不需要"改一次再问一次"。
    """
    if not text or text in ("无", "—", "-"):
        return []
    if text.startswith("全") and len(text) >= 2 and text[1] in COLOR_KEY:
        target = COLOR_KEY[text[1]]
        return [(c, target) for c in ("blue", "red", "yellow") if c != target]
    if "->" in text:
        a, b = text.split("->", 1)
        a, b = a.strip(), b.strip()
        if a in COLOR_KEY and b in COLOR_KEY:
            return [(COLOR_KEY[a], COLOR_KEY[b])]
    return []


def run_consult_pairs(pairs: list[tuple[str, str]], cn_to_cn: dict[str, str]) -> bool:
    """按相谈建议逐条执行商量，全部生效才返回 True。

    ⚠️ 实测坑（2026-12-13）：`do_consult.py` 会因为「那一列没有目标色」直接 return 1、
    **什么都不点**，而这里原来 `check=False` 又不看返回值 → 盘面没变照样往下练。
    UmaAi 的推荐与评分都是按「变更后」的盘面算的，练下去就是练错格。
    所以两重校验：返回码必须为 0，且账本「剩余商量次数」必须真的减少。
    """
    for src, dst in pairs:
        print(f"  商量：{cn_to_cn[src]} → {cn_to_cn[dst]}")
        before_left = consult.remaining()
        rc, _ = tool_runner.run_tool(
            [sys.executable, "tools/do_consult.py",
             "--from", cn_to_cn[src], "--to", cn_to_cn[dst], "--go"],
            cwd=ROOT,
        )
        after_left = consult.remaining()
        if rc != 0 or after_left >= before_left:
            print(f"[stop] 商量没生效（do_consult rc={rc}，商量剩 {before_left}→{after_left}），"
                  f"盘面没变，不继续训练，停手")
            return False
    return True


def persist_readbacks(updates: dict, state_file: Path | None = None) -> None:
    """把「只有内存里才有的读数」写回 state.json —— **只改这几个键**，别整份覆盖。

    ⚠️ 2026-12-13 实测：`fiveStatus` / `vital` 一直只在内存里，`state.json` 里是几小时前的
    460/266/328/400/347 与 vital=31（实际 75）。后果不只是"看着旧"：**`thisTurn.json` 是同一份
    结构**，主循环退出后用户随手打开 UmaAi 窗口，它拿这份过期数据算出来的是
    「MC=外出、评分 26669」（实测），而真实盘面该是「速、34489」。
    所以每回合读到五维/体力就立刻落盘（照 `auto_loop.persist_next_turn` 的思路：先读盘、
    只改自己这几个键再写回，避免把别人刚写进去的站位/等级覆盖掉）。
    """
    path = state_file or STATE
    try:
        latest = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 —— 读不到就只 warn，不挡住本回合
        print(f"[warn] 回写五维/体力失败（读不到 state.json：{exc}）")
        return
    latest.update(updates)
    path.write_text(json.dumps(latest, ensure_ascii=False, indent=2), encoding="utf-8")


def absorb_vital(state: dict, shot: Path) -> dict:
    """读体力条 → 当前体力（绝对值）与上限（上限由条子长度反推）写进内存 state。

    UmaAi 的表单是「Vital: 当前 / 上限」两个数（不是百分比）：上限 100 时百分比==绝对值，
    所以以前没暴露出区别；上限 104 时 82.8% 要喂 86/104。上限每回合跟着条长重读。
    """
    v = stats.vital(shot)
    if v.get("ok"):
        mx = int(v.get("max") or state.get("maxVital") or 100)
        state["maxVital"] = mx
        state["vital"] = int(round(v["value"] * mx / 100))
    return v


def run_execute_turn(
    adb: Adb,
    *,
    ai: UmaAi | None = None,
    turn: int | None = None,
    confirm: bool = False,
    scenario_name: str = DEFAULT_SCENARIO,
    scenario=None,
    reuse_shot: Path | None = None,
    tile_frames: dict[int, Path] | None = None,
) -> int:
    """进程内直调入口：共享常驻 Adb + 常驻 UmaAi + 复用站位阶段的内存帧，消除子进程与重拍开销。"""
    rec: dict = {"warnings": []}
    t0 = time.time()
    rc = 1
    try:
        rc = _execute_impl(
            adb=adb,
            ai=ai,
            turn=turn,
            confirm=confirm,
            scenario_name=scenario_name,
            scenario=scenario,
            reuse_shot=reuse_shot,
            tile_frames=tile_frames,
            rec=rec,
        )
        return rc
    finally:
        rec["rc"] = rc
        rec["elapsed_s"] = round(time.time() - t0, 2)
        try:
            EXEC_JSON.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 写 last_exec.json 失败：{exc}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--turn", type=int, help="覆盖回合数（0 基）")
    ap.add_argument("--confirm", action="store_true", help="选中后真的点「確定」（会消耗回合）")
    ap.add_argument("--scenario", type=str, default=DEFAULT_SCENARIO, help="剧本名（默认 uaf）")
    args = ap.parse_args(argv)
    return run_execute_turn(
        Adb(AdbConfig()),
        turn=args.turn,
        confirm=bool(args.confirm),
        scenario_name=args.scenario,
    )


def _execute_impl(
    *,
    adb: Adb,
    ai: UmaAi | None,
    turn: int | None,
    confirm: bool,
    scenario_name: str,
    scenario,
    reuse_shot: Path | None,
    tile_frames: dict[int, Path] | None,
    rec: dict,
) -> int:
    from app.core import frame_store

    scenario = scenario or get_scenario(scenario_name)
    scfg = load_strategy_config()

    def _is_training(p: Path) -> dict:
        return screen.training_screen_evidence(
            p,
            extra_evidence=scenario.training_tile_evidence,
            extra_non_training=scenario.is_non_training_page,
        )

    state = json.loads(STATE.read_text(encoding="utf-8"))
    if turn is not None:
        state["turn"] = turn

    shot = IMG / "exec_before.png"
    reused_frame = False
    if reuse_shot is not None and frame_store.exists(reuse_shot):
        frame_store.copy_frame(reuse_shot, shot)
        reused_frame = True
    else:
        adb.screenshot(shot)
    saved = glyphs.capture_remaining(shot, state.get("turn"))
    # 剧本专属实时读数（若刚复用 read_placement 同一帧，buff/商量已写入 state，避免重复算一遍）
    if not reused_frame:
        pre_read = scenario.read_before_decision(shot, state)
        if "activated" in pre_read:
            print(f"[buff] 激化 activated={pre_read['activated']} num={pre_read['nums']}")
    # 五项属性**每回合都要重新读**（之前只在开局手填过一次，UmaAi 一直拿 746 在用，实际已经 1232）。
    # 2026-12-13 改用**逐格读**（抄 MaaUma `training_current_stats.py` + manifest 里的 rois：
    # speed(74,854,134,884) / stamina(188,…) / power(300,…) / guts(413,…) / wisdom(526,…)）——
    # 整行一把梭会被评级徽章污染（S 认成 9 → 1052 读成 91052）、跨格粘连（812 → 804119）、掉尾位（1207 → 120）。
    prev_five = state.get("fiveStatus") or []
    five = stats.read_five_stats(shot)
    vals = five["values"]
    def _plausible(vs: list, prev: list) -> bool:
        """五维合理性：范围 + 跳变 + **掉位/多位**（2026-12-14 回合 18 实测 298 → 28）。"""
        if not (len(vs) == 5 and all(0 < v <= 2000 for v in vs)):
            return False
        if len(prev) != 5:
            return True
        for v, pv in zip(vs, prev):
            if pv <= 0:
                continue
            if abs(v - pv) > 300:          # 一回合不可能涨/掉这么多
                return False
            if pv >= 100 and v * 3 < pv:   # 掉了一位（298 → 28）
                return False
            if v >= 100 and v > pv * 3:    # 多了一位
                return False
        return True

    plausible = five["ok"] and _plausible(vals, [] if int(state.get("turn") or 0) == 0 else prev_five)
    if plausible:
        state["fiveStatus"] = vals
        print(f"[stats] 五维 {vals}（总 {sum(vals)}）")
    elif five["ok"]:
        print(f"[warn] 五维读数可疑 {vals}（上一回合 {prev_five}）→ 保留旧值、不写盘")
        if len(prev_five) == 5:
            state["fiveStatus"] = prev_five
    else:
        print(f"[warn] 五维有格子没读出来：{five['fields']}")
    # 友人卡阶段铁律：只增不减（仅在阶段 3 检测到红小人时升到阶段 4，已到 4 不再变动）
    f_cid = scenario.friend.card_id or friend.FRIEND_CARD_ID
    has_friend_card = friend.get_person_index(state, friend_card_id=f_cid) is not None
    if has_friend_card:
        cur_f = friend.load()
        cur_stage = int(cur_f.get("stage") or friend.STAGE_NO_CARD)
        if cur_stage == friend.STAGE_BEFORE_UNLOCK and screen.outing_available(shot):
            new_st = friend.mark_outing_unlocked()
            print(f"[friend] 外出已解锁 → 友人卡阶段 = {new_st}（UmaAi lianghua_outgoingStage = 2）")
    vit = absorb_vital(state, shot)
    if vit.get("ok"):
        print(f"[vital] 体力 {vit['value']}% · 上限 {state.get('maxVital')}"
              f"（喂 UmaAi：{state.get('vital')}/{state.get('maxVital')}）")
    mot = stats.motivation(shot)
    if mot.get("ok"):
        state["motivation"] = int(mot["level"])
        print(f"[motiv] 干劲 {mot['name']} → motivation={state['motivation']}")
    else:
        print(f"[warn] 干劲没读出来：{mot}；沿用旧值 {state.get('motivation')}")
    persist_readbacks({k: state[k] for k in
                       ("fiveStatus", "vital", "uaf_buffActivated", "uaf_buffNum",
                        "uaf_xiangtanRemain", "motivation", "maxVital") if k in state})
    rec["five"] = state.get("fiveStatus")
    rec["vital"] = state.get("vital")
    rec["motivation"] = state.get("motivation")
    rec["motivation_name"] = stats.MOTIV_NAMES.get(int(state.get("motivation") or 0))
    rec["buffs"] = {"active": state.get("uaf_buffActivated"), "num": state.get("uaf_buffNum")}
    rec["consult_stock"] = state.get("uaf_xiangtanRemain")
    rem_now = stats.remaining_turns(shot)
    rec["remaining_before"] = rem_now
    if frame_store.get_save_screenshots():
        print(f"[glyph] 存了「剩餘」样本：{saved.name}")
    ev = _is_training(shot)
    ok_training = ev["is_training"] or screen.find_confirm(shot) is not None
    if not ok_training:
        _, ok_training = adb_mod.wait_until(adb, 
            shot,
            lambda p: _is_training(p)["is_training"] or screen.find_confirm(p) is not None,
            timeout=2.5,
            interval=0.08,
        )
    if not ok_training:
        print(f"不在训练界面，什么都不做：{ev}")
        return 1

    # 用当前状态问 UmaAi（常驻实例不重复启停；独立 CLI 运行时才临时启停）
    own_ai = ai is None
    ai_inst = ai if ai is not None else UmaAi()
    panels: list = []
    try:
        absorb_vital(state, shot)
        rec["vital"] = state.get("vital")
        rec["maxVital"] = state.get("maxVital")
        friend.apply_to_dict(state, friend_card_id=f_cid)
        panel = ai_inst.analyze(state)
        panels.append(panel)
        cfg_samples = max(1, int(scfg.get("samples", SAMPLES)))
        extra_n = max(1, cfg_samples, scenario.extra_ai_samples(state))
        if panel.ok and panel.mc is not None and extra_n > 1:
            for _ in range(extra_n - 1):
                more = ai_inst.analyze(state)
                if more.ok and more.rows:
                    panels.append(more)
    finally:
        if own_ai:
            ai_inst.stop()

    if not panel.ok or panel.mc is None:
        print(f"UmaAi 没给建议（ok={panel.ok}），不点")
        return 1

    action = panel.mc.action
    print(f"UmaAi 推荐：{action}（NN 相谈 {panel.nn.consult if panel.nn else '?'} / "
          f"MC 相谈 {panel.mc.consult}）· 评分 {panel.score}")
    rec["action"] = action
    rec["input_state"] = json.loads(json.dumps(state, ensure_ascii=False, default=str))
    rec["panel"] = {
        "ok": panel.ok, "turn": panel.turn, "date": panel.date, "score": panel.score,
        "nn": {"action": panel.nn.action, "consult": panel.nn.consult} if panel.nn else None,
        "mc": {"action": panel.mc.action, "consult": panel.mc.consult},
        "rows": panel.rows, "levels": panel.levels, "level_totals": panel.level_totals,
        "consult_left": panel.consult_left, "attr_sum": panel.attr_sum, "pt": panel.pt,
    }
    rec["panel_lines"] = [ANSI_RE.sub("", ln) for ln in panel.lines]
    rec["panel_score"] = panel.score
    rec["race_in"] = rem_now
    consult_margin = int(scfg.get("consult_margin", consult_choice.MARGIN))
    try:
        pre_plan = scenario.decide_pre_action(panels, action, state, margin=consult_margin)
    except TypeError:
        pre_plan = scenario.decide_pre_action(panels, action, state)
    rec["consult_decision"] = {
        "consult": pre_plan.get("label"), "reason": pre_plan.get("reason"),
        "scores": pre_plan.get("scores"), "samples": len(panels),
    }
    if len(panels) > 1 or pre_plan.get("scores"):
        print(f"相谈决策：{pre_plan['label']}（{pre_plan['reason']}）")
        print(f"  采样 {len(panels)} 次 · 平均分：{consult_choice.format_scores(pre_plan['scores'])}")
    pairs = pre_plan.get("pairs") or []
    rec["consult_pairs"] = pairs
    # ---- 粉丝目标比赛计划（用户 2026-12-15 规则；取代旧「比赛权重-训练分<20」）----
    # 训练分按用户口径：UmaAi 输出的**所有相谈行（包括相谈后）和「无」行**里最高的训练分。
    from app.core import fan_goal as fan_goal_mod
    from app.core import fan_plan as fan_plan_mod

    race_offer = (panel.action_scores or {}).get("比赛")
    train_score = None
    train_score_no_consult = None
    for row in panel.rows:
        for val in (row.get("stats") or {}).values():
            if val is None:
                continue
            if train_score is None or val > train_score:
                train_score = val
            if (row.get("consult") == "无"
                    and (train_score_no_consult is None or val > train_score_no_consult)):
                train_score_no_consult = val
    rec["race_offer"] = race_offer
    rec["train_score"] = train_score
    rec["train_score_no_consult"] = train_score_no_consult
    fan_goal = fan_goal_mod.read_goal(shot)
    rec["fan_goal"] = fan_goal
    fan_decision = fan_plan_mod.make_plan(
        state.get("turn"), rem_now, train_score,
        state.get("aptitude"), fan_goal, config=scfg)
    rec["fan_plan"] = fan_decision
    if fan_decision.get("active"):
        print(f"[fan_plan] 粉丝还差 {fan_goal.get('remaining')} 人 · 剩餘 "
              f"{fan_decision.get('turns_left')} 回合 · 训练分 {train_score}"
              f"（无行 {train_score_no_consult}） · 窗口 G1 "
              f"{len(fan_decision.get('g1_turns') or [])} 个 → "
              f"{fan_decision.get('mode')}: {fan_decision.get('reason')}")
    fan_want_race = bool(fan_decision.get("want_race"))
    # 若之前弹过「粉丝不足 / 距离目标期限」提醒（例如比赛目标的粉丝门票未达标），
    # 到目标赛前最后窗口（默认剩餘 <= 1）强制去跑赛补足粉丝，绝不因缺粉丝直接育成失败
    last_win = max(1, int(scfg.get("last_turn_window", 1)))
    if state.get("fan_shortage_pending") and scfg.get("last_turn_must", True):
        if rem_now is not None and int(rem_now) > 3:
            # 已进入下一目标周期，清除旧缺口标记
            state["fan_shortage_pending"] = False
            persist_readbacks({"fan_shortage_pending": False})
        elif rem_now is not None and int(rem_now) <= last_win and not fan_want_race:
            fan_want_race = True
            fan_decision = {
                **fan_decision,
                "active": True,
                "want_race": True,
                "mode": "last_turn_must",
                "reason": f"曾弹出粉丝不足提醒，当前剩餘 {rem_now} 回合（≤{last_win}），强制补赛保底",
            }
            rec["fan_plan"] = fan_decision
            print(f"[fan_plan] {fan_decision['reason']}")
    # 用户 2026-12-15：旧「比赛权重 - 无行最高训练分 <20」直接取消；
    # UmaAi 面板 MC 直接推荐「比赛」的回合保留（用户选择保留）。
    want_race = (action == "比赛") or fan_want_race
    rec["want_race"] = want_race
    if want_race:
        why = []
        if action == "比赛":
            why.append("UmaAi 推荐比赛（保留规则）")
        if fan_want_race:
            why.append(f"fan_plan/{fan_decision.get('mode')}")

        # 优化：点进比赛界面之前，先查本地赛程表；今日 0 场合格比赛直接改去训练，不再白跑进出比赛页
        is_last_turn_must = fan_decision.get("mode") in ("last", "last_turn_must")
        skip_enter_race = False
        try:
            from app.core import career_date as _cdate, races as _races

            t_now = state.get("turn")
            d_label = _cdate.date_label(int(t_now)) if isinstance(t_now, int) else None
            d_parsed = _races.parse_date(d_label) if d_label else None
            if d_parsed:
                apt = state.get("aptitude") or None
                min_apt = str(scfg.get("min_apt") or "C").upper()
                # 截止保底最后 1 回合允许破例跑 OP 保命，平时严格遵循 skip_op
                allow_op = True if is_last_turn_must else (not bool(scfg.get("skip_op", True)))
                cands = _races.for_date(**d_parsed)
                ok_races = _races.pick(cands, apt, floor=min_apt, allow_op=allow_op)
                if not ok_races and not is_last_turn_must:
                    print(
                        f"[race-precheck] 本地赛程表 {d_label} 共有 {len(cands)} 场，"
                        f"合格场次(≥{min_apt}, allow_op={allow_op}) = 0 场 → 无需进比赛页，直接改走最高分训练"
                    )
                    skip_enter_race = True
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 本地赛程表预检异常（继续正常进比赛页）：{exc}")

        if not skip_enter_race:
            print(f"→ 跑比赛（{'；'.join(why)}）；按规则挑一场"
                  f"（{'保底回合允许 OP' if is_last_turn_must else '跳过 OP'}、场地/距离资质 ≥C、隐藏事件优先）")
            adb.tap(*BACK_BTN, settle=0.12)   # 先回主界面
            adb_mod.wait_until(adb, IMG / "exec_back_home.png", screen.at_home, timeout=2.5, interval=0.07)
            from tools import do_race as _do_race

            rc = _do_race.run_race(
                adb,
                pick=True,
                go=True,
                scenario_name=scenario.name,
                force_allow_op=is_last_turn_must,
            )
            if rc == 0:
                if state.get("fan_shortage_pending"):
                    state["fan_shortage_pending"] = False
                    persist_readbacks({"fan_shortage_pending": False})
                rec["executed"] = "race"
                rec["race_reason"] = why
                return 0
            if rc != 2:
                print(f"[stop] 比赛流程没走通（rc={rc}），停手")
                rec["executed"] = "race_failed"
                rec["race_reason"] = why
                return 3
            # rc == 2：今天没有符合规则的场次 → 回来做训练（取「无」行里分数最高的那一格）
            print("  今天没有符合规则的场次 → 改回训练")
        best_name, best_val = None, None
        for row in panel.rows:
            if row.get("consult") != "无":
                continue
            for name, val in (row.get("stats") or {}).items():
                if val is not None and (best_val is None or val > best_val):
                    best_name, best_val = name, val
        if best_name not in ACTION_TO_TILE:
            print(f"[stop] 没有可训练的格子（{best_name}），停手")
            return 3
        action = best_name
        pairs = []
        pre_plan = {"needed": False, "pairs": []}
        print(f"  改练「{action}」（无 行最高分 {best_val}）")
        if not skip_enter_race:
            from tools import do_race as _do_race

            p_tmp = IMG / "exec_race_fallback.png"
            adb.screenshot(p_tmp)
            for _ in range(4):
                if screen.at_home(p_tmp):
                    break
                if _do_race.is_race_recommend(p_tmp):
                    print("  [race-fallback] 检测到「赛事推荐功能」弹窗 → 先关闭再退回主界面")
                    _do_race.dismiss_race_recommend(adb, p_tmp)
                    adb.screenshot(p_tmp)
                    continue
                adb.tap(*BACK_BTN, settle=0.15)
                _, ok_h = adb_mod.wait_until(adb, p_tmp, screen.at_home, timeout=2.0, interval=0.07)
                if ok_h:
                    break
            adb.tap(360, 1002, settle=0.15)
            _, ok_back = adb_mod.wait_until(adb, 
                p_tmp,
                lambda p: _is_training(p)["is_training"] or screen.find_confirm(p) is not None,
                timeout=4.0,
                interval=0.07,
            )
            if not ok_back:
                print("[stop] 改训练时没回到训练界面，停手")
                return 3
            shot = p_tmp
    if action == "外出":
        used = int(state.get(scenario.friend.used_state_key) or 0)
        if scfg.get("friend_cap_train", True) and used >= scenario.friend.max_outings:
            print(f"[outing] 友人事件进度 {used}/{scenario.friend.max_outings} 已全部看完 → 改走最高训练格")
            best_name, best_val = None, None
            for row in panel.rows:
                if row.get("consult") != "无":
                    continue
                for name, val in (row.get("stats") or {}).items():
                    if val is not None and (best_val is None or val > best_val):
                        best_name, best_val = name, val
            if best_name not in ACTION_TO_TILE:
                print(f"[stop] 没有可训练的格子（{best_name}），停手")
                return 3
            action = best_name
            pairs = []
            pre_plan = {"needed": False, "pairs": []}
            print(f"  改练「{action}」（无 行最高分 {best_val}）")
        else:
            print("推荐「外出」→ 走友人外出流程（外出 → 选友人 → 確定 → 事件）")
            adb.tap(*BACK_BTN, settle=0.12)
            adb_mod.wait_until(adb, IMG / "exec_back_home.png", screen.at_home, timeout=2.5, interval=0.07)
            from tools import do_outing as _do_outing

            rc = _do_outing.run(adb, go=True, scenario=scenario)
            if rc != 0:
                print(f"[stop] 外出流程没走通（rc={rc}），停手")
                rec["executed"] = "outing_failed"
                return 3
            rec["executed"] = "outing"
            return 0
    if action == "休息":
        name = "休息"
        btn = REST_BTN
        before = rem_now
        print(f"推荐「{name}」→ 退回主界面点{name}（当前剩餘 {before}）")
        adb.tap(*BACK_BTN, settle=0.12)
        adb_mod.wait_until(adb, IMG / "exec_back_home.png", screen.at_home, timeout=2.5, interval=0.07)
        adb.tap(*btn, settle=0.15)
        p2 = IMG / "confirm_dialog.png"
        # 兼容玩家勾选「不再显示」：若已直接离开主界面（进入休息动画/事件），无需再找确认弹窗
        _, rest_res = adb_mod.wait_until(
            adb,
            p2,
            lambda p: screen.find_green_button(p) or (not screen.at_home(p)),
            timeout=3.5,
            interval=0.07,
        )
        ok_btn = rest_res if isinstance(rest_res, tuple) else None
        if ok_btn is not None:
            time.sleep(0.28)  # 等弹窗缩放动画落稳再点，防止吞点击
            adb.screenshot(p2)
            ok_btn = screen.find_green_button(p2) or ok_btn
            print(f"确认弹窗 OK 在 {ok_btn}")
            adb.tap(*ok_btn, settle=0.25)
        elif not rest_res:
            print(f"[fail] 点{name}后没等到确认弹窗且仍在主界面，停手")
            return 3
        else:
            print(f"[info] 点{name}后直接离开主界面（已勾选不再显示确认窗）")
        after = None
        p3 = IMG / "confirm_after.png"
        deadline = time.monotonic() + 8.0
        last_tap = 0.0
        while True:
            adb.screenshot(p3)
            after = stats.remaining_turns(p3)
            if before is not None and after is not None and (after < before or (before == 1 and after > before)):
                break
            if (screen.race_day(p3) or inherit.is_scene(p3)
                    or screen.career_end_confirm(p3) or scenario.settle_stop_reason(p3) is not None):
                break
            # 休息触发熬夜/随机事件时交给外部事件策略处理，绝不盲点事件选项区
            try:
                from app.core import events as _events

                ev_rest = _events.parse_event(p3)
                if ev_rest.get("is_event") and ev_rest.get("options"):
                    print(f"[info] {name}期间触发事件「{ev_rest.get('title')}」，交由主循环事件策略处理")
                    rec["executed"] = "rest"
                    return 0
            except Exception:  # noqa: BLE001
                pass
            now = time.monotonic()
            if now >= deadline:
                break
            if not screen.at_home(p3) and now - last_tap >= 0.35:
                still_ok = screen.find_green_button(p3)
                if still_ok and still_ok[0] >= 420 and 780 <= still_ok[1] <= 900:
                    adb.tap(*still_ok, settle=0.20)
                else:
                    # 安全空白区 (360, 420)，避开事件选项区 y=550~950
                    adb_mod.fast_tap(adb, 360, 420)
                last_tap = now
            time.sleep(0.08)
        print(f"{name}后剩餘 {before} → {after}")
        rec["remaining_after"] = after
        if before is not None and after is not None and (after < before or (before == 1 and after > before)):
            print(f"[ok] {name}已执行并消耗回合")
            rec["executed"] = "rest"
            return 0
        if (screen.race_day(p3) or inherit.is_scene(p3)
                or screen.career_end_confirm(p3) or scenario.settle_stop_reason(p3) is not None):
            print(f"[ok] {name}后已进入下一阶段（比赛日/继承/终局）→ 按成功处理")
            rec["executed"] = "rest"
            return 0
        still_modal = screen.find_green_button(p3)
        if still_modal and still_modal[0] >= 420 and 780 <= still_modal[1] <= 900:
            print(f"[fail] {name}确认弹窗仍在 {still_modal}，未生效")
            rec["executed"] = "rest_failed"
            return 3
        if not screen.at_home(p3):
            print(f"[ok] {name}后已离开普通主界面 → 按成功处理")
            rec["executed"] = "rest"
            return 0
        print(f"[fail] {name}后回合没变，可能没生效")
        rec["executed"] = "rest_failed"
        return 3
    if action not in ACTION_TO_TILE:
        print(f"推荐是「{action}」，暂不支持（外出走 do_outing、比赛走 do_race）→ 停手")
        return 3

    # 训练前剧本特有动作（例如 UAF 相谈改色）
    did_pre_action = False
    if pre_plan.get("needed"):
        did_pre_action = True
        print(f"剧本前置动作：{pre_plan.get('label')} → {pre_plan.get('pairs')}")
        adb.tap(*BACK_BTN, settle=0.12)
        adb_mod.wait_until(adb, IMG / "exec_back_home.png", screen.at_home, timeout=2.5, interval=0.07)
        try:
            ok_pre, _ = scenario.execute_pre_action(pre_plan, state, sys.executable, adb=adb)
        except TypeError:
            ok_pre, _ = scenario.execute_pre_action(pre_plan, state, sys.executable)
        if not ok_pre:
            return 3
        shot2 = IMG / "after_consult.png"
        _, home = adb_mod.wait_until(adb, shot2, screen.at_home, timeout=1.8, interval=0.08)
        for _ in range(3):
            if home:
                break
            print("  前置动作后不在主界面 → 点「返回」")
            adb.tap(*BACK_BTN, settle=0.15)
            _, home = adb_mod.wait_until(adb, shot2, screen.at_home, timeout=2.0, interval=0.07)
        if not home:
            print("[stop] 前置动作后退不回主界面，不敢点「訓練」，停手")
            return 3
        time.sleep(0.65)  # 等商量完成特效尾帧播完，避免吞掉点「訓練」
        adb.tap(360, 1002, settle=0.35)
        _, ok = adb_mod.wait_until(
            adb,
            shot2,
            lambda p: _is_training(p)["is_training"] and screen.find_confirm(p) is not None,
            timeout=3.0,
            interval=0.08,
        )
        for _ in range(2):
            if ok:
                break
            if screen.at_home(shot2):
                # 商量特效尾帧偶尔吞掉点「訓練」，仍在主界面时补点一次
                adb.tap(360, 1002, settle=0.35)
                _, ok = adb_mod.wait_until(
                    adb,
                    shot2,
                    lambda p: _is_training(p)["is_training"] and screen.find_confirm(p) is not None,
                    timeout=3.5,
                    interval=0.08,
                )
            else:
                break
        if not ok:
            print("[stop] 前置动作后没回到训练界面，停手")
            return 3
        shot = IMG / "exec_after_consult.png"
        frame_store.copy_frame(shot2, shot)
        print("  前置动作后已回到训练页，按新画面找「確定」缎带")

    idx = ACTION_TO_TILE[action]
    x = screen.TILE_CENTERS[idx]
    ribbon = screen.find_confirm(shot)
    if ribbon is None:
        print("[fail] 屏幕上没有「確定」缎带（可能没选中任何训练），不瞎点")
        return 2
    if abs(ribbon[0] - x) > 30:
        print(f"当前选中的是别的格（缎带在 x={ribbon[0]}），先点第 {idx + 1} 格选中")
        adb.tap(x, 1075, settle=0.08)
        after_shot = IMG / "exec_after.png"
        _, ribbon = adb_mod.wait_until(adb, 
            after_shot,
            lambda p: (r := screen.find_confirm(p)) if ((r := screen.find_confirm(p)) is not None and abs(r[0] - x) <= 30) else None,
            timeout=2.5,
            interval=0.06,
        )
        if ribbon is None:
            print(f"[fail] 点完第 {idx + 1} 格仍找不到它的「確定」缎带")
            return 2
    else:
        print(f"第 {idx + 1} 格已经是选中状态（缎带就在它下面）")
        after_shot = shot
    print(f"「確定」缎带在 {ribbon}（认出来的，不是写死的）")

    # **训练加成真值**（零额外截屏：未相谈时直接复用站位阶段的该格内存帧；否则直接用 after_shot）
    try:
        from app.core import gain_truth

        cached_tile = (tile_frames or {}).get(idx)
        if not did_pre_action and cached_tile is not None and frame_store.exists(cached_tile):
            gain_src = cached_tile
        else:
            gain_src = after_shot
        gains = gain_truth.read(gain_src)   # 上游 Reader + 本项目字形库兜底（金色胶囊那格）
        truth = {f: gains[f]["total"] for f in gains}
        rows = {f: gains[f]["rows"] for f in gains}
        print(f"[gain] 游戏真值（两行相加）：{gain_truth.label(gains)}")
        (ROOT / "runtime" / "gains.json").write_text(
            json.dumps({"turn": state.get("turn"), "tile": idx + 1, "rows": rows,
                        "total": truth}, ensure_ascii=False, indent=2), encoding="utf-8")
        if all(v is not None for v in truth.values()):
            state["trainingGain"] = truth
        rec["gain_truth"] = truth
        rec["gain_rows"] = rows
    except Exception as exc:  # noqa: BLE001 —— 读不到不该挡住主流程
        print(f"[warn] 训练加成读取失败：{exc}")

    if confirm:
        before_rem = rem_now
        adb.tap(*ribbon, settle=0.15)
        ok = False
        p2 = IMG / "exec_verify.png"
        after_rem = None
        deadline = time.monotonic() + 14.0
        while True:
            adb.screenshot(p2)
            if not _is_training(p2)["is_training"] and screen.find_confirm(p2) is None:
                print("已离开训练界面：训练已开始，回合已消耗")
                ok = True
                break
            after_rem = stats.remaining_turns(p2)
            if before_rem is not None and after_rem is not None and after_rem < before_rem:
                print(f"剩余回合 {before_rem} → {after_rem}：训练已开始，回合已消耗")
                ok = True
                break
            if time.monotonic() >= deadline:
                break
            time.sleep(0.08)
        if not ok:
            print("[fail] 点了「確定」14 秒内既没看到剩余回合减少、也没离开训练界面，判为没生效")
            rec["executed"] = "training_unverified"
            return 2
        rec["executed"] = "training"
        rec["tile"] = idx + 1
        rec["remaining_after"] = after_rem
        try:
            st = json.loads(STATE.read_text(encoding="utf-8"))
            cur_stage = int(friend.load().get("stage") or friend.STAGE_NO_CARD)
            # 友人阶段铁律：仅在尚未点过友人（stage < 3）时检测本次是否点了友人；到达阶段 3/4 后不再管这回合有没有点友人
            if cur_stage < friend.STAGE_BEFORE_UNLOCK:
                row = (st.get("personDistribution") or [])[idx] or []
                friend_idx = friend.get_person_index(st, friend_card_id=f_cid)
                if friend_idx is not None and friend_idx in row:
                    stage = friend.mark_trained_with_friend()
                    print(f"[friend] 首次点击友人训练（第 {friend_idx + 1} 格）→ 友人卡阶段 {stage}")
                    friend.apply_to_state()
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 友人卡阶段更新失败：{exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
