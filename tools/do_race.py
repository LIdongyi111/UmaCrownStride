"""比赛回合：从主界面右下角「競賽」进，一路打到回主界面。

流程（用户确认：和新人赛那次的流程完全一样，只是入口按钮位置不同——点**右下角的「競賽」**）：
    主界面「競賽」(485,1095)
      → 競賽一覽：绿色「參賽」
      → 確認參賽 弹窗：绿色「參賽」
      → 賽前詳情：右下「前往競賽」
      → 競賽播放確認：绿色 OK
      → 比赛播放（约 45 秒）
      → 结果页：绿色「繼續 / 關閉」若干次
      → 回到主界面（剩餘 N 少一格）

原则（沿用 MaaUma 的：按钮靠视觉识别，不写死坐标；每步核对，认不出就停手）：
* 绿色按钮一律用 `uaf.find_green_button`（MaaUma 的 `_safe_green_confirm_button` 同思路）
* 「前往競賽」在赛前详情右下角，用坐标 (490,1140) + 绿按钮兜底
* 结束判据**只看剩餘 N 是否真的少了一格**（比「离开某个界面」可靠；
  实测训练/比赛动画播放期间，页面特征仍然是旧的，容易误判）

用法：
    python tools/do_race.py            # 只走到「确认参赛」前，打印计划（默认不点）
    python tools/do_race.py --go       # 真的打一场
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import aptitude, events, hidden_events, locale_rules as lr, ocr, racing, racelist, races, screen, stats, vision
from app.core import adb as adb_mod
from app.core.adb import Adb, AdbConfig
from app.core.strategy_config import load_strategy_config
from app.scenarios import DEFAULT_SCENARIO, get_scenario

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
sys.path.insert(0, str(ROOT / "tools"))
from read_uaf_wins import date_text  # noqa: E402
# 主界面「競賽」按钮有**两种位置**（2026-12-14 实测）：
#   · 比赛日主界面（右下变成「競賽+上場」的大按钮）→ (485, 1095)
#   · 平常主界面（第二行第四个圆按钮，粉色）→ (600, 1100)
# 用错了会点到「商量」或者干脆退到大厅，所以按 at_home 的形态选。
RACE_BTN = (485, 1095)          # 比赛日
RACE_BTN_NORMAL = (600, 1100)   # 平常主界面
# 比赛结果页（「第1」那种）是「TAP」页，点上方安全空白区 (360,420) 继续，绝不误点中间事件选项/弹窗按钮
TAP_ANYWHERE = (360, 420)
SETTLE = 2.0
# 底栏「SKIP ▶▶」(≈255,1249) / 「縮短版」(≈415,1249) 也是绿色按钮，**不能当「繼續」点**。
# ⚠️ 2026-12-13 实测不能只用 y 判断：赛后奖励页的「繼續」在 **(512,1227)** —— 也在 y>1200，
# 一刀切 y<1200 会把**真正的「繼續」**漏掉，于是结果页死活走不出去（大阪盃那次就卡在这里）。
# 正确判据：**左下角那对**（y≥1200 且 x≤480）才是 SKIP/縮短版。
GREEN_MAX_Y = 1238          # 底栏 SKIP ▶▶ / 縮短版 的中心在 y≈1249；真「繼續」最低到 y≈1204~1227
GREEN_BOTTOM_BAR_X = 480


def is_race_recommend(page: Path) -> bool:
    """是不是首次进入赛事列表时的「競賽推薦功能 / 赛事推荐功能」提示（不是赛事列表本身）。"""
    try:
        lines = [ln.text for ln in ocr.ocr_region(page, (0, 0, 720, 140), 2)]
    except Exception:  # noqa: BLE001
        return False
    text = lr.compact("".join(lines))
    return lr.contains_any(text, lr.RACE_RECOMMEND_KEYWORDS)


def is_race_list_page(page: Path) -> bool:
    """是不是「競賽一覽 / 赛事一览」页面（顶栏含赛事一览标题，避免把转场帧当成赛事列表）。"""
    try:
        lines = [ln.text for ln in ocr.ocr_region(page, (0, 0, 720, 110), 2)]
    except Exception:  # noqa: BLE001
        return False
    text = lr.compact("".join(lines))
    return lr.contains_any(text, lr.RACE_LIST_TITLES)


def dismiss_race_recommend(adb: Adb, page: Path) -> None:
    """关闭「競賽推薦功能 / 赛事推荐功能」提示窗：选孤高自我、勾不再弹出、点确定。"""
    btn = green(page) or (360, 1185)
    adb.tap(360, 820, settle=0.22)     # 第三项：不使用竞赛推荐功能（孤高自我）
    adb.tap(258, 1040, settle=0.20)    # 勾选「今后不再弹出该提示 / 不再显示此视窗」
    adb.tap(*btn, settle=0.35)         # 绿色「确定 / 决定」


def _detect_alarm_confirm(page: Path) -> dict | None:
    """识别「是否使用鬧鐘重新挑戰」确认弹窗（参考 MaaUma race_clock_retry，绝不花萝卜）。"""
    try:
        lines = ocr.ocr_region(page, (30, 260, 690, 1080), scale=2)
    except Exception:  # noqa: BLE001
        return None
    full_txt = lr.compact("".join(ln.text for ln in lines))
    if not lr.RE_ALARM_PROMPT.search(full_txt):
        return None
    if lr.contains_any(full_txt, lr.FORBIDDEN_SHOP_WORDS) or lr.contains_any(full_txt, lr.JEWEL_WORDS):
        return {"kind": "alarm_forbidden", "tap": None, "reason": "弹窗含宝石/购买字样，严禁花萝卜买闹钟"}
    if lr.contains_any(full_txt, lr.ALARM_SHORTAGE_WORDS):
        cancel = next((ln for ln in lines if lr.compact(ln.text) in lr.TP_CLOSE_LABELS), None)
        return {"kind": "alarm_shortage", "tap": (int(cancel.cx), int(cancel.cy)) if cancel else None, "reason": "闹钟不足"}
    gb = green(page)
    cancel = next((ln for ln in lines if lr.compact(ln.text) in lr.TP_CLOSE_LABELS and ln.cy >= 700), None)
    return {
        "kind": "alarm_confirm",
        "confirm_tap": gb,
        "cancel_tap": (int(cancel.cx), int(cancel.cy)) if cancel else (210, 880),
    }


def _detect_retry_button(page: Path) -> tuple[int, int] | None:
    """在比赛失利结果页定位左下白底「重新挑戰 / 重新挑战」可点按钮（参考 MaaUma race_clock_retry）。"""
    try:
        lines = ocr.ocr_region(page, (20, 1060, 380, 1245), scale=2)
    except Exception:  # noqa: BLE001
        return None
    for ln in lines:
        txt = lr.compact(ln.text)
        if any(lbl in txt for lbl in lr.RETRY_BTN_LABELS):
            # 确认全页没有商城/宝石字样且按钮不是灰态
            from PIL import Image
            import cv2
            import numpy as np

            from app.core import frame_store
            rgb = frame_store.read_rgb(page)
            x0, y0 = max(0, int(ln.cx) - 85), max(0, int(ln.cy) - 32)
            x1, y1 = min(rgb.shape[1], int(ln.cx) + 85), min(rgb.shape[0], int(ln.cy) + 32)
            crop = rgb[y0:y1, x0:x1]
            if crop.size == 0:
                return None
            hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
            white = float(((hsv[:, :, 1] < 60) & (hsv[:, :, 2] > 205)).mean())
            brown = float(((hsv[:, :, 0] >= 4) & (hsv[:, :, 0] <= 32) & (hsv[:, :, 1] >= 55) & (hsv[:, :, 2] <= 210)).mean())
            if white >= 0.30 and brown >= 0.012:
                return (int(ln.cx), int(ln.cy))
    return None


def _handle_race_event(adb: Adb, ev: dict, scfg: dict) -> bool:
    """赛后事件统一走策略引擎（固定选项 > 智能打分 > 策略兜底）。"""
    import json

    ctx: dict = {}
    st_path = ROOT / "runtime" / "state.json"
    if st_path.is_file():
        try:
            st = json.loads(st_path.read_text(encoding="utf-8"))
            mx = st.get("maxVital") or 100
            vit = st.get("vital")
            if isinstance(vit, (int, float)) and mx:
                ctx["vitality"] = round(float(vit) * 100.0 / float(mx), 1)
                ctx["max_vitality"] = float(mx)
            ctx["deck_card_ids"] = [str(c) for c in (st.get("cardId") or []) if c]
        except Exception:  # noqa: BLE001
            pass
    d = events.decide_with_strategy(ev, context=ctx, strategy=scfg)
    if d.get("action") == "pause":
        print(f"[stop] 赛后事件触发暂停策略：{d.get('reason')}")
        return False
    pick = int(d.get("pick") or 1)
    opts = ev.get("options") or []
    idx = max(0, min(len(opts) - 1, pick - 1))
    x, y = opts[idx]["center"]
    print(f"    …赛后事件「{ev.get('title')}」→ 选第 {idx + 1} 项 [{d.get('source')}] @({x},{y})")
    adb.tap(x, y, settle=0.35)
    return True


def shot(adb: Adb, name: str) -> Path:
    path = IMG / name
    adb.screenshot(path)
    return path


def green(path: Path) -> tuple[int, int] | None:
    """绿色按钮中心；**左下角那对 SKIP ▶▶ / 縮短版不算**（其余位置的「繼續/OK」都算）。

    ⚠️ 别用「y<1200」一刀切：赛后奖励页的「繼續」在 (512,1227)，那样会被漏掉（2026-12-13 踩到）。
    """
    point = screen.find_green_button(path)
    if point is None:
        return None
    if point[1] >= GREEN_MAX_Y and point[0] <= GREEN_BOTTOM_BAR_X:
        return None
    return point


def wait_green(adb: Adb, name: str, tries: int = 24, gap: float = 0.12) -> tuple[Path, tuple[int, int] | None]:
    """事件驱动高频轮询等一个绿色按钮出现。"""
    path = IMG / name
    return adb_mod.wait_until(adb, path, green, timeout=max(1.5, tries * gap), interval=min(0.12, gap))


def _confirm_popup_green(path: Path) -> tuple[int, int] | None:
    """仅匹配确认参赛弹窗右侧的绿色「参赛/參賽」按钮（排除赛事列表底部居中的 (360, 1089)）。"""
    pt = green(path)
    if pt is None:
        return None
    if pt[0] >= 400 and 780 <= pt[1] <= 1020:
        return pt
    return None


def run_race(
    adb: Adb,
    *,
    pick: bool = False,
    go: bool = True,
    scenario_name: str = DEFAULT_SCENARIO,
    force_allow_op: bool = False,
) -> int:
    """进程内直调入口：执行一次目标赛或自由赛（事件驱动 + 安全演出快进）。"""
    scenario = get_scenario(scenario_name)
    scfg = load_strategy_config()
    alarm_limit = int(scfg.get("alarm_limit", 2))
    alarm_used = 0

    home = IMG / "race_1_home.png"
    _, ok_h = adb_mod.wait_until(adb, home, screen.at_home, timeout=3.0, interval=0.08)
    before = stats.remaining_turns(home)
    if not ok_h:
        print(f"[stop] 现在不在主界面（home={screen.at_home(home)}），不点")
        return 1
    print(f"[1] 主界面：剩餘 {before} · 剧本倒计时 {scenario.read_countdown(home)}")
    if not go:
        print("    （--go 才真的点：競賽 → 參賽 → 參賽 → 前往競賽 → OK → 結果）")
        return 0

    # 2) 進競賽一覽（按主界面形态选按钮位置；严格等「赛事一览」或「赛事推荐功能」，排除转场帧误检）
    btn_home = RACE_BTN if screen.race_day(home) else RACE_BTN_NORMAL
    print(f"[2] 点「競賽」{btn_home}（race_day={screen.race_day(home)}）")
    adb.tap(*btn_home, settle=0.25)

    def _ready_race_entry(p: Path) -> tuple[str, tuple[int, int]] | None:
        if is_race_recommend(p):
            return ("recommend", green(p) or (360, 1185))
        g = green(p)
        if g is not None and is_race_list_page(p):
            return ("list", g)
        return None

    page, entry = adb_mod.wait_until(
        adb, IMG / "race_2_list.png", _ready_race_entry, timeout=4.5, interval=0.12
    )
    for _ in range(2):
        if entry is not None and entry[0] == "recommend":
            print("[race] 首次「競賽推薦功能 / 赛事推荐功能」提示 → 选孤高自我、勾不再弹出、点确定")
            dismiss_race_recommend(adb, page)
            page, entry = adb_mod.wait_until(
                adb, IMG / "race_2_list.png", _ready_race_entry, timeout=4.5, interval=0.12
            )
            continue
        break
    btn = entry[1] if (entry is not None and entry[0] == "list") else None
    # 极端 OCR 漏认顶栏时的兜底：仅在已离开主界面且确认不是推荐弹窗时才接受绿按钮
    if btn is None and not screen.at_home(page) and not is_race_recommend(page):
        btn = green(page)
    print(f"[2] 競賽一覽：绿按钮 {btn}")
    if btn is None:
        print("[stop] 没认出「參賽」按钮（可能不在赛事列表页）")
        return 1

    # 2.5) --pick：先按「赛程表 + 资质」挑一张卡（用户规则：除了 OP 都跑、场地/距离都要 ≥C）
    if pick:
        import json

        from app.core import races as _races

        # 防御延迟弹出的「赛事推荐功能」弹窗，绝不对着弹窗读卡或滑动
        if is_race_recommend(page):
            print("[race] 读列表前检测到延迟弹出的「赛事推荐功能」→ 先关闭")
            dismiss_race_recommend(adb, page)
            page, entry = adb_mod.wait_until(
                adb, IMG / "race_2_list.png", _ready_race_entry, timeout=4.0, interval=0.12
            )
            if entry is not None and entry[0] == "list":
                btn = entry[1]

        info = racelist.read(page)
        print(f"[pick] 读到 {len(info['cards'])} 张卡：")
        for c in info["cards"]:
            print(f"    {c['grade']:2s} {c['distance_m']}m {c['surface']} "
                  f"(色相 {c['hue']}, 草地分 {c['surface_score']})")
        d = _races.parse_date(date_text(page))
        st = json.loads((ROOT / "runtime" / "state.json").read_text(encoding="utf-8"))
        apt = st.get("aptitude") or None
        min_apt = str(scfg.get("min_apt") or "C").upper()
        allow_op = True if force_allow_op else (not bool(scfg.get("skip_op", True)))
        hidden_priority = bool(scfg.get("hidden_priority", True))
        cands = _races.for_date(**d) if d else []
        ok_races = _races.pick(cands, apt, floor=min_apt, allow_op=allow_op)
        print(f"[pick] 日期 {d} · 赛程表 {len(cands)} 场 · 资质合格(≥{min_apt}, allow_op={allow_op}, force_op={force_allow_op}) {len(ok_races)} 场：")
        for r in ok_races:
            print(f"    {_races.label(r)}")
        preferred_distances: set[int] = set()
        if hidden_priority:
            hidden = hidden_events.priority_races_on(
                st.get("umaId"), d["year_index"], d["month"], d["half"]) if d else []
            hidden_ids = {r.get("race_id") for r in hidden}
            hidden = [r for r in ok_races if r.get("race_id") in hidden_ids]
            preferred_distances = {r["distance_m"] for r in hidden if r.get("distance_m")}
            if hidden:
                print("[pick] 隐藏事件比赛优先：")
                for r in hidden:
                    print(f"    {_races.label(r)}")
        elig = {r["distance_m"] for r in ok_races}
        eligible_surfaces = {_races.SURFACE_CN.get(r.get("surface")) for r in ok_races if r.get("surface")} or {"草地"}
        eligible_pairs = {
            (_races.SURFACE_CN.get(r.get("surface"), "草地"), r["distance_m"])
            for r in ok_races
            if r.get("distance_m") is not None
        }
        card = racelist.pick(
            info["cards"],
            elig,
            allow_op=allow_op,
            preferred_distances=preferred_distances or None,
            eligible_surfaces=eligible_surfaces,
            eligible_pairs=eligible_pairs or None,
        )
        # 比赛列表支持向下滑动翻找：若首屏未见合格场次且本地赛程表有合格场次，最多下滑 4 屏（带触底检测）
        if card is None and ok_races:
            import cv2
            from app.core import frame_store

            prev_bgr = frame_store.read_bgr(page)
            for s_idx in range(1, 5):
                print(f"[pick] 当前屏未见合格场次，向下滑动比赛列表第 {s_idx}/4 次…")
                adb.swipe(360, 880, 360, 560, ms=460)
                time.sleep(0.75)
                page = shot(adb, f"race_2_scroll_{s_idx}.png")
                if is_race_recommend(page):
                    print("[race] 翻页期间检测到「赛事推荐功能」弹窗 → 先关闭再继续")
                    dismiss_race_recommend(adb, page)
                    page = shot(adb, f"race_2_scroll_{s_idx}.png")
                cur_bgr = frame_store.read_bgr(page)
                if (
                    prev_bgr is not None
                    and cur_bgr is not None
                    and prev_bgr.shape == cur_bgr.shape
                    and float(cv2.absdiff(prev_bgr[520:980, 20:700], cur_bgr[520:980, 20:700]).mean()) < 2.0
                ):
                    print("[pick] 比赛列表已滑到底部，停止翻页")
                    break
                prev_bgr = cur_bgr
                info_s = racelist.read(page)
                for c in info_s["cards"]:
                    print(f"    [滑{s_idx}] {c['grade']:2s} {c['distance_m']}m {c['surface']}")
                card = racelist.pick(
                    info_s["cards"],
                    elig,
                    allow_op=allow_op,
                    preferred_distances=preferred_distances or None,
                    eligible_surfaces=eligible_surfaces,
                    eligible_pairs=eligible_pairs or None,
                )
                if card is not None:
                    break
        if card is None:
            print(f"[pick] 没有符合规则的场次（allow_op={allow_op} / 资质<{min_apt}）→ 退出比赛列表，这回合去训练")
            adb.tap(85, 1225, settle=0.25)
            return 2
        print(f"[pick] 选这张：{card['grade']} {card['distance_m']}m {card['surface']} → 点 {card['tap']}")
        # 点选目标卡片并确认选中（防首次点击被列表惯性吞掉误进默认第 1 张）
        adb.tap(*card["tap"], settle=0.25)
        page = shot(adb, "race_2b_selected.png")
        adb.tap(*card["tap"], settle=0.18)
        page = shot(adb, "race_2b_selected.png")
        btn = green(page) or btn

    # 3) 參賽（限定确认弹窗区域 x>=400, y∈[780,1020]，绝不误认赛事列表自身 (360,1089)）
    adb.tap(*btn, settle=0.25)
    page, btn2 = adb_mod.wait_until(adb, IMG / "race_3_confirm.png", _confirm_popup_green, timeout=3.5, interval=0.10)
    print(f"[3] 確認參賽：绿按钮 {btn2}")
    if btn2 is None:
        # 若列表点击被吞，补点一次参赛再等弹窗
        g_retry = green(page)
        if g_retry is not None and g_retry[1] >= 1030:
            print(f"[3] 未弹出确认窗，补点列表「參賽」{g_retry}")
            adb.tap(*g_retry, settle=0.25)
            page, btn2 = adb_mod.wait_until(adb, IMG / "race_3_confirm.png", _confirm_popup_green, timeout=3.0, interval=0.10)
    if btn2 is None:
        print("[stop] 没认出确认弹窗的「參賽」")
        return 1
    time.sleep(0.25)

    # 4) 賽前詳情：**能点「觀看結果」就直接点它**（跳过 45 秒演出），锁着才点「前往競賽」
    adb.tap(*btn2, settle=0.35)
    detail = IMG / "race_4_preview.png"
    acts: dict = {}
    deadline_p = time.monotonic() + 18.0
    retapped_confirm = False
    t_confirm = time.monotonic()
    while True:
        adb.screenshot(detail)
        acts = racing.preview_actions(detail)
        if acts.get("ok"):
            if acts["locked"]:
                # 严防赛前详情淡入过渡帧把白底「查看结果」误判成灰锁态（淡入时亮度 V≈150~195 会命中 left_gray）：
                # 等 0.65s 淡入彻底完成后复核一次再决定是否走「前往赛事」
                time.sleep(0.65)
                adb.screenshot(detail)
                acts2 = racing.preview_actions(detail)
                if acts2.get("ok"):
                    acts = acts2
            break
        if not retapped_confirm and time.monotonic() - t_confirm >= 1.5:
            g_still = _confirm_popup_green(detail)
            if g_still is not None:
                print(f"[3] 確認參賽弹窗仍在（缩放动画吞点击）→ 补点一次 {g_still}")
                adb.tap(*g_still, settle=0.35)
                retapped_confirm = True
        if time.monotonic() >= deadline_p:
            break
        time.sleep(0.10)
    if not acts.get("ok"):
        if pick:
            print(f"[4] 没认出賽前詳情（{acts.get('reason')}）→ 判为自由出赛，直接等比赛跑完")
            raced_live = True
            page, btn3 = wait_green(adb, "race_5_play_confirm.png", tries=16, gap=0.12)
            if btn3 is not None:
                print(f"    播放確認：点 {btn3}")
                adb.tap(*btn3, settle=0.25)
        else:
            print(f"[stop] 没认出賽前詳情的两个按钮（{acts.get('reason')}），不瞎点")
            return 1
    if acts.get("ok") and not acts["locked"]:
        print(f"[4] 賽前詳情：觀看結果可点 → 点它跳过演出 {acts['view_result']}"
              f"（{acts['detail']}）")
        # 点「查看结果」后核对确实离开赛前详情页，防淡入期吞点击后在 Phase 5 误点右侧「前往赛事」
        for vr_try in range(3):
            adb.tap(*acts["view_result"], settle=0.45)
            chk = shot(adb, "race_4_preview.png")
            still = racing.preview_actions(chk)
            if not still.get("ok"):
                break
            if still.get("locked"):
                acts = still
                break
            if vr_try < 2:
                print(f"[4] 仍在赛前详情页（查看结果点击被吞），补点第 {vr_try + 1} 次 {acts['view_result']}")
        raced_live = False
    elif acts.get("ok"):
        print(f"[4] 賽前詳情：觀看結果锁着（灰）→ 点「前往競賽」{acts['go_to_race']}")
        adb.tap(*acts["go_to_race"], settle=0.35)
        page, btn3 = wait_green(adb, "race_5_play_confirm.png", tries=24, gap=0.12)
        if btn3 is not None:
            print(f"    播放確認：点 {btn3}")
            adb.tap(*btn3, settle=0.25)
        raced_live = True

    # 5) 等比赛结束（高频事件驱动 + 安全结果页快进）
    left_home = False
    ok = False
    deadline_r = time.monotonic() + (120.0 if raced_live else 75.0)
    last_tap = 0.0
    step_i = 0
    last_green_pt: tuple[int, int] | None = None
    same_green_hits = 0
    while time.monotonic() < deadline_r:
        step_i += 1
        time.sleep(0.22)
        page = shot(adb, "race_6_running.png")
        if screen.career_end_confirm(page):
            print("[ok] 已到「培育結束確認」页（整局比赛结束，停手保留技能Pt）")
            return 0
        is_tr = screen.training_screen_evidence(
            page,
            extra_evidence=scenario.training_tile_evidence,
            extra_non_training=scenario.is_non_training_page,
        )["is_training"]
        if not (screen.at_home(page) or is_tr):
            left_home = True
        ev = events.parse_event(page)
        if ev.get("is_event") and ev.get("options"):
            if not _handle_race_event(adb, ev, scfg):
                return 1
            continue
        alarm_dlg = _detect_alarm_confirm(page)
        if alarm_dlg is not None:
            if alarm_dlg["kind"] == "alarm_confirm" and alarm_used < alarm_limit and alarm_dlg.get("confirm_tap"):
                alarm_used += 1
                deadline_r += 90.0  # 闹钟重赛会重新完整跑一场，补足等待预算
                print(f"[alarm] 使用闹钟重试（第 {alarm_used}/{alarm_limit} 次，预算 +90s）→ 点 {alarm_dlg['confirm_tap']}")
                adb.tap(*alarm_dlg["confirm_tap"], settle=0.40)
                continue
            print(f"[alarm] 闹钟不可用或已达上限（{alarm_used}/{alarm_limit}, {alarm_dlg.get('reason', '')}），取消重试")
            ctap = alarm_dlg.get("cancel_tap") or alarm_dlg.get("tap")
            if ctap:
                adb.tap(*ctap, settle=0.35)
            else:
                return 1
            continue
        retry_pt = _detect_retry_button(page)
        if retry_pt is not None and alarm_used < alarm_limit:
            print(f"[alarm] 检测到比赛失利「重新挑战」按钮 {retry_pt}（已用闹钟 {alarm_used}/{alarm_limit}）→ 点击重试")
            adb.tap(*retry_pt, settle=0.35)
            continue
        popup_tap = scenario.opening_popup_tap(page)
        if popup_tap is not None:
            print(f"    …剧本弹窗 → 点 {popup_tap}")
            adb.tap(*popup_tap, settle=0.30)
            continue
        rem = stats.remaining_turns(page)
        if before is not None and rem is not None and rem < before:
            print(f"[ok] 比赛结束：剩餘 {before} → {rem}")
            ok = True
            break
        if scenario.is_post_race_stage(page):
            print(f"[ok] 比赛结束（接着进入剧本舞台页：{scenario.display_name}）")
            ok = True
            break
        if left_home and screen.at_home(page):
            print("[ok] 比赛结束，已回主界面")
            ok = True
            break
        if left_home and is_tr:
            try:
                _vbar = vision.scores(vision.load(page)).get("vital_bar", 0.0)
            except Exception:  # noqa: BLE001
                _vbar = 0.0
            if _vbar >= 0.75:
                print("[ok] 比赛结束（误进训练页，退回主界面）")
                adb.tap(85, 1225, settle=0.80)
                ok = True
                break
        if (skip_pt := screen.find_race_skip_button(page)) is not None:
            print(f"    …演出中发现右下角双箭头跳过 {skip_pt} → 点它跳过")
            adb.tap(*skip_pt, settle=0.30)
            last_tap = time.monotonic()
            last_green_pt = None
            same_green_hits = 0
        elif (point := green(page)) is not None and point[0] >= 200 and point[1] >= 780:
            if last_green_pt is not None and abs(point[0] - last_green_pt[0]) <= 35 and abs(point[1] - last_green_pt[1]) <= 35:
                same_green_hits += 1
            else:
                last_green_pt = point
                same_green_hits = 1
            if same_green_hits >= 4:
                # 同一区域连点 4 次无推进（大概率是赛场草皮绿块干扰），改点安全空白区 + 底部继续推进
                print(f"    …同区域 {point} 连点 {same_green_hits} 次无推进，改点空白区 {TAP_ANYWHERE} 与底部继续 (360, 1180)")
                adb_mod.fast_tap(adb, *TAP_ANYWHERE)
                time.sleep(0.18)
                adb.tap(360, 1180, settle=0.30)
                same_green_hits = 0
            else:
                print(f"    …结果页/播放中，点一下绿色按钮 {point}")
                adb.tap(*point, settle=0.30)
                if step_i % 3 == 0 and left_home:
                    adb_mod.fast_tap(adb, *TAP_ANYWHERE)
            last_tap = time.monotonic()
        elif left_home and step_i >= 3 and time.monotonic() - last_tap >= 0.55:
            adb_mod.fast_tap(adb, *TAP_ANYWHERE)
            last_tap = time.monotonic()
    if not ok:
        print("[stop] 等到超时还没结束，停手（可能卡在播放确认/结果页）")
        return 1

    # 6) 结果页收到主界面（剧本舞台页也算收尾成功；补齐跳过按钮、重新挑战与绿块防卡死）
    deadline_end = time.monotonic() + 18.0
    step_e = 0
    last_green_e: tuple[int, int] | None = None
    same_green_e = 0
    while time.monotonic() < deadline_end:
        step_e += 1
        page = shot(adb, "race_7_after.png")
        if screen.career_end_confirm(page):
            print("[ok] 已到「培育結束確認」页（整局比赛结束，停手保留技能Pt）")
            return 0
        popup_tap = scenario.opening_popup_tap(page)
        if popup_tap is not None:
            print(f"    剧本弹窗 → 点 {popup_tap}")
            adb.tap(*popup_tap, settle=0.30)
            continue
        ev2 = events.parse_event(page)
        if ev2.get("is_event") and ev2.get("options"):
            if not _handle_race_event(adb, ev2, scfg):
                return 1
            continue
        alarm_dlg2 = _detect_alarm_confirm(page)
        if alarm_dlg2 is not None:
            if alarm_dlg2["kind"] == "alarm_confirm" and alarm_used < alarm_limit and alarm_dlg2.get("confirm_tap"):
                alarm_used += 1
                print(f"[alarm] 结果页使用闹钟重试（第 {alarm_used}/{alarm_limit} 次）→ 点 {alarm_dlg2['confirm_tap']}")
                adb.tap(*alarm_dlg2["confirm_tap"], settle=0.40)
                deadline_end += 90.0
                continue
            ctap = alarm_dlg2.get("cancel_tap") or alarm_dlg2.get("tap")
            if ctap:
                adb.tap(*ctap, settle=0.30)
                continue
            return 1
        retry_pt2 = _detect_retry_button(page)
        if retry_pt2 is not None and alarm_used < alarm_limit:
            print(f"[alarm] 结果页检测到「重新挑战」{retry_pt2} → 点击重试")
            adb.tap(*retry_pt2, settle=0.35)
            deadline_end += 20.0
            continue
        if scenario.is_post_race_stage(page):
            print(f"[ok] 已到剧本舞台页（{scenario.display_name}）")
            return 0
        if screen.at_home(page):
            print(f"[ok] 已回主界面（剩餘 {stats.remaining_turns(page)}）")
            return 0
        if (skip_pt2 := screen.find_race_skip_button(page)) is not None:
            print(f"    结果页发现跳过按钮 {skip_pt2} → 点它跳过")
            adb.tap(*skip_pt2, settle=0.30)
            same_green_e = 0
            continue
        point = green(page)
        if point is not None and point[0] >= 200 and point[1] >= 780:
            if last_green_e is not None and abs(point[0] - last_green_e[0]) <= 35 and abs(point[1] - last_green_e[1]) <= 35:
                same_green_e += 1
            else:
                last_green_e = point
                same_green_e = 1
            if same_green_e >= 4:
                print(f"    结果页同绿块 {point} 连点无推进 → 改点空白区 {TAP_ANYWHERE}")
                adb.tap(*TAP_ANYWHERE, settle=0.28)
                same_green_e = 0
            else:
                print(f"    结果页第 {step_e} 次：点绿色按钮 {point}")
                adb.tap(*point, settle=0.30)
            continue
        adb.tap(*TAP_ANYWHERE, settle=0.28)
    print("[stop] 18 秒内未离开结果页，停手")
    return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="真的点（否则只打印计划）")
    ap.add_argument("--pick", action="store_true",
                    help="按赛程表+资质挑一场（跳过 OP、场地/距离都要≥C）；挑不到就返回 2")
    ap.add_argument("--scenario", type=str, default=DEFAULT_SCENARIO, help="剧本名（默认 uaf）")
    args = ap.parse_args(argv)
    return run_race(Adb(AdbConfig()), pick=bool(args.pick), go=bool(args.go), scenario_name=args.scenario)


if __name__ == "__main__":
    raise SystemExit(main())
