"""开局一次性识别卡组：選單 → 編組資訊 → 6 张支援卡 → cardId。

用法：
    python tools/read_deck.py                # 从育成主界面开始跑（会点 選單/編組資訊/關閉）
    python tools/read_deck.py --image deck.png   # 只认现成截图
    python tools/read_deck.py --index        # 只重建卡面索引

识别结果写进 runtime/deck.json，并（除非 --no-state）同步进 runtime/state.json 的 cardId / persons。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import cards, friend, vision
from app.core.adb import Adb, AdbConfig
from app.scenarios import DEFAULT_SCENARIO, get_scenario

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
DECK_JSON = ROOT / "runtime" / "deck.json"
STATE_FILE = ROOT / "runtime" / "state.json"

# 育成主界面 → 選單 → 編組資訊 → 關閉（720x1280 实测坐标）
MENU_BTN = (655, 1212)
DECK_INFO_BTN = (240, 660)
DECK_CLOSE = (360, 1180)
MENU_CLOSE = (360, 925)
BACK_BTN = (85, 1225)

LIMIT_BREAK = 4  # 六张卡左下角都是 4 颗菱形（4 凸）；UmaAi 用 cardId*10+凸数 编码


def read_deck_live(adb: Adb, shot: Path) -> list[int | None]:
    """看当前在哪一屏，然后点进 編組資訊 认卡、关干净回育成主界面。"""
    probe = adb.screenshot(IMG / "probe.png")
    where = vision.classify(vision.load(probe))
    if where == "training":
        adb.tap(*BACK_BTN, settle=1.2)  # 训练界面先退回主界面，别停在会误点训练的地方
    adb.tap(*MENU_BTN, settle=1.0)
    adb.tap(*DECK_INFO_BTN, settle=1.2)
    adb.screenshot(shot)
    ids = cards.read_deck(shot)
    adb.tap(*DECK_CLOSE, settle=0.8)
    adb.tap(*MENU_CLOSE, settle=0.8)
    return ids


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", type=Path, help="只认这张现成截图，不碰设备")
    ap.add_argument("--index", action="store_true", help="只重建卡面索引")
    ap.add_argument("--no-state", action="store_true", help="不写 runtime/state.json")
    ap.add_argument("--scenario", type=str, default=DEFAULT_SCENARIO, help="剧本名（默认 uaf）")
    args = ap.parse_args(argv)
    scenario = get_scenario(args.scenario)

    if args.index:
        cards.build_index(force=True)
        return 0

    db = cards.card_db()
    if args.image:
        shot = args.image
        ids = cards.read_deck(shot)
    else:
        adb = Adb(AdbConfig())
        shot = IMG / "deck.png"
        ids = read_deck_live(adb, shot)

    print(f"screenshot: {shot}")
    for i, item in enumerate(cards.match_deck(shot), 1):
        cid = item["card_id"]
        name = db.get(cid, {}).get("cardName", "?") if cid else "认不出"
        print(f"  卡{i} {item['rect']} → {cid} {name}  score={item['score']} margin={item['margin']}")

    if any(c is None for c in ids):
        print("[warn] 有卡没认出来，先不落盘（阈值 score>=0.48 且领先>=0.10）")

    record = {
        "cardIds": ids,
        "names": [db.get(c, {}).get("cardName") for c in ids],
        "limitBreak": LIMIT_BREAK,
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "screenshot": str(shot),
    }
    DECK_JSON.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"→ {DECK_JSON}")

    if args.no_state or any(c is None for c in ids):
        return 0 if all(ids) else 1

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    state["cardId"] = [c * 10 + LIMIT_BREAK for c in ids if c]
    print(f"state.cardId = {state['cardId']}  （cardId*10+{LIMIT_BREAK}）")

    # persons 里前 6 个 isCard=true 的就是这 6 张卡，按同一顺序对齐；羁绊先清零等站位那步再填
    cards_in_persons = [p for p in state.get("persons", []) if p.get("isCard")]
    for person, cid in zip(cards_in_persons, state["cardId"]):
        person["cardID"] = cid
        person["friendship"] = 0
        person["isHint"] = False
    print(f"state.persons 更新了 {len(cards_in_persons)} 张卡的 cardID（羁绊清零，等站位步骤回填）")

    # 开新局重置上局残留的回合/五维与剧本专属历史字段
    state["turn"] = 0
    state["fiveStatus"] = [0, 0, 0, 0, 0]
    scenario.reset_new_career_state(state)
    print(f"state 已重置新局字段（turn=0 / fiveStatus 清零 / scenario={scenario.name}）")

    # 友人卡阶段：按剧本配置检查友人卡 ID
    f_cid = scenario.friend.card_id or friend.FRIEND_CARD_ID
    has_friend = any(int(c) == f_cid for c in ids if c)
    stage = friend.sync(has_friend)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[friend] 友人卡阶段 → {stage}（{'有友人卡' if has_friend else '没有友人卡'}）")
    friend.apply_to_state()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
