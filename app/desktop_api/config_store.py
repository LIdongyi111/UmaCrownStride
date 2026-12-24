"""桌面端配置与 UmaAi 引擎参数读写（带校验与注释兼容）。"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core import adb as adb_mod
from app.core import skill_config as skill_cfg_mod
from app.core import strategy_config as strat_mod
from app.core import umaai

ROOT = Path(__file__).resolve().parents[2]

DEFAULT_APP_CONFIG: dict[str, Any] = {
    "adb_path": adb_mod.DEFAULT_ADB_PATH,
    "adb_serial": adb_mod.DEFAULT_ADB_SERIAL,
    "server": "cn",
    "minimize_to_tray": True,
    "notify_on_stop": True,
    "notify_on_finish": True,
}

DEFAULT_WEIGHT_CONFIG: dict[str, Any] = {
    "fiveStatusWeight": [1.0, 1.0, 1.0, 1.0, 1.0],
    "fiveStatusTarget": [0, 0, 0, 0, 0],
    "fiveStatusBelowTargetPenalty": [0.0, 0.0, 0.0, 0.0, 0.0],
    "skillScoreScale": 1.0,
    "ptScoreRateOverride": -1.0,
    "uafAllWinBonus": 0.0,
    "uafWinPerColorBonus": [0.0, 0.0, 0.0],
}

DEFAULT_AI_CONFIG: dict[str, Any] = {
    "radicalFactor": 3,
    "searchSingleMax": 5000,
    "maxDepth": 16,
    "searchTotalMax": 0,
    "searchCpuct": 1.0,
    "eventStrength": 20,
    "threadNum": 4,
    "batchSize": 256,
    "searchGroupSize": 1024,
    "communicationMode": "localfile",
}

DEFAULT_BENCH_DECK: dict[str, Any] = {
    "umaId": 106803,
    "umaStars": 3,
    "cards": [301884, 301784, 301614, 301734, 301574, 301874],
    "zhongmaBlue": [2, 2, 2, 0, 0],
}

_RE_BENCH_REPORT_ID = re.compile(r"^bench_report_[A-Za-z0-9_-]+$")


def _file_fingerprint(path: Path) -> str:
    if not path.is_file():
        return ""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()[:16]


def strip_json_comments(raw: str) -> str:
    """安全剥离 JSON 中的 // 行注释（保留字符串内的 // 如 http://）。"""
    out_lines: list[str] = []
    for line in raw.splitlines():
        in_str = False
        esc = False
        cut = len(line)
        for i, ch in enumerate(line):
            if esc:
                esc = False
                continue
            if ch == "\\" and in_str:
                esc = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if not in_str and ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
                cut = i
                break
        out_lines.append(line[:cut])
    # 兼容末尾多余逗号
    text = "\n".join(out_lines)
    return re.sub(r",(\s*[}\]])", r"\1", text)


