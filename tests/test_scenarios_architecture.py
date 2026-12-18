"""剧本插件化架构与模块边界单元测试。

验证 4 件事：
1. 注册表能正常加载默认 `uaf` 剧本、列出已注册剧本，并对未知剧本报清晰错误；
2. 架构边界守护（AST 静态扫描）：通用底座 `app/core/`（除 3 个历史兼容薄壳外）
   严禁顶层导入 `app.scenarios`，也严禁直接耦合 `app.scenarios.uaf`；
3. 模板路径优先级：`vision.template_path(name, scenario=...)` 优先查
   `data/scenarios/<scenario>/`，找不到再兜底 `data/templates/`；
4. 最小自定义插件 `DummyScenario(Scenario)` 能直接接入 `screen.training_screen_evidence`
   与 `career_start.classify_start_page`，全程不依赖任何 UAF 代码。
"""

from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core import career_start, screen, stats, uaf, vision
from app.scenarios import DEFAULT_SCENARIO, Scenario, get_scenario, list_scenarios, register_scenario
from app.scenarios._template import TemplateScenario
from app.scenarios.uaf import UafScenario
from tests import FIXTURES, ROOT


LEGACY_COMPAT_SHIMS = {"uaf.py", "consult.py", "consult_choice.py"}


class _DummyScenario(Scenario):
    """用于测试解耦性的最小假剧本插件。"""

    def __init__(self) -> None:
        super().__init__(
            name="dummy_test_scenario",
            display_name="測試新劇本",
            template_subdir="dummy_test_scenario",
        )

    def match_scenario_select(self, shot, bot_txt: str):
        ok = "測試新劇本" in bot_txt
        return ok, {"dummy_hit": ok}

    def is_non_training_page(self, shot) -> bool:
        return Path(shot).name == "uaf_stage.png"

    def training_tile_evidence(self, shot) -> dict[str, bool]:
        return {"banner": True, "tiles": True}


