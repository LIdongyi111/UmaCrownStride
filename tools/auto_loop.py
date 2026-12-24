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
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import career_date, career_settle, events, fan_goal, frame_store, friend, inherit, ocr, screen, skill_buyer, skill_config, stats, tool_runner, vision
from app.core.runlog import RunLog, git_rev
from app.core import adb as adb_mod
from app.core.adb import Adb, AdbConfig
from app.core.strategy_config import load_strategy_config
from app.scenarios import DEFAULT_SCENARIO, get_scenario
from app.scenarios.uaf import consult_choice

_MID_SKILL_TURNS_DONE: set[int] = set()

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"
TOOL_CALLS = ROOT / "runtime" / "tool_calls.jsonl"
STOP_FLAG = ROOT / "runtime" / "stop.flag"
PAUSE_FLAG = ROOT / "runtime" / "pause.flag"
TRAIN_BTN = (360, 1002)
TRAIN_BACK_BTN = (66, 1185)


def consume_stop_flag(flag_path: Path | None = None) -> bool:
    """检查并消费桌面端写入的安全停手标志文件（存在则删掉并返回 True）。"""
    p = flag_path or STOP_FLAG
    if not p.exists():
        return False
    try:
        p.unlink()
    except OSError:
        pass
    return True
SETTLE = 0.25
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


class _TeeStdout(io.TextIOBase):
    """进程内直调工具时，实时透传打印到终端同时捕获文本给回合摘要。"""

    def __init__(self, orig) -> None:
        self._orig = orig
        self._buf = io.StringIO()

    def write(self, s: str) -> int:
        if not s:
            return 0
        self._buf.write(s)
        try:
            self._orig.write(s)
            self._orig.flush()
        except Exception:  # noqa: BLE001
            pass
        return len(s)

    def flush(self) -> None:
        try:
            self._orig.flush()
        except Exception:  # noqa: BLE001
            pass

    def getvalue(self) -> str:
        return self._buf.getvalue()


def _call_tee(fn, *args, **kwargs):
    tee = _TeeStdout(sys.stdout)
    with contextlib.redirect_stdout(tee):
        res = fn(*args, **kwargs)
    return res, tee.getvalue()


def _record_tool_call(cmd: list[str], rc: int, output: str = "") -> None:
    try:
        TOOL_CALLS.parent.mkdir(parents=True, exist_ok=True)
        with TOOL_CALLS.open("a", encoding="utf-8") as fh:
            fh.write(
                json.dumps(
                    {"at": time.time(), "cmd": [str(c) for c in cmd], "rc": int(rc), "output": _ANSI.sub("", output)},
                    ensure_ascii=False,
                )
                + "\n"
            )
    except OSError:
        pass


def _child_env() -> dict:
    """子 Python 一律 UTF-8 输出，防止终端/重定向时把中文写成 GBK 乱码。"""
    return tool_runner.child_env()


def run(cmd: list[str], timeout: int = 300) -> int:
    """跑子工具（do_race/do_uaf/read_uaf_wins…）：输出照常打出来，同时存一份进
    runtime/tool_calls.jsonl（每回合日志再按时间挑出本回合的调用，做到「所有参数」）。"""
    rc, _ = tool_runner.run_tool(cmd, cwd=ROOT, log_path=TOOL_CALLS, timeout=timeout, echo=True)
    return rc


def run_tee(cmd: list[str]) -> tuple[int, str]:
    """跑子进程，**把它的输出原样打出来**，同时把文本返回给本函数做摘要。

    为什么不用 `run()` 直接继承 stdout：用户 2026-12-13 要求「每回合读到了什么都写出来」，
    摘要要按回合聚合成一段（读数 / 五维 / 站位 / 推荐 / 商量 / 真值 / 事件），
    所以子进程的输出得先经过我们手里。
    """
    proc = subprocess.run(cmd, cwd=str(ROOT), check=False, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=_child_env())
    text = (proc.stdout or "") + (proc.stderr or "")
    if text:
        print(text.rstrip())
    return proc.returncode, text


def screen_date(shot_path: Path) -> str:
    """读左上那行日期（「資深級 2月前半」）。复用 read_uaf_wins 里已经验证过的 OCR。"""
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        from read_uaf_wins import date_text  # noqa: PLC0415 —— 复用现成实现

        text = date_text(shot_path) or "?"
        # OCR 常把左上角图标带进来（实测「《新手級出道前」）→ 去掉开头的非文字符号
        return re.sub(r"^[^\u4e00-\u9fffA-Za-z0-9]+", "", text) or "?"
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
                 event_note: str, counts: str, vital: float | None, scenario=None) -> str:
    """把这一回合「读到了什么 + 干了什么」压成一段给人看（同时追加到 runtime/turns.md）。"""
    sc = scenario or get_scenario()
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
            + (f" · 体力 {vital:.1f}%" if vital is not None else "")
            + (f" · 上限 {readout.get('maxVital')}" if readout.get("maxVital") else "")
            + (f" · 干劲 {stats.MOTIV_NAMES.get(int(readout['motivation']), '?')}"
               if readout.get("motivation") else ""),
            f"  五维：{'/'.join(map(str, five)) if five else '?'}（总 {sum(five) if five else '?'}）"]
    if sc.name == "uaf":
        rows.extend([
            f"  等级：{('蓝%s 红%s 黄%s' % lv.groups()) if lv else '?'}"
            f"（15 格 {'/'.join(map(str, levels)) if levels else '?'}）",
            f"  颜色：{color_line}    站位：{heads}    hint={hint}",
            f"  羁绊：{bond}",
        ])
    else:
        rows.extend([
            f"  站位：{heads}    hint={hint}",
            f"  羁绊：{bond}",
        ])
        rows.extend(sc.format_digest_lines(readout, place_text, exec_text))
    if m := _RE_ADVICE.search(exec_text):
        rows.append(f"  UmaAi：推荐 {m.group(1)} · NN 相谈 {m.group(2)} · MC 相谈 {m.group(3)}"
                    f" · 评分 {m.group(4)}")
    if sc.name == "uaf":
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
    if "推荐「外出」" in exec_text or "[outing]" in exec_text:
        exec_summary = "外出"
    elif "推荐「休息」" in exec_text or "[ok] 休息已执行" in exec_text:
        exec_summary = "休息"
    elif "推荐「比赛」" in exec_text or "[race]" in exec_text:
        exec_summary = "比赛"
    else:
        exec_summary = "点了别的格再按缎带" if _RE_TAPED.search(exec_text) else "缎带已在本格，直接点"
    rows.append(f"  执行：{exec_summary}")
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


def ensure_training(adb: Adb, scenario=None) -> bool:
    sc = scenario or get_scenario()

    def _ev(path: Path) -> dict:
        return screen.training_screen_evidence(
            path,
            extra_evidence=sc.training_tile_evidence,
            extra_non_training=sc.is_non_training_page,
        )

    def _blocked(path: Path) -> bool:
        return screen.race_day(path) or screen.career_end_confirm(path) or sc.is_post_race_stage(path)

    p = shot(adb, "loop_screen.png")
    ev = _ev(p)
    if ev["is_training"]:
        return True
    if _blocked(p):
        print("[stop] 当前是比赛日/大会舞台/终局确认页，不点「訓練」")
        return False
    is_home = screen.at_home(p)
    if not is_home:
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            time.sleep(0.10)
            p = shot(adb, "loop_screen.png")
            ev = _ev(p)
            if ev["is_training"]:
                return True
            if _blocked(p):
                print("[stop] 等待期间出现比赛日/大会舞台/终局确认页，不点「訓練」")
                return False
            if screen.at_home(p):
                is_home = True
                break
            if event_dialog_of(p, scenario=sc):
                return False
            if fan_goal.warning(p)["present"]:
                fan_goal.dismiss(adb, p)
                continue
        if not is_home:
            print(f"[stop] 等了 8s 仍既不是训练界面也不是主界面：{ev}")
            return False
    if _blocked(p):
        print("[stop] 当前是比赛日/大会舞台/终局确认页，不点「訓練」")
        return False
    adb.tap(*TRAIN_BTN, settle=0.15)
    _, ok_tr = adb_mod.wait_until(adb, 
        IMG / "loop_screen.png",
        lambda path: _ev(path)["is_training"],
        timeout=4.0,
        interval=0.07,
    )
    return bool(ok_tr)


