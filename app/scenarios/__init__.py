"""剧本插件注册表：统一管理各育成剧本（默认 `uaf`）。

新增剧本只需：
1. 复制 `app/scenarios/_template/` 为 `app/scenarios/<新剧本>/`；
2. 在 `_REGISTRY` 注册对应 `Scenario` 类；
3. 运行 `tools/auto_loop.py --scenario <新剧本>`。
"""

from __future__ import annotations

from app.scenarios.base import FriendCardConfig, Scenario
from app.scenarios.uaf.scenario import UafScenario

DEFAULT_SCENARIO = "uaf"

_REGISTRY: dict[str, type[Scenario]] = {
    "uaf": UafScenario,
}
_INSTANCES: dict[str, Scenario] = {}


def list_scenarios() -> list[str]:
    return sorted(_REGISTRY.keys())


def register_scenario(name: str, cls: type[Scenario]) -> None:
    key = name.strip().lower()
    _REGISTRY[key] = cls
    _INSTANCES.pop(key, None)


def get_scenario(name: str | None = None) -> Scenario:
    key = (name or DEFAULT_SCENARIO).strip().lower()
    if key not in _REGISTRY:
        avail = ", ".join(list_scenarios())
        raise ValueError(f"未知剧本：{name!r}（已注册：{avail}）")
    if key not in _INSTANCES:
        _INSTANCES[key] = _REGISTRY[key]()
    return _INSTANCES[key]


__all__ = [
    "DEFAULT_SCENARIO",
    "FriendCardConfig",
    "Scenario",
    "get_scenario",
    "list_scenarios",
    "register_scenario",
]
