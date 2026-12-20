"""纯逻辑自动点技能规划引擎（无设备依赖，离线 100% 可单测）。

核心职责：
- 接收当前可用技能 Pt、扫描到的可学技能行列表、用户技能策略配置 (`skill_config`) 与马娘适性；
- 按四档优先级计算最优购买清单：
  1. 必点技能 (`must_buy`)
  2. 优先技能 (`priority_buy`，支持手工顺序 / 便宜优先 / 性价比优先)
  3. 剩余 Pt 自动扫尾 (`value_per_pt` / `cheapest_first` / `none`，自动过滤不合适性)
  4. 黑名单 (`blacklist`，绝不购买)
- 自动处理金技能/双圈 `◎` 与下位白技能/单圈 `○` 的打包总价计算与先下位后上位顺序。
- 支持终局模式 (`phase="final"`) 与育成中盘模式 (`phase="mid"`)。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from app.core.skill_catalog import SkillCatalog, get_default_catalog, normalize_skill_text
from app.core.skill_config import normalize_skill_config

# UmaAi / state.json 里的 10 项适性索引映射（grass/dirt + 4 距离 + 4 跑法）
# proper: [草, 泥, 短, 英, 中, 长, 逃, 先, 差, 追]，等级 >= 6 表示 A(6) 或 S(7)
_DIST_PROPER_MAP = {2: "short", 3: "mile", 4: "middle", 5: "long"}
_STYLE_PROPER_MAP = {6: "leader", 7: "front", 8: "betweener", 9: "chaser"}
_APT_GRADE_GOOD = {"S", "A", "s", "a", 7, 6}


@dataclass
class ObservedSkillRow:
    """从技能页扫描得到的一条技能行观测信息。"""

    name: str
    cost: int | None
    acquired: bool = False
    plus_available: bool = True
    discount_pct: int = 0
    rarity_hint: str | None = None
    page_index: int = 0
    row_index: int = 0
    ocr_raw: str = ""
    confidence: float = 1.0


@dataclass
class PlannedPurchase:
    """规划出的单个技能购买动作（按最终点击顺序排列）。"""

    name: str
    cost: int
    tier: str  # "must" | "priority" | "auto" | "lower_prereq"
    discount_pct: int
    eval_score: int
    value_ratio: float
    reason: str
    bundled_for: str | None = None
    page_index: int = 0
    row_index: int = 0


@dataclass
class SkillPlan:
    phase: str
    available_pt: int
    spent_pt: int
    remaining_pt: int
    selected: list[PlannedPurchase] = field(default_factory=list)
    skipped: list[dict[str, Any]] = field(default_factory=list)
    summary_lines: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "phase": self.phase,
            "available_pt": self.available_pt,
            "spent_pt": self.spent_pt,
            "remaining_pt": self.remaining_pt,
            "selected": [
                {
                    "name": p.name,
                    "cost": p.cost,
                    "tier": p.tier,
                    "discount_pct": p.discount_pct,
                    "eval_score": p.eval_score,
                    "value_ratio": round(p.value_ratio, 3),
                    "reason": p.reason,
                    "bundled_for": p.bundled_for,
                }
                for p in self.selected
            ],
            "skipped": list(self.skipped),
            "summary_lines": list(self.summary_lines),
        }


def extract_good_aptitudes(
    aptitudes: Mapping[str, Any] | Sequence[int] | None,
    *,
    preferred_distances: Sequence[str] = (),
    preferred_styles: Sequence[str] = (),
) -> tuple[set[str], set[str]]:
    """提取当前马娘适用的距离集合与跑法集合；若用户显式覆写则优先采用覆写。"""
    good_dists = {str(x).lower() for x in preferred_distances if x}
    good_styles = {str(x).lower() for x in preferred_styles if x}

    if isinstance(aptitudes, (list, tuple)) and len(aptitudes) >= 10:
        if not good_dists:
            for idx, key in _DIST_PROPER_MAP.items():
                if aptitudes[idx] in _APT_GRADE_GOOD:
                    good_dists.add(key)
        if not good_styles:
            for idx, key in _STYLE_PROPER_MAP.items():
                if aptitudes[idx] in _APT_GRADE_GOOD:
                    good_styles.add(key)
    elif isinstance(aptitudes, Mapping):
        if not good_dists:
            for key in ("short", "mile", "middle", "long"):
                if aptitudes.get(key) in _APT_GRADE_GOOD:
                    good_dists.add(key)
            # 兼容中文键名
            for cn, en in (("短距离", "short"), ("英里", "mile"), ("中距离", "middle"), ("长距离", "long")):
                if aptitudes.get(cn) in _APT_GRADE_GOOD:
                    good_dists.add(en)
        if not good_styles:
            for key in ("leader", "front", "betweener", "chaser"):
                if aptitudes.get(key) in _APT_GRADE_GOOD:
                    good_styles.add(key)
            for cn, en in (("领跑", "leader"), ("逃", "leader"), ("跟前", "front"), ("先", "front"), ("居中", "betweener"), ("差", "betweener"), ("后追", "chaser"), ("追", "chaser")):
                if aptitudes.get(cn) in _APT_GRADE_GOOD:
                    good_styles.add(en)

    return good_dists, good_styles


def _aptitude_matches(
    entry: Mapping[str, Any] | None,
    good_dists: set[str],
    good_styles: set[str],
) -> tuple[bool, str]:
    if not entry:
        return True, ""
    dists = [str(d).lower() for d in (entry.get("distance") or ["any"]) if d]
    styles = [str(s).lower() for s in (entry.get("style") or ["any"]) if s]
    if good_dists and dists and "any" not in dists:
        if not any(d in good_dists for d in dists):
            return False, f"距离不符({','.join(dists)})"
    if good_styles and styles and "any" not in styles:
        if not any(s in good_styles for s in styles):
            return False, f"跑法不符({','.join(styles)})"
    return True, ""


def _compute_value_ratio(entry: Mapping[str, Any] | None, cost: int, discount_pct: int) -> tuple[int, float]:
    if cost <= 0:
        return 0, 0.0
    rarity = str((entry or {}).get("rarity") or "normal")
    eval_score = int((entry or {}).get("eval_score") or (508 if rarity == "gold" else 217))
    rarity_mult = 1.08 if rarity in ("gold", "evolved") else 1.0
    discount_mult = 1.0 + max(0, min(40, discount_pct)) / 200.0
    ratio = (eval_score * rarity_mult * discount_mult) / float(cost)
    return eval_score, ratio


def plan_skill_purchases(
    available_pt: int,
    observed_rows: Sequence[ObservedSkillRow | Mapping[str, Any]],
    raw_config: Mapping[str, Any] | None = None,
    *,
    phase: str = "final",
    aptitudes: Mapping[str, Any] | Sequence[int] | None = None,
    catalog: SkillCatalog | None = None,
) -> SkillPlan:
    """根据当前技能页观测结果与策略配置生成最终购买计划。"""
    cfg = normalize_skill_config(dict(raw_config) if raw_config else {})
    cat = catalog or get_default_catalog()
    avail = max(0, int(available_pt))
    is_mid = phase == "mid"

    # 归一化观测行，并用目录绑定唯一标准名
    by_name: dict[str, tuple[ObservedSkillRow, dict[str, Any] | None]] = {}
    acquired_names: set[str] = set()
    skipped: list[dict[str, Any]] = []

    for raw in observed_rows:
        row = (
            raw
            if isinstance(raw, ObservedSkillRow)
            else ObservedSkillRow(
                name=str(raw.get("name") or ""),
                cost=raw.get("cost"),
                acquired=bool(raw.get("acquired", False)),
                plus_available=bool(raw.get("plus_available", True)),
                discount_pct=int(raw.get("discount_pct") or 0),
                rarity_hint=raw.get("rarity_hint"),
                page_index=int(raw.get("page_index") or 0),
                row_index=int(raw.get("row_index") or 0),
                ocr_raw=str(raw.get("ocr_raw") or raw.get("name") or ""),
                confidence=float(raw.get("confidence", 1.0)),
            )
        )
        matched = cat.resolve_ocr(row.name, rarity_hint=row.rarity_hint, cost_hint=row.cost)
        if matched is None:
            skipped.append({"name": row.name or row.ocr_raw, "reason": "unrecognized_ocr"})
            continue
        entry = matched["skill"]
        std_name = entry["name"]
        row = ObservedSkillRow(
            name=std_name,
            cost=row.cost if row.cost is not None else (int(entry.get("base_cost") or 0) or None),
            acquired=row.acquired,
            plus_available=row.plus_available,
            discount_pct=max(0, min(40, int(row.discount_pct or 0))),
            rarity_hint=entry.get("rarity"),
            page_index=row.page_index,
            row_index=row.row_index,
            ocr_raw=row.ocr_raw or row.name,
            confidence=matched["confidence"],
        )
        if row.acquired:
            acquired_names.add(std_name)
            continue
        if row.cost is None or row.cost <= 0:
            skipped.append({"name": std_name, "reason": "missing_cost"})
            continue
        # 去重：若滚屏重叠出现同一技能，保留置信度更高/更靠前的记录
        prev = by_name.get(std_name)
        if prev is None or row.confidence > prev[0].confidence:
            by_name[std_name] = (row, entry)

    # 将用户配置的必点 / 优先 / 黑名单也映射到标准名，兼容简繁输入
    def _norm_cfg_names(names: Sequence[str]) -> list[str]:
        res: list[str] = []
        seen: set[str] = set()
        for n in names:
            ent = cat.get(n)
            std = ent["name"] if ent else n.strip()
            if std and std not in seen:
                seen.add(std)
                res.append(std)
        return res

    blacklist_set = set(_norm_cfg_names(cfg["blacklist"]))
    must_list = [n for n in _norm_cfg_names(cfg["must_buy"]) if n not in blacklist_set]
    prio_list = [n for n in _norm_cfg_names(cfg["priority_buy"]) if n not in blacklist_set and n not in set(must_list)]

    good_dists, good_styles = extract_good_aptitudes(
        aptitudes,
        preferred_distances=cfg["preferred_distances"],
        preferred_styles=cfg["preferred_styles"],
    )

    budget = avail - (cfg["mid_career_reserve_pt"] if is_mid else 0)
    if budget < 0:
        budget = 0

    selected: list[PlannedPurchase] = []
    chosen_names: set[str] = set()
    spent = 0

    def _build_bundle(target_name: str) -> tuple[list[tuple[str, ObservedSkillRow, dict[str, Any] | None]], int] | None:
        """构造 target 及其未学下位前置技能的有序购买包；若缺少必买前置或含黑名单则返回 None。"""
        if target_name in chosen_names or target_name in acquired_names:
            return None
        if target_name not in by_name or target_name in blacklist_set:
            return None
        t_row, t_ent = by_name[target_name]
        items: list[tuple[str, ObservedSkillRow, dict[str, Any] | None]] = []

        if cfg["bundle_lower_for_upper"]:
            lowers = cat.get_lower_chain(target_name)
            for low_name in lowers:
                if low_name in acquired_names or low_name in chosen_names:
                    continue
                if low_name in blacklist_set:
                    return None
                if low_name in by_name:
                    l_row, l_ent = by_name[low_name]
                    items.append((low_name, l_row, l_ent))
        items.append((target_name, t_row, t_ent))
        total_cost = sum(int(r.cost or 0) for _, r, _ in items)
        return items, total_cost

    def _try_buy(target_name: str, tier: str, reason: str) -> bool:
        nonlocal budget, spent
        if is_mid and len(selected) >= cfg["max_mid_buys_per_trigger"]:
            return False
        bundle = _build_bundle(target_name)
        if bundle is None:
            return False
        items, total_cost = bundle
        if is_mid:
            t_row = items[-1][1]
            if cfg["mid_career_min_discount"] > 0 and t_row.discount_pct < cfg["mid_career_min_discount"]:
                skipped.append(
                    {
                        "name": target_name,
                        "reason": f"mid_discount_below_{cfg['mid_career_min_discount']}",
                        "discount_pct": t_row.discount_pct,
                    }
                )
                return False
        if total_cost > budget:
            skipped.append(
                {
                    "name": target_name,
                    "reason": "insufficient_pt",
                    "need_pt": total_cost,
                    "budget_left": budget,
                }
            )
            return False
        if is_mid and len(selected) + len(items) > cfg["max_mid_buys_per_trigger"]:
            return False

        for idx, (nm, row, ent) in enumerate(items):
            c = int(row.cost or 0)
            ev, ratio = _compute_value_ratio(ent, c, row.discount_pct)
            is_prereq = idx < len(items) - 1
            selected.append(
                PlannedPurchase(
                    name=nm,
                    cost=c,
                    tier="lower_prereq" if is_prereq else tier,
                    discount_pct=row.discount_pct,
                    eval_score=ev,
                    value_ratio=ratio,
                    reason=(f"为上位「{target_name}」补前置" if is_prereq else reason),
                    bundled_for=(target_name if is_prereq else None),
                    page_index=row.page_index,
                    row_index=row.row_index,
                )
            )
            chosen_names.add(nm)
            budget -= c
            spent += c
        return True

    # === 档位 ①：必点技能（严格按手工顺序） ===
    for nm in must_list:
        _try_buy(nm, "must", "① 必点技能")

    # === 档位 ②：优先技能 ===
    prio_candidates = [nm for nm in prio_list if nm in by_name and nm not in chosen_names]
    if cfg["priority_sort_mode"] == "cheapest":
        prio_candidates.sort(
            key=lambda nm: (
                (_build_bundle(nm)[1] if _build_bundle(nm) else 99999),
                -_compute_value_ratio(by_name[nm][1], int(by_name[nm][0].cost or 1), by_name[nm][0].discount_pct)[0],
            )
        )
    elif cfg["priority_sort_mode"] == "value":
        def _prio_val_key(nm: str) -> float:
            b = _build_bundle(nm)
            if not b:
                return -1.0
            _, tc = b
            row, ent = by_name[nm]
            _, ratio = _compute_value_ratio(ent, max(1, tc), row.discount_pct)
            return ratio

        prio_candidates.sort(key=_prio_val_key, reverse=True)

    for nm in prio_candidates:
        _try_buy(nm, "priority", f"② 优先技能({cfg['priority_sort_mode']})")

    # === 档位 ③：终局自动按价格/性价比扫尾 ===
    if not is_mid and cfg["auto_fill_mode"] != "none" and budget > 0:
        # 多轮贪心：每次重新评估未选技能（因为买完白技能后，上位金技能边际成本会立刻下降！）
        for _ in range(len(by_name) + 1):
            if budget <= 0:
                break
            cands: list[tuple[float, int, str, str]] = []
            for nm, (row, ent) in by_name.items():
                if nm in chosen_names or nm in acquired_names or nm in blacklist_set:
                    continue
                if cfg["filter_by_aptitude"]:
                    ok_apt, why = _aptitude_matches(ent, good_dists, good_styles)
                    if not ok_apt:
                        continue
                b = _build_bundle(nm)
                if b is None:
                    continue
                items, tc = b
                if tc > budget or tc <= 0:
                    continue
                ev, ratio = _compute_value_ratio(ent, tc, row.discount_pct)
                # 若打包了多级（如白+金），用组合总评分衡量整体性价比
                if len(items) > 1:
                    ev_sum = sum(
                        int((e or {}).get("eval_score") or 217)
                        for _, _, e in items
                    )
                    rarity = str((ent or {}).get("rarity") or "normal")
                    ratio = (ev_sum * (1.08 if rarity == "gold" else 1.0) * (1.0 + row.discount_pct / 200.0)) / float(tc)
                if cfg["min_eval_value_ratio"] > 0 and ratio < cfg["min_eval_value_ratio"]:
                    continue
                if cfg["auto_fill_mode"] == "cheapest_first":
                    sort_key = -float(tc) + (ev / 100000.0)
                    reason = f"③ 便宜优先({tc}Pt)"
                else:
                    sort_key = ratio
                    reason = f"③ 性价比优先({ratio:.2f}分/Pt, {tc}Pt)"
                cands.append((sort_key, -tc, nm, reason))

            if not cands:
                break
            cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
            _, _, best_nm, best_reason = cands[0]
            if not _try_buy(best_nm, "auto", best_reason):
                break

    # 记录被黑名单/适性跳过的条目以便日志透明展示
    for nm, (row, ent) in by_name.items():
        if nm in chosen_names:
            continue
        if nm in blacklist_set:
            skipped.append({"name": nm, "reason": "blacklisted"})
        elif not is_mid and cfg["filter_by_aptitude"]:
            ok_apt, why = _aptitude_matches(ent, good_dists, good_styles)
            if not ok_apt:
                skipped.append({"name": nm, "reason": why})

    remaining = max(0, avail - spent)
    summary_lines = [
        f"[skill-plan] phase={phase} 可用Pt={avail} 计划花费={spent} 剩余={remaining} 拟购={len(selected)}个"
    ]
    for idx, item in enumerate(selected, 1):
        disc = f" -{item.discount_pct}%" if item.discount_pct else ""
        summary_lines.append(
            f"  {idx:02d}. [{item.tier}] {item.name} ({item.cost}Pt{disc}) — {item.reason}"
        )

    return SkillPlan(
        phase=phase,
        available_pt=avail,
        spent_pt=spent,
        remaining_pt=remaining,
        selected=selected,
        skipped=skipped,
        summary_lines=summary_lines,
    )
