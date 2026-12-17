"""把 biligame 的赛程页合并进赛程库。

用户 2026-12-15 选择：
- 现有 MaaUma 401 场（48 场 G1）做赛程/等级/场地/距离/日期权威；
- wiki 只补中文名、第一名粉丝奖励、参加所需粉丝数、备注/属性。

随后发现「繁中比赛」页（台服用的繁体中文）比简中页更全：
- 简中比赛：281 行，匹配 244 行，G1 只覆盖 43/48（缺 5 场泥地 G1）；
- 繁中比赛：310 行，匹配 260 行，**48/48 场 G1 全覆盖**，且有繁中赛名/粉丝奖励。
因此本脚本以繁中页为主补 `name_tw` / `name_cn` / 粉丝奖励；简中页保留用于补
`name_simplified`（没有繁中名的场次可作中文名兜底）。赛程/等级/场地/距离仍以 401 场为准，
额外把 wiki 的等级/场地/距离存成 wiki_* 字段供审计，不覆盖权威字段。

用法：
    python tools/build_race_kb.py          # 读两个 wiki 页，原地写 race_catalog.json 的补充字段
    python tools/build_race_kb.py --check  # 只打印匹配统计，不写盘
"""

from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

ROOT = Path(r"F:\UmaAuto")
CATALOG = ROOT / "data" / "races" / "race_catalog.json"
WIKI_SIMPLE = ROOT / "data" / "races" / "wiki_raw.html"
WIKI_TW = ROOT / "data" / "races" / "wiki_tw_raw.html"
WIKI_SIMPLE_URL = "https://wiki.biligame.com/umamusume/%E7%AE%80%E4%B8%AD%E6%AF%94%E8%B5%9B"
WIKI_TW_URL = "https://wiki.biligame.com/umamusume/%E7%B9%81%E4%B8%AD%E6%AF%94%E8%B5%9B"

YEAR_CN = {"第一年": 1, "第二年": 2, "第三年": 3}
TIME_RE = re.compile(r"(第[一二三]年),(\d{1,2})月,(前|后)")


def clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def to_int(text: str) -> int | None:
    text = (text or "").replace(",", "").replace("，", "").strip()
    m = re.search(r"\d+", text)
    return int(m.group()) if m else None


def _dates(time_text: str, fallback: str = "") -> list[dict]:
    dates = []
    for y, mo, half in TIME_RE.findall(time_text or fallback or ""):
        dates.append({"year_index": YEAR_CN[y], "month": int(mo),
                      "half": "first" if half == "前" else "second"})
    return dates


def parse_simple() -> list[dict]:
    raw = WIKI_SIMPLE.read_text(encoding="utf-8", errors="replace")
    rows = re.findall(r'<tr class="divsort".*?</tr>', raw, re.S)
    out = []
    for row in rows:
        m = re.search(r"race_rt_\d+_(\d+)_\d+", row)
        if not m:
            continue
        cells = [clean(c) for c in re.findall(r"<td>(.*?)</td>", row, re.S)]
        if len(cells) < 14:
            continue
        params = re.findall(r'data-param\d+="([^"]*)"', row)
        time_text = html.unescape(params[7]) if len(params) > 7 else ""
        out.append({
            "base_id": m.group(1),
            "name": cells[1],
            "dates": _dates(time_text, cells[2]),
            "fans_first": to_int(cells[10]),
            "fans_required": to_int(cells[11]),
            "notes": cells[12],
            "attrs": cells[13],
            "time_text": clean(time_text),
        })
    return out


def parse_tw() -> list[dict]:
    raw = WIKI_TW.read_text(encoding="utf-8", errors="replace")
    rows = re.findall(r'<tr class="divsort".*?</tr>', raw, re.S)
    out = []
    for row in rows:
        m = re.search(r"race_rt_\d+_(\d+)_\d+", row)
        if not m:
            continue
        cells = [clean(c) for c in re.findall(r"<td>(.*?)</td>", row, re.S)]
        if len(cells) < 14:
            continue
        params = re.findall(r'data-param\d+="([^"]*)"', row)
        time_text = html.unescape(params[7]) if len(params) > 7 else ""
        out.append({
            "base_id": m.group(1),
            "name": cells[1],
            "short_name": cells[2] if len(cells) > 2 else "",
            "dates": _dates(time_text, cells[3] if len(cells) > 3 else ""),
            "grade": cells[4] if len(cells) > 4 else "",
            "venue": cells[5] if len(cells) > 5 else "",
            "surface": cells[6] if len(cells) > 6 else "",
            "distance_m": to_int(cells[7]) if len(cells) > 7 else None,
            "distance_category": cells[8] if len(cells) > 8 else "",
            "direction": cells[9] if len(cells) > 9 else "",
            "track": cells[10] if len(cells) > 10 else "",
            "fans_first": to_int(cells[11]) if len(cells) > 11 else None,
            "fans_required": to_int(cells[12]) if len(cells) > 12 else None,
            "notes": cells[13] if len(cells) > 13 else "",
            "attrs": cells[14] if len(cells) > 14 else "",
            "time_text": clean(time_text),
        })
    return out