def read_jsonc(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return dict(default)
    try:
        raw = path.read_text(encoding="utf-8-sig")
        obj = json.loads(strip_json_comments(raw))
        if isinstance(obj, dict):
            merged = dict(default)
            merged.update(obj)
            return merged
    except Exception:
        pass
    return dict(default)


def write_json_atomic(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


class ConfigStore:
    """集中管理桌面配置、前端方案、UmaAi 引擎配置与权重。"""

    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root or ROOT)
        self.runtime_dir = self.root / "runtime"
        self.app_config_path = self.runtime_dir / "app_config.json"
        self.ui_state_path = self.runtime_dir / "ui_state.json"
        self.strategy_config_path = self.runtime_dir / "strategy_config.json"
        self.profile_path = self.runtime_dir / "umaai_profile.json"
        self.custom_uma_dir = self.runtime_dir / "umaai_bin"
        self.models_dir = self.runtime_dir / "models"
        self.selfplay_dir = self.runtime_dir / "selfplay"
        self.weight_presets_path = self.runtime_dir / "weight_presets.json"
        self.skill_config_path = self.runtime_dir / "skill_config.json"

    # ---------- 应用配置 ----------
    def load_app_config(self) -> dict[str, Any]:
        cfg = dict(DEFAULT_APP_CONFIG)
        if self.app_config_path.exists():
            try:
                raw = json.loads(self.app_config_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    cfg.update({k: v for k, v in raw.items() if k in DEFAULT_APP_CONFIG})
            except Exception:
                pass
        return cfg

    def save_app_config(self, updates: dict[str, Any]) -> dict[str, Any]:
        cfg = self.load_app_config()
        if "adb_path" in updates and isinstance(updates["adb_path"], str):
            cfg["adb_path"] = updates["adb_path"].strip() or DEFAULT_APP_CONFIG["adb_path"]
        if "adb_serial" in updates and isinstance(updates["adb_serial"], str):
            cfg["adb_serial"] = updates["adb_serial"].strip() or DEFAULT_APP_CONFIG["adb_serial"]
        if updates.get("server") in ("cn", "tw"):
            cfg["server"] = updates["server"]
        for bkey in ("minimize_to_tray", "notify_on_stop", "notify_on_finish"):
            if bkey in updates:
                cfg[bkey] = bool(updates[bkey])
        write_json_atomic(self.app_config_path, cfg)
        return cfg

    # ---------- 前端方案持久化 ----------
    def load_ui_state(self) -> dict[str, Any] | None:
        if not self.ui_state_path.exists():
            return None
        try:
            obj = json.loads(self.ui_state_path.read_text(encoding="utf-8"))
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None

    def save_ui_state(self, state: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(state, dict):
            raise ValueError("ui_state 必须是 JSON 对象")
        write_json_atomic(self.ui_state_path, state)
        # 同步抽取当前激活方案到 runtime/strategy_config.json，保证后端引擎实时生效
        strat_cfg = strat_mod.extract_from_ui_state(state)
        strat_mod.save_strategy_config(strat_cfg, path=self.strategy_config_path)
        return {"ok": True, "path": str(self.ui_state_path), "strategy": strat_cfg}

    def load_strategy_config(self) -> dict[str, Any]:
        return strat_mod.load_strategy_config(path=self.strategy_config_path)

    def save_strategy_config(self, payload: dict[str, Any]) -> dict[str, Any]:
        cfg = strat_mod.save_strategy_config(payload, path=self.strategy_config_path)
        return {"ok": True, "path": str(self.strategy_config_path), "strategy": cfg}

    # ---------- UmaAi 引擎 / 搜索 / 权重 ----------
    def resolve_umaai(self) -> dict[str, Any]:
        """解析当前 UmaAi 运行配置（隔离支持自定义 root 用于单元测试）。"""
        if self.root == ROOT:
            rt = umaai.resolve_runtime(profile_file=self.profile_path)
            return rt
        prof: dict[str, Any] = {}
        if self.profile_path.exists():
            try:
                prof = json.loads(self.profile_path.read_text(encoding="utf-8"))
            except Exception:
                prof = {}
        uma_dir = Path(prof.get("uma_dir") or self.custom_uma_dir)
        exe_name = prof.get("exe_name") or "UmaAi.exe"
        return {
            "name": prof.get("name") or "custom",
            "source": "profile" if prof else "default",
            "uma_dir": uma_dir,
            "exe_path": uma_dir / exe_name,
            "model_path": uma_dir / "db" / "model.onnx",
            "ai_config_path": uma_dir / "aiConfig.json",
            "weight_config_path": uma_dir / "weightConfig.json",
        }

    def get_ai_status(self) -> dict[str, Any]:
        rt = self.resolve_umaai()
        uma_dir: Path = rt["uma_dir"]
        exe_path: Path = rt["exe_path"]
        model_path: Path = rt["model_path"]
        ai_cfg_path: Path = rt["ai_config_path"]
        weight_cfg_path: Path = rt["weight_config_path"]
        selfplay_exe = self.custom_uma_dir / "UmaSelfplay.exe"
        bench_exe = self.custom_uma_dir / "UmaBench.exe"
        train_py = self.root / ".venv-train" / "Scripts" / "python.exe"

        models: list[dict[str, Any]] = []
        if self.models_dir.exists():
            for p in sorted(self.models_dir.glob("*.onnx"), key=lambda x: x.stat().st_mtime, reverse=True):
                st = p.stat()
                models.append({
                    "name": p.name,
                    "path": str(p),
                    "size_mb": round(st.st_size / (1024 * 1024), 2),
                })

        return {
            "profile": {
                "name": rt["name"],
                "source": rt["source"],
                "uma_dir": str(uma_dir),
                "uma_dir_exists": uma_dir.exists(),
                "exe_path": str(exe_path),
                "exe_exists": exe_path.exists(),
                "custom_available": (self.custom_uma_dir / "UmaAi.exe").exists(),
                "official_available": (umaai.DEFAULT_UMA_DIR / "UmaAi.exe").exists(),
                "model_path": str(model_path),
                "model_exists": model_path.exists(),
                "model_size_mb": round(model_path.stat().st_size / (1024 * 1024), 2) if model_path.exists() else 0.0,
            },
            "aiConfig": read_jsonc(ai_cfg_path, DEFAULT_AI_CONFIG),
            "aiConfigPath": str(ai_cfg_path),
            "weightConfig": read_jsonc(weight_cfg_path, DEFAULT_WEIGHT_CONFIG),
            "weightConfigPath": str(weight_cfg_path),
            "skillConfig": self.load_skill_config(),
            "skillConfigPath": str(self.skill_config_path),
            "models": self.list_models(),
            "datasets": self.list_selfplay_datasets(),
            "weightPresets": self.load_weight_presets(),
            "training": {
                "selfplay_exe_exists": selfplay_exe.exists(),
                "train_venv_exists": train_py.exists(),
                "saved_models": models[:20],
            },
            "bench": {
                "bench_exe_exists": bench_exe.exists(),
                "default_deck": self.load_default_bench_deck(),
            },
        }

    def list_models(self) -> list[dict[str, Any]]:
        active_path = self.custom_uma_dir / "db" / "model.onnx"
        active_fp = _file_fingerprint(active_path)
        items: list[dict[str, Any]] = []
        seen: set[str] = set()

        def _add(p: Path, kind: str, label: str, deletable: bool) -> None:
            if not p.is_file():
                return
            rp = str(p.resolve())
            if rp in seen:
                return
            seen.add(rp)
            st = p.stat()
            fp = _file_fingerprint(p)
            items.append({
                "name": p.name,
                "label": label,
                "kind": kind,
                "path": rp,
                "size_mb": round(st.st_size / (1024 * 1024), 2),
                "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                "is_active": bool(active_fp and fp == active_fp),
                "deletable": deletable and not (active_fp and fp == active_fp),
            })

        official_model = umaai.DEFAULT_UMA_DIR / "db" / "model.onnx"
        if official_model.is_file():
            _add(official_model, "official", "官方原版基准脑子", False)

        db_dir = self.custom_uma_dir / "db"
        if db_dir.exists():
            for p in sorted(db_dir.glob("model_*backup*.onnx"), key=lambda x: x.stat().st_mtime, reverse=True):
                _add(p, "backup", f"自动备份 · {p.stem}", False)

        if self.models_dir.exists():
            for p in sorted(self.models_dir.glob("*.onnx"), key=lambda x: x.stat().st_mtime, reverse=True):
                _add(p, "custom", f"自训脑子 · {p.stem}", True)

        return items

    def load_default_bench_deck(self) -> dict[str, Any]:
        cfg_path = self.custom_uma_dir / "selfplayConfig.json"
        if cfg_path.is_file():
            try:
                data = read_jsonc(cfg_path, {})
                cards = list(data.get("fixedCards") or DEFAULT_BENCH_DECK["cards"])
                blue = list(data.get("fixedZhongmaBlue") or DEFAULT_BENCH_DECK["zhongmaBlue"])
                return {
                    "umaId": int(data.get("fixedUmaId") or DEFAULT_BENCH_DECK["umaId"]),
                    "umaStars": max(1, min(5, int(data.get("fixedUmaStars") or DEFAULT_BENCH_DECK["umaStars"]))),
                    "cards": [int(x) for x in cards[:6]] if len(cards) >= 6 else list(DEFAULT_BENCH_DECK["cards"]),
                    "zhongmaBlue": [int(x) for x in blue[:5]] if len(blue) >= 5 else list(DEFAULT_BENCH_DECK["zhongmaBlue"]),
                }
            except Exception:
                pass
        return {
            "umaId": DEFAULT_BENCH_DECK["umaId"],
            "umaStars": DEFAULT_BENCH_DECK["umaStars"],
            "cards": list(DEFAULT_BENCH_DECK["cards"]),
            "zhongmaBlue": list(DEFAULT_BENCH_DECK["zhongmaBlue"]),
        }

    def validate_model_path(self, model_path_str: str) -> Path:
        raw = str(model_path_str or "").strip()
        if not raw:
            raise ValueError("未指定模型路径")
        target = Path(raw).resolve()
        if not target.is_file() or target.suffix.lower() != ".onnx":
            raise ValueError(f"目标文件不存在或不是 .onnx 模型：{raw}")
        allowed_roots = [
            self.models_dir.resolve(),
            (self.custom_uma_dir / "db").resolve(),
            (umaai.DEFAULT_UMA_DIR / "db").resolve(),
        ]
        if not any(r == target.parent or r in target.parents for r in allowed_roots):
            raise ValueError("模型路径不在允许目录内")
        return target

    def activate_model(self, model_path_str: str) -> dict[str, Any]:
        target = self.validate_model_path(model_path_str)

        dst = self.custom_uma_dir / "db" / "model.onnx"
        dst.parent.mkdir(parents=True, exist_ok=True)
        orig_backup = dst.with_name("model_original_backup.onnx")
        if dst.is_file() and not orig_backup.exists():
            shutil.copy2(dst, orig_backup)
        if target != dst.resolve():
            shutil.copy2(target, dst)
        return self.get_ai_status()

    def _resolve_bench_report_path(self, report_id: str) -> tuple[str, Path]:
        clean = str(report_id or "").strip()
        if clean.endswith(".json"):
            clean = clean[:-5]
        if not clean or "/" in clean or "\\" in clean or ".." in clean or not _RE_BENCH_REPORT_ID.match(clean):
            raise ValueError(f"非法的测分报告 ID：{report_id}")
        runtime_dir = (self.root / "runtime").resolve()
        target = (runtime_dir / f"{clean}.json").resolve()
        if target.parent != runtime_dir:
            raise ValueError("非法测分报告路径")
        return clean, target

    def list_bench_reports(self, limit: int = 30) -> list[dict[str, Any]]:
        runtime_dir = self.root / "runtime"
        if not runtime_dir.exists():
            return []
        files = sorted(
            runtime_dir.glob("bench_report_*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        out: list[dict[str, Any]] = []
        for p in files[: max(1, limit)]:
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                rounds = data.get("rounds") if isinstance(data.get("rounds"), dict) else {}
                primary_key = "search" if isinstance(rounds.get("search"), dict) else "nosearch"
                primary = rounds.get(primary_key) if isinstance(rounds.get(primary_key), dict) else {}
                ra = primary.get("A") if isinstance(primary.get("A"), dict) else {}
                rb = primary.get("B") if isinstance(primary.get("B"), dict) else {}
                sa = float(ra.get("scoreMean", 0.0))
                sb = float(rb.get("scoreMean", 0.0))
                delta = round(sa - sb, 1)
                winner = "A" if delta > 1e-6 else ("B" if delta < -1e-6 else "tie")
                ns_r = rounds.get("nosearch") if isinstance(rounds.get("nosearch"), dict) else {}
                s_r = rounds.get("search") if isinstance(rounds.get("search"), dict) else {}
                st = p.stat()
                out.append({
                    "id": p.stem,
                    "filename": p.name,
                    "timestamp": str(data.get("timestamp") or p.stem.replace("bench_report_", "")),
                    "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    "nameA": str(data.get("nameA") or "模型 A"),
                    "nameB": str(data.get("nameB") or "模型 B"),
                    "modelA": str(data.get("modelA") or ""),
                    "modelB": str(data.get("modelB") or ""),
                    "modelASizeMB": data.get("modelASizeMB", 0),
                    "modelBSizeMB": data.get("modelBSizeMB", 0),
                    "deck": data.get("deck") or {},
                    "hasSearch": bool(s_r),
                    "primaryRound": primary_key,
                    "scoreA": round(sa, 1),
                    "scoreB": round(sb, 1),
                    "scoreDelta": delta,
                    "winner": winner,
                    "gamesNosearch": int((ns_r.get("A") or {}).get("totalGames", 0)) if isinstance(ns_r, dict) else 0,
                    "gamesSearch": int((s_r.get("A") or {}).get("totalGames", 0)) if isinstance(s_r, dict) else 0,
                })
            except Exception:
                continue
        return out

    def get_bench_report(self, report_id: str) -> dict[str, Any]:
        clean, target = self._resolve_bench_report_path(report_id)
        if not target.is_file():
            raise FileNotFoundError(f"未找到测分报告：{clean}")
        data = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("测分报告格式损坏")
        return {"id": clean, "filename": target.name, **data}

    def delete_bench_report(self, report_id: str) -> list[dict[str, Any]]:
        clean, target = self._resolve_bench_report_path(report_id)
        if not target.is_file():
            raise FileNotFoundError(f"未找到测分报告：{clean}")
        target.unlink()
        return self.list_bench_reports()

    def delete_model(self, filename: str) -> dict[str, Any]:
        if not filename or "/" in filename or "\\" in filename or ".." in filename or not filename.endswith(".onnx"):
            raise ValueError("非法的模型文件名")
        target = (self.models_dir / filename).resolve()
        if target.parent != self.models_dir.resolve() or not target.is_file():
            raise FileNotFoundError(f"未找到自训模型：{filename}")
        active_fp = _file_fingerprint(self.custom_uma_dir / "db" / "model.onnx")
        if active_fp and _file_fingerprint(target) == active_fp:
            raise ValueError("该模型当前正在使用，请先切换到其他脑子再删除")
        target.unlink()
        return self.get_ai_status()

    def list_selfplay_datasets(self) -> list[dict[str, Any]]:
        if not self.selfplay_dir.exists():
            return []
        out: list[dict[str, Any]] = []
        for d in sorted((p for p in self.selfplay_dir.iterdir() if p.is_dir()), key=lambda x: x.stat().st_mtime, reverse=True):
            npzs = list(d.glob("*.npz"))
            if not npzs:
                continue
            total_mb = round(sum(f.stat().st_size for f in npzs) / (1024 * 1024), 2)
            out.append({
                "name": d.name,
                "path": str(d.resolve()),
                "files": len(npzs),
                "size_mb": total_mb,
                "mtime": datetime.fromtimestamp(d.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
            })
        return out[:30]

    def load_weight_presets(self) -> list[dict[str, Any]]:
        if not self.weight_presets_path.exists():
            return []
        try:
            raw = json.loads(self.weight_presets_path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return raw
            if isinstance(raw, dict) and isinstance(raw.get("items"), list):
                return raw["items"]
        except Exception:
            pass
        return []

    def load_skill_config(self) -> dict[str, Any]:
        return skill_cfg_mod.load_skill_config(path=self.skill_config_path)

    def save_skill_config(self, payload: dict[str, Any]) -> dict[str, Any]:
        cfg = skill_cfg_mod.save_skill_config(payload, path=self.skill_config_path)
        return {"ok": True, "path": str(self.skill_config_path), "skillConfig": cfg}

    def reset_skill_config(self) -> dict[str, Any]:
        return self.save_skill_config(skill_cfg_mod.DEFAULT_SKILL_CONFIG)

    def save_weight_preset(
        self,
        name: str,
        weight_config: dict[str, Any],
        note: str = "",
        skill_config: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        clean_name = name.strip()
        if not clean_name or len(clean_name) > 40:
            raise ValueError("配方名称不能为空且不超过 40 字")
        # 保存自定义配方时顺手把当前权重与技能配置一并落盘生效，避免忘记点「保存并应用」白练一趟
        saved_w = self.save_weight_config(weight_config)["weightConfig"]
        saved_sk = (
            self.save_skill_config(skill_config)["skillConfig"]
            if isinstance(skill_config, dict)
            else self.load_skill_config()
        )
        presets = self.load_weight_presets()
        entry = {
            "name": clean_name,
            "note": note.strip()[:80],
            "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "weights": saved_w,
            "skill_config": saved_sk,
        }
        presets = [p for p in presets if p.get("name") != clean_name]
        presets.insert(0, entry)
        write_json_atomic(self.weight_presets_path, {"items": presets[:30]})
        return presets[:30]

    def delete_weight_preset(self, name: str) -> list[dict[str, Any]]:
        presets = [p for p in self.load_weight_presets() if p.get("name") != name]
        write_json_atomic(self.weight_presets_path, {"items": presets})
        return presets

    def set_ai_profile(self, mode: str, custom_dir: str | None = None) -> dict[str, Any]:
        if mode not in ("custom", "official"):
            raise ValueError("profile mode 仅支持 custom 或 official")
        prof: dict[str, Any] = {}
        if self.profile_path.exists():
            try:
                prof = json.loads(self.profile_path.read_text(encoding="utf-8"))
            except Exception:
                prof = {}
        prof["name"] = mode
        if custom_dir:
            prof["uma_dir"] = str(Path(custom_dir).resolve())
        elif mode == "custom":
            prof["uma_dir"] = str(self.custom_uma_dir)
        else:
            prof["uma_dir"] = str(umaai.DEFAULT_UMA_DIR)
        write_json_atomic(self.profile_path, prof)
        return self.get_ai_status()

    def save_ai_config(self, payload: dict[str, Any]) -> dict[str, Any]:
        rt = self.resolve_umaai()
        ai_cfg_path: Path = rt["ai_config_path"]
        current = read_jsonc(ai_cfg_path, DEFAULT_AI_CONFIG)

        if "radicalFactor" in payload:
            rf = float(payload["radicalFactor"])
            if not (0.1 <= rf <= 20.0):
                raise ValueError("radicalFactor 必须在 0.1 ~ 20 之间")
            current["radicalFactor"] = int(rf) if rf.is_integer() else round(rf, 2)
        if "searchSingleMax" in payload:
            sm = int(payload["searchSingleMax"])
            if not (64 <= sm <= 200000):
                raise ValueError("searchSingleMax 必须在 64 ~ 200000 之间")
            current["searchSingleMax"] = sm
        if "maxDepth" in payload:
            md = int(payload["maxDepth"])
            if not (1 <= md <= 78):
                raise ValueError("maxDepth 必须在 1 ~ 78 之间")
            current["maxDepth"] = md
        if "searchTotalMax" in payload:
            stm = int(payload["searchTotalMax"])
            if not (0 <= stm <= 500000):
                raise ValueError("searchTotalMax 必须在 0 ~ 500000 之间")
            current["searchTotalMax"] = stm
        if "searchCpuct" in payload:
            cp = round(float(payload["searchCpuct"]), 3)
            if not (0.1 <= cp <= 10.0):
                raise ValueError("searchCpuct 必须在 0.1 ~ 10 之间")
            current["searchCpuct"] = cp
        if "eventStrength" in payload:
            es = int(payload["eventStrength"])
            if not (0 <= es <= 100):
                raise ValueError("eventStrength 必须在 0 ~ 100 之间")
            current["eventStrength"] = es
        if "threadNum" in payload:
            tn = int(payload["threadNum"])
            if not (1 <= tn <= 32):
                raise ValueError("threadNum 必须在 1 ~ 32 之间")
            current["threadNum"] = tn
        if "batchSize" in payload:
            bs = int(payload["batchSize"])
            if not (16 <= bs <= 2048):
                raise ValueError("batchSize 必须在 16 ~ 2048 之间")
            current["batchSize"] = bs
        if "searchGroupSize" in payload:
            sgs = int(payload["searchGroupSize"])
            if not (16 <= sgs <= 8192):
                raise ValueError("searchGroupSize 必须在 16 ~ 8192 之间")
            current["searchGroupSize"] = sgs
        current["communicationMode"] = "localfile"

        write_json_atomic(ai_cfg_path, current)
        return {"ok": True, "path": str(ai_cfg_path), "aiConfig": current}

    def save_weight_config(self, payload: dict[str, Any]) -> dict[str, Any]:
        rt = self.resolve_umaai()
        weight_cfg_path: Path = rt["weight_config_path"]
        current = read_jsonc(weight_cfg_path, DEFAULT_WEIGHT_CONFIG)

        def _vec(key: str, expected_len: int, cast_fn, lo: float, hi: float):
            if key not in payload:
                return
            arr = payload[key]
            if not isinstance(arr, list) or len(arr) != expected_len:
                raise ValueError(f"{key} 必须是长度为 {expected_len} 的数组")
            parsed = []
            for x in arr:
                v = cast_fn(x)
                if not (lo <= float(v) <= hi):
                    raise ValueError(f"{key} 数值超出允许范围 [{lo}, {hi}]")
                parsed.append(v)
            current[key] = parsed

        _vec("fiveStatusWeight", 5, lambda x: round(float(x), 4), 0.0, 5.0)
        _vec("fiveStatusTarget", 5, lambda x: int(round(float(x))), 0, 2500)
        _vec("fiveStatusBelowTargetPenalty", 5, lambda x: round(float(x), 4), 0.0, 50.0)
        _vec("uafWinPerColorBonus", 3, lambda x: round(float(x), 2), -5000.0, 5000.0)

        if "skillScoreScale" in payload:
            sc = round(float(payload["skillScoreScale"]), 4)
            if not (0.0 <= sc <= 5.0):
                raise ValueError("skillScoreScale 必须在 0 ~ 5 之间")
            current["skillScoreScale"] = sc
        if "ptScoreRateOverride" in payload:
            pt = round(float(payload["ptScoreRateOverride"]), 4)
            if not (-1.0 <= pt <= 10.0):
                raise ValueError("ptScoreRateOverride 必须在 -1 ~ 10 之间")
            current["ptScoreRateOverride"] = pt
        if "uafAllWinBonus" in payload:
            wb = round(float(payload["uafAllWinBonus"]), 2)
            if not (-10000.0 <= wb <= 10000.0):
                raise ValueError("uafAllWinBonus 必须在 -10000 ~ 10000 之间")
            current["uafAllWinBonus"] = wb

        write_json_atomic(weight_cfg_path, current)
        return {"ok": True, "path": str(weight_cfg_path), "weightConfig": current}

    def reset_weight_config(self) -> dict[str, Any]:
        return self.save_weight_config(DEFAULT_WEIGHT_CONFIG)
