"""向后兼容薄壳：已拆分为通用界面模块 `app.core.screen` 与 UAF 剧本插件 `app.scenarios.uaf.vision`。

新代码请直接引用：
- 通用主界面/按钮/缎带/终局页：`from app.core import screen`
- UAF 专属红黄蓝/15 级/激化/商量/大会舞台：`from app.scenarios.uaf import vision as uaf_vision`
"""

from __future__ import annotations

from pathlib import Path

from app.core.screen import (
    HOME_TRAIN_THRESHOLD,
    RACE_BTN_THRESHOLD,
    TILE_CENTERS,
    TILE_NAME,
    TILE_X,
    at_home,
    career_end_confirm,
    find_confirm,
    find_green_button,
    find_race_skip_button,
    outing_available,
    race_day,
    selected_tile,
)
from app.core.screen import training_screen_evidence as _generic_training_screen_evidence
from app.scenarios.uaf.vision import (
    BANNER_SCAN,
    BOOST_BOX_X,
    BOOST_BOX_Y,
    BUFF_HUE,
    COLOR_CN,
    COLORS,
    CONSULT_BADGE_SCAN,
    CONSULT_BADGE_SCAN_TRAINING,
    DETAIL_ROWS,
    EMBLEM_BOX,
    EMBLEM_REL,
    LEVEL_BOX_X,
    LEVEL_ROW_Y,
    PANEL_CLOSE,
    PANEL_I,
    ROW_ANCHOR_BANDS,
    ROW_ANCHORS,
    _classify,
    _fractions,
    _pill_digit,
    _read_level_slot_glyph,
    _row_anchors,
    boosted_color,
    consultable_popup,
    describe,
    festival_stage,
    find_consult_badge,
    flatten,
    is_non_training_page,
    read_boosted_color,
    read_buffs,
    read_consult_times,
    read_levels,
    read_levels_detail,
    read_levels_live,
    read_selected_color,
    read_tile_colors,
    training_tile_evidence,
)


def training_screen_evidence(shot: str | Path) -> dict:
    """兼容旧签名：组合通用训练页证据 + UAF 专属证据与非训练页一票否决。"""
    return _generic_training_screen_evidence(
        shot,
        extra_evidence=training_tile_evidence,
        extra_non_training=is_non_training_page,
    )
