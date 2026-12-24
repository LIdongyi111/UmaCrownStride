#!/usr/bin/env python3
"""Head-to-head A/B model benchmark harness using UmaBench.exe.

Compares two ONNX models on identical RNG seeds, Uma, support cards, blue sparks,
and active weightConfig.json across:
  1. Pure neural network (0-step search, batched 1024 games)
  2. Real search mode (e.g., maxDepth=16, searchN=1024, 32 games)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN_DIR = ROOT / "runtime" / "umaai_bin"
BENCH_EXE = BIN_DIR / "UmaBench.exe"
SELFPLAY_CFG = BIN_DIR / "selfplayConfig.json"
DEFAULT_MODEL_A = ROOT / "runtime" / "models" / "uaf_20261221_002638.onnx"
DEFAULT_MODEL_B = BIN_DIR / "db" / "model_backup_20261221_002638.onnx"
STAT_NAMES = ["速", "耐", "力", "根", "智"]


def load_default_deck() -> dict:
    if SELFPLAY_CFG.exists():
        data = json.loads(SELFPLAY_CFG.read_text(encoding="utf-8"))
        return {
            "umaId": int(data.get("fixedUmaId", 106803)),
            "umaStars": int(data.get("fixedUmaStars", 3)),
            "cards": list(data.get("fixedCards", [301884, 301784, 301614, 301734, 301574, 301874])),
            "zhongmaBlue": list(data.get("fixedZhongmaBlue", [2, 2, 2, 0, 0])),
        }
    return {
        "umaId": 106803,
        "umaStars": 3,
        "cards": [301884, 301784, 301614, 301734, 301574, 301874],
        "zhongmaBlue": [2, 2, 2, 0, 0],
    }


def run_one_bench(
    *,
    model_path: Path,
    mode: str,
    deck: dict,
    total_games: int,
    search_n: int,
    max_depth: int,
    seed: int,
    thread_num: int,
    batch_size: int,
    out_json: Path,
) -> dict:
    if not BENCH_EXE.exists():
        raise FileNotFoundError(
            f"未找到 {BENCH_EXE}，请先运行: powershell -ExecutionPolicy Bypass -File tools/build_umaai.ps1 -Target Bench"
        )
    if not model_path.exists():
        raise FileNotFoundError(f"模型文件不存在: {model_path}")

    cfg = {
        "modelPath": str(model_path.resolve()),
        "weightConfigPath": "./weightConfig.json",
        "mode": mode,
        "umaId": deck["umaId"],
        "umaStars": deck["umaStars"],
        "cards": deck["cards"],
        "zhongmaBlue": deck["zhongmaBlue"],
        "zhongmaBonus": [10, 10, 30, 0, 10, 70],
        "totalGames": total_games,
        "searchN": search_n,
        "maxDepth": max_depth,
        "searchGroupSize": max(64, min(1024, search_n)),
        "searchCpuct": 1.0,
        "radicalFactor": 3.0,
        "eventStrength": 20,
        "threadNum": thread_num,
        "batchSize": batch_size,
        "seed": seed,
        "outputJson": str(out_json.resolve()),
    }
    cfg_path = BIN_DIR / "benchConfig.json"
    cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")

    sys.stdout.flush()
    proc = subprocess.run(
        [str(BENCH_EXE)],
        cwd=str(BIN_DIR),
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"UmaBench.exe 运行失败 (exit={proc.returncode})")

    return json.loads(out_json.read_text(encoding="utf-8"))


def fmt_delta(a: float, b: float, suffix: str = "", prec: int = 1, invert: bool = False) -> str:
    d = a - b
    sign = "+" if d >= 0 else ""
    better = (d < 0) if invert else (d > 0)
    tag = " [A胜]" if abs(d) > 1e-6 and better else (" [B胜]" if abs(d) > 1e-6 else " [平]")
    return f"{sign}{d:.{prec}f}{suffix}{tag}"


def print_comparison(title: str, name_a: str, res_a: dict, name_b: str, res_b: dict) -> None:
    print(f"\n==================== {title} ====================")
    print(f"A: {name_a} ({Path(res_a['modelPath']).name})")
    print(f"B: {name_b} ({Path(res_b['modelPath']).name})")
    print(f"局数: {res_a['totalGames']} | 随机种子: {res_a['seed']} | 蓝因子: {res_a['zhongmaBlue']}")
    print("-" * 78)
    rows = [
        ("权重总分 (均值)", res_a["scoreMean"], res_b["scoreMean"], "", 1, False),
        ("权重总分 (前10%胡局)", res_a["scoreTop10Mean"], res_b["scoreTop10Mean"], "", 1, False),
        ("权重总分 (最高局)", float(res_a["scoreMax"]), float(res_b["scoreMax"]), "", 0, False),
        ("技能 Pt (均值)", res_a["meanSkillPt"], res_b["meanSkillPt"], "", 1, False),
        ("UAF 全胜率", res_a["uafAllWinRate"] * 100.0, res_b["uafAllWinRate"] * 100.0, "%", 1, False),
        ("五维全达标率", res_a["allTargetsHitRate"] * 100.0, res_b["allTargetsHitRate"] * 100.0, "%", 1, False),
        ("单局耗时", res_a["secPerGame"], res_b["secPerGame"], "s", 3, True),
    ]
    for label, va, vb, suf, prec, inv in rows:
        print(
            f"{label:<18} | A: {va:>9.{prec}f}{suf:<1} | B: {vb:>9.{prec}f}{suf:<1} | 差值: {fmt_delta(va, vb, suf, prec, inv)}"
        )

    print("-" * 78)
    targets = res_a.get("targetStats", [0, 0, 0, 0, 0])
    for i, nm in enumerate(STAT_NAMES):
        sa, sb = res_a["meanStats"][i], res_b["meanStats"][i]
        ha, hb = res_a["targetHitRates"][i] * 100.0, res_b["targetHitRates"][i] * 100.0
        tgt_txt = f"(目标>={targets[i]})" if targets[i] > 0 else ""
        print(
            f"面板{nm} {tgt_txt:<11} | A: {sa:>6.1f} ({ha:>5.1f}%) | B: {sb:>6.1f} ({hb:>5.1f}%) | 差值: {sa - sb:>+6.1f}"
        )


def parse_blue(raw: str | None, fallback: list[int]) -> list[int]:
    if not raw:
        return list(fallback)
    parts = [int(x.strip()) for x in raw.split(",") if x.strip() != ""]
    if len(parts) != 5:
        raise ValueError("--blue 需要 5 个逗号分隔整数，例如 6,6,6,0,0")
    return parts


def parse_cards(raw: list[int] | None, fallback: list[int]) -> list[int]:
    if not raw:
        return list(fallback)
    if len(raw) != 6 or any(int(x) <= 0 for x in raw):
        raise ValueError("--cards 需要 6 个正整数（6 位含突破数，如 301884）")
    return [int(x) for x in raw]


def build_deck(args: argparse.Namespace) -> dict:
    deck = load_default_deck()
    if getattr(args, "uma_id", None):
        deck["umaId"] = int(args.uma_id)
    if getattr(args, "uma_stars", None):
        deck["umaStars"] = max(1, min(5, int(args.uma_stars)))
    deck["cards"] = parse_cards(getattr(args, "cards", None), deck["cards"])
    deck["zhongmaBlue"] = parse_blue(getattr(args, "blue", None), deck["zhongmaBlue"])
    return deck


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="UmaAi 双模型同种子 A/B 盲测对比")
    ap.add_argument("--model-a", type=Path, default=DEFAULT_MODEL_A)
    ap.add_argument("--model-b", type=Path, default=DEFAULT_MODEL_B)
    ap.add_argument("--name-a", type=str, default="新训 7.84MB tf 专精脑")
    ap.add_argument("--name-b", type=str, default="官方 3.22MB 原版强脑")
    ap.add_argument("--games-nosearch", type=int, default=1024)
    ap.add_argument("--games-search", type=int, default=32)
    ap.add_argument("--depth", type=int, default=16)
    ap.add_argument("--search-n", type=int, default=1024)
    ap.add_argument("--thread-num", type=int, default=4)
    ap.add_argument("--batch-size", type=int, default=256)
    ap.add_argument("--seed", type=int, default=20261221)
    ap.add_argument("--uma-id", type=int, default=None, help="覆盖育成马娘 ID，如 106803")
    ap.add_argument("--uma-stars", type=int, default=None, help="覆盖马娘星级 (1~5)")
    ap.add_argument("--cards", type=int, nargs=6, default=None, help="覆盖 6 张带突破数支援卡 ID（如 301884）")
    ap.add_argument("--blue", type=str, default=None, help="覆盖蓝因子，如 6,6,6,0,0")
    ap.add_argument("--skip-search", action="store_true")
    ap.add_argument("--out-report", type=Path, default=None, help="自定义输出报告 JSON 路径")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_arg_parser()
    args = ap.parse_args(argv)

    deck = build_deck(args)

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    tmp_a = BIN_DIR / f"_bench_a_{stamp}.json"
    tmp_b = BIN_DIR / f"_bench_b_{stamp}.json"
    report = {
        "timestamp": stamp,
        "nameA": args.name_a,
        "nameB": args.name_b,
        "modelA": str(args.model_a.resolve()),
        "modelB": str(args.model_b.resolve()),
        "modelASizeMB": round(args.model_a.stat().st_size / (1024 * 1024), 2),
        "modelBSizeMB": round(args.model_b.stat().st_size / (1024 * 1024), 2),
        "deck": deck,
        "rounds": {},
    }

    try:
        print(f"[bench 1/2] 裸脑直出测试 (0 步搜索, {args.games_nosearch} 局)...", flush=True)
        ns_a = run_one_bench(
            model_path=args.model_a,
            mode="nosearch",
            deck=deck,
            total_games=args.games_nosearch,
            search_n=args.search_n,
            max_depth=78,
            seed=args.seed,
            thread_num=args.thread_num,
            batch_size=args.batch_size,
            out_json=tmp_a,
        )
        ns_b = run_one_bench(
            model_path=args.model_b,
            mode="nosearch",
            deck=deck,
            total_games=args.games_nosearch,
            search_n=args.search_n,
            max_depth=78,
            seed=args.seed,
            thread_num=args.thread_num,
            batch_size=args.batch_size,
            out_json=tmp_b,
        )
        report["rounds"]["nosearch"] = {"A": ns_a, "B": ns_b}
        print_comparison("第一轮：裸脑直出 (0 步搜索)", args.name_a, ns_a, args.name_b, ns_b)

        if not args.skip_search and args.games_search > 0:
            print(f"\n[bench 2/2] 实战模拟测试 (depth={args.depth}, searchN={args.search_n}, {args.games_search} 局)...", flush=True)
            s_a = run_one_bench(
                model_path=args.model_a,
                mode="search",
                deck=deck,
                total_games=args.games_search,
                search_n=args.search_n,
                max_depth=args.depth,
                seed=args.seed + 100000,
                thread_num=args.thread_num,
                batch_size=args.batch_size,
                out_json=tmp_a,
            )
            s_b = run_one_bench(
                model_path=args.model_b,
                mode="search",
                deck=deck,
                total_games=args.games_search,
                search_n=args.search_n,
                max_depth=args.depth,
                seed=args.seed + 100000,
                thread_num=args.thread_num,
                batch_size=args.batch_size,
                out_json=tmp_b,
            )
            report["rounds"]["search"] = {"A": s_a, "B": s_b}
            print_comparison(
                f"第二轮：实战模拟 (depth={args.depth}, searchN={args.search_n})",
                args.name_a,
                s_a,
                args.name_b,
                s_b,
            )
    finally:
        for p in (tmp_a, tmp_b, BIN_DIR / "benchConfig.json"):
            if p.exists():
                p.unlink()

    out_report = args.out_report if args.out_report else (ROOT / "runtime" / f"bench_report_{stamp}.json")
    out_report.parent.mkdir(parents=True, exist_ok=True)
    out_report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[bench_report] {out_report.stem}", flush=True)
    print(f"\n[done] 完整对比报告已保存: {out_report}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
