"""从 bwiki 简中支援卡一览抓卡面缩略图。

页面里每张卡有 100/150/200px 三种缩略图，取 200px 那张。
输出：data/cards/<cardId>.png
"""

from __future__ import annotations

import re
import subprocess
import sys
import time
from pathlib import Path

PAGE = "https://wiki.biligame.com/umamusume/%E7%AE%80%E4%B8%AD%E5%8D%8F%E5%8A%A9%E5%8D%A1%E4%B8%80%E8%A7%88"
OUT = Path(r"F:\UmaAuto\data\cards")
UA = "Mozilla/5.0"


def curl(url: str, dst: Path | None = None, timeout: int = 60) -> bytes | None:
    cmd = ["curl.exe", "-sSL", "--max-time", str(timeout), "-H", f"User-Agent: {UA}"]
    cmd += ["-o", str(dst)] if dst else ["-o", "-"]
    cmd.append(url)
    proc = subprocess.run(cmd, capture_output=True, timeout=timeout + 10)
    if proc.returncode != 0:
        raise RuntimeError(f"curl {proc.returncode}: {url}")
    return None if dst else (proc.stdout or b"")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    html = curl(PAGE).decode("utf-8", "replace")
    print(f"页面 {len(html)} 字节")

    # 取 200px 的缩略图，按卡 ID 去重
    pairs = re.findall(r'https://patchwiki\.biligame\.com/images/umamusume/thumb/[^\s"\'<>]*?/200px-Support_thumb_(\d+)\.png', html)
    urls = re.findall(r'(https://patchwiki\.biligame\.com/images/umamusume/thumb/[^\s"\'<>]*?/200px-Support_thumb_\d+\.png)', html)
    mapping: dict[str, str] = {}
    for url in urls:
        m = re.search(r"Support_thumb_(\d+)\.png", url)
        if m:
            mapping[m.group(1)] = url
    print(f"唯一卡面 {len(mapping)} 张")

    exist = {p.stem for p in OUT.glob("*.png")}
    todo = [(cid, u) for cid, u in sorted(mapping.items()) if cid not in exist]
    print(f"待下载 {len(todo)} 张（已有 {len(exist)}）")

    ok = fail = 0
    for i, (cid, url) in enumerate(todo, 1):
        dst = OUT / f"{cid}.png"
        try:
            curl(url, dst)
            if dst.stat().st_size > 1000:
                ok += 1
            else:
                dst.unlink(missing_ok=True)
                fail += 1
        except Exception as exc:  # noqa: BLE001
            fail += 1
            print(f"  {cid} 失败: {exc}")
        if i % 25 == 0:
            print(f"  进度 {i}/{len(todo)}  成功 {ok} 失败 {fail}", flush=True)
            time.sleep(0.5)

    print(f"完成：成功 {ok}，失败 {fail}，目录 {OUT}")


if __name__ == "__main__":
    main()
