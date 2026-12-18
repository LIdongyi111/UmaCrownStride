"""从游戏大厅自动开局（U.A.F. 剧本）并进入育成主界面的状态机。

页面识别基于台服 720×1280 实测锚点，并借鉴 MaaUma-Base (GNU GPL v3) 的
`career_start_perception.py` / `career_setup_perception.py` / `cut_tp_refill.py` 思路：
  - 大厅 (lobby_home) → 点右下角绿色「培育」(537, 1103)
  - 剧本选择 (scenario_select) → 确认选中 U.A.F.（否則点右侧箭头切换）→ 点「繼續」(360, 1083)
  - 马娘选择 (uma_select) → 沿用当前默认选中马娘 → 点「繼續」(360, 1083)
  - 种马选择 (legacy_select) → 沿用当前默认种马 → 点「繼續」(360, 1083)；若置灰则停手
  - 支援卡编成 (deck_select) → 切到目标卡组（默认 牌組1）；好友槽空则点 (560, 670) 选第 1 位；
    否则点「開始培育！」(360, 1083)
  - 開始培育確認弹窗 (start_confirm) → 点绿色「開始培育！」确认按钮
  - TP 恢复弹窗 (tp_popup) → **仅允许使用 TP 恢复道具（精力/能量飲料30），严禁点击宝石/蘿蔔**；
    无道具或未确认道具行立即安全停手
  - 开场动画/确认页 (opening_scene) → 点右下跳过/继续直到 `uaf.at_home()` 成立
"""

from __future__ import annotations

import re
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from app.core import ocr, screen, vision

TPL_DIR = Path(r"F:\UmaAuto\data\templates")
LOBBY_CAREER_TPL = TPL_DIR / "lobby_career_btn.png"
UAF_BANNER_TPL = TPL_DIR / "scenario_uaf_banner.png"

# 720x1280 实测关键坐标
LOBBY_CAREER_BTN = (537, 1103)
CONTINUE_BTN = (360, 1083)
SCENARIO_NEXT_ARROW = (675, 580)
DECK_NEXT_ARROW = (530, 230)
FRIEND_SLOT_POS = (560, 670)
FRIEND_FIRST_ROW = (360, 420)
OPENING_SKIP_POS = (652, 1200)

_RE_DECK_NUM = re.compile(r"牌[組组]\s*(\d+)")
_RE_TP_DRINK = re.compile(r"(?:精力|能量|體力|体力)[飲饮]料|TP[回恢]復[藥药]|30")
_FORBIDDEN_TP_WORDS = ("寶石", "宝石", "蘿蔔", "萝卜", "購買", "购买", "付費", "付费")


def _green_ratio(shot: str | Path, box: tuple[int, int, int, int]) -> float:
    rgb = np.asarray(Image.open(shot).convert("RGB"))
    x0, y0, x1, y1 = box
    crop = rgb[y0:y1, x0:x1]
    if crop.size == 0:
        return 0.0
    hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    return float(((h >= 32) & (h <= 65) & (s >= 110) & (v >= 140)).mean())


def _tpl_score(shot: str | Path, tpl_path: Path, roi: tuple[int, int, int, int] | None = None) -> float:
    if not tpl_path.exists():
        return 0.0
    img = vision.load(shot).bgr
    tpl = vision.load(tpl_path).bgr
    if roi is not None:
        x0, y0, x1, y1 = roi
        img = img[y0:y1, x0:x1]
    if img.shape[0] < tpl.shape[0] or img.shape[1] < tpl.shape[1]:
        return 0.0
    res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
    return float(res.max())


def _ocr_text(shot: str | Path, box: tuple[int, int, int, int], scale: int = 2) -> str:
    try:
        return " ".join(ln.text for ln in ocr.ocr_region(shot, box, scale=scale))
    except Exception:  # noqa: BLE001
        return ""


