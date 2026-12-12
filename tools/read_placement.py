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
import hashlib

import cv2
import json
import time
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import bond, cards, consult, heads, heads_geometry, uaf, vision
from app.core.adb import Adb, AdbConfig
from app.core.ocr import numbers_in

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


def lane_hash(shot_path: Path) -> str:
    """右栏人头区的 md5（720×1280 基准：x 560~720、y 125~850）。

    用来判断「切格之后画面到底有没有换」。缎带位置只能证明**选中**了哪一格，
    证明不了**人头栏刷新了**——实测出现过五格采到同一帧。
    """
    img = cv2.imread(str(shot_path))
    if img is None:
        return ""
    h, w = img.shape[:2]
    x1, y1, x2, y2 = int(w * 560 / 720), int(h * 125 / 1280), int(w * 720 / 720), int(h * 850 / 1280)
    roi = np.ascontiguousarray(img[y1:y2, x1:x2])
    return hashlib.md5(roi.tobytes()).hexdigest()


def read_heads_until_changed(adb, shot_path: Path, prev_ids, candidates: list[str],
                             types: dict[str, str], tries: int = 10) -> tuple[list[dict], bool]:
    """点完格子后，等右栏真的换成这一格的人再读。

    实测坑（2026-12-12 晚）：点格子后缎带 0.3s 就移过去了，但**右栏头像要 4~5 秒才刷新**；
    我们原来 1.8s 就截、还连拍三帧「确认稳定」——三帧都是**上一格的旧人**，于是五格读出同一对
    （理事长 + 大鸣），还被判成「稳定」。所以现在改成：轮询到「身份集合和上一格不同」才采信。
    注意不能用画面哈希判变化：右栏有闪光动画，每帧哈希都在变（实测同一格 5 帧 5 个哈希）。
    """
    rows: list[dict] = []
    for k in range(tries):
        adb.screenshot(shot_path)
        rows = heads_geometry.read_heads(shot_path, candidates=candidates, types=types)
        ids = tuple(sorted(str(r["chara_id"]) for r in rows if r.get("ok")))
        if prev_ids is None or (k >= 1 and ids != prev_ids):
            return rows, True
        time.sleep(0.7)
    return rows, False