class TestScenarioArchitecture(unittest.TestCase):
    def test_registry_default_and_unknown(self) -> None:
        self.assertEqual(DEFAULT_SCENARIO, "uaf")
        self.assertIn("uaf", list_scenarios())
        sc = get_scenario()
        self.assertIsInstance(sc, UafScenario)
        self.assertEqual(sc.name, "uaf")
        self.assertEqual(sc.friend.card_id, 30188)
        with self.assertRaises(ValueError):
            get_scenario("nonexistent_scenario_xyz")

    def test_template_scenario_implements_all_hook_groups(self) -> None:
        tpl = TemplateScenario()
        self.assertIsInstance(tpl, Scenario)
        self.assertEqual(tpl.name, "template")
        self.assertEqual(tpl.extra_ai_samples({}), 1)
        self.assertEqual(tpl.decide_pre_action([], "速", {})["needed"], False)
        self.assertEqual(tpl.execute_pre_action({"needed": False}, {}, "python"), (True, None))
        self.assertEqual(tpl.count_milestones({}, []), {"conferences": 0})
        self.assertEqual(tpl.format_digest_lines({}, "", ""), [])
        self.assertEqual(tpl.collect_record_extras({}, {}), {})

    def test_core_modules_do_not_depend_on_scenarios(self) -> None:
        """AST 静态边界守护：app/core 通用底座不能顶层依赖 app.scenarios，也不能硬编码 uaf。"""
        core_dir = ROOT / "app" / "core"
        top_level_violations: list[str] = []
        uaf_coupling_violations: list[str] = []

        for py_file in sorted(core_dir.glob("*.py")):
            if py_file.name in LEGACY_COMPAT_SHIMS:
                continue
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))

            # 1) 顶层节点绝对不能出现 import app.scenarios...
            for node in tree.body:
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name == "app.scenarios" or alias.name.startswith("app.scenarios."):
                            top_level_violations.append(f"{py_file.name}:{node.lineno} import {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    if mod == "app.scenarios" or mod.startswith("app.scenarios."):
                        top_level_violations.append(f"{py_file.name}:{node.lineno} from {mod} import ...")

            # 2) 全文件都不能直接依赖具体剧本 app.scenarios.uaf（仅允许 stats.py 的 __getattr__ 历史兼容兜底）
            if py_file.name == "stats.py":
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.startswith("app.scenarios.uaf"):
                            uaf_coupling_violations.append(f"{py_file.name}:{node.lineno} import {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    if mod.startswith("app.scenarios.uaf"):
                        uaf_coupling_violations.append(f"{py_file.name}:{node.lineno} from {mod} import ...")

        self.assertEqual(top_level_violations, [], f"通用核心顶层误引剧本插件：{top_level_violations}")
        self.assertEqual(uaf_coupling_violations, [], f"通用核心硬编码 UAF 剧本：{uaf_coupling_violations}")

    def test_template_path_scenario_override_and_fallback(self) -> None:
        with tempfile.TemporaryDirectory(prefix="tpl_override_") as tmp:
            troot = Path(tmp)
            shared_dir = troot / "templates"
            scen_dir = troot / "scenarios"
            shared_dir.mkdir()
            (scen_dir / "food").mkdir(parents=True)

            shared_tpl = shared_dir / "btn_ok.png"
            scen_tpl = scen_dir / "food" / "btn_ok.png"
            only_shared = shared_dir / "only_shared.png"
            shared_tpl.write_bytes(b"shared")
            scen_tpl.write_bytes(b"food")
            only_shared.write_bytes(b"shared_only")

            with (
                patch.object(vision, "TEMPLATE_DIR", shared_dir),
                patch.object(vision, "SCENARIO_DATA_DIR", scen_dir),
            ):
                # 剧本目录存在同名模板时优先取剧本目录
                self.assertEqual(vision.template_path("btn_ok", scenario="food"), scen_tpl)
                # 未传 scenario 或其他剧本无覆盖时，自动回落到通用模板目录
                self.assertEqual(vision.template_path("btn_ok"), shared_tpl)
                self.assertEqual(vision.template_path("btn_ok", scenario="uaf"), shared_tpl)
                self.assertEqual(vision.template_path("only_shared", scenario="food"), only_shared)

    def test_dummy_scenario_integrates_with_screen_and_career_start(self) -> None:
        dummy = _DummyScenario()

        # 1) screen.training_screen_evidence 正确调用外部剧本钩子（tiles=True 仍被剧本非训练页一票否决）
        ev_stage = screen.training_screen_evidence(
            FIXTURES / "uaf_stage.png",
            extra_evidence=dummy.training_tile_evidence,
            extra_non_training=dummy.is_non_training_page,
        )
        self.assertTrue(ev_stage["tiles"])
        self.assertFalse(ev_stage["is_training"])

        # 2) career_start.classify_start_page 可直接接入自定义剧本而无需 UAF 代码
        with (
            patch.object(screen, "at_home", return_value=False),
            patch.object(career_start, "_detect_tp_popup", return_value=None),
            patch.object(career_start, "_green_ratio", return_value=0.45),
            patch.object(career_start, "_ocr_text", side_effect=["選擇劇本", "歡迎來到測試新劇本！"]),
        ):
            res = career_start.classify_start_page(FIXTURES / "home_now.png", scenario=dummy)
        self.assertEqual(res["page"], "scenario_select")
        self.assertTrue(res["matched"])
        self.assertTrue(res["dummy_hit"])

    def test_legacy_compat_shims_remain_functional(self) -> None:
        # 旧路径 app.core.uaf 和 app.core.stats.uaf_remaining 保持向后兼容
        self.assertIs(uaf.at_home, screen.at_home)
        self.assertIs(uaf.find_green_button, screen.find_green_button)
        self.assertTrue(callable(stats.uaf_remaining))
        self.assertTrue(callable(stats.turn_from_uaf))
        self.assertEqual(len(stats.UAF_TARGET_TURNS), 7)

    def test_register_scenario_roundtrip(self) -> None:
        from app.scenarios import _INSTANCES, _REGISTRY

        key = "dummy_test_scenario"
        try:
            register_scenario(key, _DummyScenario)
            inst = get_scenario(key)
            self.assertIsInstance(inst, _DummyScenario)
            self.assertIn(key, list_scenarios())
        finally:
            _REGISTRY.pop(key, None)
            _INSTANCES.pop(key, None)


if __name__ == "__main__":
    unittest.main()
