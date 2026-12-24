"""桌面端后台子进程托管（育成主循环 / 自训练流水线 / 工具箱 + SSE 事件总线）。"""

from __future__ import annotations

import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any

from app.core.adb import Adb, AdbConfig
from app.desktop_api.config_store import ConfigStore

ROOT = Path(__file__).resolve().parents[2]
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_RE_LOG_DIR = re.compile(r"\[log\]\s*整局日志\s*→\s*(.+)")
_RE_TURN_HDR = re.compile(r"回合\s*(\d+)（([^）]+)）")
_RE_STOP = re.compile(r"\[stop\]\s*(.+)")
_RE_STAGE = re.compile(r"\[stage\s+(\d)/4\]\s*(.+)")
_RE_BENCH_PHASE = re.compile(r"\[bench\s+(\d)/2\]\s*(.+)")
_RE_BENCH_REPORT = re.compile(r"\[bench_report\]\s*(\S+)")
_RE_SAFE_NAME = re.compile(r"^[A-Za-z0-9._-]+$")
_ALLOWED_MODEL_TYPES = {"ems", "tf", "res", "tl", "ems2"}


class EventBus:
    """线程安全的轻量发布-订阅总线（驱动 SSE 实时流）。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subs: set[queue.Queue[tuple[str, dict[str, Any]]]] = set()
        self._logs: dict[str, deque[dict[str, Any]]] = {
            "career": deque(maxlen=400),
            "train": deque(maxlen=400),
            "bench": deque(maxlen=400),
            "tool": deque(maxlen=400),
        }

    def subscribe(self) -> queue.Queue[tuple[str, dict[str, Any]]]:
        q: queue.Queue[tuple[str, dict[str, Any]]] = queue.Queue(maxsize=256)
        with self._lock:
            self._subs.add(q)
        return q

    def unsubscribe(self, q: queue.Queue[tuple[str, dict[str, Any]]]) -> None:
        with self._lock:
            self._subs.discard(q)

    def recent_logs(self, slot: str) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._logs.get(slot, ()))

    def clear_logs(self, slot: str) -> None:
        with self._lock:
            if slot in self._logs:
                self._logs[slot].clear()

    def publish(self, event: str, data: dict[str, Any]) -> None:
        if event.endswith("_log"):
            slot = event.split("_", 1)[0]
            with self._lock:
                if slot in self._logs:
                    self._logs[slot].append(data)
        with self._lock:
            subs = list(self._subs)
        for q in subs:
            try:
                q.put_nowait((event, data))
            except queue.Full:
                try:
                    q.get_nowait()
                    q.put_nowait((event, data))
                except queue.Empty:
                    pass


def _kill_proc_tree(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            capture_output=True,
            check=False,
        )
    else:
        proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def build_tool_catalog(py_exe: str, scenario: str = "uaf") -> list[dict[str, Any]]:
    """桌面端白名单工具目录（可一键执行，也给出标准 PowerShell 5.1 命令）。"""
    sc = scenario if _RE_SAFE_NAME.match(scenario or "") else "uaf"
    return [
        {
            "id": "probe_screen",
            "category": "诊断与只读",
            "name": "探测当前画面",
            "desc": "截图并识别当前游戏界面类型与置信度（只读，不点击）",
            "writes_game": False,
            "args": ["tools/probe_screen.py"],
            "cmd_ps": f'& "{py_exe}" tools/probe_screen.py',
        },
        {
            "id": "live_panel",
            "category": "诊断与只读",
            "name": "实时决策面板 (单次)",
            "desc": "截图读五维/体力/干劲并问一次 UmaAi（只读，不点游戏）",
            "writes_game": False,
            "args": ["tools/live_panel.py"],
            "cmd_ps": f'& "{py_exe}" tools/live_panel.py',
        },
        {
            "id": "umaai_profile",
            "category": "引擎与校验",
            "name": "查看 UmaAi 引擎状态",
            "desc": "检查当前生效引擎目录、模型大小、aiConfig 与 weightConfig",
            "writes_game": False,
            "args": ["tools/umaai_profile.py", "--show"],
            "cmd_ps": f'& "{py_exe}" tools/umaai_profile.py --show',
        },
        {
            "id": "verify_run",
            "category": "引擎与校验",
            "name": "审计最近一局日志",
            "desc": "对最近一局 runtime/runs 做字段完整度与异常审计",
            "writes_game": False,
            "args": ["tools/verify_run.py"],
            "cmd_ps": f'& "{py_exe}" tools/verify_run.py',
        },
        {
            "id": "verify_fan_plan",
            "category": "引擎与校验",
            "name": "审计粉丝赛程规划",
            "desc": "核对最近一局粉丝缺口计算与补赛决策日志",
            "writes_game": False,
            "args": ["tools/verify_fan_plan_log.py"],
            "cmd_ps": f'& "{py_exe}" tools/verify_fan_plan_log.py',
        },
        {
            "id": "unit_tests",
            "category": "引擎与校验",
            "name": "离线单元测试 (全量回归)",
            "desc": "不碰模拟器，运行 tests/ 下全部离线单元测试",
            "writes_game": False,
            "args": ["-m", "unittest", "discover", "-s", "tests", "-v"],
            "cmd_ps": f'& "{py_exe}" -m unittest discover -s tests -v',
        },
        {
            "id": "sync_bwiki_cn",
            "category": "引擎与校验",
            "name": "同步国服全量图鉴 (B站Wiki)",
            "desc": "从 B站 Wiki 拉取最新简中赛马娘与协助卡图鉴并补齐本地图标",
            "writes_game": False,
            "args": ["tools/sync_bwiki_cn_catalog.py"],
            "cmd_ps": f'& "{py_exe}" tools/sync_bwiki_cn_catalog.py',
        },
        {
            "id": "read_deck",
            "category": "开局与读取",
            "name": "读取协助卡组",
            "desc": "识别当前 6 张协助卡与突破等级并写入 runtime/deck.json",
            "writes_game": True,
            "args": ["tools/read_deck.py", "--scenario", sc],
            "cmd_ps": f'& "{py_exe}" tools/read_deck.py --scenario {sc}',
        },
        {
            "id": "read_aptitude",
            "category": "开局与读取",
            "name": "读取马娘资质",
            "desc": "读取场地/距离/脚质适性并写入 state.json",
            "writes_game": True,
            "args": ["tools/read_aptitude.py"],
            "cmd_ps": f'& "{py_exe}" tools/read_aptitude.py',
        },
        {
            "id": "read_placement",
            "category": "开局与读取",
            "name": "读取 5 格站位与羁绊",
            "desc": "依次选中 5 格读取人头站位、颜色、羁绊与 hint（不点确定）",
            "writes_game": True,
            "args": ["tools/read_placement.py", "--scenario", sc],
            "cmd_ps": f'& "{py_exe}" tools/read_placement.py --scenario {sc}',
        },
        {
            "id": "start_career",
            "category": "开局与读取",
            "name": "自动开局 (卡组 1)",
            "desc": "在大厅界面自动选目标剧本、默认马娘/种马、卡组 1 并进入培育",
            "writes_game": True,
            "args": ["tools/start_career.py", "--go", "--deck", "1", "--scenario", sc],
            "cmd_ps": f'& "{py_exe}" tools/start_career.py --go --deck 1 --scenario {sc}',
        },
        {
            "id": "execute_turn_dry",
            "category": "单步调试 (试算不点)",
            "name": "单回合试算 (Dry-Run)",
            "desc": "问 UmaAi 推荐与商量决策但不实际点击确认",
            "writes_game": False,
            "args": ["tools/execute_turn.py", "--scenario", sc],
            "cmd_ps": f'& "{py_exe}" tools/execute_turn.py --scenario {sc}',
        },
        {
            "id": "do_race_dry",
            "category": "单步调试 (试算不点)",
            "name": "比赛流程探测 (Dry-Run)",
            "desc": "检查当前比赛界面与可选赛事，不实际出战",
            "writes_game": False,
            "args": ["tools/do_race.py", "--scenario", sc],
            "cmd_ps": f'& "{py_exe}" tools/do_race.py --scenario {sc}',
        },
        {
            "id": "do_outing_dry",
            "category": "单步调试 (试算不点)",
            "name": "外出/友人探测 (Dry-Run)",
            "desc": "探测外出按钮与友人事件入口，不实际点击",
            "writes_game": False,
            "args": ["tools/do_outing.py", "--scenario", sc],
            "cmd_ps": f'& "{py_exe}" tools/do_outing.py --scenario {sc}',
        },
        {
            "id": "do_uaf_dry",
            "category": "单步调试 (试算不点)",
            "name": "U.A.F. 大会探测 (Dry-Run)",
            "desc": "检查 U.A.F. 大会入口与跳过按钮，不实际点击",
            "writes_game": False,
            "args": ["tools/do_uaf.py"],
            "cmd_ps": f'& "{py_exe}" tools/do_uaf.py',
        },
        {
            "id": "skill_buy_dry_run",
            "category": "单步调试 (试算不点)",
            "name": "技能页扫描试算 (不花 Pt)",
            "desc": "扫描技能页全部可学技能并按当前优先级试算清单，绝不点确认",
            "writes_game": False,
            "args": ["tools/buy_skills.py", "--dry-run"],
            "cmd_ps": f'& "{py_exe}" tools/buy_skills.py --dry-run',
        },
        {
            "id": "skill_buy_live",
            "category": "开局与读取",
            "name": "立即自动点技能 (终局模式)",
            "desc": "按「AI 权重」里配置的必点/优先/价格规则立即扫描并点完技能",
            "writes_game": True,
            "args": ["tools/buy_skills.py", "--phase", "final"],
            "cmd_ps": f'& "{py_exe}" tools/buy_skills.py --phase final',
        },
        {
            "id": "sync_wiki_skills",
            "category": "资源同步",
            "name": "从 BWiki 刷新简中技能库",
            "desc": "联网拉取 BWiki 最新简中技能并合并进 data/cn_skills.json",
            "writes_game": False,
            "args": ["tools/sync_wiki_skills.py", "--from-wiki"],
            "cmd_ps": f'& "{py_exe}" tools/sync_wiki_skills.py --from-wiki',
        },
    ]


class ProcessManager:
    """统一管理育成主循环、模型训练与单次工具脚本子进程。"""

    def __init__(self, root: Path, config_store: ConfigStore, bus: EventBus) -> None:
        self.root = Path(root)
        self.config_store = config_store
        self.bus = bus
        self.py_exe = sys.executable
        self.stop_flag = self.root / "runtime" / "stop.flag"
        self.pause_flag = self.root / "runtime" / "pause.flag"
        self._lock = threading.Lock()
        self._live_ipc_lock = threading.Lock()
        self._live_ipc: Any = None
        self._live_ipc_failed_until: float = 0.0

        self._procs: dict[str, subprocess.Popen[str] | None] = {
            "career": None,
            "train": None,
            "bench": None,
            "tool": None,
        }
        self._states: dict[str, dict[str, Any]] = {
            "career": {
                "status": "idle",
                "pid": None,
                "started_at": None,
                "finished_at": None,
                "returncode": None,
                "scenario": "uaf",
                "active_run_id": None,
                "current_turn": None,
                "current_date": None,
                "stop_reason": None,
                "career_finished": False,
                "last_params": None,
                "cmd": [],
            },
            "train": {
                "status": "idle",
                "pid": None,
                "started_at": None,
                "finished_at": None,
                "returncode": None,
                "mode": None,
                "savename": None,
                "stage": 0,
                "stage_label": "",
                "cmd": [],
            },
            "bench": {
                "status": "idle",
                "pid": None,
                "started_at": None,
                "finished_at": None,
                "returncode": None,
                "action": None,
                "phase": 0,
                "phase_label": "",
                "name_a": None,
                "name_b": None,
                "model_a": None,
                "model_b": None,
                "report_id": None,
                "cmd": [],
            },
            "tool": {
                "status": "idle",
                "pid": None,
                "started_at": None,
                "finished_at": None,
                "returncode": None,
                "tool_id": None,
                "tool_name": None,
                "cmd": [],
            },
        }

    def _child_env(self) -> dict[str, str]:
        cfg = self.config_store.load_app_config()
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        env["PYTHONUNBUFFERED"] = "1"
        env["UMAAUTO_ADB_PATH"] = str(cfg.get("adb_path") or "")
        env["UMAAUTO_ADB_SERIAL"] = str(cfg.get("adb_serial") or "")
        return env

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            return {k: dict(v) for k, v in self._states.items()}

    def is_busy_adb(self) -> bool:
        with self._lock:
            return self._states["career"]["status"] in ("running", "stopping") or self._states["tool"]["status"] == "running"

    # ---------- ADB 探测与安全截屏 ----------
    def check_adb(self) -> dict[str, Any]:
        cfg = self.config_store.load_app_config()
        adb_path = str(cfg.get("adb_path") or "")
        adb_serial = str(cfg.get("adb_serial") or "")
        if not Path(adb_path).exists():
            return {
                "ok": False,
                "connected": False,
                "adb_path": adb_path,
                "adb_serial": adb_serial,
                "error": f"找不到 adb.exe：{adb_path}",
            }
        adb = Adb(AdbConfig(path=adb_path, serial=adb_serial, timeout=10))
        try:
            adb.ensure_connected()
            w, h = adb.resolution()
            fg = adb.foreground()
            return {
                "ok": True,
                "connected": True,
                "adb_path": adb_path,
                "adb_serial": adb_serial,
                "resolution": f"{w}x{h}",
                "width": w,
                "height": h,
                "resolution_ok": (w == 720 and h == 1280),
                "foreground": fg,
            }
        except Exception as exc:
            return {
                "ok": False,
                "connected": False,
                "adb_path": adb_path,
                "adb_serial": adb_serial,
                "error": str(exc),
            }

    def capture_screen_if_idle(self) -> dict[str, Any]:
        if self.is_busy_adb():
            raise RuntimeError("脚本正在运行中，已自动复用脚本截图，空闲时才允许手动刷新画面")
        cfg = self.config_store.load_app_config()
        adb = Adb(AdbConfig(path=cfg["adb_path"], serial=cfg["adb_serial"], timeout=15))
        dst = self.root / "runtime" / "img" / "desktop_preview.png"
        adb.screenshot(dst, persist=True)
        return {"ok": True, "name": dst.name, "mtime": dst.stat().st_mtime}

    def capture_live_jpeg(self, *, quality: int = 76, max_height: int = 960) -> bytes | None:
        """极速内存抓帧（优先常驻 MuMu IPC，单帧 ~15ms 不写盘不抢 ADB），返回 JPEG 字节。"""
        import cv2
        import numpy as np

        now = time.monotonic()
        with self._live_ipc_lock:
            if now >= self._live_ipc_failed_until:
                try:
                    if self._live_ipc is None or not getattr(self._live_ipc, "connected", False):
                        from app.core.mumu_ipc import try_create_mumu_ipc

                        cfg = self.config_store.load_app_config()
                        adb_path = str(cfg.get("adb_path") or "")
                        serial = str(cfg.get("adb_serial") or "127.0.0.1:16384")
                        self._live_ipc = try_create_mumu_ipc(adb_path, serial)
                    if self._live_ipc is not None:
                        rgb = self._live_ipc.capture_rgb()
                        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
                        h, w = bgr.shape[:2]
                        if max_height > 0 and h > max_height:
                            scale = max_height / float(h)
                            bgr = cv2.resize(bgr, (max(1, int(round(w * scale))), max_height), interpolation=cv2.INTER_AREA)
                        ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
                        if ok:
                            return bytes(buf)
                    else:
                        self._live_ipc_failed_until = now + 5.0
                except Exception:  # noqa: BLE001
                    try:
                        if self._live_ipc is not None:
                            self._live_ipc.close()
                    except Exception:  # noqa: BLE001
                        pass
                    self._live_ipc = None
                    self._live_ipc_failed_until = now + 5.0
        return None

    # ---------- 育成主循环 ----------
    def start_career(self, params: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if self._states["career"]["status"] in ("running", "stopping"):
                raise RuntimeError("育成主循环正在运行中，请先停手再启动")

        scenario = str(params.get("scenario") or "uaf").strip()
        if not _RE_SAFE_NAME.match(scenario):
            raise ValueError("非法的剧本名称")
        max_turns = max(1, min(200, int(params.get("max_turns") or 78)))
        deck = max(1, min(10, int(params.get("deck") or 1)))
        loops = max(1, min(99, int(params.get("loops") or 1)))
        auto_start = bool(params.get("auto_start", True))
        auto_settle = bool(params.get("auto_settle", True))
        save_screenshots = bool(params.get("save_screenshots", False))
        force_refill_once = bool(params.get("force_refill_once", False))
        run_name = str(params.get("run_name") or "").strip()
        if run_name and not _RE_SAFE_NAME.match(run_name):
            raise ValueError("日志目录名仅允许字母、数字、下划线、点或短横线")
        start_turn = params.get("turn")

        # 若前端传了显式策略覆盖字段，先落盘到 runtime/strategy_config.json
        cur_strat = self.config_store.load_strategy_config()
        cur_strat["scenario"] = scenario
        cur_strat["deck_index"] = deck
        cur_strat["loop_count"] = loops
        cur_strat["auto_settle"] = auto_settle
        cur_strat["save_screenshots"] = save_screenshots
        for k_in, k_out in (
            ("server", "server"),
            ("uma_id", "uma_id"),
            ("uma_name", "uma_name"),
            ("borrow_card_id", "borrow_card_id"),
            ("tp_refill", "tp_refill"),
            ("tp_jewel_cap", "tp_jewel_cap"),
            ("init_deck", "init_deck"),
            ("init_apt", "init_apt"),
        ):
            if k_in in params and params[k_in] is not None:
                cur_strat[k_out] = params[k_in]
        self.config_store.save_strategy_config(cur_strat)

        cmd = [
            self.py_exe, "-u", "tools/auto_loop.py",
            "--scenario", scenario,
            "--max", str(max_turns),
            "--deck", str(deck),
            "--loops", str(loops),
            "--auto-settle" if auto_settle else "--no-auto-settle",
            "--save-screenshots" if save_screenshots else "--no-save-screenshots",
        ]
        if auto_start:
            cmd.append("--auto-start")
        if force_refill_once:
            cmd.append("--force-refill-once")
        if run_name:
            cmd.extend(["--run-name", run_name])
        if start_turn is not None and str(start_turn).strip() != "":
            cmd.extend(["--turn", str(int(start_turn))])

        for flg in (self.stop_flag, self.pause_flag):
            if flg.exists():
                try:
                    flg.unlink()
                except OSError:
                    pass

        self.bus.clear_logs("career")
        proc = subprocess.Popen(
            cmd,
            cwd=str(self.root),
            env=self._child_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        now = time.time()
        with self._lock:
            self._procs["career"] = proc
            self._states["career"] = {
                "status": "running",
                "pid": proc.pid,
                "started_at": now,
                "finished_at": None,
                "returncode": None,
                "scenario": scenario,
                "active_run_id": run_name or None,
                "current_turn": None,
                "current_date": None,
                "stop_reason": None,
                "career_finished": False,
                "last_params": {
                    "scenario": scenario,
                    "max_turns": max_turns,
                    "deck": deck,
                    "loops": loops,
                    "auto_start": auto_start,
                    "auto_settle": auto_settle,
                    "save_screenshots": save_screenshots,
                    "run_name": run_name,
                },
                "cmd": cmd,
            }
            snap = dict(self._states["career"])
        self.bus.publish("career_state", snap)
        threading.Thread(target=self._watch_career, args=(proc,), daemon=True).start()
        return snap

    def pause_career(self) -> dict[str, Any]:
        """软暂停育成主循环（不杀进程，等待用户手动操作后点继续育成无缝接管）。"""
        with self._lock:
            proc = self._procs["career"]
            st = self._states["career"]
            if proc is None or proc.poll() is not None:
                raise RuntimeError("当前没有正在运行的育成任务，无需暂停")
            if st["status"] == "paused":
                return dict(st)
            st["status"] = "paused"
            snap = dict(st)
        self.pause_flag.parent.mkdir(parents=True, exist_ok=True)
        self.pause_flag.write_text("pause\n", encoding="utf-8")
        self.bus.publish("career_log", {
            "ts": time.time(),
            "line": "[desktop] 已暂停育成，你可以自由操作模拟器；完成后点「继续育成」即可自动识别界面恢复…",
        })
        self.bus.publish("career_state", snap)
        return snap

    def resume_career(self) -> dict[str, Any]:
        with self._lock:
            proc = self._procs["career"]
            st = self._states["career"]
            if proc is not None and proc.poll() is None and (st["status"] == "paused" or self.pause_flag.exists()):
                st["status"] = "running"
                snap = dict(st)
                if self.pause_flag.exists():
                    try:
                        self.pause_flag.unlink()
                    except OSError:
                        pass
                self.bus.publish("career_log", {
                    "ts": time.time(),
                    "line": "[desktop] 已恢复育成，正在重新识别当前游戏界面…",
                })
                self.bus.publish("career_state", snap)
                return snap
            last = st.get("last_params")
            active_run = st.get("active_run_id")
        if not last:
            last = {"scenario": "uaf", "max_turns": 78, "deck": 1, "auto_start": True}
        else:
            last = dict(last)
            last["auto_start"] = True
            if active_run:
                last["run_name"] = active_run
        return self.start_career(last)

    def stop_career(self, mode: str = "graceful") -> dict[str, Any]:
        if self.pause_flag.exists():
            try:
                self.pause_flag.unlink()
            except OSError:
                pass
        with self._lock:
            proc = self._procs["career"]
            st = self._states["career"]
            if proc is None or proc.poll() is not None:
                st["status"] = "idle"
                st["stop_reason"] = None
                snap = dict(st)
                self.bus.publish("career_state", snap)
                return snap
            if mode == "force":
                st["status"] = "idle"
                st["stop_reason"] = "force_stopped"
            else:
                st["status"] = "stopping"
            snap = dict(st)

        if mode == "force":
            if self.stop_flag.exists():
                try:
                    self.stop_flag.unlink()
                except OSError:
                    pass
            _kill_proc_tree(proc)
        else:
            self.stop_flag.parent.mkdir(parents=True, exist_ok=True)
            self.stop_flag.write_text("stop\n", encoding="utf-8")
            self.bus.publish("career_log", {
                "ts": time.time(),
                "line": "[desktop] 已发送安全停手信号，将在本回合结束后自动收尾并归档报告…",
            })
        self.bus.publish("career_state", snap)
        return snap

    def _watch_career(self, proc: subprocess.Popen[str]) -> None:
        assert proc.stdout is not None
        for raw_line in proc.stdout:
            line = _ANSI.sub("", raw_line.rstrip("\r\n"))
            if not line:
                continue
            self.bus.publish("career_log", {"ts": time.time(), "line": line})
            changed = False
            with self._lock:
                st = self._states["career"]
                m_dir = _RE_LOG_DIR.search(line)
                if m_dir:
                    st["active_run_id"] = Path(m_dir.group(1).strip()).name
                    changed = True
                m_turn = _RE_TURN_HDR.search(line)
                if m_turn:
                    st["current_turn"] = int(m_turn.group(1))
                    st["current_date"] = m_turn.group(2).strip()
                    changed = True
                m_stop = _RE_STOP.search(line)
                if m_stop:
                    st["stop_reason"] = m_stop.group(1).strip()
                    changed = True
                if "培育結束確認" in line or "整局完成" in line:
                    st["career_finished"] = True
                    changed = True
                snap = dict(st)
            if changed:
                self.bus.publish("career_state", snap)

        rc = proc.wait()
        with self._lock:
            st = self._states["career"]
            self._procs["career"] = None
            st["pid"] = None
            st["finished_at"] = time.time()
            st["returncode"] = rc
            if st["career_finished"]:
                st["status"] = "finished"
            elif st["stop_reason"] == "force_stopped":
                st["status"] = "idle"
            elif rc != 0 or (st["stop_reason"] and "安全停手" not in str(st["stop_reason"])):
                st["status"] = "alert_stopped"
                if not st["stop_reason"]:
                    st["stop_reason"] = f"主循环异常退出 (rc={rc})"
            else:
                st["status"] = "idle"
            snap = dict(st)

        self.bus.publish("career_state", snap)
        if snap["status"] == "alert_stopped":
            self.bus.publish("alert", {
                "kind": "career_stop",
                "title": "星冕 · 检测到红线或未知界面已停手",
                "message": str(snap.get("stop_reason") or "请检查模拟器画面"),
                "run_id": snap.get("active_run_id"),
            })
        elif snap["status"] == "finished":
            self.bus.publish("alert", {
                "kind": "career_finished",
                "title": "星冕 · 本局育成已完成",
                "message": "已安全停在培育结束确认页，保留全部技能 Pt。",
                "run_id": snap.get("active_run_id"),
            })

    # ---------- 自训练流水线 ----------
    def start_train(self, params: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if self._states["train"]["status"] == "running":
                raise RuntimeError("已有训练任务正在运行中")
            if self._states["bench"]["status"] == "running":
                raise RuntimeError("模型测分/编译任务正在运行中，请等待结束或先停止后再训练")

        mode = str(params.get("mode") or "smoke")
        savename = str(params.get("savename") or "").strip()
        if savename and not _RE_SAFE_NAME.match(savename):
            raise ValueError("模型名称仅允许字母、数字、下划线或短横线")

        cmd = [self.py_exe, "-u", "tools/train_pipeline.py"]
        if mode == "smoke":
            cmd.append("--smoke")
        else:
            data_dir = str(params.get("data_dir") or "").strip()
            if data_dir:
                dp = Path(data_dir).resolve()
                if not dp.exists():
                    raise ValueError(f"找不到指定的样本路径：{data_dir}")
                cmd.extend(["--data", str(dp)])
            else:
                cmd.append("--selfplay")
                cmd.extend(["--threads", str(max(1, min(32, int(params.get("threads") or 6))))])
                cmd.extend(["--max-files", str(max(1, min(500, int(params.get("max_files") or 4))))])
                cmd.extend(["--samples-per-file", str(max(16, min(4096, int(params.get("samples_per_file") or 128))))])
                cmd.extend(["--search-n", str(max(32, min(4096, int(params.get("search_n") or 256))))])
                full_prob = max(0.0, min(1.0, float(params.get("max_depth_full_prob", 1.0))))
                cmd.extend(["--max-depth-full-prob", str(round(full_prob, 3))])
                card_rand = max(0, min(3, int(params.get("card_rand_type", 2))))
                cmd.extend(["--card-rand-type", str(card_rand)])
                if card_rand == 0:
                    f_uma = int(params.get("fixed_uma_id") or 0)
                    if f_uma > 0:
                        cmd.extend(["--fixed-uma-id", str(f_uma)])
                    f_stars = max(1, min(5, int(params.get("fixed_uma_stars") or 5)))
                    cmd.extend(["--fixed-uma-stars", str(f_stars)])
                    raw_fc = params.get("fixed_cards")
                    if isinstance(raw_fc, list) and len(raw_fc) == 6:
                        fc_ints = [int(x) for x in raw_fc if int(x) > 0]
                        if len(fc_ints) == 6:
                            cmd.extend(["--fixed-cards", *[str(x) for x in fc_ints]])
                    raw_fb = params.get("fixed_blue")
                    if isinstance(raw_fb, list) and len(raw_fb) == 5:
                        fb_ints = [max(0, min(18, int(x))) for x in raw_fb]
                        cmd.extend(["--fixed-blue", *[str(x) for x in fb_ints]])

            modeltype = str(params.get("modeltype") or "ems").strip()
            if modeltype not in _ALLOWED_MODEL_TYPES:
                raise ValueError(f"不支持的模型结构：{modeltype}")
            cmd.extend(["--modeltype", modeltype])

            raw_mp = params.get("modelparam")
            if isinstance(raw_mp, list) and raw_mp:
                mp_ints = [str(max(1, min(4096, int(x)))) for x in raw_mp]
                cmd.extend(["--modelparam", *mp_ints])

            cmd.extend(["--steps", str(max(4, min(200000, int(params.get("steps") or 300))))])
            cmd.extend(["--batchsize", str(max(16, min(2048, int(params.get("batchsize") or 128))))])
            lrscale = max(0.05, min(10.0, float(params.get("lrscale", 1.0))))
            wdscale = max(0.0, min(10.0, float(params.get("wdscale", 1.0))))
            gpu = int(params.get("gpu", 0))
            cmd.extend(["--lrscale", str(round(lrscale, 3))])
            cmd.extend(["--wdscale", str(round(wdscale, 3))])
            cmd.extend(["--gpu", str(gpu if gpu in (-1, 0, 1) else 0)])

            if params.get("new_weights"):
                cmd.append("--new")
            if params.get("deploy", True):
                cmd.append("--deploy")
            if params.get("verify_engine", True):
                cmd.append("--verify-engine")
        if savename:
            cmd.extend(["--savename", savename])

        self.bus.clear_logs("train")
        proc = subprocess.Popen(
            cmd,
            cwd=str(self.root),
            env=self._child_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        with self._lock:
            self._procs["train"] = proc
            self._states["train"] = {
                "status": "running",
                "pid": proc.pid,
                "started_at": time.time(),
                "finished_at": None,
                "returncode": None,
                "mode": mode,
                "savename": savename or None,
                "stage": 1,
                "stage_label": "准备启动训练流水线…",
                "cmd": cmd,
            }
            snap = dict(self._states["train"])
        self.bus.publish("train_state", snap)
        threading.Thread(target=self._watch_generic, args=("train", proc), daemon=True).start()
        return snap

    def stop_train(self) -> dict[str, Any]:
        with self._lock:
            proc = self._procs["train"]
            snap = dict(self._states["train"])
        if proc and proc.poll() is None:
            _kill_proc_tree(proc)
        return snap

    # ---------- 双模型同种子盲测 & 编译 UmaBench ----------
    def start_bench(self, params: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if self._states["bench"]["status"] == "running":
                raise RuntimeError("已有测分或编译任务正在运行中")
            if self._states["train"]["status"] == "running":
                raise RuntimeError("训练任务正在运行中，为避免抢占显卡与配置冲突，请等训练结束或停止后再测分")

        bench_exe = self.config_store.custom_uma_dir / "UmaBench.exe"
        if not bench_exe.is_file():
            raise RuntimeError("未找到测分程序 UmaBench.exe，请先点击「一键编译 UmaBench.exe」")

        path_a = self.config_store.validate_model_path(str(params.get("model_a") or ""))
        path_b = self.config_store.validate_model_path(str(params.get("model_b") or ""))
        name_a = str(params.get("name_a") or path_a.stem).strip()[:60] or path_a.stem
        name_b = str(params.get("name_b") or path_b.stem).strip()[:60] or path_b.stem

        games_nosearch = max(1, min(10000, int(params.get("games_nosearch") or 1024)))
        skip_search = bool(params.get("skip_search", False))
        games_search = 0 if skip_search else max(0, min(512, int(params.get("games_search") or 32)))
        depth = max(1, min(78, int(params.get("depth") or 16)))
        search_n = max(32, min(8192, int(params.get("search_n") or 1024)))
        thread_num = max(1, min(32, int(params.get("thread_num") or 4)))
        batch_size = max(16, min(2048, int(params.get("batch_size") or 256)))
        seed = int(params.get("seed") if params.get("seed") is not None else 20261221)

        cmd = [
            self.py_exe,
            "-u",
            "tools/bench_models.py",
            "--model-a",
            str(path_a),
            "--model-b",
            str(path_b),
            "--name-a",
            name_a,
            "--name-b",
            name_b,
            "--games-nosearch",
            str(games_nosearch),
            "--games-search",
            str(games_search),
            "--depth",
            str(depth),
            "--search-n",
            str(search_n),
            "--thread-num",
            str(thread_num),
            "--batch-size",
            str(batch_size),
            "--seed",
            str(seed),
        ]
        if skip_search or games_search <= 0:
            cmd.append("--skip-search")

        uma_id = int(params.get("uma_id") or 0)
        if uma_id > 0:
            cmd.extend(["--uma-id", str(uma_id)])
        uma_stars = int(params.get("uma_stars") or 0)
        if 1 <= uma_stars <= 5:
            cmd.extend(["--uma-stars", str(uma_stars)])

        raw_cards = params.get("cards")
        if isinstance(raw_cards, list) and len(raw_cards) == 6:
            c_ints = [int(x) for x in raw_cards if int(x) > 0]
            if len(c_ints) == 6:
                cmd.extend(["--cards", *[str(x) for x in c_ints]])

        raw_blue = params.get("blue")
        if isinstance(raw_blue, list) and len(raw_blue) == 5:
            b_ints = [max(0, min(18, int(x))) for x in raw_blue]
            cmd.extend(["--blue", ",".join(str(x) for x in b_ints)])
        elif isinstance(raw_blue, str) and raw_blue.strip():
            parts = [x.strip() for x in raw_blue.split(",") if x.strip() != ""]
            if len(parts) != 5:
                raise ValueError("蓝因子需要 5 个整数")
            b_ints = [max(0, min(18, int(x))) for x in parts]
            cmd.extend(["--blue", ",".join(str(x) for x in b_ints)])

        self.bus.clear_logs("bench")
        proc = subprocess.Popen(
            cmd,
            cwd=str(self.root),
            env=self._child_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        with self._lock:
            self._procs["bench"] = proc
            self._states["bench"] = {
                "status": "running",
                "pid": proc.pid,
                "started_at": time.time(),
                "finished_at": None,
                "returncode": None,
                "action": "bench",
                "phase": 1,
                "phase_label": "正在启动同种子 PK 测分…",
                "name_a": name_a,
                "name_b": name_b,
                "model_a": str(path_a),
                "model_b": str(path_b),
                "report_id": None,
                "cmd": cmd,
            }
            snap = dict(self._states["bench"])
        self.bus.publish("bench_state", snap)
        threading.Thread(target=self._watch_generic, args=("bench", proc), daemon=True).start()
        return snap

    def build_bench_exe(self) -> dict[str, Any]:
        with self._lock:
            if self._states["bench"]["status"] == "running":
                raise RuntimeError("已有测分或编译任务正在运行中")
            if self._states["train"]["status"] == "running":
                raise RuntimeError("训练任务正在运行中，请稍后再编译 UmaBench.exe")

        script = self.root / "tools" / "build_umaai.ps1"
        if not script.is_file():
            raise FileNotFoundError(f"未找到编译脚本：{script}")

        cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(script), "-Target", "Bench"]
        self.bus.clear_logs("bench")
        proc = subprocess.Popen(
            cmd,
            cwd=str(self.root),
            env=self._child_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        with self._lock:
            self._procs["bench"] = proc
            self._states["bench"] = {
                "status": "running",
                "pid": proc.pid,
                "started_at": time.time(),
                "finished_at": None,
                "returncode": None,
                "action": "build_bench",
                "phase": 1,
                "phase_label": "正在编译测分程序 UmaBench.exe…",
                "name_a": None,
                "name_b": None,
                "model_a": None,
                "model_b": None,
                "report_id": None,
                "cmd": cmd,
            }
            snap = dict(self._states["bench"])
        self.bus.publish("bench_state", snap)
        threading.Thread(target=self._watch_generic, args=("bench", proc), daemon=True).start()
        return snap

    def stop_bench(self) -> dict[str, Any]:
        with self._lock:
            proc = self._procs["bench"]
            snap = dict(self._states["bench"])
        if proc and proc.poll() is None:
            _kill_proc_tree(proc)
        return snap

    # ---------- 单次工具箱脚本 ----------
    def list_tools(self, scenario: str = "uaf") -> list[dict[str, Any]]:
        return build_tool_catalog(self.py_exe, scenario=scenario)

    def run_tool(self, tool_id: str, scenario: str = "uaf") -> dict[str, Any]:
        catalog = {item["id"]: item for item in build_tool_catalog(self.py_exe, scenario=scenario)}
        if tool_id not in catalog:
            raise ValueError(f"未知的工具 ID：{tool_id}")
        item = catalog[tool_id]
        with self._lock:
            if self._states["tool"]["status"] == "running":
                raise RuntimeError("上一个工具脚本尚未结束，请稍候或先停止")
            if item["writes_game"] and self._states["career"]["status"] in ("running", "stopping"):
                raise RuntimeError("育成主循环正在操控模拟器，不能同时执行会点击屏幕的工具")

        cmd = [self.py_exe, "-u", *item["args"]]
        self.bus.clear_logs("tool")
        proc = subprocess.Popen(
            cmd,
            cwd=str(self.root),
            env=self._child_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        with self._lock:
            self._procs["tool"] = proc
            self._states["tool"] = {
                "status": "running",
                "pid": proc.pid,
                "started_at": time.time(),
                "finished_at": None,
                "returncode": None,
                "tool_id": tool_id,
                "tool_name": item["name"],
                "cmd": cmd,
            }
            snap = dict(self._states["tool"])
        self.bus.publish("tool_state", snap)
        threading.Thread(target=self._watch_generic, args=("tool", proc), daemon=True).start()
        return snap

    def stop_tool(self) -> dict[str, Any]:
        with self._lock:
            proc = self._procs["tool"]
            snap = dict(self._states["tool"])
        if proc and proc.poll() is None:
            _kill_proc_tree(proc)
        return snap

    def _watch_generic(self, slot: str, proc: subprocess.Popen[str]) -> None:
        assert proc.stdout is not None
        for raw_line in proc.stdout:
            line = _ANSI.sub("", raw_line.rstrip("\r\n"))
            if not line:
                continue
            self.bus.publish(f"{slot}_log", {"ts": time.time(), "line": line})
            if slot == "train":
                m_st = _RE_STAGE.search(line)
                if m_st:
                    with self._lock:
                        self._states["train"]["stage"] = int(m_st.group(1))
                        self._states["train"]["stage_label"] = m_st.group(2).strip()
                        snap_st = dict(self._states["train"])
                    self.bus.publish("train_state", snap_st)
            elif slot == "bench":
                m_bp = _RE_BENCH_PHASE.search(line)
                if m_bp:
                    with self._lock:
                        self._states["bench"]["phase"] = int(m_bp.group(1))
                        self._states["bench"]["phase_label"] = m_bp.group(2).strip()
                        snap_st = dict(self._states["bench"])
                    self.bus.publish("bench_state", snap_st)
                m_br = _RE_BENCH_REPORT.search(line)
                if m_br:
                    with self._lock:
                        self._states["bench"]["report_id"] = m_br.group(1).strip()
                        snap_st = dict(self._states["bench"])
                    self.bus.publish("bench_state", snap_st)
        rc = proc.wait()
        with self._lock:
            self._procs[slot] = None
            st = self._states[slot]
            st["pid"] = None
            st["finished_at"] = time.time()
            st["returncode"] = rc
            st["status"] = "done" if rc == 0 else "failed"
            if slot == "train" and rc == 0:
                st["stage"] = 4
                st["stage_label"] = "全部 4 步已完成！"
            elif slot == "bench":
                is_build = st.get("action") == "build_bench"
                if rc == 0:
                    st["phase"] = 2
                    st["phase_label"] = "UmaBench.exe 编译完成！" if is_build else "同种子 PK 测分已完成！"
                else:
                    st["phase_label"] = f"{'编译' if is_build else '测分'}已中止或失败 (exit={rc})"
            snap = dict(st)
        self.bus.publish(f"{slot}_state", snap)
        if slot == "train":
            self.bus.publish("alert", {
                "kind": "train_done" if rc == 0 else "train_failed",
                "title": "星冕 · 模型训练完成" if rc == 0 else "星冕 · 模型训练失败",
                "message": f"退出码 {rc}，请在 AI 引擎页查看详细日志。",
            })
        elif slot == "bench":
            is_build = snap.get("action") == "build_bench"
            if is_build:
                self.bus.publish("alert", {
                    "kind": "bench_build_done" if rc == 0 else "bench_build_failed",
                    "title": "星冕 · UmaBench.exe 编译完成" if rc == 0 else "星冕 · UmaBench.exe 编译失败",
                    "message": "现在可以开始双模型同种子测分了！" if rc == 0 else f"退出码 {rc}，请查看测分日志。",
                })
            else:
                self.bus.publish("alert", {
                    "kind": "bench_done" if rc == 0 else "bench_failed",
                    "title": "星冕 · 双模型测分完成" if rc == 0 else "星冕 · 双模型测分失败",
                    "message": "PK 成绩单已生成，可在「模型测分」查看详细对比。" if rc == 0 else f"退出码 {rc}，请查看测分日志。",
                    "report_id": snap.get("report_id"),
                })

    def shutdown_all(self) -> None:
        for slot in ("career", "train", "bench", "tool"):
            with self._lock:
                proc = self._procs.get(slot)
            if proc and proc.poll() is None:
                _kill_proc_tree(proc)
