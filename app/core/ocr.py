"""Windows 原生 OCR 封装。

设计要点：
- 中文标签识别质量差，所以对外主要提供「按区域取数字/字符串」的能力
- 区域裁剪用 PIL，OCR 走 Windows.Media.Ocr（零模型下载）
"""

from __future__ import annotations

import asyncio
import re
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from PIL import Image

from app.core import frame_store

if TYPE_CHECKING:
    from winsdk.windows.media.ocr import OcrEngine

DIGITS = re.compile(r"^\d{1,6}$")


@dataclass
class OcrLine:
    text: str
    x: int
    y: int
    w: int
    h: int

    @property
    def cx(self) -> int:
        return self.x + self.w // 2

    @property
    def cy(self) -> int:
        return self.y + self.h // 2


_engine: OcrEngine | None = None
_loop_local = threading.local()


def _get_loop() -> asyncio.AbstractEventLoop:
    loop = getattr(_loop_local, "loop", None)
    if loop is None or loop.is_closed():
        loop = asyncio.new_event_loop()
        _loop_local.loop = loop
    return loop


def _get_engine() -> OcrEngine:
    global _engine
    if _engine is None:
        from winsdk.windows.media.ocr import OcrEngine

        _engine = OcrEngine.try_create_from_user_profile_languages()
        if _engine is None:
            raise RuntimeError("没有可用的 Windows OCR 语言包")
    return _engine


def _lines_from_result(result) -> list[OcrLine]:
    lines: list[OcrLine] = []
    for line in result.lines:
        words = list(line.words)
        if not words:
            continue
        text = "".join(w.text for w in words)
        r = words[0].bounding_rect
        lines.append(OcrLine(text=text, x=int(r.x), y=int(r.y), w=int(r.width), h=int(r.height)))
    return lines


async def _ocr_pil_async(im: Image.Image) -> list[OcrLine]:
    from winsdk.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
    from winsdk.windows.storage.streams import DataWriter

    rgba = im if im.mode == "RGBA" else im.convert("RGBA")
    raw = rgba.tobytes("raw", "BGRA")
    dw = DataWriter()
    dw.write_bytes(raw)
    buf = dw.detach_buffer()
    sb = SoftwareBitmap.create_copy_from_buffer(
        buf, BitmapPixelFormat.BGRA8, rgba.width, rgba.height, BitmapAlphaMode.IGNORE
    )
    result = await _get_engine().recognize_async(sb)
    return _lines_from_result(result)


async def _ocr_path(path: str) -> list[OcrLine]:
    from winsdk.windows.graphics.imaging import BitmapDecoder
    from winsdk.windows.storage import FileAccessMode, StorageFile

    file = await StorageFile.get_file_from_path_async(path)
    stream = await file.open_async(FileAccessMode.READ)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    result = await _get_engine().recognize_async(bitmap)
    return _lines_from_result(result)


def ocr_pil(im: Image.Image) -> list[OcrLine]:
    """纯内存 PIL.Image → WinRT SoftwareBitmap OCR（0 临时文件，~11ms/次）。"""
    try:
        return _get_loop().run_until_complete(_ocr_pil_async(im))
    except Exception:  # noqa: BLE001
        tmp = Path(tempfile.gettempdir()) / "umaauto_ocr.png"
        im.save(tmp)
        return _get_loop().run_until_complete(_ocr_path(str(tmp)))


def ocr_image(path: str | Path) -> list[OcrLine]:
    rgb = frame_store.get_rgb(path)
    if rgb is not None:
        return ocr_pil(Image.fromarray(rgb, mode="RGB"))
    try:
        with Image.open(path) as im:
            return ocr_pil(im.convert("RGB"))
    except Exception:  # noqa: BLE001
        return _get_loop().run_until_complete(_ocr_path(str(path)))


def ocr_region(path: str | Path, box: tuple[int, int, int, int], scale: int = 2) -> list[OcrLine]:
    """裁剪 (l, t, r, b) 区域并放大后纯内存 OCR，坐标换算回原图。"""
    l, t, r, b = box
    rgb = frame_store.get_rgb(path)
    if rgb is not None:
        crop = Image.fromarray(rgb[t:b, l:r], mode="RGB")
    else:
        with Image.open(path) as im:
            crop = im.crop((l, t, r, b)).convert("RGB")
    if scale != 1:
        crop = crop.resize((crop.width * scale, crop.height * scale), Image.LANCZOS)
    lines = ocr_pil(crop)
    for ln in lines:
        ln.x = ln.x // scale + l
        ln.y = ln.y // scale + t
        ln.w = ln.w // scale
        ln.h = ln.h // scale
    return lines


def numbers_in(path: str | Path, box: tuple[int, int, int, int], scale: int = 2) -> list[int]:
    """取该区域内的纯数字，按从左到右排序。"""
    out: list[tuple[int, int]] = []
    for ln in ocr_region(path, box, scale):
        for tok in re.findall(r"\d{1,6}", ln.text):
            out.append((ln.x, int(tok)))
    out.sort(key=lambda p: p[0])
    return [v for _, v in out]


def number_rows(
    path: str | Path,
    box: tuple[int, int, int, int],
    scale: int = 2,
    max_rows: int = 3,
) -> list[list[int]]:
    """把区域内的数字按 y 聚成若干行，每行从左到右。

    适合「当前值 / 上限」这种上下两行结构：不依赖精确裁剪位置，
    OCR 把两行并成一行时也能靠 y 拆开。
    """
    tokens: list[tuple[int, int, int]] = []  # (y, x, value)
    for ln in ocr_region(path, box, scale):
        for tok in re.findall(r"\d{1,6}", ln.text):
            tokens.append((ln.cy, ln.x, int(tok)))
    if not tokens:
        return []

    tokens.sort(key=lambda t: t[0])
    rows: list[list[tuple[int, int, int]]] = [[tokens[0]]]
    for y, x, v in tokens[1:]:
        if y - rows[-1][-1][0] > 8 and len(rows) < max_rows:
            rows.append([(y, x, v)])
        else:
            rows[-1].append((y, x, v))
    return [[v for _, x, v in sorted(row, key=lambda t: t[1])] for row in rows]
