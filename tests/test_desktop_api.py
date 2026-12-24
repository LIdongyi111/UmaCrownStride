"""桌面端本地 API、配置读写、安全停手标志与 ADB 环境变量钩子的离线单元测试。"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app.core import adb as adb_mod
from app.desktop_api.config_store import ConfigStore, strip_json_comments
from app.desktop_api.runs_reader import RunsReader
from app.desktop_api.server import create_server
from tools import auto_loop


class TestAdbAndStopHooks(unittest.TestCase):
    def test_adb_config_reads_env_and_keeps_defaults(self):
        old_p = os.environ.pop("UMAAUTO_ADB_PATH", None)
        old_s = os.environ.pop("UMAAUTO_ADB_SERIAL", None)
        try:
            cfg_def = adb_mod.AdbConfig()
            self.assertEqual(cfg_def.path, adb_mod.DEFAULT_ADB_PATH)
            self.assertEqual(cfg_def.serial, adb_mod.DEFAULT_ADB_SERIAL)

            os.environ["UMAAUTO_ADB_PATH"] = r"C:\custom\adb.exe"
            os.environ["UMAAUTO_ADB_SERIAL"] = "127.0.0.1:16416"
            cfg_env = adb_mod.AdbConfig()
            self.assertEqual(cfg_env.path, r"C:\custom\adb.exe")
            self.assertEqual(cfg_env.serial, "127.0.0.1:16416")

            cfg_explicit = adb_mod.AdbConfig(path="X:\\adb.exe", serial="127.0.0.1:5555")
            self.assertEqual(cfg_explicit.path, "X:\\adb.exe")
            self.assertEqual(cfg_explicit.serial, "127.0.0.1:5555")
        finally:
            if old_p is not None:
                os.environ["UMAAUTO_ADB_PATH"] = old_p
            else:
                os.environ.pop("UMAAUTO_ADB_PATH", None)
            if old_s is not None:
                os.environ["UMAAUTO_ADB_SERIAL"] = old_s
            else:
                os.environ.pop("UMAAUTO_ADB_SERIAL", None)

    def test_consume_stop_flag_consumes_once(self):
        with tempfile.TemporaryDirectory() as td:
            flag = Path(td) / "stop.flag"
            self.assertFalse(auto_loop.consume_stop_flag(flag))
            flag.write_text("stop\n", encoding="utf-8")
            self.assertTrue(auto_loop.consume_stop_flag(flag))
            self.assertFalse(flag.exists())
            self.assertFalse(auto_loop.consume_stop_flag(flag))


class TestConfigStoreAndRunsReader(unittest.TestCase):
    def test_strip_json_comments_preserves_urls(self):
        raw = '{\n  // comment\n  "url": "http://127.0.0.1:8080",\n  "maxDepth": 16, // inline\n}\n'
        parsed = json.loads(strip_json_comments(raw))
        self.assertEqual(parsed["url"], "http://127.0.0.1:8080")
        self.assertEqual(parsed["maxDepth"], 16)

    def test_config_store_roundtrip_and_validation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            uma_dir = root / "runtime" / "umaai_bin"
            (uma_dir / "db").mkdir(parents=True, exist_ok=True)
            (uma_dir / "aiConfig.json").write_text(
                '{\n  "radicalFactor": 3, // comment\n  "searchSingleMax": 5000,\n  "maxDepth": 16\n}\n',
                encoding="utf-8-sig",
            )
            store = ConfigStore(root)

            # app_config
            saved_app = store.save_app_config({"adb_serial": "127.0.0.1:16416", "minimize_to_tray": False})
            self.assertEqual(saved_app["adb_serial"], "127.0.0.1:16416")
            self.assertFalse(saved_app["minimize_to_tray"])
            self.assertEqual(store.load_app_config()["adb_serial"], "127.0.0.1:16416")

            # ui_state
            store.save_ui_state({"profiles": [{"id": "p1", "name": "测试"}]})
            self.assertEqual(store.load_ui_state()["profiles"][0]["id"], "p1")

            # aiConfig（全量 9 项）
            ai_res = store.save_ai_config({
                "maxDepth": 78,
                "radicalFactor": 4.5,
                "searchSingleMax": 8000,
                "searchTotalMax": 20000,
                "searchCpuct": 1.3,
                "eventStrength": 30,
                "threadNum": 6,
                "batchSize": 512,
                "searchGroupSize": 1024,
            })
            self.assertEqual(ai_res["aiConfig"]["maxDepth"], 78)
            self.assertEqual(ai_res["aiConfig"]["searchTotalMax"], 20000)
            self.assertEqual(ai_res["aiConfig"]["searchCpuct"], 1.3)
            self.assertEqual(ai_res["aiConfig"]["eventStrength"], 30)
            self.assertEqual(ai_res["aiConfig"]["threadNum"], 6)
            self.assertEqual(ai_res["aiConfig"]["communicationMode"], "localfile")

            # weightConfig（五维独立扣分 + 三色独立胜场奖励）
            wt_res = store.save_weight_config({
                "fiveStatusWeight": [1.2, 1.0, 1.1, 0.9, 1.0],
                "fiveStatusTarget": [1600, 1200, 1200, 1000, 1200],
                "fiveStatusBelowTargetPenalty": [1.0, 3.5, 0.5, 0.0, 1.5],
                "skillScoreScale": 1.15,
                "ptScoreRateOverride": -1.0,
                "uafAllWinBonus": 500.0,
                "uafWinPerColorBonus": [120.0, 80.0, 60.0],
            })
            self.assertEqual(wt_res["weightConfig"]["fiveStatusBelowTargetPenalty"], [1.0, 3.5, 0.5, 0.0, 1.5])
            self.assertEqual(wt_res["weightConfig"]["uafWinPerColorBonus"], [120.0, 80.0, 60.0])

            # 模型库切换 + 自动备份 + 防删正在使用的模型
            models_dir = root / "runtime" / "models"
            models_dir.mkdir(parents=True, exist_ok=True)
            (uma_dir / "db" / "model.onnx").write_bytes(b"OLD_BRAIN_DATA")
            (models_dir / "my_v1.onnx").write_bytes(b"NEW_BRAIN_V1")
            (models_dir / "my_v2.onnx").write_bytes(b"NEW_BRAIN_V2")
            st_act = store.activate_model(str(models_dir / "my_v1.onnx"))
            self.assertEqual((uma_dir / "db" / "model.onnx").read_bytes(), b"NEW_BRAIN_V1")
            self.assertTrue((uma_dir / "db" / "model_original_backup.onnx").exists())
            self.assertTrue(any(m["name"] == "my_v1.onnx" and m["is_active"] for m in st_act["models"]))
            with self.assertRaises(ValueError):
                store.delete_model("my_v1.onnx")
            store.delete_model("my_v2.onnx")
            self.assertFalse((models_dir / "my_v2.onnx").exists())

            # 自定义权重配方库
            ps = store.save_weight_preset("我的长距离", wt_res["weightConfig"])
            self.assertEqual(ps[0]["name"], "我的长距离")
            ps2 = store.delete_weight_preset("我的长距离")
            self.assertEqual(ps2, [])

            with self.assertRaises(ValueError):
                store.save_weight_config({"fiveStatusWeight": [1.0, 1.0]})

    def test_runs_reader_parses_runs_and_blocks_traversal(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            run_dir = root / "runtime" / "runs" / "20261218_test_run"
            (run_dir / "shots").mkdir(parents=True, exist_ok=True)
            (run_dir / "meta.json").write_text(json.dumps({"scenario": "uaf", "started_at": "2026-12-18T10:00:00"}), encoding="utf-8")
            (run_dir / "summary.json").write_text(json.dumps({
                "final_turn": 77,
                "final_five": [1400, 1100, 1200, 1200, 1150],
                "final_pt": 2800,
                "races": 12,
                "conferences": 5,
                "stop_reason": "career_finished",
                "turns_logged": 2,
                "warnings": [],
            }), encoding="utf-8")
            (run_dir / "turns.jsonl").write_text(
                json.dumps({"turn": 1, "five": [200, 200, 200, 200, 200], "action": "速"}) + "\n"
                + json.dumps({"turn": 77, "five": [1400, 1100, 1200, 1200, 1150], "action": "休"}) + "\n",
                encoding="utf-8",
            )
            (run_dir / "summary.md").write_text("# 测试报告\n", encoding="utf-8")

            reader = RunsReader(root)
            runs = reader.list_runs()
            self.assertEqual(len(runs), 1)
            self.assertEqual(runs[0]["id"], "20261218_test_run")
            self.assertEqual(runs[0]["final_stat_sum"], 6050)

            detail = reader.get_run_detail("20261218_test_run")
            self.assertEqual(len(detail["turns"]), 2)
            self.assertIn("测试报告", detail["report_md"])

            with self.assertRaises(ValueError):
                reader.get_run_detail("../evil")


class TestDesktopApiServer(unittest.TestCase):
    def test_auth_and_bootstrap_and_weights_api(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "runtime" / "umaai_bin").mkdir(parents=True, exist_ok=True)
            token = "test-secret-token-123"
            srv = create_server("127.0.0.1", 0, root=root, token=token)
            port = srv.server_address[1]
            t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
            t.start()
            try:
                base = f"http://127.0.0.1:{port}"
                # 1. /api/health 无需 Token
                with urlopen(f"{base}/api/health", timeout=5) as resp:
                    health = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(health["ok"])

                # 2. /api/bootstrap 无 Token 返回 401
                with self.assertRaises(HTTPError) as ctx:
                    urlopen(f"{base}/api/bootstrap", timeout=5)
                self.assertEqual(ctx.exception.code, 401)

                # 3. 带正确 Token 读取 bootstrap
                req = Request(f"{base}/api/bootstrap", headers={"X-CrownStride-Token": token})
                with urlopen(req, timeout=5) as resp:
                    boot = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(boot["ok"])
                    self.assertTrue(any(s["name"] == "uaf" for s in boot["scenarios"]))

                # 4. POST /api/ai/weights 写入权重并校验回读
                payload = json.dumps({"fiveStatusWeight": [1.3, 1.0, 1.0, 1.0, 1.0]}).encode("utf-8")
                req_post = Request(
                    f"{base}/api/ai/weights",
                    data=payload,
                    method="POST",
                    headers={"X-CrownStride-Token": token, "Content-Type": "application/json"},
                )
                with urlopen(req_post, timeout=5) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(res["ok"])
                    self.assertEqual(res["weightConfig"]["fiveStatusWeight"][0], 1.3)

                # 5. /api/catalog 与 /api/assets/uma/<id>
                (root / "data" / "uma_icons").mkdir(parents=True, exist_ok=True)
                (root / "data" / "cn_umas.json").write_text(
                    json.dumps({"items": [{"id": "100101", "name": "特别周", "stars": 3}]}),
                    encoding="utf-8",
                )
                (root / "data" / "cn_cards.json").write_text(
                    json.dumps({"items": [{"id": "30028", "name": "北部玄驹", "rarity": "SSR", "type": "spd"}]}),
                    encoding="utf-8",
                )
                (root / "data" / "uma_icons" / "100101.png").write_bytes(b"\x89PNG\r\n\x1a\n1234")
                req_cat = Request(f"{base}/api/catalog", headers={"X-CrownStride-Token": token})
                with urlopen(req_cat, timeout=5) as resp:
                    cat = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(len(cat["umas"]), 1)
                    self.assertEqual(len(cat["cards"]), 1)
                req_img = Request(f"{base}/api/assets/uma/100101", headers={"X-CrownStride-Token": token})
                with urlopen(req_img, timeout=5) as resp:
                    self.assertTrue(resp.read().startswith(b"\x89PNG"))

                # 6. 测分报告列表 / 详情 / 防穿越 / 删除
                sample_report = {
                    "timestamp": "20261222_120000",
                    "nameA": "新训专精脑",
                    "nameB": "官方原版脑",
                    "modelA": str((root / "runtime" / "models" / "a.onnx").resolve()),
                    "modelB": str((root / "runtime" / "models" / "b.onnx").resolve()),
                    "modelASizeMB": 7.84,
                    "modelBSizeMB": 3.22,
                    "deck": {"umaId": 106803, "umaStars": 3, "cards": [301884, 301784, 301614, 301734, 301574, 301874], "zhongmaBlue": [6, 6, 6, 0, 0]},
                    "rounds": {
                        "nosearch": {
                            "A": {"scoreMean": 45200.5, "scoreTop10Mean": 49000.0, "scoreMax": 51000, "meanSkillPt": 3100.0, "uafAllWinRate": 0.92, "allTargetsHitRate": 0.78, "secPerGame": 0.012, "totalGames": 1024, "seed": 20261221, "meanStats": [1650, 1200, 1300, 1100, 1250], "targetStats": [1600, 1100, 1200, 1000, 1200], "targetHitRates": [0.9, 0.9, 0.9, 0.85, 0.88]},
                            "B": {"scoreMean": 44100.0, "scoreTop10Mean": 48100.0, "scoreMax": 50200, "meanSkillPt": 2980.0, "uafAllWinRate": 0.88, "allTargetsHitRate": 0.70, "secPerGame": 0.008, "totalGames": 1024, "seed": 20261221, "meanStats": [1600, 1150, 1250, 1080, 1200], "targetStats": [1600, 1100, 1200, 1000, 1200], "targetHitRates": [0.8, 0.85, 0.82, 0.80, 0.80]},
                        }
                    },
                }
                (root / "runtime" / "bench_report_20261222_120000.json").write_text(
                    json.dumps(sample_report, ensure_ascii=False), encoding="utf-8"
                )
                req_br_list = Request(f"{base}/api/ai/bench/reports", headers={"X-CrownStride-Token": token})
                with urlopen(req_br_list, timeout=5) as resp:
                    br_list = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(br_list["ok"])
                    self.assertEqual(len(br_list["reports"]), 1)
                    self.assertEqual(br_list["reports"][0]["winner"], "A")
                    self.assertAlmostEqual(br_list["reports"][0]["scoreDelta"], 1100.5, places=1)

                req_br_get = Request(
                    f"{base}/api/ai/bench/reports/bench_report_20261222_120000",
                    headers={"X-CrownStride-Token": token},
                )
                with urlopen(req_br_get, timeout=5) as resp:
                    br_detail = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(br_detail["ok"])
                    self.assertEqual(br_detail["report"]["nameA"], "新训专精脑")

                # 非法报告 ID 返回 400
                with self.assertRaises(HTTPError) as ctx_bad:
                    urlopen(
                        Request(f"{base}/api/ai/bench/reports/..evil", headers={"X-CrownStride-Token": token}),
                        timeout=5,
                    )
                self.assertEqual(ctx_bad.exception.code, 400)

                # 缺 UmaBench.exe 时启动测分返回 409
                req_start_missing = Request(
                    f"{base}/api/ai/bench/start",
                    data=json.dumps({"model_a": "", "model_b": ""}).encode("utf-8"),
                    method="POST",
                    headers={"X-CrownStride-Token": token, "Content-Type": "application/json"},
                )
                with self.assertRaises(HTTPError) as ctx_noexe:
                    urlopen(req_start_missing, timeout=5)
                self.assertEqual(ctx_noexe.exception.code, 409)

                # 训练运行中禁止启动测分（互斥 409）
                (root / "runtime" / "umaai_bin" / "UmaBench.exe").write_bytes(b"MZ")
                srv.proc_mgr._states["train"]["status"] = "running"
                try:
                    req_mutex = Request(
                        f"{base}/api/ai/bench/start",
                        data=json.dumps({"model_a": "", "model_b": ""}).encode("utf-8"),
                        method="POST",
                        headers={"X-CrownStride-Token": token, "Content-Type": "application/json"},
                    )
                    with self.assertRaises(HTTPError) as ctx_mutex:
                        urlopen(req_mutex, timeout=5)
                    self.assertEqual(ctx_mutex.exception.code, 409)
                finally:
                    srv.proc_mgr._states["train"]["status"] = "idle"

                # 删除报告
                req_del = Request(
                    f"{base}/api/ai/bench/reports/delete",
                    data=json.dumps({"id": "bench_report_20261222_120000"}).encode("utf-8"),
                    method="POST",
                    headers={"X-CrownStride-Token": token, "Content-Type": "application/json"},
                )
                with urlopen(req_del, timeout=5) as resp:
                    br_after = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(br_after["ok"])
                    self.assertEqual(br_after["reports"], [])
            finally:
                srv.shutdown()
                srv.server_close()
                t.join(timeout=3)


class TestBenchModelsCli(unittest.TestCase):
    def test_build_deck_overrides_uma_cards_and_blue(self):
        from tools import bench_models

        ap = bench_models.build_arg_parser()
        args = ap.parse_args([
            "--uma-id", "102401",
            "--uma-stars", "5",
            "--cards", "301884", "301784", "301614", "301734", "301574", "301874",
            "--blue", "9,9,0,0,0",
            "--skip-search",
        ])
        deck = bench_models.build_deck(args)
        self.assertEqual(deck["umaId"], 102401)
        self.assertEqual(deck["umaStars"], 5)
        self.assertEqual(deck["cards"], [301884, 301784, 301614, 301734, 301574, 301874])
        self.assertEqual(deck["zhongmaBlue"], [9, 9, 0, 0, 0])
        self.assertTrue(args.skip_search)


if __name__ == "__main__":
    unittest.main()
