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
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import consult_choice, events, fan_goal, friend, inherit, stats, uaf, vision
from app.core.runlog import RunLog, git_rev
from app.core.adb import Adb, AdbConfig

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"
TRAIN_BTN = (360, 1002)
SETTLE = 2.0


def run(cmd: list[str]) -> int:
    return subprocess.run(cmd, cwd=str(ROOT), check=False).returncode


def run_tee(cmd: list[str]) -> tuple[int, str]:
    """跑子进程，**把它的输出原样打出来**，同时把文本返回给本函数做摘要。

    为什么不用 `run()` 直接继承 stdout：用户 2026-12-13 要求「每回合读到了什么都写出来」，
    摘要要按回合聚合成一段（读数 / 五维 / 站位 / 推荐 / 商量 / 真值 / 事件），
    所以子进程的输出得先经过我们手里。
    """
    proc = subprocess.run(cmd, cwd=str(ROOT), check=False, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    text = (proc.stdout or "") + (proc.stderr or "")
    if text:
        print(text.rstrip())
    return proc.returncode, text


def screen_date(shot_path: Path) -> str:
    """读左上那行日期（「資深級 2月前半」）。复用 read_uaf_wins 里已经验证过的 OCR。"""
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        from read_uaf_wins import date_text  # noqa: PLC0415 —— 复用现成实现

        return date_text(shot_path) or "?"
    except Exception:  # noqa: BLE001 —— 读不到日期不该挡住主流程
        return "?"


_RE_ADVICE = re.compile(r"UmaAi 推荐：(\S+)（NN 相谈 (\S+) / MC 相谈 (\S+)）· 评分 ([\d.]+)")
_RE_PICK = re.compile(r"相谈决策：([^（\s]+)")
_RE_AVG = re.compile(r"平均分：(.+)$", re.M)
_RE_CONSULT_DONE = re.compile(r"商量生效：(\d+) → (\d+)")
_RE_GAIN = re.compile(r"游戏真值（两行相加）：(.+)$", re.M)
_RE_FIVE = re.compile(r"五维 \[([\d, ]+)\]")
_RE_TAPED = re.compile(r"当前选中的是别的格（缎带在 x=(\d+)）")
_RE_LV_TOT = re.compile(r"uaf_trainingLevel = 蓝Lv(\d+) / 红Lv(\d+) / 黄Lv(\d+)")


def tie_note(avg_text: str) -> str:
    """两种**单次**商量方案贴脸时给一行提示（用户 2026-12-13 定的：保持现状 + 标出来）。

    实测（同一份 state 反复问）：蓝->黄 与 黄->蓝 的分数在 90~155 之间跳，两种方向都会赢
    （新进程 3 次里 2:1、同进程 3 次全是另一边）。差 <20 分时「选谁」纯属抽样噪声，
    所以摘要里必须写出来，免得看日志的人以为方向读反了。
    """
    scores: dict[str, float] = {}
    for tok in (avg_text or "").split():
        if ":" in tok:
            k, v = tok.split(":", 1)
            try:
                scores[k] = float(v)
            except ValueError:
                continue
    singles = {k: v for k, v in scores.items()
               if k in consult_choice.SINGLE or k == consult_choice.NONE}
    if len(singles) < 2:
        return ""
    top = sorted(singles.items(), key=lambda kv: kv[1], reverse=True)[:2]
    gap = top[0][1] - top[1][1]
    if gap >= consult_choice.MARGIN:
        return ""
    return (f"  ⚠️ 贴脸：{top[0][0]} {top[0][1]:.0f} vs {top[1][0]} {top[1][1]:.0f}"
            f"（差 {gap:.0f} < {consult_choice.MARGIN}）→ 方向由抽样噪声决定，不是读反")


def build_digest(turn: int, date: str, readout: dict, place_text: str, exec_text: str,
                 event_note: str, counts: str, vital: float | None) -> str:
    """把这一回合「读到了什么 + 干了什么」压成一段给人看（同时追加到 runtime/turns.md）。"""
    cn = {1: "蓝", 2: "红", 3: "黄"}
    names = ["速", "耐", "力", "根", "智"]
    colors = readout.get("uaf_trainingColor") or []
    color_line = " ".join(f"{n}{cn.get(c, '?')}" for n, c in zip(names, colors)) or "?"
    dist = readout.get("personDistribution") or []
    def _heads(row: list) -> str:
        row = [p for p in (row or []) if p != -1]
        return ",".join(map(str, row)) if row else "空"

    heads = " / ".join(f"{n}={_heads(row)}" for n, row in zip(names, dist)) or "?"
    persons = readout.get("persons") or []
    hint = [i for i, p in enumerate(persons) if p.get("isHint")]
    bond = {i: p.get("friendship") for i, p in enumerate(persons) if (p.get("friendship") or 0) > 0}
    levels = readout.get("uaf_trainingLevel") or []
    lv = _RE_LV_TOT.search(place_text)
    # 五维只有 execute_turn 在内存里读过（不落盘），所以优先用它的 stdout
    if m := _RE_FIVE.search(exec_text):
        five = [int(x) for x in m.group(1).replace(" ", "").split(",") if x]
    else:
        five = readout.get("fiveStatus") or []

    rows = [f"---------------- 回合 {turn}（{date}） ----------------",
            f"  读数：{counts} · 技能Pt {readout.get('skillPt', '?')}"
            + (f" · 体力 {vital:.1f}%" if vital is not None else ""),
            f"  五维：{'/'.join(map(str, five)) if five else '?'}（总 {sum(five) if five else '?'}）",
            f"  等级：{('蓝%s 红%s 黄%s' % lv.groups()) if lv else '?'}"
            f"（15 格 {'/'.join(map(str, levels)) if levels else '?'}）",
            f"  颜色：{color_line}    站位：{heads}    hint={hint}",
            f"  羁绊：{bond}"]
    if m := _RE_ADVICE.search(exec_text):
        rows.append(f"  UmaAi：推荐 {m.group(1)} · NN 相谈 {m.group(2)} · MC 相谈 {m.group(3)}"
                    f" · 评分 {m.group(4)}")
    if m := _RE_PICK.search(exec_text):
        avg = _RE_AVG.search(exec_text)
        rows.append(f"  相谈决策：{m.group(1)}" + (f"   采样均分 {avg.group(1).strip()}" if avg else ""))
        if avg and m.group(1) != consult_choice.NONE:
            note = tie_note(avg.group(1))
            if note:
                rows.append(note)
    if m := _RE_CONSULT_DONE.search(exec_text):
        rows.append(f"  商量：账本 {m.group(1)} → {m.group(2)}")
    if m := _RE_GAIN.search(exec_text):
        rows.append(f"  训练真值：{m.group(1).strip()}")
    rows.append("  执行：" + ("点了别的格再按缎带" if _RE_TAPED.search(exec_text) else "缎带已在本格，直接点"))
    rows.append(f"  事件：{event_note}")
    return "\n".join(rows)


def report(block: str) -> None:
    """打到控制台 + 追加进 runtime/turns.md（用户要「每回合读到了什么」都能回看）。"""
    print(block)
    try:
        with (ROOT / "runtime" / "turns.md").open("a", encoding="utf-8") as fh:
            fh.write(block + "\n\n")
    except OSError as exc:  # noqa: BLE001
        print(f"[warn] 写 turns.md 失败：{exc}")


def persist_next_turn(turn: int, fallback: dict, state_file: Path | None = None) -> dict:
    """把「下一回合」写进 state.json，**并保留磁盘上已有的一切**。

    ⚠️ 实测坑（2026-12-13）：原来直接写内存里那份（启动时的快照），会把 read_placement
    每回合刚写进去的站位/颜色/15 级等级/激化/技能Pt 整份覆盖掉——实测把刚读到的
    skillPt 875 写回成 847、五维写回几小时前的值，害得后续按 state 读数的工具全拿错数。
    execute_turn 本身不写 state（它只写 gains.json），所以这里必须先读盘、只改 turn。

    ⚠️ **不要再顺手同步 `thisTurn.json`**（2026-12-13 用户反馈"每回合还是给 UmaAi 传两次"）：
    `execute_turn` 里 `ai.analyze()` 已经写过一次 thisTurn.json 了（那是 UmaAi 真正需要的那次），
    这里再 `write_state()` 一次会让 UmaAi **白白重算一整个面板**（多 8 秒，日志里就是两段面板）。
    用户要的是「一回合只传一次」→ 这里只写 state.json。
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


def await_stage(adb: Adb, seconds: float = 6.0) -> bool:
    """回合刚结束的那几秒，大会舞台页是**淡入**的；给一点时间，别急着去点「訓練」。"""
    end = time.time() + seconds
    while True:
        p = shot(adb, "loop_stage.png")
        if uaf.festival_stage(p):
            return True
        if time.time() >= end:
            return False
        time.sleep(1.5)


def clear_blockers(adb: Adb, py: str, probe: Path | None = None,
                   allow_race: bool = True) -> tuple[bool, Path, str]:
    """把「挡在训练门口」的页面先处理掉，返回 (能不能继续, 最新截图, 刚做了什么)。

    `acted` 只有两种：`""` / `"race"`（比赛自己消耗了 1 回合，调用方要把回合数记对）。

    2026-12-13 之前这三件事都得手动跑，主循环遇到就 `return 3` 停手：
      1. **「可商量！」弹窗**（大会结束/半年刷新后弹）——`at_home` 这时只有 0.842，
         主循环会以为「既不是主界面也不是训练界面」直接停手；它也没有绿色按钮。
      2. **U.A.F. 大会舞台页**（回合结束后自动弹，**不消耗回合**）→ `tools/do_uaf.py --go`。
      3. **比赛日主界面**（没有「訓練/休息」，右下是「競賽+上場」）→ `tools/do_race.py --go`，
         比赛**消耗 1 回合**（这个由调用方处理回合数）。
    """
    p = probe or shot(adb, "loop_blocker.png")
    inherit_count = 0
    for _ in range(10):
        # **因子繼承过场**（經典級/資深級 4月前半）：抄 MaaUma —— 点 (360,1047) 推进，
        # 不是点 SKIP（2026-12-14 实测：点 SKIP 只会在 on/off 之间来回拨，画面不动）。
        if inherit.is_scene(p):
            if inherit_count >= 6:
                print("[stop] 因子繼承过场点了 6 次还没过，停手等用户")
                return False, p, ""
            inherit_count += 1
            pt = inherit.advance_point()
            print(f"[inherit] 因子繼承过场 → 点 {pt}（第 {inherit_count} 次）")
            adb.tap(*pt, settle=2.2)
            p = shot(adb, "loop_blocker.png")
            continue
        if uaf.consultable_popup(p):
            print("[popup] 「可商量！」弹窗 → 点關閉(360,835)")
            adb.tap(360, 835, settle=2.0)
            p = shot(adb, "loop_blocker.png")
            continue
        if uaf.festival_stage(p):
            print("[uaf] 大会舞台页 → tools/do_uaf.py --go（大会不消耗回合）")
            rc = run([py, "tools/do_uaf.py", "--go"])
            if rc != 0:
                print(f"[stop] 大会没走完（rc={rc}）")
                return False, p, ""
            # 顺手把三色累计優勝写回 state：`uaf_winHistory` 是 UmaAi 算「训练效果提升档位」的输入。
            # 这个工具自己会核对横条颜色 + 关掉面板；写不成（历史有部分失手时它拒写）只 warn。
            rc2 = run([py, "tools/read_uaf_wins.py", "--write"])
            if rc2 != 0:
                print(f"[warn] read_uaf_wins 没写成功（rc={rc2}），不影响继续跑")
            p = shot(adb, "loop_blocker.png")
            continue
        # 比赛日主界面的「競賽」按钮带呼吸光效：某些帧 home_race_btn 只到 0.73 → race_day() 误判 False，
        # 于是主循环去点「訓練」（比赛日没有训练按钮）→ 卡在 ensure_training（2026-12-14 回合 47 实测）。
        # 这里在 at_home 成立时多截两帧再判一次。
        if allow_race and uaf.at_home(p) and not uaf.race_day(p):
            for _ in range(3):
                time.sleep(1.2)
                p = shot(adb, loop_blocker.png)
                if uaf.race_day(p):
                    break
        if allow_race and uaf.race_day(p):
            print("[race] 比赛日主界面 → tools/do_race.py --go（比赛消耗 1 回合）")
            rc = run([py, "tools/do_race.py", "--go"])
            if rc != 0:
                print(f"[stop] 比赛没走完（rc={rc}）")
                return False, p, ""
            p = shot(adb, "loop_blocker.png")
            return True, p, "race"
        # 回合刚结束的那几秒：舞台页还在淡入 → 等一下再看一眼
        if not allow_race and (uaf.at_home(p) or uaf.consultable_popup(p)) and await_stage(adb, 4.0):
            continue
        return True, p, ""
    return True, p, ""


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
        # 大会舞台页 / 比赛日主界面 / 「可商量！」弹窗 也都不是事件对话框。
        # ⚠️ 尤其是舞台页：它右下角就是 ☰ 選單，误走「无选项剧情」分支会往 (655,1215) 连点 6 次。
        if uaf.festival_stage(p) or uaf.race_day(p) or uaf.consultable_popup(p):
            return {}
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
        return "无"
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
                return f"无选项剧情「{info.get('title')}」翻页完成"
        print("[event] 点了 6 次还在剧情里，停手")
        return f"无选项剧情「{info.get('title')}」点了 6 次还没翻完"
    x, y = opts[0]["center"]
    print(f"[event] {info.get('title')!r} → 默认选第一个：{opts[0].get('text')!r} @ ({x},{y})")
    adb.tap(x, y, settle=2.5)
    return f"「{info.get('title')}」→ 选第一个「{opts[0].get('text')}」"


RETRIES = 3          # 同一回合最多重试几次（2026-12-14 用户定：3 次，超过就停手等人）


def collect_record(turn: int, status: str, probe: Path, state: dict, place_text: str,
                   exec_text: str, event_note: str, counts: tuple, runlog, extra: dict | None = None) -> dict:
    """把「这一回合读到了什么 + 干了什么」拼成一条完整记录（写进 turns.jsonl）。"""
    try:
        readout = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        readout = dict(state)
    try:
        ex = json.loads((ROOT / "runtime" / "last_exec.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        ex = {}
    rem, uaf_left = counts
    rec: dict = {
        "turn": turn,
        "date": screen_date(probe),
        "remaining": rem,
        "uaf_left": uaf_left,
        "status": status,
        "elapsed_note": None,
        # ---- 读数层（来自 read_placement 落盘的 state.json）----
        "colors": readout.get("uaf_trainingColor"),
        "personDistribution": readout.get("personDistribution"),
        "persons": [{"id": i, "friendship": p.get("friendship"), "isHint": p.get("isHint"),
                     "isCard": p.get("isCard"), "cardID": p.get("cardID")}
                    for i, p in enumerate(readout.get("persons") or [])],
        "levels": readout.get("uaf_trainingLevel"),
        "consult_stock": readout.get("uaf_xiangtanRemain"),
        "skillPt": readout.get("skillPt"),
        "buff_active": readout.get("uaf_buffActivated"),
        "buff_num": readout.get("uaf_buffNum"),
        # ---- 决策/执行层（来自 execute_turn 落盘的 last_exec.json）----
        "five": ex.get("five"),
        "vital": ex.get("vital"),
        "action": ex.get("action"),
        "score": ex.get("panel_score"),
        "nn": (ex.get("panel") or {}).get("nn"),
        "mc": (ex.get("panel") or {}).get("mc"),
        "consult_rows": (ex.get("panel") or {}).get("rows"),
        "level_totals": (ex.get("panel") or {}).get("level_totals"),
        "attr_sum": (ex.get("panel") or {}).get("attr_sum"),
        "panel_pt": (ex.get("panel") or {}).get("pt"),
        "consult_decision": ex.get("consult_decision"),
        "consult_pairs": ex.get("consult_pairs"),
        "executed": ex.get("executed"),
        "tile": ex.get("tile"),
        "gain_truth": ex.get("gain_truth"),
        "gain_rows": ex.get("gain_rows"),
        "input_state": ex.get("input_state"),
        "remaining_before_exec": ex.get("remaining_before"),
        "remaining_after_exec": ex.get("remaining_after"),
        "exec_elapsed_s": ex.get("elapsed_s"),
        "event": event_note,
        "warnings": [],
        "screenshots": {},
        "raw_panel": None,
    }
    if extra:
        rec.update(extra)
    # UmaAi 原始面板全文
    if ex.get("panel_lines"):
        rec["raw_panel"] = runlog.panel(turn, ex["panel_lines"])
    # 截图：5 个训练格 + 商量后的训练 + （比赛/大会页）——用户 2026-12-14 指定的三档
    shots: dict[str, str] = {}
    for name in ("place_selected", "tile0", "tile1", "tile2", "tile3", "tile4",
                 "exec_after_consult", "exec_gain", "exec_before",
                 "race_2_list", "race_4_preview", "race_6_running", "race_7_after"):
        rel = runlog.shot(turn, IMG / f"{name}.png", name)
        if rel:
            shots[name] = rel
    rec["screenshots"] = shots
    return rec


def one_turn(adb: Adb, py: str, state: dict, idx: int, total: int, runlog) -> tuple[str, dict]:
    """跑一回合。返回 (status, extra)；status ∈ {"ok","race","retry","stop"}。"""
    # 回合数用屏幕上的「剩餘 N」反推（字形库读得出来了），不再盲目 +1
    probe = shot(adb, "loop_turn.png")
    # 「目標粉絲數不足」提醒弹窗会盖在当前界面上：照 MaaUma 的做法点「取消」，
    # 它只是自动提醒（不是真要去比赛），不取消的话主循环会卡在「既不是训练页也不是主界面」。
    if fan_goal.warning(probe)["present"]:
        fan_goal.dismiss(adb, probe)
        time.sleep(1.0)
        probe = shot(adb, "loop_turn.png")
    # 先处理「挡在训练门口」的页面：可商量弹窗 / 大会舞台页 / 比赛日（三件事以前都得手动跑）
    ok, probe, acted = clear_blockers(adb, py, probe)
    if not ok:
        return "stop", {"warnings": ["clear_blockers 失败"]}
    if acted == "race":
        # 比赛自己消耗了 1 回合 → 重新读屏幕计数把回合数记对
        probe = shot(adb, "loop_turn.png")
        rem = stats.remaining_turns(probe)
        uaf_left = stats.uaf_remaining(probe)
        prev = int(state.get("turn", 0))
        if state.get("uaf_phase") == "URA":
            turn = prev + 1
        else:
            turn = stats.turn_from_uaf(uaf_left, prev)
            if turn is None or abs(turn - prev) > 3:
                turn = prev + 1
        state["turn"] = turn
        persist_next_turn(turn, state)
        print(f"[race] 比赛结束，回合记到 {turn}（剩餘 {rem} · U.A.F. {uaf_left}）")
        return "race", {"turn": turn, "counts": (rem, uaf_left)}
    # 粉丝缺口（主界面目标卡）：目标是 5000 名粉絲，还差 N 人
    gap = fan_goal.read_goal(probe)
    if gap["ok"]:
        print(f"[fan] 目标 {gap['target']} 名粉絲 · 還差 {gap['remaining']} 人")
    rem = stats.remaining_turns(probe)
    uaf_left = stats.uaf_remaining(probe)
    prev = int(state.get("turn", 0))
    uaf_turn = stats.turn_from_uaf(uaf_left, prev)
    hint_turn = stats.turn_from_remaining(rem)
    turn = uaf_turn if uaf_turn is not None else (
        hint_turn if hint_turn is not None else prev)
    if state.get("uaf_phase") == "URA":
        turn = prev
        print(f"[ura] URA 決勝阶段：回合号沿用 state（{turn}），忽略 UAF 倒计时 {uaf_left}")
    if abs(turn - prev) > 3:
        print(f"[warn] 推出来的回合 {turn} 和上一回合 {prev} 差太多，判为读数错，按 {prev + 1} 处理")
        turn = prev + 1
    print(f"[counts] 剩餘 {rem} · U.A.F.剩餘 {uaf_left} → 回合 {turn}")
    state["turn"] = turn
    # 友人卡阶段：**按屏幕证据推**（2026-12-14 修正）。原来 read_deck 一开局就写死 4（=外出已解锁），
    # 于是 UmaAi 以为「友人出行已走N段」、一直推荐外出；而实际上早期点「外出」只是**普通外出**
    # （弹「外出確認：將消耗回合數」，没有选人面板）。现在：
    #   有红小人（uaf.outing_available）= 已解锁 → 4；训练过带她的格子 = 3；否则 2。
    cur = friend.load()
    unlocked = uaf.outing_available(probe)
    want = (friend.STAGE_AFTER_UNLOCK if unlocked
            else friend.STAGE_BEFORE_UNLOCK if cur.get("trained_with_friend")
            else friend.STAGE_BEFORE_FIRST_CLICK)
    if cur.get("stage") != want:
        friend.save({**cur, "stage": want})
        friend.apply_to_state()
        print(f"[friend] 友人卡阶段 {cur.get('stage')} → {want}（红小人={unlocked}）")
    if not ensure_training(adb):
        return "retry", {"turn": turn, "counts": (rem, uaf_left),
                         "warnings": ["ensure_training 没进到训练界面"]}
    print(f"\n===== 回合 {turn}（第 {idx + 1}/{total} 次）=====")
    vital = stats.vital(probe)
    vital_val = vital["value"] if vital.get("ok") else None
    rc, place_text = run_tee([py, "tools/read_placement.py"])
    if rc != 0:
        print("[stop] 站位采集失败（可能不在训练界面）")
        return "retry", {"turn": turn, "counts": (rem, uaf_left),
                         "warnings": [f"read_placement rc={rc}"]}
    rc, exec_text = run_tee([py, "tools/execute_turn.py", "--turn", str(turn), "--confirm"])
    if rc != 0:
        print(f"[stop] 本回合没执行（rc={rc}），回合数不加")
        return "retry", {"turn": turn, "counts": (rem, uaf_left),
                         "warnings": [f"execute_turn rc={rc}"]}
    event_note = handle_event(adb)
    ok, _, _ = clear_blockers(adb, py, allow_race=False)
    if not ok:
        return "stop", {"warnings": ["回合后 clear_blockers 失败"]}
    try:
        readout_now = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        readout_now = state
    report(build_digest(turn, screen_date(probe), readout_now, place_text, exec_text,
                        event_note, f"剩餘 {rem} · U.A.F. {uaf_left}", vital_val))
    state["turn"] = turn + 1
    persist_next_turn(turn + 1, state)
    print(f"[ok] 回合 {turn} 完成 → 下一回合记 {turn + 1}")
    return "ok", {"turn": turn, "counts": (rem, uaf_left), "place_text": place_text,
                  "exec_text": exec_text, "event": event_note}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=1, help="最多跑几回合（默认 1）")
    ap.add_argument("--turn", type=int, help="起始回合（不给就用 state 里的）")
    ap.add_argument("--run-name", help="日志目录名（默认用时间戳）")
    args = ap.parse_args(argv)

    py = sys.executable
    adb = Adb(AdbConfig())
    state = json.loads(STATE.read_text(encoding="utf-8"))
    if args.turn is not None:
        state["turn"] = args.turn

    meta = {
        "python": sys.version.split()[0],
        "git": git_rev(),
        "max_turns": args.max,
        "start_turn": state.get("turn"),
        "deck": json.loads((ROOT / "runtime" / "deck.json").read_text(encoding="utf-8"))
        if (ROOT / "runtime" / "deck.json").exists() else None,
        "umaai_dir": str(UMA_DIR) if (UMA_DIR := Path(r"F:\UmaAiUAF")).exists() else None,
    }
    runlog = RunLog(meta, stamp=args.run_name)
    print(f"[log] 整局日志 → {runlog.dir}")

    failed = 0
    for i in range(args.max):
        status = "retry"
        extra: dict = {}
        for attempt in range(1, RETRIES + 1):
            status, extra = one_turn(adb, py, state, i, args.max, runlog)
            if status in ("ok", "race"):
                break
            if status == "stop":
                print("[stop] 不可恢复的问题，停手等用户")
                break
            print(f"[retry] 回合尝试第 {attempt} 次失败（{extra.get('warnings')}），3 秒后重试…")
            time.sleep(3)
        if status == "stop":
            runlog.finish({"stop_reason": extra.get("warnings"), "final_turn": state.get("turn")})
            return 1
        if status == "retry":
            print(f"[stop] 同一回合重试 {RETRIES} 次仍失败，停手等用户")
            runlog.finish({"stop_reason": "retries_exhausted", "final_turn": state.get("turn"),
                           "last": extra})
            return 1
        # 记录这一回合
        try:
            rec = collect_record(extra.get("turn", state.get("turn")), status, shot(adb, "loop_turn.png"),
                                 state, extra.get("place_text", ""), extra.get("exec_text", ""),
                                 extra.get("event", ""), extra.get("counts", (None, None)), runlog)
            if extra.get("warnings"):
                rec["warnings"] = extra["warnings"]
            runlog.turn(rec)
        except Exception as exc:  # noqa: BLE001 —— 记日志失败不能挡住主循环
            print(f"[warn] 写回合日志失败：{exc}")
        if (i + 1) % 10 == 0:
            print(f"[progress] {i + 1}/{args.max} 回合完成（turn≈{state.get('turn')}）")
        time.sleep(1.5)

    # 收尾：汇总 + 打 zip
    try:
        last = runlog.records[-1] if runlog.records else {}
        summary = {
            "final_turn": state.get("turn"),
            "final_date": last.get("date"),
            "final_five": last.get("five"),
            "final_vital": last.get("vital"),
            "final_pt": last.get("skillPt"),
            "races": sum(1 for r in runlog.records if r.get("status") == "race"),
            "conferences": sum(1 for r in runlog.records
                               if "uaf" in str(r.get("warnings")) or r.get("executed") == "uaf"),
        }
        out = runlog.finish(summary)
        zip_path = Path(str(out) + ".zip")
        shutil.make_archive(str(out), "zip", root_dir=str(out.parent), base_dir=out.name)
        print(f"[log] 报告 → {out / 'summary.md'}")
        print(f"[log] 打包 → {zip_path}")
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] 收尾打包失败：{exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
