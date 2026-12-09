"""探针 1：截屏 + 读属性区（当前值 / 上限 两行自动分行）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.adb import Adb, AdbConfig
from app.core.ocr import number_rows, ocr_region

SHOT = Path(r"F:\UmaAuto\runtime\shot.png")
STATS_BOX = (55, 815, 665, 910)


def main():
    adb = Adb(AdbConfig())
    w, h = adb.resolution()
    adb.screenshot(SHOT)
    print(f"分辨率 {w}x{h}   截图 {SHOT.name} ({SHOT.stat().st_size} bytes)")

    print("--- 原始 OCR 行 ---")
    for ln in ocr_region(SHOT, STATS_BOX):
        print(f"  y={ln.y:>4} x={ln.x:>4}  {ln.text}")

    rows = number_rows(SHOT, STATS_BOX)
    print("--- 分行数字 ---")
    for i, row in enumerate(rows):
        print(f"  row{i}: {row}")


if __name__ == "__main__":
    main()
