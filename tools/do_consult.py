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
from app.core.adb import Adb, AdbConfig

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
CONSULT_BTN = (430, 1090)  # 主界面「商量」按钮
COLORS = {"蓝": 0, "红": 1, "黄": 2}
COLOR_CN = {"blue": "蓝", "red": "红", "yellow": "黄"}
# 三列大致均分（720 宽）：變更球類 / 變更搏鬥 / 變更自由
COL_X = ((20, 230), (245, 455), (475, 690))
BTN_Y = (930, 1015)


def shot(adb: Adb, name: str) -> Path:
    p = IMG / name
    adb.screenshot(p)
    return p


def find_color_discs(shot_path: Path) -> list[dict]:
    """在「變更內容」区找圆形颜色按钮，返回 [{col, color, cx, cy, area}]。"""
    import cv2
    import numpy as np
    from PIL import Image

    img = np.asarray(Image.open(shot_path).convert("RGB"))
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True, choices=COLORS.keys())
    ap.add_argument("--to", dest="dst", required=True, choices=COLORS.keys())
    ap.add_argument("--go", action="store_true")
    args = ap.parse_args(argv)
    if args.src == args.dst:
        print("来源和目标同色，无意义")
        return 1

    adb = Adb(AdbConfig())
    adb.tap(*CONSULT_BTN, settle=2.0)
    p = shot(adb, "consult_dialog.png")
    discs = find_color_discs(p)
    print("找到颜色按钮：", [(COLOR_CN[d["color"]], d["col"], d["cx"], d["cy"]) for d in discs])
    src_col = COLORS[args.src]
    target = next((d for d in discs if d["col"] == src_col and d["color"] == {
        "蓝": "blue", "红": "red", "黄": "yellow"}[args.dst]), None)
    if target is None:
        print(f"[stop] 没找到「{args.src}列里的{args.dst}按钮」（那一列可能变灰 = 本回合没这颜色）")
        adb.tap(200, 1175, settle=1.0)  # 關閉
        return 1
    print(f"将点：{args.src} → {args.dst} 按钮 @ ({target['cx']},{target['cy']})")
    if not args.go:
        adb.tap(200, 1175, settle=1.0)
        print("（--go 才真的点：来源列→目标按钮→決定）")
        return 0

    adb.tap(target["cx"], target["cy"], settle=1.5)
    # 商量有两级确认：选完按钮 →「決定」→「確認商量內容」弹窗 →「商量」
    # 两个按钮都是底部绿色大盘，所以循环「找绿色按钮就点」直到弹窗关掉（最多 3 次）
    for step in range(3):
        p2 = shot(adb, f"consult_step{step}.png")
        btn = uaf.find_green_button(p2)
        if btn is None:
            print(f"  第 {step + 1} 次：已无绿色按钮，认为流程结束")
            break
        print(f"  第 {step + 1} 次：点绿色按钮 {btn}")
        adb.tap(*btn, settle=2.2)
    else:
        print("[warn] 连点 3 次还有绿色按钮，可能没走完")
    p3 = shot(adb, "consult_done.png")    p3 = shot(adb, "consult_done.png")
    print("class:", vision.classify(vision.load(p3)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
