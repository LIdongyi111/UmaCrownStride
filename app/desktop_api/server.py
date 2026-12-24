"""CrownStride 桌面端本地 HTTP + SSE 服务（严格绑定 127.0.0.1 + Token 鉴权）。"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import queue
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.desktop_api.config_store import ConfigStore  # noqa: E402
from app.desktop_api.process_manager import EventBus, ProcessManager  # noqa: E402
from app.desktop_api.runs_reader import RunsReader  # noqa: E402


class DesktopApiServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        *,
        root: Path = ROOT,
        token: str = "",
    ) -> None:
        self.root = Path(root)
        self.token = token
        self.config_store = ConfigStore(self.root)
        self.runs_reader = RunsReader(self.root)
        self.bus = EventBus()
        self.proc_mgr = ProcessManager(self.root, self.config_store, self.bus)
        super().__init__(server_address, DesktopApiHandler)

    def server_close(self) -> None:
        self.proc_mgr.shutdown_all()
        super().server_close()


class DesktopApiHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # 避免常规轮询把 Electron stdout 刷屏；仅保留关键启动/错误日志
        return

    @property
    def api(self) -> DesktopApiServer:
        return self.server  # type: ignore[return-value]

    def _authorized(self, query: dict[str, list[str]]) -> bool:
        expected = self.api.token
        if not expected:
            return True
        hdr = self.headers.get("X-CrownStride-Token", "")
        if hdr == expected:
            return True
        qtok = (query.get("token") or [""])[0]
        return qtok == expected

    def _send_json(self, payload: Any, status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, path: Path, cache_control: str = "no-store") -> None:
        data = path.read_bytes()
        ctype, _ = mimetypes.guess_type(str(path))
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache_control)
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            return {}
        if length > 10 * 1024 * 1024:
            raise ValueError("请求体过大")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        obj = json.loads(raw.decode("utf-8"))
        if not isinstance(obj, dict):
            raise ValueError("请求体必须是 JSON 对象")
        return obj

    def _handle_sse(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        sub = self.api.bus.subscribe()
        try:
            # 首帧先推送当前状态快照
            init_payload = {
                "jobs": self.api.proc_mgr.get_status(),
                "logs": {
                    "career": self.api.bus.recent_logs("career")[-80:],
                    "train": self.api.bus.recent_logs("train")[-80:],
                    "bench": self.api.bus.recent_logs("bench")[-80:],
                    "tool": self.api.bus.recent_logs("tool")[-80:],
                },
            }
            self._write_sse("init", init_payload)
            while True:
                try:
                    event, data = sub.get(timeout=15.0)
                    self._write_sse(event, data)
                except queue.Empty:
                    self._write_sse("heartbeat", {"ts": time.time()})
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            self.api.bus.unsubscribe(sub)

    def _write_sse(self, event: str, data: dict[str, Any]) -> None:
        chunk = f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")
        self.wfile.write(chunk)
        self.wfile.flush()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)

        if path == "/api/health":
            self._send_json({"ok": True, "root": str(self.api.root), "pid": os.getpid()})
            return

        if not self._authorized(query):
            self._send_json({"ok": False, "error": "unauthorized"}, status=HTTPStatus.UNAUTHORIZED)
            return

        try:
            if path == "/api/events":
                self._handle_sse()
                return

            if path == "/api/bootstrap":
                self._send_json({
                    "ok": True,
                    "root": str(self.api.root),
                    "scenarios": self.api.runs_reader.get_scenarios(),
                    "appConfig": self.api.config_store.load_app_config(),
                    "uiState": self.api.config_store.load_ui_state(),
                    "ai": self.api.config_store.get_ai_status(),
                    "jobs": self.api.proc_mgr.get_status(),
                    "live": self.api.runs_reader.get_live_state(),
                    "runs": self.api.runs_reader.list_runs(limit=30),
                })
                return

            if path == "/api/live/state":
                self._send_json({
                    "ok": True,
                    "live": self.api.runs_reader.get_live_state(),
                    "jobs": self.api.proc_mgr.get_status(),
                })
                return

            if path == "/api/live/screen":
                want_live = query.get("live", ["0"])[0] in ("1", "true", "yes")
                want_fmt = (query.get("format", [""])[0] or "").lower()
                if want_live or want_fmt == "jpeg":
                    jpg = self.api.proc_mgr.capture_live_jpeg()
                    if jpg:
                        self.send_response(HTTPStatus.OK)
                        self.send_header("Content-Type", "image/jpeg")
                        self.send_header("Content-Length", str(len(jpg)))
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("X-Live-Source", "mumu_ipc")
                        self.end_headers()
                        self.wfile.write(jpg)
                        return
                p = self.api.runs_reader.get_latest_screen_path()
                if p is None or not p.exists():
                    self._send_json({"ok": False, "error": "尚无可用游戏截图"}, status=404)
                    return
                self._send_file(p)
                return

            if path == "/api/runs":
                limit = int((query.get("limit") or ["30"])[0])
                self._send_json({"ok": True, "runs": self.api.runs_reader.list_runs(limit=limit)})
                return

            if path.startswith("/api/runs/"):
                rest = path[len("/api/runs/"):].split("/")
                run_id = rest[0]
                if len(rest) == 1:
                    self._send_json({"ok": True, "run": self.api.runs_reader.get_run_detail(run_id)})
                    return
                if len(rest) == 2 and rest[1] == "report":
                    detail = self.api.runs_reader.get_run_detail(run_id)
                    self._send_json({"ok": True, "id": run_id, "report_md": detail["report_md"]})
                    return
                if len(rest) == 3 and rest[1] == "shot":
                    shot_p = self.api.runs_reader.get_run_shot_path(run_id, rest[2])
                    self._send_file(shot_p)
                    return

            if path == "/api/ai/status":
                self._send_json({"ok": True, "ai": self.api.config_store.get_ai_status()})
                return

            if path == "/api/ai/presets":
                self._send_json({"ok": True, "presets": self.api.config_store.load_weight_presets()})
                return

            if path == "/api/ai/skill-config":
                self._send_json({"ok": True, "skillConfig": self.api.config_store.load_skill_config()})
                return

            if path == "/api/ai/bench/reports":
                limit = max(1, min(100, int((query.get("limit") or ["30"])[0])))
                self._send_json({"ok": True, "reports": self.api.config_store.list_bench_reports(limit=limit)})
                return

            if path.startswith("/api/ai/bench/reports/"):
                report_id = path[len("/api/ai/bench/reports/"):].strip("/")
                self._send_json({"ok": True, "report": self.api.config_store.get_bench_report(report_id)})
                return

            if path == "/api/skills/catalog":
                cat = self.api.runs_reader.get_skill_catalog()
                self._send_json({"ok": True, **cat})
                return

            if path == "/api/config/strategy":
                self._send_json({"ok": True, "strategy": self.api.config_store.load_strategy_config()})
                return

            if path == "/api/adb/check":
                self._send_json(self.api.proc_mgr.check_adb())
                return

            if path == "/api/tools":
                sc = (query.get("scenario") or ["uaf"])[0]
                self._send_json({"ok": True, "tools": self.api.proc_mgr.list_tools(scenario=sc)})
                return

            if path == "/api/catalog":
                cat = self.api.runs_reader.get_cn_catalog()
                self._send_json({"ok": True, **cat})
                return

            if path.startswith("/api/assets/card/"):
                cid = path[len("/api/assets/card/"):].strip("/")
                p = self.api.runs_reader.get_card_image_path(cid)
                if p is None:
                    self._send_json({"ok": False, "error": "card icon not found"}, status=404)
                    return
                self._send_file(p, cache_control="public, max-age=86400")
                return

            if path.startswith("/api/assets/uma/"):
                uid = path[len("/api/assets/uma/"):].strip("/")
                p = self.api.runs_reader.get_uma_image_path(uid)
                if p is None:
                    self._send_json({"ok": False, "error": "uma icon not found"}, status=404)
                    return
                self._send_file(p, cache_control="public, max-age=86400")
                return

            self._send_json({"ok": False, "error": f"not found: {path}"}, status=404)
        except FileNotFoundError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=404)
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=500)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)

        if not self._authorized(query):
            self._send_json({"ok": False, "error": "unauthorized"}, status=HTTPStatus.UNAUTHORIZED)
            return

        try:
            body = self._read_json_body()

            if path == "/api/career/start":
                job = self.api.proc_mgr.start_career(body)
                self._send_json({"ok": True, "job": job})
                return
            if path == "/api/career/stop":
                mode = str(body.get("mode") or "graceful")
                job = self.api.proc_mgr.stop_career(mode=mode)
                self._send_json({"ok": True, "job": job})
                return
            if path == "/api/career/pause":
                job = self.api.proc_mgr.pause_career()
                self._send_json({"ok": True, "job": job})
                return
            if path == "/api/career/resume":
                job = self.api.proc_mgr.resume_career()
                self._send_json({"ok": True, "job": job})
                return

            if path == "/api/live/screen/refresh":
                info = self.api.proc_mgr.capture_screen_if_idle()
                self._send_json(info)
                return

            if path == "/api/ai/profile":
                ai = self.api.config_store.set_ai_profile(
                    str(body.get("mode") or "custom"),
                    custom_dir=body.get("custom_dir"),
                )
                self._send_json({"ok": True, "ai": ai})
                return
            if path == "/api/ai/config":
                res = self.api.config_store.save_ai_config(body)
                self._send_json(res)
                return
            if path == "/api/ai/weights":
                res = self.api.config_store.save_weight_config(body)
                self._send_json(res)
                return
            if path == "/api/ai/weights/reset":
                res = self.api.config_store.reset_weight_config()
                self._send_json(res)
                return
            if path == "/api/ai/model/activate":
                ai = self.api.config_store.activate_model(str(body.get("path") or ""))
                self._send_json({"ok": True, "ai": ai})
                return
            if path == "/api/ai/model/delete":
                ai = self.api.config_store.delete_model(str(body.get("filename") or ""))
                self._send_json({"ok": True, "ai": ai})
                return
            if path == "/api/ai/presets":
                presets = self.api.config_store.save_weight_preset(
                    str(body.get("name") or ""),
                    body.get("weights") or {},
                    note=str(body.get("note") or ""),
                    skill_config=body.get("skill_config") if isinstance(body.get("skill_config"), dict) else None,
                )
                self._send_json({
                    "ok": True,
                    "presets": presets,
                    "weightConfig": self.api.config_store.get_ai_status()["weightConfig"],
                    "skillConfig": self.api.config_store.load_skill_config(),
                })
                return
            if path == "/api/ai/presets/delete":
                presets = self.api.config_store.delete_weight_preset(str(body.get("name") or ""))
                self._send_json({"ok": True, "presets": presets})
                return
            if path == "/api/ai/skill-config":
                res = self.api.config_store.save_skill_config(body)
                self._send_json(res)
                return
            if path == "/api/ai/skill-config/reset":
                res = self.api.config_store.reset_skill_config()
                self._send_json(res)
                return
            if path == "/api/ai/skill-config/simulate":
                from app.core import skill_planner

                pt = int(body.get("available_pt") or 1200)
                phase = str(body.get("phase") or "final")
                rows = body.get("rows") or []
                cfg_in = body.get("skill_config") if isinstance(body.get("skill_config"), dict) else self.api.config_store.load_skill_config()
                apt_in = body.get("aptitudes")
                plan = skill_planner.plan_skill_purchases(pt, rows, cfg_in, phase=phase, aptitudes=apt_in)
                self._send_json({"ok": True, "plan": plan.to_dict()})
                return
            if path == "/api/ai/train/start":
                job = self.api.proc_mgr.start_train(body)
                self._send_json({"ok": True, "job": job})
                return
            if path == "/api/ai/train/stop":
                job = self.api.proc_mgr.stop_train()
                self._send_json({"ok": True, "job": job})
                return
            if path == "/api/ai/bench/start":
                job = self.api.proc_mgr.start_bench(body)
                self._send_json({"ok": True, "job": job})
                return
            if path == "/api/ai/bench/stop":
                job = self.api.proc_mgr.stop_bench()
                self._send_json({"ok": True, "job": job})
                return
            if path == "/api/ai/bench/build":
                job = self.api.proc_mgr.build_bench_exe()
                self._send_json({"ok": True, "job": job})
                return
            if path == "/api/ai/bench/reports/delete":
                reports = self.api.config_store.delete_bench_report(str(body.get("id") or ""))
                self._send_json({"ok": True, "reports": reports})
                return

            if path == "/api/config/strategy":
                res = self.api.config_store.save_strategy_config(body)
                self._send_json(res)
                return

            if path == "/api/config/app":
                cfg = self.api.config_store.save_app_config(body)
                self._send_json({"ok": True, "appConfig": cfg})
                return
            if path == "/api/config/ui-state":
                res = self.api.config_store.save_ui_state(body)
                self._send_json(res)
                return

            if path == "/api/tools/run":
                job = self.api.proc_mgr.run_tool(
                    str(body.get("tool_id") or ""),
                    scenario=str(body.get("scenario") or "uaf"),
                )
                self._send_json({"ok": True, "job": job})
                return
            if path == "/api/tools/stop":
                job = self.api.proc_mgr.stop_tool()
                self._send_json({"ok": True, "job": job})
                return

            if path == "/api/shutdown":
                self._send_json({"ok": True})
                threading.Thread(target=self.api.shutdown, daemon=True).start()
                return

            self._send_json({"ok": False, "error": f"not found: {path}"}, status=404)
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=400)
        except RuntimeError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=409)
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=500)


def create_server(host: str = "127.0.0.1", port: int = 0, *, root: Path = ROOT, token: str = "") -> DesktopApiServer:
    return DesktopApiServer((host, port), root=root, token=token)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="CrownStride 本地桌面 API 服务")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=18890)
    args = ap.parse_args(argv)
    token = os.environ.get("UMAAUTO_API_TOKEN", "")
    srv = create_server(args.host, args.port, root=ROOT, token=token)
    actual_port = srv.server_address[1]
    print(f"READY http://{args.host}:{actual_port}", flush=True)
    try:
        srv.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
