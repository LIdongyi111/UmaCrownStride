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
import time
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import bond, cards, heads, heads_geometry, screen, vision
from app.core.adb import Adb, AdbConfig
from app.core.ocr import numbers_in
from app.scenarios import DEFAULT_SCENARIO, get_scenario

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


def deck_chara_type() -> dict[str, str]:
    """charaId → 卡种（速/耐/力/根/智/友），给 heads_geometry 用卡种徽章筛候选用。

    卡种直接从 deck.json 的卡名前缀取（`[友]都留岐凉花` → `友`），不用再查一次卡库。
    """
    if not DECK_JSON.exists():
        return {}
    deck = json.loads(DECK_JSON.read_text(encoding="utf-8"))
    db = cards.card_db()
    out: dict[str, str] = {}
    for i, cid in enumerate(deck.get("cardIds") or []):
        if not cid:
            continue
        name = (deck.get("names") or [""] * 6)[i]
        if len(name) >= 3 and name[0] == "[" and name[2] == "]":
            out[str(db[cid]["charaId"])] = name[1]
    return out


def ribbon_tile(shot_path: Path) -> int | None:
    """这张图里「確定」缎带落在第几格（0 基）；没认出来给 None。"""
    rib = screen.find_confirm(shot_path)
    if rib is None:
        return None
    idx = min(range(5), key=lambda k: abs(screen.TILE_CENTERS[k] - rib[0]))
    return idx if abs(screen.TILE_CENTERS[idx] - rib[0]) <= 45 else None


def select_tile(adb, i: int, path: Path, tries: int = 4) -> bool:
    """点第 i 格，并确认「確定」缎带**稳定**落在第 i 格。

    只点一次，绝不重按同一格；连续两帧确认在第 i 格才算成功，否则停手。
    """
    x = (screen.TILE_X[i][0] + screen.TILE_X[i][1]) // 2
    adb.tap(x, TILE_TAP_Y, settle=SETTLE)
    seen: list[int | None] = []
    for k in range(tries):
        if k:
            time.sleep(0.6)
        adb.screenshot(path)
        seen.append(ribbon_tile(path))
        # 连续两帧都在这一格 → 认为缎带停稳了
        if len(seen) >= 2 and seen[-1] == i and seen[-2] == i:
            return True
    last = seen[-1] if seen else None
    if last is None:
        print(f"[stop] 点第 {i + 1} 格后连续 {tries} 帧都没认出「確定」缎带 → "
              f"不敢重按（重按可能点到已选中的格 = 直接开练），停手")
    else:
        print(f"[stop] 点第 {i + 1} 格后缎带没停在这一格（{seen}）→ 不敢重按，停手")
    return False