def await_stage(adb: Adb, seconds: float = 1.2, scenario=None) -> bool:
    """回合刚结束的那刻，剧本舞台页可能正在淡入；高频短等，别白白死等。"""
    sc = scenario or get_scenario()
    end = time.monotonic() + seconds
    while True:
        p = shot(adb, "loop_stage.png")
        if sc.is_post_race_stage(p):
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(0.10)


def skill_screen(p: Path) -> bool:
    """是不是「獲得技能 / 技能获取」页。用户规则：技能点不花只记录 → 只点返回，绝不点決定。"""
    try:
        from app.core import locale_rules as lr

        lines = [ln.text for ln in ocr.ocr_region(p, (0, 0, 340, 120), 3)]
        text = lr.compact("".join(lines))
        return lr.contains_any(text, ("技能获取", "技能獲取", "獲得技能", "获得技能", "現有技能", "现有技能", "技能學習", "技能学习"))
    except Exception:  # noqa: BLE001
        return False


def goal_achieved(p: Path) -> bool:
    """「目標達成！/目标达成！」结算页（台服左侧 CLEAR 印章，国服左侧红色艺术字印章 + 底部居中绿色「继续」）。

    失败页「未達成目標……」没有红色达成印章，且含失败字样，绝不能当成这个页面去点。
    """
    try:
        text = "".join(ln.text for ln in ocr.ocr_region(p, (0, 650, 180, 800), 2))
    except Exception:  # noqa: BLE001
        text = ""
    if "CLEAR" in text.upper():
        return True
    try:
        import cv2
        import numpy as np

        g = screen.find_green_button(p)
        if g is None or not (300 <= g[0] <= 420 and 1070 <= g[1] <= 1160):
            return False
        bgr = frame_store.read_bgr(p)
        if bgr is None or bgr.shape[0] < 800 or bgr.shape[1] < 200:
            return False
        hsv = cv2.cvtColor(bgr[640:780, 20:200], cv2.COLOR_BGR2HSV)
        red_ratio = float(
            np.mean(((hsv[:, :, 0] <= 12) | (hsv[:, :, 0] >= 165)) & (hsv[:, :, 1] > 110) & (hsv[:, :, 2] > 120))
        )
        if red_ratio < 0.03:
            return False
        bot_txt = "".join(ln.text for ln in ocr.ocr_region(p, (220, 1060, 500, 1165), 2)).replace(" ", "")
        if "继续" not in bot_txt and "繼續" not in bot_txt:
            return False
        mid_txt = "".join(ln.text for ln in ocr.ocr_region(p, (40, 200, 680, 820), 2)).replace(" ", "")
        if any(bad in mid_txt for bad in ("未达成", "未達成", "失败", "失敗")):
            return False
        return True
    except Exception:  # noqa: BLE001
        return False


def goal_list_page(p: Path) -> bool:
    """「距離下一個目標還剩 N 回合！」的下一目标/目标清单页（成功后点「繼續」）。

    失败页是「未達成目標……」，没有这句提示；这里只认成功后的目标清单页。
    """
    try:
        lines = [ln.text for ln in ocr.ocr_region(p, (0, 120, 720, 270), 2)]
    except Exception:  # noqa: BLE001
        return False
    text = "".join(lines).replace(" ", "")
    return "距離下一個目標" in text or "距离下一个目标" in text


def fan_deadline_reminder_popup(p: Path) -> tuple[int, int] | None:
    """「距离目标期限还剩 N 回合 / 通过参赛获得粉丝吧。」提醒弹窗 → 返回左侧「取消」按钮坐标。"""
    try:
        mid_lines = ocr.ocr_region(p, (40, 350, 680, 860), 2)
    except Exception:  # noqa: BLE001
        return None
    mid_txt = "".join(ln.text for ln in mid_lines).replace(" ", "")
    if not any(
        k in mid_txt
        for k in ("距离目标期限", "距離目標期限", "通过参赛获得粉丝", "透過參賽獲得粉絲")
    ):
        return None
    try:
        btn_lines = ocr.ocr_region(p, (60, 860, 360, 990), 2)
        for ln in btn_lines:
            if "取消" in ln.text or "关闭" in ln.text or "關閉" in ln.text:
                return (int(ln.cx), int(ln.cy))
    except Exception:  # noqa: BLE001
        pass
    return (200, 920)