def _detect_tp_popup(shot: str | Path) -> dict | None:
    """识别 TP 不足/回復弹窗；仅定位 TP 恢复道具行，绝不触碰宝石。"""
    title_txt = _ocr_text(shot, (40, 200, 680, 420), scale=2)
    if not any(k in title_txt for k in ("回復TP", "恢復TP", "恢复TP", "回復訓練值", "TP不足")):
        return None
    # 扫描弹窗中部列表行，找明确含体力药/精力饮料关键词且不含宝石词的行
    lines = ocr.ocr_region(shot, (40, 420, 680, 960), scale=2)
    drink_y: int | None = None
    for ln in lines:
        if any(bad in ln.text for bad in _FORBIDDEN_TP_WORDS):
            continue
        if _RE_TP_DRINK.search(ln.text):
            drink_y = ln.cy
            break
    # 在道具行右侧寻找亮绿色「使用」按钮
    use_btn: tuple[int, int] | None = None
    if drink_y is not None:
        y0, y1 = max(420, drink_y - 45), min(960, drink_y + 45)
        if _green_ratio(shot, (470, y0, 660, y1)) >= 0.25:
            use_btn = (565, (y0 + y1) // 2)
    # 若已经是二次确认弹窗（「使用」确定），找下半屏绿按钮（排除含宝石字样）
    confirm_btn: tuple[int, int] | None = None
    full_txt = _ocr_text(shot, (40, 350, 680, 960), scale=2)
    if use_btn is None and not any(bad in full_txt for bad in _FORBIDDEN_TP_WORDS):
        if any(k in full_txt for k in ("精力", "能量", "恢復", "回復")) and _green_ratio(shot, (380, 760, 650, 960)) >= 0.25:
            gb = screen.find_green_button(shot)
            if gb and 760 <= gb[1] <= 980 and gb[0] >= 380:
                confirm_btn = gb
    return {
        "page": "tp_popup",
        "drink_y": drink_y,
        "use_btn": use_btn,
        "confirm_btn": confirm_btn,
        "has_item": (use_btn is not None) or (confirm_btn is not None),
    }


def classify_start_page(shot: str | Path, scenario=None) -> dict:
    """对当前截图做开局链路页面分类（剧本判定通过 `scenario` 插件解耦）。"""
    if scenario is None:
        from app.scenarios import get_scenario

        scenario = get_scenario()

    if screen.at_home(shot):
        return {"page": "career_home"}

    # 1. 优先识别 TP 恢复弹窗（防止遮挡背景被误判成卡组页）
    tp = _detect_tp_popup(shot)
    if tp is not None:
        return tp

    # 2. 顶部标题区 OCR（y=120..260）
    top_txt = _ocr_text(shot, (0, 120, 720, 265), scale=2)
    bot_txt = _ocr_text(shot, (0, 940, 720, 1140), scale=2)
    continue_green = _green_ratio(shot, (220, 1045, 500, 1118)) >= 0.30

    if "選擇劇本" in top_txt or "选择剧本" in top_txt:
        matched, extra = scenario.match_scenario_select(shot, bot_txt)
        res = {
            "page": "scenario_select",
            "matched": matched,
            "scenario": scenario.name,
            "can_continue": continue_green,
        }
        res.update(extra)
        return res

    if "選擇培育" in top_txt or "选择培育" in top_txt:
        return {"page": "uma_select", "can_continue": continue_green}

    if "選擇繼承" in top_txt or "选择继承" in top_txt:
        return {"page": "legacy_select", "can_continue": continue_green}

    if "編組支援" in top_txt or "编组支援" in top_txt:
        m = _RE_DECK_NUM.search(top_txt)
        deck_num = int(m.group(1)) if m else None
        # 好友槽若为空，開始培育按钮会变灰（green_ratio < 0.30）
        return {
            "page": "deck_select",
            "deck_num": deck_num,
            "can_start": continue_green,
            "friend_empty": not continue_green,
        }

    if "選擇好友" in top_txt or "选择好友" in top_txt or "租借" in top_txt:
        return {"page": "friend_picker"}

    # 3. 開始培育確認弹窗（有「開始培育」或「消費TP」字样 + 绿按钮）
    modal_txt = _ocr_text(shot, (60, 260, 660, 980), scale=2)
    if any(k in modal_txt for k in ("開始培育", "开始培育", "培育開始確認", "消費TP", "消耗TP")):
        if not any(bad in modal_txt for bad in _FORBIDDEN_TP_WORDS):
            gb = screen.find_green_button(shot)
            if gb and 760 <= gb[1] <= 1160:
                return {"page": "start_confirm", "confirm_btn": gb}

    # 4. 大厅主界面（右下角绿色「培育」模板 + 底部导航）
    lobby_score = _tpl_score(shot, LOBBY_CAREER_TPL, (440, 1040, 640, 1160))
    if lobby_score >= 0.78:
        return {"page": "lobby_home", "lobby_score": round(lobby_score, 3)}

    # 5. 开场动画/跳过/确认页/开场剧情对话/剧本开局特有弹窗
    popup_tap = scenario.opening_popup_tap(shot)
    if popup_tap is not None:
        return {"page": "opening_scene", "tap": popup_tap}
    skip = screen.find_race_skip_button(shot)
    if skip is not None:
        return {"page": "opening_scene", "tap": skip}
    gb = screen.find_green_button(shot)
    if gb is not None and 760 <= gb[1] < 1200:
        return {"page": "opening_scene", "tap": gb}
    if any(k in bot_txt for k in ("繼承完畢", "靈感Lv", "測試大會", "收穫", "開始")) or ("舉辦剩餘" in top_txt):
        return {"page": "opening_scene", "tap": (360, 900)}

    return {"page": "unknown", "top": top_txt[:60], "bot": bot_txt[:60]}


def run_start_career(
    adb,
    *,
    deck_index: int = 1,
    dry: bool = False,
    max_steps: int = 35,
    shot_dir: Path | None = None,
    scenario=None,
) -> dict:
    """从大厅自动进入目标剧本培育，直到到达育成主界面 (`screen.at_home == True`)。"""
    explicit_scenario = scenario is not None
    if scenario is None:
        from app.scenarios import get_scenario

        scenario = get_scenario()

    save_dir = shot_dir or Path(r"F:\UmaAuto\runtime\img")
    save_dir.mkdir(parents=True, exist_ok=True)

    last_page: str | None = None
    same_count = 0
    unknown_count = 0

    for step in range(1, max_steps + 1):
        shot = save_dir / f"career_start_{step:02d}.png"
        adb.screenshot(shot)
        info = classify_start_page(shot, scenario=scenario) if explicit_scenario else classify_start_page(shot)
        page = info["page"]
        print(f"[start {step:02d}] page={page} info={info}")

        if page == "career_home":
            print("[start] 已进入育成主界面")
            return {"ok": True, "steps": step}

        if dry:
            return {"ok": True, "dry": True, "info": info}

        if page == last_page and page not in ("scenario_select", "deck_select", "opening_scene", "unknown"):
            same_count += 1
            if same_count >= 4:
                return {"ok": False, "reason": f"页面 {page} 连续停滞无进展"}
        else:
            same_count = 0
            last_page = page

        if page == "lobby_home":
            unknown_count = 0
            adb.tap(*LOBBY_CAREER_BTN, settle=2.0)
        elif page == "scenario_select":
            unknown_count = 0
            if info.get("matched", info.get("is_uaf")):
                if not info.get("can_continue"):
                    return {"ok": False, "reason": f"{scenario.display_name} 剧本页「繼續」按钮不可用"}
                adb.tap(*CONTINUE_BTN, settle=2.0)
            else:
                adb.tap(*SCENARIO_NEXT_ARROW, settle=1.0)
        elif page == "uma_select":
            unknown_count = 0
            if not info.get("can_continue"):
                return {"ok": False, "reason": "马娘选择页「繼續」按钮不可用"}
            adb.tap(*CONTINUE_BTN, settle=2.0)
        elif page == "legacy_select":
            unknown_count = 0
            if not info.get("can_continue"):
                return {"ok": False, "reason": "种马选择页存在空槽或借用次数耗尽，安全停手"}
            adb.tap(*CONTINUE_BTN, settle=2.0)
        elif page == "deck_select":
            unknown_count = 0
            cur_deck = info.get("deck_num")
            if cur_deck is not None and cur_deck != deck_index:
                adb.tap(*DECK_NEXT_ARROW, settle=1.0)
            elif info.get("friend_empty"):
                adb.tap(*FRIEND_SLOT_POS, settle=1.5)
            else:
                adb.tap(*CONTINUE_BTN, settle=2.0)
        elif page == "friend_picker":
            unknown_count = 0
            adb.tap(*FRIEND_FIRST_ROW, settle=1.5)
        elif page == "start_confirm":
            unknown_count = 0
            btn = info.get("confirm_btn")
            if not btn:
                return {"ok": False, "reason": "開始培育確認弹窗未找到绿色按钮"}
            adb.tap(*btn, settle=2.5)
        elif page == "tp_popup":
            unknown_count = 0
            if not info.get("has_item"):
                return {"ok": False, "reason": "TP 不足且未检测到可用 TP 恢复道具（严禁使用宝石），安全停手"}
            btn = info.get("use_btn") or info.get("confirm_btn")
            adb.tap(*btn, settle=1.8)
        elif page == "opening_scene":
            unknown_count = 0
            tap = info.get("tap") or OPENING_SKIP_POS
            adb.tap(*tap, settle=1.5)
        else:
            unknown_count += 1
            if unknown_count >= 12:
                return {"ok": False, "reason": f"连续 {unknown_count} 帧未知页面，安全停手：{info}"}
            # 过场加载/开场继承演出期间短暂等待，不瞎点
            time.sleep(2.0)

    return {"ok": False, "reason": f"超过最大步数 {max_steps} 仍未进入育成主界面"}