def read_heads_in_tile(adb, i: int, path: Path, candidates: list[str], types: dict[str, str],
                       prev_ids, tries: int = 8) -> tuple[list[dict], str]:
    """在**已确认选中第 i 格**的画面上读人头，返回 (rows, status)。

    status 三态：
      "ok"   读到的是这一格、且和上一格人头不同（正常）
      "same" 等了几轮仍和上一格完全一样（可能真是同一批人，也可能是右栏没刷新）
      "lost" 采集中途「確定」缎带离开了这一格（画面被改动，比如用户在旁边操作）→ 调用方必须停手
      "unstable" 隔帧重读几次，人头一直在变（换格动画/掉帧）→ 调用方不能写 state

    实测坑（2026-12-13）：切格后缎带 0.3s 就移过去了，右栏头像却要一会儿才刷新；
    旧实现为了等刷新会**无脑重拍并覆盖同一张图**——而重拍时屏幕早就停在最后点过的那格，
    于是五格全读成同一批人（13:26 那轮 tile0/2/3/4 的缎带全在 x≈614 就是物证，白等 7s/格）。
    现在的规则反过来：**每次重拍都必须先确认缎带仍停在第 i 格**，确认不了就立刻停手，
    绝不拿别的格的画面当这一格的人头。注意不能用画面哈希判变化：右栏闪光动画每帧哈希都在变。
    """
    rows: list[dict] = []
    for k in range(tries):
        if k:
            time.sleep(0.7)
            adb.screenshot(path)
            if ribbon_tile(path) != i:
                print(f"[stop] 读第 {i + 1} 格时「確定」缎带已经不在这一格，"
                      f"这一帧不是这格的人头，不采信")
                return rows, "lost"
        rows = heads_geometry.read_heads(path, candidates=candidates, types=types)
        ids = tuple(sorted(str(r["chara_id"]) for r in rows if r.get("ok")))
        # 空集是合法读数（该格没有支援卡站着）——不能拿 () == () 当成「右栏没刷新」。
        # 2026-12-14 实测 4 次 "same" 警告全是两个相邻空格（截图确认右栏确实是空的）。
        if prev_ids is None or ids != prev_ids or not ids:
            break
    else:
        return rows, "same"

    # 采信之后还要**验稳定**：隔 0.6s 再取一帧，身份集合必须一致才认。
    # 实测坑（2026-12-12）：换格/掉帧期间连拍，人头数会在 0/1/2/4 之间跳，硬读出来的结果是垃圾
    # （五格全被判成「理事长」）；另有一帧头像还没画全就少一个头。最多看 3 帧，
    # 连续两帧一致就认；三帧都对不上 → "unstable"，上层**不写 state** 直接停手。
    for _ in range(3):
        time.sleep(0.6)
        adb.screenshot(path)
        if ribbon_tile(path) != i:
            print(f"[stop] 验第 {i + 1} 格稳定性时「確定」缎带离开了这一格，画面被改动")
            return rows, "lost"
        again = heads_geometry.read_heads(path, candidates=candidates, types=types)
        ids_again = tuple(sorted(str(r["chara_id"]) for r in again if r.get("ok")))
        if ids_again == ids:
            return again, "ok"
        print(f"    （第 {i + 1} 格隔帧人头不一致：{ids} → {ids_again}，再看一帧）")
        rows, ids = again, ids_again
    return rows, "unstable"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-levels", action="store_true", help="跳过训练等级读取")
    ap.add_argument("--dry", action="store_true", help="只打印，不写 state")
    ap.add_argument("--scenario", type=str, default=DEFAULT_SCENARIO, help="剧本名（默认 uaf）")
    args = ap.parse_args(argv)
    scenario = get_scenario(args.scenario)

    adb = Adb(AdbConfig())
    entry = IMG / "place_selected.png"
    adb.screenshot(entry)
    ev = screen.training_screen_evidence(
        entry,
        extra_evidence=scenario.training_tile_evidence,
        extra_non_training=scenario.is_non_training_page,
    )
    for _ in range(3):
        if ev["is_training"]:
            break
        time.sleep(1.5)
        adb.screenshot(entry)
        ev = screen.training_screen_evidence(
            entry,
            extra_evidence=scenario.training_tile_evidence,
            extra_non_training=scenario.is_non_training_page,
        )
    if not ev["is_training"]:
        print(f"不在训练界面，一下都不点：{ev}")
        return 1

    rib = screen.find_confirm(entry)
    for _ in range(5):
        if rib is not None:
            break
        time.sleep(0.8)
        adb.screenshot(entry)
        rib = screen.find_confirm(entry)
    if rib is None:
        print("[stop] 认不出「確定」缎带落在哪一格，不敢点任何格（点已选中的格会直接开练），停手")
        return 1
    selected = min(range(5), key=lambda i: abs(screen.TILE_CENTERS[i] - rib[0]))
    if abs(screen.TILE_CENTERS[selected] - rib[0]) > 45:
        print(f"[stop] 「確定」缎带在 x={rib[0]}，对不上任何一格（格心 {list(screen.TILE_CENTERS)}），停手")
        return 1
    guess = screen.selected_tile(entry)
    if guess is not None and guess != selected:
        print(f"[stop] 两种方法判出的选中格不一致（缎带→第 {selected + 1} 格，"
              f"模板→第 {guess + 1} 格），不敢点任何格，停手")
        return 1
    print(f"入口选中第 {selected + 1} 格"
          f"{'' if guess is not None else '（模板法没给出交叉验证，仅凭缎带）'}")

    chara2person = deck_chara_map()
    chara2type = deck_chara_type()
    entry_extras = scenario.read_tile_extras(entry, selected, selected, {})
    entry_colors = entry_extras.get("colors") or [None] * 5
    candidates = [str(c) for c in chara2person]
    colors: list[str | None] = [None] * 5
    color_codes: list[int | None] = [None] * 5
    per_tile: list[list[dict]] = [[] for _ in range(5)]
    shots: dict[int, Path] = {}
    prev_ids = None
    same_as_prev: list[int] = []
    friendship: dict[int, int] = {}
    hints: set[int] = set()
    unknown: list[str] = []

    order = [selected] + [i for i in range(5) if i != selected]
    for i in order:
        shot = entry if i == selected else IMG / f"tile{i}.png"
        if i != selected and not select_tile(adb, i, shot):
            return 1
        shots[i] = shot
        rows_i, status_i = read_heads_in_tile(adb, i, shot, candidates, chara2type, prev_ids)
        per_tile[i] = rows_i
        prev_ids = tuple(sorted(str(r["chara_id"]) for r in rows_i if r.get("ok")))
        if status_i == "lost":
            print(f"[stop] 采第 {i + 1} 格途中画面被改动（缎带离开这一格），这轮站位不可信，不写 state")
            return 1
        if status_i == "unstable":
            print(f"[stop] 第 {i + 1} 格隔帧读了几次人头都不一致（换格动画/掉帧）→ "
                  f"这轮站位不可信，不写 state")
            return 1
        if status_i == "same":
            print(f"    [warn] 第 {i + 1} 格等了几秒，右栏人头和上一格完全一样（可能真的是同一批人）")
            same_as_prev.append(i + 1)
        tile_ex = scenario.read_tile_extras(shot, i, i, {})
        color = tile_ex.get("color") or entry_colors[i]
        colors[i] = color
        color_codes[i] = tile_ex.get("color_code")
    print(f"采完停在最后选中的那格（原来入口是第 {selected + 1} 格）")
    try:
        (IMG / f"tile{selected}.png").write_bytes(entry.read_bytes())
    except OSError as exc:  # noqa: BLE001
        print(f"[warn] 入口格截图补写失败：{exc}")

    owner: dict[int, tuple[int, float]] = {}
    for tile_index, rows in enumerate(per_tile):
        for r in rows:
            if not r["ok"]:
                continue
            keep = owner.get(r["chara_id"])
            if keep is None or r["score"] > keep[1]:
                owner[r["chara_id"]] = (tile_index, r["score"])

    color_cn = {"blue": "蓝", "red": "红", "yellow": "黄"}
    distribution: list[list[int]] = []
    for i in range(5):
        shot = shots.get(i)
        rows = per_tile[i]
        got: list[dict] = []
        for r in rows:
            if not r["ok"]:
                continue
            if owner.get(r["chara_id"], (None, 0.0))[0] != i:
                continue
            got.append(r)
        persons = [chara2person[r["chara_id"]] for r in got if r["chara_id"] in chara2person]
        others = [r for r in got if r["chara_id"] not in chara2person]
        unidentified = [r for r in rows if not r["ok"]]
        distribution.append(persons)
        if shot is not None:
            img = np.asarray(Image.open(shot).convert("RGB"))
            for r in got:
                if r["chara_id"] not in chara2person:
                    continue
                person = chara2person[r["chara_id"]]
                if heads.hint_near(shot, r["y"], r["x"]):
                    hints.add(person)
                m = bond.measure(img, r["y"],
                                 is_friend=chara2type.get(str(r["chara_id"])) == "友")
                if m["ok"]:
                    friendship[person] = m["friendship"]
        c_tag = f"({color_cn.get(colors[i], '?')})" if colors[i] else ""
        line = f"  {screen.TILE_NAME[i]}{c_tag} 人头 {len(rows)}: "
        line += " ".join(f"人{p}" for p in persons) or "-"
        if unidentified:
            line += "  | 认不出: " + " ".join(
                f"y={r['y']} best={r['score']}(margin {r['margin']})" for r in unidentified)
            unknown.extend(f"{screen.TILE_NAME[i]}:y{r['y']}" for r in unidentified)
        if others:
            line += "  | 未识别: " + " ".join(f"{r['chara_id']}({r['score']})" for r in others)
            unknown.extend(f"{screen.TILE_NAME[i]}:{r['chara_id']}" for r in others)
        print(line)

    if any(c is not None for c in colors):
        if any(c is None for c in colors):
            print(f"[warn] 有训练颜色没读出来：{colors}（保持原值）")
        else:
            idx_list = [{"blue": 1, "red": 2, "yellow": 3}.get(c, 1) for c in colors]
            print(f"→ uaf_trainingColor = {idx_list}")

    if unknown:
        print(f"[warn] 有 {len(unknown)} 个人头认不出来（可能是记者/理事长，或没抓到头像的马娘）：{unknown}")

    print(f"→ personDistribution = {distribution}")
    print(f"→ 羁绊 = { {p: f for p, f in sorted(friendship.items())} }")
    print(f"→ 有 hint(感叹号) 的人 = {sorted(hints)}")

    if args.dry:
        print("（--dry：不采集剧本扩展状态与技能Pt，也不写 state）")
        return 0

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    if all(c is not None for c in colors):
        state["uaf_trainingColor"] = [
            color_codes[i] if color_codes[i] is not None else {"blue": 1, "red": 2, "yellow": 3}.get(colors[i], 1)
            for i in range(5)
        ]

    # 剧本专属训练页全局信息采集（例如 UAF 的 15 格等级 / 商量角标 / 3 色激化）
    extras = scenario.collect_training_extras(
        adb, entry, state, img_dir=IMG, dry=args.dry, no_levels=args.no_levels
    )
    if extras.get("ok") is False:
        return 1

    # ---- 技能 Pt（通用：所有剧本都有）-----------------------------------------
    skill_pt: int | None = None
    pt_shot = IMG / "place_pt.png"
    adb.screenshot(pt_shot)
    pt_vals: list[int] = []
    for sc in (2, 3, 4):
        try:
            pts = numbers_in(pt_shot, (590, 835, 710, 905), scale=sc)
        except Exception:  # noqa: BLE001
            pts = []
        if pts:
            pt_vals.append(int(pts[0]))
    if pt_vals:
        counts: dict[int, int] = {}
        for val in pt_vals:
            counts[val] = counts.get(val, 0) + 1
        best = max(counts, key=lambda v: counts[v])
        if counts[best] >= 2 or len(pt_vals) == 1:
            skill_pt = best
        else:
            prev_pt = int(state.get("skillPt") or 0)
            cand = sorted(v for v in pt_vals if v >= prev_pt) or sorted(pt_vals)
            skill_pt = cand[len(cand) // 2]
        print(f"→ skillPt = {skill_pt}（缩放 2/3/4 读数 {pt_vals}）")
    else:
        print("[warn] 技能Pt 没读到，沿用旧值")

    if skill_pt is not None:
        state["skillPt"] = skill_pt
    padded = [row + [-1] * (5 - len(row)) for row in distribution]
    state["personDistribution"] = [row[:5] for row in padded]

    persons = state.get("persons", [])
    while len(persons) < 9:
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