def clear_blockers(adb: Adb, py: str, probe: Path | None = None,
                   allow_race: bool = True, scenario=None, state: dict | None = None) -> tuple[bool, Path, str, dict]:
    """把「挡在训练门口」的通用页面与剧本特有页面先处理掉。"""
    sc = scenario or get_scenario()
    p = probe or shot(adb, "loop_blocker.png")
    inherit_count = 0
    unknown_dismiss_count = 0
    race_info: dict = {}

    def _is_tr(path: Path) -> bool:
        return screen.training_screen_evidence(
            path,
            extra_evidence=sc.training_tile_evidence,
            extra_non_training=sc.is_non_training_page,
        )["is_training"]

    def _inproc_tool(cmd: list[str], timeout: int = 300) -> int:
        if len(cmd) >= 2 and str(cmd[1]).replace("\\", "/").endswith("tools/do_uaf.py") and hasattr(adb, "screenshot"):
            from tools import do_uaf as _do_uaf

            rc_u, txt_u = _call_tee(_do_uaf.run_uaf, adb, go=True)
            _record_tool_call(cmd, rc_u, txt_u)
            return rc_u
        return run(cmd, timeout=timeout)

    for _ in range(10):
        if inherit.is_scene(p):
            scfg = load_strategy_config()
            if not scfg.get("auto_blockers", True):
                print("[stop] 检测到因子继承过场，但已关闭「自动处理大会与继承」，安全停手")
                return False, p, "", race_info
            if inherit_count >= 12:
                print("[stop] 因子繼承过场点了 12 次还没过，停手等用户")
                return False, p, "", race_info
            inherit_count += 1
            pt = inherit.advance_point()
            print(f"[inherit] 因子繼承过场 → 点 {pt}（第 {inherit_count} 次）")
            adb.tap(*pt, settle=0.45)
            p = shot(adb, "loop_blocker.png")
            continue

        # 剧本特有弹窗/舞台页（例如 UAF 可商量弹窗、U.A.F. 大会舞台页）
        handled, outcome, _ = sc.handle_blocker(adb, p, py, state or {}, run_tool_fn=_inproc_tool)
        if handled:
            if outcome == "stop":
                return False, p, "", race_info
            p = shot(adb, "loop_blocker.png")
            continue

        if not screen.at_home(p) and not _is_tr(p) and skill_screen(p):
            print("[skill] 「獲得技能」页 → 点「返回」(85,1225)，不点「決定」，不花技能点")
            adb.tap(85, 1225, settle=0.35)
            p = shot(adb, "loop_blocker.png")
            continue
        if not screen.at_home(p) and not _is_tr(p) and goal_achieved(p):
            print("[goal] 「目標達成！」页 → 点「繼續」")
            if isinstance(state, dict):
                state["fan_shortage_pending"] = False
            g = screen.find_green_button(p)
            if g is None or g[1] > 1200:
                g = (360, 1116)
            adb.tap(*g, settle=0.35)
            p = shot(adb, "loop_blocker.png")
            continue
        if not screen.at_home(p) and not _is_tr(p) and goal_list_page(p):
            print("[goal] 下一目標/目標清單页 → 点「繼續」")
            g = screen.find_green_button(p)
            if g is None or g[1] > 1200:
                g = (360, 1116)
            adb.tap(*g, settle=0.35)
            p = shot(adb, "loop_blocker.png")
            continue
        if not screen.at_home(p) and not _is_tr(p):
            cancel_pt = fan_deadline_reminder_popup(p)
            if cancel_pt is not None:
                print(f"[goal] 距离目标期限粉丝提醒弹窗 → 点「取消」{cancel_pt}（已记录粉丝缺口，最后 1 回合强制补赛）")
                if isinstance(state, dict):
                    state["fan_shortage_pending"] = True
                try:
                    if STATE.is_file():
                        st_disk = json.loads(STATE.read_text(encoding="utf-8"))
                        st_disk["fan_shortage_pending"] = True
                        STATE.write_text(json.dumps(st_disk, ensure_ascii=False, indent=2), encoding="utf-8")
                except Exception:  # noqa: BLE001
                    pass
                adb.tap(*cancel_pt, settle=0.4)
                p = shot(adb, "loop_blocker.png")
                continue
        if allow_race and not screen.race_day(p):
            try:
                race_sc = vision.match_score(vision.load(p), "home_race_btn")
            except Exception:  # noqa: BLE001
                race_sc = 0.0
            if race_sc >= 0.65:
                for _ in range(4):
                    time.sleep(0.15)
                    p = shot(adb, "loop_blocker.png")
                    if screen.race_day(p):
                        break
        if allow_race and screen.race_day(p):
            frame_store.copy_frame(p, IMG / "race_before.png")
            race_info = {
                "remaining_before": stats.remaining_turns(p),
                "uaf_before": sc.read_countdown(p),
                "date_before": screen_date(p),
                "screenshot": "race_before.png",
            }
            try:
                five = stats.read_five_stats(p)
                race_info["five_before"] = five["values"] if five.get("ok") else None
            except Exception:  # noqa: BLE001
                pass
            try:
                v = stats.vital(p)
                if v.get("ok"):
                    mx = int(v.get("max") or 100)
                    race_info["vital_before"] = int(round(v["value"] * mx / 100))
                    race_info["maxVital_before"] = mx
                m = stats.motivation(p)
                if m.get("ok"):
                    race_info["motivation_before"] = int(m["level"])
                    race_info["motivation_name_before"] = stats.MOTIV_NAMES.get(int(m["level"]))
            except Exception:  # noqa: BLE001
                pass
            print("[race] 比赛日主界面 → 进程内执行 do_race（比赛消耗 1 回合）")
            from tools import do_race as _do_race

            rc, txt_r = _call_tee(_do_race.run_race, adb, pick=False, go=True, scenario_name=sc.name)
            _record_tool_call([py, "tools/do_race.py", "--go", "--scenario", sc.name], rc, txt_r)
            if rc != 0:
                print(f"[stop] 比赛没走完（rc={rc}）")
                return False, p, "", race_info
            p = shot(adb, "loop_blocker.png")
            return True, p, "race", race_info
        if not allow_race and sc.opening_popup_tap(p) is not None and await_stage(adb, 1.0, scenario=sc):
            continue
        # 未知弹窗兜底：仅在非主流程页（非主界面/非训练页/非比赛日/非技能页/非终局页）才尝试点击安全按钮
        if (
            unknown_dismiss_count < 3
            and not screen.at_home(p)
            and not _is_tr(p)
            and not screen.race_day(p)
            and not screen.career_end_confirm(p)
            and not sc.is_non_training_page(p)
        ):
            from tools import do_race as _do_race

            if _do_race.is_race_recommend(p):
                gb = _do_race.green(p) or (360, 1185)
                print(f"[popup] 国服/台服「赛事推荐功能」提示 → 选孤高自我、勾不再弹出、点确定 {gb}")
                _do_race.dismiss_race_recommend(adb, p)
                unknown_dismiss_count += 1
                p = shot(adb, "loop_blocker.png")
                continue
            if _do_race.is_race_list_page(p):
                unknown_dismiss_count += 1
                print(f"[popup] 检测到停留在「赛事一览」页 → 点左下返回 (78, 1232) 退回育成主页（第 {unknown_dismiss_count}/3 次）")
                adb.tap(78, 1232, settle=0.45)
                p = shot(adb, "loop_blocker.png")
                continue
            dismiss = screen.find_unknown_popup_dismiss_button(p)
            if dismiss is not None:
                tap_pt = dismiss["tap"]
                lbl = dismiss["label"]
                unknown_dismiss_count += 1
                print(f"[popup] 不确定页面命中安全按钮「{lbl}」→ 点 {tap_pt}（第 {unknown_dismiss_count}/3 次）")
                adb.tap(*tap_pt, settle=0.35)
                p = shot(adb, "loop_blocker.png")
                continue
            # 无安全按钮也非事件选项框的纯对话过渡页：连续 2 帧确认后点上方安全空白区 (360, 420) 推进
            ev_chk = events.parse_event(p)
            if not (ev_chk.get("is_event") and ev_chk.get("options")):
                from app.core import locale_rules as lr

                full_txt_u = lr.compact("".join(ln.text for ln in ocr.ocr_region(p, (0, 0, 720, 1280), 1)))
                if not lr.contains_any(full_txt_u, lr.UNKNOWN_POPUP_FORBIDDEN_WORDS):
                    time.sleep(0.25)
                    p_chk2 = shot(adb, "loop_blocker.png")
                    if (
                        not screen.at_home(p_chk2)
                        and not _is_tr(p_chk2)
                        and not screen.race_day(p_chk2)
                        and not screen.career_end_confirm(p_chk2)
                        and not sc.is_non_training_page(p_chk2)
                        and screen.find_unknown_popup_dismiss_button(p_chk2) is None
                        and not (events.parse_event(p_chk2).get("is_event") and events.parse_event(p_chk2).get("options"))
                    ):
                        unknown_dismiss_count += 1
                        print(f"[popup] 连续 2 帧确认不确定无选项过渡页 → 点安全空白区 (360, 420)（第 {unknown_dismiss_count}/3 次）")
                        adb.tap(360, 420, settle=0.35)
                        p = shot(adb, "loop_blocker.png")
                        continue
        return True, p, "", race_info
    return True, p, "", race_info


def event_dialog_of(p: Path, scenario=None) -> dict:
    """当前画面是不是事件对话框；主界面/训练界面/比赛日/终局页与剧本特有页都不算。"""
    sc = scenario or get_scenario()
    info = events.parse_event(p)
    if not info.get("is_event"):
        return {}
    is_tr = screen.training_screen_evidence(
        p,
        extra_evidence=sc.training_tile_evidence,
        extra_non_training=sc.is_non_training_page,
    )["is_training"]
    if screen.at_home(p) or is_tr:
        return {}
    if screen.race_day(p) or screen.career_end_confirm(p) or sc.is_non_training_page(p):
        return {}
    return info


def _event_context(state: dict | None = None) -> dict:
    st = state or {}
    if not st and STATE.is_file():
        try:
            st = json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            st = {}
    ctx: dict = {}
    mx = st.get("maxVital") or 100
    vit = st.get("vital")
    if isinstance(vit, (int, float)) and mx:
        ctx["vitality"] = round(float(vit) * 100.0 / float(mx), 1)
        ctx["max_vitality"] = float(mx)
    deck_ids = [str(c) for c in (st.get("cardId") or []) if c]
    if deck_ids:
        ctx["deck_card_ids"] = deck_ids
    ctx["outing_unlocked"] = int(st.get("lianghua_outgoingStage") or 0) >= 2
    return ctx


def _is_non_event_settled(p: Path, scenario) -> bool:
    """画面已稳定落在非事件页（主界面/训练页/比赛日/继承/大会/终局确认）→ 立刻退出事件等待，零死等！"""
    if (
        screen.at_home(p)
        or screen.race_day(p)
        or screen.career_end_confirm(p)
        or inherit.is_scene(p)
        or scenario.is_non_training_page(p)
    ):
        return True
    is_tr = screen.training_screen_evidence(
        p,
        extra_evidence=scenario.training_tile_evidence,
        extra_non_training=scenario.is_non_training_page,
    )["is_training"]
    return bool(is_tr)


