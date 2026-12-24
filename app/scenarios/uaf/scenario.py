"""U.A.F. 剧本插件实现（汇总全部 6 组标准钩子）。"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from app.core import stats as core_stats
from app.core import tool_runner, vision
from app.scenarios.base import FriendCardConfig, Scenario
from app.scenarios.uaf import consult, consult_choice, turn as uaf_turn, vision as uaf_vision

ROOT = Path(__file__).resolve().parents[3]
COLOR_CODE = {"blue": 1, "red": 2, "yellow": 3}
COLOR_CN = {"blue": "蓝", "red": "红", "yellow": "黄"}
CN_TO_EN = {"蓝": "blue", "红": "red", "黄": "yellow"}


def consult_pairs(spec: str | None) -> list[tuple[str, str]]:
    """把 UmaAi 的相谈字符串（如 '黄->红' / '全蓝'）翻译成 [(from_en, to_en), ...]。"""
    if not spec or spec == "无":
        return []
    if "->" in spec:
        a, b = spec.split("->", 1)
        if a in CN_TO_EN and b in CN_TO_EN:
            return [(CN_TO_EN[a], CN_TO_EN[b])]
    if spec.startswith("全") and len(spec) == 2 and spec[1] in CN_TO_EN:
        target = CN_TO_EN[spec[1]]
        return [(c, target) for c in ("blue", "red", "yellow") if c != target]
    return []


class UafScenario(Scenario):
    """U.A.F. Ready GO! 剧本插件。"""

    def __init__(self) -> None:
        super().__init__(
            name="uaf",
            display_name="U.A.F. Ready GO!",
            template_subdir="uaf",
            friend=FriendCardConfig(
                card_id=30188,
                person_index=1,
                max_outings=5,
                names=("都留岐涼花", "都留岐凉花", "都留岐", "涼花", "凉花"),
                used_state_key="lianghua_outgoingUsed",
                stage_state_key="lianghua_outgoingStage",
            ),
        )

    # ------------------------------------------------------------ 1. 开局选剧本 & 新局重置
    def match_scenario_select(self, shot: str | Path, bot_txt: str) -> tuple[bool, dict[str, Any]]:
        try:
            score = vision.match_score(vision.load(shot), "scenario_uaf_banner", scenario="uaf", roi=(100, 780, 620, 970))
        except Exception:  # noqa: BLE001
            score = 0.0
        matched = (
            (score >= 0.75)
            or ("靈魂共鳴" in bot_txt)
            or ("灵魂共鸣" in bot_txt)
            or ("灵魂的共鸣" in bot_txt)
            or ("综合性运动会" in bot_txt)
            or ("U.A.F" in bot_txt.upper())
        )
        return matched, {"is_uaf": matched, "uaf_score": round(score, 3)}

    def opening_popup_tap(self, shot: str | Path) -> tuple[int, int] | None:
        if uaf_vision.consultable_popup(shot):
            return (360, 835)
        return None

    def reset_new_career_state(self, state: dict[str, Any]) -> None:
        state["uaf_phase"] = None
        state["uaf_winCounts"] = []
        state["uaf_winHistory"] = [False] * 75
        state["uaf_rankGainIncreased"] = False
        state["uaf_trainingLevel"] = [1] * 15
        state["uaf_trainingColor"] = [1, 1, 1, 1, 1]
        state["uaf_buffActivated"] = [0, 0, 0]
        state["uaf_buffNum"] = [0, 0, 0]
        state["uaf_xiangtanRemain"] = 3
        state["uafRemain"] = 23
        state["lianghua_outgoingUsed"] = 0
        state["lianghua_outgoingStage"] = 0
        consult.reset()

    # ------------------------------------------------------------ 2. 特有页面与拦截处理
    def is_non_training_page(self, shot: str | Path) -> bool:
        return uaf_vision.is_non_training_page(shot)

    def training_tile_evidence(self, shot: str | Path) -> dict[str, bool]:
        return uaf_vision.training_tile_evidence(shot)

    def settle_stop_reason(self, shot: str | Path) -> str | None:
        if uaf_vision.festival_stage(shot):
            return "uaf_stage"
        if uaf_vision.consultable_popup(shot):
            return "consultable_popup"
        return None

    def is_post_race_stage(self, shot: str | Path) -> bool:
        return uaf_vision.festival_stage(shot)

    def handle_blocker(
        self,
        adb: Any,
        shot: Path,
        py: str,
        state: dict[str, Any],
        *,
        run_tool_fn: Any = None,
    ) -> tuple[bool, str | None, str | None]:
        def _run(cmd: list[str], timeout: int = 300) -> int:
            if run_tool_fn is None:
                return tool_runner.run_tool(cmd, timeout=timeout)[0]
            try:
                return run_tool_fn(cmd, timeout=timeout)
            except TypeError:
                return run_tool_fn(cmd)

        if uaf_vision.consultable_popup(shot):
            print("[popup] 「可商量！」弹窗 → 点關閉 (360, 835)")
            adb.tap(360, 835, settle=2.0)
            return True, "retry", "consultable_popup"
        if uaf_vision.festival_stage(shot):
            from app.core.strategy_config import load_strategy_config

            scfg = load_strategy_config()
            if scfg.get("skill_pt_mode") == "manual_pause":
                print("[stop] 检测到 U.A.F. 大会舞台页，已开启「每场大会前暂停」，停手供你手动加技能")
                return True, "stop", "uaf_manual_pause"
            if not scfg.get("auto_blockers", True):
                print("[stop] 检测到 U.A.F. 大会舞台页，但已关闭「自动处理大会与继承」，安全停手")
                return True, "stop", "auto_blockers_disabled"
            print("[uaf] 检测到 U.A.F. 大会舞台页 → 调 do_uaf.py --go（不消耗回合）")
            rc = _run([py, str(ROOT / "tools" / "do_uaf.py"), "--go"], timeout=360)
            if rc != 0:
                print(f"[stop] U.A.F. 大会没走完（rc={rc}），停手")
                return True, "stop", f"do_uaf rc={rc}"
            print("[uaf] 大会结束 → 读累计优胜写 uaf_winHistory")
            _run([py, str(ROOT / "tools" / "read_uaf_wins.py"), "--write"], timeout=120)
            return True, "retry", "uaf_conference"
        return False, None, None

    # ------------------------------------------------------------ 3. 回合号与阶段推算
    def read_countdown(self, shot: str | Path) -> int | None:
        return uaf_turn.uaf_remaining(shot)

    def infer_turn(
        self,
        shot: str | Path,
        rem: int | None,
        prev_turn: int | None,
        state: dict[str, Any],
    ) -> tuple[int | None, dict[str, Any]]:
        uaf_rem = uaf_turn.uaf_remaining(shot)
        warnings: list[str] = []
        phase = state.get("uaf_phase")

        if prev_turn is not None and prev_turn >= 72:
            state["uaf_phase"] = "URA"
            return prev_turn, {"countdown": uaf_rem, "phase": "URA", "warnings": warnings}

        # 新日期回合逻辑：
        # 1) 出道赛后（顶部有明确月份）：直接按顶部真实日期精确换算回合号（12..71）
        # 2) 出道赛前（顶部含「出道」）：直接按左上角「还剩 N 回合」精确换算（turn = 11 - N，0..10）
        # 3) 仅在两者都读不出时，才回退用 UAF 倒计时 / prev_turn 兜底
        dt_txt = ""
        exact_turn: int | None = None
        try:
            from app.core import ocr as _ocr, races as _races

            dt_txt = "".join(ln.text for ln in _ocr.ocr_region(shot, (105, 22, 445, 92), scale=2))
            exact_turn = _races.turn_from_date(dt_txt)
        except Exception:  # noqa: BLE001
            exact_turn = None

        if exact_turn is None and ("出道" in dt_txt):
            if rem is not None and 1 <= int(rem) <= 11:
                exact_turn = 11 - int(rem)
            elif rem is None and prev_turn is not None and prev_turn >= 10:
                exact_turn = 11

        if exact_turn is not None:
            return exact_turn, {"countdown": uaf_rem, "phase": phase, "warnings": warnings}

        # 兜底：日期与出道前均未读出时才回退 UAF 倒计时 / prev_turn
        hint = core_stats.turn_from_remaining(rem) if (prev_turn is None and rem is not None) else prev_turn
        t = uaf_turn.turn_from_uaf(uaf_rem, hint=hint)
        if t is None:
            t = hint
        if prev_turn is not None and t is not None and abs(t - prev_turn) > 3:
            warnings.append(f"UAF 读数跳变 {prev_turn}→{t}（uaf={uaf_rem}），改用 prev")
            t = prev_turn
        return t, {"countdown": uaf_rem, "phase": phase, "warnings": warnings}

    # ------------------------------------------------------------ 4. 训练页特有状态采集
    def read_tile_extras(
        self,
        shot: str | Path,
        tile_idx: int,
        selected: int | None,
        state: dict[str, Any],
    ) -> dict[str, Any]:
        colors = uaf_vision.read_tile_colors(shot, selected=selected)
        c = colors[tile_idx] if 0 <= tile_idx < len(colors) else None
        return {"color": c, "color_code": COLOR_CODE.get(c) if c else None, "colors": colors}

    def collect_training_extras(
        self,
        adb: Any,
        shot: Path,
        state: dict[str, Any],
        *,
        img_dir: Path,
        dry: bool = False,
        no_levels: bool = False,
    ) -> dict[str, Any]:
        from app.core import screen as core_screen

        out: dict[str, Any] = {"ok": True}
        if dry:
            return out

        # 1) 15 个竞技等级（点 ⓘ → 读 → 關閉）
        active_shot = shot
        if not no_levels:
            lv_shot = img_dir / "uaf_levels.png"
            levels = uaf_vision.read_levels_live(adb, lv_shot)
            detail = {c: levels[c]["levels"] for c in uaf_vision.COLORS}
            if all(levels[c]["ok"] for c in uaf_vision.COLORS):
                flat = uaf_vision.flatten(levels)
                state["uaf_trainingLevel"] = flat
                out["levels_ok"] = True
                out["levels"] = flat
                print(
                    "→ uaf_trainingLevel = "
                    + " / ".join(f"{uaf_vision.COLOR_CN[c]}Lv{sum(levels[c]['levels'])}" for c in uaf_vision.COLORS)
                    + f" {flat}"
                )
            else:
                out["levels_ok"] = False
                out["levels_raw"] = levels
                print(f"[warn] 三色等级没读全（保持原值）：{detail}")

            back = img_dir / "place_back.png"
            ev_back = {"is_training": False}
            returned = False
            for attempt in range(3):
                if attempt > 0:
                    print(f"[warn] 等级弹窗未关闭，补点「关闭」({uaf_vision.PANEL_CLOSE}) 第 {attempt} 次")
                    adb.tap(*uaf_vision.PANEL_CLOSE, settle=0.30)
                deadline = time.monotonic() + (2.0 if attempt == 0 else 1.8)
                while True:
                    adb.screenshot(back)
                    ev_back = core_screen.training_screen_evidence(
                        back,
                        extra_evidence=self.training_tile_evidence,
                        extra_non_training=self.is_non_training_page,
                    )
                    if ev_back["is_training"] or core_screen.at_home(back):
                        returned = True
                        break
                    if time.monotonic() >= deadline:
                        break
                    time.sleep(0.06)
                if returned:
                    break
            if not returned:
                print("[stop] 读完等级没回到训练界面，上层别乱点")
                out["ok"] = False
                return out
            active_shot = back

        # 2) 商量角标（优先直接复用同一帧，读不到再快速补拍最多 3 帧）
        badge = uaf_vision.read_consult_times(active_shot)
        if not badge["ok"]:
            badge_shot = img_dir / "place_back.png"
            for _ in range(3):
                time.sleep(0.12)
                adb.screenshot(badge_shot)
                badge = uaf_vision.read_consult_times(badge_shot)
                if badge["ok"]:
                    active_shot = badge_shot
                    break
        if badge["ok"] and badge["value"] is not None:
            consult.adopt(badge["value"])
            state["uaf_xiangtanRemain"] = badge["value"]
            print(f"→ uaf_xiangtanRemain = {badge['value']}（角标，字形分 {badge['score']}）")
        else:
            state["uaf_xiangtanRemain"] = int(consult.remaining())
            print(f"[warn] 商量角标没读出来（rect={badge['rect']}），沿用账本值 {state['uaf_xiangtanRemain']}")
        out["consult"] = badge

        # 3) 3 色激化（buff：直接复用同一帧，不再重拍）
        buffs = uaf_vision.read_buffs(active_shot)
        anchors = buffs.get("_anchors", {})
        buff_activated = [1 if buffs[c]["active"] else 0 for c in uaf_vision.COLORS]
        buff_num = [int(buffs[c]["num"] or 0) for c in uaf_vision.COLORS]
        print(f"→ 激化 activated={buff_activated} num={buff_num}（行锚点 {anchors}）")
        prev_nums = state.get("uaf_buffNum") or [0, 0, 0]
        for idx, color in enumerate(uaf_vision.COLORS):
            if buffs[color]["active"] and buffs[color]["num"] is None:
                prev = int(prev_nums[idx] or 0) if idx < len(prev_nums) else 0
                fallback = prev if prev > 0 else 1
                buff_num[idx] = fallback
                print(
                    f"[warn] {uaf_vision.COLOR_CN[color]}行有激化胶囊但「還剩N次」读不出"
                    f"（字形分 {buffs[color].get('score')}）→ 记 {fallback}（上次 {prev or '无'}）"
                )
        state["uaf_buffActivated"] = buff_activated
        state["uaf_buffNum"] = buff_num
        out["buffs"] = {"activated": buff_activated, "num": buff_num}
        out["last_shot"] = active_shot
        return out

    def read_before_decision(self, shot: str | Path, state: dict[str, Any]) -> dict[str, Any]:
        buffs = uaf_vision.read_buffs(shot)
        activated = [1 if buffs[c]["active"] else 0 for c in ("blue", "red", "yellow")]
        nums = [int(buffs[c]["num"] or 0) if buffs[c]["active"] else 0 for c in ("blue", "red", "yellow")]
        state["uaf_buffActivated"] = activated
        state["uaf_buffNum"] = nums

        c_res = uaf_vision.read_consult_times(shot)
        if c_res["ok"] and c_res["value"] is not None:
            consult.adopt(c_res["value"])
        state["uaf_xiangtanRemain"] = consult.remaining()
        return {"buffs": buffs, "activated": activated, "nums": nums, "consult_left": state["uaf_xiangtanRemain"]}

    # ------------------------------------------------------------ 5. 决策与训练前动作（相谈）
    def decide_pre_action(
        self,
        panels: list[Any],
        action: str | None,
        state: dict[str, Any],
        *,
        margin: int | None = None,
    ) -> dict[str, Any]:
        left = consult.remaining()
        use_margin = consult_choice.MARGIN if margin is None else int(margin)
        decision = consult_choice.decide(panels, action, margin=use_margin, left=left)
        spec = decision.get("consult", "无")
        pairs = consult_pairs(spec)
        return {
            "needed": bool(pairs),
            "kind": "consult" if pairs else None,
            "label": spec,
            "pairs": pairs,
            "reason": decision.get("reason", ""),
            "scores": decision.get("scores", {}),
        }

    def execute_pre_action(
        self, plan: dict[str, Any], state: dict[str, Any], py: str, *, adb: Any = None
    ) -> tuple[bool, str | None]:
        pairs = plan.get("pairs") or []
        if not pairs:
            return True, None
        for src, dst in pairs:
            before = consult.remaining()
            print(f"  商量：{COLOR_CN[src]} → {COLOR_CN[dst]}")
            if adb is not None:
                from tools import do_consult as _do_consult

                rc = _do_consult.run_consult(adb, src_name=COLOR_CN[src], dst_name=COLOR_CN[dst], go=True)
            else:
                rc, _ = tool_runner.run_tool(
                    [py, str(ROOT / "tools" / "do_consult.py"), "--from", COLOR_CN[src], "--to", COLOR_CN[dst], "--go"],
                    timeout=90,
                )
            after = consult.remaining()
            if rc != 0 or after >= before:
                msg = f"商量没生效（do_consult rc={rc}，商量剩 {before}→{after}）"
                print(f"[stop] {msg}，盘面没变，不继续训练，停手")
                return False, msg
        return True, None

    # ------------------------------------------------------------ 6. 日志摘要与统计
    def format_digest_lines(self, state: dict[str, Any], place_out: str, exec_out: str) -> list[str]:
        lines: list[str] = []
        lv = state.get("uaf_trainingLevel") or []
        if len(lv) == 15:
            b, r, y = sum(lv[:5]), sum(lv[5:10]), sum(lv[10:15])
            lines.append(f"  等级：蓝{b} 红{r} 黄{y}（15 格 {'/'.join(str(x) for x in lv)}）")
        colors = state.get("uaf_trainingColor") or []
        if len(colors) == 5:
            cname = {1: "蓝", 2: "红", 3: "黄"}
            tname = ("速", "耐", "力", "根", "智")
            lines.append("  颜色：" + " ".join(f"{tname[i]}{cname.get(colors[i], '?')}" for i in range(5)))
        m_c = re.search(r"相谈决策：([^\n]+)", exec_out or "")
        if m_c:
            lines.append(f"  相谈决策：{m_c.group(1).strip()}")
        return lines

    def collect_record_extras(self, state: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
        return {
            "uaf_phase": state.get("uaf_phase"),
            "uaf_trainingColor": state.get("uaf_trainingColor"),
            "uaf_trainingLevel": state.get("uaf_trainingLevel"),
            "uaf_buffActivated": state.get("uaf_buffActivated"),
            "uaf_buffNum": state.get("uaf_buffNum"),
            "consult_stock": consult.remaining(),
        }

    def count_milestones(self, state: dict[str, Any], tool_calls: list[dict[str, Any]]) -> dict[str, int]:
        seen_calls: set[tuple] = set()
        for tc in tool_calls:
            cmd_str = " ".join(str(a) for a in (tc.get("cmd") or []))
            if tc.get("rc") == 0 and "do_uaf.py" in cmd_str:
                seen_calls.add((tc.get("at"), cmd_str))
        from_state = len(state.get("uaf_winCounts") or [])
        return {"conferences": max(len(seen_calls), from_state)}
