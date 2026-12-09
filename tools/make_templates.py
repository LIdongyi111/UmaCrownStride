"""从一张已知截图里裁出模板图，存到 data/templates/。"""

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
}


def main(src: str):
    OUT.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        for name, box in SPECS.items():
            crop = im.crop(box)
            dst = OUT / f"{name}.png"
            crop.save(dst)
            print(f"{name}: {crop.size} -> {dst}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else r"D:\下载\tw1.png")
