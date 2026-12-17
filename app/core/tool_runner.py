"""统一子工具调用封装：UTF-8 输出、ANSI 清理、透传与 tool_calls.jsonl 落盘。"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(r"F:\UmaAuto")
TOOL_CALLS = ROOT / "runtime" / "tool_calls.jsonl"
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def child_env() -> dict[str, str]:
    """子 Python 一律 UTF-8 输出，防止终端/重定向时把中文写成 GBK 乱码。"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


def run_tool(
    cmd: list[str],
    *,
    cwd: Path | str = ROOT,
    log_path: Path | None = TOOL_CALLS,
    timeout: float | None = None,
    echo: bool = True,
) -> tuple[int, str]:
    """执行子工具：UTF-8 捕获、透传 stdout、追加记录到 tool_calls.jsonl。"""
    cmd_strs = [str(c) for c in cmd]
    proc = subprocess.run(
        cmd_strs,
        cwd=str(cwd),
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=child_env(),
        timeout=timeout,
    )
    raw_text = (proc.stdout or "") + (proc.stderr or "")
    clean_text = _ANSI.sub("", raw_text)
    if echo and clean_text:
        print(clean_text.rstrip(), flush=True)
    if log_path is not None:
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write(
                    json.dumps(
                        {
                            "at": time.time(),
                            "cmd": cmd_strs,
                            "rc": proc.returncode,
                            "output": clean_text,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
        except OSError:
            pass
    return proc.returncode, clean_text
