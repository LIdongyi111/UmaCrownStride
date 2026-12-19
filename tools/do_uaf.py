"""U.A.F. 大会回合：舞台页 → 上場 → 大會結束 / 綜合優勝 / 賽程表 → 繼續 → 回育成。

**大会不消耗回合**（用户确认），所以这个流程没有「点了就烧回合」的风险；
真正要注意的是：一页一页的「繼續」都是绿色按钮，用 `uaf.find_green_button` 认，
不去写死每一页的坐标。

2026-12-13 实测（TRIALS 2nd STAGE，720×1280）：
    舞台页「上場 / U.A.F.」(360,1075) → 入场演出约 6 秒 →「大會結束」（優勝 15 / 獲獎 0）
    → 綠色「繼續」(334,1076) →「綜合優勝」（優勝次數 15 + 詳細結果）→「繼續」(360,1182)
    → 賽程表（TEST STAGE / TRIALS 1st / 2nd 優勝，NEXT = TRIALS 3rd）→「繼續」(333,1076)
    → 目標達成 splash（自動過）→「可商量！」彈窗（關閉 360,835）→ 育成主界面
    （日期 經典級12月後半 → 資深級1月前半，剩餘 5、U.A.F. 11、商量刷新成 3）

⚠️ 两个实测坑：
1. **底部那排 SKIP ▶▶ / 縮短版 也是绿色的**（y≈1249）。`find_green_button` 在空白过渡页上
   会把它认成「繼續」→ 点开「事件縮短設定」弹窗。所以这里只接受 **y < 1200** 的绿按钮。
2. 大会结束后弹出的「可商量！」**没有绿色按钮**，而且有它盖着时 `at_home` 只有 0.842 →
   必须用 `uaf.consultable_popup` 单独认、点「關閉(360,835)」。

用法：
    python tools/do_uaf.py            # 只认页面 + 打印计划（不点）
    python tools/do_uaf.py --go       # 真的走完大会
    python tools/do_uaf.py --go --wait 20   # 先在 20 秒内等大会弹出来（回合结算后马上调它时用）
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import uaf  # noqa: E402
from app.core import adb as adb_mod  # noqa: E402
from app.core.adb import Adb, AdbConfig  # noqa: E402

ROOT = Path(r"F:\UmaAuto")
IMG = ROOT / "runtime" / "img"
STAGE_BTN = (360, 1075)     # 舞台页「上場 / U.A.F.」
POPUP_CLOSE = (360, 835)    # 「可商量！」弹窗的「關閉」
BOTTOM_BAR_Y = 1238         # y ≥ 这个值 **且 x ≤ 480** 的绿按钮是左下角 SKIP ▶▶ / 縮短版（中心 y≈1249）
                            # ⚠️ 别用 1200：URA 決勝预赛的奖励页「繼續」在 (360,1204)、正中偏下
BOTTOM_BAR_X = 480          # ⚠️ 不能只用 y 一刀切：赛后奖励页的「繼續」在 (512,1227)，
#                             一刀切会把真按钮漏掉（2026-12-13 大阪盃那次 do_race 就卡死了）
SETTLE = 0.35
STEP = 0.22


def is_continue(point: tuple[int, int] | None) -> bool:
    """这个绿按钮能不能当「繼續」点：排除左下角那对 SKIP / 縮短版。"""
    if point is None:
        return False
    return not (point[1] >= BOTTOM_BAR_Y and point[0] <= BOTTOM_BAR_X)


def shot(adb: Adb, name: str = "uaf_step.png") -> Path:
    p = IMG / name
    adb.screenshot(p)
    return p


def describe(p: Path) -> str:
    """给人看的当前页面摘要。"""
    bits = []
    if uaf.at_home(p):
        bits.append("主界面")
    if uaf.race_day(p):
        bits.append("比赛日主界面")
    if uaf.festival_stage(p):
        bits.append("大会舞台页")
    if uaf.consultable_popup(p):
        bits.append("可商量弹窗")
    return "+".join(bits) or "其它页面"


def wait_stage(adb: Adb, timeout: float) -> Path | None:
    """等大会舞台页出现（回合结算动画之后它才会淡入）。"""
    end = time.monotonic() + timeout
    while True:
        p = shot(adb, "uaf_stage.png")
        if uaf.festival_stage(p):
            return p
        if time.monotonic() >= end:
            return None
        time.sleep(0.15)


def run_uaf(adb: Adb, *, go: bool = True, wait: float = 0.0, max_seconds: float = 130.0) -> int:
    """进程内直调入口：执行一次 U.A.F. 大会（事件驱动 + 横屏演唱会跳过 + 安全快进）。"""
    from app.core import events as _events
    from app.core import frame_store
    from app.core.strategy_config import load_strategy_config

    p = wait_stage(adb, wait) if wait > 0 else shot(adb, "uaf_stage.png")
    if p is None:
        p = shot(adb, "uaf_stage.png")
    print(f"[0] 现在：{describe(p)}")

    if not uaf.festival_stage(p):
        if uaf.at_home(p) or uaf.consultable_popup(p):
            print("[info] 没有大会舞台页（已经在大厅/可商量弹窗这一侧），什么都不做")
            return 0
        print("[stop] 既不是大会舞台页、也不是主界面 —— 不认识这一页，不瞎点")
        return 1

    if not go:
        print("    （--go 才真的走：上場 → 繼續 × N → 關閉可商量 → 回主界面）")
        return 0

    print(f"[1] 大会舞台页 → 点「上場」{STAGE_BTN}")
    adb.tap(*STAGE_BTN, settle=0.35)

    saw_continue = 0
    deadline = time.monotonic() + max_seconds
    last_ff = 0.0
    step = 0
    while time.monotonic() < deadline:
        step += 1
        p = shot(adb, "uaf_step.png")
        # 0) 横屏演唱会过场（例如第 5 场 U.A.F. 全胜后的胜利 Live）：呼出菜单点跳过
        try:
            rgb = frame_store.read_rgb(p)
            h_img, w_img = rgb.shape[:2]
            if w_img > h_img:
                print(f"[{step}] 检测到横屏演唱会画面 ({w_img}x{h_img}) → 呼出右下菜单并点「跳過」")
                adb.tap(w_img // 2, h_img // 2, settle=0.45)
                adb.tap(int(w_img * 0.946), int(h_img * 0.910), settle=0.60)
                adb.tap(int(w_img * 0.940), int(h_img * 0.579), settle=1.20)
                continue
        except Exception:  # noqa: BLE001
            pass
        # 1) 回到育成主界面 = 走完了
        if uaf.at_home(p):
            print(f"[ok] 大会结束，已回主界面（点了 {saw_continue} 次「繼續」）")
            return 0
        # 2) 「可商量！」挡在主界面前面：点關閉后下一轮就该 at_home 了
        if uaf.consultable_popup(p):
            print(f"[{step}] 可商量弹窗 → 点關閉 {POPUP_CLOSE}")
            adb.tap(*POPUP_CLOSE, settle=SETTLE)
            continue
        # 3) 还在舞台页（上場没点成功/演出还没开始）：再点一次
        if uaf.festival_stage(p):
            print(f"[{step}] 仍在舞台页 → 再点一次「上場」")
            adb.tap(*STAGE_BTN, settle=0.45)
            continue
        # 3.5) 事件对话框（走策略引擎）
        try:
            info = _events.parse_event(p)
            if info.get("is_event"):
                opts = info.get("options") or []
                if opts:
                    d = _events.decide_with_strategy(info, context={}, strategy=load_strategy_config())
                    if d.get("action") == "pause":
                        print(f"[stop] 大会后事件触发暂停策略：{d.get('reason')}")
                        return 1
                    pick = int(d.get("pick") or 1)
                    idx = max(0, min(len(opts) - 1, pick - 1))
                    x, y = opts[idx]["center"]
                    print(f"[{step}] 事件「{info.get('title')}」→ 选第 {idx + 1} 项 [{d.get('source')}] @({x},{y})")
                    adb.tap(x, y, settle=SETTLE)
                else:
                    adb_mod.fast_tap(adb, 360, 420)
                    last_ff = time.monotonic()
                continue
        except Exception:  # noqa: BLE001
            pass
        # 4) 绿色「繼續」
        g = uaf.find_green_button(p)
        if is_continue(g):
            print(f"[{step}] 继续按钮 {g} → 点它")
            adb.tap(*g, settle=SETTLE)
            saw_continue += 1
            last_ff = time.monotonic()
            continue
        skip_pt = uaf.find_race_skip_button(p)
        if skip_pt is not None:
            print(f"[{step}] 右下角双箭头跳过 {skip_pt} → 点它")
            adb.tap(*skip_pt, settle=SETTLE)
            last_ff = time.monotonic()
            continue
        if time.monotonic() - last_ff >= 0.55:
            adb_mod.fast_tap(adb, 360, 420)
            last_ff = time.monotonic()
        time.sleep(STEP)

    print(f"[stop] 轮询超时 ({max_seconds:.0f}s) 还没回到主界面，停手（最后页面：{describe(p)}）")
    return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="真的点（否则只打印计划）")
    ap.add_argument("--wait", type=float, default=0.0, help="先等这么多秒看大会舞台页弹出来")
    ap.add_argument("--max-steps", type=int, default=80, help="最多轮询步数（兼容旧参数）")
    args = ap.parse_args(argv)
    return run_uaf(Adb(AdbConfig()), go=bool(args.go), wait=float(args.wait), max_seconds=max(60.0, args.max_steps * 1.6))


if __name__ == "__main__":
    raise SystemExit(main())
