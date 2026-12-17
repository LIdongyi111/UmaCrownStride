"""把 biligame「隐藏事件一览」的 4 个分页（wiki_hidden_1..4.txt）整理成
data/races/hidden_events.json，供「有隐藏事件时优先跑对应比赛」使用。

用户 2026-12-15：
- 隐藏事件是每个马娘单独的（页面按衣装 ID 列；同一马娘不同衣装大致相同，页面注释）；
- 有隐藏事件的优先跑能触发隐藏事件的比赛（只在已经决定要跑比赛的回合里，优先选比赛）。

页面只列出触发条件；本工具提取每个马娘触发条件里出现过的比赛名。
当前局角色是 北部玄駒 106803，隐藏事件页只列了他的 106801 衣装条目：
  菊花賞の後に・喝采！三冠祭り：皐月賞 / 東京優駿（日本ダービー）/ 菊花賞
  有馬記念の後に・憧れを超えて：第三年 有馬記念
  Step with you！：第三年 大阪杯 / 天皇賞（春）/ 宝塚記念
对 1068 这组比赛，脚本额外写入精确的 race_id（年/月/场次），避免把第二年的有馬記念等
也算成隐藏事件比赛。其他马娘先按比赛名匹配赛程表（全部年份），以后可按需细化。

用法：
    python tools/build_hidden_events.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(r"F:\UmaAuto")
WIKI_FILES = [ROOT / f"data/races/wiki_hidden_{i}.txt" for i in range(1, 5)]
OUT = ROOT / "data/races/hidden_events.json"
SOURCE_URL = "https://wiki.biligame.com/umamusume/%E9%9A%90%E8%97%8F%E4%BA%8B%E4%BB%B6%E4%B8%80%E8%A7%88"
NOTE = ("wiki 页面注释：此页面与日服版本同步，简中/繁中服可能尚未实装；"
        "不同衣装的同一马娘隐藏事件大致相同。本数据只提取触发的比赛名，不替代游戏内实际检测。")

# 1068 北部玄駒（106801 条目）的精确 race_id；来自隐藏事件条件 + 401 场赛程表。
EXACT = {
    "1068": [
        "race.1005.classic.04.first",      # 皐月賞
        "race.1010.classic.05.second",     # 東京優駿（日本ダービー）
        "race.1015.classic.10.second",     # 菊花賞
        "race.1023.senior.12.second",      # 第三年 有馬記念
        "race.1003.senior.03.second",      # 第三年 大阪杯
        "race.1006.senior.04.second",      # 第三年 天皇賞（春）
        "race.1012.senior.06.second",      # 第三年 宝塚記念
    ],
}


def main() -> int:
    characters: dict[str, dict] = {}
    for page_no, path in enumerate(WIKI_FILES, 1):
        text = path.read_text(encoding="utf-8", errors="replace")
        rows = re.split(r"(?m)^\|-", text)
        current = None
        for row in rows:
            m = re.search(r"ID::(\d+)", row)
            if m:
                current = m.group(1)
            if not current:
                continue
            races = [x.strip() for x in re.findall(
                r"\{\{简单比赛\|日文名=([^}]+)\}\}", row)]
            if not races:
                continue
            base = current[:4]
            entry = characters.setdefault(base, {"costume_ids": [], "races": []})
            if current not in entry["costume_ids"]:
                entry["costume_ids"].append(current)
            for name in races:
                if name and name not in entry["races"]:
                    entry["races"].append(name)

    for base, ids in EXACT.items():
        entry = characters.setdefault(base, {"costume_ids": [], "races": []})
        entry["priority_race_ids"] = ids

    payload = {
        "schema_version": "uma.hidden_events.v1",
        "source": {
            "url": SOURCE_URL,
            "raw_files": [str(p.relative_to(ROOT)).replace("\\", "/") for p in WIKI_FILES],
            "note": NOTE,
        },
        "characters": dict(sorted(characters.items())),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"characters: {len(characters)}  written: {OUT}")
    for base in ("1068",):
        print(base, json.dumps(characters.get(base), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
