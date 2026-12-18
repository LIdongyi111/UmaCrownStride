"""UAF 商量方案选择（20 分门槛，防止为极小分差浪费两次商量）。"""

from __future__ import annotations

SINGLE = ("蓝->红", "蓝->黄", "红->蓝", "红->黄", "黄->蓝", "黄->红")
DOUBLE = ("全蓝", "全红", "全黄")
NONE = "无"
MARGIN = 20


def average_scores(panels: list, action: str) -> dict[str, float]:
    acc: dict[str, list[float]] = {}
    for p in panels:
        for row in getattr(p, "rows", []) or []:
            val = row.get("stats", {}).get(action)
            if val is None:
                continue
            acc.setdefault(row["consult"], []).append(float(val))
    return {k: sum(v) / len(v) for k, v in acc.items() if v}


def decide(
    panels: list,
    action: str | None,
    margin: int = MARGIN,
    left: int | None = None,
) -> dict:
    if not action:
        return {"consult": NONE, "scores": {}, "reason": "没有推荐动作", "pairs_hint": 0}

    scores = average_scores(panels, action)
    if not scores:
        return {"consult": NONE, "scores": {}, "reason": "面板里没有相谈表", "pairs_hint": 0}

    single = {k: v for k, v in scores.items() if k in SINGLE or k == NONE}
    double = {k: v for k, v in scores.items() if k in DOUBLE}
    best1 = max(single.items(), key=lambda kv: kv[1]) if single else None
    best2 = max(double.items(), key=lambda kv: kv[1]) if double else None

    if best2 is not None and left is not None and left < 2:
        best2 = None

    if best2 is None:
        pick, why = best1, "没有可行的两次方案"
    elif best1 is None:
        pick, why = best2, "没有可行的一次方案"
    else:
        gap = best2[1] - best1[1]
        if gap >= margin:
            pick, why = best2, f"两次方案多赚 {gap:.1f} 分（≥{margin}）"
        else:
            pick, why = best1, f"两次方案只多赚 {gap:.1f} 分（<{margin}），不值得多花一次"

    if pick is None:
        return {"consult": NONE, "scores": scores, "reason": "没有可行方案", "pairs_hint": 0}
    name, value = pick
    if name == NONE or value <= 0:
        return {
            "consult": NONE,
            "scores": scores,
            "reason": f"最高的是「{name}」{value:.1f} 分，不值得改色",
            "pairs_hint": 0,
        }
    pairs_hint = 2 if name in DOUBLE else 1
    return {
        "consult": name,
        "scores": scores,
        "reason": f"选「{name}」（{action} {value:.1f} 分）：{why}",
        "pairs_hint": pairs_hint,
    }


def format_scores(scores: dict[str, float]) -> str:
    order = [NONE, *SINGLE, *DOUBLE]
    bits = [f"{k}:{scores[k]:.0f}" for k in order if k in scores]
    return " ".join(bits)
