"""验证一整局运行日志：完整性 / 编码 / 截图 / 参数 / 回合连续性 / 与 state 一致。

用法：
    python tools/verify_run.py --run 20261215_newcareer
    python tools/verify_run.py --run runtime/runs/20261215_newcareer

只读检查，不改任何文件。发现硬错误退出码 1；只有警告时退出码 0。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(r"F:\UmaAuto")
RUNS = ROOT / "runtime" / "runs"
sys.path.insert(0, str(ROOT))
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
DATE_RE = re.compile(r"(新手級|經典級|資深級|URA)")
PNG_SIG = b"\x89PNG\r\n\x1a\n"
MOJIBAKE = ("\ufffd", "锟斤拷", "烫烫烫", "？？？")
EXPECT_OK = {
    "turn", "status", "date", "remaining", "uaf_left", "screenshots",
    "place_text", "exec_text", "tool_calls", "raw_panel", "warnings",
    "state_after", "exec_record", "input_state", "five", "vital", "maxVital",
    "motivation", "action", "executed",
}
EXPECT_STATE_KEYS = {
    "umaId", "umaStar", "aptitude", "fiveStatus", "vital", "maxVital",
    "motivation", "skillPt", "cardId", "persons", "uaf_trainingColor",
    "uaf_trainingLevel", "uaf_winHistory", "uaf_xiangtanRemain",
    "lianghua_outgoingStage", "uaf_winCounts",
}
EXPECT_INPUT_KEYS = {
    "turn", "fiveStatus", "vital", "maxVital", "motivation", "skillPt",
    "cardId", "persons", "uaf_trainingColor", "uaf_trainingLevel",
    "uaf_winHistory", "aptitude", "uaf_xiangtanRemain",
    "lianghua_outgoingStage",
}
EXPECT_SHOTS_OK = ("loop_turn_before", "place_selected", "tile0", "tile1",
                   "tile2", "tile3", "tile4", "exec_before")
EXPECT_SHOTS_TRAINING = ("exec_gain", "exec_verify")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", help="日志目录名（runtime/runs 下）或目录路径")
    ap.add_argument("--check-skillpt", action="store_true",
                    help="用各回合的 place_pt.png 重新 OCR 技能Pt并和记录对拍（较慢）")
    args = ap.parse_args(argv)
    if args.run:
        p = Path(args.run)
        run_dir = p if p.is_absolute() else (RUNS / p)
        if not run_dir.is_dir():
            run_dir = p if p.is_dir() else run_dir
    else:
        dirs = sorted([d for d in RUNS.iterdir() if d.is_dir()],
                      key=lambda d: d.stat().st_mtime)
        run_dir = dirs[-1] if dirs else RUNS
    if not run_dir.is_dir():
        print(f"[error] 找不到日志目录：{run_dir}")
        return 2
    errors: list[str] = []
    warnings: list[str] = []

    def err(msg: str) -> None:
        errors.append(msg)

    def warn(msg: str) -> None:
        warnings.append(msg)

    # ---------- 必需文件 ----------
    for name in ("meta.json", "turns.jsonl", "summary.json", "summary.md"):
        if not (run_dir / name).is_file():
            err(f"缺少 {name}")
    if not (run_dir / "raw").is_dir():
        err("缺少 raw/")
    if not (run_dir / "shots").is_dir():
        err("缺少 shots/")

    meta = {}
    summary = {}
    try:
        meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        err(f"meta.json 解析失败：{exc}")
    try:
        summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        err(f"summary.json 解析失败：{exc}")

    # ---------- 文本文件：UTF-8 / 无 ANSI / 无常见乱码 ----------
    text_files = [p for p in sorted(run_dir.rglob("*"))
                  if p.is_file() and p.suffix.lower() in (".json", ".jsonl", ".md", ".txt")]
    for p in text_files:
        try:
            data = p.read_bytes()
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            err(f"{p.relative_to(run_dir)} 不是合法 UTF-8：{exc}")
            continue
        if "\x1b" in text:
            err(f"{p.relative_to(run_dir)} 含 ANSI 转义码（ESC）")
        for token in MOJIBAKE:
            if token in text:
                err(f"{p.relative_to(run_dir)} 含乱码标记 {token!r}")

    # ---------- turns.jsonl ----------
    records: list[dict] = []
    turns_path = run_dir / "turns.jsonl"
    if turns_path.is_file():
        for lineno, line in enumerate(turns_path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                err(f"turns.jsonl 第 {lineno} 行 JSON 解析失败：{exc}")
                continue
            if not isinstance(rec, dict):
                err(f"turns.jsonl 第 {lineno} 行不是对象")
                continue
            records.append(rec)

    # ---------- 回合连续性 ----------
    turns = [r.get("turn") for r in records]
    if not all(isinstance(t, int) for t in turns):
        err("存在非整数 turn")
    else:
        dup = [t for t, n in Counter(turns).items() if n > 1]
        if dup:
            err(f"重复的回合号：{sorted(dup)}")
        if turns:
            for prev, cur in zip(turns, turns[1:]):
                if cur != prev + 1:
                    err(f"回合号不连续：{prev} → {cur}")
            if turns != sorted(turns):
                err("turn 顺序不是递增")
        if len(set(turns)) != len(turns):
            err("回合号有重复（set 数量不等）")
    if records:
        print(f"回合范围：{turns[0]} .. {turns[-1]}，共 {len(records)} 条")
        if meta.get("initial_start_turn") not in (None, turns[0]):
            warn(f"meta.initial_start_turn={meta.get('initial_start_turn')} 与第一条 turn={turns[0]} 不一致")
        print(f"日期：{records[0].get('date')} .. {records[-1].get('date')}")
    else:
        err("turns.jsonl 没有记录")

    # ---------- 逐回合 ----------
    shot_counts: list[int] = []
    shot_refs: dict[str, int] = {}
    hash_map: dict[str, list[str]] = {}
    races = 0
    total_shots = 0
    prev_skill_pt: int | None = None

    def _skillpt_from_shot(path: Path) -> tuple[int | None, list[int]]:
        """独立地按新逻辑（2/3/4 倍多数票）从 place_pt.png 重读一次技能Pt。"""
        from app.core.ocr import numbers_in
        vals: list[int] = []
        for sc in (2, 3, 4):
            try:
                pts = numbers_in(path, (590, 835, 710, 905), scale=sc)
            except Exception:  # noqa: BLE001
                pts = []
            if pts:
                vals.append(int(pts[0]))
        if not vals:
            return None, vals
        cnt = Counter(vals)
        best = max(cnt, key=lambda v: cnt[v])
        if cnt[best] >= 2 or len(vals) == 1:
            return best, vals
        ordered = sorted(vals)
        return ordered[len(ordered) // 2], vals

    for rec in records:
        turn = rec.get("turn")
        status = rec.get("status")
        executed = rec.get("executed")
        if status == "race" or executed == "race":
            races += 1
        prefix = f"回合 {turn}"
        if status not in ("ok", "race"):
            err(f"{prefix}: 非预期 status={status!r}")
        date = rec.get("date")
        if not date or date == "?" or not DATE_RE.search(str(date)):
            warn(f"{prefix}: date 可疑：{date!r}")
        for key in ("remaining", "uaf_left"):
            val = rec.get(key)
            if val is not None and not isinstance(val, int):
                err(f"{prefix}: {key} 不是整数：{val!r}")
        req = set(EXPECT_OK)
        if status == "race":
            req.discard("input_state")
        missing = sorted(req - set(rec))
        if missing:
            err(f"{prefix}: 缺字段 {missing}")
        if rec.get("warnings"):
            warn(f"{prefix}: 警告 {rec['warnings']}")
        # 技能点不花（只记录）→ 跨回合只能涨/不变；变小说明 OCR 误读
        sp = rec.get("skillPt")
        if isinstance(sp, int):
            if prev_skill_pt is not None and sp < prev_skill_pt:
                err(f"{prefix}: skillPt 从 {prev_skill_pt} 降到 {sp}（技能点不花，应为非递减）")
            prev_skill_pt = sp

        # ---- 状态 / 输入 ----
        after = rec.get("state_after")
        if not isinstance(after, dict):
            err(f"{prefix}: state_after 不是对象")
        else:
            miss = sorted(EXPECT_STATE_KEYS - set(after))
            if miss:
                err(f"{prefix}: state_after 缺键 {miss}")
            if turn is not None and after.get("turn") != turn + 1:
                err(f"{prefix}: state_after.turn={after.get('turn')} 应为 {turn + 1}")
        if status == "ok":
            inp = rec.get("input_state")
            if not isinstance(inp, dict):
                err(f"{prefix}: input_state 不是对象")
            else:
                miss = sorted(EXPECT_INPUT_KEYS - set(inp))
                if miss:
                    err(f"{prefix}: input_state 缺键 {miss}")
                if inp.get("turn") != turn:
                    err(f"{prefix}: input_state.turn={inp.get('turn')} 应为 {turn}")
            ex = rec.get("exec_record")
            if not isinstance(ex, dict) or not ex:
                err(f"{prefix}: exec_record 为空")
            else:
                for k in ("panel", "input_state", "five", "vital", "maxVital",
                          "motivation", "action", "executed"):
                    if k not in ex:
                        err(f"{prefix}: exec_record 缺键 {k}")
            if not rec.get("action"):
                err(f"{prefix}: action 为空")
            if not rec.get("executed"):
                err(f"{prefix}: executed 为空")
            if not rec.get("raw_panel"):
                err(f"{prefix}: ok 回合缺 raw_panel")
            elif not (run_dir / rec["raw_panel"]).is_file():
                err(f"{prefix}: raw_panel 文件不存在：{rec['raw_panel']}")
            if rec.get("five") and len(rec["five"]) != 5:
                err(f"{prefix}: five 不是 5 项：{rec['five']}")
            if args.check_skillpt:
                pt_path = run_dir / "shots" / f"t{int(turn):03d}_place_pt.png"
                if pt_path.is_file():
                    truth, attempts = _skillpt_from_shot(pt_path)
                    if truth is None:
                        warn(f"{prefix}: place_pt.png 重新 OCR 没读出技能Pt（{attempts}）")
                    elif truth != rec.get("skillPt"):
                        err(f"{prefix}: 技能Pt 记录 {rec.get('skillPt')} 与截图 OCR {truth} 不一致"
                            f"（2/3/4倍={attempts}）")
        else:
            if not rec.get("race_before"):
                err(f"{prefix}: 比赛回合缺 race_before")
            tc = rec.get("tool_calls") or []
            if not any("do_race.py" in " ".join(str(x) for x in (e.get("cmd") or []))
                       for e in tc):
                err(f"{prefix}: 比赛回合的 tool_calls 里没有 do_race")
        if status == "ok" and executed == "race":
            tc = rec.get("tool_calls") or []
            if not any("do_race.py" in " ".join(str(x) for x in (e.get("cmd") or []))
                       for e in tc):
                err(f"{prefix}: 自由比赛回合的 tool_calls 里没有 do_race")

        # ---- 截图 ----
        shots = rec.get("screenshots") or {}
        if not isinstance(shots, dict) or not shots:
            err(f"{prefix}: screenshots 为空")
            shots = {}
        shot_counts.append(len(shots))
        total_shots += len(shots)
        for tag, rel in shots.items():
            if not isinstance(rel, str):
                err(f"{prefix}: 截图 {tag} 路径不是字符串")
                continue
            path = run_dir / rel
            if not path.is_file():
                err(f"{prefix}: 截图不存在 {rel}")
                continue
            data = path.read_bytes()
            if not data.startswith(PNG_SIG):
                err(f"{prefix}: {rel} 不是 PNG")
            if len(data) < 2000:
                warn(f"{prefix}: {rel} 很小（{len(data)} bytes）")
            if isinstance(turn, int) and not path.name.startswith(f"t{turn:03d}_"):
                err(f"{prefix}: 截图文件名前缀不对：{path.name}")
            if rel in shot_refs:
                err(f"{prefix}: 截图路径被多回合复用：{rel}（第一次 turn {shot_refs[rel]}）")
            shot_refs[rel] = turn
            digest = hashlib.sha1(data).hexdigest()
            hash_map.setdefault(digest, []).append(f"t{turn}:{tag}")
        if date is not None and rec.get("status") == "ok":
            need = list(EXPECT_SHOTS_OK)
            if rec.get("executed") == "training":
                need += list(EXPECT_SHOTS_TRAINING)
            miss = [t for t in need if t not in shots]
            if miss:
                err(f"{prefix}: 缺关键截图 {miss}")
            if "loop_turn" not in shots:
                warn(f"{prefix}: 缺 loop_turn（回合结束后的主界面截图）")
        if rec.get("status") == "race":
            if "race_before" not in shots:
                err(f"{prefix}: 比赛回合缺 race_before 截图")
            if not any(t.startswith("race_") for t in shots):
                warn(f"{prefix}: 比赛回合没有 race_* 截图")
        if status == "ok" and executed == "race":
            if not any(t.startswith("race_") for t in shots):
                warn(f"{prefix}: 自由比赛回合没有 race_* 截图")

    # 跨回合完全相同的截图（可能是旧图/覆盖）
    dup_hashes = {h: v for h, v in hash_map.items() if len({x.split(":")[0] for x in v}) > 1}
    if dup_hashes:
        warn(f"跨回合完全相同的截图 {len(dup_hashes)} 组（前 5 组）："
             f"{list(dup_hashes.values())[:5]}")

    # ---------- 与当前 state.json 对账 ----------
    state_path = ROOT / "runtime" / "state.json"
    state = {}
    if state_path.is_file():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            err(f"runtime/state.json 解析失败：{exc}")
    if records and state:
        print(f"current state.turn = {state.get('turn')}")
        if state.get("turn") != (turns[-1] + 1):
            err(f"state.json turn={state.get('turn')} 与最后一条记录 turn={turns[-1]} 不满足 +1")
        last_after = records[-1].get("state_after") or {}
        for k in ("fiveStatus", "vital", "maxVital", "motivation", "skillPt",
                  "uaf_xiangtanRemain", "lianghua_outgoingStage", "umaId", "umaStar",
                  "uaf_trainingColor", "uaf_trainingLevel"):
            if k in last_after and state.get(k) != last_after.get(k):
                err(f"state.json[{k}]={state.get(k)!r} 与最后一条 state_after={last_after.get(k)!r} 不一致")
        if summary:
            if summary.get("turns_logged") != len(records):
                err(f"summary.turns_logged={summary.get('turns_logged')} 与记录数 {len(records)} 不一致")
            if summary.get("final_turn") != state.get("turn"):
                err(f"summary.final_turn={summary.get('final_turn')} 与 state.turn={state.get('turn')} 不一致")
            if summary.get("races") != races:
                err(f"summary.races={summary.get('races')} 与记录比赛数 {races} 不一致")
            if records:
                last = records[-1]
                for sk, rk in (("final_date", "date"), ("final_five", "five"),
                               ("final_vital", "vital"), ("final_maxVital", "maxVital"),
                               ("final_pt", "skillPt")):
                    if summary.get(sk) != last.get(rk):
                        warn(f"summary.{sk}={summary.get(sk)!r} 与最后一条 {rk}={last.get(rk)!r} 不一致")
    if not state:
        warn("没有检查 runtime/state.json")

    # ---------- zip ----------
    zip_path = Path(str(run_dir) + ".zip")
    if zip_path.is_file():
        try:
            import zipfile
            with zipfile.ZipFile(zip_path) as zf:
                names = zf.namelist()
            if not any(n.endswith("turns.jsonl") for n in names):
                err("zip 里没有 turns.jsonl")
            if not any(n.endswith("summary.md") for n in names):
                err("zip 里没有 summary.md")
            if not any("/shots/" in n.replace("\\", "/") and n.lower().endswith(".png")
                       for n in names):
                err("zip 里没有 shots/*.png")
            print(f"zip：{zip_path.name}（{len(names)} 个文件）")
        except Exception as exc:  # noqa: BLE001
            err(f"zip 校验失败：{exc}")
    else:
        warn("没有 zip 包（可能还在跑或打包失败）")

    # ---------- 输出 ----------
    print(f"日志目录：{run_dir}")
    print(f"记录数：{len(records)}，比赛回合：{races}")
    print(f"截图：{total_shots} 张，每回合 min/avg/max = "
          f"{min(shot_counts) if shot_counts else '-'} / "
          f"{(sum(shot_counts) / len(shot_counts)) if shot_counts else 0:.1f} / "
          f"{max(shot_counts) if shot_counts else '-'}")
    print(f"文本文件：{len(text_files)} 个（UTF-8 / ANSI / 乱码已检）")
    print(f"errors: {len(errors)}  warnings: {len(warnings)}")
    for e in errors[:80]:
        print("  [ERR]", e)
    if len(errors) > 80:
        print(f"  ... 还有 {len(errors) - 80} 条错误")
    for w in warnings[:30]:
        print("  [warn]", w)
    if len(warnings) > 30:
        print(f"  ... 还有 {len(warnings) - 30} 条警告")
    print("RESULT:", "FAIL" if errors else "PASS")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
