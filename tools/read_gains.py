"""读「训练页那两行属性加成」——游戏真值。

一件事：训练页选中某格后，属性条上方会显示两行加成（第 0 行彩色小圈、第 1 行大号橙字），
真值＝两行相加。本工具用 `app/core/gain_reader.py`（原样搬自 MaaUma 的
`lightweight_gain_reader.py`）把 5 项属性 + 技能 Pt 全部读出来。

用法：
    python tools/read_gains.py                 # 现截一张，读当前选中训练格的加成
    python tools/read_gains.py runtime/img/gain_now.png
    python tools/read_gains.py --compare       # 同时问 UmaAi 拿它自己那张表，逐项对比
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.gain_reader import FIELDS, LightweightGainReader

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE = ROOT / "runtime" / "state.json"

CN = {"speed": "速", "stamina": "耐", "power": "力", "guts": "根", "wisdom": "智", "skill_pt": "Pt"}


def read_gains(path: Path) -> dict:
    """返回 {field: {"rows": [v0, v1], "total": v, "values": [...]}}"""
    import cv2
    import numpy as np

    buf = np.fromfile(str(path), dtype=np.uint8)
    image = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError(f"读不到图：{path}")
    if image.shape[:2] != (1280, 720):
        image = cv2.resize(image, (720, 1280), interpolation=cv2.INTER_AREA)
    reader = LightweightGainReader()
    out = {}
    # L'Arc 用 larc 那套补充模板 + bands 细化（MaaUma 在 scenario='larc' 时就是这么走的）
    for scenario in ("larc", None):
        candidates = reader.read_gains(image, scenario=scenario)
        out = {
            field: {
                "rows": [row["value"] for row in candidates[field]["rows"]],
                "total": candidates[field]["value"],
                "reason": candidates[field]["reason"],
                "raw": candidates[field]["raw_text"],
            }
            for field in FIELDS
        }
        if all(out[f]["total"] is not None for f in FIELDS):
            out["_scenario"] = scenario or "standard"
            return out
    out["_scenario"] = "partial"
    return out


RE_ROW = re.compile(r"^\|\s*(速|耐|力|根|智):\s*(\d+)\+(\d+)")
RE_PT = re.compile(r"^\|\s*pt:\s*(\d+)\+(\d+)")


def selected_index(path: Path) -> int | None:
    """这一帧选中的是第几格（0=速/1=耐/2=力/3=根/4=智）——用「確定」缎带的 x 判。"""
    from app.core import uaf

    rib = uaf.find_confirm(path)
    if rib is None:
        return None
    idx = min(range(5), key=lambda k: abs(uaf.TILE_CENTERS[k] - rib[0]))
    return idx if abs(uaf.TILE_CENTERS[idx] - rib[0]) <= 45 else None


def uma_table(column: int | None) -> dict[str, tuple[int, int]]:
    """问一遍 UmaAi，取它那张表里第 `column` 列（列序固定为 速/耐/力/根/智）。"""
    from app.core.umaai import UmaAi

    state = json.loads(STATE.read_text(encoding="utf-8"))
    ai = UmaAi(timeout=45.0)
    try:
        panel = ai.analyze(state)
    finally:
        ai.stop()
    table: dict[str, tuple[int, int]] = {}
    for line in panel.plain.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells:
            continue
        cell = cells[min(column or 0, len(cells) - 1)]
        m = re.match(r"^(速|耐|力|根|智):\s*(\d+)\+(\d+)", cell)
        if m:
            table[{"速": "speed", "耐": "stamina", "力": "power", "根": "guts", "智": "wisdom"}[m.group(1)]] = (
                int(m.group(2)), int(m.group(3)))
            continue
        m = re.match(r"^pt:\s*(\d+)\+(\d+)", cell)
        if m:
            table["skill_pt"] = (int(m.group(1)), int(m.group(2)))
    return table


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("image", nargs="?")
    ap.add_argument("--compare", action="store_true", help="同时问 UmaAi 并逐项对比")
    args = ap.parse_args(argv)

    path = Path(args.image) if args.image else None
    if path is None:
        from app.core.adb import Adb, AdbConfig

        path = IMG / "gain_now.png"
        Adb(AdbConfig()).screenshot(path)
        print(f"[shot] {path}")
    gains = read_gains(path)
    print(f"读法：{gains['_scenario']}")
    print("  项   第0行 第1行   合计")
    for field in FIELDS:
        item = gains[field]
        rows = item["rows"]
        print(f"  {CN[field]:<2}  {str(rows[0]):>5} {str(rows[1]):>5}  {str(item['total']):>5}"
              f"   ({item['reason']})")

    if args.compare:
        idx = selected_index(path)
        print(f"\n选中第 {None if idx is None else idx + 1} 格"
              f"（UmaAi 面板列序固定 速/耐/力/根/智，按同一列比）")
        table = uma_table(idx)
        print("  项   UmaAi        游戏        差")
        for field in FIELDS:
            mine = gains[field]["total"]
            theirs = table.get(field)
            if mine is None or theirs is None:
                print(f"  {CN[field]:<2}  {str(theirs):<12} {str(mine):<12} —")
                continue
            diff = (theirs[0] + theirs[1]) - mine
            print(f"  {CN[field]:<2}  {str(theirs[0]) + '+' + str(theirs[1]):<12} {str(mine):<12} {diff:+d}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