def handle_event(
    adb: Adb,
    scenario=None,
    state: dict | None = None,
    *,
    wait_after_action: bool = False,
    prev_rem: int | None = None,
) -> tuple[str, str]:
    """训练/回合期间可能弹事件；事件驱动高频轮询 + 上方安全空白区 (360,420) 防点穿快进。

    返回 `(outcome, note)`：outcome ∈ {"ok", "none", "pause"}。
    """
    sc = scenario or get_scenario()
    SAFE_FF = (360, 420)  # 上半屏安全空白区：避开顶部栏、中间事件选项(550~950)、弹窗按钮与底部栏

    def dialog_of(p: Path) -> dict:
        return event_dialog_of(p, scenario=sc)

    info: dict = {}
    max_wait = 11.0 if wait_after_action else 1.2
    deadline = time.monotonic() + max_wait
    last_ff = 0.0
    settled_hits = 0
    anim_streak = 0
    while True:
        p = shot(adb, "loop_after.png")
        if _is_non_event_settled(p, sc):
            anim_streak = 0
            # 刚点完训练/外出后：如果剩餘回合数还没掉一格且仍在主界面，说明赛后事件或回合切换还没播完，继续等
            if wait_after_action and prev_rem is not None and screen.at_home(p) and not screen.race_day(p):
                cur_rem = stats.remaining_turns(p)
                if cur_rem is not None and cur_rem == prev_rem and time.monotonic() < deadline - 2.0:
                    settled_hits = 0
                    time.sleep(0.12)
                    continue
            settled_hits += 1
            if not wait_after_action or settled_hits >= 2:
                return "none", "无"
            time.sleep(0.10)
            continue
        settled_hits = 0
        info = dialog_of(p)
        if info:
            break
        now = time.monotonic()
        if now >= deadline:
            return "none", "无"
        # 过渡动画/纯对话滚动期间安全快进（连续 2 帧确认非按钮非事件后再点上方安全区，防点穿选项）
        gbtn = screen.find_green_button(p)
        if gbtn is not None and not (gbtn[1] >= 1238 and gbtn[0] <= 480):
            return "none", "无"
        anim_streak += 1
        if wait_after_action and anim_streak >= 2 and now - last_ff >= 0.55:
            adb_mod.fast_tap(adb, *SAFE_FF)
            last_ff = now
        time.sleep(0.12)

    opts = info.get("options") or []
    if not opts:
        print(f"[event] 无选项剧情事件 {info.get('title')!r} → 安全翻页")
        ff_deadline = time.monotonic() + 8.0
        while time.monotonic() < ff_deadline:
            adb_mod.fast_tap(adb, *SAFE_FF)
            time.sleep(0.35)
            p2 = shot(adb, "loop_after.png")
            if _is_non_event_settled(p2, sc):
                print("[event] 剧情结束")
                return "ok", f"无选项剧情「{info.get('title')}」翻页完成"
            ev_next = dialog_of(p2)
            if not ev_next:
                print("[event] 剧情结束")
                return "ok", f"无选项剧情「{info.get('title')}」翻页完成"
            if ev_next.get("options"):
                info = ev_next
                opts = ev_next["options"]
                break
        else:
            return "ok", f"无选项剧情「{info.get('title')}」翻页超时"

    if not opts:
        return "ok", f"无选项剧情「{info.get('title')}」翻页完成"

    scfg = load_strategy_config()
    decision = events.decide_with_strategy(info, context=_event_context(state), strategy=scfg)
    if decision.get("action") == "pause":
        reason = decision.get("reason") or f"遇到未配置事件「{info.get('title')}」按策略暂停"
        print(f"[stop] {reason}")
        return "pause", reason

    pick = int(decision.get("pick") or 1)
    idx = max(0, min(len(opts) - 1, pick - 1))
    x, y = opts[idx]["center"]
    src = decision.get("source") or "heuristic"
    print(f"[event] {info.get('title')!r} → 选第 {idx + 1} 项 [{src}]：{opts[idx].get('text')!r} @ ({x},{y})")
    print(f"        依据：{decision.get('reason', '')[:160]}")
    adb.tap(x, y, settle=0.30)
    return "ok", f"「{info.get('title')}」→ 第{idx + 1}项[{src}]「{opts[idx].get('text')}」"


def handle_events(
    adb: Adb,
    max_events: int = 5,
    scenario=None,
    state: dict | None = None,
    *,
    wait_after_action: bool = False,
    prev_rem: int | None = None,
) -> tuple[str, str]:
    """处理当前排队的事件对话框（支持卡事件可能一次出多个）。返回 `(outcome, note)`。"""
    sc = scenario or get_scenario()
    notes = []
    for idx_ev in range(max_events):
        outcome, note = handle_event(
            adb,
            scenario=sc,
            state=state,
            wait_after_action=(wait_after_action or idx_ev > 0),
            prev_rem=prev_rem if idx_ev == 0 else None,
        )
        if outcome == "pause":
            return "pause", note
        if outcome == "none":
            break
        if note and note != "无":
            notes.append(note)
        time.sleep(0.10)
    return "ok", ("；".join(notes) if notes else "无")


RETRIES = 3          # 同一回合最多重试几次（2026-12-14 用户定：3 次，超过就停手等人）


