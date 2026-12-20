"""读取项目剧本插件、实时状态、最新游戏画面与历史 Runs 日志。"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.scenarios import DEFAULT_SCENARIO, get_scenario, list_scenarios

ROOT = Path(__file__).resolve().parents[2]
_SAFE_NAME = re.compile(r"^[A-Za-z0-9._-]+$")
_MOTIV_NAMES = {1: "极差", 2: "不佳", 3: "普通", 4: "良好", 5: "绝佳"}


def _read_json_safe(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


class RunsReader:
    """只读视图：剧本列表 / runtime 状态 / 截图 / 历史运行日志。"""

    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root or ROOT)
        self.runtime_dir = self.root / "runtime"
        self.runs_dir = self.runtime_dir / "runs"
        self.img_dir = self.runtime_dir / "img"
        self.cards_dir = self.root / "data" / "cards"
        self.uma_icons_dir = self.root / "data" / "uma_icons"
        self.data_dir = self.root / "data"

    def get_scenarios(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for name in list_scenarios():
            sc = get_scenario(name)
            out.append({
                "name": sc.name,
                "display_name": getattr(sc, "display_name", sc.name),
                "is_default": sc.name == DEFAULT_SCENARIO,
            })
        return out

    def get_latest_screen_path(self) -> Path | None:
        if not self.img_dir.exists():
            return None
        # 优先看主循环与实时面板的常用截图，否则取最新修改的 PNG
        preferred = [
            "loop_turn.png",
            "loop_screen.png",
            "live.png",
            "desktop_preview.png",
            "exec_screen.png",
        ]
        candidates: list[Path] = []
        for fn in preferred:
            p = self.img_dir / fn
            if p.is_file():
                candidates.append(p)
        if not candidates:
            candidates = [p for p in self.img_dir.glob("*.png") if p.is_file()]
        if not candidates:
            return None
        return max(candidates, key=lambda p: p.stat().st_mtime)

    def get_live_state(self) -> dict[str, Any]:
        state = _read_json_safe(self.runtime_dir / "state.json") or {}
        deck = _read_json_safe(self.runtime_dir / "deck.json")
        panel_path = self.runtime_dir / "panel.txt"
        panel_txt = ""
        if panel_path.exists():
            try:
                panel_txt = panel_path.read_text(encoding="utf-8", errors="replace")[-4000:]
            except OSError:
                pass
        screen_path = self.get_latest_screen_path()
        motiv = state.get("motivation")
        return {
            "has_state": bool(state),
            "turn": state.get("turn"),
            "fiveStatus": state.get("fiveStatus") or [],
            "fiveStatusLimit": state.get("fiveStatusLimit") or [],
            "skillPt": state.get("skillPt"),
            "vital": state.get("vital"),
            "maxVital": state.get("maxVital"),
            "motivation": motiv,
            "motivation_name": _MOTIV_NAMES.get(int(motiv), "未知") if isinstance(motiv, int) else "未知",
            "uaf_trainingColor": state.get("uaf_trainingColor") or [],
            "uaf_trainingLevel": state.get("uaf_trainingLevel") or [],
            "uaf_xiangtanRemain": state.get("uaf_xiangtanRemain"),
            "uaf_buffActivated": state.get("uaf_buffActivated") or [],
            "uaf_buffNum": state.get("uaf_buffNum") or [],
            "deck": deck,
            "panel_text": panel_txt,
            "screen": {
                "exists": screen_path is not None,
                "name": screen_path.name if screen_path else None,
                "mtime": screen_path.stat().st_mtime if screen_path else 0,
            },
        }

    def list_runs(self, limit: int = 30) -> list[dict[str, Any]]:
        if not self.runs_dir.exists():
            return []
        dirs = sorted(
            (d for d in self.runs_dir.iterdir() if d.is_dir()),
            key=lambda d: d.stat().st_mtime,
            reverse=True,
        )
        items: list[dict[str, Any]] = []
        for d in dirs[:limit]:
            meta = _read_json_safe(d / "meta.json") or {}
            summary = _read_json_safe(d / "summary.json") or {}
            turns_path = d / "turns.jsonl"
            turns_count = summary.get("turns_logged")
            if turns_count is None and turns_path.exists():
                try:
                    turns_count = sum(1 for ln in turns_path.read_text(encoding="utf-8").splitlines() if ln.strip())
                except OSError:
                    turns_count = 0
            zip_path = d.parent / f"{d.name}.zip"
            final_five = summary.get("final_five") or []
            items.append({
                "id": d.name,
                "dir_path": str(d),
                "zip_path": str(zip_path) if zip_path.exists() else None,
                "has_zip": zip_path.exists(),
                "has_report": (d / "summary.md").exists(),
                "started_at": meta.get("started_at"),
                "finished_at": summary.get("finished_at"),
                "scenario": meta.get("scenario") or "uaf",
                "umaai_profile": meta.get("umaai_profile") or "",
                "max_turns": meta.get("max_turns"),
                "turns_logged": turns_count or 0,
                "final_turn": summary.get("final_turn"),
                "final_date": summary.get("final_date"),
                "final_five": final_five,
                "final_stat_sum": sum(final_five) if isinstance(final_five, list) and final_five else 0,
                "final_vital": summary.get("final_vital"),
                "final_maxVital": summary.get("final_maxVital"),
                "final_motivation": summary.get("final_motivation"),
                "final_pt": summary.get("final_pt"),
                "races": summary.get("races", 0),
                "conferences": summary.get("conferences", 0),
                "stop_reason": summary.get("stop_reason"),
                "warnings_count": len(summary.get("warnings") or []),
                "deck": meta.get("deck"),
            })
        return items

    def _safe_run_dir(self, run_id: str) -> Path:
        if not run_id or not _SAFE_NAME.match(run_id):
            raise ValueError("非法的 run_id")
        target = (self.runs_dir / run_id).resolve()
        if self.runs_dir.resolve() not in target.parents:
            raise ValueError("路径越界")
        if not target.is_dir():
            raise FileNotFoundError(f"未找到日志目录：{run_id}")
        return target

    def get_run_detail(self, run_id: str) -> dict[str, Any]:
        d = self._safe_run_dir(run_id)
        meta = _read_json_safe(d / "meta.json") or {}
        summary = _read_json_safe(d / "summary.json") or {}
        turns: list[dict[str, Any]] = []
        turns_path = d / "turns.jsonl"
        keep_keys = (
            "turn", "date", "remaining", "uaf_left", "status", "five", "attr_sum",
            "vital", "maxVital", "motivation", "motivation_name", "skillPt",
            "action", "score", "executed", "tile", "gain_truth", "event",
            "consult_stock", "consult_decision", "levels", "level_totals",
            "buff_active", "buff_num", "warnings", "screenshots", "career_finished", "logged_at",
        )
        if turns_path.exists():
            for line in turns_path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                    turns.append({k: rec.get(k) for k in keep_keys if k in rec})
                except json.JSONDecodeError:
                    continue

        report_md = ""
        report_path = d / "summary.md"
        if report_path.exists():
            try:
                report_md = report_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
        zip_path = d.parent / f"{d.name}.zip"
        return {
            "id": d.name,
            "dir_path": str(d),
            "zip_path": str(zip_path) if zip_path.exists() else None,
            "meta": meta,
            "summary": summary,
            "turns": turns,
            "report_md": report_md,
        }

    def get_run_shot_path(self, run_id: str, filename: str) -> Path:
        if not filename or not _SAFE_NAME.match(filename):
            raise ValueError("非法的截图文件名")
        d = self._safe_run_dir(run_id)
        target = (d / "shots" / filename).resolve()
        if (d / "shots").resolve() not in target.parents or not target.is_file():
            raise FileNotFoundError(f"未找到截图：{filename}")
        return target

    def get_card_image_path(self, card_id: str) -> Path | None:
        if not card_id or not card_id.isdigit():
            return None
        p = self.cards_dir / f"{card_id}.png"
        return p if p.is_file() else None

    def get_uma_image_path(self, uma_id: str) -> Path | None:
        if not uma_id or not uma_id.isdigit():
            return None
        p = self.uma_icons_dir / f"{uma_id}.png"
        return p if p.is_file() else None

    def get_cn_catalog(self) -> dict[str, Any]:
        from app.core import events as events_mod

        umas_doc = _read_json_safe(self.data_dir / "cn_umas.json") or {}
        cards_doc = _read_json_safe(self.data_dir / "cn_cards.json") or {}
        return {
            "umas": umas_doc.get("items") or [],
            "cards": cards_doc.get("items") or [],
            "card_events": events_mod.export_ui_events_catalog(),
            "umas_synced_at": umas_doc.get("synced_at"),
            "cards_synced_at": cards_doc.get("synced_at"),
        }

    def get_skill_catalog(self) -> dict[str, Any]:
        doc = _read_json_safe(self.data_dir / "cn_skills.json") or {}
        skills = doc.get("skills") if isinstance(doc, dict) else []
        if not isinstance(skills, list):
            skills = []
        return {
            "count": len(skills),
            "updated_at": doc.get("updated_at") if isinstance(doc, dict) else None,
            "skills": skills,
        }
