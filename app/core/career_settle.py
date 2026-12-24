"""终局自动结算并回到游戏大厅的状态机（台服繁中 + 国服简中通用）。

借鉴 MaaUma-Base 0.4.25 (GNU GPL v3) 的 `advance/handlers/settlement.py` 与 `settlement_rewards.py`：
1. 预留扩展点 `before_finish_hook(adb, shot)`：未来可在此先点进技能页采集数据/自动学技能再回到结算页。
2. 严守安全边界：
   - 遇到商城/购买/充值/重新抽取因子（消耗 TP 或萝卜）字样绝不误点左侧重抽按钮；
   - 因子抽取结果页只点右侧绿色「確定/決定」；
   - 赛后竞技场/团队编成/报名提示弹窗一律点「關閉/取消/返回」拒绝进入；
   - 识别到游戏大厅 (`lobby_home`) 即宣告闭环完成，供多局连跑接管开下一局。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np
from PIL import Image

from app.core import locale_rules as lr
from app.core import ocr, screen, vision

TPL_DIR = Path(r"F:\UmaAuto\data\templates")
LOBBY_CAREER_TPL = TPL_DIR / "lobby_career_btn.png"


def _ocr_lines(shot: str | Path, box: tuple[int, int, int, int], scale: int = 2) -> list[Any]:
    try:
        return ocr.ocr_region(shot, box, scale=scale)
    except Exception:  # noqa: BLE001
        return []


def _lobby_score(shot: str | Path) -> float:
    try:
        return vision.match_score(vision.load(shot), "lobby_career_btn", roi=(440, 1040, 640, 1160))
    except Exception:  # noqa: BLE001
        if not LOBBY_CAREER_TPL.exists():
            return 0.0
        img = vision.load(shot).bgr[1040:1160, 440:640]
        tpl = vision.load(LOBBY_CAREER_TPL).bgr
        if img.shape[0] < tpl.shape[0] or img.shape[1] < tpl.shape[1]:
            return 0.0
        return float(cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED).max())


def _find_button_by_labels(
    lines: list[Any],
    labels: tuple[str, ...],
    *,
    min_y: int = 500,
    max_y: int = 1260,
    min_x: int = 0,
) -> tuple[int, int] | None:
    for ln in lines:
        if not (min_y <= ln.cy <= max_y and ln.cx >= min_x):
            continue
        txt = lr.compact(ln.text).strip("！!。.")
        if txt in labels or (any(lbl in txt for lbl in labels) and len(txt) <= 8):
            return (int(ln.cx), int(ln.cy))
    return None


def _right_green_button(shot: str | Path, min_y: int = 700, max_y: int = 1245) -> tuple[int, int] | None:
    """只在画面右半侧（x >= 360）寻找亮绿色确认按钮，避开左侧取消/技能/重抽因子按钮。"""
    from app.core import frame_store
    rgb = frame_store.read_rgb(shot)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    mask = (
        (hsv[:, :, 0] >= 35)
        & (hsv[:, :, 0] <= 90)
        & (hsv[:, :, 1] >= 105)
        & (hsv[:, :, 2] >= 110)
    ).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, _, st, cent = cv2.connectedComponentsWithStats(mask, 8)
    best = None
    for i in range(1, n):
        w, h, area = int(st[i][2]), int(st[i][3]), int(st[i][4])
        cx, cy = int(cent[i][0]), int(cent[i][1])
        if not (w >= 110 and h >= 38 and area >= 3500 and min_y <= cy <= max_y and cx >= 360):
            continue
        if best is None or area > best[0]:
            best = (area, cx, cy)
    return (best[1], best[2]) if best is not None else None


def classify_settle_page(shot: str | Path) -> dict[str, Any]:
    """对终局结算链路的当前截图做页面分类与动作规划。"""
    # 1. 已回到大厅
    lscore = _lobby_score(shot)
    if lscore >= 0.78:
        return {"page": "lobby_home", "action": "done", "tap": None, "lobby_score": round(lscore, 3)}

    lines = _ocr_lines(shot, (20, 60, 700, 1250), scale=2)
    full_text = lr.compact("".join(ln.text for ln in lines))

    # 2. 安全红线：商城/充值拦截
    if lr.contains_any(full_text, lr.FORBIDDEN_SHOP_WORDS):
        return {"page": "forbidden_shop", "action": "stop", "tap": None, "reason": "结算期间出现商城/充值字样，立即停手"}

    # 2.5 最终「培育結束 / 辛苦了！」结算完成弹窗 → 点左侧「前往主頁面 / 前往主页」（绝不误点右侧绿色「再次培育」）
    if lr.contains_any(full_text, lr.CAREER_FINISH_DONE_WORDS):
        hbtn = _find_button_by_labels(lines, lr.GO_HOME_LABELS, min_y=760, max_y=1120)
        if hbtn is None:
            hbtn = (200, 920)
        return {
            "page": "career_finish_go_home",
            "action": "tap",
            "tap": hbtn,
            "reason": f"终局结算完成弹窗 → 点击「前往主页面」{hbtn}",
        }

    # 2.6 防越界保护：若已落在开局选剧本/选马/选配卡/一并编组页，直接退回大厅而不往前乱点
    if lr.contains_any(full_text, ("一併編組支援", "一供編組支援", "一并编组支援", "編組中的支援卡片", "编成中的协助卡")):
        cbtn = _find_button_by_labels(lines, lr.TP_CLOSE_LABELS, min_y=1050, max_y=1255) or (180, 1184)
        return {
            "page": "settle_exit_batch_deck",
            "action": "tap",
            "tap": cbtn,
            "reason": f"结算越界到批量编组页 → 点取消 {cbtn}",
        }
    if (
        lr.contains_any(full_text, lr.SCENARIO_SELECT_TITLES)
        or lr.contains_any(full_text, lr.UMA_SELECT_TITLES)
        or lr.contains_any(full_text, lr.LEGACY_SELECT_TITLES)
        or lr.contains_any(full_text, lr.DECK_SELECT_TITLES)
    ):
        return {
            "page": "settle_back_to_lobby",
            "action": "tap",
            "tap": (360, 1230),
            "reason": "已离开结算页进入开局选单 → 点底部「主頁」回大厅 (360, 1230)",
        }

    # 0. 防护：若终局点技能钩子未成功退出技能页（顶部出现明确技能页标题且非因子页），安全点左下返回退出
    top_skill_txt = lr.compact("".join(ln.text for ln in lines if ln.cy <= 160))
    if (
        lr.contains_any(top_skill_txt, ("技能获取", "技能獲取", "獲得技能", "获得技能", "現有技能", "现有技能", "技能學習", "技能学习"))
        and not lr.contains_any(full_text, lr.FACTOR_REWARD_WORDS)
        and not lr.contains_any(full_text, lr.FACTOR_REROLL_WORDS)
    ):
        return {
            "page": "settle_exit_skill_page",
            "action": "tap",
            "tap": (85, 1225),
            "reason": "终局结算检测到仍在技能页 → 点左下「返回」(85, 1225) 退出",
        }

    # 3. 培育结束确认页 / 二次确认弹窗
    if screen.career_end_confirm(shot):
        # 主页右下角是粉色「培育結束！/ 养成结束！」按钮 (512, 1055)，绝不能把底下绿色草坪背景误认成按钮！
        return {
            "page": "career_end_confirm",
            "action": "tap",
            "tap": (512, 1055),
            "reason": "培育结束确认主页 → 点击右下粉色「培育结束！」(512, 1055)",
        }
    if lr.contains_any(full_text, lr.CAREER_END_CONFIRM_WORDS):
        # 二次确认弹窗（「確定要結束培育嗎？」）：优先找右侧绿色确认或右侧粉色「結束/结束」(x >= 360，避开左侧「指定因子後結束」)
        rbtn = _right_green_button(shot, min_y=720, max_y=1040)
        if rbtn is None:
            rbtn = _find_button_by_labels(
                lines,
                lr.CAREER_END_ACTION_WORDS + lr.TP_CONFIRM_LABELS,
                min_y=700,
                max_y=1040,
                min_x=360,
            )
        return {
            "page": "career_end_modal",
            "action": "tap" if rbtn else "wait",
            "tap": rbtn,
            "reason": f"培育结束二次确认弹窗 → 点击右侧确认 {rbtn}",
        }

    # 4. 因子抽取/确认页（严禁点左侧重抽，只点右侧绿色「確定/決定」）
    if lr.contains_any(full_text, lr.FACTOR_REWARD_WORDS) or lr.contains_any(full_text, lr.FACTOR_REROLL_WORDS):
        rbtn = _right_green_button(shot, min_y=740, max_y=1245)
        if rbtn is None:
            rbtn = _find_button_by_labels(lines, lr.TP_CONFIRM_LABELS + lr.CONTINUE_LABELS, min_y=740)
        return {
            "page": "factor_confirm",
            "action": "tap" if rbtn else "wait",
            "tap": rbtn,
            "reason": "因子结算/确认页 → 仅点右侧绿色确认（不重抽）",
        }

    # 5. 赛后团队编成 / 竞技场报名提示 / 通行证 / 公告弹窗 → 一律关闭/取消
    if lr.contains_any(full_text, ("報名參加比賽", "报名参加比赛", "團隊編組", "团队编成", "編入隊伍", "编入队伍")) or lr.contains_any(full_text, lr.DISMISSIBLE_LOBBY_POPUP_WORDS):
        cbtn = _find_button_by_labels(lines, lr.TP_CLOSE_LABELS + ("前往主頁", "前往主页"), min_y=600, max_y=1250)
        if cbtn is None:
            cbtn = (360, 1080)
        return {
            "page": "post_career_dismiss",
            "action": "tap",
            "tap": cbtn,
            "reason": "终局提示/编成弹窗 → 点关闭/取消回大厅",
        }

    # 6. 常规评分/称号/活动积分/完成培育结果页：找右下角跳过、绿色「繼續/確定/下一頁」或「關閉」
    skip_pt = screen.find_race_skip_button(shot)
    if skip_pt is not None:
        return {"page": "settle_skip", "action": "tap", "tap": skip_pt, "reason": "点右下角快进跳过结算演出"}

    gb = screen.find_green_button(shot)
    if gb is not None and 720 <= gb[1] <= 1238:
        return {"page": "settle_green_next", "action": "tap", "tap": gb, "reason": f"结算页点绿色继续/确定按钮 {gb}"}

    close_pt = _find_button_by_labels(lines, lr.TP_CLOSE_LABELS + lr.CONTINUE_LABELS + lr.NEXT_BTN_LABELS, min_y=760, max_y=1250)
    if close_pt is not None:
        return {"page": "settle_text_btn", "action": "tap", "tap": close_pt, "reason": f"结算页点文字按钮 {close_pt}"}

    # 7. 纯展示/演出过渡页（评价揭晓、粉丝结算 TAP 继续等）
    if lr.contains_any(full_text, lr.POST_CAREER_CLOSE_PROMPTS) or "TAP" in full_text.upper() or not full_text:
        return {"page": "settle_tap_continue", "action": "tap", "tap": (360, 900), "reason": "结算演出/TAP 继续页"}

    return {"page": "unknown", "action": "wait", "tap": None, "text": full_text[:80]}


def run_settle_to_lobby(
    adb,
    *,
    max_steps: int = 80,
    shot_dir: Path | None = None,
    before_finish_hook: Callable[[Any, Path], None] | None = None,
) -> dict[str, Any]:
    """从「培育結束確認」自动点完终局结算，直到回到游戏大厅 (`lobby_home`)。"""
    save_dir = shot_dir or Path(r"F:\UmaAuto\runtime\img")
    save_dir.mkdir(parents=True, exist_ok=True)

    hook_ran = False
    unknown_streak = 0

    for step in range(1, max_steps + 1):
        shot = save_dir / f"settle_{step:02d}.png"
        adb.screenshot(shot)
        info = classify_settle_page(shot)
        page = info["page"]
        print(f"[settle {step:02d}] page={page} action={info['action']} {info.get('reason', '')}")

        if page == "lobby_home":
            print("[settle] 已回到游戏大厅，终局自动结算完成！")
            return {"ok": True, "reached_lobby": True, "steps": step}

        if info["action"] == "stop":
            return {"ok": False, "reached_lobby": False, "reason": info.get("reason") or "结算触发安全停手"}

        # 预留的终局技能采集/学习扩展钩子：首次见到培育结束确认页时调用一次
        if page == "career_end_confirm" and not hook_ran and before_finish_hook is not None:
            hook_ran = True
            try:
                before_finish_hook(adb, shot)
            except Exception as exc:  # noqa: BLE001
                print(f"[warn] before_finish_hook 执行异常（继续结算）：{exc}")
            continue

        if info["action"] == "tap" and info.get("tap"):
            unknown_streak = 0
            tx, ty = info["tap"]
            adb.tap(int(tx), int(ty), settle=0.45)
        else:
            unknown_streak += 1
            if unknown_streak >= 14:
                if unknown_streak >= 22:
                    return {
                        "ok": False,
                        "reached_lobby": False,
                        "reason": f"终局结算连续 {unknown_streak} 帧未识别页面，安全停手：{info.get('text', '')}",
                    }
                adb.tap(360, 900, settle=0.45)
            else:
                time.sleep(0.35)

    return {"ok": False, "reached_lobby": False, "reason": f"终局结算超过最大步数 {max_steps} 仍未回到大厅"}
