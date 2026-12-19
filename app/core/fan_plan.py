"""粉丝目标比赛计划（用户 2026-12-15 规则）。

只负责「粉丝目标期间什么时候该去跑比赛」，不负责挑哪一场（挑场次仍走 do_race --pick，
并在那里按隐藏事件优先）。规则：

* 当前目标卡是「累積 N 名粉絲」且还没达标；「剩餘 T 回合」是当前目标的截止倒计时；
  截止回合 = 当前 turn + T - 1；最后回合 = T == 1。
* 训练分 = UmaAi 输出的**所有相谈行（包括相谈后）和「无」行的最高训练分**；
  execute_turn 里算出后传进来（不是旧规则里「无」行的最高分）。
* 从当前回合到截止回合，用赛程表找 grade=G1、场地/距离资质≥C 的场次（用户口径：
  不做性别/年龄过滤）。窗口内有 G1 时：
    - 当前回合是 G1 且训练分 ≤100 → 跑；
    - 当前回合是 G1 但训练分 >100 → 等后面的 G1；
    - 当前回合不是 G1 → 等窗口里的 G1。
* 窗口内没有 G1（或已经过了最后一个 G1）时：
    - 训练分 ≤70 → 跑；
    - 否则等最后回合。
* 到截止的最后回合（T == 1）还没达标 → 一定跑（不管训练分、不管有没有 G1）。
* 粉丝达标/当前目标不是粉丝目标 → 不触发。

旧的「比赛权重 - 无行最高训练分 < 20 就跑」已按用户要求取消；UmaAi 面板 MC 直接推荐
「比赛」仍然保留（由 execute_turn 处理）。
"""

from __future__ import annotations

from app.core import races


def date_for_turn(turn: int | None) -> dict | None:
    """0 基回合 → 赛程表日期（year_index 1/2/3 = 新/經典/資深級）。"""
    if turn is None:
        return None
    try:
        turn = int(turn)
    except (TypeError, ValueError):
        return None
    # 0..23 新手級、24..47 經典級、48..71 資深級；72+ 是 URA 阶段，赛程表没有。
    if turn < 0 or turn > 71:
        return None
    return {
        "year_index": turn // 24 + 1,
        "month": (turn % 24) // 2 + 1,
        "half": "first" if turn % 2 == 0 else "second",
    }


def _g1_on(turn: int, aptitude: dict | None, *, floor: str = "C") -> list[dict]:
    if not aptitude:
        return []
    d = date_for_turn(turn)
    if not d:
        return []
    cands = races.for_date(**d)
    ok = races.pick(cands, aptitude, floor=floor)          # 跳 OP、场地/距离都要 ≥ floor
    return [r for r in ok if r.get("grade") == "G1"]


def _race_brief(r: dict) -> dict:
    return {
        "race_id": r.get("race_id"),
        "source_name": r.get("source_name"),
        "name_cn": r.get("name_cn"),
        "grade": r.get("grade"),
        "surface": r.get("surface"),
        "distance_m": r.get("distance_m"),
        "date": r.get("career_time"),
    }


def make_plan(turn, turns_left, train_score, aptitude, fan_goal, *, config: dict | None = None) -> dict:
    """返回可 JSON 序列化的计划/决策，供 execute_turn 落日志（支持动态策略配置覆盖）。"""
    cfg = config if isinstance(config, dict) else {}
    fan_enabled = bool(cfg.get("fan_enabled", True))
    g1_thresh = int(cfg.get("g1_thresh", 100))
    fallback_thresh = int(cfg.get("fallback_thresh", 70))
    last_turn_must = bool(cfg.get("last_turn_must", True))
    last_turn_window = max(1, int(cfg.get("last_turn_window", 1)))
    min_apt = str(cfg.get("min_apt") or "C").strip().upper()

    fg = fan_goal or {}
    target = fg.get("target")
    remaining = fg.get("remaining")
    is_fan = bool(fg.get("is_fan")) or target is not None

    plan: dict = {
        "active": False,
        "want_race": False,
        "mode": "inactive",
        "reason": "",
        "turn": turn,
        "turns_left": turns_left,
        "deadline_turn": None,
        "train_score": train_score,
        "train_score_threshold_g1": g1_thresh,
        "train_score_threshold_fallback": fallback_thresh,
        "last_turn_must": last_turn_must,
        "last_turn_window": last_turn_window,
        "min_apt": min_apt,
        "fan_goal": {"is_fan": is_fan, "target": target, "remaining": remaining},
        "g1_turns": [],
        "current_is_g1": False,
        "later_g1": False,
        "race_rule": "fan_plan_v1",
    }

    if not fan_enabled:
        plan["reason"] = "粉丝策略已在配置中关闭"
        return plan
    if not is_fan:
        plan["reason"] = "当前目标不是累积粉丝目标"
        return plan
    if target is None or remaining is None:
        plan["reason"] = "粉丝目标读不到 target/还差人数"
        return plan
    if remaining <= 0:
        plan["reason"] = "粉丝目标已达标"
        return plan
    try:
        tl = int(turns_left)
    except (TypeError, ValueError):
        plan["reason"] = "剩余回合读不到"
        return plan
    if tl < 1:
        plan["reason"] = "剩余回合 <1"
        return plan

    deadline = int(turn) + tl - 1
    plan["active"] = True
    plan["mode"] = "wait"
    plan["deadline_turn"] = deadline
    plan["turns_left"] = tl

    g1_turns = []
    for t in range(int(turn), deadline + 1):
        g1 = _g1_on(t, aptitude, floor=min_apt)
        if g1:
            g1_turns.append({
                "turn": t,
                "date": date_for_turn(t),
                "races": [_race_brief(r) for r in g1],
            })
    plan["g1_turns"] = g1_turns
    current_is_g1 = any(x["turn"] == int(turn) for x in g1_turns)
    later_g1 = any(x["turn"] > int(turn) for x in g1_turns)
    plan["current_is_g1"] = current_is_g1
    plan["later_g1"] = later_g1

    # 截止窗口内必跑（默认最后 1 回合无条件跑）
    if last_turn_must and tl <= last_turn_window:
        plan.update(want_race=True, mode="last",
                    reason=f"处于粉丝目标截止窗口（剩余 {tl} ≤ {last_turn_window} 回合）且未达标 → 直接跑比赛")
        return plan
    if train_score is None:
        plan["reason"] = "训练分读不到 → 不跑，继续听 UmaAi"
        return plan

    if current_is_g1:
        if train_score <= g1_thresh:
            plan.update(want_race=True, mode="g1",
                        reason=f"本回合有可跑 G1，训练分 {train_score} ≤{g1_thresh} → 跑比赛")
        elif later_g1:
            plan["reason"] = (f"本回合 G1 但训练分 {train_score} >{g1_thresh}，后面还有 G1 → 等后面的 G1")
        else:
            plan["reason"] = (f"本回合 G1 但训练分 {train_score} >{g1_thresh}，后面没有 G1 → "
                              f"进入 ≤{fallback_thresh} 兜底/最后回合")
        return plan

    if not g1_turns:
        if train_score <= fallback_thresh:
            plan.update(want_race=True, mode="fallback",
                        reason=f"窗口内没有可跑 G1，训练分 {train_score} ≤{fallback_thresh} → 跑比赛")
        else:
            plan["reason"] = (f"窗口内没有可跑 G1，训练分 {train_score} >{fallback_thresh} → "
                              f"等 ≤{fallback_thresh} 的回合/最后回合")
        return plan

    plan["reason"] = "窗口内还有 G1 回合 → 等 G1 回合"
    return plan
