"""从 chara_icons.json 批量下载马娘圆形头像到 data/portraits/<charaId>.png"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

INDEX = Path(r"F:\UmaAuto\data\chara_icons.json")
OUT = Path(r"F:\UmaAuto\data\portraits")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    exist = {p.stem for p in OUT.glob("*.png")}
    todo = [(cid, v["icon"]) for cid, v in index.items() if v.get("icon") and cid not in exist]
    print(f"索引 {len(index)} 条，已有 {len(exist)} 张，待下载 {len(todo)} 张")

    ok = fail = 0
    for i, (cid, url) in enumerate(todo, 1):
        dst = OUT / f"{cid}.png"
        proc = subprocess.run(
            ["curl.exe", "-sSL", "--max-time", "60", "-H", "User-Agent: Mozilla/5.0", "-o", str(dst), url],
            capture_output=True,
        )
        if proc.returncode == 0 and dst.exists() and dst.stat().st_size > 800:
            ok += 1
        else:
            fail += 1
            dst.unlink(missing_ok=True)
        if i % 30 == 0:
            print(f"  {i}/{len(todo)} 成功{ok} 失败{fail}", flush=True)
            time.sleep(0.4)

    print(f"完成：成功 {ok}，失败 {fail}，目录 {OUT}")


if __name__ == "__main__":
    main()
