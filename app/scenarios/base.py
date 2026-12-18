"""剧本插件抽象基类（6 组标准钩子）。

通用底座（`app/core/`、`tools/auto_loop.py`、`tools/execute_turn.py`、`tools/read_placement.py`）
只面向本基类编程；每过 3~4 个月游戏更新新剧本时，只需新建 `app/scenarios/<新剧本>/` 实现对应钩子。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class FriendCardConfig:
    """剧本友人/团队卡配置。"""

    card_id: int | None = None
    person_index: int = 1
    max_outings: int = 5
    names: tuple[str, ...] = ()
    used_state_key: str = "lianghua_outgoingUsed"
    stage_state_key: str = "lianghua_outgoingStage"


@dataclass
class Scenario:
    """剧本插件基类：所有钩子都提供安全默认实现，新剧本按需覆写。"""

    name: str = "generic"
    display_name: str = "Generic Career"
    template_subdir: str | None = None
    friend: FriendCardConfig = field(default_factory=FriendCardConfig)

    # ------------------------------------------------------------ 1. 开局选剧本 & 新局状态重置
    def match_scenario_select(self, shot: str | Path, bot_txt: str) -> tuple[bool, dict[str, Any]]:
        """在「選擇劇本」页判断当前是否选中了本剧本。返回 `(matched, extra_info)`。"""
        return True, {}

    def opening_popup_tap(self, shot: str | Path) -> tuple[int, int] | None:
        """开场进入育成前的剧本特有提示弹窗（如 UAF「可商量！」），命中返回点击坐标。"""
        return None

    def reset_new_career_state(self, state: dict[str, Any]) -> None:
        """开新局（read_deck）时清空剧本专属历史字段。"""
        return None

    # ------------------------------------------------------------ 2. 特有页面判据 & 拦截处理
    def is_non_training_page(self, shot: str | Path) -> bool:
        """是否处于本剧本特有的非训练页（用于训练界面与事件对话框一票否决）。"""
        return False

    def training_tile_evidence(self, shot: str | Path) -> dict[str, bool]:
        """训练界面的剧本特有辅助证据（例如 UAF 的横幅/五格徽章）。"""
        return {"banner": False, "tiles": False}

    def settle_stop_reason(self, shot: str | Path) -> str | None:
        """外出/休息/比赛结算时，若遇到本剧本特有舞台页或弹窗，返回原因标签（None 表示未命中）。"""
        return None

    def is_post_race_stage(self, shot: str | Path) -> bool:
        """比赛结束后是否直接进入了本剧本的大会/演出舞台页（算比赛已结束）。"""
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
        """处理主循环中本剧本特有的弹窗或舞台页。

        返回 `(handled, outcome, note)`:
        - `handled=False`：不是本剧本弹窗/舞台页，交回通用逻辑；
        - `outcome="retry"`：已处理完可继续循环；
        - `outcome="stop"`：处理失败需停手；
        - `note`：简短描述（供日志记录）。
        """
        return False, None, None

    # ------------------------------------------------------------ 3. 回合号与阶段推算
    def read_countdown(self, shot: str | Path) -> int | None:
        """读取剧本特有的倒计时数字（如 UAF 舉辦剩餘 N）。"""
        return None

    def infer_turn(
        self,
        shot: str | Path,
        rem: int | None,
        prev_turn: int | None,
        state: dict[str, Any],
    ) -> tuple[int | None, dict[str, Any]]:
        """结合剩餘回合与剧本特有倒计时推算当前 0 基回合号。

        返回 `(turn, meta)`，其中 `meta` 可含 `countdown`、`phase`、`warnings` 等。
        """
        from app.core import stats

        t = stats.turn_from_remaining(rem) if rem is not None else prev_turn
        return t, {"countdown": None, "phase": None, "warnings": []}

    # ------------------------------------------------------------ 4. 训练页特有状态采集
    def read_tile_extras(
        self,
        shot: str | Path,
        tile_idx: int,
        selected: int | None,
        state: dict[str, Any],
    ) -> dict[str, Any]:
        """在单个训练格截图上读取剧本特有状态（如 UAF 该格颜色）。"""
        return {}

    def collect_training_extras(
        self,
        adb: Any,
        shot: Path,
        state: dict[str, Any],
        *,
        img_dir: Path,
        dry: bool = False,
    ) -> dict[str, Any]:
        """遍历 5 格之后采集剧本特有的全局训练信息（如 UAF 15 格等级 + 商量角标）。"""
        return {}

    def read_before_decision(self, shot: str | Path, state: dict[str, Any]) -> dict[str, Any]:
        """单回合问 AI 之前，从当前训练页读取剧本特有实时状态（如 UAF 3 色激化与商量账本同步）。"""
        return {}

    # ------------------------------------------------------------ 5. 决策与训练前特有动作
    def extra_ai_samples(self, state: dict[str, Any]) -> int:
        """本回合需要向 AI 采样的次数（默认 1 次）。"""
        return 1

    def decide_pre_action(self, panels: list[Any], action: str | None, state: dict[str, Any]) -> dict[str, Any]:
        """AI 给出推荐动作后，决定是否需要执行剧本特有的前置动作（如 UAF 相谈改色）。"""
        return {"needed": False, "kind": None, "label": "无", "pairs": [], "reason": "", "scores": {}}

    def execute_pre_action(self, plan: dict[str, Any], state: dict[str, Any], py: str) -> tuple[bool, str | None]:
        """执行 `decide_pre_action` 决定的前置动作。返回 `(ok, error_note)`。"""
        return True, None

    # ------------------------------------------------------------ 6. 日志摘要与运行统计
    def format_digest_lines(self, state: dict[str, Any], place_out: str, exec_out: str) -> list[str]:
        """生成每回合人读摘要里属于本剧本的补充行。"""
        return []

    def collect_record_extras(self, state: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
        """给 turns.jsonl 补充剧本专属字段。"""
        return {}

    def count_milestones(self, state: dict[str, Any], tool_calls: list[dict[str, Any]]) -> dict[str, int]:
        """统计整局剧本里程碑次数（如 UAF 大会次数 `conferences`）。"""
        return {}
