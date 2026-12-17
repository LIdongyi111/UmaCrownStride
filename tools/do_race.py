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

from app.core import aptitude, events, hidden_events, ocr, racing, racelist, races, stats, uaf, vision
from app.core.adb import Adb, AdbConfig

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
# 比赛结果页（「第1」那种）是「TAP」页，没有按钮，点屏幕任意处继续
TAP_ANYWHERE = (360, 900)
SETTLE = 2.0
# 底栏「SKIP ▶▶」(≈255,1249) / 「縮短版」(≈415,1249) 也是绿色按钮，**不能当「繼續」点**。
# ⚠️ 2026-12-13 实测不能只用 y 判断：赛后奖励页的「繼續」在 **(512,1227)** —— 也在 y>1200，
# 一刀切 y<1200 会把**真正的「繼續」**漏掉，于是结果页死活走不出去（大阪盃那次就卡在这里）。
# 正确判据：**左下角那对**（y≥1200 且 x≤480）才是 SKIP/縮短版。
GREEN_MAX_Y = 1238          # 底栏 SKIP ▶▶ / 縮短版 的中心在 y≈1249；真「繼續」最低到 y≈1204~1227
GREEN_BOTTOM_BAR_X = 480


def is_race_recommend(page: Path) -> bool:
    """是不是首次进入赛事列表时的「競賽推薦功能」提示（不是赛事列表本身）。"""
    try:
        lines = [ln.text for ln in ocr.ocr_region(page, (0, 0, 720, 140), 2)]
    except Exception:  # noqa: BLE001
        return False
    text = "".join(lines).replace(" ", "")
    return ("競賽推薦" in text or "竞赛推荐" in text
            or "堅持自我" in text or "坚持自我" in text)


def shot(adb: Adb, name: str) -> Path:
    path = IMG / name
    adb.screenshot(path)
    return path


def green(path: Path) -> tuple[int, int] | None:
    """绿色按钮中心；**左下角那对 SKIP ▶▶ / 縮短版不算**（其余位置的「繼續/OK」都算）。

    ⚠️ 别用「y<1200」一刀切：赛后奖励页的「繼續」在 (512,1227)，那样会被漏掉（2026-12-13 踩到）。
    """
    point = uaf.find_green_button(path)
    if point is None:
        return None
    if point[1] >= GREEN_MAX_Y and point[0] <= GREEN_BOTTOM_BAR_X:
        return None
    return point


