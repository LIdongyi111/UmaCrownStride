"""从新版原型 HTML 提取去重图片/CSS/JS，并生成多尺寸 Windows 应用图标。"""

from __future__ import annotations

import base64
import hashlib
import re
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DESKTOP = ROOT / "desktop"
RENDERER = DESKTOP / "renderer"
ASSETS = RENDERER / "assets"
BUILD_DIR = DESKTOP / "build"

DEFAULT_HTML = Path(r"d:\下载\crownstride (2).html")
DEFAULT_ICON_PNG = Path(
    r"C:\Users\27280\.gemini\antigravity\brain\693badbe-57c8-4978-9c68-16c51d3f0150\app_icon_cutout.png"
)

_DATA_URI = re.compile(r"data:image/([a-zA-Z0-9+.-]+);base64,([A-Za-z0-9+/=]+)")


def build_icons(src_png: Path) -> None:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)
    if not src_png.exists():
        raise FileNotFoundError(f"未找到抠图 PNG：{src_png}")
    img = Image.open(src_png).convert("RGBA")
    if img.size != (512, 512):
        img = img.resize((512, 512), Image.Resampling.LANCZOS)
    img.save(BUILD_DIR / "icon.png")
    img.save(ASSETS / "app_icon.png")
    # 托盘专用 32x32 清晰小图标
    img.resize((32, 32), Image.Resampling.LANCZOS).save(BUILD_DIR / "tray.png")
    # 多尺寸 Windows ICO
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    img.save(BUILD_DIR / "icon.ico", format="ICO", sizes=sizes)
    print(f"[ok] 生成图标 → {BUILD_DIR / 'icon.png'}, {BUILD_DIR / 'icon.ico'}, {BUILD_DIR / 'tray.png'}")


def extract_html(src_html: Path) -> None:
    if not src_html.exists():
        raise FileNotFoundError(f"未找到原型 HTML：{src_html}")
    raw = src_html.read_text(encoding="utf-8")
    ASSETS.mkdir(parents=True, exist_ok=True)

    # 1. 去重提取全部 data:image/...;base64,... 到 assets/
    hash_to_rel: dict[str, str] = {}
    counter = 0

    def _replace_uri(m: re.Match[str]) -> str:
        nonlocal counter
        ext = m.group(1).lower().replace("jpeg", "jpg")
        b64 = m.group(2)
        h = hashlib.sha1(b64.encode("ascii")).hexdigest()[:12]
        if h not in hash_to_rel:
            counter += 1
            fn = f"asset_{counter:02d}_{h}.{ext}"
            (ASSETS / fn).write_bytes(base64.b64decode(b64))
            hash_to_rel[h] = f"assets/{fn}"
        return hash_to_rel[h]

    replaced = _DATA_URI.sub(_replace_uri, raw)
    print(f"[ok] 提取去重图片 {counter} 张 → {ASSETS}")

    # 2. 提取 <style> 到 styles.css（移除外网 Google Fonts）
    style_match = re.search(r"<style>(.*?)</style>", replaced, re.S)
    if not style_match:
        raise RuntimeError("未找到 <style> 标签")
    css_body = style_match.group(1)
    css_body = re.sub(r"@import\s+url\([^)]*fonts\.googleapis\.com[^)]*\);\s*", "", css_body)
    (RENDERER / "styles.css").write_text(css_body.strip() + "\n", encoding="utf-8")

    # 3. 提取最后一个大 <script> 到 app.js
    script_matches = list(re.finditer(r"<script>(.*?)</script>", replaced, re.S))
    if not script_matches:
        raise RuntimeError("未找到内联 <script> 标签")
    main_script = max(script_matches, key=lambda m: len(m.group(1)))
    js_body = main_script.group(1).strip() + "\n"
    (RENDERER / "app.js").write_text(js_body, encoding="utf-8")

    # 4. 组装离线 index.html（移除外网 CDN，改用本地 vendor 与脚本）
    html_out = replaced[: main_script.start()] + (
        '  <script src="api_client.js"></script>\n'
        '  <script src="app.js"></script>\n'
        '  <script src="desktop_bridge.js"></script>\n'
    ) + replaced[main_script.end():]

    html_out = html_out[: style_match.start()] + '  <link rel="stylesheet" href="styles.css" />' + html_out[style_match.end():]

    # 替换 3 处外网 CDN 为本地 vendor
    html_out = re.sub(
        r'\s*<script[^>]*cdn\.tailwindcss\.com[^>]*></script>',
        '\n  <link rel="stylesheet" href="vendor/tailwind.css" />',
        html_out,
    )
    html_out = re.sub(
        r'\s*<script[^>]*unpkg\.com/lucide[^>]*></script>',
        '\n  <script src="vendor/lucide.min.js"></script>',
        html_out,
    )
    html_out = re.sub(
        r'\s*<script[^>]*cdn\.jsdelivr\.net/npm/chart\.js[^>]*></script>',
        '\n  <script src="vendor/chart.umd.min.js"></script>',
        html_out,
    )

    # 校验零外网 CDN 残留
    external_refs = re.findall(r'https?://[^\s"\'<>]+', html_out)
    print(f"[check] index.html 剩余 http(s) 链接数：{len(external_refs)}")
    if external_refs:
        print("  剩余链接样例：", external_refs[:5])

    (RENDERER / "index.html").write_text(html_out, encoding="utf-8")
    print(
        f"[ok] 输出完成：index.html ({len(html_out)//1024} KB), "
        f"styles.css ({len(css_body)//1024} KB), app.js ({len(js_body)//1024} KB)"
    )


def main() -> int:
    src_html = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_HTML
    src_icon = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_ICON_PNG
    build_icons(src_icon)
    extract_html(src_html)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
