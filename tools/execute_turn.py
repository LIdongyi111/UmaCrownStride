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

from app.core import consult, consult_choice, friend, glyphs, inherit, ocr, stats, tool_runner, uaf, vision
from app.core.adb import Adb, AdbConfig
from app.core.umaai import UmaAi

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


def main(argv: list[str] | None = None) -> int:
    """薄包装：把这一回合能记的全记进 `runtime/last_exec.json`，供 auto_loop 写整局日志。

    2026-12-14 用户要求「每回合详细日志、要所有参数」，所以这里把
    **喂给 UmaAi 的完整状态快照 + 面板全文 + 决策依据 + 执行结果 + 真值** 都落盘。
    """
    rec: dict = {"warnings": []}
    t0 = time.time()
    rc = 1
    try:
        rc = _main(argv, rec)
        return rc
    finally:
        rec["rc"] = rc
        rec["elapsed_s"] = round(time.time() - t0, 2)
        try:
            EXEC_JSON.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 写 last_exec.json 失败：{exc}")


def _main(argv: list[str], rec: dict) -> int:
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
    # 激化(buff)：三行「還剩N次」粉色小标 → UmaAi 的 uaf_buffActivated / uaf_buffNum（3 个，蓝/红/黄）
    buffs = uaf.read_buffs(shot)
    state["uaf_buffActivated"] = [1 if buffs[c]["active"] else 0 for c in ("blue", "red", "yellow")]
    state["uaf_buffNum"] = [int(buffs[c]["num"] or 0) for c in ("blue", "red", "yellow")]
    print(f"[buff] 激化 activated={state['uaf_buffActivated']} num={state['uaf_buffNum']}")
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
    # 友人卡阶段：一旦「外出」按钮上出现红小人（可外出），就说明已经解锁外出
    # → 我们账本记 4（After unlocking outgoing），写状态时换算成 UmaAi 的
    # `lianghua_outgoingStage = 2`（**只能是 0/1/2**，填 3 以上 UmaAi 会断言崩溃）。
    if uaf.outing_available(shot):
        cur = friend.load()
        if cur.get("stage") in (None, friend.STAGE_NO_CARD, friend.STAGE_BEFORE_FIRST_CLICK,
                                friend.STAGE_BEFORE_UNLOCK):
            friend.save({**cur, "stage": friend.STAGE_AFTER_UNLOCK})
            print(f"[friend] 外出已解锁 → 友人卡阶段 = {friend.STAGE_AFTER_UNLOCK}"
                  f"（UmaAi lianghua_outgoingStage = 2）")
    vit = absorb_vital(state, shot)
    if vit.get("ok"):
        print(f"[vital] 体力 {vit['value']}% · 上限 {state.get('maxVital')}"
              f"（喂 UmaAi：{state.get('vital')}/{state.get('maxVital')}）")
    # 干劲（体力条右边的标签）：每回合都变（休息/外出/事件/失败），必须每回合重读，
    # 不能沿用旧局或上一回合的值。训练界面和主界面那个标签都在 (540,148)-(620,176)。
    mot = stats.motivation(shot)
    if mot.get("ok"):
        state["motivation"] = int(mot["level"])
        print(f"[motiv] 干劲 {mot['name']} → motivation={state['motivation']}")
    else:
        print(f"[warn] 干劲没读出来：{mot}；沿用旧值 {state.get('motivation')}")
    # 商量剩余次数以**账本**为准（read_placement 已把角标 adopt 进 consult.json）；
    # state.json 里的 uaf_xiangtanRemain 可能是几回合前的旧值（2026-12-14 实测整局日志一直是 3）。
    state["uaf_xiangtanRemain"] = consult.remaining()
    # 五维/体力/干劲/激化**立刻落盘**：这几个只有内存里有（UmaAi 的 thisTurn.json 是同一份结构，
    # 主循环退出后用户打开 UmaAi 窗口会按这份算，过期值会给出「MC=外出」这种荒谬建议）。
    persist_readbacks({k: state[k] for k in
                       ("fiveStatus", "vital", "uaf_buffActivated", "uaf_buffNum",
                        "uaf_xiangtanRemain", "motivation", "maxVital") if k in state})
    rec["five"] = state.get("fiveStatus")
    rec["vital"] = state.get("vital")
    rec["motivation"] = state.get("motivation")
    rec["motivation_name"] = stats.MOTIV_NAMES.get(int(state.get("motivation") or 0))
    rec["buffs"] = {"active": state.get("uaf_buffActivated"), "num": state.get("uaf_buffNum")}
    rec["consult_stock"] = state.get("uaf_xiangtanRemain")
    rec["remaining_before"] = stats.remaining_turns(shot)
    print(f"[glyph] 存了「剩餘」样本：{saved.name}")
    # 闸门放宽：训练界面的多证据投票会抽风（banner+stats 有了但 tiles/tile_row 掉了 → count=2），
    # 而「確定」缎带**只在训练界面出现**，是最硬的标志。两者有一个成立就认。
    ev = uaf.training_screen_evidence(shot)
    ok_training = ev["is_training"] or uaf.find_confirm(shot) is not None
    for _ in range(3):
        if ok_training:
            break
        time.sleep(1.5)
        adb.screenshot(shot)
        ev = uaf.training_screen_evidence(shot)
        ok_training = ev["is_training"] or uaf.find_confirm(shot) is not None
    if not ok_training:
        print(f"不在训练界面，什么都不做：{ev}")
        return 1

    # 用当前状态问 UmaAi
    ai = UmaAi()
    panels: list = []
    try:
        state["uaf_xiangtanRemain"] = consult.remaining()
        absorb_vital(state, shot)
        rec["vital"] = state.get("vital")
        rec["maxVital"] = state.get("maxVital")
        # 友人卡阶段**必须在问之前同步进内存这份 state**：apply_to_state() 只改磁盘，
        # 内存里还是旧值 → UmaAi 一直看到 lianghua_outgoingStage=0 → 那行永远写「友人卡未点击」。
        friend.apply_to_dict(state)
        panel = ai.analyze(state)
        panels.append(panel)
        # 蒙特卡洛是**随机抽样**的：实测同一份状态连问两次，一次给「全蓝 163 vs 蓝->黄 157」、
        # 另一次给「蓝->黄 170 vs 全蓝 151」。6 分的差距全在噪声里。
        # 2026-12-13 用户定：**只分析一次**（SAMPLES=1，见文件头常量注释），
        # 这样我们执行的 MC 就是面板那一次的结果；这一段留着是为了将来要改回多次采样时不用重写。
        left = int(state.get("uaf_xiangtanRemain") or 0)
        if panel.ok and panel.mc is not None and left > 0:
            for _ in range(SAMPLES - 1):
                more = ai.analyze(state)
                if more.ok and more.rows:
                    panels.append(more)
    finally:
        ai.stop()

    if not panel.ok or panel.mc is None:
        print(f"UmaAi 没给建议（ok={panel.ok}），不点")
        return 1

    action = panel.mc.action
    print(f"UmaAi 推荐：{action}（NN 相谈 {panel.nn.consult if panel.nn else '?'} / "
          f"MC 相谈 {panel.mc.consult}）· 评分 {panel.score}")
    # ---- 整局日志要的「一切参数」：喂进去的状态 + 面板全文 + 解析结果 ----
    rec["action"] = action
    rec["input_state"] = json.loads(json.dumps(state, ensure_ascii=False, default=str))
    rec["panel"] = {
        "ok": panel.ok, "turn": panel.turn, "date": panel.date, "score": panel.score,
        "nn": {"action": panel.nn.action, "consult": panel.nn.consult} if panel.nn else None,
        "mc": {"action": panel.mc.action, "consult": panel.mc.consult},
        "rows": panel.rows, "levels": panel.levels, "level_totals": panel.level_totals,
        "consult_left": panel.consult_left, "attr_sum": panel.attr_sum, "pt": panel.pt,
    }
    # 去 ANSI 颜色码（日志里留着会像乱码：ESC[1;33m …）
    rec["panel_lines"] = [ANSI_RE.sub("", ln) for ln in panel.lines]
    rec["panel_score"] = panel.score
    rec["race_in"] = stats.remaining_turns(shot)
    decision = consult_choice.decide(
        panels, action, left=int(state.get("uaf_xiangtanRemain") or 0))
    rec["consult_decision"] = {
        "consult": decision.get("consult"), "reason": decision.get("reason"),
        "scores": decision.get("scores"), "samples": len(panels),
    }
    if len(panels) > 1 or decision["scores"]:
        print(f"相谈决策：{decision['consult']}（{decision['reason']}）")
        print(f"  采样 {len(panels)} 次 · 平均分：{consult_choice.format_scores(decision['scores'])}")
    pairs = consult_pairs(decision["consult"])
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
        state.get("turn"), stats.remaining_turns(shot), train_score,
        state.get("aptitude"), fan_goal)
    rec["fan_plan"] = fan_decision
    if fan_decision.get("active"):
        print(f"[fan_plan] 粉丝还差 {fan_goal.get('remaining')} 人 · 剩餘 "
              f"{fan_decision.get('turns_left')} 回合 · 训练分 {train_score}"
              f"（无行 {train_score_no_consult}） · 窗口 G1 "
              f"{len(fan_decision.get('g1_turns') or [])} 个 → "
              f"{fan_decision.get('mode')}: {fan_decision.get('reason')}")
    fan_want_race = bool(fan_decision.get("want_race"))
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
        print(f"→ 跑比赛（{'；'.join(why)}）；按规则挑一场"
              f"（跳过 OP、场地/距离资质 ≥C、隐藏事件优先）")
        adb.tap(*BACK_BTN, settle=1.6)   # 先回主界面
        rc, _ = tool_runner.run_tool(
            [sys.executable, "tools/do_race.py", "--pick", "--go"],
            cwd=ROOT,
            timeout=900,
        )
        if rc == 0:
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
        print(f"  改练「{action}」（无 行最高分 {best_val}）")
        # 重新进训练界面
        p_tmp = IMG / "exec_race_fallback.png"
        adb.screenshot(p_tmp)
        for _ in range(3):
            if uaf.at_home(p_tmp):
                break
            adb.tap(*BACK_BTN, settle=1.6)
            adb.screenshot(p_tmp)
        adb.tap(360, 1002, settle=2.5)
        ok_back = False
        for _ in range(4):
            adb.screenshot(p_tmp)
            if (uaf.training_screen_evidence(p_tmp)["is_training"]
                    or uaf.find_confirm(p_tmp) is not None):
                ok_back = True
                break
            time.sleep(1.5)
        if not ok_back:
            print("[stop] 改训练时没回到训练界面，停手")
            return 3
        shot = p_tmp
    if action == "外出":
        # 外出**不是**「点一下 → 绿色 OK」那种（那是休息的形态）。外出的真实流程是：
        # 主界面「外出」→ 选人面板（标题「外出」/友人名/「事件進度」五支箭头）→ 点友人那一行
        # → 「外出确认」弹窗 → 绿色「確定」→ 事件/剧情 → 回主界面。
        # 抄 MaaUma `core/larc_outing_reader.py`，流程在 tools/do_outing.py（自己会回主界面）。
        used = int(state.get("lianghua_outgoingUsed") or 0)
        if used >= 5:
            # 2026-12-15 turn 42：友人 5 段外出事件全部看完后，选人面板没有可确认的事件，
            # do_outing 会「点了选人没反应 → 停手」。这种回合直接改走最高训练格。
            print(f"[outing] 友人事件进度 {used}/5 已全部看完 → 改走最高训练格")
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
            print(f"  改练「{action}」（无 行最高分 {best_val}）")
            adb.tap(*BACK_BTN, settle=1.6)
            p_tmp = IMG / "exec_outing_fallback.png"
            adb.screenshot(p_tmp)
            for _ in range(3):
                if uaf.at_home(p_tmp):
                    break
                adb.tap(*BACK_BTN, settle=1.6)
                adb.screenshot(p_tmp)
            adb.tap(360, 1002, settle=2.5)
            ok_back = False
            for _ in range(4):
                adb.screenshot(p_tmp)
                if (uaf.training_screen_evidence(p_tmp)["is_training"]
                        or uaf.find_confirm(p_tmp) is not None):
                    ok_back = True
                    break
                time.sleep(1.5)
            if not ok_back:
                print("[stop] 改训练时没回到训练界面，停手")
                return 3
            shot = p_tmp
        else:
            print("推荐「外出」→ 走友人外出流程（外出 → 选凉花 → 確定 → 事件）")
            adb.tap(*BACK_BTN, settle=1.6)   # 先回主界面（外出按钮在主界面）
            rc, _ = tool_runner.run_tool(
                [sys.executable, "tools/do_outing.py", "--go"],
                cwd=ROOT,
            )
            if rc != 0:
                print(f"[stop] 外出流程没走通（rc={rc}），停手")
                rec["executed"] = "outing_failed"
                return 3
            rec["executed"] = "outing"
            return 0
    if action == "休息":
        # 弹窗是**延迟出现**的（之前点完立刻找按钮，结果找到了别的东西，休息根本没执行）。
        # 现在：点按钮 → 轮询等「下半屏的绿色 OK」→ 点 OK → 再等「剩餘 N」真的变小。
        name = "休息"
        btn = REST_BTN
        before = stats.remaining_turns(shot)
        print(f"推荐「{name}」→ 退回主界面点{name}（当前剩餘 {before}）")
        adb.tap(*BACK_BTN, settle=1.6)
        adb.tap(*btn, settle=2.0)
        ok_btn = None
        for _ in range(6):
            p2 = IMG / "confirm_dialog.png"
            adb.screenshot(p2)
            ok_btn = uaf.find_green_button(p2)
            if ok_btn is not None:
                break
            time.sleep(1.0)
        if ok_btn is None:
            print(f"[fail] 点{name}后没等到确认弹窗（找不到绿色 OK），停手")
            return 3
        print(f"确认弹窗 OK 在 {ok_btn}")
        adb.tap(*ok_btn, settle=3.0)
        after = None
        p3 = IMG / "confirm_after.png"
        for _ in range(6):
            adb.screenshot(p3)
            after = stats.remaining_turns(p3)
            if before is not None and after is not None and (after < before or (before == 1 and after > before)):
                break
            if uaf.race_day(p3) or uaf.festival_stage(p3) or inherit.is_scene(p3) or uaf.career_end_confirm(p3):
                break
            time.sleep(1.5)
        print(f"{name}后剩餘 {before} → {after}")
        rec["remaining_after"] = after
        if before is not None and after is not None and (after < before or (before == 1 and after > before)):
            print(f"[ok] {name}已执行并消耗回合")
            rec["executed"] = "rest"
            return 0
        # 兜底：休息后会弹事件/剧情或进入比赛日/大会/因子继承，那一屏「剩餘」读不出来或已翻篇。
        if (not uaf.at_home(p3) or uaf.race_day(p3) or uaf.festival_stage(p3)
                or inherit.is_scene(p3) or uaf.career_end_confirm(p3)):
            print(f"[ok] {name}后已离开普通主界面或进入下一阶段 → 按成功处理")
            rec["executed"] = "rest"
            return 0
        print(f"[fail] {name}后回合没变，可能没生效")
        rec["executed"] = "rest_failed"
        return 3
    if action not in ACTION_TO_TILE:
        print(f"推荐是「{action}」，暂不支持（外出走 do_outing、比赛走 do_race）→ 停手")
        return 3

    # 先按面板的相谈建议改变设施颜色，再训练（面板已把相谈后的结果算好了）
    cn_to_cn = {v: k for k, v in COLOR_KEY.items()}
    if pairs:
        print(f"相谈：{decision['consult']} → 需要 {len(pairs)} 次商量：{pairs}")
        adb.tap(*BACK_BTN, settle=1.6)  # 商量在主界面
        if not run_consult_pairs(pairs, cn_to_cn):
            return 3
        # 商量完回训练界面：**先确认在主界面**再点「訓練」（之前直接点，可能点进别的页；
        # 更糟的是判错成主界面后在训练页上点 (360,1002) = 点训练格，点中已选中的格子就直接开练）
        shot2 = IMG / "after_consult.png"
        adb.screenshot(shot2)
        home = False
        for _ in range(3):
            if uaf.at_home(shot2):
                home = True
                break
            print("  商量后不在主界面 → 点「返回」")
            adb.tap(*BACK_BTN, settle=1.8)
            adb.screenshot(shot2)
        if not home:
            print("[stop] 商量后退不回主界面，不敢点「訓練」，停手")
            return 3
        adb.tap(360, 1002, settle=2.5)
        ok = False
        for _ in range(3):
            adb.screenshot(shot2)
            if uaf.training_screen_evidence(shot2)["is_training"] or uaf.find_confirm(shot2):
                ok = True
                break
            time.sleep(1.5)
        if not ok:
            print("[stop] 商量后没回到训练界面，停手")
            return 3
        # **商量会改颜色、也可能改掉「谁被选中」**，所以必须重新截一张，
        # 不能拿商量前那张旧图去找「確定」缎带（旧图里缎带在原来的格子上，直接点等于瞎点）
        shot = IMG / "exec_after_consult.png"
        adb.screenshot(shot)
        print("  商量完重新截图，按新画面找「確定」缎带")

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

    # **训练加成真值**：这一刻选中的就是我们马上要练的那格，属性条上方的两行加成就是真值
    # （第 0 行彩色小圈 + 第 1 行大号橙字，MaaUma 的 gain_rows_total 也是这么相加的）。
    # UmaAi 面板那张表是它自己从「训练等级+卡组」推的，实测系统性偏低（速 40 vs 47、
    # Pt 42 vs 62、耐/根 0 vs 4），所以真值单独读出来存好，供校验/以后直接参与决策。
    try:
        from app.core import gain_truth

        gain_shot = IMG / "exec_gain.png"
        adb.screenshot(gain_shot)
        gains = gain_truth.read(gain_shot)   # 上游 Reader + 本项目字形库兜底（金色胶囊那格）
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

    if args.confirm:
        # 验证方式：**看剩余回合真的少了一格**，而不是「离开训练界面」。
        # 实测坑：点了「確定」之后训练动画播的几秒里，训练页的横幅/格子还在 → 老判据
        # `is_training` 仍然 True，于是被判成「这一下没生效、回合没消耗」，其实回合已经消耗了，
        # 循环那边就会把回合数记歪。
        before_rem = stats.remaining_turns(shot)
        adb.tap(*ribbon, settle=2.0)
        ok = False
        for _ in range(10):
            p2 = IMG / "exec_verify.png"
            adb.screenshot(p2)
            after_rem = stats.remaining_turns(p2)
            if before_rem is not None and after_rem is not None and after_rem < before_rem:
                print(f"剩余回合 {before_rem} → {after_rem}：训练已开始，回合已消耗")
                ok = True
                break
            if not uaf.training_screen_evidence(p2)["is_training"] and uaf.find_confirm(p2) is None:
                print("已离开训练界面：训练已开始，回合已消耗")
                ok = True
                break
            time.sleep(1.5)
        if not ok:
            print("[fail] 点了「確定」20 秒内既没看到剩余回合减少、也没离开训练界面，判为没生效")
            rec["executed"] = "training_unverified"
            return 2
        rec["executed"] = "training"
        rec["tile"] = idx + 1
        rec["remaining_after"] = stats.remaining_turns(IMG / "exec_verify.png")
        # 这一格站着的里面有凉花吗？有就说明「点过一次带她的训练」→ 友人卡阶段升到 3
        try:
            st = json.loads(STATE.read_text(encoding="utf-8"))
            row = (st.get("personDistribution") or [])[idx] or []
            friend_idx = 1  # read_deck 按卡组顺序写 persons，第 2 张就是凉花(30188)
            if friend_idx in row:
                stage = friend.mark_trained_with_friend()
                print(f"[friend] 这格有凉花 → 友人卡阶段 {stage}")
                friend.apply_to_state()
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 友人卡阶段更新失败：{exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