def wait_green(adb: Adb, name: str, tries: int = 6, gap: float = 1.5) -> tuple[Path, tuple[int, int] | None]:
    """轮询等一个绿色按钮出现。"""
    path = IMG / name
    for _ in range(tries):
        adb.screenshot(path)
        point = green(path)
        if point is not None:
            return path, point
        time.sleep(gap)
    return path, None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="真的点（否则只打印计划）")
    ap.add_argument("--pick", action="store_true",
                    help="按赛程表+资质挑一场（跳过 OP、场地/距离都要≥C）；挑不到就返回 2")
    args = ap.parse_args(argv)

    adb = Adb(AdbConfig())
    # 比赛日的「競賽」按钮有呼吸光效：抓早一帧时 home_race_btn 只匹配到 0.73（<0.85）→ 误判「不在主界面」。
    # 所以重试几帧再判（2026-12-14 回合 41 踩到）。
    home = shot(adb, "race_1_home.png")
    for _ in range(4):
        if uaf.at_home(home):
            break
        time.sleep(1.2)
        home = shot(adb, "race_1_home.png")
    before = stats.remaining_turns(home)
    if not uaf.at_home(home):
        print(f"[stop] 现在不在主界面（home={uaf.at_home(home)}），不点")
        return 1
    print(f"[1] 主界面：剩餘 {before} · U.A.F. {stats.uaf_remaining(home)}")
    if not args.go:
        print("    （--go 才真的点：競賽 → 參賽 → 參賽 → 前往競賽 → OK → 結果）")
        return 0

    # 2) 進競賽一覽（按主界面形态选按钮位置）
    btn_home = RACE_BTN if uaf.race_day(home) else RACE_BTN_NORMAL
    print(f"[2] 点「競賽」{btn_home}（race_day={uaf.race_day(home)}）")
    adb.tap(*btn_home, settle=SETTLE)
    page, btn = wait_green(adb, "race_2_list.png")
    print(f"[2] 競賽一覽：绿按钮 {btn}")
    if btn is not None and is_race_recommend(page):
        print("[race] 首次「競賽推薦功能」提示 → 选「堅持自我的孤傲賽程」、"
              "勾「不再顯示此視窗」、点「決定」")
        adb.tap(360, 850, settle=1.2)     # 第三项：不使用竞赛推荐功能
        adb.tap(250, 1025, settle=1.0)    # 不再显示此视窗
        adb.tap(*btn, settle=SETTLE)      # 绿色的「決定」
        page, btn = wait_green(adb, "race_2_list.png")
        print(f"[2] 推荐提示处理后：绿按钮 {btn}")
    if btn is None:
        print("[stop] 没认出「參賽」按钮（可能不在赛事列表页）")
        return 1

    # 2.5) --pick：先按「赛程表 + 资质」挑一张卡（用户规则：除了 OP 都跑、场地/距离都要 ≥C）
    if args.pick:
        import json

        from app.core import races as _races

        info = racelist.read(page)
        print(f"[pick] 读到 {len(info['cards'])} 张卡：")
        for c in info["cards"]:
            print(f"    {c['grade']:2s} {c['distance_m']}m {c['surface']} "
                  f"(色相 {c['hue']}, 草地分 {c['surface_score']})")
        d = _races.parse_date(date_text(page))
        st = json.loads((ROOT / "runtime" / "state.json").read_text(encoding="utf-8"))
        apt = st.get("aptitude") or None
        cands = _races.for_date(**d) if d else []
        ok_races = _races.pick(cands, apt)
        print(f"[pick] 日期 {d} · 赛程表 {len(cands)} 场 · 资质合格 {len(ok_races)} 场：")
        for r in ok_races:
            print(f"    {_races.label(r)}")
        # 已经在跑比赛的回合里，隐藏事件比赛优先（用户 2026-12-15）。
        # 注意：只改「挑哪张卡」，不改「什么时候跑」。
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
        card = racelist.pick(info["cards"], elig, preferred_distances=preferred_distances or None)
        if card is None:
            print("[pick] 没有符合规则的场次（跳过 OP / 资质<C）→ 退出比赛列表，这回合去训练")
            adb.tap(85, 1225, settle=2.0)
            return 2
        print(f"[pick] 选这张：{card['grade']} {card['distance_m']}m {card['surface']} → 点 {card['tap']}")
        adb.tap(*card["tap"], settle=1.6)
        page = shot(adb, "race_2b_selected.png")

    # 3) 參賽
    adb.tap(*btn, settle=SETTLE)
    page, btn2 = wait_green(adb, "race_3_confirm.png")
    print(f"[3] 確認參賽：绿按钮 {btn2}")
    if btn2 is None:
        print("[stop] 没认出确认弹窗的「參賽」")
        return 1

    # 4) 賽前詳情：**能点「觀看結果」就直接点它**（跳过 45 秒演出），锁着才点「前往競賽」
    #    判据抄 MaaUma `racing/classifier_entry.py` 的左右按钮 ROI/颜色，见 app/core/racing.py
    adb.tap(*btn2, settle=SETTLE + 1.0)
    detail = IMG / "race_4_preview.png"
    acts: dict = {}
    for _ in range(8):
        adb.screenshot(detail)
        acts = racing.preview_actions(detail)
        if acts.get("ok"):
            break
        time.sleep(1.0)
    if not acts.get("ok"):
        if args.pick:
            # **自由出赛没有「賽前詳情」预览页**（实测 2026-12-14：确认参赛后直接进比赛）。
            # 那就当作已经开跑，交给下面的「等比赛结束」循环。
            print(f"[4] 没认出賽前詳情（{acts.get('reason')}）→ 判为自由出赛，直接等比赛跑完")
            raced_live = True
            page, btn3 = wait_green(adb, "race_5_play_confirm.png", tries=3)
            if btn3 is not None:
                print(f"    播放確認：点 {btn3}")
                adb.tap(*btn3, settle=SETTLE)
        else:
            print(f"[stop] 没认出賽前詳情的两个按钮（{acts.get('reason')}），不瞎点")
            return 1
    if acts.get("ok") and not acts["locked"]:
        print(f"[4] 賽前詳情：觀看結果可点 → 点它跳过演出 {acts['view_result']}"
              f"（{acts['detail']}）")
        adb.tap(*acts["view_result"], settle=3.0)
        raced_live = False
    elif acts.get("ok"):
        print(f"[4] 賽前詳情：觀看結果锁着（灰）→ 点「前往競賽」{acts['go_to_race']}")
        adb.tap(*acts["go_to_race"], settle=3.0)
        page, btn3 = wait_green(adb, "race_5_play_confirm.png", tries=4)
        if btn3 is not None:
            print(f"    播放確認：点 {btn3}")
            adb.tap(*btn3, settle=SETTLE)
        raced_live = True

    # 5) 等比赛结束。三个判据任一成立：
    #    ① 剩餘 N 少一格（最硬，但**比赛日主界面的剩餘卡是空的** → 读到 None，不能只靠它）
    #    ② 又回到了主界面（要先看见离开过，否则「競賽没点进去」会被当成「已经跑完」）
    #    ③ 弹出了 U.A.F. 大会舞台页（「回合结束后举办 U.A.F.」时，比赛完直接进大会）
    left_home = False
    ok = False
    tries = 30 if raced_live else 14
    for i in range(tries):
        time.sleep(3.0)
        page = shot(adb, "race_6_running.png")
        if uaf.career_end_confirm(page):
            print("[ok] 已到「培育結束確認」页（整局比赛结束，停手保留技能Pt）")
            return 0
        if not (uaf.at_home(page) or uaf.training_screen_evidence(page)["is_training"]):
            left_home = True
        # **赛后事件**（「競賽獲勝！」两选一）：它没有绿色按钮、也不是主界面 →
        # 老的「TAP 版结果页」判断会一直点屏幕直到超时（2026-12-14 实测）。先认事件、点第一个选项。
        ev = events.parse_event(page)
        if ev.get("is_event") and ev.get("options"):
            x, y = ev["options"][0]["center"]
            print(f"    …赛后事件「{ev.get('title')}」→ 选第一个 @({x},{y})")
            adb.tap(x, y, settle=2.2)
            continue
        # 「可商量！」弹窗会盖在主界面上：它没有绿色按钮、at_home 也只有 0.84 → 老逻辑会一直点 TAP
        # 直到超时（2026-12-14 出道战实测）。这里显式认它、点關閉。
        if uaf.consultable_popup(page):
            print("    …可商量弹窗 → 点關閉(360,835)")
            adb.tap(360, 835, settle=2.0)
            continue
        rem = stats.remaining_turns(page)
        if before is not None and rem is not None and rem < before:
            print(f"[ok] 比赛结束：剩餘 {before} → {rem}")
            ok = True
            break
        if uaf.festival_stage(page):
            print("[ok] 比赛结束（接着就办大会）→ 已到 U.A.F. 舞台页")
            ok = True
            break
        if left_home and uaf.at_home(page):
            print("[ok] 比赛结束，已回主界面")
            ok = True
            break
        # ⚠️ **只接受 y < 1200 的绿按钮**：底栏那排「SKIP ▶▶ / 縮短版」也是绿色的
        # （y≈1249），会认成「繼續」点开「事件縮短設定」弹窗（2026-12-13 实测踩到）。
        point = green(page)
        if point is not None:   # green() 已经滤掉左下角 SKIP/縮短版，别再按 y 一刀切
            print(f"    …结果页/播放中，点一下绿色按钮 {point}")
            adb.tap(*point, settle=2.0)
        elif (skip_pt := uaf.find_race_skip_button(page)) is not None:
            print(f"    …演出中发现右下角双箭头跳过 {skip_pt} → 点它跳过")
            adb.tap(*skip_pt, settle=2.0)
        elif left_home and i >= 2:
            # ⚠️ 2026-12-13 实测：比赛结果页（「第1」那种）**没有绿色按钮**，是「TAP」——
            # 点屏幕任意处才继续。原来这里只等绿按钮 → 一直等到超时。
            print("    …结果页（TAP 版），点一下屏幕继续")
            adb.tap(*TAP_ANYWHERE, settle=2.0)
        else:
            print(f"    …第 {i + 1} 次等待：class={vision.classify(vision.load(page))} 剩餘={rem}")
    if not ok:
        print("[stop] 等到超时还没结束，停手（可能卡在播放确认/结果页）")
        return 1

    # 6) 结果页收到主界面（大會舞台页也算收尾成功——主循环那边会接着走 do_uaf）
    for i in range(8):
        page = shot(adb, "race_7_after.png")
        if uaf.career_end_confirm(page):
            print("[ok] 已到「培育結束確認」页（整局比赛结束，停手保留技能Pt）")
            return 0
        if uaf.consultable_popup(page):
            print("    可商量弹窗 → 点關閉")
            adb.tap(360, 835, settle=2.0)
            continue
        ev2 = events.parse_event(page)
        if ev2.get("is_event") and ev2.get("options"):
            x, y = ev2["options"][0]["center"]
            print(f"    赛后事件「{ev2.get('title')}」→ 选第一个")
            adb.tap(x, y, settle=2.2)
            continue
        if uaf.festival_stage(page):
            print("[ok] 已到 U.A.F. 舞台页（大会由 do_uaf 接手）")
            return 0
        if uaf.at_home(page):
            print(f"[ok] 已回主界面（剩餘 {stats.remaining_turns(page)}）")
            return 0
        point = green(page)
        if point is not None:   # green() 已经滤掉左下角 SKIP/縮短版，别再按 y 一刀切
            print(f"    结果页第 {i + 1} 次：点绿色按钮 {point}")
            adb.tap(*point, settle=2.2)
            continue
        # 同样：TAP 页（比赛结果 / 目標達成页偶尔也走这个分支）→ 点屏幕
        print(f"    结果页第 {i + 1} 次：没有绿按钮 → 点屏幕继续")
        adb.tap(*TAP_ANYWHERE, settle=2.2)
    print("[stop] 点了 8 次还在结果页，停手")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
