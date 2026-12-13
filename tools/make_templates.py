"""从一张已知截图里裁出模板图，存到 data/templates/。

用法：
    python tools/make_templates.py <截图>              # 生成全部
    python tools/make_templates.py <截图> --only 名字   # 只生成一个（新加模板时用，
                                                       避免把别的模板也换成另一张图）
"""

import argparse
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(r"F:\UmaAuto")
OUT = ROOT / "data" / "templates"

# (模板名, 裁剪框 l,t,r,b)
SPECS = {
    "vital_bar": (248, 148, 570, 176),      # 顶部体力条
    "tile_row": (26, 1042, 700, 1198),      # 底部五个训练格
    "class_panel": (8, 288, 168, 570),      # 左侧三色類別面板
    "stat_icons": (58, 818, 652, 840),      # 属性图标行
    "confirm_badge": (58, 1152, 132, 1218),  # 「確定」角标
    # 主界面底部「訓練」大按钮内部：**只在主界面出现**、且整块 UI 是静态的
    # （class_panel 那个模板把 Lv 数字和「還剩」都框进去了，每回合都变 → 分数在 0.66~0.84 飘，
    #  2026-12-13 夏天那次掉到 0.664 就把 at_home 判成 False）。
    # 实测：真主界面 1.000（含夏天界面），训练界面/商量面板/大會結束/事件/赛事列表 最高 0.424。
    "home_train_btn": (272, 968, 452, 1036),
    # **比赛日**的主界面没有「訓練/休息」，换成「競賽 + 上場」。锚点用**左下「技能」按钮**
    # （比赛日布局里它在 (85~300, 1055~1170)）：实测另一比赛日帧 0.998、普通主界面 0.328、
    # 训练界面 0.429、竞赛一覧 0.424。⚠️ 别拿「競賽」按钮当锚点——它里面的 1/2/3 门图标
    # 有动画，两个比赛日之间只有 0.507~0.597（2026-12-13 实测踩过）。
    "home_race_btn": (85, 1055, 300, 1170),
}


# 这两个模板各自要一张**特定的真机截图**才裁得对（裁的都只是静态 UI，不含会呼吸发光的动画部分）。
# 源截图放在 runtime/img/（不进 git），文件名照抄下面即可复现。
EXTRA_SPECS: dict[str, tuple[str, tuple[int, int, int, int]]] = {
    # U.A.F. 大会舞台页底部那个「上場 / U.A.F.」圆按钮的内部
    # （红「上場」缎带 + 白体育馆 + 粉「U.A.F.」带；不含外面那圈动画橙环）
    # 实测：舞台页 1.000，主界面 0.405 / 比赛日 0.290 / 大會結束 0.326 / 綜合優勝 0.351 / 赛程表 0.460
    "uaf_stage_btn": (r"runtime\img\conf_00_stage.png", (215, 1015, 525, 1165)),
    # 「可商量！」弹窗顶部那条绿底横幅（大会/半年刷新后弹在主界面前面；它没有绿色按钮）
    # 实测：弹窗 1.000（半透明淡入中 0.986），其它页面 ≤0.51
    "consultable_popup": (r"runtime\img\conf6_4.png", (150, 370, 570, 450)),
}


def main(src: str, only: str | None = None):
    OUT.mkdir(parents=True, exist_ok=True)
    for name, box in SPECS.items():
        if only and name != only:
            continue
        with Image.open(src) as im:
            crop = im.crop(box)
        dst = OUT / f"{name}.png"
        crop.save(dst)
        print(f"{name}: {crop.size} -> {dst}")
    for name, (rel, box) in EXTRA_SPECS.items():
        if only and name != only:
            continue
        p = ROOT / rel
        if not p.exists():
            print(f"{name}: 缺源图 {p}（跳过；用 --only {name} 时要先有这张真机截图）")
            continue
        with Image.open(p) as im:
            crop = im.crop(box)
        dst = OUT / f"{name}.png"
        crop.save(dst)
        print(f"{name}: {crop.size} -> {dst}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src", nargs="?", default=r"D:\下载\tw1.png")
    ap.add_argument("--only", help="只生成这一个模板")
    a = ap.parse_args()
    main(a.src, a.only)