def collect_record(turn: int, status: str, probe: Path, state: dict, place_text: str,
                   exec_text: str, event_note: str, counts: tuple, runlog,
                   extra: dict | None = None, turn_started: float | None = None,
                   scenario=None) -> dict:
    """把「这一回合读到了什么 + 干了什么」拼成一条完整记录（写进 turns.jsonl）。"""
    sc = scenario or get_scenario()
    try:
        readout = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        readout = dict(state)
    ex_path = ROOT / "runtime" / "last_exec.json"
    try:
        # 比赛回合不会跑 execute_turn：last_exec.json 还是上一回合的 → 不能拿来当本回合参数
        if turn_started is not None and ex_path.stat().st_mtime < turn_started - 1.0:
            raise FileNotFoundError("last_exec.json 不是这一回合写的")
        ex = json.loads(ex_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        ex = {}
    rem, uaf_left = counts
    date_ocr_val = (extra or {}).get("date_ocr") or screen_date(probe)
    rec: dict = {
        "turn": turn,
        "date": career_date.date_label(turn) or (extra or {}).get("date") or date_ocr_val,
        "date_ocr": date_ocr_val,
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
        "maxVital": ex.get("maxVital"),
        "motivation": ex.get("motivation"),
        "motivation_name": ex.get("motivation_name"),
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
        # 比赛回合不会跑 execute_turn；last_exec.json 是上一回合失败休息留下的
        # rest_failed（2026-12-15 turn 54 race 记录被写成 rest_failed）。比赛记录固定 race。
        "executed": "race" if status == "race" else ex.get("executed"),
        "tile": ex.get("tile"),
        "gain_truth": ex.get("gain_truth"),
        "gain_rows": ex.get("gain_rows"),
        "input_state": ex.get("input_state"),
        "state_after": readout,
        "exec_record": ex,
        "remaining_before_exec": ex.get("remaining_before"),
        "remaining_after_exec": ex.get("remaining_after"),
        "exec_elapsed_s": ex.get("elapsed_s"),
        "event": event_note,
        "place_text": _ANSI.sub("", place_text or ""),
        "exec_text": _ANSI.sub("", exec_text or ""),
        "tool_calls": [],
        "warnings": [],
        "screenshots": {},
        "raw_panel": None,
    }
    for k, v in (sc.collect_record_extras(readout, extra or {}) or {}).items():
        if k not in rec and v is not None:
            rec[k] = v
    if extra:
        # 只并入额外的日志字段（日期覆盖 / 赛前信息 …）；主体读数以上面为准
        for k, v in extra.items():
            if k in ("turn", "counts", "place_text", "exec_text", "event"):
                continue
            if v is not None:
                rec[k] = v
    # UmaAi 原始面板全文
    if ex.get("panel_lines"):
        rec["raw_panel"] = runlog.panel(turn, ex["panel_lines"])
    # 本回合调用过的子工具（do_race / do_uaf / read_uaf_wins …）的完整输出
    if turn_started is not None and TOOL_CALLS.is_file():
        try:
            lines = TOOL_CALLS.read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
        for line in lines:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if float(entry.get("at") or 0) >= turn_started - 1.0:
                rec["tool_calls"].append(entry)
    # 截图：仅当显式开启「保存过程截图」时才全量收图；默认关闭（0 过程图，出错时另存 1 张现场图）
    shots: dict[str, str] = {}
    if frame_store.get_save_screenshots():
        if turn_started is not None:
            try:
                candidates = sorted(IMG.glob("*.png"), key=lambda p: p.stat().st_mtime)
            except OSError:
                candidates = []
            for src in candidates:
                try:
                    if src.stat().st_mtime < turn_started - 1.0:
                        continue
                except OSError:
                    continue
                rel = runlog.shot(turn, src, src.stem)
                if rel:
                    shots[src.stem] = rel
        else:
            for name in ("place_selected", "tile0", "tile1", "tile2", "tile3", "tile4",
                         "exec_after_consult", "exec_gain", "exec_before",
                         "race_2_list", "race_4_preview", "race_6_running", "race_7_after"):
                rel = runlog.shot(turn, IMG / f"{name}.png", name)
                if rel:
                    shots[name] = rel
    rec["screenshots"] = shots
    return rec


def one_turn(adb: Adb, py: str, state: dict, idx: int, total: int, runlog, scenario=None, ai=None) -> tuple[str, dict]:
    """跑一回合（全进程内直调 + 共享常驻 UmaAi）。返回 (status, extra)；status ∈ {"ok","race","retry","stop"}。"""
    sc = scenario or get_scenario()
    try:
        scfg_blue = load_strategy_config().get("blue_count")
        if isinstance(scfg_blue, list) and len(scfg_blue) == 5:
            norm_blue = [max(0, min(18, int(v))) for v in scfg_blue]
            if state.get("zhongMaBlueCount") != norm_blue:
                state["zhongMaBlueCount"] = norm_blue
                if STATE.is_file():
                    st_disk = json.loads(STATE.read_text(encoding="utf-8"))
                    st_disk["zhongMaBlueCount"] = norm_blue
                    STATE.write_text(json.dumps(st_disk, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"[config] 同步星冕蓝因子 zhongMaBlueCount={norm_blue}")
    except Exception:  # noqa: BLE001
        pass
    probe = shot(adb, "loop_turn.png")
    frame_store.copy_frame(probe, IMG / "loop_turn_before.png")
    if screen.career_end_confirm(probe):
        print("[ok] 回合开始检测到「培育結束確認」页 → 直接进入终局收尾")
        return "ok", {"turn": int(state.get("turn") or 0), "counts": (None, None), "career_finished": True}
    if fan_goal.warning(probe)["present"]:
        fan_goal.dismiss(adb, probe)
        time.sleep(0.25)
        probe = shot(adb, "loop_turn.png")
    ev_outcome, start_event_note = handle_events(adb, scenario=sc, state=state, wait_after_action=False)
    if ev_outcome == "pause":
        return "stop", {"warnings": [start_event_note]}
    if start_event_note != "无":
        print(f"[event] 回合开始处理事件：{start_event_note}")
        probe = shot(adb, "loop_turn.png")
    ok, probe, acted, blocker_info = clear_blockers(adb, py, probe, scenario=sc, state=state)
    if not ok:
        return "stop", {"warnings": ["clear_blockers 失败"]}
    if screen.career_end_confirm(probe):
        print("[ok] clear_blockers 后检测到「培育結束確認」页 → 直接进入终局收尾")
        return "ok", {"turn": int(state.get("turn") or 0), "counts": (None, None), "career_finished": True}
    if acted == "race":
        probe = shot(adb, "loop_turn.png")
        rem = stats.remaining_turns(probe)
        uaf_left = sc.read_countdown(probe)
        prev = int(state.get("turn", 0))
        after = prev + 1
        race_turn = prev
        state["turn"] = after
        persist_next_turn(after, state)
        print(f"[race] 比赛结束：本场记回合 {race_turn}，下一回合记到 {after}"
              f"（剩餘 {rem} · 剧本倒计时 {uaf_left}）")
        rem_before = blocker_info.get("remaining_before")
        uaf_before = blocker_info.get("uaf_before")
        career_finished = screen.career_end_confirm(probe)
        return "race", {
            "turn": race_turn,
            "counts": (rem_before if rem_before is not None else rem,
                       uaf_before if uaf_before is not None else uaf_left),
            "race_before": blocker_info,
            "counts_after": (rem, uaf_left),
            "event": start_event_note,
            "date": None,
            "five": blocker_info.get("five_before"),
            "vital": blocker_info.get("vital_before"),
            "maxVital": blocker_info.get("maxVital_before"),
            "motivation": blocker_info.get("motivation_before"),
            "motivation_name": blocker_info.get("motivation_name_before"),
            "career_finished": career_finished,
        }
    rem = stats.remaining_turns(probe)
    prev = int(state.get("turn", 0))
    inferred, turn_meta = sc.infer_turn(probe, rem, prev, state)
    uaf_left = turn_meta.get("countdown")
    for w in turn_meta.get("warnings") or []:
        print(f"[warn] {w}")
    turn = prev if inferred is None else int(inferred)
    if turn < prev:
        # 兜底防串局：若屏幕明确是新局第 0 回合（出道前剩 11 回合且 UAF 剩 23）而旧 state 留在上局末段，直接归 0
        if turn == 0 and prev >= 40 and (rem == 11 or uaf_left == 23):
            print(f"[reset] 检测到新局第 0 回合（旧 state.turn={prev}），自动归零为回合 0")
        else:
            print(f"[warn] 屏幕推出来的回合 {turn} 比 state 上一回合 {prev} 还早（倒计时未刷新）→ 沿用 state 回合 {prev}")
            turn = prev
    print(f"[counts] 剩餘 {rem} · 剧本倒计时 {uaf_left} → 回合 {turn}")
    turn_date_ocr = screen_date(probe)
    turn_date = career_date.date_label(turn) or turn_date_ocr
    state["turn"] = turn
    if turn == 0:
        _MID_SKILL_TURNS_DONE.clear()
    if screen.at_home(probe):
        # 育成中途自动点技能节点检查（可随时在 AI 权重页开关）
        try:
            sk_cfg = skill_config.load_skill_config()
            if (
                sk_cfg.get("enabled")
                and sk_cfg.get("mid_career_enabled")
                and turn not in _MID_SKILL_TURNS_DONE
                and hasattr(adb, "screenshot")
            ):
                cur_pt = int(state.get("skillPt") or 0)
                hit_turn = turn in (sk_cfg.get("mid_career_turns") or [])
                race_pt_thresh = int(sk_cfg.get("mid_career_before_race_pt") or 0)
                hit_race_pt = bool(
                    race_pt_thresh > 0
                    and cur_pt >= race_pt_thresh
                    and (rem is not None and rem <= 1)
                )
                if hit_turn or hit_race_pt:
                    _MID_SKILL_TURNS_DONE.add(turn)
                    why_mid = f"命中回合 {turn}" if hit_turn else f"赛前技能Pt={cur_pt}>={race_pt_thresh}"
                    print(f"[skill-mid] 触发育成中自动点技能（{why_mid}）…")
                    mres = skill_buyer.run_skill_purchase(
                        adb,
                        phase="mid",
                        config=sk_cfg,
                        aptitudes=state.get("aptitude") or state.get("proper"),
                        from_page="home",
                        shot_dir=IMG,
                    )
                    if mres.get("bought"):
                        print(f"[skill-mid] 本次习得：{', '.join(mres['bought'])}")
                    probe = shot(adb, "loop_probe.png")
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 育成中点技能异常（跳过继续训练）：{exc}")

        f_cid = sc.friend.card_id or friend.FRIEND_CARD_ID
        has_friend_card = friend.get_person_index(state, friend_card_id=f_cid) is not None
        cur = friend.load()
        stage = int(cur.get("stage") or friend.STAGE_NO_CARD)
        # 友人阶段铁律：只增不减（2→3→4）。已到阶段 4 后不再变动阶段，仅统计出行次数。
        if not has_friend_card:
            if stage != friend.STAGE_NO_CARD:
                friend.save({**cur, "stage": friend.STAGE_NO_CARD})
                friend.apply_to_state()
        elif stage < friend.STAGE_AFTER_UNLOCK:
            unlocked = screen.outing_available(probe)
            if unlocked and stage >= friend.STAGE_BEFORE_UNLOCK:
                new_stage = friend.mark_outing_unlocked()
                friend.apply_to_state()
                print(f"[friend] 检测到友人出行已解锁 → 友人卡阶段永久升至 {new_stage}")
            elif stage < friend.STAGE_BEFORE_FIRST_CLICK:
                new_stage = friend.advance_stage(friend.STAGE_BEFORE_FIRST_CLICK)
                friend.apply_to_state()
                print(f"[friend] 友人卡阶段 {stage} → {new_stage}（红小人={unlocked}）")
    if not ensure_training(adb, scenario=sc):
        # 进训练前若恰好冒出回合初事件，顺手原地处理一次再进训练，不再白白整回合重试
        ev_late, late_note = handle_events(adb, scenario=sc, state=state, wait_after_action=False)
        if ev_late == "pause":
            return "stop", {"warnings": [late_note]}
        if late_note != "无":
            start_event_note = f"{start_event_note}；{late_note}" if start_event_note and start_event_note != "无" else late_note
            if ensure_training(adb, scenario=sc):
                pass
            else:
                return "retry", {"turn": turn, "counts": (rem, uaf_left),
                                 "warnings": ["ensure_training 处理事件后仍没进到训练界面"]}
        else:
            return "retry", {"turn": turn, "counts": (rem, uaf_left),
                             "warnings": ["ensure_training 没进到训练界面"]}
    print(f"\n===== 回合 {turn}（第 {idx + 1}/{total} 次）=====")
    vital = stats.vital(probe)
    vital_val = vital["value"] if vital.get("ok") else None

    from tools import execute_turn as _execute_turn
    from tools import read_placement as _read_placement

    (rc, place_meta), place_text = _call_tee(_read_placement.run_placement, adb, scenario=sc)
    if rc != 0:
        print("[stop] 站位采集失败（可能不在训练界面）")
        return "retry", {"turn": turn, "counts": (rem, uaf_left),
                         "warnings": [f"read_placement rc={rc}"]}
    rc, exec_text = _call_tee(
        _execute_turn.run_execute_turn,
        adb,
        ai=ai,
        turn=turn,
        confirm=True,
        scenario=sc,
        reuse_shot=place_meta.get("last_shot"),
        tile_frames=place_meta.get("tile_frames"),
    )
    if rc != 0:
        print(f"[stop] 本回合没执行（rc={rc}），回合数不加")
        return "retry", {"turn": turn, "counts": (rem, uaf_left),
                         "warnings": [f"execute_turn rc={rc}"]}
    ev_outcome_after, event_note = handle_events(adb, scenario=sc, state=state, wait_after_action=True, prev_rem=rem)
    if ev_outcome_after == "pause":
        return "ok_then_stop", {
            "turn": turn,
            "counts": (rem, uaf_left),
            "place_text": place_text,
            "exec_text": exec_text,
            "event": event_note,
            "date": turn_date,
            "warnings": [event_note],
            "stop_after_record": [event_note],
        }
    if start_event_note and start_event_note != "无":
        event_note = (f"{start_event_note}；{event_note}"
                      if event_note and event_note != "无" else start_event_note)
    try:
        readout_now = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        readout_now = state
    report(build_digest(turn, turn_date, readout_now, place_text, exec_text,
                        event_note, f"剩餘 {rem} · 剧本 {uaf_left}", vital_val, scenario=sc))
    state["turn"] = turn + 1
    persist_next_turn(turn + 1, state)
    print(f"[ok] 回合 {turn} 完成 → 下一回合记 {turn + 1}")
    ok, post_probe, _, _ = clear_blockers(adb, py, allow_race=False, scenario=sc, state=state)
    if not ok:
        return "ok_then_stop", {
            "turn": turn,
            "counts": (rem, uaf_left),
            "place_text": place_text,
            "exec_text": exec_text,
            "event": event_note,
            "date": turn_date,
            "warnings": ["回合后 clear_blockers 失败"],
            "stop_after_record": ["回合后 clear_blockers 失败"],
        }
    return "ok", {"turn": turn, "counts": (rem, uaf_left), "place_text": place_text,
                  "exec_text": exec_text, "event": event_note, "date": turn_date,
                  "date_ocr": turn_date_ocr,
                  "career_finished": screen.career_end_confirm(post_probe)}


def _count_conferences(records: list[dict], state: dict, scenario=None) -> int:
    """统计本局剧本里程碑（默认 U.A.F. 大会次数），交由剧本插件 count_milestones 计算。"""
    sc = scenario or get_scenario()
    flat_calls: list[dict] = []
    for r in records:
        flat_calls.extend(r.get("tool_calls") or [])
    milestones = sc.count_milestones(state, flat_calls) or {}
    return int(milestones.get("conferences", 0))


def finalize_run(runlog, state: dict, stop_reason=None, last_attempt: dict | None = None, scenario=None) -> Path:
    """收尾：整局汇总 + zip。正常跑完和中途停手都走这里（以前停手分支只写了两三个字段，
    summary.json 缺 final_*/races 也没有 zip）。"""
    sc = scenario or get_scenario()
    last = runlog.records[-1] if runlog.records else {}
    def _last_non_empty(key: str):
        for r in reversed(runlog.records):
            val = r.get(key)
            if val is not None and val != []:
                return val
        return None

    summary = {
        "final_turn": state.get("turn"),
        "final_date": last.get("date"),
        "final_five": _last_non_empty("five"),
        "final_vital": _last_non_empty("vital"),
        "final_maxVital": _last_non_empty("maxVital"),
        "final_motivation": last.get("motivation_name") or last.get("motivation") or _last_non_empty("motivation_name") or _last_non_empty("motivation"),
        "final_pt": _last_non_empty("skillPt"),
        "races": sum(1 for r in runlog.records
                     if r.get("status") == "race" or r.get("executed") == "race"),
        "conferences": _count_conferences(runlog.records, state, scenario=sc),
    }
    if stop_reason is not None:
        summary["stop_reason"] = stop_reason
    if last_attempt is not None:
        summary["last"] = last_attempt
    out = runlog.finish(summary)
    zip_path = Path(str(out) + ".zip")
    try:
        shutil.make_archive(str(out), "zip", root_dir=str(out.parent), base_dir=out.name)
        print(f"[log] 打包 → {zip_path}")
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] 收尾打包失败：{exc}")
    print(f"[log] 报告 → {out / 'summary.md'}")
    return out


def _run_career_init(adb: Adb, py: str, sc, cfg: dict, *, preserve_progress: bool = False) -> bool:
    """在育成内（主页或训练页）统一执行开局初始化：若在训练页先返回主页，再读卡组与资质。"""
    probe = shot(adb, "loop_init_probe.png")
    is_tr = screen.training_screen_evidence(
        probe,
        extra_evidence=sc.training_tile_evidence,
        extra_non_training=sc.is_non_training_page,
    )["is_training"]
    if is_tr and not screen.at_home(probe):
        print("[init] 当前处于训练页面，先返回育成主页再读取卡组与资质…")
        for _ in range(3):
            adb.tap(*TRAIN_BACK_BTN, settle=0.8)
            probe = shot(adb, "loop_init_probe.png")
            if screen.at_home(probe):
                break

    if screen.career_end_confirm(probe) or sc.is_post_race_stage(probe):
        return True

    steps: list[tuple[str, list[str]]] = []
    if cfg.get("init_deck", True):
        deck_cmd = [py, "tools/read_deck.py", "--scenario", sc.name]
        if preserve_progress:
            deck_cmd.append("--preserve-progress")
        steps.append(("读取卡组", deck_cmd))
    if cfg.get("init_apt", True):
        steps.append(("读取资质", [py, "tools/read_aptitude.py"]))
    for label, cmd in steps:
        rc, _ = run_tee(cmd)
        if rc != 0:
            print(f"[stop] 初始化阶段「{label}」失败（rc={rc}），停手")
            return False
    if preserve_progress:
        # 从育成页面启动/恢复时，验证一次友人状态：若已解锁则点开外出看一眼走了几段再点取消退回
        try:
            from tools import do_outing as _do_outing

            _do_outing.probe_friend_progress(adb, scenario=sc)
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] 启动验证友人外出段数失败（不影响继续运行）：{exc}")
    return True


