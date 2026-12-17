"""Windows 原生 OCR 探针：对一张截图做识别，打印全文与逐行坐标。"""

import asyncio
import sys

from winsdk.windows.graphics.imaging import BitmapDecoder
from winsdk.windows.media.ocr import OcrEngine
from winsdk.windows.storage import FileAccessMode, StorageFile


async def ocr_file(path: str):
    file = await StorageFile.get_file_from_path_async(path)
    stream = await file.open_async(FileAccessMode.READ)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()

    engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        raise RuntimeError("没有可用的 OCR 语言包（用户配置语言里没有 OCR 支持）")

    result = await engine.recognize_async(bitmap)
    lines = []
    for line in result.lines:
        words = [w.text for w in line.words]
        rect = line.words[0].bounding_rect if line.words else None
        lines.append(
            {
                "text": "".join(words),
                "x": int(rect.x) if rect else -1,
                "y": int(rect.y) if rect else -1,
                "w": int(rect.width) if rect else 0,
                "h": int(rect.height) if rect else 0,
            }
        )
    return result.text, lines


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else r"D:\下载\tw1.png"
    text, lines = asyncio.run(ocr_file(path))
    print("=== 全文 ===")
    print(text)
    print("=== 逐行（x,y） ===")
    for ln in lines:
        print(f"({ln['x']:>4},{ln['y']:>4}) {ln['text']}")


if __name__ == "__main__":
    main()
