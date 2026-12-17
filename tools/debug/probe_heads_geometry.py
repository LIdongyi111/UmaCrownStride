"""支援卡「人头几何识别」回归：跑 app/core/heads_geometry.py 的已知答案截图。

用法：
    python tools/probe_heads_geometry.py            # 跑内置 5 张已知答案图 + 3 次稳定性
    python tools/probe_heads_geometry.py a.png b.png  # 跑任意图，只打印结果

已知答案（720×1280，来自训练页右侧支援卡栏）：
    tile0  速   3 个：凉花 9044 / 万籁 1102 / 大鸣 1108
    tile2  力   2 个：理事长 9001 / 黄金巨匠 1115
    tile3  根   1 个：神鹰 1014
    tile4  智   1 个：曼城茶座 1025
    now2   速   2 个：凉花 9044 / 神鹰 1014   ← 见下面 NOTE

NOTE（2026-12-11 核对）：任务书里 now2 写的是「万籁 1102 / 大鸣 1108」，但磁盘上的
now2.png（mtime 01:49，其余 tile 是 02:46）里那个位置是「凉花 + 戴眼镜的神鹰」，
heads.read()（固定槽位老实现）和 heads_geometry.read_heads()（几何新实现）两个独立实现
都判成 9044 / 1014，且 1014 的分数 0.887 与 tile3 里 1014 的 0.885 一致；
真正「1102 / 1108 两个头」的是 cur.png / cur2.png（同样两个实现一致）。
所以这里按**图片实际内容**记标准，免得把一张过期的图当成回归基线。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"

sys.path.insert(0, str(ROOT))

from app.core import heads_geometry as g  # noqa: E402

# (文件, 期望人头数, 期望 chara_id 从上到下)
EXPECT = [
    ("tile0", 3, [9044, 1102, 1108]),
    ("tile2", 2, [9001, 1115]),
    ("tile3", 1, [1014]),
    ("tile4", 1, [1025]),
    ("now2", 2, [9044, 1014]),
]


def show(name: str, rows: list[dict]) -> str:
    return " | ".join(
        f"y={r['y']} {r['chara_id']} s={r['score']:.3f} m={r['margin']:.3f} {'ok' if r['ok'] else 'NOID'}"
        for r in rows
    )


def main(argv: list[str]) -> int:
    if len(argv) > 1:
        for raw in argv[1:]:
            path = Path(raw)
            rows = g.read_heads(path)
            print(f"{path.name}: n={len(rows)} {show(path.name, rows)}")
        return 0

    failed = 0
    print("== 单次 ==")
    for name, count, ids in EXPECT:
        rows = g.read_heads(IMG / f"{name}.png")
        got = [r["chara_id"] for r in rows]
        c_ok, i_ok = len(rows) == count, got == ids
        ok = c_ok and i_ok
        failed += 0 if ok else 1
        print(f"{name:<6} expect {count} {ids}")
        print(f"       got    {len(rows)} {got}   count={'PASS' if c_ok else 'FAIL'} ids={'PASS' if i_ok else 'FAIL'}")
        for r in rows:
            print("         y=%3d x=%3d r=%2d chara=%-5s score=%.3f margin=%.3f ok=%s"
                  % (r["y"], r["x"], r["radius"], r["chara_id"], r["score"], r["margin"], r["ok"]))

    print("\n== 稳定性（同一帧连跑 3 次，逐字段比对）==")
    for name, _count, _ids in EXPECT:
        runs = [g.read_heads(IMG / f"{name}.png") for _ in range(3)]
        same = all(json.dumps(runs[i], sort_keys=True) == json.dumps(runs[0], sort_keys=True) for i in (1, 2))
        failed += 0 if same else 1
        print(f"{name:<6} stable={same}")

    print("\nTOTAL: %s" % ("PASS" if failed == 0 else f"FAIL ({failed})"))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
