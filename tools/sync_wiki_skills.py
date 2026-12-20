"""同步 BWiki 赛马娘简中技能全集到本地 `data/cn_skills.json`。

支持两种数据来源：
1. `--from-maauma <dir>`：直接从本地 MaaUma 已整理好的 BWiki 技能数据包提取并归一化（离线秒级完成）；
2. `--from-wiki`：直接请求 BWiki MediaWiki API (`https://wiki.biligame.com/umamusume/api.php`)
   增量拉取最新简中技能并合并进 `data/cn_skills.json`。

用法示例：
  python tools/sync_wiki_skills.py --from-maauma "G:\\QQ文件\\maauma-base-0.4.25-windows-x64\\backend\\data\\skills\\cn-20260916"
  python tools/sync_wiki_skills.py --from-wiki
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "data" / "cn_skills.json"
DEFAULT_MAAUMA_DIR = Path(
    r"G:\QQ文件\maauma-base-0.4.25-windows-x64\backend\data\skills\cn-20260916"
)
BWIKI_API = "https://wiki.biligame.com/umamusume/api.php"

_RARITY_MAP = {
    "normal": "normal",
    "gold": "gold",
    "evolved": "evolved",
    "unique": "unique",
    "普通·继承": "inherited",
    "inherited": "inherited",
    "story": "story",
}


def _strip_cn_prefix(val: str) -> str:
    s = str(val or "").strip()
    return s[3:] if s.startswith("cn:") else s


def _clean_list(vals: Any) -> list[str]:
    if not isinstance(vals, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for v in vals:
        s = _strip_cn_prefix(v)
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _as_int(v: Any, default: int = 0) -> int:
    try:
        if v is None or v == "":
            return default
        return int(round(float(v)))
    except (TypeError, ValueError):
        return default


def build_from_maauma(src_dir: Path) -> dict[str, Any]:
    planner_path = src_dir / "cn_skill_planner_catalog.json"
    resolver_path = src_dir / "cn_skill_resolver_catalog.json"
    if not planner_path.is_file():
        raise FileNotFoundError(f"未找到 {planner_path}")

    planner_doc = json.loads(planner_path.read_text(encoding="utf-8"))
    resolver_by_id: dict[str, dict[str, Any]] = {}
    if resolver_path.is_file():
        resolver_doc = json.loads(resolver_path.read_text(encoding="utf-8"))
        for item in resolver_doc.get("skills") or []:
            sid = str(item.get("skill_id") or "").strip()
            if sid:
                resolver_by_id[sid] = item

    by_name: dict[str, dict[str, Any]] = {}

    for raw in planner_doc.get("skills") or []:
        sid = str(raw.get("skill_id") or "").strip()
        name = str(raw.get("name_zh_cn") or _strip_cn_prefix(sid)).strip()
        if not name:
            continue

        res = resolver_by_id.get(sid) or {}
        know = raw.get("knowledge") or {}
        ext = raw.get("external_truth") or {}
        cond = raw.get("conditions") or {}
        rel = raw.get("relations") or {}

        rarity_raw = str(raw.get("rarity") or "normal").strip()
        rarity = _RARITY_MAP.get(rarity_raw, "normal")

        base_cost = _as_int(raw.get("base_cost"), 0)
        upgrade_cost = _as_int(know.get("upgrade_cost"), 0)
        total_cost = _as_int(know.get("total_cost"), 0)
        eval_score = _as_int(know.get("evaluation_score"), 0)
        if eval_score <= 0:
            eval_score = 508 if rarity == "gold" else (217 if rarity == "normal" else 180)

        aliases: list[str] = []
        for cand in [
            name,
            *(res.get("aliases") or []),
            *(res.get("ocr_aliases") or []),
        ]:
            c = str(cand or "").strip()
            if c and c not in aliases:
                aliases.append(c)

        desc = str(know.get("description") or res.get("description") or "").strip()
        desc_short = re.sub(r"\s+", " ", desc)

        # 提取细粒度多分类标签：速度 / 加速 / 回复 / 绿技能 / 切换跑道 / 妨害
        cats: list[str] = []
        raw_type = str(raw.get("type") or "speed").strip()
        type_raw_str = str(know.get("type_raw") or "")
        effects = know.get("effects") if isinstance(know.get("effects"), list) else []

        def _add_cat(c: str) -> None:
            if c and c not in cats:
                cats.append(c)

        for ef in effects:
            if not isinstance(ef, dict):
                continue
            ek = str(ef.get("kind") or "").lower()
            etr = str(ef.get("type_raw") or "")
            if ek in ("speed", "instant_speed"):
                _add_cat("speed")
            elif ek == "acceleration":
                _add_cat("acceleration")
            elif ek == "stamina_recovery":
                _add_cat("recovery")
            elif ek == "passive":
                _add_cat("green")
            elif ek == "debuff" or "妨害" in etr:
                _add_cat("debuff")
            elif ek == "lateral_speed" or "横向" in etr or "切换跑道" in etr:
                _add_cat("lane")
            elif ek == "vision" or "视野" in etr:
                _add_cat("green")

        if "横向" in type_raw_str or "切换跑道" in type_raw_str or "切换跑道" in desc_short or "改变跑道" in desc_short:
            _add_cat("lane")
        if "妨害" in type_raw_str or raw_type == "debuff":
            _add_cat("debuff")
        if raw_type == "green":
            _add_cat("green")
        if not cats:
            _add_cat(raw_type if raw_type in ("speed", "acceleration", "recovery", "green", "debuff", "lane") else "speed")

        # 若该技能核心就是横向/切换跑道（且不含主速度/加速/回复/妨害），把主 type 设为 lane
        primary_type = "lane" if ("lane" in cats and len(cats) == 1) else raw_type

        entry = {
            "id": str(ext.get("db_id") or know.get("db_id") or sid),
            "name": name,
            "type": primary_type,
            "categories": cats,
            "rarity": rarity,
            "base_cost": base_cost,
            "upgrade_cost": upgrade_cost,
            "total_cost": total_cost,
            "eval_score": eval_score,
            "distance": [str(x) for x in (cond.get("distance") or ["any"]) if x],
            "style": [str(x) for x in (cond.get("style") or ["any"]) if x],
            "lower": _clean_list(rel.get("lower")),
            "upper": _clean_list(rel.get("upper")),
            "supersedes": _clean_list(rel.get("supersedes")),
            "evolves_from": _clean_list(rel.get("evolves_from")),
            "desc": desc_short,
            "aliases": aliases,
        }

        prev = by_name.get(name)
        if prev is None:
            by_name[name] = entry
        else:
            # 技能页可购买的是「继承固有」(base_cost=200) 而非自带固有 (base_cost=0)：
            # 优先保留可购版本，同时合并别名与更完整的描述。
            prefer_new = (entry["base_cost"] > prev["base_cost"]) or (
                entry["rarity"] == "inherited" and prev["rarity"] == "unique"
            )
            winner, loser = (entry, prev) if prefer_new else (prev, entry)
            merged_aliases = list(winner["aliases"])
            for a in loser["aliases"]:
                if a not in merged_aliases:
                    merged_aliases.append(a)
            winner["aliases"] = merged_aliases
            if not winner["desc"] and loser["desc"]:
                winner["desc"] = loser["desc"]
            by_name[name] = winner

    skills_out = list(by_name.values())

    # 排序：先按可学技能（有价格或普通/金/继承）在前，再按稀有度与名称
    rarity_order = {"gold": 0, "normal": 1, "inherited": 2, "evolved": 3, "unique": 4, "story": 5}
    skills_out.sort(key=lambda x: (rarity_order.get(x["rarity"], 9), x["name"]))

    return {
        "schema_version": "crownstride.cn_skills.v1",
        "source": "https://wiki.biligame.com/umamusume/api.php",
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(skills_out),
        "skills": skills_out,
    }


def _bwiki_query(params: dict[str, str], timeout: int = 20) -> dict[str, Any]:
    q = urllib.parse.urlencode({"format": "json", **params})
    req = urllib.request.Request(
        f"{BWIKI_API}?{q}",
        headers={"User-Agent": "CrownStride-SkillSync/1.0 (+https://wiki.biligame.com/umamusume/)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def sync_from_bwiki(existing_path: Path, *, max_new: int = 500) -> dict[str, Any]:
    """从 BWiki「简中技能」分类增量拉取尚未入库的新技能并合并。"""
    if existing_path.is_file():
        doc = json.loads(existing_path.read_text(encoding="utf-8"))
        skills = list(doc.get("skills") or [])
    else:
        skills = []

    by_name = {s["name"]: s for s in skills if isinstance(s, dict) and s.get("name")}
    titles: list[str] = []
    cmcontinue = ""
    while len(titles) < 3000:
        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": "Category:简中技能",
            "cmlimit": "500",
        }
        if cmcontinue:
            params["cmcontinue"] = cmcontinue
        data = _bwiki_query(params)
        members = (data.get("query") or {}).get("categorymembers") or []
        for m in members:
            t = str(m.get("title") or "").strip()
            if t.startswith("简/"):
                titles.append(t)
        cmcontinue = (data.get("continue") or {}).get("cmcontinue") or ""
        if not cmcontinue:
            break

    missing = [t for t in titles if t[2:].strip() not in by_name][:max_new]
    added = 0
    # 批量按 25 条读取 wikitext 解析基础信息
    for idx in range(0, len(missing), 25):
        batch = missing[idx : idx + 25]
        data = _bwiki_query(
            {
                "action": "query",
                "prop": "revisions",
                "rvprop": "content",
                "rvslots": "main",
                "titles": "|".join(batch),
            }
        )
        pages = ((data.get("query") or {}).get("pages") or {}).values()
        for pg in pages:
            title = str(pg.get("title") or "")
            if not title.startswith("简/"):
                continue
            name = title[2:].strip()
            if not name or name in by_name:
                continue
            revs = pg.get("revisions") or []
            wt = ""
            if revs:
                wt = str(((revs[0].get("slots") or {}).get("main") or {}).get("*") or revs[0].get("*") or "")

            def _field(key: str) -> str:
                m = re.search(rf"\|\s*{re.escape(key)}\s*=\s*([^\n|}}]+)", wt)
                return m.group(1).strip() if m else ""

            rar_text = _field("稀有度")
            rarity = "gold" if ("金" in rar_text or "传说" in rar_text) else ("evolved" if "进化" in rar_text else ("unique" if "固有" in rar_text else "normal"))
            type_text = _field("类型") or _field("分类")
            stype = (
                "recovery"
                if ("回复" in type_text or "体力" in type_text)
                else ("acceleration" if "加速" in type_text else ("green" if "被动" in type_text or "绿" in type_text else ("debuff" if "妨碍" in type_text or "红" in type_text else "speed")))
            )
            cost = _as_int(re.sub(r"\D+", "", _field("基础PT") or _field("PT")), 0)
            ev_score = _as_int(re.sub(r"\D+", "", _field("评价分") or _field("评分")), 508 if rarity == "gold" else 217)
            desc = re.sub(r"<[^>]+>|\[\[|\]\]", "", _field("简中描述") or _field("描述")).strip()

            entry = {
                "id": f"bwiki:{name}",
                "name": name,
                "type": stype,
                "rarity": rarity,
                "base_cost": cost,
                "upgrade_cost": 0,
                "total_cost": cost,
                "eval_score": ev_score,
                "distance": ["any"],
                "style": ["any"],
                "lower": [],
                "upper": [],
                "supersedes": [],
                "evolves_from": [],
                "desc": desc,
                "aliases": [name],
            }
            by_name[name] = entry
            added += 1

    all_skills = list(by_name.values())
    rarity_order = {"gold": 0, "normal": 1, "inherited": 2, "evolved": 3, "unique": 4, "story": 5}
    all_skills.sort(key=lambda x: (rarity_order.get(x.get("rarity", "normal"), 9), x.get("name", "")))
    print(f"[sync_wiki_skills] BWiki 分类扫描 {len(titles)} 条，新增合并 {added} 条，总计 {len(all_skills)} 条")
    return {
        "schema_version": "crownstride.cn_skills.v1",
        "source": BWIKI_API,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(all_skills),
        "skills": all_skills,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="同步 BWiki 简中技能库到 data/cn_skills.json")
    ap.add_argument("--from-maauma", type=str, default=None, help="本地 MaaUma cn_skill_* 目录路径")
    ap.add_argument("--from-wiki", action="store_true", help="直接从 BWiki API 增量拉取新技能")
    ap.add_argument("--out", type=str, default=str(OUT_PATH), help="输出 JSON 路径")
    args = ap.parse_args(argv)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if args.from_wiki:
        doc = sync_from_bwiki(out_path)
    else:
        src = Path(args.from_maauma) if args.from_maauma else DEFAULT_MAAUMA_DIR
        doc = build_from_maauma(src)

    tmp = out_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out_path)
    print(f"[ok] 已写入 {doc['count']} 条技能 → {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