def ensure_career_started(
    adb: Adb,
    py: str,
    deck_index: int = 1,
    scenario=None,
    *,
    scfg: dict | None = None,
    force_refill_once: bool = False,
) -> bool:
    """智能识别当前游戏画面：若在大厅/选马/种马/编组流程则自动完成开局；若已在育成内（主页/训练页等）则一律先读卡组与资质。"""
    if not hasattr(adb, "screenshot"):
        return True
    sc = scenario or get_scenario()
    cfg = scfg if isinstance(scfg, dict) else load_strategy_config()
    from app.core import career_start as _career_start

    probe = shot(adb, "loop_autostart_probe.png")
    # 若恢复/启动时正好停在育成中途的弹窗、赛事推荐/赛事一览、技能页、或目标达成页上，先安全清理回到育成主页，绝不误交给开局模块瞎点
    for _ in range(4):
        cancel_pt = fan_deadline_reminder_popup(probe)
        if cancel_pt is not None:
            print(f"[auto-start] 启动前发现粉丝期限提醒弹窗 → 先点「取消」{cancel_pt} 回到育成主页")
            adb.tap(*cancel_pt, settle=0.5)
            probe = shot(adb, "loop_autostart_probe.png")
            continue
        if not screen.at_home(probe) and (goal_achieved(probe) or goal_list_page(probe)):
            g = screen.find_green_button(probe) or (360, 1116)
            print(f"[auto-start] 启动前发现目标达成/目标清单页 → 先点「继续」{g} 回到育成主页")
            adb.tap(*g, settle=0.6)
            probe = shot(adb, "loop_autostart_probe.png")
            continue
        if not screen.at_home(probe) and skill_screen(probe):
            print("[auto-start] 启动前发现停在技能页 → 点左下返回 (85, 1225)")
            adb.tap(85, 1225, settle=0.5)
            probe = shot(adb, "loop_autostart_probe.png")
            continue
        from tools import do_race as _do_race

        if not screen.at_home(probe) and _do_race.is_race_recommend(probe):
            gb_rec = _do_race.green(probe) or (360, 1185)
            print(f"[auto-start] 启动前发现「赛事推荐功能」弹窗 → 选孤高自我、勾不再弹出、点确定 {gb_rec}")
            _do_race.dismiss_race_recommend(adb, probe)
            time.sleep(0.25)
            probe = shot(adb, "loop_autostart_probe.png")
            continue
        pre_chk = _career_start.classify_start_page(probe, scenario=sc)
        if pre_chk.get("page") == "in_career_race_ui":
            print("[auto-start] 启动前发现停在比赛列表/详情页 → 点左下返回退回育成主页")
            adb.tap(*pre_chk.get("tap", (85, 1225)), settle=0.6)
            probe = shot(adb, "loop_autostart_probe.png")
            continue
        if pre_chk.get("page") == "unknown" and not screen.at_home(probe):
            dismiss_pre = screen.find_unknown_popup_dismiss_button(probe)
            if dismiss_pre is not None:
                print(f"[auto-start] 启动前发现不确定提示窗「{dismiss_pre['label']}」→ 安全点 {dismiss_pre['tap']}")
                adb.tap(*dismiss_pre["tap"], settle=0.5)
                probe = shot(adb, "loop_autostart_probe.png")
                continue
        break
    pre_info = _career_start.classify_start_page(probe, scenario=sc)
    in_setup_flow = pre_info.get("page") in (
        "lobby_home", "scenario_select", "uma_select", "legacy_select",
        "deck_select", "friend_picker", "start_confirm", "tp_popup", "dismiss_popup",
    )
    is_tr = False if in_setup_flow else screen.training_screen_evidence(
        probe,
        extra_evidence=sc.training_tile_evidence,
        extra_non_training=sc.is_non_training_page,
    )["is_training"]
    if (
        not in_setup_flow
        and (
            screen.at_home(probe)
            or is_tr
            or sc.is_post_race_stage(probe)
            or screen.career_end_confirm(probe)
        )
    ):
        if sc.is_post_race_stage(probe) or screen.career_end_confirm(probe):
            return True
        print("[auto-start] 识别到已在育成内（主页/训练页），自动执行初始化（读卡组/资质，保留本局友人与回合进度）…")
        return _run_career_init(adb, py, sc, cfg, preserve_progress=True)

    print(f"[auto-start] 当前不在育成主页（page={pre_info.get('page')}），自动识别并推进开局（{sc.display_name} / 牌組{deck_index}）…")
    start_cmd = [
        py, "tools/start_career.py", "--go",
        "--deck", str(deck_index),
        "--scenario", sc.name,
        "--tp-refill", str(cfg.get("tp_refill") or "bottle"),
        "--tp-jewel-cap", str(int(cfg.get("tp_jewel_cap", 3))),
    ]
    if cfg.get("uma_id"):
        start_cmd.extend(["--uma", str(cfg["uma_id"])])
    if cfg.get("uma_name"):
        start_cmd.extend(["--uma-name", str(cfg["uma_name"])])
    if cfg.get("borrow_card_id"):
        start_cmd.extend(["--borrow", str(cfg["borrow_card_id"])])
    if force_refill_once:
        start_cmd.append("--force-refill-once")

    rc, _ = run_tee(start_cmd)
    if rc != 0:
        print(f"[stop] auto-start 阶段「自动开局」失败（rc={rc}），停手")
        return False
    return _run_career_init(adb, py, sc, cfg)


