"""新剧本空白模板（直接复制整个 `_template/` 目录改名使用）。

使用步骤（详细说明见 `docs/新剧本接入指南.md`）：
1. 复制 `app/scenarios/_template/` → `app/scenarios/<新剧本名>/`
2. 把类名 `TemplateScenario` 改成你的剧本类（例如 `GffScenario`），改好 `name`、`display_name`、`template_subdir`、`friend`
3. 按需实现下面 6 组钩子（不需要的直接删掉或保留 `super()` 默认行为）
4. 在 `app/scenarios/__init__.py` 里调用 `register_scenario(...)` 注册新剧本
5. 把本剧本专属的截图模板放进 `data/scenarios/<新剧本名>/`
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.core import stats as core_stats
from app.core import vision
from app.scenarios.base import FriendCardConfig, Scenario


class TemplateScenario(Scenario):
    """新剧本接入模板：保留 6 组标准钩子签名与中文注释。"""

    def __init__(self) -> None:
        super().__init__(
            name="template",
            display_name="新剧本显示名（例如：豐食祭 / 機械杯）",
            template_subdir="template",
            friend=FriendCardConfig(
                card_id=None,              # 填新剧本友人/团队卡的 cardID
                person_index=1,            # 友人卡在 persons 里的序号（按卡组惯例调整）
                max_outings=5,             # 友人外出最大段数
                names=("友人名繁體", "友人名简体"),
                used_state_key="friend_outgoingUsed",
                stage_state_key="friend_outgoingStage",
            ),
        )

    # ------------------------------------------------------------ 1. 开局选剧本 & 新局状态重置
    def match_scenario_select(self, shot: str | Path, bot_txt: str) -> tuple[bool, dict[str, Any]]:
        """在「選擇劇本」页确认当前选中的是不是本剧本。

        提示：把剧本横幅截成 `data/scenarios/<新剧本名>/scenario_banner.png`，
        然后用 `vision.template_path("scenario_banner", scenario=self.name)` 加载匹配。
        """
        _ = (shot, vision)
        matched = self.display_name in bot_txt
        return matched, {"matched_by": "ocr" if matched else "none"}

    def opening_popup_tap(self, shot: str | Path) -> tuple[int, int] | None:
        """开场/切回合时若本剧本会弹特有提示窗（比如“可XX！”），命中返回关闭坐标 (x, y)。"""
        _ = shot
        return None

    def reset_new_career_state(self, state: dict[str, Any]) -> None:
        """开新局（read_deck）时清空上一局残留的本剧本专属字段。"""
        state[self.friend.used_state_key] = 0

    # ------------------------------------------------------------ 2. 特有页面判据 & 拦截处理
    def is_non_training_page(self, shot: str | Path) -> bool:
        """本剧本特有的非训练页（例如大赛舞台、小游戏界面、料理制作页），返回 True 防止误点。"""
        _ = shot
        return False

    def training_tile_evidence(self, shot: str | Path) -> dict[str, bool]:
        """训练页的本剧本辅助视觉证据（没有就保持 False，通用底座会靠「確定」缎带识别）。"""
        _ = shot
        return {"banner": False, "tiles": False}

    def settle_stop_reason(self, shot: str | Path) -> str | None:
        """外出/休息/比赛结算等待时，如果遇到本剧本特有舞台/弹窗，返回简短标签让结算安全结束。"""
        _ = shot
        return None

    def is_post_race_stage(self, shot: str | Path) -> bool:
        """比赛结束后如果会直接进入本剧本的大会/演出页，返回 True。"""
        _ = shot
        return False

    def handle_blocker(
        self,
        adb: Any,
        shot: Path,
        py: str,
        state: dict[str, Any],
        *,
        run_tool_fn: Any = None,
    ) -> tuple[bool, str | None, str | None]:
        """在主循环遇到本剧本特有的舞台页/弹窗时接管处理。

        返回 `(handled, outcome, note)`：
        - `(False, None, None)`：不是本剧本页面，交给通用逻辑
        - `(True, "retry", "说明")`：处理完了，主循环继续下一轮检测
        - `(True, "stop", "原因")`：处理失败，立刻安全停手
        """
        _ = (adb, shot, py, state, run_tool_fn)
        return False, None, None

    # ------------------------------------------------------------ 3. 回合号与阶段推算
    def read_countdown(self, shot: str | Path) -> int | None:
        """如果本剧本左上角有专属倒计时（如距离试炼/大会剩 N 回合），在这里 OCR 读取。"""
        _ = shot
        return None

    def infer_turn(
        self,
        shot: str | Path,
        rem: int | None,
        prev_turn: int | None,
        state: dict[str, Any],
    ) -> tuple[int | None, dict[str, Any]]:
        """结合剩餘回合与本剧本倒计时推算 0 基回合号（默认直接用通用剩餘回合推算）。"""
        countdown = self.read_countdown(shot)
        turn = core_stats.turn_from_remaining(rem) if rem is not None else prev_turn
        return turn, {"countdown": countdown, "phase": None, "warnings": []}

    # ------------------------------------------------------------ 4. 训练页特有状态采集
    def read_tile_extras(
        self,
        shot: str | Path,
        tile_idx: int,
        selected: int | None,
        state: dict[str, Any],
    ) -> dict[str, Any]:
        """遍历 5 个训练格时，顺手读这一格的本剧本专属信息（例如食材图标、能量等级等）。"""
        _ = (shot, tile_idx, selected, state)
        return {}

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
        """遍历完 5 格之后，采集本剧本全局状态并写进 `state`（如背包素材、设施等级、计量条）。"""
        _ = (adb, shot, state, img_dir, dry, no_levels)
        return {"ok": True}

    def read_before_decision(self, shot: str | Path, state: dict[str, Any]) -> dict[str, Any]:
        """每次问 AI 之前，从当前训练页补读实时状态（如当前触发的 buff 或可用次数）。"""
        _ = (shot, state)
        return {}

    # ------------------------------------------------------------ 5. 决策与训练前特有动作
    def extra_ai_samples(self, state: dict[str, Any]) -> int:
        """本回合需要向 AI 采样几次（默认 1 次）。"""
        _ = state
        return 1

    def decide_pre_action(self, panels: list[Any], action: str | None, state: dict[str, Any]) -> dict[str, Any]:
        """AI 选好训练格后，判断训练前要不要先做本剧本专属动作（如做料理/开技能/商量）。"""
        _ = (panels, action, state)
        return {"needed": False, "kind": None, "label": "无", "pairs": [], "reason": "", "scores": {}}

    def execute_pre_action(self, plan: dict[str, Any], state: dict[str, Any], py: str) -> tuple[bool, str | None]:
        """真正执行上面决定的训练前动作，成功返回 `(True, None)`，失败返回 `(False, "原因")` 停手。"""
        _ = (plan, state, py)
        return True, None

    # ------------------------------------------------------------ 6. 日志摘要与运行统计
    def format_digest_lines(self, state: dict[str, Any], place_out: str, exec_out: str) -> list[str]:
        """往每回合可读摘要（`runtime/turns.md`）里补充几行本剧本状态。"""
        _ = (state, place_out, exec_out)
        return []

    def collect_record_extras(self, state: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
        """往每回合 JSONL 日志（`turns.jsonl`）里补充本剧本专属字段。"""
        _ = (state, extra)
        return {}

    def count_milestones(self, state: dict[str, Any], tool_calls: list[dict[str, Any]]) -> dict[str, int]:
        """整局结束时统计本剧本里程碑次数（例如大会/试炼/大丰收次数）。"""
        _ = (state, tool_calls)
        return {"conferences": 0}
