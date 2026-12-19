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
    else:
        adb = Adb(AdbConfig())
        shot = IMG / "deck.png"
        read_deck_live(adb, shot)

    matched = cards.match_deck(shot, read_levels=True)
    ids = [item["card_id"] for item in matched]
    levels = [item["level"] for item in matched]
    lbs = [int(item.get("limit_break", LIMIT_BREAK)) for item in matched]

    print(f"screenshot: {shot}")
    for i, item in enumerate(matched, 1):
        cid = item["card_id"]
        name = db.get(cid, {}).get("cardName", "?") if cid else "认不出"
        lv_str = f"Lv.{item['level']}" if item.get("level") else "Lv.? (兜底满破)"
        lb_val = item.get("limit_break", LIMIT_BREAK)
        print(f"  卡{i} {item['rect']} → {cid} {name}  {lv_str} → {lb_val}破  score={item['score']} margin={item['margin']}")

    if any(c is None for c in ids):
        print("[warn] 有卡没认出来，先不落盘（阈值 score>=0.48 且领先>=0.10）")

    record = {
        "cardIds": ids,
        "names": [db.get(c, {}).get("cardName") for c in ids],
        "levels": levels,
        "limitBreaks": lbs,
        "limitBreak": LIMIT_BREAK,
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "screenshot": str(shot),
    }
    DECK_JSON.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"→ {DECK_JSON}")

    if args.no_state or any(c is None for c in ids):
        return 0 if all(ids) else 1

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    state["cardId"] = [int(c) * 10 + int(lb) for c, lb in zip(ids, lbs) if c]
    print(f"state.cardId = {state['cardId']}  （按各自识别等级换算突破数 {lbs}）")

    # 彻底重置全部 persons（前 6 张支援卡 + 6/7/8 号 NPC 理事长/记者全部羁绊归零，绝不带进上一局残留）
    persons = state.get("persons") or []
    while len(persons) < 9:
        idx_new = len(persons)
        persons.append({
            "isCard": idx_new < 6,
            "cardID": 0,
            "personType": 1 if idx_new == 0 else (2 if idx_new < 6 else idx_new - 2),
            "friendship": 0,
            "isHint": False,
            "cardRecord": 0,
            "friendOrGroupCardStage": 0,
            "groupCardShiningContinuousTurns": 0,
        })
    for idx_p, person in enumerate(persons):
        person["friendship"] = 0
        person["isHint"] = False
        person["cardRecord"] = 0
        person["friendOrGroupCardStage"] = 0
        person["groupCardShiningContinuousTurns"] = 0
        if idx_p < 6 and idx_p < len(state["cardId"]):
            person["isCard"] = True
            person["cardID"] = state["cardId"][idx_p]
        elif idx_p >= 6:
            person["isCard"] = False
            person["cardID"] = 0
    state["persons"] = persons
    print(f"state.persons 已全部清零（6 张支援卡 + 3 名 NPC 羁绊与状态均归零）")

    # 开新局彻底重置上局残留的回合/五维/体力/剧本字段与临时文件
    state["turn"] = 0
    state["fiveStatus"] = [0, 0, 0, 0, 0]
    state["skillPt"] = 0
    state["vital"] = 100
    state["maxVital"] = 100
    state["motivation"] = 3
    state["isRacing"] = False
    state["trainingGain"] = {}
    state["personDistribution"] = [[-1] * 5 for _ in range(5)]
    scenario.reset_new_career_state(state)
    for stale_file in (ROOT / "runtime" / "last_exec.json", ROOT / "runtime" / "gains.json"):
        if stale_file.exists():
            try:
                stale_file.unlink()
            except OSError:
                pass
    print(f"state 已彻底重置新局字段（turn=0 / 五维与NPC羁绊清零 / scenario={scenario.name}）")

    # 友人卡阶段：动态查找友人卡在卡组中的真实下标，并强制归零为新局状态（绝不沿用上一局「已解锁」）
    f_cid = scenario.friend.card_id or friend.FRIEND_CARD_ID
    friend_idx = next((idx for idx, c in enumerate(ids) if c is not None and int(c) == int(f_cid)), None)
    has_friend = friend_idx is not None
    stage = friend.reset_new_career(has_friend, person_index=friend_idx)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[friend] 新局友人卡强制重置 → stage={stage}（{'第 ' + str(friend_idx + 1) + ' 格' if has_friend else '未带友人卡'}）")
    friend.apply_to_state()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
