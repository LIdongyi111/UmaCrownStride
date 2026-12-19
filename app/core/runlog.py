"""一整局的详细日志：`runtime/runs/<开始时间>/`。

用户 2026-12-14 要求「从头到尾跑完一整局，每个回合的详细日志，要所有的参数」，
所以这里不做取舍，能记的全记：

```
runtime/runs/20261214_0345/
├─ meta.json        这次跑的元信息（git 版本、卡组、配置、开始时间、Python/依赖版本）
├─ turns.jsonl      每回合一行的完整记录（读到的所有数 + UmaAi 面板 + 决策 + 执行 + 事件 + 警告）
├─ raw/turnNNN.txt  UmaAi 那回合打印的**原始面板全文**（含 ASCII 表格）
├─ shots/tNNN_*.png 该回合的关键截图（训练界面、执行后、比赛/大会页）
├─ summary.json     整局汇总（每回合关键值时间序列 + 比赛/大会记录 + 异常清单）
└─ summary.md       给人看的报告（表格）
```

设计上只做两件事：**追加**（不覆盖）和**可读**（JSONL 一行一条，出问题能逐行 diff）。
"""

from __future__ import annotations

import json
import os
import re
import shutil
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(r"F:\UmaAuto")
RUNS = ROOT / "runtime" / "runs"
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


