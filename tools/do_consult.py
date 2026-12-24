"""商量（变更训练类别）：把某一种颜色设施整体改成另一种颜色。

UI 逻辑（用户确认，2026-12-11）：
  · 弹窗里三列 = **来源颜色**：變更球類(蓝) / 變更搏鬥(红) / 變更自由(黄)
  · 每列里两个圆形按钮 = **目标颜色**（除来源外的另外两种）
  · 点「来源列 + 目标按钮」→ 上方「變更後的競技訓練」出现预览 → 点 **決定** → 消耗一次商量
  · 某颜色本回合没有设施时，那一列的按钮是**灰的**（不可选）
  · 一回合可以商量多次

用法：
    python tools/do_consult.py --from 蓝 --to 黄           # 只定位，打印将点哪里（不点）
    python tools/do_consult.py --from 蓝 --to 黄 --go      # 真的点：來源列→目标按钮→決定
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import uaf, vision
from app.core import consult as consult_ledger
from app.core import adb as adb_mod
from app.core.adb import Adb, AdbConfig

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
CONSULT_BTN = (430, 1090)  # 主界面「商量」按钮
COLORS = {"蓝": 0, "红": 1, "黄": 2}
COLOR_CN = {"blue": "蓝", "red": "红", "yellow": "黄"}
# 三列大致均分（720 宽）：變更球類 / 變更搏鬥 / 變更自由
COL_X = ((20, 230), (245, 455), (475, 690))
# 颜色按钮的垂直扫描窗口。**实测（2026-12-13）按钮中心 y≈1002、直径 56，占 974~1030**，
# 原来写的 (930, 1015) 会把下半截切掉，每个圆只剩 56×26 的窄条：
# 蓝色侥幸还有 ~1020px 过得了 area>=500，黄色只剩几百像素被滤掉 →
# 「红列里的黄按钮」永远找不到（目标色是黄/红的商量 100% 失败，之前只成功过「黄→蓝」）。
BTN_Y = (960, 1040)
BACK_BTN = (86, 1225)      # 各面板左下角的「返回 / 關閉」
CLOSE_DIALOG_BTN = (200, 1175)  # 商量弹窗底部的「關閉 / 关闭」按钮


def shot(adb: Adb, name: str) -> Path:
    p = IMG / name
    adb.screenshot(p)
    return p


def at_home(shot_path: Path) -> bool:
    """主界面判定：统一用 `uaf.at_home`（类別面板分高 **且** 不是训练界面）。"""
    return uaf.at_home(shot_path)


def find_color_discs(shot_path: Path) -> list[dict]:
    """在「變更內容」区找圆形颜色按钮，返回 [{col, color, cx, cy, area}]。"""
    import cv2
    import numpy as np
    from app.core import frame_store

    img = frame_store.read_rgb(shot_path)
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    y0, y1 = BTN_Y
    sub = hsv[y0:y1]
    sat = sub[:, :, 1]
    val = sub[:, :, 2]
    hue = sub[:, :, 0]
    masks = {
        # 灰掉的按钮饱和度会掉到 ~80 以下，用 160 起跳就只剩「可点」的
        "blue": ((hue >= 95) & (hue <= 125) & (sat > 160) & (val > 170)),
        "red": (((hue <= 12) | (hue >= 172)) & (sat > 160) & (val > 170)),
        "yellow": ((hue >= 18) & (hue <= 38) & (sat > 180) & (val > 190)),
    }
    out: list[dict] = []
    for color, mask in masks.items():
        m = mask.astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        n, _, stats, cents = cv2.connectedComponentsWithStats(m, 8)
        for i in range(1, n):
            w, h, area = int(stats[i][2]), int(stats[i][3]), int(stats[i][4])
            if not (25 <= w <= 70 and 25 <= h <= 70 and area >= 500):
                continue
            cx, cy = int(cents[i][0]), int(cents[i][1]) + y0
            col = next((idx for idx, (a, b) in enumerate(COL_X) if a <= cx <= b), None)
            if col is None:
                continue
            out.append({"col": col, "color": color, "cx": cx, "cy": cy, "area": area})
    return out


def _is_active_green_button(shot_path: Path, btn: tuple[int, int]) -> bool:
    """区分亮绿可点按钮与灰暗禁用态「确定」按钮（禁用态 RGB≈[87,129,19] max_g≈160，亮绿态 max_g>=195）。"""
    from app.core import frame_store

    img = frame_store.read_rgb(shot_path)
    cx, cy = btn
    h, w = img.shape[:2]
    y0, y1 = max(0, cy - 18), min(h, cy + 18)
    x0, x1 = max(0, cx - 55), min(w, cx + 55)
    patch = img[y0:y1, x0:x1]
    if patch.size == 0:
        return False
    bright_green = (patch[:, :, 1] >= 180) & (patch[:, :, 1] > patch[:, :, 0] + 15) & (patch[:, :, 1] > patch[:, :, 2] + 35)
    return int(bright_green.sum()) >= 120


def run_consult(adb: Adb, *, src_name: str, dst_name: str, go: bool = True) -> int:
    """进程内直调入口：执行一次相谈改色（事件驱动高频轮询）。"""
    if src_name == dst_name:
        print("来源和目标同色，无意义")
        return 1

    before_times = uaf.read_consult_times(shot(adb, "consult_before.png"))
    if not before_times["ok"]:
        dl_b = time.monotonic() + 1.0
        while time.monotonic() < dl_b:
            time.sleep(0.15)
            before_times = uaf.read_consult_times(shot(adb, "consult_before.png"))
            if before_times["ok"]:
                break
    expected_before = before_times["value"] if before_times["ok"] else consult_ledger.remaining()
    print(f"商量前角标：{before_times['value'] if before_times['ok'] else f'读不出(账本={expected_before})'}"
          f"（rect={before_times['rect']}）")
    adb.tap(*CONSULT_BTN, settle=0.35)
    p = IMG / "consult_dialog.png"
    _, discs = adb_mod.wait_until(adb, p, find_color_discs, timeout=3.5, interval=0.10)
    if discs:
        # 等弹窗滑入/缩放动画完全落稳后再重读一次按钮坐标，防止动画中途吞掉圆钮点击
        time.sleep(0.45)
        adb.screenshot(p)
        discs = find_color_discs(p) or discs
    discs = discs or []
    print("找到颜色按钮：", [(COLOR_CN[d["color"]], d["col"], d["cx"], d["cy"]) for d in discs])
    src_col = COLORS[src_name]
    target = next((d for d in discs if d["col"] == src_col and d["color"] == {
        "蓝": "blue", "红": "red", "黄": "yellow"}[dst_name]), None)
    if target is None:
        print(f"[stop] 没找到「{src_name}列里的{dst_name}按钮」（那一列可能变灰 = 本回合没这颜色）")
        adb.tap(200, 1175, settle=0.25)  # 關閉
        return 1
    print(f"将点：{src_name} → {dst_name} 按钮 @ ({target['cx']},{target['cy']})")
    if not go:
        adb.tap(200, 1175, settle=0.25)
        print("（--go 才真的点：来源列→目标按钮→決定）")
        return 0

    adb.tap(target["cx"], target["cy"], settle=0.45)
    # 商量固定最多只有 2 个亮绿确认按钮（1: 決定/确定 y≈1184 → 2: 商量 y≈923，均在右半屏 x>=360）；绝不点禁用态灰绿钮
    last_btn: tuple[int, int] | None = None
    for step in range(2):
        p2 = IMG / f"consult_step{step}.png"
        def _next_consult_state(path: Path):
            if at_home(path):
                return ("home", None)
            b = uaf.find_green_button(path)
            if b is None or not (b[0] >= 360 and 820 <= b[1] <= 1220):
                return None
            if not _is_active_green_button(path, b):
                return None
            if last_btn is not None and abs(b[0] - last_btn[0]) <= 25 and abs(b[1] - last_btn[1]) <= 25:
                return None  # 等上一个刚点过的弹窗按钮消失，绝不重复连点同一确认钮
            return ("btn", b)

        _, res = adb_mod.wait_until(adb, p2, _next_consult_state, timeout=2.8, interval=0.08)
        if not res or res[0] == "home":
            # 若第 1 步还没出现亮绿「确定」，再补点一次目标颜色圆钮（兜底动画吃点击）
            if step == 0 and not at_home(p2):
                print(f"  未见亮绿确认钮，补点一次目标色 @ ({target['cx']},{target['cy']})")
                adb.tap(target["cx"], target["cy"], settle=0.45)
                _, res = adb_mod.wait_until(adb, p2, _next_consult_state, timeout=2.5, interval=0.08)
            if not res or res[0] == "home":
                print(f"  第 {step + 1} 次检查：已在主界面或无新绿色按钮，商量流程结束")
                break
        btn = res[1]
        last_btn = btn
        time.sleep(0.18)  # 避开弹窗缩放动画吞点击
        print(f"  第 {step + 1} 次：点绿色按钮 {btn}")
        adb.tap(*btn, settle=1.10 if step == 1 else 0.45)
        # 若第 2 步确认弹窗按钮还在原位（动画吞点击），允许补点 1 次
        if step == 1 and not at_home(shot(adb, f"consult_step{step}_chk.png")):
            b_still = uaf.find_green_button(IMG / f"consult_step{step}_chk.png")
            if b_still is not None and abs(b_still[0] - btn[0]) <= 25 and abs(b_still[1] - btn[1]) <= 25 and _is_active_green_button(IMG / f"consult_step{step}_chk.png", b_still):
                print(f"  第 2 步确认弹窗仍在（动画吞点击），补点一次 {b_still}")
                adb.tap(*b_still, settle=1.10)

    p_back = IMG / "consult_back.png"
    _, ok_home = adb_mod.wait_until(adb, p_back, at_home, timeout=4.5, interval=0.10)
    for close_try in range(3):
        if ok_home:
            break
        # 优先尝试弹窗关闭钮 (200, 1175) / OCR 定位关闭取消，再回退左下角返回
        close_pt = CLOSE_DIALOG_BTN if close_try < 2 else BACK_BTN
        try:
            from app.core import locale_rules as lr, ocr as _ocr

            btn_lines = _ocr.ocr_region(p_back, (40, 820, 680, 1240), scale=2)
            found_c = next((ln for ln in btn_lines if lr.compact(ln.text) in lr.TP_CLOSE_LABELS), None)
            if found_c is not None:
                close_pt = (int(found_c.cx), int(found_c.cy))
        except Exception:  # noqa: BLE001
            pass
        print(f"  退回主界面：点关闭/取消 {close_pt}")
        adb.tap(*close_pt, settle=0.40)
        _, ok_home = adb_mod.wait_until(adb, p_back, at_home, timeout=2.5, interval=0.08)
    print("回主界面：", ok_home)
    if not ok_home:
        print("[fail] 商量结束后未能回到主界面，禁止误扣商量账本，返回失败")
        return 2

    # 等商量演出彻底播完且主界面角标真的减 1（或归 0 消失），避免演出中途抢点训练
    after_times = uaf.read_consult_times(p_back)
    if expected_before > 0 and after_times["ok"] and after_times["value"] >= expected_before:
        dl_c = time.monotonic() + 3.0
        while time.monotonic() < dl_c:
            time.sleep(0.12)
            p_back = shot(adb, "consult_back.png")
            after_times = uaf.read_consult_times(p_back)
            if not after_times["ok"] or after_times["value"] < expected_before:
                break
    print(f"商量后角标：{after_times['value'] if after_times['ok'] else '读不出'}")
    if after_times["ok"]:
        if after_times["value"] < expected_before:
            consult_ledger.adopt(after_times["value"])
            print(f"[ok] 商量生效：{expected_before} → {after_times['value']} 次（账本已同步）")
        else:
            print(f"[fail] 角标次数没变（{expected_before} → {after_times['value']}），商量可能没执行")
            return 2
    elif before_times["ok"]:
        consult_ledger.use(1)
        print("[warn] 商量后角标消失（多半是次数归 0），账本记 1 次")
    else:
        consult_ledger.use(1)
        print("[warn] 角标读不出来，按「用掉 1 次」记账")

    print("class:", vision.classify(vision.load(p_back)))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True, choices=COLORS.keys())
    ap.add_argument("--to", dest="dst", required=True, choices=COLORS.keys())
    ap.add_argument("--go", action="store_true")
    args = ap.parse_args(argv)
    return run_consult(Adb(AdbConfig()), src_name=args.src, dst_name=args.dst, go=bool(args.go))


if __name__ == "__main__":
    raise SystemExit(main())