def _run_single_career(
    adb: Adb,
    py: str,
    args,
    scenario,
    scfg: dict,
    *,
    run_idx: int,
    total_loops: int,
    auto_start: bool,
    auto_settle: bool,
    force_refill_once: bool,
) -> tuple[int, bool]:
    """执行单局育成。返回 `(exit_code, reached_career_end)`。"""
    if auto_start:
        if not ensure_career_started(
            adb,
            py,
            deck_index=args.deck,
            scenario=scenario,
            scfg=scfg,
            force_refill_once=force_refill_once,
        ):
            return 1, False

    state = json.loads(STATE.read_text(encoding="utf-8"))
    if args.turn is not None and run_idx == 1:
        state["turn"] = args.turn

    from app.core import umaai as _umaai
    _umaai_rt = _umaai.resolve_runtime()
    stamp = args.run_name
    if stamp and total_loops > 1:
        stamp = f"{stamp}_run{run_idx}"
    meta = {
        "python": sys.version.split()[0],
        "git": git_rev(),
        "scenario": scenario.name,
        "max_turns": args.max,
        "loop_index": run_idx,
        "loop_total": total_loops,
        "start_turn": state.get("turn"),
        "deck": json.loads((ROOT / "runtime" / "deck.json").read_text(encoding="utf-8"))
        if (ROOT / "runtime" / "deck.json").exists() else None,
        "umaai_profile": _umaai_rt["name"],
        "umaai_dir": str(_umaai_rt["uma_dir"]) if _umaai_rt["uma_dir"].exists() else None,
        "strategy": scfg,
    }
    runlog = RunLog(meta, stamp=stamp)
    print(f"[log] 整局日志（第 {run_idx}/{total_loops} 局）→ {runlog.dir}")
    print(
        f"[speed] 驱动={getattr(adb, 'backend_name', 'adb')} · "
        f"保存过程截图={'开' if frame_store.get_save_screenshots() else '关(出错自动留1张现场图)'}"
    )
    consume_stop_flag()

    # 整局复用同一个常驻 UmaAi 实例（仅启动一次，0 重复冷启，AI 强度 100% 不降）
    persistent_ai = _umaai.UmaAi() if hasattr(adb, "screenshot") else None

    def _dump_err_shot(tag: str, turn_no: int | None) -> None:
        if hasattr(adb, "save_error_shot"):
            dst = runlog.dir / "shots" / f"err_t{int(turn_no or 0):03d}_{tag}.png"
            saved = adb.save_error_shot(dst)
            if saved is not None:
                print(f"[error-shot] 已自动保存现场图 → {saved}")

    try:
        for i in range(args.max):
            if consume_stop_flag():
                print("[stop] 收到安全停手请求，正在收尾归档…")
                finalize_run(runlog, state, stop_reason="user_stopped", scenario=scenario)
                return 0, False
            if PAUSE_FLAG.exists():
                print("[pause] 已暂停育成，可自由操作模拟器；点「继续育成」后将自动识别画面并恢复…")
                while PAUSE_FLAG.exists():
                    if consume_stop_flag():
                        print("[stop] 暂停期间收到停止请求，正在收尾归档…")
                        finalize_run(runlog, state, stop_reason="user_stopped", scenario=scenario)
                        return 0, False
                    time.sleep(0.35)
                print("[pause] 收到继续育成指令，重新识别当前界面并同步卡组/资质…")
                scfg_resume = load_strategy_config()
                if not ensure_career_started(
                    adb,
                    py,
                    deck_index=args.deck,
                    scenario=scenario,
                    scfg=scfg_resume,
                ):
                    finalize_run(runlog, state, stop_reason="resume_init_failed", scenario=scenario)
                    return 1, False
                if STATE.is_file():
                    try:
                        state.update(json.loads(STATE.read_text(encoding="utf-8")))
                    except Exception:  # noqa: BLE001
                        pass
            status = "retry"
            extra: dict = {}
            turn_started = time.time() - 0.5
            for attempt in range(1, RETRIES + 1):
                try:
                    status, extra = one_turn(adb, py, state, i, args.max, runlog, scenario=scenario, ai=persistent_ai)
                except TypeError:
                    status, extra = one_turn(adb, py, state, i, args.max, runlog, scenario=scenario)
                if status in ("ok", "race", "ok_then_stop"):
                    break
                if status == "stop":
                    print("[stop] 不可恢复的问题，停手等用户")
                    break
                print(f"[retry] 回合尝试第 {attempt} 次失败（{extra.get('warnings')}），0.8 秒后重试…")
                time.sleep(0.8)
            if status == "stop":
                _dump_err_shot("stop", extra.get("turn", state.get("turn")))
                finalize_run(runlog, state, stop_reason=extra.get("warnings"), last_attempt=extra, scenario=scenario)
                return 1, False
            if status == "retry":
                print(f"[stop] 同一回合重试 {RETRIES} 次仍失败，停手等用户")
                _dump_err_shot("retry_exhausted", extra.get("turn", state.get("turn")))
                finalize_run(runlog, state, stop_reason="retries_exhausted", last_attempt=extra, scenario=scenario)
                return 1, False
            record_status = "ok" if status == "ok_then_stop" else status
            try:
                rec = collect_record(extra.get("turn", state.get("turn")), record_status, shot(adb, "loop_turn.png"),
                                     state, extra.get("place_text", ""), extra.get("exec_text", ""),
                                     extra.get("event", ""), extra.get("counts", (None, None)), runlog,
                                     extra=extra, turn_started=turn_started, scenario=scenario)
                if extra.get("warnings"):
                    rec["warnings"] = extra["warnings"]
                runlog.turn(rec)
            except Exception as exc:  # noqa: BLE001
                print(f"[warn] 写回合日志失败：{exc}")
            if status == "ok_then_stop":
                _dump_err_shot("stop_after_record", extra.get("turn", state.get("turn")))
                finalize_run(runlog, state, stop_reason=extra.get("stop_after_record"), last_attempt=extra, scenario=scenario)
                return 1, False
            if extra.get("career_finished"):
                print("[ok] 已到「培育結束確認」页，整局完成！")
                finalize_run(runlog, state, stop_reason="career_finished", last_attempt=extra, scenario=scenario)
                sk_cfg = skill_config.load_skill_config()
                want_end_skills = bool(sk_cfg.get("enabled") and sk_cfg.get("buy_at_end"))

                def _end_skill_hook(_adb, _shot):
                    print("[skill-final] 终局结算前自动点技能开始…")
                    fres = skill_buyer.run_skill_purchase(
                        _adb,
                        phase="final",
                        config=sk_cfg,
                        aptitudes=state.get("aptitude") or state.get("proper"),
                        from_page="career_end",
                        shot_dir=IMG,
                    )
                    if fres.get("bought"):
                        print(f"[skill-final] 终局习得 {len(fres['bought'])} 个技能：{', '.join(fres['bought'])}")
                    else:
                        print(f"[skill-final] 终局点技能结束：{fres.get('reason', 'done')}")

                if auto_settle and hasattr(adb, "screenshot"):
                    print("[settle] 已开启终局自动结算 → 开始自动结算并回到游戏大厅…")
                    sres = career_settle.run_settle_to_lobby(
                        adb,
                        shot_dir=IMG,
                        before_finish_hook=_end_skill_hook if want_end_skills else None,
                    )
                    if not sres.get("ok"):
                        _dump_err_shot("settle_fail", state.get("turn"))
                        print(f"[stop] 终局自动结算未完成：{sres.get('reason')}")
                        return 1, True
                else:
                    if want_end_skills and hasattr(adb, "screenshot"):
                        try:
                            _end_skill_hook(adb, None)
                        except Exception as exc:  # noqa: BLE001
                            print(f"[warn] 终局点技能异常：{exc}")
                    else:
                        print("[ok] 终局自动结算已关闭，安全停在培育结束确认页保留全部技能 Pt")
                return 0, True
            if consume_stop_flag():
                print("[stop] 本回合已完成，按安全停手请求收尾归档…")
                finalize_run(runlog, state, stop_reason="user_stopped", last_attempt=extra, scenario=scenario)
                return 0, False
            if (i + 1) % 10 == 0:
                print(f"[progress] {i + 1}/{args.max} 回合完成（turn≈{state.get('turn')}）")
            time.sleep(0.05)

        finalize_run(runlog, state, scenario=scenario)
        return 0, False
    finally:
        if persistent_ai is not None:
            try:
                persistent_ai.stop()
            except Exception:  # noqa: BLE001
                pass


