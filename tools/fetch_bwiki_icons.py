"""从 bwiki 相性计算器页面抓马娘头像。

页面里有个 <div id="chara">[...]</div>，是 JSON 数组：
    {"id": 1001, "名字": "...", "头像": "https://patchwiki.biligame.com/...png"}

用法：
    python tools/fetch_bwiki_icons.py            # 抓全部
    python tools/fetch_bwiki_icons.py 1068 1025  # 只抓指定 charaId
"""

from __future__ import annotations

import json
import re
import sys
import subprocess
from pathlib import Path

PAGE = "https://wiki.biligame.com/umamusume/%E7%9B%B8%E6%80%A7%E8%AE%A1%E7%AE%97%E5%99%A8"
OUT_DIR = Path(r"F:\UmaAuto\data\portraits")
INDEX = Path(r"F:\UmaAuto\data\chara_icons.json")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def _curl(url: str, dst: Path | None = None, timeout: int = 60) -> bytes | None:
    """bwiki 会对 urllib 返回 567，用 curl 走（已验证可行）。"""
    cmd = ["curl.exe", "-sSL", "--max-time", str(timeout)]
    if dst is not None:
        cmd += ["-o", str(dst)]
    else:
        cmd += ["-o", "-"]
    cmd.append(url)
    proc = subprocess.run(cmd, capture_output=True, timeout=timeout + 10)
    if proc.returncode != 0:
        raise RuntimeError(f"curl 失败({proc.returncode}): {url}")
    return None if dst is not None else (proc.stdout or b"")


def fetch_page() -> str:
    return _curl(PAGE).decode("utf-8", "replace")


def parse_chara(html: str) -> list[dict]:
    start = html.find('id="chara"')
    if start < 0:
        raise RuntimeError("页面里找不到 #chara")
    lb = html.find("[", start)
    depth = 0
    for i in range(lb, len(html)):
        if html[i] == "[":
            depth += 1
        elif html[i] == "]":
            depth -= 1
            if depth == 0:
                raw = html[lb : i + 1]
                break
    else:
        raise RuntimeError("JSON 数组没闭合")
    return json.loads(raw)


def download(url: str, dst: Path) -> int:
    _curl(url, dst)
    return dst.stat().st_size


def main(argv: list[str]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    html = fetch_page()
    entries = parse_chara(html)
    print(f"页面里共 {len(entries)} 个马娘")

    wanted = {int(x) for x in argv[1:]} if len(argv) > 1 else None
    index: dict[str, dict] = {}
    got = 0
    for e in entries:
        cid = int(e.get("id") or 0)
        if cid <= 0:
            continue
        icon = e.get("头像") or e.get("head") or ""
        name = e.get("名字") or ""
        index[str(cid)] = {"name": name, "icon": icon}
        if wanted and cid not in wanted:
            continue
        if not icon:
            continue
        dst = OUT_DIR / f"{cid}.png"
        try:
            size = download(icon, dst)
            got += 1
            print(f"  {cid} {name} -> {dst.name} ({size} bytes)")
        except Exception as exc:  # noqa: BLE001
            print(f"  {cid} 下载失败: {exc}")

    INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"下载 {got} 张，索引写入 {INDEX}")


if __name__ == "__main__":
    main(sys.argv)