class RunLog:
    """一次「整局」的运行日志。"""

    def __init__(self, meta: dict | None = None, stamp: str | None = None) -> None:
        stamp = stamp or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.dir = RUNS / stamp
        (self.dir / "raw").mkdir(parents=True, exist_ok=True)
        (self.dir / "shots").mkdir(parents=True, exist_ok=True)
        self.turns_path = self.dir / "turns.jsonl"
        self.records: list[dict] = []
        if self.turns_path.exists():   # 续跑：把同一目录里已记的回合读回来（summary 才完整）
            raw_records: list[dict] = []
            for line in self.turns_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    try:
                        raw_records.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
            self.records = self._dedup_records(raw_records)
        self.meta = dict(meta or {})
        meta_path = self.dir / "meta.json"
        if meta_path.is_file():   # 续跑同一目录：保留第一次的开始时间/初始回合
            try:
                prev = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                prev = {}
            if prev:
                old_start = prev.get("start_turn")
                prev.update(self.meta)
                prev.setdefault("initial_start_turn", old_start)
                self.meta = prev
        self.meta.setdefault("started_at", datetime.now().isoformat(timespec="seconds"))
        self.meta.setdefault("python", "")
        self._write_json(self.dir / "meta.json", self.meta)
        self.warnings: list[dict] = []

    # ---------- 写 ----------
    def _write_json(self, path: Path, payload: dict) -> None:
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    @staticmethod
    def _dedup_records(records: list[dict]) -> list[dict]:
        """按 turn 去重，保留最后一次记录并维持首次出现位置。"""
        out: list[dict] = []
        seen: dict[int, int] = {}
        for rec in records:
            t = rec.get("turn")
            if t is not None and t in seen:
                out[seen[t]] = rec
            else:
                if t is not None:
                    seen[t] = len(out)
                out.append(rec)
        return out

    def _rebuild_warnings(self) -> None:
        self.warnings = []
        for r in self.records:
            for w in r.get("warnings") or []:
                self.warnings.append({"turn": r.get("turn"), "warning": w})

    def _atomic_rewrite_turns(self) -> None:
        tmp = self.turns_path.with_suffix(".jsonl.tmp")
        payload = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in self.records)
        tmp.write_text(payload, encoding="utf-8")
        os.replace(tmp, self.turns_path)

    def turn(self, record: dict) -> dict:
        """写入一回合的完整记录；同回合再次写入时原子替换旧记录。"""
        record = dict(record)
        record.setdefault("logged_at", datetime.now().isoformat(timespec="seconds"))
        t = record.get("turn")
        existing_idx = next(
            (i for i, r in enumerate(self.records) if t is not None and r.get("turn") == t),
            None,
        )
        if existing_idx is not None:
            self.records[existing_idx] = record
            self._atomic_rewrite_turns()
            self._rebuild_warnings()
        else:
            self.records.append(record)
            with self.turns_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            for w in record.get("warnings") or []:
                self.warnings.append({"turn": t, "warning": w})
        return record

    def panel(self, turn: int, lines: list[str]) -> str:
        """把 UmaAi 原始面板存成 raw/turnNNN.txt，返回相对路径。"""
        path = self.dir / "raw" / f"turn{int(turn):03d}.txt"
        # 去掉 ANSI 颜色码：以前存进去的 ESC[1;33m 在文本里看着就是乱码
        text = "\n".join(_ANSI.sub("", ln) for ln in lines)
        path.write_text(text, encoding="utf-8")
        return str(path.relative_to(self.dir))

    def shot(self, turn: int, src: str | Path, tag: str) -> str | None:
        """把 runtime/img 或内存帧复制进 shots/，返回相对路径（源不存在就返回 None）。"""
        from app.core import frame_store

        src = Path(src)
        dst = self.dir / "shots" / f"t{int(turn):03d}_{tag}.png"
        if frame_store.has_frame(src):
            saved = frame_store.save_png(src, dst)
            return str(saved.relative_to(self.dir)) if saved is not None else None
        if not src.exists():
            return None
        try:
            shutil.copy2(src, dst)
        except OSError:
            return None
        return str(dst.relative_to(self.dir))

    # ---------- 收尾 ----------
    def finish(self, summary: dict) -> Path:
        summary = dict(summary)
        summary.setdefault("finished_at", datetime.now().isoformat(timespec="seconds"))
        summary.setdefault("turns_logged", len(self.records))
        summary.setdefault("warnings", self.warnings)
        self._write_json(self.dir / "summary.json", summary)

        rows = self.records
        lines = [f"# 整局报告（{self.meta.get('started_at', '?')} 开始）", ""]
        lines.append(f"- 回合数：**{len(rows)}**　完成时间：{summary['finished_at']}")
        for k in ("final_turn", "final_date", "final_five", "final_vital", "final_pt",
                  "races", "conferences", "stop_reason"):
            if k in summary:
                lines.append(f"- {k}：`{summary[k]}`")
        lines.append("")
        if rows:
            lines.append("| 回合 | 日期 | 剩餘/UAF | 体力(当前/上限) | 干劲 | 五维 | 商量 | 推荐 | 执行 | 真值(速/耐/力/根/智/Pt) | 事件 |")
            lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
            for r in rows:
                five = r.get("five") or []
                gain = r.get("gain_truth") or {}
                vital = (f"{r.get('vital')}/{r.get('maxVital')}"
                         if r.get("maxVital") else str(r.get("vital")))
                motiv = r.get("motivation_name") or r.get("motivation") or "?"
                lines.append(
                    "| {t} | {d} | {rem}/{uaf} | {v} | {mo} | {f} | {c} | {act} | {ex} | {g} | {ev} |".format(
                        t=r.get("turn", "?"), d=(r.get("date") or "?").replace("|", "/"),
                        rem=r.get("remaining"), uaf=r.get("uaf_left"),
                        v=vital, mo=motiv, f="/".join(str(x) for x in five),
                        c=r.get("consult_stock"),
                        act=(r.get("action") or "?"),
                        ex=(r.get("executed") or "?"),
                        g="/".join(str(gain.get(k, "-")) for k in
                                   ("speed", "stamina", "power", "guts", "wisdom", "skill_pt")),
                        ev=(r.get("event") or "无").replace("|", "/"),
                    ))
        lines.append("")
        if self.warnings:
            lines.append("## 警告/异常")
            for w in self.warnings:
                lines.append(f"- 回合 {w['turn']}：{w['warning']}")
        (self.dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return self.dir


def git_rev() -> str:
    """当前 git 版本（拿不到就返回空串）。"""
    try:
        import subprocess

        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(ROOT),
                             capture_output=True, text=True, check=False)
        return (out.stdout or "").strip()
    except Exception:  # noqa: BLE001
        return ""
