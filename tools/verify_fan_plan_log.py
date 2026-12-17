"""只读检查新粉丝策略的日志自洽性（可在一局进行中跑）。

检查每条含 execute_turn 记录的：
- 训练分 = 面板所有相谈行（含相谈后）+ 无行里的最高训练分
- 粉丝目标/剩余回合/截止回合 = 当前 turn + 剩余 − 1
- G1 窗口用输入 state 的资质 + 401 场赛程重算
- 决策 mode/want_race 符合用户 2026-12-15 规则
- 计划要跑时，记录是否真的 executed=race（MC 推荐比赛/目标赛日除外）
- 日期以回合号为准（0..71）
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(r"F:\UmaAuto")
sys.path.insert(0, str(ROOT))

from app.core import career_date, fan_plan  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    args = ap.parse_args(argv)
    run_dir = ROOT / "runtime" / "runs" / args.run
    path = run_dir / "turns.jsonl"
    if not path.is_file():
        print("没有 turns.jsonl:", path)
        return 1
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            print("[warn] 最后一行可能正在写，忽略")
    errors: list[str] = []
    warnings: list[str] = []
    checked = 0

    def err(msg):
        errors.append(msg)

    def warn(msg):
        warnings.append(msg)

    for rec in records:
        turn = rec.get("turn")
        prefix = f"回合 {turn}"
        # 日期以回合号为准
        if isinstance(turn, int):
            expect = career_date.date_label(turn)
            if expect and rec.get("date") != expect:
                err(f"{prefix}: date={rec.get('date')!r} 应以回合号为准 {expect!r}")
        ex = rec.get("exec_record") or {}
        fp = ex.get("fan_plan")
        if not isinstance(fp, dict):
            continue
        checked += 1
        fg = ex.get("fan_goal") or {}
        rows = ((ex.get("panel") or {}).get("rows") or [])
        vals = [v for row in rows for v in (row.get("stats") or {}).values() if v is not None]
        max_all = max(vals) if vals else None
        if fp.get("train_score") != max_all:
            err(f"{prefix}: fan_plan.train_score={fp.get('train_score')} 应为全部行最高 {max_all}")
        if ex.get("train_score") != max_all:
            err(f"{prefix}: exec_record.train_score={ex.get('train_score')} 应为全部行最高 {max_all}")
        no_vals = [v for row in rows if row.get("consult") == "无"
                   for v in (row.get("stats") or {}).values() if v is not None]
        no_max = max(no_vals) if no_vals else None
        if ex.get("train_score_no_consult") != no_max:
            err(f"{prefix}: train_score_no_consult={ex.get('train_score_no_consult')} 应为无行最高 {no_max}")

        target = fg.get("target")
        remaining = fg.get("remaining")
        is_fan = bool(fg.get("is_fan")) or target is not None
        if fp.get("active"):
            if not is_fan or target is None or remaining is None or remaining <= 0:
                err(f"{prefix}: fan_plan active 但 fan_goal 不是未达标粉丝目标: {fg}")
                continue
            try:
                tl = int(fp.get("turns_left"))
            except (TypeError, ValueError):
                err(f"{prefix}: fan_plan.turns_left 不是整数: {fp.get('turns_left')!r}")
                continue
            if fp.get("deadline_turn") != int(turn) + tl - 1:
                err(f"{prefix}: deadline_turn={fp.get('deadline_turn')} 应为 {int(turn) + tl - 1}")
            # 重算 G1 窗口
            apt = (ex.get("input_state") or {}).get("aptitude")
            g1_turns = []
            for t in range(int(turn), int(fp.get("deadline_turn")) + 1):
                if fan_plan._g1_on(t, apt):  # noqa: SLF001
                    g1_turns.append(t)
            got = [x.get("turn") for x in (fp.get("g1_turns") or [])]
            if g1_turns != got:
                err(f"{prefix}: fan_plan.g1_turns={got} 重算应为 {g1_turns}")
            current = int(turn) in g1_turns
            later = any(t > int(turn) for t in g1_turns)
            if bool(fp.get("current_is_g1")) != current:
                err(f"{prefix}: current_is_g1={fp.get('current_is_g1')} 重算 {current}")
            if bool(fp.get("later_g1")) != later:
                err(f"{prefix}: later_g1={fp.get('later_g1')} 重算 {later}")
            ts = max_all
            mode = fp.get("mode")
            want = bool(fp.get("want_race"))
            if tl == 1:
                exp_mode, exp_want = "last", True
            elif ts is None:
                exp_mode, exp_want = "wait", False
            elif current:
                exp_mode, exp_want = ("g1", True) if ts <= 100 else ("wait", False)
            elif not g1_turns:
                exp_mode, exp_want = ("fallback", True) if ts <= 70 else ("wait", False)
            else:
                exp_mode, exp_want = "wait", False
            if (mode, want) != (exp_mode, exp_want):
                err(f"{prefix}: mode/want=({mode},{want}) 应为 ({exp_mode},{exp_want})"
                    f" ts={ts} current_g1={current} later_g1={later} tl={tl}")
            # 计划要跑时是否真的跑了（MC 推荐比赛/目标赛日不在本计划管辖）
            executed = rec.get("executed")
            action = rec.get("action")
            if want and executed != "race" and action != "比赛":
                warn(f"{prefix}: fan_plan 要跑比赛，但 executed={executed!r} action={action!r}"
                     "（可能当天没有符合规则的场次）")
            if not want and executed == "race" and action != "比赛" and rec.get("status") != "race":
                warn(f"{prefix}: fan_plan 不打算跑，但 executed=race action={action!r}")
        else:
            if fp.get("want_race"):
                err(f"{prefix}: fan_plan inactive 但 want_race=True")
            if fp.get("mode") != "inactive":
                err(f"{prefix}: fan_plan inactive 但 mode={fp.get('mode')!r}")

    print(f"记录 {len(records)} 条，含 fan_plan 的 {checked} 条")
    print(f"errors: {len(errors)}  warnings: {len(warnings)}")
    for e in errors[:30]:
        print("  [ERR]", e)
    for w in warnings[:30]:
        print("  [warn]", w)
    print("RESULT:", "FAIL" if errors else "PASS")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
