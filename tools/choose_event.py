"""事件选择 CLI：解析一张事件截图 → 命中事件库 → 打印决策理由。

用法
----
    # 用现成截图（永远不会点，纯离线）
    python tools/choose_event.py --image runtime/img/after_confirm.png

    # 真机：只截图 + 出决策 + 打印将要点的坐标（默认 dry-run，不点）
    python tools/choose_event.py

    # 真机且真的点（谨慎；默认不点）
    python tools/choose_event.py --no-dry-run

    # 带上局面信息（体力/卡组/目标技能），决策会更准
    python tools/choose_event.py --image runtime/img/after_confirm.png \
        --context "{\"vitality\": 72, \"max_vitality\": 110, \"deck_card_ids\": [\"30153\"]}"

参数
----
--image PATH      用已有截图，不连 adb、不点。
--dry-run / --no-dry-run
                  默认 dry-run。--no-dry-run 时才会真的 adb.tap()（必须真机可达）。
--context JSON    decide() 的 context（JSON 字符串）。
--context-file P  从文件读 context JSON。
--json            只输出一个 JSON（便于别的脚本消费）。
--titles-report   不读截图，只打印事件库「国服名 vs 台服名」差异统计（查译名分歧用）。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import events  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _load_context(args) -> dict:
    """合并 --context-file 与 --context（后者覆盖前者）。"""
    ctx: dict = {}
    if args.context_file:
        ctx.update(json.loads(Path(args.context_file).read_text(encoding="utf-8")))
    if args.context:
        ctx.update(json.loads(args.context))
    return ctx


def _fmt_rect(rect) -> str:
    return "(%d,%d)-(%d,%d)" % tuple(rect)


def main(argv=None) -> int:
    # 控制台可能是 GBK：把不可编码字符替换掉，别让打印崩掉整个流程
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:  # noqa: BLE001
        pass

    parser = argparse.ArgumentParser(description="赛马娘事件选择：解析截图 + 事件库决策")
    parser.add_argument("--image", help="已有截图路径（给了就完全不碰 adb）")
    parser.add_argument("--dry-run", dest="dry_run", action="store_true", default=True,
                        help="只出决策与坐标，不点击（默认）")
    parser.add_argument("--no-dry-run", dest="dry_run", action="store_false",
                        help="真的点击（仅真机模式有效，谨慎）")
    parser.add_argument("--context", help="decide() 的 context，JSON 字符串")
    parser.add_argument("--context-file", help="decide() 的 context JSON 文件路径")
    parser.add_argument("--json", action="store_true", help="只输出 JSON")
    parser.add_argument("--titles-report", action="store_true",
                        help="不通图，只统计事件库里国服名/台服名的差异（查译名分歧用）")
    args = parser.parse_args(argv)

    context = _load_context(args)

    if args.titles_report:
        report = events.title_variant_report()
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=1))
            return 0
        print("事件库里同时有国服名和台服名的事件: %d 条" % report["total"])
        print("  完全相同        : %d 条（跨服同名，直接可用）" % report["identical"])
        print("  相似（≥0.6）    : %d 条（多为繁简/用词差异，模糊匹配能兜）" % report["near"])
        print("  不同译名（<0.6）: %d 条（模糊匹配兜不住，只能靠库里的 zh_tw 名或人工映射）"
              % report["far"])
        for row in report["far_samples"]:
            print("   · %s  CN=%r  TW=%r  ratio=%.2f"
                  % (row["event_id"], row["zh_cn"], row["zh_tw"], row["ratio"]))
        return 0

    if args.image:
        img = Path(args.image)
        if not img.is_absolute():
            img = ROOT / args.image
        if not img.is_file():
            print("找不到截图: %s" % img)
            return 2
        # 离线模式：只解析，不点
        parsed = events.parse_event(img)
        decision = events.decide(parsed, context=context)
        payload = {"image": str(img), "event": parsed, "decision": decision,
                   "tap": None, "tapped": False}
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=1, default=str))
            return 0
        _print_offline(payload)
        return 0

    # 真机模式
    from app.core.adb import Adb, AdbConfig

    plan = events.choose_adb(Adb(AdbConfig()), dry_run=args.dry_run, context=context)
    if args.json:
        print(json.dumps(plan, ensure_ascii=False, indent=1, default=str))
        return 0
    print("截图: %s" % plan["image"])
    _print_parsed(plan["event"])
    _print_decision(plan["decision"])
    if plan["tap"]:
        print("点击: 选项%d (%d,%d)%s"
              % (plan["tap"]["index"], plan["tap"]["x"], plan["tap"]["y"],
                 "  ← 已点击" if plan["tapped"] else "  ← dry-run，未点击"))
    else:
        print("点击: 无（没有可点的选项）")
    return 0


def _print_offline(payload: dict) -> None:
    print("截图: %s" % payload["image"])
    _print_parsed(payload["event"])
    _print_decision(payload["decision"])
    pick = payload["decision"].get("pick")
    if isinstance(pick, int) and 1 <= pick <= len(payload["event"]["options"]):
        center = payload["event"]["options"][pick - 1]["center"]
        print("将要点击: 选项%d (%d,%d)  [离线模式，未点击]" % (pick, center[0], center[1]))
    else:
        print("将要点击: 无（没有可点的选项）")


def _print_parsed(ev: dict) -> None:
    print("\n=== 解析 ===")
    print("is_event = %s    layout = %s" % (ev["is_event"], ev["layout"]))
    print("title    = %r" % ev.get("title"))
    print("speaker  = %r" % ev.get("speaker"))
    print("category = %s    header = %r" % (ev.get("category"), ev.get("header")))
    print("依据     = %s    尺寸 = %s" % (",".join(ev.get("basis") or []) or "-", ev.get("screen_size")))
    for opt in ev["options"]:
        print("  [%d] rect=%s center=%s kind=%-6s text=%r"
              % (opt["index"], _fmt_rect(opt["rect"]), opt["center"], opt.get("kind"), opt.get("text")))


def _print_decision(dec: dict) -> None:
    print("\n=== 决策 ===")
    print("source     = %s" % dec["source"])
    print("pick       = %s" % dec["pick"])
    print("confidence = %.2f" % dec["confidence"])
    print("needs_review = %s" % dec.get("needs_review"))
    if dec.get("matched"):
        m = dec["matched"]
        print("命中       = %s  story=%s  mode=%s  card=%s"
              % (m["title_zh_cn"], m["story_id"], m["mode"], m["card_id"]))
    for name in ("scores",):
        for idx, row in sorted(dec[name].items()):
            score = row.get("score")
            print("  [%d] score=%s  %s" % (idx, "—" if score is None else "%.2f" % score,
                                           row.get("note") or ""))
            if row.get("components"):
                print("       组件: " + "  ".join("%s%+.1f" % (k, v) for k, v in row["components"].items()))
            if row.get("effects"):
                for eff in row["effects"]:
                    if eff.get("_value") is None:
                        continue
                    print("       · %s" % eff.get("_basis"))
            if row.get("unguaranteed"):
                print("       ! 含未定价/非保证收益")
    print("reason: %s" % dec["reason"])
    for warn in dec.get("warnings") or []:
        print("warn: %s" % warn)


if __name__ == "__main__":
    raise SystemExit(main())
