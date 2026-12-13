"""从 UmaAi 的「相谈」表里挑商量方案，并对蒙特卡洛的抽样噪声做多次采样。

用户 2026-12-13 定的口径：
  · 以**蒙特卡洛推荐的动作**为准（本模块只决定「相谈怎么改」）；
  · 那条动作在每行相谈里的分数 = 改色后该训练的收益；
  · **一次商量**（X->Y）和**两次商量**（全X）比，领先不足 MARGIN 分就只用一次；
  · 「无」（不改色）也当成一个 0 次候选：它最高就什么都不做。

为什么需要这个：实测同一份状态连问两次 UmaAi，蒙特卡洛会给出不同建议
（一次 全蓝 163 vs 蓝->黄 157，另一次 蓝->黄 170 vs 全蓝 151）——
它是有随机抽样的，6 分的差距完全在噪声里，单次结果不能当准。
所以外部可传多块 Panel 进来，这里按「相谈 × 动作」求平均再比。
"""

from __future__ import annotations

SINGLE = ("蓝->红", "蓝->黄", "红->蓝", "红->黄", "黄->蓝", "黄->红")
DOUBLE = ("全蓝", "全红", "全黄")
NONE = "无"
MARGIN = 20          # 两次商量必须比一次商量多赚这么多分，才值得多花一次


def average_scores(panels: list, action: str) -> dict[str, float]:
    """把多块面板里「action 那一列」的分数按相谈方案求平均（None 的跳过）。"""
    acc: dict[str, list[float]] = {}
    for p in panels:
        for row in getattr(p, "rows", []) or []:
            val = row.get("stats", {}).get(action)
            if val is None:
                continue
            acc.setdefault(row["consult"], []).append(float(val))
    return {k: sum(v) / len(v) for k, v in acc.items() if v}


def decide(panels: list, action: str | None,
           margin: int = MARGIN, left: int | None = None) -> dict:
    """返回 {"consult", "scores", "reason", "pairs_hint"}。

    consult 为 "无" 表示不做商量；pairs_hint 是「需要几次商量」（1 或 2）。
    """
    if not action:
        return {"consult": NONE, "scores": {}, "reason": "没有推荐动作", "pairs_hint": 0}

    scores = average_scores(panels, action)
    if not scores:
        return {"consult": NONE, "scores": {}, "reason": "面板里没有相谈表", "pairs_hint": 0}

    single = {k: v for k, v in scores.items() if k in SINGLE or k == NONE}
    double = {k: v for k, v in scores.items() if k in DOUBLE}
    best1 = max(single.items(), key=lambda kv: kv[1]) if single else None
    best2 = max(double.items(), key=lambda kv: kv[1]) if double else None

    # 商量次数不够就别选两次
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
        return {"consult": NONE, "scores": scores,
                "reason": f"最高的是「{name}」{value:.1f} 分，不值得改色", "pairs_hint": 0}
    pairs_hint = 2 if name in DOUBLE else 1
    return {"consult": name, "scores": scores,
            "reason": f"选「{name}」（{action} {value:.1f} 分）：{why}", "pairs_hint": pairs_hint}


def format_scores(scores: dict[str, float]) -> str:
    order = [NONE, *SINGLE, *DOUBLE]
    bits = [f"{k}:{scores[k]:.0f}" for k in order if k in scores]
    return " ".join(bits)