def _lookup(races: list[dict]) -> dict[tuple[str, int, int, str], list[dict]]:
    lookup: dict[tuple[str, int, int, str], list[dict]] = {}
    for r in races:
        rid = str(r.get("race_id") or "")
        parts = rid.split(".")
        if len(parts) < 5 or not parts[1].isdigit():
            continue
        ct = r.get("career_time") or {}
        if ct.get("year_index") is None or ct.get("month") is None or not ct.get("half"):
            continue
        lookup.setdefault((parts[1], int(ct["year_index"]), int(ct["month"]), ct["half"]), []).append(r)
    return lookup


def _match(wiki_rows: list[dict], lookup: dict) -> tuple[list[dict], int, int]:
    """返回 (按行匹配的列表, 匹配行数, 匹配场次); 每条 {row, races}。"""
    hits_rows = []
    pairs = 0
    for w in wiki_rows:
        hits = []
        for d in w["dates"]:
            hits.extend(lookup.get((w["base_id"], d["year_index"], d["month"], d["half"]), []))
        if hits:
            hits_rows.append({"row": w, "races": hits})
            pairs += len(hits)
    return hits_rows, len(hits_rows), pairs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    payload = json.loads(CATALOG.read_text(encoding="utf-8"))
    races = payload["races"]
    lookup = _lookup(races)
    simple = parse_simple()
    tw = parse_tw()
    simple_hits, simple_rows, simple_pairs = _match(simple, lookup)
    tw_hits, tw_rows, tw_pairs = _match(tw, lookup)

    for h in tw_hits:
        w = h["row"]
        for r in h["races"]:
            r["name_tw"] = w["name"]
            r["name_cn"] = w["name"]
            r["name_source"] = "繁中比赛"
            if w["fans_first"] is not None:
                r["fans_first"] = w["fans_first"]
            if w["fans_required"] is not None:
                r["fans_required"] = w["fans_required"]
            if w["notes"]:
                r["wiki_notes"] = w["notes"]
            if w["attrs"]:
                r["wiki_attrs"] = w["attrs"]
            for k in ("grade", "venue", "surface", "distance_m", "distance_category",
                      "direction", "track"):
                if w.get(k) not in (None, ""):
                    r[f"wiki_{k}"] = w[k]
    for h in simple_hits:
        w = h["row"]
        for r in h["races"]:
            r["name_simplified"] = w["name"]
            if not r.get("name_cn"):
                r["name_cn"] = w["name"]
                r["name_source"] = "简中比赛"
            if r.get("fans_first") is None and w["fans_first"] is not None:
                r["fans_first"] = w["fans_first"]
            if r.get("fans_required") is None and w["fans_required"] is not None:
                r["fans_required"] = w["fans_required"]
            if not r.get("wiki_notes") and w["notes"]:
                r["wiki_notes"] = w["notes"]
            if not r.get("wiki_attrs") and w["attrs"]:
                r["wiki_attrs"] = w["attrs"]

    g1_ids = {r.get("race_id") for r in races if r.get("grade") == "G1"}
    tw_g1 = {r["race_id"] for h in tw_hits for r in h["races"] if r.get("grade") == "G1"}
    simple_g1 = {r["race_id"] for h in simple_hits for r in h["races"] if r.get("grade") == "G1"}

    source = payload.setdefault("source", {})
    source["wiki_enrichment"] = {
        "primary": {
            "page": "繁中比赛",
            "url": WIKI_TW_URL,
            "raw_file": "data/races/wiki_tw_raw.html",
            "wiki_rows": len(tw),
            "matched_rows": tw_rows,
            "matched_race_instances": tw_pairs,
            "wiki_g1_instances_matched": len(tw_g1),
            "catalog_g1_instances": len(g1_ids),
            "role": "name_tw/name_cn（台服游戏名）、粉丝奖励、备注；等级/场地/距离只写 wiki_* 供审计",
        },
        "secondary": {
            "page": "简中比赛",
            "url": WIKI_SIMPLE_URL,
            "raw_file": "data/races/wiki_raw.html",
            "wiki_rows": len(simple),
            "matched_rows": simple_rows,
            "matched_race_instances": simple_pairs,
            "wiki_g1_instances_matched": len(simple_g1),
            "role": "name_simplified 兜底中文名；不覆盖繁中名",
        },
        "authority": "赛程/等级/场地/距离/日期 = MaaUma 401 场；wiki 仅补充名称/粉丝奖励/备注",
        "note": "繁中页 310 行、匹配 260 行、48/48 场 G1；简中页 281 行、匹配 244 行、43/48 场 G1。",
    }

    print(f"繁中：wiki {len(tw)} 行，匹配 {tw_rows} 行 / {tw_pairs} 场，G1 {len(tw_g1)}/{len(g1_ids)}")
    print(f"简中：wiki {len(simple)} 行，匹配 {simple_rows} 行 / {simple_pairs} 场，G1 {len(simple_g1)}/{len(g1_ids)}")
    print("G1 未被繁中覆盖：", sorted(g1_ids - tw_g1))
    if not args.check:
        CATALOG.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"written: {CATALOG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
