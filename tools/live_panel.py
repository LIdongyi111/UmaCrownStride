"""实时面板：截图 → 读数值 → 写 thisTurn.json → 让 UmaAi 算 → 把它自己的五列面板打出来。

用法:
    python tools/live_panel.py                  # 现截一张，算一轮
    python tools/live_panel.py --uaf            # 顺便读五格颜色 + 15 个竞技等级（点一次 i 按钮）
    python tools/live_panel.py --watch 30       # 每 30 秒一轮（UmaAi 只启动一次，第二轮起更快）
    python tools/live_panel.py runtime/img/now.png --turn 1
    python tools/live_panel.py --window         # 让 UmaAi 在独立可见窗口里跑，脚本只写状态（读不到输出）
    python tools/live_panel.py --no-shot        # 不截图，直接用 runtime/state.json 里现成的状态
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
from app.core.ocr import numbers_in
from app.core.umaai import STATE as UMA_STATE
from app.core.umaai import Panel, UmaAi, launch_visible, write_state

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img" / "live.png"
STATE_FILE = ROOT / "runtime" / "state.json"
PANEL_TXT = ROOT / "runtime" / "panel.txt"

# 720x1280 下的读取框（交接文档「关键坐标」）
VALUE_BOX = (55, 846, 665, 884)
LIMIT_BOX = (55, 880, 665, 908)
SKILL_BOX = (600, 840, 700, 900)

STAT_NAMES = ("速度", "持久力", "力量", "意志力", "智力")


def load_state() -> dict:
    """读我们的状态底座；第一次跑就从 UmaAi 现有的 thisTurn.json 抄一份当模板。"""
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    if not UMA_STATE.exists():
        raise SystemExit(f"没有状态底座：{STATE_FILE} 和 {UMA_STATE} 都不存在")
    state = json.loads(UMA_STATE.read_text(encoding="utf-8"))
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[init] 用 {UMA_STATE.name} 生成了状态底座 {STATE_FILE}")
    return state


def read_screen(shot: Path, state: dict) -> dict:
    """把训练界面上的数字填进状态，返回新的 state。"""
    vals = numbers_in(shot, VALUE_BOX, scale=2)[:5]
    lims = numbers_in(shot, LIMIT_BOX, scale=2)[:5]
    pts = numbers_in(shot, SKILL_BOX, scale=2)

    state = dict(state)
    if len(vals) == 5:
        state["fiveStatus"] = vals
    else:
        print(f"[warn] 属性行只读到 {len(vals)} 个数字：{vals}")
    if len(lims) == 5:
        state["fiveStatusLimit"] = lims
    else:
        print(f"[warn] 上限行只读到 {len(lims)} 个数字：{lims}")
    if pts:
        state["skillPt"] = pts[0]
    else:
        print("[warn] 技能Pt 没读到，沿用旧值")
    return state


def show(panel: Panel, shot: Path | None, state: dict, elapsed: float) -> None:
    """打印 UmaAi 原样面板（有终端颜色就带色）+ 一行结论。"""
    if shot:
        print(f"\033[90m界面 {vision.classify(vision.load(shot))} · {shot.name} · "
              f"turn {state.get('turn')} · {elapsed:.1f}s\033[0m")
    if panel.lines:
        body = panel.text if sys.stdout.isatty() else panel.plain
        print(body)
        PANEL_TXT.write_text(panel.plain, encoding="utf-8")
    else:
        print("[error] 没收到面板，看看 F:\\UmaAuto\\runtime\\umaai.log")
        return
    if panel.ok:
        rec = panel.mc or panel.nn
        consult = "" if not rec or rec.consult in (None, "无") else f"（相谈 {rec.consult}）"
        print(f"\n>>> 推荐：{rec.action if rec else '?'}{consult} · 评分 {panel.score}"
              f"（乐观+{panel.optimistic}） · 本局 {panel.luck} · 回合 {panel.turn}/{panel.total_turns}")
        print(f">>> 体力：当前 {state.get('vital')}/{state.get('maxVital')}"
              f"（训练后会降到面板里那一列的数字）")
        if panel.levels and not panel.levels_ok:
            print(f"[warn] 三色等级和与合計不符：{panel.level_totals} vs {panel.levels}")
    else:
        print("[error] 面板解析不完整（缺评分或回合），UmaAi 可能判定状态不合法，看 lastError.json")


def apply_uaf(state: dict, shot: Path, adb: Adb | None, panel: Path | None) -> dict:
    """把训练格颜色 + 15 个竞技等级读进状态（UAF 专属字段）。"""
    sel = uaf.selected_tile(shot)
    colors = uaf.read_tile_colors(shot, sel)
    print("[uaf] 选中 " + (uaf.TILE_NAME[sel] if sel is not None else "?") + " · 五格 "
          + " ".join(f"{uaf.TILE_NAME[i]}:{uaf.COLOR_CN.get(c, '?')}" for i, c in enumerate(colors)))
    if all(colors):
        state["uaf_trainingColor"] = [uaf.COLORS.index(c) + 1 for c in colors]
    # 颜色以 tools/read_placement.py（逐格点选读横幅）为准；这里读不全就别覆盖
    else:
        print("[warn] 有格子颜色没认出来，uaf_trainingColor 保持原值")

    if panel is not None:
        levels = uaf.read_levels(panel)
    elif adb is not None:
        levels = uaf.read_levels_live(adb, shot.parent / "uaf_panel.png")
    else:
        return state

    if all(levels[c]["ok"] for c in uaf.COLORS):
        state["uaf_trainingLevel"] = uaf.flatten(levels)
        print("[uaf] " + " / ".join(f"{uaf.COLOR_CN[c]} Lv{sum(levels[c]['levels'])}" for c in uaf.COLORS)
              + f" = {state['uaf_trainingLevel']}")
    else:
        print(f"[warn] 等级没读全，保持原值：{ {c: levels[c]['levels'] for c in uaf.COLORS} }")
    return state


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="UmaAi 实时面板")
    ap.add_argument("image", nargs="?", help="用现成截图，不给就现截")
    ap.add_argument("--turn", type=int, help="覆盖回合数（0 基）")
    ap.add_argument("--watch", type=float, metavar="秒", help="循环刷新")
    ap.add_argument("--window", action="store_true", help="UmaAi 跑在独立可见窗口，只写状态")
    ap.add_argument("--no-shot", action="store_true", help="不截图，直接用状态文件算")
    ap.add_argument("--uaf", action="store_true", help="顺便读训练格颜色与 15 个竞技等级（会点 i 按钮）")
    ap.add_argument("--panel", type=Path, help="用现成的競技類別詳情面板截图（配 --image 用，不点屏幕）")
    ap.add_argument("--keep", action="store_true", help="结束后不关 UmaAi 进程")
    args = ap.parse_args(argv)

    state = load_state()
    if args.turn is not None:
        state["turn"] = args.turn
    state.setdefault("turn", 0)

    if args.window:
        launch_visible()
        shot = None
        if not args.no_shot:
            shot = Path(args.image) if args.image else IMG
            if args.image is None:
                Adb(AdbConfig()).screenshot(shot)
            state = read_screen(shot, state)
        STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        write_state(state)
        print("[window] UmaAi 已在独立窗口启动，看那个窗口；脚本只负责写状态")
        print(json.dumps({k: state[k] for k in ("turn", "fiveStatus", "skillPt")}, ensure_ascii=False))
        return 0

    ai = UmaAi()
    try:
        while True:
            shot = None
            adb = None
            if not args.no_shot:
                shot = Path(args.image) if args.image else IMG
                if args.image is None:
                    adb = Adb(AdbConfig())
                    adb.screenshot(shot)
                state = read_screen(shot, state)
                if args.uaf or args.panel:
                    state = apply_uaf(state, shot, adb, args.panel)
                saved = glyphs.capture_remaining(shot, state.get("turn"))
                if saved.exists():
                    print(f"[glyph] 存了一张「剩餘」样本：{saved.name}")
                v = stats.vital(shot)
                if v["ok"]:
                    mx = int(v.get("max") or state.get("maxVital") or 100)
                    state["maxVital"] = mx
                    state["vital"] = int(round(v["value"] * mx / 100))
                    print(f"[vital] 当前体力 {v['value']}% · 训练后 {v['after']}% "
                          f"(normal={v['normal']} cost={v['cost']} recov={v['recovery']})")
                else:
                    print(f"[warn] 体力条没量出来（{v.get('why')}），沿用旧值")
                m = stats.motivation(shot)
                if m["ok"]:
                    state["motivation"] = m["level"]
                    print(f"[mood] 干劲 {m['name']}（H={m['hue']}）")
                else:
                    print("[warn] 干劲标签没认出来，沿用旧值")
                badge = uaf.read_consult_times(shot)
                badge_ok = badge["ok"]
                if badge_ok:
                    consult.adopt(badge["value"])  # 读到了就以角标为准
                    print(f"[consult] 角标读到 {badge['value']} 次（字形分 {badge['score']}）")
                else:
                    print(f"[warn] 商量角标没读出来（rect={badge['rect']}），沿用账本值")
                state["uaf_xiangtanRemain"] = consult.remaining()
                # 激化每回合都要重读：磁盘上那份经常是旧的（只有 execute_turn 在内存里算过），
                # 不读就会把错的 uaf_buffActivated / uaf_buffNum 送给 UmaAi。
                buffs = uaf.read_buffs(shot)
                state["uaf_buffActivated"] = [1 if buffs[c]["active"] else 0 for c in uaf.COLORS]
                state["uaf_buffNum"] = [int(buffs[c]["num"] or 0) for c in uaf.COLORS]
                print("[buff] 激化 activated="
                      + str(state["uaf_buffActivated"]) + " num=" + str(state["uaf_buffNum"]))
            else:
                badge_ok = False
            STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

            t0 = time.time()
            panel = ai.analyze(state)
            # 「换半年清零」只是**角标读不出来时的兜底**：角标是屏幕上的真值，
            # 让它去覆盖会把读到的 1 次又算回 3 次（实测踩过）。
            if panel.date and not badge_ok:
                consult.update_label(panel.date)
            show(panel, shot, state, time.time() - t0)
            if not args.watch:
                return 0 if panel.ok else 1
            time.sleep(max(0.0, args.watch - (time.time() - t0)))
    except KeyboardInterrupt:
        return 0
    finally:
        if not args.keep:
            ai.stop()


if __name__ == "__main__":
    raise SystemExit(main())