def main(argv: list[str] | None = None) -> int:
    scfg = load_strategy_config()
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=1, help="每局最多跑几回合（默认 1）")
    ap.add_argument("--turn", type=int, help="起始回合（不给就用 state 里的）")
    ap.add_argument("--run-name", help="日志目录名（默认用时间戳）")
    ap.add_argument("--auto-start", dest="auto_start", action="store_true", default=True, help="默认开启：自动识别当前界面（大厅/选马/种马/编组/育成内）并推进")
    ap.add_argument("--no-auto-start", dest="auto_start", action="store_false", help="仅调试用：跳过开局与初始化自动识别")
    ap.add_argument("--deck", type=int, default=scfg.get("deck_index", 1), help="配合 --auto-start 使用的支援卡组编号")
    ap.add_argument("--loops", type=int, default=None, help="连续局数（默认读 strategy_config.json，1..99）")
    ap.add_argument("--auto-settle", dest="auto_settle", action="store_true", default=None, help="终局自动点完结算回大厅")
    ap.add_argument("--no-auto-settle", dest="auto_settle", action="store_false", help="终局停在培育结束确认页（保留技能 Pt）")
    ap.add_argument("--save-screenshots", dest="save_screenshots", action="store_true", default=None, help="保存全量过程截图（默认关闭，仅出错留1张现场图）")
    ap.add_argument("--no-save-screenshots", dest="save_screenshots", action="store_false", help="关闭过程截图保存（默认）")
    ap.add_argument("--force-refill-once", action="store_true", help="首局在大厅先主动点顶部 TP `+` 实测补 1 次体力")
    ap.add_argument("--scenario", type=str, default=scfg.get("scenario") or DEFAULT_SCENARIO, help="剧本名（默认 uaf）")
    args = ap.parse_args(argv)
    scenario = get_scenario(args.scenario)

    total_loops = max(1, min(99, int(args.loops if args.loops is not None else scfg.get("loop_count", 1))))
    auto_settle = bool(scfg.get("auto_settle", True) if args.auto_settle is None else args.auto_settle)
    save_shots = bool(scfg.get("save_screenshots", False) if args.save_screenshots is None else args.save_screenshots)
    frame_store.set_save_screenshots(save_shots)

    py = sys.executable
    adb = Adb(AdbConfig())

    try:
        for run_idx in range(1, total_loops + 1):
            scfg_now = load_strategy_config()
            if args.save_screenshots is None:
                frame_store.set_save_screenshots(bool(scfg_now.get("save_screenshots", False)))
            use_auto_start = bool(args.auto_start or run_idx > 1)
            rc, finished = _run_single_career(
                adb,
                py,
                args,
                scenario,
                scfg_now,
                run_idx=run_idx,
                total_loops=total_loops,
                auto_start=use_auto_start,
                auto_settle=auto_settle,
                force_refill_once=bool(args.force_refill_once and run_idx == 1),
            )
            if rc != 0:
                return rc
            if run_idx < total_loops:
                if not (finished and auto_settle):
                    print(f"[stop] 第 {run_idx}/{total_loops} 局未走完终局自动结算，停止后续连跑")
                    return 0
                print(f"\n========== 第 {run_idx}/{total_loops} 局已完成并回到大厅，1 秒后开第 {run_idx + 1} 局 ==========")
                time.sleep(1.0)
        return 0
    finally:
        if hasattr(adb, "close"):
            adb.close()


if __name__ == "__main__":
    raise SystemExit(main())