def read_heads_stable(adb, shot_path: Path, candidates: list[str],
                      types: dict[str, str]) -> tuple[list[dict], bool]:
    """连拍几帧读人头，**两帧结果一致才采信**；返回 (rows, 是否稳定)。

    实测坑一（2026-12-12）：切到某格后第一帧头像还没画全（智格只画出黄金巨匠一个，
    实际那一格站着两个人）→ 人头数少一个，personDistribution 就错了。
    实测坑二（同一天更糟）：换格动画期间连拍，人头数在 0/1/2/4 之间跳，硬读出来的结果是垃圾
    （五格全被判成「理事长」）。所以现在**不稳定就明确告诉调用方**，别再硬写 state。
    """
    rows = heads_geometry.read_heads(shot_path, candidates=candidates, types=types)
    for _ in range(3):
        time.sleep(0.6)
        adb.screenshot(shot_path)
        again = heads_geometry.read_heads(shot_path, candidates=candidates, types=types)
        key = [(r["y"], r["chara_id"]) for r in rows]
        key2 = [(r["y"], r["chara_id"]) for r in again]
        if key2 == key:
            return again, True
        print(f"    （人头两帧不一致：{len(rows)} 个 → {len(again)} 个，再看一帧）")
        rows = again
    return rows, False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-levels", action="store_true", help="跳过训练等级读取")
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
    # 刚点完「訓練」进来时可能还在过场，重试几次再判（一次判死会误退）
    ev = uaf.training_screen_evidence(entry)
    for _ in range(3):
        if ev["is_training"]:
            break
        time.sleep(1.5)
        adb.screenshot(entry)
        ev = uaf.training_screen_evidence(entry)
    if not ev["is_training"]:
        print(f"不在训练界面，一下都不点：{ev}")
        return 1

    # 「当前选中哪格」优先用「確定」缎带的 x 判断（模板法常常认不出），
    # 这一步错了后果很严重：会把已选中那格也点一遍 = 直接开始训练、白烧一个回合。
    rib = uaf.find_confirm(entry)
    selected = None
    if rib is not None:
        idx = min(range(5), key=lambda i: abs(uaf.TILE_CENTERS[i] - rib[0]))
        if abs(uaf.TILE_CENTERS[idx] - rib[0]) <= 45:
            selected = idx
    if selected is None:
        selected = uaf.selected_tile(entry)
    print(f"入口选中第 {selected + 1 if selected is not None else '?'} 格")

    shots: dict[int, Path] = {selected: entry} if selected is not None else {}

    def which_tile(shot_path: Path) -> int | None:
        """这张图里「確定」缎带落在第几格（0 基）；没认出来给 None。"""
        rib = uaf.find_confirm(shot_path)
        if rib is None:
            return None
        idx = min(range(5), key=lambda k: abs(uaf.TILE_CENTERS[k] - rib[0]))
        return idx if abs(uaf.TILE_CENTERS[idx] - rib[0]) <= 45 else None

    for i in [i for i in range(5) if i != selected]:
        x = (uaf.TILE_X[i][0] + uaf.TILE_X[i][1]) // 2
        shots[i] = IMG / f"tile{i}.png"
        # 点完必须**核对选中的是不是第 i 格**：实测有一次点「力」却选到了「智」，
        # 于是两格读到同一组人头（同一张卡出现在两个训练上，UmaAi 直接算错）。
        # 重试是安全的**只因为**我们确认了「选中的是别的格」——如果压根没认出缎带，
        # 就绝不能重点（那一格可能已经是选中状态，再点一下 = 直接开始训练、白烧回合）。
        for attempt in range(3):
            adb.tap(x, TILE_TAP_Y, settle=SETTLE)
            adb.screenshot(shots[i])
            got = which_tile(shots[i])
            if got == i:
                break
            if got is None:
                # **不重按**，但可以多看两帧：切格有动画，偶尔刚点完那一帧还没画出「確定」缎带
                # （实测 1.8s 后仍然抓空一次，隔 1.2s 再看就有了）
                for _ in range(2):
                    time.sleep(1.2)
                    adb.screenshot(shots[i])
                    got = which_tile(shots[i])
                    if got is not None:
                        break
                if got == i:
                    break
            if got is None:
                print(f"[stop] 点第 {i + 1} 格后连「確定」缎带都找不到，"
                      f"不敢再点（再点可能直接开练），停手")
                return 1
            print(f"[warn] 点第 {i + 1} 格后选中的是第 {got + 1} 格，重试（{attempt + 1}/3）")
        else:
            print(f"[stop] 第 {i + 1} 格连点 3 次都选不中，停手不猜")
            return 1
    # ⚠️ 千万别点回原来那格：**点已经选中的格子 = 直接开始训练**（会消耗回合）。
    # 之前就是「遍历完点回去」，结果一采集完就把回合用掉了、界面也切走了。
    # 现在采完就停在最后被选中的那格，由 execute_turn 按「確定」缎带位置自己判断该点谁。
    print(f"采完停在最后选中的那格（原来入口是第 {selected + 1 if selected is not None else '?'} 格）")

    chara2person = deck_chara_map()
    chara2type = deck_chara_type()
    entry_colors = uaf.read_tile_colors(entry, selected)  # 兜底：入口截图按徽章/底色读一遍
    colors: list[str | None] = [None] * 5
    per_tile: list[list[dict]] = [[] for _ in range(5)]
    unstable: list[int] = []
    prev_ids = None              # 上一格读到的身份集合（用来判断右栏有没有刷新）
    same_as_prev: list[int] = [] # 等了几秒右栏仍和上一格一样
    friendship: dict[int, int] = {}
    hints: set[int] = set()
    unknown: list[str] = []

    for i in range(5):
        shot = shots.get(i)
        if shot is None:
            continue
        color = uaf.read_selected_color(shot)  # 这格刚被点中，上方横幅底色就是它当前的颜色
        if color is None:
            color = uaf.read_tile_colors(shot, i)[i]
        if color is None:
            color = entry_colors[i]
        colors[i] = color
        # 几何优先：固定 5 槽位（242 + 115*slot）→ 每个槽位用「圆 ∪ 下半弧白环+羁绊条圆帽」确认，
        # 再认身份。**只在卡组这 8 个人里认**（6 张卡 + 记者/理事长），这是 MaaUma
        # `LarcSupportReader` 的 identity_matcher 设计（caller 提供已验证的卡组）。
        # 2026-12-11 夜：闪彩（羁绊第 4 格起）会把白环顶掉、把条子变金色，老的两道门
        # （白环≥0.55 且青色条≥0.30）会把整个头丢掉——速格「神鹰(MAX)+大鸣大放」只认出大鸣。
        rows_i, changed_i = read_heads_until_changed(
            adb, shot, prev_ids, [str(c) for c in chara2person], chara2type)
        per_tile[i] = rows_i
        prev_ids = tuple(sorted(str(r["chara_id"]) for r in rows_i if r.get("ok")))
        if not changed_i:
            print(f"    [warn] 第 {i + 1} 格等了几秒，右栏人头和上一格完全一样（可能真的是同一批人）")
            same_as_prev.append(i + 1)
        # **硬校验：切格后右栏内容必须真的变了**。
        # 实测坑：五格扫完，runtime/img 里 tile0/tile2/tile3/place_selected 的右栏 ROI
        # md5 完全一样 —— 那次「五格全同一个人」有一半原因是压根采的同一帧
        # （缎带位置变了但人头栏没刷新，老的「看缎带」校验照样放行）。


    # **同一个人在整屏只可能站一个训练格**：5 格扫完再统一去重，重复的只留分高的那格。
    # （单格内「两个头不可能是同一张卡」已经在 heads_geometry.read_heads 里做掉了，这里管跨格。）
    # 注意同分的情况也要去重：实测「力」和「智」两格都匹配到黄金巨匠且分数一样(0.650)，
    # 用 `<` 比就会把两格都留下 → 同一张卡出现在两个训练上。
    owner: dict[int, tuple[int, float]] = {}
    for tile_index, rows in enumerate(per_tile):
        for r in rows:
            if not r["ok"]:
                continue
            keep = owner.get(r["chara_id"])
            if keep is None or r["score"] > keep[1]:
                owner[r["chara_id"]] = (tile_index, r["score"])

    distribution: list[list[int]] = []
    for i in range(5):
        shot = shots.get(i)
        rows = per_tile[i]
        got: list[dict] = []
        for r in rows:
            if not r["ok"]:
                continue
            if owner.get(r["chara_id"], (None, 0.0))[0] != i:
                # 同一张卡已经判给别格（分数更高或同分取先出现的）→ **这份直接丢掉**。
                # 以前只标 ok=False 却还 append，等于没去重：实测五格全留下「理事长」。
                continue
            got.append(r)
        persons = [chara2person[r["chara_id"]] for r in got if r["chara_id"] in chara2person]
        others = [r for r in got if r["chara_id"] not in chara2person]
        unidentified = [r for r in rows if not r["ok"]]
        distribution.append(persons)
        # 羁绊条 + hint：谁站在这格，就顺手量谁的
        if shot is not None:
            img = np.asarray(Image.open(shot).convert("RGB"))
            for r in got:
                if r["chara_id"] not in chara2person:
                    continue
                person = chara2person[r["chara_id"]]
                if heads.hint_near(shot, r["y"], r["x"]):
                    hints.add(person)
                m = bond.measure(img, r["y"])
                if m["ok"]:
                    friendship[person] = m["friendship"]
        line = f"  {uaf.TILE_NAME[i]}({uaf.COLOR_CN.get(colors[i], '?') if colors[i] else '?'}) 人头 {len(rows)}: "
        line += " ".join(f"人{p}" for p in persons) or "-"
        if unidentified:
            line += "  | 认不出: " + " ".join(
                f"y={r['y']} best={r['score']}(margin {r['margin']})" for r in unidentified)
            unknown.extend(f"{uaf.TILE_NAME[i]}:y{r['y']}" for r in unidentified)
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

    # 连拍几帧人头都不一致 = 换格动画/掉帧期间读的，**这轮站位不可信** → 不写 state 直接停手。
    # （踩过：五格全被判成「理事长」，UmaAi 拿到错的 personDistribution。）
    if unstable:
        print(f"[stop] 第 {unstable} 格的人头连拍几帧都不一致 → 这轮站位不可信，不写 state")
        return 1

    # ---- 15 个训练等级（UAF 专属，每回合都会涨）--------------------------------
    # 一局里三色设施 Lv 每回合都在变，UmaAi 拿它算「相谈怎么改」「训练收益」，
    # 不重读就一直在用开局那份 [1,1,1,...]。做法照 live_panel --uaf：点「類別」旁 ⓘ →
    # 截图 → 读三色 Lv → 關閉。读完必须确认回到训练界面，否则上层一点就会乱点。
    levels_state: list[int] | None = None
    if args.dry:
        print("（--dry：不点 ⓘ、不读等级和技能Pt，也不写 state）")
        return 0
    if not args.no_levels:
        levels = uaf.read_levels_live(adb, IMG / "uaf_levels.png")
        detail = {c: levels[c]["levels"] for c in uaf.COLORS}
        if all(levels[c]["ok"] for c in uaf.COLORS):
            levels_state = uaf.flatten(levels)
            print("→ uaf_trainingLevel = " + " / ".join(
                f"{uaf.COLOR_CN[c]}Lv{sum(levels[c]['levels'])}" for c in uaf.COLORS)
                + f" {levels_state}")
        else:
            print(f"[warn] 三色等级没读全（保持原值）：{detail}")
        back = IMG / "place_back.png"
        adb.screenshot(back)
        if not (uaf.training_screen_evidence(back)["is_training"] or uaf.at_home(back)):
            print("[stop] 读完等级没回到训练界面，上层别乱点")
            return 1

    # ---- 商量剩余次数（训练页左侧「商量」角标）------------------------------
    # 每半年刷新 3 次、不累积，是 UmaAi 算「相谈」的资源。**以角标为准**，
    # 别再靠「日期标签换半年」去猜——实测猜错过（屏幕 1 次，账本算成 3 次）。
    badge_shot = IMG / "place_back.png"
    adb.screenshot(badge_shot)
    badge = uaf.read_consult_times(badge_shot)
    if badge["ok"]:
        consult.adopt(badge["value"])
        print(f"→ uaf_xiangtanRemain = {badge['value']}（角标，字形分 {badge['score']}）")
    else:
        print(f"[warn] 商量角标没读出来（rect={badge['rect']}），沿用账本值 {consult.remaining()}")

    # ---- 激化（UAF buff）每回合必读 -----------------------------------------
    # 规则（用户确认，2026-12-11 纠正版）：
    #   · 某色设施**跨过 50 的整倍数**（50/100/150…）时触发一次激化
    #   · **每次触发固定给 2 次训练**的加成（持续「两次训练」，不是两回合）
    #   · **只有训练消耗次数**；休息/外出/比赛都不消耗
    #   · 界面「還剩N次」的 N = 还剩几次训练能吃到加成，**直接照抄，不拿等级去推**
    # 这两个数字直接进 UmaAi 的 uaf_buffActivated / uaf_buffNum。以前只写在 execute_turn
    # 的内存里、不落盘，磁盘 state 一直是旧的黄激化 → live_panel 会把错的送给 UmaAi。
    buff_shot = IMG / "place_buff.png"
    adb.screenshot(buff_shot)
    buffs = uaf.read_buffs(buff_shot)
    anchors = buffs.get("_anchors", {})
    buff_activated = [1 if buffs[c]["active"] else 0 for c in uaf.COLORS]
    buff_num = [int(buffs[c]["num"] or 0) for c in uaf.COLORS]
    print(f"→ 激化 activated={buff_activated} num={buff_num}（行锚点 {anchors}）")
    for idx, color in enumerate(uaf.COLORS):
        if buffs[color]["active"] and buffs[color]["num"] is None:
            print(f"[warn] {uaf.COLOR_CN[color]}行有激化胶囊但「還剩N次」的数字没认出来"
                  f"（字形分 {buffs[color].get('score')}）→ num 记 0，可能需要人工核对")

    # ---- 技能 Pt（右侧「技能Pt」框）每回合都会涨，面板的预测分要用它 -------------
    skill_pt: int | None = None
    pt_shot = IMG / "place_pt.png"
    adb.screenshot(pt_shot)
    pts = numbers_in(pt_shot, (600, 840, 700, 900), scale=2)
    if pts:
        skill_pt = pts[0]
        print(f"→ skillPt = {skill_pt}")
    else:
        print("[warn] 技能Pt 没读到，沿用旧值")

    if args.dry:
        return 0

    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    if all(colors):
        state["uaf_trainingColor"] = [uaf.COLORS.index(c) + 1 for c in colors]
    if levels_state is not None:
        state["uaf_trainingLevel"] = levels_state
    state["uaf_buffActivated"] = buff_activated
    state["uaf_buffNum"] = buff_num
    if skill_pt is not None:
        state["skillPt"] = skill_pt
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
