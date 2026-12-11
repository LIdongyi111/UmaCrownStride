"""训练加成真值：MaaUma 的 `LightweightGainReader` + 本项目字形库兜底。

为什么要包一层：上游 Reader 的模板是按它自己那批截图标的。实测「根」加成那一格
（数字画在**金色胶囊**上）经常认不出——分段是对的（`status=present`），
但分类那两个数字的分差不够（例：`+6` 判成 6 分 0.911、8 分 0.859，差 0.052 < 上游 0.06 阈值），
于是整格变成 unresolved、合计给 None。

兜底做法：上游读不出来的项，把它的**字形掩码**（上游已经把加号和数字配好、归一成 32×32）
拿去问本项目自己的字形库 `data/glyphs/game_glyphs.json`（`app/core/glyphs.match_glyph`，
那套是 24×32 IoU + 数字变体合并，专门给「剩餘 N / 協商角标」用的）。
上面那个例子我们自己的库给 `6`（0.719）——和肉眼一致。

只在**上游失败**时才兜底，且要求兜底分 ≥0.65，两个库都不认就仍旧返回 None（不猜）。

来源与许可：`app/core/gain_reader.py` 是 MaaUma-Base 0.4.25 的原样副本（GNU GPL v3，
见 `data/events/LICENSE-MaaUma-Base-GPL-3.0.txt`），本模块只是包一层。
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from app.core import glyphs as _bank
from app.core.gain_reader import FIELDS, LightweightGainReader, segment_gain_row

CN = {"speed": "速", "stamina": "耐", "power": "力", "guts": "根",
      "wisdom": "智", "skill_pt": "Pt"}
OWN_BANK_MIN = 0.65

_reader: LightweightGainReader | None = None


def _get_reader() -> LightweightGainReader:
    global _reader
    if _reader is None:
        _reader = LightweightGainReader()
    return _reader


def load_frame(source) -> np.ndarray:
    """Path / str / ndarray → 720×1280 BGR。"""
    if isinstance(source, np.ndarray):
        frame = source
    else:
        buf = np.fromfile(str(source), dtype=np.uint8)
        frame = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if frame is None:
        raise RuntimeError(f"读不到图：{source}")
    if frame.shape[:2] != (1280, 720):
        frame = cv2.resize(frame, (720, 1280), interpolation=cv2.INTER_AREA)
    return frame


def _own_bank_digit(mask: np.ndarray) -> int | None:
    """上游的字形掩码 → 我们字形库的数字（不认就给 None）。"""
    if int(mask.sum()) < 20:
        return None
    result = _bank.match_glyph(np.asarray(mask, dtype=np.uint8))
    if result["ok"] and result["digit"] is not None and result["score"] >= OWN_BANK_MIN:
        return int(result["digit"])
    return None


def read(source, scenario: str = "larc") -> dict:
    """读当前选中训练格的两行加成。

    返回 {field: {"rows": [r0, r1], "total": int|None, "source": "upstream"|"own_bank"|"mixed"}}
    rows 里缺席的行为 0（上游规则：absent=0），读不出的行为 None 且 total=None。
    """
    frame = load_frame(source)
    reader = _get_reader()
    candidates = reader.read_gains(frame, scenario=scenario)
    out: dict[str, dict] = {}
    for field in FIELDS:
        raw_rows = candidates[field]["rows"]
        # 上游把「这一行没有数字」标成 status=absent（合计时按 0 算），
        # 但 row["value"] 在这种行上是 None；这里要按 absent → 0 补回来，否则合计会被算成 None。
        rows: list[int | None] = [
            0 if row.get("status") == "absent" else row.get("value") for row in raw_rows
        ]
        source_tag = "upstream"
        if candidates[field]["value"] is None:
            # 上游有项没读出来 → 就着它已经配好的字形，用我们自己的库再认一遍
            index = FIELDS.index(field)
            for row_index in (0, 1):
                if rows[row_index] is not None:
                    continue
                segment = segment_gain_row(frame, row_index, index)
                if segment["status"] == "absent":
                    rows[row_index] = 0
                    continue
                if segment["status"] != "present":
                    continue
                digits = [_own_bank_digit(glyph[1]) for glyph in segment["glyphs"]]
                if digits and all(d is not None for d in digits) and 1 <= len(digits) <= 3:
                    rows[row_index] = int("".join(str(d) for d in digits))
                    source_tag = "own_bank"
        total = None if any(value is None for value in rows) else sum(rows)
        out[field] = {"rows": rows, "total": total, "source": source_tag}
    return out


def label(gains: dict) -> str:
    """一行短标签，便于日志打印。"""
    return " ".join(
        f"{CN[f]}{gains[f]['total'] if gains[f]['total'] is not None else '?'}" for f in FIELDS)
