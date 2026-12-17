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


def ribbon_tile(shot_path: Path) -> int | None:
    """这张图里「確定」缎带落在第几格（0 基）；没认出来给 None。

    缎带是「当前选中哪格」的硬证据（模板法常常认不出）。
    """
    rib = uaf.find_confirm(shot_path)
    if rib is None:
        return None
    idx = min(range(5), key=lambda k: abs(uaf.TILE_CENTERS[k] - rib[0]))
    return idx if abs(uaf.TILE_CENTERS[idx] - rib[0]) <= 45 else None


def select_tile(adb, i: int, path: Path, tries: int = 4) -> bool:
    """点第 i 格，并确认「確定」缎带**稳定**落在第 i 格。

    ⚠️ **只点一次，绝不重按同一格**（2026-12-13 用血换来的）：
    第一次点击其实多半已经选中了，只是缎带还在滑动、这一帧读歪（实测读到隔壁格）——
    此时再点同一格 = 点已选中的格 = **立刻开始训练、白烧一个回合**（实测剩餘 3→2）。
    所以策略改成「点一次 → 连续看几帧 → 连续两帧都确认在第 i 格才算成功，否则停手」。
    空跑一轮的代价远小于烧一个回合。

    返回 False 时调用方必须停手（一格都不要再点）。
    """
    x = (uaf.TILE_X[i][0] + uaf.TILE_X[i][1]) // 2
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

    # 「当前选中哪格」**必须有「確定」缎带这个硬证据**：模板法（uaf.selected_tile）常常认不出，
    # 也曾认错格。一旦猜错，遍历时就会点到已选中那格 = 直接开始训练、白烧一个回合。
    # 所以：缎带认不出 → 一格都不点；缎带和模板两种方法打架 → 也停手。
    # 但**刚进训练界面那一两帧**里缎带/属性行可能还没画出来（2026-12-13 实测：进入后第一张
    # stats=False、ribbon=None），所以先原地重截几次，别一帧判死。
    rib = uaf.find_confirm(entry)
    for _ in range(5):
        if rib is not None:
            break
        time.sleep(0.8)
        adb.screenshot(entry)
        rib = uaf.find_confirm(entry)
    if rib is None:
        print("[stop] 认不出「確定」缎带落在哪一格，不敢点任何格（点已选中的格会直接开练），停手")
        return 1
    selected = min(range(5), key=lambda i: abs(uaf.TILE_CENTERS[i] - rib[0]))
    if abs(uaf.TILE_CENTERS[selected] - rib[0]) > 45:
        print(f"[stop] 「確定」缎带在 x={rib[0]}，对不上任何一格（格心 {list(uaf.TILE_CENTERS)}），停手")
        return 1
    guess = uaf.selected_tile(entry)   # 模板法只做交叉验证，不再当兜底
    if guess is not None and guess != selected:
        print(f"[stop] 两种方法判出的选中格不一致（缎带→第 {selected + 1} 格，"
              f"模板→第 {guess + 1} 格），不敢点任何格，停手")
        return 1
    print(f"入口选中第 {selected + 1} 格"
          f"{'' if guess is not None else '（模板法没给出交叉验证，仅凭缎带）'}")

    chara2person = deck_chara_map()
    chara2type = deck_chara_type()
    entry_colors = uaf.read_tile_colors(entry, selected)  # 兜底：入口截图按徽章/底色读一遍
    candidates = [str(c) for c in chara2person]
    colors: list[str | None] = [None] * 5
    per_tile: list[list[dict]] = [[] for _ in range(5)]
    shots: dict[int, Path] = {}
    prev_ids = None              # 上一格读到的身份集合（用来判断右栏有没有刷新）
    same_as_prev: list[int] = [] # 等了几秒右栏仍和上一格一样
    friendship: dict[int, int] = {}
    hints: set[int] = set()
    unknown: list[str] = []

    # **「点格 → 核对缎带 → 立刻读人头」必须是同一个循环**（2026-12-13 修）：
    # 旧实现先循环点完 5 格、再回头读文件，而读的时候屏幕早就停在最后点过的那格，
    # 「为了等右栏刷新」的重拍会把每格的文件都覆盖成同一帧 → 五格读到同一批人
    # （物证：13:26 那轮 tile0/2/3/4 的缎带全在 x≈613~614，等于五格都采的第 5 格）。
    # 顺序：入口已选中那格**不点**（点它 = 直接开练），直接读入口截图；其余 4 格依次点→核对→读。
    order = [selected] + [i for i in range(5) if i != selected]
    for i in order:
        shot = entry if i == selected else IMG / f"tile{i}.png"
        if i != selected and not select_tile(adb, i, shot):
            return 1
        shots[i] = shot
        # 几何优先：固定 5 槽位（242 + 115*slot）→ 每个槽位用「圆 ∪ 下半弧白环+羁绊条圆帽」确认，
        # 再认身份。**只在卡组这 8 个人里认**（6 张卡 + 记者/理事长），这是 MaaUma
        # `LarcSupportReader` 的 identity_matcher 设计（caller 提供已验证的卡组）。
        # 2026-12-11 夜：闪彩（羁绊第 4 格起）会把白环顶掉、把条子变金色，老的两道门
        # （白环≥0.55 且青色条≥0.30）会把整个头丢掉——速格「神鹰(MAX)+大鸣大放」只认出大鸣。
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
        # 颜色必须在**这一格自己的那一帧**上读：上方横幅底色 = 该训练当前的颜色
        # （比按格子坐标取样稳，因为换选中格时整排格子会挪位置）。
        color = uaf.read_selected_color(shot)
        if color is None:
            color = uaf.read_tile_colors(shot, i)[i]
        if color is None:
            color = entry_colors[i]
        colors[i] = color
    # ⚠️ 采完就停在最后被选中的那格，**绝不点回原来那格**：
    # 点已经选中的格子 = 直接开始训练（会消耗回合）。由 execute_turn 按缎带位置自己判断该点谁。
    print(f"采完停在最后选中的那格（原来入口是第 {selected + 1} 格）")
    # 入口格的截图一直存在 place_selected.png 里，`tile{selected}.png` 不会重写 →
    # 日志归档时那一格的图还是上一回合/上一局的旧图（2026-12-14 实测 21 个回合命中）。
    # 这里补一份，保证 `tileN.png` 五张都是当回合的。
    try:
        (IMG / f"tile{selected}.png").write_bytes(entry.read_bytes())
    except OSError as exc:  # noqa: BLE001 —— 写不进只影响日志证据，不影响识别
        print(f"[warn] 入口格截图补写失败：{exc}")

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
                # 友人卡（[友]…）不参与「满格黄=99 / 绿=未到80」那套颜色推断，按比例给值
                m = bond.measure(img, r["y"],
                                 is_friend=chara2type.get(str(r["chara_id"])) == "友")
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

    # 连拍几帧人头不一致 = 换格动画/掉帧期间读的，**这轮站位不可信** → 不写 state 直接停手。
    # （踩过：五格全被判成「理事长」，UmaAi 拿到错的 personDistribution。）
    # 这条校验现在由 read_heads_in_tile 的 "unstable" 在采集当时就拦住（见上），这里不再重复。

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
    # 角标读不到时重拍几帧：刚关掉「类别」面板那 0.8s 里训练页还在淡入，粉圆角标可能还没画出来
    # （2026-12-14 实测 12 个回合 rect=None，重读同一帧多半能读到）。
    badge = {"ok": False, "value": None, "rect": None, "score": 0.0}
    for _try in range(4):
        adb.screenshot(badge_shot)
        badge = uaf.read_consult_times(badge_shot)
        if badge["ok"]:
            break
        time.sleep(0.6)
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
    try:  # 上一回合的激化次数（读不出 N 时用来兜底，别把「激活」写成 0）
        state_prev = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        state_prev = {}
    buff_activated = [1 if buffs[c]["active"] else 0 for c in uaf.COLORS]
    buff_num = [int(buffs[c]["num"] or 0) for c in uaf.COLORS]
    print(f"→ 激化 activated={buff_activated} num={buff_num}（行锚点 {anchors}）")
    for idx, color in enumerate(uaf.COLORS):
        if buffs[color]["active"] and buffs[color]["num"] is None:
            # 读不出 N 时**不要再记 0**（那等于告诉 UmaAi「没激活」，用户 2026-12-13 反馈过）：
            # 沿用上一回合该色的数（>0 才用），否则按「至少还剩 1 次」记 1。
            prev = int((state_prev.get("uaf_buffNum") or [0, 0, 0])[idx] or 0)
            fallback = prev if prev > 0 else 1
            buff_num[idx] = fallback
            print(f"[warn] {uaf.COLOR_CN[color]}行有激化胶囊但「還剩N次」读不出"
                  f"（字形分 {buffs[color].get('score')}）→ 记 {fallback}（上次 {prev or '无'}）")

    # ---- 技能 Pt（右侧「技能Pt」框）每回合都会涨，面板的预测分要用它 -------------
    skill_pt: int | None = None
    pt_shot = IMG / "place_pt.png"
    adb.screenshot(pt_shot)
    # ⚠️ 框子左边原来写 600：**4 位数的「1」正好被切掉**（2026-12-13 实测 1806 读成 806，
    # 白框实际从 x≈607 起、字宽 ~90px）。放宽到 590 之后 2/3/4 倍缩放都读对 1806。
    # 2026-12-15 实测单用 2 倍会抖：151 读不出、160 读成 760；取 2/3/4 倍缩放的多数票。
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
            # 三票各不相同：技能点不花（只记录）→ 不该比旧值小；再取中位数
            try:
                prev_pt = int(json.loads(STATE_FILE.read_text(encoding="utf-8")).get("skillPt") or 0)
            except Exception:  # noqa: BLE001
                prev_pt = 0
            cand = sorted(v for v in pt_vals if v >= prev_pt) or sorted(pt_vals)
            skill_pt = cand[len(cand) // 2]
        print(f"→ skillPt = {skill_pt}（缩放 2/3/4 读数 {pt_vals}）")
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
    state["uaf_xiangtanRemain"] = consult.remaining() if badge["ok"] else int(
        state.get("uaf_xiangtanRemain") or consult.remaining())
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
