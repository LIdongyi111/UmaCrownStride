"""站位采集：遍历 5 个训练格 → 每格认人头 → 拼 personDistribution 写进状态。

为什么必须遍历：人头只显示「当前选中」那个训练。旧会话实测过，点 1/2/3/4 格、跳过挂着
「確定」的那格，不会触发训练，所以遍历是安全的。

顺带在每次选中时读左侧「類別」的 +N 徽章 → 该训练当前的颜色（比按格子坐标取样稳，
因为换选中格时整排格子会挪位置）。

用法：
    python tools/read_placement.py            # 真机跑一遍
    python tools/read_placement.py --dry      # 只看结果，不写 state
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import bond, cards, heads, heads_geometry, uaf, vision
from app.core.adb import Adb, AdbConfig

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STATE_FILE = ROOT / "runtime" / "state.json"
DECK_JSON = ROOT / "runtime" / "deck.json"
TILE_TAP_Y = 1085
SETTLE = 1.8

NPC_PERSON = {9001: 6, 9002: 7, 9003: 8}  # 理事长/记者…（自采头像用的合成 charaId）


def deck_chara_map() -> dict[int, int]:
    """charaId → persons 下标（persons 前 6 个按卡组顺序排，见 tools/read_deck.py）。"""
    if not DECK_JSON.exists():
        raise SystemExit("还没有 runtime/deck.json，先跑 tools/read_deck.py")
    deck = json.loads(DECK_JSON.read_text(encoding="utf-8"))["cardIds"]
    db = cards.card_db()
    out = {db[cid]["charaId"]: i for i, cid in enumerate(deck) if cid}
    out.update(NPC_PERSON)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="只打印，不写 state")
    args = ap.parse_args(argv)

    adb = Adb(AdbConfig())
    entry = IMG / "place_selected.png"
    adb.screenshot(entry)
    # 别卡在 vision.classify 上：它靠 vital_bar 模板，换个场景（练功房/泳池）就掉到 0.7 判成 unknown。
    # 训练界面的硬证据是「確定」角标 + 那一排训练格。
    # 训练界面的硬证据：底部那行「119/1704 135/1500 …」五个属性数字能读全
    # ⚠️ 主界面也有属性行和类別面板，光看数字会把主界面当训练界面（2026-12-11 踩过：
    #    在主界面按格子坐标点下去，点开了「商量」弹窗）。训练界面独有的硬证据是
    #    y≈185~235 那条「球類/搏鬥/自由 + 設施名」横幅——主界面那个位置是天空/类別面板。
    ev = uaf.training_screen_evidence(entry)
    if not ev["is_training"]:
        print(f"不在训练界面，一下都不点：{ev}")
        return 1

    selected = uaf.selected_tile(entry)
    print(f"入口选中第 {selected + 1 if selected is not None else '?'} 格")

    shots: dict[int, Path] = {selected: entry} if selected is not None else {}
    for i in [i for i in range(5) if i != selected]:
        x = (uaf.TILE_X[i][0] + uaf.TILE_X[i][1]) // 2
        adb.tap(x, TILE_TAP_Y, settle=SETTLE)
        shots[i] = IMG / f"tile{i}.png"
        adb.screenshot(shots[i])
    if selected is not None:
        x = (uaf.TILE_X[selected][0] + uaf.TILE_X[selected][1]) // 2
        adb.tap(x, TILE_TAP_Y, settle=SETTLE)
        print(f"已点回第 {selected + 1} 格")

    chara2person = deck_chara_map()
    entry_colors = uaf.read_tile_colors(entry, selected)  # 兜底：入口截图按徽章/底色读一遍
    colors: list[str | None] = [None] * 5
    distribution: list[list[int]] = []
    friendship: dict[int, int] = {}
    hints: set[int] = set()
    unknown: list[str] = []

    for i in range(5):
        shot = shots.get(i)
        if shot is None:
            distribution.append([])
            continue
        color = uaf.read_selected_color(shot)  # 这格刚被点中，上方横幅底色就是它当前的颜色
        if color is None:
            color = uaf.read_tile_colors(shot, i)[i]
        if color is None:
            color = entry_colors[i]
        colors[i] = color
        img = np.asarray(Image.open(shot).convert("RGB"))
        # 几何优先：先由圆检测+白环+羁绊条定「几个头、在哪」，身份只负责命名
        got = [r for r in heads_geometry.read_heads(shot) if r["ok"]]
        hint_slots = set(heads.read_hints(shot))
        # 槽位号 → 几何头的 y：hint 角标挂在头像右上，按 y 就近匹配
        hint_ys = [heads.HEAD_YS[s] for s in hint_slots]
        persons = [chara2person[r["chara_id"]] for r in got if r["chara_id"] in chara2person]
        others = [r for r in got if r["chara_id"] not in chara2person]
        distribution.append(persons)
        # 羁绊条 + hint：谁站在这格，就顺手量谁的
        for r in got:
            if r["chara_id"] not in chara2person:
                continue
            person = chara2person[r["chara_id"]]
            if any(abs(r["y"] - hy) <= 25 for hy in hint_ys):
                hints.add(person)
            m = bond.measure(img, r["y"])
            if m["ok"]:
                friendship[person] = m["friendship"]
        line = f"  {uaf.TILE_NAME[i]}({uaf.COLOR_CN.get(color, '?') if color else '?'}) 人头 {len(got)}: "
        line += " ".join(f"人{p}" for p in persons) or "-"
        if others:
            line += "  | 未识别: " + " ".join(f"{r['chara_id']}({r['score']})" for r in others)
            unknown.extend(f"{uaf.TILE_NAME[i]}:{r['chara_id']}" for r in others)
        print(line)

    if any(c is None for c in colors):
        print(f"[warn] 有训练颜色没读出来：{colors}（保持原值）")
    else:
        idx = [uaf.COLORS.index(c) + 1 for c in colors]
        print(f"→ uaf_trainingColor = {idx}")

    if unknown:
        print(f"[warn] 有 {len(unknown)} 个人头认不出来（可能是记者/理事长，或没抓到头像的马娘）：{unknown}")

    print(f"→ personDistribution = {distribution}")
    print(f"→ 羁绊 = { {p: f for p, f in sorted(friendship.items())} }")
    print(f"→ 有 hint(感叹号) 的人 = {sorted(hints)}")

    if args.dry:
        return 0

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    if all(colors):
        state["uaf_trainingColor"] = [uaf.COLORS.index(c) + 1 for c in colors]
    padded = [row + [-1] * (5 - len(row)) for row in distribution]
    state["personDistribution"] = [row[:5] for row in padded]

    persons = state.get("persons", [])
    while len(persons) < 9:  # 非卡角色（理事长/记者…）也要有位置
        persons.append({"isCard": False, "cardID": 0, "personType": 0, "friendship": 0,
                        "isHint": False, "cardRecord": 0, "friendOrGroupCardStage": 0,
                        "groupCardShiningContinuousTurns": 0})
    for idx, val in friendship.items():
        if idx < len(persons):
            persons[idx]["friendship"] = val
    for idx, person in enumerate(persons):
        person["isHint"] = idx in hints
    state["persons"] = persons
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已写 {STATE_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
